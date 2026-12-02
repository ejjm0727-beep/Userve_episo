"""4. 녹음 세션 · 동의, 5. 분석 결과 (docs/api.md §4, §5)

핵심 규칙: 참여자 전원이 동의하기 전에는 녹음 시작·업로드를 409 CONSENT_INCOMPLETE 로 거절한다.
녹음 동의는 가입 약관의 recording_ai 로 받는다. 동의해 둔 참여자는 세션을 만들 때 바로 agreed 가 된다.
"""

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import BaseModel

from app.api.deps import current_user, get_ai_runner, get_store
from app.api.uploads import read_limited
from app.core.files import MAX_RECORDING_BYTES
from app.mock.store import MockStore

router = APIRouter(prefix="/v1")


class SessionIn(BaseModel):
    participant_ids: list[str]
    creator_consent: bool = False


class ConsentIn(BaseModel):
    agree: bool


class SessionPatch(BaseModel):
    duration_limit_sec: int


class SpeakersIn(BaseModel):
    assignments: dict[str, str]


# ---------------------------------------------------------------- 세션 · 동의
@router.post("/groups/{group_id}/sessions", status_code=201, tags=["4. 녹음·동의"], summary="녹음 세션 만들기 (참여자 선택)")
def create_session(group_id: str, body: SessionIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.create_session(uid, group_id, body.participant_ids, body.creator_consent)


@router.get("/sessions/{session_id}", tags=["4. 녹음·동의"], summary="세션 상태·참여자별 동의")
def get_session(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.get_session(uid, session_id)


@router.get("/me/consent-requests", tags=["4. 녹음·동의"], summary="내가 응답할 녹음 동의 요청")
def consent_requests(uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.list_consent_requests(uid)}


@router.post("/sessions/{session_id}/consent", tags=["4. 녹음·동의"], summary="본인 동의·거절")
def consent(session_id: str, body: ConsentIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.consent(uid, session_id, body.agree)


@router.post("/sessions/{session_id}/consent/withdraw", tags=["4. 녹음·동의"], summary="본인 동의 철회 (세션 폐기·원본 삭제)")
def withdraw(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.withdraw_consent(uid, session_id)


@router.patch("/sessions/{session_id}", tags=["4. 녹음·동의"], summary="녹음 시간 정하기")
def patch_session(session_id: str, body: SessionPatch, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.set_duration(uid, session_id, body.duration_limit_sec)


@router.post("/sessions/{session_id}/start", tags=["4. 녹음·동의"], summary="녹음 시작 (전원 동의 필요)")
def start(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.start_recording(uid, session_id)


@router.put("/sessions/{session_id}/recording", tags=["4. 녹음·동의"], summary="녹음 파일 업로드")
async def upload(
    session_id: str,
    file: UploadFile = File(...),
    duration_ms: int | None = Form(None),
    uid: str = Depends(current_user),
    store: MockStore = Depends(get_store),
):
    data = await read_limited(file, MAX_RECORDING_BYTES, "녹음 파일은 90MB 이하만 올릴 수 있어요.")
    return store.upload_recording(uid, session_id, file.content_type or "", data, duration_ms)


@router.delete("/sessions/{session_id}/recording", tags=["4. 녹음·동의"], summary="녹음 원본 삭제 (참여자 누구나)")
def delete_recording(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.delete_recording(uid, session_id)


@router.post("/sessions/{session_id}/discard", tags=["4. 녹음·동의"], summary="다시 녹음 (세션 폐기)")
def discard(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return store.discard_session(uid, session_id)


@router.post("/sessions/{session_id}/analyze", status_code=202, tags=["4. 녹음·동의"],
             summary="분석 시작 (AI 연결 시 analyzing → 몇 초마다 세션 조회로 analyzed/failed 확인)")
def analyze(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store),
            runner=Depends(get_ai_runner)):
    view = store.analyze(uid, session_id)
    if runner is not None and view["status"] == "analyzing":
        runner.submit(session_id)   # 응답은 바로 돌려주고 분석은 뒤에서 진행
    return view


# ---------------------------------------------------------------- 분석 결과
@router.get("/sessions/{session_id}/speakers", tags=["5. 화자·장면 후보"], summary="화자 A~D")
def speakers(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.get_speakers(uid, session_id)}


@router.get("/sessions/{session_id}/speakers/{label}/sample", tags=["5. 화자·장면 후보"], summary="화자 음성 샘플 (참여자만)")
def speaker_sample(session_id: str, label: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return Response(content=store.speaker_sample(uid, session_id, label), media_type="audio/wav")


@router.put("/sessions/{session_id}/speakers", tags=["5. 화자·장면 후보"], summary="화자 ↔ 사람 연결")
def assign(session_id: str, body: SpeakersIn, uid: str = Depends(current_user), store: MockStore = Depends(get_store),
           runner=Depends(get_ai_runner)):
    items = store.assign_speakers(uid, session_id, body.assignments)
    if runner is not None:
        runner.submit_speakers(session_id)   # 이름·사진(동의한 사람만)을 뒤에서 AI 서버에 보낸다
    return {"items": items}


@router.get("/sessions/{session_id}/candidates", tags=["5. 화자·장면 후보"], summary="장면 후보 (시간 구간 + 추천 근거)")
def candidates(session_id: str, uid: str = Depends(current_user), store: MockStore = Depends(get_store)):
    return {"items": store.get_candidates(uid, session_id)}
