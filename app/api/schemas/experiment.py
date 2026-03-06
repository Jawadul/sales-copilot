from pydantic import BaseModel
from datetime import datetime


class ExperimentCreate(BaseModel):
    name: str
    goal_metric: str
    target_segment: dict | None = None
    created_by: str | None = None


class ExperimentOut(BaseModel):
    id: str
    name: str
    goal_metric: str
    status: str
    target_segment: dict | None = None
    created_by: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class VariantOut(BaseModel):
    id: str
    name: str
    content: dict | None = None
    strategy_tags: list[str] | None = None

    model_config = {"from_attributes": True}


class DraftRequest(BaseModel):
    account_id: str
    person_id: str
