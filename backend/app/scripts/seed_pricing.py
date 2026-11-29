"""Synthetic pricing history and current pricings for the demo (called by seed_deals).

- Each actuary has line and country specialities (below). The simulated history follows them, so
  the experience the app measures later (milestone 2) reflects them.
- Archive pricings (source="archive", no deal): the demo renewals priced 2 and 3 years ago, and
  last year when the demo has no deal for that year (new business has no history). They stand for the pre-app Excel history.
- Last year's demo deals get completed pricings; this year's ready-for-pricing deals get pricings
  at every stage of the loop (to assign, assigned, in preparation, handed over, in review, completed).
- One pricing per contract, covering all its layers (the layers of a structure are always priced together).
- Pricing scope: one contract is split into two named parts, as a first actuary would do before the
  hand-over (and two contracts of a deal are merged, if a demo deal has several).
Durations by type (first actuary, from the business): roll-forward at most 2 hours, standard 6 hours
to 2 days, in-depth about 2 days, summer study like a standard. Reviews (assumption): 1-8 hours,
in-depth 2-12 hours, starting 0.5-6 hours after the hand-over.
"""

import random
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cedent, Deal, DealChatMessage, DealPerson, Notification, Pricing
from app.pricing import service
from app.pricing.domain import needs_reviewer

# actuary -> (lines, countries) they know best
PROFILES: dict[str, tuple[set[str], set[str]]] = {
    "mathilde.roux@alpinere.example": ({"Property", "Casualty"}, {"FR", "BE", "LU"}),
    "stefan.huber@alpinere.example": ({"Property", "Engineering", "Agriculture"}, {"CH", "DE", "AT"}),
    "emma.clarke@alpinere.example": ({"Marine", "Aviation", "Casualty"}, {"GB", "IE", "US"}),
    "luca.ferrari@alpinere.example": ({"Motor", "Property"}, {"IT", "ES", "PT"}),
    "hannah.becker@alpinere.example": ({"Cyber", "Credit & Surety", "Motor"}, {"DE", "NL", "PL"}),
    "ryan.mitchell@alpinere.example": ({"Property", "Specialty", "Aviation"}, {"US", "CA", "JP", "AU", "MX", "CL"}),
}
# Older names of some programmes (renamed since): the renewal link and the name miss them, so the
# app finds these earlier pricings by meaning (embeddings) and shows it.
OLD_NAMES = {"Property Cat XL": "Nat Cat Programme", "Motor XL": "Motor Liability Excess of Loss Treaty",
             "Property Surplus": "Fire Surplus Treaty", "Casualty Quota Share": "General Liability QS"}
FIRST_HOURS = {"roll_forward": (0.5, 2), "standard": (6, 48), "in_depth": (36, 60), "summer_study": (6, 48)}
REVIEW_HOURS = {"standard": (1, 8), "summer_study": (1, 8), "in_depth": (2, 12)}


def _pick(r: random.Random, actuaries: list[str], line: str | None, country: str | None, exclude: str | None = None,
          previous: str | None = None) -> str:
    """Weighted by speciality; the same actuary as last year most of the time (continuity)."""
    if previous and previous != exclude and previous in actuaries and r.random() < 0.65:
        return previous
    weights = [(0.2 + 1.0 * (line in PROFILES.get(a, (set(), set()))[0]) + 0.8 * (country in PROFILES.get(a, (set(), set()))[1]))
               if a != exclude else 0 for a in actuaries]
    return r.choices(actuaries, weights)[0]


def _type(r: random.Random, first_year: bool) -> str:
    if first_year:
        return "in_depth"
    return r.choices(["standard", "roll_forward", "in_depth", "summer_study"], [5, 3, 1, 1])[0]


