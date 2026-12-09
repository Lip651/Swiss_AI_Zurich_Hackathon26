"""Deal knowledge for the AI features: embeddings, renewal matching, similar deals, Copilot retrieval.

- Every deal has two embeddings: its identity ("cedent - deal name", for renewal matching) and its
  content (the whole deal as text, for similar deals and the Copilot). They are refreshed lazily:
  before any AI lookup, deals whose text changed since they were embedded are re-embedded.
- Every text is put in one unified wording first (canonical(): "Excess of Loss" -> "XL", "Aggregate
  Excess of Loss" -> "Agg XL", "Surplus" -> "Spls", "Quota Share" -> "QS"), for word comparisons and
  embeddings alike.
- Renewal matching is decided by cedent + deal name (compared as words); the identity embedding adds a
  small weight (see the measurements below).
- Every lookup only returns deals the viewer may see (app/deals/access.py).
"""

import hashlib
import re
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.deals import access
from app.deals.domain import CLOSED, COUNTRY_NAMES, STRUCTURE_LABELS
from app.deals.gate import eur
from app.deals.schemas import KnowledgeSource
from app.dbtypes import json_has_any
from app.models import Deal, DealContract, DealGuideline, DealPerson, DealProgram
from app import llm

WITH_PROGRAMS = selectinload(Deal.programs).selectinload(DealProgram.contracts).selectinload(DealContract.layers)

SIMILAR_MIN = 0.55      # content similarity floor for "similar deals"
GUIDELINE_MIN = 0.30    # a guideline section must be at least this close to the question
DEAL_MIN = 0.35         # a deal must be at least this close to a Copilot question
_WORDS = re.compile(r"[a-z0-9&]+")
_DEAL_REF = re.compile(r"(?:#|\bD-?)(\d{1,6})\b", re.I)


# ---------------------------------------------------------------- unified wording
#
# One normalisation for every comparison: before texts are compared word by word OR embedded, the long
# forms become the market shorthand, so "Motor Excess of Loss" and "Motor XL" are the same text for both.
# Longest phrases first ("Aggregate Excess of Loss" must become "Agg XL", not "Aggregate XL").

CANONICAL: list[tuple[re.Pattern[str], str]] = [(re.compile(p, re.I), short) for p, short in (
    (r"\b(?:aggregate|agg\.?)[\s-]+(?:excess[\s-]+of[\s-]+loss|xol|x/l|xl)\b", "Agg XL"),
    (r"\bexcess[\s-]+of[\s-]+loss\b", "XL"),
    (r"\b(?:xol|x/l)(?=\W|$)", "XL"),
    (r"\bquota[\s-]+share\b", "QS"),
    (r"\bsurplus\b", "Spls"),
    (r"\bcatastrophe\b", "Cat"),
    (r"\bstop[\s-]+loss\b", "SL"),
)]


def canonical(text: str) -> str:
    """'Property Catastrophe Excess of Loss' -> 'Property Cat XL'; 'Aggregate Excess of Loss' -> 'Agg XL';
    'Surplus' -> 'Spls'; 'Quota Share' -> 'QS'. Idempotent. Used before every comparison and embedding."""
    for pattern, short in CANONICAL:
        text = pattern.sub(short, text)
    return text


def embed(texts: list[str]) -> list[list[float]] | None:
    """Embed in the unified wording (the only way this module calls the embedding model)."""
    return llm.embed([canonical(t) for t in texts])


# ---------------------------------------------------------------- texts and embeddings


def identity_text(deal: Deal) -> str:
    return canonical(f"{' + '.join(deal.cedents or [deal.cedent])} - {deal.name}")


def _contract_text(c) -> str:
    layers = ", ".join(
        f"layer {x.layer} {c.currency} {x.limit_amount / 1e6:,.1f}m xs {x.retention_amount / 1e6:,.1f}m, "
        f"premium {c.currency} {x.premium_amount / 1e6:,.2f}m, our share {x.share_pct:g}%" for x in c.layers) or "no layers"
    countries = ", ".join(COUNTRY_NAMES.get(code, code) for code in c.countries or [])  # type: ignore[call-overload]
    return (f"{c.cedent} {STRUCTURE_LABELS.get(c.structure, c.structure)}"  # type: ignore[call-overload]
            + (f" (SAP {c.sap_number})" if c.sap_number else "") + f" covering {countries or '?'}: {layers}"
            + (f", deviation: {c.deviations}" if c.deviations else "")
            + (", unlimited reinstatements" if c.unlimited_reinstatements else ""))


