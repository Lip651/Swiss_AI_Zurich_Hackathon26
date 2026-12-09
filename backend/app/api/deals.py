"""Reinsurance deals: submission setup, the gate, the CUO's decision (see docs/deals/SPEC.md)."""

import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import UnicodeText, case, cast, func, or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.dbtypes import json_has_any, nulls_last
from app.deals import access, insights, meetings, offer, referral_flow, service
from app.deals.domain import (
    COUNTRY_NAMES,
    DECISION_STATUS,
    EDITABLE,
    FINISHED,
    OFFICE_COUNTRIES,
    OPEN,
    STRUCTURE_LABELS,
    TRANSITIONS,
    DealStatus,
    FileKind,
)
from app.deals.schemas import (
    AdhocSlot,
    CedentOut,
    CountryOut,
    DealActor,
    DealAssign,
    DealComplete,
    DealCreate,
    DealDecision,
    DealDecline,
    DealDetail,
    DealInsights,
    DealFields,
    DealFileOut,
    DealOut,
    DealPage,
    DealPersonOut,
    DealFotRepricing,
    DealFots,
    DealQuote,
    DealReferralAction,
    DealResponse,
    DealSapRegistered,
    DealWrite,
    ShareEntry,
    DealReference,
    DealRulesOut,
    DealRulesUpdate,
    DealUpdate,
    DealView,
    GateResult,
    MeetingSlotUpdate,
    MeetingsOverview,
    PreviousTriage,
    UnderwriterMeeting,
)
from app.models import Cedent, Deal, DealContract, DealFile, DealPerson, DealProgram, Pricing
from app.pricing import service as pricing_service

router = APIRouter(prefix="/deals", tags=["deals"])

MAX_FILE_BYTES = 10 * 1024 * 1024
ROLE_NAMES = {"assistant": "an underwriting assistant", "underwriter": "the deal's underwriter", "cuo": "the CUO", "admin": "the admin"}


# ---------------------------------------------------------------- helpers


def get_person(db: Session, email: str | None) -> DealPerson:
    person = db.get(DealPerson, email) if email else None
    if person is None:
        raise HTTPException(status_code=400, detail=f"Unknown person '{email}': send the email of the person acting")
    return person


def get_deal(db: Session, deal_id: uuid.UUID, person: DealPerson) -> Deal:
    deal = db.get(Deal, deal_id)
    if deal is None or not access.can_see(person, deal):  # hidden deals look like missing ones
        raise HTTPException(status_code=404, detail="Deal not found")
    return deal


def require(allowed: bool, deal: Deal, statuses: tuple[str, ...], what: str, who: str) -> None:
    """409 when the deal's status doesn't allow the action at all, 403 when this person may not do it."""
    if deal.status not in statuses:
        raise HTTPException(status_code=409, detail=f"The deal is '{deal.status.replace('_', ' ')}': you can't {what} now")
    if not allowed:
        raise HTTPException(status_code=403, detail=f"Only {who} can {what}")


def check_underwriter(db: Session, email: str | None, deal: Deal) -> None:
    if email is None:
        return
    person = db.get(DealPerson, email)
    if person is None or person.role != "underwriter":
        raise HTTPException(status_code=400, detail=f"'{email}' is not an underwriter")
    if not access.can_eligibly_own(person, deal):
        countries = ", ".join(COUNTRY_NAMES.get(c, c) for c in deal.countries)  # type: ignore[call-overload]
        raise HTTPException(status_code=400, detail=f"{person.name} doesn't cover {countries}: pick an underwriter of one of the deal's countries")


def apply_fields(db: Session, deal: Deal, body: DealFields) -> None:
    rules, _ = service.load_rules(db)
    for field, value in body.model_dump(exclude={"programs", "by", "underwriter"}).items():
        setattr(deal, field, value)
    service.set_programs(deal, body.programs, rules)
    service.refresh_priority(db, deal, rules)


TZ = ZoneInfo(settings.deals_timezone)
COMPUTED = ("pricings_done", "pricings_total", "next_meeting_at", "meeting_kind", "meeting_flag", "triage_reasons", "gate_preview", "missing_for_submit",
            "allowed_actions", "previous")


