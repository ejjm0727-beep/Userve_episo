"""AI 분석 연결: 세션의 AI 녹음 id·실패 문구, 화자의 AI 번호, 장면 후보의 관찰된 특징

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-02 17:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('recording_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('ai_recording_id', sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column('analysis_error', sa.String(length=200), nullable=True))
    with op.batch_alter_table('speakers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('ai_index', sa.Integer(), nullable=True))
    with op.batch_alter_table('scene_candidates', schema=None) as batch_op:
        batch_op.add_column(sa.Column('observed_features', sa.String(length=255), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('scene_candidates', schema=None) as batch_op:
        batch_op.drop_column('observed_features')
    with op.batch_alter_table('speakers', schema=None) as batch_op:
        batch_op.drop_column('ai_index')
    with op.batch_alter_table('recording_sessions', schema=None) as batch_op:
        batch_op.drop_column('analysis_error')
        batch_op.drop_column('ai_recording_id')
