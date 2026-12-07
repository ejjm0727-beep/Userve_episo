"""AI 쪽 지우기 대기: recording_sessions.ai_cleanup

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-03 14:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('recording_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('ai_cleanup', sa.String(length=10), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('recording_sessions', schema=None) as batch_op:
        batch_op.drop_column('ai_cleanup')
