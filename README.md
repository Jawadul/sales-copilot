# Sales Copilot

Agentic Internal CRM Copilot — a production-quality Python FastAPI application with multi-agent runtime, HubSpot integration, signal ingestion, RAG knowledge base (pgvector), ML scoring, A/B experimentation system, and CLI.

## Quick Start

```bash
# 1. Start infrastructure
docker compose up -d

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 4. Seed database (creates tables + demo data)
python scripts/seed.py

# 5. Start API server
uvicorn app.api.main:app --reload --port 8000

# 6. Run CLI
python -m app.cli.main agents list
python -m app.cli.main agents run account-intel --account <id>
```

## Architecture

### Agents (7)
| Agent | Purpose | Key Tools |
|-------|---------|-----------|
| account-intel | Company research + competitor mapping | get_account, rag_search, get_signals |
| outreach | Personalized email drafts (never sends) | get_account, score_lead, rag_search |
| inbound-triage | Score + route inbound leads | score_lead, get_account_deals |
| pipeline | Next-best-actions per deal stage | get_deal, predict_win |
| experiment-designer | Create A/B test variants | get_experiment_results, rag_search |
| experiment-analyst | Interpret results + recommend | get_experiment_metrics |
| feedback-labeler | Label objections from call notes | rag_search |

### Agent Runtime
- Tool-calling loop with budget enforcement (max turns + tokens)
- Dual LLM support: OpenAI (gpt-4o) + Anthropic (claude-sonnet-4) via `LLM_PROVIDER` config
- All runs logged to `audit_logs` table
- Approval-gated actions queue to `approval_requests`

### Experimentation System
- Deterministic variant assignment (domain+persona+week hash)
- Hidden attribution tokens in email drafts
- Wilson score confidence intervals for statistical analysis
- Auto winner declaration (CI non-overlap + min 30 samples)

### ML Scoring
- **Lead Scoring**: Logistic regression on account signals, contacts, engagement
- **Win Probability**: Gradient boosting on deal stage, amount, account features

## API Endpoints

- `GET /health` — Health check
- `GET /accounts`, `GET /accounts/{id}`, `GET /accounts/{id}/signals`
- `GET /deals`, `GET /deals/{id}`, `GET /deals/{id}/history`
- `POST /agents/{name}/run` — Run an agent
- `GET /agents/list` — List agents
- `POST /experiments` — Create experiment
- `POST /experiments/{id}/start` — Start experiment
- `POST /experiments/{id}/analyze` — Analyze results
- `POST /experiments/{id}/drafts` — Generate draft
- `POST /events/ingest` — Ingest events
- `POST /knowledge/upload` — Upload documents
- `GET /knowledge/search?q=...` — Search knowledge base
- `GET /approvals/pending` — List pending approvals
- `POST /approvals/{id}/approve` — Approve action
- `POST /webhooks/hubspot` — HubSpot webhook

## CLI Commands

```
copilot agents list
copilot agents run <name> --account <id>
copilot approvals list
copilot approvals approve <id>
copilot experiments create --name "..." --metric reply_rate --variants 2
copilot experiments start --id <id>
copilot experiments analyze --id <id>
copilot experiments report --id <id>
copilot feedback label --text ./notes.txt --deal-id <id>
copilot knowledge upload --type battlecard --file ./doc.md
```

## Infrastructure

- **Postgres + pgvector**: Port 5434 (vector similarity search)
- **Redis**: Port 6379 (caching, rate limiting)

## Guardrails

- No competitor lies (must cite evidence)
- No pricing promises unless from pricing config
- Experiment variants differ in max 1-2 dimensions
- Draft-only outreach (never auto-sends)
- All agent actions logged to audit_logs
