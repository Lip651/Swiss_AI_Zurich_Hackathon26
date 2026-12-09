"""Database tables (Azure SQL). After changing this file, regenerate the SQL database project:

    make sql-project

Deletes: SQL Server refuses foreign keys that give a table two cascade paths, or that cascade to their
own table. Only deleting a deal cascades in the database (to its programs, their contracts and layers,
files, chat, notifications, pricings and their scope); everything else is done by app/cascade.py.
"""

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Identity, Integer, LargeBinary, Unicode, UnicodeText, func, text
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from app.config import settings
from app.db import Base
from app.dbtypes import Vector


# ================================================================ reinsurance deal triage (app/deals)


class DealPerson(Base):
    """Deal roster: assistants, underwriters (with their country offices), the CUO, the admin (kb/deals/people.yaml)."""

    __tablename__ = "deal_people"

    email: Mapped[str] = mapped_column(Unicode(120), primary_key=True)
    name: Mapped[str] = mapped_column(Unicode(120))
    role: Mapped[str] = mapped_column(Unicode(12))  # assistant | underwriter | cuo | admin
    countries: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    # Underwriters: their weekly 1:1 with the CUO (0 = Monday; "HH:MM" in settings.deals_timezone)
    meeting_weekday: Mapped[int | None] = mapped_column(Integer)
    meeting_time: Mapped[str | None] = mapped_column(Unicode(5))
    # Actuaries: exactly one is the pricing lead at a time (any actuary can step in; the admin can revoke)
    is_pricing_lead: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))


class Cedent(Base):
    """Cedent master list with client tier and watch-list flag (kb/deals/cedents.yaml). Not on it = new cedent."""

    __tablename__ = "cedents"

    name: Mapped[str] = mapped_column(Unicode(160), primary_key=True)
    country: Mapped[str] = mapped_column(Unicode(2))
    tier: Mapped[str] = mapped_column(Unicode(10), default="standard", server_default="standard")  # key | standard | other
    watch_list: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))


class DealRuleSet(Base):
    """The admin-editable gate / priority / FX rules: a single row, versioned on every change."""

    __tablename__ = "deal_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    rules: Mapped[dict[str, Any]] = mapped_column(JSON)
    updated_by: Mapped[str | None] = mapped_column(Unicode(120))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset(), onupdate=func.sysdatetimeoffset())


