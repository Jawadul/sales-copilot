from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.hubspot.client import hubspot_client
from app.models.account import Account, Person
from app.models.deal import Deal


async def sync_companies(db: AsyncSession) -> int:
    """Sync companies from HubSpot to local accounts table."""
    companies = await hubspot_client.list_companies()
    count = 0
    for c in companies:
        props = c.get("properties", {})
        hs_id = str(c["id"])
        result = await db.execute(select(Account).where(Account.hubspot_id == hs_id))
        account = result.scalar_one_or_none()
        if not account:
            account = Account(hubspot_id=hs_id)
            db.add(account)
        account.name = props.get("name", "Unknown")
        account.domain = props.get("domain")
        account.industry = props.get("industry")
        account.size = props.get("numberofemployees")
        count += 1
    await db.commit()
    return count


async def sync_deals(db: AsyncSession) -> int:
    """Sync deals from HubSpot to local deals table."""
    deals = await hubspot_client.list_deals()
    count = 0
    for d in deals:
        props = d.get("properties", {})
        hs_id = str(d["id"])
        result = await db.execute(select(Deal).where(Deal.hubspot_id == hs_id))
        deal = result.scalar_one_or_none()
        if not deal:
            deal = Deal(hubspot_id=hs_id, account_id=None, name=props.get("dealname", "Unknown"))
            db.add(deal)
        deal.name = props.get("dealname", deal.name)
        deal.stage = props.get("dealstage", deal.stage)
        deal.amount = float(props["amount"]) if props.get("amount") else None
        deal.owner = props.get("hubspot_owner_id")
        count += 1
    await db.commit()
    return count


async def sync_contacts(db: AsyncSession) -> int:
    """Sync contacts from HubSpot to local persons table."""
    contacts = await hubspot_client.list_contacts()
    count = 0
    for c in contacts:
        props = c.get("properties", {})
        hs_id = str(c["id"])
        result = await db.execute(select(Person).where(Person.hubspot_id == hs_id))
        person = result.scalar_one_or_none()
        if not person:
            person = Person(hubspot_id=hs_id, name="Unknown")
            db.add(person)
        first = props.get("firstname", "")
        last = props.get("lastname", "")
        person.name = f"{first} {last}".strip() or person.name
        person.email = props.get("email")
        person.title = props.get("jobtitle")
        count += 1
    await db.commit()
    return count
