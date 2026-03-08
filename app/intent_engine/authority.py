from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Person
from app.models.intent import ContactAuthorityScore, AuthorityLevel

TITLE_AUTHORITY: dict[str, float] = {
    "ceo": 0.98,
    "cto": 0.95,
    "cfo": 0.93,
    "cio": 0.93,
    "coo": 0.92,
    "president": 0.92,
    "founder": 0.90,
    "co-founder": 0.90,
    "svp": 0.88,
    "vp": 0.85,
    "vice president": 0.85,
    "head of": 0.78,
    "director": 0.75,
    "senior director": 0.80,
    "principal": 0.65,
    "senior manager": 0.60,
    "manager": 0.55,
    "team lead": 0.50,
    "lead": 0.48,
    "senior engineer": 0.40,
    "architect": 0.45,
    "engineer": 0.30,
    "developer": 0.28,
    "analyst": 0.25,
    "coordinator": 0.20,
    "specialist": 0.22,
    "associate": 0.18,
    "intern": 0.05,
    "assistant": 0.15,
}


def _normalize_title(title: str | None) -> tuple[float, str]:
    """Return (score, normalized_title) using keyword matching."""
    if not title:
        return 0.0, "unknown"

    lower = title.lower().strip()

    # Check matches, longest keyword first to prefer specific matches
    best_score = 0.0
    best_match = "unknown"
    for keyword, score in sorted(TITLE_AUTHORITY.items(), key=lambda x: -len(x[0])):
        # Use word boundary check to avoid "director" matching "cto"
        import re
        pattern = r'(?:^|[\s,/\-])' + re.escape(keyword) + r'(?:$|[\s,/\-])'
        if re.search(pattern, lower) or lower == keyword:
            if score > best_score:
                best_score = score
                best_match = keyword
    return best_score, best_match


def _classify_authority(score: float) -> AuthorityLevel:
    if score >= 0.85:
        return AuthorityLevel.decision_maker
    if score >= 0.70:
        return AuthorityLevel.champion
    if score >= 0.50:
        return AuthorityLevel.influencer
    if score >= 0.25:
        return AuthorityLevel.user
    return AuthorityLevel.gatekeeper


async def score_contact_authority(person_id: str, db: AsyncSession) -> ContactAuthorityScore:
    """Score a single contact's authority and persist."""
    result = await db.execute(select(Person).where(Person.id == person_id))
    person = result.scalar_one_or_none()
    if not person:
        raise ValueError(f"Person {person_id} not found")

    score, normalized = _normalize_title(person.title)
    level = _classify_authority(score)
    is_dm = level == AuthorityLevel.decision_maker
    is_champion = level == AuthorityLevel.champion

    reasoning = f"Title '{person.title}' matched '{normalized}' (score={score:.2f})"

    authority = ContactAuthorityScore(
        person_id=person.id,
        account_id=person.account_id,
        authority_score=round(score, 4),
        authority_level=level,
        title_normalized=normalized,
        is_decision_maker=is_dm,
        is_champion=is_champion,
        reasoning=reasoning,
    )
    db.add(authority)
    await db.commit()
    await db.refresh(authority)
    return authority


async def score_all_contacts(account_id: str, db: AsyncSession) -> list[ContactAuthorityScore]:
    """Score all contacts for an account."""
    result = await db.execute(select(Person).where(Person.account_id == account_id))
    persons = result.scalars().all()

    scores = []
    for person in persons:
        score = await score_contact_authority(str(person.id), db)
        scores.append(score)
    return scores
