from __future__ import annotations

import openai

from app.config import settings

_client: openai.AsyncOpenAI | None = None


def _get_client() -> openai.AsyncOpenAI:
    global _client
    if _client is None:
        _client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


async def embed_text(text: str) -> list[float]:
    """Generate embedding for a single text."""
    client = _get_client()
    resp = await client.embeddings.create(input=text, model=settings.EMBEDDING_MODEL)
    return resp.data[0].embedding


async def embed_batch(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a batch of texts."""
    client = _get_client()
    resp = await client.embeddings.create(input=texts, model=settings.EMBEDDING_MODEL)
    return [d.embedding for d in sorted(resp.data, key=lambda x: x.index)]