class Deal(Base):
    """A reinsurance deal: the contracts the underwriter treats as one for the underwriting decision.

    Deal -> programs (common exposure, one or more lines of business) -> contracts (one cedent, one
    structure, its countries, its SAP number) -> layers. Cedents, countries and lines on the deal are
    summaries of its contracts and programs, refreshed on every save (service.set_programs).
    """

    __tablename__ = "deals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    number: Mapped[int] = mapped_column(Integer, Identity(), unique=True)
    source: Mapped[str] = mapped_column(Unicode(10), default="manual", server_default="manual", index=True)  # manual | demo

    # Submission setup
    name: Mapped[str] = mapped_column(UnicodeText)
    broker: Mapped[str | None] = mapped_column(Unicode(160))
    underwriting_year: Mapped[int | None] = mapped_column(Integer)
    inception: Mapped[date | None] = mapped_column(Date)
    expiry: Mapped[date | None] = mapped_column(Date)
    quote_deadline: Mapped[date | None] = mapped_column(Date)
    pricing_due_date: Mapped[date | None] = mapped_column(Date)  # when the underwriter needs the pricing (before the quote deadline)
    multi_year: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    # Summaries of the programs and contracts (kept for lists, search and visibility)
    cedent: Mapped[str] = mapped_column(Unicode(160), default="", server_default="", index=True)  # the first contract's cedent
    cedents: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))      # every contract's cedent
    countries: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))   # every contract's countries
    line_of_business: Mapped[str | None] = mapped_column(Unicode(40))                               # the first program's first line
    lines: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))       # every program's lines
    business_type: Mapped[str] = mapped_column(Unicode(12), default="treaty", server_default="treaty")
    new_business: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"))
    retro: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    submission_text: Mapped[str] = mapped_column(UnicodeText, default="", server_default="")
    renewal_of: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id"))  # NO ACTION: SQL Server allows no self-referencing SET NULL

    # Workflow
    status: Mapped[str] = mapped_column(Unicode(24), default="received", server_default="received", index=True)
    underwriter: Mapped[str | None] = mapped_column(Unicode(120), index=True)
    created_by: Mapped[str] = mapped_column(Unicode(120))
    gate_result: Mapped[dict[str, Any] | None] = mapped_column(JSON)  # the last GateResult
    triage_required: Mapped[bool | None] = mapped_column(Boolean)
    cuo_decision: Mapped[str | None] = mapped_column(Unicode(30))
    cuo_conditions: Mapped[str | None] = mapped_column(UnicodeText)
    cuo_notes: Mapped[str | None] = mapped_column(UnicodeText)
    decided_by: Mapped[str | None] = mapped_column(Unicode(120))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decline_reason: Mapped[str | None] = mapped_column(UnicodeText)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # An ad-hoc triage slot booked by the CUO (else the deal waits for the underwriter's weekly 1:1)
    adhoc_meeting_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    adhoc_booked_by: Mapped[str | None] = mapped_column(Unicode(120))

    # Referral (app/deals/referral.py): after every pricing is completed
    referral_result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    referral_cuo: Mapped[bool | None] = mapped_column(Boolean)
    referral_voluntary: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    referral_decision: Mapped[str | None] = mapped_column(Unicode(12))
    referral_decided_by: Mapped[str | None] = mapped_column(Unicode(120))
    referral_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    referral_notes: Mapped[str | None] = mapped_column(UnicodeText)
    referral_round: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))

    # Offer (app/deals/offer.py)
    quoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    quote_note: Mapped[str | None] = mapped_column(UnicodeText)
    fot_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fot_note: Mapped[str | None] = mapped_column(UnicodeText)
    offer_deadline: Mapped[date | None] = mapped_column(Date)  # respond-by date of the FOTs (replaces the quote deadline)
    fot_repricing_referral: Mapped[bool | None] = mapped_column(Boolean)  # a repricing per FOTs: referral again afterwards?
    written_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    write_note: Mapped[str | None] = mapped_column(UnicodeText)
    response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sap_exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sap_registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sap_registered_by: Mapped[str | None] = mapped_column(Unicode(120))

    # AI (app/deals/knowledge.py, app/deals/ai.py). Embeddings are deferred: list queries never load them.
    identity_embedding: Mapped[list[float] | None] = deferred(mapped_column(Vector(settings.embedding_dim), nullable=True))  # cedent + name
    content_embedding: Mapped[list[float] | None] = deferred(mapped_column(Vector(settings.embedding_dim), nullable=True))   # the whole deal
    embedded_hash: Mapped[str | None] = mapped_column(Unicode(64))  # hash of the embedded texts: re-embed only on change
    briefing: Mapped[dict[str, Any] | None] = mapped_column(JSON)  # the last triage briefing (TriageBriefing)
    briefing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    briefing_model: Mapped[str | None] = mapped_column(Unicode(80))

    # Priority (0-1), recomputed on every change and once a day (the deadline factor moves with time)
    priority_score: Mapped[float | None] = mapped_column(Float, index=True)
    priority_factors: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    priority_on: Mapped[date | None] = mapped_column(Date)

    activity: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset(), onupdate=func.sysdatetimeoffset())

    programs: Mapped[list["DealProgram"]] = relationship(
        back_populates="deal", order_by="DealProgram.position", cascade="all, delete-orphan")
    files: Mapped[list["DealFile"]] = relationship(
        back_populates="deal", order_by="DealFile.created_at", cascade="all, delete-orphan")

    def add_activity(self, by: str, action: str, note: str | None = None) -> None:
        entry = {"at": datetime.now(timezone.utc).isoformat(), "by": by, "action": action, "note": note}
        self.activity = [*(self.activity or []), entry]

    @property
    def contracts(self) -> list["DealContract"]:
        """Every contract of every program, in program order."""
        return [c for p in self.programs for c in p.contracts]

    @property
    def layers(self) -> list["DealLayer"]:
        return [layer for c in self.contracts for layer in c.layers]

    @property
    def premium_share_eur(self) -> float:
        return round(sum(c.premium_share_eur for c in self.contracts), 2)

    @property
    def limit_share_eur(self) -> float:
        return round(sum(c.limit_share_eur for c in self.contracts), 2)

    @property
    def contract_count(self) -> int:
        return len(self.contracts)

    @property
    def program_count(self) -> int:
        return len(self.programs)

    @property
    def sap_numbers(self) -> list[str]:
        return [c.sap_number for c in self.contracts if c.sap_number]


