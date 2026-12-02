"""목업 저장소의 핵심 규칙 테스트 (FastAPI 없이 실행 가능).

특히 '전원 동의 전 녹음 금지', '본인만 동의', '철회 시 폐기·원본 삭제'를 확인한다.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.errors import ApiError
from app.mock import seed
from app.mock.store import MockStore


def demo(key: str) -> str:
    return seed.demo_id(f"user:{key}")


MANGWON = seed.demo_id("group:mangwon")


@pytest.fixture(params=["mock", "db"])
def store(request, tmp_path):
    """같은 규칙 테스트를 메모리 목업과 DB 저장소(sqlite 파일) 모두에 돌린다."""
    if request.param == "mock":
        return MockStore()
    from sqlalchemy import create_engine

    from app.db.store import SqlStore
    engine = create_engine(f"sqlite:///{tmp_path / 'store.db'}")
    return SqlStore(engine, secret_key="test-secret", seed_demo=True, create_tables=True)


@pytest.fixture
def me(store):
    uid = store.auth_device("test-device-0001")["user_id"]
    store.put_profile(uid, "정하은")
    return uid


def make_session(store, me, others=("soyeon", "minji")):
    return store.create_session(me, MANGWON, [demo(o) for o in others], creator_consent=True)


def code_of(exc_info) -> str:
    return exc_info.value.code


# ---------------------------------------------------------------- 계정
def test_new_device_gets_demo_world(store, me):
    names = {g["name"] for g in store.list_groups(me)}
    assert names == {"망원동 삼총사", "한강 산책부", "점심 원정대"}
    assert {f["display_name"] for f in store.list_friends(me)} == {"박소연", "김민지", "이지훈"}
    incoming = store.list_friend_requests(me, "incoming")
    assert [r["user"]["display_name"] for r in incoming] == ["오서준"]


def test_same_device_logs_back_in(store, me):
    again = store.auth_device("test-device-0001")
    assert again["user_id"] == me and again["is_new"] is False


def test_photo_requires_photo_ai_agreement(store, me):
    with pytest.raises(ApiError) as e:
        store.put_photo(me, "image/png", b"\x89PNG")
    assert e.value.status == 409 and e.value.code == "PHOTO_AI_CONSENT_REQUIRED"
    store.put_agreements(me, "2026-12", {"photo_ai": True})
    store.put_photo(me, "image/png", b"\x89PNG")
    assert store.get_me(me)["profile_completed"] is True
    store.delete_photo(me)
    assert store.get_me(me)["photo_url"] is None
    # 동의를 철회하면 올려 둔 사진도 지운다
    store.put_photo(me, "image/png", b"\x89PNG")
    store.put_agreements(me, "2026-12", {"photo_ai": False})
    assert store.get_me(me)["photo_url"] is None
    with pytest.raises(ApiError):
        store.put_photo(me, "image/png", b"\x89PNG")


def test_deleted_account_token_is_revoked(store):
    res = store.auth_device("test-device-0002")
    store.delete_me(res["user_id"])
    with pytest.raises(ApiError) as e:
        store.user_for_token(res["access_token"])
    assert e.value.status == 401


# ---------------------------------------------------------------- 동의 규칙 (핵심)
def test_cannot_start_before_everyone_agrees(store, me):
    s = make_session(store, me)
    store.set_duration(me, s["id"], 300)
    assert s["status"] == "waiting_consent"
    with pytest.raises(ApiError) as e:
        store.start_recording(me, s["id"])
    assert code_of(e) == "CONSENT_INCOMPLETE"

    store.consent(demo("soyeon"), s["id"], True)
    with pytest.raises(ApiError) as e:
        store.start_recording(me, s["id"])
    assert code_of(e) == "CONSENT_INCOMPLETE"

    store.consent(demo("minji"), s["id"], True)
    assert store.get_session(me, s["id"])["status"] == "ready"
    assert store.start_recording(me, s["id"])["status"] == "recording"


def test_upload_is_rejected_without_full_consent(store, me):
    s = make_session(store, me)
    with pytest.raises(ApiError) as e:
        store.upload_recording(me, s["id"], "audio/m4a", b"0" * 1000, 60_000)
    assert code_of(e) == "CONSENT_INCOMPLETE"


def test_only_participants_can_consent(store, me):
    s = make_session(store, me)
    with pytest.raises(ApiError) as e:
        store.consent(demo("jihoon"), s["id"], True)   # 이 세션 참여자가 아님
    assert e.value.status == 403


def test_creator_without_consent_is_pending(store, me):
    s = store.create_session(me, MANGWON, [demo("soyeon")], creator_consent=False)
    mine = next(p for p in s["participants"] if p["user_id"] == me)
    assert mine["consent_status"] == "pending"


def test_decline_discards_session(store, me):
    s = make_session(store, me)
    store.consent(demo("soyeon"), s["id"], False)
    assert store.get_session(me, s["id"])["status"] == "discarded"


def full_flow_until_upload(store, me):
    s = make_session(store, me)
    for who in ("soyeon", "minji"):
        store.consent(demo(who), s["id"], True)
    store.set_duration(me, s["id"], 300)
    store.start_recording(me, s["id"])
    store.upload_recording(me, s["id"], "audio/m4a", b"0" * 1000, 72_000)
    return s["id"]


def test_withdraw_after_upload_deletes_original(store, me):
    sid = full_flow_until_upload(store, me)
    view = store.withdraw_consent(demo("minji"), sid)
    assert view["status"] == "discarded"
    assert view["recording"] is None                       # 원본 삭제됨
    assert store.audit_session(sid)["recording"]["deleted_at"]  # 삭제 시각 기록
    with pytest.raises(ApiError):
        store.analyze(me, sid)


def test_any_participant_can_delete_original(store, me):
    sid = full_flow_until_upload(store, me)
    view = store.delete_recording(demo("soyeon"), sid)
    assert view["recording"] is None and view["status"] == "discarded"


def test_session_limited_to_four_people(store, me):
    with pytest.raises(ApiError):
        store.create_session(me, seed.demo_id("group:hangang"),
                             [demo("soyeon"), demo("minji"), demo("jihoon"), demo("seojun")], True)


def test_participants_must_be_group_members(store, me):
    with pytest.raises(ApiError) as e:
        make_session(store, me, others=("jihoon",))   # 망원동 모임 멤버가 아님
    assert e.value.status == 400


# ---------------------------------------------------------------- 분석 → 웹툰
def test_full_flow_to_saved_episode(store, me):
    sid = full_flow_until_upload(store, me)
    assert store.analyze(me, sid)["status"] == "analyzed"

    speakers = store.get_speakers(me, sid)
    assert [s["label"] for s in speakers] == ["A", "B", "C"]
    candidates = store.get_candidates(me, sid)
    assert candidates[0]["start_ms"] == 198_000 and candidates[0]["rationale_kind"] == "estimate"

    # 목소리 연결 전에는 생성 불가
    with pytest.raises(ApiError):
        store.create_episode(me, sid, candidates[0]["id"], "retro-anime")

    store.assign_speakers(me, sid, {"A": demo("minji"), "B": demo("soyeon"), "C": me})
    ep = store.create_episode(me, sid, candidates[0]["id"], "retro-anime")
    assert ep["status"] == "ready" and ep["episode_no"] is None
    assert ep["visibility"] == "group"   # MVP 결정: 모임 멤버에게 자동 공유
    assert [p["speaker_name"] for p in ep["panels"]] == ["김민지", "박소연", "정하은", "박소연"]

    ep = store.patch_panel(me, ep["id"], 3, "마음만은 넉넉했지!", None)
    assert ep["panels"][2]["dialogue"] == "마음만은 넉넉했지!" and ep["panels"][2]["edited_by_user"]

    saved = store.save_episode(me, ep["id"])
    assert saved["status"] == "saved" and saved["episode_no"] == 4   # 망원동은 3화까지 있음
    assert store.group_episodes(me, MANGWON)[0]["episode_no"] == 4


def test_speaker_assignment_rules(store, me):
    sid = full_flow_until_upload(store, me)
    store.analyze(me, sid)
    with pytest.raises(ApiError):   # 같은 사람 중복
        store.assign_speakers(me, sid, {"A": me, "B": me, "C": demo("minji")})
    with pytest.raises(ApiError):   # 빠진 화자
        store.assign_speakers(me, sid, {"A": me, "B": demo("minji")})
    with pytest.raises(ApiError):   # 참여자가 아닌 사람
        store.assign_speakers(me, sid, {"A": me, "B": demo("minji"), "C": demo("jihoon")})


def test_no_judgement_fields_in_responses(store, me):
    """감정·취기·심리 상태 같은 판단 값이 응답에 섞이지 않는지 확인."""
    sid = full_flow_until_upload(store, me)
    store.analyze(me, sid)
    blob = repr([store.get_session(me, sid), store.get_speakers(me, sid), store.get_candidates(me, sid)]).lower()
    for word in ("emotion", "mood", "drunk", "intox", "sentiment", "mental", "감정", "취기", "취한"):
        assert word not in blob


def test_deleted_episode_number_is_not_reused(store, me):
    first = store.group_episodes(me, MANGWON)[0]
    store.delete_episode(me, first["id"])
    sid = full_flow_until_upload(store, me)
    store.analyze(me, sid)
    store.assign_speakers(me, sid, {"A": me, "B": demo("soyeon"), "C": demo("minji")})
    cand = store.get_candidates(me, sid)[1]
    ep = store.create_episode(me, sid, cand["id"], "3d-anime")
    assert store.save_episode(me, ep["id"])["episode_no"] == 4


# ---------------------------------------------------------------- 친구 · 모임
def test_friend_request_flow(store, me):
    found = store.search_user(me, "yunarchive")
    assert found["relation"] == "none"
    req = store.send_friend_request(me, found["user_id"])
    with pytest.raises(ApiError) as e:
        store.respond_friend_request(me, req["id"], True)   # 보낸 사람이 수락 불가
    assert e.value.status == 403
    store.respond_friend_request(found["user_id"], req["id"], True)
    assert "최유나" in {f["display_name"] for f in store.list_friends(me)}


def test_group_only_with_friends_and_duplicate_hint(store, me):
    with pytest.raises(ApiError):
        store.create_group(me, "새 모임", [demo("yuna")])   # 친구 아님
    g = store.create_group(me, "또 망원동", [demo("soyeon"), demo("minji")])
    assert g["duplicate_of"] == MANGWON
    statuses = {m["display_name"]: m["status"] for m in g["members"]}
    assert statuses["박소연"] == "invited"
    store.respond_group_invite(demo("soyeon"), g["id"], True)
    after = {m["display_name"]: m["status"] for m in store.get_group(me, g["id"])["members"]}
    assert after["박소연"] == "joined" and after["김민지"] == "invited"


def test_non_member_cannot_read_group(store, me):
    other = store.auth_device("test-device-0003")["user_id"]
    g = store.create_group(me, "비밀 모임", [demo("soyeon")])
    with pytest.raises(ApiError) as e:
        store.get_group(other, g["id"])
    assert e.value.status == 403


def test_nickname_is_private_to_owner(store, me):
    store.set_nickname(me, demo("soyeon"), "소연이")
    assert any(f["nickname"] == "소연이" for f in store.list_friends(me))
    other = store.auth_device("test-device-0004")["user_id"]
    assert all(f["nickname"] is None for f in store.list_friends(other))


# ---------------------------------------------------------------- MVP 결정 (2026-11-25)
def test_original_deleted_after_retention(store, me):
    sid = full_flow_until_upload(store, me)
    rec = store.analyze(me, sid)["recording"]
    delete_after = datetime.strptime(rec["delete_after"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    left = delete_after - datetime.now(timezone.utc)
    assert timedelta(days=6, hours=23) < left <= timedelta(days=7)

    assert store.purge_expired_recordings(delete_after - timedelta(minutes=1)) == 0
    assert store.purge_expired_recordings(delete_after) == 1
    view = store.get_session(me, sid)
    assert view["recording"] is None and view["status"] == "analyzed"   # 장면 고르기·웹툰 만들기는 계속 가능
    with pytest.raises(ApiError):   # 음성 샘플은 원본이 없으니 못 들음
        store.speaker_sample(me, sid, "A")
    assert store.purge_expired_recordings(delete_after + timedelta(days=1)) == 0   # 두 번 지우지 않음


def test_unanalyzed_recording_is_not_purged(store, me):
    full_flow_until_upload(store, me)
    assert store.purge_expired_recordings(datetime.now(timezone.utc) + timedelta(days=30)) == 0


def recording_session(store, me):
    s = make_session(store, me)
    for who in ("soyeon", "minji"):
        store.consent(demo(who), s["id"], True)
    store.set_duration(me, s["id"], 300)
    store.start_recording(me, s["id"])
    return s["id"]


def test_cannot_withdraw_while_recording(store, me):
    sid = recording_session(store, me)
    with pytest.raises(ApiError) as e:
        store.withdraw_consent(demo("soyeon"), sid)
    assert e.value.status == 409


def test_cannot_leave_group_while_recording(store, me):
    recording_session(store, me)
    with pytest.raises(ApiError) as e:
        store.leave_group(demo("soyeon"), MANGWON)
    assert e.value.status == 409


def test_leaving_group_withdraws_consent_and_deletes_original(store, me):
    sid = full_flow_until_upload(store, me)
    store.analyze(me, sid)
    store.leave_group(demo("minji"), MANGWON)

    s = store.audit_session(sid)
    minji = next(p for p in s["participants"] if p["user_id"] == demo("minji"))
    assert minji["consent_status"] == "withdrawn"
    assert s["recording"]["deleted_at"] and s["status"] == "discarded"
    assert all(g["name"] != "망원동 삼총사" for g in store.list_groups(demo("minji")))


def test_saved_episodes_are_shared_with_group(store, me):
    other = store.auth_device("test-device-0005")["user_id"]   # 같은 데모 모임 멤버
    eps = store.group_episodes(other, MANGWON)
    assert eps and store.get_episode(other, eps[0]["id"])["visibility"] == "group"
