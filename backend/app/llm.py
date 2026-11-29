"""The only way the app talks to an LLM: Azure OpenAI in the company's own tenant.

One chat deployment (AZURE_OPENAI_CHAT_DEPLOYMENT) serves every AI feature, and one embedding
deployment (AZURE_OPENAI_EMBEDDING_DEPLOYMENT) serves every embedding. Every function returns
None when Azure is not configured, so callers fall back to their rule-based path and the app
still runs without keys."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Any, TypeVar

from openai import AzureOpenAI
from pydantic import BaseModel

from app.config import settings

T = TypeVar("T", bound=BaseModel)

HEURISTIC = "heuristic"


@lru_cache
def get_client() -> AzureOpenAI | None:
    if settings.llm_provider != "azure":
        return None
    return AzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
    )


def model_name() -> str:
    """What to show as 'written by': the deployment, or 'heuristic' without one."""
    return settings.chat_model or HEURISTIC


def _chat_client() -> AzureOpenAI | None:
    return get_client() if settings.chat_model else None


def _temperature(kwargs: dict[str, Any]) -> dict[str, Any]:
    if settings.llm_temperature is not None:
        kwargs["temperature"] = settings.llm_temperature
    return kwargs


def _messages(system: str, user: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def parse(system: str, user: str, schema: type[T]) -> T | None:
    """Structured output: the response is validated against `schema`."""
    client = _chat_client()
    if client is None:
        return None
    kwargs = _temperature({"model": settings.chat_model, "messages": _messages(system, user)})
    return client.chat.completions.parse(**kwargs, response_format=schema).choices[0].message.parsed


def complete(system: str, user: str) -> str | None:
    client = _chat_client()
    if client is None:
        return None
    kwargs = _temperature({"model": settings.chat_model, "messages": _messages(system, user)})
    return client.chat.completions.create(**kwargs).choices[0].message.content


def stream_chat(system: str, turns: list[dict[str, str]]) -> Iterator[str] | None:
    """Multi-turn chat, yielding text as it is generated."""
    client = _chat_client()
    if client is None:
        return None
    kwargs = _temperature({"model": settings.chat_model, "messages": [{"role": "system", "content": system}, *turns], "stream": True})
    stream = client.chat.completions.create(**kwargs)

    def tokens() -> Iterator[str]:
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    return tokens()


def embed(texts: list[str]) -> list[list[float]] | None:
    """Always asks for `embedding_dim` numbers per text (the size of the database columns), whatever
    the deployment is called. Needs a text-embedding-3 model (small or large)."""
    client = get_client()
    if client is None or not settings.embedding_model:
        return None
    response = client.embeddings.create(model=settings.embedding_model, input=texts, dimensions=settings.embedding_dim)
    vectors = [item.embedding for item in response.data]
    if any(len(v) != settings.embedding_dim for v in vectors):
        raise ValueError(f"The embedding deployment returned vectors of the wrong size (need {settings.embedding_dim}): "
                         "deploy text-embedding-3-small or text-embedding-3-large")
    return vectors
