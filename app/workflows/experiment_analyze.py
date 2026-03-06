from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.experiment_analyst_agent import EXPERIMENT_ANALYST_CONFIG
from app.experiments.analysis import analyze_experiment
from app.experiments.engine import compute_rollup


async def analyze_experiment_workflow(experiment_id: str, db: AsyncSession) -> dict:
    """Full experiment analysis: compute rollup, stats, then agent interpretation."""
    # First compute fresh rollup
    await compute_rollup(experiment_id, db)

    # Get statistical analysis
    stats = await analyze_experiment(experiment_id, db)

    # Then run the analyst agent for interpretation
    runtime = AgentRuntime(EXPERIMENT_ANALYST_CONFIG, db)
    result = await runtime.run(
        f"Analyze experiment {experiment_id}. Current stats: winner={stats.winner}, "
        f"confidence={stats.confidence_label}, recommendation={stats.recommendation}. "
        "Provide detailed interpretation and suggest follow-up experiments.",
        context={"experiment_id": experiment_id},
    )

    return {
        "stats": {
            "winner": stats.winner,
            "confidence": stats.confidence_label,
            "recommendation": stats.recommendation,
            "sample_sufficient": stats.sample_sufficient,
            "variants": [
                {"name": v.variant_name, "sent": v.sent, "replies": v.replies,
                 "reply_rate": v.reply_rate, "ci": [v.reply_ci_low, v.reply_ci_high]}
                for v in stats.variants
            ],
        },
        "interpretation": result.output,
        "tokens": result.tokens_used,
    }
