from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.runtime import AgentRuntime
from app.agents.feedback_labeler_agent import FEEDBACK_LABELER_CONFIG
from app.models.feedback import Feedback, FeedbackSource


async def label_feedback(
    text: str,
    db: AsyncSession,
    account_id: str | None = None,
    deal_id: str | None = None,
    source: str = "manual",
) -> dict:
    """Ingest feedback text, label it using the agent, and store."""
    runtime = AgentRuntime(FEEDBACK_LABELER_CONFIG, db)
    result = await runtime.run(
        f"Analyze and label the following feedback text:\n\n{text}",
        context={"account_id": account_id, "deal_id": deal_id},
    )

    # Store feedback with labels from agent
    feedback = Feedback(
        source=FeedbackSource(source) if source in FeedbackSource.__members__ else FeedbackSource.manual,
        account_id=account_id,
        deal_id=deal_id,
        text=text,
        labels={"agent_analysis": result.output},
    )
    db.add(feedback)
    await db.commit()

    return {"feedback_id": str(feedback.id), "labels": result.output, "tokens": result.tokens_used}
