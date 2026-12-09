"""API contract of the deal module (same rules as app/schemas.py: run `make contract` after changes)."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.deals.domain import (
    BusinessType,
    ClientTier,
    CountryCode,
    CuoDecision,
    Currency,
    DealRole,
    DealStatus,
    FileKind,
    LineOfBusiness,
    ReferralDecision,
    Structure,
)
from app.schemas import ChatTurn

# action: needs the viewer's next step · mine: the underwriter's own deals · all: everything the viewer may see
DealView = Literal["action", "mine", "all"]
CriterionId = Literal[
    "limit_size", "premium_size",
    "new_cedent", "watch_list_cedent", "new_broker",
    "triage_line", "sanctioned_territory", "cat_territory",
    "multi_year", "unlimited_reinstatements", "retro", "guideline_deviation",
]
CriterionCategory = Literal["size", "client", "line_territory", "terms"]
PriorityFactorId = Literal["deadline", "size", "client", "due", "complexity", "boost"]
MeetingKind = Literal["weekly", "ad_hoc"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- rules (admin-editable)


class GateRules(BaseModel):
    """Thresholds and lists the gate checks. Any criterion that fires makes the deal 'Triage required'."""

    max_limit_eur: float = Field(50_000_000, gt=0, description="Limit at our share (EUR) above which triage is required")
    max_premium_eur: float = Field(10_000_000, gt=0, description="Premium (EPI) at our share (EUR) above which triage is required")
    triage_lines: list[LineOfBusiness] = ["Cyber", "Credit & Surety"]
    sanctioned_countries: list[CountryCode] = ["RU", "BY", "IR", "KP", "SY", "CU", "VE"]
    cat_exposed_countries: list[CountryCode] = ["JP", "NZ", "CL", "PH", "TR", "MX"]
    known_brokers: list[str] = Field(
        ["Meridian Re Brokers", "Atlas Risk Partners", "Harbour Street Partners", "Cordell & Finch"],
        description="Brokers we already work with; any other broker counts as new")
    disabled: list[CriterionId] = Field([], description="Criteria switched off")


class PriorityRules(BaseModel):
    """Weights of the 0-1 priority that orders the CUO's queue. Weights are normalised to sum to 1."""

    deadline_weight: float = Field(0.45, ge=0)
    size_weight: float = Field(0.35, ge=0)
    client_weight: float = Field(0.20, ge=0)
    deadline_horizon_days: int = Field(60, gt=0, description="A deadline this many days away (or more) scores 0; today or overdue scores 1")
    size_premium_eur: float = Field(10_000_000, gt=0, description="Premium at our share (EUR) that scores the full size factor")
    size_limit_eur: float = Field(100_000_000, gt=0, description="Limit at our share (EUR) that scores the full size factor")
    tier_scores: dict[ClientTier, float] = {"key": 1.0, "standard": 0.5, "other": 0.2}


class PricingRules(BaseModel):
    """Pricing: the default pricing due date and the weights of the pricing priority (normalised to sum to 1)."""

    due_working_days: int = Field(5, ge=0, le=30, description="Default pricing due date: this many working days before the quote deadline")
    due_weight: float = Field(0.35, ge=0, description="The pricing due date weighs most")
    deadline_weight: float = Field(0.15, ge=0)
    size_weight: float = Field(0.20, ge=0)
    client_weight: float = Field(0.15, ge=0)
    complexity_weight: float = Field(0.15, ge=0)
    due_horizon_days: int = Field(30, gt=0)
    deadline_horizon_days: int = Field(60, gt=0)
    complexity_reference_hours: float = Field(48, gt=0, description="Past pricing time in hours (first actuary + review) that scores the full complexity factor")
    # Assignment suggestion (app/pricing/assignment.py)
    assign_line_weight: float = Field(0.30, ge=0, description="Experience with the line of business")
    assign_country_weight: float = Field(0.25, ge=0, description="Experience with the cedent's country")
    assign_continuity_weight: float = Field(0.20, ge=0, description="Priced this contract before")
    assign_availability_weight: float = Field(0.25, ge=0, description="Open workload against capacity")
    actuary_capacity: int = Field(10, ge=1, le=50, description="Open pricings every actuary can carry (open reviews count half)")


