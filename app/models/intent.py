import enum
import uuid
from datetime import datetime

from sqlalchemy import String, Float, Integer, Text, Boolean, Enum as SAEnum, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDMixin, TimestampMixin


class IntentTier(str, enum.Enum):
    hot = "hot"
    warm = "warm"
    cold = "cold"


class AuthorityLevel(str, enum.Enum):
    champion = "champion"
    decision_maker = "decision_maker"
    influencer = "influencer"
    user = "user"
    gatekeeper = "gatekeeper"


class EdgeType(str, enum.Enum):
    reports_to = "reports_to"
    influences = "influences"
    collaborates_with = "collaborates_with"
    manages = "manages"


class AccountIntentScore(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "account_intent_scores"

    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"), index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    tier: Mapped[IntentTier] = mapped_column(SAEnum(IntentTier, name="intent_tier"), default=IntentTier.cold)
    components: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    signal_count: Mapped[int] = mapped_column(Integer, default=0)
    momentum: Mapped[float] = mapped_column(Float, default=0.0)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ContactAuthorityScore(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "contact_authority_scores"

    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("persons.id"), index=True)
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"), index=True)
    authority_score: Mapped[float] = mapped_column(Float, default=0.0)
    authority_level: Mapped[AuthorityLevel] = mapped_column(
        SAEnum(AuthorityLevel, name="authority_level"), default=AuthorityLevel.user
    )
    title_normalized: Mapped[str | None] = mapped_column(String(255))
    is_decision_maker: Mapped[bool] = mapped_column(Boolean, default=False)
    is_champion: Mapped[bool] = mapped_column(Boolean, default=False)
    reasoning: Mapped[str | None] = mapped_column(Text)


class BuyingCommitteeEdge(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "buying_committee_edges"

    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"), index=True)
    from_person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("persons.id"))
    to_person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("persons.id"))
    edge_type: Mapped[EdgeType] = mapped_column(SAEnum(EdgeType, name="edge_type"))
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    source: Mapped[str | None] = mapped_column(String(255))


class IntentEvent(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "intent_events"

    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(128))
    severity: Mapped[str] = mapped_column(String(32), default="info")
    title: Mapped[str] = mapped_column(String(512))
    detail: Mapped[str | None] = mapped_column(Text)
    raw_data: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    signal_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("signals.id"), nullable=True)


class DecisionMakerRanking(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "decision_maker_rankings"

    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"), index=True)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("persons.id"))
    rank: Mapped[int] = mapped_column(Integer)
    authority_score: Mapped[float] = mapped_column(Float, default=0.0)
    engagement_score: Mapped[float] = mapped_column(Float, default=0.0)
    recommended_approach: Mapped[str | None] = mapped_column(Text)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
