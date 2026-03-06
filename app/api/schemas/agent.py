from pydantic import BaseModel


class AgentRunRequest(BaseModel):
    account_id: str | None = None
    person_id: str | None = None
    deal_id: str | None = None
    experiment_id: str | None = None
    message: str | None = None


class AgentRunResponse(BaseModel):
    output: str
    tokens_used: int
    turns: int
    approval_requested: bool = False
    approval_id: str | None = None
