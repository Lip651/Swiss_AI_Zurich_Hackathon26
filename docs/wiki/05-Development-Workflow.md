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
| `test_deal_ai.py` | Unified wording, renewal and cedent matching, citation filtering, rule-based briefing, guideline documents |
| `test_team.py` | Message channels, membership and deal visibility, underwriter and assistant workload |
| `test_llm.py` | Model choice, default model, validation, Apertus routing |
| `test_contract.py` | `contracts/openapi.json` is up to date |

## Database changes

1. Edit `backend/app/models.py`.
2. `make migration m="describe the change"` against your **local** database (`make up-local`).
   Read the generated file in `backend/alembic/versions/` and fix anything autogenerate got wrong.
3. Commit and push the migration **before** anyone starts the new code against a shared database:
   the backend applies pending migrations on start, for everyone.

The history starts at `0001_initial_reinsurance_schema` (the deal and pricing tables only). Alembic
tracks it in its own table, `alembic_version_reinsurance`, so pointing the app at another app's
database by mistake fails instead of mixing the two histories.

## CI (GitHub Actions)

On every push to `main` and every pull request (`.github/workflows/ci.yml`):
- **Backend:** install, `pytest`, then `alembic upgrade head` + `alembic check` on a fresh Postgres
  (fails if `models.py` changed without a migration).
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
