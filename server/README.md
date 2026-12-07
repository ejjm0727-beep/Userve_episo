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
    mock/store.py      메모리 저장소 + 규칙 (STORE=mock)
    db/models.py       DB 테이블 정의 (19개, docs/erd.md 기준)
    db/session.py      DB 연결 (DATABASE_URL)
    db/store.py        MySQL 저장소 (STORE=db) — mock/store.py 와 같은 메서드·같은 규칙
  migrations/          Alembic 테이블 생성·변경 스크립트
  docs/                ERD, API 명세
  tests/               테스트 (test_*.py)
```

새 API를 만들 때: `app/api/routes/`에 파일을 만들고 → `app/api/router.py`에 등록하고 → `tests/`에 테스트를 추가합니다.

## 환경 변수
`.env.example`을 복사해 `.env`를 만들고 값을 채웁니다. `.env`는 커밋하지 않습니다.

## DB (MySQL 8)

처음 한 번만 (맥, Homebrew 기준):
```bash
brew services start mysql          # MySQL 켜기
mysql -u root -p                   # 접속 후 아래 SQL 실행
```
```sql
CREATE DATABASE episo CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'episo'@'localhost' IDENTIFIED BY '영문숫자비밀번호';
GRANT ALL PRIVILEGES ON episo.* TO 'episo'@'localhost';
FLUSH PRIVILEGES;
```
`.env` 의 `DATABASE_URL=mysql+pymysql://episo:영문숫자비밀번호@localhost:3306/episo`

테이블 만들기·확인:
```bash
alembic upgrade head               # 테이블 19개 + 기본 그림체 3종 생성
uvicorn app.main:app --reload      # http://127.0.0.1:8000/health/db → {"db":"ok"}
```

테이블 구조를 바꿀 때: `app/db/models.py` 수정 → `alembic revision --autogenerate -m "설명"` → 생성된 파일 확인 → `alembic upgrade head`.
모델만 고치고 마이그레이션을 안 만들면 `tests/test_db.py` 가 실패해서 알려 준다.

### API가 MySQL에 저장하게 하기 (STORE=db)

`.env` 에 두 줄을 추가하고 서버를 다시 켠다.
```
STORE=db
SECRET_KEY=아무거나-긴-무작위-문자열
```
- `STORE=mock`(기본) 이면 지금처럼 메모리 저장, `STORE=db` 이면 MySQL 저장 (서버를 껐다 켜도 남음)
- 처음 계정을 만들면 예시 친구·모임·회차가 DB에 함께 만들어진다 (`APP_ENV=local` 일 때만)
- 녹음·사진 파일은 `STORAGE_DIR`(기본 `server/data/files/`, 커밋 금지 폴더)에 저장된다. 원본 삭제·세션 폐기·7일 자동 삭제·탈퇴 때 파일도 같이 지운다
- DB를 처음 상태로 되돌리기: `alembic downgrade base && alembic upgrade head`

### 서버 주소 (백엔드와 AI 분리)

| 주소 | 무엇 | 누가 부르나 |
|---|---|---|
| `https://api.episo.net` | 백엔드 (이 폴더) | 앱 |
| `https://ai.episo.net` | AI 서버 (송도헌 PC) | 백엔드만. 요청마다 `X-Team-Key` |

`.env` 에 `AI_BASE_URL=https://ai.episo.net`, `AI_TEAM_KEY=<팀 키>` 를 넣는다. 팀 키는 AI 담당에게 개인적으로 받고, Gemini·OpenAI 키는 백엔드에 넣지 않는다.

### 실제 AI 로 분석하기 (AI_MODE=remote)

- 분석·화자 연결·웹툰·지우기까지 AI 서버와 연결된다 (`app/ai/`). 우리 쪽에서 지우면 AI 쪽도 지우고, AI 서버가 꺼져 있으면 30초마다 다시 시도한다.

- `AI_MODE=mock`(기본): AI 서버를 부르지 않고 예시 분석 결과를 바로 돌려준다 (테스트·CI).
- `AI_MODE=remote`: `POST /analyze` 하면 서버가 뒤에서 녹음을 AI 서버에 보내고, 몇 초마다 상태를 확인해 화자·장면 후보를 저장한다 (`app/ai/`). 서버를 껐다 켜도 분석 중이던 세션을 이어서 확인한다.
- 연결 확인: `python -m app.ai.check` (그림체 목록이 나오면 OK), `python -m app.ai.check 녹음.m4a 2` (실제 분석, 끝나면 AI 쪽 녹음을 지움. 마지막 숫자는 화자 수)

> MySQL에서 직접 SQL을 쓸 때 `groups`, `rank`, `key` 는 예약어라 백틱으로 감싼다: ``SELECT * FROM `groups`;``

## 지금 단계: 목업 API
- 명세: [`docs/api.md`](docs/api.md) · 데이터 구조: [`docs/erd.md`](docs/erd.md) · **앱 연동 안내(프론트용): [`docs/app-guide.md`](docs/app-guide.md)**
- 실제 폰에서 시험: `uvicorn app.main:app --host 0.0.0.0 --port 8000` 후 다른 터미널에서 `cloudflared tunnel --url http://localhost:8000` → 나온 `https://….trycloudflare.com` 을 앱의 `API_BASE_URL` 로 (시험이 끝나면 끄기)
- 서버를 켜고 http://127.0.0.1:8000/docs 에서 모든 API를 눌러 볼 수 있습니다.
- 데이터는 **메모리에만** 있고, 서버를 다시 켜면 처음 상태로 돌아갑니다.
- 처음 `POST /v1/auth/device` 로 계정을 만들면 앱 예시 화면과 같은 친구·모임·회차가 붙어 있습니다.
- 업로드한 녹음·사진은 메모리에 저장되고 서버를 끄면 사라집니다 (`STORE=db` 면 `STORAGE_DIR` 폴더에 저장).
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
1. ~~녹음·사진 파일 실제 저장~~ (완료: 서버 폴더, 클라우드 저장소는 추후 협의)
2. AI 모듈과 데이터 형식 약속 → 분석·장면 후보·웹툰 생성 실제 연결
3. 이메일·비밀번호 가입·로그인 (MVP 이후, `auth_identities.provider = password`)
