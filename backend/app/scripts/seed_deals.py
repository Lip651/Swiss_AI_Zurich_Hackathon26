"""Synthetic reinsurance deals for demos (fictional cedents, brokers and numbers), and their pricings
(app/scripts/seed_pricing.py).

Everything created here has source="demo" and can be removed with --clear; deals people create are
never touched. Submitted deals go through the REAL gate, so whether a deal needs triage follows the
current rules; the CUO decisions and underwriter actions on top are simulated.

For about a third of the programmes, last year's deal (underwriting year - 1, already triaged) is
created too and linked as "renewal of", so renewals have history to show.

    python -m app.scripts.seed_deals            # (re)create the demo deals
    python -m app.scripts.seed_deals --clear    # remove them
"""

import argparse
import random
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.deals import meetings, referral_flow, service
from app.deals.knowledge import embed_all
from app.scripts import seed_pricing
from app.deals.schemas import ContractIn, DealRules, LayerIn, ProgramIn
from app.cascade import delete_deals
from app.models import Cedent, Deal, DealPerson

BROKERS = ["Meridian Re Brokers", "Atlas Risk Partners", "Harbour Street Partners", "Cordell & Finch", None]
NEW_BROKERS = ["Bluewater Placement Ltd", "Kestrel Re Advisory"]
CURRENCY = {"CH": "CHF", "GB": "GBP", "IE": "EUR", "US": "USD", "CA": "USD", "MX": "USD", "CL": "USD", "JP": "JPY", "AU": "USD"}

# Contract builders: one contract (its structure, terms and layers); amounts are drawn in EUR-sized numbers
# and scaled into the contract currency. Cedent and countries are filled in by make().
def _contract(structure: str, cur: str, layers: list[LayerIn], **terms) -> ContractIn:
    return ContractIn(cedent="?", structure=structure, currency=cur, layers=layers, **terms)  # type: ignore[arg-type]


def cat_xl(r: random.Random, cur: str, scale: float) -> list[ContractIn]:
    layers, attach, limit = [], 10e6 * scale, 15e6 * scale
    for layer in range(1, r.randint(2, 4) + 1):
        rol = max(0.03, 0.22 - 0.06 * layer + r.uniform(-0.02, 0.02))  # rate on line falls with height
        layers.append(LayerIn(layer=layer, limit_amount=round(limit, -5), retention_amount=round(attach, -5),
                              premium_amount=round(limit * rol, -3), share_pct=r.choice([5, 7.5, 10, 12.5, 15, 20])))
        attach, limit = attach + limit, limit * 2
    return [_contract("xl_cat", cur, layers)]


def quota_share(r: random.Random, cur: str, scale: float) -> list[ContractIn]:
    return [_contract("quota_share", cur, [LayerIn(layer=1, limit_amount=round(20e6 * scale, -5), premium_amount=round(r.uniform(15e6, 90e6) * scale, -5),
                                                   share_pct=r.choice([5, 10, 15, 20]))],
                      commission_pct=r.choice([25, 27.5, 30, 32.5]), profit_commission_pct=r.choice([None, 10, 15]))]


def surplus(r: random.Random, cur: str, scale: float) -> list[ContractIn]:
    return [_contract("surplus", cur, [LayerIn(layer=1, limit_amount=round(30e6 * scale, -5), premium_amount=round(r.uniform(15e6, 70e6) * scale, -5),
                                               share_pct=r.choice([10, 15, 20]))], commission_pct=r.choice([30, 35]))]


def xl_per_risk(r: random.Random, cur: str, scale: float) -> list[ContractIn]:
    return [_contract("xl_per_risk", cur, [
        LayerIn(layer=i, limit_amount=round(lim * scale, -5), retention_amount=round(ret * scale, -5),
                premium_amount=round(lim * scale * r.uniform(0.06, 0.14) / i, -3), share_pct=r.choice([10, 15, 25]))
        for i, (lim, ret) in enumerate([(4e6, 1e6), (10e6, 5e6)], start=1)])]


