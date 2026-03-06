from __future__ import annotations
from typing import Any
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account, Person
from app.models.deal import Deal
from app.models.signal import Signal
from app.models.event import Event


async def build_lead_features(account_id: str, db: AsyncSession) -> dict[str, float]:
    """Build feature vector for lead scoring."""
    # Count persons
    persons_count = (await db.execute(
        select(func.count()).where(Person.account_id == account_id)
    )).scalar() or 0

    # Count signals
    signals_count = (await db.execute(
        select(func.count()).where(Signal.account_id == account_id)
    )).scalar() or 0

    # Count events
    events_count = (await db.execute(
        select(func.count()).where(Event.account_id == account_id)
    )).scalar() or 0

    # Get account info
    account = (await db.execute(
        select(Account).where(Account.id == account_id)
    )).scalar_one_or_none()

    size_map = {"1-10": 1, "11-50": 2, "51-200": 3, "201-500": 4, "501-1000": 5, "1001-5000": 6, "5001+": 7}
    company_size = size_map.get(account.size, 3) if account and account.size else 3

    # Has VP+ contacts
    vp_result = await db.execute(
        select(func.count()).where(
            Person.account_id == account_id,
            Person.title.ilike("%VP%") | Person.title.ilike("%Director%") | Person.title.ilike("%C_O%")
        )
    )
    has_senior_contact = 1.0 if (vp_result.scalar() or 0) > 0 else 0.0

    return {
        "persons_count": float(persons_count),
        "signals_count": float(signals_count),
        "events_count": float(events_count),
        "company_size": float(company_size),
        "has_senior_contact": has_senior_contact,
    }


async def build_deal_features(deal_id: str, db: AsyncSession) -> dict[str, float]:
    """Build feature vector for win probability prediction."""
    deal = (await db.execute(select(Deal).where(Deal.id == deal_id))).scalar_one_or_none()
    if not deal:
        return {}

    stage_map = {
        "prospecting": 1, "qualifiedtobuy": 2, "presentationscheduled": 3,
        "decisionmakerboughtin": 4, "contractsent": 5, "closedwon": 6, "closedlost": 0,
    }

    # Account features
    account_features = await build_lead_features(str(deal.account_id), db) if deal.account_id else {}

    return {
        "stage_ordinal": float(stage_map.get(deal.stage, 1)),
        "amount": float(deal.amount or 0),
        "has_close_date": 1.0 if deal.close_date else 0.0,
        "probability": float(deal.probability or 0.5),
        **{f"account_{k}": v for k, v in account_features.items()},
    }
