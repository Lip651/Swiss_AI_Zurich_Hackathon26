"""offer: quotation, FOTs, written and signed lines, SAP registration

Revision ID: 0012_offer
Revises: 0011_referral
Create Date: 2026-09-27 20:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = '0012_offer'
down_revision: Union[str, None] = '0011_referral'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CONTRACT_COLUMNS = [sa.Column(name, sa.Float(), nullable=True) for name in ('quoted_share', 'fot_share', 'written_share', 'signed_share')]
DEAL_COLUMNS = [
    sa.Column('quoted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('quote_note', sa.Text(), nullable=True),
    sa.Column('fot_received_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('fot_note', sa.Text(), nullable=True),
    sa.Column('offer_deadline', sa.Date(), nullable=True),
    sa.Column('fot_repricing_referral', sa.Boolean(), nullable=True),
    sa.Column('written_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('write_note', sa.Text(), nullable=True),
    sa.Column('response_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sap_exported_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sap_registered_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sap_registered_by', sa.String(length=120), nullable=True),
]


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    for column in CONTRACT_COLUMNS:
        op.add_column('deal_contracts', column, if_not_exists=True)
    for column in DEAL_COLUMNS:
        op.add_column('deals', column, if_not_exists=True)


def downgrade() -> None:
    for column in DEAL_COLUMNS:
        op.drop_column('deals', column.name)
    for column in CONTRACT_COLUMNS:
        op.drop_column('deal_contracts', column.name)
