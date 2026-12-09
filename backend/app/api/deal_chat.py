"""The small chat of each contract of a deal: the underwriter and the actuaries talk about the contract
here. Every message notifies the deal's underwriter and the contract's first actuary (not the author)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deals import get_deal, get_person
from app.db import get_db
from app.deals.schemas import ChatMessageIn, ChatMessageOut
from app.deals.service import contract_label
from app.models import DealChatMessage, DealPerson, Pricing, PricingScope
from app.pricing import service as pricing_service

router = APIRouter(prefix="/deals", tags=["deals"])


def messages(db: Session, deal_id: uuid.UUID, contract_id: uuid.UUID | None = None) -> list[ChatMessageOut]:
    stmt = select(DealChatMessage).where(DealChatMessage.deal_id == deal_id)
    if contract_id:
        stmt = stmt.where(DealChatMessage.contract_id == contract_id)
    rows = db.scalars(stmt.order_by(DealChatMessage.created_at)).all()
    people = {p.email: p for p in db.scalars(select(DealPerson).where(DealPerson.email.in_({m.author for m in rows})))}
    return [ChatMessageOut.model_validate(m).model_copy(update={
        "author_name": people[m.author].name if m.author in people else m.author,
        "author_role": people[m.author].role if m.author in people else None}) for m in rows]


def contract_pricings(db: Session, deal_id: uuid.UUID, contract_id: uuid.UUID) -> list[Pricing]:
    """The pricings covering this contract (usually one; the parts of a split, or a bundle)."""
    return list(db.scalars(select(Pricing).join(PricingScope, PricingScope.pricing_id == Pricing.id)
                           .where(Pricing.deal_id == deal_id, PricingScope.contract_id == contract_id).distinct()))


@router.get("/{deal_id}/chat", response_model=list[ChatMessageOut])
def get_chat(deal_id: uuid.UUID, as_user: str = Query(...),
             contract_id: uuid.UUID | None = Query(None, description="One contract; all when empty"),
             db: Session = Depends(get_db)) -> list[ChatMessageOut]:
    person = get_person(db, as_user)
    deal = get_deal(db, deal_id, person)
    return messages(db, deal.id, contract_id)


@router.post("/{deal_id}/chat", response_model=list[ChatMessageOut])
def post_chat(deal_id: uuid.UUID, body: ChatMessageIn, db: Session = Depends(get_db)) -> list[ChatMessageOut]:
    """Anyone who may see the deal can write. Notifies the deal's underwriter and the contract's first actuary."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    contract = next((c for c in deal.contracts if c.id == body.contract_id), None)
    if contract is None:
        raise HTTPException(status_code=400, detail="This deal has no such contract")
    text = body.body.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Write a message first")
    db.add(DealChatMessage(deal_id=deal.id, contract_id=contract.id, author=person.email, body=text))
    about = f"{deal.name}, {contract_label(contract)}"
    preview = text if len(text) <= 140 else text[:137] + "..."
    notified = {person.email}
    if deal.underwriter not in notified:
        pricing_service.notify(db, deal.underwriter, "chat", f"{person.name} on {about}", preview, deal_id=deal.id)
        notified.add(deal.underwriter)
    for p in contract_pricings(db, deal.id, contract.id):
        if p.first_actuary and p.first_actuary not in notified:
            pricing_service.notify(db, p.first_actuary, "chat", f"{person.name} on {about}", preview, pricing=p)
            notified.add(p.first_actuary)
    db.commit()
    return messages(db, deal.id, contract.id)
