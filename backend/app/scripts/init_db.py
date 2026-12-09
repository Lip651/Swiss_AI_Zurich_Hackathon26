"""python -m app.scripts.init_db  (local development only; runs at container start when DATABASE_CREATE_SCHEMA=1)

Creates the database if it is missing and every table that does not exist yet. It never alters an existing
table: after changing app/models.py, reset the local database (`make reset-db`).
In Azure the release deploys the SQL database project (database/) instead, and this script is not run.
"""

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

import app.models  # noqa: F401  (registers the tables)
from app.config import settings
from app.db import Base, engine


def ensure_database() -> None:
    url = make_url(settings.sqlalchemy_url)
    name = url.database
    if settings.database_entra_auth or not name:
        return
    master = create_engine(url.set(database="master"), isolation_level="AUTOCOMMIT")
    with master.connect() as conn:
        conn.exec_driver_sql(f"IF DB_ID(N'{name}') IS NULL CREATE DATABASE [{name}]")
    master.dispose()


if __name__ == "__main__":
    if settings.database_entra_auth:
        raise SystemExit("init_db is for the local SQL Server only: Azure SQL gets its schema from the SQL project")
    ensure_database()
    Base.metadata.create_all(engine)
    print(f"Schema ready: {len(Base.metadata.tables)} tables")
