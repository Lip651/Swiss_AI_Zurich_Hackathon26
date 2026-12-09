"""The deletes SQL Server won't cascade (see app/models.py), done in the same transaction instead.

The database itself cascades only from a deal: its contracts, files, chat, notifications and pricings
(with their scope) go with it. Not covered there, and done here:
  - a pricing deleted on its own: its notifications; later pricings pointing to it as previous_id
  - a contract deleted on its own (e.g. a deal's contracts replaced): the pricings created from it, and
    any pricing's scope row for it
  - a deal: other deals renewing it (renewal_of), later-year pricings pointing to its pricings

ORM deletes (session.delete, delete-orphan) are handled by the mapper events below. Bulk deletes must
go through delete_deals / delete_pricings.
"""

from sqlalchemy import Select, delete, event, select, update
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.models import Deal, DealContract, Notification, Pricing, PricingScope


def _release_pricings(conn: Connection, ids: Select) -> None:
    """Everything that points at these pricings without a database cascade (their scope does cascade)."""
    conn.execute(delete(Notification.__table__).where(Notification.pricing_id.in_(ids)))
    conn.execute(update(Pricing.__table__).where(Pricing.previous_id.in_(ids)).values(previous_id=None))


def _delete_contract_pricings(conn: Connection, contract_ids: Select) -> None:
    pricings = select(Pricing.id).where(Pricing.contract_id.in_(contract_ids))
    _release_pricings(conn, pricings)
    conn.execute(delete(PricingScope.__table__).where(PricingScope.contract_id.in_(contract_ids)))
    conn.execute(delete(Pricing.__table__).where(Pricing.contract_id.in_(contract_ids)))


def delete_pricings(db: Session, ids: Select) -> None:
    """Delete the pricings selected by `ids` (a SELECT of Pricing.id)."""
    conn = db.connection()
    _release_pricings(conn, ids)
    conn.execute(delete(Pricing.__table__).where(Pricing.id.in_(ids)))


def delete_deals(db: Session, ids: Select) -> None:
    """Delete the deals selected by `ids` (a SELECT of Deal.id); the database cascades the rest."""
    conn = db.connection()
    conn.execute(update(Deal.__table__).where(Deal.renewal_of.in_(ids)).values(renewal_of=None))
    _release_pricings(conn, select(Pricing.id).where(Pricing.deal_id.in_(ids)))
    conn.execute(delete(Deal.__table__).where(Deal.id.in_(ids)))


@event.listens_for(Pricing, "before_delete")
def _pricing_deleted(mapper, conn: Connection, target: Pricing) -> None:
    _release_pricings(conn, select(Pricing.id).where(Pricing.id == target.id))


@event.listens_for(DealContract, "before_delete")
def _contract_deleted(mapper, conn: Connection, target: DealContract) -> None:
    _delete_contract_pricings(conn, select(DealContract.id).where(DealContract.id == target.id))


@event.listens_for(Deal, "before_delete")
def _deal_deleted(mapper, conn: Connection, target: Deal) -> None:
    ids = select(Deal.id).where(Deal.id == target.id)
    conn.execute(update(Deal.__table__).where(Deal.renewal_of.in_(ids)).values(renewal_of=None))
    _release_pricings(conn, select(Pricing.id).where(Pricing.deal_id.in_(ids)))