def stop_loss(r: random.Random, cur: str, scale: float) -> list[ContractIn]:
    return [_contract("stop_loss", cur, [LayerIn(layer=1, limit_amount=round(25e6 * scale, -5), retention_amount=round(90e6 * scale, -5),
                                                 premium_amount=round(r.uniform(1.5e6, 3.5e6) * scale, -3), share_pct=r.choice([10, 20, 30]))])]


def qs_and_cat(r: random.Random, cur: str, scale: float) -> list[ContractIn]:
    """Two contracts in one program: a quota share and a Cat XL (with its layers) protecting the retention."""
    return quota_share(r, cur, scale * 0.6) + cat_xl(r, cur, scale * 0.5)


# Deal name, then its programs: (program name, lines of business, contract builder). Most deals have one
# program; "Property & Motor" has two. "Group" deals add a second cedent of the same group (see make()).
PROGRAMMES = [
    ("Property Cat XL", [("Property", ["Property"], cat_xl)]),
    ("Property Quota Share", [("Property", ["Property"], quota_share)]),
    ("Property Surplus", [("Property", ["Property"], surplus)]),
    ("Property Risk XL", [("Property", ["Property"], xl_per_risk)]),
    ("Motor XL", [("Motor", ["Motor"], xl_per_risk)]),
    ("Casualty Quota Share", [("Casualty", ["Casualty"], quota_share)]),
    ("Engineering Risk XL", [("Engineering", ["Engineering"], xl_per_risk)]),
    ("Marine XL", [("Marine", ["Marine"], xl_per_risk)]),
    ("Agriculture Stop Loss", [("Agriculture", ["Agriculture"], stop_loss)]),
    ("Cyber Quota Share", [("Cyber", ["Cyber"], quota_share)]),
    ("Credit & Surety Quota Share", [("Credit & Surety", ["Credit & Surety"], quota_share)]),
    ("Aviation XL", [("Aviation", ["Aviation"], xl_per_risk)]),
    ("Property QS and Cat XL", [("Property", ["Property"], qs_and_cat)]),                       # two contracts, one program
    ("Multi-line Quota Share", [("Multi-line", ["Property", "Casualty", "Motor"], quota_share)]),  # one program, several lines
    ("Property & Motor", [("Property", ["Property"], cat_xl), ("Motor", ["Motor"], xl_per_risk)]),  # two programs
    ("Group Property Cat XL", [("Property", ["Property"], cat_xl)]),                              # two cedents (group companies)
]
GROUP = "Group Property Cat XL"

# How far each demo deal gets (cycled): the gate decides between triage required / not required.
STAGES = ["received", "setup", "setup", "submitted", "submitted", "submitted", "decided", "decided", "decided", "declined"]
DEVIATIONS = ["Hours clause extended to 168h", "Cyber exclusion removed", "Communicable disease exclusion deleted",
              "Claims-made basis instead of losses-occurring"]
SUBMISSION = ("Dear underwriters,\n\nPlease find attached the {uwy} {kind} submission for {cedent}'s {name}. "
              "Structure as per the slip; quote deadline {deadline}.\n\nKind regards,\n{broker}")


def _clear(db: Session) -> int:
    seed_pricing.clear(db)
    count = len(db.scalars(select(Deal.id).where(Deal.source == "demo")).all())
    delete_deals(db, select(Deal.id).where(Deal.source == "demo"))
    db.commit()
    return count


def _decide(r: random.Random, deal: Deal, cuo: str, final: bool) -> None:
    """final: last year's deals were never left "sent back"."""
    now = datetime.now(timezone.utc)
    if deal.status == "triage_not_required":
        deal.status, deal.ready_at = "ready_for_pricing", now
        deal.add_activity(deal.underwriter or "", "triage completed")
        return
    decision = r.choices(["accepted", "accepted_with_conditions", "rejected", "sent_back"], [4, 3, 2, 0 if final else 1])[0]
    deal.cuo_decision, deal.decided_by, deal.decided_at = decision, cuo, now
    if decision == "accepted_with_conditions":
        deal.cuo_conditions = r.choice(["Reduce our share to 5% on the top layer", "Add a communicable disease exclusion",
                                        "Cap reinstatements at two", "Sublimit cyber at EUR 5m"])
    deal.cuo_notes = {"accepted": "Fits the appetite.", "accepted_with_conditions": "OK within the stated conditions.",
                      "rejected": "Outside our risk appetite for this territory / line.",
                      "sent_back": "Please get the last five years of losses before we discuss."}[decision]
    deal.status = {"accepted": "ready_for_pricing", "accepted_with_conditions": "ready_for_pricing",
                   "rejected": "triage_rejected", "sent_back": "setup"}[decision]
    if deal.status == "ready_for_pricing":
        deal.ready_at = now
    deal.add_activity(cuo, f"CUO: {decision.replace('_', ' ')}", deal.cuo_notes)


