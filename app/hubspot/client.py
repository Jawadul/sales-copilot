from __future__ import annotations
import uuid
from typing import Any
from datetime import datetime, timezone

import httpx

from app.config import settings

# Mock data for development
_MOCK_COMPANIES = {
    "mock-1": {"id": "mock-1", "properties": {"name": "Acme Corp", "domain": "acme.com", "industry": "Technology", "numberofemployees": "500"}},
    "mock-2": {"id": "mock-2", "properties": {"name": "Globex Inc", "domain": "globex.io", "industry": "SaaS", "numberofemployees": "200"}},
}

_MOCK_DEALS = {
    "deal-1": {"id": "deal-1", "properties": {"dealname": "Acme Enterprise", "dealstage": "qualifiedtobuy", "amount": "50000", "hubspot_owner_id": "owner-1", "closedate": "2026-06-01"}},
    "deal-2": {"id": "deal-2", "properties": {"dealname": "Globex Expansion", "dealstage": "presentationscheduled", "amount": "30000", "hubspot_owner_id": "owner-1", "closedate": "2026-07-15"}},
}

_MOCK_CONTACTS = {
    "contact-1": {"id": "contact-1", "properties": {"firstname": "Jane", "lastname": "Doe", "email": "jane@acme.com", "jobtitle": "VP Engineering"}},
    "contact-2": {"id": "contact-2", "properties": {"firstname": "John", "lastname": "Smith", "email": "john@globex.io", "jobtitle": "CTO"}},
}


class HubSpotClient:
    def __init__(self) -> None:
        self.mock = settings.HUBSPOT_MOCK
        self.base_url = "https://api.hubapi.com"
        self.headers = {"Authorization": f"Bearer {settings.HUBSPOT_ACCESS_TOKEN}", "Content-Type": "application/json"}

    async def _get(self, path: str, params: dict | None = None) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.base_url}{path}", headers=self.headers, params=params)
            resp.raise_for_status()
            return resp.json()

    async def _post(self, path: str, data: dict) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.base_url}{path}", headers=self.headers, json=data)
            resp.raise_for_status()
            return resp.json()

    # Companies
    async def get_company(self, company_id: str) -> dict:
        if self.mock:
            return _MOCK_COMPANIES.get(company_id, _MOCK_COMPANIES["mock-1"])
        return await self._get(f"/crm/v3/objects/companies/{company_id}")

    async def search_companies(self, query: str) -> list[dict]:
        if self.mock:
            return [c for c in _MOCK_COMPANIES.values() if query.lower() in c["properties"]["name"].lower()]
        data = await self._post("/crm/v3/objects/companies/search", {
            "filterGroups": [{"filters": [{"propertyName": "name", "operator": "CONTAINS_TOKEN", "value": query}]}]
        })
        return data.get("results", [])

    async def list_companies(self, limit: int = 100) -> list[dict]:
        if self.mock:
            return list(_MOCK_COMPANIES.values())[:limit]
        data = await self._get("/crm/v3/objects/companies", {"limit": limit})
        return data.get("results", [])

    # Deals
    async def get_deal(self, deal_id: str) -> dict:
        if self.mock:
            return _MOCK_DEALS.get(deal_id, _MOCK_DEALS["deal-1"])
        return await self._get(f"/crm/v3/objects/deals/{deal_id}")

    async def list_deals(self, limit: int = 100) -> list[dict]:
        if self.mock:
            return list(_MOCK_DEALS.values())[:limit]
        data = await self._get("/crm/v3/objects/deals", {"limit": limit})
        return data.get("results", [])

    async def update_deal_properties(self, deal_id: str, properties: dict) -> dict:
        if self.mock:
            if deal_id in _MOCK_DEALS:
                _MOCK_DEALS[deal_id]["properties"].update(properties)
            return _MOCK_DEALS.get(deal_id, {})
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{self.base_url}/crm/v3/objects/deals/{deal_id}",
                headers=self.headers, json={"properties": properties},
            )
            resp.raise_for_status()
            return resp.json()

    # Contacts
    async def get_contact(self, contact_id: str) -> dict:
        if self.mock:
            return _MOCK_CONTACTS.get(contact_id, _MOCK_CONTACTS["contact-1"])
        return await self._get(f"/crm/v3/objects/contacts/{contact_id}")

    async def list_contacts(self, limit: int = 100) -> list[dict]:
        if self.mock:
            return list(_MOCK_CONTACTS.values())[:limit]
        data = await self._get("/crm/v3/objects/contacts", {"limit": limit})
        return data.get("results", [])


hubspot_client = HubSpotClient()
