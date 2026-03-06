from sqlalchemy import String, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin


class Account(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "accounts"

    name: Mapped[str] = mapped_column(String(255))
    domain: Mapped[str | None] = mapped_column(String(255), index=True)
    industry: Mapped[str | None] = mapped_column(String(128))
    size: Mapped[str | None] = mapped_column(String(64))
    region: Mapped[str | None] = mapped_column(String(128))
    hubspot_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, default=dict)

    persons: Mapped[list["Person"]] = relationship(back_populates="account", cascade="all, delete-orphan")
    deals: Mapped[list["Deal"]] = relationship(back_populates="account", cascade="all, delete-orphan")  # type: ignore[name-defined]
    signals: Mapped[list["Signal"]] = relationship(back_populates="account", cascade="all, delete-orphan")  # type: ignore[name-defined]


class Person(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "persons"

    account_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("accounts.id"))
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255), index=True)
    title: Mapped[str | None] = mapped_column(String(255))
    persona: Mapped[str | None] = mapped_column(String(128))
    hubspot_id: Mapped[str | None] = mapped_column(String(64), unique=True)

    account: Mapped["Account"] = relationship(back_populates="persons")
