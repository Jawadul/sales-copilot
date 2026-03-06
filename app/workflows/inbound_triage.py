from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.inbound_triage_agent import INBOUND_TRIAGE_CONFIG


async def triage_inbound(
    account_id: str | None,
    person_id: str | None,
    event_data: dict,
    db: AsyncSession,
) -> dict:
    """Triage an inbound lead event."""
    runtime = AgentRuntime(INBOUND_TRIAGE_CONFIG, db)
    result = await runtime.run(
        "Score and triage this inbound lead. Provide routing recommendation and next actions.",
        context={"account_id": account_id, "person_id": person_id, "event": event_data},
    )
    return {"triage": result.output, "tokens": result.tokens_used}
