from pydantic import BaseModel
from datetime import datetime


class EventIngest(BaseModel):
    source: str
    type: str
    timestamp: datetime | None = None
    account_id: str | None = None
    person_id: str | None = None
    deal_id: str | None = None
    experiment_id: str | None = None
    variant_id: str | None = None
    metadata: dict | None = None


class EventOut(BaseModel):
    id: str
    source: str
    type: str
    timestamp: datetime
    account_id: str | None = None

    model_config = {"from_attributes": True}
