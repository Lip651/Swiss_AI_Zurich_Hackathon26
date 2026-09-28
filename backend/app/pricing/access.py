"""Who may see and do what in pricing.

- Actuaries (and the CUO, assistants, the admin) see every pricing; underwriters see the pricings of
  the deals they may see.
- The pricing lead (one actuary at a time) or the admin assigns and changes the due date; the deal's
  underwriter can change the due date too.
- Only the first actuary takes the first actuary's steps, only the reviewer the reviewer's.
"""

from typing import Protocol

from app.deals import access as deal_access
from app.pricing.domain import RESHAPE_FROM, STEPS, step_allowed


class PersonLike(Protocol):
    email: str
    role: str
    countries: list[str]
    is_pricing_lead: bool


class PricingLike(Protocol):
    status: str
    pricing_type: str | None
    first_actuary: str | None
    reviewer: str | None
    first_status: str
    review_status: str | None
    underwriter: str | None
    countries: list[str]


def can_see(person: PersonLike, pricing: PricingLike) -> bool:
    return deal_access.sees_everything(person) or deal_access.can_see(person, pricing)  # type: ignore[arg-type]


def is_lead(person: PersonLike) -> bool:
    return person.role == "actuary" and bool(person.is_pricing_lead)


def can_assign(person: PersonLike, pricing: PricingLike) -> bool:
    return pricing.status != "completed" and (is_lead(person) or person.role == "admin")


def can_set_due(person: PersonLike, pricing: PricingLike) -> bool:
    owner = person.role == "underwriter" and person.email == pricing.underwriter
    return pricing.status != "completed" and (is_lead(person) or person.role == "admin" or owner)


def can_step(person: PersonLike, pricing: PricingLike, step: str) -> bool:
    if pricing.status in ("to_assign", "repricing", "completed"):  # a repricing starts once the lead confirmed it
        return False
    who = STEPS[step][0]  # type: ignore[index]
    if person.email != (pricing.first_actuary if who == "first" else pricing.reviewer):
        return False
    return step_allowed(step, pricing.pricing_type, pricing.first_status, pricing.review_status)


def can_reprioritise(person: PersonLike, pricing: PricingLike) -> bool:
    return pricing.status == "repricing" and (is_lead(person) or person.role == "admin")


def can_reshape(person: PersonLike, pricing: PricingLike) -> bool:
    """Merge, split, change the type: only the first actuary, and only before the hand-over (agreed)."""
    return (pricing.status in ("assigned", "in_progress") and person.email == pricing.first_actuary
            and pricing.first_status in RESHAPE_FROM)


def allowed_actions(person: PersonLike, pricing: PricingLike) -> list[str]:
    actions = [a for a, ok in (("assign", can_assign(person, pricing)), ("due_date", can_set_due(person, pricing)),
                               ("reshape", can_reshape(person, pricing)), ("reprioritise", can_reprioritise(person, pricing))) if ok]
    return actions + [step for step in STEPS if can_step(person, pricing, step)]
