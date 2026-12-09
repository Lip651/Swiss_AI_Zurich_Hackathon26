# 3 · Setup and running

## Prerequisites

| Tool | Why | Check |
|---|---|---|
| **Docker Desktop**, running | Runs the database, backend and frontend | `docker info` prints a version |
| **git** | Get the code | `git --version` |
| **make** | Short commands | `make --version`. macOS: `xcode-select --install` if missing. Windows: use WSL2, or the raw commands below |
| **Azure OpenAI** details (optional) | The AI features (pre-fill, briefings, Copilot, renewal matching) | Without them everything else works; the briefing falls back to a rule-based version. What to ask IT for: [Configuration](04-Configuration.md#what-to-ask-it-for) |
| Free ports **5173, 8000, 14333** | Frontend, backend, local database | Stop anything else using them |

You don't need Python or Node on your machine: everything runs inside Docker.

## First-time setup

```bash
git clone https://github.com/Shivamm08/Swiss_AI_Zurich_Hackathon26.git
cd Swiss_AI_Zurich_Hackathon26

cp .env.example .env
```

For the AI features, open `.env` and fill in the Azure OpenAI values from IT (never in `.env.example`):

```
AZURE_OPENAI_ENDPOINT=https://<resource>.openai.azure.com
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_CHAT_DEPLOYMENT=<chat deployment name>
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=<embedding deployment name>
```

## Start, use, stop

```bash
make up                  # terminal 1: builds and starts everything (first build takes a few minutes)
make seed-deals          # terminal 2: once, after "Application startup complete"
```

Open http://localhost:5173.

`make seed-deals` creates 80 **synthetic** deals over the past 8 weeks and 3 years of simulated pricing
history (`make clear-deals` removes them; deals people create are never touched).

What happens on start:
1. The **local SQL Server 2025** container starts.
2. The **backend** creates the database and any missing tables, loads the deal roster, cedents and
   underwriting guidelines (creating embeddings if a key is set), then serves the API on port 8000.
3. The **frontend** dev server starts on port 5173 and forwards `/api/*` to the backend.

| I want to… | Command |
|---|---|
| Start again next time | `make up` (your data is kept) |
| Stop | `Ctrl+C` in terminal 1, or `make down` |
| Wipe the local database and start fresh | `make reset-db`, then `make up` and `make seed-deals` |
| See backend logs | `make logs` |

Without `make` (e.g. Windows without WSL), run:

```bash
# macOS/Linux shell
docker compose --profile local-db up --build --renew-anon-volumes
# another terminal
docker compose exec backend python -m app.scripts.seed_deals
```

## The database

The app has a database of its own, named `reinsurance`, holding only the deal and pricing tables. It
runs on **Azure SQL**; locally on **SQL Server 2025** in Docker
(`mcr.microsoft.com/mssql/server:2025-latest`, port 14333, volume `reinsurance_mssql`; the `sa`
password in `docker-compose.yml` is for that local container only). You don't create it yourself:
`make up` starts the container and the backend creates the database and every missing table on start
(`DATABASE_CREATE_SCHEMA=1` → `python -m app.scripts.init_db`). It never alters an existing table, so
after a change to `models.py` wipe it with `make reset-db`.

The embeddings are native `VECTOR(1536)` columns, ranked with `VECTOR_DISTANCE('cosine', …)`; JSON
values are stored as `NVARCHAR(MAX)`. Only deleting a deal cascades in the database (to its contracts,
files, chat, notifications and pricings); the other deletes that need to follow are done by
`backend/app/cascade.py`.

It is separate from the IT service-desk app's database (`triage`, on the other branches): never
point this app at that one.

| | Local (`make up`) | DEV Azure SQL (`make up-azure`) |
|---|---|---|
| Where the data lives | A Docker volume on your laptop | The DEV Azure SQL database |
| Who sees it | Only you | Everyone |
| Needs | Nothing extra | `DATABASE_SERVER` + `DATABASE_NAME` in `.env`, the corporate network, an Entra identity with access |
| Schema | Created by the backend on start | Deployed by the release (the SQL database project in `database/`) |
| Good for | Development and experiments | The shared demo data |

DEV Azure SQL details:
- Sign-in is **Microsoft Entra**, no password: the backend uses azure-identity's
  `DefaultAzureCredential`. In a container that means `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` and
  `AZURE_TENANT_ID` of the shared DEV local-development identity in `.env` (ask IT; never commit them).
- The backend never creates or changes tables there: the schema comes from the SQL database project,
  deployed by the company's Azure release pipeline. See
  [Development workflow → Database changes](05-Development-Workflow.md#database-changes).
- `make seed-deals` recreates the synthetic deals for **the whole team**.

## Deploying

The app is deployed to the company's internal **Azure Container Apps** platform, with **Azure SQL**
as its only database. The release deploys the SQL database project (`database/reinsurance-db/`, built
into a DACPAC) before the app starts; in Azure the backend signs in to the database with the
Container App's managed identity. The Azure OpenAI and CORS settings are the ones in
[Configuration](04-Configuration.md).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `service "backend" is not running` on `make seed-deals` | The app isn't started | Run `make up` first and wait for `Application startup complete` |
| `Invalid column name` or `Invalid object name` after pulling | `models.py` changed, but the backend never alters an existing local table | `make reset-db`, then `make up` and `make seed-deals`; see [Database changes](05-Development-Workflow.md#database-changes) |
| Frontend shows `Failed to resolve import "lucide-react"` (or another package) | Old `node_modules` in the container after a dependency change | `make down` then `make up` / `make up-azure` (they refresh dependencies). With plain docker: `docker compose up --build --renew-anon-volumes` |
| Pages stay empty right after starting | The backend is still creating the schema and syncing the deal data | Nothing: the frontend starts once the backend is healthy (compose healthcheck); reload the page |
| Briefings say **built by rules**, pre-fill says **No AI model is configured** | Azure OpenAI isn't configured | Fill in the `AZURE_OPENAI_*` values in `.env`, then `make down && make up`. `/api/health` shows `llm_configured` |
| `Bind for 0.0.0.0:5173 failed: port is already allocated` | Another app uses the port | Stop it, or stop an older copy of this stack (`docker ps`) |
| `make up-azure`: `DefaultAzureCredential failed` or `Login failed` | Missing or wrong `AZURE_*` values, no access to the DEV database, or not on the corporate network | Check `.env` (`DATABASE_SERVER`, `DATABASE_NAME`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID`) and the network |
| Backend fails with `set: Illegal option -` (Windows) | Script checked out with Windows line endings | The repo's `.gitattributes` prevents it; re-clone, or run `git add --renormalize .` |
| Changes to `.env` have no effect | Containers read `.env` only when created | `make down && make up` (not just a restart) |
