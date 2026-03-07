from fastapi import FastAPI
from app.api.routes import health, accounts, deals, signals, agents, experiments, events, knowledge, approvals, webhooks, intent

app = FastAPI(title="Sales Copilot", version="1.0.0", description="Agentic Internal CRM Copilot")

app.include_router(health.router)
app.include_router(accounts.router)
app.include_router(deals.router)
app.include_router(signals.router)
app.include_router(agents.router)
app.include_router(experiments.router)
app.include_router(events.router)
app.include_router(knowledge.router)
app.include_router(approvals.router)
app.include_router(webhooks.router)
app.include_router(intent.router)
