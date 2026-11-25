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
    api/deps.py        공통 의존성 (저장소, 로그인 사용자)
    api/routes/        기능별 API (v1_account, v1_social, v1_sessions, v1_episodes)
    core/errors.py     오류 형식 {"error": {"code", "message"}}
    mock/seed.py       목업 예시 데이터 (앱 data.dart 와 같은 내용)
    mock/store.py      목업 저장소 + 규칙 (동의, 상태 흐름)
  docs/                ERD, API 명세
  tests/               테스트 (test_*.py)
```

새 API를 만들 때: `app/api/routes/`에 파일을 만들고 → `app/api/router.py`에 등록하고 → `tests/`에 테스트를 추가합니다.

## 환경 변수
`.env.example`을 복사해 `.env`를 만들고 값을 채웁니다. `.env`는 커밋하지 않습니다.

## 지금 단계: 목업 API
- 명세: [`docs/api.md`](docs/api.md) · 데이터 구조: [`docs/erd.md`](docs/erd.md)
- 서버를 켜고 http://127.0.0.1:8000/docs 에서 모든 API를 눌러 볼 수 있습니다.
- 데이터는 **메모리에만** 있고, 서버를 다시 켜면 처음 상태로 돌아갑니다.
- 처음 `POST /v1/auth/device` 로 계정을 만들면 앱 예시 화면과 같은 친구·모임·회차가 붙어 있습니다.
- 업로드한 녹음·사진은 **내용을 저장하지 않고** 크기·형식만 확인합니다.
- 분석·웹툰 생성은 실제 AI 대신 예시 결과를 바로 돌려줍니다.
- MVP 결정 반영: 회차는 모임 멤버에게 자동 공유, 녹음 원본은 분석 후 7일 안에 자동 삭제(`RECORDING_RETENTION_DAYS`), 녹음 중 철회·모임 탈퇴 불가, 모임 탈퇴 = 동의 철회, 화자 최대 4명.
- `APP_ENV=local` 일 때만 데모용 API가 열립니다:
  - `POST /v1/dev/sessions/{id}/simulate-consents` 다른 참여자 동의 시뮬레이션 (앱의 "동의 받기" 데모 버튼 대용)
  - `POST /v1/dev/groups/{id}/simulate-invite-accepts` 모임 초대 수락 시뮬레이션

### 빠르게 써 보기 (/docs 에서)
1. `POST /v1/auth/device` → `{"device_id": "my-test-device-01"}` → `access_token` 복사
2. 오른쪽 위 **Authorize** → 토큰 붙여 넣기
3. `GET /v1/groups` → 모임 목록 확인

## 예정 작업
1. DB 연결 (PostgreSQL, 1안·검토 중) → `mock/store.py` 와 같은 메서드를 가진 DB 저장소로 교체
2. 녹음·사진 파일 실제 저장 (비공개 저장소, 삭제 경로 포함)
3. AI 모듈과 데이터 형식 약속 → 분석·장면 후보·웹툰 생성 실제 연결
4. 로그인 방식 확정 후 인증 교체 ([추후 협의])
