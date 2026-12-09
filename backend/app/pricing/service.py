"""Pricing bookkeeping shared by the API and the demo seed."""

import uuid
from datetime import date, datetime, timedelta
from statistics import median

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.deals import service as deal_service
from app.deals.knowledge import cedent_similarity, text_similarity
from app.models import Cedent, Deal, DealContract, DealPerson, DealProgram, Notification, Pricing, PricingScope
from app.pricing import knowledge, priority
from app.pricing.assignment import ActuaryStats
from app.pricing.domain import STRUCTURE_SHORT, minus_working_days, overall_status, suggested_type

HISTORY = 3  # earlier pricings of a contract used for complexity


# ---------------------------------------------------------------- history and complexity


def hours_between(a: datetime | None, b: datetime | None) -> float | None:
    return None if a is None or b is None else round(max(0.0, (b - a).total_seconds() / 3600), 1)


def fmt_hours(h: float) -> str:
    """Pricing takes hours to a couple of days: '1.5 hours', '2.3 days' (24-hour days)."""
    return f"{h:g} hours" if h < 24 else f"{h / 24:.1f} days"


def durations(p: Pricing) -> tuple[float | None, float | None]:
    """(first actuary hours, review hours): started -> handed over (roll-forward: -> done), handed over -> completed."""
    first = hours_between(p.first_started_at, p.handed_over_at or p.first_done_at)
    review = hours_between(p.handed_over_at, p.completed_at) if p.handed_over_at else None
    return first, review


def also_previous(db: Session, p: Pricing) -> list[Pricing]:
    """Earlier pricings of the contracts merged into this one (besides the main history chain)."""
    ids = [uuid.UUID(i) for i in p.also_previous or []]
    return list(db.scalars(select(Pricing).where(Pricing.id.in_(ids)))) if ids else []


def history(db: Session, p: Pricing, n: int = HISTORY) -> list[Pricing]:
    """Earlier pricings of the same contract, latest first, following the previous-pricing links."""
    chain, current = [], p
    while current.previous_id and len(chain) < n:
        current = db.get(Pricing, current.previous_id)
        if current is None:
            break
        chain.append(current)
    return chain


def parts_of(db: Session, p: Pricing) -> int:
    """How many pricings share this pricing's first contract (the parts of a split)."""
    if not p.part or not p.scope:
        return 1
    return db.scalar(select(func.count()).select_from(PricingScope).where(PricingScope.contract_id == p.scope[0].contract_id)) or 1


def expected_hours(db: Session, p: Pricing) -> tuple[float | None, str]:
    """How long this pricing is likely to take: the contract's own history (plus earlier pricings merged in),
    else its line's; shared out when the contract is split into parts."""
    past = [sum(d or 0 for d in durations(h)) for h in history(db, p) if h.completed_at]
    extra = [sum(d or 0 for d in durations(h)) for h in also_previous(db, p) if h.completed_at]
    n = parts_of(db, p)
    if past or extra:
        avg = round((sum(past) / len(past) if past else 0) + sum(extra), 1)
        years = f"the last {len(past)} year{'s' if len(past) > 1 else ''}" if past else "last time"
        text = f"Took {fmt_hours(avg)} on average over {years} (first actuary + review)"
        if extra:
            text += f", including {len(extra)} contract{'s' if len(extra) > 1 else ''} merged in"
        if n > 1:
            return round(avg / n, 1), f"{text}; split into {n} parts, so about {fmt_hours(round(avg / n, 1))} each"
        return avg, text
    rows = db.scalars(select(Pricing).where(Pricing.status == "completed", Pricing.line_of_business == p.line_of_business)).all()
    typical = [sum(d or 0 for d in durations(r)) for r in rows]
    if typical:
        med = round(median(typical), 1)
        return med, f"No history for this contract: {p.line_of_business} pricings typically take {fmt_hours(med)}"
    return None, "No pricing history yet"


