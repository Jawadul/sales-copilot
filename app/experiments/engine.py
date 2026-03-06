from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment import Experiment, Variant, Assignment, ExperimentStatus
from app.models.event import Event, MetricsRollup, EventType


def _deterministic_hash(key: str, num_variants: int) -> int:
    """Deterministic assignment using consistent hashing."""
    h = hashlib.sha256(key.encode()).hexdigest()
    return int(h, 16) % num_variants


async def assign_variant(
    experiment_id: str,
    account_id: str | None = None,
    person_id: str | None = None,
    deal_id: str | None = None,
    persona: str | None = None,
    domain: str | None = None,
    db: AsyncSession | None = None,
) -> Assignment | None:
    """Assign an entity to an experiment variant deterministically."""
    if not db:
        return None

    experiment = (await db.execute(
        select(Experiment).where(Experiment.id == experiment_id)
    )).scalar_one_or_none()
    if not experiment or experiment.status != ExperimentStatus.running:
        return None

    variants = (await db.execute(
        select(Variant).where(Variant.experiment_id == experiment_id)
    )).scalars().all()
    if not variants:
        return None

    # Build assignment key for deterministic hashing
    # Uses domain+persona+week for consistency
    now = datetime.now(timezone.utc)
    week_key = f"{now.isocalendar()[0]}-W{now.isocalendar()[1]}"
    assignment_key = f"{domain or ''}:{persona or ''}:{week_key}:{experiment_id}"

    # Check for existing assignment
    existing = (await db.execute(
        select(Assignment).where(
            Assignment.experiment_id == experiment_id,
            Assignment.assignment_key == assignment_key,
        )
    )).scalar_one_or_none()
    if existing:
        return existing

    # Deterministic variant selection
    variant_index = _deterministic_hash(assignment_key, len(variants))
    variant = variants[variant_index]

    assignment = Assignment(
        experiment_id=experiment_id,
        variant_id=variant.id,
        account_id=account_id,
        person_id=person_id,
        deal_id=deal_id,
        assigned_at=now,
        assignment_key=assignment_key,
    )
    db.add(assignment)
    await db.commit()
    await db.refresh(assignment)
    return assignment


async def compute_rollup(experiment_id: str, db: AsyncSession) -> list[MetricsRollup]:
    """Compute metrics rollup for all variants of an experiment."""
    variants = (await db.execute(
        select(Variant).where(Variant.experiment_id == experiment_id)
    )).scalars().all()

    now = datetime.now(timezone.utc)
    rollups: list[MetricsRollup] = []

    for variant in variants:
        base_filter = [Event.experiment_id == experiment_id, Event.variant_id == variant.id]

        async def _count(event_type: EventType) -> int:
            result = await db.execute(
                select(func.count()).where(*base_filter, Event.type == event_type)
            )
            return result.scalar() or 0

        rollup = MetricsRollup(
            experiment_id=experiment_id,
            variant_id=variant.id,
            window_start=now,
            window_end=now,
            impressions=await _count(EventType.email_sent),
            opens=await _count(EventType.email_opened),
            replies=await _count(EventType.email_replied),
            meetings_booked=await _count(EventType.meeting_booked),
            stage_progressions=await _count(EventType.deal_stage_changed),
            wins=await _count(EventType.deal_won),
            losses=await _count(EventType.deal_lost),
            computed_at=now,
        )
        db.add(rollup)
        rollups.append(rollup)

    await db.commit()
    return rollups