def meeting_fields(deal: Deal, people: dict[str, DealPerson], now: datetime) -> dict:
    at, kind, flagged = meetings.meeting_for(deal, people.get(deal.underwriter or ""), now, TZ)
    if deal.status == "referral":  # the CUO's agenda says why it is a referral
        reasons = [f"Referral: {h['label']}" for h in (deal.referral_result or {}).get("hits", [])] or (
            ["Referral: referred by the underwriter"] if deal.referral_voluntary else [])
    else:
        reasons = [h["label"] for h in (deal.gate_result or {}).get("hits", [])] if deal.status == "triage_required" else []
    return {"next_meeting_at": at, "meeting_kind": kind, "meeting_flag": flagged, "triage_reasons": list(dict.fromkeys(reasons))}


def people_by_email(db: Session) -> dict[str, DealPerson]:
    return {p.email: p for p in db.scalars(select(DealPerson))}


def pricing_progress(db: Session, deals: list[Deal]) -> dict[uuid.UUID, tuple[int, int]]:
    """Per deal: (completed pricings, all pricings)."""
    if not deals:
        return {}
    rows = db.execute(select(Pricing.deal_id, func.count(), func.sum(case((Pricing.status == "completed", 1), else_=0)))
                      .where(Pricing.deal_id.in_([d.id for d in deals])).group_by(Pricing.deal_id)).all()
    return {deal_id: (int(done or 0), int(total)) for deal_id, total, done in rows}


def outs(db: Session, deals: list[Deal]) -> list[DealOut]:
    people, now = people_by_email(db), datetime.now(timezone.utc)
    progress = pricing_progress(db, deals)
    return [DealOut.model_validate({**{k: getattr(d, k) for k in DealOut.model_fields if k not in COMPUTED},
                                    **meeting_fields(d, people, now),
                                    "pricings_done": progress.get(d.id, (0, 0))[0],
                                    "pricings_total": progress.get(d.id, (0, 0))[1]}) for d in deals]


def detail(db: Session, deal: Deal, person: DealPerson) -> DealDetail:
    editable = deal.status in EDITABLE
    return DealDetail.model_validate({
        **{k: getattr(deal, k) for k in DealDetail.model_fields if k not in COMPUTED},
        **meeting_fields(deal, people_by_email(db), datetime.now(timezone.utc)),
        **dict(zip(("pricings_done", "pricings_total"), pricing_progress(db, [deal]).get(deal.id, (0, 0)))),
        "gate_preview": service.run_gate(db, deal) if editable else None,
        "missing_for_submit": service.missing_for_submit(deal) if editable else [],
        "allowed_actions": access.allowed_actions(person, deal),
        "previous": previous_triage(db, deal, person),
    })


def previous_triage(db: Session, deal: Deal, person: DealPerson) -> PreviousTriage | None:
    """The renewed deal's triage outcome, shown on its renewal (only when the viewer may see it)."""
    old = db.get(Deal, deal.renewal_of) if deal.renewal_of else None
    if old is None or not access.can_see(person, old):
        return None
    reasons = list(dict.fromkeys(h["label"] for h in (old.gate_result or {}).get("hits", [])))
    return PreviousTriage.model_validate({**{k: getattr(old, k) for k in PreviousTriage.model_fields if k != "triage_reasons"},
                                          "triage_reasons": reasons})


# ---------------------------------------------------------------- reference data, people, rules


@router.get("/reference", response_model=DealReference)
def deal_reference() -> DealReference:
    return DealReference(
        countries=[CountryOut(code=code, name=name) for code, name in sorted(COUNTRY_NAMES.items(), key=lambda kv: kv[1])],
        office_countries=list(OFFICE_COUNTRIES),
        structure_labels=STRUCTURE_LABELS,
    )


@router.get("/people", response_model=list[DealPersonOut])
def list_deal_people(db: Session = Depends(get_db)) -> list[DealPerson]:
    order = {"admin": 0, "cuo": 1, "assistant": 2, "underwriter": 3}
    return sorted(db.scalars(select(DealPerson)).all(), key=lambda p: (order.get(p.role, 9), p.name))


