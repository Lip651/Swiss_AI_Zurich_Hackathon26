"""Pricing: the lead's queue, assignment, the two actuaries' loop, due dates, the lead function."""

import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deals import get_deal, get_person
from app.db import get_db
from app.dbtypes import json_has_any, nulls_last
from app.deals import access as deal_access
from app.deals import offer
from app.deals import service as deal_service
from app.deals.schemas import DealPersonOut
from app.models import Deal, DealPerson, Notification, Pricing, PricingScope
from app.deals.domain import COUNTRY_NAMES
from app.pricing import access, insights, knowledge, service
from app.pricing.assignment import rank
from app.pricing.domain import STEPS, TYPE_LABELS, needs_reviewer
from app.pricing.schemas import (
    NotificationOut,
    NotificationPage,
    NotificationsRead,
    ActuaryLoad,
    AssignmentSuggestion,
    PastPricing,
    PreviousCandidate,
    PreviousLink,
    PricingInsights,
    PricingActor,
    PricingAssign,
    PricingDetail,
    PricingDueDate,
    PricingLead,
    PricingMerge,
    PricingOut,
    PricingReprioritise,
    PricingSplit,
    PricingTypeChange,
    PricingPage,
    PricingStepRequest,
    PricingStatusFilter,
    PricingView,
)

router = APIRouter(tags=["pricing"])

STEP_LABELS = {"start": "first actuary: started", "hand_over": "first actuary: handed over, in review",
               "done": "first actuary: done", "review_done": "reviewer: done"}


def get_pricing(db: Session, pricing_id: uuid.UUID, person: DealPerson) -> Pricing:
    p = db.get(Pricing, pricing_id)
    if p is None or not access.can_see(person, p):
        raise HTTPException(status_code=404, detail="Pricing not found")
    return p


def out(p: Pricing) -> PricingOut:
    row = PricingOut.model_validate(p)
    row.overdue = p.status != "completed" and p.due_date is not None and p.due_date < date.today()
    row.scope_label = service.scope_label(p)
    return row


def past(h: Pricing) -> PastPricing:
    first, review = service.durations(h)
    return PastPricing(id=h.id, number=h.number, source=h.source, underwriting_year=h.underwriting_year,  # type: ignore[arg-type]
                       pricing_type=h.pricing_type, first_actuary=h.first_actuary, reviewer=h.reviewer,  # type: ignore[arg-type]
                       first_hours=first, review_hours=review, completed_at=h.completed_at)


WITH_SCOPE = selectinload(Pricing.scope).selectinload(PricingScope.contract)


def detail(db: Session, p: Pricing, person: DealPerson) -> PricingDetail:
    hours, basis = service.expected_hours(db, p)
    deal = db.get(Deal, p.deal_id) if p.deal_id else None
    siblings = db.scalars(select(Pricing).options(WITH_SCOPE).where(Pricing.deal_id == p.deal_id, Pricing.id != p.id)
                          .order_by(Pricing.layer, Pricing.number)).all() if p.deal_id else []
    base = out(p).model_dump()
    return PricingDetail.model_validate({
        **base, **{k: getattr(p, k) for k in ("priority_factors", "assigned_by", "assigned_at", "first_started_at", "handed_over_at",
                                              "first_done_at", "review_started_at", "review_done_at", "activity")},
        "history": [past(h) for h in service.history(db, p)], "also_previous": [past(h) for h in service.also_previous(db, p)],
        "siblings": [out(s) for s in siblings], "expected_hours": hours, "expected_basis": basis, "deal_status": deal.status if deal else None,
        "allowed_actions": access.allowed_actions(person, p),
    })


# ---------------------------------------------------------------- lead function


@router.get("/pricing/lead", response_model=PricingLead)
def get_pricing_lead(db: Session = Depends(get_db)) -> PricingLead:
    lead = service.current_lead(db)
    return PricingLead(lead=DealPersonOut.model_validate(lead) if lead else None)


@router.post("/pricing/lead", response_model=PricingLead)
def take_pricing_lead(body: PricingActor, db: Session = Depends(get_db)) -> PricingLead:
    """Any pricing actuary can step in as the pricing lead (e.g. while the lead is away): it moves to them."""
    person = get_person(db, body.by)
    if person.role != "actuary":
        raise HTTPException(status_code=403, detail="Only pricing actuaries can act as pricing lead")
    previous = service.current_lead(db)
    service.set_lead(db, person.email)
    if previous and previous.email != person.email:
        service.notify(db, previous.email, "pricing_lead", f"{person.name} is now the pricing lead",
                       "The pricing lead function moved to them.")
    db.commit()
    return PricingLead(lead=DealPersonOut.model_validate(person))


