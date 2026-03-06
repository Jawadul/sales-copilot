from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.models.approval import ApprovalRequest, ApprovalStatus

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("/pending")
async def list_pending(db: AsyncSession = Depends(get_session)):
    result = await db.execute(
        select(ApprovalRequest).where(ApprovalRequest.status == ApprovalStatus.pending)
        .order_by(ApprovalRequest.created_at.desc())
    )
    return [{"id": str(a.id), "agent_name": a.agent_name, "action_type": a.action_type,
             "payload": a.payload, "requested_at": str(a.created_at)}
            for a in result.scalars().all()]


@router.post("/{approval_id}/approve")
async def approve(approval_id: str, resolved_by: str = "admin", db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id))
    req = result.scalar_one_or_none()
    if not req:
        raise HTTPException(404, "Approval request not found")
    req.status = ApprovalStatus.approved
    req.resolved_by = resolved_by
    req.resolved_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "approved"}


@router.post("/{approval_id}/reject")
async def reject(approval_id: str, resolved_by: str = "admin", db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id))
    req = result.scalar_one_or_none()
    if not req:
        raise HTTPException(404, "Approval request not found")
    req.status = ApprovalStatus.rejected
    req.resolved_by = resolved_by
    req.resolved_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "rejected"}