def _complete(r: random.Random, p: Pricing, actuaries: list[str], previous: Pricing | None, start: datetime) -> None:
    """Fill a whole finished pricing: people, type, timestamps."""
    p.pricing_type = _type(r, previous is None)
    p.first_actuary = _pick(r, actuaries, p.line_of_business, p.cedent_country, previous=previous.first_actuary if previous else None)
    p.reviewer = _pick(r, actuaries, p.line_of_business, p.cedent_country, exclude=p.first_actuary) if needs_reviewer(p.pricing_type) else None
    p.assigned_at, p.assigned_by = start - timedelta(hours=r.uniform(2, 48)), "mathilde.roux@alpinere.example"
    p.first_started_at = start
    first = timedelta(hours=r.uniform(*FIRST_HOURS[p.pricing_type]))
    if p.reviewer:
        p.handed_over_at = start + first
        p.review_started_at = p.handed_over_at + timedelta(hours=r.uniform(0.5, 6))
        p.review_done_at = p.review_started_at + timedelta(hours=r.uniform(*REVIEW_HOURS[p.pricing_type]))
        p.first_done_at = p.review_done_at - timedelta(hours=r.uniform(0, 2))  # agrees around the end of the review
        p.completed_at = max(p.review_done_at, p.first_done_at)
        p.first_status, p.review_status = "done", "done"
    else:
        p.first_done_at = p.completed_at = start + first
        p.first_status, p.review_status = "done", None
    p.status = "completed"
    p.activity = [{"at": p.assigned_at.isoformat(), "by": p.assigned_by, "action": "assigned", "note": p.pricing_type},
                  {"at": p.completed_at.isoformat(), "by": "system", "action": "pricing completed", "note": None}]


def _pricing_start(uwy: int, inception: date | None, r: random.Random) -> datetime:
    inception = inception or date(uwy, 1, 1)
    day = inception.replace(year=uwy) - timedelta(days=r.randint(25, 60))
    return datetime.combine(day, time(9), tzinfo=timezone.utc)


