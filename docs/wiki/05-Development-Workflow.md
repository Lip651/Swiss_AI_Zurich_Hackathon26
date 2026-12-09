# 5 · Development workflow

## Git

- One feature per branch, then a pull request. Pull often.
- **Never force-push** a shared branch.
- Before every commit, check that no secret is staged:
  ```bash
  git status                                            # .env must not appear
  git diff --cached | grep -cE "sk-[A-Za-z0-9_-]{20,}"   # must print 0
  ```
- Don't commit generated or bulky files: `.idea/`, large CSVs, `node_modules/`.
- **Synthetic data only.** Never commit real deal, cedent or people data.

## The contract (keeping frontend and backend in sync)

After **any** change to a schema (`backend/app/schemas.py`, `app/deals/schemas.py`,
`app/pricing/schemas.py`) or a route:

```bash
make contract     # regenerates contracts/openapi.json and frontend/src/api/schema.d.ts
```

Commit both generated files with your change. The frontend's TypeScript build then shows every
place that needs updating. CI fails if the generated files are stale (`tests/test_contract.py`
and a diff check).

## Tests and checks

```bash
make test         # backend pytest + frontend lint and build
```

| Test file | Checks |
|---|---|
| `test_deals.py` | Gate criteria, priority, lifecycle transitions and access per role, meetings, dashboard figures, referral, offer |
| `test_pricing.py` | Pricing steps and access, due dates in working days, types and durations, priority and boosts, actuary ranking, scope (layers, merge, split), dashboard |
| `test_deal_ai.py` | Unified wording, renewal and cedent matching, past-contract ranking, citation filtering, rule-based briefing, guideline documents |
| `test_team.py` | Message channels, membership and deal visibility, underwriter and assistant workload |
| `test_llm.py` | Azure-only configuration, fallbacks, embedding size |
| `test_contract.py` | `contracts/openapi.json` is up to date |
| `test_sql_project.py` | The SQL database project in `database/` matches `models.py` |
| `test_sqlserver.py` | Against a real SQL Server with the demo data (CI, or `SQLSERVER_TESTS=1`): the T-SQL of the queries, `VECTOR` search, JSON filters, the deletes in `app/cascade.py` |

## Database changes

`backend/app/models.py` is the single source of truth for the schema. There are no migrations: the
company's Azure release pipeline builds the SQL database project `database/reinsurance-db/` (one
`dbo/Tables/<table>.sql` per table) into a DACPAC and deploys it to Azure SQL.

1. Edit `backend/app/models.py`.
2. `make sql-project` regenerates the SQL files in `database/reinsurance-db/` (never edit them by hand).
3. `make reset-db`, then `make up` (and `make seed-deals`): the local database is created from the new
   model. The backend never alters an existing table, so without the reset it keeps the old one.
4. Commit the model and the regenerated SQL files together. CI fails if they don't match
   (`tests/test_sql_project.py`), like the contract check.

SQL Server refuses foreign keys that give a table two cascade paths or cascade to their own table,
so only deleting a deal cascades in the database. If you add a relationship whose rows must go when
their parent is deleted, handle it in `backend/app/cascade.py`.

## CI (GitHub Actions)

On every push to `main` and every pull request (`.github/workflows/ci.yml`):
- **Backend**, against a SQL Server 2025 service: install, `pytest` (including the contract and SQL
  project checks), then `init_db` + `sync_kb` + `seed_deals`, then
  `SQLSERVER_TESTS=1 pytest tests/test_sqlserver.py`, then `seed_deals --clear`.
- **Frontend:** `npm ci`, regenerate API types and fail on diff, `lint`, `build`.

## Typical tasks

| Task | Where |
|---|---|
| Change a gate criterion | `backend/app/deals/gate.py` (+ the admin's defaults on the Rules page) |
| Change how deal priority is computed | `backend/app/deals/priority.py` (+ tests in `test_deals.py`) |
| Change the deal lifecycle | `backend/app/deals/domain.py` (`TRANSITIONS`), `deals/access.py` |
| Change pricing types, steps or durations | `backend/app/pricing/domain.py` |
| Change who is suggested as actuary | `backend/app/pricing/assignment.py` |
| Change the referral or offer flow | `backend/app/deals/referral.py`, `referral_flow.py`, `offer.py` |
| Change the AI pre-fill, briefing or Copilot | `backend/app/deals/ai.py`, `deals/knowledge.py` |
| Add a screen | `frontend/src/deals/pages/`, route in `frontend/src/App.tsx`, nav in `deals/DealsLayout.tsx` |
| Add an API field | schema → route → `make contract` → frontend |
| Change the demo data | `backend/app/scripts/seed_deals.py`, `seed_pricing.py`, then `make seed-deals` |
