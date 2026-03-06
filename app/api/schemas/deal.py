from pydantic import BaseModel
from datetime import datetime


class DealOut(BaseModel):
    id: str
    name: str
    stage: str
    amount: float | None = None
    probability: float | None = None
    owner: str | None = None
    close_date: datetime | None = None
    account_id: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DealStageHistoryOut(BaseModel):
    from_stage: str | None = None
    to_stage: str
    changed_at: datetime

    model_config = {"from_attributes": True}
