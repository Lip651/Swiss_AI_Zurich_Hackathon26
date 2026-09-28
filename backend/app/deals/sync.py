"""Load kb/deals/people.yaml and kb/deals/cedents.yaml into their tables (runs at container start).

The files in git are the source of truth; rows added in the database are kept, and so are the
weekly 1:1 slots once the CUO or admin changed them in the app.
"""

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Cedent, DealPerson


def _upsert(db: Session, model: type, key: str, rows: list[dict], keep: tuple[str, ...] = ()) -> int:
    """keep: fields the file only seeds; once set in the app, the app's value wins."""
    existing = {getattr(r, key): r for r in db.scalars(select(model))}
    for values in rows:
        row = existing.get(values[key]) or model(**{key: values[key]})
        for field, value in values.items():
            if field not in keep or getattr(row, field, None) is None:
                setattr(row, field, value)
        db.add(row)
    return len(rows)


def sync_deal_data(db: Session) -> tuple[int, int]:
    folder = settings.kb_dir / "deals"
    people = [{"countries": [], **p} for p in yaml.safe_load((folder / "people.yaml").read_text()) or []]
    cedents = [{"tier": "standard", "watch_list": False, **c} for c in yaml.safe_load((folder / "cedents.yaml").read_text()) or []]
    leads = [p["email"] for p in people if p.pop("pricing_lead", False)]  # pop from every entry, not just the first
    lead = leads[0] if leads else None
    counts = (_upsert(db, DealPerson, "email", people, keep=("meeting_weekday", "meeting_time")),
              _upsert(db, Cedent, "name", cedents))
    db.flush()
    # The file names the starting pricing lead; once someone holds the function in the app, it stays with them.
    has_lead = db.scalar(select(DealPerson).where(DealPerson.role == "actuary", DealPerson.is_pricing_lead.is_(True)))
    if lead and has_lead is None:
        for person in db.scalars(select(DealPerson).where(DealPerson.role == "actuary")):
            person.is_pricing_lead = person.email == lead
    db.commit()
    return counts
