from datetime import date
from types import SimpleNamespace as NS

import yaml

from app.config import settings
from app.deals import access, gate, priority
from app.deals.domain import CLOSED, DECISION_STATUS, EDITABLE, OFFICE_COUNTRIES, OPEN, TRANSITIONS
from app.deals.schemas import DealRules, PriorityRules

RULES = DealRules()


def deal(**kw):
    base = dict(cedent="Alpenland Versicherung", broker="Meridian Re Brokers", countries=["CH"], line_of_business="Motor",
                multi_year=False, retro=False, status="setup", underwriter="uw.ch@x.com")
    return NS(**(base | kw))


def layer(**kw):
    return NS(**(dict(layer=1, limit_amount=10e6, premium_amount=1e6, share_pct=10) | kw))


def contract(layers=None, **kw):
    base = dict(cedent="Alpenland Versicherung", structure="xl_per_risk", currency="EUR", countries=["CH"],
                unlimited_reinstatements=False, deviations=None)
    return NS(**(base | kw), layers=layers or [layer()])


def gated(*contracts, lines=("Motor",), cedents=None, **kw):
    """Run the gate on a deal with one program (these lines) holding the given contracts."""
    d = deal(**kw)
    d.programs = [NS(name="Main", lines=list(lines), contracts=list(contracts) or [contract()])]
    known = cedents if cedents is not None else {c.cedent: KNOWN for c in d.programs[0].contracts}
    return gate.evaluate(d, known, RULES, 1)


KNOWN = NS(watch_list=False)


def fired(result):
    return {h.criterion for h in result.hits}


# ---------------------------------------------------------------- gate


def test_plain_deal_passes_the_gate():
    result = gated()
    assert not result.triage_required and result.hits == [] and result.rule_version == 1


def test_size_is_checked_per_layer_at_our_share_in_eur():
    # 400m USD limit x 15% x 0.92 = 55.2m EUR > 50m; premium 60m x 15% x 0.92 = 8.3m EUR < 10m.
    result = gated(contract(currency="USD", layers=[layer(), layer(layer=2, limit_amount=400e6, premium_amount=60e6, share_pct=15)]))
    assert fired(result) == {"limit_size"}
    hit = result.hits[0]
    assert "EUR 55.2m" in hit.detail and hit.layer == 2 and hit.contract == "Alpenland Versicherung · Risk XL"


def test_any_contract_makes_the_whole_deal_need_triage():
    result = gated(contract(), contract(cedent="Lago Assicurazioni", structure="xl_cat", countries=["IT"], deviations="Cyber exclusion removed"))
    assert result.triage_required
    assert [(h.criterion, h.contract, h.layer) for h in result.hits] == [("guideline_deviation", "Lago Assicurazioni · Cat XL", None)]


def test_client_and_broker_criteria():
    assert "new_cedent" in fired(gated(cedents={"Alpenland Versicherung": None}))
    assert "watch_list_cedent" in fired(gated(cedents={"Alpenland Versicherung": NS(watch_list=True)}))
    # every cedent of the deal is checked
    two = gated(contract(), contract(cedent="Newco Re"), cedents={"Alpenland Versicherung": KNOWN, "Newco Re": None})
    assert [h.detail for h in two.hits] == ["'Newco Re' is not on the cedent list"]
    assert "new_broker" in fired(gated(broker="Unknown Brokers"))
    assert "new_broker" not in fired(gated(broker=None))  # direct business


def test_line_and_territory_criteria():
    assert "triage_line" in fired(gated(lines=("Property", "Cyber")))  # any line of any program
    assert "sanctioned_territory" in fired(gated(contract(countries=["CH", "RU"])))
    # Cat-exposed territory only matters for property or cat contracts, and only for the contract that covers it.
    assert "cat_territory" not in fired(gated(contract(countries=["JP"])))
    assert "cat_territory" in fired(gated(contract(countries=["JP"], structure="xl_cat")))
    assert "cat_territory" in fired(gated(contract(countries=["JP"]), lines=("Property",)))
    assert "cat_territory" not in fired(gated(contract(structure="xl_cat"), contract(countries=["JP"])))


