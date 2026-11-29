"""Database tables. After changing this file, create a migration:

    make migration m="describe the change"
"""

import uuid
from datetime import date, datetime, timezone
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Identity, Integer, LargeBinary, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from app.config import settings
from app.db import Base


class Ticket(Base):
    """An incoming ticket exactly as it arrived (intake values may be wrong)."""

    __tablename__ = "tickets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    number: Mapped[int] = mapped_column(Integer, Identity(), unique=True)
    source: Mapped[str] = mapped_column(String(20), index=True)  # challenge | training | manual | email

    work_type: Mapped[str | None] = mapped_column(String(40))
    request_type: Mapped[str | None] = mapped_column(String(80))
    summary: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    affected_service: Mapped[str | None] = mapped_column(String(80))
    business_entity: Mapped[str | None] = mapped_column(String(40))
    reporter: Mapped[str | None] = mapped_column(String(120))
    urgency: Mapped[str | None] = mapped_column(String(10))
    impact: Mapped[str | None] = mapped_column(String(10))
    priority: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str | None] = mapped_column(String(20))
    linked_issues: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    comments: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))  # original record, used by export

    # new | proposed | approved | edited | rejected (denormalised for queue filtering)
    triage_state: Mapped[str] = mapped_column(String(20), default="new", server_default="new", index=True)

    # Working assignment (workload-aware) + fields copied from the latest proposal for fast queue queries.
    assignee: Mapped[str | None] = mapped_column(String(120), index=True)
    ai_service: Mapped[str | None] = mapped_column(String(80))
    ai_team: Mapped[str | None] = mapped_column(String(80), index=True)
    ai_priority: Mapped[str | None] = mapped_column(String(10))
    priority_score: Mapped[float | None] = mapped_column(Float, index=True)
    confidence: Mapped[float | None] = mapped_column(Float)
    route: Mapped[str | None] = mapped_column(String(10), index=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Work lifecycle (see WORK_STATUSES in schemas): an analyst dispatches, a specialist works and closes it.
    work_status: Mapped[str] = mapped_column(String(20), default="open", server_default="open", index=True)
    resolution: Mapped[str | None] = mapped_column(String(30))  # set by the specialist when done
    resolution_comment: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[str | None] = mapped_column(String(120))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    activity: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    source_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @property
    def manual(self) -> dict[str, Any]:
        """Values confirmed by staff in the New-ticket form (stored in raw, no extra column)."""
        return dict((self.raw or {}).get("manual") or {})

    @property
    def manual_fields(self) -> list[str]:
        return list(self.manual)

    def add_activity(self, by: str, action: str, note: str | None = None) -> None:
        """Append to the activity timeline (reassigned so SQLAlchemy notices the JSONB change)."""
        entry = {"at": datetime.now(timezone.utc).isoformat(), "by": by, "action": action, "note": note}
        self.activity = [*(self.activity or []), entry]

    triage_results: Mapped[list["TriageResult"]] = relationship(
        back_populates="ticket", order_by="TriageResult.created_at.desc()", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["Review"]] = relationship(
        back_populates="ticket", order_by="Review.created_at.desc()", cascade="all, delete-orphan"
    )


class TriageResult(Base):
    """One AI proposal for a ticket. Re-running triage adds a new row."""

    __tablename__ = "triage_results"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ticket_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), index=True)

    work_type: Mapped[str] = mapped_column(String(40))
    service: Mapped[str] = mapped_column(String(80))
    team: Mapped[str] = mapped_column(String(80))
    assignee: Mapped[str | None] = mapped_column(String(120))
    urgency: Mapped[str] = mapped_column(String(10))
    impact: Mapped[str] = mapped_column(String(10))
    priority: Mapped[str] = mapped_column(String(10))
    resolution: Mapped[str] = mapped_column(String(30))
    resolution_comment: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    rationale: Mapped[str] = mapped_column(Text, default="", server_default="")
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    changed_fields: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    model: Mapped[str] = mapped_column(String(80))
    latency_ms: Mapped[int] = mapped_column(Integer)

    # Spec additions: facts -> rubric, confidence breakdown, routing, assignment.
    facts: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    priority_score: Mapped[float | None] = mapped_column(Float)
    rubric_trace: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    vote_agreement: Mapped[dict[str, float]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    confidence_detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    route: Mapped[str | None] = mapped_column(String(10))
    escalated: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assignee_suggestion: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    playbook_ref: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    ticket: Mapped[Ticket] = relationship(back_populates="triage_results")


class Review(Base):
    """An analyst decision on a proposal: approve, edit or reject."""

    __tablename__ = "reviews"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ticket_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), index=True)
    triage_result_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("triage_results.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(10))  # approve | edit | reject
    final: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    overridden_fields: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    reviewer: Mapped[str] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    review_seconds: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    ticket: Mapped[Ticket] = relationship(back_populates="reviews")


class KbDocument(Base):
    """Retrieval corpus: service cards, playbook entries, (later) historical tickets."""

    __tablename__ = "kb_documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    kind: Mapped[str] = mapped_column(String(30), index=True)  # service_card | playbook | historical_ticket
    ref_id: Mapped[str] = mapped_column(String(120), unique=True)
    title: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.embedding_dim), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(Base):
    """Roster: people, their teams, role and capacity (generated, see kb/roster.yaml)."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(120), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    # admin | analyst (team lead: dispatches and checks) | specialist (does the work)
    role: Mapped[str] = mapped_column(String(10), default="specialist", server_default="specialist")
    teams: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    capacity: Mapped[int] = mapped_column(Integer, default=8, server_default="8")


class Message(Base):
    """Team channels and direct messages (spec: People & teams, escalations).

    channel: "team:<Team name>" for a department channel, "dm:<email_a>|<email_b>" (sorted) for a
    direct conversation. kind: message | system | escalation | handoff.
    """

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    channel: Mapped[str] = mapped_column(String(300), index=True)
    sender: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(20), default="message", server_default="message")
    ticket_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tickets.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


# ================================================================ reinsurance deal triage (app/deals)


class DealPerson(Base):
    """Deal roster: assistants, underwriters (with their country offices), the CUO, the admin (kb/deals/people.yaml)."""

    __tablename__ = "deal_people"

    email: Mapped[str] = mapped_column(String(120), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(12))  # assistant | underwriter | cuo | admin
    countries: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    # Underwriters: their weekly 1:1 with the CUO (0 = Monday; "HH:MM" in settings.deals_timezone)
    meeting_weekday: Mapped[int | None] = mapped_column(Integer)
    meeting_time: Mapped[str | None] = mapped_column(String(5))
    # Actuaries: exactly one is the pricing lead at a time (any actuary can step in; the admin can revoke)
    is_pricing_lead: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    capacity: Mapped[int] = mapped_column(Integer, default=6, server_default="6")  # open pricings an actuary can carry


class Cedent(Base):
    """Cedent master list with client tier and watch-list flag (kb/deals/cedents.yaml). Not on it = new cedent."""

    __tablename__ = "cedents"

    name: Mapped[str] = mapped_column(String(160), primary_key=True)
    country: Mapped[str] = mapped_column(String(2))
    tier: Mapped[str] = mapped_column(String(10), default="standard", server_default="standard")  # key | standard | other
    watch_list: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))


class DealRuleSet(Base):
    """The admin-editable gate / priority / FX rules: a single row, versioned on every change."""

    __tablename__ = "deal_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    rules: Mapped[dict[str, Any]] = mapped_column(JSONB)
    updated_by: Mapped[str | None] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Deal(Base):
    """A reinsurance deal (the equivalent of a ticket). Contains one or more contracts."""

    __tablename__ = "deals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    number: Mapped[int] = mapped_column(Integer, Identity(), unique=True)
    source: Mapped[str] = mapped_column(String(10), default="manual", server_default="manual", index=True)  # manual | demo

    # Submission setup
    name: Mapped[str] = mapped_column(Text)
    cedent: Mapped[str] = mapped_column(String(160), index=True)
    broker: Mapped[str | None] = mapped_column(String(160))
    countries: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    underwriting_year: Mapped[int | None] = mapped_column(Integer)
    inception: Mapped[date | None] = mapped_column(Date)
    expiry: Mapped[date | None] = mapped_column(Date)
    quote_deadline: Mapped[date | None] = mapped_column(Date)
    pricing_due_date: Mapped[date | None] = mapped_column(Date)  # when the underwriter needs the pricing (before the quote deadline)
    multi_year: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    line_of_business: Mapped[str | None] = mapped_column(String(40))
    business_type: Mapped[str] = mapped_column(String(12), default="treaty", server_default="treaty")
    new_business: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    retro: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    submission_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    renewal_of: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id", ondelete="SET NULL"))

    # Workflow
    status: Mapped[str] = mapped_column(String(24), default="received", server_default="received", index=True)
    underwriter: Mapped[str | None] = mapped_column(String(120), index=True)
    created_by: Mapped[str] = mapped_column(String(120))
    gate_result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # the last GateResult
    triage_required: Mapped[bool | None] = mapped_column(Boolean)
    cuo_decision: Mapped[str | None] = mapped_column(String(30))
    cuo_conditions: Mapped[str | None] = mapped_column(Text)
    cuo_notes: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[str | None] = mapped_column(String(120))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decline_reason: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # An ad-hoc triage slot booked by the CUO (else the deal waits for the underwriter's weekly 1:1)
    adhoc_meeting_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    adhoc_booked_by: Mapped[str | None] = mapped_column(String(120))

    # Referral (app/deals/referral.py): after every pricing is completed
    referral_result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    referral_cuo: Mapped[bool | None] = mapped_column(Boolean)
    referral_voluntary: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    referral_decision: Mapped[str | None] = mapped_column(String(12))
    referral_decided_by: Mapped[str | None] = mapped_column(String(120))
    referral_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    referral_notes: Mapped[str | None] = mapped_column(Text)
    referral_round: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    # Offer (app/deals/offer.py)
    quoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    quote_note: Mapped[str | None] = mapped_column(Text)
    fot_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fot_note: Mapped[str | None] = mapped_column(Text)
    offer_deadline: Mapped[date | None] = mapped_column(Date)  # respond-by date of the FOTs (replaces the quote deadline)
    fot_repricing_referral: Mapped[bool | None] = mapped_column(Boolean)  # a repricing per FOTs: referral again afterwards?
    written_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    write_note: Mapped[str | None] = mapped_column(Text)
    response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sap_exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sap_registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sap_registered_by: Mapped[str | None] = mapped_column(String(120))

    # AI (app/deals/knowledge.py, app/deals/ai.py). Embeddings are deferred: list queries never load them.
    identity_embedding: Mapped[list[float] | None] = deferred(mapped_column(Vector(settings.embedding_dim), nullable=True))  # cedent + name
    content_embedding: Mapped[list[float] | None] = deferred(mapped_column(Vector(settings.embedding_dim), nullable=True))   # the whole deal
    embedded_hash: Mapped[str | None] = mapped_column(String(64))  # hash of the embedded texts: re-embed only on change
    briefing: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # the last triage briefing (TriageBriefing)
    briefing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    briefing_model: Mapped[str | None] = mapped_column(String(80))

    # Priority (0-1), recomputed on every change and once a day (the deadline factor moves with time)
    priority_score: Mapped[float | None] = mapped_column(Float, index=True)
    priority_factors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    priority_on: Mapped[date | None] = mapped_column(Date)

    activity: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    contracts: Mapped[list["DealContract"]] = relationship(
        back_populates="deal", order_by="DealContract.layer", cascade="all, delete-orphan")
    files: Mapped[list["DealFile"]] = relationship(
        back_populates="deal", order_by="DealFile.created_at", cascade="all, delete-orphan")

    def add_activity(self, by: str, action: str, note: str | None = None) -> None:
        entry = {"at": datetime.now(timezone.utc).isoformat(), "by": by, "action": action, "note": note}
        self.activity = [*(self.activity or []), entry]

    @property
    def premium_share_eur(self) -> float:
        return round(sum(c.premium_share_eur for c in self.contracts), 2)

    @property
    def limit_share_eur(self) -> float:
        return round(sum(c.limit_share_eur for c in self.contracts), 2)

    @property
    def contract_count(self) -> int:
        return len(self.contracts)


class DealContract(Base):
    """One contract (layer / section) of a deal. Amounts are 100% in the contract currency."""

    __tablename__ = "deal_contracts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    layer: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    structure: Mapped[str] = mapped_column(String(20))
    limit_amount: Mapped[float] = mapped_column(Float)
    retention_amount: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    premium_amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(3))
    share_pct: Mapped[float] = mapped_column(Float)
    commission_pct: Mapped[float | None] = mapped_column(Float)
    profit_commission_pct: Mapped[float | None] = mapped_column(Float)
    unlimited_reinstatements: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    deviations: Mapped[str | None] = mapped_column(Text)
    # Offer (app/deals/offer.py): our share at each step, in %
    quoted_share: Mapped[float | None] = mapped_column(Float)
    fot_share: Mapped[float | None] = mapped_column(Float)      # offered to us in the firm order terms
    written_share: Mapped[float | None] = mapped_column(Float)
    signed_share: Mapped[float | None] = mapped_column(Float)   # 0 = not taken up
    # Lines of business this contract covers (a multi-line contract lists several); empty = the deal's line
    lines: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    # At our share in EUR, stored with the FX rate in force when the contract was saved.
    limit_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    premium_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default="0")

    deal: Mapped[Deal] = relationship(back_populates="contracts")


class DealFile(Base):
    """Cedent data attached to a deal (triangles, historical losses, exposures, slip). None is compulsory."""

    __tablename__ = "deal_files"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120))
    size: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = deferred(mapped_column(LargeBinary))
    uploaded_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    deal: Mapped[Deal] = relationship(back_populates="files")


class DealGuideline(Base):
    """One section of the underwriting guidelines (kb/deals/guidelines.md), searchable by the deal Copilot.

    Kept apart from kb_documents so deal knowledge never shows up in the IT service-desk Copilot."""

    __tablename__ = "deal_guidelines"

    ref_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.embedding_dim), nullable=True)


# ================================================================ pricing (app/pricing)


class Pricing(Base):
    """The pricing of one contract. Archive rows (source="archive") are pricings from before the app,
    with no deal attached: the snapshot fields describe what was priced, and their timestamps are the
    history behind experience, continuity and complexity."""

    __tablename__ = "pricings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    number: Mapped[int] = mapped_column(Integer, Identity(), unique=True)
    source: Mapped[str] = mapped_column(String(10), default="live", server_default="live", index=True)  # live | demo | archive
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    # The contract this pricing was created from. What it covers is its scope (PricingScope): a merge
    # can add contracts of the same deal, a split creates several pricings for the same contract(s).
    contract_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deal_contracts.id", ondelete="CASCADE"), index=True)
    part: Mapped[str | None] = mapped_column(String(80))  # name of a split part, e.g. "Motor TPL"
    previous_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pricings.id", ondelete="SET NULL"))  # same contract, earlier year
    also_previous: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))  # more earlier pricings (merged in)
    previous_match: Mapped[str | None] = mapped_column(String(10))  # renewal | name | embedding | manual
    previous_similarity: Mapped[float | None] = mapped_column(Float)
    # Contract identity in the unified wording (app/pricing/knowledge.py); deferred: list queries never load it
    embedding: Mapped[list[float] | None] = deferred(mapped_column(Vector(settings.embedding_dim), nullable=True))
    embedded_hash: Mapped[str | None] = mapped_column(String(64))

    # Snapshot of what is priced (kept for archive rows; copied from the deal for live ones)
    cedent: Mapped[str] = mapped_column(String(160), index=True)
    programme: Mapped[str] = mapped_column(Text)
    line_of_business: Mapped[str | None] = mapped_column(String(40), index=True)  # the main line
    lines: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))  # every line in the scope
    countries: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    cedent_country: Mapped[str | None] = mapped_column(String(2), index=True)
    structure: Mapped[str] = mapped_column(String(20))
    layer: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    underwriting_year: Mapped[int | None] = mapped_column(Integer)
    new_business: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    premium_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    limit_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    underwriter: Mapped[str | None] = mapped_column(String(120), index=True)

    # Assignment and the loop (see app/pricing/domain.py)
    status: Mapped[str] = mapped_column(String(12), default="to_assign", server_default="to_assign", index=True)
    # Repricing (asked at referral): the same people redo it once the lead confirms it with a boost
    round: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    boost: Mapped[str | None] = mapped_column(String(8))  # urgent | normal | low (set by the lead for a repricing)
    repricing_reason: Mapped[str | None] = mapped_column(Text)
    rounds: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))  # earlier rounds
    suggested_type: Mapped[str | None] = mapped_column(String(14))
    pricing_type: Mapped[str | None] = mapped_column(String(14))
    first_actuary: Mapped[str | None] = mapped_column(String(120), index=True)
    reviewer: Mapped[str | None] = mapped_column(String(120), index=True)
    first_status: Mapped[str] = mapped_column(String(16), default="not_started", server_default="not_started")
    review_status: Mapped[str | None] = mapped_column(String(10))
    assigned_by: Mapped[str | None] = mapped_column(String(120))
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    handed_over_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Dates and priority
    due_date: Mapped[date | None] = mapped_column(Date)       # pricing due date (from the deal; the lead may change it)
    quote_deadline: Mapped[date | None] = mapped_column(Date)
    priority_score: Mapped[float | None] = mapped_column(Float, index=True)
    priority_factors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    priority_on: Mapped[date | None] = mapped_column(Date)

    activity: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def add_activity(self, by: str, action: str, note: str | None = None) -> None:
        entry = {"at": datetime.now(timezone.utc).isoformat(), "by": by, "action": action, "note": note}
        self.activity = [*(self.activity or []), entry]

    scope: Mapped[list["PricingScope"]] = relationship(back_populates="pricing", cascade="all, delete-orphan")


class PricingScope(Base):
    """What a pricing covers: one row per contract. Bundled pricings have several rows; the parts of a
    split contract each have a row for the same contract."""

    __tablename__ = "pricing_scope"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    pricing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pricings.id", ondelete="CASCADE"), index=True)
    contract_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deal_contracts.id", ondelete="CASCADE"), index=True)

    pricing: Mapped[Pricing] = relationship(back_populates="scope")
    contract: Mapped[DealContract] = relationship()

    @property
    def layer(self) -> int:
        return self.contract.layer

    @property
    def structure(self) -> str:
        return self.contract.structure

    @property
    def lines(self) -> list[str]:
        return list(self.contract.lines or []) or ([self.pricing.line_of_business] if self.pricing.line_of_business else [])


class DealChatMessage(Base):
    """The small chat of one contract of a deal (all layers of a structure), between the underwriter and the actuaries."""

    __tablename__ = "deal_chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    structure: Mapped[str] = mapped_column(String(20))  # the contract: all layers of this structure
    author: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Notification(Base):
    """In-app inbox of the deal module (e.g. "pricing handed over to you", "pricing ready")."""

    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    recipient: Mapped[str] = mapped_column(String(120), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    link: Mapped[str | None] = mapped_column(String(200))  # app path, e.g. /deals/pricing/<id>
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"))
    pricing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pricings.id", ondelete="CASCADE"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
