# 4 · Configuration

All settings come from **`.env`** in the repo root (copy `.env.example`). The code is
`backend/app/config.py`. Empty values fall back to the defaults. Containers read `.env` only when
they're created, so after a change run `make down` then `make up` (or `make up-azure`).

**`.env` holds secrets and is git-ignored. Never put a real value in `.env.example`: the repo is public.**

## Database

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_SERVER` | – | Azure SQL server, e.g. `<server>.database.windows.net`. When set, the backend signs in with **Microsoft Entra** (no password) and ignores `DATABASE_URL`. `make up-azure` uses it |
| `DATABASE_NAME` | – | The Azure SQL database on that server |
| `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID` | – | For `make up-azure`: the shared DEV local-development identity that `DefaultAzureCredential` signs in with inside the container (ask IT; secret). In Azure, `AZURE_CLIENT_ID` selects the Container App's managed identity |
| `DATABASE_URL` | the local SQL Server container | A SQLAlchemy `mssql+pyodbc://` URL with a SQL login, used when `DATABASE_SERVER` is empty. `docker-compose.yml` sets it to the local container |
| `DATABASE_CREATE_SCHEMA` | `0` (`1` with `make up`) | Local only: create the database and missing tables on start (`app.scripts.init_db`; never alters an existing table). `make up-azure` sets it to `0`: Azure SQL gets its schema from the SQL database project |

## AI (Azure OpenAI)

Every AI feature runs on **Azure OpenAI in your company's own tenant**, and nothing else: one chat
deployment for the pre-fill, the triage briefing, the Deal Copilot and the message drafts, and one
embedding deployment for renewal matching, similar deals, the Copilot's search and the pricing link.
Without these settings the app runs without AI (no pre-fill; the briefing, Copilot answers and drafts
are rule-based; searches match words).

| Variable | Default | Notes |
|---|---|---|
| `AZURE_OPENAI_ENDPOINT` | – | e.g. `https://<resource>.openai.azure.com` |
| `AZURE_OPENAI_API_KEY` | – | Secret |
| `AZURE_OPENAI_API_VERSION` | `2024-10-21` | Must support structured outputs (`2024-08-01-preview` or later) |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | – | The deployment **name** of the chat model (e.g. a GPT-4.1 or GPT-4o deployment) |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | – | The deployment name of `text-embedding-3-small` (or `-large`). The app always asks for 1,536 dimensions, the size of the database columns |
| `LLM_TEMPERATURE` | – (model default) | Leave empty; some reasoning models reject other values |

### What to ask IT for

1. An **Azure OpenAI** (Azure AI Foundry) resource in the company tenant, in a region approved for
   confidential data (e.g. Switzerland North), with data kept in that region (a *Standard* or
   *Data Zone* deployment, not *Global*).
2. Two deployments on it:
   - a **chat model** that supports structured outputs, e.g. `gpt-4.1` or `gpt-4o` (`-mini` is enough to start);
   - **`text-embedding-3-small`**.
3. Their **endpoint**, an **API key**, and the two **deployment names**.
4. Network access from where the backend runs (if the resource is private, the backend must be inside
   the company network).

## Other

| Variable | Default | Notes |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:5173` | Browser origins that may call the API directly (comma-separated). Needed when the frontend is deployed elsewhere, e.g. your Vercel URL |
| `CORS_ORIGIN_REGEX` | – | A pattern of allowed origins, e.g. `https://.*\.vercel\.app` for every Vercel preview deployment |
| `DEALS_TIMEZONE` | `Europe/Zurich` | Time zone of the CUO's weekly 1:1s with the underwriters |
| `PORT` | `8000` | The port the backend listens on. Container platforms usually set it themselves |

### Frontend (build time)

| Variable | Where | What it does |
|---|---|---|
| `VITE_API_URL` | The frontend build's environment (deployed); `frontend/.env.production` for local production builds (git-ignored) | The deployed backend's URL, if it is on another origin. Empty = same origin. Public: it ends up in the JavaScript bundle, so never put a secret in a frontend env file. Local development needs none: Vite proxies `/api` |

## Files that act as configuration

| File | Edit it to… |
|---|---|
| `backend/app/kb/deals/people.yaml` | Change the synthetic roster: assistants, underwriters and their country offices, the CUO, actuaries, the admin |
| `backend/app/kb/deals/cedents.yaml` | Change the synthetic cedents (name, country, client tier) |
| `backend/app/kb/deals/guidelines.md` | Change the underwriting guidelines the Deal Copilot answers from |

They're loaded on every backend start. The gate, priority, pricing and referral rules are not files:
the admin edits them on the **Rules** page in the app.
