"""deal meetings: underwriters' weekly 1:1 with the CUO, ad-hoc triage slots

Revision ID: 0006_deal_meetings
Revises: 0005_deals
Create Date: 2026-09-26 11:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = '0006_deal_meetings'
down_revision: Union[str, None] = '0005_deals'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Additive and idempotent, like the earlier migrations (the Supabase database is shared).
    op.add_column('deal_people', sa.Column('meeting_weekday', sa.Integer(), nullable=True), if_not_exists=True)
    op.add_column('deal_people', sa.Column('meeting_time', sa.String(length=5), nullable=True), if_not_exists=True)
    op.add_column('deals', sa.Column('adhoc_meeting_at', sa.DateTime(timezone=True), nullable=True), if_not_exists=True)
    op.add_column('deals', sa.Column('adhoc_booked_by', sa.String(length=120), nullable=True), if_not_exists=True)


def downgrade() -> None:
    op.drop_column('deals', 'adhoc_booked_by')
    op.drop_column('deals', 'adhoc_meeting_at')
    op.drop_column('deal_people', 'meeting_time')
    op.drop_column('deal_people', 'meeting_weekday')
