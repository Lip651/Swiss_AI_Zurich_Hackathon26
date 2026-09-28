"""Deal dashboard KPIs, computed in plain Python from the deals the viewer may see.

- Pipeline: deals per status; triage rate = share of deals through the gate that needed triage.
- CUO decisions: the latest decision on each decided deal.
- Criteria: how many deals each gate criterion fired on (a deal counts once per criterion).
- Durations (days, median): received -> ready for pricing, split by path (with / without triage),
  and submitted -> CUO decision.
- Weekly: deals received and deals that became ready for pricing, per ISO week, last 8 weeks.
"""

from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Protocol

from app.deals.domain import CLOSED, DEAL_STATUSES, OPEN
from app.deals.gate import CRITERIA
from app.deals.schemas import CountRow, CriterionRow, DealInsights, WeekRow

WEEKS = 8


class DealLike(Protocol):
    status: str
    source: str
    triage_required: bool | None
    cuo_decision: str | None
    gate_result: dict | None
    created_at: datetime
    submitted_at: datetime | None
    decided_at: datetime | None
    ready_at: datetime | None


def _days(start: datetime | None, end: datetime | None) -> float | None:
    return None if start is None or end is None else max(0.0, (end - start).total_seconds() / 86400)


def _median(values: list[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return round(median(present), 1) if present else None


def _week(d: datetime) -> str:
    year, week, _ = d.isocalendar()
    return f"{year}-W{week:02d}"


def compute(deals: list[DealLike], flagged: int, now: datetime | None = None) -> DealInsights:
    now = now or datetime.now(timezone.utc)
    by_status = Counter(d.status for d in deals)
    gated = [d for d in deals if d.triage_required is not None]
    decisions = Counter(d.cuo_decision for d in deals if d.cuo_decision)
    fired: Counter = Counter()
    for d in deals:
        for criterion in {h["criterion"] for h in (d.gate_result or {}).get("hits", [])}:
            fired[criterion] += 1
    ready = [d for d in deals if d.status == "ready_for_pricing"]
    mondays = [(now - timedelta(weeks=i)).date() for i in range(WEEKS - 1, -1, -1)]
    mondays = [d - timedelta(days=d.weekday()) for d in mondays]
    weeks = [_week(datetime.combine(d, datetime.min.time())) for d in mondays]
    received = Counter(_week(d.created_at) for d in deals)
    completed = Counter(_week(d.ready_at) for d in ready if d.ready_at)

    return DealInsights(
        total=len(deals),
        open=sum(by_status[s] for s in OPEN),
        closed=sum(by_status[s] for s in CLOSED),
        by_status=[CountRow(key=s, count=by_status[s]) for s in DEAL_STATUSES],
        through_gate=len(gated),
        triage_rate=round(sum(1 for d in gated if d.triage_required) / len(gated), 3) if gated else None,
        waiting_for_cuo=by_status["triage_required"],
        flagged=flagged,
        decisions=[CountRow(key=k, count=decisions[k]) for k in ("accepted", "accepted_with_conditions", "sent_back", "rejected")],
        criteria=sorted((CriterionRow(criterion=c, category=CRITERIA[c][0], label=CRITERIA[c][1], count=n)
                         for c, n in fired.items()), key=lambda r: -r.count),
        median_days_to_ready=_median([_days(d.created_at, d.ready_at) for d in ready]),
        median_days_to_ready_with_triage=_median([_days(d.created_at, d.ready_at) for d in ready if d.triage_required]),
        median_days_to_ready_without_triage=_median([_days(d.created_at, d.ready_at) for d in ready if d.triage_required is False]),
        median_days_to_decision=_median([_days(d.submitted_at, d.decided_at) for d in deals if d.decided_at]),
        weekly=[WeekRow(week=w, start=m, received=received[w], ready=completed[w]) for w, m in zip(weeks, mondays)],
        includes_demo=any(d.source == "demo" for d in deals),
    )
