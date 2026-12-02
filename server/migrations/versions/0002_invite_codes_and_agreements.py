"""QR 초대 코드(group_invite_codes)와 가입 약관 동의 기록(user_agreements) 테이블 추가

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-02 15:55:47.700868

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ### Alembic 자동 생성 ###
    op.create_table('user_agreements',
    sa.Column('user_id', sa.CHAR(length=36), nullable=False),
    sa.Column('item', sa.String(length=20), nullable=False),
    sa.Column('version', sa.String(length=20), nullable=False),
    sa.Column('agreed', sa.Boolean(), nullable=False),
    sa.Column('agreed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("item IN ('terms', 'privacy', 'recording_ai', 'camera', 'photo', 'notification')", name=op.f('ck_user_agreements_item')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_agreements_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'item', name=op.f('pk_user_agreements'))
    )
    op.create_table('group_invite_codes',
    sa.Column('code', sa.String(length=12), nullable=False),
    sa.Column('group_id', sa.CHAR(length=36), nullable=False),
    sa.Column('created_by', sa.CHAR(length=36), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_group_invite_codes_created_by_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['group_id'], ['groups.id'], name=op.f('fk_group_invite_codes_group_id_groups'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('code', name=op.f('pk_group_invite_codes'))
    )
    with op.batch_alter_table('group_invite_codes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_group_invite_codes_group_id'), ['group_id'], unique=False)

    # ### 자동 생성 끝 ###


def downgrade() -> None:
    """Downgrade schema."""
    # ### Alembic 자동 생성 ###
    with op.batch_alter_table('group_invite_codes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_group_invite_codes_group_id'))

    op.drop_table('group_invite_codes')
    op.drop_table('user_agreements')
    # ### 자동 생성 끝 ###
