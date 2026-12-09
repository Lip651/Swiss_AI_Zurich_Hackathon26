"""Deal AI: renewal matching and past-contract ranking, citation hygiene, the rule-based briefing, guideline parsing."""
from types import SimpleNamespace as NS

from app.config import settings
from app.deals import ai, knowledge
from app.deals.schemas import ExtractedContract, ExtractedDeal, KnowledgeSource


def test_unified_wording_uses_the_market_shorthand():
    c = knowledge.canonical
    assert c("Motor Excess of Loss") == "Motor XL"
    assert c("Aggregate Excess of Loss") == "Agg XL" and c("Agg. XOL") == "Agg XL"
    assert c("Property Surplus") == "Property Spls" and c("Casualty Quota Share") == "Casualty QS"
    assert c("Property Catastrophe Excess-of-Loss") == "Property Cat XL"
    assert c(c("Aggregate Excess of Loss")) == c("Aggregate Excess of Loss")  # idempotent
    assert knowledge._tokens("Property Catastrophe Excess of Loss 2026") == ["property", "cat", "xl"]


def test_long_and_short_forms_are_the_same_programme():
    assert knowledge.text_similarity("Motor XL", "Motor Excess of Loss Programme") == 1.0
    assert knowledge.text_similarity("Casualty QS", "Casualty Quota Share") == 1.0
    assert knowledge.text_similarity("Property Spls", "Property Surplus") == 1.0


def test_same_cedent_other_programme_is_not_a_renewal():
    assert knowledge.text_similarity("Motor XL", "Marine XL") < knowledge.NAME_MIN
    assert knowledge.text_similarity("Motor XL", "Motor Aggregate Excess of Loss") < knowledge.NAME_MIN  # Agg XL is another programme
    assert knowledge.text_similarity("Property Cat XL", "Property Risk XL") < knowledge.NAME_MIN


def test_every_embedded_text_is_in_the_unified_wording():
    surplus = NS(cedent="Lago Assicurazioni", sap_number=None, structure="surplus", currency="EUR", countries=["IT"],
                 deviations=None, unlimited_reinstatements=False,
                 layers=[NS(layer=1, limit_amount=1e6, retention_amount=0, premium_amount=1e5, share_pct=10)])
    deal = NS(number=1, cedent="Lago Assicurazioni", cedents=["Lago Assicurazioni"], name="Property Catastrophe Excess of Loss",
              underwriting_year=2027, line_of_business="Property", lines=["Property"], business_type="treaty", new_business=False,
              countries=["IT"], broker=None, programs=[NS(name="Property", lines=["Property"], contracts=[surplus])],
              premium_share_eur=1e4, limit_share_eur=1e5, gate_result=None, triage_required=None, status="setup",
              cuo_decision=None, decline_reason=None)
    assert knowledge.identity_text(deal) == "Lago Assicurazioni - Property Cat XL"
    text = knowledge.content_text(deal)
    assert "Spls" in text and "Excess of Loss" not in text and "Surplus" not in text


def test_cedent_names_tolerate_legal_suffixes_and_typos_but_not_other_companies():
    assert knowledge.cedent_similarity("Lago Assicurazioni S.p.A.", "Lago Assicurazioni") >= knowledge.CEDENT_MIN
    assert knowledge.cedent_similarity("Rheinische Mutual AG", "Rheinische Mutual") >= knowledge.CEDENT_MIN
    assert knowledge.cedent_similarity("Lago Asicurazioni", "Lago Assicurazioni") >= knowledge.CEDENT_MIN
    assert knowledge.cedent_similarity("Lone Star Mutual", "Shamrock Mutual") < knowledge.CEDENT_MIN


def test_citations_the_model_was_not_given_are_removed():
    text = "Rejected last year [D-390], see [G-cyber] and [D-999]."
    assert ai._keep_known_refs(text, {"D-390", "G-cyber"}) == "Rejected last year [D-390], see [G-cyber] and ."


def deal(**kw):
    base = dict(number=7, cedent="Lago Assicurazioni", cedents=["Lago Assicurazioni"], name="Property Cat XL", underwriting_year=2027,
                line_of_business="Property", lines=["Property"], programs=[], contracts=[],
                countries=["IT"], premium_share_eur=2e6, limit_share_eur=60e6, status="triage_required", cuo_decision=None,
                gate_result={"hits": [{"label": "Limit at our share above threshold", "detail": "EUR 60.0m", "layer": 2}]})
    return NS(**(base | kw))


