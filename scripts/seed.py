"""Seed script: creates tables and inserts demo data."""
import asyncio
import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import text


async def main():
    from app.database import engine, async_session
    from app.models.base import Base
    import app.models  # noqa: F401 — register all models

    # Create pgvector extension + all tables
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

    print("Tables created.")

    async with async_session() as db:
        from app.models.account import Account, Person
        from app.models.deal import Deal, DealStageHistory
        from app.models.signal import Signal, SignalType
        from app.models.experiment import Experiment, Variant, ExperimentStatus, GoalMetric

        # Accounts
        acme_id = uuid.uuid4()
        globex_id = uuid.uuid4()

        acme = Account(id=acme_id, name="Acme Corp", domain="acme.com", industry="Technology", size="201-500", region="US-West")
        globex = Account(id=globex_id, name="Globex Inc", domain="globex.io", industry="SaaS", size="51-200", region="US-East")
        initech = Account(id=uuid.uuid4(), name="Initech", domain="initech.com", industry="Financial Services", size="501-1000", region="US-Central")
        db.add_all([acme, globex, initech])

        # Persons
        jane = Person(account_id=acme_id, name="Jane Doe", email="jane@acme.com", title="VP Engineering", persona="technical_leader")
        bob = Person(account_id=acme_id, name="Bob Wilson", email="bob@acme.com", title="CTO", persona="executive")
        john = Person(account_id=globex_id, name="John Smith", email="john@globex.io", title="Director of Ops", persona="operations")
        db.add_all([jane, bob, john])

        # Deals
        deal1_id = uuid.uuid4()
        deal1 = Deal(id=deal1_id, account_id=acme_id, name="Acme Enterprise Deal", stage="qualifiedtobuy", amount=75000, probability=0.4, owner="rep-1", close_date=datetime(2026, 6, 15, tzinfo=timezone.utc))
        deal2 = Deal(account_id=globex_id, name="Globex Expansion", stage="presentationscheduled", amount=35000, probability=0.3, owner="rep-2", close_date=datetime(2026, 7, 1, tzinfo=timezone.utc))
        db.add_all([deal1, deal2])

        # Deal stage history
        now = datetime.now(timezone.utc)
        db.add(DealStageHistory(deal_id=deal1_id, from_stage=None, to_stage="prospecting", changed_at=now - timedelta(days=30)))
        db.add(DealStageHistory(deal_id=deal1_id, from_stage="prospecting", to_stage="qualifiedtobuy", changed_at=now - timedelta(days=10)))

        # Signals
        db.add(Signal(account_id=acme_id, type=SignalType.funding, title="Acme raises $50M Series C", summary="Acme Corp announced a $50M Series C round led by Sequoia.", url="https://example.com/acme-funding", source="techcrunch_rss"))
        db.add(Signal(account_id=acme_id, type=SignalType.hiring, title="Acme hiring Senior DevOps Engineer", summary="New job posting for Senior DevOps Engineer at Acme.", source="careers_scraper"))
        db.add(Signal(account_id=globex_id, type=SignalType.press, title="Globex launches new API platform", summary="Globex Inc announced their new API management platform.", source="press_scraper"))

        # Experiment
        exp = Experiment(name="Subject Line Test Q1", goal_metric=GoalMetric.reply_rate, status=ExperimentStatus.draft, target_segment={"persona": "technical_leader"}, created_by="admin")
        db.add(exp)
        db.add(Variant(experiment_id=exp.id, name="Control", content={"subject": "Quick question about {company}", "approach": "direct"}, strategy_tags=["direct"]))
        db.add(Variant(experiment_id=exp.id, name="Variant B", content={"subject": "Congrats on the funding, {name}!", "approach": "signal-led"}, strategy_tags=["signal-led", "personalized"]))

        await db.commit()
        print(f"Seeded: 3 accounts, 3 persons, 2 deals, 3 signals, 1 experiment with 2 variants")
        print(f"Account IDs: acme={acme_id}, globex={globex_id}")


if __name__ == "__main__":
    asyncio.run(main())
