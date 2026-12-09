"""Deal bookkeeping shared by the API and the demo seed: rules, programs / contracts / layers, EUR amounts,
priority, gate."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deals import gate, priority
from app.deals.schemas import ContractIn, DealRules, GateResult, LayerIn, ProgramIn
from app.models import Cedent, Deal, DealContract, DealLayer, DealProgram, DealRuleSet
from app.pricing.domain import STRUCTURE_SHORT

RULES_ID = 1
TIER_ORDER = {"key": 3, "standard": 2, "other": 1}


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


def cedents_for(db: Session, deal: Deal) -> dict[str, Cedent | None]:
    """Every cedent of the deal with its master-list entry (None: not on the list, a new cedent)."""
    return {name: db.get(Cedent, name) for name in dict.fromkeys(c.cedent for c in deal.contracts)}


# ---------------------------------------------------------------- programs, contracts, layers

TERMS = ("cedent", "sap_number", "structure", "currency", "countries", "commission_pct", "profit_commission_pct",
         "unlimited_reinstatements", "deviations")
LAYER_FIELDS = ("layer", "limit_amount", "retention_amount", "premium_amount", "share_pct")


def _at_share(layer: DealLayer, currency: str, rules: DealRules) -> None:
    layer.limit_share_eur = round(gate.at_share_eur(layer.limit_amount, layer.share_pct, currency, rules.fx_to_eur), 2)
    layer.premium_share_eur = round(gate.at_share_eur(layer.premium_amount, layer.share_pct, currency, rules.fx_to_eur), 2)


def set_programs(deal: Deal, programs: list[ProgramIn], rules: DealRules) -> None:
    """Save the deal's programs, contracts and layers. Rows given with their id are updated in place (their
    pricings, chat and offer shares stay); rows without an id are new; rows left out are removed. A contract
    may move to another program of the deal. Layer amounts at our share are stored in EUR with today's FX
    rates. Then the deal's summaries (cedents, countries, lines) are refreshed."""
    old_programs = {p.id: p for p in deal.programs}
    old_contracts = {c.id: c for c in deal.contracts}
    new_programs = []
    for pi, p_in in enumerate(programs, start=1):
        program = old_programs.get(p_in.id) if p_in.id else None
        program = program or DealProgram()
        program.position, program.name, program.lines = pi, p_in.name, list(p_in.lines)
        contracts = []
        for ci, c_in in enumerate(p_in.contracts, start=1):
            contract = old_contracts.get(c_in.id) if c_in.id else None
            contract = contract or DealContract()
            contract.position = ci
            for field in TERMS:
                value = getattr(c_in, field)
                setattr(contract, field, list(value) if isinstance(value, list) else value)
            old_layers = {x.id: x for x in contract.layers}
            layers = []
            for l_in in sorted(c_in.layers, key=lambda x: x.layer):
                layer = old_layers.get(l_in.id) if l_in.id else None
                layer = layer or DealLayer()
                for field in LAYER_FIELDS:
                    setattr(layer, field, getattr(l_in, field))
                _at_share(layer, c_in.currency, rules)
                layers.append(layer)
            contract.layers = layers
            contracts.append(contract)
        program.contracts = contracts
        new_programs.append(program)
    deal.programs = new_programs
    refresh_summary(deal)


def refresh_eur(deal: Deal, rules: DealRules) -> None:
    """Recompute the layers' EUR amounts (after the admin changed the FX rates)."""
    for c in deal.contracts:
        for layer in c.layers:
            _at_share(layer, c.currency, rules)


def refresh_summary(deal: Deal) -> None:
    """The deal's cedents, countries and lines: the union over its contracts and programs, in order."""
    contracts = deal.contracts
    deal.cedents = list(dict.fromkeys(c.cedent for c in contracts))
    deal.cedent = deal.cedents[0] if deal.cedents else ""
    deal.countries = list(dict.fromkeys(code for c in contracts for code in (c.countries or [])))
    deal.lines = list(dict.fromkeys(line for p in deal.programs for line in (p.lines or [])))
    deal.line_of_business = deal.lines[0] if deal.lines else None


def programs_in(deal: Deal, keep_ids: bool = True) -> list[ProgramIn]:
    """The deal's programs as input: to save them again, or (keep_ids=False) to copy them into a renewal."""
    def ident(row):
        return row.id if keep_ids else None
    return [ProgramIn(id=ident(p), name=p.name, lines=p.lines or [], contracts=[
        ContractIn(id=ident(c), **{f: getattr(c, f) for f in TERMS}, layers=[
            LayerIn(id=ident(x), **{f: getattr(x, f) for f in LAYER_FIELDS}) for x in c.layers])
        for c in p.contracts]) for p in deal.programs]


def contract_label(contract: DealContract, with_cedent: bool = True) -> str:
    """'Alpenland Versicherung · Cat XL' (the structure in the market shorthand)."""
    short = STRUCTURE_SHORT.get(contract.structure, contract.structure)  # type: ignore[call-overload]
    return f"{contract.cedent} · {short}" if with_cedent else short


# ---------------------------------------------------------------- priority, gate, submit check


def best_tier(cedents: dict[str, Cedent | None]) -> str | None:
    """The client factor follows the deal's most important cedent."""
    tiers = [c.tier for c in cedents.values() if c]
    return max(tiers, key=lambda t: TIER_ORDER.get(t, 0)) if tiers else None


def refresh_priority(db: Session, deal: Deal, rules: DealRules, today: date | None = None) -> None:
    today = today or date.today()
    score, factors = priority.compute(
        deadline=deal.quote_deadline or deal.inception,
        deadline_is_inception=deal.quote_deadline is None,
        premium_share_eur=deal.premium_share_eur,
        limit_share_eur=deal.limit_share_eur,
        tier=best_tier(cedents_for(db, deal)),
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
    return gate.evaluate(deal, cedents_for(db, deal), rules, version)


def missing_for_submit(deal: Deal) -> list[str]:
    checks = {
        "underwriter": deal.underwriter, "underwriting year": deal.underwriting_year, "inception": deal.inception,
        "expiry": deal.expiry, "at least one program": deal.programs,
    }
    missing = [name for name, value in checks.items() if not value]
    for p in deal.programs:
        if not p.lines:
            missing.append(f"program {p.name}: line of business")
        if not p.contracts:
            missing.append(f"program {p.name}: at least one contract")
        for c in p.contracts:
            if not c.countries:
                missing.append(f"{p.name}, {contract_label(c)}: countries")
            if not c.layers:
                missing.append(f"{p.name}, {contract_label(c)}: at least one layer")
    if deal.inception and deal.expiry and deal.expiry <= deal.inception:
        missing.append("expiry after inception")
    return missing
