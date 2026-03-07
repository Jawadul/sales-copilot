import asyncio
import typer
from typing import Optional

app = typer.Typer(name="copilot", help="Sales Copilot CLI")
agents_app = typer.Typer(help="Agent commands")
approvals_app = typer.Typer(help="Approval commands")
experiments_app = typer.Typer(help="Experiment commands")
feedback_app = typer.Typer(help="Feedback commands")
knowledge_app = typer.Typer(help="Knowledge base commands")
intent_app = typer.Typer(help="Buying intent commands")

app.add_typer(agents_app, name="agents")
app.add_typer(approvals_app, name="approvals")
app.add_typer(experiments_app, name="experiments")
app.add_typer(feedback_app, name="feedback")
app.add_typer(knowledge_app, name="knowledge")
app.add_typer(intent_app, name="intent")


def _run(coro):
    return asyncio.run(coro)


async def _get_db():
    from app.database import async_session
    async with async_session() as session:
        return session


# ---- Agents ----

@agents_app.command("run")
def agents_run(
    agent_name: str = typer.Argument(..., help="Agent name"),
    account: Optional[str] = typer.Option(None, "--account", help="Account ID"),
    deal: Optional[str] = typer.Option(None, "--deal", help="Deal ID"),
    person: Optional[str] = typer.Option(None, "--person", help="Person ID"),
    message: Optional[str] = typer.Option(None, "--message", "-m", help="Custom message"),
):
    """Run an agent."""
    async def _exec():
        from app.agents.runtime import AgentRuntime
        from app.api.routes.agents import AGENT_CONFIGS
        config = AGENT_CONFIGS.get(agent_name)
        if not config:
            typer.echo(f"Unknown agent: {agent_name}. Available: {list(AGENT_CONFIGS.keys())}")
            raise typer.Exit(1)

        db = await _get_db()
        runtime = AgentRuntime(config, db)
        context = {}
        if account:
            context["account_id"] = account
        if deal:
            context["deal_id"] = deal
        if person:
            context["person_id"] = person

        msg = message or f"Run {agent_name} analysis"
        if account:
            msg += f" for account {account}"
        if deal:
            msg += f" for deal {deal}"

        result = await runtime.run(msg, context=context)
        typer.echo(f"\n{'='*60}")
        typer.echo(f"Agent: {agent_name}")
        typer.echo(f"Turns: {result.turns} | Tokens: {result.tokens_used}")
        typer.echo(f"{'='*60}\n")
        typer.echo(result.output)

    _run(_exec())


@agents_app.command("list")
def agents_list():
    """List available agents."""
    from app.api.routes.agents import AGENT_CONFIGS
    for name, config in AGENT_CONFIGS.items():
        typer.echo(f"  {name:<25} tools={config.tools}")


# ---- Approvals ----

@approvals_app.command("list")
def approvals_list():
    """List pending approvals."""
    async def _exec():
        from sqlalchemy import select
        from app.models.approval import ApprovalRequest, ApprovalStatus
        db = await _get_db()
        result = await db.execute(
            select(ApprovalRequest).where(ApprovalRequest.status == ApprovalStatus.pending)
        )
        for a in result.scalars().all():
            typer.echo(f"  [{a.id}] {a.agent_name} → {a.action_type}")

    _run(_exec())


@approvals_app.command("approve")
def approvals_approve(approval_id: str = typer.Argument(...)):
    """Approve a pending request."""
    async def _exec():
        from sqlalchemy import select
        from datetime import datetime, timezone
        from app.models.approval import ApprovalRequest, ApprovalStatus
        db = await _get_db()
        result = await db.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id))
        req = result.scalar_one_or_none()
        if not req:
            typer.echo("Not found")
            raise typer.Exit(1)
        req.status = ApprovalStatus.approved
        req.resolved_by = "cli"
        req.resolved_at = datetime.now(timezone.utc)
        await db.commit()
        typer.echo(f"Approved: {approval_id}")

    _run(_exec())


# ---- Experiments ----

