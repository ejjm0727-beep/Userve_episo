"""초기 테이블 17개 생성 (docs/erd.md v0.2) + 기본 그림체 3종

Revision ID: 0001
Revises: 
Create Date: 2026-11-25 16:30:55.668026

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ### Alembic 자동 생성 ###
    op.create_table('comic_styles',
    sa.Column('key', sa.String(length=30), nullable=False),
    sa.Column('name', sa.String(length=30), nullable=False),
    sa.Column('description', sa.String(length=100), nullable=False),
    sa.Column('image', sa.String(length=255), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('key', name=op.f('pk_comic_styles'))
    )
    op.create_table('users',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('display_name', sa.String(length=12), nullable=False),
    sa.Column('handle', sa.String(length=40), nullable=True),
    sa.Column('notifications_enabled', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('handle', name=op.f('uq_users_handle'))
    )
    op.create_table('auth_identities',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('user_id', sa.CHAR(length=36), nullable=False),
    sa.Column('provider', sa.String(length=20), nullable=False),
    sa.Column('provider_subject', sa.String(length=255), nullable=False),
    sa.Column('secret_hash', sa.String(length=255), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("provider IN ('device', 'password')", name=op.f('ck_auth_identities_provider')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_auth_identities_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_auth_identities')),
    sa.UniqueConstraint('provider', 'provider_subject', name='uq_auth_identities_provider_subject')
    )
    with op.batch_alter_table('auth_identities', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_auth_identities_user_id'), ['user_id'], unique=False)

    op.create_table('friend_nicknames',
    sa.Column('owner_id', sa.CHAR(length=36), nullable=False),
    sa.Column('friend_id', sa.CHAR(length=36), nullable=False),
    sa.Column('nickname', sa.String(length=12), nullable=False),
    sa.ForeignKeyConstraint(['friend_id'], ['users.id'], name=op.f('fk_friend_nicknames_friend_id_users'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], name=op.f('fk_friend_nicknames_owner_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('owner_id', 'friend_id', name=op.f('pk_friend_nicknames'))
    )
    op.create_table('friendships',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('requester_id', sa.CHAR(length=36), nullable=False),
    sa.Column('addressee_id', sa.CHAR(length=36), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('responded_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('pending', 'accepted', 'declined', 'removed')", name=op.f('ck_friendships_status')),
    sa.ForeignKeyConstraint(['addressee_id'], ['users.id'], name=op.f('fk_friendships_addressee_id_users'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['requester_id'], ['users.id'], name=op.f('fk_friendships_requester_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_friendships'))
    )
    with op.batch_alter_table('friendships', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_friendships_addressee_id'), ['addressee_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_friendships_requester_id'), ['requester_id'], unique=False)

    op.create_table('groups',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('name', sa.String(length=20), nullable=False),
    sa.Column('headline_1', sa.String(length=20), nullable=False),
    sa.Column('headline_2', sa.String(length=20), nullable=False),
    sa.Column('cover_index', sa.Integer(), nullable=False),
    sa.Column('last_episode_no', sa.Integer(), nullable=False),
    sa.Column('created_by', sa.CHAR(length=36), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_groups_created_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_groups'))
    )
    op.create_table('profile_photos',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('user_id', sa.CHAR(length=36), nullable=False),
    sa.Column('storage_key', sa.String(length=255), nullable=False),
    sa.Column('ai_reference_consented_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_profile_photos_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_profile_photos'))
    )
    with op.batch_alter_table('profile_photos', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_profile_photos_user_id'), ['user_id'], unique=False)

    op.create_table('group_members',
    sa.Column('group_id', sa.CHAR(length=36), nullable=False),
    sa.Column('user_id', sa.CHAR(length=36), nullable=False),
    sa.Column('role', sa.String(length=10), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('invited_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('joined_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("role IN ('owner', 'member')", name=op.f('ck_group_members_role')),
    sa.CheckConstraint("status IN ('invited', 'joined', 'declined', 'left')", name=op.f('ck_group_members_status')),
    sa.ForeignKeyConstraint(['group_id'], ['groups.id'], name=op.f('fk_group_members_group_id_groups'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_group_members_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('group_id', 'user_id', name=op.f('pk_group_members'))
    )
    op.create_table('recording_sessions',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('group_id', sa.CHAR(length=36), nullable=False),
    sa.Column('created_by', sa.CHAR(length=36), nullable=True),
    sa.Column('duration_limit_sec', sa.Integer(), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('waiting_consent', 'ready', 'recording', 'uploaded', 'analyzing', 'analyzed', 'failed', 'discarded')", name=op.f('ck_recording_sessions_status')),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_recording_sessions_created_by_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['group_id'], ['groups.id'], name=op.f('fk_recording_sessions_group_id_groups'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_recording_sessions'))
    )
    with op.batch_alter_table('recording_sessions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_recording_sessions_group_id'), ['group_id'], unique=False)

    op.create_table('recordings',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('session_id', sa.CHAR(length=36), nullable=False),
    sa.Column('storage_key', sa.String(length=255), nullable=False),
    sa.Column('content_type', sa.String(length=50), nullable=False),
    sa.Column('size_bytes', sa.Integer(), nullable=False),
    sa.Column('duration_ms', sa.Integer(), nullable=False),
    sa.Column('uploaded_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('delete_after', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['session_id'], ['recording_sessions.id'], name=op.f('fk_recordings_session_id_recording_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_recordings')),
    sa.UniqueConstraint('session_id', name=op.f('uq_recordings_session_id'))
    )
    with op.batch_alter_table('recordings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_recordings_delete_after'), ['delete_after'], unique=False)

    op.create_table('scene_candidates',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('session_id', sa.CHAR(length=36), nullable=False),
    sa.Column('rank', sa.Integer(), nullable=False),
    sa.Column('start_ms', sa.Integer(), nullable=False),
    sa.Column('end_ms', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=60), nullable=False),
    sa.Column('quote', sa.Text(), nullable=False),
    sa.Column('rationale', sa.Text(), nullable=False),
    sa.Column('source', sa.String(length=20), nullable=False),
    sa.Column('model_version', sa.String(length=50), nullable=False),
    sa.ForeignKeyConstraint(['session_id'], ['recording_sessions.id'], name=op.f('fk_scene_candidates_session_id_recording_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_scene_candidates'))
    )
    with op.batch_alter_table('scene_candidates', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_scene_candidates_session_id'), ['session_id'], unique=False)

    op.create_table('session_participants',
    sa.Column('session_id', sa.CHAR(length=36), nullable=False),
    sa.Column('user_id', sa.CHAR(length=36), nullable=False),
    sa.Column('consent_status', sa.String(length=10), nullable=False),
    sa.Column('consented_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("consent_status IN ('pending', 'agreed', 'declined', 'withdrawn')", name=op.f('ck_session_participants_consent_status')),
    sa.ForeignKeyConstraint(['session_id'], ['recording_sessions.id'], name=op.f('fk_session_participants_session_id_recording_sessions'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_session_participants_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('session_id', 'user_id', name=op.f('pk_session_participants'))
    )
    op.create_table('speakers',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('session_id', sa.CHAR(length=36), nullable=False),
    sa.Column('label', sa.String(length=1), nullable=False),
    sa.Column('user_id', sa.CHAR(length=36), nullable=True),
    sa.Column('sample_text', sa.String(length=200), nullable=False),
    sa.CheckConstraint("label IN ('A', 'B', 'C', 'D')", name=op.f('ck_speakers_label')),
    sa.ForeignKeyConstraint(['session_id'], ['recording_sessions.id'], name=op.f('fk_speakers_session_id_recording_sessions'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_speakers_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_speakers')),
    sa.UniqueConstraint('session_id', 'label', name='uq_speakers_session_label')
    )
    op.create_table('transcript_segments',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('session_id', sa.CHAR(length=36), nullable=False),
    sa.Column('speaker_label', sa.String(length=1), nullable=False),
    sa.Column('start_ms', sa.Integer(), nullable=False),
    sa.Column('end_ms', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['session_id'], ['recording_sessions.id'], name=op.f('fk_transcript_segments_session_id_recording_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_transcript_segments'))
    )
    with op.batch_alter_table('transcript_segments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_transcript_segments_session_id'), ['session_id'], unique=False)

    op.create_table('episodes',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('group_id', sa.CHAR(length=36), nullable=False),
    sa.Column('session_id', sa.CHAR(length=36), nullable=True),
    sa.Column('scene_candidate_id', sa.CHAR(length=36), nullable=True),
    sa.Column('episode_no', sa.Integer(), nullable=True),
    sa.Column('title', sa.String(length=30), nullable=False),
    sa.Column('style_key', sa.String(length=30), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('visibility', sa.String(length=10), nullable=False),
    sa.Column('created_by', sa.CHAR(length=36), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('saved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('generating', 'ready', 'saved', 'failed')", name=op.f('ck_episodes_status')),
    sa.CheckConstraint("visibility IN ('group', 'private', 'public')", name=op.f('ck_episodes_visibility')),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_episodes_created_by_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['group_id'], ['groups.id'], name=op.f('fk_episodes_group_id_groups'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['scene_candidate_id'], ['scene_candidates.id'], name=op.f('fk_episodes_scene_candidate_id_scene_candidates'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['session_id'], ['recording_sessions.id'], name=op.f('fk_episodes_session_id_recording_sessions'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['style_key'], ['comic_styles.key'], name=op.f('fk_episodes_style_key_comic_styles')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_episodes')),
    sa.UniqueConstraint('group_id', 'episode_no', name='uq_episodes_group_episode_no')
    )
    with op.batch_alter_table('episodes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_episodes_group_id'), ['group_id'], unique=False)

    op.create_table('segment_observations',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('segment_id', sa.CHAR(length=36), nullable=False),
    sa.Column('feature', sa.String(length=20), nullable=False),
    sa.Column('value', sa.Float(), nullable=False),
    sa.CheckConstraint("feature IN ('volume', 'laughter', 'overlap', 'speech_rate', 'pause')", name=op.f('ck_segment_observations_feature')),
    sa.ForeignKeyConstraint(['segment_id'], ['transcript_segments.id'], name=op.f('fk_segment_observations_segment_id_transcript_segments'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_segment_observations'))
    )
    with op.batch_alter_table('segment_observations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_segment_observations_segment_id'), ['segment_id'], unique=False)

    op.create_table('panels',
    sa.Column('id', sa.CHAR(length=36), nullable=False),
    sa.Column('episode_id', sa.CHAR(length=36), nullable=False),
    sa.Column('panel_order', sa.Integer(), nullable=False),
    sa.Column('speaker_user_id', sa.CHAR(length=36), nullable=True),
    sa.Column('dialogue', sa.String(length=100), nullable=False),
    sa.Column('scene_desc', sa.String(length=200), nullable=False),
    sa.Column('image_key', sa.String(length=255), nullable=True),
    sa.Column('edited_by_user', sa.Boolean(), nullable=False),
    sa.CheckConstraint('panel_order BETWEEN 1 AND 4', name=op.f('ck_panels_panel_order')),
    sa.ForeignKeyConstraint(['episode_id'], ['episodes.id'], name=op.f('fk_panels_episode_id_episodes'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['speaker_user_id'], ['users.id'], name=op.f('fk_panels_speaker_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_panels')),
    sa.UniqueConstraint('episode_id', 'panel_order', name='uq_panels_episode_order')
    )
    # ### 자동 생성 끝 ###
    # 기본 그림체 (데이터로 관리하는 정의. 앱 assets/images/styles 와 같은 키)
    op.bulk_insert(
        sa.table("comic_styles", sa.column("key", sa.String), sa.column("name", sa.String),
                 sa.column("description", sa.String), sa.column("image", sa.String),
                 sa.column("active", sa.Boolean)),
        [
            {"key": "retro-anime", "name": "레트로 애니툰", "description": "따뜻한 필름 색감과 클래식한 선",
             "image": "styles/retro-anime.png", "active": True},
            {"key": "kitsch-doodle", "name": "키치 낙서툰", "description": "크레용 질감과 발랄한 낙서",
             "image": "styles/kitsch-doodle.png", "active": True},
            {"key": "3d-anime", "name": "3D 애니툰", "description": "입체적인 캐릭터와 포근한 조명",
             "image": "styles/3d-anime.png", "active": True},
        ],
    )


def downgrade() -> None:
    """Downgrade schema."""
    # ### Alembic 자동 생성 ###
    op.drop_table('panels')
    with op.batch_alter_table('segment_observations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_segment_observations_segment_id'))

    op.drop_table('segment_observations')
    with op.batch_alter_table('episodes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_episodes_group_id'))

    op.drop_table('episodes')
    with op.batch_alter_table('transcript_segments', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_transcript_segments_session_id'))

    op.drop_table('transcript_segments')
    op.drop_table('speakers')
    op.drop_table('session_participants')
    with op.batch_alter_table('scene_candidates', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_scene_candidates_session_id'))

    op.drop_table('scene_candidates')
    with op.batch_alter_table('recordings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_recordings_delete_after'))

    op.drop_table('recordings')
    with op.batch_alter_table('recording_sessions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_recording_sessions_group_id'))

    op.drop_table('recording_sessions')
    op.drop_table('group_members')
    with op.batch_alter_table('profile_photos', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_profile_photos_user_id'))

    op.drop_table('profile_photos')
    op.drop_table('groups')
    with op.batch_alter_table('friendships', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_friendships_requester_id'))
        batch_op.drop_index(batch_op.f('ix_friendships_addressee_id'))

    op.drop_table('friendships')
    op.drop_table('friend_nicknames')
    with op.batch_alter_table('auth_identities', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_auth_identities_user_id'))

    op.drop_table('auth_identities')
    op.drop_table('users')
    op.drop_table('comic_styles')
    # ### 자동 생성 끝 ###