def seed(db: Session, count: int = 60) -> int:
    _clear(db)
    r = random.Random(20260926)
    rules: DealRules = service.load_rules(db)[0]
    today = date.today()
    cedents = db.scalars(select(Cedent)).all()
    people = db.scalars(select(DealPerson)).all()
    assistants = [p.email for p in people if p.role == "assistant"]
    cuo = next(p.email for p in people if p.role == "cuo")
    underwriters = [p for p in people if p.role == "underwriter"]
    uwy = today.year + 1 if today.month >= 7 else today.year

    def sap() -> str:
        return f"RV-{r.randint(400000, 499999)}"

    def make(cedent: Cedent, programme, year: int, stage: str, previous: Deal | None = None) -> Deal:
        name, program_specs = programme
        extra = r.sample(["AT", "IT", "DE", "FR", "BE", "NL", "ES", "JP", "NZ", "MX", "CL", "TR", "RU"], r.choice([0, 0, 1]))
        broker = r.choice(BROKERS) if r.random() > 0.1 else r.choice(NEW_BROKERS)
        inception = date(year, 1, 1) if r.random() < 0.7 else date(year, r.choice([4, 7]), 1)
        deadline = today + timedelta(days=r.randint(-3, 55)) if year == uwy else inception - timedelta(days=20)
        scale = {"key": 2.0, "standard": 1.0, "other": 0.5}[cedent.tier] * r.uniform(0.6, 1.4)
        currency = CURRENCY.get(cedent.country, "EUR")
        # last year's SAP numbers, by (program, cedent, structure): a renewal knows them already
        known_sap = {(c.program.name, c.cedent, c.structure): c.sap_number for c in previous.contracts} if previous else {}
        programs = []
        for program_name, lines, build in program_specs:
            contracts = build(r, currency, scale / rules.fx_to_eur[currency])
            if name == GROUP:  # the same cover for a second company of the group
                partner = next((c for c in cedents if c.country == cedent.country and c.name != cedent.name),
                               next(c for c in cedents if c.name != cedent.name))
                contracts.append(contracts[0].model_copy(update={"cedent": partner.name}))
            for c in contracts:
                c.cedent = cedent.name if c.cedent == "?" else c.cedent
                home = next((x.country for x in cedents if x.name == c.cedent), cedent.country)
                c.countries = sorted({home, *extra})  # usually the cedent's country, sometimes one more
                c.sap_number = known_sap.get((program_name, c.cedent, c.structure)) or (sap() if year < uwy else None)
            if r.random() < 0.12:
                contracts[0].deviations = r.choice(DEVIATIONS)
            if "Property" in lines and r.random() < 0.1:
                contracts[0].unlimited_reinstatements = True
            programs.append(ProgramIn(name=program_name, lines=lines, contracts=contracts))
        countries = {code for p in programs for c in p.contracts for code in c.countries}
        owners = [u for u in underwriters if set(u.countries) & countries]
        new_business = previous is None and r.random() < 0.35
        deal = Deal(
            source="demo", name=name, broker=broker, underwriting_year=year, inception=inception,
            expiry=inception.replace(year=inception.year + 1) - timedelta(days=1), quote_deadline=deadline,
            multi_year=r.random() < 0.07, business_type="treaty",
            new_business=new_business, retro=r.random() < 0.04,
            submission_text=SUBMISSION.format(uwy=year, kind="renewal" if previous or not new_business else "new business", cedent=cedent.name, name=name, deadline=deadline, broker=broker or "Direct"),
            underwriter=r.choice(owners).email if owners else None, created_by=r.choice(assistants),
            renewal_of=previous.id if previous else None, status="received",
        )
        service.set_programs(deal, programs if stage != "received" else [], rules)
        if stage == "received":  # nothing entered yet, but the list shows who it is for
            deal.cedent, deal.cedents = cedent.name, [cedent.name]
        db.add(deal)
        deal.add_activity(deal.created_by, "created", f"Renewal of #{previous.number}" if previous else None)
        if stage != "received":
            deal.status = "setup"
            deal.add_activity(deal.created_by, "setup saved")
        db.flush()
        if stage in ("submitted", "decided") and deal.underwriter:
            result = service.run_gate(db, deal)
            deal.gate_result, deal.triage_required = result.model_dump(mode="json"), result.triage_required
            deal.status = "triage_required" if result.triage_required else "triage_not_required"
            deal.submitted_at = datetime.now(timezone.utc)
            deal.add_activity(deal.underwriter, "submitted to the gate",
                              "Triage required: " + "; ".join(h.label for h in result.hits) if result.hits else "Triage not required")
            if stage == "decided":
                _decide(r, deal, cuo, final=year < uwy)
        if stage == "declined" and deal.underwriter:
            deal.status, deal.decline_reason = "declined", r.choice(["Pricing inadequate for the exposure", "Capacity used up in this zone"])
            deal.add_activity(deal.underwriter, "declined", deal.decline_reason)
        _backdate(r, deal, last_year=year < uwy)
        service.refresh_priority(db, deal, rules, today)
        return deal

    created = 0
    for i in range(count):
        cedent, programme = r.choice(cedents), r.choice(PROGRAMMES)
        named = {6: "Multi-line Quota Share", 26: "Multi-line Quota Share", 17: "Property QS and Cat XL", 36: "Property QS and Cat XL",
                 7: "Property & Motor", 27: "Property & Motor", 12: "Property & Motor",
                 8: "Group Property Cat XL", 18: "Group Property Cat XL", 2: "Group Property Cat XL"}
        if i in named:  # make sure the demo has every shape reaching pricing: several lines, contracts, programs, cedents
            programme = next(p for p in PROGRAMMES if p[0] == named[i])
        previous = None
        if i % 3 == 0:  # a renewal: last year's deal, already through triage
            previous = make(cedent, programme, uwy - 1, "decided")
            created += 1
        make(cedent, programme, uwy, STAGES[i % len(STAGES)], previous)
        created += 1
    db.flush()
    _book_one_adhoc_slot(db, people, cuo, rules)
    seed_pricing.seed(db, r, uwy)
    db.commit()
    return created


