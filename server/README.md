# server (FastAPI)

담당: 이영현 · 브랜치: `server/작업내용`

## 실행

```bash
cd server
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload
```

- http://127.0.0.1:8000/health → `{"status":"ok","env":"local"}`
- http://127.0.0.1:8000/docs → API 문서

## 테스트

```bash
pytest
```
PR을 올리면 GitHub Actions(`server-ci`)가 같은 테스트를 자동으로 실행합니다.

## 폴더 구조

```
server/
  app/
    main.py            앱 생성, 라우터 등록
    core/config.py     설정값 (.env 읽기)
    api/router.py      모든 라우터 모음
    api/routes/        기능별 API (예: health.py, upload.py)
  tests/               테스트 (test_*.py)
```

새 API를 만들 때: `app/api/routes/`에 파일을 만들고 → `app/api/router.py`에 등록하고 → `tests/`에 테스트를 추가합니다.

## 환경 변수
`.env.example`을 복사해 `.env`를 만들고 값을 채웁니다. `.env`는 커밋하지 않습니다.

## 예정 작업
1. DB 연결 기반 (PostgreSQL, 1안·검토 중)
2. 녹음 업로드·저장 API
3. AI 모듈과의 데이터 형식 약속 → 분석 상태·후보 조회 API (가짜 결과로 먼저)
4. 모임·동의 API (첫 흐름 확정 후)
