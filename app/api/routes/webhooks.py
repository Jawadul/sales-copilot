from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.hubspot.webhooks import process_webhook_events, verify_signature

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/hubspot")
async def hubspot_webhook(request: Request, db: AsyncSession = Depends(get_session)):
    body = await request.body()
    signature = request.headers.get("X-HubSpot-Signature-v3", "")

    # In production, verify signature
    # if not verify_signature(body, signature):
    #     raise HTTPException(401, "Invalid signature")

    events = await request.json()
    if not isinstance(events, list):
        events = [events]

    count = await process_webhook_events(events, db)
    return {"processed": count}
