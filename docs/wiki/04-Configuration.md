# 4 · Configuration

All settings come from **`.env`** in the repo root (copy `.env.example`). The code is
`backend/app/config.py`. Empty values fall back to the defaults. Containers read `.env` only when
they're created, so after a change run `make down` then `make up-local` (or `make up`).

**`.env` holds secrets and is git-ignored. Never put a real value in `.env.example`: the repo is public.**

## Database

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | local Postgres | Shared Supabase: the **Session pooler** URI. `postgres://` and `postgresql://` are both accepted. `make up-local` overrides it with the local database |

## LLM providers

The app uses **Azure OpenAI** if configured, else **OpenAI**, else no AI (the AI features are then
unavailable and the briefing is rule-based).

| Variable | Default | Notes |
|---|---|---|
| `OPENAI_API_KEY` | – | Secret. Enables the AI features and embeddings |
| `OPENAI_CHAT_MODEL` | – | Default chat model. If empty, the first entry of `LLM_MODEL_CHOICES` is used |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embeddings are requested at 1,536 dimensions to match the database column |
| `LLM_MODEL_CHOICES` | – | Comma-separated models shown in the picker, e.g. `gpt-5.4-mini,gpt-5.5,gpt-6-sol,gpt-4.1-mini`. If empty, the picker lists every chat model your key can use |
| `LLM_TEMPERATURE` | – (model default) | Leave empty; some reasoning models reject other values |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` | – | Switch to Azure OpenAI (e.g. your company's own tenant, for real deal data) |
| `AZURE_OPENAI_API_VERSION` | `2024-10-21` | |
| `AZURE_OPENAI_CHAT_DEPLOYMENT`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | – | Azure uses deployment names instead of model ids |
| `APERTUS_API_KEY` | – | Optional: adds Swisscom's Apertus 1.5 70B to the picker. Keys from https://keymaker.ai-weeks.ch/ |
| `APERTUS_BASE_URL`, `APERTUS_MODEL` | hackathon product | Only change if Swisscom gives you different values |

## Other

| Variable | Default | Notes |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:5173` | Browser origins that may call the API directly (comma-separated). Needed when the frontend is deployed elsewhere, e.g. your Vercel URL |
| `CORS_ORIGIN_REGEX` | – | A pattern of allowed origins, e.g. `https://.*\.vercel\.app` for every Vercel preview deployment |
| `DEALS_TIMEZONE` | `Europe/Zurich` | Time zone of the CUO's weekly 1:1s with the underwriters |
| `PORT` | `8000` | The port the backend listens on. Hosts like Render set it themselves |

### Frontend (build time)

| Variable | Where | What it does |
|---|---|---|
| `VITE_API_URL` | Vercel → Environment Variables (deployed); `frontend/.env.production` for local production builds (git-ignored) | The deployed backend's URL, e.g. `https://triage-copilot-api.onrender.com`. Empty = same origin. Public: it ends up in the JavaScript bundle, so never put a secret in a frontend env file. Local development needs none: Vite proxies `/api` |

## Files that act as configuration

| File | Edit it to… |
|---|---|
| `backend/app/kb/deals/people.yaml` | Change the synthetic roster: assistants, underwriters and their country offices, the CUO, actuaries, the admin |
| `backend/app/kb/deals/cedents.yaml` | Change the synthetic cedents (name, country, client tier) |
| `backend/app/kb/deals/guidelines.md` | Change the underwriting guidelines the Deal Copilot answers from |

They're loaded on every backend start. The gate, priority, pricing and referral rules are not files:
the admin edits them on the **Rules** page in the app.
