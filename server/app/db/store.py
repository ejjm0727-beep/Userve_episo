"""MySQL 저장소: mock/store.py(MockStore)와 같은 메서드·같은 규칙을 DB(app/db/models.py)로 구현한다.

- API 라우트는 어느 저장소인지 모른다. 설정 STORE=db 이면 이 저장소, STORE=mock 이면 메모리 목업.
- 규칙(전원 동의, 철회, 7일 삭제 등)은 MockStore와 같아야 한다. tests/ 의 같은 테스트를 두 저장소에 모두 돌린다.
- 업로드 파일 내용은 아직 저장하지 않는다 (파일 저장소는 다음 단계). DB에는 형식·크기만 남긴다.
- 감정·취한 정도·심리 상태를 판단하는 값은 저장하지도, 돌려주지도 않는다.
- 로그인 토큰은 DB에 두지 않고 서명(HMAC)으로 확인한다. 탈퇴한 사용자의 토큰은 거절한다.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import threading
import time
import uuid
import wave
from datetime import datetime, timedelta, timezone
from functools import wraps

from sqlalchemy import Engine, delete, func, or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core import errors, files, rules
from app.db import models as m
from app.db.base import Base
from app.mock import seed
from app.mock.store import (DELETED_NAME, check_ai_dialogue, check_photo, check_recording, episode_image_url, fetch_ai_sample,
                            photo_url)

SPEAKER_LABELS = ["A", "B", "C", "D"]
VISIBILITIES = {"private", "group", "public"}
DEFAULT_VISIBILITY = "group"
MAX_NAME = 12
MAX_GROUP_NAME = 20
MAX_DIALOGUE = 100
MIN_DURATION_SEC, MAX_DURATION_SEC = 30, 3600


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime | None) -> datetime | None:
    """DB에서 읽은 시각(시간대 정보 없음)을 UTC로 본다."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def iso(dt: datetime | None) -> str | None:
    dt = aware(dt)
    return None if dt is None else dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id() -> str:
    return str(uuid.uuid4())


def transactional(fn):
    """메서드 하나 = 트랜잭션 하나. 안에서 다른 메서드를 부르면 같은 트랜잭션을 쓴다. 오류면 전부 되돌린다."""

    @wraps(fn)
    def wrapper(self: SqlStore, *args, **kwargs):
        local = self._local
        if getattr(local, "db", None) is not None:
            return fn(self, *args, **kwargs)
        local.db = self._sessionmaker()
        try:
            result = fn(self, *args, **kwargs)
            local.db.commit()
            return result
        except Exception:
            local.db.rollback()
            raise
        finally:
            local.db.close()
            local.db = None

    return wrapper


