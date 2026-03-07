from __future__ import annotations

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.signal import Signal, SignalType

_TECH_KEYWORDS: dict[str, str] = {
    "kubernetes": "infrastructure",
    "k8s": "infrastructure",
    "terraform": "infrastructure",
    "docker": "infrastructure",
    "kafka": "data",
    "spark": "data",
    "snowflake": "data",
    "databricks": "data",
    "airflow": "data",
    "react": "frontend",
    "next.js": "frontend",
    "vue": "frontend",
    "angular": "frontend",
    "python": "backend",
    "golang": "backend",
    "rust": "backend",
    "java": "backend",
    "aws": "cloud",
    "azure": "cloud",
    "gcp": "cloud",
    "microservices": "architecture",
    "graphql": "api",
    "grpc": "api",
    "elasticsearch": "search",
    "redis": "cache",
    "postgresql": "database",
    "mongodb": "database",
    "machine learning": "ml",
    "ai": "ml",
    "llm": "ml",
}


async def detect_tech_stack_changes(
    account_id: str, careers_url: str, db: AsyncSession
) -> list[Signal]:
    """Parse job descriptions for tech keywords indicating stack changes."""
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

        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(separator=" ").lower()

        detected: dict[str, list[str]] = {}  # category -> keywords
        for keyword, category in _TECH_KEYWORDS.items():
            if keyword in text:
                detected.setdefault(category, []).append(keyword)

        if detected:
            all_keywords = [kw for kws in detected.values() for kw in kws]
            categories = list(detected.keys())

            signal = Signal(
                account_id=account.id,
                type=SignalType.tech_stack_change,
                title=f"Tech stack signals: {', '.join(categories)}"[:512],
                summary=f"Technologies detected in job postings: {', '.join(all_keywords)}"[:2000],
                url=careers_url,
                source="careers_page",
                relevance_score=min(len(all_keywords) * 0.1, 1.0),
                raw_data={
                    "technologies": all_keywords,
                    "categories": detected,
                    "url": careers_url,
                },
            )
            db.add(signal)
            signals.append(signal)

    if signals:
        await db.commit()
    return signals