def refresh_priority(db: Session, p: Pricing, today: date | None = None) -> None:
    rules, _ = deal_service.load_rules(db)
    today = today or date.today()
    hours, basis = expected_hours(db, p)
    cedent = db.get(Cedent, p.cedent)
    score, factors = priority.compute(
        due_date=p.due_date, quote_deadline=p.quote_deadline, premium_share_eur=p.premium_share_eur,
        limit_share_eur=p.limit_share_eur, tier=cedent.tier if cedent else None, expected_hours=hours,
        expected_basis=basis, rules=rules.pricing, deal_rules=rules.priority, today=today, boost=p.boost)
    p.priority_score, p.priority_factors, p.priority_on = score, [f.model_dump(mode="json") for f in factors], today


def refresh_stale_priorities(db: Session) -> None:
    today = date.today()
    stale = db.scalars(select(Pricing).where(Pricing.status != "completed", Pricing.source != "archive",
                                             (Pricing.priority_on.is_(None)) | (Pricing.priority_on < today))).all()
    for p in stale:
        refresh_priority(db, p, today)
    if stale:
        db.commit()


# ---------------------------------------------------------------- creating pricings


def programme_name(deal: Deal, contract: DealContract) -> str:
    """What a pricing calls the programme: the deal's name, plus the program's when the deal has several."""
    program = contract.program
    if len(deal.programs) <= 1 or program.name.strip().lower() == deal.name.strip().lower():
        return deal.name
    return f"{deal.name} - {program.name}"


def find_previous(db: Session, deal: Deal, contract: DealContract) -> tuple[Pricing, str] | None:
    """The same contract's latest earlier pricing, by the renewal link (a pricing of the renewed deal covering
    a contract of the same cedent and structure), else by cedent + programme name (unified wording) and
    structure. The embedding step runs in link_previous()."""
    if deal.renewal_of:
        linked = db.scalar(select(Pricing).join(PricingScope, PricingScope.pricing_id == Pricing.id)
                           .join(DealContract, PricingScope.contract_id == DealContract.id)
                           .join(DealProgram, DealContract.program_id == DealProgram.id)
                           .where(DealProgram.deal_id == deal.renewal_of, DealContract.structure == contract.structure,
                                  DealContract.cedent == contract.cedent)
                           .order_by(Pricing.round.desc(), Pricing.number).limit(1))
        if linked:
            return linked, "renewal"
    earlier = db.scalars(select(Pricing).where(Pricing.structure == contract.structure,
                                               Pricing.underwriting_year < (deal.underwriting_year or 9999))).all()
    name = programme_name(deal, contract)
    same = [p for p in earlier if cedent_similarity(contract.cedent, p.cedent) >= 0.85 and text_similarity(name, p.programme) >= 0.75]
    best = max(same, key=lambda p: p.underwriting_year or 0, default=None)
    return (best, "name") if best else None


def link_previous(db: Session, p: Pricing, deal: Deal | None, contract: DealContract | None) -> None:
    """1. renewal link, 2. same cedent + programme name, 3. by meaning (embeddings, after structured filters)."""
    found = find_previous(db, deal, contract) if deal and contract else None
    if found:
        p.previous_id, p.previous_match, p.previous_similarity = found[0].id, found[1], None
        return
    knowledge.refresh_embeddings(db)
    by_meaning = knowledge.best_by_embedding(db, p)
    if by_meaning:
        p.previous_id, p.previous_match, p.previous_similarity = by_meaning[0].id, "embedding", by_meaning[1]
    else:
        p.previous_id = p.previous_match = p.previous_similarity = None


def default_due_date(deal: Deal, working_days: int) -> date | None:
    return minus_working_days(deal.quote_deadline, working_days) if deal.quote_deadline else None


def layers_label(layers: list[int]) -> str:
    """[1] -> 'layer 1', [1, 2, 3] -> 'layers 1-3', [1, 3] -> 'layers 1 + 3'."""
    layers = sorted(set(layers)) or [1]
    if len(layers) == 1:
        return f"layer {layers[0]}"
    if layers == list(range(layers[0], layers[-1] + 1)):
        return f"layers {layers[0]}-{layers[-1]}"
    return f"layers {' + '.join(map(str, layers))}"


