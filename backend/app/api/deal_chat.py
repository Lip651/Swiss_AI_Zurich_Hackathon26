"""The small chat of each contract of a deal (all layers of a structure): the underwriter and the actuaries
talk about the contract here. Every message notifies the deal's underwriter and the contract's first
actuary (not the author)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deals import get_deal, get_person
from app.db import get_db
from app.deals.domain import STRUCTURE_LABELS
from app.deals.schemas import ChatMessageIn, ChatMessageOut, Structure
from app.models import DealChatMessage, DealContract, DealPerson, Pricing, PricingScope
from app.pricing import service as pricing_service

router = APIRouter(prefix="/deals", tags=["deals"])


def messages(db: Session, deal_id: uuid.UUID, structure: str | None = None) -> list[ChatMessageOut]:
    stmt = select(DealChatMessage).where(DealChatMessage.deal_id == deal_id)
    if structure:
        stmt = stmt.where(DealChatMessage.structure == structure)
    rows = db.scalars(stmt.order_by(DealChatMessage.created_at)).all()
    people = {p.email: p for p in db.scalars(select(DealPerson).where(DealPerson.email.in_({m.author for m in rows})))}
    return [ChatMessageOut.model_validate(m).model_copy(update={
        "author_name": people[m.author].name if m.author in people else m.author,
        "author_role": people[m.author].role if m.author in people else None}) for m in rows]


def contract_pricings(db: Session, deal_id: uuid.UUID, structure: str) -> list[Pricing]:
    """The pricings covering this contract (usually one; the parts of a split, or a bundle)."""
    return list(db.scalars(select(Pricing).join(PricingScope, PricingScope.pricing_id == Pricing.id)
                           .join(DealContract, PricingScope.contract_id == DealContract.id)
                           .where(Pricing.deal_id == deal_id, DealContract.structure == structure).distinct()))


@router.get("/{deal_id}/chat", response_model=list[ChatMessageOut])
def get_chat(deal_id: uuid.UUID, as_user: str = Query(...), structure: Structure | None = Query(None, description="One contract; all when empty"),
             db: Session = Depends(get_db)) -> list[ChatMessageOut]:
    person = get_person(db, as_user)
    deal = get_deal(db, deal_id, person)
    return messages(db, deal.id, structure)


@router.post("/{deal_id}/chat", response_model=list[ChatMessageOut])
def post_chat(deal_id: uuid.UUID, body: ChatMessageIn, db: Session = Depends(get_db)) -> list[ChatMessageOut]:
    """Anyone who may see the deal can write. Notifies the deal's underwriter and the contract's first actuary."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    if not any(c.structure == body.structure for c in deal.contracts):
        raise HTTPException(status_code=400, detail="This deal has no such contract")
    text = body.body.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Write a message first")
    db.add(DealChatMessage(deal_id=deal.id, structure=body.structure, author=person.email, body=text))
    contract = f"{deal.cedent} · {deal.name}, {STRUCTURE_LABELS.get(body.structure, body.structure)}"  # type: ignore[call-overload]
    preview = text if len(text) <= 140 else text[:137] + "..."
    notified = {person.email}
    if deal.underwriter not in notified:
        pricing_service.notify(db, deal.underwriter, "chat", f"{person.name} on {contract}", preview, deal_id=deal.id)
        notified.add(deal.underwriter)
    for p in contract_pricings(db, deal.id, body.structure):
        if p.first_actuary and p.first_actuary not in notified:
            pricing_service.notify(db, p.first_actuary, "chat", f"{person.name} on {contract}", preview, pricing=p)
            notified.add(p.first_actuary)
    db.commit()
    return messages(db, deal.id, body.structure)
