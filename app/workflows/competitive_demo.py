from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.competitive_demo_agent import COMPETITIVE_DEMO_CONFIG
from app.agents.runtime import AgentRuntime


async def competitive_demo_prep(account_id: str, deal_id: str | None, db: AsyncSession) -> dict:
    """Run competitive demo prep workflow for an account."""
    runtime = AgentRuntime(COMPETITIVE_DEMO_CONFIG, db)

    message = (
        f"Prepare a competitive demo brief for account {account_id}. "
        "Research competitor testimonials, identify pain points, and generate "
        "differentiation talking points for the upcoming demo."
    )
    if deal_id:
        message += f" This is for deal {deal_id}."

    context = {"account_id": account_id}
    if deal_id:
        context["deal_id"] = deal_id

    result = await runtime.run(message, context=context)

    return {
        "output": result.output,
        "tokens": result.tokens_used,
        "turns": result.turns,
    }
