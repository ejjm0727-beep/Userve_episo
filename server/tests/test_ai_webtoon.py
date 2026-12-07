"""AI 연결 3단계: 웹툰 생성·그림 복사·대사 수정·다시 만들기. 가짜 AI 로 확인한다 (응답 모양은 API.md v0.5.3 ⑤⑥⑦)."""

import copy

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai import runner as runner_mod
from app.ai.client import AiUnavailable, HttpAiClient
from app.ai.mapping import AiFormatError, map_webtoon
from app.core.errors import ApiError
from app.main import create_app
from app.mock.store import MockStore
from tests.test_ai_analysis import SOYEON, make_runner, me, store, uploaded  # noqa: F401
from tests.test_ai_speakers import SpeakerAi


def webtoon(v=1, texts=("비 온다!", "우산 있어?", "셋이 들어가자", "...안 들어가네"), sample=False):
    return {
        "status": "done", "stage": "drawing", "error": None, "sample": sample, "style": "3d-anime",
        "title": "비 오는 날의 우산 작전",
        "image_url": f"/recordings/rec0test0001/scenes/1/webtoon.png?v={v}",
        "speakers": [{"label": "화자 A", "name": "정하은"}, {"label": "화자 B", "name": "박소연"}],
        "panels": [{"panel": k, "image_url": f"/recordings/rec0test0001/scenes/1/webtoon/panels/{k}.png?v={v}",
                    "text": texts[k - 1], "speaker": "화자 A" if k % 2 else "화자 B", "speaker_name": "", "sfx": ""}
                   for k in (1, 2, 3, 4)],
    }


class WebtoonAi(SpeakerAi):
    def __init__(self, webtoon_responses=None, **kw):
        super().__init__(**kw)
        self.webtoon_responses = list(webtoon_responses or [{"status": "processing", "stage": "storyboard"},
                                                            webtoon()])
        self.started, self.patches, self.downloads = [], [], []
        self.version = 1
        self.down = False

    def start_webtoon(self, rid, rank, style):
        self.started.append((rid, rank, style))
        return {"status": "processing", "stage": "storyboard"}

    def get_webtoon(self, rid, rank):
        r = self.webtoon_responses.pop(0) if len(self.webtoon_responses) > 1 else self.webtoon_responses[0]
        if isinstance(r, Exception):
            raise r
        return r

    def patch_webtoon_panel(self, rid, rank, panel, text=None, speaker=None):
        if self.down:
            raise AiUnavailable("down")
        self.patches.append((rid, rank, panel, text, speaker))
        self.version += 1
        texts = ["비 온다!", "우산 있어?", "셋이 들어가자", "...안 들어가네"]
        if text is not None:
            texts[panel - 1] = text
        return webtoon(self.version, tuple(texts))

    def download(self, path):
        if self.down:
            raise AiUnavailable("down")
        self.downloads.append(path)
        return b"\x89PNG" + path.encode()


def ready_for_webtoon(store, me, ai):
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    make_runner(store, ai).run(sid)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    cand = store.get_candidates(me, sid)[0]
    return sid, cand


def stored(store):
    root = store.files.root
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and "episodes" in str(p))


# ---------------------------------------------------------------- 응답 변환
def test_map_webtoon():
    r = map_webtoon(webtoon())
    assert [p["order"] for p in r["panels"]] == [1, 2, 3, 4]
    assert r["panels"][1] == {"order": 2, "dialogue": "우산 있어?", "speaker_label": "B",
                              "image_url": "/recordings/rec0test0001/scenes/1/webtoon/panels/2.png?v=1"}
    bad = copy.deepcopy(webtoon())
    bad["panels"].pop()
    with pytest.raises(AiFormatError):
        map_webtoon(bad)


# ---------------------------------------------------------------- 생성 (두 저장소)
def test_generate_copy_and_view(store, me):
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    e = store.create_episode(me, sid, cand["id"], "3d-anime")
    assert e["status"] == "generating" and e["panels"] == [] and e["image_url"] is None

    make_runner(store, ai).run_webtoon(e["id"])
    assert ai.started == [("rec0test0001", 1, "3d-anime")]
    assert len(ai.speaker_calls) == 2                 # 그리기 전에 못 보낸 화자 연결을 보냄
    e = store.get_episode(me, e["id"])
    assert e["status"] == "ready" and e["error"] is None and e["sample_image"] is False
    assert e["image_url"].startswith(f"/v1/episodes/{e['id']}/image?v=")
    assert [p["dialogue"] for p in e["panels"]] == ["비 온다!", "우산 있어?", "셋이 들어가자", "...안 들어가네"]
    assert [p["speaker_user_id"] for p in e["panels"]] == [me, SOYEON, me, SOYEON]
    assert len(stored(store)) == 5                    # 완성 그림 + 컷 4장을 우리 저장소에 복사
    data, ctype = store.episode_image(SOYEON, e["id"])
    assert ctype == "image/png" and data.endswith(b"webtoon.png?v=1")
    assert store.episode_image(me, e["id"], 3)[0].endswith(b"panels/3.png?v=1")


