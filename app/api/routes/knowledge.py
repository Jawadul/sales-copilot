from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.models.knowledge import DocType
from app.rag.indexer import index_document
from app.rag.retriever import search_knowledge

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/upload")
async def upload_document(
    doc_type: str = Form(...),
    title: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_session),
):
    content = (await file.read()).decode("utf-8")
    chunks = await index_document(title, content, DocType(doc_type), db)
    return {"title": title, "chunks_created": len(chunks)}


@router.get("/search")
async def search(q: str, doc_type: str | None = None, limit: int = 5, db: AsyncSession = Depends(get_session)):
    dt = DocType(doc_type) if doc_type else None
    results = await search_knowledge(q, db, doc_type=dt, limit=limit)
    return results
