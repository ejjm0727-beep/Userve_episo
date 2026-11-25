"""2. 친구 · 3. 모임 (docs/api.md §2, §3)"""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app.api.deps import current_user, get_store
from app.mock.store import MockStore

router = APIRouter(prefix="/v1")


class FriendRequestIn(BaseModel):
    user_id: str


class NicknameIn(BaseModel):
    nickname: str | None = None


class GroupIn(BaseModel):
    name: str
    invitee_ids: list[str]


class GroupPatch(BaseModel):
    name: str | None = None
    headline: list[str] | None = None


class InviteIn(BaseModel):
    user_ids: list[str]


# ---------------------------------------------------------------- 친구
@router.get("/users/search", tags=["2. 친구"], summary="핸들로 사용자 찾기 (정확히 일치)")
def search_user(handle: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.search_user(uid, handle)


@router.get("/friends", tags=["2. 친구"], summary="친구 목록")
def list_friends(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.list_friends(uid)}


@router.get("/friend-requests", tags=["2. 친구"], summary="받은·보낸 친구 요청")
def list_requests(direction: str = "incoming", uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.list_friend_requests(uid, direction)}


@router.post("/friend-requests", status_code=201, tags=["2. 친구"], summary="친구 요청 보내기")
def send_request(body: FriendRequestIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.send_friend_request(uid, body.user_id)


@router.post("/friend-requests/{request_id}/accept", tags=["2. 친구"], summary="친구 요청 수락")
def accept_request(request_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.respond_friend_request(uid, request_id, True)


@router.post("/friend-requests/{request_id}/decline", tags=["2. 친구"], summary="친구 요청 거절")
def decline_request(request_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.respond_friend_request(uid, request_id, False)


@router.delete("/friends/{user_id}", status_code=204, tags=["2. 친구"], summary="친구 삭제")
def remove_friend(user_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    store.remove_friend(uid, user_id)
    return Response(status_code=204)


@router.put("/friends/{user_id}/nickname", tags=["2. 친구"], summary="별명 지정 (빈 값이면 제거)")
def set_nickname(user_id: str, body: NicknameIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.set_nickname(uid, user_id, body.nickname)


# ---------------------------------------------------------------- 모임
@router.get("/groups", tags=["3. 모임"], summary="내 모임 목록 (홈)")
def list_groups(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.list_groups(uid)}


@router.post("/groups", status_code=201, tags=["3. 모임"], summary="새 모임 만들기 (친구만 초대)")
def create_group(body: GroupIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.create_group(uid, body.name, body.invitee_ids)


@router.get("/groups/{group_id}", tags=["3. 모임"], summary="모임 상세 + 최근 활동")
def get_group(group_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.get_group(uid, group_id)


@router.patch("/groups/{group_id}", tags=["3. 모임"], summary="모임 이름·표지 문구 수정")
def patch_group(group_id: str, body: GroupPatch, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.patch_group(uid, group_id, body.name, body.headline)


@router.post("/groups/{group_id}/invites", tags=["3. 모임"], summary="멤버 추가 초대")
def invite(group_id: str, body: InviteIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.invite_members(uid, group_id, body.user_ids)


@router.get("/group-invites", tags=["3. 모임"], summary="받은 모임 초대")
def list_invites(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.list_group_invites(uid)}


@router.post("/group-invites/{group_id}/accept", tags=["3. 모임"], summary="모임 초대 수락")
def accept_invite(group_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.respond_group_invite(uid, group_id, True)


@router.post("/group-invites/{group_id}/decline", tags=["3. 모임"], summary="모임 초대 거절")
def decline_invite(group_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.respond_group_invite(uid, group_id, False)


@router.delete("/groups/{group_id}/members/me", status_code=204, tags=["3. 모임"], summary="모임 나가기")
def leave_group(group_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    store.leave_group(uid, group_id)
    return Response(status_code=204)