def test_save_keeps_images_even_if_ai_down(store, me):
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    ai.down = True                                    # AI PC 가 꺼져도
    saved = store.save_episode(me, eid)
    assert saved["status"] == "saved" and saved["episode_no"]
    assert store.episode_image(me, eid)[0]            # 그림은 우리 쪽에 있음


def test_outsider_cannot_see_image(store, me):
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    stranger = store.auth_device("webtoon-stranger-01")["user_id"]
    for g in store.list_groups(stranger):            # 데모 모임에서 나가 모임 밖 사람으로
        store.leave_group(stranger, g["id"])
    with pytest.raises(ApiError) as e:
        store.episode_image(stranger, eid)
    assert e.value.status in (403, 404)


def test_ai_failure_and_retry(store, me):
    ai = WebtoonAi([{"status": "failed", "error": "image api quota"}])
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    e = store.get_episode(me, eid)
    assert e["status"] == "failed" and e["error"] == runner_mod.MSG_WEBTOON_FAILED

    ai.webtoon_responses = [webtoon(sample=True)]
    assert store.retry_episode(me, eid)["status"] == "generating"
    make_runner(store, ai).run_webtoon(eid)
    e = store.get_episode(me, eid)
    assert e["status"] == "ready" and e["sample_image"] is True   # 그림 AI 대신 샘플 그림


def test_ai_down_while_generating(store, me):
    ai = WebtoonAi([AiUnavailable("down")])
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai, max_errors=2).run_webtoon(eid)
    assert store.get_episode(me, eid)["error"] == runner_mod.MSG_UNAVAILABLE


def test_speakers_not_sent_fails(store, me):
    ai = WebtoonAi(fail_times=5)                      # 화자 연결을 계속 못 보냄
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    assert store.get_episode(me, eid)["status"] == "failed"
    assert ai.started == []


def test_regenerate_ready_replaces_images(store, me):
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    first = stored(store)
    ai.webtoon_responses = [webtoon(v=9)]
    store.retry_episode(me, eid)                      # 저장 전이면 다시 그리기
    make_runner(store, ai).run_webtoon(eid)
    after = stored(store)
    assert len(after) == 5 and not set(first) & set(after)   # 예전 그림 파일은 지움
    assert store.episode_image(me, eid)[0].endswith(b"v=9")


def test_one_generation_per_scene(store, me):
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    store.create_episode(me, sid, cand["id"], "3d-anime")
    with pytest.raises(ApiError) as e:
        store.create_episode(me, sid, cand["id"], "retro-anime")   # AI 는 장면 하나에 웹툰 하나
    assert e.value.status == 409


def test_delete_episode_removes_images(store, me):
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    store.delete_episode(me, eid)
    assert stored(store) == []


def test_deleted_while_generating_drops_new_images(store, me):
    ai = WebtoonAi([webtoon()])
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    runner = make_runner(store, ai)
    resp = ai.get_webtoon("rec0test0001", 1)
    store.delete_episode(me, eid)
    runner._finish_webtoon(eid, resp)
    assert stored(store) == []


# ---------------------------------------------------------------- 대사·인물 수정
def test_edit_panel_updates_ai_image(store, me):
    from app.ai.webtoon import edit_panel
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    before = store.get_episode(me, eid)

    after = edit_panel(store, ai, me, eid, 2, "우산 하나뿐이야", SOYEON)
    assert ai.patches == [("rec0test0001", 1, 2, "우산 하나뿐이야", "B")]
    p2 = after["panels"][1]
    assert p2["dialogue"] == "우산 하나뿐이야" and p2["edited_by_user"] and p2["speaker_user_id"] == SOYEON
    assert after["image_url"] != before["image_url"] and p2["image_url"] != before["panels"][1]["image_url"]
    assert after["panels"][0]["image_url"] == before["panels"][0]["image_url"]   # 다른 컷은 그대로
    assert len(stored(store)) == 5                                               # 바뀐 2장은 교체


