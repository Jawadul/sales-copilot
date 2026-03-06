from datetime import datetime
from sqlalchemy import String, Float, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin


class Deal(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "deals"

    account_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"))
    name: Mapped[str] = mapped_column(String(255))
    stage: Mapped[str] = mapped_column(String(64), default="prospecting")
    amount: Mapped[float | None] = mapped_column(Float)
    probability: Mapped[float | None] = mapped_column(Float)
    hubspot_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    owner: Mapped[str | None] = mapped_column(String(255))
    close_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    account: Mapped["Account"] = relationship(back_populates="deals")  # type: ignore[name-defined]
    stage_history: Mapped[list["DealStageHistory"]] = relationship(back_populates="deal", cascade="all, delete-orphan")


class DealStageHistory(Base, UUIDMixin):
    __tablename__ = "deal_stage_history"

    deal_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("deals.id"))
    from_stage: Mapped[str | None] = mapped_column(String(64))
    to_stage: Mapped[str] = mapped_column(String(64))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    deal: Mapped["Deal"] = relationship(back_populates="stage_history")