def seed(db: Session, r: random.Random, uwy: int) -> dict[str, int]:
    actuaries = [p.email for p in db.scalars(select(DealPerson).where(DealPerson.role == "actuary").order_by(DealPerson.email))]
    if not actuaries:
        return {}
    cedent_country = {c.name: c.country for c in db.scalars(select(Cedent))}
    deals = db.scalars(select(Deal).where(Deal.source == "demo").order_by(Deal.number)).all()
    last_year = {(d.cedent, d.name) for d in deals if d.underwriting_year == uwy - 1}
    counts = {"archive": 0, "completed": 0, "open": 0}

    # 1. Archive: every demo programme, 3 and 2 years ago (and last year if the demo has no deal for it)
    for deal in deals:
        if deal.underwriting_year != uwy or not deal.contracts or deal.new_business:
            continue  # new business has never been priced before
        renamed = (deal.cedent, deal.name) not in last_year and deal.name in OLD_NAMES and r.random() < 0.6
        for group in service.contract_groups(deal.contracts):  # one pricing per contract, all its layers
            c, previous = group[0], None
            lines = list(dict.fromkeys(line for g in group for line in (g.lines or []))) or [deal.line_of_business]
            years = [uwy - 3, uwy - 2] + ([] if (deal.cedent, deal.name) in last_year else [uwy - 1])
            for year in years:
                p = Pricing(source="archive", cedent=deal.cedent, programme=OLD_NAMES[deal.name] if renamed else deal.name,
                            line_of_business=deal.line_of_business, lines=lines,
                            countries=list(deal.countries), cedent_country=cedent_country.get(deal.cedent), structure=c.structure,
                            layer=c.layer, underwriting_year=year, new_business=previous is None,
                            premium_share_eur=round(sum(g.premium_share_eur for g in group) * r.uniform(0.8, 1.05), 2),
                            limit_share_eur=round(sum(g.limit_share_eur for g in group) * r.uniform(0.85, 1.0), 2), underwriter=deal.underwriter,
                            previous_id=previous.id if previous else None, previous_match="name" if previous else None,
                            first_status="not_started")
                _complete(r, p, actuaries, previous, _pricing_start(year, deal.inception, r))
                db.add(p)
                db.flush()
                previous = p
                counts["archive"] += 1

    # 2. Last year's demo deals: their pricings, completed (linked to the archive by cedent + programme + structure);
    #    their referral is history too: completed, so they are at the offer.
    for deal in deals:
        if deal.underwriting_year == uwy - 1 and deal.status == "ready_for_pricing":
            for p in service.create_for_deal(db, deal, source="demo"):
                previous = db.get(Pricing, p.previous_id) if p.previous_id else None
                _complete(r, p, actuaries, previous, _pricing_start(uwy - 1, deal.inception, r))
                counts["completed"] += 1
            deal.status, deal.referral_round, deal.referral_decision = "offer", 1, "completed"
            deal.referral_decided_by, deal.referral_cuo = deal.underwriter, False
            deal.add_activity(deal.underwriter or "", "referral completed", "Last year")

    # 3. This year's ready deals: pricings at every stage of the loop
    now = datetime.now(timezone.utc)
    stages = ["to_assign", "to_assign", "assigned", "in_preparation", "handed_over", "in_review", "completed"]
    conditions_shown = False
    for i, deal in enumerate(d for d in deals if d.underwriting_year == uwy and d.status == "ready_for_pricing"):
        stage = stages[i % len(stages)]
        if deal.cuo_decision == "accepted_with_conditions" and not conditions_shown:
            stage, conditions_shown = "completed", True  # fully priced: its referral goes to the CUO (triage conditions)
        for p in service.create_for_deal(db, deal, source="demo"):
            previous = db.get(Pricing, p.previous_id) if p.previous_id else None
            if stage == "to_assign":
                counts["open"] += 1
                continue
            if stage == "completed":
                _complete(r, p, actuaries, previous, now - timedelta(days=r.uniform(8, 20)))
                p.completed_at = min(p.completed_at, now - timedelta(hours=2))
                service.notify(db, p.underwriter, "pricing_ready", f"Pricing ready: {p.cedent} · {p.programme}, {service.scope_label(p)}",
                               "Both actuaries marked it done." if p.reviewer else "Roll-forward done by the first actuary.", pricing=p)
                counts["completed"] += 1
                continue
            p.pricing_type = p.suggested_type if previous is None else r.choice(["standard", "standard", "roll_forward"])
            if stage != "assigned" and p.pricing_type == "roll_forward" and stage in ("handed_over", "in_review"):
                p.pricing_type = "standard"  # only reviewed types are handed over
            p.first_actuary = _pick(r, actuaries, p.line_of_business, p.cedent_country, previous=previous.first_actuary if previous else None)
            p.reviewer = _pick(r, actuaries, p.line_of_business, p.cedent_country, exclude=p.first_actuary) if needs_reviewer(p.pricing_type) else None
            p.review_status = "waiting" if p.reviewer else None
            low, high = FIRST_HOURS[p.pricing_type]
            if stage in ("handed_over", "in_review"):
                p.handed_over_at = now - timedelta(hours=r.uniform(1, 20))
                p.first_started_at = p.handed_over_at - timedelta(hours=r.uniform(low, high))
            elif stage == "in_preparation":
                p.first_started_at = now - timedelta(hours=r.uniform(0.2, 0.8) * high)
            p.assigned_by = "mathilde.roux@alpinere.example"
            p.assigned_at = (p.first_started_at or now) - timedelta(hours=r.uniform(2, 48))
            if stage in ("in_preparation", "handed_over", "in_review"):
                p.first_status = "in_preparation"
            if stage in ("handed_over", "in_review"):
                p.first_status = "handed_over"
                service.notify(db, p.reviewer, "pricing_handed_over", f"Pricing #{p.number} handed over to you",
                               f"{p.cedent} · {p.programme}, {service.scope_label(p)}: the first actuary has finished.", pricing=p)
            if stage == "in_review":
                p.review_status = "in_review"
                p.review_started_at = p.handed_over_at + (now - p.handed_over_at) * r.uniform(0.2, 0.8)
            service.update_status(p)
            p.add_activity(p.assigned_by, "assigned", p.pricing_type)
            counts["open"] += 1
    db.flush()
    counts |= _reshape_examples(db, uwy)
    counts["chats"] = _chat_example(db, uwy)
    for p in db.scalars(select(Pricing).where(Pricing.source == "demo", Pricing.status != "completed")):
        service.refresh_priority(db, p)
    return counts


