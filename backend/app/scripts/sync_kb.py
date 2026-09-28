"""python -m app.scripts.sync_kb  (runs automatically when the backend container starts)"""

from app.db import SessionLocal
from app.deals.knowledge import embed_all
from app.deals.sync import sync_deal_data
from app.deals.referral_flow import ensure_all as ensure_referrals
from app.pricing.service import ensure_all as ensure_pricings
from app.kb.sync import sync_kb, sync_roster

if __name__ == "__main__":
    with SessionLocal() as db:
        synced, embedded = sync_kb(db)
        people = sync_roster(db)
        deal_people, cedents = sync_deal_data(db)
        guidelines, deals_embedded = embed_all(db)
        pricings = ensure_pricings(db)
        referrals = ensure_referrals(db)
    print(f"KB synced: {synced} documents, {embedded} newly embedded; roster: {people} people; "
          f"deals: {deal_people} people, {cedents} cedents, {guidelines} guideline sections, {deals_embedded} deals embedded; "
          f"{pricings} new pricings, {referrals} deals entered referral")
