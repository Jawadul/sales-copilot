from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.api.schemas.intent import (
    IntentScoreOut, DecisionMakerOut, BuyingCommitteeOut,
    IntentSignalOut, IntentRecomputeRequest, IntentRecomputeResponse,
)
from app.models.intent import AccountIntentScore, IntentTier
from app.models.signal import Signal, SignalType

router = APIRouter(prefix="/intent", tags=["intent"])

_INTENT_SIGNAL_TYPES = {
    SignalType.buying_intent, SignalType.leadership_change,
    SignalType.tech_stack_change, SignalType.community_activity,
    SignalType.procurement, SignalType.hiring, SignalType.funding,
}


@router.get("/accounts", response_model=list[IntentScoreOut])
async def list_accounts_by_intent(
    tier: str | None = Query(None, description="Filter by tier: hot, warm, cold"),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_session),
):
    """List accounts ranked by intent score."""
    query = select(AccountIntentScore).order_by(AccountIntentScore.score.desc()).limit(limit)
    if tier:
        query = query.where(AccountIntentScore.tier == IntentTier(tier))
    result = await db.execute(query)
    scores = result.scalars().all()
    return [
        IntentScoreOut(
            id=str(s.id), account_id=str(s.account_id), score=s.score,
            tier=s.tier.value, components=s.components, signal_count=s.signal_count,
            momentum=s.momentum, computed_at=s.computed_at,
        )
        for s in scores
    ]


@router.get("/accounts/{account_id}", response_model=IntentScoreOut)
async def get_account_intent(account_id: str, db: AsyncSession = Depends(get_session)):
    """Get intent score details for a specific account."""
    result = await db.execute(
        select(AccountIntentScore)
        .where(AccountIntentScore.account_id == account_id)
        .order_by(AccountIntentScore.computed_at.desc())
        .limit(1)
    )
    score = result.scalar_one_or_none()
    if not score:
        raise HTTPException(404, "No intent score found for this account")
    return IntentScoreOut(
        id=str(score.id), account_id=str(score.account_id), score=score.score,
        tier=score.tier.value, components=score.components, signal_count=score.signal_count,
        momentum=score.momentum, computed_at=score.computed_at,
    )


@router.get("/accounts/{account_id}/decision-makers", response_model=list[DecisionMakerOut])
async def get_account_decision_makers(account_id: str, db: AsyncSession = Depends(get_session)):
    """Get ranked decision makers for an account."""
    from app.intent_engine.authority import score_all_contacts
    from app.intent_engine.committee import rank_decision_makers
    await score_all_contacts(account_id, db)
    rankings = await rank_decision_makers(account_id, db)
    return [DecisionMakerOut(**r) for r in rankings]


@router.get("/accounts/{account_id}/committee", response_model=BuyingCommitteeOut)
async def get_account_committee(account_id: str, db: AsyncSession = Depends(get_session)):
    """Get buying committee graph for an account."""
    from app.intent_engine.authority import score_all_contacts
    from app.intent_engine.committee import build_buying_committee
    await score_all_contacts(account_id, db)
    graph = await build_buying_committee(account_id, db)
    return BuyingCommitteeOut(**graph)


@router.get("/accounts/{account_id}/signals", response_model=list[IntentSignalOut])
async def get_account_intent_signals(
    account_id: str,
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_session),
):
    """Get intent-related signals for an account."""
    result = await db.execute(
        select(Signal)
        .where(Signal.account_id == account_id, Signal.type.in_(_INTENT_SIGNAL_TYPES))
        .order_by(Signal.created_at.desc())
        .limit(limit)
    )
    signals = result.scalars().all()
    return [
        IntentSignalOut(
            id=str(s.id), type=s.type.value, title=s.title, summary=s.summary,
            url=s.url, source=s.source, relevance_score=s.relevance_score,
            created_at=s.created_at,
        )
        for s in signals
    ]


@router.get("/top-opportunities", response_model=list[IntentScoreOut])
async def get_top_opportunities(
    limit: int = Query(10, le=50),
    db: AsyncSession = Depends(get_session),
):
    """Get top accounts by intent score."""
    result = await db.execute(
        select(AccountIntentScore)
        .order_by(AccountIntentScore.score.desc())
        .limit(limit)
    )
    scores = result.scalars().all()
    return [
        IntentScoreOut(
            id=str(s.id), account_id=str(s.account_id), score=s.score,
            tier=s.tier.value, components=s.components, signal_count=s.signal_count,
            momentum=s.momentum, computed_at=s.computed_at,
        )
        for s in scores
    ]


@router.post("/recompute", response_model=IntentRecomputeResponse)
async def recompute_intent(body: IntentRecomputeRequest, db: AsyncSession = Depends(get_session)):
    """Trigger intent score refresh for a single account or all accounts."""
    if body.account_id:
        from app.workflows.intent_refresh import refresh_account_intent
        await refresh_account_intent(body.account_id, db)
        return IntentRecomputeResponse(
            status="completed", accounts_processed=1,
            message=f"Refreshed intent for account {body.account_id}",
        )
    else:
        from app.workflows.intent_refresh import refresh_all_intents
        results = await refresh_all_intents(db)
        return IntentRecomputeResponse(
            status="completed", accounts_processed=len(results),
            message=f"Refreshed intent for {len(results)} accounts",
        )
