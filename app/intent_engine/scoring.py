from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.signal import Signal, SignalType
from app.models.intent import AccountIntentScore, IntentTier

INTENT_WEIGHTS: dict[str, float] = {
    "hiring": 0.30,
    "funding": 0.20,
    "tech_stack": 0.15,
    "leadership": 0.15,
    "engagement": 0.10,
    "competitor_displacement": 0.10,
}

_SIGNAL_TYPE_TO_COMPONENT: dict[SignalType, str] = {
    SignalType.hiring: "hiring",
    SignalType.funding: "funding",
    SignalType.tech_stack_change: "tech_stack",
    SignalType.leadership_change: "leadership",
    SignalType.community_activity: "engagement",
    SignalType.testimonial: "competitor_displacement",
    SignalType.buying_intent: "engagement",
}


def _recency_decay(created_at: datetime, now: datetime, half_life_days: float = 30.0) -> float:
    """Exponential decay based on signal age."""
    # Normalize both to aware or both to naive
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    age_days = (now - created_at).total_seconds() / 86400
    return math.exp(-0.693 * age_days / half_life_days)


async def compute_component_scores(
    account_id: str, db: AsyncSession, lookback_days: int = 90
) -> dict[str, float]:
    """Query signals by type, apply recency decay, normalize 0-1."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    result = await db.execute(
        select(Signal).where(Signal.account_id == account_id, Signal.created_at >= cutoff)
    )
    signals = result.scalars().all()

    now = datetime.now(timezone.utc)
    raw_scores: dict[str, float] = {k: 0.0 for k in INTENT_WEIGHTS}

    for signal in signals:
        component = _SIGNAL_TYPE_TO_COMPONENT.get(signal.type)
        if component and component in raw_scores:
            decay = _recency_decay(signal.created_at, now)
            relevance = signal.relevance_score or 0.5
            raw_scores[component] += decay * relevance

    # Normalize each component to 0-1 (cap at 1.0)
    return {k: min(v, 1.0) for k, v in raw_scores.items()}


async def compute_momentum(
    account_id: str, db: AsyncSession, window_days: int = 14
) -> float:
    """Signal velocity: recent window vs prior window."""
    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(days=window_days)
    prior_cutoff = recent_cutoff - timedelta(days=window_days)

    recent_result = await db.execute(
        select(func.count()).select_from(Signal).where(
            Signal.account_id == account_id, Signal.created_at >= recent_cutoff
        )
    )
    recent_count = recent_result.scalar() or 0

    prior_result = await db.execute(
        select(func.count()).select_from(Signal).where(
            Signal.account_id == account_id,
            Signal.created_at >= prior_cutoff,
            Signal.created_at < recent_cutoff,
        )
    )
    prior_count = prior_result.scalar() or 0

    if prior_count == 0:
        return 1.0 if recent_count > 0 else 0.0
    return (recent_count - prior_count) / prior_count


def _score_to_tier(score: float) -> IntentTier:
    if score >= 0.70:
        return IntentTier.hot
    if score >= 0.40:
        return IntentTier.warm
    return IntentTier.cold


async def compute_intent_score(account_id: str, db: AsyncSession) -> AccountIntentScore:
    """Compute weighted intent score, persist, and return."""
    components = await compute_component_scores(account_id, db)
    momentum = await compute_momentum(account_id, db)

    weighted_score = sum(
        components.get(component, 0.0) * weight
        for component, weight in INTENT_WEIGHTS.items()
    )
    # Boost by momentum (up to 20%)
    weighted_score = min(weighted_score * (1 + 0.2 * max(momentum, 0)), 1.0)

    tier = _score_to_tier(weighted_score)
    now = datetime.now(timezone.utc)

    # Count signals in lookback
    cutoff = now - timedelta(days=90)
    count_result = await db.execute(
        select(func.count()).select_from(Signal).where(
            Signal.account_id == account_id, Signal.created_at >= cutoff
        )
    )
    signal_count = count_result.scalar() or 0

    intent_score = AccountIntentScore(
        account_id=account_id,
        score=round(weighted_score, 4),
        tier=tier,
        components=components,
        signal_count=signal_count,
        momentum=round(momentum, 4),
        computed_at=now,
    )
    db.add(intent_score)
    await db.commit()
    await db.refresh(intent_score)
    return intent_score
