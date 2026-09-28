"""The 0-1 priority that orders the CUO's queue: a weighted formula, every factor shown.

    priority = w_deadline x deadline + w_size x size + w_client x client      (weights sum to 1)

deadline  1 when the quote deadline (or, without one, the inception) is today or overdue, falling
          linearly to 0 at the horizon (default 60 days)
size      the larger of premium / reference premium and limit / reference limit, both at our share
          in EUR, capped at 1
client    the cedent's tier score (key 1.0, standard 0.5, other / not on the list 0.2)
"""

from datetime import date

from app.deals.gate import eur
from app.deals.schemas import PriorityFactor, PriorityRules


def compute(*, deadline: date | None, deadline_is_inception: bool, premium_share_eur: float, limit_share_eur: float,
            tier: str | None, rules: PriorityRules, today: date) -> tuple[float, list[PriorityFactor]]:
    total_weight = rules.deadline_weight + rules.size_weight + rules.client_weight or 1.0

    if deadline is None:
        deadline_score, deadline_text = 0.0, "No quote deadline or inception date"
    else:
        days = (deadline - today).days
        deadline_score = min(1.0, max(0.0, 1 - days / rules.deadline_horizon_days))
        what = "inception" if deadline_is_inception else "the quote deadline"
        deadline_text = f"{-days} days past {what}" if days < 0 else f"{days} days to {what}"

    size_score = min(1.0, max(premium_share_eur / rules.size_premium_eur, limit_share_eur / rules.size_limit_eur))
    size_text = f"Premium {eur(premium_share_eur)}, limit {eur(limit_share_eur)} at our share"

    tier_key = tier if tier in rules.tier_scores else "other"
    client_score = rules.tier_scores.get(tier_key, 0.0)  # type: ignore[call-overload]
    client_text = f"{tier_key.capitalize()} client" if tier else "Not on the cedent list"

    factors = []
    for factor, label, value, score, weight in (
        ("deadline", "Deadline", deadline_text, deadline_score, rules.deadline_weight),
        ("size", "Size", size_text, size_score, rules.size_weight),
        ("client", "Client importance", client_text, client_score, rules.client_weight),
    ):
        w = weight / total_weight
        factors.append(PriorityFactor(factor=factor, label=label, value=value, score=round(score, 3),  # type: ignore[arg-type]
                                      weight=round(w, 3), contribution=round(score * w, 3)))
    return round(sum(f.score * f.weight for f in factors), 3), factors