def test_terms_criteria():
    result = gated(contract(unlimited_reinstatements=True), multi_year=True, retro=True)
    assert fired(result) == {"multi_year", "retro", "unlimited_reinstatements"}


def test_disabled_criteria_never_fire():
    rules = DealRules.model_validate({"gate": {"disabled": ["new_cedent"]}})
    d = deal()
    d.programs = [NS(name="Main", lines=["Motor"], contracts=[contract()])]
    assert not gate.evaluate(d, {"Alpenland Versicherung": None}, rules, 2).triage_required


# ---------------------------------------------------------------- priority


def score(**kw):
    args = dict(deadline=None, deadline_is_inception=False, premium_share_eur=0.0, limit_share_eur=0.0, tier=None,
                rules=PriorityRules(), today=date(2026, 9, 26))
    return priority.compute(**(args | kw))


def test_priority_is_between_0_and_1_and_explains_itself():
    value, factors = score(deadline=date(2026, 9, 26), premium_share_eur=20e6, tier="key")
    assert value == 1.0
    assert [f.factor for f in factors] == ["deadline", "size", "client"]
    assert abs(sum(f.weight for f in factors) - 1) < 1e-6
    assert score()[0] == round(0.2 * 0.2, 3)  # only the "other" client tier counts


def test_closer_deadline_bigger_deal_and_key_client_rank_higher():
    far, near = score(deadline=date(2026, 11, 20))[0], score(deadline=date(2026, 10, 1))[0]
    assert near > far
    assert score(premium_share_eur=5e6)[0] > score(premium_share_eur=1e6)[0]
    assert score(tier="key")[0] > score(tier="standard")[0] > score(tier=None)[0]


def test_overdue_deadline_scores_full_and_says_so():
    _, factors = score(deadline=date(2026, 9, 20))
    assert factors[0].score == 1.0 and "past" in factors[0].value


# ---------------------------------------------------------------- lifecycle and access

UW_CH = NS(email="uw.ch@x.com", role="underwriter", countries=["CH", "AT"])
UW_CH2 = NS(email="uw.ch2@x.com", role="underwriter", countries=["CH"])
UW_US = NS(email="uw.us@x.com", role="underwriter", countries=["US"])
ASSISTANT = NS(email="a@x.com", role="assistant", countries=[])
CUO = NS(email="cuo@x.com", role="cuo", countries=[])
ADMIN = NS(email="admin@x.com", role="admin", countries=[])


def test_statuses_partition_into_open_and_closed():
    assert set(EDITABLE) <= set(OPEN) and not set(OPEN) & set(CLOSED)
    assert TRANSITIONS["complete"] == (("triage_not_required",), "ready_for_pricing")
    assert DECISION_STATUS["sent_back"] == "setup" and DECISION_STATUS["rejected"] == "triage_rejected"
    assert DECISION_STATUS["accepted_with_conditions"] == "ready_for_pricing"


def test_underwriters_see_their_country_offices_only():
    assert access.can_see(UW_CH, deal(countries=["AT", "DE"]))
    assert access.can_see(UW_CH2, deal())                     # a colleague of the same office
    assert not access.can_see(UW_US, deal())
    assert all(access.can_see(p, deal(countries=["US"])) for p in (ASSISTANT, CUO, ADMIN))


def test_only_the_owning_underwriter_submits_completes_and_declines():
    assert access.can_submit(UW_CH, deal()) and not access.can_submit(UW_CH2, deal())
    assert not access.can_submit(ASSISTANT, deal())            # assistants prepare, underwriters submit
    assert access.can_complete(UW_CH, deal(status="triage_not_required"))
    assert not access.can_complete(UW_CH, deal(status="triage_required"))
    for status in OPEN:
        assert access.can_decline(UW_CH, deal(status=status))
    assert not access.can_decline(UW_CH, deal(status="ready_for_pricing"))