# How long ago a deal arrived, by where it is now (days). Last year's deals: about a year ago.
AGE = {"received": (0, 4), "setup": (2, 30), "triage_required": (4, 28), "triage_not_required": (3, 21),
       "ready_for_pricing": (6, 55), "triage_rejected": (6, 55), "declined": (2, 40)}


def _backdate(r: random.Random, deal: Deal, last_year: bool) -> None:
    """Spread the demo history over the past weeks: received -> submitted (0.5-4 days) -> decided /
    completed / declined (1-9 days later), never in the future. The activity timeline follows."""
    now = datetime.now(timezone.utc)
    low, high = (330, 400) if last_year else AGE[deal.status]
    created = now - timedelta(days=r.uniform(low, high))
    submitted = min(created + timedelta(days=r.uniform(0.5, 4)), now) if deal.submitted_at else None
    ended = min((submitted or created) + timedelta(days=r.uniform(1, 9)), now)
    deal.created_at = created
    if submitted:
        deal.submitted_at = submitted
    if deal.decided_at:
        deal.decided_at = ended
    if deal.ready_at:
        deal.ready_at = ended
    when = {"created": created, "setup saved": created + timedelta(hours=2), "submitted to the gate": submitted or created}
    deal.activity = [{**a, "at": (when.get(a["action"]) or ended).isoformat()} for a in deal.activity]


