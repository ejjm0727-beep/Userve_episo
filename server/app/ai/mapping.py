"""AI 응답(API.md v0.5) → 우리 DB 형식 (docs/erd.md). 네트워크 없이 테스트할 수 있게 순수 함수로 둔다.

- 시각 "mm:ss" → 밀리초
- "화자 A" → "A" (우리는 A~D 4명까지)
- 장면 후보: quotes 앞 2개 → quote, reason_short → rationale(모델의 '추정'),
  criteria(웃음·박수 같은 이름) → observed_features(관찰된 특징)
- 감정·취한 정도·심리 상태 같은 판단 값은 받지도 저장하지도 않는다.
"""

from __future__ import annotations

import re

SPEAKER_LABELS = ("A", "B", "C", "D")
MAX_TITLE = 60
MAX_SAMPLE_TEXT = 200
MAX_FEATURES = 8


class AiFormatError(ValueError):
    """AI 응답이 약속한 모양이 아님."""


def to_ms(t: str) -> int:
    """'03:18' → 198000, '1:02:05' → 3725000"""
    m = re.fullmatch(r"(?:(\d+):)?(\d{1,3}):(\d{2})", (t or "").strip())
    if not m:
        raise AiFormatError(f"시각 형식이 아니에요: {t!r}")
    h, mm, ss = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
    return ((h * 60 + mm) * 60 + ss) * 1000


def to_label(ai_label: str) -> str:
    """'화자 A' → 'A'"""
    label = (ai_label or "").replace("화자", "").strip().upper()
    if label not in SPEAKER_LABELS:
        raise AiFormatError(f"화자는 A~D 4명까지예요: {ai_label!r}")
    return label


def map_webtoon(resp: dict) -> dict:
    """status 가 done 인 ⑥ 응답을 저장할 모양으로. 컷은 1~4 네 개여야 한다."""
    panels = []
    for p in resp.get("panels") or []:
        speaker = p.get("speaker")
        panels.append({"order": int(p["panel"]), "dialogue": (p.get("text") or "")[:100],
                       "speaker_label": to_label(speaker) if speaker else None,
                       "image_url": p.get("image_url")})
    panels.sort(key=lambda p: p["order"])
    if [p["order"] for p in panels] != [1, 2, 3, 4]:
        raise AiFormatError("웹툰 컷은 1~4 네 개여야 해요")
    if not resp.get("image_url") or any(not p["image_url"] for p in panels):
        raise AiFormatError("웹툰 그림 주소가 없어요")
    return {"title": (resp.get("title") or "")[:30], "sample": bool(resp.get("sample")),
            "image_url": resp["image_url"], "panels": panels}


def map_analysis(resp: dict) -> dict:
    """status 가 done 인 ② 응답을 저장할 모양으로 바꾼다."""
    speakers = []
    for sp in resp.get("speakers") or []:
        speakers.append({"label": to_label(sp["label"]), "ai_index": int(sp["index"]),
                         "sample_text": (sp.get("sample_text") or "")[:MAX_SAMPLE_TEXT]})
    if not speakers:
        raise AiFormatError("화자가 없어요")
    if len({s["label"] for s in speakers}) != len(speakers):
        raise AiFormatError("같은 화자가 두 번 나왔어요")

    candidates = []
    for sc in resp.get("scenes") or []:
        start, end = to_ms(sc["start"]), to_ms(sc["end"])
        if end < start:
            raise AiFormatError(f"장면 끝이 시작보다 빨라요: {sc['start']}~{sc['end']}")
        quotes = [q.get("text", "").strip() for q in (sc.get("quotes") or [])[:2] if q.get("text")]
        candidates.append({
            "rank": int(sc["rank"]), "start_ms": start, "end_ms": end,
            "title": (sc.get("title") or "")[:MAX_TITLE],
            "quote": "\n".join(f"“{q}”" for q in quotes),
            "rationale": sc.get("reason_short") or "",
            "observed_features": [str(c)[:20] for c in (sc.get("criteria") or [])][:MAX_FEATURES],
        })
    if not candidates:
        raise AiFormatError("장면 후보가 없어요")
    candidates.sort(key=lambda c: c["rank"])
    return {"model": str(resp.get("model") or "ai")[:50], "speakers": speakers, "candidates": candidates}
