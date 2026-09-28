"""Who may see and do what with a deal.

There is no login (the UI's "View as" switcher stands in for it): every call says who is acting and
the backend checks that person's role against the deal.

- Assistants, the CUO and the admin see every deal.
- An underwriter sees the deals that cover one of their countries ("team" = country office), and
  acts only on the deals they own.
"""

from typing import Protocol

from app.deals.domain import EDITABLE, OPEN, TRANSITIONS


class PersonLike(Protocol):
    email: str
    role: str
    countries: list[str]


class DealLike(Protocol):
    status: str
    underwriter: str | None
    countries: list[str]


def sees_everything(person: PersonLike) -> bool:
    return person.role in ("assistant", "cuo", "admin", "actuary")  # actuaries price deals from every office


def can_see(person: PersonLike, deal: DealLike) -> bool:
    return sees_everything(person) or (
        person.role == "underwriter" and bool(set(person.countries or []) & set(deal.countries or [])))


def owns(person: PersonLike, deal: DealLike) -> bool:
    return person.role == "underwriter" and person.email == deal.underwriter


def can_create(person: PersonLike) -> bool:
    return person.role in ("assistant", "admin")


def can_edit(person: PersonLike, deal: DealLike) -> bool:
    """The submission setup: assistants (they work for the whole pool) and the deal's underwriter."""
    return deal.status in EDITABLE and (person.role in ("assistant", "admin") or owns(person, deal))


def can_assign(person: PersonLike, deal: DealLike) -> bool:
    return deal.status in OPEN and person.role in ("assistant", "admin")


def can_submit(person: PersonLike, deal: DealLike) -> bool:
    """Only the underwriter sends the setup through the gate (assistants prepare, underwriters submit)."""
    return deal.status in EDITABLE and (owns(person, deal) or person.role == "admin")


def can_complete(person: PersonLike, deal: DealLike) -> bool:
    return deal.status in TRANSITIONS["complete"][0] and (owns(person, deal) or person.role == "admin")


def can_decline(person: PersonLike, deal: DealLike) -> bool:
    return deal.status in TRANSITIONS["decline"][0] and (owns(person, deal) or person.role == "admin")


def can_decide(person: PersonLike, deal: DealLike) -> bool:
    return deal.status == "triage_required" and person.role in ("cuo", "admin")


def with_cuo(deal: DealLike) -> bool:
    """Waiting for the CUO: triage, or a CUO referral."""
    return deal.status == "triage_required" or (deal.status == "referral" and bool(getattr(deal, "referral_cuo", False)))


def can_schedule(person: PersonLike, deal: DealLike) -> bool:
    """Book or cancel an ad-hoc slot with the CUO (triage or referral)."""
    return with_cuo(deal) and person.role in ("cuo", "admin")


def can_set_meeting_slots(person: PersonLike) -> bool:
    """Change an underwriter's weekly 1:1."""
    return person.role in ("cuo", "admin")


def decides_referral(person: PersonLike, deal: DealLike) -> bool:
    """A CUO referral: the CUO (or admin). Otherwise: the deal's underwriter (or admin)."""
    if deal.status != "referral":
        return False
    if getattr(deal, "referral_cuo", False):
        return person.role in ("cuo", "admin")
    return owns(person, deal) or person.role == "admin"


def offer_step(person: PersonLike, deal: DealLike, step: str) -> bool:
    """The offer is the deal's underwriter's (or the admin's): quote before the FOTs; record the FOTs;
    once they are in: repricing per FOTs or write; then the cedent's answer."""
    if not (owns(person, deal) or person.role == "admin"):
        return False
    fots_in = getattr(deal, "fot_received_at", None) is not None
    return {
        "quote": deal.status == "offer" and not fots_in,
        "fots": deal.status == "offer",
        "fot_reprice": deal.status == "offer" and fots_in,
        "write": deal.status == "offer" and fots_in,
        "response": deal.status == "written",
    }[step]


def can_register_sap(person: PersonLike, deal: DealLike) -> bool:
    """Signed or not taken up, not registered yet: an assistant or the deal's underwriter confirms the upload."""
    return (deal.status in ("signed", "not_taken_up") and getattr(deal, "sap_registered_at", None) is None
            and (person.role in ("assistant", "admin") or owns(person, deal)))


def can_eligibly_own(person: PersonLike, deal: DealLike) -> bool:
    """A deal may only go to an underwriter who covers one of its countries (else they couldn't see it)."""
    return person.role == "underwriter" and (not deal.countries or bool(set(person.countries or []) & set(deal.countries)))


def allowed_actions(person: PersonLike, deal: DealLike) -> list[str]:
    checks = {
        "edit": can_edit, "upload": can_edit, "assign": can_assign, "submit": can_submit,
        "complete": can_complete, "decline": can_decline, "decide": can_decide, "schedule": can_schedule,
        "referral": decides_referral, "sap": can_register_sap,
    }
    actions = [action for action, check in checks.items() if check(person, deal)]
    return actions + [step for step in ("quote", "fots", "fot_reprice", "write", "response") if offer_step(person, deal, step)]
