import struct
from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(settings.sqlalchemy_url, pool_pre_ping=True, pool_recycle=1800)

if settings.database_entra_auth:
    # Azure SQL with Microsoft Entra ID, no password: the Container App's managed identity in Azure
    # (AZURE_CLIENT_ID), the shared local-development identity or `az login` locally. A fresh token for
    # every new connection (the credential caches it until shortly before it expires).
    from azure.identity import DefaultAzureCredential

    _credential = DefaultAzureCredential()
    SQL_COPT_SS_ACCESS_TOKEN = 1256  # msodbcsql.h

    @event.listens_for(engine, "do_connect")
    def _entra_token(dialect, conn_rec, cargs, cparams) -> None:
        token = _credential.get_token("https://database.windows.net/.default").token.encode("utf-16-le")
        cparams["attrs_before"] = {SQL_COPT_SS_ACCESS_TOKEN: struct.pack(f"<I{len(token)}s", len(token), token)}


SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    # Named constraints and indexes: the SQL database project (DACPAC) compares objects by name.
    metadata = MetaData(naming_convention={
        "ix": "IX_%(table_name)s_%(column_0_N_name)s",
        "uq": "UQ_%(table_name)s_%(column_0_N_name)s",
        "fk": "FK_%(table_name)s_%(column_0_N_name)s",
        "pk": "PK_%(table_name)s",
    })


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
