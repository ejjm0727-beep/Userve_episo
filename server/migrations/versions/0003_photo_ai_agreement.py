"""가입 약관에 '프로필 사진 AI 참고'(photo_ai) 항목 추가: user_agreements.item 허용값 변경

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-02 16:40:00

"""
from typing import Sequence, Union

from alembic import op


revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD = "item IN ('terms', 'privacy', 'recording_ai', 'camera', 'photo', 'notification')"
NEW = "item IN ('terms', 'privacy', 'recording_ai', 'photo_ai', 'camera', 'photo', 'notification')"


def _replace_check(sql: str) -> None:
    # sqlite(테스트)는 제약 조건을 바로 못 바꿔서 batch 모드로 표를 다시 만든다. MySQL 은 ALTER 로 바꾼다.
    with op.batch_alter_table('user_agreements', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('ck_user_agreements_item'), type_='check')
        batch_op.create_check_constraint('item', sql)


def upgrade() -> None:
    _replace_check(NEW)


def downgrade() -> None:
    op.execute("DELETE FROM user_agreements WHERE item = 'photo_ai'")
    _replace_check(OLD)
