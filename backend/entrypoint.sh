#!/bin/sh
# Container start: (locally) create the schema, load the KB, then serve.
# In Azure the release deploys the SQL database project before the app starts.
set -e
if [ "${DATABASE_CREATE_SCHEMA:-0}" = "1" ]; then
  python -m app.scripts.init_db
fi
python -m app.scripts.sync_kb
if [ "${UVICORN_RELOAD:-0}" = "1" ]; then
  exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --reload
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