def create_for_deal(db: Session, deal: Deal, source: str = "live") -> list[Pricing]:
    """One pricing per contract of a ready-for-pricing deal, covering all its layers (contracts that already
    have one are skipped). Cedent, countries and lines come from the contract and its program."""
    rules, _ = deal_service.load_rules(db)
    if deal.pricing_due_date is None:
        deal.pricing_due_date = default_due_date(deal, rules.pricing.due_working_days)
    existing = set(db.scalars(select(PricingScope.contract_id).join(Pricing).where(Pricing.deal_id == deal.id)))
    created = []
    for contract in deal.contracts:
        if contract.id in existing:
            continue
        cedent = db.get(Cedent, contract.cedent)
        lines = list(contract.lines) or ([deal.line_of_business] if deal.line_of_business else [])
        countries = list(contract.countries or [])
        p = Pricing(
            source=source, deal_id=deal.id, contract_id=contract.id, cedent=contract.cedent, programme=programme_name(deal, contract),
            line_of_business=lines[0] if lines else None, lines=lines, countries=countries,
            cedent_country=cedent.country if cedent else (countries[0] if countries else None),
            structure=contract.structure, layer=contract.layer, underwriting_year=deal.underwriting_year, new_business=deal.new_business,
            premium_share_eur=contract.premium_share_eur, limit_share_eur=contract.limit_share_eur, underwriter=deal.underwriter,
            status="to_assign", suggested_type=suggested_type(deal.new_business), first_status="not_started",
            due_date=deal.pricing_due_date, quote_deadline=deal.quote_deadline,
        )
        p.scope = [PricingScope(contract_id=contract.id)]
        p.add_activity("system", "ready for pricing", f"From deal #{deal.number}, {contract.program.name}: "
                       f"{STRUCTURE_SHORT.get(contract.structure, contract.structure)} {layers_label([x.layer for x in contract.layers])}"
                       + (f" ({', '.join(lines)})" if len(lines) > 1 else ""))
        db.add(p)
        db.flush()
        link_previous(db, p, deal, contract)
        refresh_priority(db, p)
        created.append(p)
    return created


def ensure_all(db: Session) -> int:
    """Startup: every ready-for-pricing deal has its pricings (e.g. deals that became ready before this module)."""
    created = 0
    for deal in db.scalars(select(Deal).where(Deal.status == "ready_for_pricing")):
        created += len(create_for_deal(db, deal, source="demo" if deal.source == "demo" else "live"))
    db.commit()
    return created


def update_status(p: Pricing) -> None:
    if p.status == "repricing":  # waits for the lead's confirmation, whatever else changes
        return
    p.status = overall_status(p.first_actuary is not None, p.pricing_type, p.first_status, p.review_status)


# ---------------------------------------------------------------- lead and notifications


def current_lead(db: Session) -> DealPerson | None:
    return db.scalar(select(DealPerson).where(DealPerson.role == "actuary", DealPerson.is_pricing_lead == True))


def set_lead(db: Session, email: str | None) -> None:
    """Exactly one lead: granting it to someone takes it from everyone else. None: nobody is lead."""
    for person in db.scalars(select(DealPerson).where(DealPerson.role == "actuary")):
        person.is_pricing_lead = person.email == email


def notify(db: Session, recipient: str | None, kind: str, title: str, body: str = "", *,
           pricing: Pricing | None = None, deal_id=None) -> None:
    if not recipient:
        return
    db.add(Notification(recipient=recipient, kind=kind, title=title, body=body,
                        link=f"/deals/pricing/{pricing.id}" if pricing else (f"/deals/{deal_id}" if deal_id else None),
                        pricing_id=pricing.id if pricing else None, deal_id=deal_id or (pricing.deal_id if pricing else None)))


# ---------------------------------------------------------------- assignment help


