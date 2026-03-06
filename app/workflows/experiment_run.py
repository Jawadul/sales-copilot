from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.experiment_designer_agent import EXPERIMENT_DESIGNER_CONFIG


async def design_experiment(
    name: str,
    goal_metric: str,
    num_variants: int,
    segment: dict | None,
    db: AsyncSession,
) -> dict:
    """Use the experiment designer agent to create a new experiment."""
    runtime = AgentRuntime(EXPERIMENT_DESIGNER_CONFIG, db)
    result = await runtime.run(
        f"Design an A/B experiment called '{name}' with goal metric '{goal_metric}' "
        f"and {num_variants} variants. Target segment: {segment or 'all'}. "
        "Provide hypothesis, variant descriptions, and recommended sample size.",
    )
    return {"design": result.output, "tokens": result.tokens_used}
