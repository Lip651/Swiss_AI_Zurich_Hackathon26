"""The referral gate: after every pricing of a deal is completed, does the CUO decide, or the underwriter?

Fixed, admin-editable rules (placeholders until the real CUO referral requirements are known). Any
hit means a CUO referral; otherwise the underwriter decides alone (and may still refer to the CUO).

- deal_limit / deal_premium: the deal's totals at our share (EUR) above a threshold
- country_exposure: our limit at share over all live deals (pricing, referral, offer) in one of the
  deal's countries, this deal included, above that country's budget
- triage_conditions: the CUO accepted the deal with conditions at triage
"""

from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Protocol

from app.deals.domain import COUNTRY_NAMES
from app.deals.gate import eur
from app.deals.schemas import DealRules, ReferralHit, ReferralResult

LABELS = {
    "deal_limit": "Deal limit at our share above threshold",
    "deal_premium": "Deal premium at our share above threshold",
    "country_exposure": "Country exposure above budget",
    "triage_conditions": "Accepted with conditions at triage",
}


class DealLike(Protocol):
    countries: list[str]
    cuo_decision: str | None
    cuo_conditions: str | None
    premium_share_eur: float
    limit_share_eur: float


def evaluate(deal: DealLike, exposure_by_country: dict[str, float], rules: DealRules, rule_version: int,
             now: datetime | None = None) -> ReferralResult:
    """exposure_by_country: our live limit at share per country, this deal included."""
    r = rules.referral
    hits: list[ReferralHit] = []

    def hit(criterion: str, detail: str) -> None:
        if criterion not in r.disabled:
            hits.append(ReferralHit(criterion=criterion, label=LABELS[criterion], detail=detail))  # type: ignore[arg-type]

    if deal.limit_share_eur > r.max_limit_eur:
        hit("deal_limit", f"{eur(deal.limit_share_eur)} at our share, threshold {eur(r.max_limit_eur)}")
    if deal.premium_share_eur > r.max_premium_eur:
        hit("deal_premium", f"{eur(deal.premium_share_eur)} at our share, threshold {eur(r.max_premium_eur)}")
    for country in deal.countries or []:
        budget = r.country_budgets_eur.get(country, r.country_budget_eur)  # type: ignore[call-overload]
        exposure = exposure_by_country.get(country, 0.0)
        if exposure > budget:
            hit("country_exposure", f"{COUNTRY_NAMES.get(country, country)}: {eur(exposure)} live limit at our share, budget {eur(budget)}")  # type: ignore[call-overload]
    if deal.cuo_decision == "accepted_with_conditions":
        hit("triage_conditions", f"Conditions: {deal.cuo_conditions or 'recorded at triage'}")
    return ReferralResult(cuo_required=bool(hits), hits=hits, rule_version=rule_version, evaluated_at=now or datetime.now(timezone.utc))


def exposure(deals: Iterable) -> dict[str, float]:
    """Our limit at share per country over the given (live) deals: each contract counts for its own countries."""
    out: dict[str, float] = {}
    for d in deals:
        for contract in d.contracts:
            for code in contract.countries or []:
                out[code] = out.get(code, 0.0) + contract.limit_share_eur
    return out