SPLIT_NAMES = {"Motor": ["Motor TPL", "Motor own damage"], "Property": ["Nat cat part", "Fire and other perils part"],
               "Casualty": ["General liability", "Professional liability"]}


def _reshape_examples(db: Session, uwy: int) -> dict[str, int]:
    """One bundle and one split, done the way a first actuary would (before the hand-over)."""
    early = db.scalars(select(Pricing).where(Pricing.source == "demo", Pricing.underwriting_year == uwy,
                                             Pricing.first_status.in_(("not_started", "in_preparation")),
                                             Pricing.status != "completed").order_by(Pricing.number)).all()
    by_deal: dict = {}
    for p in early:
        by_deal.setdefault(p.deal_id, []).append(p)
    merged = split = 0
    bundle = next((ps for ps in by_deal.values() if len(ps) >= 2 and len({s.contract_id for p in ps for s in p.scope}) >= 2), None)
    if bundle:
        target, others = bundle[0], bundle[1:]
        if target.first_actuary is None:  # the lead assigns the deal's pricings to one first actuary first
            target.pricing_type, target.first_actuary = target.suggested_type, "stefan.huber@alpinere.example"
            target.reviewer, target.review_status = "emma.clarke@alpinere.example", "waiting"
            target.assigned_by, target.assigned_at = "mathilde.roux@alpinere.example", datetime.now(timezone.utc) - timedelta(days=1)
        for o in others:
            o.first_actuary, o.first_status = target.first_actuary, "not_started"
        service.update_status(target)
        service.merge(db, target, others, target.first_actuary, part=None)
        merged = len(others) + 1
    taken = bundle[0].deal_id if bundle else None
    candidates = [p for p in early if p.deal_id != taken and p.first_actuary and p.pricing_type != "roll_forward"]
    single = next((p for p in candidates if len(p.lines or []) > 1), None) or next(iter(candidates), None)
    if single:
        lines = single.lines or []
        # a multi-line contract is split by its lines; otherwise by free names a first actuary might use
        if len(lines) > 1:
            spec = [(f"{line} part", [line]) for line in lines]
        else:
            spec = [(name, []) for name in SPLIT_NAMES.get(single.line_of_business or "", ["Main cover", "Extensions"])]
        split = len(service.split(db, single, spec, single.first_actuary))
    return {"merged": merged, "split_parts": split}


def _chat_example(db: Session, uwy: int) -> int:
    """A short conversation in the contract chat of one pricing in progress (underwriter <-> first actuary)."""
    p = db.scalar(select(Pricing).where(Pricing.source == "demo", Pricing.underwriting_year == uwy, Pricing.status == "in_progress",
                                        Pricing.underwriter.is_not(None), Pricing.first_actuary.is_not(None)).order_by(Pricing.number))
    if p is None:
        return 0
    now = datetime.now(timezone.utc)
    talk = [(p.underwriter, 26, "The cedent changed its retention this year: the slip in the files is the latest one."),
            (p.first_actuary, 25, "Thanks. Are the 2025 losses in the triangles as at 30 June or 30 September?"),
            (p.underwriter, 23, "30 June. The broker promised an update with September figures by Friday."),
            (p.first_actuary, 22, "OK, I'll start with June and adjust if the update changes much.")]
    for author, hours_ago, body in talk:
        db.add(DealChatMessage(deal_id=p.deal_id, structure=p.structure, author=author, body=body, created_at=now - timedelta(hours=hours_ago)))
    return len(talk)


def clear(db: Session) -> None:
    """Archive rows only exist in the demo for now; live pricings go with their deals (cascade)."""
    db.query(Notification).filter(Notification.deal_id.is_(None), Notification.kind == "pricing_lead").delete()
    db.query(Pricing).filter(Pricing.source == "archive").delete()
