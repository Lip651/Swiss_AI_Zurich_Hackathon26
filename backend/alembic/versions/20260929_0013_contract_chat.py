"""contract chat: a small chat per contract of a deal

Revision ID: 0013_contract_chat
Revises: 0012_offer
Create Date: 2026-09-29 10:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = '0013_contract_chat'
down_revision: Union[str, None] = '0012_offer'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    op.create_table(
        'deal_chat_messages',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('deal_id', sa.Uuid(), nullable=False),
        sa.Column('structure', sa.String(length=20), nullable=False),
        sa.Column('author', sa.String(length=120), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_index(op.f('ix_deal_chat_messages_deal_id'), 'deal_chat_messages', ['deal_id'], unique=False, if_not_exists=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_deal_chat_messages_deal_id'), table_name='deal_chat_messages')
    op.drop_table('deal_chat_messages')