@router.get("/cedents", response_model=list[CedentOut])
def list_cedents(db: Session = Depends(get_db)) -> list[Cedent]:
    return list(db.scalars(select(Cedent).order_by(Cedent.name)).all())


@router.get("/rules", response_model=DealRulesOut)
def get_deal_rules(db: Session = Depends(get_db)) -> DealRulesOut:
    row = service.rule_set(db)
    db.commit()
    return DealRulesOut(version=row.version, rules=row.rules, updated_by=row.updated_by, updated_at=row.updated_at)


@router.put("/rules", response_model=DealRulesOut)
def update_deal_rules(body: DealRulesUpdate, db: Session = Depends(get_db)) -> DealRulesOut:
    """Admin only. Bumps the rule version; gate results already recorded keep the version they used."""
    person = get_person(db, body.by)
    if person.role != "admin":
        raise HTTPException(status_code=403, detail="Only the admin can change the deal rules")
    row = service.rule_set(db)
    row.rules, row.version, row.updated_by = body.rules.model_dump(mode="json"), row.version + 1, person.email
    for deal in db.scalars(select(Deal).where(Deal.status.in_(OPEN))):
        service.refresh_eur(deal, body.rules)  # EUR amounts at the new FX rates
        service.refresh_priority(db, deal, body.rules)
    for pricing in db.scalars(select(Pricing).where(Pricing.status != "completed", Pricing.source != "archive")):
        pricing_service.refresh_priority(db, pricing)  # the pricing weights may have changed too
    db.commit()
    db.refresh(row)
    return DealRulesOut(version=row.version, rules=row.rules, updated_by=row.updated_by, updated_at=row.updated_at)


# ---------------------------------------------------------------- deals


