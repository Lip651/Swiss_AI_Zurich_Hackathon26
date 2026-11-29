"""Messages: team channels, direct messages, and escalations about a deal (see docs/deals/SPEC.md, Messages).

Channels are plain strings, so there is no channel table:
- "office:<CC>"        one per country office: its underwriters, the assistants (they work for the whole
                       pool) and the CUO
- "team:pricing"       the actuaries (and the CUO, who takes the pricing referrals)
- "team:underwriting"  everyone
- "dm:<a>|<b>"         a direct conversation (emails sorted)

The admin belongs to every team channel. Only members read and write a channel.
A message can be about a deal; then every member must be allowed to see that deal.
"""

from typing import Protocol

from app.deals import access
from app.deals.domain import COUNTRY_NAMES, OFFICE_COUNTRIES

TEAM_CHANNELS = {
    "team:underwriting": ("Underwriting", "Everyone: assistants, underwriters, CUO, actuaries"),
    "team:pricing": ("Pricing team", "The actuaries and the CUO"),
}


class PersonLike(Protocol):
    email: str
    name: str
    role: str
    countries: list[str]


def office_channel(country: str) -> str:
    return f"office:{country}"


def dm_channel(a: str, b: str) -> str:
    x, y = sorted((a.strip().lower(), b.strip().lower()))
    return f"dm:{x}|{y}"


def normalize(channel: str, people: dict[str, PersonLike]) -> str:
    """A valid channel id (direct channels in any member order), or ValueError."""
    if channel.startswith("dm:"):
        members = channel[3:].split("|")
        if len(members) != 2 or members[0] == members[1] or not all(m in people for m in members):
            raise ValueError("A direct channel is dm:<email>|<email> of two people on the roster")
        return dm_channel(*members)
    if channel in TEAM_CHANNELS or (channel.startswith("office:") and channel[7:] in OFFICE_COUNTRIES):
        return channel
    raise ValueError(f"Unknown channel '{channel}'")


def members(channel: str, people: dict[str, PersonLike]) -> list[str]:
    if channel.startswith("dm:"):
        return channel[3:].split("|")
    everyone = list(people.values())
    if channel == "team:underwriting":
        chosen = everyone
    elif channel == "team:pricing":
        chosen = [p for p in everyone if p.role in ("actuary", "cuo", "admin")]
    else:  # office:<CC>
        country = channel[7:]
        chosen = [p for p in everyone if p.role in ("assistant", "cuo", "admin")
                  or (p.role == "underwriter" and country in (p.countries or []))]
    return sorted(p.email for p in chosen)


def team_channels_of(person: PersonLike, people: dict[str, PersonLike]) -> list[str]:
    candidates = [*TEAM_CHANNELS, *(office_channel(c) for c in OFFICE_COUNTRIES)]
    return [c for c in candidates if person.email in members(c, people)]


def title(channel: str, viewer: str, people: dict[str, PersonLike]) -> tuple[str, str]:
    """(title, subtitle) as the viewer sees it."""
    if channel.startswith("dm:"):
        other = next((m for m in channel[3:].split("|") if m != viewer), viewer)
        person = people.get(other)
        return (person.name if person else other), "Direct message"
    if channel in TEAM_CHANNELS:
        return TEAM_CHANNELS[channel]
    country = channel[7:]
    return f"{COUNTRY_NAMES.get(country, country)} office", "Its underwriters, the assistants and the CUO"  # type: ignore[call-overload]


def who_cannot_see(deal: access.DealLike, member_emails: list[str], people: dict[str, PersonLike]) -> list[str]:
    """Members of the channel who may not see the deal (a message about it can't go there)."""
    return [people[m].name for m in member_emails if m in people and not access.can_see(people[m], deal)]
