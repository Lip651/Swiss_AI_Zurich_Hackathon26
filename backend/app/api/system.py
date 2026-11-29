from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__, llm
from app.config import settings
from app.db import get_db
from app.schemas import Health, LlmModels

router = APIRouter(tags=["system"])


@router.get("/health", response_model=Health)
def get_health(db: Session = Depends(get_db)) -> Health:
    try:
        db.execute(text("select 1"))
        database = True
    except Exception:
        database = False
    return Health(
        status="ok" if database else "degraded",
        database=database,
        llm_provider=settings.llm_provider,
        llm_model=settings.chat_model,
        llm_configured=settings.llm_configured,
        embeddings_configured=settings.embeddings_configured,
        version=__version__,
    )


@router.get("/llm/models", response_model=LlmModels)
def list_llm_models() -> LlmModels:
    return LlmModels(
        provider=settings.llm_provider,
        default_model=settings.chat_model,
        models=list(llm.available_models()),
    )
