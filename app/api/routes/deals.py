from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.api.schemas.deal import DealOut, DealStageHistoryOut
from app.models.deal import Deal, DealStageHistory

router = APIRouter(prefix="/deals", tags=["deals"])


@router.get("", response_model=list[DealOut])
async def list_deals(limit: int = 50, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Deal).limit(limit))
    return [DealOut.model_validate(d) for d in result.scalars().all()]


@router.get("/{deal_id}", response_model=DealOut)
async def get_deal(deal_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Deal).where(Deal.id == deal_id))
    deal = result.scalar_one_or_none()
    if not deal:
        raise HTTPException(404, "Deal not found")
    return DealOut.model_validate(deal)


@router.get("/{deal_id}/history", response_model=list[DealStageHistoryOut])
async def get_deal_history(deal_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(
        select(DealStageHistory).where(DealStageHistory.deal_id == deal_id)
        .order_by(DealStageHistory.changed_at.desc())
    )
    return [DealStageHistoryOut.model_validate(h) for h in result.scalars().all()]
