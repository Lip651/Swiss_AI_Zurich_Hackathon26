from datetime import date
from types import SimpleNamespace as NS

import yaml

from app.config import settings
from app.deals.schemas import PricingRules, PriorityRules
from app.pricing import access, priority
from app.pricing.domain import is_completed, minus_working_days, needs_reviewer, overall_status, step_allowed, suggested_type


# ---------------------------------------------------------------- the loop


def test_only_roll_forwards_skip_the_reviewer():
    assert not needs_reviewer("roll_forward")
    assert all(needs_reviewer(t) for t in ("standard", "in_depth", "summer_study"))


def test_type_suggestion_rules():
    assert suggested_type(new_business=True) == "in_depth"
    assert suggested_type(new_business=False) == "standard"


def test_roll_forward_goes_straight_from_preparation_to_done():
    assert step_allowed("done", "roll_forward", "in_preparation", None)
    assert not step_allowed("hand_over", "roll_forward", "in_preparation", None)
    assert is_completed("roll_forward", "done", None)


def test_reviewed_pricing_needs_a_hand_over_and_both_done_in_any_order():
    assert not step_allowed("done", "standard", "in_preparation", "waiting")       # hand over first
    assert step_allowed("hand_over", "standard", "in_preparation", "waiting")
    assert not step_allowed("review_done", "standard", "in_preparation", "waiting")  # reviewer waits for the hand-over
    assert step_allowed("review_done", "standard", "handed_over", "in_review")     # the hand-over starts the review
    assert not is_completed("standard", "handed_over", "done")                    # the first actuary hasn't agreed yet
    assert not is_completed("standard", "done", "in_review")                      # the reviewer hasn't agreed yet
    assert is_completed("standard", "done", "done")
    assert step_allowed("done", "standard", "handed_over", "in_review")            # first actuary may agree before the reviewer


def test_overall_status_follows_the_two_actuaries():
    assert overall_status(False, None, "not_started", None) == "to_assign"
    assert overall_status(True, "standard", "not_started", "waiting") == "assigned"
    assert overall_status(True, "standard", "handed_over", "in_review") == "in_progress"
    assert overall_status(True, "standard", "done", "done") == "completed"


def test_default_due_date_counts_working_days():
    assert minus_working_days(date(2026, 10, 14), 5) == date(2026, 10, 7)    # Wed -> previous Wed
    assert minus_working_days(date(2026, 10, 12), 1) == date(2026, 10, 9)    # Mon -> Fri


# ---------------------------------------------------------------- who may do what

LEAD = NS(email="lead@x", role="actuary", countries=[], is_pricing_lead=True)
FIRST = NS(email="first@x", role="actuary", countries=[], is_pricing_lead=False)
REVIEWER = NS(email="rev@x", role="actuary", countries=[], is_pricing_lead=False)
UW = NS(email="uw@x", role="underwriter", countries=["CH"], is_pricing_lead=False)
UW_US = NS(email="us@x", role="underwriter", countries=["US"], is_pricing_lead=False)


def pricing(**kw):
    base = dict(status="in_progress", pricing_type="standard", first_actuary="first@x", reviewer="rev@x",
                first_status="in_preparation", review_status="waiting", underwriter="uw@x", countries=["CH"])
    return NS(**(base | kw))


def test_only_the_lead_or_admin_assigns():
    assert access.can_assign(LEAD, pricing(status="to_assign"))
    assert not access.can_assign(FIRST, pricing(status="to_assign"))
    assert access.can_assign(NS(email="a@x", role="admin", countries=[], is_pricing_lead=False), pricing())
    assert not access.can_assign(LEAD, pricing(status="completed"))


def test_each_actuary_takes_only_their_own_steps():
    assert access.can_step(FIRST, pricing(), "hand_over")
    assert not access.can_step(REVIEWER, pricing(), "hand_over")
    assert not access.can_step(FIRST, pricing(first_status="handed_over", review_status="in_review"), "review_done")
    assert access.can_step(REVIEWER, pricing(first_status="handed_over", review_status="in_review"), "review_done")
    assert not access.can_step(LEAD, pricing(), "start")  # the lead doesn't price for others


def test_due_date_by_lead_or_the_deals_underwriter_and_visibility():
    assert access.can_set_due(UW, pricing()) and access.can_set_due(LEAD, pricing())
    assert not access.can_set_due(FIRST, pricing())
    assert access.can_see(FIRST, pricing(countries=["US"]))       # actuaries see every pricing
    assert access.can_see(UW, pricing()) and not access.can_see(UW_US, pricing())


# ---------------------------------------------------------------- priority


def score(**kw):
    args = dict(due_date=None, quote_deadline=None, premium_share_eur=0.0, limit_share_eur=0.0, tier=None, expected_hours=None,
                expected_basis="", rules=PricingRules(), deal_rules=PriorityRules(), today=date(2026, 9, 27))
    return priority.compute(**(args | kw))


