"""When a triage-required deal is discussed with the CUO.

Each underwriter has a weekly 1:1 with the CUO (never all together): a weekday and a time in the
desk's time zone. A triage-required deal goes on its underwriter's next 1:1, unless the CUO booked
an ad-hoc slot for it. A deal is flagged when its deadline (the quote deadline, else the inception)
falls before the meeting where it would be discussed, or when there is no meeting at all.
"""

from datetime import date, datetime, time, timedelta
from typing import Literal, Protocol
from zoneinfo import ZoneInfo

MeetingKind = Literal["weekly", "ad_hoc"]
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class PersonLike(Protocol):
    meeting_weekday: int | None
    meeting_time: str | None


class DealLike(Protocol):
    status: str
    quote_deadline: date | None
    inception: date | None
    adhoc_meeting_at: datetime | None


def parse_time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def next_weekly(person: PersonLike | None, now: datetime, tz: ZoneInfo) -> datetime | None:
    """The next occurrence of the person's weekly 1:1 that hasn't started yet (None: no slot set)."""
    if person is None or person.meeting_weekday is None or not person.meeting_time:
        return None
    local_now = now.astimezone(tz)
    days_ahead = (person.meeting_weekday - local_now.weekday()) % 7
    at = datetime.combine(local_now.date() + timedelta(days=days_ahead), parse_time(person.meeting_time), tzinfo=tz)
    return at if at > local_now else at + timedelta(days=7)


def deadline_of(deal: DealLike) -> date | None:
    return deal.quote_deadline or deal.inception


def meeting_for(deal: DealLike, underwriter: PersonLike | None, now: datetime, tz: ZoneInfo
                ) -> tuple[datetime | None, MeetingKind | None, bool]:
    """(when it is discussed, weekly or ad hoc, flagged). Deals waiting for the CUO (triage or a CUO
    referral) have a meeting."""
    if not (deal.status == "triage_required" or (deal.status == "referral" and getattr(deal, "referral_cuo", False))):
        return None, None, False
    if deal.adhoc_meeting_at is not None:
        at, kind = deal.adhoc_meeting_at.astimezone(tz), "ad_hoc"
    else:
        at, kind = next_weekly(underwriter, now, tz), "weekly"
    deadline = deadline_of(deal)
    flagged = at is None or (deadline is not None and deadline < at.date())
    return at, (kind if at else None), flagged  # type: ignore[return-value]