def content_text(deal: Deal) -> str:
    """The deal as the AI sees it: facts only, one paragraph."""
    countries = ", ".join(COUNTRY_NAMES.get(c, c) for c in deal.countries or [])  # type: ignore[call-overload]
    programs = " | ".join(
        f"program {p.name} ({' + '.join(p.lines or []) or '?'}): " + ("; ".join(_contract_text(c) for c in p.contracts) or "no contracts")
        for p in deal.programs
    ) or "no programs entered"
    hits = [h["label"] for h in (deal.gate_result or {}).get("hits", [])]
    gate = ("not through the gate yet" if deal.triage_required is None
            else f"triage required ({'; '.join(hits)})" if deal.triage_required else "triage not required")
    parts = [
        f"Deal D-{deal.number}: {' + '.join(deal.cedents or [deal.cedent])} - {deal.name}, underwriting year {deal.underwriting_year or '?'}.",
        f"Lines: {' + '.join(deal.lines or []) or '?'}, {deal.business_type}, {'new business' if deal.new_business else 'renewal'}.",
        f"Countries: {countries or '?'}. Broker: {deal.broker or 'direct'}.",
        f"Programs: {programs}. Total at our share: premium {eur(deal.premium_share_eur)}, limit {eur(deal.limit_share_eur)}.",
        f"Gate: {gate}. Status: {deal.status.replace('_', ' ')}.",
    ]
    if deal.cuo_decision:
        parts.append(f"CUO decision: {deal.cuo_decision.replace('_', ' ')}."
                     + (f" Conditions: {deal.cuo_conditions.rstrip('.')}." if deal.cuo_conditions else "")
                     + (f" Notes: {deal.cuo_notes.rstrip('.')}." if deal.cuo_notes else ""))
    if deal.decline_reason:
        parts.append(f"Declined: {deal.decline_reason.rstrip('.')}.")
    return canonical(" ".join(parts))


def _hash(deal: Deal) -> str:
    return hashlib.sha256(f"{identity_text(deal)}\n{content_text(deal)}".encode()).hexdigest()


def is_stale(deal: Deal) -> bool:
    """Embedded, but its text changed since (re-embedded on the next AI lookup)."""
    return deal.embedded_hash is not None and _hash(deal) != deal.embedded_hash