ReferralCriterionId = Literal["deal_limit", "deal_premium", "country_exposure", "triage_conditions"]


class ReferralRules(BaseModel):
    """Placeholders until the real CUO referral requirements are known. Any hit means a CUO referral."""

    max_limit_eur: float = Field(100_000_000, gt=0, description="Deal total limit at our share (EUR) above which the CUO decides")
    max_premium_eur: float = Field(20_000_000, gt=0, description="Deal total premium at our share (EUR) above which the CUO decides")
    country_budget_eur: float = Field(250_000_000, gt=0, description="Default exposure budget per country: our limit (EUR) over all live deals")
    country_budgets_eur: dict[CountryCode, float] = Field(
        {"JP": 150_000_000, "US": 400_000_000, "NZ": 80_000_000, "CL": 60_000_000},
        description="Budgets for particular countries (override the default)")
    disabled: list[ReferralCriterionId] = []


class DealRules(BaseModel):
    gate: GateRules = GateRules()
    referral: ReferralRules = ReferralRules()
    priority: PriorityRules = PriorityRules()
    pricing: PricingRules = PricingRules()
    fx_to_eur: dict[Currency, float] = Field(
        {"EUR": 1.0, "USD": 0.92, "CHF": 1.05, "GBP": 1.17, "JPY": 0.0062},
        description="1 unit of the currency in EUR")


class DealRulesOut(BaseModel):
    version: int
    rules: DealRules
    updated_by: str | None
    updated_at: datetime | None


class DealRulesUpdate(BaseModel):
    by: str = Field(description="Admin email")
    rules: DealRules


# ---------------------------------------------------------------- gate / priority results


class GateHit(BaseModel):
    criterion: CriterionId
    category: CriterionCategory
    label: str
    detail: str = Field(description="Why it fired, with the numbers")
    layer: int | None = Field(None, description="Layer that fired it (None: the contract or the deal as a whole)")
    contract: str | None = Field(None, description="The contract that fired it, e.g. 'Alpenland Versicherung · Cat XL' (None: the deal as a whole)")


class GateResult(BaseModel):
    triage_required: bool
    hits: list[GateHit]
    rule_version: int
    evaluated_at: datetime


class ReferralHit(BaseModel):
    criterion: ReferralCriterionId
    label: str
    detail: str


class ReferralResult(BaseModel):
    cuo_required: bool = Field(description="Any hit: the CUO decides the referral")
    hits: list[ReferralHit]
    rule_version: int
    evaluated_at: datetime


class PriorityFactor(BaseModel):
    factor: PriorityFactorId
    label: str
    value: str = Field(description="The input, in words (e.g. '12 days to the quote deadline')")
    score: float = Field(description="0-1")
    weight: float = Field(description="Normalised weight")
    contribution: float = Field(description="score x weight")


# ---------------------------------------------------------------- reference data / people


class CountryOut(BaseModel):
    code: CountryCode
    name: str


class DealReference(BaseModel):
    countries: list[CountryOut]
    office_countries: list[CountryCode]
    structure_labels: dict[Structure, str]


class DealPersonOut(ORM):
    email: str
    name: str
    role: DealRole
    countries: list[CountryCode]
    is_pricing_lead: bool = Field(description="Actuaries: currently the pricing lead")
    meeting_weekday: int | None = Field(description="Underwriters: weekday of the weekly 1:1 with the CUO (0 = Monday)")
    meeting_time: str | None = Field(description="Underwriters: time of the weekly 1:1, 'HH:MM' in the desk's time zone")


