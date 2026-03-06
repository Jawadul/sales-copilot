from sqlalchemy import String, Text, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, UUIDMixin, TimestampMixin
import enum


class FeedbackSource(str, enum.Enum):
    call_notes = "call_notes"
    email = "email"
    survey = "survey"
    manual = "manual"


class Feedback(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "feedback"

    source: Mapped[FeedbackSource] = mapped_column(SAEnum(FeedbackSource, name="feedback_source"))
    account_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True), index=True)
    deal_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    text: Mapped[str] = mapped_column(Text)
    labels: Mapped[dict | None] = mapped_column(JSONB, default=dict)
