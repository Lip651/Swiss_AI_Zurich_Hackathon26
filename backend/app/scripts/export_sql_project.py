"""python -m app.scripts.export_sql_project [DIR]   (make sql-project)

Writes the tables of app/models.py as the SQL database project the Azure release deploys (as a DACPAC):
one file per table under dbo/Tables/, with its indexes. models.py stays the single source of truth;
run this after every change to it and commit the result (tests/test_sql_project.py checks it).
"""

import sys
from pathlib import Path

from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401  (registers the tables)
from app.db import Base

DEFAULT_DIR = Path(__file__).parents[3] / "database" / "reinsurance-db"
HEADER = "-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.\n"


def _dialect() -> mssql.dialect:
    """Azure SQL as a connected engine would see it (offline, SQLAlchemy assumes a pre-2008 server)."""
    dialect = mssql.dialect(deprecate_large_types=True)
    dialect.server_version_info = (17, 0)
    dialect._setup_version_attributes()
    return dialect


def _sql(ddl) -> str:
    compiled = ddl.compile(dialect=_dialect(), schema_translate_map={None: "dbo"}, render_schema_translate=True)
    return "\n".join(line.rstrip() for line in str(compiled).strip().splitlines())


def table_files() -> dict[str, str]:
    """{relative path: content} for every table."""
    files = {}
    for table in Base.metadata.sorted_tables:
        parts = [_sql(CreateTable(table))]
        parts += [_sql(CreateIndex(index)) for index in sorted(table.indexes, key=lambda i: i.name)]
        files[f"dbo/Tables/{table.name}.sql"] = HEADER + "\n\nGO\n\n".join(parts) + ";\n"
    return files


def write(directory: Path) -> None:
    tables = directory / "dbo" / "Tables"
    tables.mkdir(parents=True, exist_ok=True)
    wanted = table_files()
    for stale in tables.glob("*.sql"):
        if f"dbo/Tables/{stale.name}" not in wanted:
            stale.unlink()
    for rel, content in wanted.items():
        (directory / rel).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    write(target)
    print(f"SQL project tables written to {target}")
