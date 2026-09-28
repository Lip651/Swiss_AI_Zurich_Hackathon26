"""The referral phase: from "every pricing completed" to the offer (see docs/pricing/SPEC.md, Referral).

enter()   the last pricing of a deal is completed: the referral gate decides who takes the decision
decide()  complete (-> offer), repricing (chosen pricings back to the pricing loop), decline, or refer
          (the underwriter asks the CUO to decide)
"""

from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deals import referral, service
from app.deals.domain import LIVE
from app.models import Deal, DealPerson, Pricing
from app.pricing import service as pricing_service


def _cuo(db: Session) -> str | None:
    return db.scalar(select(DealPerson.email).where(DealPerson.role == "cuo"))


def enter(db: Session, deal: Deal) -> None:
    """Every pricing is completed: run the referral gate; the CUO or the underwriter decides."""
    rules, version = service.load_rules(db)
    live = db.scalars(select(Deal).where(Deal.status.in_(LIVE))).all()
    exposure = referral.exposure(live if deal in live else [*live, deal])
    result = referral.evaluate(deal, exposure, rules, version)
    deal.status, deal.referral_result = "referral", result.model_dump(mode="json")
    deal.referral_cuo, deal.referral_voluntary = result.cuo_required, False
    deal.referral_decision = deal.referral_decided_by = deal.referral_decided_at = deal.referral_notes = None
    deal.referral_round = (deal.referral_round or 0) + 1
    deal.adhoc_meeting_at = deal.adhoc_booked_by = None
    why = "; ".join(h.label for h in result.hits)
    deal.add_activity("system", "referral", f"CUO referral: {why}" if result.cuo_required else "No CUO referral needed: the underwriter decides")
    title = f"Referral: {deal.cedent} · {deal.name}"
    pricing_service.notify(db, deal.underwriter, "referral", title,
                           f"Every pricing is ready. CUO referral required ({why})." if result.cuo_required
                           else "Every pricing is ready. No CUO referral needed: your decision.", deal_id=deal.id)
    if result.cuo_required:
        pricing_service.notify(db, _cuo(db), "referral", title, f"CUO referral required: {why}.", deal_id=deal.id)


def reprice(db: Session, deal: Deal, pricings: list[Pricing], by: str, reason: str, due: date | None) -> None:
    """Chosen pricings go back to the pricing loop: same two actuaries, a new round, waiting for the lead
    to re-prioritise them (confirm with a boost). The finished round is kept in `rounds`."""
    lead = pricing_service.current_lead(db)
    for p in pricings:
        first, review = pricing_service.durations(p)
        p.rounds = [*(p.rounds or []), {"round": p.round, "completed_at": p.completed_at.isoformat() if p.completed_at else None,
                                        "first_hours": first, "review_hours": review}]
        p.round += 1
        p.status, p.boost, p.repricing_reason = "repricing", None, reason
        p.first_status, p.review_status = "not_started", "waiting" if p.reviewer else None
        p.first_started_at = p.handed_over_at = p.first_done_at = p.review_started_at = p.review_done_at = p.completed_at = None
        if due:
            p.due_date = due
        p.add_activity(by, "repricing asked", f"Round {p.round}: {reason}")
        pricing_service.refresh_priority(db, p)
        pricing_service.notify(db, lead.email if lead else None, "repricing", f"Repricing to prioritise: P-{p.number}",
                               f"{p.cedent} · {p.programme}, {pricing_service.scope_label(p)}: {reason}", pricing=p)
    deal.status = "ready_for_pricing"
    if due:
        deal.pricing_due_date = due


def decide(db: Session, deal: Deal, person: DealPerson, action: str, notes: str | None,
           pricing_ids: list, due: date | None) -> None:
    now = datetime.now(timezone.utc)
    if action == "refer":
        deal.referral_cuo, deal.referral_voluntary = True, True
        deal.add_activity(person.email, "referred to the CUO", notes)
        pricing_service.notify(db, _cuo(db), "referral", f"Referral: {deal.cedent} · {deal.name}",
                               f"Referred by the underwriter: {notes}", deal_id=deal.id)
        return
    deal.referral_decision, deal.referral_decided_by, deal.referral_decided_at, deal.referral_notes = (
        {"complete": "completed", "repricing": "repricing", "decline": "declined"}[action], person.email, now, notes)
    if action == "complete":
        deal.status = "offer"
        deal.add_activity(person.email, "referral completed", notes)
    elif action == "decline":
        deal.status, deal.decline_reason = "declined", notes
        deal.add_activity(person.email, "declined at referral", notes)
    else:
        pricings = db.scalars(select(Pricing).where(Pricing.deal_id == deal.id)).all()
        chosen = [p for p in pricings if not pricing_ids or p.id in set(pricing_ids)]
        reprice(db, deal, chosen, person.email, notes or "", due)
        deal.add_activity(person.email, "repricing asked", f"{notes} · P-{', P-'.join(str(p.number) for p in chosen)}")
    if person.email != deal.underwriter:  # the CUO decided: the underwriter is told
        what = {"completed": "Referral completed", "repricing": "Repricing asked", "declined": "Declined at referral"}[deal.referral_decision]
        pricing_service.notify(db, deal.underwriter, "referral", f"{what}: {deal.cedent} · {deal.name}", notes or "", deal_id=deal.id)


def ensure_all(db: Session) -> int:
    """Startup: deals whose pricings are all completed but that never entered referral (e.g. priced
    before this phase existed) enter it now."""
    entered = 0
    for deal in db.scalars(select(Deal).where(Deal.status == "ready_for_pricing")):
        statuses = db.scalars(select(Pricing.status).where(Pricing.deal_id == deal.id)).all()
        if statuses and all(s == "completed" for s in statuses):
            from app.deals import offer  # imported here: offer builds on this module
            offer.after_pricing(db, deal)
            entered += 1
    db.commit()
    return entered
