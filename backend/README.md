# Backend

FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2 on PostgreSQL with pgvector. It runs the deal
lifecycle (setup, gate, CUO triage, meetings), pricing, referral and offer, the AI features, and
serves every route under `/api`. See the [root README](../README.md) for running the whole app, and
the [wiki](../docs/wiki/Home.md) for how it works.

```
app/
  main.py             FastAPI app, routers
  config.py           every setting (read from .env)
  db.py               engine, sessions
  models.py           database tables (deals, contracts, files, rules, people, cedents, guidelines,
                      pricings, pricing scope, contract chat, messages, notifications)
  schemas.py          shared API models (health, model picker, chat turns)
  llm.py              OpenAI / Azure / Apertus clients, model choice, embeddings
  api/
    deals.py          /api/deals: setup, gate, CUO decision, meetings, referral, offer, rules, dashboard
    deal_ai.py        AI pre-fill, renewal matching, similar deals, triage briefing, Deal Copilot
    deal_chat.py      the chat of each contract (underwriter + actuaries), notifications
    messages.py       team channels, direct messages, AI-drafted escalations about a deal
    team.py           team workload, knowledge base screen (admin)
    pricing.py        the pricing lead's queue, assignment, the two actuaries' loop, due dates
    system.py         health, available models
    deps.py           model validation
  deals/              lifecycle (domain.py), access, gate, priority, meetings, referral, offer, AI,
                      knowledge (embeddings, unified wording), dashboard, schemas
  pricing/            pricing loop (domain.py), access, assignment help, priority, scope, history
                      matching, dashboard, schemas
  kb/deals/           synthetic roster (people.yaml), cedents (cedents.yaml), guidelines.md
  scripts/            sync_kb (runs on start), seed_deals, seed_pricing, export_openapi
alembic/versions/     migrations (version table: alembic_version_reinsurance)
tests/                pytest: deals, pricing, deal AI, messages and workload, llm, contract
```

## Common tasks

```bash
make test                                   # backend tests + frontend lint/build
docker compose exec backend pytest -q       # backend tests only
make contract                               # after changing a schema or a route
make migration m="describe the change"      # after changing models.py
make seed-deals / make clear-deals          # synthetic demo deals and pricing history
```

The backend runs `alembic upgrade head` and loads the deal roster, cedents and guidelines on every
start. Details: [Development workflow](../docs/wiki/05-Development-Workflow.md),
[Configuration](../docs/wiki/04-Configuration.md).
