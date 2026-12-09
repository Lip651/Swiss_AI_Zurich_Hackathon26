"""The deal module's AI calls. The AI reads and drafts; people and fixed rules decide.

- extract():  read a broker email / slip into the submission-setup fields (a person checks each one).
- briefing(): a one-page note for the CUO's triage discussion, grounded in the deal, the gate result,
              the previous year and similar past deals, and the guidelines. Citations it wasn't given are
              removed. Without a model, a rule-based briefing is built from the same facts.
- Copilot:    answers only from retrieved guidelines and deals the asker may see; refuses anything
              that isn't about underwriting work or this app.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from difflib import get_close_matches
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deals import access, knowledge
from app.deals.domain import COUNTRY_NAMES
from app.deals.gate import eur
from app.deals.schemas import BriefingOut, DealRules, ExtractedDeal, KnowledgeSource, TriageBriefing
from app.models import Cedent, Deal, DealPerson
from app import llm
from app.schemas import ChatTurn

_REF = re.compile(r"\[((?:D-\d+)|(?:G-[a-z0-9-]+))\]")

# ---------------------------------------------------------------- extraction

EXTRACT_PROMPT = """You read reinsurance submissions (broker emails, slips) and fill in a submission setup.
Rules:
- Only use what the text states. If something isn't stated, return null (or an empty list). Never guess.
- Amounts are full numbers in the contract currency at 100% (e.g. "EUR 25m" -> 25000000).
- "25m xs 10m": limit 25000000, retention 10000000. EPI / estimated premium income -> premium_amount.
- One entry in "contracts" per layer or section (layers of the same structure form one contract). Countries are ISO codes of the territories covered.
- name is the programme / treaty name WITHOUT the cedent (e.g. "Property Cat XL").
- new_business: false if the text says renewal, true if it says new business, else null.
- deviations: briefly quote wording that departs from standard terms (e.g. an exclusion deleted,
  extended hours clause, claims-made basis). Otherwise null.