class CedentOut(ORM):
    name: str
    country: CountryCode
    tier: ClientTier
    watch_list: bool


# ---------------------------------------------------------------- deals


class LayerIn(BaseModel):
    id: uuid.UUID | None = Field(None, description="An existing layer (kept, with its offer shares); empty = new")
    layer: int = Field(1, ge=1)
    limit_amount: float = Field(ge=0, description="Limit (100%), in the contract currency")
    retention_amount: float = Field(0, ge=0, description="Retention / attachment point (100%)")
    premium_amount: float = Field(ge=0, description="Estimated premium income (EPI, 100%)")
    share_pct: float = Field(gt=0, le=100, description="Our share in %")


class ContractIn(BaseModel):
    """A reinsurance contract: one cedent, one structure, one or more layers."""

    id: uuid.UUID | None = Field(None, description="An existing contract (kept, with its pricings and chat); empty = new")
    cedent: str = Field(min_length=1)
    sap_number: str | None = Field(None, max_length=40, description="SAP contract number: known for renewals, required to register in SAP")
    structure: Structure
    currency: Currency = "EUR"
    countries: list[CountryCode] = Field([], description="Countries the contract is exposed to (usually the underwriter's)")
    commission_pct: float | None = Field(None, ge=0, le=100)
    profit_commission_pct: float | None = Field(None, ge=0, le=100)
    unlimited_reinstatements: bool = False
    deviations: str | None = Field(None, description="Deviations from the underwriting guidelines (free text)")
    layers: list[LayerIn] = []

    @field_validator("cedent")
    @classmethod
    def _strip_cedent(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()

    @field_validator("sap_number")
    @classmethod
    def _blank_sap(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None


class ProgramIn(BaseModel):
    """Contracts with a common exposure; one or more lines of business."""

    id: uuid.UUID | None = Field(None, description="An existing program; empty = new")
    name: str = Field(min_length=1, description="e.g. 'Property', 'Motor'")
    lines: list[LineOfBusiness] = Field([], description="The program's lines of business (one or more)")
    contracts: list[ContractIn] = []

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()


class LayerOut(LayerIn, ORM):
    id: uuid.UUID  # type: ignore[assignment]
    limit_share_eur: float
    premium_share_eur: float
    quoted_share: float | None = Field(description="Offer: our quoted share (%)")
    fot_share: float | None = Field(description="Offer: the share offered to us in the FOTs (%)")
    written_share: float | None = Field(description="Our written line (%)")
    signed_share: float | None = Field(description="The signed line (%); 0 = not taken up")


class ContractOut(ContractIn, ORM):
    id: uuid.UUID  # type: ignore[assignment]
    program_id: uuid.UUID
    lines: list[LineOfBusiness] = Field(description="The program's lines")
    layers: list[LayerOut]  # type: ignore[assignment]
    limit_share_eur: float
    premium_share_eur: float


class ProgramOut(ProgramIn, ORM):
    id: uuid.UUID  # type: ignore[assignment]
    contracts: list[ContractOut]  # type: ignore[assignment]


class DealFields(BaseModel):
    """The submission setup. Only the name is needed to save; submitting to the gate checks the rest."""

    name: str = Field(min_length=1, description="Deal name, e.g. 'Property Cat XL'")
    broker: str | None = Field(None, description="Empty: direct business")
    underwriting_year: int | None = Field(None, ge=2000, le=2100)
    inception: date | None = None
    expiry: date | None = None
    quote_deadline: date | None = Field(None, description="When the broker needs our quote")
    pricing_due_date: date | None = Field(None, description="When the underwriter needs the pricing (default: a few working days before the quote deadline)")
    multi_year: bool = False
    business_type: BusinessType = "treaty"
    new_business: bool = Field(True, description="New business (True) or renewal (False)")
    retro: bool = Field(False, description="Retrocession")
    submission_text: str = Field("", description="Broker email / slip text")
    renewal_of: uuid.UUID | None = Field(None, description="The earlier deal this one renews (set when copying from it)")
    programs: list[ProgramIn] = []

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()

    @field_validator("broker")
    @classmethod
    def _blank_broker_is_direct(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None


class DealCreate(DealFields):
    by: str = Field(description="Email of the person creating the deal (assistant or admin)")
    underwriter: str | None = Field(None, description="Underwriter email, picked by the assistant")


class DealUpdate(DealFields):
    by: str


class DealOut(ORM):
    id: uuid.UUID
    number: int
    source: str
    name: str
    cedent: str = Field(description="The first contract's cedent")
    cedents: list[str] = Field(description="Every contract's cedent")
    broker: str | None
    countries: list[CountryCode] = Field(description="Every contract's countries")
    lines: list[LineOfBusiness] = Field(description="Every program's lines of business")
    sap_numbers: list[str] = Field(description="The contracts' SAP numbers")
    underwriting_year: int | None
    inception: date | None
    expiry: date | None
    quote_deadline: date | None
    pricing_due_date: date | None
    line_of_business: LineOfBusiness | None
    business_type: BusinessType
    new_business: bool
    status: DealStatus
    underwriter: str | None
    created_by: str
    cuo_decision: CuoDecision | None
    triage_required: bool | None = Field(description="The gate's answer (None: not through the gate yet)")
    referral_cuo: bool | None = Field(None, description="Referral: the CUO decides (required by the referral gate, or referred by the underwriter)")
    priority_score: float | None
    premium_share_eur: float = Field(description="Sum over contracts, at our share")
    limit_share_eur: float
    contract_count: int
    program_count: int
    pricings_done: int = Field(0, description="Completed pricings of the deal (all rounds)")
    pricings_total: int = Field(0, description="All pricings of the deal; 0 before Ready for pricing")
    created_at: datetime
    updated_at: datetime
    # Triage meeting (triage-required deals only): computed from the underwriter's weekly 1:1 or the ad-hoc slot
    next_meeting_at: datetime | None = Field(None, description="When the CUO discusses the deal")
    meeting_kind: MeetingKind | None = None
    meeting_flag: bool = Field(False, description="The deadline falls before that meeting, or there is no meeting")
    triage_reasons: list[str] = Field([], description="Labels of the gate criteria that fired (triage-required deals)")


class DealPage(BaseModel):
    items: list[DealOut]
    total: int


class DealActivity(BaseModel):
    at: datetime
    by: str
    action: str
    note: str | None = None


class DealFileOut(ORM):
    id: uuid.UUID
    filename: str
    content_type: str
    size: int
    kind: FileKind
    uploaded_by: str
    created_at: datetime


class DealDetail(DealOut):
    multi_year: bool
    retro: bool
    submission_text: str
    programs: list[ProgramOut]
    files: list[DealFileOut]
    gate_result: GateResult | None
    gate_preview: GateResult | None = Field(description="What the gate would say now (only while the setup is editable)")
    priority_factors: list[PriorityFactor]
    cuo_conditions: str | None
    cuo_notes: str | None
    decided_by: str | None
    decided_at: datetime | None
    decline_reason: str | None
    submitted_at: datetime | None
    ready_at: datetime | None
    adhoc_booked_by: str | None
    referral_result: ReferralResult | None
    referral_voluntary: bool
    referral_decision: ReferralDecision | None
    referral_decided_by: str | None
    referral_decided_at: datetime | None
    referral_notes: str | None
    referral_round: int = Field(description="How many times the deal entered referral (repricings start new rounds)")
    quoted_at: datetime | None
    quote_note: str | None
    fot_received_at: datetime | None
    fot_note: str | None
    offer_deadline: date | None = Field(description="Respond-by date of the FOTs: the pricing deadline once the FOTs are in")
    fot_repricing_referral: bool | None
    written_at: datetime | None
    write_note: str | None
    response_at: datetime | None
    sap_exported_at: datetime | None
    sap_registered_at: datetime | None
    sap_registered_by: str | None
    renewal_of: uuid.UUID | None
    previous: "PreviousTriage | None" = Field(description="The renewed deal's triage outcome, when the viewer may see it")
    briefing: "BriefingOut | None" = Field(description="The last triage briefing drafted for the CUO")
    activity: list[DealActivity]
    missing_for_submit: list[str] = Field(description="What still has to be filled in before the gate")
    allowed_actions: list[str] = Field(description="What the viewer may do now: edit, assign, submit, complete, decline, decide, upload, schedule, referral")


class DealActor(BaseModel):
    by: str


class DealAssign(DealActor):
    underwriter: str


class DealDecline(DealActor):
    reason: str = Field(min_length=3)


class DealComplete(DealActor):
    note: str | None = None


class ShareEntry(BaseModel):
    layer_id: uuid.UUID
    share: float = Field(ge=0, le=100, description="%")


class DealQuote(DealActor):
    shares: list[ShareEntry] = Field([], description="Quoted share per layer")
    note: str | None = None


class DealFots(DealActor):
    shares: list[ShareEntry] = Field([], description="Share offered to us per layer")
    offer_deadline: date | None = Field(None, description="When we must respond (replaces the quote deadline)")
    note: str | None = None


class DealFotRepricing(DealActor):
    notes: str = Field(min_length=3, description="What changed in the FOTs / what to reprice")
    pricing_ids: list[uuid.UUID] = Field([], description="Empty = every pricing of the deal")
    due_date: date | None = None
    referral_again: bool = Field(description="After the repricing: run the referral again (True) or go straight back to the offer")


class DealWrite(DealActor):
    shares: list[ShareEntry] = Field(min_length=1, description="Our written line per layer (every layer)")
    note: str | None = None


class DealResponse(DealActor):
    shares: list[ShareEntry] = Field(min_length=1, description="Signed share per layer (every layer); 0 everywhere = not taken up")


class SapNumberEntry(BaseModel):
    contract_id: uuid.UUID
    sap_number: str = Field(min_length=1, max_length=40)


class DealSapRegistered(DealActor):
    sap_numbers: list[SapNumberEntry] = Field([], description="SAP numbers of contracts that have none yet (every contract needs one)")


class DealReferralAction(DealActor):
    """The referral decision (the CUO for a CUO referral, else the underwriter)."""

    action: Literal["complete", "repricing", "decline", "refer"] = Field(description="refer: the underwriter asks the CUO to decide")
    notes: str | None = Field(None, description="Required for repricing, decline and refer")
    pricing_ids: list[uuid.UUID] = Field([], description="Repricing: the pricings to redo (empty = all of the deal)")
    due_date: date | None = Field(None, description="Repricing: the new pricing due date")


class DealDecision(DealActor):
    decision: CuoDecision
    conditions: str | None = Field(None, description="Required for 'accepted_with_conditions'")
    notes: str | None = Field(None, description="Discussion notes; required when rejecting or sending back")


# ---------------------------------------------------------------- triage meetings


class MeetingSlotUpdate(BaseModel):
    by: str = Field(description="CUO or admin email")
    weekday: int | None = Field(ge=0, le=6, description="0 = Monday; None removes the slot")
    time: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="'HH:MM'")


class AdhocSlot(BaseModel):
    by: str = Field(description="CUO or admin email")
    at: datetime | None = Field(description="The ad-hoc triage slot; None cancels it (back to the weekly 1:1)")


class UnderwriterMeeting(BaseModel):
    underwriter: DealPersonOut
    next_at: datetime | None = Field(description="Next weekly 1:1 (None: no slot set)")
    agenda: list[DealOut] = Field(description="Triage-required deals discussed there, highest priority first")


class MeetingsOverview(BaseModel):
    timezone: str
    needs_slot: list[DealOut] = Field(description="Flagged: the deadline falls before the meeting (or there is none)")
    ad_hoc: list[DealOut] = Field(description="Deals with an ad-hoc slot, soonest first")
    weekly: list[UnderwriterMeeting] = Field(description="Every underwriter's next 1:1, soonest first")


# ---------------------------------------------------------------- AI (the AI reads and drafts; people and rules decide)

SourceKind = Literal["deal", "guideline"]


class KnowledgeSource(BaseModel):
    """Something the AI was given and may cite: a past deal ([D-123]) or a guideline section ([G-slug])."""

    kind: SourceKind
    ref_id: str = Field(description="What the AI cites, e.g. 'D-123' or 'G-cyber'")
    title: str
    snippet: str
    similarity: float | None = Field(None, description="Cosine similarity to the query; None without embeddings")
    deal_id: uuid.UUID | None = None


class ExtractedContract(BaseModel):
    """One layer (or section) of a contract as read from the submission: the setup groups layers of the same
    structure into one contract. Every field may be null when the text doesn't say."""

    layer: int | None
    structure: Structure | None
    limit_amount: float | None = Field(description="100% limit in units of the currency (e.g. 25000000 for 25m)")
    retention_amount: float | None = Field(description="Retention / attachment point, 100%")
    premium_amount: float | None = Field(description="Estimated premium income (EPI), 100%")
    currency: Currency | None
    share_pct: float | None = Field(description="Our share offered / requested, in %")
    commission_pct: float | None
    profit_commission_pct: float | None
    unlimited_reinstatements: bool | None
    deviations: str | None = Field(description="Any wording that departs from standard terms, quoted briefly")


class ExtractedDeal(BaseModel):
    """What the AI read from a broker email / slip. Null = not stated. Never guessed."""

    name: str | None = Field(description="Programme / treaty name without the cedent, e.g. 'Property Cat XL'")
    cedent: str | None
    broker: str | None
    countries: list[CountryCode]
    underwriting_year: int | None
    inception: date | None
    expiry: date | None
    quote_deadline: date | None
    multi_year: bool | None
    line_of_business: LineOfBusiness | None
    business_type: BusinessType | None
    new_business: bool | None
    retro: bool | None
    contracts: list[ExtractedContract]


class DealExtractRequest(BaseModel):
    by: str
    text: str = Field(min_length=20, description="The broker email / slip text")


class DealExtraction(BaseModel):
    extracted: ExtractedDeal
    filled: list[str] = Field(description="Deal fields the AI found a value for")
    notes: list[str] = Field(description="What was adjusted, e.g. a cedent matched to the cedent list")
    model: str


class ContractCandidate(BaseModel):
    """A past contract like the one being set up. Picking it copies its whole deal (renewal template)."""

    deal: DealOut
    contract: ContractOut
    program: str = Field(description="The contract's program name")
    score: float = Field(description="0-1: cedent, structure, deal name, lines and countries (plus embeddings)")
    matched: list[Literal["cedent", "structure", "name", "lines", "countries"]] = Field(description="What matches the contract being set up")
    same_programme: bool = Field(description="Same cedent and nearly the same deal name: most likely an earlier version of this deal")
    semantic_similarity: float | None = Field(description="Embedding similarity of 'cedent - deal name', 0-1")


class PreviousTriage(BaseModel):
    id: uuid.UUID
    number: int
    underwriting_year: int | None
    status: DealStatus
    triage_required: bool | None
    triage_reasons: list[str]
    cuo_decision: CuoDecision | None
    cuo_conditions: str | None
    cuo_notes: str | None
    decided_by: str | None
    decided_at: datetime | None
    decline_reason: str | None


class SimilarDeal(BaseModel):
    deal: DealOut
    similarity: float | None = Field(description="Embedding similarity of the whole deal, 0-1 (None: attribute match)")
    renewal_chain: bool = Field(description="This deal's earlier or later version")
    triage_reasons: list[str]
    cuo_conditions: str | None
    cuo_notes: str | None


class TriageBriefing(BaseModel):
    """A one-page note for the CUO's triage discussion. Cites [D-n] deals and [G-x] guidelines it was given."""

    summary: str = Field(description="Two to four sentences: what the deal is and why it is in triage")
    key_risks: list[str] = Field(description="Each tied to a fired criterion, a number or a guideline")
    precedents: list[str] = Field(description="What happened with the previous year / similar deals, with citations")
    questions: list[str] = Field(description="Questions the CUO may want the underwriter to answer")


class BriefingOut(BaseModel):
    briefing: TriageBriefing
    sources: list[KnowledgeSource]
    generated_at: datetime
    generated_by: str
    model: str = Field(description="The model, or 'heuristic' for the rule-based fallback")


class DealAiRequest(BaseModel):
    by: str


class DealCopilotRequest(BaseModel):
    as_user: str = Field(description="Who is asking: the Copilot only sees the deals this person may see")
    messages: list[ChatTurn] = Field(min_length=1)
    deal_id: uuid.UUID | None = Field(None, description="The deal on screen, if any")


class DealCopilotEvent(BaseModel):
    """Server-sent event of POST /api/deals/copilot/stream: sources first, then tokens, then done."""

    type: Literal["sources", "token", "done", "error"]
    text: str | None = None
    sources: list[KnowledgeSource] = []
    model: str | None = None
    grounding: Literal["sources", "deal", "no_knowledge", "off_topic"] | None = None


DealDetail.model_rebuild()  # resolves the forward references to PreviousTriage and BriefingOut


# ---------------------------------------------------------------- dashboard


class CountRow(BaseModel):
    key: str
    count: int


class CriterionRow(BaseModel):
    criterion: CriterionId
    category: CriterionCategory
    label: str
    count: int = Field(description="Deals the criterion fired on")


class WeekRow(BaseModel):
    week: str = Field(description="ISO week, e.g. '2026-W39'")
    start: date = Field(description="Monday of that week")
    received: int
    ready: int = Field(description="Deals that became ready for pricing that week")


class DealInsights(BaseModel):
    total: int
    open: int
    closed: int
    by_status: list[CountRow] = Field(description="Every status, in workflow order")
    through_gate: int
    triage_rate: float | None = Field(description="Share of deals through the gate that needed triage")
    waiting_for_cuo: int
    flagged: int = Field(description="Triage-required deals whose deadline comes before their meeting")
    decisions: list[CountRow] = Field(description="Latest CUO decision per deal")
    criteria: list[CriterionRow] = Field(description="Most-fired first")
    median_days_to_ready: float | None
    median_days_to_ready_with_triage: float | None
    median_days_to_ready_without_triage: float | None
    median_days_to_decision: float | None = Field(description="Submitted to the gate -> CUO decision")
    weekly: list[WeekRow]
    includes_demo: bool = Field(description="Synthetic demo deals are part of these numbers")


# ---------------------------------------------------------------- contract chat


class ChatMessageOut(ORM):
    id: uuid.UUID
    contract_id: uuid.UUID
    author: str
    author_name: str = Field("", description="The author's name (the email when unknown)")
    author_role: str | None = None
    body: str
    created_at: datetime


class ChatMessageIn(BaseModel):
    by: str = Field(description="Email of the person writing")
    contract_id: uuid.UUID = Field(description="The contract the message is about")
    body: str = Field(min_length=1, max_length=4000)


# ---------------------------------------------------------------- messages (team channels, direct messages, escalations)

ChannelKind = Literal["office", "team", "dm"]
MessageKind = Literal["message", "escalation"]
DraftPurpose = Literal["escalate", "question"]


class MessageOut(BaseModel):
    id: uuid.UUID
    channel: str
    sender: str
    sender_name: str
    sender_role: DealRole | None = None
    body: str
    kind: MessageKind
    deal_id: uuid.UUID | None = None
    deal_number: int | None = None
    deal_title: str | None = Field(None, description="'Cedent · deal name' of the deal the message is about")
    created_at: datetime


class ChannelOut(BaseModel):
    id: str = Field(description="office:<CC>, team:pricing, team:underwriting or dm:<email>|<email>")
    kind: ChannelKind
    title: str
    subtitle: str
    members: list[str]
    message_count: int
    unread: int = Field(description="Messages by others since the viewer last read the channel")
    last_message: MessageOut | None = None


class MessageCreate(BaseModel):
    by: str = Field(description="Email of the person writing")
    channel: str = Field(description="A channel id; for a new direct message use dm:<your email>|<their email>")
    body: str = Field(min_length=1, max_length=4000)
    kind: MessageKind = "message"
    deal_id: uuid.UUID | None = Field(None, description="The deal the message is about (required for an escalation)")


class MessagesRead(BaseModel):
    by: str
    channel: str


class DraftRequest(BaseModel):
    by: str = Field(description="Email of the person writing")
    deal_id: uuid.UUID
    to: str = Field(description="A person's email or a channel id (office:<CC>, team:...)")
    purpose: DraftPurpose


class DraftOut(BaseModel):
    channel: str
    recipient_label: str
    body: str
    kind: MessageKind
    model: str = Field(description="The model that wrote it, or 'heuristic' for the template")


# ---------------------------------------------------------------- team workload


class WorkloadDeal(BaseModel):
    id: uuid.UUID
    number: int
    cedent: str
    name: str
    status: DealStatus
    deadline: date | None = Field(description="The offer deadline at the offer, else the quote deadline")
    priority_score: float | None


class UnderwriterLoad(BaseModel):
    email: str
    name: str
    countries: list[CountryCode]
    setup: int = Field(description="Received or in setup")
    triage: int = Field(description="Waiting for the gate decision: triage required or not required")
    pricing: int = Field(description="Ready for pricing")
    referral: int
    offer: int
    active: int = Field(description="All of the above")
    due_7d: int = Field(description="Active deals whose deadline is within the next 7 days")
    overdue: int = Field(description="Active deals past their deadline")
    flagged: int = Field(description="Deals whose deadline comes before their triage meeting")
    next_deadline: date | None
    deals: list[WorkloadDeal] = Field(description="The active deals the viewer may see, soonest deadline first")


class AssistantLoad(BaseModel):
    email: str
    name: str
    in_setup: int = Field(description="Deals they created that are still received or in setup")
    created_30d: int = Field(description="Deals they created in the last 30 days")


class ActuaryWorkload(BaseModel):
    email: str
    name: str
    is_pricing_lead: bool
    capacity: int
    open_first: int
    open_review: int
    load: float = Field(description="(open as first + 0.5 x open reviews) / capacity")
    completed_30d: int


class TeamWorkload(BaseModel):
    underwriters: list[UnderwriterLoad]
    assistants: list[AssistantLoad]
    actuaries: list[ActuaryWorkload]


# ---------------------------------------------------------------- knowledge base (admin)


class GuidelineOut(BaseModel):
    ref_id: str
    title: str
    content: str
    embedded: bool


class KnowledgeOverview(BaseModel):
    guidelines: list[GuidelineOut]
    guidelines_file: str = Field(description="Where the guidelines live (edit it, then re-sync)")
    embeddings_configured: bool
    deals: int
    deals_embedded: int
    deals_stale: int = Field(description="Deals whose text changed since they were embedded (refreshed on the next AI lookup)")
    pricings: int
    pricings_embedded: int
    people: int
    cedents: int


class KnowledgeSearch(BaseModel):
    by: str
    query: str = Field(min_length=2, max_length=500)


class KnowledgeSyncIn(BaseModel):
    by: str


class KnowledgeSyncOut(BaseModel):
    people: int
    cedents: int
    guidelines: int
    deals_embedded: int
