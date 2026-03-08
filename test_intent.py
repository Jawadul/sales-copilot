"""
Standalone test script for the Buying Intent Intelligence System.
Uses SQLite in-memory — no Postgres/Redis/Docker needed.

Usage: python test_intent.py
"""
import asyncio
import uuid
from datetime import datetime, timedelta, timezone

# Patch settings before any app imports
import os
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///test_intent.db"
os.environ["DATABASE_URL_SYNC"] = "sqlite:///test_intent.db"
os.environ["OPENAI_API_KEY"] = "test"
os.environ["ANTHROPIC_API_KEY"] = "test"

# Patch Postgres-specific types to work with SQLite
from sqlalchemy import JSON, String as SAString, Text
from sqlalchemy.types import TypeDecorator
import sqlalchemy.dialects.postgresql as pg_dialects

# JSONB → JSON
pg_dialects.JSONB = JSON  # type: ignore[attr-defined]

# ARRAY → JSON (store as JSON-encoded list)
pg_dialects.ARRAY = lambda *a, **kw: JSON()  # type: ignore[attr-defined]

# UUID(as_uuid=True) → String (store as plain text in SQLite)
class FakeUUID(TypeDecorator):
    impl = SAString(36)
    cache_ok = True
    def __init__(self, *a, **kw):
        super().__init__()
    def process_bind_param(self, value, dialect):
        if value is not None:
            return str(value)
        return value
    def process_result_value(self, value, dialect):
        return value
pg_dialects.UUID = FakeUUID  # type: ignore[attr-defined]

# pgvector Vector → Text
import pgvector.sqlalchemy as pgv
class FakeVector(TypeDecorator):
    impl = Text
    cache_ok = True
    def __init__(self, *a, **kw):
        super().__init__()
pgv.Vector = FakeVector  # type: ignore[attr-defined]

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.models.base import Base
from app.models.account import Account, Person
from app.models.signal import Signal, SignalType
from app.models.intent import (
    AccountIntentScore, ContactAuthorityScore, BuyingCommitteeEdge,
    IntentEvent, DecisionMakerRanking, IntentTier, AuthorityLevel, EdgeType,
)

DATABASE_URL = "sqlite+aiosqlite:///test_intent.db"
engine = create_async_engine(DATABASE_URL, echo=False)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def uid():
    return uuid.uuid4()


async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("[OK] Tables created")


