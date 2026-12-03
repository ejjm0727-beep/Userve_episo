"""목업 저장소: 메모리에 데이터를 두고 docs/api.md 의 규칙대로 동작한다.

- 서버를 껐다 켜면 데이터가 처음 상태로 돌아간다.
- FastAPI 없이도 동작하도록 순수 파이썬으로 작성했다 (규칙만 따로 테스트 가능).
- DB가 붙으면 같은 메서드 이름으로 DB 버전을 만들어 바꿔 끼운다.
- 업로드된 파일(녹음, 사진)은 파일 저장소(app/core/files.py)에 둔다. 기본은 메모리.
- 감정·취한 정도·심리 상태를 판단하는 값은 만들지도, 돌려주지도 않는다.
- MVP 결정(2026-11-25): 회차는 모임 멤버에게 자동 공유, 녹음 원본은 분석 후 7일 안에 자동 삭제,
  녹음 중에는 철회 불가, 모임 탈퇴 = 동의 철회, 화자 최대 4명.
"""

from __future__ import annotations

import io
import secrets
import uuid
import wave
from datetime import datetime, timedelta, timezone

from app.core import errors, files, rules
from app.mock import seed

SPEAKER_LABELS = ["A", "B", "C", "D"]


def photo_url(uid: str, key: str) -> str:
    """앱이 사진을 받는 주소. 사진을 바꾸면 v 가 바뀌어 캐시된 옛 사진을 쓰지 않는다."""
    return f"/v1/users/{uid}/photo?v={key.rsplit('-', 1)[-1].split('.')[0]}"


AI_MAX_DIALOGUE = 40   # AI 서버가 말풍선에 넣을 수 있는 길이
DELETED_NAME = "탈퇴한 사용자"   # 탈퇴한 사람은 AI 서버에 이름 대신 이것을 보낸다


def check_ai_dialogue(dialogue: str | None) -> str | None:
    if dialogue is None:
        return None
    dialogue = dialogue.strip()
    if not 1 <= len(dialogue) <= AI_MAX_DIALOGUE:
        raise errors.bad_request(f"대사는 1~{AI_MAX_DIALOGUE}자로 입력해 주세요.")
    return dialogue


def episode_image_url(eid: str, key: str | None, order: int | None = None) -> str | None:
    """앱이 회차 그림을 받는 주소 (모임 멤버만). 그림이 바뀌면 v 가 바뀐다."""
    if not key:
        return None
    v = key.rsplit("-", 1)[-1].split(".")[0]
    path = f"/v1/episodes/{eid}/image" if order is None else f"/v1/episodes/{eid}/panels/{order}/image"
    return f"{path}?v={v}"


def fetch_ai_sample(ai, rid: str, index: int) -> bytes:
    """AI 서버에서 화자 목소리 샘플을 받는다. 앱에는 백엔드를 거쳐 세션 참여자에게만 준다."""
    from app.ai.client import AiError, AiUnavailable
    try:
        data = ai.speaker_sample(rid, index)
    except AiUnavailable:
        raise errors.ApiError(503, "AI_UNAVAILABLE", "AI 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.") from None
    except AiError:
        data = None
    if data is None:
        raise errors.not_found("녹음 원본이 삭제되어 샘플을 들을 수 없어요.")
    return data


def check_photo(content_type: str, data: bytes) -> None:
    if files.base_type(content_type) not in files.IMAGE_TYPES:
        raise errors.bad_request("JPG·PNG·WEBP 이미지만 올릴 수 있어요.")
    if not data:
        raise errors.bad_request("빈 파일이에요.")
    if len(data) > files.MAX_PHOTO_BYTES:
        raise errors.too_large("사진은 10MB 이하만 올릴 수 있어요.")


def check_recording(content_type: str, data: bytes) -> None:
    if files.base_type(content_type) not in files.AUDIO_TYPES:
        raise errors.bad_request("음성 파일(m4a·mp3·wav 등)만 올릴 수 있어요.")
    if not data:
        raise errors.bad_request("빈 파일이에요.")
    if len(data) > files.MAX_RECORDING_BYTES:
        raise errors.too_large("녹음 파일은 90MB 이하만 올릴 수 있어요.")
VISIBILITIES = {"private", "group", "public"}
DEFAULT_VISIBILITY = "group"   # 모임 멤버에게 자동 공유 (MVP 결정)
RECORDING_RETENTION_DAYS = 7  # 분석이 끝난 뒤 녹음 원본 보관 기간
MAX_NAME = 12
MAX_GROUP_NAME = 20
MAX_DIALOGUE = 100
MIN_DURATION_SEC, MAX_DURATION_SEC = 30, 3600


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def now() -> str:
    return iso(datetime.now(timezone.utc))


def new_id() -> str:
    return str(uuid.uuid4())


