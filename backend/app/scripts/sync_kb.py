"""python -m app.scripts.sync_kb  (runs automatically when the backend container starts)"""

from app.db import SessionLocal
from app.deals.knowledge import embed_all
from app.deals.referral_flow import ensure_all as ensure_referrals
from app.deals.sync import sync_deal_data
from app.pricing.service import ensure_all as ensure_pricings

if __name__ == "__main__":
    with SessionLocal() as db:
        deal_people, cedents = sync_deal_data(db)
        guidelines, deals_embedded = embed_all(db)
        pricings = ensure_pricings(db)
        referrals = ensure_referrals(db)
    print(f"Deals synced: {deal_people} people, {cedents} cedents, {guidelines} guideline sections, "
          f"{deals_embedded} deals embedded; {pricings} new pricings, {referrals} deals entered referral")
