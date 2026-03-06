from datetime import datetime
from sqlalchemy import String, Integer, Float, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, UUIDMixin
import enum


class EventSource(str, enum.Enum):
    hubspot = "hubspot"
    web = "web"
    manual = "manual"
    system = "system"


class EventType(str, enum.Enum):
    email_sent = "email_sent"
    email_opened = "email_opened"
    email_replied = "email_replied"
    meeting_booked = "meeting_booked"
    deal_stage_changed = "deal_stage_changed"
    deal_won = "deal_won"
    deal_lost = "deal_lost"
    page_view = "page_view"
    form_submit = "form_submit"
    custom = "custom"


class Event(Base, UUIDMixin):
    __tablename__ = "events"

    source: Mapped[EventSource] = mapped_column(SAEnum(EventSource, name="event_source"))
    type: Mapped[EventType] = mapped_column(SAEnum(EventType, name="event_type"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    account_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True), index=True)
    person_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    deal_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    experiment_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    variant_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, default=dict)


class MetricsRollup(Base, UUIDMixin):
    __tablename__ = "metrics_rollups"

    experiment_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("experiments.id"))
    variant_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("variants.id"))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    opens: Mapped[int] = mapped_column(Integer, default=0)
    replies: Mapped[int] = mapped_column(Integer, default=0)
    meetings_booked: Mapped[int] = mapped_column(Integer, default=0)
    stage_progressions: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
