"""Team workload: what each underwriter, assistant and actuary has on their plate (plain counting).

Deal names are listed only for the deals the viewer may see; the counts are for the whole team."""

from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta

from app.deals.domain import EDITABLE

PHASES: dict[str, tuple[str, ...]] = {
    "setup": EDITABLE,
    "triage": ("triage_required", "triage_not_required"),
    "pricing": ("ready_for_pricing",),
    "referral": ("referral",),
    "offer": ("offer",),
}
ACTIVE = tuple(s for statuses in PHASES.values() for s in statuses)


def deadline(deal) -> date | None:
    """At the offer the FOTs' respond-by date counts, before it the quote deadline."""
    return deal.offer_deadline if deal.status == "offer" and deal.offer_deadline else deal.quote_deadline


def underwriter_row(person, deals: Iterable, today: date, flagged: Callable[[object], bool],
                    visible: Callable[[object], bool]) -> dict:
    mine = [d for d in deals if d.underwriter == person.email and d.status in ACTIVE]
    dates = [deadline(d) for d in mine]
    upcoming = [x for x in dates if x and x >= today]
    listed = sorted((d for d in mine if visible(d)), key=lambda d: (deadline(d) or date.max, -(d.priority_score or 0)))
    return {
        "email": person.email, "name": person.name, "countries": list(person.countries or []),
        **{phase: sum(d.status in statuses for d in mine) for phase, statuses in PHASES.items()},
        "active": len(mine),
        "due_7d": sum(1 for x in dates if x and today <= x <= today + timedelta(days=7)),
        "overdue": sum(1 for x in dates if x and x < today),
        "flagged": sum(1 for d in mine if flagged(d)),
        "next_deadline": min(upcoming) if upcoming else None,
        "deals": [{"id": d.id, "number": d.number, "cedent": d.cedent, "name": d.name, "status": d.status,
                   "deadline": deadline(d), "priority_score": d.priority_score} for d in listed],
    }


def assistant_row(person, deals: Iterable, now: datetime) -> dict:
    created = [d for d in deals if d.created_by == person.email]
    return {"email": person.email, "name": person.name,
            "in_setup": sum(d.status in EDITABLE for d in created),
            "created_30d": sum(1 for d in created if d.created_at and d.created_at >= now - timedelta(days=30))}