def open_counts(db: Session) -> tuple[dict[str, int], dict[str, int]]:
    """Open (assigned, not completed) pricings per actuary: as first actuary, as reviewer."""
    rows = db.execute(select(Pricing.first_actuary, Pricing.reviewer).where(Pricing.status.in_(("assigned", "in_progress")))).all()
    first: dict[str, int] = {}
    review: dict[str, int] = {}
    for f, r in rows:
        if f:
            first[f] = first.get(f, 0) + 1
        if r:
            review[r] = review.get(r, 0) + 1
    return first, review


def actuary_capacity(db: Session) -> int:
    """The same for every actuary: a pricing rule the admin sets."""
    return deal_service.load_rules(db)[0].pricing.actuary_capacity


def actuary_stats(db: Session, p: Pricing) -> list[ActuaryStats]:
    """Experience (line, cedent country), workload and continuity of every actuary for this pricing."""
    actuaries = db.scalars(select(DealPerson).where(DealPerson.role == "actuary").order_by(DealPerson.name)).all()
    since = (p.underwriting_year or date.today().year) - 3
    done = db.scalars(select(Pricing).where(Pricing.status == "completed", Pricing.underwriting_year >= since)).all()
    first_open, review_open = open_counts(db)
    chain = history(db, p)
    capacity = actuary_capacity(db)
    stats = []
    for a in actuaries:
        s = ActuaryStats(email=a.email, name=a.name, capacity=capacity,
                         open_first=first_open.get(a.email, 0), open_review=review_open.get(a.email, 0))
        for d in done:
            weight = 1.0 if d.first_actuary == a.email else 0.5 if d.reviewer == a.email else 0.0
            if weight and set(d.lines or [d.line_of_business]) & set(p.lines or [p.line_of_business]):
                s.line += weight
            if weight and p.cedent_country and d.cedent_country == p.cedent_country:
                s.country += weight
        if chain:
            latest = chain[0]
            s.last_role = "first" if latest.first_actuary == a.email else "reviewer" if latest.reviewer == a.email else None
            s.earlier = any(a.email in (h.first_actuary, h.reviewer) for h in chain)
        stats.append(s)
    return stats


def team_load(db: Session) -> list[dict]:
    first_open, review_open = open_counts(db)
    month_ago = datetime.now().astimezone() - timedelta(days=30)
    recent = db.scalars(select(Pricing.first_actuary).where(Pricing.status == "completed", Pricing.completed_at >= month_ago)).all()
    capacity = actuary_capacity(db)
    rows = []
    for a in db.scalars(select(DealPerson).where(DealPerson.role == "actuary").order_by(DealPerson.name)):
        f, r = first_open.get(a.email, 0), review_open.get(a.email, 0)
        rows.append({"email": a.email, "name": a.name, "is_pricing_lead": a.is_pricing_lead, "capacity": capacity,
                     "open_first": f, "open_review": r, "load": round((f + 0.5 * r) / capacity, 2),
                     "completed_30d": recent.count(a.email)})
    return rows


# ---------------------------------------------------------------- scope: bundles and splits


def scope_label(p: Pricing) -> str:
    """'Cat XL · layers 1-3', 'QS · layer 1 · Property + Casualty', 'QS + Cat XL (bundle)', 'Motor TPL (part of Risk XL · layers 1-2)'."""
    items = sorted(p.scope, key=lambda s: s.layer) if p.scope else []
    if not items:
        base = f"{STRUCTURE_SHORT.get(p.structure, p.structure)} · layer {p.layer}"
    elif len(items) > 1:
        base = f"{' + '.join(dict.fromkeys(STRUCTURE_SHORT.get(s.structure, s.structure) for s in items))} (bundle)"
    else:
        s = items[0]
        base = f"{STRUCTURE_SHORT.get(s.structure, s.structure)} · {layers_label(s.layers)}"
        if len(s.lines) > 1 and not p.part:
            base += f" · {' + '.join(s.lines)}"
    return f"{p.part} (part of {base})" if p.part else base


