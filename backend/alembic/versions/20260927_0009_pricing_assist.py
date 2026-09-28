"""pricing assist: how a contract's earlier pricing was found, contract embeddings

Revision ID: 0009_pricing_assist
Revises: 0008_pricing
Create Date: 2026-09-27 14:00:00
"""
from typing import Sequence, Union

import pgvector.sqlalchemy
import sqlalchemy as sa
from alembic import op


revision: str = '0009_pricing_assist'
down_revision: Union[str, None] = '0008_pricing'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    op.add_column('pricings', sa.Column('previous_match', sa.String(length=10), nullable=True), if_not_exists=True)
    op.add_column('pricings', sa.Column('previous_similarity', sa.Float(), nullable=True), if_not_exists=True)
    op.add_column('pricings', sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(dim=1536), nullable=True), if_not_exists=True)
    op.add_column('pricings', sa.Column('embedded_hash', sa.String(length=64), nullable=True), if_not_exists=True)


def downgrade() -> None:
    for column in ('embedded_hash', 'embedding', 'previous_similarity', 'previous_match'):
        op.drop_column('pricings', column)
