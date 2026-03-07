from __future__ import annotations

from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.signal import Signal, SignalType

_BUYING_KEYWORDS = frozenset({
    "implement", "deploy", "migrate", "evaluate", "vendor selection",
    "rfp", "request for proposal", "procurement", "proof of concept",
    "poc", "pilot", "rollout", "integration", "adoption", "transition",
    "modernize", "upgrade", "replace", "consolidate",
})


async def _search_duckduckgo(query: str, client: httpx.AsyncClient) -> list[dict]:
    """Scrape DuckDuckGo HTML search results."""
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    results: list[dict] = []
    for r in soup.select(".result"):
        title_el = r.select_one(".result__title a, .result__a")
        snippet_el = r.select_one(".result__snippet")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        href = title_el.get("href", "")
        snippet = snippet_el.get_text(strip=True) if snippet_el else ""
        if title and snippet:
            results.append({"title": title, "url": href, "snippet": snippet})
    return results[:10]


async def detect_buying_signals_from_careers(
    account_id: str, careers_url: str, db: AsyncSession
) -> list[Signal]:
    """Scrape a careers page for buying-intent keywords."""
    account_result = await db.execute(select(Account).where(Account.id == account_id))
    account = account_result.scalar_one_or_none()
    if not account:
        return []

    signals: list[Signal] = []
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        try:
            resp = await client.get(careers_url, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()
        except httpx.HTTPError:
            return []

        text = resp.text.lower()
        matched_keywords = [kw for kw in _BUYING_KEYWORDS if kw in text]

        if matched_keywords:
            signal = Signal(
                account_id=account.id,
                type=SignalType.buying_intent,
                title=f"Buying intent keywords found on careers page ({len(matched_keywords)} matches)"[:512],
                summary=f"Keywords detected: {', '.join(matched_keywords)}"[:2000],
                url=careers_url,
                source="careers_page",
                relevance_score=min(len(matched_keywords) * 0.15, 1.0),
                raw_data={"keywords": matched_keywords, "url": careers_url},
            )
            db.add(signal)
            signals.append(signal)

    if signals:
        await db.commit()
    return signals


async def detect_funding_signals(account_id: str, db: AsyncSession) -> list[Signal]:
    """Search DuckDuckGo for recent funding announcements."""
    account_result = await db.execute(select(Account).where(Account.id == account_id))
    account = account_result.scalar_one_or_none()
    if not account:
        return []

    signals: list[Signal] = []
    queries = [
        f'"{account.name}" funding round',
        f'"{account.name}" raises series',
        f'"{account.name}" investment announcement',
    ]

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for query in queries:
            try:
                results = await _search_duckduckgo(query, client)
            except httpx.HTTPError:
                continue

            for item in results:
                relevance = 0.7
                snippet_lower = item["snippet"].lower()
                if any(w in snippet_lower for w in ("million", "series", "raised", "funding")):
                    relevance = 0.9

                signal = Signal(
                    account_id=account.id,
                    type=SignalType.buying_intent,
                    title=f"[Funding] {item['title']}"[:512],
                    summary=item["snippet"][:2000],
                    url=item["url"],
                    source="duckduckgo",
                    relevance_score=relevance,
                    raw_data={"query": query, "type": "funding"},
                )
                db.add(signal)
                signals.append(signal)

    if signals:
        await db.commit()
    return signals
