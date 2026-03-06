from __future__ import annotations

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.signal import Signal, SignalType


async def scrape_press_page(account_id: str, press_url: str, db: AsyncSession) -> list[Signal]:
    """Scrape a company press/news page and extract press releases as signals."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(press_url, follow_redirects=True)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")
    signals: list[Signal] = []

    # Look for press release links
    press_elements = soup.select(
        "a[href*='press'], a[href*='news'], a[href*='blog'], "
        ".press-release, .news-item, article h2, article h3"
    )

    for elem in press_elements[:20]:
        title = elem.get_text(strip=True)[:512]
        link = elem.get("href", "")
        if not title or len(title) < 10:
            continue

        signal = Signal(
            account_id=account_id,
            type=SignalType.press,
            title=title,
            summary=f"Press release: {title}",
            url=link if link.startswith("http") else f"{press_url.rstrip('/')}/{link.lstrip('/')}",
            source=press_url,
            raw_data={"raw_text": title},
        )
        db.add(signal)
        signals.append(signal)

    if signals:
        await db.commit()
    return signals