@router.delete("/pricing/lead", response_model=PricingLead)
def revoke_pricing_lead(by: str = Query(..., description="Admin email, or the current lead stepping down"), db: Session = Depends(get_db)) -> PricingLead:
    person = get_person(db, by)
    if not (person.role == "admin" or access.is_lead(person)):
        raise HTTPException(status_code=403, detail="Only the admin can revoke the pricing lead (or the lead can step down)")
    service.set_lead(db, None)
    db.commit()
    return PricingLead(lead=None)


# ---------------------------------------------------------------- pricings


@router.get("/pricing", response_model=PricingPage)
def list_pricings(
    as_user: str = Query(...),
    view: PricingView = Query("all", description="Whose: all, mine (first actuary), review (reviewer), queue (to assign or repricing)"),
    status: PricingStatusFilter | None = Query(None, description="One status, 'open' (not completed) or 'any'. Default: open, or any with include_completed"),
    deal_id: uuid.UUID | None = Query(None, description="Only this deal's pricings (all statuses)"),
    include_completed: bool = Query(False),
    q: str | None = Query(None, description="Search cedent and programme"),
    sort: str = Query("priority_score", pattern="^(priority_score|due_date|number)$"),
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PricingPage:
    person = get_person(db, as_user)
    service.refresh_stale_priorities(db)
    stmt = select(Pricing).options(WITH_SCOPE).where(Pricing.source != "archive")
    if not deal_access.sees_everything(person):
        if person.role != "underwriter" or not person.countries:
            return PricingPage(items=[], total=0)
        stmt = stmt.where(json_has_any(Pricing.countries, person.countries))
    if deal_id:
        stmt = stmt.where(Pricing.deal_id == deal_id)
        status = "any"
    else:
        stmt = stmt.where({
            "queue": Pricing.status.in_(("to_assign", "repricing")),
            "mine": Pricing.first_actuary == person.email,
            "review": Pricing.reviewer == person.email,
            "all": Pricing.id.is_not(None),
        }[view])
    if q:
        stmt = stmt.where(or_(Pricing.cedent.ilike(f"%{q}%"), Pricing.programme.ilike(f"%{q}%")))
    counts = _status_counts(db, stmt)
    status = status or ("any" if include_completed else "open")
    if status == "open":
        stmt = stmt.where(Pricing.status != "completed")
    elif status != "any":
        stmt = stmt.where(Pricing.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {"priority_score": nulls_last(Pricing.priority_score, desc=True), "due_date": nulls_last(Pricing.due_date),
             "number": []}[sort]
    if status == "completed" and sort != "due_date":
        order = [Pricing.completed_at.desc()]  # the latest first
    items = db.scalars(stmt.order_by(*order, Pricing.layer, Pricing.number.desc()).limit(limit)).all()
    return PricingPage(items=[out(p) for p in items], total=total, counts=counts)


def _status_counts(db: Session, stmt) -> dict[str, int]:
    """Pricings per status (plus 'open' and 'any') for the list's status filter."""
    sub = stmt.subquery()
    counts = {status: n for status, n in db.execute(select(sub.c.status, func.count()).group_by(sub.c.status))}
    counts["any"] = sum(counts.values())
    counts["open"] = counts["any"] - counts.get("completed", 0)
    return counts


@router.get("/pricing/team", response_model=list[ActuaryLoad])
def pricing_team(db: Session = Depends(get_db)) -> list[ActuaryLoad]:
    """Every actuary's open work against capacity (for the lead's assignment decisions)."""
    return [ActuaryLoad(**row) for row in service.team_load(db)]


@router.get("/pricing/insights", response_model=PricingInsights)
def pricing_insights(as_user: str = Query(...), db: Session = Depends(get_db)) -> PricingInsights:
    """Pricing dashboard. Underwriters see the numbers for their country offices."""
    person = get_person(db, as_user)
    stmt = select(Pricing)
    if not deal_access.sees_everything(person):
        if person.role != "underwriter" or not person.countries:
            return insights.compute([], workload=[])
        stmt = stmt.where(json_has_any(Pricing.countries, person.countries))
    return insights.compute(list(db.scalars(stmt)), workload=[ActuaryLoad(**row) for row in service.team_load(db)])


@router.get("/pricing/{pricing_id}", response_model=PricingDetail)
def get_pricing_detail(pricing_id: uuid.UUID, as_user: str = Query(...), db: Session = Depends(get_db)) -> PricingDetail:
    person = get_person(db, as_user)
    return detail(db, get_pricing(db, pricing_id, person), person)


@router.post("/pricing/{pricing_id}/assign", response_model=PricingDetail)
def assign_pricing(pricing_id: uuid.UUID, body: PricingAssign, db: Session = Depends(get_db)) -> PricingDetail:
    """The pricing lead picks the type, the first actuary and (except roll-forwards) a different reviewer.
    Changing a person resets their progress; the new people are notified."""
    person = get_person(db, body.by)
    p = get_pricing(db, pricing_id, person)
    if not access.can_assign(person, p):
        raise HTTPException(status_code=403 if p.status != "completed" else 409,
                            detail="Only the pricing lead or the admin can assign" if p.status != "completed" else "The pricing is completed")
    reviewer = body.reviewer if needs_reviewer(body.pricing_type) else None
    for email, what in ((body.first_actuary, "first actuary"), (reviewer, "reviewing actuary")):
        if email is None:
            continue
        actuary = db.get(DealPerson, email)
        if actuary is None or actuary.role != "actuary":
            raise HTTPException(status_code=400, detail=f"The {what} must be a pricing actuary")
    if needs_reviewer(body.pricing_type) and not reviewer:
        raise HTTPException(status_code=400, detail=f"A {TYPE_LABELS[body.pricing_type].lower()} pricing needs a reviewing actuary")
    if reviewer == body.first_actuary:
        raise HTTPException(status_code=400, detail="The reviewing actuary must be someone else than the first actuary")
    if body.first_actuary != p.first_actuary:
        p.first_status, p.first_started_at, p.handed_over_at, p.first_done_at = "not_started", None, None, None
    if reviewer != p.reviewer or body.pricing_type != p.pricing_type:
        p.review_status = "waiting" if reviewer else None
        p.review_started_at = p.review_done_at = None
        if reviewer and p.first_status in ("handed_over", "done"):  # already handed over: the new reviewer is in review
            p.review_status, p.review_started_at = "in_review", datetime.now(timezone.utc)
    new_first, new_reviewer = body.first_actuary != p.first_actuary, reviewer and reviewer != p.reviewer
    p.pricing_type, p.first_actuary, p.reviewer = body.pricing_type, body.first_actuary, reviewer
    p.assigned_by, p.assigned_at = person.email, datetime.now(timezone.utc)
    service.update_status(p)
    what = f"{p.cedent} · {p.programme}, {service.scope_label(p)} ({TYPE_LABELS[body.pricing_type].lower()})"
    if new_first:
        service.notify(db, body.first_actuary, "pricing_assigned", f"Pricing #{p.number} assigned to you",
                       f"{what}. Due {p.due_date or 'not set'}.", pricing=p)
    if new_reviewer:
        service.notify(db, reviewer, "pricing_assigned", f"You review pricing #{p.number}",
                       f"{what}. " + ("Already handed over: it is in review." if p.review_status == "in_review"
                                      else "You'll be notified when the first actuary hands it over."), pricing=p)
    p.add_activity(person.email, "assigned", f"{TYPE_LABELS[body.pricing_type]} · first actuary {body.first_actuary}"
                   + (f" · reviewer {reviewer}" if reviewer else ""))
    db.commit()
    return detail(db, p, person)


@router.get("/pricing/{pricing_id}/suggestions", response_model=AssignmentSuggestion)
def assignment_suggestions(
    pricing_id: uuid.UUID,
    as_user: str = Query(...),
    first: str | None = Query(None, description="The chosen first actuary: excluded from the reviewers"),
    db: Session = Depends(get_db),
) -> AssignmentSuggestion:
    """Ranked first actuaries and reviewers (experience with the line and the cedent's country, continuity,
    availability) and the suggested type. Suggestions only: the lead decides."""
    person = get_person(db, as_user)
    p = get_pricing(db, pricing_id, person)
    rules, _ = deal_service.load_rules(db)
    stats = service.actuary_stats(db, p)
    country = COUNTRY_NAMES.get(p.cedent_country, p.cedent_country) if p.cedent_country else None  # type: ignore[call-overload]
    firsts = rank(stats, "first", rules.pricing, p.line_of_business, country)
    reviewer_for = first or (firsts[0].email if firsts else None)
    reviewers = [c for c in rank(stats, "reviewer", rules.pricing, p.line_of_business, country) if c.email != reviewer_for]
    kind = p.suggested_type or "standard"
    reason = ("New business: never priced before, so in-depth." if p.new_business else
              "Renewal: standard (choose roll-forward if nothing material changed).")
    return AssignmentSuggestion(pricing_type=kind, type_reason=reason, first=firsts, reviewer=reviewers)  # type: ignore[arg-type]


@router.get("/pricing/{pricing_id}/previous-candidates", response_model=list[PreviousCandidate])
def previous_candidates(pricing_id: uuid.UUID, as_user: str = Query(...), db: Session = Depends(get_db)) -> list[PreviousCandidate]:
    """Earlier pricings that could be this contract: same cedent, layer, structure and line, an earlier
    year, ranked by embedding similarity (unified wording). For the lead to confirm or change the link."""
    person = get_person(db, as_user)
    p = get_pricing(db, pricing_id, person)
    found = knowledge.candidates(db, p)
    db.commit()  # embeddings refreshed on the way
    return [PreviousCandidate(pricing=out(o), similarity=sim, same_name=same) for o, sim, same in found]


@router.post("/pricing/{pricing_id}/previous", response_model=PricingDetail)
def set_previous_pricing(pricing_id: uuid.UUID, body: PreviousLink, db: Session = Depends(get_db)) -> PricingDetail:
    """The lead confirms which earlier pricing is this contract (or none). Feeds continuity and complexity."""
    person = get_person(db, body.by)
    p = get_pricing(db, pricing_id, person)
    if not (access.is_lead(person) or person.role == "admin"):
        raise HTTPException(status_code=403, detail="Only the pricing lead or the admin can change the earlier pricing")
    if body.previous_id:
        prev = db.get(Pricing, body.previous_id)
        if prev is None or prev.id == p.id or (prev.underwriting_year or 0) >= (p.underwriting_year or 9999):
            raise HTTPException(status_code=400, detail="Pick a pricing of an earlier underwriting year")
        p.previous_id, p.previous_match, p.previous_similarity = prev.id, "manual", None
        p.add_activity(person.email, "earlier pricing linked", f"P-{prev.number} (UWY {prev.underwriting_year})")
    else:
        p.previous_id, p.previous_match, p.previous_similarity = None, None, None
        p.add_activity(person.email, "earlier pricing removed", "Not priced before")
    service.refresh_priority(db, p)
    db.commit()
    return detail(db, p, person)


def require_reshape(person: DealPerson, p: Pricing, what: str) -> None:
    if not access.can_reshape(person, p):
        raise HTTPException(status_code=403 if person.email != p.first_actuary else 409,
                            detail=f"Only the first actuary can {what}, and only before the hand-over")


@router.post("/pricing/{pricing_id}/merge", response_model=PricingDetail)
def merge_pricings(pricing_id: uuid.UUID, body: PricingMerge, db: Session = Depends(get_db)) -> PricingDetail:
    """The first actuary prices several contracts of the same deal together (e.g. a multi-line contract or a
    bundle): the other pricings' contracts join this one, and the others disappear. Before the hand-over."""
    person = get_person(db, body.by)
    target = get_pricing(db, pricing_id, person)
    require_reshape(person, target, "merge pricings")
    others = [get_pricing(db, i, person) for i in dict.fromkeys(body.pricing_ids) if i != target.id]
    if not others:
        raise HTTPException(status_code=400, detail="Pick at least one other pricing to merge in")
    for other in others:
        if other.deal_id != target.deal_id:
            raise HTTPException(status_code=400, detail=f"P-{other.number} belongs to another deal: only pricings of the same deal can be merged")
        require_reshape(person, other, f"merge P-{other.number}")
    service.merge(db, target, others, person.email, (body.part or "").strip() or None)
    db.commit()
    return detail(db, target, person)


@router.post("/pricing/{pricing_id}/split", response_model=PricingPage)
def split_pricing(pricing_id: uuid.UUID, body: PricingSplit, db: Session = Depends(get_db)) -> PricingPage:
    """The first actuary prices the contract(s) in parts with free names (e.g. "Motor TPL", "Motor own damage").
    Every part keeps the type and the people. Before the hand-over."""
    person = get_person(db, body.by)
    p = get_pricing(db, pricing_id, person)
    require_reshape(person, p, "split the pricing")
    names = [part.name.strip() for part in body.parts]
    if any(not n for n in names) or len(set(n.lower() for n in names)) != len(names):
        raise HTTPException(status_code=400, detail="Give every part a different, non-empty name")
    outside = {line for part in body.parts for line in part.lines} - set(p.lines or [])
    if outside:
        raise HTTPException(status_code=400, detail=f"{', '.join(sorted(outside))} isn't covered by this pricing")
    parts = service.split(db, p, [(n, list(part.lines)) for n, part in zip(names, body.parts)], person.email)
    db.commit()
    return PricingPage(items=[out(x) for x in parts], total=len(parts))


@router.post("/pricing/{pricing_id}/type", response_model=PricingDetail)
def change_pricing_type(pricing_id: uuid.UUID, body: PricingTypeChange, db: Session = Depends(get_db)) -> PricingDetail:
    """The first actuary changes the type (e.g. per part after a split). Switching to a reviewed type needs a
    reviewer, which only the lead assigns; switching to roll-forward drops the reviewer."""
    person = get_person(db, body.by)
    p = get_pricing(db, pricing_id, person)
    require_reshape(person, p, "change the type")
    if needs_reviewer(body.pricing_type) and not p.reviewer:
        raise HTTPException(status_code=400, detail="This type needs a reviewing actuary: ask the pricing lead to assign one")
    old, p.pricing_type = p.pricing_type, body.pricing_type
    if not needs_reviewer(body.pricing_type):
        p.reviewer, p.review_status = None, None
    service.update_status(p)
    p.add_activity(person.email, "type changed", f"{TYPE_LABELS.get(old, old) if old else '–'} -> {TYPE_LABELS[body.pricing_type]}")  # type: ignore[call-overload]
    db.commit()
    return detail(db, p, person)


@router.post("/pricing/{pricing_id}/reprioritise", response_model=PricingDetail)
def reprioritise_repricing(pricing_id: uuid.UUID, body: PricingReprioritise, db: Session = Depends(get_db)) -> PricingDetail:
    """The lead places a repricing among the other pricings (boost) and releases it to the same two actuaries."""
    person = get_person(db, body.by)
    p = get_pricing(db, pricing_id, person)
    if not access.can_reprioritise(person, p):
        raise HTTPException(status_code=403 if p.status == "repricing" else 409,
                            detail="Only the pricing lead confirms a repricing" if p.status == "repricing" else "This pricing isn't waiting for re-prioritisation")
    p.boost = body.boost
    if body.due_date:
        p.due_date = body.due_date
    p.status = "assigned"
    service.update_status(p)
    service.refresh_priority(db, p)
    p.add_activity(person.email, "repricing prioritised", f"Round {p.round}, boost {body.boost}" + (f", due {body.due_date}" if body.due_date else ""))
    what = f"{p.cedent} · {p.programme}, {service.scope_label(p)}"
    service.notify(db, p.first_actuary, "repricing", f"Repricing P-{p.number} (round {p.round})", f"{what}: {p.repricing_reason or ''} Due {p.due_date}.", pricing=p)
    service.notify(db, p.reviewer, "repricing", f"Repricing P-{p.number} to review again (round {p.round})", f"{what}: {p.repricing_reason or ''}", pricing=p)
    db.commit()
    return detail(db, p, person)


@router.post("/pricing/{pricing_id}/due-date", response_model=PricingDetail)
def set_pricing_due_date(pricing_id: uuid.UUID, body: PricingDueDate, db: Session = Depends(get_db)) -> PricingDetail:
    """The pricing lead (or the admin, or the deal's underwriter) changes one pricing's due date."""
    person = get_person(db, body.by)
    p = get_pricing(db, pricing_id, person)
    if not access.can_set_due(person, p):
        raise HTTPException(status_code=403, detail="Only the pricing lead, the admin or the deal's underwriter can change the due date")
    old, p.due_date = p.due_date, body.due_date
    service.refresh_priority(db, p)
    p.add_activity(person.email, "due date changed", f"{old} -> {body.due_date}")
    db.commit()
    return detail(db, p, person)


@router.post("/deals/{deal_id}/pricing-due-date", response_model=PricingPage)
def set_deal_pricing_due_date(deal_id: uuid.UUID, body: PricingDueDate, db: Session = Depends(get_db)) -> PricingPage:
    """The underwriter sets when they need the pricing: the deal's date and every open pricing of the deal."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    if not (deal_access.owns(person, deal) or person.role == "admin" or access.is_lead(person)):
        raise HTTPException(status_code=403, detail="Only the deal's underwriter, the pricing lead or the admin can set the pricing due date")
    deal.pricing_due_date = body.due_date
    deal.add_activity(person.email, "pricing due date set", str(body.due_date))
    pricings = db.scalars(select(Pricing).where(Pricing.deal_id == deal.id).order_by(Pricing.layer)).all()
    for p in pricings:
        if p.status != "completed":
            p.due_date = body.due_date
            service.refresh_priority(db, p)
            p.add_activity(person.email, "due date changed", f"Deal date set to {body.due_date}")
    db.commit()
    return PricingPage(items=[out(p) for p in pricings], total=len(pricings))


@router.post("/pricing/{pricing_id}/step", response_model=PricingDetail)
def pricing_step(pricing_id: uuid.UUID, body: PricingStepRequest, db: Session = Depends(get_db)) -> PricingDetail:
    """One step of the loop. Hand-over notifies the reviewer; completion notifies the deal's underwriter,
    and again when every contract of the deal is priced."""
    person = get_person(db, body.by)
    p = get_pricing(db, pricing_id, person)
    if not access.can_step(person, p, body.step):
        raise HTTPException(status_code=409, detail=f"You can't do '{STEP_LABELS[body.step]}' on this pricing now")
    now = datetime.now(timezone.utc)
    who, _, to = STEPS[body.step]
    if who == "first":
        p.first_status = to
        if body.step == "start":
            p.first_started_at = now
        elif body.step == "hand_over":
            p.handed_over_at = p.review_started_at = now
            p.review_status = "in_review"
            service.notify(db, p.reviewer, "pricing_handed_over", f"Pricing #{p.number} handed over to you",
                           f"{p.cedent} · {p.programme}, {service.scope_label(p)}: the first actuary has finished. Due {p.due_date or 'not set'}.", pricing=p)
        else:
            p.first_done_at = now
    else:
        p.review_status = to
        p.review_done_at = now
    service.update_status(p)
    p.add_activity(person.email, STEP_LABELS[body.step])
    if p.status == "completed":
        p.completed_at = now
        p.add_activity("system", "pricing completed", "Both actuaries agreed" if p.reviewer else "Roll-forward done")
        service.notify(db, p.underwriter, "pricing_ready", f"Pricing ready: {p.cedent} · {p.programme}, {service.scope_label(p)}",
                       "Both actuaries marked it done." if p.reviewer else "Roll-forward done by the first actuary.", pricing=p)
        db.flush()
        siblings = db.scalars(select(Pricing.status).where(Pricing.deal_id == p.deal_id)).all() if p.deal_id else []
        if siblings and all(s == "completed" for s in siblings):
            service.notify(db, p.underwriter, "deal_priced", f"Deal fully priced: {p.cedent} · {p.programme}",
                           f"All {len(siblings)} pricing{'s' if len(siblings) > 1 else ''} are completed.", deal_id=p.deal_id)
            deal = db.get(Deal, p.deal_id)
            if deal and deal.status == "ready_for_pricing":
                offer.after_pricing(db, deal)  # referral (the CUO or the underwriter), or back to the offer after a repricing per FOTs
    db.commit()
    return detail(db, p, person)


# ---------------------------------------------------------------- notifications (in-app inbox)


@router.get("/notifications", response_model=NotificationPage)
def list_notifications(as_user: str = Query(...), limit: int = Query(30, ge=1, le=200), db: Session = Depends(get_db)) -> NotificationPage:
    person = get_person(db, as_user)
    items = db.scalars(select(Notification).where(Notification.recipient == person.email)
                       .order_by(Notification.created_at.desc()).limit(limit)).all()
    unread = db.scalar(select(func.count()).where(Notification.recipient == person.email, Notification.read_at.is_(None))) or 0
    return NotificationPage(items=[NotificationOut.model_validate(n) for n in items], unread=unread)


@router.post("/notifications/read", response_model=NotificationPage)
def mark_notifications_read(body: NotificationsRead, db: Session = Depends(get_db)) -> NotificationPage:
    person = get_person(db, body.as_user)
    stmt = select(Notification).where(Notification.recipient == person.email, Notification.read_at.is_(None))
    if body.ids is not None:
        stmt = stmt.where(Notification.id.in_(body.ids))
    for n in db.scalars(stmt):
        n.read_at = datetime.now(timezone.utc)
    db.commit()
    return list_notifications(as_user=body.as_user, limit=30, db=db)  # called directly: no Query defaults
