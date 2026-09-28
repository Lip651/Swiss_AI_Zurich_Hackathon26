"""The triage gate: fixed, admin-editable rules. Never the AI.

Deal-level criteria are checked once; contract-level criteria are checked per contract. Any hit
makes the whole deal "Triage required", and every hit says why, with the numbers.
"""

from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Protocol

from app.deals.domain import COUNTRY_NAMES, CountryCode, Currency
from app.deals.schemas import CriterionCategory, CriterionId, DealRules, GateHit, GateResult

CRITERIA: dict[CriterionId, tuple[CriterionCategory, str]] = {
    "limit_size": ("size", "Limit at our share above threshold"),
    "premium_size": ("size", "Premium at our share above threshold"),
    "new_cedent": ("client", "New cedent"),
    "watch_list_cedent": ("client", "Cedent on the watch list"),
    "new_broker": ("client", "New broker"),
    "triage_line": ("line_territory", "Line of business requires triage"),
    "sanctioned_territory": ("line_territory", "Sanctioned territory"),
    "cat_territory": ("line_territory", "Cat-exposed territory on a property / cat contract"),
    "multi_year": ("terms", "Multi-year deal"),
    "unlimited_reinstatements": ("terms", "Unlimited reinstatements"),
    "retro": ("terms", "Retrocession"),
    "guideline_deviation": ("terms", "Deviation from the underwriting guidelines"),
}


class ContractLike(Protocol):
    layer: int
    structure: str
    limit_amount: float
    premium_amount: float
    currency: str
    share_pct: float
    unlimited_reinstatements: bool
    deviations: str | None


class DealLike(Protocol):
    cedent: str
    broker: str | None
    countries: list[str]
    line_of_business: str | None
    multi_year: bool
    retro: bool


class CedentLike(Protocol):
    watch_list: bool


def at_share_eur(amount: float, share_pct: float, currency: str, fx: dict[Currency, float]) -> float:
    return amount * share_pct / 100 * fx.get(currency, 1.0)  # type: ignore[call-overload]


def eur(value: float) -> str:
    return f"EUR {value / 1e6:,.1f}m" if value >= 1e5 else f"EUR {value:,.0f}"


def _countries(codes: Iterable[str]) -> str:
    return ", ".join(COUNTRY_NAMES.get(c, c) for c in codes)  # type: ignore[call-overload]


def evaluate(deal: DealLike, contracts: Iterable[ContractLike], cedent: CedentLike | None,
             rules: DealRules, rule_version: int, now: datetime | None = None) -> GateResult:
    """cedent: the cedent's master-list entry, None when it isn't on the list (a new cedent)."""
    gate, fx = rules.gate, rules.fx_to_eur
    hits: list[GateHit] = []

    def hit(criterion: CriterionId, detail: str, layer: int | None = None) -> None:
        if criterion not in gate.disabled:
            category, label = CRITERIA[criterion]
            hits.append(GateHit(criterion=criterion, category=category, label=label, detail=detail, layer=layer))

    # ---- the deal as a whole
    if cedent is None:
        hit("new_cedent", f"'{deal.cedent}' is not on the cedent list")
    elif cedent.watch_list:
        hit("watch_list_cedent", f"'{deal.cedent}' is on the watch list")
    if deal.broker and deal.broker not in gate.known_brokers:
        hit("new_broker", f"'{deal.broker}' is not one of our known brokers")
    if deal.line_of_business in gate.triage_lines:
        hit("triage_line", f"{deal.line_of_business} always requires triage")
    sanctioned: list[CountryCode] = [c for c in deal.countries if c in gate.sanctioned_countries]  # type: ignore[misc]
    if sanctioned:
        hit("sanctioned_territory", f"Covers {_countries(sanctioned)}")
    if deal.multi_year:
        hit("multi_year", "The deal runs over more than one year")
    if deal.retro:
        hit("retro", "The deal is a retrocession")

    # ---- each contract
    cat_countries = [c for c in deal.countries if c in gate.cat_exposed_countries]
    for c in contracts:
        limit_eur = at_share_eur(c.limit_amount, c.share_pct, c.currency, fx)
        premium_eur = at_share_eur(c.premium_amount, c.share_pct, c.currency, fx)
        if limit_eur > gate.max_limit_eur:
            hit("limit_size", f"{eur(limit_eur)} at our {c.share_pct:g}% share, threshold {eur(gate.max_limit_eur)}", c.layer)
        if premium_eur > gate.max_premium_eur:
            hit("premium_size", f"{eur(premium_eur)} at our {c.share_pct:g}% share, threshold {eur(gate.max_premium_eur)}", c.layer)
        if cat_countries and (c.structure == "xl_cat" or deal.line_of_business == "Property"):
            hit("cat_territory", f"Covers {_countries(cat_countries)}", c.layer)
        if c.unlimited_reinstatements:
            hit("unlimited_reinstatements", "Reinstatements are unlimited", c.layer)
        if c.deviations and c.deviations.strip():
            hit("guideline_deviation", c.deviations.strip(), c.layer)

    return GateResult(triage_required=bool(hits), hits=hits, rule_version=rule_version,
                      evaluated_at=now or datetime.now(timezone.utc))
