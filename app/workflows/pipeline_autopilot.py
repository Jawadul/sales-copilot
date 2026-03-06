from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.pipeline_agent import PIPELINE_CONFIG


async def analyze_pipeline(deal_id: str | None, db: AsyncSession) -> dict:
    """Analyze a deal or full pipeline and recommend actions."""
    runtime = AgentRuntime(PIPELINE_CONFIG, db)
    if deal_id:
        prompt = f"Analyze deal {deal_id} and provide next-best-actions, risk assessment, and blockers."
        context = {"deal_id": deal_id}
    else:
        prompt = "Review the full pipeline and identify deals at risk, stalled deals, and priority actions."
        context = {}

    result = await runtime.run(prompt, context=context)
    return {"analysis": result.output, "tokens": result.tokens_used}