@experiments_app.command("create")
def experiments_create(
    name: str = typer.Option(..., "--name"),
    metric: str = typer.Option("reply_rate", "--metric"),
    variants: int = typer.Option(2, "--variants"),
    segment: Optional[str] = typer.Option(None, "--segment", help="key=value segment filter"),
):
    """Create a new experiment."""
    async def _exec():
        from app.models.experiment import Experiment, Variant, ExperimentStatus, GoalMetric
        db = await _get_db()
        segment_dict = {}
        if segment:
            k, v = segment.split("=", 1)
            segment_dict[k] = v

        exp = Experiment(
            name=name, goal_metric=GoalMetric(metric),
            status=ExperimentStatus.draft, target_segment=segment_dict,
        )
        db.add(exp)
        for i in range(variants):
            vname = "Control" if i == 0 else f"Variant {chr(65 + i)}"
            db.add(Variant(experiment_id=exp.id, name=vname, content={}, strategy_tags=[]))
        await db.commit()
        typer.echo(f"Created experiment: {exp.id} ({name})")

    _run(_exec())


@experiments_app.command("start")
def experiments_start(experiment_id: str = typer.Option(..., "--id")):
    """Start an experiment."""
    async def _exec():
        from sqlalchemy import select
        from app.models.experiment import Experiment, ExperimentStatus
        db = await _get_db()
        result = await db.execute(select(Experiment).where(Experiment.id == experiment_id))
        exp = result.scalar_one_or_none()
        if not exp:
            typer.echo("Not found")
            raise typer.Exit(1)
        exp.status = ExperimentStatus.running
        await db.commit()
        typer.echo(f"Started: {experiment_id}")

    _run(_exec())


@experiments_app.command("analyze")
def experiments_analyze(experiment_id: str = typer.Option(..., "--id")):
    """Analyze experiment results."""
    async def _exec():
        from app.workflows.experiment_analyze import analyze_experiment_workflow
        db = await _get_db()
        result = await analyze_experiment_workflow(experiment_id, db)
        typer.echo(f"\nExperiment Analysis")
        typer.echo(f"{'='*60}")
        stats = result["stats"]
        typer.echo(f"Winner: {stats['winner'] or 'None yet'}")
        typer.echo(f"Confidence: {stats['confidence']}")
        typer.echo(f"Recommendation: {stats['recommendation']}")
        for v in stats["variants"]:
            typer.echo(f"  {v['name']}: sent={v['sent']} replies={v['replies']} rate={v['reply_rate']:.1%} CI={v['ci']}")
        typer.echo(f"\n{result['interpretation']}")

    _run(_exec())


@experiments_app.command("report")
def experiments_report(experiment_id: str = typer.Option(..., "--id")):
    """Generate experiment report."""
    async def _exec():
        from app.experiments.analysis import analyze_experiment
        from app.experiments.engine import compute_rollup
        db = await _get_db()
        await compute_rollup(experiment_id, db)
        analysis = await analyze_experiment(experiment_id, db)
        typer.echo(f"\n{'='*60}")
        typer.echo(f"Experiment: {analysis.experiment_name}")
        typer.echo(f"Winner: {analysis.winner or 'Undetermined'}")
        typer.echo(f"Confidence: {analysis.confidence_label}")
        typer.echo(f"Recommendation: {analysis.recommendation}")
        typer.echo(f"{'='*60}")

    _run(_exec())


# ---- Feedback ----

@feedback_app.command("label")
def feedback_label(
    text: str = typer.Option(None, "--text", help="Text file path"),
    deal_id: Optional[str] = typer.Option(None, "--deal-id"),
    account_id: Optional[str] = typer.Option(None, "--account-id"),
):
    """Label feedback from text."""
    async def _exec():
        from app.workflows.feedback_ingest import label_feedback
        content = text
        if text and text.startswith("./"):
            with open(text) as f:
                content = f.read()
        db = await _get_db()
        result = await label_feedback(content or "", db, account_id=account_id, deal_id=deal_id)
        typer.echo(f"Feedback ID: {result['feedback_id']}")
        typer.echo(f"Labels: {result['labels']}")

    _run(_exec())


# ---- Knowledge ----

@knowledge_app.command("upload")
def knowledge_upload(
    doc_type: str = typer.Option(..., "--type"),
    file: str = typer.Option(..., "--file"),
):
    """Upload a document to the knowledge base."""
    async def _exec():
        from app.rag.indexer import index_document
        from app.models.knowledge import DocType
        with open(file) as f:
            content = f.read()
        title = file.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        db = await _get_db()
        chunks = await index_document(title, content, DocType(doc_type), db)
        typer.echo(f"Indexed {len(chunks)} chunks from {title}")

    _run(_exec())


