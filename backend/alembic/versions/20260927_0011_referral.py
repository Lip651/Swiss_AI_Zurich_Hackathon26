"""referral: the phase after pricing (CUO or underwriter decision), repricing rounds

Revision ID: 0011_referral
Revises: 0010_pricing_scope
Create Date: 2026-09-27 18:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = '0011_referral'
down_revision: Union[str, None] = '0010_pricing_scope'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEAL_COLUMNS = [
    sa.Column('referral_result', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('referral_cuo', sa.Boolean(), nullable=True),
    sa.Column('referral_voluntary', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('referral_decision', sa.String(length=12), nullable=True),
    sa.Column('referral_decided_by', sa.String(length=120), nullable=True),
    sa.Column('referral_decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('referral_notes', sa.Text(), nullable=True),
    sa.Column('referral_round', sa.Integer(), server_default='0', nullable=False),
]
PRICING_COLUMNS = [
    sa.Column('round', sa.Integer(), server_default='1', nullable=False),
    sa.Column('boost', sa.String(length=8), nullable=True),
    sa.Column('repricing_reason', sa.Text(), nullable=True),
    sa.Column('rounds', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
]


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    for column in DEAL_COLUMNS:
        op.add_column('deals', column, if_not_exists=True)
    for column in PRICING_COLUMNS:
        op.add_column('pricings', column, if_not_exists=True)


def downgrade() -> None:
    for column in PRICING_COLUMNS:
        op.drop_column('pricings', column.name)
    for column in DEAL_COLUMNS:
        op.drop_column('deals', column.name)
