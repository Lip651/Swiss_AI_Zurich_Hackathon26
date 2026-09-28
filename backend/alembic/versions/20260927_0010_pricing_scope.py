"""pricing scope: a pricing covers a set of contracts (bundles) or a named part of one (splits); contract lines

Revision ID: 0010_pricing_scope
Revises: 0009_pricing_assist
Create Date: 2026-09-27 16:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = '0010_pricing_scope'
down_revision: Union[str, None] = '0009_pricing_assist'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    op.create_table('pricing_scope',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('pricing_id', sa.Uuid(), nullable=False),
    sa.Column('contract_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['contract_id'], ['deal_contracts.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['pricing_id'], ['pricings.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    if_not_exists=True,
    )
    op.create_index(op.f('ix_pricing_scope_contract_id'), 'pricing_scope', ['contract_id'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_pricing_scope_pricing_id'), 'pricing_scope', ['pricing_id'], unique=False, if_not_exists=True)
    jsonb_list = dict(server_default=sa.text("'[]'::jsonb"), nullable=False)
    op.add_column('deal_contracts', sa.Column('lines', postgresql.JSONB(astext_type=sa.Text()), **jsonb_list), if_not_exists=True)
    op.add_column('pricings', sa.Column('part', sa.String(length=80), nullable=True), if_not_exists=True)
    op.add_column('pricings', sa.Column('also_previous', postgresql.JSONB(astext_type=sa.Text()), **jsonb_list), if_not_exists=True)
    op.add_column('pricings', sa.Column('lines', postgresql.JSONB(astext_type=sa.Text()), **jsonb_list), if_not_exists=True)
    op.execute("ALTER TABLE pricings DROP CONSTRAINT IF EXISTS pricings_contract_id_key")
    op.create_index(op.f('ix_pricings_contract_id'), 'pricings', ['contract_id'], unique=False, if_not_exists=True)

    # Every existing pricing covers exactly its contract; its lines are its line of business.
    op.execute("""
        INSERT INTO pricing_scope (pricing_id, contract_id)
        SELECT p.id, p.contract_id FROM pricings p
        WHERE p.contract_id IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM pricing_scope s WHERE s.pricing_id = p.id)
    """)
    op.execute("""
        UPDATE pricings SET lines = jsonb_build_array(line_of_business)
        WHERE line_of_business IS NOT NULL AND lines = '[]'::jsonb
    """)


def downgrade() -> None:
    op.drop_index(op.f('ix_pricings_contract_id'), table_name='pricings')
    op.create_unique_constraint('pricings_contract_id_key', 'pricings', ['contract_id'])  # fails if a contract has several pricings
    for column in ('lines', 'also_previous', 'part'):
        op.drop_column('pricings', column)
    op.drop_column('deal_contracts', 'lines')
    op.drop_index(op.f('ix_pricing_scope_pricing_id'), table_name='pricing_scope')
    op.drop_index(op.f('ix_pricing_scope_contract_id'), table_name='pricing_scope')
    op.drop_table('pricing_scope')
