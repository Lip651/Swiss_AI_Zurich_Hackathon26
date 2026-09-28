"""deal ai: deal embeddings, stored triage briefing, underwriting guidelines

Revision ID: 0007_deal_ai
Revises: 0006_deal_meetings
Create Date: 2026-09-26 12:00:00
"""
from typing import Sequence, Union

import pgvector.sqlalchemy
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = '0007_deal_ai'
down_revision: Union[str, None] = '0006_deal_meetings'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    op.create_table('deal_guidelines',
    sa.Column('ref_id', sa.String(length=80), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(dim=1536), nullable=True),
    sa.PrimaryKeyConstraint('ref_id'),
    if_not_exists=True,
    )
    op.add_column('deals', sa.Column('identity_embedding', pgvector.sqlalchemy.vector.VECTOR(dim=1536), nullable=True), if_not_exists=True)
    op.add_column('deals', sa.Column('content_embedding', pgvector.sqlalchemy.vector.VECTOR(dim=1536), nullable=True), if_not_exists=True)
    op.add_column('deals', sa.Column('embedded_hash', sa.String(length=64), nullable=True), if_not_exists=True)
    op.add_column('deals', sa.Column('briefing', postgresql.JSONB(astext_type=sa.Text()), nullable=True), if_not_exists=True)
    op.add_column('deals', sa.Column('briefing_at', sa.DateTime(timezone=True), nullable=True), if_not_exists=True)
    op.add_column('deals', sa.Column('briefing_model', sa.String(length=80), nullable=True), if_not_exists=True)


def downgrade() -> None:
    for column in ('briefing_model', 'briefing_at', 'briefing', 'embedded_hash', 'content_embedding', 'identity_embedding'):
        op.drop_column('deals', column)
    op.drop_table('deal_guidelines')
