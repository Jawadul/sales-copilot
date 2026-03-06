from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.account_intel_agent import ACCOUNT_INTEL_CONFIG


async def prepare_demo(account_id: str, deal_id: str, db: AsyncSession) -> dict:
    """Prepare a demo brief for a specific account/deal."""
    runtime = AgentRuntime(ACCOUNT_INTEL_CONFIG, db)
    result = await runtime.run(
        f"Prepare a demo brief for account {account_id}, deal {deal_id}. "
        "Include: company context, key stakeholders, their likely pain points, "
        "relevant case studies, competitive positioning, and recommended demo flow.",
        context={"account_id": account_id, "deal_id": deal_id},
    )
    return {"brief": result.output, "tokens": result.tokens_used}
