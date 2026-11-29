"""Team workload and the knowledge base screen (admin)."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deals import get_person, people_by_email
from app.config import settings
from app.db import get_db
from app.deals import access, knowledge, meetings, workload
from app.deals.schemas import (
    KnowledgeOverview,
    KnowledgeSearch,
    KnowledgeSource,
    KnowledgeSyncIn,
    KnowledgeSyncOut,
    TeamWorkload,
)
from app.deals.sync import sync_deal_data
from app.models import Cedent, Deal, DealGuideline, DealPerson, Pricing
from app.pricing import service as pricing_service

router = APIRouter(tags=["team"])
TZ = ZoneInfo(settings.deals_timezone)


@router.get("/workload", response_model=TeamWorkload)
def team_workload(as_user: str = Query(...), db: Session = Depends(get_db)) -> TeamWorkload:
    """Everyone's open work. Counts cover the whole team; deal names only the deals the viewer may see."""
    viewer = get_person(db, as_user)
    people = people_by_email(db)
    deals = list(db.scalars(select(Deal)))
    now = datetime.now(timezone.utc)
    today = now.astimezone(TZ).date()

    def flagged(d: Deal) -> bool:
        return meetings.meeting_for(d, people.get(d.underwriter or ""), now, TZ)[2]

    def visible(d: Deal) -> bool:
        return access.can_see(viewer, d)

    by_name = sorted(people.values(), key=lambda p: p.name)
    return TeamWorkload(
        underwriters=[workload.underwriter_row(p, deals, today, flagged, visible) for p in by_name if p.role == "underwriter"],
        assistants=[workload.assistant_row(p, deals, now) for p in by_name if p.role == "assistant"],
        actuaries=pricing_service.team_load(db),
    )


# ---------------------------------------------------------------- knowledge base (admin)


def require_admin(db: Session, email: str) -> DealPerson:
    person = get_person(db, email)
    if person.role != "admin":
        raise HTTPException(status_code=403, detail="Only the admin manages the knowledge base")
    return person


@router.get("/knowledge", response_model=KnowledgeOverview)
def knowledge_overview(as_user: str = Query(...), db: Session = Depends(get_db)) -> KnowledgeOverview:
    require_admin(db, as_user)
    guidelines = db.scalars(select(DealGuideline).order_by(DealGuideline.ref_id)).all()
    deals = db.scalars(select(Deal)).all()
    embedded = set(db.scalars(select(Deal.id).where(Deal.content_embedding.is_not(None))))
    stale = sum(1 for d in deals if d.id in embedded and knowledge.is_stale(d))
    return KnowledgeOverview(
        guidelines=[{"ref_id": g.ref_id, "title": g.title, "content": g.content, "embedded": g.embedding is not None} for g in guidelines],
        guidelines_file="backend/app/kb/deals/guidelines.md",
        embeddings_configured=settings.embeddings_configured,
        deals=len(deals), deals_embedded=len(embedded), deals_stale=stale,
        pricings=db.scalar(select(func.count()).select_from(Pricing)) or 0,
        pricings_embedded=db.scalar(select(func.count()).select_from(Pricing).where(Pricing.embedding.is_not(None))) or 0,
        people=db.scalar(select(func.count()).select_from(DealPerson)) or 0,
        cedents=db.scalar(select(func.count()).select_from(Cedent)) or 0,
    )


@router.post("/knowledge/search", response_model=list[KnowledgeSource])
def knowledge_search(body: KnowledgeSearch, db: Session = Depends(get_db)) -> list[KnowledgeSource]:
    """Exactly what the Deal Copilot would retrieve for this question, as the admin."""
    person = require_admin(db, body.by)
    return knowledge.copilot_sources(db, body.query, person)


@router.post("/knowledge/sync", response_model=KnowledgeSyncOut)
def knowledge_sync(body: KnowledgeSyncIn, db: Session = Depends(get_db)) -> KnowledgeSyncOut:
    """Reload the roster, the cedents and the guidelines from their files, and embed what changed."""
    require_admin(db, body.by)
    people, cedents = sync_deal_data(db)
    guidelines = knowledge.sync_guidelines(db)
    return KnowledgeSyncOut(people=people, cedents=cedents, guidelines=guidelines, deals_embedded=knowledge.refresh_embeddings(db))
