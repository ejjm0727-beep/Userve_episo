"""1. 계정 · 프로필 (docs/api.md §1)"""

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import BaseModel

from app.api.deps import current_user, get_store
from app.mock.store import MockStore

router = APIRouter(prefix="/v1", tags=["1. 계정·프로필"])


class DeviceIn(BaseModel):
    device_id: str


class ProfileIn(BaseModel):
    display_name: str


class MePatch(BaseModel):
    display_name: str | None = None
    notifications_enabled: bool | None = None


@router.post("/auth/device", summary="기기 기반 계정 발급·재로그인 (A안)")
def auth_device(body: DeviceIn, store: MockStore = Depends(get_store)):
    return store.auth_device(body.device_id)


@router.get("/me", summary="내 정보")
def get_me(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.get_me(uid)


@router.put("/me/profile", summary="이름 저장 (프로필 만들기)")
def put_profile(body: ProfileIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.put_profile(uid, body.display_name)


@router.put("/me/photo", summary="프로필 사진 업로드 (AI 참고 동의 필수)")
async def put_photo(
    file: UploadFile = File(...),
    ai_reference_consent: bool = Form(False),
    uid: str = Depends(current_user),
    store: MockStore = Depends(get_store),
):
    size = len(await file.read())   # 목업은 내용을 저장하지 않고 크기만 확인한다
    return store.put_photo(uid, file.content_type or "", size, ai_reference_consent)


@router.delete("/me/photo", status_code=204, summary="사진 삭제 + AI 참고 동의 철회")
def delete_photo(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    store.delete_photo(uid)
    return Response(status_code=204)


@router.patch("/me", summary="이름 변경, 알림 설정")
def patch_me(body: MePatch, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.patch_me(uid, body.display_name, body.notifications_enabled)


@router.delete("/me", status_code=204, summary="탈퇴 (사진·녹음 원본 삭제)")
def delete_me(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    store.delete_me(uid)
    return Response(status_code=204)
