from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest

from app.deals import messaging, workload


def person(email, role, countries=()):
    return NS(email=email, name=email.split("@")[0].title(), role=role, countries=list(countries))


PEOPLE = {p.email: p for p in [
    person("ana@x", "assistant"), person("cuo@x", "cuo"), person("adm@x", "admin"),
    person("uw.ch@x", "underwriter", ["CH"]), person("uw.de@x", "underwriter", ["DE", "CH"]),
    person("act@x", "actuary"),
]}


def test_direct_channels_are_the_same_in_any_order():
    assert messaging.dm_channel("b@x", "A@x") == messaging.dm_channel("a@x", "b@x") == "dm:a@x|b@x"
    assert messaging.normalize("dm:uw.ch@x|ana@x", PEOPLE) == "dm:ana@x|uw.ch@x"


@pytest.mark.parametrize("bad", ["dm:ana@x|ana@x", "dm:ana@x|stranger@x", "office:ZZ", "team:nope", "general"])
def test_unknown_channels_are_rejected(bad):
    with pytest.raises(ValueError):
        messaging.normalize(bad, PEOPLE)


def test_office_channel_has_its_underwriters_the_assistants_the_cuo_and_the_admin():
    assert messaging.members("office:CH", PEOPLE) == ["adm@x", "ana@x", "cuo@x", "uw.ch@x", "uw.de@x"]
    assert "uw.ch@x" not in messaging.members("office:DE", PEOPLE)
    assert "act@x" not in messaging.members("office:CH", PEOPLE)


def test_pricing_team_and_everyone():
    assert messaging.members("team:pricing", PEOPLE) == ["act@x", "adm@x", "cuo@x"]
    assert len(messaging.members("team:underwriting", PEOPLE)) == len(PEOPLE)
    assert messaging.team_channels_of(PEOPLE["act@x"], PEOPLE) == ["team:underwriting", "team:pricing"]


def test_a_deal_message_only_goes_to_people_who_may_see_the_deal():
    deal = NS(status="setup", underwriter="uw.de@x", countries=["DE"])
    assert messaging.who_cannot_see(deal, ["uw.de@x", "cuo@x", "act@x"], PEOPLE) == []
    assert messaging.who_cannot_see(deal, ["uw.ch@x"], PEOPLE) == ["Uw.Ch"]


TODAY = date(2026, 11, 30)


def deal(n, status, quote=None, offer=None, uw="uw.ch@x", score=0.5, created_by="ana@x", age_days=1):
    return NS(id=n, number=n, cedent="C", name=f"D{n}", status=status, underwriter=uw, quote_deadline=quote,
              offer_deadline=offer, priority_score=score, countries=["CH"], created_by=created_by,
              created_at=datetime(2026, 11, 30, tzinfo=timezone.utc) - timedelta(days=age_days))


def test_underwriter_workload_counts_phases_deadlines_and_flags():
    deals = [deal(1, "setup", TODAY + timedelta(days=3)), deal(2, "triage_required", TODAY - timedelta(days=1)),
             deal(3, "ready_for_pricing", TODAY + timedelta(days=20)), deal(4, "offer", TODAY - timedelta(days=5), TODAY + timedelta(days=6)),
             deal(5, "signed", TODAY), deal(6, "setup", TODAY, uw="uw.de@x")]
    row = workload.underwriter_row(PEOPLE["uw.ch@x"], deals, TODAY, flagged=lambda d: d.number == 2, visible=lambda d: d.number != 3)
    assert (row["setup"], row["triage"], row["pricing"], row["referral"], row["offer"], row["active"]) == (1, 1, 1, 0, 1, 4)
    assert (row["due_7d"], row["overdue"], row["flagged"]) == (2, 1, 1)  # the offer counts its FOT deadline, not the quote deadline
    assert row["next_deadline"] == TODAY + timedelta(days=3)
    assert [d["number"] for d in row["deals"]] == [2, 1, 4]  # soonest first, hidden deals left out


def test_assistant_workload():
    deals = [deal(1, "setup"), deal(2, "received", age_days=40), deal(3, "triage_required"), deal(4, "setup", created_by="cuo@x")]
    row = workload.assistant_row(PEOPLE["ana@x"], deals, datetime(2026, 11, 30, tzinfo=timezone.utc))
    assert (row["in_setup"], row["created_30d"]) == (2, 2)
