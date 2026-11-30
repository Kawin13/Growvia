"""Transactional Credit Wallet, Ledger Engine, Row Locking, Policy & Dispute Service."""
import asyncio
import uuid
from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.profile import Profile
from app.models.requests import LearningRequest
from app.models.safety import SkillSession
from app.models.user import User
from app.models.wallet import (
    CreditLedgerTransaction,
    CreditPolicySettings,
    CreditWallet,
    SessionDispute,
)
from app.repositories.request_repository import RequestRepository
from app.schemas.common import PaginatedResponse
from app.schemas.requests import PeerSummary
from app.schemas.wallet import (
    AdminWalletAdjustmentCreate,
    CreditLedgerTransactionPublic,
    CreditPolicyPublic,
    CreditPolicyUpdate,
    CreditWalletPublic,
    SessionDisputePublic,
    SessionDisputeResolve,
)
from app.utils.pagination import compute_total_pages

_wallet_locks: dict[uuid.UUID, asyncio.Lock] = defaultdict(asyncio.Lock)


def _to_peer(account: Profile | User | None) -> PeerSummary | None:
    if account is None:
        return None
    return PeerSummary(
        id=account.id,
        username=account.username,
        full_name=account.full_name,
        avatar_url=account.avatar_url,
        college_name=account.college_name,
        college_verified=account.college_verified,
    )


