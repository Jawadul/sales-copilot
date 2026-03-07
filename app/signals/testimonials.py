from __future__ import annotations

import re
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.signal import Signal, SignalType

_SEARCH_QUERIES = [
    '"{name}" testimonials',
    '"{name}" reviews G2',
    '"{name}" customer stories',
]

_NEGATIVE_SENTIMENT_WORDS = frozenset({
    "slow", "difficult", "frustrating", "expensive", "complicated",
    "poor", "lacking", "disappointing", "buggy", "unreliable",
    "clunky", "confusing", "overpriced", "limited", "downtime",
})

_POSITIVE_SENTIMENT_WORDS = frozenset({
    "great", "excellent", "love", "easy", "fast", "reliable",
    "intuitive", "powerful", "best", "amazing", "seamless",
    "efficient", "fantastic", "recommend", "helpful",
})


def _detect_sentiment(text: str) -> str:
    lower = text.lower()
    neg = sum(1 for w in _NEGATIVE_SENTIMENT_WORDS if w in lower)
    pos = sum(1 for w in _POSITIVE_SENTIMENT_WORDS if w in lower)
    if neg > pos:
        return "negative"
    if pos > neg:
        return "positive"
    return "neutral"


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


async def search_competitor_testimonials(
    account_id: str,
    db: AsyncSession,
    competitor_names: list[str] | None = None,
) -> list[Signal]:
    """Search the web for competitor testimonials and store as signals.

    If competitor_names is not provided, uses the account's metadata
    ``competitors`` field or falls back to an empty list.
    """
    account_result = await db.execute(select(Account).where(Account.id == account_id))
    account = account_result.scalar_one_or_none()
    if not account:
        return []

    if not competitor_names:
        meta = account.metadata_ or {}
        competitor_names = meta.get("competitors", [])

    if not competitor_names:
        return []

    signals: list[Signal] = []

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for comp_name in competitor_names:
            for query_template in _SEARCH_QUERIES:
                query = query_template.format(name=comp_name)
                try:
                    results = await _search_duckduckgo(query, client)
                except httpx.HTTPError:
                    continue

                for item in results:
                    sentiment = _detect_sentiment(item["snippet"])

                    # Relevance boost if account's industry appears in snippet
                    relevance = 0.5
                    if account.industry and account.industry.lower() in item["snippet"].lower():
                        relevance = 0.8

                    signal = Signal(
                        account_id=account.id,
                        type=SignalType.testimonial,
                        title=f"[{comp_name}] {item['title']}"[:512],
                        summary=item["snippet"][:2000],
                        url=item["url"],
                        source="duckduckgo",
                        relevance_score=relevance,
                        raw_data={
                            "competitor": comp_name,
                            "query": query,
                            "sentiment": sentiment,
                        },
                    )
                    db.add(signal)
                    signals.append(signal)

    if signals:
        await db.commit()
    return signals
