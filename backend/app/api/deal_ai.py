"""AI features of the deal module: setup pre-fill, renewal matching, similar deals, triage briefing, Copilot.

Registered before app/api/deals.py so paths like /deals/extract never collide with /deals/{deal_id}.
The AI reads and drafts; people and the fixed rules decide (see app/deals/ai.py).
"""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deals import get_deal, get_person, outs
from app.api.deps import validate_model
from app.db import SessionLocal, get_db
from app.deals import access, ai, knowledge, service
from app.deals.schemas import (
    BriefingOut,
    ContractIn,
    DealAiRequest,
    DealCopilotEvent,
    DealCopilotRequest,
    DealExtraction,
    DealExtractRequest,
    DealFields,
    RenewalCandidate,
    SimilarDeal,
)
from app.models import Deal
from app.pipeline import llm

router = APIRouter(prefix="/deals", tags=["deal ai"])


def _reasons(deal: Deal) -> list[str]:
    return list(dict.fromkeys(h["label"] for h in (deal.gate_result or {}).get("hits", [])))


@router.post("/extract", response_model=DealExtraction)
def extract_submission(body: DealExtractRequest, db: Session = Depends(get_db)) -> DealExtraction:
    """Read a broker email / slip into submission-setup fields. Nothing is saved: the form is pre-filled
    and a person checks every value before saving."""
    person = get_person(db, body.by)
    if person.role not in ("assistant", "underwriter", "admin"):
        raise HTTPException(status_code=403, detail="Only assistants, underwriters and the admin do submission setups")
    model = llm.resolve_model(validate_model(body.model))
    rules, _ = service.load_rules(db)
    try:
        extracted, notes = ai.extract(db, body.text, rules, model)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"The AI model failed: {str(exc)[:200]}") from exc
    if extracted is None:
        raise HTTPException(status_code=503, detail="No AI model is configured: fill in the setup by hand")
    return DealExtraction(extracted=extracted, filled=ai.filled_fields(extracted), notes=notes, model=llm.model_name(model))


@router.get("/renewal-candidates", response_model=list[RenewalCandidate])
def find_renewal_candidates(
    as_user: str = Query(...),
    cedent: str = Query(..., min_length=2),
    name: str = Query(..., min_length=2),
    exclude: uuid.UUID | None = Query(None, description="The deal being set up (never its own match)"),
    db: Session = Depends(get_db),
) -> list[RenewalCandidate]:
    """Earlier deals that look like the same programme, driven by cedent + deal name (plus embeddings)."""
    person = get_person(db, as_user)
    found = knowledge.renewal_candidates(db, person, cedent, name, str(exclude) if exclude else None)
    rows = outs(db, [d for d, *_ in found])
    return [RenewalCandidate(deal=row, score=score, name_similarity=by_name, semantic_similarity=sim)
            for row, (_, score, by_name, sim) in zip(rows, found)]


@router.get("/{deal_id}/renewal-template", response_model=DealFields)
def renewal_template(deal_id: uuid.UUID, as_user: str = Query(...), db: Session = Depends(get_db)) -> DealFields:
    """The earlier deal's setup as the default for its renewal: everything except dates, which roll forward a year."""
    old = get_deal(db, deal_id, get_person(db, as_user))

    def next_year(d):
        return None if d is None else d.replace(year=d.year + 1) if not (d.month == 2 and d.day == 29) else d + timedelta(days=365)

    return DealFields(
        name=old.name, cedent=old.cedent, broker=old.broker, countries=old.countries,
        underwriting_year=(old.underwriting_year + 1) if old.underwriting_year else None,
        inception=next_year(old.inception), expiry=next_year(old.expiry), quote_deadline=None,
        multi_year=old.multi_year, line_of_business=old.line_of_business, business_type=old.business_type,
        new_business=False, retro=old.retro, submission_text="", renewal_of=old.id,
        contracts=[ContractIn.model_validate(c, from_attributes=True) for c in old.contracts],
    )


