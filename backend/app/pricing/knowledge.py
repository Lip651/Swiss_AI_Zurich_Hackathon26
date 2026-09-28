"""Finding a contract's earlier pricing by meaning, for contracts the renewal link and the name miss
(e.g. a renamed programme).

Measured with text-embedding-3-small on contract identities in the unified wording
("cedent - programme - layer n structure - line - countries"): the same contract renamed scores
0.89-1.00, but another programme of the same cedent and structure also reaches 0.87-0.92 (Motor XL vs
Marine XL 0.92). Those always differed in line of business, so structured fields filter first (same
cedent, layer, structure and line, an earlier year) and the embedding only ranks what is left, above
a floor. The lead sees how each match was found and can change it.
"""

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.deals.domain import COUNTRY_NAMES, STRUCTURE_LABELS
from app.deals.knowledge import canonical, cedent_similarity, embed, text_similarity
from app.models import Pricing

EMBEDDING_MIN = 0.85   # below this, not the same contract even after the structured filters


def identity_text(p: Pricing) -> str:
    countries = ", ".join(COUNTRY_NAMES.get(c, c) for c in p.countries or [])  # type: ignore[call-overload]
    structure = STRUCTURE_LABELS.get(p.structure, p.structure)  # type: ignore[call-overload]
    return canonical(f"{p.cedent} - {p.programme} - layer {p.layer} {structure} - {p.line_of_business or ''} - {countries}")


def _hash(p: Pricing) -> str:
    return hashlib.sha256(identity_text(p).encode()).hexdigest()


def refresh_embeddings(db: Session) -> int:
    """Embed pricings whose identity changed (one batched call). Never blocks the pricing workflow."""
    if not settings.embeddings_configured:
        return 0
    stale = [(p, h) for p in db.scalars(select(Pricing)) if (h := _hash(p)) != p.embedded_hash]
    if not stale:
        return 0
    try:
        vectors = embed([identity_text(p) for p, _ in stale]) or []
    except Exception:
        return 0
    for (p, digest), vector in zip(stale, vectors):
        p.embedding, p.embedded_hash = vector, digest
    db.flush()
    return len(vectors)


def _same_contract_filter(p: Pricing, others: list[Pricing]) -> list[Pricing]:
    return [o for o in others if o.id != p.id and o.layer == p.layer and o.structure == p.structure
            and o.line_of_business == p.line_of_business and (o.underwriting_year or 0) < (p.underwriting_year or 9999)
            and cedent_similarity(p.cedent, o.cedent) >= 0.85]


def candidates(db: Session, p: Pricing, k: int = 5) -> list[tuple[Pricing, float | None, bool]]:
    """Earlier pricings that could be the same contract: (pricing, embedding similarity, same name), best first."""
    refresh_embeddings(db)
    pool = _same_contract_filter(p, list(db.scalars(select(Pricing).where(Pricing.layer == p.layer, Pricing.structure == p.structure))))
    # Only the latest pricing of each chain: linking it brings its earlier years along.
    superseded = {o.previous_id for o in pool if o.previous_id}
    pool = [o for o in pool if o.id not in superseded]
    if not pool:
        return []
    sims: dict = {}
    vector = db.scalar(select(Pricing.embedding).where(Pricing.id == p.id))
    if vector is not None:
        rows = db.execute(select(Pricing.id, 1 - Pricing.embedding.cosine_distance(vector))
                          .where(Pricing.id.in_([o.id for o in pool]), Pricing.embedding.is_not(None)))
        sims = {pid: round(float(s), 3) for pid, s in rows}
    ranked = sorted(pool, key=lambda o: (sims.get(o.id, 0.0), o.underwriting_year or 0), reverse=True)
    return [(o, sims.get(o.id), text_similarity(p.programme, o.programme) >= 0.75) for o in ranked[:k]]


def best_by_embedding(db: Session, p: Pricing) -> tuple[Pricing, float] | None:
    """The latest earlier pricing of the same contract found by meaning (after the structured filters)."""
    found = [(o, s) for o, s, _ in candidates(db, p, k=10) if s is not None and s >= EMBEDDING_MIN]
    if not found:
        return None
    best_sim = max(s for _, s in found)
    close = [(o, s) for o, s in found if s >= best_sim - 0.02]  # near-ties: prefer the latest year
    return max(close, key=lambda t: t[0].underwriting_year or 0)
