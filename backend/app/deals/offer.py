"""The offer phase: quote (optional), FOTs, then repricing / decline / write; the cedent's answer; SAP.

    offer --quote--> offer (quoted) --FOTs--> offer (FOTs in)
      FOTs in: repricing (-> pricing loop; afterwards referral again or straight back to the offer,
               the underwriter chooses) · decline · write (-> written)
    written --cedent's answer--> signed (a signed share on some contract) or not_taken_up (0% everywhere)
    signed / not_taken_up --SAP export, someone confirms the upload--> registered in SAP

Before the FOTs the pricing deadline is the quote deadline; once the FOTs are in, the offer deadline.
"""

import csv
import io
from datetime import date, datetime, timezone

from app.deals import referral_flow
from app.models import Deal, DealPerson, Pricing
from app.pricing import service as pricing_service

STRUCTURE = {"quota_share": "QS", "surplus": "Spls", "xl_per_risk": "Risk XL", "xl_cat": "Cat XL", "stop_loss": "Stop loss"}


def _shares(deal: Deal, shares: dict, field: str) -> None:
    by_id = {str(c.id): c for c in deal.contracts}
    for cid, share in shares.items():
        setattr(by_id[str(cid)], field, share)


def quote(deal: Deal, by: str, shares: dict, note: str | None) -> None:
    deal.quoted_at, deal.quote_note = datetime.now(timezone.utc), note
    _shares(deal, shares, "quoted_share")
    deal.add_activity(by, "quotation placed", note)


def fots(deal: Deal, by: str, shares: dict, offer_deadline: date | None, note: str | None) -> None:
    deal.fot_received_at, deal.fot_note, deal.offer_deadline = datetime.now(timezone.utc), note, offer_deadline
    _shares(deal, shares, "fot_share")
    deal.add_activity(by, "FOTs received", " · ".join(x for x in (f"respond by {offer_deadline}" if offer_deadline else None, note) if x) or None)


def reprice(db, deal: Deal, by: str, pricings: list[Pricing], reason: str, due: date | None, referral_again: bool) -> None:
    """Repricing according to the FOTs: the chosen pricings go back to the pricing loop (same actuaries),
    prioritised against the offer deadline. Afterwards: referral again, or straight back to the offer."""
    for p in pricings:
        if deal.offer_deadline:
            p.quote_deadline = deal.offer_deadline
    referral_flow.reprice(db, deal, pricings, by, reason, due)
    deal.fot_repricing_referral = referral_again
    deal.add_activity(by, "repricing per FOTs", f"{reason} · afterwards: {'referral again' if referral_again else 'back to the offer'}")


def after_pricing(db, deal: Deal) -> None:
    """Every pricing of the deal is completed again. After a repricing per FOTs the underwriter chose
    whether referral runs again; otherwise (first pricing, or a referral repricing) it does."""
    if deal.fot_repricing_referral is False:
        deal.status, deal.fot_repricing_referral = "offer", None
        deal.add_activity("system", "repricing done", "Back to the offer (per the underwriter, no new referral)")
        pricing_service.notify(db, deal.underwriter, "offer", f"Repriced per FOTs: {deal.cedent} · {deal.name}",
                               "Every pricing is ready again: back to the offer.", deal_id=deal.id)
        return
    deal.fot_repricing_referral = None
    referral_flow.enter(db, deal)


def write(deal: Deal, by: str, shares: dict, note: str | None) -> None:
    deal.status, deal.written_at, deal.write_note = "written", datetime.now(timezone.utc), note
    _shares(deal, shares, "written_share")
    deal.add_activity(by, "written", " · ".join(f"layer {c.layer}: {c.written_share:g}%" for c in deal.contracts if c.written_share is not None) + (f" · {note}" if note else ""))


def response(deal: Deal, by: str, shares: dict) -> None:
    """The cedent's answer: the signed share per contract. 0% on every contract = not taken up."""
    _shares(deal, shares, "signed_share")
    deal.response_at = datetime.now(timezone.utc)
    signed = any((c.signed_share or 0) > 0 for c in deal.contracts)
    deal.status = "signed" if signed else "not_taken_up"
    deal.add_activity(by, "signed line received" if signed else "not taken up",
                      " · ".join(f"layer {c.layer}: {c.signed_share or 0:g}%" for c in deal.contracts))


SAP_COLUMNS = ["deal_number", "cedent", "programme", "underwriting_year", "inception", "expiry", "line_of_business", "countries",
               "broker", "underwriter", "layer", "structure", "lines", "currency", "limit_100", "retention_100", "epi_100",
               "commission_pct", "profit_commission_pct", "quoted_share_pct", "fot_share_pct", "written_share_pct",
               "signed_share_pct", "status"]


def sap_rows(deal: Deal) -> list[dict]:
    """One row per contract: the conditions as they are registered in SAP."""
    return [{
        "deal_number": deal.number, "cedent": deal.cedent, "programme": deal.name, "underwriting_year": deal.underwriting_year,
        "inception": deal.inception, "expiry": deal.expiry, "line_of_business": deal.line_of_business,
        "countries": " ".join(deal.countries or []), "broker": deal.broker or "direct", "underwriter": deal.underwriter,
        "layer": c.layer, "structure": STRUCTURE.get(c.structure, c.structure), "lines": " + ".join(c.lines or [deal.line_of_business or ""]),
        "currency": c.currency, "limit_100": c.limit_amount, "retention_100": c.retention_amount, "epi_100": c.premium_amount,
        "commission_pct": c.commission_pct, "profit_commission_pct": c.profit_commission_pct, "quoted_share_pct": c.quoted_share,
        "fot_share_pct": c.fot_share, "written_share_pct": c.written_share, "signed_share_pct": c.signed_share or 0,
        "status": "NTU" if deal.status == "not_taken_up" else "SIGNED",
    } for c in sorted(deal.contracts, key=lambda c: (c.structure, c.layer))]


def sap_csv(deal: Deal) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=SAP_COLUMNS, delimiter=";")
    writer.writeheader()
    writer.writerows(sap_rows(deal))
    return out.getvalue()


def registered(deal: Deal, person: DealPerson) -> None:
    deal.sap_registered_at, deal.sap_registered_by = datetime.now(timezone.utc), person.email
    deal.add_activity(person.email, "registered in SAP")