def test_edit_panel_rules(store, me):
    from app.ai.webtoon import edit_panel
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(eid)
    with pytest.raises(ApiError) as e:
        edit_panel(store, ai, me, eid, 1, "가" * 41, None)          # AI 말풍선은 40자까지
    assert e.value.status == 400
    stranger = store.auth_device("webtoon-not-speaker")["user_id"]
    with pytest.raises(ApiError):
        edit_panel(store, ai, me, eid, 1, None, stranger)           # 화자로 연결된 사람만
    ai.down = True
    with pytest.raises(ApiError) as e:
        edit_panel(store, ai, me, eid, 1, "안녕", None)
    assert e.value.status == 503
    assert store.get_episode(me, eid)["panels"][0]["dialogue"] == "비 온다!"   # 실패하면 안 바뀜


def test_old_episode_locked_after_new_one(store, me):
    from app.ai.webtoon import edit_panel
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    old = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    make_runner(store, ai).run_webtoon(old)
    store.save_episode(me, old)
    new = store.create_episode(me, sid, cand["id"], "retro-anime")["id"]   # 같은 장면을 다른 그림체로
    make_runner(store, ai).run_webtoon(new)
    with pytest.raises(ApiError) as e:
        edit_panel(store, ai, me, old, 1, "고칠래", None)            # AI 쪽 그림은 이제 새 회차 것
    assert e.value.status == 409
    assert store.episode_image(me, old)[0]                            # 저장한 예전 회차 그림은 그대로


def test_resume_generating(store, me):
    ai = WebtoonAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    eid = store.create_episode(me, sid, cand["id"], "3d-anime")["id"]
    runner = make_runner(store, ai)
    got = []
    runner.submit_webtoon = got.append
    runner.submit = lambda s: None
    assert runner.resume() == 1 and got == [eid]


def test_mock_mode_unchanged(store, me):
    sid = uploaded(store, me)
    store.analyze(me, sid)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    cand = store.get_candidates(me, sid)[0]
    e = store.create_episode(me, sid, cand["id"], "3d-anime")
    assert e["status"] == "ready" and len(e["panels"]) == 4 and e["image_url"] is None


# ---------------------------------------------------------------- HTTP
def test_http_client_webtoon_calls():
    seen = []

    def handler(req):
        seen.append(req)
        if req.url.path.endswith(".png"):
            return httpx.Response(200, content=b"\x89PNGdata")
        return httpx.Response(200 if req.method != "POST" else 202, json={"status": "processing"})

    c = HttpAiClient("https://ai.example", "k", transport=httpx.MockTransport(handler))
    c.start_webtoon("r1", 2, "kitsch-doodle")
    assert seen[0].url.path == "/recordings/r1/scenes/2/webtoon" and b'"style":"kitsch-doodle"' in seen[0].content
    c.patch_webtoon_panel("r1", 2, 3, text="안녕")
    assert seen[1].method == "PATCH" and seen[1].url.path == "/recordings/r1/scenes/2/webtoon/panels/3"
    assert b'"speaker"' not in seen[1].content
    assert c.download("/recordings/r1/scenes/2/webtoon.png?v=5") == b"\x89PNGdata"
    assert seen[2].url.params["v"] == "5"


def test_http_flow(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
    get_settings.cache_clear()
    st, ai = MockStore(), WebtoonAi()
    runner = make_runner(st, ai)
    runner.submit, runner.submit_speakers, runner.submit_webtoon = runner.run, runner.sync_speakers, runner.run_webtoon
    runner.submit_sweep = runner.sweep
    c = TestClient(create_app(st, ai=ai, runner=runner))
    tok = c.post("/v1/auth/device", json={"device_id": "ai-webtoon-dev-01"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    me_id = c.get("/v1/me", headers=h).json()["id"]
    sid = uploaded(st, me_id)
    c.post(f"/v1/sessions/{sid}/analyze", headers=h)
    c.put(f"/v1/sessions/{sid}/speakers", json={"assignments": {"A": me_id, "B": SOYEON}}, headers=h)
    cand = c.get(f"/v1/sessions/{sid}/candidates", headers=h).json()["items"][0]

    res = c.post(f"/v1/sessions/{sid}/episodes", json={"candidate_id": cand["id"], "style_key": "3d-anime"}, headers=h)
    assert res.status_code == 202
    e = c.get(f"/v1/episodes/{res.json()['id']}", headers=h).json()
    assert e["status"] == "ready"
    img = c.get(e["image_url"], headers=h)
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    assert c.get(e["panels"][0]["image_url"], headers=h).status_code == 200
    assert c.get(e["image_url"]).status_code == 401                # 로그인 필요

    patched = c.patch(f"/v1/episodes/{e['id']}/panels/1", json={"dialogue": "고친 대사"}, headers=h)
    assert patched.status_code == 200 and patched.json()["panels"][0]["dialogue"] == "고친 대사"
    assert c.post(f"/v1/episodes/{e['id']}/save", headers=h).json()["status"] == "saved"
