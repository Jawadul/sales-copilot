from fastapi import APIRouter, Depends
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.api.schemas.event import EventIngest
from app.models.event import Event, EventSource, EventType

router = APIRouter(prefix="/events", tags=["events"])


@router.post("/ingest")
async def ingest_event(body: EventIngest, db: AsyncSession = Depends(get_session)):
    event = Event(
        source=EventSource(body.source),
        type=EventType(body.type),
        timestamp=body.timestamp or datetime.now(timezone.utc),
        account_id=body.account_id,
        person_id=body.person_id,
        deal_id=body.deal_id,
        experiment_id=body.experiment_id,
        variant_id=body.variant_id,
        metadata_=body.metadata or {},
    )
    db.add(event)
    await db.commit()
    return {"id": str(event.id), "status": "ingested"}
