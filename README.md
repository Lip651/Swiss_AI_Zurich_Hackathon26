# Reinsurance Deal Triage

**Keeps underwriting, the CUO and the pricing team in sync on every reinsurance deal, from
submission to signed line.** A prototype of a reinsurer's underwriting triage process, built on
**synthetic data only**.

A broker submission arrives. An underwriting assistant sets the deal up (the AI pre-fills it from the
broker email), the underwriter submits it to a **fixed-rules gate**, and deals that need it are
triaged by the **CUO** in weekly 1:1s. Every contract is then **priced** by two actuaries, the deal is
**referred** to the right decision-maker, and the **offer** follows: quote, firm order terms, written
and signed line, SAP export.

![The CUO's triage queue](docs/images/deals/queue.png)

---

## What it does

| Step | What happens |
|---|---|
| **Submission setup** | Assistants create deals and contracts; the AI pre-fills the fields from a pasted broker email and ranks similar past contracts beside the form (one click copies a past deal) |
| **Gate** | Fixed, admin-editable rules per contract (size at our share in EUR, client and broker, line and territory, terms). Any hit → the whole deal needs triage. The AI never decides |
| **CUO triage** | Accept, accept with conditions, send back or reject, in the weekly 1:1 with each underwriter (flag + ad-hoc slot if the deadline is earlier). AI briefing per deal |
| **Priority (0–1)** | Weighted rules: deadline, size in EUR, client tier. Orders the queue and every 1:1 agenda |
| **Pricing** | A pricing lead assigns each contract to a first and a reviewing actuary, with suggestions by experience, continuity and workload. Roll-forwards skip the reviewer. Bundles and splits. Per-contract chat |
| **Referral** | Once everything is priced: a gate decides whether the CUO or the underwriter completes, reprices or declines |
| **Offer** | Optional quote → FOTs with offer deadline → reprice / decline / write → signed share or not taken up → SAP CSV export |
| **Messages** | Country-office, pricing and team channels, direct messages; AI-drafted escalations attached to a deal |
| **Team workload** | Each underwriter's deals by phase and deadline, actuaries against capacity, assistants' setups |
| **Knowledge base** | Admin: the guidelines the Copilot cites, embedding status, a test search, re-sync from files |
| **Deal Copilot** | ⌘K: answers from the underwriting guidelines and the deals you may see, with citations; refuses off-topic questions |
| **Dashboards** | Deal pipeline, triage rate, gate criteria; pricing on-time rate, durations by type, open work |

| ![AI pre-fill of a new deal](docs/images/deals/new-deal-prefill.png) | ![AI triage briefing](docs/images/deals/deal-briefing.png) |
|---|---|
| ![Weekly CUO 1:1s](docs/images/deals/meetings.png) | ![Pricing assignment help](docs/images/pricing/assign.png) |

### Roles

| Role | Does |
|---|---|
| **Underwriting assistant** | Creates deals, does the submission setup, picks the underwriter |
| **Underwriter** | Owns deals of their country offices: submits to the gate, completes or declines, attends the 1:1, runs the offer |
| **CUO** (one) | Triages deals, takes referrals above the thresholds |
| **Actuary** / **pricing lead** | Prices contracts (first actuary and reviewer); the lead assigns and prioritises |
| **Admin** | Gate, priority, referral and pricing rules, exchange rates |

There is no login in this prototype: use the persona button (top right) to act as anyone.

---

## Quick start (local, about 5 minutes)

**You need:** Docker Desktop (running), `git`, `make`, and, for the AI features, Azure OpenAI details from IT.

```bash
git clone https://github.com/Shivamm08/Swiss_AI_Zurich_Hackathon26.git
cd Swiss_AI_Zurich_Hackathon26
git checkout reinsurance-only

cp .env.example .env          # then fill in the AZURE_OPENAI_* values (optional)
make up                       # start everything with a local database (keep this terminal open)
```

In a **second terminal**, once the logs show `Application startup complete`:

```bash
make seed-deals               # 80 synthetic deals over 8 weeks + 3 years of pricing history
```

| Address | What |
|---|---|
| http://localhost:5173 | The app |
| http://localhost:8000/docs | API documentation (try every endpoint) |

No Azure OpenAI yet? Everything except the AI features works, and the triage briefing falls back to a
rule-based version. Stop the app with `Ctrl+C` or `make down`.

The AI features send deal text only to Azure OpenAI in your company's own tenant. What to ask IT
for: [Configuration](docs/wiki/04-Configuration.md#what-to-ask-it-for).

**Deploying?** The app runs on the company's internal Azure Container Apps platform, with Azure SQL
as its database: see [Deploying](docs/wiki/03-Setup-and-Running.md#deploying).

---

## Documentation

The full guide is the **[project wiki](docs/wiki/Home.md)**:

| Page | Read it when you want to… |
|---|---|
| [Reinsurance deal triage](docs/wiki/01-Reinsurance-Deal-Triage.md) | use the deal module: roles, gate, CUO triage, meetings, AI, dashboard |
| [Pricing](docs/wiki/02-Pricing.md) | follow pricing, referral and the offer |
| [Setup and running](docs/wiki/03-Setup-and-Running.md) | install, run, switch databases, deploy, fix common problems |
| [Configuration](docs/wiki/04-Configuration.md) | change settings in `.env` and the roster files |
| [Development workflow](docs/wiki/05-Development-Workflow.md) | contribute without breaking things |

Agreed requirements: [deals](docs/deals/SPEC.md), [pricing](docs/pricing/SPEC.md). Also:
[backend/README.md](backend/README.md), [frontend/README.md](frontend/README.md).

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (pyodbc), Pydantic v2 |
| AI | Azure OpenAI in the company tenant only: one chat deployment, one `text-embedding-3-small` deployment |
| Database | Its own Azure SQL database, with native `VECTOR` columns for the embeddings: SQL Server 2025 in Docker locally, or the DEV Azure SQL database. The schema is deployed as a SQL database project (`database/`) |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, React Router, lucide icons |
| Contract | OpenAPI → generated TypeScript types, so frontend and backend can't drift apart |
| Tooling | Docker Compose, Makefile, GitHub Actions CI |

## Everyday commands

| Command | What it does |
|---|---|
| `make up` | Start everything with a **local** SQL Server database |
| `make up-azure` | Start everything against the **DEV Azure SQL** database (`DATABASE_SERVER` + `DATABASE_NAME` in `.env`) |
| `make down` | Stop everything (data is kept) |
| `make reset-db` | Delete the local database (after a change to `models.py`) |
| `make seed-deals` / `make clear-deals` | Add / remove the synthetic demo deals and pricing history |
| `make test` | Backend tests + frontend lint and build |
| `make contract` | Regenerate API types after changing the backend API |
| `make sql-project` | Regenerate the SQL database project after changing `models.py` |
| `make logs` | Follow the backend logs |
| `make help` | List all commands |

## Repository layout

```
backend/        FastAPI app: deals, pricing, AI, synthetic roster and guidelines, tests
frontend/       React app (deal and pricing screens, Copilot, API client generated from the contract)
contracts/      openapi.json: the API contract, generated from the backend
database/       the SQL database project (one file per table), generated from backend/app/models.py
docs/deals/     agreed specification of deal triage, referral and offer
docs/pricing/   agreed specification of pricing
docs/wiki/      the project wiki
docs/images/    screenshots
```

## Team rules (short version)

1. **Never commit secrets.** Keys live only in `.env`.
2. **Synthetic data only.** Never commit real deal, cedent or people data.
3. **Changed the API?** Run `make contract` and commit the generated files.
4. **Changed `models.py`?** Run `make sql-project` and commit the generated SQL files with the model.
5. Work on a branch and open a pull request. Never force-push shared branches.

Details: [Development workflow](docs/wiki/05-Development-Workflow.md).
