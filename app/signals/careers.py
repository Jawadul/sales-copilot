from __future__ import annotations

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.signal import Signal, SignalType
from app.models.account import Account


async def scrape_careers_page(account_id: str, careers_url: str, db: AsyncSession) -> list[Signal]:
    """Scrape a careers page and extract job postings as hiring signals."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(careers_url, follow_redirects=True)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")
    signals: list[Signal] = []

    # Common patterns for job listings
    job_elements = soup.select("a[href*='job'], a[href*='career'], a[href*='position'], .job-listing, .opening")
    if not job_elements:
        # Fallback: look for any list items within main content
        job_elements = soup.select("main li, .careers li, #jobs li")

    for elem in job_elements[:20]:
        title = elem.get_text(strip=True)[:512]
        link = elem.get("href", "")
        if not title or len(title) < 5:
            continue

        signal = Signal(
            account_id=account_id,
            type=SignalType.hiring,
            title=f"Hiring: {title}",
            summary=f"Job posting found on careers page: {title}",
            url=link if link.startswith("http") else f"{careers_url.rstrip('/')}/{link.lstrip('/')}",
            source=careers_url,
            raw_data={"raw_text": title},
        )
        db.add(signal)
        signals.append(signal)

    if signals:
        await db.commit()
    return signals
