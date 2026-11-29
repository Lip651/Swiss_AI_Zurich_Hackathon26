"""Deal bookkeeping shared by the API and the demo seed: rules, EUR amounts, priority, gate."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deals import gate, priority
from app.deals.schemas import ContractIn, DealRules, GateResult
from app.models import Cedent, Deal, DealContract, DealRuleSet

RULES_ID = 1


def rule_set(db: Session) -> DealRuleSet:
    """The single rules row, created with the defaults on first use."""
    row = db.get(DealRuleSet, RULES_ID)
    if row is None:
        row = DealRuleSet(id=RULES_ID, version=1, rules=DealRules().model_dump(mode="json"))
        db.add(row)
        db.flush()
    return row


def load_rules(db: Session) -> tuple[DealRules, int]:
    row = rule_set(db)
    return DealRules.model_validate(row.rules), row.version


def cedent_for(db: Session, name: str) -> Cedent | None:
    return db.get(Cedent, name)


TERMS = ("commission_pct", "profit_commission_pct", "unlimited_reinstatements", "deviations")


def share_terms(contracts: list[ContractIn]) -> list[ContractIn]:
    """All layers of the same structure are one contract (agreed): they share its terms, taken from the
    lowest layer."""
    first: dict[str, ContractIn] = {}
    shared = []
    for c in sorted(contracts, key=lambda c: c.layer):
        lead = first.setdefault(c.structure, c)
        shared.append(c if lead is c else c.model_copy(update={t: getattr(lead, t) for t in TERMS}))
    return shared


def set_contracts(deal: Deal, contracts: list[ContractIn], rules: DealRules) -> None:
    """Replace the deal's contracts, storing the at-our-share EUR amounts with today's FX rates. Layers of
    the same structure get the same terms."""
    fx = rules.fx_to_eur
    contracts = share_terms(contracts)
    deal.contracts = [
        DealContract(
            **c.model_dump(),
            limit_share_eur=round(gate.at_share_eur(c.limit_amount, c.share_pct, c.currency, fx), 2),
            premium_share_eur=round(gate.at_share_eur(c.premium_amount, c.share_pct, c.currency, fx), 2),
        )
        for c in sorted(contracts, key=lambda c: c.layer)
    ]


def refresh_priority(db: Session, deal: Deal, rules: DealRules, today: date | None = None) -> None:
    today = today or date.today()
    cedent = cedent_for(db, deal.cedent)
    score, factors = priority.compute(
        deadline=deal.quote_deadline or deal.inception,
        deadline_is_inception=deal.quote_deadline is None,
        premium_share_eur=deal.premium_share_eur,
        limit_share_eur=deal.limit_share_eur,
        tier=cedent.tier if cedent else None,
        rules=rules.priority,
        today=today,
    )
    deal.priority_score = score
    deal.priority_factors = [f.model_dump(mode="json") for f in factors]
    deal.priority_on = today


def refresh_stale_priorities(db: Session) -> None:
    """The deadline factor changes every day: recompute open deals last scored before today."""
    today = date.today()
    stale = db.scalars(select(Deal).where(
        Deal.status.in_(("received", "setup", "triage_required", "triage_not_required")),
        (Deal.priority_on.is_(None)) | (Deal.priority_on < today))).all()
    if stale:
        rules, _ = load_rules(db)
        for deal in stale:
            refresh_priority(db, deal, rules, today)
        db.commit()


def run_gate(db: Session, deal: Deal) -> GateResult:
    rules, version = load_rules(db)
    return gate.evaluate(deal, deal.contracts, cedent_for(db, deal.cedent), rules, version)


def missing_for_submit(deal: Deal) -> list[str]:
    checks = {
        "underwriter": deal.underwriter, "countries": deal.countries, "line of business": deal.line_of_business,
        "underwriting year": deal.underwriting_year, "inception": deal.inception, "expiry": deal.expiry,
        "at least one contract": deal.contracts,
    }
    missing = [name for name, value in checks.items() if not value]
    if deal.inception and deal.expiry and deal.expiry <= deal.inception:
        missing.append("expiry after inception")
    return missing
