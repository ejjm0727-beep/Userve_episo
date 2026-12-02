"""Mac 에서 AI 서버 연결을 확인하는 명령.

    python -m app.ai.check                 주소·팀 키 확인 (그림체 목록)
    python -m app.ai.check 녹음파일.m4a     실제로 분석까지 돌려 보고, 끝나면 AI 쪽 녹음을 지운다

.env 의 AI_BASE_URL, AI_TEAM_KEY 를 쓴다. 대본·인물 정보는 화면에 찍지 않고 개수·제목만 보여 준다.
"""

import sys
import time
from pathlib import Path

from app.ai.client import AiError, AiUnavailable, HttpAiClient
from app.ai.mapping import map_analysis
from app.core.config import get_settings
from app.core.files import AUDIO_TYPES

EXT_TYPES = {ext: t for t, ext in reversed(list(AUDIO_TYPES.items()))}


def main(argv: list[str]) -> int:
    s = get_settings()
    if not s.ai_team_key:
        print("AI_TEAM_KEY 가 비어 있어요. server/.env 에 넣어 주세요.")
        return 1
    ai = HttpAiClient(s.ai_base_url, s.ai_team_key)
    try:
        print("주소:", s.ai_base_url)
        print("상태:", ai.health())
        print("그림체:", ", ".join(st["id"] for st in ai.styles()["styles"]), "(팀 키 OK)")
        if not argv:
            return 0
        path = Path(argv[0])
        ctype = EXT_TYPES.get(path.suffix.lower())
        if ctype is None:
            print("음성 파일(m4a·mp3·wav 등)만 넣어 주세요.")
            return 1
        rid = ai.upload_recording(path.read_bytes(), "recording" + path.suffix.lower(), ctype, int(argv[1]) if len(argv) > 1 else 2, "연결 확인")
        print("올림:", rid, "→ 분석 기다리는 중 (1~2분)")
        try:
            for _ in range(300):
                r = ai.get_recording(rid)
                if r["status"] != "processing":
                    break
                print("  ...", r.get("stage"))
                time.sleep(3)
            if r["status"] != "done":
                print("분석 실패:", r.get("error"))
                return 1
            out = map_analysis(r)
            print(f"완료: 화자 {len(out['speakers'])}명, 장면 후보 {len(out['candidates'])}개, 모델 {out['model']}")
            for c in out["candidates"]:
                print(f"  {c['rank']}. {c['title']}  ({c['start_ms'] // 1000}초~{c['end_ms'] // 1000}초)")
        finally:
            ai.delete_recording(rid)
            print("AI 쪽 녹음 지움")
        return 0
    except (AiError, AiUnavailable) as e:
        print("실패:", e)
        return 1
    finally:
        ai.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
