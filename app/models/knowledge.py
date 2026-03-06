from sqlalchemy import String, Text, Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector
from app.models.base import Base, UUIDMixin, TimestampMixin
from app.config import settings
import enum


class DocType(str, enum.Enum):
    battlecard = "battlecard"
    playbook = "playbook"
    case_study = "case_study"
    pricing = "pricing"
    objection_handler = "objection_handler"
    product_doc = "product_doc"


class KnowledgeChunk(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "knowledge_chunks"

    doc_type: Mapped[DocType] = mapped_column(SAEnum(DocType, name="doc_type"))
    title: Mapped[str] = mapped_column(String(512))
    content: Mapped[str] = mapped_column(Text)
    embedding = mapped_column(Vector(settings.EMBEDDING_DIM))
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, default=dict)
