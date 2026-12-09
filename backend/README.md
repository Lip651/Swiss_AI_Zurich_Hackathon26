# Backend

FastAPI + SQLAlchemy 2 + Pydantic v2 on Azure SQL (SQL Server 2025 locally). It runs the deal
lifecycle (setup, gate, CUO triage, meetings), pricing, referral and offer, the AI features, and
serves every route under `/api`. See the [root README](../README.md) for running the whole app, and
the [wiki](../docs/wiki/Home.md) for how it works.

```
app/
  main.py             FastAPI app, routers
  config.py           every setting (read from .env)
  db.py               engine, sessions (Microsoft Entra sign-in for Azure SQL)
  dbtypes.py          the VECTOR column type
  models.py           database tables (deals, contracts, files, rules, people, cedents, guidelines,
                      pricings, pricing scope, contract chat, messages, notifications): the
                      schema's source of truth
  cascade.py          the deletes SQL Server won't cascade (only deleting a deal cascades in the database)
  schemas.py          shared API models (health, chat turns)
  llm.py              Azure OpenAI client (the only AI provider): chat and embeddings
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
  scripts/            init_db (local schema), sync_kb (runs on start), seed_deals, seed_pricing,
                      export_openapi, export_sql_project
tests/                pytest: deals, pricing, deal AI, messages and workload, llm, contract, SQL project,
                      SQL Server (test_sqlserver.py, needs a real database: SQLSERVER_TESTS=1)
```

## Common tasks

```bash
make test                                   # backend tests + frontend lint/build
docker compose exec backend pytest -q       # backend tests only
make contract                               # after changing a schema or a route
make sql-project                            # after changing models.py (then make reset-db + make up)
make seed-deals / make clear-deals          # synthetic demo deals and pricing history
```

Locally the backend creates the database and any missing tables on start (`DATABASE_CREATE_SCHEMA=1`:
`app.scripts.init_db`, which never alters an existing table), then loads the deal roster, cedents and
guidelines. In Azure the release deploys the SQL database project in `../database/` instead.
Details: [Development workflow](../docs/wiki/05-Development-Workflow.md),
[Configuration](../docs/wiki/04-Configuration.md).
