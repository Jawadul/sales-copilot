from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.outreach_agent import OUTREACH_CONFIG
from app.experiments.attribution import generate_attribution_token


async def draft_outreach(
    account_id: str,
    person_id: str,
    db: AsyncSession,
    experiment_id: str | None = None,
    variant_id: str | None = None,
) -> dict:
    """Draft personalized outreach email."""
    context: dict = {"account_id": account_id, "person_id": person_id}
    prompt = f"Draft a personalized outreach email for person {person_id} at account {account_id}."

    if experiment_id and variant_id:
        token = generate_attribution_token(experiment_id, variant_id)
        context["experiment_id"] = experiment_id
        context["variant_id"] = variant_id
        context["attribution_token"] = token
        prompt += f" Include this attribution token at the end of the email: {token}"

    runtime = AgentRuntime(OUTREACH_CONFIG, db)
    result = await runtime.run(prompt, context=context)
    return {"draft": result.output, "tokens": result.tokens_used, "turns": result.turns}
