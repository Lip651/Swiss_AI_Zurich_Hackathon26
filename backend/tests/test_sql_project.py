from app.scripts.export_sql_project import DEFAULT_DIR, table_files


def test_sql_project_is_up_to_date():
    """Fails when app/models.py changed but `make sql-project` was not run."""
    tables = DEFAULT_DIR / "dbo" / "Tables"
    assert tables.is_dir(), "Run `make sql-project`"
    wanted = table_files()
    have = {f"dbo/Tables/{p.name}" for p in tables.glob("*.sql")}
    assert have == set(wanted), "Run `make sql-project`"
    for rel, content in wanted.items():
        assert (DEFAULT_DIR / rel).read_text(encoding="utf-8") == content, f"{rel} is stale: run `make sql-project`"
