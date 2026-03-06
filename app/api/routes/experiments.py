from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from app.api.deps import get_session
from app.api.schemas.experiment import ExperimentCreate, ExperimentOut, DraftRequest
from app.models.experiment import Experiment, Variant, ExperimentStatus, GoalMetric
from app.experiments.engine import compute_rollup
from app.experiments.analysis import analyze_experiment
from app.workflows.outbound import draft_outreach
from app.workflows.experiment_analyze import analyze_experiment_workflow

router = APIRouter(prefix="/experiments", tags=["experiments"])


@router.post("", response_model=ExperimentOut)
async def create_experiment(body: ExperimentCreate, db: AsyncSession = Depends(get_session)):
    experiment = Experiment(
        name=body.name,
        goal_metric=GoalMetric(body.goal_metric),
        status=ExperimentStatus.draft,
        target_segment=body.target_segment,
        created_by=body.created_by,
    )
    db.add(experiment)
    # Create default variants
    for i, name in enumerate(["Control", "Variant B"]):
        variant = Variant(experiment_id=experiment.id, name=name, content={}, strategy_tags=[])
        db.add(variant)
    await db.commit()
    await db.refresh(experiment)
    return ExperimentOut.model_validate(experiment)


@router.get("", response_model=list[ExperimentOut])
async def list_experiments(db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Experiment).order_by(Experiment.created_at.desc()))
    return [ExperimentOut.model_validate(e) for e in result.scalars().all()]


@router.get("/{experiment_id}", response_model=ExperimentOut)
async def get_experiment(experiment_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Experiment).where(Experiment.id == experiment_id))
    exp = result.scalar_one_or_none()
    if not exp:
        raise HTTPException(404, "Experiment not found")
    return ExperimentOut.model_validate(exp)


@router.post("/{experiment_id}/start")
async def start_experiment(experiment_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Experiment).where(Experiment.id == experiment_id))
    exp = result.scalar_one_or_none()
    if not exp:
        raise HTTPException(404, "Experiment not found")
    exp.status = ExperimentStatus.running
    await db.commit()
    return {"status": "running"}


@router.post("/{experiment_id}/pause")
async def pause_experiment(experiment_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Experiment).where(Experiment.id == experiment_id))
    exp = result.scalar_one_or_none()
    if not exp:
        raise HTTPException(404, "Experiment not found")
    exp.status = ExperimentStatus.paused
    await db.commit()
    return {"status": "paused"}


@router.post("/{experiment_id}/analyze")
async def analyze(experiment_id: str, db: AsyncSession = Depends(get_session)):
    try:
        return await analyze_experiment_workflow(experiment_id, db)
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/{experiment_id}/drafts")
async def generate_draft(experiment_id: str, body: DraftRequest, db: AsyncSession = Depends(get_session)):
    # Get a variant for this account
    result = await db.execute(
        select(Variant).where(Variant.experiment_id == experiment_id).limit(1)
    )
    variant = result.scalar_one_or_none()
    variant_id = str(variant.id) if variant else None

    draft = await draft_outreach(
        body.account_id, body.person_id, db,
        experiment_id=experiment_id, variant_id=variant_id,
    )
    return draft
