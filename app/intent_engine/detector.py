from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.signal import Signal, SignalType
from app.models.intent import IntentEvent


async def detect_hiring_spike(
    account_id: str, db: AsyncSession, threshold: int = 5
) -> dict | None:
    """Detect unusual hiring activity. Returns spike info or None."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    result = await db.execute(
        select(Signal).where(
            Signal.account_id == account_id,
            Signal.type == SignalType.hiring,
            Signal.created_at >= cutoff,
        )
    )
    signals = result.scalars().all()

    if len(signals) < threshold:
        return None

    titles = []
    for s in signals:
        if s.raw_data and "title" in s.raw_data:
            titles.append(s.raw_data["title"])
        elif s.title:
            titles.append(s.title)

    # Persist as intent event
    event = IntentEvent(
        account_id=account_id,
        event_type="hiring_spike",
        severity="high",
        title=f"Hiring spike detected: {len(signals)} postings in 30 days",
        detail=f"Roles: {', '.join(titles[:10])}",
        raw_data={"count": len(signals), "titles": titles[:20], "threshold": threshold},
    )
    db.add(event)
    await db.commit()

    return {"spike_detected": True, "count": len(signals), "titles": titles[:20]}


async def detect_intent_momentum(
    account_id: str, db: AsyncSession, days: int = 30
) -> dict:
    """Detect signal momentum over time period."""
    now = datetime.now(timezone.utc)
    midpoint = now - timedelta(days=days // 2)
    start = now - timedelta(days=days)

    recent_result = await db.execute(
        select(func.count()).select_from(Signal).where(
            Signal.account_id == account_id, Signal.created_at >= midpoint
        )
    )
    recent_count = recent_result.scalar() or 0

    prior_result = await db.execute(
        select(func.count()).select_from(Signal).where(
            Signal.account_id == account_id,
            Signal.created_at >= start,
            Signal.created_at < midpoint,
        )
    )
    prior_count = prior_result.scalar() or 0

    if prior_count == 0:
        momentum = 1.0 if recent_count > 0 else 0.0
    else:
        momentum = (recent_count - prior_count) / prior_count

    direction = "accelerating" if momentum > 0.1 else "decelerating" if momentum < -0.1 else "stable"

    return {
        "momentum": round(momentum, 4),
        "direction": direction,
        "recent_count": recent_count,
        "prior_count": prior_count,
        "window_days": days,
    }


async def detect_buying_pattern(account_id: str, db: AsyncSession) -> list[IntentEvent]:
    """Detect buying patterns (expansion, transformation, active evaluation)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=60)
    result = await db.execute(
        select(Signal).where(
            Signal.account_id == account_id, Signal.created_at >= cutoff
        ).order_by(Signal.created_at.desc())
    )
    signals = result.scalars().all()

    events: list[IntentEvent] = []
    type_counts: dict[str, int] = {}
    for s in signals:
        type_counts[s.type.value] = type_counts.get(s.type.value, 0) + 1

    # Expansion mode: lots of hiring + funding
    hiring = type_counts.get("hiring", 0)
    funding = type_counts.get("funding", 0)
    if hiring >= 3 and funding >= 1:
        event = IntentEvent(
            account_id=account_id,
            event_type="expansion_mode",
            severity="high",
            title="Account in expansion mode",
            detail=f"Detected {hiring} hiring signals and {funding} funding signals in 60 days",
            raw_data={"hiring_count": hiring, "funding_count": funding},
        )
        db.add(event)
        events.append(event)

    # Transformation: tech stack + leadership changes
    tech = type_counts.get("tech_stack_change", 0)
    leadership = type_counts.get("leadership_change", 0)
    if tech >= 2 and leadership >= 1:
        event = IntentEvent(
            account_id=account_id,
            event_type="transformation",
            severity="high",
            title="Account undergoing transformation",
            detail=f"Detected {tech} tech stack changes and {leadership} leadership changes",
            raw_data={"tech_count": tech, "leadership_count": leadership},
        )
        db.add(event)
        events.append(event)

    # Active evaluation: buying intent + procurement signals
    buying = type_counts.get("buying_intent", 0)
    procurement = type_counts.get("procurement", 0)
    if buying >= 2 or procurement >= 1:
        event = IntentEvent(
            account_id=account_id,
            event_type="active_evaluation",
            severity="critical",
            title="Account actively evaluating solutions",
            detail=f"Detected {buying} buying intent and {procurement} procurement signals",
            raw_data={"buying_count": buying, "procurement_count": procurement},
        )
        db.add(event)
        events.append(event)

    if events:
        await db.commit()
    return events
