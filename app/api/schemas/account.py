from pydantic import BaseModel
from datetime import datetime


class AccountOut(BaseModel):
    id: str
    name: str
    domain: str | None = None
    industry: str | None = None
    size: str | None = None
    region: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PersonOut(BaseModel):
    id: str
    name: str
    email: str | None = None
    title: str | None = None
    persona: str | None = None

    model_config = {"from_attributes": True}