class DealProgram(Base):
    """Contracts (or parts of them) with a common exposure, typically the same line(s) of business."""

    __tablename__ = "deal_programs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    name: Mapped[str] = mapped_column(Unicode(160))
    lines: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))  # one or more lines of business

    deal: Mapped[Deal] = relationship(back_populates="programs")
    contracts: Mapped[list["DealContract"]] = relationship(
        back_populates="program", order_by="DealContract.position", cascade="all, delete-orphan")


class DealContract(Base):
    """A reinsurance contract: the legal agreement with one cedent. One structure, one currency, its own
    terms, the countries it is exposed to, its SAP number, and one or more layers."""

    __tablename__ = "deal_contracts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deal_programs.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    cedent: Mapped[str] = mapped_column(Unicode(160), index=True)
    sap_number: Mapped[str | None] = mapped_column(Unicode(40), index=True)  # known for renewals; required for SAP registration
    structure: Mapped[str] = mapped_column(Unicode(20))
    currency: Mapped[str] = mapped_column(Unicode(3))
    countries: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))  # usually the underwriter's country
    commission_pct: Mapped[float | None] = mapped_column(Float)
    profit_commission_pct: Mapped[float | None] = mapped_column(Float)
    unlimited_reinstatements: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    deviations: Mapped[str | None] = mapped_column(UnicodeText)

    program: Mapped[DealProgram] = relationship(back_populates="contracts")
    layers: Mapped[list["DealLayer"]] = relationship(
        back_populates="contract", order_by="DealLayer.layer", cascade="all, delete-orphan")

    @property
    def deal_id(self) -> uuid.UUID:
        return self.program.deal_id

    @property
    def lines(self) -> list[str]:
        return list(self.program.lines or [])

    @property
    def layer(self) -> int:
        """The lowest layer (contracts are listed and ordered by it)."""
        return min((x.layer for x in self.layers), default=1)

    @property
    def premium_share_eur(self) -> float:
        return round(sum(x.premium_share_eur for x in self.layers), 2)

    @property
    def limit_share_eur(self) -> float:
        return round(sum(x.limit_share_eur for x in self.layers), 2)


class DealLayer(Base):
    """One layer (or section) of a contract. Amounts are 100% in the contract currency."""

    __tablename__ = "deal_layers"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    contract_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deal_contracts.id", ondelete="CASCADE"), index=True)
    layer: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    limit_amount: Mapped[float] = mapped_column(Float)
    retention_amount: Mapped[float] = mapped_column(Float, default=0, server_default=text("0"))
    premium_amount: Mapped[float] = mapped_column(Float)
    share_pct: Mapped[float] = mapped_column(Float)
    # Offer (app/deals/offer.py): our share at each step, in %
    quoted_share: Mapped[float | None] = mapped_column(Float)
    fot_share: Mapped[float | None] = mapped_column(Float)      # offered to us in the firm order terms
    written_share: Mapped[float | None] = mapped_column(Float)
    signed_share: Mapped[float | None] = mapped_column(Float)   # 0 = not taken up
    # At our share in EUR, stored with the FX rate in force when the contract was saved.
    limit_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default=text("0"))
    premium_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default=text("0"))

    contract: Mapped[DealContract] = relationship(back_populates="layers")

    # The contract's terms, read through the layer (the gate and the offer go layer by layer)
    @property
    def structure(self) -> str:
        return self.contract.structure

    @property
    def currency(self) -> str:
        return self.contract.currency

    @property
    def cedent(self) -> str:
        return self.contract.cedent


