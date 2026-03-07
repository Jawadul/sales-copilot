from __future__ import annotations
import inspect
import json
from typing import Any, Callable, get_type_hints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

_TOOL_REGISTRY: dict[str, "ToolDef"] = {}


class ToolDef:
    def __init__(self, name: str, description: str, func: Callable, schema: dict) -> None:
        self.name = name
        self.description = description
        self.func = func
        self.schema = schema

    def to_json_schema(self) -> dict:
        return {"name": self.name, "description": self.description, "parameters": self.schema}


def _python_type_to_json(t: Any) -> dict:
    origin = getattr(t, "__origin__", None)
    if t is str:
        return {"type": "string"}
    if t is int:
        return {"type": "integer"}
    if t is float:
        return {"type": "number"}
    if t is bool:
        return {"type": "boolean"}
    if origin is list:
        args = getattr(t, "__args__", (Any,))
        return {"type": "array", "items": _python_type_to_json(args[0])}
    if t is dict or origin is dict:
        return {"type": "object"}
    return {"type": "string"}


def tool(name: str | None = None, description: str = ""):
    """Decorator to register a function as an agent tool."""
    def decorator(func: Callable) -> Callable:
        tool_name = name or func.__name__
        tool_desc = description or (func.__doc__ or "").strip()
        hints = get_type_hints(func)
        sig = inspect.signature(func)
        properties = {}
        required = []
        for pname, param in sig.parameters.items():
            if pname in ("db", "session", "self", "cls"):
                continue
            ptype = hints.get(pname, str)
            origin = getattr(ptype, "__origin__", None)
            if origin is type(str | None):
                args = [a for a in ptype.__args__ if a is not type(None)]
                ptype = args[0] if args else str
            else:
                required.append(pname)
            properties[pname] = _python_type_to_json(ptype)

        schema = {"type": "object", "properties": properties, "required": required}
        td = ToolDef(tool_name, tool_desc, func, schema)
        _TOOL_REGISTRY[tool_name] = td
        func._tool_def = td
        return func
    return decorator


def get_tool(name: str) -> ToolDef | None:
    return _TOOL_REGISTRY.get(name)


def get_tools(names: list[str]) -> list[ToolDef]:
    return [_TOOL_REGISTRY[n] for n in names if n in _TOOL_REGISTRY]


def list_tools() -> list[str]:
    return list(_TOOL_REGISTRY.keys())


async def execute_tool(name: str, arguments: dict[str, Any], **extra_kwargs: Any) -> Any:
    td = _TOOL_REGISTRY.get(name)
    if not td:
        return {"error": f"Unknown tool: {name}"}
    sig = inspect.signature(td.func)
    kwargs = {}
    for pname in sig.parameters:
        if pname in arguments:
            kwargs[pname] = arguments[pname]
        elif pname in extra_kwargs:
            kwargs[pname] = extra_kwargs[pname]
    result = td.func(**kwargs)
    if inspect.isawaitable(result):
        result = await result
    if hasattr(result, "model_dump"):
        return result.model_dump()
    return result


# ---- Registered tools used by agents ----

@tool(name="get_account", description="Get account details by ID")
async def get_account(account_id: str, db: AsyncSession) -> dict:
    from app.models.account import Account
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        return {"error": "Account not found"}
    return {"id": str(account.id), "name": account.name, "domain": account.domain,
            "industry": account.industry, "size": account.size, "region": account.region}


@tool(name="get_account_signals", description="Get recent signals for an account")
async def get_account_signals(account_id: str, db: AsyncSession) -> list[dict]:
    from app.models.signal import Signal
    result = await db.execute(
        select(Signal).where(Signal.account_id == account_id).order_by(Signal.created_at.desc()).limit(20)
    )
    return [{"id": str(s.id), "type": s.type.value, "title": s.title, "summary": s.summary,
             "url": s.url, "source": s.source} for s in result.scalars().all()]


@tool(name="get_account_persons", description="Get contacts for an account")
async def get_account_persons(account_id: str, db: AsyncSession) -> list[dict]:
    from app.models.account import Person
    result = await db.execute(select(Person).where(Person.account_id == account_id))
    return [{"id": str(p.id), "name": p.name, "email": p.email, "title": p.title,
             "persona": p.persona} for p in result.scalars().all()]


@tool(name="get_person", description="Get person details by ID")
async def get_person(person_id: str, db: AsyncSession) -> dict:
    from app.models.account import Person
    result = await db.execute(select(Person).where(Person.id == person_id))
    p = result.scalar_one_or_none()
    if not p:
        return {"error": "Person not found"}
    return {"id": str(p.id), "name": p.name, "email": p.email, "title": p.title,
            "persona": p.persona, "account_id": str(p.account_id)}


@tool(name="get_deal", description="Get deal details by ID")
async def get_deal_tool(deal_id: str, db: AsyncSession) -> dict:
    from app.models.deal import Deal
    result = await db.execute(select(Deal).where(Deal.id == deal_id))
    d = result.scalar_one_or_none()
    if not d:
        return {"error": "Deal not found"}
    return {"id": str(d.id), "name": d.name, "stage": d.stage, "amount": d.amount,
            "probability": d.probability, "owner": d.owner, "account_id": str(d.account_id)}


@tool(name="get_deal_history", description="Get stage change history for a deal")
async def get_deal_history(deal_id: str, db: AsyncSession) -> list[dict]:
    from app.models.deal import DealStageHistory
    result = await db.execute(
        select(DealStageHistory).where(DealStageHistory.deal_id == deal_id)
        .order_by(DealStageHistory.changed_at.desc())
    )
    return [{"from": h.from_stage, "to": h.to_stage, "at": str(h.changed_at)} for h in result.scalars().all()]