def test_due_date_weighs_more_than_the_quote_deadline():
    soon = date(2026, 9, 30)
    assert score(due_date=soon)[0] > score(quote_deadline=soon)[0]


def test_a_contract_that_took_long_before_ranks_higher():
    assert score(expected_hours=40)[0] > score(expected_hours=2)[0]
    _, factors = score(expected_hours=60, expected_basis="Took 2.5 days")
    complexity = next(f for f in factors if f.factor == "complexity")
    assert complexity.score == 1.0 and complexity.value == "Took 2.5 days"


def test_demo_roster_is_the_small_team_with_one_starting_lead():
    people = yaml.safe_load((settings.kb_dir / "deals" / "people.yaml").read_text())
    roles = [p["role"] for p in people]
    assert {r: roles.count(r) for r in set(roles)} == {"actuary": 2, "underwriter": 2, "cuo": 1, "assistant": 1, "admin": 1}
    assert sum(1 for p in people if p.get("pricing_lead")) == 1


def test_every_cedent_country_has_an_underwriter():
    people = yaml.safe_load((settings.kb_dir / "deals" / "people.yaml").read_text())
    covered = {c for p in people if p["role"] == "underwriter" for c in p["countries"]}
    cedents = yaml.safe_load((settings.kb_dir / "deals" / "cedents.yaml").read_text())
    assert {c["country"] for c in cedents} <= covered


# ---------------------------------------------------------------- assignment suggestions
from app.pricing.assignment import ActuaryStats, rank  # noqa: E402


def stats(email, **kw):
    return ActuaryStats(**({"email": email, "name": email, "capacity": 6} | kw))


def test_experience_with_line_and_country_ranks_first():
    ranked = rank([stats("novice"), stats("expert", line=10, country=6)], "first", PricingRules(), "Motor", "France")
    assert [c.email for c in ranked] == ["expert", "novice"]
    assert "10 Motor pricings in 3 years" in ranked[0].reasons[0] and "6 for France cedents" in ranked[0].reasons[1]


def test_continuity_uses_the_same_role_last_time():
    a, b = stats("a", last_role="first"), stats("b", last_role="reviewer")
    first = {c.email: c.continuity for c in rank([a, b], "first", PricingRules(), "Motor", "France")}
    review = {c.email: c.continuity for c in rank([a, b], "reviewer", PricingRules(), "Motor", "France")}
    assert first == {"a": 1.0, "b": 0.5} and review == {"a": 0.5, "b": 1.0}


def test_a_full_actuary_loses_to_an_equally_experienced_free_one():
    busy, free = stats("busy", line=5, country=5, open_first=6), stats("free", line=5, country=5)
    ranked = rank([busy, free], "first", PricingRules(), "Motor", "France")
    assert ranked[0].email == "free" and ranked[1].at_capacity and ranked[1].load == 1.0


# ---------------------------------------------------------------- dashboard
from datetime import datetime, timedelta, timezone  # noqa: E402

from app.pricing import insights  # noqa: E402

NOW = datetime(2026, 9, 27, 12, tzinfo=timezone.utc)


def pr(**kw):
    base = dict(source="demo", status="completed", pricing_type="standard", first_status="done", review_status="done",
                due_date=None, underwriting_year=2026, assigned_at=None, first_started_at=None, handed_over_at=None,
                first_done_at=None, completed_at=None)
    return NS(**(base | kw))


def test_on_time_means_completed_by_the_pricing_due_date():
    start = NOW - timedelta(days=20)
    on = pr(due_date=date(2026, 9, 20), assigned_at=start, first_started_at=start, handed_over_at=start + timedelta(days=4),
            completed_at=NOW - timedelta(days=10))
    late = pr(due_date=date(2026, 9, 10), assigned_at=start, first_started_at=start, first_done_at=start + timedelta(days=5),
              pricing_type="roll_forward", review_status=None, completed_at=NOW - timedelta(days=10))
    archive = pr(source="archive", completed_at=NOW - timedelta(days=5))            # no due date: not judged
    reviewing = pr(status="in_progress", first_status="handed_over", review_status="in_review", due_date=date(2026, 9, 1))
    k = insights.compute([on, late, archive, reviewing], workload=[], now=NOW)
    assert (k.on_time, k.late, k.on_time_rate) == (1, 1, 0.5)
    assert (k.open_total, k.overdue, k.in_review) == (1, 1, 1)
    assert k.median_hours_to_complete == 240.0
    standard = next(t for t in k.by_type if t.pricing_type == "standard")
    assert standard.median_first_hours == 96.0 and standard.median_review_hours == 144.0
    assert len(k.monthly) == insights.MONTHS and k.monthly[-1].month == "2026-09" and k.monthly[-1].completed == 2


def test_empty_dashboard_has_no_errors():
    k = insights.compute([], workload=[], now=NOW)
    assert k.open_total == 0 and k.on_time_rate is None and not k.includes_demo


