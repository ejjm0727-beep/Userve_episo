"""DB 테이블 정의 (docs/erd.md 기준, 19개 테이블).

원칙
- 감정·취한 정도·심리 상태를 담는 컬럼은 두지 않는다. 음성 특징은 segment_observations 에 '관찰값'으로만.
- 녹음·사진 파일은 DB에 넣지 않고 저장소 경로(storage_key)만 둔다.
- 삭제는 deleted_at 으로 기록하고, 파일은 실제로 지운다.
- 상태값은 CHECK 제약으로 허용 값만 받는다 (MySQL 8.0.16 이상에서 동작).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, created_at, uuid_pk

UUID = CHAR(36)
TS = DateTime(timezone=True)


def one_of(column: str, values: tuple[str, ...], name: str) -> CheckConstraint:
    allowed = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=name)


def fk(target: str, **kw):
    return mapped_column(UUID, ForeignKey(target, ondelete=kw.pop("ondelete", "CASCADE")), **kw)


# 상태값 (서버 코드와 같은 값)
FRIENDSHIP_STATUS = ("pending", "accepted", "declined", "removed")
MEMBER_ROLE = ("owner", "member")
MEMBER_STATUS = ("invited", "joined", "declined", "left")
SESSION_STATUS = ("waiting_consent", "ready", "recording", "uploaded", "analyzing", "analyzed", "failed", "discarded")
CONSENT_STATUS = ("pending", "agreed", "declined", "withdrawn")
SPEAKER_LABEL = ("A", "B", "C", "D")
EPISODE_STATUS = ("generating", "ready", "saved", "failed")
VISIBILITY = ("group", "private", "public")


# ====================================================================== 계정
class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = uuid_pk()
    display_name: Mapped[str] = mapped_column(String(12), default="", nullable=False)
    handle: Mapped[str | None] = mapped_column(String(40), unique=True)
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = created_at()
    deleted_at: Mapped[datetime | None] = mapped_column(TS)


class AuthIdentity(Base):
    """로그인 수단. MVP는 provider='device', 이후 'password'(이메일·비밀번호) 추가."""

    __tablename__ = "auth_identities"
    __table_args__ = (
        UniqueConstraint("provider", "provider_subject", name="uq_auth_identities_provider_subject"),
        one_of("provider", ("device", "password"), "provider"),
    )

    id: Mapped[str] = uuid_pk()
    user_id: Mapped[str] = fk("users.id", nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_subject: Mapped[str] = mapped_column(String(255), nullable=False)  # 기기 ID 또는 이메일
    secret_hash: Mapped[str | None] = mapped_column(String(255))                # 비밀번호 해시 (password 방식만)
    created_at: Mapped[datetime] = created_at()


class ProfilePhoto(Base):
    """얼굴 사진이라 별도 관리. AI 참고 동의 시각·철회·삭제 시각을 남긴다."""

    __tablename__ = "profile_photos"

    id: Mapped[str] = uuid_pk()
    user_id: Mapped[str] = fk("users.id", nullable=False, index=True)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    ai_reference_consented_at: Mapped[datetime] = mapped_column(TS, nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(TS)
    deleted_at: Mapped[datetime | None] = mapped_column(TS)


# ====================================================================== 친구 · 모임
class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (one_of("status", FRIENDSHIP_STATUS, "status"),)

    id: Mapped[str] = uuid_pk()
    requester_id: Mapped[str] = fk("users.id", nullable=False, index=True)
    addressee_id: Mapped[str] = fk("users.id", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = created_at()
    responded_at: Mapped[datetime | None] = mapped_column(TS)


class FriendNickname(Base):
    """내가 친구에게 붙인 별명. 상대에게는 보이지 않는다."""

    __tablename__ = "friend_nicknames"

    owner_id: Mapped[str] = fk("users.id", primary_key=True)
    friend_id: Mapped[str] = fk("users.id", primary_key=True)
    nickname: Mapped[str] = mapped_column(String(12), nullable=False)


class Group(Base):
    """모임 = '우리의 만화책'. (MySQL에서 groups 는 예약어라 직접 SQL을 쓸 때는 `groups` 로 감싼다.)"""

    __tablename__ = "groups"

    id: Mapped[str] = uuid_pk()
    name: Mapped[str] = mapped_column(String(20), nullable=False)
    headline_1: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    headline_2: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    cover_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_episode_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 회차 번호 재사용 방지
    created_by: Mapped[str | None] = fk("users.id", ondelete="SET NULL")
    created_at: Mapped[datetime] = created_at()

    members: Mapped[list[GroupMember]] = relationship(back_populates="group", cascade="all, delete-orphan")


class GroupMember(Base):
    __tablename__ = "group_members"
    __table_args__ = (
        one_of("role", MEMBER_ROLE, "role"),
        one_of("status", MEMBER_STATUS, "status"),
    )

    group_id: Mapped[str] = fk("groups.id", primary_key=True)
    user_id: Mapped[str] = fk("users.id", primary_key=True)
    role: Mapped[str] = mapped_column(String(10), default="member", nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="invited", nullable=False)
    invited_at: Mapped[datetime] = created_at()
    joined_at: Mapped[datetime | None] = mapped_column(TS)

    group: Mapped[Group] = relationship(back_populates="members")


# ====================================================================== 녹음 · 분석
class RecordingSession(Base):
    """'새로운 대화 기록하기' 1회. 전원 동의(agreed)여야 ready → recording 으로 갈 수 있다."""

    __tablename__ = "recording_sessions"
    __table_args__ = (one_of("status", SESSION_STATUS, "status"),)

    id: Mapped[str] = uuid_pk()
    group_id: Mapped[str] = fk("groups.id", nullable=False, index=True)
    created_by: Mapped[str | None] = fk("users.id", ondelete="SET NULL")
    duration_limit_sec: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="waiting_consent", nullable=False)
    created_at: Mapped[datetime] = created_at()
    started_at: Mapped[datetime | None] = mapped_column(TS)
    ended_at: Mapped[datetime | None] = mapped_column(TS)
    # AI 서버 쪽 녹음 id (분석·웹툰·삭제 요청에 씀). 분석 실패 시 앱에 보일 문구
    ai_recording_id: Mapped[str | None] = mapped_column(String(40))
    analysis_error: Mapped[str | None] = mapped_column(String(200))
    # AI 서버 쪽에서도 지워야 할 것: audio = 원본만(⑧), all = 녹음과 결과 모두(⑨). 지우면 None
    ai_cleanup: Mapped[str | None] = mapped_column(String(10))

    participants: Mapped[list[SessionParticipant]] = relationship(back_populates="session", cascade="all, delete-orphan")


class SessionParticipant(Base):
    __tablename__ = "session_participants"
    __table_args__ = (one_of("consent_status", CONSENT_STATUS, "consent_status"),)

    session_id: Mapped[str] = fk("recording_sessions.id", primary_key=True)
    user_id: Mapped[str] = fk("users.id", primary_key=True)
    consent_status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False)
    consented_at: Mapped[datetime | None] = mapped_column(TS)
    withdrawn_at: Mapped[datetime | None] = mapped_column(TS)

    session: Mapped[RecordingSession] = relationship(back_populates="participants")


class Recording(Base):
    """원본 음성 파일의 위치만. 분석 완료 + 7일(delete_after)이 지나면 파일을 지우고 deleted_at 을 남긴다."""

    __tablename__ = "recordings"

    id: Mapped[str] = uuid_pk()
    session_id: Mapped[str] = fk("recording_sessions.id", nullable=False, unique=True)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(50), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_at: Mapped[datetime] = created_at()
    delete_after: Mapped[datetime | None] = mapped_column(TS, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(TS)


class Speaker(Base):
    """AI가 나눈 화자 A~D. user_id 는 사용자가 '목소리 연결'에서 지정한다."""

    __tablename__ = "speakers"
    __table_args__ = (
        UniqueConstraint("session_id", "label", name="uq_speakers_session_label"),
        one_of("label", SPEAKER_LABEL, "label"),
    )

    id: Mapped[str] = uuid_pk()
    session_id: Mapped[str] = fk("recording_sessions.id", nullable=False)
    label: Mapped[str] = mapped_column(String(1), nullable=False)
    user_id: Mapped[str | None] = fk("users.id", ondelete="SET NULL")
    sample_text: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    ai_index: Mapped[int | None] = mapped_column(Integer)   # AI 서버의 화자 번호 (목소리 샘플·화자 연결 주소)
    ai_synced_at: Mapped[datetime | None] = mapped_column(TS)  # 연결한 사람(이름·사진)을 AI 서버에 보낸 시각


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[str] = uuid_pk()
    session_id: Mapped[str] = fk("recording_sessions.id", nullable=False, index=True)
    speaker_label: Mapped[str] = mapped_column(String(1), nullable=False)
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)


class SegmentObservation(Base):
    """관찰된 특징만 (음량, 웃음, 말 겹침 등). 감정·취기·심리 상태 같은 판단 값은 넣지 않는다."""

    __tablename__ = "segment_observations"
    __table_args__ = (one_of("feature", ("volume", "laughter", "overlap", "speech_rate", "pause"), "feature"),)

    id: Mapped[str] = uuid_pk()
    segment_id: Mapped[str] = fk("transcript_segments.id", nullable=False, index=True)
    feature: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)


# ====================================================================== 장면 · 웹툰
class SceneCandidate(Base):
    """장면 후보. rationale(추천 근거)은 모델의 '추정'이다."""

    __tablename__ = "scene_candidates"

    id: Mapped[str] = uuid_pk()
    session_id: Mapped[str] = fk("recording_sessions.id", nullable=False, index=True)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(60), nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    # 관찰된 특징 이름 (웃음·박수·감탄사·음높이·발화 속도) JSON 목록. 판단 값이 아니라 관찰한 것만
    observed_features: Mapped[str | None] = mapped_column(String(255))
    # AI 서버는 장면 하나에 웹툰 하나만 들고 있다. 그 그림이 지금 어느 회차 것인지
    ai_webtoon_episode_id: Mapped[str | None] = mapped_column(String(36))
    source: Mapped[str] = mapped_column(String(20), default="ai", nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)


class ComicStyle(Base):
    """그림체 정의(데이터). 그림체를 추가할 때 코드를 바꾸지 않고 행만 추가한다."""

    __tablename__ = "comic_styles"

    key: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str] = mapped_column(String(100), nullable=False)
    image: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Episode(Base):
    """모임별 회차. 저장(saved)할 때 episode_no 가 붙고, 삭제해도 번호는 재사용하지 않는다."""

    __tablename__ = "episodes"
    __table_args__ = (
        UniqueConstraint("group_id", "episode_no", name="uq_episodes_group_episode_no"),
        one_of("status", EPISODE_STATUS, "status"),
        one_of("visibility", VISIBILITY, "visibility"),
    )

    id: Mapped[str] = uuid_pk()
    group_id: Mapped[str] = fk("groups.id", nullable=False, index=True)
    session_id: Mapped[str | None] = fk("recording_sessions.id", ondelete="SET NULL")
    scene_candidate_id: Mapped[str | None] = fk("scene_candidates.id", ondelete="SET NULL")
    episode_no: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(30), nullable=False)
    style_key: Mapped[str] = mapped_column(String(30), ForeignKey("comic_styles.key"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="generating", nullable=False)
    visibility: Mapped[str] = mapped_column(String(10), default="group", nullable=False)  # 모임 멤버 자동 공유
    created_by: Mapped[str | None] = fk("users.id", ondelete="SET NULL")
    created_at: Mapped[datetime] = created_at()
    saved_at: Mapped[datetime | None] = mapped_column(TS)
    deleted_at: Mapped[datetime | None] = mapped_column(TS)
    # AI 로 그린 회차: 2×2 완성 그림 파일, 샘플 그림 여부, 실패 문구, AI 장면 번호, 마지막으로 그리기를 요청한 시각
    image_key: Mapped[str | None] = mapped_column(String(255))
    image_sample: Mapped[bool | None] = mapped_column(Boolean)
    generation_error: Mapped[str | None] = mapped_column(String(200))
    ai_rank: Mapped[int | None] = mapped_column(Integer)
    ai_requested_at: Mapped[datetime | None] = mapped_column(TS)

    panels: Mapped[list[Panel]] = relationship(back_populates="episode", cascade="all, delete-orphan",
                                               order_by="Panel.panel_order")


class Panel(Base):
    __tablename__ = "panels"
    __table_args__ = (
        UniqueConstraint("episode_id", "panel_order", name="uq_panels_episode_order"),
        CheckConstraint("panel_order BETWEEN 1 AND 4", name="panel_order"),
    )

    id: Mapped[str] = uuid_pk()
    episode_id: Mapped[str] = fk("episodes.id", nullable=False)
    panel_order: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker_user_id: Mapped[str | None] = fk("users.id", ondelete="SET NULL")
    dialogue: Mapped[str] = mapped_column(String(100), nullable=False)
    scene_desc: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    image_key: Mapped[str | None] = mapped_column(String(255))
    edited_by_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    episode: Mapped[Episode] = relationship(back_populates="panels")


# ====================================================================== 초대 · 약관 동의
class GroupInviteCode(Base):
    """QR 초대 코드. 10분 뒤 만료, 새로 발급하면 이전 코드는 revoked."""

    __tablename__ = "group_invite_codes"

    code: Mapped[str] = mapped_column(String(12), primary_key=True)
    group_id: Mapped[str] = fk("groups.id", nullable=False, index=True)
    created_by: Mapped[str | None] = fk("users.id", ondelete="SET NULL")
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(TS, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(TS)


class UserAgreement(Base):
    """가입 약관 동의 기록. 철회해도 행은 남기고 withdrawn_at 을 적는다."""

    __tablename__ = "user_agreements"
    __table_args__ = (
        one_of("item", ("terms", "privacy", "recording_ai", "photo_ai", "camera", "photo", "notification"), "item"),
    )

    user_id: Mapped[str] = fk("users.id", primary_key=True)
    item: Mapped[str] = mapped_column(String(20), primary_key=True)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    agreed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    agreed_at: Mapped[datetime] = mapped_column(TS, nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(TS)


ALL_TABLES = sorted(Base.metadata.tables)
