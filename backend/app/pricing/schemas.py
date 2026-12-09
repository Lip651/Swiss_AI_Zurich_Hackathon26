"""API contract of the pricing section (run `make contract` after changes)."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.deals.domain import CountryCode, LineOfBusiness, Structure
from app.deals.schemas import DealActivity, DealPersonOut, PriorityFactor
from app.pricing.domain import Boost, FirstStatus, PricingSource, PricingStatus, PricingStep, PricingType, ReviewStatus

# queue: waiting for the lead · mine: I'm the first actuary · review: I'm the reviewer · all
PricingView = Literal["queue", "mine", "review", "all"]  # whose pricings (queue: to assign or repricing)
# The status filter of the pricing list: one status, every open one, or everything
PricingStatusFilter = Literal["open", "any", "to_assign", "repricing", "assigned", "in_progress", "completed"]
PreviousMatch = Literal["renewal", "name", "embedding", "manual"]
NotificationKind = Literal["pricing_assigned", "pricing_handed_over", "pricing_ready", "deal_priced", "pricing_lead", "referral", "repricing", "offer", "chat", "message", "escalation"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ScopeItem(ORM):
    """One contract a pricing covers (all its layers)."""

    contract_id: uuid.UUID
    cedent: str
    program: str = Field(description="The program the contract belongs to")
    structure: Structure
    layer: int = Field(description="The lowest layer")
    layers: list[int]
    lines: list[LineOfBusiness] = Field(description="The program's lines")


class PricingOut(ORM):
    id: uuid.UUID
    number: int
    source: PricingSource
    deal_id: uuid.UUID | None
    contract_id: uuid.UUID | None
    cedent: str
    programme: str
    line_of_business: LineOfBusiness | None
    lines: list[LineOfBusiness] = Field(description="Every line in the scope")
    countries: list[CountryCode]
    cedent_country: CountryCode | None
    structure: Structure
    layer: int
    part: str | None = Field(description="Name of a split part, e.g. 'Motor TPL'")
    round: int = Field(description="Pricing round: 2+ after a repricing asked at referral")
    boost: Boost | None = Field(description="The lead's boost for a repricing")
    repricing_reason: str | None
    scope: list[ScopeItem] = Field([], description="The contracts this pricing covers (empty for archive rows)")
    scope_label: str = Field("", description="e.g. 'Cat XL · layers 1-3', 'QS + Cat XL (bundle)', 'Motor TPL (part of Risk XL · layers 1-2)'")
    underwriting_year: int | None
    new_business: bool
    premium_share_eur: float
    limit_share_eur: float
    underwriter: str | None
    status: PricingStatus
    suggested_type: PricingType | None
    pricing_type: PricingType | None
    first_actuary: str | None
    reviewer: str | None
    first_status: FirstStatus
    review_status: ReviewStatus | None
    due_date: date | None = Field(description="Pricing due date: when the underwriter needs the pricing")
    quote_deadline: date | None = Field(description="When the underwriter answers the client")
    priority_score: float | None
    completed_at: datetime | None
    created_at: datetime
    previous_id: uuid.UUID | None
    previous_match: PreviousMatch | None = Field(description="How the earlier pricing of this contract was found")
    previous_similarity: float | None = Field(description="Embedding similarity when found by meaning")
    overdue: bool = Field(False, description="Not completed and past the pricing due date")


class PricingPage(BaseModel):
    items: list[PricingOut]
    total: int
    counts: dict[str, int] = Field({}, description="Pricings per status with the same filters (whose, search), whatever the status filter")


class PastPricing(BaseModel):
    """An earlier pricing of the same contract, with how long it took."""

    id: uuid.UUID
    number: int
    source: PricingSource
    underwriting_year: int | None
    pricing_type: PricingType | None
    first_actuary: str | None
    reviewer: str | None
    first_hours: float | None = Field(description="First actuary: started -> handed over (roll-forward: -> done), hours")
    review_hours: float | None = Field(description="Handed over -> both done, hours")
    completed_at: datetime | None


class PricingDetail(PricingOut):
    priority_factors: list[PriorityFactor]
    assigned_by: str | None
    assigned_at: datetime | None
    first_started_at: datetime | None
    handed_over_at: datetime | None
    first_done_at: datetime | None
    review_started_at: datetime | None
    review_done_at: datetime | None
    history: list[PastPricing] = Field(description="Earlier pricings of this contract, latest first (up to 3)")
    also_previous: list[PastPricing] = Field(description="More earlier pricings covered by this one (brought in by a merge)")
    siblings: list[PricingOut] = Field(description="Other pricings of the same deal (for merging, and the other parts of a split)")
    expected_hours: float | None = Field(description="Expected pricing time from the history, hours (complexity)")
    expected_basis: str
    deal_status: str | None
    activity: list[DealActivity]
    allowed_actions: list[str] = Field(description="assign, due_date, and the loop steps this person may take now")


class PricingAssign(BaseModel):
    by: str
    pricing_type: PricingType
    first_actuary: str
    reviewer: str | None = Field(None, description="Required unless roll-forward; must differ from the first actuary")


class PricingDueDate(BaseModel):
    by: str
    due_date: date


class PricingMerge(BaseModel):
    by: str = Field(description="The first actuary of all the pricings")
    pricing_ids: list[uuid.UUID] = Field(min_length=1, description="Pricings of the same deal to merge into this one")
    part: str | None = Field(None, max_length=80, description="Optional name of the merged pricing")


class SplitPart(BaseModel):
    name: str = Field(min_length=1, max_length=80, description="Free name, e.g. 'Motor TPL' or 'Casualty part'")
    lines: list[LineOfBusiness] = Field([], description="Lines this part covers (among the pricing's lines); empty = all of them")


class PricingSplit(BaseModel):
    by: str = Field(description="The first actuary")
    parts: list[SplitPart] = Field(min_length=2, description="The parts; the first keeps this pricing")


class PricingTypeChange(BaseModel):
    by: str = Field(description="The first actuary (before the hand-over)")
    pricing_type: PricingType


class PricingReprioritise(BaseModel):
    by: str = Field(description="The pricing lead (or the admin)")
    boost: Boost = Field(description="urgent / normal / low: moves the repricing among the other pricings")
    due_date: date | None = Field(None, description="Optionally change the pricing due date")


class PricingStepRequest(BaseModel):
    by: str
    step: PricingStep


class PricingLead(BaseModel):
    lead: DealPersonOut | None


class PricingActor(BaseModel):
    by: str


class NotificationOut(ORM):
    id: uuid.UUID
    kind: NotificationKind
    title: str
    body: str
    link: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    unread: int


class NotificationsRead(BaseModel):
    as_user: str
    ids: list[uuid.UUID] | None = Field(None, description="None: mark all as read")


# ---------------------------------------------------------------- assignment help


class ActuaryCandidate(BaseModel):
    email: str
    name: str
    score: float = Field(description="0-1, weighted rules (see app/pricing/assignment.py)")
    line_experience: float
    country_experience: float
    continuity: float = Field(description="1: same role on this contract last time · 0.5: worked on it before · 0: new to it")
    open_first: int
    open_review: int
    capacity: int
    load: float = Field(description="(open pricings + 0.5 x open reviews) / capacity")
    at_capacity: bool
    reasons: list[str]


class AssignmentSuggestion(BaseModel):
    pricing_type: PricingType
    type_reason: str
    first: list[ActuaryCandidate] = Field(description="Best first actuaries first")
    reviewer: list[ActuaryCandidate] = Field(description="Best reviewers first (never the first actuary); not needed for a roll-forward")


class ActuaryLoad(BaseModel):
    email: str
    name: str
    is_pricing_lead: bool
    capacity: int
    open_first: int
    open_review: int
    load: float
    completed_30d: int = Field(description="Pricings completed (as first actuary) in the last 30 days")


class PreviousCandidate(BaseModel):
    pricing: PricingOut
    similarity: float | None = Field(description="Embedding similarity of the contract (unified wording)")
    same_name: bool


class PreviousLink(BaseModel):
    by: str
    previous_id: uuid.UUID | None = Field(description="None: this contract has not been priced before")


# ---------------------------------------------------------------- dashboard


class TypeDuration(BaseModel):
    pricing_type: PricingType
    count: int = Field(description="Completed pricings of this type in the last 3 underwriting years (archive included)")
    median_first_hours: float | None
    median_review_hours: float | None
    median_total_hours: float | None = Field(description="First actuary started -> pricing completed, hours")


class MonthRow(BaseModel):
    month: str = Field(description="'YYYY-MM'")
    start: date
    completed: int
    on_time: int
    late: int
    on_time_rate: float | None


class PricingInsights(BaseModel):
    open_total: int
    to_assign: int
    in_progress: int
    overdue: int = Field(description="Open and past the pricing due date")
    in_review: int = Field(description="Handed over to the reviewer, review not done yet")
    completed_12m: int
    on_time_rate: float | None = Field(description="Completed on or before the pricing due date (last 12 months)")
    on_time: int
    late: int
    median_hours_to_complete: float | None = Field(description="Assigned -> completed, last 12 months, hours")
    workload: list[ActuaryLoad]
    by_type: list[TypeDuration]
    monthly: list[MonthRow]
    includes_demo: bool