def test_setup_is_edited_by_assistants_and_the_owner_until_submitted():
    assert access.can_edit(ASSISTANT, deal()) and access.can_edit(UW_CH, deal())
    assert not access.can_edit(UW_CH2, deal()) and not access.can_edit(CUO, deal())
    assert not access.can_edit(ASSISTANT, deal(status="triage_required"))


def test_only_the_cuo_decides_and_only_on_triage_required():
    assert access.can_decide(CUO, deal(status="triage_required"))
    assert not access.can_decide(CUO, deal(status="triage_not_required"))
    assert not access.can_decide(UW_CH, deal(status="triage_required"))


def test_deals_only_go_to_underwriters_covering_a_deal_country():
    assert access.can_eligibly_own(UW_CH, deal(countries=["AT"]))
    assert not access.can_eligibly_own(UW_US, deal())
    assert not access.can_eligibly_own(ASSISTANT, deal())


def test_demo_roster_has_one_cuo_and_underwriters_in_every_office():
    people = yaml.safe_load((settings.kb_dir / "deals" / "people.yaml").read_text())
    assert [p["role"] for p in people].count("cuo") == 1
    for office in OFFICE_COUNTRIES:
        assert any(p["role"] == "underwriter" and office in p.get("countries", []) for p in people), office


# ---------------------------------------------------------------- triage meetings
from datetime import datetime, timedelta, timezone  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from app.deals import meetings  # noqa: E402

ZURICH = ZoneInfo("Europe/Zurich")
MONDAY_9 = NS(meeting_weekday=0, meeting_time="09:00")
SAT_NOON = datetime(2026, 9, 26, 12, 0, tzinfo=ZURICH)  # a Saturday


def triage(**kw):
    return NS(**(dict(status="triage_required", quote_deadline=None, inception=None, adhoc_meeting_at=None) | kw))


def test_next_weekly_is_the_coming_occurrence():
    assert meetings.next_weekly(MONDAY_9, SAT_NOON, ZURICH) == datetime(2026, 9, 28, 9, 0, tzinfo=ZURICH)
    # Monday 10:00: this week's 1:1 has started, so the next one is a week later
    assert meetings.next_weekly(MONDAY_9, datetime(2026, 9, 28, 10, 0, tzinfo=ZURICH), ZURICH).day == 5
    assert meetings.next_weekly(NS(meeting_weekday=None, meeting_time=None), SAT_NOON, ZURICH) is None


def test_deal_waits_for_the_weekly_1on1_and_is_flagged_if_the_deadline_is_earlier():
    at, kind, flagged = meetings.meeting_for(triage(quote_deadline=date(2026, 10, 2)), MONDAY_9, SAT_NOON, ZURICH)
    assert kind == "weekly" and at.date() == date(2026, 9, 28) and not flagged
    _, _, flagged = meetings.meeting_for(triage(quote_deadline=date(2026, 9, 27)), MONDAY_9, SAT_NOON, ZURICH)
    assert flagged
    _, _, flagged = meetings.meeting_for(triage(quote_deadline=None, inception=date(2026, 9, 27)), MONDAY_9, SAT_NOON, ZURICH)
    assert flagged  # without a quote deadline, the inception counts


def test_adhoc_slot_replaces_the_weekly_1on1_and_can_clear_the_flag():
    slot = datetime(2026, 9, 26, 16, 0, tzinfo=ZURICH)
    at, kind, flagged = meetings.meeting_for(triage(quote_deadline=date(2026, 9, 27), adhoc_meeting_at=slot), MONDAY_9, SAT_NOON, ZURICH)
    assert (at, kind, flagged) == (slot, "ad_hoc", False)


def test_no_slot_means_flagged_and_only_triage_required_deals_have_meetings():
    assert meetings.meeting_for(triage(), NS(meeting_weekday=None, meeting_time=None), SAT_NOON, ZURICH) == (None, None, True)
    assert meetings.meeting_for(triage(status="setup"), MONDAY_9, SAT_NOON, ZURICH) == (None, None, False)


