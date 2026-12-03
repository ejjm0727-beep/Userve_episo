"""AI 웹툰 연결: 회차의 완성 그림·샘플 여부·실패 문구·AI 장면 번호·요청 시각, 장면 후보의 AI 웹툰 주인 회차

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-03 14:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('episodes', schema=None) as batch_op:
        batch_op.add_column(sa.Column('image_key', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('image_sample', sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column('generation_error', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('ai_rank', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('ai_requested_at', sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table('scene_candidates', schema=None) as batch_op:
        batch_op.add_column(sa.Column('ai_webtoon_episode_id', sa.String(length=36), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('scene_candidates', schema=None) as batch_op:
        batch_op.drop_column('ai_webtoon_episode_id')
    with op.batch_alter_table('episodes', schema=None) as batch_op:
        batch_op.drop_column('ai_requested_at')
        batch_op.drop_column('ai_rank')
        batch_op.drop_column('generation_error')
        batch_op.drop_column('image_sample')
        batch_op.drop_column('image_key')