async def seed_data(db: AsyncSession):
    """Create sample account, persons, and signals."""
    account_id = uid()
    account = Account(id=account_id, name="Acme Corp", domain="acme.com", industry="SaaS", size="500-1000")
    db.add(account)

    persons = [
        Person(id=uid(), account_id=account_id, name="Jane Smith", email="jane@acme.com", title="CTO"),
        Person(id=uid(), account_id=account_id, name="Bob Johnson", email="bob@acme.com", title="VP Engineering"),
        Person(id=uid(), account_id=account_id, name="Alice Chen", email="alice@acme.com", title="Director of Platform"),
        Person(id=uid(), account_id=account_id, name="Dave Wilson", email="dave@acme.com", title="Senior Engineer"),
        Person(id=uid(), account_id=account_id, name="Eve Brown", email="eve@acme.com", title="Head of IT"),
    ]
    for p in persons:
        db.add(p)

    now = datetime.now(timezone.utc)
    signals = [
        # Hiring signals
        Signal(id=uid(), account_id=account_id, type=SignalType.hiring, title="Hiring: Senior DevOps Engineer",
               summary="Acme Corp looking for DevOps", source="careers", relevance_score=0.7,
               created_at=now - timedelta(days=2)),
        Signal(id=uid(), account_id=account_id, type=SignalType.hiring, title="Hiring: Platform Engineer",
               summary="Building cloud platform team", source="careers", relevance_score=0.8,
               created_at=now - timedelta(days=5)),
        Signal(id=uid(), account_id=account_id, type=SignalType.hiring, title="Hiring: Cloud Architect",
               summary="Cloud migration initiative", source="careers", relevance_score=0.9,
               created_at=now - timedelta(days=3)),
        Signal(id=uid(), account_id=account_id, type=SignalType.hiring, title="Hiring: Data Engineer",
               summary="Data platform build-out", source="careers", relevance_score=0.7,
               created_at=now - timedelta(days=1)),
        Signal(id=uid(), account_id=account_id, type=SignalType.hiring, title="Hiring: SRE",
               summary="Reliability engineering team", source="careers", relevance_score=0.75,
               created_at=now - timedelta(days=4)),
        Signal(id=uid(), account_id=account_id, type=SignalType.hiring, title="Hiring: Security Engineer",
               summary="Security team expansion", source="careers", relevance_score=0.6,
               created_at=now - timedelta(days=6)),
        # Funding
        Signal(id=uid(), account_id=account_id, type=SignalType.funding, title="Acme raises $50M Series C",
               summary="Major funding round", source="duckduckgo", relevance_score=0.95,
               created_at=now - timedelta(days=10)),
        # Tech stack
        Signal(id=uid(), account_id=account_id, type=SignalType.tech_stack_change,
               title="Kubernetes adoption", summary="Migrating to k8s", source="careers",
               relevance_score=0.8, created_at=now - timedelta(days=7)),
        # Leadership
        Signal(id=uid(), account_id=account_id, type=SignalType.leadership_change,
               title="New VP Engineering hired", summary="Experienced leader from BigTech",
               source="duckduckgo", relevance_score=0.85, created_at=now - timedelta(days=15)),
        # Buying intent
        Signal(id=uid(), account_id=account_id, type=SignalType.buying_intent,
               title="RFP for cloud platform", summary="Evaluating vendors for cloud migration",
               source="web", relevance_score=0.9, created_at=now - timedelta(days=3)),
        Signal(id=uid(), account_id=account_id, type=SignalType.buying_intent,
               title="POC request spotted", summary="Proof of concept evaluation",
               source="web", relevance_score=0.85, created_at=now - timedelta(days=8)),
        # Community
        Signal(id=uid(), account_id=account_id, type=SignalType.community_activity,
               title="CTO speaking at CloudConf", summary="Active in cloud community",
               source="web", relevance_score=0.5, created_at=now - timedelta(days=12)),
    ]
    for s in signals:
        db.add(s)

    await db.commit()
    print(f"[OK] Seeded: 1 account, {len(persons)} persons, {len(signals)} signals")
    return str(account_id)


async def test_intent_scoring(account_id: str, db: AsyncSession):
    """Test intent scoring engine."""
    from app.intent_engine.scoring import compute_intent_score, compute_component_scores, compute_momentum

    components = await compute_component_scores(account_id, db)
    print(f"\n--- Component Scores ---")
    for k, v in components.items():
        bar = "#" * int(v * 20)
        print(f"  {k:<25} {v:.4f} {bar}")

    momentum = await compute_momentum(account_id, db)
    print(f"\n  Momentum: {momentum:+.4f}")

    score = await compute_intent_score(account_id, db)
    print(f"\n--- Intent Score ---")
    print(f"  Score: {score.score:.4f}")
    print(f"  Tier:  {score.tier.value.upper()}")
    print(f"  Signals: {score.signal_count}")
    print(f"  Momentum: {score.momentum:+.4f}")
    print(f"[OK] Intent scoring works")
    return score


async def test_authority_scoring(account_id: str, db: AsyncSession):
    """Test contact authority scoring."""
    from app.intent_engine.authority import score_all_contacts

    scores = await score_all_contacts(account_id, db)
    print(f"\n--- Authority Scores ({len(scores)} contacts) ---")
    for s in sorted(scores, key=lambda x: -x.authority_score):
        dm = " [DM]" if s.is_decision_maker else ""
        ch = " [CHAMPION]" if s.is_champion else ""
        print(f"  {s.title_normalized:<20} score={s.authority_score:.2f}  level={s.authority_level.value}{dm}{ch}")
        print(f"    {s.reasoning}")
    print(f"[OK] Authority scoring works")
    return scores


