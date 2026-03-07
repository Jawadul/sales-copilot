from __future__ import annotations

from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.signal import Signal, SignalType

_LEADERSHIP_TITLES = ["CTO", "VP Engineering", "VP Product", "Head of Engineering",
                       "Head of IT", "CIO", "CISO", "VP Technology", "Chief Architect"]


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


async def detect_leadership_changes(account_id: str, db: AsyncSession) -> list[Signal]:
    """Search for leadership changes at an account's company."""
    account_result = await db.execute(select(Account).where(Account.id == account_id))
    account = account_result.scalar_one_or_none()
    if not account:
        return []

    signals: list[Signal] = []
    queries = []
    for title in _LEADERSHIP_TITLES:
        queries.append(f'"{account.name}" new {title}')
        queries.append(f'"{account.name}" hires {title}')

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for query in queries:
            try:
                results = await _search_duckduckgo(query, client)
            except httpx.HTTPError:
                continue

            for item in results:
                snippet_lower = item["snippet"].lower()
                relevance = 0.6
                if any(w in snippet_lower for w in ("appointed", "hired", "joins", "promoted", "named")):
                    relevance = 0.85

                signal = Signal(
                    account_id=account.id,
                    type=SignalType.leadership_change,
                    title=f"[Leadership] {item['title']}"[:512],
                    summary=item["snippet"][:2000],
                    url=item["url"],
                    source="duckduckgo",
                    relevance_score=relevance,
                    raw_data={"query": query, "type": "leadership_change"},
                )
                db.add(signal)
                signals.append(signal)

    if signals:
        await db.commit()
    return signals