@router.get("", response_model=DealPage)
def list_deals(
    as_user: str = Query(..., description="Email of the person viewing: decides what they may see"),
    view: DealView = Query("all"),
    status: DealStatus | None = None,
    q: str | None = Query(None, description="Search deal name, cedents and SAP numbers"),
    include_closed: bool = Query(False, description="Also list ready-for-pricing, declined and rejected deals"),
    sort: str = Query("priority_score", pattern="^(priority_score|number|quote_deadline)$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> DealPage:
    person = get_person(db, as_user)
    service.refresh_stale_priorities(db)
    stmt = select(Deal)
    if not access.sees_everything(person):
        if person.role != "underwriter" or not person.countries:
            return DealPage(items=[], total=0)
        stmt = stmt.where(json_has_any(Deal.countries, person.countries))
    if view == "action":
        waiting_on = {
            "assistant": Deal.status.in_(EDITABLE)
                         | (Deal.status.in_(("signed", "not_taken_up")) & Deal.sap_registered_at.is_(None)),  # SAP to register
            "underwriter": (Deal.underwriter == person.email) & ((Deal.status.in_((*EDITABLE, "triage_not_required", "offer", "written"))
                                                                 | ((Deal.status == "referral") & (Deal.referral_cuo.is_(None) | (Deal.referral_cuo == False)))
                                                                 | (Deal.status.in_(("signed", "not_taken_up")) & Deal.sap_registered_at.is_(None)))),
            "cuo": (Deal.status == "triage_required") | ((Deal.status == "referral") & (Deal.referral_cuo == True)),
            "admin": Deal.status.in_((*OPEN, "referral")),
            "actuary": Deal.status == "ready_for_pricing",
        }[person.role]
        stmt = stmt.where(waiting_on)
    elif view == "mine":
        mine = {"underwriter": Deal.underwriter, "assistant": Deal.created_by, "cuo": Deal.decided_by}.get(person.role)
        stmt = stmt.where(mine == person.email) if mine is not None else stmt
    if status:
        stmt = stmt.where(Deal.status == status)
    elif not include_closed and view == "all":
        # Hide only deals with nothing left to do; priced, referred and offered deals stay listed
        done = Deal.status.in_(FINISHED) | (Deal.status.in_(("signed", "not_taken_up")) & Deal.sap_registered_at.is_not(None))
        stmt = stmt.where(~done)
    if q:
        sap = select(DealProgram.deal_id).join(DealContract).where(DealContract.sap_number.ilike(f"%{q}%"))
        stmt = stmt.where(or_(Deal.name.ilike(f"%{q}%"), cast(Deal.cedents, UnicodeText).ilike(f"%{q}%"), Deal.id.in_(sap)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "priority_score": nulls_last(Deal.priority_score, desc=True),
        "quote_deadline": nulls_last(Deal.quote_deadline),
        "number": [],
    }[sort]
    items = db.scalars(stmt.order_by(*order, Deal.number.desc()).limit(limit).offset(offset)).all()
    return DealPage(items=outs(db, list(items)), total=total)


@router.get("/meetings", response_model=MeetingsOverview)
def list_triage_meetings(as_user: str = Query(...), db: Session = Depends(get_db)) -> MeetingsOverview:
    """The CUO's triage meetings: every underwriter's next weekly 1:1 with its agenda, the ad-hoc slots,
    and the deals whose deadline comes before their meeting. Underwriters see only their own."""
    person = get_person(db, as_user)
    service.refresh_stale_priorities(db)
    people, now = people_by_email(db), datetime.now(timezone.utc)
    underwriters = [p for p in people.values() if p.role == "underwriter" and (access.sees_everything(person) or p.email == person.email)]
    if not underwriters:
        return MeetingsOverview(timezone=settings.deals_timezone, needs_slot=[], ad_hoc=[], weekly=[])
    waiting_for_cuo = (Deal.status == "triage_required") | ((Deal.status == "referral") & (Deal.referral_cuo == True))
    deals = db.scalars(select(Deal).where(waiting_for_cuo, Deal.underwriter.in_([u.email for u in underwriters]))
                       .order_by(*nulls_last(Deal.priority_score, desc=True), Deal.number)).all()
    rows = outs(db, list(deals))
    far = datetime.max.replace(tzinfo=timezone.utc)
    weekly = sorted(
        (UnderwriterMeeting(underwriter=u, next_at=meetings.next_weekly(u, now, TZ),
                            agenda=[d for d in rows if d.underwriter == u.email and d.meeting_kind == "weekly"]) for u in underwriters),
        key=lambda m: m.next_at or far)
    return MeetingsOverview(
        timezone=settings.deals_timezone,
        needs_slot=[d for d in rows if d.meeting_flag],
        ad_hoc=sorted((d for d in rows if d.meeting_kind == "ad_hoc"), key=lambda d: d.next_meeting_at or far),
        weekly=weekly,
    )


@router.get("/insights", response_model=DealInsights)
def deal_insights(as_user: str = Query(...), db: Session = Depends(get_db)) -> DealInsights:
    """Dashboard KPIs over the deals the viewer may see (an underwriter: their country offices)."""
    person = get_person(db, as_user)
    stmt = select(Deal)
    if not access.sees_everything(person):
        if person.role != "underwriter" or not person.countries:
            return insights.compute([], flagged=0)
        stmt = stmt.where(json_has_any(Deal.countries, person.countries))
    deals = list(db.scalars(stmt))
    people, now = people_by_email(db), datetime.now(timezone.utc)
    flagged = sum(1 for d in deals if meetings.meeting_for(d, people.get(d.underwriter or ""), now, TZ)[2])
    return insights.compute(deals, flagged=flagged, now=now)


@router.put("/people/{email}/meeting", response_model=DealPersonOut)
def set_meeting_slot(email: str, body: MeetingSlotUpdate, db: Session = Depends(get_db)) -> DealPerson:
    """Change an underwriter's weekly 1:1 with the CUO (CUO or admin)."""
    person = get_person(db, body.by)
    if not access.can_set_meeting_slots(person):
        raise HTTPException(status_code=403, detail="Only the CUO or the admin can change the weekly 1:1s")
    underwriter = db.get(DealPerson, email)
    if underwriter is None or underwriter.role != "underwriter":
        raise HTTPException(status_code=404, detail=f"'{email}' is not an underwriter")
    if (body.weekday is None) != (body.time is None):
        raise HTTPException(status_code=400, detail="Give both a weekday and a time, or neither to remove the slot")
    underwriter.meeting_weekday, underwriter.meeting_time = body.weekday, body.time
    db.commit()
    return underwriter


@router.post("", response_model=DealDetail, status_code=201)
def create_deal(body: DealCreate, db: Session = Depends(get_db)) -> DealDetail:
    person = get_person(db, body.by)
    if not access.can_create(person):
        raise HTTPException(status_code=403, detail="Only an underwriting assistant or the admin can create deals")
    deal = Deal(created_by=person.email, source="manual", status="received")
    apply_fields(db, deal, body)
    check_underwriter(db, body.underwriter, deal)
    deal.underwriter = body.underwriter
    if body.programs:
        deal.status = "setup"
    deal.add_activity(person.email, "created", f"Underwriter: {body.underwriter}" if body.underwriter else None)
    db.add(deal)
    db.commit()
    return detail(db, deal, person)


@router.get("/{deal_id}", response_model=DealDetail)
def get_deal_detail(deal_id: uuid.UUID, as_user: str = Query(...), db: Session = Depends(get_db)) -> DealDetail:
    person = get_person(db, as_user)
    return detail(db, get_deal(db, deal_id, person), person)


@router.put("/{deal_id}", response_model=DealDetail)
def update_deal(deal_id: uuid.UUID, body: DealUpdate, db: Session = Depends(get_db)) -> DealDetail:
    """Save the submission setup: programs, contracts and layers as a whole (rows keep their id)."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    require(access.can_edit(person, deal), deal, EDITABLE, "edit the submission setup", "an assistant or the deal's underwriter")
    apply_fields(db, deal, body)
    if deal.underwriter:
        check_underwriter(db, deal.underwriter, deal)
    if deal.status == "received":
        deal.status = TRANSITIONS["start_setup"][1]
    deal.add_activity(person.email, "setup saved")
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/assign", response_model=DealDetail)
def assign_deal(deal_id: uuid.UUID, body: DealAssign, db: Session = Depends(get_db)) -> DealDetail:
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    require(access.can_assign(person, deal), deal, OPEN, "pick the underwriter", "an underwriting assistant")
    check_underwriter(db, body.underwriter, deal)
    previous, deal.underwriter = deal.underwriter, body.underwriter
    deal.add_activity(person.email, "underwriter assigned", f"{previous} -> {body.underwriter}" if previous else body.underwriter)
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/submit", response_model=DealDetail)
def submit_deal(deal_id: uuid.UUID, body: DealActor, db: Session = Depends(get_db)) -> DealDetail:
    """The underwriter sends the setup through the gate: Triage required or not required."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    require(access.can_submit(person, deal), deal, EDITABLE, "submit the deal to the gate", ROLE_NAMES["underwriter"])
    missing = service.missing_for_submit(deal)
    if missing:
        raise HTTPException(status_code=400, detail=f"Complete the submission setup first: {', '.join(missing)}")
    result: GateResult = service.run_gate(db, deal)
    deal.gate_result = result.model_dump(mode="json")
    deal.triage_required = result.triage_required
    deal.status = "triage_required" if result.triage_required else "triage_not_required"
    deal.submitted_at = datetime.now(timezone.utc)
    deal.cuo_decision = deal.cuo_conditions = deal.cuo_notes = deal.decided_by = deal.decided_at = None  # history stays in the activity
    deal.adhoc_meeting_at = deal.adhoc_booked_by = None  # a new round starts at the next weekly 1:1
    fired = "; ".join(h.label + (f" (layer {h.layer})" if h.layer else "") for h in result.hits)
    deal.add_activity(person.email, "submitted to the gate",
                      f"Triage required: {fired}" if result.triage_required else "Triage not required")
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/complete", response_model=DealDetail)
def complete_triage(deal_id: uuid.UUID, body: DealComplete, db: Session = Depends(get_db)) -> DealDetail:
    """No triage needed: the underwriter marks the triage completed, the deal is ready for pricing."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    require(access.can_complete(person, deal), deal, TRANSITIONS["complete"][0], "mark the triage completed", ROLE_NAMES["underwriter"])
    deal.status, deal.ready_at = TRANSITIONS["complete"][1], datetime.now(timezone.utc)
    deal.add_activity(person.email, "triage completed", body.note)
    pricing_service.create_for_deal(db, deal)  # every contract goes to the pricing lead's queue
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/decline", response_model=DealDetail)
def decline_deal(deal_id: uuid.UUID, body: DealDecline, db: Session = Depends(get_db)) -> DealDetail:
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    require(access.can_decline(person, deal), deal, TRANSITIONS["decline"][0], "decline the deal", ROLE_NAMES["underwriter"])
    deal.status, deal.decline_reason = TRANSITIONS["decline"][1], body.reason
    deal.add_activity(person.email, "declined", body.reason)
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/decision", response_model=DealDetail)
def decide_triage(deal_id: uuid.UUID, body: DealDecision, db: Session = Depends(get_db)) -> DealDetail:
    """The CUO's outcome of the triage discussion."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    require(access.can_decide(person, deal), deal, ("triage_required",), "decide on the triage", ROLE_NAMES["cuo"])
    if body.decision == "accepted_with_conditions" and not (body.conditions or "").strip():
        raise HTTPException(status_code=400, detail="List the conditions")
    if body.decision in ("rejected", "sent_back") and not (body.notes or "").strip():
        raise HTTPException(status_code=400, detail="Add a note saying why")
    now = datetime.now(timezone.utc)
    deal.status = DECISION_STATUS[body.decision]
    deal.cuo_decision, deal.decided_by, deal.decided_at = body.decision, person.email, now
    deal.cuo_conditions = (body.conditions or "").strip() or None
    deal.cuo_notes = (body.notes or "").strip() or None
    if deal.status == "ready_for_pricing":
        deal.ready_at = now
        pricing_service.create_for_deal(db, deal)  # every contract goes to the pricing lead's queue
    note = " · ".join(x for x in (deal.cuo_conditions and f"Conditions: {deal.cuo_conditions}", deal.cuo_notes) if x)
    deal.add_activity(person.email, f"CUO: {body.decision.replace('_', ' ')}", note or None)
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/adhoc", response_model=DealDetail)
def book_adhoc_slot(deal_id: uuid.UUID, body: AdhocSlot, db: Session = Depends(get_db)) -> DealDetail:
    """The CUO books (or cancels) an ad-hoc triage slot, e.g. when the deadline comes before the next weekly 1:1."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    require(access.can_schedule(person, deal), deal, ("triage_required", "referral"), "book a slot with the CUO", ROLE_NAMES["cuo"])
    if body.at is not None:
        at = body.at if body.at.tzinfo else body.at.replace(tzinfo=TZ)  # a time without zone is desk time
        if at <= datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="Pick a time in the future")
        deal.adhoc_meeting_at, deal.adhoc_booked_by = at, person.email
        deal.add_activity(person.email, "ad-hoc triage slot booked", at.astimezone(TZ).strftime("%a %d %b %Y, %H:%M"))
    else:
        deal.adhoc_meeting_at = deal.adhoc_booked_by = None
        deal.add_activity(person.email, "ad-hoc triage slot cancelled", "Back to the weekly 1:1")
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/referral", response_model=DealDetail)
def referral_decision(deal_id: uuid.UUID, body: DealReferralAction, db: Session = Depends(get_db)) -> DealDetail:
    """The referral: complete (-> offer), repricing (chosen pricings back to pricing, same actuaries, new due
    date), decline, or - for the underwriter deciding alone - refer to the CUO."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    who = "the CUO" if deal.referral_cuo else ROLE_NAMES["underwriter"]
    require(access.decides_referral(person, deal), deal, ("referral",), "decide the referral", who)
    notes = (body.notes or "").strip() or None
    if body.action in ("repricing", "decline", "refer") and not notes:
        raise HTTPException(status_code=400, detail="Add a note saying why")
    if body.action == "refer" and deal.referral_cuo:
        raise HTTPException(status_code=409, detail="The CUO already decides this referral")
    if body.action == "repricing":
        ids = set(db.scalars(select(Pricing.id).where(Pricing.deal_id == deal.id)))
        if not ids or not set(body.pricing_ids) <= ids:
            raise HTTPException(status_code=400, detail="Pick pricings of this deal to redo")
    referral_flow.decide(db, deal, person, body.action, notes, list(body.pricing_ids), body.due_date)
    db.commit()
    return detail(db, deal, person)


# ---------------------------------------------------------------- offer


def offer_guard(db: Session, deal_id: uuid.UUID, by: str, step: str, what: str) -> tuple[DealPerson, Deal]:
    person = get_person(db, by)
    deal = get_deal(db, deal_id, person)
    if not access.offer_step(person, deal, step):
        allowed = access.owns(person, deal) or person.role == "admin"
        raise HTTPException(status_code=409 if allowed else 403,
                            detail=f"You can't {what} now" if allowed else f"Only {ROLE_NAMES['underwriter']} can {what}")
    return person, deal


def share_map(deal: Deal, shares: list[ShareEntry], every: bool) -> dict:
    ids = {x.id for x in deal.layers}
    given = {s.layer_id: s.share for s in shares}
    if not set(given) <= ids:
        raise HTTPException(status_code=400, detail="A share refers to a layer of another deal")
    if every and set(given) != ids:
        raise HTTPException(status_code=400, detail="Give a share for every layer of every contract")
    return given


@router.post("/{deal_id}/quote", response_model=DealDetail)
def place_quotation(deal_id: uuid.UUID, body: DealQuote, db: Session = Depends(get_db)) -> DealDetail:
    """Optional, before the FOTs: the quotation (date, quoted share per layer, note). No prices."""
    person, deal = offer_guard(db, deal_id, body.by, "quote", "place a quotation")
    offer.quote(deal, person.email, share_map(deal, body.shares, every=False), (body.note or "").strip() or None)
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/fots", response_model=DealDetail)
def record_fots(deal_id: uuid.UUID, body: DealFots, db: Session = Depends(get_db)) -> DealDetail:
    """The firm order terms arrived: share offered per layer and the offer deadline (respond-by)."""
    person, deal = offer_guard(db, deal_id, body.by, "fots", "record the FOTs")
    offer.fots(deal, person.email, share_map(deal, body.shares, every=False), body.offer_deadline, (body.note or "").strip() or None)
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/fot-repricing", response_model=DealDetail)
def repricing_per_fots(deal_id: uuid.UUID, body: DealFotRepricing, db: Session = Depends(get_db)) -> DealDetail:
    """Repricing according to the FOTs: chosen pricings back to the pricing loop (same actuaries; the lead
    re-prioritises them). Afterwards referral again, or straight back to the offer (the underwriter chooses)."""
    person, deal = offer_guard(db, deal_id, body.by, "fot_reprice", "ask for a repricing")
    pricings = db.scalars(select(Pricing).where(Pricing.deal_id == deal.id)).all()
    chosen = [p for p in pricings if not body.pricing_ids or p.id in set(body.pricing_ids)]
    if not chosen:
        raise HTTPException(status_code=400, detail="Pick pricings of this deal to redo")
    offer.reprice(db, deal, person.email, chosen, body.notes.strip(), body.due_date, body.referral_again)
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/write", response_model=DealDetail)
def write_deal(deal_id: uuid.UUID, body: DealWrite, db: Session = Depends(get_db)) -> DealDetail:
    """We write the deal: our written line per layer. Then we wait for the cedent's answer."""
    person, deal = offer_guard(db, deal_id, body.by, "write", "write the deal")
    offer.write(deal, person.email, share_map(deal, body.shares, every=True), (body.note or "").strip() or None)
    db.commit()
    return detail(db, deal, person)


@router.post("/{deal_id}/response", response_model=DealDetail)
def cedent_response(deal_id: uuid.UUID, body: DealResponse, db: Session = Depends(get_db)) -> DealDetail:
    """The cedent's answer: the signed share per layer (0% everywhere = not taken up)."""
    person, deal = offer_guard(db, deal_id, body.by, "response", "record the cedent's answer")
    offer.response(deal, person.email, share_map(deal, body.shares, every=True))
    db.commit()
    return detail(db, deal, person)


@router.get("/{deal_id}/sap-export", response_class=Response)
def sap_export(deal_id: uuid.UUID, as_user: str = Query(...), db: Session = Depends(get_db)) -> Response:
    """The conditions for SAP, one row per layer, with the contract's SAP number (CSV, semicolon-separated)."""
    person = get_person(db, as_user)
    deal = get_deal(db, deal_id, person)
    if deal.status not in ("signed", "not_taken_up"):
        raise HTTPException(status_code=409, detail="The SAP export exists once the cedent has answered (signed or not taken up)")
    if deal.sap_exported_at is None:
        deal.sap_exported_at = datetime.now(timezone.utc)
        deal.add_activity(person.email, "SAP export downloaded")
        db.commit()
    return Response(offer.sap_csv(deal), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="sap-deal-{deal.number}.csv"'})


@router.post("/{deal_id}/sap-registered", response_model=DealDetail)
def sap_registered(deal_id: uuid.UUID, body: DealSapRegistered, db: Session = Depends(get_db)) -> DealDetail:
    """Someone (an assistant or the deal's underwriter) confirms the conditions are uploaded to SAP. Every
    contract needs its SAP number: those still missing are given here."""
    person = get_person(db, body.by)
    deal = get_deal(db, deal_id, person)
    if deal.sap_registered_at:
        raise HTTPException(status_code=409, detail=f"Already registered in SAP by {deal.sap_registered_by}")
    require(access.can_register_sap(person, deal), deal, ("signed", "not_taken_up"), "confirm the SAP registration",
            "an assistant or the deal's underwriter")
    by_id = {c.id: c for c in deal.contracts}
    if not {s.contract_id for s in body.sap_numbers} <= set(by_id):
        raise HTTPException(status_code=400, detail="A SAP number refers to a contract of another deal")
    for s in body.sap_numbers:
        by_id[s.contract_id].sap_number = s.sap_number
    missing = [service.contract_label(c) for c in deal.contracts if not c.sap_number]
    if missing:
        raise HTTPException(status_code=400, detail=f"Give the SAP number of every contract (missing: {', '.join(missing)})")
    offer.registered(deal, person)
    db.commit()
    return detail(db, deal, person)


# ---------------------------------------------------------------- files (cedent data)


@router.post("/{deal_id}/files", response_model=DealFileOut, status_code=201)
async def upload_deal_file(
    deal_id: uuid.UUID,
    by: str = Form(...),
    kind: FileKind = Form("other"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DealFile:
    person = get_person(db, by)
    deal = get_deal(db, deal_id, person)
    require(access.can_edit(person, deal), deal, EDITABLE, "attach files", "an assistant or the deal's underwriter")
    data = await file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Files are limited to 10 MB")
    row = DealFile(filename=file.filename or "file", content_type=file.content_type or "application/octet-stream",
                   size=len(data), kind=kind, data=data, uploaded_by=person.email)
    deal.files.append(row)
    deal.add_activity(person.email, "file attached", f"{row.filename} ({kind.replace('_', ' ')})")
    db.commit()
    return row


@router.get("/{deal_id}/files/{file_id}", response_class=Response)
def download_deal_file(deal_id: uuid.UUID, file_id: uuid.UUID, as_user: str = Query(...), db: Session = Depends(get_db)) -> Response:
    deal = get_deal(db, deal_id, get_person(db, as_user))
    row = db.get(DealFile, file_id)
    if row is None or row.deal_id != deal.id:
        raise HTTPException(status_code=404, detail="File not found")
    return Response(row.data, media_type=row.content_type,
                    headers={"Content-Disposition": f'attachment; filename="{row.filename}"'})


@router.delete("/{deal_id}/files/{file_id}", status_code=204)
def delete_deal_file(deal_id: uuid.UUID, file_id: uuid.UUID, by: str = Query(...), db: Session = Depends(get_db)) -> None:
    person = get_person(db, by)
    deal = get_deal(db, deal_id, person)
    require(access.can_edit(person, deal), deal, EDITABLE, "remove files", "an assistant or the deal's underwriter")
    row = db.get(DealFile, file_id)
    if row is None or row.deal_id != deal.id:
        raise HTTPException(status_code=404, detail="File not found")
    deal.files.remove(row)
    deal.add_activity(person.email, "file removed", row.filename)
    db.commit()
