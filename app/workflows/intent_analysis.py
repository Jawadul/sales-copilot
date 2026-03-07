from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runtime import AgentRuntime
from app.agents.buying_intent_agent import BUYING_INTENT_CONFIG


async def analyze_account_intent(account_id: str, db: AsyncSession) -> dict:
    """Run the buying-intent agent for an account."""
    runtime = AgentRuntime(BUYING_INTENT_CONFIG, db)
    result = await runtime.run(
        f"Analyze buying intent for account {account_id}. "
        "Compute intent score, identify decision makers, build the buying committee, "
        "detect any hiring spikes or momentum shifts, and recommend outreach strategy.",
        context={"account_id": account_id},
    )
    return {"output": result.output, "tokens": result.tokens_used, "turns": result.turns}
