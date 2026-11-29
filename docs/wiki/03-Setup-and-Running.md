# 3 · Setup and running

## Prerequisites

| Tool | Why | Check |
|---|---|---|
| **Docker Desktop**, running | Runs the database, backend and frontend | `docker info` prints a version |
| **git** | Get the code | `git --version` |
| **make** | Short commands | `make --version`. macOS: `xcode-select --install` if missing. Windows: use WSL2, or the raw commands below |
| **Azure OpenAI** details (optional) | The AI features (pre-fill, briefings, Copilot, renewal matching) | Without them everything else works; the briefing falls back to a rule-based version. What to ask IT for: [Configuration](04-Configuration.md#what-to-ask-it-for) |
| Free ports **5173, 8000, 54322** | Frontend, backend, local database | Stop anything else using them |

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
make up-local            # terminal 1: builds and starts everything (first build takes a few minutes)
make seed-deals          # terminal 2: once, after "Application startup complete"
```

Open http://localhost:5173.

`make seed-deals` creates 80 **synthetic** deals over the past 8 weeks and 3 years of simulated pricing
history (`make clear-deals` removes them; deals people create are never touched).

What happens on start:
1. The **local Postgres** container starts (with the `pgvector` extension).
2. The **backend** applies database migrations, loads the deal roster, cedents and underwriting
   guidelines (creating embeddings if a key is set), then serves the API on port 8000.
3. The **frontend** dev server starts on port 5173 and forwards `/api/*` to the backend.

| I want to… | Command |
|---|---|
| Start again next time | `make up-local` (your data is kept) |
| Stop | `Ctrl+C` in terminal 1, or `make down` |
| Wipe the local database and start fresh | `docker compose --profile local-db down -v`, then `make up-local` and `make seed-deals` |
| See backend logs | `make logs` |

Without `make` (e.g. Windows without WSL), run:

```bash
# macOS/Linux shell
DATABASE_URL=postgresql+psycopg://postgres:postgres@db:5432/reinsurance docker compose --profile local-db up --build --renew-anon-volumes
# another terminal
docker compose exec backend python -m app.scripts.seed_deals
```

## The database

The app has a database of its own: a plain PostgreSQL database named `reinsurance` (with the
`pgvector` extension), holding only the deal and pricing tables. You don't create it yourself:
`make up-local` starts it in Docker (volume `reinsurance_pgdata`) and the backend creates every table
on its first start. Wipe it with `docker compose --profile local-db down -v`.

It is separate from the IT service-desk app's database (`triage`, on the other branches): never
point this app at that one. If the team needs a shared online database, create a **new, empty**
Supabase project for it (below).

| | Local (`make up-local`) | Supabase (`make up`) |
|---|---|---|
| Where the data lives | A Docker volume on your laptop | A Supabase project of its own |
| Who sees it | Only you | Everyone |
| Needs | Nothing extra | `DATABASE_URL` in `.env` (the **Session pooler** URI) |
| Start with | `make up-local` | `make up`, or plain `docker compose up --build` |
| Good for | Development and experiments | The shared demo data |

Supabase details:
- Create a **new project** at supabase.com (free plan is enough); it is empty, and the backend
  creates the tables and the `vector` extension on its first start. Don't reuse the IT app's project.
- Use the **Session pooler** URI (Supabase → Connect → Session pooler). The direct connection is
  IPv6-only and usually fails from Docker. Encode special characters in the password (`@` → `%40`).
- The backend **applies pending migrations on start**, so starting a newer version changes the
  shared schema for everyone. Read [Development workflow → Database changes](05-Development-Workflow.md#database-changes) first.
- `make seed-deals` recreates the synthetic deals for **the whole team**.

## Deploying (Vercel + Render)

The frontend is a static site (Vercel); the backend is a Docker web service (Render) that talks to
the shared Supabase. The browser calls the backend directly, so the Copilot streams without a proxy
in between.

**1. Backend on Render.** Only the backend goes on Render. New → Blueprint with `render.yaml`
(repo root), or a Web Service with **Root Directory `backend`**, runtime Docker, Dockerfile path
`./Dockerfile`, health check `/api/health`. Environment variables are below.

| Render build log says | Cause | Fix (Settings → Build & Deploy) |
|---|---|---|
| `node:22-alpine` … `"/package-lock.json": not found` | It's building the **frontend** Dockerfile | Dockerfile Path `./backend/Dockerfile` |
| `"/requirements.txt": not found` | Right Dockerfile, but the build **context** is the repo root | Docker Build Context Directory `./backend` (or Root Directory `backend` with Dockerfile Path `./Dockerfile`) |

Environment variables:

| Variable | Value |
|---|---|
| `DATABASE_URL` | The Supabase URL from your local `.env` |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_CHAT_DEPLOYMENT`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | From IT (the key never in git) |
| `CORS_ORIGINS` | Your Vercel URL, e.g. `https://triage-copilot.vercel.app` |
| `CORS_ORIGIN_REGEX` | Optional: `https://.*\.vercel\.app` to allow preview deployments |

The container listens on Render's `$PORT`, runs migrations and the deal data sync on start
(about 25 s), then answers `/api/health`. Note the service URL, e.g.
`https://triage-copilot-api.onrender.com`.

**2. Frontend on Vercel.** Import the repo with **root directory `frontend`** (framework Vite;
`frontend/vercel.json` sets the build and sends every path to `index.html`, so reloading
`/deals/123` works). Tell it where the backend is, either way:

set **`VITE_API_URL`** in Vercel → Settings → Environment Variables to the **Render** URL (not the
Vercel one), e.g. `https://triage-copilot-api.onrender.com`, then redeploy. `frontend/.env*` files are
git-ignored, so Vercel never sees a local `frontend/.env.production`; it's only for local production
builds. The value is read at **build** time (change it → redeploy) and is public, so nothing secret
belongs in the frontend. A trailing slash is tolerated.

**3. Check.** Open the Vercel URL: the deal queue should load. If it stays empty, open the browser
console: a CORS error means the Vercel URL is missing from
`CORS_ORIGINS`; a 404 on `/api/...` at the Vercel domain means `VITE_API_URL` is empty.

Render's free plan sleeps after inactivity; the first request then takes about a minute while the
backend wakes up. The frontend keeps retrying and loads everything once it answers.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `service "backend" is not running` on `make seed-deals` | The app isn't started | Run `make up-local` first and wait for `Application startup complete` |
| Backend exits with `Can't locate revision identified by '00XX'` | The database has one of *our* migrations your code doesn't have yet | Pull the latest branch; see [Database changes](05-Development-Workflow.md#database-changes) |
| Frontend shows `Failed to resolve import "lucide-react"` (or another package) | Old `node_modules` in the container after a dependency change | `make down` then `make up` / `make up-local` (they refresh dependencies). With plain docker: `docker compose up --build --renew-anon-volumes` |
| Pages stay empty right after starting | The backend is still applying migrations and syncing the deal data (about 20 s against Supabase) | Nothing: the frontend starts once the backend is healthy (compose healthcheck); reload the page |
| Briefings say **built by rules**, pre-fill says **No AI model is configured** | Azure OpenAI isn't configured | Fill in the `AZURE_OPENAI_*` values in `.env`, then `make down && make up-local`. `/api/health` shows `llm_configured` |
| `Bind for 0.0.0.0:5173 failed: port is already allocated` | Another app uses the port | Stop it, or stop an older copy of this stack (`docker ps`) |
| `password authentication failed` (Supabase) | Wrong or unencoded password | Check the URI; encode special characters |
| Backend fails with `set: Illegal option -` (Windows) | Script checked out with Windows line endings | The repo's `.gitattributes` prevents it; re-clone, or run `git add --renormalize .` |
| Changes to `.env` have no effect | Containers read `.env` only when created | `make down && make up-local` (not just a restart) |