def refresh_embeddings(db: Session) -> int:
    """Re-embed deals whose text changed since they were last embedded (one batched call). Returns how many."""
    if not settings.embeddings_configured:
        return 0
    deals = db.scalars(select(Deal).options(WITH_PROGRAMS)).all()
    stale = [(d, h) for d in deals if (h := _hash(d)) != d.embedded_hash]
    if not stale:
        return 0
    try:
        vectors = embed([t for d, _ in stale for t in (identity_text(d), content_text(d))]) or []
    except Exception:
        return 0  # the AI features degrade to text matching; saving deals never depends on this
    for i, (deal, digest) in enumerate(stale[: len(vectors) // 2]):
        deal.identity_embedding, deal.content_embedding, deal.embedded_hash = vectors[2 * i], vectors[2 * i + 1], digest
    db.commit()
    return len(vectors) // 2


def sync_guidelines(db: Session, force: bool = False) -> int:
    """Load kb/deals/guidelines.md: one document per '## ' section, embedded when changed
    (force: re-embed every section, e.g. after the unified wording changed)."""
    text = (settings.kb_dir / "deals" / "guidelines.md").read_text()
    sections = re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, flags=re.M | re.S)
    existing = {g.ref_id: g for g in db.scalars(select(DealGuideline))}
    wanted: dict[str, DealGuideline] = {}
    for title, body in sections:
        ref = "G-" + "-".join(_WORDS.findall(title.lower().replace("&", "and")))[:60]
        row = existing.get(ref) or DealGuideline(ref_id=ref)
        content = " ".join(body.split())
        if row.title != title.strip() or row.content != content:
            row.title, row.content, row.embedding = title.strip(), content, None
        db.add(row)
        wanted[ref] = row
    for ref, row in existing.items():
        if ref not in wanted:
            db.delete(row)
    missing = [r for r in wanted.values() if r.embedding is None or force]
    if missing and settings.embeddings_configured:
        try:
            for row, vector in zip(missing, embed([f"{r.title}. {r.content}" for r in missing]) or []):
                row.embedding = vector
        except Exception:
            pass
    db.commit()
    return len(wanted)


# ---------------------------------------------------------------- renewal matching
#
# Both comparisons use the unified wording (canonical() above). Measured with text-embedding-3-small on
# "cedent - deal name": before unifying, "Motor XL" was closer to "Marine XL" (0.60) than to "Motor Excess
# of Loss" (0.53); after unifying those two are identical (1.00). But embeddings still overlap between
# the same programme renamed (0.90) and another programme of the same cedent (0.86-0.95; "Motor XL" vs
# "Motor Agg XL" is 0.95), while the word comparison separates them (1.00 vs at most 0.67). So the
# words decide and the embedding similarity is shown and adds 10% to the score.

NOISE = {"programme", "program", "treaty", "the", "reinsurance", "renewal",
         "ag", "se", "sa", "plc", "ltd", "inc", "gmbh", "co", "company", "group"}
CEDENT_MIN = 0.85  # same cedent (allows "Rheinische Mutual AG" vs "Rheinische Mutual")
NAME_MIN = 0.75    # nearly the same programme words ("Motor XL" vs "Motor Agg XL" (0.67) or "Marine XL" (0.33) don't pass)


def _tokens(text: str) -> list[str]:
    """'Property Catastrophe Excess of Loss 2026' -> ['property', 'cat', 'xl']: unified wording, years and noise dropped."""
    words = _WORDS.findall(canonical(text).lower().replace("&", " and "))
    return [w for w in words if w not in NOISE and not re.fullmatch(r"(19|20)\d\d", w)]


def text_similarity(a: str, b: str) -> float:
    """Word overlap (Jaccard) after normalising; near-identical spellings (typos) also count."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    sa, sb = set(ta), set(tb)
    jaccard = len(sa & sb) / len(sa | sb)
    spelling = SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio()
    return max(jaccard, spelling if spelling >= 0.9 else 0.0)


def cedent_similarity(a: str, b: str) -> float:
    ta, tb = set(_tokens(a)), set(_tokens(b))
    if ta and tb and (ta <= tb or tb <= ta):
        return max(0.95, text_similarity(a, b))  # one name contains the other
    return text_similarity(a, b)


def visible(stmt, person: DealPerson):
    if access.sees_everything(person):
        return stmt
    return stmt.where(json_has_any(Deal.countries, person.countries or ["--"]))


CANDIDATE_WEIGHTS = {"cedent": 0.35, "structure": 0.2, "name": 0.2, "lines": 0.15, "countries": 0.1}
CANDIDATE_MIN = 0.4  # a past contract below this isn't offered


def _overlap(a, b) -> float:
    sa, sb = set(a or []), set(b or [])
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def contract_candidates(db: Session, person: DealPerson, *, name: str = "", cedent: str = "", structure: str | None = None,
                        countries: list[str] | None = None, lines: list[str] | None = None, exclude: str | None = None,
                        k: int = 6) -> list[tuple[Deal, DealContract, float, list[str], bool, float | None]]:
    """Past contracts closest to the contract being set up, the best one per deal:
    (deal, contract, score, what matched, same programme, embedding similarity).

    Scored on what is filled in so far: cedent 35%, structure 20%, deal name 20%, lines 15%, countries 10%,
    re-weighted over the filled-in parts. The embedding of 'cedent - deal name' (the "RAG" part) adds 10%
    when configured: it breaks ties but can't create a match on its own. "Same programme" is the old renewal
    test: the same cedent and nearly the same deal name, most likely last year's version."""
    name, cedent = name.strip(), cedent.strip()
    asked = {"cedent": bool(cedent), "structure": bool(structure), "name": bool(name), "lines": bool(lines), "countries": bool(countries)}
    if not (asked["cedent"] or asked["name"]):
        return []
    total = sum(w for key, w in CANDIDATE_WEIGHTS.items() if asked[key])
    refresh_embeddings(db)
    stmt = visible(select(Deal).options(WITH_PROGRAMS), person)
    if exclude:
        stmt = stmt.where(Deal.id != exclude, (Deal.renewal_of != exclude) | Deal.renewal_of.is_(None))
    pool = db.scalars(stmt).all()
    semantic: dict = {}
    if settings.embeddings_configured:
        try:
            vectors = embed([f"{cedent} - {name}".strip(" -")])
        except Exception:
            vectors = None
        if vectors:
            rows = db.execute(visible(select(Deal.id, 1 - Deal.identity_embedding.cosine_distance(vectors[0]))
                                      .where(Deal.identity_embedding.is_not(None)), person))
            semantic = {deal_id: float(sim) for deal_id, sim in rows}
    best: dict = {}
    for deal in pool:
        by_name = text_similarity(name, deal.name) if name else 0.0
        sim = semantic.get(deal.id)
        for contract in deal.contracts:
            parts = {
                "cedent": cedent_similarity(cedent, contract.cedent) if cedent else 0.0,
                "structure": float(contract.structure == structure),
                "name": by_name,
                "lines": _overlap(lines, contract.lines),
                "countries": _overlap(countries, contract.countries),
            }
            words = sum(CANDIDATE_WEIGHTS[key] * parts[key] for key in parts if asked[key]) / total
            score = words if sim is None else 0.9 * words + 0.1 * sim
            if score < CANDIDATE_MIN or (deal.id in best and best[deal.id][2] >= score):
                continue
            matched = [key for key, ok in (("cedent", parts["cedent"] >= CEDENT_MIN), ("structure", parts["structure"] == 1),
                                           ("name", by_name >= NAME_MIN), ("lines", parts["lines"] > 0),
                                           ("countries", parts["countries"] > 0)) if asked[key] and ok]
            same = parts["cedent"] >= CEDENT_MIN and by_name >= NAME_MIN
            best[deal.id] = (deal, contract, round(score, 3), matched, same, None if sim is None else round(sim, 3))
    ranked = sorted(best.values(), key=lambda s: (s[2], s[0].underwriting_year or 0), reverse=True)
    return ranked[:k]


# ---------------------------------------------------------------- similar deals


def similar_deals(db: Session, deal: Deal, person: DealPerson, k: int = 5) -> list[tuple[Deal, float | None]]:
    """Past deals with an outcome (ready for pricing, declined, rejected), closest first.
    Without embeddings: same line, cedent, country."""
    refresh_embeddings(db)
    base = visible(select(Deal).where(Deal.id != deal.id, Deal.status.in_(CLOSED)), person)
    vector = db.scalar(select(Deal.content_embedding).where(Deal.id == deal.id))
    if vector is not None:
        distance = Deal.content_embedding.cosine_distance(vector)
        rows = db.execute(base.add_columns(1 - distance).where(Deal.content_embedding.is_not(None))
                          .order_by(distance).limit(k * 2)).all()
        return [(d, round(float(sim), 3)) for d, sim in rows if sim >= SIMILAR_MIN][:k]
    pool = db.scalars(base).all()

    def overlap(other: Deal) -> float:
        return (0.5 * bool(set(other.lines or []) & set(deal.lines or [])) + 0.3 * bool(set(other.cedents or []) & set(deal.cedents or []))
                + 0.2 * bool(set(other.countries or []) & set(deal.countries or [])))
    ranked = sorted((d for d in pool if overlap(d) >= 0.5), key=overlap, reverse=True)
    return [(d, None) for d in ranked[:k]]


def deal_source(deal: Deal, similarity: float | None = None) -> KnowledgeSource:
    return KnowledgeSource(kind="deal", ref_id=f"D-{deal.number}", title=f"{' + '.join(deal.cedents or [deal.cedent])} - {deal.name} (UWY {deal.underwriting_year})",
                           snippet=content_text(deal)[:600], similarity=similarity, deal_id=deal.id)


def guideline_source(row: DealGuideline, similarity: float | None = None) -> KnowledgeSource:
    return KnowledgeSource(kind="guideline", ref_id=row.ref_id, title=row.title, snippet=row.content[:600], similarity=similarity)


def search_guidelines(db: Session, query: str, k: int = 3, vector: list[float] | None = None) -> list[KnowledgeSource]:
    if vector is None and settings.embeddings_configured:
        try:
            vector = (embed([query]) or [None])[0]
        except Exception:
            vector = None
    if vector is None:  # keyword fallback: sections sharing the most words with the query
        words = set(_WORDS.findall(canonical(query).lower())) - {"the", "a", "of", "and", "to", "in", "is", "for", "on", "we", "our"}
        rows = db.scalars(select(DealGuideline)).all()
        ranked = sorted(rows, key=lambda r: -len(words & set(_WORDS.findall(canonical(f"{r.title} {r.content}").lower()))))
        return [guideline_source(r) for r in ranked[:k] if words & set(_WORDS.findall(canonical(f"{r.title} {r.content}").lower()))]
    distance = DealGuideline.embedding.cosine_distance(vector)
    rows = db.execute(select(DealGuideline, 1 - distance).where(DealGuideline.embedding.is_not(None)).order_by(distance).limit(k)).all()
    return [guideline_source(r, round(float(sim), 3)) for r, sim in rows if sim >= GUIDELINE_MIN]


def copilot_sources(db: Session, query: str, person: DealPerson, k: int = 6) -> list[KnowledgeSource]:
    """Guideline sections and deals (only those the person may see) relevant to a Copilot question.

    Deals named in the question ('#123', 'D-123', or a cedent by name) are always included."""
    refresh_embeddings(db)
    vector = None
    if settings.embeddings_configured:
        try:
            vector = (embed([query]) or [None])[0]
        except Exception:
            vector = None
    sources = search_guidelines(db, query, k=3, vector=vector)
    named: list[Deal] = []
    numbers = [int(n) for n in _DEAL_REF.findall(query)]
    if numbers:
        named += db.scalars(visible(select(Deal).where(Deal.number.in_(numbers)), person)).all()
    lowered = " ".join(_WORDS.findall(query.lower()))
    for cedent_name in db.scalars(select(DealContract.cedent).distinct()).all():
        # The full name, or its first two words ("Great Lakes"): one word alone is too often plain English.
        words = _WORDS.findall(cedent_name.lower())
        if " ".join(words) in lowered or (len(words) > 1 and " ".join(words[:2]) in lowered):
            with_cedent = select(DealProgram.deal_id).join(DealContract).where(DealContract.cedent == cedent_name)
            named += db.scalars(visible(select(Deal).where(Deal.id.in_(with_cedent)), person)
                                .order_by(Deal.underwriting_year.desc()).limit(4)).all()
    seen: set = set()
    for deal in named:
        if deal.id not in seen:
            seen.add(deal.id)
            sources.append(deal_source(deal))
    if vector is not None and len(seen) < 4:
        distance = Deal.content_embedding.cosine_distance(vector)
        rows = db.execute(visible(select(Deal, 1 - distance).where(Deal.content_embedding.is_not(None)), person)
                          .order_by(distance).limit(4)).all()
        for deal, sim in rows:
            if sim >= DEAL_MIN and deal.id not in seen:
                seen.add(deal.id)
                sources.append(deal_source(deal, round(float(sim), 3)))
    return sources[:k + len(named)]


def embed_all(db: Session) -> tuple[int, int]:
    """Startup / seed: every guideline section (a dozen short texts, so always re-embedded in the current
    unified wording) and every deal whose text changed."""
    return sync_guidelines(db, force=True), refresh_embeddings(db)

