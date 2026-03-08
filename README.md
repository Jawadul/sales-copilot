# Sales Copilot

Agentic Internal CRM Copilot -- a production-quality Python FastAPI application with multi-agent runtime, HubSpot integration, signal ingestion, RAG knowledge base (pgvector), ML scoring, A/B experimentation system, buying intent intelligence, and CLI.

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

## Buying Intent Intelligence System

The intent engine scores accounts and contacts using real-time buying signals, builds buying committee graphs, and detects purchasing patterns.

### Intent Scoring Pipeline

```
Signals --> Component Scores --> Weighted Score --> Tier (HOT/WARM/COLD)
              (recency decay)     (momentum boost)
```

**Components & Weights:**
| Component | Weight | Signal Types |
|-----------|--------|-------------|
| Hiring | 30% | Job postings, team expansion |
| Funding | 20% | Funding rounds, investment |
| Tech Stack | 15% | Technology changes, migrations |
| Leadership | 15% | New hires in leadership roles |
| Engagement | 10% | Community activity, buying intent |
| Competitor Displacement | 10% | Testimonials, switching signals |

**Scoring formula:** Weighted sum with exponential recency decay (30-day half-life) and momentum boost (up to 20%).

**Tier thresholds:** HOT >= 0.70, WARM >= 0.40, COLD < 0.40

### Authority Scoring & Buying Committees

- **Authority scoring**: Maps job titles to authority scores (0-1) using keyword matching with word boundaries
- **Authority levels**: Decision Maker (>= 0.85), Champion (>= 0.70), Influencer (>= 0.50), User (>= 0.25), Gatekeeper (< 0.25)
- **Committee graph**: Infers org relationships (manages, reports_to, influences, collaborates_with) from authority score differentials
- **Decision maker ranking**: Ranks contacts by authority with recommended approach per level

### Pattern Detection

| Pattern | Trigger | Severity |
|---------|---------|----------|
| Expansion Mode | 3+ hiring AND 1+ funding in 60 days | HIGH |
| Transformation | 2+ tech_stack_change AND 1+ leadership_change | HIGH |
| Active Evaluation | 2+ buying_intent OR 1+ procurement | CRITICAL |
| Hiring Spike | 5+ hiring signals in 30 days | HIGH |

### Test the Intent Engine (No Docker Required)

```bash
# Run standalone test with SQLite
python test_intent.py
```

## Uno Platform Sales Pipeline

A complete prospect pipeline for selling Uno Platform + Studio Pro ($39/mo per seat) to .NET/C#/XAML teams.

### Quick Run

```bash
# Basic pipeline (10 accounts, terminal output)
python seed_uno_pipeline.py

# Full pipeline with visual HTML dashboard (20 accounts)
python uno_pipeline_full.py
# --> Opens uno_dashboard.html in your browser
```

### What It Does

1. **Seeds 20 prospect companies** matching Uno Platform's ICP across 12 industries (Fintech, Healthcare, Government, Defense, Automotive, Insurance, Retail, Energy, Telecom, Pharma, Construction, B2B SaaS)
2. **Seeds 83 contacts** with realistic decision-maker titles (CTO, VP Engineering, .NET Architect, etc.)
3. **Seeds 122 buying signals** (hiring, tech_stack_change, buying_intent, funding, leadership_change)
4. **Runs full intent pipeline**: scoring, authority, committees, pattern detection, hiring spikes, momentum
5. **Generates 3-touch email sequences** per prospect: cold outreach, case study follow-up, direct ask
6. **Builds competitive battle cards**: Uno vs MAUI, Avalonia, Flutter, Blazor with feature comparison, deal killers, and when-to-use guidance
7. **Calculates per-account ROI**: Annual savings, payback period, time-to-market improvement, codebases eliminated
8. **Outputs interactive HTML dashboard** with Chart.js charts, tabbed account cards, and 30-day action plan

### Visual Dashboard Features

- **Pipeline overview**: Bar chart of intent scores + doughnut chart of HOT/WARM/COLD distribution
- **Account cards**: Color-coded by tier with 5 tabs each:
  - **Team**: Buying committee with org relationship graph
  - **Patterns**: Detected buying patterns with severity and momentum
  - **Emails**: Preview all 3 touches with personalized copy
  - **Battle Cards**: Side-by-side competitor comparison
  - **ROI**: Savings estimate, Studio Pro licensing cost, payback period
- **30-Day Action Plan**: Week-by-week prioritized outreach calendar

### Outreach Strategy by Pain Point

| Pain Point | Email Subject | CTA |
|-----------|---------------|-----|
| WPF Migration | "Bring your WPF app to web & mobile without a rewrite" | Free 30-min migration assessment |
| WinForms Modernization | "Modernize your WinForms apps -- keep your .NET investment" | WinForms modernization roadmap session |
| Xamarin EOL | "Xamarin EOL is here -- your migration path is ready" | Free Xamarin-to-Uno migration + POC |
| WebAssembly | "Ship your .NET desktop app to the browser via WebAssembly" | Live WASM demo with your data model |
| Linux/.NET | ".NET apps on Linux + Web -- single codebase, FedRAMP ready" | Linux deployment POC workshop |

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

### Intent Engine Tools
| Tool | Description |
|------|-------------|
| `get_buying_intent_score` | Compute intent score with component breakdown |
| `get_decision_makers` | Score and rank contacts by authority |
| `get_buying_committee` | Build org relationship graph |
| `detect_hiring_signals` | Detect hiring spikes |
| `get_intent_momentum` | Measure signal velocity and direction |

### Experimentation System
- Deterministic variant assignment (domain+persona+week hash)
- Hidden attribution tokens in email drafts
- Wilson score confidence intervals for statistical analysis
- Auto winner declaration (CI non-overlap + min 30 samples)

### ML Scoring
- **Lead Scoring**: Logistic regression on account signals, contacts, engagement
- **Win Probability**: Gradient boosting on deal stage, amount, account features

## API Endpoints

- `GET /health` -- Health check
- `GET /accounts`, `GET /accounts/{id}`, `GET /accounts/{id}/signals`
- `GET /deals`, `GET /deals/{id}`, `GET /deals/{id}/history`
- `POST /agents/{name}/run` -- Run an agent
- `GET /agents/list` -- List agents
- `POST /experiments` -- Create experiment
- `POST /experiments/{id}/start` -- Start experiment
- `POST /experiments/{id}/analyze` -- Analyze results
- `POST /experiments/{id}/drafts` -- Generate draft
- `POST /events/ingest` -- Ingest events
- `POST /knowledge/upload` -- Upload documents
- `GET /knowledge/search?q=...` -- Search knowledge base
- `GET /approvals/pending` -- List pending approvals
- `POST /approvals/{id}/approve` -- Approve action
- `POST /webhooks/hubspot` -- HubSpot webhook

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
- **SQLite**: Supported for local testing (auto-patched in test scripts)

## Guardrails

- No competitor lies (must cite evidence)
- No pricing promises unless from pricing config
- Experiment variants differ in max 1-2 dimensions
- Draft-only outreach (never auto-sends)
- All agent actions logged to audit_logs
