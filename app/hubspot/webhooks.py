from __future__ import annotations
import hashlib
import hmac
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.event import Event, EventSource, EventType


def verify_signature(payload: bytes, signature: str) -> bool:
    expected = hmac.new(settings.HUBSPOT_WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


EVENT_TYPE_MAP = {
    "deal.propertyChange": EventType.deal_stage_changed,
    "contact.creation": EventType.custom,
    "contact.propertyChange": EventType.custom,
    "deal.creation": EventType.custom,
}


async def process_webhook_events(events: list[dict[str, Any]], db: AsyncSession) -> int:
    """Process HubSpot webhook events and store them."""
    created = 0
    for evt in events:
        event_type = EVENT_TYPE_MAP.get(evt.get("subscriptionType", ""), EventType.custom)
        event = Event(
            source=EventSource.hubspot,
            type=event_type,
            timestamp=datetime.fromtimestamp(evt.get("occurredAt", 0) / 1000, tz=timezone.utc),
            metadata_={
                "hubspot_event_id": evt.get("eventId"),
                "subscription_type": evt.get("subscriptionType"),
                "object_id": evt.get("objectId"),
                "property_name": evt.get("propertyName"),
                "property_value": evt.get("propertyValue"),
            },
        )
        db.add(event)
        created += 1
    await db.commit()
    return created