async def test_buying_committee(account_id: str, db: AsyncSession):
    """Test buying committee graph building."""
    from app.intent_engine.committee import build_buying_committee, rank_decision_makers

    graph = await build_buying_committee(account_id, db)
    print(f"\n--- Buying Committee Graph ---")
    print(f"  Nodes: {len(graph['nodes'])}")
    print(f"  Edges: {len(graph['edges'])}")
    print(f"  Decision Makers: {len(graph['decision_makers'])}")
    for n in graph["nodes"]:
        role = " * DM" if n["is_decision_maker"] else ""
        print(f"    {n['name']:<20} {n['title']:<30} {n['authority_level']}{role}")
    for e in graph["edges"][:5]:
        print(f"    {e['from_person_id'][:8]}... -> {e['to_person_id'][:8]}... ({e['edge_type']})")

    rankings = await rank_decision_makers(account_id, db)
    print(f"\n--- Decision Maker Rankings ---")
    for r in rankings:
        print(f"  #{r['rank']} {r['name']:<20} {r.get('title', 'N/A'):<30} score={r['authority_score']:.2f}")
        print(f"       -> {r['recommended_approach']}")
    print(f"[OK] Buying committee works")


async def test_detectors(account_id: str, db: AsyncSession):
    """Test spike and momentum detectors."""
    from app.intent_engine.detector import detect_hiring_spike, detect_intent_momentum, detect_buying_pattern

    spike = await detect_hiring_spike(account_id, db, threshold=3)
    print(f"\n--- Hiring Spike Detection ---")
    if spike:
        print(f"  Spike detected! {spike['count']} postings")
        print(f"  Titles: {', '.join(spike['titles'][:5])}")
    else:
        print(f"  No spike (below threshold)")

    momentum = await detect_intent_momentum(account_id, db, days=30)
    print(f"\n--- Intent Momentum ---")
    print(f"  Direction: {momentum['direction']}")
    print(f"  Momentum: {momentum['momentum']:+.4f}")
    print(f"  Recent: {momentum['recent_count']} | Prior: {momentum['prior_count']}")

    patterns = await detect_buying_pattern(account_id, db)
    print(f"\n--- Buying Patterns ---")
    for p in patterns:
        print(f"  [{p.severity.upper()}] {p.event_type}: {p.title}")
    if not patterns:
        print(f"  No patterns detected")

    print(f"[OK] Detectors work")


async def test_tools(account_id: str, db: AsyncSession):
    """Test agent tools."""
    from app.agents.tools import execute_tool, list_tools

    all_tools = list_tools()
    intent_tools = [t for t in all_tools if t in (
        "get_buying_intent_score", "get_decision_makers",
        "get_buying_committee", "detect_hiring_signals", "get_intent_momentum"
    )]
    print(f"\n--- Agent Tools ---")
    print(f"  Total registered: {len(all_tools)}")
    print(f"  Intent tools: {intent_tools}")

    result = await execute_tool("get_buying_intent_score", {"account_id": account_id}, db=db)
    print(f"\n  get_buying_intent_score -> score={result['score']}, tier={result['tier']}")

    result = await execute_tool("detect_hiring_signals", {"account_id": account_id}, db=db)
    print(f"  detect_hiring_signals -> spike={result['spike_detected']}, count={result['count']}")

    result = await execute_tool("get_intent_momentum", {"account_id": account_id}, db=db)
    print(f"  get_intent_momentum -> direction={result['direction']}, momentum={result['momentum']}")

    print(f"[OK] Agent tools work")


async def test_workflow(account_id: str, db: AsyncSession):
    """Test intent refresh workflow."""
    from app.workflows.intent_refresh import refresh_account_intent

    result = await refresh_account_intent(account_id, db)
    print(f"\n--- Intent Refresh Workflow ---")
    print(f"  Score: {result['intent_score']:.4f}")
    print(f"  Tier: {result['tier']}")
    print(f"  Contacts scored: {result['contacts_scored']}")
    print(f"[OK] Workflow works")


async def main():
    print("=" * 60)
    print("  Buying Intent Intelligence System — Test Suite")
    print("=" * 60)

    await create_tables()

    async with SessionLocal() as db:
        account_id = await seed_data(db)
        await test_intent_scoring(account_id, db)
        await test_authority_scoring(account_id, db)
        await test_buying_committee(account_id, db)
        await test_detectors(account_id, db)
        await test_tools(account_id, db)
        await test_workflow(account_id, db)

    # Cleanup — dispose engine first to release file lock
    await engine.dispose()
    try:
        if os.path.exists("test_intent.db"):
            os.remove("test_intent.db")
    except OSError:
        pass  # Windows may still hold the lock

    print("\n" + "=" * 60)
    print("  ALL TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
