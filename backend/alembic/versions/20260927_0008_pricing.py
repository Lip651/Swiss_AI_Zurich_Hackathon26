"""pricing: one pricing per contract, the two actuaries' loop, in-app notifications, pricing lead

Revision ID: 0008_pricing
Revises: 0007_deal_ai
Create Date: 2026-09-27 09:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0008_pricing'
down_revision: Union[str, None] = '0007_deal_ai'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    op.create_table('pricings',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('number', sa.Integer(), sa.Identity(always=False), nullable=False),
    sa.Column('source', sa.String(length=10), server_default='live', nullable=False),
    sa.Column('deal_id', sa.Uuid(), nullable=True),
    sa.Column('contract_id', sa.Uuid(), nullable=True),
    sa.Column('previous_id', sa.Uuid(), nullable=True),
    sa.Column('cedent', sa.String(length=160), nullable=False),
    sa.Column('programme', sa.Text(), nullable=False),
    sa.Column('line_of_business', sa.String(length=40), nullable=True),
    sa.Column('countries', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('cedent_country', sa.String(length=2), nullable=True),
    sa.Column('structure', sa.String(length=20), nullable=False),
    sa.Column('layer', sa.Integer(), server_default='1', nullable=False),
    sa.Column('underwriting_year', sa.Integer(), nullable=True),
    sa.Column('new_business', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('premium_share_eur', sa.Float(), server_default='0', nullable=False),
    sa.Column('limit_share_eur', sa.Float(), server_default='0', nullable=False),
    sa.Column('underwriter', sa.String(length=120), nullable=True),
    sa.Column('status', sa.String(length=12), server_default='to_assign', nullable=False),
    sa.Column('suggested_type', sa.String(length=14), nullable=True),
    sa.Column('pricing_type', sa.String(length=14), nullable=True),
    sa.Column('first_actuary', sa.String(length=120), nullable=True),
    sa.Column('reviewer', sa.String(length=120), nullable=True),
    sa.Column('first_status', sa.String(length=16), server_default='not_started', nullable=False),
    sa.Column('review_status', sa.String(length=10), nullable=True),
    sa.Column('assigned_by', sa.String(length=120), nullable=True),
    sa.Column('assigned_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('first_started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('handed_over_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('first_done_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('review_started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('review_done_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('due_date', sa.Date(), nullable=True),
    sa.Column('quote_deadline', sa.Date(), nullable=True),
    sa.Column('priority_score', sa.Float(), nullable=True),
    sa.Column('priority_factors', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('priority_on', sa.Date(), nullable=True),
    sa.Column('activity', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['contract_id'], ['deal_contracts.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['previous_id'], ['pricings.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('contract_id'),
    sa.UniqueConstraint('number'),
    if_not_exists=True,
    )
    op.create_index(op.f('ix_pricings_cedent'), 'pricings', ['cedent'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_cedent_country'), 'pricings', ['cedent_country'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_deal_id'), 'pricings', ['deal_id'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_first_actuary'), 'pricings', ['first_actuary'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_line_of_business'), 'pricings', ['line_of_business'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_priority_score'), 'pricings', ['priority_score'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_reviewer'), 'pricings', ['reviewer'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_source'), 'pricings', ['source'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_status'), 'pricings', ['status'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricings_underwriter'), 'pricings', ['underwriter'], unique=False, if_not_exists=True)
    op.create_table('notifications',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('recipient', sa.String(length=120), nullable=False),
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('body', sa.Text(), server_default='', nullable=False),
    sa.Column('link', sa.String(length=200), nullable=True),
    sa.Column('deal_id', sa.Uuid(), nullable=True),
    sa.Column('pricing_id', sa.Uuid(), nullable=True),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['pricing_id'], ['pricings.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    if_not_exists=True,
    )
    op.create_index(op.f('ix_notifications_created_at'), 'notifications', ['created_at'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_notifications_recipient'), 'notifications', ['recipient'], unique=False, if_not_exists=True)
    op.add_column('deal_people', sa.Column('is_pricing_lead', sa.Boolean(), server_default=sa.text('false'), nullable=False), if_not_exists=True)
    op.add_column('deal_people', sa.Column('capacity', sa.Integer(), server_default='6', nullable=False), if_not_exists=True)
    op.add_column('deals', sa.Column('pricing_due_date', sa.Date(), nullable=True), if_not_exists=True)


def downgrade() -> None:
    op.drop_column('deals', 'pricing_due_date')
    op.drop_column('deal_people', 'capacity')
    op.drop_column('deal_people', 'is_pricing_lead')
    op.drop_index(op.f('ix_notifications_recipient'), table_name='notifications')
    op.drop_index(op.f('ix_notifications_created_at'), table_name='notifications')
    op.drop_table('notifications')
    op.drop_index(op.f('ix_pricings_underwriter'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_status'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_source'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_reviewer'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_priority_score'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_line_of_business'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_first_actuary'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_deal_id'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_cedent_country'), table_name='pricings')
    op.drop_index(op.f('ix_pricings_cedent'), table_name='pricings')
    op.drop_table('pricings')
