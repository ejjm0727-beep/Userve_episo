"""6. 그림체 · 웹툰, 7. 아카이브, 개발용 시뮬레이션 (docs/api.md §6, §7)"""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app.api.deps import current_user, get_store
from app.mock.store import MockStore

router = APIRouter(prefix="/v1")
dev_router = APIRouter(prefix="/v1/dev", tags=["개발용 (local/test 전용)"])


class EpisodeIn(BaseModel):
    candidate_id: str
    style_key: str


class PanelPatch(BaseModel):
    dialogue: str | None = None
    speaker_user_id: str | None = None


class EpisodePatch(BaseModel):
    title: str | None = None
    visibility: str | None = None


# ---------------------------------------------------------------- 그림체 · 웹툰
@router.get("/comic-styles", tags=["6. 웹툰"], summary="그림체 목록")
def styles(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.list_styles()}


@router.post("/sessions/{session_id}/episodes", status_code=202, tags=["6. 웹툰"], summary="웹툰 생성 시작")
def create_episode(session_id: str, body: EpisodeIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.create_episode(uid, session_id, body.candidate_id, body.style_key)


@router.get("/episodes/{episode_id}", tags=["6. 웹툰"], summary="회차 상태와 4컷")
def get_episode(episode_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.get_episode(uid, episode_id)


@router.post("/episodes/{episode_id}/retry", tags=["6. 웹툰"], summary="생성 재시도")
def retry(episode_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.retry_episode(uid, episode_id)


@router.patch("/episodes/{episode_id}/panels/{order}", tags=["6. 웹툰"], summary="컷 대사·인물 수정")
def patch_panel(episode_id: str, order: int, body: PanelPatch, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.patch_panel(uid, episode_id, order, body.dialogue, body.speaker_user_id)


@router.post("/episodes/{episode_id}/save", tags=["6. 웹툰"], summary="저장 (회차 번호 부여)")
def save(episode_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.save_episode(uid, episode_id)


@router.patch("/episodes/{episode_id}", tags=["6. 웹툰"], summary="제목·공개 범위 수정")
def patch_episode(episode_id: str, body: EpisodePatch, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.patch_episode(uid, episode_id, body.title, body.visibility)


@router.delete("/episodes/{episode_id}", status_code=204, tags=["6. 웹툰"], summary="회차 삭제")
def delete_episode(episode_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    store.delete_episode(uid, episode_id)
    return Response(status_code=204)


# ---------------------------------------------------------------- 아카이브
@router.get("/archive", tags=["7. 아카이브"], summary="모임별 만화책 목록")
def archive(q: str | None = None, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.archive(uid, q)}


@router.get("/groups/{group_id}/episodes", tags=["7. 아카이브"], summary="저장된 회차 목록 (차례)")
def group_episodes(group_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.group_episodes(uid, group_id)}


# ---------------------------------------------------------------- 개발용 (APP_ENV=local/test 에서만 등록)
@dev_router.post("/sessions/{session_id}/simulate-consents", summary="다른 참여자 동의 시뮬레이션 (데모 '동의 받기')")
def simulate_consents(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.dev_simulate_consents(uid, session_id)


@dev_router.post("/groups/{group_id}/simulate-invite-accepts", summary="모임 초대 수락 시뮬레이션 (데모 '수락 받기')")
def simulate_invites(group_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.dev_simulate_invite_accepts(uid, group_id)