def _offer_examples(db: Session) -> None:
    """Last year's deals are history: written, signed (some not taken up), registered in SAP. This year,
    one underwriter referral is completed and its FOTs are in (the next step is to write it)."""
    r = random.Random(7)
    now = datetime.now(timezone.utc)
    for deal in db.scalars(select(Deal).where(Deal.source == "demo", Deal.status == "offer").order_by(Deal.number)):
        ntu = r.random() < 0.15
        for x in deal.layers:
            x.quoted_share = x.fot_share = x.written_share = x.share_pct
            x.signed_share = 0.0 if ntu else round(x.share_pct * r.choice([1, 1, 0.8, 0.75]), 2)
        written = (deal.ready_at or now) + timedelta(days=5)
        deal.fot_received_at, deal.written_at, deal.response_at = written - timedelta(days=2), written, written + timedelta(days=10)
        deal.status = "not_taken_up" if ntu else "signed"
        deal.sap_exported_at = deal.sap_registered_at = deal.response_at + timedelta(days=1)
        deal.sap_registered_by = "lena.vogel@alpinere.example"
        deal.add_activity(deal.underwriter or "", "signed line received" if not ntu else "not taken up", "Last year")
    current = db.scalar(select(Deal).where(Deal.source == "demo", Deal.status == "referral", Deal.referral_cuo == False).order_by(Deal.number))
    if current:
        referral_flow.decide(db, current, db.get(DealPerson, current.underwriter), "complete", "Fine as priced", [], None)
        for x in current.layers:
            x.quoted_share = x.share_pct
            x.fot_share = round(x.share_pct * 0.8, 2)
        current.quoted_at, current.quote_note = now - timedelta(days=4), "Quoted at our pricing"
        current.fot_received_at, current.fot_note = now - timedelta(hours=20), "Broker offers a smaller line; terms as quoted"
        current.offer_deadline = date.today() + timedelta(days=9)
        current.add_activity(current.underwriter or "", "FOTs received", f"respond by {current.offer_deadline}")
    db.commit()


def _book_one_adhoc_slot(db: Session, people: list[DealPerson], cuo: str, rules: DealRules) -> None:
    """Show both cases: one urgent deal already has an ad-hoc slot, another one is still flagged.

    Deadlines are random, so if fewer than two deals come out urgent, the quote deadline of a deal
    whose 1:1 is a few days away is moved to before that 1:1.
    """
    tz, now = ZoneInfo(settings.deals_timezone), datetime.now(timezone.utc)
    by_email = {p.email: p for p in people}
    waiting = db.scalars(select(Deal).where(Deal.source == "demo", Deal.status == "triage_required").order_by(Deal.number)).all()

    def flagged() -> list[Deal]:
        return [d for d in waiting if meetings.meeting_for(d, by_email.get(d.underwriter or ""), now, tz)[2]]

    for deal in waiting:
        if len(flagged()) >= 2:
            break
        at = meetings.next_weekly(by_email.get(deal.underwriter or ""), now, tz)
        if deal not in flagged() and at and (at.date() - date.today()).days >= 2:
            deal.quote_deadline = at.date() - timedelta(days=1)
            service.refresh_priority(db, deal, rules)
    for deal in flagged():
        slot = datetime.combine(meetings.deadline_of(deal) - timedelta(days=1), time(17, 0), tzinfo=tz)
        if slot > now:
            deal.adhoc_meeting_at, deal.adhoc_booked_by = slot, cuo
            deal.add_activity(cuo, "ad-hoc triage slot booked", slot.strftime("%a %d %b %Y, %H:%M"))
            return

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clear", action="store_true", help="remove the demo deals")
    args = parser.parse_args()
    with SessionLocal() as session:
        if args.clear:
            print(f"Removed {_clear(session)} demo deals")
        else:
            created = seed(session)
            referral_flow.ensure_all(session)  # this year's fully priced deals enter referral
            _offer_examples(session)
            _, embedded = embed_all(session)  # warm the AI features (renewal matching, similar deals)
            print(f"Created {created} demo deals (source='demo'), {embedded} embedded")
