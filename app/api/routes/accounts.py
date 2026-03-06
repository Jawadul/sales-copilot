from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.api.schemas.account import AccountOut
from app.models.account import Account
from app.models.signal import Signal

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountOut])
async def list_accounts(limit: int = 50, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Account).limit(limit))
    return [AccountOut.model_validate(a) for a in result.scalars().all()]


@router.get("/{account_id}", response_model=AccountOut)
async def get_account(account_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        from fastapi import HTTPException
        raise HTTPException(404, "Account not found")
    return AccountOut.model_validate(account)


@router.get("/{account_id}/signals")
async def get_account_signals(account_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(
        select(Signal).where(Signal.account_id == account_id).order_by(Signal.created_at.desc()).limit(20)
    )
    signals = result.scalars().all()
    return [{"id": str(s.id), "type": s.type.value, "title": s.title, "summary": s.summary,
             "url": s.url, "created_at": str(s.created_at)} for s in signals]
