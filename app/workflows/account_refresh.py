from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.account_intel_agent import ACCOUNT_INTEL_CONFIG


async def account_refresh(account_id: str, db: AsyncSession) -> dict:
    """Run account intelligence refresh workflow."""
    runtime = AgentRuntime(ACCOUNT_INTEL_CONFIG, db)
    result = await runtime.run(
        f"Provide a comprehensive intelligence brief for account {account_id}. "
        "Include recent signals, key contacts, competitive landscape, and talking points.",
        context={"account_id": account_id},
    )
    return {"output": result.output, "tokens": result.tokens_used, "turns": result.turns}