class DealFile(Base):
    """Cedent data attached to a deal (triangles, historical losses, exposures, slip). None is compulsory."""

    __tablename__ = "deal_files"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(Unicode(255))
    content_type: Mapped[str] = mapped_column(Unicode(120))
    size: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(Unicode(20))
    data: Mapped[bytes] = deferred(mapped_column(LargeBinary))
    uploaded_by: Mapped[str] = mapped_column(Unicode(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset())

    deal: Mapped[Deal] = relationship(back_populates="files")


class DealGuideline(Base):
    """One section of the underwriting guidelines (kb/deals/guidelines.md), searchable by the deal Copilot."""

    __tablename__ = "deal_guidelines"

    ref_id: Mapped[str] = mapped_column(Unicode(80), primary_key=True)
    title: Mapped[str] = mapped_column(UnicodeText)
    content: Mapped[str] = mapped_column(UnicodeText)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.embedding_dim), nullable=True)


# ================================================================ pricing (app/pricing)


class Pricing(Base):
    """The pricing of one contract. Archive rows (source="archive") are pricings from before the app,
    with no deal attached: the snapshot fields describe what was priced, and their timestamps are the
    history behind experience, continuity and complexity."""

    __tablename__ = "pricings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    number: Mapped[int] = mapped_column(Integer, Identity(), unique=True)
    source: Mapped[str] = mapped_column(Unicode(10), default="live", server_default="live", index=True)  # live | demo | archive
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    # The contract this pricing was created from. What it covers is its scope (PricingScope): a merge
    # can add contracts of the same deal, a split creates several pricings for the same contract(s).
    contract_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deal_contracts.id"), index=True)
    part: Mapped[str | None] = mapped_column(Unicode(80))  # name of a split part, e.g. "Motor TPL"
    previous_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pricings.id"))  # same contract, earlier year
    also_previous: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))  # more earlier pricings (merged in)
    previous_match: Mapped[str | None] = mapped_column(Unicode(10))  # renewal | name | embedding | manual
    previous_similarity: Mapped[float | None] = mapped_column(Float)
    # Contract identity in the unified wording (app/pricing/knowledge.py); deferred: list queries never load it
    embedding: Mapped[list[float] | None] = deferred(mapped_column(Vector(settings.embedding_dim), nullable=True))
    embedded_hash: Mapped[str | None] = mapped_column(Unicode(64))

    # Snapshot of what is priced (kept for archive rows; copied from the deal for live ones)
    cedent: Mapped[str] = mapped_column(Unicode(160), index=True)
    programme: Mapped[str] = mapped_column(UnicodeText)
    line_of_business: Mapped[str | None] = mapped_column(Unicode(40), index=True)  # the main line
    lines: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))  # every line in the scope
    countries: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    cedent_country: Mapped[str | None] = mapped_column(Unicode(2), index=True)
    structure: Mapped[str] = mapped_column(Unicode(20))
    layer: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    underwriting_year: Mapped[int | None] = mapped_column(Integer)
    new_business: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    premium_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default=text("0"))
    limit_share_eur: Mapped[float] = mapped_column(Float, default=0, server_default=text("0"))
    underwriter: Mapped[str | None] = mapped_column(Unicode(120), index=True)

    # Assignment and the loop (see app/pricing/domain.py)
    status: Mapped[str] = mapped_column(Unicode(12), default="to_assign", server_default="to_assign", index=True)
    # Repricing (asked at referral): the same people redo it once the lead confirms it with a boost
    round: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    boost: Mapped[str | None] = mapped_column(Unicode(8))  # urgent | normal | low (set by the lead for a repricing)
    repricing_reason: Mapped[str | None] = mapped_column(UnicodeText)
    rounds: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, server_default=text("'[]'"))  # earlier rounds
    suggested_type: Mapped[str | None] = mapped_column(Unicode(14))
    pricing_type: Mapped[str | None] = mapped_column(Unicode(14))
    first_actuary: Mapped[str | None] = mapped_column(Unicode(120), index=True)
    reviewer: Mapped[str | None] = mapped_column(Unicode(120), index=True)
    first_status: Mapped[str] = mapped_column(Unicode(16), default="not_started", server_default="not_started")
    review_status: Mapped[str | None] = mapped_column(Unicode(10))
    assigned_by: Mapped[str | None] = mapped_column(Unicode(120))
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
    priority_factors: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    priority_on: Mapped[date | None] = mapped_column(Date)

    activity: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset(), onupdate=func.sysdatetimeoffset())

    def add_activity(self, by: str, action: str, note: str | None = None) -> None:
        entry = {"at": datetime.now(timezone.utc).isoformat(), "by": by, "action": action, "note": note}
        self.activity = [*(self.activity or []), entry]

    scope: Mapped[list["PricingScope"]] = relationship(back_populates="pricing", cascade="all, delete-orphan")