@tool(name="get_account_deals", description="Get deals for an account")
async def get_account_deals(account_id: str, db: AsyncSession) -> list[dict]:
    from app.models.deal import Deal
    result = await db.execute(select(Deal).where(Deal.account_id == account_id))
    return [{"id": str(d.id), "name": d.name, "stage": d.stage, "amount": d.amount} for d in result.scalars().all()]


@tool(name="rag_search", description="Search the knowledge base for relevant documents")
async def rag_search(query: str, db: AsyncSession) -> list[dict]:
    from app.rag.retriever import search_knowledge
    return await search_knowledge(query, db)


@tool(name="hubspot_search", description="Search HubSpot for companies")
async def hubspot_search(query: str) -> list[dict]:
    from app.hubspot.client import hubspot_client
    return await hubspot_client.search_companies(query)


@tool(name="score_lead", description="Score a lead's propensity to convert")
async def score_lead_tool(account_id: str, db: AsyncSession) -> dict:
    from app.ml.lead_scoring import score_lead
    return await score_lead(account_id, db)


@tool(name="predict_win", description="Predict win probability for a deal")
async def predict_win_tool(deal_id: str, db: AsyncSession) -> dict:
    from app.ml.win_probability import predict_win
    return await predict_win(deal_id, db)


@tool(name="get_experiment_results", description="Get experiment results and metrics")
async def get_experiment_results(experiment_id: str, db: AsyncSession) -> dict:
    from app.experiments.analysis import analyze_experiment
    analysis = await analyze_experiment(experiment_id, db)
    return {
        "experiment": analysis.experiment_name,
        "winner": analysis.winner,
        "confidence": analysis.confidence_label,
        "recommendation": analysis.recommendation,
        "variants": [{"name": v.variant_name, "sent": v.sent, "replies": v.replies,
                       "reply_rate": v.reply_rate} for v in analysis.variants],
    }


@tool(name="get_experiment_metrics", description="Get detailed metrics rollup for an experiment")
async def get_experiment_metrics(experiment_id: str, db: AsyncSession) -> list[dict]:
    from app.models.event import MetricsRollup
    result = await db.execute(
        select(MetricsRollup).where(MetricsRollup.experiment_id == experiment_id)
        .order_by(MetricsRollup.computed_at.desc())
    )
    return [{"variant_id": str(m.variant_id), "impressions": m.impressions, "opens": m.opens,
             "replies": m.replies, "meetings": m.meetings_booked, "wins": m.wins,
             "losses": m.losses} for m in result.scalars().all()]


@tool(name="search_testimonials", description="Search the web for competitor testimonials and reviews for an account")
async def search_testimonials_tool(account_id: str, competitor_names: list[str] | None = None, db: AsyncSession = None) -> list[dict]:
    from app.signals.testimonials import search_competitor_testimonials
    signals = await search_competitor_testimonials(account_id, db, competitor_names=competitor_names)
    return [
        {
            "id": str(s.id),
            "competitor": s.raw_data.get("competitor", "") if s.raw_data else "",
            "title": s.title,
            "summary": s.summary,
            "url": s.url,
            "sentiment": s.raw_data.get("sentiment", "neutral") if s.raw_data else "neutral",
            "relevance_score": s.relevance_score,
        }
        for s in signals
    ]


@tool(name="get_buying_intent_score", description="Compute buying intent score for an account. Returns score, tier, components, and momentum.")
async def get_buying_intent_score(account_id: str, db: AsyncSession) -> dict:
    from app.intent_engine.scoring import compute_intent_score
    score = await compute_intent_score(account_id, db)
    return {
        "account_id": str(score.account_id),
        "score": score.score,
        "tier": score.tier.value,
        "components": score.components,
        "signal_count": score.signal_count,
        "momentum": score.momentum,
        "computed_at": str(score.computed_at),
    }


@tool(name="get_decision_makers", description="Get ranked decision makers for an account based on title authority scoring.")
async def get_decision_makers(account_id: str, db: AsyncSession) -> list[dict]:
    from app.intent_engine.authority import score_all_contacts
    from app.intent_engine.committee import rank_decision_makers
    await score_all_contacts(account_id, db)
    return await rank_decision_makers(account_id, db)


@tool(name="get_buying_committee", description="Build and return the buying committee graph for an account.")
async def get_buying_committee(account_id: str, db: AsyncSession) -> dict:
    from app.intent_engine.authority import score_all_contacts
    from app.intent_engine.committee import build_buying_committee
    await score_all_contacts(account_id, db)
    return await build_buying_committee(account_id, db)


@tool(name="detect_hiring_signals", description="Detect hiring spikes for an account. Returns spike info if threshold exceeded.")
async def detect_hiring_signals(account_id: str, db: AsyncSession) -> dict:
    from app.intent_engine.detector import detect_hiring_spike
    result = await detect_hiring_spike(account_id, db)
    return result or {"spike_detected": False, "count": 0, "titles": []}


@tool(name="get_intent_momentum", description="Get signal momentum for an account over a time window.")
async def get_intent_momentum(account_id: str, days: int = 30, db: AsyncSession = None) -> dict:
    from app.intent_engine.detector import detect_intent_momentum
    return await detect_intent_momentum(account_id, db, days=days)


@tool(name="list_experiments", description="List all experiments")
async def list_experiments_tool(db: AsyncSession) -> list[dict]:
    from app.models.experiment import Experiment
    result = await db.execute(select(Experiment).order_by(Experiment.created_at.desc()).limit(20))
    return [{"id": str(e.id), "name": e.name, "status": e.status.value,
             "goal_metric": e.goal_metric.value} for e in result.scalars().all()]