def test_heuristic_briefing_uses_only_the_facts_it_has():
    previous = deal(number=3, underwriting_year=2026, status="ready_for_pricing", cuo_decision="accepted_with_conditions",
                    cuo_conditions="Max 10% on layer 2")
    guideline = KnowledgeSource(kind="guideline", ref_id="G-capacity-limits", title="Capacity limits", snippet="...")
    b = ai.heuristic_briefing(deal(), previous, [], [guideline])
    assert "Limit at our share above threshold" in b.key_risks[0]
    assert "[D-3]" in b.precedents[0] and "Max 10% on layer 2" in b.precedents[0]
    assert "[G-capacity-limits]" in b.questions[0]


def test_filled_fields_lists_only_what_was_read():
    empty = dict.fromkeys(ExtractedDeal.model_fields) | {"countries": [], "contracts": []}
    read = ExtractedDeal(**(empty | {"cedent": "Lago Assicurazioni", "countries": ["IT"], "contracts": [
        ExtractedContract(**dict.fromkeys(ExtractedContract.model_fields) | {"structure": "xl_cat"})]}))
    assert ai.filled_fields(read) == ["cedent", "countries", "contracts"]


def test_every_guideline_section_becomes_a_citable_document():
    import re
    text = (settings.kb_dir / "deals" / "guidelines.md").read_text()
    assert len(re.findall(r"^## ", text, flags=re.M)) >= 10


def test_pricing_identity_uses_the_unified_wording():
    from app.pricing.knowledge import identity_text
    p = NS(cedent="Lago Assicurazioni", programme="Property Catastrophe Excess of Loss", layer=2, structure="xl_cat",
           line_of_business="Property", countries=["IT"])
    assert identity_text(p) == "Lago Assicurazioni - Property Cat XL - layer 2 XL cat - Property - Italy"


def test_past_contracts_are_ranked_on_what_is_filled_in(monkeypatch):
    def past(number, name, cedent, structure, countries, lines, year=2026):
        contract = NS(cedent=cedent, structure=structure, countries=countries, lines=lines)
        return NS(id=number, number=number, name=name, underwriting_year=year, contracts=[contract])
    pool = [
        past(1, "Property Cat XL", "Lago Assicurazioni", "xl_cat", ["IT"], ["Property"]),              # last year's version
        past(2, "Property Cat XL", "Lago Assicurazioni", "xl_cat", ["IT"], ["Property"], year=2025),  # the year before
        past(3, "Motor XL", "Lago Assicurazioni", "xl_risk", ["IT"], ["Motor"]),                      # same cedent, other programme
        past(4, "Property Cat XL", "Alpenland Versicherung", "xl_cat", ["AT"], ["Property"]),         # same programme, other cedent
        past(5, "Marine QS", "Nordic Marine", "quota_share", ["NO"], ["Marine"]),                     # nothing in common
    ]
    monkeypatch.setattr(knowledge, "refresh_embeddings", lambda db: None)
    monkeypatch.setattr(settings, "azure_openai_embedding_deployment", None)  # no embeddings: words only
    db = NS(scalars=lambda stmt: NS(all=lambda: pool))
    admin = NS(role="admin", countries=[])
    assert knowledge.contract_candidates(db, admin, structure="xl_cat") == []  # nothing to go on yet
    found = knowledge.contract_candidates(db, admin, name="Property Cat XL", cedent="Lago Assicurazioni S.p.A.", structure="xl_cat",
                                          countries=["IT"], lines=["Property"])
    assert [d.number for d, *_ in found] == [1, 2, 4, 3]  # the newest version first; Marine QS isn't offered
    deal, contract, score, matched, same, sim = found[0]
    assert score > 0.95 and matched == ["cedent", "structure", "name", "lines", "countries"] and same and sim is None
    assert not found[2][4] and not found[3][4]  # other cedent / other programme: similar, not the same programme
    by_cedent = knowledge.contract_candidates(db, admin, cedent="Lago Assicurazioni")
    assert {d.number for d, *_ in by_cedent} == {1, 2, 3}
