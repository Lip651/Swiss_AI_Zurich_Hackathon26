"""Who should price (and review) a contract: plain weighted rules, every factor shown. The lead decides.

    score = w_line x line + w_country x country + w_continuity x continuity + w_availability x availability

line          experience with the contract's line of business: completed pricings in the last 3
              underwriting years (as first actuary 1, as reviewer 0.5), relative to the most
              experienced actuary (who scores 1)
country       the same for cedents of the same country
continuity    1 when the actuary had the same role on this contract last time, 0.5 when they
              worked on it in an earlier year or in the other role
availability  1 - open workload / capacity (open first-actuary pricings count 1, reviews 0.5)

Experience is about the line and the cedent's country, not the contract type (agreed).
"""

from dataclasses import dataclass, field

from app.deals.schemas import PricingRules
from app.pricing.schemas import ActuaryCandidate


@dataclass
class ActuaryStats:
    email: str
    name: str
    capacity: int
    line: float = 0.0          # weighted count of completed pricings in the line
    country: float = 0.0       # the same for the cedent's country
    open_first: int = 0
    open_review: int = 0
    last_role: str | None = None   # "first" / "reviewer" on the latest earlier pricing of this contract
    earlier: bool = False          # worked on this contract in an earlier year
    notes: list[str] = field(default_factory=list)


def rank(stats: list[ActuaryStats], role: str, rules: PricingRules, line: str | None, country_name: str | None) -> list[ActuaryCandidate]:
    """role: "first" or "reviewer" (continuity looks for the same role last time)."""
    top_line = max((s.line for s in stats), default=0) or 1.0
    top_country = max((s.country for s in stats), default=0) or 1.0
    total = rules.assign_line_weight + rules.assign_country_weight + rules.assign_continuity_weight + rules.assign_availability_weight or 1.0
    out = []
    for s in stats:
        line_score, country_score = s.line / top_line, s.country / top_country
        continuity = 1.0 if s.last_role == role else 0.5 if (s.last_role or s.earlier) else 0.0
        load = (s.open_first + 0.5 * s.open_review) / (s.capacity or 1)
        availability = max(0.0, 1 - load)
        score = (rules.assign_line_weight * line_score + rules.assign_country_weight * country_score
                 + rules.assign_continuity_weight * continuity + rules.assign_availability_weight * availability) / total
        reasons = [
            f"{s.line:g} {line or ''} pricing{'s' if s.line != 1 else ''} in 3 years".strip(),
            f"{s.country:g} for {country_name} cedents" if country_name else "cedent country unknown",
            {1.0: f"Was the {'first actuary' if role == 'first' else 'reviewer'} on this contract last time",
             0.5: "Worked on this contract before"}.get(continuity, "New to this contract"),
            f"{s.open_first} pricing{'s' if s.open_first != 1 else ''} + {s.open_review} review{'s' if s.open_review != 1 else ''} open, capacity {s.capacity}",
        ]
        out.append(ActuaryCandidate(
            email=s.email, name=s.name, score=round(score, 3), line_experience=s.line, country_experience=s.country,
            continuity=continuity, open_first=s.open_first, open_review=s.open_review, capacity=s.capacity,
            load=round(load, 2), at_capacity=load >= 1, reasons=reasons + s.notes,
        ))
    return sorted(out, key=lambda c: -c.score)