Today is {today}. Known cedents: {cedents}. Known brokers: {brokers}."""


def extract(db: Session, text: str, rules: DealRules) -> tuple[ExtractedDeal | None, list[str]]:
    """(what the AI read, notes about adjustments). None when no model is configured."""
    cedents = db.scalars(select(Cedent.name)).all()
    brokers = rules.gate.known_brokers
    prompt = EXTRACT_PROMPT.format(today=date.today().isoformat(), cedents="; ".join(cedents), brokers="; ".join(brokers))
    result = llm.parse(prompt, text[:12000], ExtractedDeal)
    if result is None:
        return None, []
    notes: list[str] = []
    for field, known in (("cedent", cedents), ("broker", brokers)):
        value = getattr(result, field)
        if value and value not in known:
            match = get_close_matches(value, known, n=1, cutoff=0.8)
            if match:
                notes.append(f"{field.capitalize()} '{value}' matched to '{match[0]}' from the list")
                setattr(result, field, match[0])
    result.contracts = [c for c in result.contracts if c.structure]
    for i, c in enumerate(result.contracts, start=1):
        c.layer = c.layer or i
        if c.share_pct is not None and not 0 < c.share_pct <= 100:
            notes.append(f"Layer {c.layer}: share {c.share_pct}% left out (not between 0 and 100)")
            c.share_pct = None
    return result, notes


def filled_fields(extracted: ExtractedDeal) -> list[str]:
    """Fields the AI found a value for. "No" on multi-year / retro is the default, not a finding."""
    fields = [k for k, v in extracted.model_dump(exclude={"contracts"}).items()
              if v not in (None, [], "") and not (k in ("multi_year", "retro") and v is False)]
    return fields + (["contracts"] if extracted.contracts else [])


# ---------------------------------------------------------------- triage briefing

BRIEFING_PROMPT = """You prepare a one-page briefing for the CUO of a reinsurer, who will discuss a deal in triage
with its underwriter. Use ONLY the facts in DEAL, GATE, PREVIOUS YEAR, SIMILAR DEALS and GUIDELINES.
- Cite every fact from a past deal or a guideline inline as [D-123] or [G-...], using only the refs given.
- key_risks: each one tied to a fired gate criterion, a number from the deal, or a guideline.
- precedents: what was decided before (previous year, similar deals), with citations. Empty if none were given.
- questions: what the CUO may want the underwriter to clarify.
- Do NOT recommend accepting or rejecting: the CUO decides. Be concise and concrete."""


def where(hit: dict) -> str:
    """' (Alpenland Versicherung · Cat XL, layer 2)' for a hit on a contract or layer; '' for the deal as a whole."""
    bits = [x for x in (hit.get("contract"), f"layer {hit['layer']}" if hit.get("layer") else None) if x]
    return f" ({', '.join(bits)})" if bits else ""


def _facts(deal: Deal, previous: Deal | None, similar: list[tuple[Deal, float | None]], guidelines: list[KnowledgeSource]) -> str:
    hits = (deal.gate_result or {}).get("hits", [])
    gate = "\n".join("- " + h["label"] + (f" (layer {h['layer']})" if h.get("layer") else "") + f": {h['detail']}" for h in hits) or "- no criterion fired"
    parts = [f"DEAL\n{knowledge.content_text(deal)}\nQuote deadline: {deal.quote_deadline or 'none'}. Inception: {deal.inception}.",
             f"GATE\n{gate}"]
    parts.append(f"PREVIOUS YEAR\n[D-{previous.number}] {knowledge.content_text(previous)}" if previous else "PREVIOUS YEAR\n(none)")
    parts.append("SIMILAR DEALS\n" + ("\n".join(f"[D-{d.number}] {knowledge.content_text(d)}" for d, _ in similar) or "(none)"))
    parts.append("GUIDELINES\n" + ("\n".join(f"[{g.ref_id}] {g.title}: {g.snippet}" for g in guidelines) or "(none)"))
    return "\n\n".join(parts)


def _keep_known_refs(text: str, known: set[str]) -> str:
    """Remove citations the model wasn't given (it must never cite something it didn't see)."""
    return _REF.sub(lambda m: m.group(0) if m.group(1) in known else "", text).replace("  ", " ").strip()


def heuristic_briefing(deal: Deal, previous: Deal | None, similar: list[tuple[Deal, float | None]],
                       guidelines: list[KnowledgeSource]) -> TriageBriefing:
    hits = (deal.gate_result or {}).get("hits", [])
    countries = ", ".join(COUNTRY_NAMES.get(c, c) for c in deal.countries)  # type: ignore[call-overload]
    precedents = []
    if previous:
        precedents.append(f"Last year [D-{previous.number}]: {previous.status.replace('_', ' ')}"
                          + (f", CUO {previous.cuo_decision.replace('_', ' ')}" if previous.cuo_decision else "")
                          + (f" (conditions: {previous.cuo_conditions})" if previous.cuo_conditions else "") + ".")
    precedents += [f"[D-{d.number}] {d.cedent} - {d.name}: CUO {d.cuo_decision.replace('_', ' ')}." for d, _ in similar if d.cuo_decision][:3]
    return TriageBriefing(
        summary=(f"{' + '.join(deal.cedents or [deal.cedent])} - {deal.name}, underwriting year {deal.underwriting_year}, "
                 f"{' + '.join(deal.lines or []) or 'line not set'}, {len(deal.contracts)} contract(s) in {len(deal.programs)} program(s), covering "
                 f"{countries}. Premium {eur(deal.premium_share_eur)} and limit {eur(deal.limit_share_eur)} at our share. "
                 f"In triage because: {'; '.join(h['label'].lower() for h in hits) or 'no criterion recorded'}."),
        key_risks=[f"{h['label']}: {h['detail']}" for h in hits],
        precedents=precedents,
        questions=[f"How does the deal fit {g.title.lower()} [{g.ref_id}]?" for g in guidelines[:2]]
        + ([f"What changed since last year's {previous.cuo_decision.replace('_', ' ')}?"] if previous and previous.cuo_decision else []),
    )


def briefing(db: Session, deal: Deal, person: DealPerson) -> BriefingOut:
    previous = db.get(Deal, deal.renewal_of) if deal.renewal_of else None
    if previous and not access.can_see(person, previous):
        previous = None
    similar = [(d, s) for d, s in knowledge.similar_deals(db, deal, person, k=4) if not previous or d.id != previous.id][:3]
    topic = " ".join([*(deal.lines or []), *(h["label"] for h in (deal.gate_result or {}).get("hits", [])),
                      *(COUNTRY_NAMES.get(c, c) for c in deal.countries)])  # type: ignore[call-overload]
    guidelines = knowledge.search_guidelines(db, topic, k=3)
    sources = ([knowledge.deal_source(previous)] if previous else []) + [knowledge.deal_source(d, s) for d, s in similar] + guidelines
    known = {s.ref_id for s in sources}
    result: TriageBriefing | None = None
    try:
        result = llm.parse(BRIEFING_PROMPT, _facts(deal, previous, similar, guidelines), TriageBriefing)
    except Exception:
        result = None
    used = llm.model_name() if result else llm.HEURISTIC
    if result is None:
        result = heuristic_briefing(deal, previous, similar, guidelines)
    clean = TriageBriefing(
        summary=_keep_known_refs(result.summary, known),
        key_risks=[_keep_known_refs(x, known) for x in result.key_risks],
        precedents=[_keep_known_refs(x, known) for x in result.precedents],
        questions=[_keep_known_refs(x, known) for x in result.questions],
    )
    return BriefingOut(briefing=clean, sources=sources, generated_at=datetime.now(timezone.utc), generated_by=person.email, model=used)


# ---------------------------------------------------------------- Copilot

Grounding = Literal["sources", "deal", "no_knowledge", "off_topic"]

COPILOT_PROMPT = """You are the Deal Copilot inside a reinsurer's deal triage app. Users are underwriting assistants,
underwriters and the CUO.
Rules:
- Answer about past deals and underwriting rules ONLY from RETRIEVED KNOWLEDGE and the DEAL ON SCREEN. Cite each such
  fact inline as [D-123] or [G-...], using only refs that appear in RETRIEVED KNOWLEDGE.
