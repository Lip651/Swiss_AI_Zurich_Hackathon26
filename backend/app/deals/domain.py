"""Deal vocabularies and the deal lifecycle.

Single source of truth for the deal enums: the API schemas (and therefore the generated frontend
types) are built from these Literals.
"""

from typing import Literal, get_args

# assistant: underwriting assistant, sets deals up for the whole pool of underwriters
# underwriter: owns deals of their country office(s) · cuo: runs the triage discussions · admin: rules and data
# actuary: pricing actuary (one of them is the pricing lead at a time)
DealRole = Literal["assistant", "underwriter", "cuo", "admin", "actuary"]

# received: created, nothing entered yet · setup: submission setup in progress
# triage_required / triage_not_required: the gate's answer · ready_for_pricing: triage completed
# declined: the underwriter (or the CUO at referral) said no · triage_rejected: the CUO said no (final)
# referral: every pricing is completed; the underwriter or the CUO decides · offer: referral completed
# (quote, FOTs) · written: we wrote our line, waiting for the cedent · signed: signed line received
# not_taken_up: signed at 0% everywhere. Signed and not taken up are then registered in SAP.
DealStatus = Literal[
    "received", "setup", "triage_required", "triage_not_required", "ready_for_pricing", "declined", "triage_rejected",
    "referral", "offer", "written", "signed", "not_taken_up",
]
ReferralDecision = Literal["completed", "repricing", "declined"]
CuoDecision = Literal["accepted", "accepted_with_conditions", "rejected", "sent_back"]

Structure = Literal["quota_share", "surplus", "xl_per_risk", "xl_cat", "stop_loss"]
BusinessType = Literal["treaty", "facultative"]
ClientTier = Literal["key", "standard", "other"]
Currency = Literal["EUR", "USD", "CHF", "GBP", "JPY"]
FileKind = Literal["slip", "triangles", "historical_losses", "exposures", "other"]
LineOfBusiness = Literal[
    "Property", "Casualty", "Motor", "Marine", "Aviation", "Engineering", "Agriculture",
    "Credit & Surety", "Cyber", "Life & Health", "Specialty",
]
CountryCode = Literal[
    "CH", "DE", "FR", "GB", "US", "AT", "IT", "ES", "NL", "BE", "LU", "SE", "NO", "DK", "FI", "PL", "IE", "PT",
    "CA", "MX", "BR", "CL", "JP", "CN", "IN", "AU", "NZ", "PH", "TR", "ZA",
    "RU", "BY", "IR", "KP", "SY", "CU", "VE",
]

COUNTRY_NAMES: dict[CountryCode, str] = {
    "CH": "Switzerland", "DE": "Germany", "FR": "France", "GB": "United Kingdom", "US": "United States",
    "AT": "Austria", "IT": "Italy", "ES": "Spain", "NL": "Netherlands", "BE": "Belgium", "LU": "Luxembourg",
    "SE": "Sweden", "NO": "Norway", "DK": "Denmark", "FI": "Finland", "PL": "Poland", "IE": "Ireland",
    "PT": "Portugal", "CA": "Canada", "MX": "Mexico", "BR": "Brazil", "CL": "Chile", "JP": "Japan", "CN": "China",
    "IN": "India", "AU": "Australia", "NZ": "New Zealand", "PH": "Philippines", "TR": "Turkey",
    "ZA": "South Africa", "RU": "Russia", "BY": "Belarus", "IR": "Iran", "KP": "North Korea", "SY": "Syria",
    "CU": "Cuba", "VE": "Venezuela",
}
# The country offices underwriters sit in ("team" = country office).
OFFICE_COUNTRIES: tuple[CountryCode, ...] = ("CH", "DE", "FR", "GB", "US")

STRUCTURE_LABELS: dict[Structure, str] = {
    "quota_share": "Quota share", "surplus": "Surplus", "xl_per_risk": "Excess of loss per risk",
    "xl_cat": "Excess of loss cat", "stop_loss": "Stop loss",
}

DEAL_STATUSES: tuple[DealStatus, ...] = get_args(DealStatus)
LINES: tuple[LineOfBusiness, ...] = get_args(LineOfBusiness)
STRUCTURES: tuple[Structure, ...] = get_args(Structure)
CURRENCIES: tuple[Currency, ...] = get_args(Currency)
assert set(COUNTRY_NAMES) == set(get_args(CountryCode))

# Statuses in which the submission setup can still be changed.
EDITABLE: tuple[DealStatus, ...] = ("received", "setup")
# Before "Ready for pricing": the underwriter can still decline.
OPEN: tuple[DealStatus, ...] = ("received", "setup", "triage_required", "triage_not_required")
# Triage is over (the deal is priced, referred, offered, declined or rejected). Used by the triage views.
CLOSED: tuple[DealStatus, ...] = ("ready_for_pricing", "declined", "triage_rejected", "referral", "offer",
                                  "written", "signed", "not_taken_up")
# Nothing left to do: declined or rejected (signed and not-taken-up deals are done once registered in SAP).
# Deal lists hide these unless "Show closed" is ticked.
FINISHED: tuple[DealStatus, ...] = ("declined", "triage_rejected")
# Live exposure for the referral gate: deals we are pricing, referring, offering, have written or signed.
LIVE: tuple[DealStatus, ...] = ("ready_for_pricing", "referral", "offer", "written", "signed")

# Simple transitions: action -> (allowed from, goes to). Submitting goes through the gate instead
# (triage_required or triage_not_required), and the CUO's decision through DECISION_STATUS.
TRANSITIONS: dict[str, tuple[tuple[DealStatus, ...], DealStatus]] = {
    "start_setup": (("received",), "setup"),
    "complete": (("triage_not_required",), "ready_for_pricing"),
    "decline": ((*OPEN, "offer"), "declined"),  # also at the offer, before writing
}
DECISION_STATUS: dict[CuoDecision, DealStatus] = {
    "accepted": "ready_for_pricing",
    "accepted_with_conditions": "ready_for_pricing",
    "rejected": "triage_rejected",
    "sent_back": "setup",
}
