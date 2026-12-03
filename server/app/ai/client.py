"""AI 서버 HTTP 호출. 모든 요청에 X-Team-Key 를 붙인다 (키는 .env 의 AI_TEAM_KEY, 커밋 금지)."""

from __future__ import annotations

import httpx


class AiError(Exception):
    """AI 서버가 요청을 거절함 (4xx). 다시 보내도 같은 결과."""

    def __init__(self, status: int, detail: str):
        super().__init__(f"AI {status}: {detail}")
        self.status = status
        self.detail = detail


class AiUnavailable(Exception):
    """AI 서버에 닿지 않음 (꺼짐, 네트워크, 5xx). 잠시 뒤 다시 시도할 수 있다."""


def _detail(res: httpx.Response) -> str:
    try:
        body = res.json()
        return str(body.get("detail") or body.get("error") or body)[:200]
    except ValueError:
        return res.text[:200]


class HttpAiClient:
    def __init__(self, base_url: str, team_key: str, *, timeout: float = 30.0,
                 upload_timeout: float = 300.0, transport: httpx.BaseTransport | None = None) -> None:
        if not team_key:
            raise ValueError("AI_TEAM_KEY 가 비어 있어요 (.env)")
        self._upload_timeout = upload_timeout
        self._http = httpx.Client(base_url=base_url.rstrip("/"), headers={"X-Team-Key": team_key},
                                  timeout=timeout, transport=transport)

    def _call(self, method: str, path: str, ok: tuple[int, ...] = (200, 202), **kw) -> httpx.Response:
        try:
            res = self._http.request(method, path, **kw)
        except httpx.HTTPError as e:
            raise AiUnavailable(f"AI 서버에 연결하지 못했어요: {type(e).__name__}") from e
        if res.status_code >= 500:
            raise AiUnavailable(f"AI 서버 오류 {res.status_code}: {_detail(res)}")
        if res.status_code not in ok:
            raise AiError(res.status_code, _detail(res))
        return res

    # 연결 확인용
    def health(self) -> dict:
        return self._call("GET", "/health").json()

    def styles(self) -> dict:
        return self._call("GET", "/styles").json()

    # ① 녹음 올리기 → 분석 시작. 녹음 id 를 돌려준다.
    def upload_recording(self, data: bytes, filename: str, content_type: str,
                         num_speakers: int, title: str = "") -> str:
        res = self._call("POST", "/recordings", files={"file": (filename, data, content_type)},
                         data={"num_speakers": str(num_speakers), "title": title[:50]},
                         timeout=self._upload_timeout)
        return str(res.json()["id"])

    # ② 분석 상태 + 화자 + 장면 후보
    def get_recording(self, rid: str) -> dict:
        return self._call("GET", f"/recordings/{rid}").json()

    # ③ 화자가 누구인지 (이름, 사진). 다시 부르면 덮어쓴다.
    def set_speaker(self, rid: str, index: int, name: str,
                    photo: tuple[str, bytes, str] | None = None) -> dict:
        files = {"photo": photo} if photo else None
        return self._call("POST", f"/recordings/{rid}/speakers/{index}", data={"name": name[:20]},
                          files=files, timeout=self._upload_timeout).json()

    # 화자 목소리 샘플 (wav). 원본이 지워졌으면 None
    def speaker_sample(self, rid: str, index: int) -> bytes | None:
        res = self._call("GET", f"/recordings/{rid}/speakers/{index}/sample.wav", ok=(200, 404, 410))
        return res.content if res.status_code == 200 else None

    # ⑤ 웹툰 만들기 시작 / ⑥ 상태·결과 / ⑦ 대사·인물 수정 (그림은 다시 그리지 않고 글자만)
    def start_webtoon(self, rid: str, rank: int, style: str) -> dict:
        return self._call("POST", f"/recordings/{rid}/scenes/{rank}/webtoon", json={"style": style}).json()

    def get_webtoon(self, rid: str, rank: int) -> dict:
        return self._call("GET", f"/recordings/{rid}/scenes/{rank}/webtoon").json()

    def patch_webtoon_panel(self, rid: str, rank: int, panel: int, text: str | None = None,
                            speaker: str | None = None) -> dict:
        body = {k: v for k, v in (("text", text), ("speaker", speaker)) if v is not None}
        return self._call("PATCH", f"/recordings/{rid}/scenes/{rank}/webtoon/panels/{panel}", json=body).json()

    # 그림 파일 받기 (⑥의 image_url 경로 그대로)
    def download(self, path: str) -> bytes:
        return self._call("GET", path, ok=(200,), timeout=self._upload_timeout).content

    # ⑧ 원본만 지우기 / ⑨ 녹음과 결과 모두 지우기. 이미 없으면(404) 지운 것으로 본다.
    def delete_audio(self, rid: str) -> None:
        self._call("DELETE", f"/recordings/{rid}/audio", ok=(200, 404))

    def delete_recording(self, rid: str) -> None:
        self._call("DELETE", f"/recordings/{rid}", ok=(200, 404))

    def close(self) -> None:
        self._http.close()
