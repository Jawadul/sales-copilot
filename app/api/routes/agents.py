from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.api.schemas.agent import AgentRunRequest, AgentRunResponse
from app.agents.runtime import AgentRuntime
from app.agents.account_intel_agent import ACCOUNT_INTEL_CONFIG
from app.agents.outreach_agent import OUTREACH_CONFIG
from app.agents.inbound_triage_agent import INBOUND_TRIAGE_CONFIG
from app.agents.pipeline_agent import PIPELINE_CONFIG
from app.agents.experiment_designer_agent import EXPERIMENT_DESIGNER_CONFIG
from app.agents.experiment_analyst_agent import EXPERIMENT_ANALYST_CONFIG
from app.agents.feedback_labeler_agent import FEEDBACK_LABELER_CONFIG
from app.agents.competitive_demo_agent import COMPETITIVE_DEMO_CONFIG
from app.agents.buying_intent_agent import BUYING_INTENT_CONFIG

router = APIRouter(prefix="/agents", tags=["agents"])

AGENT_CONFIGS = {
    "account-intel": ACCOUNT_INTEL_CONFIG,
    "outreach": OUTREACH_CONFIG,
    "inbound-triage": INBOUND_TRIAGE_CONFIG,
    "pipeline": PIPELINE_CONFIG,
    "experiment-designer": EXPERIMENT_DESIGNER_CONFIG,
    "experiment-analyst": EXPERIMENT_ANALYST_CONFIG,
    "feedback-labeler": FEEDBACK_LABELER_CONFIG,
    "competitive-demo": COMPETITIVE_DEMO_CONFIG,
    "buying-intent": BUYING_INTENT_CONFIG,
}


@router.get("/list")
async def list_agents():
    return [{"name": name, "tools": config.tools, "max_turns": config.max_turns}
            for name, config in AGENT_CONFIGS.items()]


@router.post("/{agent_name}/run", response_model=AgentRunResponse)
async def run_agent(agent_name: str, body: AgentRunRequest, db: AsyncSession = Depends(get_session)):
    config = AGENT_CONFIGS.get(agent_name)
    if not config:
        raise HTTPException(404, f"Agent '{agent_name}' not found. Available: {list(AGENT_CONFIGS.keys())}")

    context = {}
    if body.account_id:
        context["account_id"] = body.account_id
    if body.person_id:
        context["person_id"] = body.person_id
    if body.deal_id:
        context["deal_id"] = body.deal_id
    if body.experiment_id:
        context["experiment_id"] = body.experiment_id

    message = body.message or f"Run {agent_name} analysis"
    if body.account_id:
        message += f" for account {body.account_id}"
    if body.deal_id:
        message += f" for deal {body.deal_id}"

    runtime = AgentRuntime(config, db)
    result = await runtime.run(message, context=context)

    return AgentRunResponse(
        output=result.output,
        tokens_used=result.tokens_used,
        turns=result.turns,
        approval_requested=result.approval_requested,
        approval_id=result.approval_id,
    )
