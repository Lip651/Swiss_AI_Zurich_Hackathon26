from types import SimpleNamespace

import pytest

from app import llm
from app.config import settings

REAL_CLIENT = llm.get_client


@pytest.fixture
def azure(monkeypatch):
    monkeypatch.setattr(settings, "azure_openai_endpoint", "https://example.openai.azure.com")
    monkeypatch.setattr(settings, "azure_openai_api_key", "test-key")
    monkeypatch.setattr(settings, "azure_openai_chat_deployment", "chat-prod")
    monkeypatch.setattr(settings, "azure_openai_embedding_deployment", "emb-prod")
    llm.get_client.cache_clear()
    yield
    REAL_CLIENT.cache_clear()


def test_azure_is_the_only_provider(azure):
    assert settings.llm_provider == "azure"
    assert settings.chat_model == "chat-prod"
    assert settings.embedding_model == "emb-prod"
    assert llm.model_name() == "chat-prod"


def test_without_azure_everything_falls_back(monkeypatch):
    monkeypatch.setattr(settings, "azure_openai_endpoint", None)
    monkeypatch.setattr(settings, "azure_openai_chat_deployment", "chat-prod")
    llm.get_client.cache_clear()
    assert settings.llm_provider == "none"
    assert settings.chat_model is None and settings.embedding_model is None
    assert llm.model_name() == llm.HEURISTIC
    assert llm.complete("system", "user") is None
    assert llm.embed(["text"]) is None
    llm.get_client.cache_clear()


def test_embeddings_always_ask_for_the_column_size(azure, monkeypatch):
    """A deployment with any name (e.g. 'emb-prod' running text-embedding-3-large) must return 1536 numbers."""
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(data=[SimpleNamespace(embedding=[0.0] * kwargs["dimensions"]) for _ in kwargs["input"]])

    monkeypatch.setattr(llm, "get_client", lambda: SimpleNamespace(embeddings=SimpleNamespace(create=create)))
    vectors = llm.embed(["a", "b"])
    assert calls[0]["model"] == "emb-prod" and calls[0]["dimensions"] == settings.embedding_dim
    assert len(vectors) == 2 and len(vectors[0]) == settings.embedding_dim


def test_wrong_vector_size_is_refused(azure, monkeypatch):
    def create(**kwargs):
        return SimpleNamespace(data=[SimpleNamespace(embedding=[0.0] * 3072)])

    monkeypatch.setattr(llm, "get_client", lambda: SimpleNamespace(embeddings=SimpleNamespace(create=create)))
    with pytest.raises(ValueError, match="wrong size"):
        llm.embed(["a"])
