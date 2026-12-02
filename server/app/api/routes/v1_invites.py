"""8. QR 초대 코드, 9. 가입 약관 동의 (docs/api.md §11, §12)"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import current_user, get_store
from app.mock.store import MockStore

router = APIRouter(prefix="/v1")


class AgreementsIn(BaseModel):
    version: str
    items: dict[str, bool]


# ---------------------------------------------------------------- QR 초대 코드
@router.post("/groups/{group_id}/invite-code", status_code=201, tags=["8. QR 초대"],
             summary="QR 초대 코드 발급 (10분 유효, 이전 코드는 바로 만료)")
def create_invite_code(group_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.create_invite_code(uid, group_id)


@router.get("/invites/{code}", tags=["8. QR 초대"], summary="초대 코드 확인 (어떤 모임인지 미리 보기)")
def preview_invite(code: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.preview_invite(uid, code)


@router.post("/invites/{code}/join", tags=["8. QR 초대"], summary="초대 코드로 모임 참여 (모임 최대 4명)")
def join_by_invite(code: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.join_by_invite(uid, code)


# ---------------------------------------------------------------- 가입 약관 동의
@router.get("/me/agreements", tags=["9. 약관 동의"], summary="내 약관 동의 상태")
def get_agreements(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.get_agreements(uid)


@router.put("/me/agreements", tags=["9. 약관 동의"], summary="약관 동의·철회 기록 (보낸 항목만 바뀜)")
def put_agreements(body: AgreementsIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.put_agreements(uid, body.version, body.items)
