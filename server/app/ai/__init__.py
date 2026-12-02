"""AI 서버(송도헌, ai.episo.net) 연결.

앱 → 백엔드 → AI 서버. 앱은 AI 서버를 직접 부르지 않고, 팀 키도 백엔드에만 있다.
AI 서버 API: AI 담당 API.md v0.5 (2026-11-29)

- client.py  : AI 서버 HTTP 호출
- mapping.py : AI 응답 → 우리 DB 형식 (시각 "mm:ss" → ms, "화자 A" → "A" 등)
- runner.py  : 분석을 뒤에서 진행 (올리기 → 상태 확인 → 저장)
"""