@router.get("/{deal_id}/similar", response_model=list[SimilarDeal])
def similar_deals(deal_id: uuid.UUID, as_user: str = Query(...), db: Session = Depends(get_db)) -> list[SimilarDeal]:
    """Past deals with an outcome, closest first, with what the CUO decided."""
    person = get_person(db, as_user)
    deal = get_deal(db, deal_id, person)
    found = knowledge.similar_deals(db, deal, person)
    rows = outs(db, [d for d, _ in found])
    chain = {deal.renewal_of} | {d.id for d, _ in found if d.renewal_of == deal.id}
    return [SimilarDeal(deal=row, similarity=sim, renewal_chain=d.id in chain, triage_reasons=_reasons(d),
                        cuo_conditions=d.cuo_conditions, cuo_notes=d.cuo_notes)
            for row, (d, sim) in zip(rows, found)]


@router.post("/{deal_id}/briefing", response_model=BriefingOut)
def draft_briefing(deal_id: uuid.UUID, body: DealAiRequest, db: Session = Depends(get_db)) -> BriefingOut:
    """Draft (or redraft) the triage briefing for the CUO. Stored on the deal; the CUO still decides."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    if deal.status != "triage_required":
        raise HTTPException(status_code=409, detail="Briefings are drafted for deals waiting for triage")
    if not (person.role in ("cuo", "admin") or access.owns(person, deal)):
        raise HTTPException(status_code=403, detail="Only the CUO, the admin or the deal's underwriter can draft the briefing")
    result = ai.briefing(db, deal, person, llm.resolve_model(validate_model(body.model)))
    deal.briefing, deal.briefing_at, deal.briefing_model = result.model_dump(mode="json"), result.generated_at, result.model
    deal.add_activity(person.email, "triage briefing drafted", f"Model: {result.model}")
    db.commit()
    return result


@router.post(
    "/copilot/stream",
    response_class=StreamingResponse,
    responses={200: {"model": DealCopilotEvent, "content": {"text/event-stream": {}},
                     "description": "Server-sent events: one 'sources', many 'token', then 'done'"}},
)
def stream_deal_copilot(body: DealCopilotRequest) -> StreamingResponse:
    """Deal Copilot: answers from the underwriting guidelines and the deals the asker may see."""
    model = llm.resolve_model(validate_model(body.model))

    def events():
        def send(event: DealCopilotEvent) -> str:
            return f"data: {event.model_dump_json()}\n\n"

        with SessionLocal() as db:
            try:
                person = get_person(db, body.as_user)
                deal = get_deal(db, body.deal_id, person) if body.deal_id else None
            except HTTPException as exc:
                yield send(DealCopilotEvent(type="error", text=str(exc.detail)))
                return
            g = ai.ground(db, person, body.messages, deal, model)
            yield send(DealCopilotEvent(type="sources", sources=g.sources, grounding=g.grounding))
            if g.grounding == "off_topic":
                yield send(DealCopilotEvent(type="token", text=ai.OFF_TOPIC_REPLY))
                yield send(DealCopilotEvent(type="done", model=llm.model_name(model), grounding=g.grounding))
                return
            turns = [t.model_dump() for t in body.messages[-10:]]
            turns[-1]["content"] = ai.user_message(body.messages[-1].content, g)
            try:
                tokens = llm.stream_chat(ai.COPILOT_PROMPT, turns, model)
                if tokens is None:
                    yield send(DealCopilotEvent(type="token", text=ai.fallback_answer(g)))
                else:
                    for token in tokens:
                        yield send(DealCopilotEvent(type="token", text=token))
                yield send(DealCopilotEvent(type="done", model=llm.model_name(model), grounding=g.grounding))
            except Exception as exc:
                yield send(DealCopilotEvent(type="error", text=f"{model} failed: {str(exc)[:300]}"))

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
