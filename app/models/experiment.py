from datetime import datetime
from sqlalchemy import String, DateTime, Enum as SAEnum, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin
import enum


class ExperimentStatus(str, enum.Enum):
    draft = "draft"
    running = "running"
    paused = "paused"
    completed = "completed"


class GoalMetric(str, enum.Enum):
    reply_rate = "reply_rate"
    meeting_rate = "meeting_rate"
    open_rate = "open_rate"
    stage_progression = "stage_progression"
    win_rate = "win_rate"


class Experiment(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "experiments"

    name: Mapped[str] = mapped_column(String(255))
    goal_metric: Mapped[GoalMetric] = mapped_column(SAEnum(GoalMetric, name="goal_metric"))
    status: Mapped[ExperimentStatus] = mapped_column(
        SAEnum(ExperimentStatus, name="experiment_status"), default=ExperimentStatus.draft
    )
    target_segment: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    created_by: Mapped[str | None] = mapped_column(String(255))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    variants: Mapped[list["Variant"]] = relationship(back_populates="experiment", cascade="all, delete-orphan")
    assignments: Mapped[list["Assignment"]] = relationship(back_populates="experiment", cascade="all, delete-orphan")


class Variant(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "variants"

    experiment_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("experiments.id"))
    name: Mapped[str] = mapped_column(String(255))
    content: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    strategy_tags: Mapped[list[str] | None] = mapped_column(ARRAY(Text), default=list)

    experiment: Mapped["Experiment"] = relationship(back_populates="variants")


class Assignment(Base, UUIDMixin):
    __tablename__ = "assignments"

    experiment_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("experiments.id"))
    variant_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("variants.id"))
    account_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    person_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    deal_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    assignment_key: Mapped[str | None] = mapped_column(Text)

    experiment: Mapped["Experiment"] = relationship(back_populates="assignments")
    variant: Mapped["Variant"] = relationship()