class PricingScope(Base):
    """What a pricing covers: one row per contract. Bundled pricings have several rows; the parts of a
    split contract each have a row for the same contract."""

    __tablename__ = "pricing_scope"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    pricing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pricings.id", ondelete="CASCADE"), index=True)
    contract_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deal_contracts.id"), index=True)

    pricing: Mapped[Pricing] = relationship(back_populates="scope")
    contract: Mapped[DealContract] = relationship()

    @property
    def layer(self) -> int:
        return self.contract.layer

    @property
    def layers(self) -> list[int]:
        return [x.layer for x in self.contract.layers]

    @property
    def structure(self) -> str:
        return self.contract.structure

    @property
    def cedent(self) -> str:
        return self.contract.cedent

    @property
    def program(self) -> str:
        return self.contract.program.name

    @property
    def lines(self) -> list[str]:
        return self.contract.lines or ([self.pricing.line_of_business] if self.pricing.line_of_business else [])


class DealChatMessage(Base):
    """The small chat of one contract of a deal, between the underwriter and the actuaries."""

    __tablename__ = "deal_chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), index=True)
    contract_id: Mapped[uuid.UUID] = mapped_column(index=True)  # no foreign key: the deal cascades the chat
    author: Mapped[str] = mapped_column(Unicode(120))
    body: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset())


class Notification(Base):
    """In-app inbox of the deal module (e.g. "pricing handed over to you", "pricing ready")."""

    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    recipient: Mapped[str] = mapped_column(Unicode(120), index=True)
    kind: Mapped[str] = mapped_column(Unicode(30))
    title: Mapped[str] = mapped_column(UnicodeText)
    body: Mapped[str] = mapped_column(UnicodeText, default="", server_default="")
    link: Mapped[str | None] = mapped_column(Unicode(200))  # app path, e.g. /deals/pricing/<id>
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"))
    pricing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pricings.id"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset(), index=True)


# ================================================================ messages (app/deals/messaging.py)


class DealMessage(Base):
    """Team channels and direct messages, optionally about a deal (escalations always are).

    channel: "office:<CC>" (a country office), "team:pricing", "team:underwriting" (everyone), or
    "dm:<email_a>|<email_b>" (sorted). kind: message | escalation."""

    __tablename__ = "deal_messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("NEWID()"))
    channel: Mapped[str] = mapped_column(Unicode(300), index=True)
    sender: Mapped[str] = mapped_column(Unicode(120))
    body: Mapped[str] = mapped_column(UnicodeText)
    kind: Mapped[str] = mapped_column(Unicode(20), default="message", server_default="message")
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset(), index=True)


class MessageRead(Base):
    """Up to when a person has read a channel (for the unread counts)."""

    __tablename__ = "deal_message_reads"

    person: Mapped[str] = mapped_column(Unicode(120), primary_key=True)
    channel: Mapped[str] = mapped_column(Unicode(300), primary_key=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.sysdatetimeoffset())


from app import cascade  # noqa: E402,F401  (registers the app-side cascades on these models)
