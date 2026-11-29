"""Shared API models (system endpoints, chat turns).

The deal and pricing bodies live in app/deals/schemas.py and app/pricing/schemas.py.
The frontend's TypeScript types are generated from these models
(contracts/openapi.json -> frontend/src/api/schema.d.ts). After changing them
run `make contract` and commit both generated files.
"""

from typing import Literal

from pydantic import BaseModel

from app.config import LlmProvider

# ---------------------------------------------------------------- system


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    llm_provider: LlmProvider
    llm_model: str | None
    llm_configured: bool
    embeddings_configured: bool
    version: str


# ---------------------------------------------------------------- chat


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
