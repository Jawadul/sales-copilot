from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Person
from app.models.intent import (
    ContactAuthorityScore, BuyingCommitteeEdge, DecisionMakerRanking,
    AuthorityLevel, EdgeType,
)


def _infer_edge_type(from_score: float, to_score: float) -> EdgeType:
    """Infer relationship type from authority score difference."""
    diff = from_score - to_score
    if diff >= 0.20:
        return EdgeType.manages
    if diff <= -0.20:
        return EdgeType.reports_to
    if abs(diff) < 0.10:
        return EdgeType.collaborates_with
    return EdgeType.influences


async def build_buying_committee(account_id: str, db: AsyncSession) -> dict:
    """Infer org relationships from titles, persist edges, return graph."""
    # Get authority scores for this account
    result = await db.execute(
        select(ContactAuthorityScore)
        .where(ContactAuthorityScore.account_id == account_id)
        .order_by(ContactAuthorityScore.authority_score.desc())
    )
    scores = result.scalars().all()

    if not scores:
        return {"nodes": [], "edges": [], "decision_makers": []}

    # Clear existing edges for fresh rebuild
    await db.execute(
        delete(BuyingCommitteeEdge).where(BuyingCommitteeEdge.account_id == account_id)
    )

    # Get person details
    person_ids = [s.person_id for s in scores]
    person_result = await db.execute(select(Person).where(Person.id.in_(person_ids)))
    persons_by_id = {p.id: p for p in person_result.scalars().all()}
    scores_by_id = {s.person_id: s for s in scores}

    # Build nodes
    nodes = []
    for s in scores:
        person = persons_by_id.get(s.person_id)
        if person:
            nodes.append({
                "person_id": str(s.person_id),
                "name": person.name,
                "title": person.title,
                "authority_score": s.authority_score,
                "authority_level": s.authority_level.value,
                "is_decision_maker": s.is_decision_maker,
            })

    # Infer edges between contacts
    edges = []
    score_list = list(scores_by_id.values())
    for i, s1 in enumerate(score_list):
        for s2 in score_list[i + 1:]:
            edge_type = _infer_edge_type(s1.authority_score, s2.authority_score)
            confidence = 0.6  # Title-based inference confidence
            edge = BuyingCommitteeEdge(
                account_id=account_id,
                from_person_id=s1.person_id,
                to_person_id=s2.person_id,
                edge_type=edge_type,
                confidence=confidence,
                source="title_inference",
            )
            db.add(edge)
            edges.append({
                "from_person_id": str(s1.person_id),
                "to_person_id": str(s2.person_id),
                "edge_type": edge_type.value,
                "confidence": confidence,
            })

    decision_makers = [n for n in nodes if n["is_decision_maker"]]

    await db.commit()
    return {"nodes": nodes, "edges": edges, "decision_makers": decision_makers}


async def rank_decision_makers(account_id: str, db: AsyncSession) -> list[dict]:
    """Persist DecisionMakerRanking rows and return ranked list."""
    result = await db.execute(
        select(ContactAuthorityScore)
        .where(ContactAuthorityScore.account_id == account_id)
        .order_by(ContactAuthorityScore.authority_score.desc())
    )
    scores = result.scalars().all()

    # Clear existing rankings
    await db.execute(
        delete(DecisionMakerRanking).where(DecisionMakerRanking.account_id == account_id)
    )

    person_ids = [s.person_id for s in scores]
    person_result = await db.execute(select(Person).where(Person.id.in_(person_ids)))
    persons_by_id = {p.id: p for p in person_result.scalars().all()}

    now = datetime.now(timezone.utc)
    rankings = []
    for rank, s in enumerate(scores, 1):
        person = persons_by_id.get(s.person_id)
        if not person:
            continue

        # Recommend approach based on authority level
        if s.authority_level == AuthorityLevel.decision_maker:
            approach = "Executive briefing — focus on ROI and strategic value"
        elif s.authority_level == AuthorityLevel.champion:
            approach = "Technical deep-dive — empower them to advocate internally"
        elif s.authority_level == AuthorityLevel.influencer:
            approach = "Build relationship — share relevant content and case studies"
        else:
            approach = "Nurture — provide educational resources"

        ranking = DecisionMakerRanking(
            account_id=account_id,
            person_id=s.person_id,
            rank=rank,
            authority_score=s.authority_score,
            engagement_score=0.0,  # TODO: integrate with engagement data
            recommended_approach=approach,
            computed_at=now,
        )
        db.add(ranking)
        rankings.append({
            "rank": rank,
            "person_id": str(s.person_id),
            "name": person.name,
            "title": person.title,
            "authority_score": s.authority_score,
            "authority_level": s.authority_level.value,
            "is_decision_maker": s.is_decision_maker,
            "recommended_approach": approach,
        })

    await db.commit()
    return rankings


async def get_committee_graph(account_id: str, db: AsyncSession) -> dict:
    """Read existing buying committee graph from DB."""
    edge_result = await db.execute(
        select(BuyingCommitteeEdge).where(BuyingCommitteeEdge.account_id == account_id)
    )
    edges = edge_result.scalars().all()

    score_result = await db.execute(
        select(ContactAuthorityScore)
        .where(ContactAuthorityScore.account_id == account_id)
        .order_by(ContactAuthorityScore.authority_score.desc())
    )
    scores = score_result.scalars().all()

    person_ids = list({s.person_id for s in scores})
    person_result = await db.execute(select(Person).where(Person.id.in_(person_ids)))
    persons_by_id = {p.id: p for p in person_result.scalars().all()}

    nodes = []
    for s in scores:
        person = persons_by_id.get(s.person_id)
        if person:
            nodes.append({
                "person_id": str(s.person_id),
                "name": person.name,
                "title": person.title,
                "authority_score": s.authority_score,
                "authority_level": s.authority_level.value,
                "is_decision_maker": s.is_decision_maker,
            })

    edge_list = [{
        "from_person_id": str(e.from_person_id),
        "to_person_id": str(e.to_person_id),
        "edge_type": e.edge_type.value,
        "confidence": e.confidence,
    } for e in edges]

    return {"nodes": nodes, "edges": edge_list, "decision_makers": [n for n in nodes if n["is_decision_maker"]]}
