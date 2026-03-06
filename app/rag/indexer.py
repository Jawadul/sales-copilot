from __future__ import annotations
import re
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import KnowledgeChunk, DocType
from app.rag.embeddings import embed_batch


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 200) -> list[str]:
    """Split text into overlapping chunks by paragraph boundaries."""
    paragraphs = re.split(r"\n\s*\n", text.strip())
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) > chunk_size and current:
            chunks.append(current.strip())
            # Keep overlap from end of current chunk
            words = current.split()
            overlap_words = words[-overlap // 5:] if len(words) > overlap // 5 else words
            current = " ".join(overlap_words) + "\n\n" + para
        else:
            current = current + "\n\n" + para if current else para

    if current.strip():
        chunks.append(current.strip())
    return chunks


async def index_document(
    title: str,
    content: str,
    doc_type: DocType,
    db: AsyncSession,
    metadata: dict | None = None,
) -> list[KnowledgeChunk]:
    """Chunk a document, embed it, and store in the knowledge base."""
    chunks = chunk_text(content)
    if not chunks:
        return []

    embeddings = await embed_batch(chunks)
    records: list[KnowledgeChunk] = []

    for i, (text, embedding) in enumerate(zip(chunks, embeddings)):
        chunk = KnowledgeChunk(
            doc_type=doc_type,
            title=f"{title} (chunk {i + 1}/{len(chunks)})",
            content=text,
            embedding=embedding,
            metadata_={"chunk_index": i, "total_chunks": len(chunks), **(metadata or {})},
        )
        db.add(chunk)
        records.append(chunk)

    await db.commit()
    return records
