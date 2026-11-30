"""Student Credit Wallet, Transaction Ledger & Credit Policy endpoints."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.wallet import (
    CreditLedgerTransactionPublic,
    CreditPolicyPublic,
    CreditWalletPublic,
)
from app.services.wallet_service import WalletService

router = APIRouter(prefix="/wallet", tags=["Credit Wallet & Ledger"])


@router.get(
    "/me",
    response_model=CreditWalletPublic,
    summary="Get authenticated student's skill credit wallet summary",
)
async def get_my_wallet(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CreditWalletPublic:
    return await WalletService(db).get_my_wallet(current_user.id)


@router.get(
    "/me/transactions",
    response_model=PaginatedResponse[CreditLedgerTransactionPublic],
    summary="List paginated ledger transaction history for authenticated student",
)
async def list_my_transactions(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: Literal["all", "pending", "completed", "released", "frozen"] = Query(
        default="all", alias="status"
    ),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=50),
) -> PaginatedResponse[CreditLedgerTransactionPublic]:
    return await WalletService(db).list_my_transactions(
        current_user.id,
        status=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/policy",
    response_model=CreditPolicyPublic,
    summary="Get current platform skill credit policy (non-monetary points)",
)
async def get_credit_policy(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CreditPolicyPublic:
    return await WalletService(db).get_policy_public()