def test_durations_are_in_hours_and_read_naturally():
    from app.pricing.service import fmt_hours
    assert fmt_hours(1.5) == "1.5 hours" and fmt_hours(36) == "1.5 days"


# ---------------------------------------------------------------- scope: bundles and splits
from app.pricing.access import can_reshape  # noqa: E402
from app.pricing.service import scope_label  # noqa: E402


def item(layers=(1,), structure="xl_cat", lines=("Property",)):
    """One contract in a pricing's scope, with its layers."""
    layers = [layers] if isinstance(layers, int) else list(layers)
    return NS(layer=min(layers), layers=layers, structure=structure, lines=list(lines))


def scoped(*items, part=None):
    return NS(scope=list(items), part=part, layer=items[0].layer if items else 1, structure="xl_cat")


def test_scope_labels_say_what_is_priced():
    assert scope_label(scoped(item(1))) == "Cat XL · layer 1"
    assert scope_label(scoped(item(1, "quota_share", ("Property", "Casualty", "Motor")))) == "QS · layer 1 · Property + Casualty + Motor"
    assert scope_label(scoped(item((2, 1, 3)))) == "Cat XL · layers 1-3"  # the layers of a contract, priced together
    assert scope_label(scoped(item(1, "quota_share"), item((1, 2)))) == "QS + Cat XL (bundle)"
    assert scope_label(scoped(item((1, 2), "xl_per_risk", ("Motor",)), part="Motor TPL")) == "Motor TPL (part of Risk XL · layers 1-2)"


def test_layers_labels():
    from app.pricing.service import layers_label
    assert layers_label([2, 1, 3]) == "layers 1-3"
    assert layers_label([1, 3]) == "layers 1 + 3"
    assert layers_label([1]) == "layer 1"


def test_saving_programs_keeps_rows_by_id_and_refreshes_the_summaries():
    import uuid

    from app.deals.schemas import ContractIn, DealRules, LayerIn, ProgramIn
    from app.deals.service import programs_in, set_programs
    from app.models import Deal

    def cat(cedent, countries, *shares):
        return ContractIn(cedent=cedent, structure="xl_cat", currency="EUR", countries=countries,
                          layers=[LayerIn(layer=i, limit_amount=10e6, premium_amount=1e6, share_pct=s) for i, s in enumerate(shares, 1)])
    deal = Deal(name="Group programme")
    set_programs(deal, [ProgramIn(name="Property", lines=["Property", "Engineering"], contracts=[cat("A", ["CH"], 10, 5)]),
                        ProgramIn(name="Motor", lines=["Motor"], contracts=[cat("B", ["AT", "CH"], 20)])], DealRules())
    assert (deal.cedent, deal.cedents, deal.countries) == ("A", ["A", "B"], ["CH", "AT"])
    assert (deal.line_of_business, deal.lines) == ("Property", ["Property", "Engineering", "Motor"])
    assert [x.premium_share_eur for x in deal.layers] == [1e5, 5e4, 2e5] and deal.premium_share_eur == 3.5e5
    # save again with the ids: the same rows are updated (their pricings, chat and offer shares stay)
    for p in deal.programs:
        p.id = uuid.uuid4()
        for c in p.contracts:
            c.id = uuid.uuid4()
            for x in c.layers:
                x.id = uuid.uuid4()
    kept = deal.programs[0].contracts[0]
    again = programs_in(deal)
    again[0].contracts[0].layers[1].share_pct = 7.5
    again[1].contracts.append(again[0].contracts.pop())  # the contract moves to the Motor program
    set_programs(deal, again, DealRules())
    assert deal.programs[0].contracts == [] and kept in deal.programs[1].contracts
    assert kept.layers[1].share_pct == 7.5


def test_only_the_first_actuary_reshapes_and_only_before_the_hand_over():
    assert can_reshape(FIRST, pricing(first_status="not_started", status="assigned"))
    assert can_reshape(FIRST, pricing(first_status="in_preparation"))
    assert not can_reshape(FIRST, pricing(first_status="handed_over"))
    assert not can_reshape(REVIEWER, pricing(first_status="in_preparation"))
    assert not can_reshape(LEAD, pricing(first_status="in_preparation"))
    assert not can_reshape(FIRST, pricing(status="to_assign", first_status="not_started"))


def test_a_repricing_waits_for_the_lead_and_the_boost_moves_it():
    assert not access.can_step(FIRST, pricing(status="repricing", first_status="not_started"), "start")
    assert access.can_reprioritise(LEAD, pricing(status="repricing")) and not access.can_reprioritise(FIRST, pricing(status="repricing"))
    base = score(due_date=date(2026, 10, 10))[0]
    urgent, factors = score(due_date=date(2026, 10, 10), boost="urgent")
    assert urgent == round(base + 0.25, 3) and factors[-1].factor == "boost"
    assert score(due_date=date(2026, 10, 10), boost="low")[0] < base
