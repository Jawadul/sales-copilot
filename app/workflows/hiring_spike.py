from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.intent_engine.detector import detect_hiring_spike
from app.intent_engine.scoring import compute_intent_score
from app.intent_engine.authority import score_all_contacts
from app.intent_engine.committee import rank_decision_makers
from app.workflows.intent_analysis import analyze_account_intent


async def hiring_spike_workflow(account_id: str, db: AsyncSession) -> dict:
    """End-to-end hiring spike workflow: detect → score → rank DMs → agent analysis."""
    spike = await detect_hiring_spike(account_id, db)
    if not spike:
        return {"spike_detected": False, "message": "No hiring spike detected"}

    intent = await compute_intent_score(account_id, db)
    await score_all_contacts(account_id, db)
    rankings = await rank_decision_makers(account_id, db)
    analysis = await analyze_account_intent(account_id, db)

    return {
        "spike_detected": True,
        "hiring_count": spike["count"],
        "intent_score": intent.score,
        "intent_tier": intent.tier.value,
        "top_decision_makers": rankings[:5],
        "agent_analysis": analysis["output"],
        "tokens": analysis["tokens"],
    }