class MockStore:
    def __init__(self, retention_days: int = RECORDING_RETENTION_DAYS, file_storage=None) -> None:
        self.retention_days = retention_days
        self.files = file_storage or files.MemoryFileStorage()
        self.ai = None             # AI 서버 연결 (app/ai/client.py). None 이면 예시 분석 결과를 바로 만든다
        self.users: dict[str, dict] = {}
        self.devices: dict[str, str] = {}          # device_id → user_id
        self.tokens: dict[str, str] = {}           # access_token → user_id
        self.photos: dict[str, dict] = {}          # user_id → 사진 정보
        self.friendships: dict[str, dict] = {}
        self.nicknames: dict[tuple[str, str], str] = {}
        self.groups: dict[str, dict] = {}
        self.members: dict[tuple[str, str], dict] = {}   # (group_id, user_id) → 멤버 정보
        self.sessions: dict[str, dict] = {}
        self.invite_codes: dict[str, dict] = {}   # code → 초대 코드 정보
        self.agreements: dict[tuple[str, str], dict] = {}   # (user_id, 항목) → 동의 기록
        self.clock = lambda: datetime.now(timezone.utc)      # 테스트에서 시간을 바꿔 끼울 수 있게
        self.episodes: dict[str, dict] = {}
        self.styles = {s["key"]: dict(s, active=True) for s in seed.COMIC_STYLES}
        self._seed_demo_world()

    # ------------------------------------------------------------------ 데모 데이터
    def _seed_demo_world(self) -> None:
        for key, name, handle in seed.DEMO_USERS:
            uid = seed.demo_id(f"user:{key}")
            self.users[uid] = self._user_row(uid, name, handle)
        for key, name, headline, cover, member_keys in seed.DEMO_GROUPS:
            gid = seed.demo_id(f"group:{key}")
            self.groups[gid] = {
                "id": gid, "name": name, "headline": list(headline), "cover_index": cover,
                "created_by": seed.demo_id(f"user:{member_keys[0]}"), "created_at": now(),
                "last_episode_no": 0,
            }
            for mk in member_keys:
                self._add_member(gid, seed.demo_id(f"user:{mk}"), "joined", "member")

    def _attach_demo_world(self, uid: str) -> None:
        """새 사용자를 데모 친구·모임·회차와 연결한다 (프론트 예시 화면과 같은 상태)."""
        for key in seed.DEMO_FRIENDS:
            self._make_friendship(uid, seed.demo_id(f"user:{key}"), "accepted")
        self._make_friendship(seed.demo_id(f"user:{seed.DEMO_INCOMING_REQUEST}"), uid, "pending")
        for key, *_rest in seed.DEMO_GROUPS:
            gid = seed.demo_id(f"group:{key}")
            self._add_member(gid, uid, "joined", "member")
            for no, title, date in seed.DEMO_EPISODES[key]:
                self._seed_episode(gid, uid, no, title, date)

    def _seed_episode(self, gid: str, uid: str, no: int, title: str, date: str) -> None:
        if any(e["group_id"] == gid and e["episode_no"] == no for e in self.episodes.values()):
            return
        people = [uid] + [m for (g, m), row in self.members.items() if g == gid and m != uid and row["status"] == "joined"]
        label_to_user = {label: people[i % len(people)] for i, label in enumerate(SPEAKER_LABELS)}
        eid = new_id()
        self.episodes[eid] = {
            "id": eid, "group_id": gid, "session_id": None, "scene_candidate_id": None,
            "episode_no": no, "title": title, "style_key": "retro-anime", "status": "saved",
            "visibility": DEFAULT_VISIBILITY, "created_by": uid,
            "created_at": f"{date}T11:00:00Z", "saved_at": f"{date}T11:00:00Z", "deleted_at": None,
            "panels": self._make_panels(label_to_user),
        }
        self.groups[gid]["last_episode_no"] = max(self.groups[gid]["last_episode_no"], no)

    # ------------------------------------------------------------------ 공통 도우미
    @staticmethod
    def _user_row(uid: str, name: str, handle: str | None) -> dict:
        return {
            "id": uid, "display_name": name, "handle": handle, "notifications_enabled": True,
            "created_at": now(), "deleted_at": None,
        }

    def _add_member(self, gid: str, uid: str, status: str, role: str) -> None:
        self.members[(gid, uid)] = {
            "group_id": gid, "user_id": uid, "role": role, "status": status,
            "invited_at": now(), "joined_at": now() if status == "joined" else None,
        }

    def _make_friendship(self, requester: str, addressee: str, status: str) -> dict:
        fid = new_id()
        row = {"id": fid, "requester_id": requester, "addressee_id": addressee, "status": status,
               "created_at": now(), "responded_at": now() if status != "pending" else None}
        self.friendships[fid] = row
        return row

    def _user(self, uid: str) -> dict:
        user = self.users.get(uid)
        if not user or user["deleted_at"]:
            raise errors.not_found("사용자를 찾을 수 없어요.")
        return user

    def _name_for(self, viewer: str, uid: str) -> str:
        return self.nicknames.get((viewer, uid)) or self.users[uid]["display_name"]

    def _friendship_between(self, a: str, b: str) -> dict | None:
        for f in self.friendships.values():
            if {f["requester_id"], f["addressee_id"]} == {a, b} and f["status"] in ("pending", "accepted"):
                return f
        return None

    def _are_friends(self, a: str, b: str) -> bool:
        f = self._friendship_between(a, b)
        return bool(f and f["status"] == "accepted")

    def _require_member(self, gid: str, uid: str) -> dict:
        group = self.groups.get(gid)
        if not group:
            raise errors.not_found("모임을 찾을 수 없어요.")
        m = self.members.get((gid, uid))
        if not m or m["status"] != "joined":
            raise errors.forbidden("모임 멤버만 볼 수 있어요.")
        return group

    def _active_member_count(self, gid: str) -> int:
        return sum(1 for (g, _), m in self.members.items() if g == gid and m["status"] in ("joined", "invited"))

    def _joined_ids(self, gid: str) -> list[str]:
        return [u for (g, u), m in self.members.items() if g == gid and m["status"] == "joined"]

    def _share_group(self, a: str, b: str) -> bool:
        mine = {g for (g, u), m in self.members.items() if u == a and m["status"] == "joined"}
        return any(g in mine and u == b and m["status"] == "joined" for (g, u), m in self.members.items())

    def _photo_url(self, uid: str) -> str | None:
        photo = self.photos.get(uid)
        return photo_url(uid, photo["key"]) if photo else None

    # ------------------------------------------------------------------ 1. 계정
    def auth_device(self, device_id: str) -> dict:
        device_id = (device_id or "").strip()
        if not 8 <= len(device_id) <= 200:
            raise errors.bad_request("device_id는 8~200자여야 해요.")
        is_new = device_id not in self.devices or self.users[self.devices[device_id]]["deleted_at"]
        if is_new:
            uid = new_id()
            self.users[uid] = self._user_row(uid, "", None)
            self.devices[device_id] = uid
            self._attach_demo_world(uid)
        uid = self.devices[device_id]
        token = secrets.token_urlsafe(32)
        self.tokens[token] = uid
        return {"access_token": token, "user_id": uid, "is_new": bool(is_new)}

    def user_for_token(self, token: str | None) -> str:
        uid = self.tokens.get(token or "")
        if not uid or self.users[uid]["deleted_at"]:
            raise errors.unauthorized()
        return uid

    def get_me(self, uid: str) -> dict:
        u = self._user(uid)
        photo = self.photos.get(uid)
        return {
            "id": uid, "display_name": u["display_name"], "handle": u["handle"],
            "photo_url": self._photo_url(uid),
            "profile_completed": bool(u["display_name"] and photo),
            "notifications_enabled": u["notifications_enabled"],
        }

    def _check_name(self, name: str) -> str:
        name = (name or "").strip()
        if not 1 <= len(name) <= MAX_NAME:
            raise errors.bad_request(f"이름은 1~{MAX_NAME}자로 입력해 주세요.")
        return name

    def put_profile(self, uid: str, display_name: str) -> dict:
        u = self._user(uid)
        u["display_name"] = self._check_name(display_name)
        if not u["handle"]:
            u["handle"] = f"@user.{uid[:6]}"
        return self.get_me(uid)

    def put_photo(self, uid: str, content_type: str, data: bytes) -> dict:
        """가입 약관의 '프로필 사진 AI 참고'(photo_ai)에 동의한 사람만 올릴 수 있다."""
        self._user(uid)
        consent = self.agreements.get((uid, rules.PHOTO_CONSENT_ITEM))
        if not (consent and consent["agreed"]):
            raise errors.photo_consent_required()
        check_photo(content_type, data)
        key = files.photo_key(uid, content_type)
        self.files.put(key, data)
        self._drop_photo(uid)
        ts = iso(consent["agreed_at"])
        self.photos[uid] = {"key": key, "size": len(data), "ai_reference_consented_at": ts}
        self._resync_speakers_of(uid)   # 새 사진을 AI 서버에도 보낸다
        return {"photo_url": self._photo_url(uid), "ai_reference_consented_at": ts}

    def _drop_photo(self, uid: str) -> None:
        old = self.photos.pop(uid, None)
        if old:
            self.files.delete(old["key"])
            # 이 사람 사진을 AI 서버에 보낸 녹음이 있으면 사진 없이 다시 보낸다 (AI v0.5.2: 사진 없이 보내면 지움)
            self._resync_speakers_of(uid)

    def _resync_speakers_of(self, uid: str) -> None:
        """이 사람이 화자로 연결된 녹음은 AI 서버에 이름·사진을 다시 보내야 한다고 표시한다."""
        for s in self.sessions.values():
            for sp in s["speakers"]:
                if sp["user_id"] == uid:
                    sp["ai_synced_at"] = None

    def delete_photo(self, uid: str) -> None:
        self._user(uid)
        self._drop_photo(uid)

    def get_user_photo(self, viewer: str, uid: str) -> tuple[bytes, str]:
        """본인, 친구, 같은 모임 멤버만 볼 수 있다. 볼 수 없으면 사진이 있는지도 알리지 않는다(404)."""
        self._user(viewer)
        photo = self.photos.get(uid)
        allowed = viewer == uid or self._are_friends(viewer, uid) or self._share_group(viewer, uid)
        data = self.files.get(photo["key"]) if photo and allowed else None
        if data is None:
            raise errors.not_found("사진을 찾을 수 없어요.")
        return data, files.image_type_for(photo["key"])

    def patch_me(self, uid: str, display_name: str | None, notifications_enabled: bool | None) -> dict:
        u = self._user(uid)
        if display_name is not None:
            u["display_name"] = self._check_name(display_name)
        if notifications_enabled is not None:
            u["notifications_enabled"] = notifications_enabled
        return self.get_me(uid)

    def delete_me(self, uid: str) -> None:
        u = self._user(uid)
        u["deleted_at"] = now()
        self._drop_photo(uid)
        for s in self.sessions.values():
            if any(p["user_id"] == uid for p in s["participants"]):
                self._drop_recording(s)
        for t in [t for t, owner in self.tokens.items() if owner == uid]:
            del self.tokens[t]

    # ------------------------------------------------------------------ 2. 친구
    def _friend_view(self, viewer: str, uid: str) -> dict:
        u = self.users[uid]
        return {"user_id": uid, "display_name": u["display_name"], "handle": u["handle"],
                "nickname": self.nicknames.get((viewer, uid)),
                "photo_url": self._photo_url(uid)}

    def search_user(self, viewer: str, handle: str) -> dict:
        handle = (handle or "").strip()
        if handle and not handle.startswith("@"):
            handle = "@" + handle
        for u in self.users.values():
            if u["handle"] == handle and not u["deleted_at"] and u["id"] != viewer:
                f = self._friendship_between(viewer, u["id"])
                relation = "none"
                if f and f["status"] == "accepted":
                    relation = "friend"
                elif f:
                    relation = "request_sent" if f["requester_id"] == viewer else "request_received"
                return dict(self._friend_view(viewer, u["id"]), relation=relation)
        raise errors.not_found("해당 핸들의 사용자가 없어요.")

    def list_friends(self, uid: str) -> list[dict]:
        out = []
        for f in self.friendships.values():
            if f["status"] == "accepted" and uid in (f["requester_id"], f["addressee_id"]):
                other = f["addressee_id"] if f["requester_id"] == uid else f["requester_id"]
                if not self.users[other]["deleted_at"]:
                    out.append(self._friend_view(uid, other))
        return out

    def list_friend_requests(self, uid: str, direction: str) -> list[dict]:
        if direction not in ("incoming", "outgoing"):
            raise errors.bad_request("direction은 incoming 또는 outgoing 이어야 해요.")
        key = "addressee_id" if direction == "incoming" else "requester_id"
        other_key = "requester_id" if direction == "incoming" else "addressee_id"
        return [
            {"id": f["id"], "user": self._friend_view(uid, f[other_key]), "created_at": f["created_at"]}
            for f in self.friendships.values() if f["status"] == "pending" and f[key] == uid
        ]

    def send_friend_request(self, uid: str, target: str) -> dict:
        if target == uid:
            raise errors.bad_request("자기 자신에게는 요청할 수 없어요.")
        self._user(target)
        if self._friendship_between(uid, target):
            raise errors.conflict("이미 친구이거나 요청 중이에요.")
        f = self._make_friendship(uid, target, "pending")
        return {"id": f["id"], "status": "pending"}

    def respond_friend_request(self, uid: str, request_id: str, accept: bool) -> dict:
        f = self.friendships.get(request_id)
        if not f or f["status"] != "pending":
            raise errors.not_found("친구 요청을 찾을 수 없어요.")
        if f["addressee_id"] != uid:
            raise errors.forbidden("받은 요청만 응답할 수 있어요.")
        f["status"] = "accepted" if accept else "declined"
        f["responded_at"] = now()
        return {"id": f["id"], "status": f["status"]}

    def remove_friend(self, uid: str, other: str) -> None:
        f = self._friendship_between(uid, other)
        if not f or f["status"] != "accepted":
            raise errors.not_found("친구가 아니에요.")
        f["status"] = "removed"

    def set_nickname(self, uid: str, other: str, nickname: str | None) -> dict:
        if not self._are_friends(uid, other):
            raise errors.not_found("친구가 아니에요.")
        nickname = (nickname or "").strip()
        if len(nickname) > MAX_NAME:
            raise errors.bad_request(f"별명은 {MAX_NAME}자 이하로 입력해 주세요.")
        if nickname:
            self.nicknames[(uid, other)] = nickname
        else:
            self.nicknames.pop((uid, other), None)
        return self._friend_view(uid, other)

    # ------------------------------------------------------------------ 3. 모임
    def _group_summary(self, gid: str) -> dict:
        g = self.groups[gid]
        saved = [e for e in self.episodes.values() if e["group_id"] == gid and e["status"] == "saved" and not e["deleted_at"]]
        has_session = any(s["group_id"] == gid for s in self.sessions.values())
        return {"id": gid, "name": g["name"], "member_count": len(self._joined_ids(gid)),
                "cover_index": g["cover_index"], "headline": g["headline"],
                "has_activity": bool(saved or has_session),
                "latest_episode_no": max((e["episode_no"] for e in saved), default=None)}

    def list_groups(self, uid: str) -> list[dict]:
        return [self._group_summary(g) for (g, u), m in self.members.items() if u == uid and m["status"] == "joined"]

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
        for (g, u), m in self.members.items():
            if u == uid and m["status"] == "joined":
                members = {x for (gg, x), mm in self.members.items() if gg == g and mm["status"] in ("joined", "invited")}
                if members == wanted:
                    duplicate_of = g
                    break
        gid = new_id()
        self.groups[gid] = {"id": gid, "name": name, "headline": ["앞으로 쌓일", "우리의 이야기"],
                            "cover_index": 2, "created_by": uid, "created_at": now(), "last_episode_no": 0}
        self._add_member(gid, uid, "joined", "owner")
        for i in invitees:
            self._add_member(gid, i, "invited", "member")
        return dict(self.get_group(uid, gid), duplicate_of=duplicate_of)

    def get_group(self, uid: str, gid: str) -> dict:
        g = self._require_member(gid, uid)
        members = [
            {"user_id": m["user_id"], "display_name": self._name_for(uid, m["user_id"]),
             "role": m["role"], "status": m["status"]}
            for (gg, _), m in self.members.items() if gg == gid and m["status"] in ("joined", "invited")
        ]
        sessions = sorted((s for s in self.sessions.values() if s["group_id"] == gid), key=lambda s: s["created_at"])
        saved = sorted((e for e in self.episodes.values() if e["group_id"] == gid and e["status"] == "saved" and not e["deleted_at"]),
                       key=lambda e: e["episode_no"])
        recent = {
            "session": None if not sessions else {
                "id": sessions[-1]["id"], "status": sessions[-1]["status"],
                "duration_ms": (sessions[-1]["recording"] or {}).get("duration_ms"),
                "participant_count": len(sessions[-1]["participants"]), "started_at": sessions[-1]["started_at"]},
            "episode": None if not saved else {
                "id": saved[-1]["id"], "episode_no": saved[-1]["episode_no"], "created_at": saved[-1]["saved_at"]},
        }
        return {"id": gid, "name": g["name"], "headline": g["headline"], "cover_index": g["cover_index"],
                "members": members, "recent": recent}

    def patch_group(self, uid: str, gid: str, name: str | None, headline: list[str] | None) -> dict:
        g = self._require_member(gid, uid)
        if name is not None:
            name = name.strip()
            if not 1 <= len(name) <= MAX_GROUP_NAME:
                raise errors.bad_request(f"모임 이름은 1~{MAX_GROUP_NAME}자로 입력해 주세요.")
            g["name"] = name
        if headline is not None:
            if len(headline) != 2 or any(len(h) > 20 for h in headline):
                raise errors.bad_request("표지 문구는 20자 이하 두 줄이에요.")
            g["headline"] = list(headline)
        return self.get_group(uid, gid)

    def invite_members(self, uid: str, gid: str, user_ids: list[str]) -> dict:
        self._require_member(gid, uid)
        for i in user_ids:
            if not self._are_friends(uid, i):
                raise errors.bad_request("친구만 초대할 수 있어요.")
            m = self.members.get((gid, i))
            if m and m["status"] in ("joined", "invited"):
                continue
            if self._active_member_count(gid) >= rules.MAX_GROUP_MEMBERS:
                raise errors.conflict(f"모임은 최대 {rules.MAX_GROUP_MEMBERS}명이에요.", code="GROUP_FULL")
            self._add_member(gid, i, "invited", "member")
        return self.get_group(uid, gid)

    def list_group_invites(self, uid: str) -> list[dict]:
        out = []
        for (g, u), m in self.members.items():
            if u == uid and m["status"] == "invited":
                out.append(dict(self._group_summary(g), invited_at=m["invited_at"]))
        return out

    def respond_group_invite(self, uid: str, gid: str, accept: bool) -> dict:
        m = self.members.get((gid, uid))
        if not m or m["status"] != "invited":
            raise errors.not_found("모임 초대를 찾을 수 없어요.")
        m["status"] = "joined" if accept else "declined"
        if accept:
            m["joined_at"] = now()
        return {"group_id": gid, "status": m["status"]}

    def leave_group(self, uid: str, gid: str) -> None:
        """모임 탈퇴 = 녹음 동의 철회 (MVP 결정).

        - 이 모임에서 녹음 중인 세션에 참여하고 있으면 탈퇴할 수 없다.
        - 참여했던 세션은 동의를 철회 처리하고, 남아 있는 녹음 원본을 삭제한다.
        - 아직 회차로 저장되지 않은 세션은 폐기한다. 이미 저장된 회차의 처리는 [추후 협의].
        """
        self._require_member(gid, uid)
        mine = [s for s in self.sessions.values()
                if s["group_id"] == gid and any(p["user_id"] == uid for p in s["participants"])]
        if any(s["status"] == "recording" for s in mine):
            raise errors.conflict("녹음 중에는 모임을 나갈 수 없어요. 녹음이 끝난 뒤 다시 시도해 주세요.")
        for s in mine:
            p = next(p for p in s["participants"] if p["user_id"] == uid)
            if p["consent_status"] == "agreed":
                p["consent_status"], p["withdrawn_at"] = "withdrawn", now()
            if s["status"] != "discarded":
                self._discard(s)
        self.members[(gid, uid)]["status"] = "left"

    # ------------------------------------------------------------------ 4. 녹음 세션 · 동의
    def _session(self, uid: str, sid: str) -> dict:
        s = self.sessions.get(sid)
        if not s:
            raise errors.not_found("녹음 세션을 찾을 수 없어요.")
        if not any(p["user_id"] == uid for p in s["participants"]):
            raise errors.forbidden("세션 참여자만 볼 수 있어요.")
        return s

    @staticmethod
    def _all_agreed(s: dict) -> bool:
        return all(p["consent_status"] == "agreed" for p in s["participants"])

    def _session_view(self, uid: str, s: dict) -> dict:
        rec = s["recording"]
        return {
            "id": s["id"], "group_id": s["group_id"], "status": s["status"],
            "duration_limit_sec": s["duration_limit_sec"],
            "participants": [
                {"user_id": p["user_id"], "display_name": self._name_for(uid, p["user_id"]),
                 "consent_status": p["consent_status"]} for p in s["participants"]],
            "all_agreed": self._all_agreed(s),
            "recording": None if not rec or rec["deleted_at"] else {
                "duration_ms": rec["duration_ms"], "uploaded_at": rec["uploaded_at"],
                "delete_after": rec.get("delete_after")},
            "started_at": s["started_at"], "ended_at": s["ended_at"],
            "analysis_error": s.get("analysis_error"),
        }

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
        sid = new_id()
        # 녹음 동의는 가입 때 받는다(recording_ai). 동의해 둔 사람은 바로 '동의'로 시작하고,
        # 동의 기록이 없는 사람만 세션별 동의를 기다린다.
        def initial(p: str, agreed: bool) -> dict:
            return {"user_id": p, "consent_status": "agreed" if agreed else "pending",
                    "consented_at": now() if agreed else None, "withdrawn_at": None}
        participants = [initial(uid, creator_consent or self._has_recording_consent(uid))]
        participants += [initial(p, self._has_recording_consent(p)) for p in others]
        status = "ready" if all(p["consent_status"] == "agreed" for p in participants) else "waiting_consent"
        self.sessions[sid] = {
            "id": sid, "group_id": gid, "created_by": uid, "created_at": now(),
            "duration_limit_sec": None, "status": status, "participants": participants,
            "recording": None, "started_at": None, "ended_at": None,
            "speakers": [], "candidates": [], "ai_recording_id": None, "analysis_error": None, "ai_cleanup": None,
        }
        return self._session_view(uid, self.sessions[sid])

    def get_session(self, uid: str, sid: str) -> dict:
        return self._session_view(uid, self._session(uid, sid))

    def list_consent_requests(self, uid: str) -> list[dict]:
        out = []
        for s in self.sessions.values():
            if s["status"] != "waiting_consent":
                continue
            for p in s["participants"]:
                if p["user_id"] == uid and p["consent_status"] == "pending":
                    out.append({"session_id": s["id"], "group": self._group_summary(s["group_id"]),
                                "requested_by": self._name_for(uid, s["created_by"]), "created_at": s["created_at"]})
        return out

    def _drop_recording(self, s: dict, at: str | None = None) -> bool:
        """녹음 원본 파일을 지우고 삭제 시각을 남긴다. 지웠으면 True."""
        rec = s["recording"]
        if not rec or rec["deleted_at"]:
            return False
        self.files.delete(rec["key"])
        rec["deleted_at"] = at or now()
        self._mark_ai_cleanup(s, "audio")
        return True

    def _mark_ai_cleanup(self, s: dict, kind: str) -> None:
        """AI 서버 쪽에도 지울 것이 있다고 표시한다. app/ai/runner.py 가 곧 지운다 (꺼져 있으면 다시 시도).
        audio = 원본만(⑧), all = 녹음과 결과 모두(⑨)."""
        if s.get("ai_recording_id") and s.get("ai_cleanup") != "all":
            s["ai_cleanup"] = kind

    def _discard(self, s: dict) -> None:
        s["status"] = "discarded"
        self._drop_recording(s)
        self._mark_ai_cleanup(s, "all")

    def consent(self, uid: str, sid: str, agree: bool) -> dict:
        """동의는 본인만 할 수 있다. 전원 동의하면 ready, 한 명이라도 거절하면 폐기."""
        s = self._session(uid, sid)
        if s["status"] not in ("waiting_consent", "ready"):
            raise errors.conflict("지금은 동의 여부를 바꿀 수 없어요.")
        me = next(p for p in s["participants"] if p["user_id"] == uid)
        if agree:
            me["consent_status"], me["consented_at"] = "agreed", now()
            if self._all_agreed(s):
                s["status"] = "ready"
        else:
            me["consent_status"] = "declined"
            self._discard(s)
        return self._session_view(uid, s)

    def withdraw_consent(self, uid: str, sid: str) -> dict:
        """녹음 중에는 철회할 수 없다 (MVP 결정). 철회하면 세션을 폐기하고 녹음 원본이 있으면 삭제한다."""
        s = self._session(uid, sid)
        if s["status"] == "recording":
            raise errors.conflict("녹음 중에는 동의를 철회할 수 없어요. 녹음이 끝난 뒤 원본 삭제를 요청할 수 있어요.")
        me = next(p for p in s["participants"] if p["user_id"] == uid)
        if me["consent_status"] != "agreed":
            raise errors.conflict("동의한 상태에서만 철회할 수 있어요.")
        me["consent_status"], me["withdrawn_at"] = "withdrawn", now()
        self._discard(s)
        return self._session_view(uid, s)

    def set_duration(self, uid: str, sid: str, duration_limit_sec: int) -> dict:
        s = self._session(uid, sid)
        if s["status"] not in ("waiting_consent", "ready"):
            raise errors.conflict("녹음을 시작한 뒤에는 시간을 바꿀 수 없어요.")
        if not MIN_DURATION_SEC <= duration_limit_sec <= MAX_DURATION_SEC:
            raise errors.bad_request(f"녹음 시간은 {MIN_DURATION_SEC}초~{MAX_DURATION_SEC}초 사이여야 해요.")
        s["duration_limit_sec"] = duration_limit_sec
        return self._session_view(uid, s)

    def start_recording(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        if not self._all_agreed(s):
            raise errors.consent_incomplete()
        if s["status"] != "ready":
            raise errors.conflict("녹음을 시작할 수 있는 상태가 아니에요.")
        if not s["duration_limit_sec"]:
            raise errors.conflict("녹음 시간을 먼저 정해 주세요.")
        s["status"], s["started_at"] = "recording", now()
        return self._session_view(uid, s)

    def upload_recording(self, uid: str, sid: str, content_type: str, data: bytes, duration_ms: int | None) -> dict:
        s = self._session(uid, sid)
        if not self._all_agreed(s):
            raise errors.consent_incomplete()
        if s["status"] != "recording":
            raise errors.conflict("녹음 중인 세션에만 파일을 올릴 수 있어요.")
        check_recording(content_type, data)
        key = files.recording_key(sid, content_type)
        self.files.put(key, data)
        limit_ms = s["duration_limit_sec"] * 1000
        s["recording"] = {"key": key, "content_type": files.base_type(content_type), "size": len(data),
                          "duration_ms": min(duration_ms or limit_ms, limit_ms),
                          "uploaded_at": now(), "deleted_at": None}
        s["status"], s["ended_at"] = "uploaded", now()
        return self._session_view(uid, s)

    def delete_recording(self, uid: str, sid: str) -> dict:
        """원본 삭제는 참여자 누구나 요청할 수 있다. 분석 전이면 세션도 폐기한다."""
        s = self._session(uid, sid)
        if not self._drop_recording(s):
            raise errors.not_found("삭제할 녹음 원본이 없어요.")
        if s["status"] in ("uploaded", "analyzing"):
            s["status"] = "discarded"
            self._mark_ai_cleanup(s, "all")
        return self._session_view(uid, s)

    def discard_session(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        if s["status"] == "discarded":
            raise errors.conflict("이미 폐기된 세션이에요.")
        self._discard(s)
        return self._session_view(uid, s)

    def analyze(self, uid: str, sid: str) -> dict:
        """분석 시작. AI 가 연결돼 있으면 analyzing 으로 두고 app/ai/runner.py 가 뒤에서 진행한다.
        연결이 없으면(개발·테스트) 예시 화자·장면 후보로 바로 analyzed."""
        s = self._session(uid, sid)
        if s["status"] not in ("uploaded", "failed"):
            raise errors.conflict("녹음 업로드가 끝난 세션만 분석할 수 있어요.")
        if not s["recording"] or s["recording"]["deleted_at"]:
            raise errors.conflict("녹음 원본이 없어 분석할 수 없어요.")
        s["analysis_error"], s["ai_recording_id"] = None, None
        if self.ai is not None:
            s["status"] = "analyzing"
            return self._session_view(uid, s)
        labels = SPEAKER_LABELS[: len(s["participants"])]
        speakers = [{"label": lb, "ai_index": i + 1, "sample_text": seed.SPEAKER_SAMPLES[i]} for i, lb in enumerate(labels)]
        candidates = [dict(c, rank=i + 1, observed_features=[]) for i, c in enumerate(seed.SCENE_CANDIDATES)]
        self._save_analysis(s, speakers, candidates, seed.MOCK_MODEL_VERSION)
        return self._session_view(uid, s)

    def _save_analysis(self, s: dict, speakers: list[dict], candidates: list[dict], model: str) -> None:
        s["speakers"] = [dict(sp, user_id=None, ai_synced_at=None) for sp in speakers]
        s["candidates"] = [dict(c, id=new_id(), source="ai", rationale_kind="estimate", model_version=model)
                           for c in candidates]
        s["status"] = "analyzed"
        # 분석이 끝난 시점부터 보관 기간을 센다. 기간이 지나면 purge_expired_recordings 가 원본을 지운다.
        s["recording"]["delete_after"] = iso(datetime.now(timezone.utc) + timedelta(days=self.retention_days))

    # ---- AI 분석 진행용 (app/ai/runner.py 가 부른다. 사용자 권한 확인 없음 — API 로 열지 않는다)
    def ai_job(self, sid: str) -> dict | None:
        """analyzing 이고 원본이 있는 세션만. 아니면 None (폐기·완료됨)."""
        s = self.sessions.get(sid)
        rec = s and s["recording"]
        if not s or s["status"] != "analyzing" or not rec or rec["deleted_at"]:
            return None
        return {"ai_recording_id": s["ai_recording_id"], "storage_key": rec["key"],
                "content_type": rec["content_type"], "filename": "recording" + rec["key"][rec["key"].rfind("."):],
                "num_speakers": len(s["participants"]), "title": self.groups[s["group_id"]]["name"]}

    def analyzing_session_ids(self) -> list[str]:
        return [sid for sid, s in self.sessions.items() if s["status"] == "analyzing"]

    def set_ai_recording_id(self, sid: str, rid: str) -> bool:
        if self.ai_job(sid) is None:
            return False
        self.sessions[sid]["ai_recording_id"] = rid
        return True

    def complete_analysis(self, sid: str, result: dict) -> bool:
        if self.ai_job(sid) is None:
            return False
        self._save_analysis(self.sessions[sid], result["speakers"], result["candidates"], result["model"])
        return True

    def fail_analysis(self, sid: str, message: str) -> bool:
        s = self.sessions.get(sid)
        if not s or s["status"] != "analyzing":
            return False
        s["status"], s["analysis_error"], s["ai_recording_id"] = "failed", message, None
        return True

    def purge_expired_recordings(self, at: datetime | None = None) -> int:
        """보관 기간이 지난 녹음 원본을 삭제하고, 지운 개수를 돌려준다 (주기 작업에서 호출)."""
        at = at or datetime.now(timezone.utc)
        count = 0
        for s in self.sessions.values():
            rec = s["recording"]
            if rec and not rec["deleted_at"] and rec.get("delete_after") and parse_iso(rec["delete_after"]) <= at:
                count += self._drop_recording(s, iso(at))
        return count

    # ------------------------------------------------------------------ 5. 화자 · 장면 후보
    def _analyzed(self, uid: str, sid: str) -> dict:
        s = self._session(uid, sid)
        if s["status"] != "analyzed":
            raise errors.conflict("분석이 끝난 뒤에 볼 수 있어요.")
        return s

    def get_speakers(self, uid: str, sid: str) -> list[dict]:
        return [{k: sp[k] for k in ("label", "sample_text", "user_id")} for sp in self._analyzed(uid, sid)["speakers"]]

    def speaker_sample(self, uid: str, sid: str, label: str) -> bytes:
        """세션 참여자만 받을 수 있다. AI 로 분석했으면 AI 서버의 샘플, 아니면 1초짜리 무음 WAV."""
        s = self._analyzed(uid, sid)
        sp = next((sp for sp in s["speakers"] if sp["label"] == label), None)
        if sp is None:
            raise errors.not_found("화자를 찾을 수 없어요.")
        if not s["recording"] or s["recording"]["deleted_at"]:
            raise errors.not_found("녹음 원본이 삭제되어 샘플을 들을 수 없어요.")
        if s["ai_recording_id"] and self.ai is not None:
            return fetch_ai_sample(self.ai, s["ai_recording_id"], sp["ai_index"])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 8000)
        return buf.getvalue()

    def assign_speakers(self, uid: str, sid: str, assignments: dict[str, str]) -> list[dict]:
        s = self._analyzed(uid, sid)
        labels = {sp["label"] for sp in s["speakers"]}
        participant_ids = {p["user_id"] for p in s["participants"]}
        if set(assignments) != labels:
            raise errors.bad_request("모든 화자에 사람을 한 명씩 연결해 주세요.")
        if any(v not in participant_ids for v in assignments.values()):
            raise errors.bad_request("세션 참여자만 연결할 수 있어요.")
        if len(set(assignments.values())) != len(assignments):
            raise errors.bad_request("한 사람을 두 화자에 연결할 수 없어요.")
        for sp in s["speakers"]:
            if sp["user_id"] != assignments[sp["label"]]:
                sp["user_id"], sp["ai_synced_at"] = assignments[sp["label"]], None   # AI 서버에 다시 보내야 함
        return self.get_speakers(uid, sid)

    # ---- AI 화자 연결용 (app/ai/runner.py 가 부른다. API 로 열지 않는다)
    def ai_speaker_job(self, sid: str) -> dict | None:
        """AI 서버에 아직 보내지 않은 화자 연결. 보낼 게 없으면 None.
        사진은 지금도 '프로필 사진 AI 참고'(photo_ai)에 동의한 사람 것만 넣는다."""
        s = self.sessions.get(sid)
        if not s or s["status"] != "analyzed" or not s["ai_recording_id"]:
            return None
        todo = []
        for sp in s["speakers"]:
            if sp["user_id"] and not sp.get("ai_synced_at"):
                photo = self.photos.get(sp["user_id"])
                consent = self.agreements.get((sp["user_id"], rules.PHOTO_CONSENT_ITEM))
                user = self.users[sp["user_id"]]
                todo.append({"label": sp["label"], "ai_index": sp["ai_index"], "user_id": sp["user_id"],
                             "name": DELETED_NAME if user["deleted_at"] else (user["display_name"] or sp["label"]),
                             "photo_key": photo["key"] if photo and consent and consent["agreed"] else None})
        return {"ai_recording_id": s["ai_recording_id"], "speakers": todo} if todo else None

    def mark_speaker_synced(self, sid: str, label: str, user_id: str) -> bool:
        """보내는 사이 연결이 바뀌었으면 표시하지 않는다 (다음 번에 다시 보냄)."""
        s = self.sessions.get(sid)
        sp = next((sp for sp in (s or {}).get("speakers", []) if sp["label"] == label), None)
        if not sp or sp["user_id"] != user_id:
            return False
        sp["ai_synced_at"] = now()
        return True

    # ---- AI 쪽 지우기·사진 회수용 (app/ai/runner.py 의 정리 작업이 부른다)
    def ai_cleanup_job(self, sid: str) -> dict | None:
        s = self.sessions.get(sid)
        if not s or not s.get("ai_cleanup"):
            return None
        if not s["ai_recording_id"]:
            s["ai_cleanup"] = None
            return None
        return {"ai_recording_id": s["ai_recording_id"], "kind": s["ai_cleanup"]}

    def finish_ai_cleanup(self, sid: str, kind: str) -> None:
        s = self.sessions.get(sid)
        if s and s.get("ai_cleanup") == kind:   # 그사이 all 로 바뀌었으면 그대로 둔다
            s["ai_cleanup"] = None
            if kind == "all":
                s["ai_recording_id"] = None       # AI 쪽에 더는 아무것도 없음

    def ai_cleanup_session_ids(self) -> list[str]:
        return [sid for sid, s in self.sessions.items() if s.get("ai_cleanup")]

    def ai_resync_session_ids(self) -> list[str]:
        """사진 회수 등으로 화자 연결을 AI 서버에 다시 보내야 하는 세션."""
        return [sid for sid, s in self.sessions.items()
                if s["status"] == "analyzed" and s["ai_recording_id"] and not s.get("ai_cleanup")
                and any(sp["user_id"] and not sp.get("ai_synced_at") for sp in s["speakers"])]

    def speakers_synced(self, sid: str) -> bool:
        s = self.sessions.get(sid)
        return bool(s) and all(sp["user_id"] and sp.get("ai_synced_at") for sp in s["speakers"])

    def get_candidates(self, uid: str, sid: str) -> list[dict]:
        keep = ("id", "rank", "start_ms", "end_ms", "title", "quote", "rationale", "rationale_kind", "observed_features")
        return [{k: c[k] for k in keep} for c in self._analyzed(uid, sid)["candidates"]]

    # ------------------------------------------------------------------ 6. 그림체 · 웹툰
    def list_styles(self) -> list[dict]:
        return [{k: v for k, v in s.items() if k != "active"} for s in self.styles.values() if s["active"]]

    def _make_panels(self, label_to_user: dict[str, str]) -> list[dict]:
        return [
            {"order": i + 1, "speaker_user_id": label_to_user.get(label), "dialogue": text,
             "scene_desc": scene, "image_url": None, "edited_by_user": False}
            for i, (scene, label, text) in enumerate(seed.PANELS)
        ]

    def _episode(self, uid: str, eid: str) -> dict:
        e = self.episodes.get(eid)
        if not e or e["deleted_at"]:
            raise errors.not_found("회차를 찾을 수 없어요.")
        self._require_member(e["group_id"], uid)
        return e

    def _episode_view(self, uid: str, e: dict) -> dict:
        panels = [{"order": p["order"], "speaker_user_id": p["speaker_user_id"], "dialogue": p["dialogue"],
                   "scene_desc": p["scene_desc"], "edited_by_user": p["edited_by_user"],
                   "image_url": episode_image_url(e["id"], p.get("image_key"), p["order"]),
                   "speaker_name": self._name_for(uid, p["speaker_user_id"]) if p["speaker_user_id"] else None}
                  for p in e["panels"]]
        return {"id": e["id"], "group_id": e["group_id"], "status": e["status"], "episode_no": e["episode_no"],
                "title": e["title"], "style_key": e["style_key"], "visibility": e["visibility"],
                "created_at": e["created_at"], "saved_at": e["saved_at"], "panels": panels,
                "image_url": episode_image_url(e["id"], e.get("image_key")),
                "sample_image": bool(e.get("image_sample")), "error": e.get("error")}

    def _ai_slot_busy(self, sid: str, rank: int, except_eid: str | None = None) -> bool:
        return any(e["session_id"] == sid and e.get("ai_rank") == rank and e["status"] == "generating"
                   and not e["deleted_at"] and e["id"] != except_eid for e in self.episodes.values())

    def _candidate(self, e: dict) -> dict | None:
        s = self.sessions.get(e["session_id"] or "")
        return next((c for c in s["candidates"] if c["id"] == e["scene_candidate_id"]), None) if s else None

    def _ai_current_eid(self, e: dict) -> str | None:
        """AI 서버는 장면 하나에 웹툰 하나만 들고 있다. 그 그림이 지금 어느 회차 것인지."""
        cand = self._candidate(e)
        return cand.get("ai_webtoon_episode_id") if cand else None

    def create_episode(self, uid: str, sid: str, candidate_id: str, style_key: str) -> dict:
        """AI 로 분석한 세션이면 generating 으로 만들고 app/ai/runner.py 가 뒤에서 그린다.
        아니면(AI_MODE=mock) 예시 4컷으로 바로 ready."""
        s = self._analyzed(uid, sid)
        cand = next((c for c in s["candidates"] if c["id"] == candidate_id), None)
        if not cand:
            raise errors.bad_request("이 세션의 장면 후보가 아니에요.")
        if style_key not in self.styles or not self.styles[style_key]["active"]:
            raise errors.bad_request("없는 그림체예요.")
        if any(sp["user_id"] is None for sp in s["speakers"]):
            raise errors.conflict("목소리 연결을 먼저 완료해 주세요.")
        use_ai = self.ai is not None and s["ai_recording_id"]
        if use_ai and self._ai_slot_busy(sid, cand["rank"]):
            raise errors.conflict("이 장면은 지금 웹툰을 그리는 중이에요. 끝난 뒤 다시 시도해 주세요.")
        panels = []
        if not use_ai:
            label_to_user = {sp["label"]: sp["user_id"] for sp in s["speakers"]}
            fallback = s["speakers"][0]["user_id"]
            panels = self._make_panels(label_to_user)
            for p in panels:
                p["speaker_user_id"] = p["speaker_user_id"] or fallback
        eid = new_id()
        self.episodes[eid] = {
            "id": eid, "group_id": s["group_id"], "session_id": sid, "scene_candidate_id": candidate_id,
            "episode_no": None, "title": cand["title"][:30], "style_key": style_key,
            "status": "generating" if use_ai else "ready",
            "visibility": DEFAULT_VISIBILITY, "created_by": uid, "created_at": now(), "saved_at": None,
            "deleted_at": None, "panels": panels, "image_key": None, "image_sample": None, "error": None,
            "ai_rank": cand["rank"] if use_ai else None, "ai_requested_at": now() if use_ai else None,
        }
        if use_ai:
            cand["ai_webtoon_episode_id"] = eid
        return self._episode_view(uid, self.episodes[eid])

    def get_episode(self, uid: str, eid: str) -> dict:
        return self._episode_view(uid, self._episode(uid, eid))

    def retry_episode(self, uid: str, eid: str) -> dict:
        """실패한 회차 다시 만들기. AI 회차는 저장 전(ready)이면 다시 그리기도 된다 (사람·사진을 바꾼 뒤 등)."""
        e = self._episode(uid, eid)
        if e.get("ai_rank") is not None and self.ai is not None:
            if e["status"] not in ("failed", "ready"):
                raise errors.conflict("실패했거나 저장 전인 회차만 다시 만들 수 있어요.")
            if self._ai_slot_busy(e["session_id"], e["ai_rank"], except_eid=eid):
                raise errors.conflict("이 장면은 지금 웹툰을 그리는 중이에요. 끝난 뒤 다시 시도해 주세요.")
            e["status"], e["error"], e["ai_requested_at"] = "generating", None, now()
            cand = self._candidate(e)
            if cand:
                cand["ai_webtoon_episode_id"] = eid
            return self._episode_view(uid, e)
        if e["status"] != "failed":
            raise errors.conflict("실패한 회차만 다시 만들 수 있어요.")
        e["status"] = "ready"
        return self._episode_view(uid, e)

    # ---- AI 웹툰 진행용 (app/ai/runner.py, app/ai/webtoon.py 가 부른다. API 로 열지 않는다)
    def ai_webtoon_job(self, eid: str) -> dict | None:
        e = self.episodes.get(eid)
        if not e or e["deleted_at"] or e["status"] != "generating" or e.get("ai_rank") is None:
            return None
        s = self.sessions.get(e["session_id"] or "")
        if not s or not s["ai_recording_id"]:
            return None
        return {"ai_recording_id": s["ai_recording_id"], "rank": e["ai_rank"], "style_key": e["style_key"],
                "session_id": s["id"]}

    def generating_episode_ids(self) -> list[str]:
        return [eid for eid, e in self.episodes.items()
                if e["status"] == "generating" and e.get("ai_rank") is not None and not e["deleted_at"]]

    def complete_webtoon(self, eid: str, result: dict, keys: dict) -> list[str] | None:
        """AI 가 그린 4컷과 복사해 둔 그림 파일을 저장한다. 지울 예전 파일 목록, 이미 늦었으면 None."""
        if self.ai_webtoon_job(eid) is None:
            return None
        e = self.episodes[eid]
        label_to_user = {sp["label"]: sp["user_id"] for sp in self.sessions[e["session_id"]]["speakers"]}
        old = [e["image_key"]] + [p.get("image_key") for p in e["panels"]]
        e["panels"] = [{"order": p["order"], "speaker_user_id": label_to_user.get(p["speaker_label"]),
                        "dialogue": p["dialogue"], "scene_desc": "", "image_key": keys["panels"][p["order"]],
                        "edited_by_user": False} for p in result["panels"]]
        e["image_key"], e["image_sample"], e["status"], e["error"] = keys["full"], result["sample"], "ready", None
        return [k for k in old if k]

    def fail_webtoon(self, eid: str, message: str) -> bool:
        e = self.episodes.get(eid)
        if not e or e["status"] != "generating":
            return False
        e["status"], e["error"] = "failed", message[:200]
        return True

    def episode_image(self, uid: str, eid: str, order: int | None = None) -> tuple[bytes, str]:
        """회차 그림 (order 없으면 2×2 완성 그림). 그 모임 멤버만."""
        e = self._episode(uid, eid)
        key = e.get("image_key") if order is None else next(
            (p.get("image_key") for p in e["panels"] if p["order"] == order), None)
        data = self.files.get(key) if key else None
        if data is None:
            raise errors.not_found("그림이 아직 없어요.")
        return data, files.image_type_for(key)

    def ai_panel_edit_ref(self, uid: str, eid: str, order: int, dialogue: str | None,
                          speaker_user_id: str | None) -> dict | None:
        """AI 로 그린 회차의 대사·인물 수정을 확인하고 AI 서버에 보낼 값을 돌려준다. AI 회차가 아니면 None."""
        e = self._episode(uid, eid)
        if e.get("ai_rank") is None:
            return None
        if e["status"] not in ("ready", "saved"):
            raise errors.conflict("완성된 회차만 수정할 수 있어요.")
        if not any(p["order"] == order for p in e["panels"]):
            raise errors.not_found("컷 번호는 1~4예요.")
        if self._ai_current_eid(e) != eid:
            raise errors.conflict("같은 장면으로 새 웹툰을 만들어서 이 회차의 그림은 더 이상 고칠 수 없어요.")
        s = self.sessions[e["session_id"]]
        label = None
        if speaker_user_id is not None:
            label = next((sp["label"] for sp in s["speakers"] if sp["user_id"] == speaker_user_id), None)
            if label is None:
                raise errors.bad_request("이 대화의 화자로 연결된 사람만 고를 수 있어요.")
        text = check_ai_dialogue(dialogue)
        return {"ai_recording_id": s["ai_recording_id"], "rank": e["ai_rank"], "order": order,
                "text": text, "speaker_label": label}

    def apply_panel_edit(self, uid: str, eid: str, order: int, dialogue: str | None, speaker_user_id: str | None,
                         full_key: str, panel_key: str) -> tuple[dict, list[str]]:
        e = self._episode(uid, eid)
        panel = next(p for p in e["panels"] if p["order"] == order)
        old = [e["image_key"], panel.get("image_key")]
        if dialogue is not None:
            panel["dialogue"] = dialogue.strip()
        if speaker_user_id is not None:
            panel["speaker_user_id"] = speaker_user_id
        panel["edited_by_user"], panel["image_key"], e["image_key"] = True, panel_key, full_key
        return self._episode_view(uid, e), [k for k in old if k]

    def patch_panel(self, uid: str, eid: str, order: int, dialogue: str | None, speaker_user_id: str | None) -> dict:
        e = self._episode(uid, eid)
        if e["status"] not in ("ready", "saved"):
            raise errors.conflict("완성된 회차만 수정할 수 있어요.")
        panel = next((p for p in e["panels"] if p["order"] == order), None)
        if not panel:
            raise errors.not_found("컷 번호는 1~4예요.")
        if dialogue is not None:
            dialogue = dialogue.strip()
            if not 1 <= len(dialogue) <= MAX_DIALOGUE:
                raise errors.bad_request(f"대사는 1~{MAX_DIALOGUE}자로 입력해 주세요.")
            panel["dialogue"] = dialogue
        if speaker_user_id is not None:
            allowed = set(self._joined_ids(e["group_id"]))
            if e["session_id"]:
                allowed = {p["user_id"] for p in self.sessions[e["session_id"]]["participants"]}
            if speaker_user_id not in allowed:
                raise errors.bad_request("대화에 참여한 사람만 고를 수 있어요.")
            panel["speaker_user_id"] = speaker_user_id
        panel["edited_by_user"] = True
        return self._episode_view(uid, e)

    def save_episode(self, uid: str, eid: str) -> dict:
        e = self._episode(uid, eid)
        if e["status"] != "ready":
            raise errors.conflict("완성되었고 아직 저장하지 않은 회차만 저장할 수 있어요.")
        g = self.groups[e["group_id"]]
        g["last_episode_no"] += 1
        e["episode_no"], e["status"], e["saved_at"] = g["last_episode_no"], "saved", now()
        return self._episode_view(uid, e)

    def patch_episode(self, uid: str, eid: str, title: str | None, visibility: str | None) -> dict:
        e = self._episode(uid, eid)
        if title is not None:
            title = title.strip()
            if not 1 <= len(title) <= 30:
                raise errors.bad_request("제목은 1~30자로 입력해 주세요.")
            e["title"] = title
        if visibility is not None:
            if visibility not in VISIBILITIES:
                raise errors.bad_request("visibility는 private, group, public 중 하나예요.")
            e["visibility"] = visibility
        return self._episode_view(uid, e)

    def delete_episode(self, uid: str, eid: str) -> None:
        e = self._episode(uid, eid)
        e["deleted_at"] = now()
        for key in [e.get("image_key")] + [p.get("image_key") for p in e["panels"]]:
            self.files.delete(key)   # 회차를 지우면 그림 파일도 지운다

    # ------------------------------------------------------------------ 7. 아카이브
    def archive(self, uid: str, q: str | None) -> list[dict]:
        q = (q or "").strip()
        books = []
        for g in self.list_groups(uid):
            if q and q not in g["name"]:
                continue
            count = sum(1 for e in self.episodes.values()
                        if e["group_id"] == g["id"] and e["status"] == "saved" and not e["deleted_at"])
            books.append(dict(g, episode_count=count))
        return books

    def group_episodes(self, uid: str, gid: str) -> list[dict]:
        self._require_member(gid, uid)
        eps = [e for e in self.episodes.values() if e["group_id"] == gid and e["status"] == "saved" and not e["deleted_at"]]
        eps.sort(key=lambda e: e["episode_no"], reverse=True)
        return [{"id": e["id"], "episode_no": e["episode_no"], "title": e["title"], "style_key": e["style_key"],
                 "created_at": e["saved_at"], "thumbnail_url": None} for e in eps]

    # ------------------------------------------------------------------ 8. QR 초대 코드
    def _invite_view(self, c: dict) -> dict:
        return {"code": c["code"], "group_id": c["group_id"],
                "join_url": rules.invite_join_url(c["group_id"], c["code"]), "expires_at": iso(c["expires_at"])}

    def create_invite_code(self, uid: str, gid: str) -> dict:
        """모임 멤버가 QR 초대 코드를 발급한다. 같은 모임의 이전 코드는 바로 못 쓰게 된다."""
        self._require_member(gid, uid)
        at = self.clock()
        for c in self.invite_codes.values():
            if c["group_id"] == gid and c["revoked_at"] is None:
                c["revoked_at"] = at
        code = rules.new_invite_code()
        while code in self.invite_codes:
            code = rules.new_invite_code()
        self.invite_codes[code] = {"code": code, "group_id": gid, "created_by": uid, "created_at": at,
                                   "expires_at": at + rules.INVITE_CODE_TTL, "revoked_at": None}
        return self._invite_view(self.invite_codes[code])

    def _valid_code(self, code: str) -> dict:
        c = self.invite_codes.get((code or "").strip().upper())
        if not c or c["revoked_at"] is not None or c["expires_at"] <= self.clock():
            raise errors.not_found("만료됐거나 없는 초대 코드예요. 모임 멤버에게 새 QR을 받아 주세요.")
        return c

    def preview_invite(self, uid: str, code: str) -> dict:
        c = self._valid_code(code)
        g = self.groups[c["group_id"]]
        m = self.members.get((c["group_id"], uid))
        return {"group": {"id": g["id"], "name": g["name"], "member_count": len(self._joined_ids(g["id"]))},
                "expires_at": iso(c["expires_at"]), "already_member": bool(m and m["status"] == "joined")}

    def join_by_invite(self, uid: str, code: str) -> dict:
        """초대 코드로 모임에 들어간다. 친구가 아니어도 된다 (QR을 직접 받은 사람)."""
        self._user(uid)
        c = self._valid_code(code)
        gid = c["group_id"]
        m = self.members.get((gid, uid))
        if m and m["status"] == "joined":
            return self.get_group(uid, gid)
        if not (m and m["status"] == "invited") and self._active_member_count(gid) >= rules.MAX_GROUP_MEMBERS:
            raise errors.conflict(f"모임은 최대 {rules.MAX_GROUP_MEMBERS}명이라 더 들어갈 수 없어요.", code="GROUP_FULL")
        self._add_member(gid, uid, "joined", "member")
        return self.get_group(uid, gid)

    # ------------------------------------------------------------------ 9. 가입 약관 동의
    def get_agreements(self, uid: str) -> dict:
        self._user(uid)
        items, version = [], None
        for key, label, required in rules.AGREEMENT_ITEMS:
            a = self.agreements.get((uid, key))
            agreed = bool(a and a["agreed"])
            if a:
                version = a["version"]
            items.append({"key": key, "label": label, "description": rules.AGREEMENT_DESCRIPTIONS[key],
                          "required": required, "agreed": agreed,
                          "agreed_at": iso(a["agreed_at"]) if agreed else None})
        return {"version": version, "items": items,
                "all_required_agreed": all(i["agreed"] for i in items if i["required"])}

    def _has_recording_consent(self, uid: str) -> bool:
        a = self.agreements.get((uid, rules.RECORDING_CONSENT_ITEM))
        return bool(a and a["agreed"])

    def _withdraw_recording_consent(self, uid: str) -> None:
        """녹음·AI 분석 동의를 철회하면, 아직 녹음 전인 세션의 동의도 철회하고 세션을 폐기한다.
        녹음 중인 세션이 있으면 철회할 수 없다 (MVP 결정: 녹음 중 철회 불가)."""
        mine = [(s, p) for s in self.sessions.values() for p in s["participants"] if p["user_id"] == uid]
        if any(s["status"] == "recording" for s, _ in mine):
            raise errors.conflict("녹음 중에는 녹음 동의를 철회할 수 없어요. 녹음이 끝난 뒤 다시 시도해 주세요.")
        for s, p in mine:
            if s["status"] in ("waiting_consent", "ready") and p["consent_status"] == "agreed":
                p["consent_status"], p["withdrawn_at"] = "withdrawn", now()
                self._discard(s)

    def put_agreements(self, uid: str, version: str, items: dict[str, bool]) -> dict:
        """동의·철회를 기록한다. 철회해도 기록(언제 동의했고 언제 철회했는지)은 남긴다."""
        self._user(uid)
        version = (version or "").strip()
        if not 1 <= len(version) <= rules.MAX_TERMS_VERSION:
            raise errors.bad_request("약관 버전을 보내 주세요.")
        unknown = set(items) - rules.AGREEMENT_KEYS
        if unknown:
            raise errors.bad_request(f"알 수 없는 동의 항목: {', '.join(sorted(unknown))}")
        if items.get(rules.RECORDING_CONSENT_ITEM) is False and self._has_recording_consent(uid):
            self._withdraw_recording_consent(uid)
        if items.get(rules.PHOTO_CONSENT_ITEM) is False:
            self._drop_photo(uid)   # 사진 AI 참고 동의를 철회하면 사진도 지운다
        at = self.clock()
        for key, agreed in items.items():
            a = self.agreements.get((uid, key))
            if agreed:
                if not (a and a["agreed"] and a["version"] == version):
                    self.agreements[(uid, key)] = {"agreed": True, "version": version, "agreed_at": at, "withdrawn_at": None}
            elif a and a["agreed"]:
                a["agreed"], a["withdrawn_at"] = False, at
        return self.get_agreements(uid)

    # ------------------------------------------------------------------ 개발용 (APP_ENV=local/test 에서만 노출)
    def dev_simulate_consents(self, uid: str, sid: str) -> dict:
        """프론트 데모의 '동의 받기' 버튼 대용. 실제 서비스에서는 각자 기기에서 동의한다."""
        s = self._session(uid, sid)
        for p in s["participants"]:
            if p["user_id"] != uid and p["consent_status"] == "pending":
                self.consent(p["user_id"], sid, True)
        return self._session_view(uid, s)

    def dev_simulate_invite_accepts(self, uid: str, gid: str) -> dict:
        self._require_member(gid, uid)
        for (g, u), m in list(self.members.items()):
            if g == gid and m["status"] == "invited":
                self.respond_group_invite(u, gid, True)
        return self.get_group(uid, gid)

    # ------------------------------------------------------------------ 점검용 (테스트·운영 확인)
    def audit_session(self, sid: str) -> dict:
        """권한 확인 없이 세션 내부 상태를 본다. API로는 노출하지 않는다."""
        s = self.sessions[sid]
        rec = s["recording"]
        return {"status": s["status"],
                "recording": None if rec is None else {"deleted_at": rec["deleted_at"]},
                "participants": [{"user_id": p["user_id"], "consent_status": p["consent_status"]}
                                 for p in s["participants"]]}
