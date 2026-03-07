from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.intent_engine.scoring import compute_intent_score
from app.intent_engine.authority import score_all_contacts


async def refresh_account_intent(account_id: str, db: AsyncSession) -> dict:
    """Compute intent score + score all contacts for a single account."""
    intent = await compute_intent_score(account_id, db)
    contacts = await score_all_contacts(account_id, db)
    return {
        "account_id": str(intent.account_id),
        "intent_score": intent.score,
        "tier": intent.tier.value,
        "contacts_scored": len(contacts),
    }


async def refresh_all_intents(db: AsyncSession) -> list[dict]:
    """Iterate all accounts and refresh intent scores."""
    result = await db.execute(select(Account))
    accounts = result.scalars().all()

    results = []
    for account in accounts:
        r = await refresh_account_intent(str(account.id), db)
        results.append(r)
    return results
