"""Shared API models (system endpoints, LLM model picker, chat turns).

The deal and pricing bodies live in app/deals/schemas.py and app/pricing/schemas.py.
The frontend's TypeScript types are generated from these models
(contracts/openapi.json -> frontend/src/api/schema.d.ts). After changing them
run `make contract` and commit both generated files.
"""

from typing import Literal

from pydantic import BaseModel, Field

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


Provider = Literal["azure", "openai", "apertus"]


class ModelOption(BaseModel):
    id: str = Field(description="Send this as `model` in AI requests")
    label: str
    provider: Provider


class LlmModels(BaseModel):
    provider: LlmProvider = Field(description="Main provider (Apertus is listed in `models` when configured)")
    default_model: str | None
    models: list[ModelOption] = Field(description="Choices for the model picker ('heuristic' is always allowed too)")


# ---------------------------------------------------------------- chat


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