class SqlStore:
    def __init__(self, engine: Engine, *, secret_key: str, retention_days: int = 7,
                 seed_demo: bool = False, create_tables: bool = False, file_storage=None) -> None:
        if create_tables:  # 테스트용 (실제 DB는 alembic upgrade head)
            Base.metadata.create_all(engine)
        self._sessionmaker = sessionmaker(bind=engine, expire_on_commit=False)
        self._local = threading.local()
        self._secret = secret_key.encode()
        self.retention_days = retention_days
        self.files = file_storage or files.MemoryFileStorage()
        self.ai = None   # AI 서버 연결 (app/ai/client.py). None 이면 예시 분석 결과를 바로 만든다
        self.seed_demo = seed_demo
        self.clock = utcnow  # 테스트에서 시간을 바꿔 끼울 수 있게
        self._ensure_base_data()

    @property
    def db(self) -> Session:
        return self._local.db

    # ------------------------------------------------------------------ 기본 데이터
    @transactional
    def _ensure_base_data(self) -> None:
        for s in seed.COMIC_STYLES:
            if self.db.get(m.ComicStyle, s["key"]) is None:
                self.db.add(m.ComicStyle(key=s["key"], name=s["name"], description=s["description"], image=s["image"]))
        if not self.seed_demo:
            return
        for key, name, handle in seed.DEMO_USERS:
            uid = seed.demo_id(f"user:{key}")
            if self.db.get(m.User, uid) is None:
                self.db.add(m.User(id=uid, display_name=name, handle=handle))
        self.db.flush()
        for key, name, headline, cover, member_keys in seed.DEMO_GROUPS:
            gid = seed.demo_id(f"group:{key}")
            if self.db.get(m.Group, gid) is None:
                self.db.add(m.Group(id=gid, name=name, headline_1=headline[0], headline_2=headline[1],
                                    cover_index=cover, created_by=seed.demo_id(f"user:{member_keys[0]}")))
                self.db.flush()
                for mk in member_keys:
                    self._add_member(gid, seed.demo_id(f"user:{mk}"), "joined", "member")

    def _attach_demo_world(self, uid: str) -> None:
        for key in seed.DEMO_FRIENDS:
            self._make_friendship(uid, seed.demo_id(f"user:{key}"), "accepted")
        self._make_friendship(seed.demo_id(f"user:{seed.DEMO_INCOMING_REQUEST}"), uid, "pending")
        for key, *_rest in seed.DEMO_GROUPS:
            gid = seed.demo_id(f"group:{key}")
            self._add_member(gid, uid, "joined", "member")
            for no, title, date in seed.DEMO_EPISODES[key]:
                self._seed_episode(gid, uid, no, title, date)

    def _seed_episode(self, gid: str, uid: str, no: int, title: str, date: str) -> None:
        exists = self.db.scalar(select(m.Episode.id).where(m.Episode.group_id == gid, m.Episode.episode_no == no))
        if exists:
            return
        people = [uid] + [x for x in self._joined_ids(gid) if x != uid]
        label_to_user = {label: people[i % len(people)] for i, label in enumerate(SPEAKER_LABELS)}
        when = datetime.fromisoformat(f"{date}T11:00:00+00:00")
        ep = m.Episode(group_id=gid, episode_no=no, title=title, style_key="retro-anime", status="saved",
                       visibility=DEFAULT_VISIBILITY, created_by=uid, created_at=when, saved_at=when)
        ep.panels = self._make_panels(label_to_user)
        self.db.add(ep)
        g = self.db.get(m.Group, gid)
        g.last_episode_no = max(g.last_episode_no, no)
        self.db.flush()

    # ------------------------------------------------------------------ 공통 도우미
    def _add_member(self, gid: str, uid: str, status: str, role: str) -> None:
        row = self.db.get(m.GroupMember, (gid, uid))
        if row is None:
            row = m.GroupMember(group_id=gid, user_id=uid)
            self.db.add(row)
        row.role, row.status, row.invited_at = role, status, utcnow()
        row.joined_at = utcnow() if status == "joined" else None
        self.db.flush()

    def _make_friendship(self, requester: str, addressee: str, status: str) -> m.Friendship:
        f = m.Friendship(requester_id=requester, addressee_id=addressee, status=status,
                         responded_at=None if status == "pending" else utcnow())
        self.db.add(f)
        self.db.flush()
        return f

    def _user(self, uid: str) -> m.User:
        u = self.db.get(m.User, uid)
        if u is None or u.deleted_at is not None:
            raise errors.not_found("사용자를 찾을 수 없어요.")
        return u

    def _name_for(self, viewer: str, uid: str) -> str:
        nick = self.db.get(m.FriendNickname, (viewer, uid))
        if nick:
            return nick.nickname
        u = self.db.get(m.User, uid)
        return u.display_name if u else ""

    def _friendship_between(self, a: str, b: str) -> m.Friendship | None:
        return self.db.scalar(select(m.Friendship).where(
            or_((m.Friendship.requester_id == a) & (m.Friendship.addressee_id == b),
                (m.Friendship.requester_id == b) & (m.Friendship.addressee_id == a)),
            m.Friendship.status.in_(("pending", "accepted"))))

    def _are_friends(self, a: str, b: str) -> bool:
        f = self._friendship_between(a, b)
        return bool(f and f.status == "accepted")

    def _require_member(self, gid: str, uid: str) -> m.Group:
        g = self.db.get(m.Group, gid)
        if g is None:
            raise errors.not_found("모임을 찾을 수 없어요.")
        row = self.db.get(m.GroupMember, (gid, uid))
        if row is None or row.status != "joined":
            raise errors.forbidden("모임 멤버만 볼 수 있어요.")
        return g

    def _active_member_count(self, gid: str) -> int:
        return self.db.scalar(select(func.count()).select_from(m.GroupMember).where(
            m.GroupMember.group_id == gid, m.GroupMember.status.in_(("joined", "invited"))))

    def _joined_ids(self, gid: str) -> list[str]:
        return list(self.db.scalars(select(m.GroupMember.user_id).where(
            m.GroupMember.group_id == gid, m.GroupMember.status == "joined").order_by(m.GroupMember.invited_at)))

    def _photo(self, uid: str) -> m.ProfilePhoto | None:
        return self.db.scalar(select(m.ProfilePhoto).where(
            m.ProfilePhoto.user_id == uid, m.ProfilePhoto.deleted_at.is_(None)))

    def _photo_url(self, uid: str) -> str | None:
        photo = self._photo(uid)
        return photo_url(uid, photo.storage_key) if photo else None

    def _drop_photo(self, uid: str, withdrawn: bool) -> None:
        photo = self._photo(uid)
        if photo:
            self.files.delete(photo.storage_key)
            photo.deleted_at = utcnow()
            if withdrawn:
                photo.withdrawn_at = photo.deleted_at
            # 이 사람 사진을 AI 서버에 보낸 녹음이 있으면 사진 없이 다시 보낸다 (AI v0.5.2: 사진 없이 보내면 지움)
            self.db.execute(update(m.Speaker).where(m.Speaker.user_id == uid).values(ai_synced_at=None))

    def _share_group(self, a: str, b: str) -> bool:
        mine = select(m.GroupMember.group_id).where(m.GroupMember.user_id == a, m.GroupMember.status == "joined")
        return self.db.scalar(select(func.count()).select_from(m.GroupMember).where(
            m.GroupMember.user_id == b, m.GroupMember.status == "joined", m.GroupMember.group_id.in_(mine))) > 0

    # ------------------------------------------------------------------ 토큰 (서명 방식)
    def _sign(self, payload: str) -> str:
        return hmac.new(self._secret, payload.encode(), hashlib.sha256).hexdigest()[:32]

    def _issue_token(self, uid: str) -> str:
        payload = base64.urlsafe_b64encode(f"{uid}:{int(time.time())}:{new_id()[:8]}".encode()).decode().rstrip("=")
        return f"{payload}.{self._sign(payload)}"

    # ------------------------------------------------------------------ 1. 계정
    @transactional
    def auth_device(self, device_id: str) -> dict:
        device_id = (device_id or "").strip()
        if not 8 <= len(device_id) <= 200:
            raise errors.bad_request("device_id는 8~200자여야 해요.")
        subject = hashlib.sha256(device_id.encode()).hexdigest()  # 기기 ID 원문은 저장하지 않는다
        ident = self.db.scalar(select(m.AuthIdentity).where(
            m.AuthIdentity.provider == "device", m.AuthIdentity.provider_subject == subject))
        user = self.db.get(m.User, ident.user_id) if ident else None
        is_new = user is None or user.deleted_at is not None
        if is_new:
            if ident:
                self.db.delete(ident)
                self.db.flush()
            user = m.User(display_name="")
            self.db.add(user)
            self.db.flush()
            self.db.add(m.AuthIdentity(user_id=user.id, provider="device", provider_subject=subject))
            self.db.flush()
            if self.seed_demo:
                self._attach_demo_world(user.id)
        return {"access_token": self._issue_token(user.id), "user_id": user.id, "is_new": is_new}

    @transactional
    def user_for_token(self, token: str | None) -> str:
        try:
            payload, sig = (token or "").rsplit(".", 1)
            if not hmac.compare_digest(sig, self._sign(payload)):
                raise ValueError
            uid = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)).decode().split(":")[0]
        except (ValueError, UnicodeDecodeError):
            raise errors.unauthorized() from None
        u = self.db.get(m.User, uid)
        if u is None or u.deleted_at is not None:
            raise errors.unauthorized()
        return uid

    def _me_view(self, u: m.User) -> dict:
        photo = self._photo(u.id)
        return {"id": u.id, "display_name": u.display_name, "handle": u.handle,
                "photo_url": self._photo_url(u.id),
                "profile_completed": bool(u.display_name and photo),
                "notifications_enabled": u.notifications_enabled}

    @transactional
    def get_me(self, uid: str) -> dict:
        return self._me_view(self._user(uid))

    @staticmethod
    def _check_name(name: str) -> str:
        name = (name or "").strip()
        if not 1 <= len(name) <= MAX_NAME:
            raise errors.bad_request(f"이름은 1~{MAX_NAME}자로 입력해 주세요.")
        return name

    @transactional
    def put_profile(self, uid: str, display_name: str) -> dict:
        u = self._user(uid)
        u.display_name = self._check_name(display_name)
        if not u.handle:
            u.handle = f"@user.{uid[:6]}"
        self.db.flush()
        return self._me_view(u)

    @transactional
    def put_photo(self, uid: str, content_type: str, data: bytes) -> dict:
        """가입 약관의 '프로필 사진 AI 참고'(photo_ai)에 동의한 사람만 올릴 수 있다."""
        self._user(uid)
        consent = self.db.get(m.UserAgreement, (uid, rules.PHOTO_CONSENT_ITEM))
        if consent is None or not consent.agreed:
            raise errors.photo_consent_required()
        check_photo(content_type, data)
        key = files.photo_key(uid, content_type)
        self._drop_photo(uid, withdrawn=False)
        ts = aware(consent.agreed_at)
        self.db.add(m.ProfilePhoto(user_id=uid, storage_key=key, ai_reference_consented_at=ts))
        self.db.execute(update(m.Speaker).where(m.Speaker.user_id == uid).values(ai_synced_at=None))  # 새 사진을 AI 에도
        self.db.flush()
        self.files.put(key, data)   # DB 기록이 문제없을 때만 파일을 쓴다
        return {"photo_url": photo_url(uid, key), "ai_reference_consented_at": iso(ts)}

    @transactional
    def delete_photo(self, uid: str) -> None:
        self._user(uid)
        self._drop_photo(uid, withdrawn=False)

    @transactional
    def get_user_photo(self, viewer: str, uid: str) -> tuple[bytes, str]:
        """본인, 친구, 같은 모임 멤버만 볼 수 있다. 볼 수 없으면 사진이 있는지도 알리지 않는다(404)."""
        self._user(viewer)
        photo = self._photo(uid)
        allowed = viewer == uid or self._are_friends(viewer, uid) or self._share_group(viewer, uid)
        data = self.files.get(photo.storage_key) if photo and allowed else None
        if data is None:
            raise errors.not_found("사진을 찾을 수 없어요.")
        return data, files.image_type_for(photo.storage_key)

    @transactional
    def patch_me(self, uid: str, display_name: str | None, notifications_enabled: bool | None) -> dict:
        u = self._user(uid)
        if display_name is not None:
            u.display_name = self._check_name(display_name)
        if notifications_enabled is not None:
            u.notifications_enabled = notifications_enabled
        return self._me_view(u)

    @transactional
    def delete_me(self, uid: str) -> None:
        u = self._user(uid)
        u.deleted_at = utcnow()
        self._drop_photo(uid, withdrawn=True)
        mine = select(m.SessionParticipant.session_id).where(m.SessionParticipant.user_id == uid)
        for rec in self.db.scalars(select(m.Recording).where(
                m.Recording.session_id.in_(mine), m.Recording.deleted_at.is_(None))):
            self._drop_recording(rec)

    # ------------------------------------------------------------------ 2. 친구
    def _friend_view(self, viewer: str, uid: str) -> dict:
        u = self.db.get(m.User, uid)
        nick = self.db.get(m.FriendNickname, (viewer, uid))
        return {"user_id": uid, "display_name": u.display_name, "handle": u.handle,
                "nickname": nick.nickname if nick else None,
                "photo_url": self._photo_url(uid)}

    @transactional
    def search_user(self, viewer: str, handle: str) -> dict:
        handle = (handle or "").strip()
        if handle and not handle.startswith("@"):
            handle = "@" + handle
        u = self.db.scalar(select(m.User).where(m.User.handle == handle, m.User.deleted_at.is_(None),
                                                 m.User.id != viewer))
        if u is None:
            raise errors.not_found("해당 핸들의 사용자가 없어요.")
        f = self._friendship_between(viewer, u.id)
        relation = "none"
        if f and f.status == "accepted":
            relation = "friend"
        elif f:
            relation = "request_sent" if f.requester_id == viewer else "request_received"
        return dict(self._friend_view(viewer, u.id), relation=relation)

    @transactional
    def list_friends(self, uid: str) -> list[dict]:
        out = []
        for f in self.db.scalars(select(m.Friendship).where(
                m.Friendship.status == "accepted",
                or_(m.Friendship.requester_id == uid, m.Friendship.addressee_id == uid)).order_by(m.Friendship.created_at)):
            other = f.addressee_id if f.requester_id == uid else f.requester_id
            if self.db.get(m.User, other).deleted_at is None:
                out.append(self._friend_view(uid, other))
        return out

    @transactional
    def list_friend_requests(self, uid: str, direction: str) -> list[dict]:
        if direction not in ("incoming", "outgoing"):
            raise errors.bad_request("direction은 incoming 또는 outgoing 이어야 해요.")
        mine = m.Friendship.addressee_id if direction == "incoming" else m.Friendship.requester_id
        rows = self.db.scalars(select(m.Friendship).where(m.Friendship.status == "pending", mine == uid)
                               .order_by(m.Friendship.created_at))
        return [{"id": f.id,
                 "user": self._friend_view(uid, f.requester_id if direction == "incoming" else f.addressee_id),
                 "created_at": iso(f.created_at)} for f in rows]

    @transactional
    def send_friend_request(self, uid: str, target: str) -> dict:
        if target == uid:
            raise errors.bad_request("자기 자신에게는 요청할 수 없어요.")
        self._user(target)
        if self._friendship_between(uid, target):
            raise errors.conflict("이미 친구이거나 요청 중이에요.")
        f = self._make_friendship(uid, target, "pending")
        return {"id": f.id, "status": "pending"}

    @transactional
    def respond_friend_request(self, uid: str, request_id: str, accept: bool) -> dict:
        f = self.db.get(m.Friendship, request_id)
        if f is None or f.status != "pending":
            raise errors.not_found("친구 요청을 찾을 수 없어요.")
        if f.addressee_id != uid:
            raise errors.forbidden("받은 요청만 응답할 수 있어요.")
        f.status, f.responded_at = ("accepted" if accept else "declined"), utcnow()
        return {"id": f.id, "status": f.status}

    @transactional
    def remove_friend(self, uid: str, other: str) -> None:
        f = self._friendship_between(uid, other)
        if not f or f.status != "accepted":
            raise errors.not_found("친구가 아니에요.")
        f.status = "removed"

    @transactional
    def set_nickname(self, uid: str, other: str, nickname: str | None) -> dict:
        if not self._are_friends(uid, other):
            raise errors.not_found("친구가 아니에요.")
        nickname = (nickname or "").strip()
        if len(nickname) > MAX_NAME:
            raise errors.bad_request(f"별명은 {MAX_NAME}자 이하로 입력해 주세요.")
        row = self.db.get(m.FriendNickname, (uid, other))
        if nickname:
            if row:
                row.nickname = nickname
            else:
                self.db.add(m.FriendNickname(owner_id=uid, friend_id=other, nickname=nickname))
        elif row:
            self.db.delete(row)
        self.db.flush()
        return self._friend_view(uid, other)

    # ------------------------------------------------------------------ 3. 모임
    def _saved_episodes(self, gid: str):
        return select(m.Episode).where(m.Episode.group_id == gid, m.Episode.status == "saved",
                                       m.Episode.deleted_at.is_(None))

    def _group_summary(self, gid: str) -> dict:
        g = self.db.get(m.Group, gid)
        latest = self.db.scalar(select(func.max(m.Episode.episode_no)).where(
            m.Episode.group_id == gid, m.Episode.status == "saved", m.Episode.deleted_at.is_(None)))
        has_session = self.db.scalar(select(m.RecordingSession.id).where(m.RecordingSession.group_id == gid).limit(1))
        return {"id": gid, "name": g.name, "member_count": len(self._joined_ids(gid)),
                "cover_index": g.cover_index, "headline": [g.headline_1, g.headline_2],
                "has_activity": bool(latest is not None or has_session),
                "latest_episode_no": latest}

    def _my_group_ids(self, uid: str, status: str = "joined") -> list[str]:
        return list(self.db.scalars(select(m.GroupMember.group_id).where(
            m.GroupMember.user_id == uid, m.GroupMember.status == status).order_by(m.GroupMember.invited_at)))

    @transactional
    def list_groups(self, uid: str) -> list[dict]:
        return [self._group_summary(g) for g in self._my_group_ids(uid)]

    @transactional
    def create_group(self, uid: str, name: str, invitee_ids: list[str]) -> dict:
        name = (name or "").strip()
        if not 1 <= len(name) <= MAX_GROUP_NAME:
            raise errors.bad_request(f"모임 이름은 1~{MAX_GROUP_NAME}자로 입력해 주세요.")
        invitees = list(dict.fromkeys(invitee_ids))
        if not invitees:
            raise errors.bad_request("친구를 한 명 이상 초대해 주세요.")
        for i in invitees:
            if not self._are_friends(uid, i):
                raise errors.bad_request("친구만 초대할 수 있어요.")
        if len(set(invitees) | {uid}) > rules.MAX_GROUP_MEMBERS:
            raise errors.bad_request(f"모임은 최대 {rules.MAX_GROUP_MEMBERS}명까지 만들 수 있어요.")
        wanted = set(invitees) | {uid}
        duplicate_of = None
        for g in self._my_group_ids(uid):
            members = set(self.db.scalars(select(m.GroupMember.user_id).where(
                m.GroupMember.group_id == g, m.GroupMember.status.in_(("joined", "invited")))))
            if members == wanted:
                duplicate_of = g
                break
        group = m.Group(name=name, headline_1="앞으로 쌓일", headline_2="우리의 이야기", cover_index=2, created_by=uid)
        self.db.add(group)
        self.db.flush()
        self._add_member(group.id, uid, "joined", "owner")
        for i in invitees:
            self._add_member(group.id, i, "invited", "member")
        return dict(self.get_group(uid, group.id), duplicate_of=duplicate_of)

    @transactional
    def get_group(self, uid: str, gid: str) -> dict:
        g = self._require_member(gid, uid)
        rows = self.db.scalars(select(m.GroupMember).where(
            m.GroupMember.group_id == gid, m.GroupMember.status.in_(("joined", "invited"))).order_by(m.GroupMember.invited_at))
        members = [{"user_id": r.user_id, "display_name": self._name_for(uid, r.user_id),
                    "role": r.role, "status": r.status} for r in rows]
        last_s = self.db.scalar(select(m.RecordingSession).where(m.RecordingSession.group_id == gid)
                                .order_by(m.RecordingSession.created_at.desc()).limit(1))
        last_e = self.db.scalar(self._saved_episodes(gid).order_by(m.Episode.episode_no.desc()).limit(1))
        rec = self._recording(last_s.id) if last_s else None
        recent = {
            "session": None if not last_s else {
                "id": last_s.id, "status": last_s.status, "duration_ms": rec.duration_ms if rec else None,
                "participant_count": len(last_s.participants), "started_at": iso(last_s.started_at)},
            "episode": None if not last_e else {
                "id": last_e.id, "episode_no": last_e.episode_no, "created_at": iso(last_e.saved_at)},
        }
        return {"id": gid, "name": g.name, "headline": [g.headline_1, g.headline_2], "cover_index": g.cover_index,
                "members": members, "recent": recent}

    @transactional
    def patch_group(self, uid: str, gid: str, name: str | None, headline: list[str] | None) -> dict:
        g = self._require_member(gid, uid)
        if name is not None:
            name = name.strip()
            if not 1 <= len(name) <= MAX_GROUP_NAME:
                raise errors.bad_request(f"모임 이름은 1~{MAX_GROUP_NAME}자로 입력해 주세요.")
            g.name = name
        if headline is not None:
            if len(headline) != 2 or any(len(h) > 20 for h in headline):
                raise errors.bad_request("표지 문구는 20자 이하 두 줄이에요.")
            g.headline_1, g.headline_2 = headline
        self.db.flush()
        return self.get_group(uid, gid)

    @transactional
    def invite_members(self, uid: str, gid: str, user_ids: list[str]) -> dict:
        self._require_member(gid, uid)
        for i in user_ids:
            if not self._are_friends(uid, i):
                raise errors.bad_request("친구만 초대할 수 있어요.")
            row = self.db.get(m.GroupMember, (gid, i))
            if row and row.status in ("joined", "invited"):
                continue
            if self._active_member_count(gid) >= rules.MAX_GROUP_MEMBERS:
                raise errors.conflict(f"모임은 최대 {rules.MAX_GROUP_MEMBERS}명이에요.", code="GROUP_FULL")
            self._add_member(gid, i, "invited", "member")
        return self.get_group(uid, gid)

    @transactional
    def list_group_invites(self, uid: str) -> list[dict]:
        out = []
        for gid in self._my_group_ids(uid, "invited"):
            row = self.db.get(m.GroupMember, (gid, uid))
            out.append(dict(self._group_summary(gid), invited_at=iso(row.invited_at)))
        return out

    @transactional
    def respond_group_invite(self, uid: str, gid: str, accept: bool) -> dict:
        row = self.db.get(m.GroupMember, (gid, uid))
        if row is None or row.status != "invited":
            raise errors.not_found("모임 초대를 찾을 수 없어요.")
        row.status = "joined" if accept else "declined"
        if accept:
            row.joined_at = utcnow()
        return {"group_id": gid, "status": row.status}

    @transactional
    def leave_group(self, uid: str, gid: str) -> None:
        """모임 탈퇴 = 녹음 동의 철회. 녹음 중이면 거절, 참여 세션은 철회·원본 삭제·폐기."""
        self._require_member(gid, uid)
        mine = list(self.db.scalars(select(m.RecordingSession).join(m.SessionParticipant).where(
            m.RecordingSession.group_id == gid, m.SessionParticipant.user_id == uid)))
        if any(s.status == "recording" for s in mine):
            raise errors.conflict("녹음 중에는 모임을 나갈 수 없어요. 녹음이 끝난 뒤 다시 시도해 주세요.")
        for s in mine:
            p = self.db.get(m.SessionParticipant, (s.id, uid))
            if p.consent_status == "agreed":
                p.consent_status, p.withdrawn_at = "withdrawn", utcnow()
            if s.status != "discarded":
                self._discard(s)
        self.db.get(m.GroupMember, (gid, uid)).status = "left"

    # ------------------------------------------------------------------ 4. 녹음 세션 · 동의
    def _session(self, uid: str, sid: str) -> m.RecordingSession:
        s = self.db.get(m.RecordingSession, sid)
        if s is None:
            raise errors.not_found("녹음 세션을 찾을 수 없어요.")
        if self.db.get(m.SessionParticipant, (sid, uid)) is None:
            raise errors.forbidden("세션 참여자만 볼 수 있어요.")
        return s

    def _participants(self, s: m.RecordingSession) -> list[m.SessionParticipant]:
        """만든 사람이 먼저 오도록 정렬."""
        return sorted(s.participants, key=lambda p: (p.user_id != s.created_by, p.user_id))

    @staticmethod
    def _all_agreed(s: m.RecordingSession) -> bool:
        return all(p.consent_status == "agreed" for p in s.participants)

    def _recording(self, sid: str) -> m.Recording | None:
        return self.db.scalar(select(m.Recording).where(m.Recording.session_id == sid))

    def _session_view(self, uid: str, s: m.RecordingSession) -> dict:
        self.db.flush()
        rec = self._recording(s.id)
        return {
            "id": s.id, "group_id": s.group_id, "status": s.status, "duration_limit_sec": s.duration_limit_sec,
            "participants": [{"user_id": p.user_id, "display_name": self._name_for(uid, p.user_id),
                              "consent_status": p.consent_status} for p in self._participants(s)],
            "all_agreed": self._all_agreed(s),
            "recording": None if rec is None or rec.deleted_at is not None else {
                "duration_ms": rec.duration_ms, "uploaded_at": iso(rec.uploaded_at),
                "delete_after": iso(rec.delete_after)},
            "started_at": iso(s.started_at), "ended_at": iso(s.ended_at),
            "analysis_error": s.analysis_error,
        }

    @transactional
    def create_session(self, uid: str, gid: str, participant_ids: list[str], creator_consent: bool) -> dict:
        self._require_member(gid, uid)
        others = [p for p in dict.fromkeys(participant_ids) if p != uid]
        if not others:
            raise errors.bad_request("함께할 참여자를 한 명 이상 골라 주세요.")
        if len(others) + 1 > len(SPEAKER_LABELS):
            raise errors.bad_request(f"지금은 최대 {len(SPEAKER_LABELS)}명까지 녹음할 수 있어요.")
        joined = set(self._joined_ids(gid))
        if any(p not in joined for p in others):
            raise errors.bad_request("모임 멤버만 참여자로 고를 수 있어요.")
        # 녹음 동의는 가입 때 받는다(recording_ai). 동의해 둔 사람은 바로 '동의'로 시작한다.
        consented = self._recording_consented({uid, *others})
        if creator_consent:
            consented.add(uid)
        at = utcnow()

        def initial(p: str) -> m.SessionParticipant:
            ok = p in consented
            return m.SessionParticipant(user_id=p, consent_status="agreed" if ok else "pending",
                                        consented_at=at if ok else None)
        s = m.RecordingSession(group_id=gid, created_by=uid,
                               status="ready" if consented >= {uid, *others} else "waiting_consent")
        s.participants = [initial(uid)] + [initial(p) for p in others]
        self.db.add(s)
        self.db.flush()
        return self._session_view(uid, s)

    @transactional
    def get_session(self, uid: str, sid: str) -> dict:
        return self._session_view(uid, self._session(uid, sid))

    @transactional
    def list_consent_requests(self, uid: str) -> list[dict]:
        rows = self.db.scalars(select(m.RecordingSession).join(m.SessionParticipant).where(
            m.RecordingSession.status == "waiting_consent", m.SessionParticipant.user_id == uid,
            m.SessionParticipant.consent_status == "pending"))
        return [{"session_id": s.id, "group": self._group_summary(s.group_id),
                 "requested_by": self._name_for(uid, s.created_by), "created_at": iso(s.created_at)} for s in rows]

    def _drop_recording(self, rec: m.Recording | None, at: datetime | None = None) -> bool:
        """녹음 원본 파일을 지우고 삭제 시각을 남긴다. 지웠으면 True."""
        if rec is None or rec.deleted_at is not None:
            return False
        self.files.delete(rec.storage_key)
        rec.deleted_at = at or utcnow()
        self._mark_ai_cleanup(self.db.get(m.RecordingSession, rec.session_id), "audio")
        return True

    @staticmethod
    def _mark_ai_cleanup(s: m.RecordingSession | None, kind: str) -> None:
        """AI 서버 쪽에도 지울 것이 있다고 표시한다. app/ai/runner.py 가 곧 지운다 (꺼져 있으면 다시 시도).
        audio = 원본만(⑧), all = 녹음과 결과 모두(⑨)."""
        if s is not None and s.ai_recording_id and s.ai_cleanup != "all":
            s.ai_cleanup = kind

    def _discard(self, s: m.RecordingSession) -> None:
        s.status = "discarded"
        self._drop_recording(self._recording(s.id))
        self._mark_ai_cleanup(s, "all")

    @transactional
    def consent(self, uid: str, sid: str, agree: bool) -> dict:
        s = self._session(uid, sid)
        if s.status not in ("waiting_consent", "ready"):
            raise errors.conflict("지금은 동의 여부를 바꿀 수 없어요.")
        me = self.db.get(m.SessionParticipant, (sid, uid))
        if agree:
            me.consent_status, me.consented_at = "agreed", utcnow()
            if self._all_agreed(s):
                s.status = "ready"
        else:
            me.consent_status = "declined"
            self._discard(s)
        return self._session_view(uid, s)

    @transactional
    def withdraw_consent(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        if s.status == "recording":
            raise errors.conflict("녹음 중에는 동의를 철회할 수 없어요. 녹음이 끝난 뒤 원본 삭제를 요청할 수 있어요.")
        me = self.db.get(m.SessionParticipant, (sid, uid))
        if me.consent_status != "agreed":
            raise errors.conflict("동의한 상태에서만 철회할 수 있어요.")
        me.consent_status, me.withdrawn_at = "withdrawn", utcnow()
        self._discard(s)
        return self._session_view(uid, s)

    @transactional
    def set_duration(self, uid: str, sid: str, duration_limit_sec: int) -> dict:
        s = self._session(uid, sid)
        if s.status not in ("waiting_consent", "ready"):
            raise errors.conflict("녹음을 시작한 뒤에는 시간을 바꿀 수 없어요.")
        if not MIN_DURATION_SEC <= duration_limit_sec <= MAX_DURATION_SEC:
            raise errors.bad_request(f"녹음 시간은 {MIN_DURATION_SEC}초~{MAX_DURATION_SEC}초 사이여야 해요.")
        s.duration_limit_sec = duration_limit_sec
        return self._session_view(uid, s)

    @transactional
    def start_recording(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        if not self._all_agreed(s):
            raise errors.consent_incomplete()
        if s.status != "ready":
            raise errors.conflict("녹음을 시작할 수 있는 상태가 아니에요.")
        if not s.duration_limit_sec:
            raise errors.conflict("녹음 시간을 먼저 정해 주세요.")
        s.status, s.started_at = "recording", utcnow()
        return self._session_view(uid, s)

    @transactional
    def upload_recording(self, uid: str, sid: str, content_type: str, data: bytes, duration_ms: int | None) -> dict:
        s = self._session(uid, sid)
        if not self._all_agreed(s):
            raise errors.consent_incomplete()
        if s.status != "recording":
            raise errors.conflict("녹음 중인 세션에만 파일을 올릴 수 있어요.")
        check_recording(content_type, data)
        key = files.recording_key(sid, content_type)
        limit_ms = s.duration_limit_sec * 1000
        self.db.add(m.Recording(session_id=sid, storage_key=key, content_type=files.base_type(content_type),
                                size_bytes=len(data), duration_ms=min(duration_ms or limit_ms, limit_ms)))
        s.status, s.ended_at = "uploaded", utcnow()
        self.db.flush()
        self.files.put(key, data)   # DB 기록이 문제없을 때만 파일을 쓴다
        return self._session_view(uid, s)

    @transactional
    def delete_recording(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        rec = self._recording(sid)
        if not self._drop_recording(rec):
            raise errors.not_found("삭제할 녹음 원본이 없어요.")
        if s.status in ("uploaded", "analyzing"):
            s.status = "discarded"
            self._mark_ai_cleanup(s, "all")
        return self._session_view(uid, s)

    @transactional
    def discard_session(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        if s.status == "discarded":
            raise errors.conflict("이미 폐기된 세션이에요.")
        self._discard(s)
        return self._session_view(uid, s)

    @transactional
    def analyze(self, uid: str, sid: str) -> dict:
        """분석 시작. AI 가 연결돼 있으면 analyzing 으로 두고 app/ai/runner.py 가 뒤에서 진행한다.
        연결이 없으면(개발·테스트) 예시 화자·장면 후보로 바로 analyzed."""
        s = self._session(uid, sid)
        if s.status not in ("uploaded", "failed"):
            raise errors.conflict("녹음 업로드가 끝난 세션만 분석할 수 있어요.")
        rec = self._recording(sid)
        if rec is None or rec.deleted_at is not None:
            raise errors.conflict("녹음 원본이 없어 분석할 수 없어요.")
        s.analysis_error, s.ai_recording_id = None, None
        if self.ai is not None:
            s.status = "analyzing"
            return self._session_view(uid, s)
        speakers = [{"label": lb, "ai_index": i + 1, "sample_text": seed.SPEAKER_SAMPLES[i]}
                    for i, lb in enumerate(SPEAKER_LABELS[: len(s.participants)])]
        candidates = [dict(c, rank=i + 1, observed_features=[]) for i, c in enumerate(seed.SCENE_CANDIDATES)]
        self._save_analysis(s, rec, speakers, candidates, seed.MOCK_MODEL_VERSION)
        return self._session_view(uid, s)

    def _save_analysis(self, s: m.RecordingSession, rec: m.Recording, speakers: list[dict],
                       candidates: list[dict], model: str) -> None:
        self.db.execute(delete(m.Speaker).where(m.Speaker.session_id == s.id))
        self.db.execute(delete(m.SceneCandidate).where(m.SceneCandidate.session_id == s.id))
        for sp in speakers:
            self.db.add(m.Speaker(session_id=s.id, label=sp["label"], ai_index=sp["ai_index"],
                                  sample_text=sp["sample_text"]))
        for c in candidates:
            self.db.add(m.SceneCandidate(session_id=s.id, rank=c["rank"], start_ms=c["start_ms"], end_ms=c["end_ms"],
                                         title=c["title"], quote=c["quote"], rationale=c["rationale"],
                                         observed_features=json.dumps(c["observed_features"], ensure_ascii=False),
                                         source="ai", model_version=model))
        s.status = "analyzed"
        # 초 단위로 맞춘다 (MySQL DATETIME 은 소수점 초를 반올림해서, 응답과 어긋나지 않게)
        rec.delete_after = (utcnow() + timedelta(days=self.retention_days)).replace(microsecond=0)

    # ---- AI 분석 진행용 (app/ai/runner.py 가 부른다. 사용자 권한 확인 없음 — API 로 열지 않는다)
    def _ai_job_rows(self, sid: str):
        s = self.db.get(m.RecordingSession, sid)
        rec = self._recording(sid) if s else None
        if s is None or s.status != "analyzing" or rec is None or rec.deleted_at is not None:
            return None, None
        return s, rec

    @transactional
    def ai_job(self, sid: str) -> dict | None:
        s, rec = self._ai_job_rows(sid)
        if s is None:
            return None
        group = self.db.get(m.Group, s.group_id)
        return {"ai_recording_id": s.ai_recording_id, "storage_key": rec.storage_key,
                "content_type": rec.content_type,
                "filename": "recording" + rec.storage_key[rec.storage_key.rfind("."):],
                "num_speakers": len(s.participants), "title": group.name if group else ""}

    @transactional
    def analyzing_session_ids(self) -> list[str]:
        return list(self.db.scalars(select(m.RecordingSession.id).where(m.RecordingSession.status == "analyzing")))

    @transactional
    def set_ai_recording_id(self, sid: str, rid: str) -> bool:
        s, _ = self._ai_job_rows(sid)
        if s is None:
            return False
        s.ai_recording_id = rid
        return True

    @transactional
    def complete_analysis(self, sid: str, result: dict) -> bool:
        s, rec = self._ai_job_rows(sid)
        if s is None:
            return False
        self._save_analysis(s, rec, result["speakers"], result["candidates"], result["model"])
        return True

    @transactional
    def fail_analysis(self, sid: str, message: str) -> bool:
        s = self.db.get(m.RecordingSession, sid)
        if s is None or s.status != "analyzing":
            return False
        s.status, s.analysis_error, s.ai_recording_id = "failed", message[:200], None
        return True

    @transactional
    def purge_expired_recordings(self, at: datetime | None = None) -> int:
        at = at or utcnow()
        # DB에는 시간대 없이 저장되므로 UTC 기준 시각으로 비교한다
        cutoff = at.astimezone(timezone.utc).replace(tzinfo=None)
        rows = list(self.db.scalars(select(m.Recording).where(
            m.Recording.deleted_at.is_(None), m.Recording.delete_after.is_not(None))))
        count = 0
        for rec in rows:
            if aware(rec.delete_after).astimezone(timezone.utc).replace(tzinfo=None) <= cutoff:
                count += self._drop_recording(rec, at)
        return count

    # ------------------------------------------------------------------ 5. 화자 · 장면 후보
    def _analyzed(self, uid: str, sid: str) -> m.RecordingSession:
        s = self._session(uid, sid)
        if s.status != "analyzed":
            raise errors.conflict("분석이 끝난 뒤에 볼 수 있어요.")
        return s

    def _speakers(self, sid: str) -> list[m.Speaker]:
        return list(self.db.scalars(select(m.Speaker).where(m.Speaker.session_id == sid).order_by(m.Speaker.label)))

    @staticmethod
    def _speaker_view(sp: m.Speaker) -> dict:
        return {"label": sp.label, "sample_text": sp.sample_text, "user_id": sp.user_id}

    @transactional
    def get_speakers(self, uid: str, sid: str) -> list[dict]:
        self._analyzed(uid, sid)
        return [self._speaker_view(sp) for sp in self._speakers(sid)]

    def speaker_sample(self, uid: str, sid: str, label: str) -> bytes:
        """세션 참여자만 받을 수 있다. AI 로 분석했으면 AI 서버의 샘플, 아니면 1초짜리 무음 WAV.
        AI 서버 호출은 DB 작업이 끝난 뒤에 한다 (DB 연결을 붙잡고 기다리지 않게)."""
        rid, index = self._speaker_sample_ref(uid, sid, label)
        if rid and self.ai is not None:
            return fetch_ai_sample(self.ai, rid, index)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 8000)
        return buf.getvalue()

    @transactional
    def _speaker_sample_ref(self, uid: str, sid: str, label: str) -> tuple[str | None, int | None]:
        s = self._analyzed(uid, sid)
        sp = next((sp for sp in self._speakers(sid) if sp.label == label), None)
        if sp is None:
            raise errors.not_found("화자를 찾을 수 없어요.")
        rec = self._recording(sid)
        if rec is None or rec.deleted_at is not None:
            raise errors.not_found("녹음 원본이 삭제되어 샘플을 들을 수 없어요.")
        return s.ai_recording_id, sp.ai_index

    @transactional
    def assign_speakers(self, uid: str, sid: str, assignments: dict[str, str]) -> list[dict]:
        s = self._analyzed(uid, sid)
        speakers = self._speakers(sid)
        participant_ids = {p.user_id for p in s.participants}
        if set(assignments) != {sp.label for sp in speakers}:
            raise errors.bad_request("모든 화자에 사람을 한 명씩 연결해 주세요.")
        if any(v not in participant_ids for v in assignments.values()):
            raise errors.bad_request("세션 참여자만 연결할 수 있어요.")
        if len(set(assignments.values())) != len(assignments):
            raise errors.bad_request("한 사람을 두 화자에 연결할 수 없어요.")
        for sp in speakers:
            if sp.user_id != assignments[sp.label]:
                sp.user_id, sp.ai_synced_at = assignments[sp.label], None   # AI 서버에 다시 보내야 함
        self.db.flush()
        return [self._speaker_view(sp) for sp in speakers]

    # ---- AI 화자 연결용 (app/ai/runner.py 가 부른다. API 로 열지 않는다)
    @transactional
    def ai_speaker_job(self, sid: str) -> dict | None:
        """AI 서버에 아직 보내지 않은 화자 연결. 보낼 게 없으면 None.
        사진은 지금도 '프로필 사진 AI 참고'(photo_ai)에 동의한 사람 것만 넣는다."""
        s = self.db.get(m.RecordingSession, sid)
        if s is None or s.status != "analyzed" or not s.ai_recording_id:
            return None
        todo = []
        for sp in self._speakers(sid):
            if sp.user_id and sp.ai_synced_at is None:
                u = self.db.get(m.User, sp.user_id)
                photo = self._photo(sp.user_id)
                consent = self.db.get(m.UserAgreement, (sp.user_id, rules.PHOTO_CONSENT_ITEM))
                name = DELETED_NAME if u is None or u.deleted_at else (u.display_name or sp.label)
                todo.append({"label": sp.label, "ai_index": sp.ai_index, "user_id": sp.user_id,
                             "name": name,
                             "photo_key": photo.storage_key if photo and consent and consent.agreed else None})
        return {"ai_recording_id": s.ai_recording_id, "speakers": todo} if todo else None

    @transactional
    def mark_speaker_synced(self, sid: str, label: str, user_id: str) -> bool:
        sp = next((sp for sp in self._speakers(sid) if sp.label == label), None)
        if sp is None or sp.user_id != user_id:
            return False
        sp.ai_synced_at = utcnow()
        return True

    # ---- AI 쪽 지우기·사진 회수용 (app/ai/runner.py 의 정리 작업이 부른다)
    @transactional
    def ai_cleanup_job(self, sid: str) -> dict | None:
        s = self.db.get(m.RecordingSession, sid)
        if s is None or not s.ai_cleanup:
            return None
        if not s.ai_recording_id:
            s.ai_cleanup = None
            return None
        return {"ai_recording_id": s.ai_recording_id, "kind": s.ai_cleanup}

    @transactional
    def finish_ai_cleanup(self, sid: str, kind: str) -> None:
        s = self.db.get(m.RecordingSession, sid)
        if s is not None and s.ai_cleanup == kind:   # 그사이 all 로 바뀌었으면 그대로 둔다
            s.ai_cleanup = None
            if kind == "all":
                s.ai_recording_id = None              # AI 쪽에 더는 아무것도 없음

    @transactional
    def ai_cleanup_session_ids(self) -> list[str]:
        return list(self.db.scalars(select(m.RecordingSession.id).where(m.RecordingSession.ai_cleanup.is_not(None))))

    @transactional
    def ai_resync_session_ids(self) -> list[str]:
        """사진 회수 등으로 화자 연결을 AI 서버에 다시 보내야 하는 세션."""
        return list(self.db.scalars(
            select(m.RecordingSession.id).join(m.Speaker, m.Speaker.session_id == m.RecordingSession.id).where(
                m.RecordingSession.status == "analyzed", m.RecordingSession.ai_recording_id.is_not(None),
                m.RecordingSession.ai_cleanup.is_(None), m.Speaker.user_id.is_not(None),
                m.Speaker.ai_synced_at.is_(None)).distinct()))

    @transactional
    def speakers_synced(self, sid: str) -> bool:
        return all(sp.user_id and sp.ai_synced_at for sp in self._speakers(sid))

    @transactional
    def get_candidates(self, uid: str, sid: str) -> list[dict]:
        self._analyzed(uid, sid)
        rows = self.db.scalars(select(m.SceneCandidate).where(m.SceneCandidate.session_id == sid)
                               .order_by(m.SceneCandidate.rank))
        return [{"id": c.id, "rank": c.rank, "start_ms": c.start_ms, "end_ms": c.end_ms, "title": c.title,
                 "quote": c.quote, "rationale": c.rationale,
                 "rationale_kind": "estimate" if c.source == "ai" else "user",
                 "observed_features": json.loads(c.observed_features) if c.observed_features else []} for c in rows]

    # ------------------------------------------------------------------ 6. 그림체 · 웹툰
    @transactional
    def list_styles(self) -> list[dict]:
        order = {s["key"]: i for i, s in enumerate(seed.COMIC_STYLES)}
        rows = sorted(self.db.scalars(select(m.ComicStyle).where(m.ComicStyle.active.is_(True))),
                      key=lambda s: order.get(s.key, 99))
        return [{"key": s.key, "name": s.name, "description": s.description, "image": s.image} for s in rows]

    @staticmethod
    def _make_panels(label_to_user: dict[str, str]) -> list[m.Panel]:
        return [m.Panel(panel_order=i + 1, speaker_user_id=label_to_user.get(label), dialogue=text, scene_desc=scene)
                for i, (scene, label, text) in enumerate(seed.PANELS)]

    def _episode(self, uid: str, eid: str) -> m.Episode:
        e = self.db.get(m.Episode, eid)
        if e is None or e.deleted_at is not None:
            raise errors.not_found("회차를 찾을 수 없어요.")
        self._require_member(e.group_id, uid)
        return e

    def _episode_view(self, uid: str, e: m.Episode) -> dict:
        self.db.flush()
        panels = [{"order": p.panel_order, "speaker_user_id": p.speaker_user_id, "dialogue": p.dialogue,
                   "scene_desc": p.scene_desc, "edited_by_user": p.edited_by_user,
                   "image_url": episode_image_url(e.id, p.image_key, p.panel_order),
                   "speaker_name": self._name_for(uid, p.speaker_user_id) if p.speaker_user_id else None}
                  for p in sorted(e.panels, key=lambda p: p.panel_order)]
        return {"id": e.id, "group_id": e.group_id, "status": e.status, "episode_no": e.episode_no,
                "title": e.title, "style_key": e.style_key, "visibility": e.visibility,
                "created_at": iso(e.created_at), "saved_at": iso(e.saved_at), "panels": panels,
                "image_url": episode_image_url(e.id, e.image_key),
                "sample_image": bool(e.image_sample), "error": e.generation_error}

    def _ai_slot_busy(self, sid: str, rank: int, except_eid: str | None = None) -> bool:
        q = select(func.count()).select_from(m.Episode).where(
            m.Episode.session_id == sid, m.Episode.ai_rank == rank, m.Episode.status == "generating",
            m.Episode.deleted_at.is_(None))
        if except_eid:
            q = q.where(m.Episode.id != except_eid)
        return self.db.scalar(q) > 0

    def _ai_current_eid(self, e: m.Episode) -> str | None:
        """AI 서버는 장면 하나에 웹툰 하나만 들고 있다. 그 그림이 지금 어느 회차 것인지."""
        cand = self.db.get(m.SceneCandidate, e.scene_candidate_id) if e.scene_candidate_id else None
        return cand.ai_webtoon_episode_id if cand else None

    @transactional
    def create_episode(self, uid: str, sid: str, candidate_id: str, style_key: str) -> dict:
        s = self._analyzed(uid, sid)
        cand = self.db.get(m.SceneCandidate, candidate_id)
        if cand is None or cand.session_id != sid:
            raise errors.bad_request("이 세션의 장면 후보가 아니에요.")
        style = self.db.get(m.ComicStyle, style_key)
        if style is None or not style.active:
            raise errors.bad_request("없는 그림체예요.")
        speakers = self._speakers(sid)
        if any(sp.user_id is None for sp in speakers):
            raise errors.conflict("목소리 연결을 먼저 완료해 주세요.")
        use_ai = self.ai is not None and bool(s.ai_recording_id)
        if use_ai and self._ai_slot_busy(sid, cand.rank):
            raise errors.conflict("이 장면은 지금 웹툰을 그리는 중이에요. 끝난 뒤 다시 시도해 주세요.")
        e = m.Episode(group_id=s.group_id, session_id=sid, scene_candidate_id=candidate_id, title=cand.title[:30],
                      style_key=style_key, status="generating" if use_ai else "ready",
                      visibility=DEFAULT_VISIBILITY, created_by=uid)
        if use_ai:   # AI 서버가 뒤에서 그린다 (app/ai/runner.py)
            e.ai_rank, e.ai_requested_at = cand.rank, utcnow()
            self.db.add(e)
            self.db.flush()
            cand.ai_webtoon_episode_id = e.id
        else:        # AI_MODE=mock: 예시 4컷으로 바로 ready
            label_to_user = {sp.label: sp.user_id for sp in speakers}
            panels = self._make_panels(label_to_user)
            for p in panels:
                p.speaker_user_id = p.speaker_user_id or speakers[0].user_id
            e.panels = panels
        self.db.add(e)
        return self._episode_view(uid, e)

    @transactional
    def get_episode(self, uid: str, eid: str) -> dict:
        return self._episode_view(uid, self._episode(uid, eid))

    @transactional
    def retry_episode(self, uid: str, eid: str) -> dict:
        """실패한 회차 다시 만들기. AI 회차는 저장 전(ready)이면 다시 그리기도 된다 (사람·사진을 바꾼 뒤 등)."""
        e = self._episode(uid, eid)
        if e.ai_rank is not None and self.ai is not None:
            if e.status not in ("failed", "ready"):
                raise errors.conflict("실패했거나 저장 전인 회차만 다시 만들 수 있어요.")
            if self._ai_slot_busy(e.session_id, e.ai_rank, except_eid=eid):
                raise errors.conflict("이 장면은 지금 웹툰을 그리는 중이에요. 끝난 뒤 다시 시도해 주세요.")
            e.status, e.generation_error, e.ai_requested_at = "generating", None, utcnow()
            cand = self.db.get(m.SceneCandidate, e.scene_candidate_id) if e.scene_candidate_id else None
            if cand:
                cand.ai_webtoon_episode_id = e.id
            return self._episode_view(uid, e)
        if e.status != "failed":
            raise errors.conflict("실패한 회차만 다시 만들 수 있어요.")
        e.status = "ready"
        return self._episode_view(uid, e)

    # ---- AI 웹툰 진행용 (app/ai/runner.py, app/ai/webtoon.py 가 부른다. API 로 열지 않는다)
    @transactional
    def ai_webtoon_job(self, eid: str) -> dict | None:
        e = self.db.get(m.Episode, eid)
        if e is None or e.deleted_at is not None or e.status != "generating" or e.ai_rank is None:
            return None
        s = self.db.get(m.RecordingSession, e.session_id) if e.session_id else None
        if s is None or not s.ai_recording_id:
            return None
        return {"ai_recording_id": s.ai_recording_id, "rank": e.ai_rank, "style_key": e.style_key,
                "session_id": s.id}

    @transactional
    def generating_episode_ids(self) -> list[str]:
        return list(self.db.scalars(select(m.Episode.id).where(
            m.Episode.status == "generating", m.Episode.ai_rank.is_not(None), m.Episode.deleted_at.is_(None))))

    @transactional
    def complete_webtoon(self, eid: str, result: dict, keys: dict) -> list[str] | None:
        """AI 가 그린 4컷과 복사해 둔 그림 파일을 저장한다. 지울 예전 파일 목록, 이미 늦었으면 None."""
        e = self.db.get(m.Episode, eid)
        if e is None or e.deleted_at is not None or e.status != "generating":
            return None
        label_to_user = {sp.label: sp.user_id for sp in self._speakers(e.session_id)}
        old = [e.image_key] + [p.image_key for p in e.panels]
        e.panels.clear()
        self.db.flush()
        for p in result["panels"]:
            e.panels.append(m.Panel(panel_order=p["order"], speaker_user_id=label_to_user.get(p["speaker_label"]),
                                    dialogue=p["dialogue"], scene_desc="", image_key=keys["panels"][p["order"]]))
        e.image_key, e.image_sample, e.status, e.generation_error = keys["full"], result["sample"], "ready", None
        return [k for k in old if k]

    @transactional
    def fail_webtoon(self, eid: str, message: str) -> bool:
        e = self.db.get(m.Episode, eid)
        if e is None or e.status != "generating":
            return False
        e.status, e.generation_error = "failed", message[:200]
        return True

    def episode_image(self, uid: str, eid: str, order: int | None = None) -> tuple[bytes, str]:
        """회차 그림 (order 없으면 2×2 완성 그림). 그 모임 멤버만. 파일 읽기는 DB 작업 뒤에."""
        key = self._episode_image_key(uid, eid, order)
        data = self.files.get(key) if key else None
        if data is None:
            raise errors.not_found("그림이 아직 없어요.")
        return data, files.image_type_for(key)

    @transactional
    def _episode_image_key(self, uid: str, eid: str, order: int | None) -> str | None:
        e = self._episode(uid, eid)
        if order is None:
            return e.image_key
        return next((p.image_key for p in e.panels if p.panel_order == order), None)

    @transactional
    def ai_panel_edit_ref(self, uid: str, eid: str, order: int, dialogue: str | None,
                          speaker_user_id: str | None) -> dict | None:
        """AI 로 그린 회차의 대사·인물 수정을 확인하고 AI 서버에 보낼 값을 돌려준다. AI 회차가 아니면 None."""
        e = self._episode(uid, eid)
        if e.ai_rank is None:
            return None
        if e.status not in ("ready", "saved"):
            raise errors.conflict("완성된 회차만 수정할 수 있어요.")
        if not any(p.panel_order == order for p in e.panels):
            raise errors.not_found("컷 번호는 1~4예요.")
        if self._ai_current_eid(e) != eid:
            raise errors.conflict("같은 장면으로 새 웹툰을 만들어서 이 회차의 그림은 더 이상 고칠 수 없어요.")
        label = None
        if speaker_user_id is not None:
            label = next((sp.label for sp in self._speakers(e.session_id) if sp.user_id == speaker_user_id), None)
            if label is None:
                raise errors.bad_request("이 대화의 화자로 연결된 사람만 고를 수 있어요.")
        text = check_ai_dialogue(dialogue)
        s = self.db.get(m.RecordingSession, e.session_id)
        return {"ai_recording_id": s.ai_recording_id, "rank": e.ai_rank, "order": order,
                "text": text, "speaker_label": label}

    @transactional
    def apply_panel_edit(self, uid: str, eid: str, order: int, dialogue: str | None, speaker_user_id: str | None,
                         full_key: str, panel_key: str) -> tuple[dict, list[str]]:
        e = self._episode(uid, eid)
        panel = next(p for p in e.panels if p.panel_order == order)
        old = [e.image_key, panel.image_key]
        if dialogue is not None:
            panel.dialogue = dialogue.strip()
        if speaker_user_id is not None:
            panel.speaker_user_id = speaker_user_id
        panel.edited_by_user, panel.image_key, e.image_key = True, panel_key, full_key
        return self._episode_view(uid, e), [k for k in old if k]

    @transactional
    def patch_panel(self, uid: str, eid: str, order: int, dialogue: str | None, speaker_user_id: str | None) -> dict:
        e = self._episode(uid, eid)
        if e.status not in ("ready", "saved"):
            raise errors.conflict("완성된 회차만 수정할 수 있어요.")
        panel = next((p for p in e.panels if p.panel_order == order), None)
        if panel is None:
            raise errors.not_found("컷 번호는 1~4예요.")
        if dialogue is not None:
            dialogue = dialogue.strip()
            if not 1 <= len(dialogue) <= MAX_DIALOGUE:
                raise errors.bad_request(f"대사는 1~{MAX_DIALOGUE}자로 입력해 주세요.")
            panel.dialogue = dialogue
        if speaker_user_id is not None:
            allowed = set(self._joined_ids(e.group_id))
            if e.session_id:
                allowed = {p.user_id for p in self.db.get(m.RecordingSession, e.session_id).participants}
            if speaker_user_id not in allowed:
                raise errors.bad_request("대화에 참여한 사람만 고를 수 있어요.")
            panel.speaker_user_id = speaker_user_id
        panel.edited_by_user = True
        return self._episode_view(uid, e)

    @transactional
    def save_episode(self, uid: str, eid: str) -> dict:
        e = self._episode(uid, eid)
        if e.status != "ready":
            raise errors.conflict("완성되었고 아직 저장하지 않은 회차만 저장할 수 있어요.")
        g = self.db.get(m.Group, e.group_id, with_for_update=True)  # 동시에 저장해도 번호가 겹치지 않게
        g.last_episode_no += 1
        e.episode_no, e.status, e.saved_at = g.last_episode_no, "saved", utcnow()
        return self._episode_view(uid, e)

    @transactional
    def patch_episode(self, uid: str, eid: str, title: str | None, visibility: str | None) -> dict:
        e = self._episode(uid, eid)
        if title is not None:
            title = title.strip()
            if not 1 <= len(title) <= 30:
                raise errors.bad_request("제목은 1~30자로 입력해 주세요.")
            e.title = title
        if visibility is not None:
            if visibility not in VISIBILITIES:
                raise errors.bad_request("visibility는 private, group, public 중 하나예요.")
            e.visibility = visibility
        return self._episode_view(uid, e)

    @transactional
    def delete_episode(self, uid: str, eid: str) -> None:
        e = self._episode(uid, eid)
        e.deleted_at = utcnow()
        for key in [e.image_key] + [p.image_key for p in e.panels]:
            self.files.delete(key)   # 회차를 지우면 그림 파일도 지운다

    # ------------------------------------------------------------------ 7. 아카이브
    @transactional
    def archive(self, uid: str, q: str | None) -> list[dict]:
        q = (q or "").strip()
        books = []
        for g in self.list_groups(uid):
            if q and q not in g["name"]:
                continue
            count = self.db.scalar(select(func.count()).select_from(self._saved_episodes(g["id"]).subquery()))
            books.append(dict(g, episode_count=count))
        return books

    @transactional
    def group_episodes(self, uid: str, gid: str) -> list[dict]:
        self._require_member(gid, uid)
        rows = self.db.scalars(self._saved_episodes(gid).order_by(m.Episode.episode_no.desc()))
        return [{"id": e.id, "episode_no": e.episode_no, "title": e.title, "style_key": e.style_key,
                 "created_at": iso(e.saved_at), "thumbnail_url": None} for e in rows]

    # ------------------------------------------------------------------ 8. QR 초대 코드
    @staticmethod
    def _invite_view(c: m.GroupInviteCode) -> dict:
        return {"code": c.code, "group_id": c.group_id,
                "join_url": rules.invite_join_url(c.group_id, c.code), "expires_at": iso(c.expires_at)}

    @transactional
    def create_invite_code(self, uid: str, gid: str) -> dict:
        self._require_member(gid, uid)
        at = self.clock().replace(microsecond=0)
        for c in self.db.scalars(select(m.GroupInviteCode).where(
                m.GroupInviteCode.group_id == gid, m.GroupInviteCode.revoked_at.is_(None))):
            c.revoked_at = at
        code = rules.new_invite_code()
        while self.db.get(m.GroupInviteCode, code) is not None:
            code = rules.new_invite_code()
        c = m.GroupInviteCode(code=code, group_id=gid, created_by=uid, created_at=at,
                              expires_at=at + rules.INVITE_CODE_TTL)
        self.db.add(c)
        self.db.flush()
        return self._invite_view(c)

    def _valid_code(self, code: str) -> m.GroupInviteCode:
        c = self.db.get(m.GroupInviteCode, (code or "").strip().upper())
        if c is None or c.revoked_at is not None or aware(c.expires_at) <= self.clock():
            raise errors.not_found("만료됐거나 없는 초대 코드예요. 모임 멤버에게 새 QR을 받아 주세요.")
        return c

    @transactional
    def preview_invite(self, uid: str, code: str) -> dict:
        c = self._valid_code(code)
        g = self.db.get(m.Group, c.group_id)
        row = self.db.get(m.GroupMember, (g.id, uid))
        return {"group": {"id": g.id, "name": g.name, "member_count": len(self._joined_ids(g.id))},
                "expires_at": iso(c.expires_at), "already_member": bool(row and row.status == "joined")}

    @transactional
    def join_by_invite(self, uid: str, code: str) -> dict:
        self._user(uid)
        c = self._valid_code(code)
        gid = c.group_id
        row = self.db.get(m.GroupMember, (gid, uid))
        if row and row.status == "joined":
            return self.get_group(uid, gid)
        if not (row and row.status == "invited") and self._active_member_count(gid) >= rules.MAX_GROUP_MEMBERS:
            raise errors.conflict(f"모임은 최대 {rules.MAX_GROUP_MEMBERS}명이라 더 들어갈 수 없어요.", code="GROUP_FULL")
        self._add_member(gid, uid, "joined", "member")
        return self.get_group(uid, gid)

    # ------------------------------------------------------------------ 9. 가입 약관 동의
    @transactional
    def get_agreements(self, uid: str) -> dict:
        self._user(uid)
        rows = {a.item: a for a in self.db.scalars(select(m.UserAgreement).where(m.UserAgreement.user_id == uid))}
        items, version = [], None
        for key, label, required in rules.AGREEMENT_ITEMS:
            a = rows.get(key)
            agreed = bool(a and a.agreed)
            if a:
                version = a.version
            items.append({"key": key, "label": label, "description": rules.AGREEMENT_DESCRIPTIONS[key],
                          "required": required, "agreed": agreed,
                          "agreed_at": iso(a.agreed_at) if agreed else None})
        return {"version": version, "items": items,
                "all_required_agreed": all(i["agreed"] for i in items if i["required"])}

    def _recording_consented(self, uids: set[str]) -> set[str]:
        return set(self.db.scalars(select(m.UserAgreement.user_id).where(
            m.UserAgreement.user_id.in_(uids), m.UserAgreement.item == rules.RECORDING_CONSENT_ITEM,
            m.UserAgreement.agreed.is_(True))))

    def _withdraw_recording_consent(self, uid: str) -> None:
        """녹음 전 세션의 동의를 철회하고 폐기한다. 녹음 중인 세션이 있으면 철회할 수 없다."""
        rows = self.db.execute(select(m.RecordingSession, m.SessionParticipant).join(m.SessionParticipant).where(
            m.SessionParticipant.user_id == uid)).all()
        if any(s.status == "recording" for s, _ in rows):
            raise errors.conflict("녹음 중에는 녹음 동의를 철회할 수 없어요. 녹음이 끝난 뒤 다시 시도해 주세요.")
        for s, p in rows:
            if s.status in ("waiting_consent", "ready") and p.consent_status == "agreed":
                p.consent_status, p.withdrawn_at = "withdrawn", utcnow()
                self._discard(s)

    @transactional
    def put_agreements(self, uid: str, version: str, items: dict[str, bool]) -> dict:
        self._user(uid)
        version = (version or "").strip()
        if not 1 <= len(version) <= rules.MAX_TERMS_VERSION:
            raise errors.bad_request("약관 버전을 보내 주세요.")
        unknown = set(items) - rules.AGREEMENT_KEYS
        if unknown:
            raise errors.bad_request(f"알 수 없는 동의 항목: {', '.join(sorted(unknown))}")
        if items.get(rules.RECORDING_CONSENT_ITEM) is False and self._recording_consented({uid}):
            self._withdraw_recording_consent(uid)
        if items.get(rules.PHOTO_CONSENT_ITEM) is False:
            self._drop_photo(uid, withdrawn=True)   # 사진 AI 참고 동의를 철회하면 사진도 지운다
        at = self.clock().replace(microsecond=0)
        for key, agreed in items.items():
            a = self.db.get(m.UserAgreement, (uid, key))
            if agreed:
                if a is None:
                    self.db.add(m.UserAgreement(user_id=uid, item=key, version=version, agreed=True, agreed_at=at))
                elif not (a.agreed and a.version == version):
                    a.agreed, a.version, a.agreed_at, a.withdrawn_at = True, version, at, None
            elif a is not None and a.agreed:
                a.agreed, a.withdrawn_at = False, at
        self.db.flush()
        return self.get_agreements(uid)

    # ------------------------------------------------------------------ 개발용 (APP_ENV=local/test 에서만 노출)
    @transactional
    def dev_simulate_consents(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        for p in list(s.participants):
            if p.user_id != uid and p.consent_status == "pending":
                self.consent(p.user_id, sid, True)
        return self._session_view(uid, s)

    @transactional
    def dev_simulate_invite_accepts(self, uid: str, gid: str) -> dict:
        self._require_member(gid, uid)
        for row in list(self.db.scalars(select(m.GroupMember).where(
                m.GroupMember.group_id == gid, m.GroupMember.status == "invited"))):
            self.respond_group_invite(row.user_id, gid, True)
        return self.get_group(uid, gid)

    # ------------------------------------------------------------------ 점검용 (테스트·운영 확인)
    @transactional
    def audit_session(self, sid: str) -> dict:
        """권한 확인 없이 세션 내부 상태를 본다. API로는 노출하지 않는다."""
        s = self.db.get(m.RecordingSession, sid)
        rec = self._recording(sid)
        return {"status": s.status,
                "recording": None if rec is None else {"deleted_at": iso(rec.deleted_at)},
                "participants": [{"user_id": p.user_id, "consent_status": p.consent_status}
                                 for p in self._participants(s)]}
