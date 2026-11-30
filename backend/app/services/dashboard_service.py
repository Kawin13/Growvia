"""Phase 10 Daily Engagement Dashboard service aggregating genuine DB activity."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.challenges import ChallengeSubmission
from app.models.profile import Profile
from app.models.user import User
from app.repositories.request_repository import RequestRepository
from app.repositories.skill_repository import SkillRepository
from app.schemas.challenges import DailyActivityEntry, DailyDashboardResponse
from app.services.challenge_service import ChallengeService
from app.services.discovery_service import DiscoveryService
from app.services.messaging_service import MessagingService
from app.services.request_service import RequestService
from app.services.session_service import SessionService
from app.services.wallet_service import WalletService


class DashboardService:
    """Assembles real student data for the daily dashboard without artificial streaks."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_daily_dashboard(self, actor: Profile | User) -> DailyDashboardResponse:
        wallet = await WalletService(self.session).get_my_wallet(actor.id)
        tx_page = await WalletService(self.session).list_my_transactions(
            actor.id, page=1, page_size=5
        )

        req_svc = RequestService(self.session)
        skills_repo = SkillRepository(self.session)
        my_skills = await skills_repo.list_user_skills(actor.id)
        teach_skill_ids = {s.skill_id for s in my_skills if s.direction == "teach"}

        qh_page = await req_svc.browse_quick_help(
            viewer=actor, scope="all", status="open", page=1, page_size=12
        )
        matching_qh = [
            item
            for item in qh_page.items
            if item.requester_id != actor.id
            and (not teach_skill_ids or item.skill_id in teach_skill_ids)
        ][:5]
        if not matching_qh:
            matching_qh = [item for item in qh_page.items if item.requester_id != actor.id][:5]

        incoming_lr = await req_svc.list_learning_requests(
            actor, box="incoming", status="pending", page=1, page_size=5
        )

        suggested = await DiscoveryService(self.session).discover_students(
            viewer=actor, mode="matches", page=1, page_size=4
        )

        sessions_page = await SessionService(self.session).list_sessions(
            actor, page=1, page_size=10
        )
        pending_sessions = [
            s
            for s in sessions_page.items
            if s.status in ("requested", "scheduled", "confirmed")
        ][:5]

        conversations = await MessagingService(self.session).list_conversations(actor)
        unread_messages_count = sum(c.unread_count for c in conversations)

        _, _, unread_notifications_count = await RequestRepository(
            self.session
        ).list_notifications(user_id=actor.id, page=1, page_size=1)

        available_challenges = await ChallengeService(self.session).list_available_challenges(
            actor
        )

        sub_rows = list(
            (
                await self.session.execute(
                    select(ChallengeSubmission)
                    .where(ChallengeSubmission.student_id == actor.id)
                    .order_by(ChallengeSubmission.created_at.desc())
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )

        activity: list[DailyActivityEntry] = []
        for tx in tx_page.items:
            activity.append(
                DailyActivityEntry(
                    id=f"tx-{tx.id}",
                    kind="credit",
                    title=tx.description,
                    detail=f"{tx.balance_delta:+d} credits · {tx.status}",
                    created_at=tx.created_at,
                )
            )
        for sess in sessions_page.items[:5]:
            activity.append(
                DailyActivityEntry(
                    id=f"sess-{sess.id}",
                    kind="session",
                    title=sess.title or "Peer Learning Session",
                    detail=f"Status: {sess.status}",
                    created_at=sess.updated_at,
                )
            )
        for sub in sub_rows:
            title = sub.challenge.title if sub.challenge else "Skill Challenge"
            activity.append(
                DailyActivityEntry(
                    id=f"ch-{sub.id}",
                    kind="challenge",
                    title=f"Challenge: {title}",
                    detail=f"Result: {sub.status.replace('_', ' ')}",
                    created_at=sub.created_at,
                )
            )

        activity.sort(key=lambda item: item.created_at, reverse=True)

        return DailyDashboardResponse(
            credit_balance=wallet.available_balance,
            held_balance=wallet.held_balance,
            unread_messages_count=unread_messages_count,
            unread_notifications_count=unread_notifications_count,
            relevant_quick_help=matching_qh,
            incoming_learning_requests=incoming_lr.items,
            suggested_students=suggested.items,
            pending_sessions=pending_sessions,
            recent_conversations=conversations[:4],
            available_challenges=available_challenges[:6],
            recent_transactions=tx_page.items,
            recent_activity=activity[:10],
        )