# ---- Intent ----

@intent_app.command("score")
def intent_score(account_id: str = typer.Argument(..., help="Account ID")):
    """Compute and display intent score for an account."""
    async def _exec():
        from app.intent_engine.scoring import compute_intent_score
        db = await _get_db()
        score = await compute_intent_score(account_id, db)
        typer.echo(f"\nIntent Score for {account_id}")
        typer.echo(f"{'='*60}")
        typer.echo(f"Score: {score.score:.4f}  |  Tier: {score.tier.value.upper()}")
        typer.echo(f"Momentum: {score.momentum:+.4f}  |  Signals: {score.signal_count}")
        if score.components:
            typer.echo(f"\nComponents:")
            for k, v in score.components.items():
                bar = "█" * int(v * 20)
                typer.echo(f"  {k:<25} {v:.2f} {bar}")

    _run(_exec())


@intent_app.command("analyze")
def intent_analyze(account_id: str = typer.Argument(..., help="Account ID")):
    """Run the buying intent agent for an account."""
    async def _exec():
        from app.workflows.intent_analysis import analyze_account_intent
        db = await _get_db()
        result = await analyze_account_intent(account_id, db)
        typer.echo(f"\n{'='*60}")
        typer.echo(f"Buying Intent Analysis")
        typer.echo(f"Tokens: {result['tokens']} | Turns: {result['turns']}")
        typer.echo(f"{'='*60}\n")
        typer.echo(result["output"])

    _run(_exec())


@intent_app.command("top")
def intent_top(limit: int = typer.Option(10, "--limit", "-n", help="Number of accounts")):
    """Show top accounts by intent score."""
    async def _exec():
        from sqlalchemy import select
        from app.models.intent import AccountIntentScore
        db = await _get_db()
        result = await db.execute(
            select(AccountIntentScore).order_by(AccountIntentScore.score.desc()).limit(limit)
        )
        scores = result.scalars().all()
        if not scores:
            typer.echo("No intent scores computed yet. Run 'copilot intent refresh-all' first.")
            return
        typer.echo(f"\n{'Rank':<6}{'Account ID':<40}{'Score':<10}{'Tier':<8}{'Momentum':<12}{'Signals'}")
        typer.echo("-" * 90)
        for i, s in enumerate(scores, 1):
            typer.echo(f"{i:<6}{str(s.account_id):<40}{s.score:<10.4f}{s.tier.value:<8}{s.momentum:<+12.4f}{s.signal_count}")

    _run(_exec())


@intent_app.command("refresh-all")
def intent_refresh_all():
    """Recompute intent scores for all accounts."""
    async def _exec():
        from app.workflows.intent_refresh import refresh_all_intents
        db = await _get_db()
        typer.echo("Refreshing intent scores for all accounts...")
        results = await refresh_all_intents(db)
        typer.echo(f"Done. Refreshed {len(results)} accounts.")
        for r in results:
            typer.echo(f"  {r['account_id']}: score={r['intent_score']:.4f} tier={r['tier']} contacts={r['contacts_scored']}")

    _run(_exec())


@intent_app.command("hiring-spike")
def intent_hiring_spike(account_id: str = typer.Argument(..., help="Account ID")):
    """Run hiring spike detection workflow for an account."""
    async def _exec():
        from app.workflows.hiring_spike import hiring_spike_workflow
        db = await _get_db()
        result = await hiring_spike_workflow(account_id, db)
        if not result["spike_detected"]:
            typer.echo("No hiring spike detected for this account.")
            return
        typer.echo(f"\n{'='*60}")
        typer.echo(f"Hiring Spike Detected!")
        typer.echo(f"Postings: {result['hiring_count']}  |  Intent: {result['intent_score']:.4f} ({result['intent_tier']})")
        typer.echo(f"{'='*60}")
        if result.get("top_decision_makers"):
            typer.echo(f"\nTop Decision Makers:")
            for dm in result["top_decision_makers"]:
                typer.echo(f"  #{dm['rank']} {dm['name']} ({dm.get('title', 'N/A')}) — {dm['authority_level']}")
        typer.echo(f"\n{result['agent_analysis']}")

    _run(_exec())


if __name__ == "__main__":
    app()
