"""Pricing vocabularies and the pricing loop.

Two people, two statuses:
- first actuary:     not_started -> in_preparation -> handed_over -> done   (roll-forward: in_preparation -> done)
- reviewing actuary: waiting -> in_review -> done                          (roll-forward: no reviewer)
  The hand-over puts the review in review straight away: there is no separate "start review".
The pricing is completed when the first actuary is done (roll-forward), or when BOTH are done, in
any order. Questions between the two go by email; the app only tracks status.
"""

from datetime import date, timedelta
from typing import Literal, get_args

PricingType = Literal["roll_forward", "standard", "in_depth", "summer_study"]
# to_assign: waiting for the pricing lead · repricing: asked again at referral, waiting for the lead to
# confirm (with a boost) · assigned: nobody started · in_progress · completed
PricingStatus = Literal["to_assign", "repricing", "assigned", "in_progress", "completed"]
Boost = Literal["urgent", "normal", "low"]
BOOST_DELTA: dict[str, float] = {"urgent": 0.25, "normal": 0.0, "low": -0.15}
FirstStatus = Literal["not_started", "in_preparation", "handed_over", "done"]
ReviewStatus = Literal["waiting", "in_review", "done"]
PricingStep = Literal["start", "hand_over", "done", "review_done"]
PricingSource = Literal["live", "demo", "archive"]  # archive: priced before the app (the Excel era)

PRICING_TYPES: tuple[PricingType, ...] = get_args(PricingType)
TYPE_LABELS: dict[PricingType, str] = {
    "roll_forward": "Roll-forward", "standard": "Standard", "in_depth": "In-depth", "summer_study": "Summer study",
}


# Contract structures in the unified market shorthand (as app/deals/knowledge.canonical).
STRUCTURE_SHORT = {"quota_share": "QS", "surplus": "Spls", "xl_per_risk": "Risk XL", "xl_cat": "Cat XL", "stop_loss": "Stop loss"}
RESHAPE_FROM = ("not_started", "in_preparation")  # the first actuary can merge / split until the hand-over


def needs_reviewer(pricing_type: str | None) -> bool:
    return pricing_type is not None and pricing_type != "roll_forward"


def suggested_type(new_business: bool) -> PricingType:
    """Rules only (agreed): new business -> in-depth, otherwise standard. The lead can pick roll-forward or summer study."""
    return "in_depth" if new_business else "standard"


# step -> (who, allowed from, to). "who" is "first" or "reviewer"; the pricing's type decides some of them.
STEPS: dict[PricingStep, tuple[str, tuple[str, ...], str]] = {
    "start": ("first", ("not_started",), "in_preparation"),
    "hand_over": ("first", ("in_preparation",), "handed_over"),
    "done": ("first", ("in_preparation", "handed_over"), "done"),
    "review_done": ("reviewer", ("in_review",), "done"),
}


def step_allowed(step: str, pricing_type: str | None, first: str, review: str | None) -> bool:
    """Whether a step is possible now (who may take it is checked separately)."""
    who, allowed_from, _ = STEPS[step]  # type: ignore[index]
    current = first if who == "first" else review
    if current not in allowed_from:
        return False
    reviewed = needs_reviewer(pricing_type)
    if step == "hand_over":
        return reviewed
    if step == "done":  # roll-forward: straight from in preparation; reviewed: only after the hand-over
        return first == ("in_preparation" if not reviewed else "handed_over")
    if who == "reviewer":
        return reviewed and first in ("handed_over", "done")  # the review starts with the hand-over
    return True


def is_completed(pricing_type: str | None, first: str, review: str | None) -> bool:
    return first == "done" and (not needs_reviewer(pricing_type) or review == "done")


def overall_status(assigned: bool, pricing_type: str | None, first: str, review: str | None) -> PricingStatus:
    if not assigned:
        return "to_assign"
    if is_completed(pricing_type, first, review):
        return "completed"
    return "assigned" if first == "not_started" else "in_progress"


def minus_working_days(day: date, n: int) -> date:
    """The date n working days (Mon-Fri) before `day`."""
    while n > 0:
        day -= timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day