class WalletService:
    """Atomic ledger engine with row-level locking, idempotency & dispute freezes."""

    @staticmethod
    def lock_for(user_id: uuid.UUID) -> asyncio.Lock:
        return _wallet_locks[user_id]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RequestRepository(session)

    def _model_cls(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    async def _sync_user_balance_cache(self, user_id: uuid.UUID, available: int) -> None:
        model_cls = self._model_cls()
        account = (
            await self.session.execute(select(model_cls).where(model_cls.id == user_id))
        ).scalar_one_or_none()
        if account is not None:
            account.credit_balance = available

    async def get_or_init_policy(self) -> CreditPolicySettings:
        policy = (
            await self.session.execute(select(CreditPolicySettings).limit(1))
        ).scalar_one_or_none()
        if policy is not None:
            return policy
        policy = CreditPolicySettings(
            default_session_duration_minutes=30,
            teach_credits_per_session=10,
            learn_credits_per_session=10,
            starter_credits=10,
        )
        self.session.add(policy)
        await self.session.flush()
        return policy

    async def get_policy_public(self) -> CreditPolicyPublic:
        policy = await self.get_or_init_policy()
        await self.session.commit()
        return CreditPolicyPublic.model_validate(policy)

    async def update_policy(
        self, admin_user: Profile | User, payload: CreditPolicyUpdate
    ) -> CreditPolicyPublic:
        policy = await self.get_or_init_policy()
        if payload.default_session_duration_minutes is not None:
            policy.default_session_duration_minutes = payload.default_session_duration_minutes
        if payload.teach_credits_per_session is not None:
            policy.teach_credits_per_session = payload.teach_credits_per_session
        if payload.learn_credits_per_session is not None:
            policy.learn_credits_per_session = payload.learn_credits_per_session
        if payload.starter_credits is not None:
            policy.starter_credits = payload.starter_credits
        policy.updated_by = admin_user.id
        await self.repo.add_audit(
            entity_type="credit_policy",
            entity_id=policy.id,
            actor_id=admin_user.id,
            action="updated",
            from_status=None,
            to_status="active",
            metadata={
                "teach_credits": policy.teach_credits_per_session,
                "learn_credits": policy.learn_credits_per_session,
                "duration_minutes": policy.default_session_duration_minutes,
            },
        )
        await self.session.commit()
        await self.session.refresh(policy)
        return CreditPolicyPublic.model_validate(policy)

    async def ensure_wallet(
        self, user_id: uuid.UUID, *, lock: bool = False
    ) -> CreditWallet:
        """Fetch or provision wallet, optionally locking row with SELECT ... FOR UPDATE."""
        stmt = select(CreditWallet).where(CreditWallet.user_id == user_id)
        if lock:
            stmt = stmt.with_for_update()
        wallet = (await self.session.execute(stmt)).scalar_one_or_none()
        if wallet is not None:
            return wallet

        policy = await self.get_or_init_policy()
        initial_credits = policy.starter_credits
        model_cls = self._model_cls()
        account = (
            await self.session.execute(select(model_cls).where(model_cls.id == user_id))
        ).scalar_one_or_none()
        if account is not None and account.credit_balance >= 0:
            initial_credits = account.credit_balance

        wallet = CreditWallet(
            user_id=user_id,
            available_balance=initial_credits,
            held_balance=0,
            total_earned=0,
            total_spent=0,
        )
        self.session.add(wallet)
        try:
            await self.session.flush()
        except IntegrityError:
            await self.session.rollback()
            retry_stmt = select(CreditWallet).where(CreditWallet.user_id == user_id)
            if lock:
                retry_stmt = retry_stmt.with_for_update()
            existing = (await self.session.execute(retry_stmt)).scalar_one()
            return existing

        if initial_credits > 0:
            self.session.add(
                CreditLedgerTransaction(
                    wallet_id=wallet.id,
                    transaction_type="starter_grant",
                    amount=initial_credits,
                    balance_delta=initial_credits,
                    held_delta=0,
                    balance_after=wallet.available_balance,
                    held_after=wallet.held_balance,
                    status="completed",
                    description="Initial Growvia skill credit wallet allocation",
                    idempotency_key=f"starter:{user_id}",
                    actor_id=user_id,
                    completed_at=datetime.now(UTC),
                )
            )
            await self.session.flush()
        return wallet

    async def lock_wallets_ordered(
        self, user_id_a: uuid.UUID, user_id_b: uuid.UUID
    ) -> tuple[CreditWallet, CreditWallet]:
        """Ensure both wallets exist and lock in ascending UUID order to avoid deadlocks."""
        wa = await self.ensure_wallet(user_id_a, lock=False)
        wb = await self.ensure_wallet(user_id_b, lock=False)
        ordered = sorted([wa.id, wb.id])
        locked = (
            await self.session.execute(
                select(CreditWallet)
                .where(CreditWallet.id.in_(ordered))
                .order_by(CreditWallet.id.asc())
                .with_for_update()
            )
        ).scalars().all()
        by_user = {w.user_id: w for w in locked}
        return by_user[user_id_a], by_user[user_id_b]

    async def _find_hold(
        self,
        *,
        reference_session_id: uuid.UUID | None = None,
        reference_request_id: uuid.UUID | None = None,
    ) -> CreditLedgerTransaction | None:
        clauses = [CreditLedgerTransaction.transaction_type == "hold"]
        ref_clauses = []
        if reference_session_id is not None:
            ref_clauses.append(
                CreditLedgerTransaction.reference_session_id == reference_session_id
            )
        if reference_request_id is not None:
            ref_clauses.append(
                CreditLedgerTransaction.reference_request_id == reference_request_id
            )
        if not ref_clauses:
            return None
        stmt = select(CreditLedgerTransaction).where(*clauses, or_(*ref_clauses)).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def check_available_balance(self, user_id: uuid.UUID, required_amount: int) -> None:
        if required_amount <= 0:
            return
        wallet = await self.ensure_wallet(user_id, lock=False)
        if wallet.available_balance < required_amount:
            raise BadRequestError(
                f"Insufficient available credit balance ({wallet.available_balance} available, "
                f"{required_amount} required)."
            )

    async def place_hold(
        self,
        *,
        learner_id: uuid.UUID,
        amount: int,
        reference_session_id: uuid.UUID | None,
        reference_request_id: uuid.UUID | None,
        description: str,
        idempotency_key: str,
        actor_id: uuid.UUID,
    ) -> CreditLedgerTransaction | None:
        if amount <= 0:
            return None

        existing = (
            await self.session.execute(
                select(CreditLedgerTransaction).where(
                    CreditLedgerTransaction.idempotency_key == idempotency_key
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        wallet = await self.ensure_wallet(learner_id, lock=True)
        # Atomic conditional debit prevents race-condition double spending across SQLite & Postgres
        upd = await self.session.execute(
            update(CreditWallet)
            .where(
                CreditWallet.id == wallet.id,
                CreditWallet.available_balance >= amount,
            )
            .values(
                available_balance=CreditWallet.available_balance - amount,
                held_balance=CreditWallet.held_balance + amount,
            )
        )
        if (upd.rowcount or 0) == 0:
            raise BadRequestError(
                f"Insufficient available credit balance ({wallet.available_balance} available, "
                f"{amount} required for hold)."
            )
        await self.session.refresh(wallet)
        await self._sync_user_balance_cache(learner_id, wallet.available_balance)

        tx = CreditLedgerTransaction(
            wallet_id=wallet.id,
            transaction_type="hold",
            amount=amount,
            balance_delta=-amount,
            held_delta=amount,
            balance_after=wallet.available_balance,
            held_after=wallet.held_balance,
            reference_session_id=reference_session_id,
            reference_request_id=reference_request_id,
            status="pending",
            description=description,
            idempotency_key=idempotency_key,
            actor_id=actor_id,
        )
        self.session.add(tx)
        await self.session.flush()
        return tx

    async def attach_session_to_request_hold(
        self, *, request_id: uuid.UUID, session_id: uuid.UUID
    ) -> None:
        hold = await self._find_hold(reference_request_id=request_id)
        if hold is not None and hold.reference_session_id is None:
            hold.reference_session_id = session_id

    async def release_hold(
        self,
        *,
        learner_id: uuid.UUID,
        reference_session_id: uuid.UUID | None,
        reference_request_id: uuid.UUID | None,
        description: str,
        idempotency_key: str,
        actor_id: uuid.UUID,
    ) -> CreditLedgerTransaction | None:
        existing = (
            await self.session.execute(
                select(CreditLedgerTransaction).where(
                    CreditLedgerTransaction.idempotency_key == idempotency_key
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        hold = await self._find_hold(
            reference_session_id=reference_session_id,
            reference_request_id=reference_request_id,
        )
        if hold is None or hold.status != "pending":
            return None

        wallet = await self.ensure_wallet(learner_id, lock=True)
        release_amt = min(hold.amount, wallet.held_balance)
        if release_amt <= 0:
            return None

        wallet.held_balance -= release_amt
        wallet.available_balance += release_amt
        hold.status = "released"
        hold.completed_at = datetime.now(UTC)
        await self._sync_user_balance_cache(learner_id, wallet.available_balance)

        tx = CreditLedgerTransaction(
            wallet_id=wallet.id,
            transaction_type="hold_release",
            amount=release_amt,
            balance_delta=release_amt,
            held_delta=-release_amt,
            balance_after=wallet.available_balance,
            held_after=wallet.held_balance,
            reference_session_id=hold.reference_session_id or reference_session_id,
            reference_request_id=hold.reference_request_id or reference_request_id,
            status="completed",
            description=description,
            idempotency_key=idempotency_key,
            actor_id=actor_id,
            completed_at=datetime.now(UTC),
        )
        self.session.add(tx)
        await self.repo.add_notification(
            user_id=learner_id,
            event_type="credit_transaction",
            title="Held credits released",
            body=f"{release_amt} held credit(s) were returned to your wallet.",
            entity_type="credit_wallet",
            entity_id=wallet.id,
        )
        await self.session.flush()
        return tx

    async def settle_hold(
        self,
        *,
        learner_id: uuid.UUID,
        mentor_id: uuid.UUID,
        earn_amount: int,
        reference_session_id: uuid.UUID | None,
        reference_request_id: uuid.UUID | None,
        description: str,
        idempotency_key: str,
        actor_id: uuid.UUID,
    ) -> tuple[CreditLedgerTransaction, CreditLedgerTransaction] | None:
        debit_key = f"{idempotency_key}:debit"
        credit_key = f"{idempotency_key}:credit"

        existing_debit = (
            await self.session.execute(
                select(CreditLedgerTransaction).where(
                    CreditLedgerTransaction.idempotency_key == debit_key
                )
            )
        ).scalar_one_or_none()
        if existing_debit is not None:
            raise ConflictError("This transaction has already been settled.")

        hold = await self._find_hold(
            reference_session_id=reference_session_id,
            reference_request_id=reference_request_id,
        )
        if hold is None:
            return None
        if hold.status == "frozen":
            raise ConflictError("Credit settlement is frozen while dispute is under review.")
        if hold.status != "pending":
            raise ConflictError(f"Hold cannot be settled in status '{hold.status}'.")

        learner_wallet, mentor_wallet = await self.lock_wallets_ordered(learner_id, mentor_id)
        spend_amt = hold.amount
        if learner_wallet.held_balance < spend_amt:
            raise BadRequestError("Held balance mismatch prevented settlement.")

        now = datetime.now(UTC)
        hold.status = "completed"
        hold.completed_at = now

        learner_wallet.held_balance -= spend_amt
        learner_wallet.total_spent += spend_amt
        mentor_wallet.available_balance += earn_amount
        mentor_wallet.total_earned += earn_amount

        await self._sync_user_balance_cache(learner_id, learner_wallet.available_balance)
        await self._sync_user_balance_cache(mentor_id, mentor_wallet.available_balance)

        debit_tx = CreditLedgerTransaction(
            wallet_id=learner_wallet.id,
            counterpart_wallet_id=mentor_wallet.id,
            transaction_type="settlement_debit",
            amount=spend_amt,
            balance_delta=0,
            held_delta=-spend_amt,
            balance_after=learner_wallet.available_balance,
            held_after=learner_wallet.held_balance,
            reference_session_id=hold.reference_session_id or reference_session_id,
            reference_request_id=hold.reference_request_id or reference_request_id,
            status="completed",
            description=description,
            idempotency_key=debit_key,
            actor_id=actor_id,
            completed_at=now,
        )
        credit_tx = CreditLedgerTransaction(
            wallet_id=mentor_wallet.id,
            counterpart_wallet_id=learner_wallet.id,
            transaction_type="settlement_credit",
            amount=earn_amount,
            balance_delta=earn_amount,
            held_delta=0,
            balance_after=mentor_wallet.available_balance,
            held_after=mentor_wallet.held_balance,
            reference_session_id=hold.reference_session_id or reference_session_id,
            reference_request_id=hold.reference_request_id or reference_request_id,
            status="completed",
            description=description,
            idempotency_key=credit_key,
            actor_id=actor_id,
            completed_at=now,
        )
        self.session.add_all([debit_tx, credit_tx])

        await self.repo.add_notification(
            user_id=learner_id,
            event_type="credit_transaction",
            title="Session credits settled",
            body=f"{spend_amt} held credit(s) spent for completed session: {description}.",
            entity_type="credit_wallet",
            entity_id=learner_wallet.id,
        )
        await self.repo.add_notification(
            user_id=mentor_id,
            event_type="credit_transaction",
            title="Session credits earned",
            body=f"You earned {earn_amount} credit(s) for teaching: {description}.",
            entity_type="credit_wallet",
            entity_id=mentor_wallet.id,
        )
        await self.session.flush()
        return debit_tx, credit_tx

    async def freeze_for_dispute(
        self,
        *,
        learner_id: uuid.UUID,
        against_user_id: uuid.UUID,
        opened_by: uuid.UUID,
        reference_session_id: uuid.UUID | None,
        reference_request_id: uuid.UUID | None,
        reason: str,
    ) -> SessionDispute:
        hold = await self._find_hold(
            reference_session_id=reference_session_id,
            reference_request_id=reference_request_id,
        )
        if hold is not None and hold.status == "pending":
            hold.status = "frozen"
            wallet = await self.ensure_wallet(learner_id, lock=True)
            freeze_key = f"freeze:{hold.id}"
            existing_freeze = (
                await self.session.execute(
                    select(CreditLedgerTransaction).where(
                        CreditLedgerTransaction.idempotency_key == freeze_key
                    )
                )
            ).scalar_one_or_none()
            if existing_freeze is None:
                self.session.add(
                    CreditLedgerTransaction(
                        wallet_id=wallet.id,
                        transaction_type="dispute_freeze",
                        amount=hold.amount,
                        balance_delta=0,
                        held_delta=0,
                        balance_after=wallet.available_balance,
                        held_after=wallet.held_balance,
                        reference_session_id=hold.reference_session_id or reference_session_id,
                        reference_request_id=hold.reference_request_id or reference_request_id,
                        status="frozen",
                        description="Settlement frozen pending moderator dispute review",
                        reason=reason,
                        idempotency_key=freeze_key,
                        actor_id=opened_by,
                    )
                )

        dispute = SessionDispute(
            session_id=reference_session_id,
            learning_request_id=reference_request_id,
            opened_by=opened_by,
            against_user_id=against_user_id,
            reason=reason,
            status="open",
        )
        self.session.add(dispute)
        await self.session.flush()
        return dispute

    async def get_my_wallet(self, user_id: uuid.UUID) -> CreditWalletPublic:
        wallet = await self.ensure_wallet(user_id, lock=False)
        pending_count = int(
            (
                await self.session.execute(
                    select(func.count(CreditLedgerTransaction.id)).where(
                        CreditLedgerTransaction.wallet_id == wallet.id,
                        CreditLedgerTransaction.status.in_(("pending", "frozen")),
                    )
                )
            ).scalar_one()
        )
        await self.session.commit()
        return CreditWalletPublic(
            id=wallet.id,
            user_id=wallet.user_id,
            available_balance=wallet.available_balance,
            held_balance=wallet.held_balance,
            total_earned=wallet.total_earned,
            total_spent=wallet.total_spent,
            pending_transactions_count=pending_count,
            created_at=wallet.created_at,
            updated_at=wallet.updated_at,
        )

    async def list_my_transactions(
        self,
        user_id: uuid.UUID,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[CreditLedgerTransactionPublic]:
        wallet = await self.ensure_wallet(user_id, lock=False)
        await self.session.commit()
        base = select(CreditLedgerTransaction).where(
            CreditLedgerTransaction.wallet_id == wallet.id
        )
        if status and status != "all":
            base = base.where(CreditLedgerTransaction.status == status)
        total = int(
            (await self.session.execute(select(func.count()).select_from(base.subquery())))
            .scalar_one()
        )
        rows = list(
            (
                await self.session.execute(
                    base.order_by(CreditLedgerTransaction.created_at.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        return PaginatedResponse[CreditLedgerTransactionPublic](
            items=[CreditLedgerTransactionPublic.model_validate(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def admin_list_ledger(
        self,
        *,
        page: int = 1,
        page_size: int = 30,
        flagged_unusual: bool = False,
    ) -> PaginatedResponse[CreditLedgerTransactionPublic]:
        base = select(CreditLedgerTransaction)
        if flagged_unusual:
            base = base.where(
                or_(
                    CreditLedgerTransaction.transaction_type.in_(
                        ("dispute_freeze", "admin_adjustment")
                    ),
                    CreditLedgerTransaction.status == "frozen",
                    CreditLedgerTransaction.amount >= 30,
                )
            )
        total = int(
            (await self.session.execute(select(func.count()).select_from(base.subquery())))
            .scalar_one()
        )
        rows = list(
            (
                await self.session.execute(
                    base.order_by(CreditLedgerTransaction.created_at.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        return PaginatedResponse[CreditLedgerTransactionPublic](
            items=[CreditLedgerTransactionPublic.model_validate(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def admin_adjust_wallet(
        self, admin_user: Profile | User, payload: AdminWalletAdjustmentCreate
    ) -> CreditLedgerTransactionPublic:
        if payload.delta == 0:
            raise BadRequestError("Adjustment delta cannot be zero.")

        idem_key = (
            payload.idempotency_key
            or f"admin_adj:{admin_user.id}:{payload.user_id}:{uuid.uuid4().hex}"
        )
        existing = (
            await self.session.execute(
                select(CreditLedgerTransaction).where(
                    CreditLedgerTransaction.idempotency_key == idem_key
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return CreditLedgerTransactionPublic.model_validate(existing)

        model_cls = self._model_cls()
        target = (
            await self.session.execute(select(model_cls).where(model_cls.id == payload.user_id))
        ).scalar_one_or_none()
        if target is None:
            raise NotFoundError("Target user not found.")

        wallet = await self.ensure_wallet(payload.user_id, lock=True)
        if wallet.available_balance + payload.delta < 0:
            raise BadRequestError("Adjustment would make available credit balance negative.")

        wallet.available_balance += payload.delta
        await self._sync_user_balance_cache(payload.user_id, wallet.available_balance)

        tx = CreditLedgerTransaction(
            wallet_id=wallet.id,
            transaction_type="admin_adjustment",
            amount=abs(payload.delta),
            balance_delta=payload.delta,
            held_delta=0,
            balance_after=wallet.available_balance,
            held_after=wallet.held_balance,
            status="completed",
            description=f"Administrative credit adjustment ({payload.delta:+d})",
            reason=payload.reason.strip(),
            idempotency_key=idem_key,
            actor_id=admin_user.id,
            completed_at=datetime.now(UTC),
        )
        self.session.add(tx)
        await self.repo.add_notification(
            user_id=payload.user_id,
            event_type="credit_transaction",
            title="Administrative credit adjustment",
            body=(
                f"Your wallet was adjusted by {payload.delta:+d} credits. "
                f"Reason: {payload.reason.strip()}"
            ),
            entity_type="credit_wallet",
            entity_id=wallet.id,
        )
        await self.repo.add_audit(
            entity_type="credit_wallet",
            entity_id=wallet.id,
            actor_id=admin_user.id,
            action="admin_adjusted",
            from_status=None,
            to_status="completed",
            metadata={
                "target_user_id": str(payload.user_id),
                "delta": payload.delta,
                "reason": payload.reason.strip(),
            },
        )
        await self.session.commit()
        await self.session.refresh(tx)
        return CreditLedgerTransactionPublic.model_validate(tx)

    async def issue_challenge_reward(
        self,
        *,
        student_id: uuid.UUID,
        amount: int,
        challenge_id: uuid.UUID,
        challenge_title: str,
        actor_id: uuid.UUID,
    ) -> CreditLedgerTransaction | None:
        """Atomically credit a student for a passed skill challenge (idempotent per challenge)."""
        if amount <= 0:
            return None
        idem_key = f"challenge:{challenge_id}:{student_id}"
        existing = (
            await self.session.execute(
                select(CreditLedgerTransaction).where(
                    CreditLedgerTransaction.idempotency_key == idem_key
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        wallet = await self.ensure_wallet(student_id, lock=True)
        wallet.available_balance += amount
        wallet.total_earned += amount
        await self._sync_user_balance_cache(student_id, wallet.available_balance)

        tx = CreditLedgerTransaction(
            wallet_id=wallet.id,
            transaction_type="challenge_reward",
            amount=amount,
            balance_delta=amount,
            held_delta=0,
            balance_after=wallet.available_balance,
            held_after=wallet.held_balance,
            status="completed",
            description=f"Skill challenge reward: {challenge_title}",
            idempotency_key=idem_key,
            actor_id=actor_id,
            completed_at=datetime.now(UTC),
        )
        self.session.add(tx)
        await self.repo.add_notification(
            user_id=student_id,
            event_type="credit_transaction",
            title="Skill challenge credits earned",
            body=f"You earned {amount} credit(s) for completing \"{challenge_title}\".",
            entity_type="credit_wallet",
            entity_id=wallet.id,
        )
        await self.session.flush()
        return tx

    async def list_disputes(self, *, status: str | None = None) -> list[SessionDisputePublic]:
        stmt = select(SessionDispute)
        if status and status != "all":
            stmt = stmt.where(SessionDispute.status == status)
        rows = (
            await self.session.execute(stmt.order_by(SessionDispute.created_at.desc()))
        ).scalars().all()
        user_ids = []
        for r in rows:
            user_ids.extend([r.opened_by, r.against_user_id])
        peers = await self.repo.get_peers_map(self._model_cls(), user_ids)
        return [
            SessionDisputePublic(
                id=r.id,
                session_id=r.session_id,
                learning_request_id=r.learning_request_id,
                opened_by=r.opened_by,
                against_user_id=r.against_user_id,
                opener=_to_peer(peers.get(r.opened_by)),
                against_user=_to_peer(peers.get(r.against_user_id)),
                reason=r.reason,
                status=r.status,
                resolution_note=r.resolution_note,
                resolved_by=r.resolved_by,
                resolved_at=r.resolved_at,
                created_at=r.created_at,
            )
            for r in rows
        ]

    async def resolve_dispute(
        self,
        admin_user: Profile | User,
        dispute_id: uuid.UUID,
        payload: SessionDisputeResolve,
    ) -> SessionDisputePublic:
        dispute = (
            await self.session.execute(
                select(SessionDispute).where(SessionDispute.id == dispute_id).with_for_update()
            )
        ).scalar_one_or_none()
        if dispute is None:
            raise NotFoundError("Dispute record not found.")
        if dispute.status not in ("open", "under_review"):
            raise ConflictError(f"Dispute has already been resolved ({dispute.status}).")

        hold = await self._find_hold(
            reference_session_id=dispute.session_id,
            reference_request_id=dispute.learning_request_id,
        )

        # Determine learner & mentor from linked SkillSession or LearningRequest
        learner_id: uuid.UUID | None = None
        mentor_id: uuid.UUID | None = None
        if dispute.session_id:
            sess = await self.session.get(SkillSession, dispute.session_id)
            if sess is not None:
                learner_id, mentor_id = sess.learner_id, sess.mentor_id
        if (learner_id is None or mentor_id is None) and dispute.learning_request_id:
            lr = await self.session.get(LearningRequest, dispute.learning_request_id)
            if lr is not None:
                learner_id, mentor_id = lr.requester_id, lr.mentor_id

        now = datetime.now(UTC)
        if hold is not None and hold.status in ("frozen", "pending") and learner_id and mentor_id:
            learner_w, mentor_w = await self.lock_wallets_ordered(learner_id, mentor_id)
            held_amt = min(hold.amount, learner_w.held_balance)

            if payload.outcome == "refund_learner":
                dispute.status = "resolved_refund_learner"
                if held_amt > 0:
                    learner_w.held_balance -= held_amt
                    learner_w.available_balance += held_amt
                    hold.status = "released"
                    hold.completed_at = now
                    await self._sync_user_balance_cache(learner_id, learner_w.available_balance)
                    self.session.add(
                        CreditLedgerTransaction(
                            wallet_id=learner_w.id,
                            transaction_type="dispute_refund",
                            amount=held_amt,
                            balance_delta=held_amt,
                            held_delta=-held_amt,
                            balance_after=learner_w.available_balance,
                            held_after=learner_w.held_balance,
                            reference_session_id=dispute.session_id,
                            reference_request_id=dispute.learning_request_id,
                            status="completed",
                            description="Dispute resolved: held credits refunded to learner",
                            reason=payload.resolution_note.strip(),
                            idempotency_key=f"dispute_res:{dispute.id}:refund",
                            actor_id=admin_user.id,
                            completed_at=now,
                        )
                    )
            elif payload.outcome == "release_to_mentor":
                dispute.status = "resolved_release_mentor"
                if held_amt > 0:
                    learner_w.held_balance -= held_amt
                    learner_w.total_spent += held_amt
                    mentor_w.available_balance += held_amt
                    mentor_w.total_earned += held_amt
                    hold.status = "completed"
                    hold.completed_at = now
                    await self._sync_user_balance_cache(learner_id, learner_w.available_balance)
                    await self._sync_user_balance_cache(mentor_id, mentor_w.available_balance)
                    self.session.add_all(
                        [
                            CreditLedgerTransaction(
                                wallet_id=learner_w.id,
                                counterpart_wallet_id=mentor_w.id,
                                transaction_type="settlement_debit",
                                amount=held_amt,
                                balance_delta=0,
                                held_delta=-held_amt,
                                balance_after=learner_w.available_balance,
                                held_after=learner_w.held_balance,
                                reference_session_id=dispute.session_id,
                                reference_request_id=dispute.learning_request_id,
                                status="completed",
                                description="Dispute resolved: credits released to mentor",
                                reason=payload.resolution_note.strip(),
                                idempotency_key=f"dispute_res:{dispute.id}:debit",
                                actor_id=admin_user.id,
                                completed_at=now,
                            ),
                            CreditLedgerTransaction(
                                wallet_id=mentor_w.id,
                                counterpart_wallet_id=learner_w.id,
                                transaction_type="dispute_payout",
                                amount=held_amt,
                                balance_delta=held_amt,
                                held_delta=0,
                                balance_after=mentor_w.available_balance,
                                held_after=mentor_w.held_balance,
                                reference_session_id=dispute.session_id,
                                reference_request_id=dispute.learning_request_id,
                                status="completed",
                                description="Dispute resolved: payout credited to mentor",
                                reason=payload.resolution_note.strip(),
                                idempotency_key=f"dispute_res:{dispute.id}:payout",
                                actor_id=admin_user.id,
                                completed_at=now,
                            ),
                        ]
                    )
            elif payload.outcome == "split":
                dispute.status = "resolved_split"
                refund_amt = held_amt // 2
                payout_amt = held_amt - refund_amt
                if held_amt > 0:
                    learner_w.held_balance -= held_amt
                    learner_w.available_balance += refund_amt
                    learner_w.total_spent += payout_amt
                    mentor_w.available_balance += payout_amt
                    mentor_w.total_earned += payout_amt
                    hold.status = "completed"
                    hold.completed_at = now
                    await self._sync_user_balance_cache(learner_id, learner_w.available_balance)
                    await self._sync_user_balance_cache(mentor_id, mentor_w.available_balance)
                    if refund_amt > 0:
                        self.session.add(
                            CreditLedgerTransaction(
                                wallet_id=learner_w.id,
                                transaction_type="dispute_refund",
                                amount=refund_amt,
                                balance_delta=refund_amt,
                                held_delta=-held_amt,
                                balance_after=learner_w.available_balance,
                                held_after=learner_w.held_balance,
                                reference_session_id=dispute.session_id,
                                reference_request_id=dispute.learning_request_id,
                                status="completed",
                                description="Dispute resolved (50/50 split): partial refund",
                                reason=payload.resolution_note.strip(),
                                idempotency_key=f"dispute_res:{dispute.id}:split_refund",
                                actor_id=admin_user.id,
                                completed_at=now,
                            )
                        )
                    if payout_amt > 0:
                        self.session.add(
                            CreditLedgerTransaction(
                                wallet_id=mentor_w.id,
                                counterpart_wallet_id=learner_w.id,
                                transaction_type="dispute_payout",
                                amount=payout_amt,
                                balance_delta=payout_amt,
                                held_delta=0,
                                balance_after=mentor_w.available_balance,
                                held_after=mentor_w.held_balance,
                                reference_session_id=dispute.session_id,
                                reference_request_id=dispute.learning_request_id,
                                status="completed",
                                description="Dispute resolved (50/50 split): partial payout",
                                reason=payload.resolution_note.strip(),
                                idempotency_key=f"dispute_res:{dispute.id}:split_payout",
                                actor_id=admin_user.id,
                                completed_at=now,
                            )
                        )
            else:
                dispute.status = "dismissed"
                if hold.status == "frozen":
                    hold.status = "pending"
        else:
            dispute.status = (
                "dismissed"
                if payload.outcome == "dismiss"
                else f"resolved_{payload.outcome}"
            )

        dispute.resolution_note = payload.resolution_note.strip()
        dispute.resolved_by = admin_user.id
        dispute.resolved_at = now

        for uid in {dispute.opened_by, dispute.against_user_id}:
            await self.repo.add_notification(
                user_id=uid,
                event_type="admin_alert",
                title="Session dispute resolved",
                body=f"Moderator outcome ({dispute.status}): {dispute.resolution_note}",
                entity_type="session_dispute",
                entity_id=dispute.id,
            )
        await self.repo.add_audit(
            entity_type="session_dispute",
            entity_id=dispute.id,
            actor_id=admin_user.id,
            action="resolved",
            from_status="open",
            to_status=dispute.status,
            metadata={
                "outcome": payload.outcome,
                "resolution_note": dispute.resolution_note,
            },
        )

        await self.session.commit()
        await self.session.refresh(dispute)
        peers = await self.repo.get_peers_map(
            self._model_cls(), [dispute.opened_by, dispute.against_user_id]
        )
        return SessionDisputePublic(
            id=dispute.id,
            session_id=dispute.session_id,
            learning_request_id=dispute.learning_request_id,
            opened_by=dispute.opened_by,
            against_user_id=dispute.against_user_id,
            opener=_to_peer(peers.get(dispute.opened_by)),
            against_user=_to_peer(peers.get(dispute.against_user_id)),
            reason=dispute.reason,
            status=dispute.status,
            resolution_note=dispute.resolution_note,
            resolved_by=dispute.resolved_by,
            resolved_at=dispute.resolved_at,
            created_at=dispute.created_at,
        )
