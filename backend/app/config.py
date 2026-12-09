from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

LlmProvider = Literal["azure", "none"]


class Settings(BaseSettings):
    # Reads backend/.env or the repo-root .env (the one docker compose uses).
    # Empty values (e.g. `LLM_TEMPERATURE=`) fall back to the defaults below.
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore", env_ignore_empty=True)

    # Database: Azure SQL (SQL Server 2025 locally). Either
    #   DATABASE_SERVER + DATABASE_NAME: Microsoft Entra sign-in, no password (Azure, the DEV database), or
    #   DATABASE_URL: a SQLAlchemy URL with a SQL login (the local SQL Server container).
    database_server: str | None = None  # e.g. <server>.database.windows.net
    database_name: str | None = None
    database_url: str = ("mssql+pyodbc://sa:Local_Dev_Pa55word@localhost:14333/reinsurance"
                         "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes")
    # Local only: create missing tables at startup. In Azure the release deploys the SQL project instead.
    database_create_schema: bool = False
    cors_origins: str = "http://localhost:5173"  # comma-separated exact origins
    cors_origin_regex: str | None = None  # e.g. https://.*\.vercel\.app for every Vercel preview URL

    # AI: Azure OpenAI in the company's own tenant, and nothing else. Without the endpoint and key
    # (or without a deployment) the AI features fall back to their rule-based versions.
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_chat_deployment: str | None = None
    azure_openai_embedding_deployment: str | None = None

    # Unset = provider default (some reasoning models only accept the default).
    llm_temperature: float | None = None
    embedding_dim: int = 1536

    kb_dir: Path = Path(__file__).parent / "kb"

    # Deal module: the time zone of the CUO's weekly 1:1s with the underwriters
    deals_timezone: str = "Europe/Zurich"

    @property
    def database_entra_auth(self) -> bool:
        return bool(self.database_server)

    @property
    def sqlalchemy_url(self) -> str:
        if not self.database_entra_auth:
            return self.database_url
        odbc = (f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{self.database_server},1433;"
                f"Database={self.database_name};Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30")
        return "mssql+pyodbc:///?odbc_connect=" + quote_plus(odbc)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_provider(self) -> LlmProvider:
        return "azure" if self.azure_openai_endpoint and self.azure_openai_api_key else "none"

    @property
    def chat_model(self) -> str | None:
        """The Azure chat deployment every AI feature uses (None = rule-based fallbacks)."""
        return self.azure_openai_chat_deployment if self.llm_provider == "azure" else None

    @property
    def embedding_model(self) -> str | None:
        return self.azure_openai_embedding_deployment if self.llm_provider == "azure" else None

    @property
    def llm_configured(self) -> bool:
        return self.chat_model is not None

    @property
    def embeddings_configured(self) -> bool:
        return self.embedding_model is not None


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
