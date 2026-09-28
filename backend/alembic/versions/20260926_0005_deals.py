"""deals: reinsurance deal triage (deals, contracts, files, deal roster, cedents, rules)

Revision ID: 0005_deals
Revises: 0004_work_lifecycle
Create Date: 2026-09-26 09:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0005_deals'
down_revision: Union[str, None] = '0004_work_lifecycle'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    op.create_table('cedents',
    sa.Column('name', sa.String(length=160), nullable=False),
    sa.Column('country', sa.String(length=2), nullable=False),
    sa.Column('tier', sa.String(length=10), server_default='standard', nullable=False),
    sa.Column('watch_list', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.PrimaryKeyConstraint('name'),
    if_not_exists=True,
    )
    op.create_table('deal_people',
    sa.Column('email', sa.String(length=120), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('role', sa.String(length=12), nullable=False),
    sa.Column('countries', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.PrimaryKeyConstraint('email'),
    if_not_exists=True,
    )
    op.create_table('deal_rules',
    sa.Column('id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('version', sa.Integer(), server_default='1', nullable=False),
    sa.Column('rules', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('updated_by', sa.String(length=120), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    if_not_exists=True,
    )
    op.create_table('deals',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('number', sa.Integer(), sa.Identity(always=False), nullable=False),
    sa.Column('source', sa.String(length=10), server_default='manual', nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('cedent', sa.String(length=160), nullable=False),
    sa.Column('broker', sa.String(length=160), nullable=True),
    sa.Column('countries', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('underwriting_year', sa.Integer(), nullable=True),
    sa.Column('inception', sa.Date(), nullable=True),
    sa.Column('expiry', sa.Date(), nullable=True),
    sa.Column('quote_deadline', sa.Date(), nullable=True),
    sa.Column('multi_year', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('line_of_business', sa.String(length=40), nullable=True),
    sa.Column('business_type', sa.String(length=12), server_default='treaty', nullable=False),
    sa.Column('new_business', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('retro', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('submission_text', sa.Text(), server_default='', nullable=False),
    sa.Column('renewal_of', sa.Uuid(), nullable=True),
    sa.Column('status', sa.String(length=24), server_default='received', nullable=False),
    sa.Column('underwriter', sa.String(length=120), nullable=True),
    sa.Column('created_by', sa.String(length=120), nullable=False),
    sa.Column('gate_result', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('triage_required', sa.Boolean(), nullable=True),
    sa.Column('cuo_decision', sa.String(length=30), nullable=True),
    sa.Column('cuo_conditions', sa.Text(), nullable=True),
    sa.Column('cuo_notes', sa.Text(), nullable=True),
    sa.Column('decided_by', sa.String(length=120), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('decline_reason', sa.Text(), nullable=True),
    sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('ready_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('priority_score', sa.Float(), nullable=True),
    sa.Column('priority_factors', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('priority_on', sa.Date(), nullable=True),
    sa.Column('activity', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['renewal_of'], ['deals.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('number'),
    if_not_exists=True,
    )
    op.create_index(op.f('ix_deals_cedent'), 'deals', ['cedent'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_deals_priority_score'), 'deals', ['priority_score'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_deals_source'), 'deals', ['source'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_deals_status'), 'deals', ['status'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_deals_underwriter'), 'deals', ['underwriter'], unique=False, if_not_exists=True)
    op.create_table('deal_contracts',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('deal_id', sa.Uuid(), nullable=False),
    sa.Column('layer', sa.Integer(), server_default='1', nullable=False),
    sa.Column('structure', sa.String(length=20), nullable=False),
    sa.Column('limit_amount', sa.Float(), nullable=False),
    sa.Column('retention_amount', sa.Float(), server_default='0', nullable=False),
    sa.Column('premium_amount', sa.Float(), nullable=False),
    sa.Column('currency', sa.String(length=3), nullable=False),
    sa.Column('share_pct', sa.Float(), nullable=False),
    sa.Column('commission_pct', sa.Float(), nullable=True),
    sa.Column('profit_commission_pct', sa.Float(), nullable=True),
    sa.Column('unlimited_reinstatements', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('deviations', sa.Text(), nullable=True),
    sa.Column('limit_share_eur', sa.Float(), server_default='0', nullable=False),
    sa.Column('premium_share_eur', sa.Float(), server_default='0', nullable=False),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    if_not_exists=True,
    )
    op.create_index(op.f('ix_deal_contracts_deal_id'), 'deal_contracts', ['deal_id'], unique=False, if_not_exists=True)
    op.create_table('deal_files',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('deal_id', sa.Uuid(), nullable=False),
    sa.Column('filename', sa.String(length=255), nullable=False),
    sa.Column('content_type', sa.String(length=120), nullable=False),
    sa.Column('size', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('data', sa.LargeBinary(), nullable=True),
    sa.Column('uploaded_by', sa.String(length=120), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    if_not_exists=True,
    )
    op.create_index(op.f('ix_deal_files_deal_id'), 'deal_files', ['deal_id'], unique=False, if_not_exists=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_deal_files_deal_id'), table_name='deal_files')
    op.drop_table('deal_files')
    op.drop_index(op.f('ix_deal_contracts_deal_id'), table_name='deal_contracts')
    op.drop_table('deal_contracts')
    op.drop_index(op.f('ix_deals_underwriter'), table_name='deals')
    op.drop_index(op.f('ix_deals_status'), table_name='deals')
    op.drop_index(op.f('ix_deals_source'), table_name='deals')
    op.drop_index(op.f('ix_deals_priority_score'), table_name='deals')
    op.drop_index(op.f('ix_deals_cedent'), table_name='deals')
    op.drop_table('deals')
    op.drop_table('deal_rules')
    op.drop_table('deal_people')
    op.drop_table('cedents')
