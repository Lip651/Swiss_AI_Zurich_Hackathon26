"""The 0-1 pricing priority that orders the pricing lead's queue: a weighted formula, every factor shown.

    priority = w_due x due + w_deadline x deadline + w_size x size + w_client x client + w_complexity x complexity

due         1 when the pricing due date is today or past, falling linearly to 0 at its horizon (30 days)
deadline    the same for the quote deadline (horizon 60 days); weighs less than the due date
size        as in triage: premium or limit at our share against a reference, capped at 1
client      the cedent's tier score
complexity  how long the same contract took in past years (first actuary + review), against a
            reference (48 hours): a contract that took long needs to start early
"""

from datetime import date

from app.deals.gate import eur
from app.deals.schemas import PricingRules, PriorityFactor, PriorityRules
from app.pricing.domain import BOOST_DELTA


def _urgency(day: date | None, today: date, horizon: int) -> tuple[float, str | None]:
    if day is None:
        return 0.0, None
    days = (day - today).days
    return min(1.0, max(0.0, 1 - days / horizon)), (f"{-days} days overdue" if days < 0 else f"in {days} days")


def compute(*, due_date: date | None, quote_deadline: date | None, premium_share_eur: float, limit_share_eur: float,
            tier: str | None, expected_hours: float | None, expected_basis: str, rules: PricingRules,
            deal_rules: PriorityRules, today: date, boost: str | None = None) -> tuple[float, list[PriorityFactor]]:
    """boost: the lead's re-prioritisation of a repricing (urgent +0.25, normal 0, low -0.15), added on top."""
    due, due_text = _urgency(due_date, today, rules.due_horizon_days)
    deadline, deadline_text = _urgency(quote_deadline, today, rules.deadline_horizon_days)
    size = min(1.0, max(premium_share_eur / deal_rules.size_premium_eur, limit_share_eur / deal_rules.size_limit_eur))
    tier_key = tier if tier in deal_rules.tier_scores else "other"
    client = deal_rules.tier_scores.get(tier_key, 0.0)  # type: ignore[call-overload]
    complexity = min(1.0, (expected_hours or 0) / rules.complexity_reference_hours)

    rows = (
        ("due", "Pricing due date", f"Due {due_text}" if due_text else "No pricing due date", due, rules.due_weight),
        ("deadline", "Quote deadline", f"Client answer {deadline_text}" if deadline_text else "No quote deadline", deadline, rules.deadline_weight),
        ("size", "Size", f"Premium {eur(premium_share_eur)}, limit {eur(limit_share_eur)} at our share", size, rules.size_weight),
        ("client", "Client importance", f"{tier_key.capitalize()} client" if tier else "Not on the cedent list", client, rules.client_weight),
        ("complexity", "Complexity", expected_basis, complexity, rules.complexity_weight),
    )
    total = sum(r[4] for r in rows) or 1.0
    factors = [PriorityFactor(factor=f, label=label, value=value, score=round(score, 3),  # type: ignore[arg-type]
                              weight=round(w / total, 3), contribution=round(score * w / total, 3))
               for f, label, value, score, w in rows]
    base = sum(score * w / total for *_, score, w in rows)
    if boost:
        delta = BOOST_DELTA.get(boost, 0.0)
        factors.append(PriorityFactor(factor="boost", label="Lead's boost (repricing)", value=boost.capitalize(),
                                      score=1.0, weight=delta, contribution=round(delta, 3)))
        base = min(1.0, max(0.0, base + delta))
    return round(base, 3), factors
