from __future__ import annotations
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import KnowledgeChunk, DocType
from app.rag.embeddings import embed_text


async def search_knowledge(
    query: str,
    db: AsyncSession,
    doc_type: DocType | None = None,
    limit: int = 5,
) -> list[dict]:
    """Search knowledge base using pgvector cosine similarity."""
    query_embedding = await embed_text(query)

    stmt = (
        select(
            KnowledgeChunk,
            KnowledgeChunk.embedding.cosine_distance(query_embedding).label("distance"),
        )
        .order_by("distance")
        .limit(limit)
    )

    if doc_type:
        stmt = stmt.where(KnowledgeChunk.doc_type == doc_type)

    result = await db.execute(stmt)
    rows = result.all()

    return [
        {
            "id": str(chunk.id),
            "title": chunk.title,
            "content": chunk.content,
            "doc_type": chunk.doc_type.value,
            "score": round(1 - distance, 4),
            "metadata": chunk.metadata_,
        }
        for chunk, distance in rows
    ]
