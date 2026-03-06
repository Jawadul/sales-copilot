from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.models.signal import Signal

router = APIRouter(prefix="/signals", tags=["signals"])


@router.get("")
async def list_signals(limit: int = 50, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Signal).order_by(Signal.created_at.desc()).limit(limit))
    return [{"id": str(s.id), "type": s.type.value, "title": s.title, "summary": s.summary,
             "account_id": str(s.account_id), "url": s.url, "created_at": str(s.created_at)}
            for s in result.scalars().all()]
