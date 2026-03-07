from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel


class IntentScoreOut(BaseModel):
    id: str
    account_id: str
    score: float
    tier: str
    components: dict | None = None
    signal_count: int
    momentum: float
    computed_at: datetime | None = None


class DecisionMakerOut(BaseModel):
    rank: int
    person_id: str
    name: str
    title: str | None = None
    authority_score: float
    authority_level: str
    is_decision_maker: bool
    recommended_approach: str | None = None


class BuyingCommitteeNodeOut(BaseModel):
    person_id: str
    name: str
    title: str | None = None
    authority_score: float
    authority_level: str
    is_decision_maker: bool


class BuyingCommitteeEdgeOut(BaseModel):
    from_person_id: str
    to_person_id: str
    edge_type: str
    confidence: float


class BuyingCommitteeOut(BaseModel):
    nodes: list[BuyingCommitteeNodeOut]
    edges: list[BuyingCommitteeEdgeOut]
    decision_makers: list[BuyingCommitteeNodeOut]


class IntentSignalOut(BaseModel):
    id: str
    type: str
    title: str
    summary: str | None = None
    url: str | None = None
    source: str | None = None
    relevance_score: float | None = None
    created_at: datetime | None = None


class IntentRecomputeRequest(BaseModel):
    account_id: str | None = None  # None = recompute all


class IntentRecomputeResponse(BaseModel):
    status: str
    accounts_processed: int
    message: str