def test_every_demo_underwriter_has_a_weekly_slot_and_no_two_overlap():
    people = yaml.safe_load((settings.kb_dir / "deals" / "people.yaml").read_text())
    slots = [(p["meeting_weekday"], p["meeting_time"]) for p in people if p["role"] == "underwriter"]
    assert len(slots) == len(set(slots)) and all(d in range(7) for d, _ in slots)


# ---------------------------------------------------------------- dashboard
from app.deals import insights  # noqa: E402

NOW = datetime(2026, 9, 26, 12, 0, tzinfo=timezone.utc)


def row(status, days_ago, **kw):
    created = NOW - timedelta(days=days_ago)
    base = dict(status=status, source="demo", triage_required=None, cuo_decision=None, gate_result=None,
                created_at=created, submitted_at=None, decided_at=None, ready_at=None)
    return NS(**(base | kw))


def test_insights_count_the_pipeline_triage_rate_and_criteria():
    hit = {"hits": [{"criterion": "new_broker"}, {"criterion": "limit_size"}, {"criterion": "limit_size"}]}
    deals = [
        row("setup", 1),
        row("triage_required", 5, triage_required=True, gate_result=hit, submitted_at=NOW - timedelta(days=4)),
        row("ready_for_pricing", 10, triage_required=False, submitted_at=NOW - timedelta(days=9), ready_at=NOW - timedelta(days=8)),
        row("ready_for_pricing", 20, triage_required=True, cuo_decision="accepted_with_conditions", gate_result=hit,
            submitted_at=NOW - timedelta(days=18), decided_at=NOW - timedelta(days=14), ready_at=NOW - timedelta(days=14)),
    ]
    k = insights.compute(deals, flagged=1, now=NOW)
    assert (k.total, k.open, k.closed, k.through_gate, k.waiting_for_cuo, k.flagged) == (4, 2, 2, 3, 1, 1)
    assert k.triage_rate == round(2 / 3, 3)
    assert {c.criterion: c.count for c in k.criteria} == {"limit_size": 2, "new_broker": 2}  # once per deal
    assert [d.key for d in k.decisions] == ["accepted", "accepted_with_conditions", "sent_back", "rejected"]
    assert k.median_days_to_ready_without_triage == 2.0 and k.median_days_to_ready_with_triage == 6.0
    assert k.median_days_to_decision == 4.0
    assert len(k.weekly) == insights.WEEKS and sum(w.received for w in k.weekly) == 4


def test_insights_on_no_deals_are_empty_not_errors():
    k = insights.compute([], flagged=0, now=NOW)
    assert k.total == 0 and k.triage_rate is None and k.median_days_to_ready is None and not k.includes_demo


# ---------------------------------------------------------------- referral
from app.deals import referral  # noqa: E402


def priced(**kw):
    return NS(**(dict(countries=["CH"], cuo_decision="accepted", cuo_conditions=None, premium_share_eur=1e6,
                      limit_share_eur=10e6, status="referral", underwriter="uw.ch@x.com", referral_cuo=False) | kw))


def test_small_plain_deal_is_decided_by_the_underwriter():
    r = referral.evaluate(priced(), {"CH": 10e6}, RULES, 1)
    assert not r.cuo_required and r.hits == []


def test_size_country_exposure_and_triage_conditions_send_it_to_the_cuo():
    big = referral.evaluate(priced(limit_share_eur=120e6), {}, RULES, 1)
    assert [h.criterion for h in big.hits] == ["deal_limit"]
    japan = referral.evaluate(priced(countries=["JP"]), {"JP": 160e6}, RULES, 1)   # JP budget 150m
    assert [h.criterion for h in japan.hits] == ["country_exposure"] and "Japan" in japan.hits[0].detail
    swiss = referral.evaluate(priced(), {"CH": 160e6}, RULES, 1)                   # default budget 250m
    assert not swiss.cuo_required
    conditions = referral.evaluate(priced(cuo_decision="accepted_with_conditions", cuo_conditions="Max 10%"), {}, RULES, 1)
    assert conditions.cuo_required and "Max 10%" in conditions.hits[0].detail


