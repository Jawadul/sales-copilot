from __future__ import annotations
import math
from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import MetricsRollup
from app.models.experiment import Experiment, Variant


@dataclass
class VariantStats:
    variant_id: str
    variant_name: str
    sent: int
    replies: int
    meetings: int
    reply_rate: float
    meeting_rate: float
    reply_ci_low: float
    reply_ci_high: float
    meeting_ci_low: float
    meeting_ci_high: float


@dataclass
class ExperimentAnalysis:
    experiment_id: str
    experiment_name: str
    variants: list[VariantStats]
    winner: str | None
    winner_metric: str | None
    confidence_label: str
    recommendation: str
    sample_sufficient: bool


def _wilson_ci(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Compute Wilson score confidence interval."""
    if total == 0:
        return 0.0, 0.0
    p = successes / total
    denom = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    spread = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denom
    return max(0.0, round(center - spread, 4)), min(1.0, round(center + spread, 4))


async def analyze_experiment(experiment_id: str, db: AsyncSession) -> ExperimentAnalysis:
    """Analyze experiment results with Wilson score CIs."""
    experiment = (await db.execute(
        select(Experiment).where(Experiment.id == experiment_id)
    )).scalar_one()

    variants = (await db.execute(
        select(Variant).where(Variant.experiment_id == experiment_id)
    )).scalars().all()

    # Get latest rollup per variant
    variant_stats: list[VariantStats] = []
    for v in variants:
        rollup = (await db.execute(
            select(MetricsRollup)
            .where(MetricsRollup.experiment_id == experiment_id, MetricsRollup.variant_id == v.id)
            .order_by(MetricsRollup.computed_at.desc())
            .limit(1)
        )).scalar_one_or_none()

        sent = rollup.impressions if rollup else 0
        replies = rollup.replies if rollup else 0
        meetings = rollup.meetings_booked if rollup else 0

        reply_rate = replies / sent if sent > 0 else 0.0
        meeting_rate = meetings / sent if sent > 0 else 0.0
        reply_ci = _wilson_ci(replies, sent)
        meeting_ci = _wilson_ci(meetings, sent)

        variant_stats.append(VariantStats(
            variant_id=str(v.id), variant_name=v.name,
            sent=sent, replies=replies, meetings=meetings,
            reply_rate=round(reply_rate, 4), meeting_rate=round(meeting_rate, 4),
            reply_ci_low=reply_ci[0], reply_ci_high=reply_ci[1],
            meeting_ci_low=meeting_ci[0], meeting_ci_high=meeting_ci[1],
        ))

    # Determine winner
    min_samples = 30
    sample_sufficient = all(vs.sent >= min_samples for vs in variant_stats)

    winner = None
    winner_metric = None
    confidence_label = "directional only"
    recommendation = "Continue collecting data."

    if sample_sufficient and len(variant_stats) >= 2:
        # Sort by reply rate descending
        sorted_by_reply = sorted(variant_stats, key=lambda v: v.reply_rate, reverse=True)
        best = sorted_by_reply[0]
        second = sorted_by_reply[1]

        # Winner if best's CI low > second's CI high (no overlap)
        if best.reply_ci_low > second.reply_ci_high:
            winner = best.variant_name
            winner_metric = "reply_rate"
            confidence_label = "statistically significant"
            recommendation = f"Scale '{best.variant_name}' — reply rate {best.reply_rate:.1%} vs {second.reply_rate:.1%}."
        else:
            confidence_label = "not yet significant"
            recommendation = "Extend experiment — confidence intervals still overlap."

    return ExperimentAnalysis(
        experiment_id=experiment_id,
        experiment_name=experiment.name,
        variants=variant_stats,
        winner=winner,
        winner_metric=winner_metric,
        confidence_label=confidence_label,
        recommendation=recommendation,
        sample_sufficient=sample_sufficient,
    )
