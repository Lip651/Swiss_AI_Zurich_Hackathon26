"""Pricing dashboard KPIs, computed in plain Python.

- Open work: to assign, in progress, past the pricing due date, reviews waiting to start.
- On time: completed pricings (last 12 months) finished on or before their pricing due date.
- Durations, in hours: assigned -> completed (median, last 12 months); per pricing type over the last
  3 years (archive included): first actuary (started -> handed over / done) and review (handed over -> completed).
- Monthly: pricings completed and on-time rate, last 12 months (pricing is seasonal: 1/1 renewals).
"""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import median
from typing import Protocol

from app.pricing.domain import PRICING_TYPES
from app.pricing.schemas import MonthRow, PricingInsights, TypeDuration

MONTHS = 12


class PricingLike(Protocol):
    source: str
    status: str
    pricing_type: str | None
    first_status: str
    review_status: str | None
    due_date: date | None
    underwriting_year: int | None
    assigned_at: datetime | None
    first_started_at: datetime | None
    handed_over_at: datetime | None
    first_done_at: datetime | None
    completed_at: datetime | None


def _hours(a: datetime | None, b: datetime | None) -> float | None:
    return None if a is None or b is None else max(0.0, (b - a).total_seconds() / 3600)


def _median(values: list[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return round(median(present), 1) if present else None


def on_time(p: PricingLike) -> bool | None:
    """None when there was no due date (archive rows) or it isn't completed."""
    if p.completed_at is None or p.due_date is None:
        return None
    return p.completed_at.date() <= p.due_date


def compute(pricings: list[PricingLike], workload: list, now: datetime | None = None) -> PricingInsights:
    now = now or datetime.now(timezone.utc)
    today = now.date()
    current = [p for p in pricings if p.source != "archive"]
    open_ = [p for p in current if p.status != "completed"]
    year_ago = now - timedelta(days=365)
    recent = [p for p in current if p.completed_at and p.completed_at >= year_ago]
    verdicts = [v for v in (on_time(p) for p in recent) if v is not None]

    since = today.year - 3
    by_type = []
    for kind in PRICING_TYPES:
        done = [p for p in pricings if p.pricing_type == kind and p.completed_at and (p.underwriting_year or 0) >= since]
        first = [_hours(p.first_started_at, p.handed_over_at or p.first_done_at) for p in done]
        review = [_hours(p.handed_over_at, p.completed_at) for p in done if p.handed_over_at]
        total = [_hours(p.first_started_at, p.completed_at) for p in done]
        by_type.append(TypeDuration(pricing_type=kind, count=len(done), median_first_hours=_median(first),
                                    median_review_hours=_median(review), median_total_hours=_median(total)))

    months: list[date] = []
    cursor = today.replace(day=1)
    for _ in range(MONTHS):
        months.insert(0, cursor)
        cursor = (cursor - timedelta(days=1)).replace(day=1)
    per_month: dict[str, list] = defaultdict(list)
    for p in current:
        if p.completed_at:
            per_month[p.completed_at.strftime("%Y-%m")].append(on_time(p))
    monthly = []
    for m in months:
        rows = per_month.get(m.strftime("%Y-%m"), [])
        judged = [v for v in rows if v is not None]
        monthly.append(MonthRow(month=m.strftime("%Y-%m"), start=m, completed=len(rows), on_time=sum(judged),
                                late=len(judged) - sum(judged), on_time_rate=round(sum(judged) / len(judged), 3) if judged else None))

    return PricingInsights(
        open_total=len(open_),
        to_assign=sum(1 for p in open_ if p.status == "to_assign"),
        in_progress=sum(1 for p in open_ if p.status in ("assigned", "in_progress")),
        overdue=sum(1 for p in open_ if p.due_date and p.due_date < today),
        reviews_waiting=sum(1 for p in open_ if p.first_status in ("handed_over", "done") and p.review_status == "waiting"),
        completed_12m=len(recent),
        on_time_rate=round(sum(verdicts) / len(verdicts), 3) if verdicts else None,
        on_time=sum(verdicts), late=len(verdicts) - sum(verdicts),
        median_hours_to_complete=_median([_hours(p.assigned_at, p.completed_at) for p in recent]),
        workload=workload, by_type=by_type, monthly=monthly,
        includes_demo=any(p.source == "demo" for p in current),
    )
