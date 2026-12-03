"""AI 웹툰 그림을 우리 저장소로 복사하고, 대사·인물 수정을 AI 서버에 반영한다.

AI 서버는 집 PC 라 꺼질 수 있어서, 그림이 나오면 바로 백엔드 저장소(STORAGE_DIR)로 복사한다.
앱은 AI 서버가 아니라 백엔드 주소(/v1/episodes/{id}/image)로 그림을 받는다 (모임 멤버만).
"""

from __future__ import annotations

import uuid

from app.ai.client import AiError, AiUnavailable
from app.ai.mapping import AiFormatError, map_webtoon
from app.core import errors

MSG_AI_DOWN = "AI 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요."


def image_keys(eid: str, orders=(1, 2, 3, 4)) -> dict:
    v = uuid.uuid4().hex[:8]
    return {"full": f"episodes/{eid}-full-{v}.png", "panels": {k: f"episodes/{eid}-p{k}-{v}.png" for k in orders}}


def copy_images(ai, files, eid: str, result: dict, orders=(1, 2, 3, 4)) -> dict:
    """AI 그림을 받아 저장소에 넣는다. 중간에 실패하면 이번에 넣은 파일은 지우고 예외를 그대로 올린다."""
    keys = image_keys(eid, orders)
    written = []
    try:
        files.put(keys["full"], ai.download(result["image_url"]))
        written.append(keys["full"])
        by_order = {p["order"]: p for p in result["panels"]}
        for k in orders:
            files.put(keys["panels"][k], ai.download(by_order[k]["image_url"]))
            written.append(keys["panels"][k])
    except BaseException:
        for key in written:
            files.delete(key)
        raise
    return keys


def edit_panel(store, ai, uid: str, eid: str, order: int, dialogue: str | None, speaker_user_id: str | None) -> dict:
    """PATCH /v1/episodes/{id}/panels/{order}. AI 로 그린 회차면 AI 서버에서 글자를 바꾼 그림을 다시 받아 온다."""
    ref = store.ai_panel_edit_ref(uid, eid, order, dialogue, speaker_user_id)
    if ref is None:
        return store.patch_panel(uid, eid, order, dialogue, speaker_user_id)
    if ref["text"] is None and ref["speaker_label"] is None:
        return store.get_episode(uid, eid)
    try:
        resp = ai.patch_webtoon_panel(ref["ai_recording_id"], ref["rank"], order, ref["text"], ref["speaker_label"])
        result = map_webtoon(resp)
        keys = copy_images(ai, store.files, eid, result, orders=(order,))
    except AiUnavailable:
        raise errors.ApiError(503, "AI_UNAVAILABLE", MSG_AI_DOWN) from None
    except (AiError, AiFormatError, KeyError, ValueError):
        raise errors.ApiError(502, "AI_FAILED", "그림에 대사를 넣지 못했어요. 잠시 뒤 다시 시도해 주세요.") from None
    view, old = store.apply_panel_edit(uid, eid, order, ref["text"], speaker_user_id,
                                       keys["full"], keys["panels"][order])
    for key in old:
        store.files.delete(key)
    return view
