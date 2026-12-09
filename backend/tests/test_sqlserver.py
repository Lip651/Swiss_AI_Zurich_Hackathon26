"""Against a real SQL Server 2025 / Azure SQL with the demo data loaded (CI's `sqlserver` job):

    python -m app.scripts.init_db && python -m app.scripts.sync_kb && python -m app.scripts.seed_deals
    SQLSERVER_TESTS=1 pytest tests/test_sqlserver.py

Covers what the unit tests can't: the T-SQL the queries compile to, the VECTOR type, JSON filters and
the deletes SQL Server won't cascade (app/cascade.py)."""

import math
import os
import random

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import SessionLocal
from app.deals import knowledge, service
from app.main import app
from app.models import Deal, DealContract, DealGuideline, DealPerson, Notification, Pricing, PricingScope

pytestmark = pytest.mark.skipif(os.environ.get("SQLSERVER_TESTS") != "1", reason="needs SQL Server with the demo data")

client = TestClient(app)


def unit(seed: int, dim: int = 1536) -> list[float]:
    r = random.Random(seed)
    v = [r.gauss(0, 1) for _ in range(dim)]
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


def test_every_person_can_open_every_list():
    people = client.get("/api/deals/people").json()
    assert people, "load the demo data first"
    for person in people:
        who = {"as_user": person["email"]}
        for path in ("/api/deals", "/api/deals/meetings", "/api/deals/insights", "/api/pricing", "/api/pricing/insights",
                     "/api/notifications", "/api/messages/channels", "/api/workload", "/api/knowledge"):
            expected = 403 if path == "/api/knowledge" and person["role"] != "admin" else 200  # the knowledge base is the admin's
            assert client.get(path, params=who).status_code == expected, (path, person["email"])
        for sort in ("priority_score", "quote_deadline", "number"):
            assert client.get("/api/deals", params={**who, "sort": sort, "view": "all", "offset": 5}).status_code == 200
        for sort in ("priority_score", "due_date", "number"):
            assert client.get("/api/pricing", params={**who, "sort": sort, "view": "all", "q": "re"}).status_code == 200
        found = client.get("/api/deals/contract-candidates", params={**who, "name": "Property Cat XL", "cedent": "Lago", "structure": "xl_cat",
                                                                  "countries": ["IT", "FR"], "lines": ["Property"]})
        assert found.status_code == 200 and all(c["score"] >= knowledge.CANDIDATE_MIN for c in found.json())


def test_underwriters_see_only_their_countries():
    for person in client.get("/api/deals/people").json():
        if person["role"] != "underwriter":
            continue
        items = client.get("/api/deals", params={"as_user": person["email"], "view": "all", "include_closed": True,
                                                 "limit": 200}).json()["items"]
        assert all(set(d["countries"]) & set(person["countries"]) for d in items)


def test_vectors_round_trip_and_rank(db):
    deals = db.scalars(select(Deal).where(Deal.status.in_(knowledge.CLOSED)).order_by(Deal.number).limit(3)).all()
    assert len(deals) == 3
    target = db.scalar(select(Deal).where(Deal.id.not_in([d.id for d in deals])).order_by(Deal.number))
    near = [0.9 * a + 0.1 * b for a, b in zip(unit(1), unit(2))]
    for deal, vector in zip(deals, (near, unit(3), unit(4))):
        deal.content_embedding = vector
    target.content_embedding = unit(1)
    db.commit()

    stored = db.scalar(select(Deal.content_embedding).where(Deal.id == deals[0].id))
    assert len(stored) == 1536 and abs(stored[0] - near[0]) < 1e-6  # float32

    admin = db.scalar(select(DealPerson).where(DealPerson.role == "admin"))
    knowledge.SIMILAR_MIN, saved = -1.0, knowledge.SIMILAR_MIN
    try:
        ranked = knowledge.similar_deals(db, target, admin, k=3)
    finally:
        knowledge.SIMILAR_MIN = saved
    assert ranked[0][0].id == deals[0].id and ranked[0][1] > 0.9

    guideline = db.scalars(select(DealGuideline)).first()
    guideline.embedding = unit(7)
    db.commit()
    found = knowledge.search_guidelines(db, "anything", k=1, vector=unit(7))
    assert found and found[0].ref_id == guideline.ref_id and found[0].similarity == pytest.approx(1, abs=1e-3)


def test_removing_contracts_removes_their_pricings(db):
    """What ON DELETE CASCADE from deal_contracts did in Postgres, now app/cascade.py. Saving the same
    programs with their ids keeps everything; saving them without ids replaces the contracts."""
    pricing = db.scalar(select(Pricing).where(Pricing.source == "demo", Pricing.contract_id.is_not(None)).order_by(Pricing.number))
    deal = db.get(Deal, pricing.deal_id)
    contract_ids = [c.id for c in deal.contracts]
    rules, _ = service.load_rules(db)
    service.set_programs(deal, service.programs_in(deal), rules)
    db.commit()
    assert db.scalar(select(func.count()).select_from(Pricing).where(Pricing.contract_id.in_(contract_ids))) > 0
    service.set_programs(deal, service.programs_in(deal, keep_ids=False), rules)
    db.commit()
    assert db.scalar(select(func.count()).select_from(DealContract).where(DealContract.id.in_(contract_ids))) == 0
    assert db.scalar(select(func.count()).select_from(Pricing).where(Pricing.contract_id.in_(contract_ids))) == 0
    assert db.scalar(select(func.count()).select_from(PricingScope).where(PricingScope.contract_id.in_(contract_ids))) == 0
    assert db.scalar(select(func.count()).select_from(Notification).where(Notification.pricing_id == pricing.id)) == 0