def test_exposure_adds_up_live_limits_per_contract_country():
    def with_contracts(*contracts):
        return NS(contracts=[NS(countries=c, limit_share_eur=v) for c, v in contracts])
    deals = [with_contracts((["CH", "AT"], 5e6), (["DE"], 2e6)), with_contracts((["CH"], 7e6))]
    assert referral.exposure(deals) == {"CH": 12e6, "AT": 5e6, "DE": 2e6}


def test_who_decides_the_referral():
    assert access.decides_referral(UW_CH, priced()) and not access.decides_referral(CUO, priced())
    assert access.decides_referral(CUO, priced(referral_cuo=True)) and not access.decides_referral(UW_CH, priced(referral_cuo=True))
    assert not access.decides_referral(UW_CH2, priced())                 # a colleague doesn't decide
    assert not access.decides_referral(UW_CH, priced(status="offer"))


# ---------------------------------------------------------------- offer
from app.deals import offer  # noqa: E402


def offered(**kw):
    return NS(**(dict(status="offer", underwriter="uw.ch@x.com", countries=["CH"], fot_received_at=None, sap_registered_at=None) | kw))


def test_offer_steps_follow_the_fots():
    before, after = offered(), offered(fot_received_at="2026-09-27")
    assert access.offer_step(UW_CH, before, "quote") and access.offer_step(UW_CH, before, "fots")
    assert not access.offer_step(UW_CH, before, "write") and not access.offer_step(UW_CH, before, "fot_reprice")
    assert access.offer_step(UW_CH, after, "write") and access.offer_step(UW_CH, after, "fot_reprice")
    assert not access.offer_step(UW_CH, after, "quote")                     # the quote comes before the FOTs
    assert access.offer_step(UW_CH, offered(status="written"), "response")
    assert not access.offer_step(UW_CH2, after, "write") and not access.offer_step(ASSISTANT, after, "write")


def test_decline_at_the_offer_but_not_once_written():
    assert access.can_decline(UW_CH, offered()) and not access.can_decline(UW_CH, offered(status="written"))


def test_sap_registration_by_assistants_or_the_underwriter_once_answered():
    assert access.can_register_sap(ASSISTANT, offered(status="signed")) and access.can_register_sap(UW_CH, offered(status="not_taken_up"))
    assert not access.can_register_sap(UW_CH2, offered(status="signed"))
    assert not access.can_register_sap(ASSISTANT, offered(status="written"))
    assert not access.can_register_sap(ASSISTANT, offered(status="signed", sap_registered_at="2026-09-27"))


def layer_(n, lid):
    return NS(id=lid, layer=n, limit_amount=10e6, retention_amount=5e6, premium_amount=1e6, share_pct=10,
              quoted_share=None, fot_share=None, written_share=None, signed_share=None)


def answered(signed):
    cat = NS(cedent="C", sap_number="RV-1", structure="xl_cat", currency="EUR", countries=["CH"], commission_pct=None,
             profit_commission_pct=None, layers=[layer_(1, "a"), layer_(2, "b")])
    program = NS(name="Property", lines=["Property"], contracts=[cat])
    d = NS(number=7, cedent="C", name="P", underwriting_year=2027, inception=None, expiry=None, broker=None,
           underwriter="u", status="written", response_at=None, programs=[program], contracts=[cat], layers=cat.layers, activity=[])
    d.add_activity = lambda *a, **k: None
    offer.response(d, "u", dict(zip(["a", "b"], signed)))
    return d


def test_signed_line_or_not_taken_up():
    signed = answered([5, 0])
    assert signed.status == "signed"
    assert [(r["sap_number"], r["layer"], r["status"]) for r in offer.sap_rows(signed)] == [("RV-1", 1, "SIGNED"), ("RV-1", 2, "NTU")]
    ntu = answered([0, 0])
    assert ntu.status == "not_taken_up"
    rows = offer.sap_rows(ntu)
    assert [r["layer"] for r in rows] == [1, 2] and {r["status"] for r in rows} == {"NTU"} and rows[0]["signed_share_pct"] == 0
    assert rows[0]["program"] == "Property" and rows[0]["cedent"] == "C"