- If nothing relevant was retrieved, say the guidelines and the deals you can see don't cover it. Never invent
  deals, numbers, decisions or rules.
- You never decide: the gate (fixed rules) decides whether triage is needed, the CUO decides the triage.
- Be concise: short paragraphs or bullets.

HOW THIS APP WORKS (may be explained without citations)
- Assistants create deals and do the submission setup; the underwriter submits it to the gate.
- The gate checks fixed criteria (size at our share in EUR, client/broker, line/territory, terms). Any hit on the deal
  or on one contract means triage with the CUO, in the underwriter's weekly 1:1 or an ad-hoc slot.
- The CUO accepts, accepts with conditions, sends back or rejects. Without triage, the underwriter completes or
  declines. Completed deals go to pricing as "Ready for pricing".
- Priority (0-1) = weighted deadline, size and client tier; it orders the CUO's queue."""

SCOPE_PROMPT = """Decide whether the user's latest message belongs in an internal reinsurance underwriting assistant.
In scope: deals, cedents, brokers, contracts, reinsurance terms, underwriting guidelines and appetite, triage, the
CUO, pricing handover, how to use the deal triage app, greetings and thanks.
Out of scope: anything else (general knowledge, weather, cooking, writing code, personal advice)."""

OFF_TOPIC_REPLY = ("I can only help with underwriting work: deals, cedents, our underwriting guidelines, triage and "
                   "how to use this app. Try asking about a deal or a guideline.")


class Scope(BaseModel):
    in_scope: bool


@dataclass
class Grounded:
    sources: list[KnowledgeSource]
    deal_context: str
    grounding: Grounding


def ground(db: Session, person: DealPerson, turns: list[ChatTurn], deal: Deal | None) -> Grounded:
    question = turns[-1].content
    previous = next((t.content for t in reversed(turns[:-1]) if t.role == "user"), "")
    query = f"{previous}\n{question}".strip() if previous and len(question.split()) <= 8 else question
    if deal:  # "which guidelines apply to this deal?" must search for what the deal is about, not for the words
        reasons = "; ".join(h["label"] for h in (deal.gate_result or {}).get("hits", []))
        query += f"\n{' '.join(deal.cedents or [])} {' '.join(deal.lines or [])} {' '.join(deal.countries or [])} {reasons}"
    sources = [s for s in knowledge.copilot_sources(db, query, person) if not deal or s.deal_id != deal.id]
    if not sources and not _in_scope(turns):
        return Grounded([], "", "off_topic")
    context = knowledge.content_text(deal) if deal else ""
    return Grounded(sources, context, "sources" if sources else "deal" if deal else "no_knowledge")


def _in_scope(turns: list[ChatTurn]) -> bool:
    try:
        verdict = llm.parse(SCOPE_PROMPT, "\n".join(f"{t.role}: {t.content}" for t in turns[-4:]), Scope)
    except Exception:
        return True
    return verdict is None or verdict.in_scope


def user_message(question: str, g: Grounded) -> str:
    knowledge_text = "\n\n".join(f"[{s.ref_id}] {s.title}\n{s.snippet}" for s in g.sources) or (
        "(nothing relevant found: say so, don't guess)")
    return f"{question}\n\nDEAL ON SCREEN\n{g.deal_context or '(none)'}\n\nRETRIEVED KNOWLEDGE\n{knowledge_text}"


def fallback_answer(g: Grounded) -> str:
    if not g.sources:
        return "No AI model is configured, and nothing in the guidelines or your deals matches this question."
    return "No AI model is configured, so here are the most relevant sources:\n" + "\n".join(f"- [{s.ref_id}] {s.title}" for s in g.sources)