def refresh_snapshot(db: Session, p: Pricing) -> None:
    """Lines, main layer / structure and size follow the scope. A split contract's size is shared among its parts."""
    items = sorted(p.scope, key=lambda s: s.layer)
    if not items:
        return
    lines: list[str] = []
    for item in items:
        lines += [line for line in item.lines if line not in lines]
    if not (p.part and p.lines and set(p.lines) <= set(lines)):  # a split part may cover only some of the lines
        p.lines = lines
    p.line_of_business = p.lines[0] if p.lines else p.line_of_business
    p.layer, p.structure = items[0].layer, items[0].structure
    premium = limit = 0.0
    for item in items:
        sharing = db.scalar(select(func.count()).select_from(PricingScope).where(PricingScope.contract_id == item.contract_id)) or 1
        premium += item.contract.premium_share_eur / sharing
        limit += item.contract.limit_share_eur / sharing
    p.premium_share_eur, p.limit_share_eur = round(premium, 2), round(limit, 2)


def merge(db: Session, target: Pricing, others: list[Pricing], by: str, part: str | None = None) -> None:
    """Bring other pricings of the same deal into `target`: their contracts join its scope, their earlier
    pricings are kept as extra history, and they disappear (recorded in target's history)."""
    have = {s.contract_id for s in target.scope}
    extra = [str(i) for i in target.also_previous or []]
    lines = list(target.lines or [])
    for other in others:
        lines += [line for line in other.lines or [] if line not in lines]  # e.g. two parts of a split, merged back
        for item in other.scope:
            if item.contract_id not in have:
                target.scope.append(PricingScope(contract_id=item.contract_id))
                have.add(item.contract_id)
        for earlier in [other.previous_id, *[uuid.UUID(i) for i in other.also_previous or []]]:
            if earlier and earlier != target.previous_id and str(earlier) not in extra:
                if target.previous_id is None:
                    target.previous_id, target.previous_match, target.previous_similarity = earlier, other.previous_match, other.previous_similarity
                else:
                    extra.append(str(earlier))
        target.first_started_at = min(filter(None, [target.first_started_at, other.first_started_at]), default=None)
        if other.first_status == "in_preparation":
            target.first_status = "in_preparation"
        db.delete(other)
    target.also_previous = extra
    target.lines = lines
    if part:
        target.part = part
    db.flush()
    db.refresh(target)
    refresh_snapshot(db, target)
    update_status(target)
    target.add_activity(by, "merged", f"Now covers {scope_label(target)}: P-{', P-'.join(str(o.number) for o in others)} merged in")
    refresh_priority(db, target)


def split(db: Session, p: Pricing, parts_spec: list[tuple[str, list[str]]], by: str) -> list[Pricing]:
    """Price `p` in parts with free names (and optionally the lines each covers): p becomes the first part,
    new pricings the others. Every part keeps the type, first actuary and reviewer and covers the same contract(s)."""
    original = scope_label(p)
    names = [name for name, _ in parts_spec]
    all_lines = list(p.lines or [])
    p.part, p.lines = parts_spec[0][0], list(parts_spec[0][1]) or all_lines
    parts = [p]
    copied = ("source", "deal_id", "contract_id", "previous_id", "previous_match", "previous_similarity", "cedent", "programme",
              "line_of_business", "lines", "countries", "cedent_country", "structure", "layer", "underwriting_year", "new_business",
              "underwriter", "suggested_type", "pricing_type", "first_actuary", "reviewer", "assigned_by", "assigned_at",
              "due_date", "quote_deadline")
    for name, lines in parts_spec[1:]:
        new = Pricing(**{k: getattr(p, k) for k in copied if k != "lines"}, part=name, lines=list(lines) or all_lines,
                      first_status="not_started",
                      review_status="waiting" if p.reviewer else None,
                      scope=[PricingScope(contract_id=s.contract_id) for s in p.scope])
        update_status(new)
        new.add_activity(by, "split", f"Part of {original}, split from P-{p.number}")
        db.add(new)
        parts.append(new)
    db.flush()
    for part in parts:
        db.refresh(part)
        refresh_snapshot(db, part)
        refresh_priority(db, part)
    p.add_activity(by, "split", f"{original} priced in {len(names)} parts: {', '.join(names)}")
    return parts
