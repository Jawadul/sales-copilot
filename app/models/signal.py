from sqlalchemy import String, Float, Text, Enum as SAEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin
import enum


class SignalType(str, enum.Enum):
    news = "news"
    hiring = "hiring"
    press = "press"
    funding = "funding"
    product = "product"
    testimonial = "testimonial"
    buying_intent = "buying_intent"
    leadership_change = "leadership_change"
    tech_stack_change = "tech_stack_change"
    community_activity = "community_activity"
    procurement = "procurement"


class Signal(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "signals"

    account_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"))
    type: Mapped[SignalType] = mapped_column(SAEnum(SignalType, name="signal_type"))
    title: Mapped[str] = mapped_column(String(512))
    summary: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(2048))
    source: Mapped[str | None] = mapped_column(String(255))
    relevance_score: Mapped[float | None] = mapped_column(Float)
    raw_data: Mapped[dict | None] = mapped_column(JSONB, default=dict)

    account: Mapped["Account"] = relationship(back_populates="signals")  # type: ignore[name-defined]
