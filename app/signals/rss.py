from __future__ import annotations
from typing import Any

import feedparser
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.signal import Signal, SignalType
from app.models.account import Account


async def ingest_rss_feed(feed_url: str, db: AsyncSession) -> list[Signal]:
    """Parse an RSS feed and create signals for matching accounts."""
    feed = feedparser.parse(feed_url)
    signals: list[Signal] = []

    accounts_result = await db.execute(select(Account))
    accounts = accounts_result.scalars().all()
    domain_map = {a.domain: a for a in accounts if a.domain}

    for entry in feed.entries[:50]:
        title = entry.get("title", "")
        summary = entry.get("summary", "")
        link = entry.get("link", "")

        # Match against known account domains
        matched_account = None
        for domain, account in domain_map.items():
            if domain in title.lower() or domain in summary.lower() or domain in link.lower():
                matched_account = account
                break

        if matched_account:
            signal = Signal(
                account_id=matched_account.id,
                type=SignalType.news,
                title=title[:512],
                summary=summary[:2000],
                url=link,
                source=feed_url,
                raw_data={"published": entry.get("published", ""), "author": entry.get("author", "")},
            )
            db.add(signal)
            signals.append(signal)

    if signals:
        await db.commit()
    return signals
