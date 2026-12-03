# episo API 명세 초안

> 상태: **초안 v0.2** (2026-11-25 MVP 결정 반영) · 작성: 서버(이영현) · 기준: `app/flutter-init` 화면 흐름 + [ERD 초안](./erd.md)
> 확정 전 문서다. 프론트(민용·정호)와 맞추면서 고친다. `[추후 협의]` 표시는 팀이 정할 항목이다.

## 0. 공통 규칙

| 항목 | 규칙 |
|---|---|
| 주소 | 앱이 부르는 백엔드: `https://api.episo.net/v1/...` · AI 서버: `https://ai.episo.net` (백엔드만 부름, 앱은 직접 부르지 않음). 백엔드를 어느 PC에서 돌릴지는 [추후 협의] |
| 형식 | 요청·응답 모두 JSON. 파일 업로드만 `multipart/form-data` |
| 인증 | `Authorization: Bearer <access_token>` (발급: §1). 인증이 필요 없는 API는 `/health`, `POST /v1/auth/device`뿐 |
| ID | 모든 ID는 UUID 문자열. 그림체만 문자열 키(`retro-anime`) |
| 시각 | ISO 8601, UTC (`2026-11-25T06:30:00Z`). "6월 14일", "오늘" 같은 표시는 **앱이 만든다** |
| 녹음 위치 | 밀리초 정수 (`start_ms: 198000` = 03:18) |
| 목록 | `{"items": [...]}` 형태. 페이지 나누기는 필요해질 때 추가 |
| 오래 걸리는 작업 | 분석·웹툰 생성은 `202 Accepted`를 즉시 돌려주고, 앱이 상태 API를 **2~3초 간격으로 조회**한다 (실시간 알림 방식 [추후 협의]) |

### 오류 형식
```json
{ "error": { "code": "CONSENT_INCOMPLETE", "message": "참여자 전원이 동의해야 녹음을 시작할 수 있어요." } }
```

| HTTP | code 예시 | 의미 |
|---|---|---|
| 400 | `VALIDATION_ERROR` | 입력값 오류 |
| 401 | `UNAUTHORIZED` | 토큰 없음·만료 |
| 403 | `FORBIDDEN` | 모임 멤버·세션 참여자가 아님 |
| 404 | `NOT_FOUND` | 없거나 삭제됨 |
| 409 | `CONSENT_INCOMPLETE`, `INVALID_STATE` | 순서가 맞지 않는 요청 (예: 동의 전 녹음 시작) |
| 413 | `FILE_TOO_LARGE` | 업로드 용량 초과 |

---

## 1. 계정 · 프로필
> 결정: 로그인은 **이메일·비밀번호**. 다만 MVP는 지금 화면(프로필 만들기)으로 하므로 **기기 계정**으로 운영한다. MVP 이후 `POST /v1/auth/signup`, `POST /v1/auth/login`이 추가되고 나머지 API는 그대로 쓴다.

| 메서드 | 경로 | 화면 | 설명 |
|---|---|---|---|
| POST | `/v1/auth/device` | 스플래시 | 기기 ID로 계정 발급 또는 재로그인 → 토큰 |
| GET | `/v1/me` | 스플래시·설정 | 내 정보. `profile_completed=false`면 프로필 만들기로 |
| PUT | `/v1/me/profile` | 프로필 만들기 | 이름(최대 12자) 저장, 처음이면 `handle` 자동 생성 |
| PUT | `/v1/me/photo` | 프로필 만들기 | 사진 업로드 (JPG·PNG·WEBP, 10MB 이하). **가입 약관 `photo_ai` 동의 필요** (§12). 새로 올리면 예전 사진 파일은 지운다 |
| GET | `/v1/users/{id}/photo` | 친구·모임·프로필 | 사진 파일 받기. **본인·친구·같은 모임 멤버만** (아니면 404). `photo_url`이 이 주소다 |
| DELETE | `/v1/me/photo` | 설정 (추가 예정) | 사진 삭제 (AI 참고 동의 철회는 `PUT /v1/me/agreements`에 `photo_ai: false`) |
| PATCH | `/v1/me` | 설정 | 이름 변경, 알림 켜기·끄기 |
| DELETE | `/v1/me` | 설정 (추가 예정) | 탈퇴. 사진·녹음 원본 삭제, 회차의 내 정보 익명 처리 (세부 [추후 협의]) |

```http
POST /v1/auth/device
{ "device_id": "앱이 처음 실행될 때 만든 무작위 값" }
→ 200 { "access_token": "...", "user_id": "…", "is_new": true }
```

```http
GET /v1/me
→ 200 {
  "id": "…", "display_name": "정하은", "handle": "@haeun.ep",
  "photo_url": "/v1/users/…/photo?v=3f9a1c2e", "profile_completed": true,
  "notifications_enabled": true
}
```

```http
PUT /v1/me/photo   (multipart)
  file=<이미지>
→ 200 { "photo_url": "…", "ai_reference_consented_at": "2026-11-25T06:30:00Z" }
→ 409 PHOTO_AI_CONSENT_REQUIRED  (가입 약관 photo_ai 동의 전)
→ 400 VALIDATION_ERROR  (JPG·PNG·WEBP가 아닌 경우)
→ 413 FILE_TOO_LARGE    (10MB 초과)
```
- `photo_url`은 서버 주소 뒤에 붙이는 경로다. 받을 때도 로그인 토큰(`Authorization`)을 붙인다. 사진을 바꾸면 `v` 값이 바뀌므로 앱은 주소가 같으면 캐시를 써도 된다.

## 2. 친구

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/v1/users/search?handle=@jun.oh` | 핸들로 사용자 찾기 (정확히 일치할 때만, 전체 목록 노출 안 함) |
| GET | `/v1/friends` | 친구 목록 (내가 붙인 별명 포함) |
| GET | `/v1/friend-requests?direction=incoming\|outgoing` | 받은·보낸 요청 |
| POST | `/v1/friend-requests` | 요청 보내기 `{ "user_id": "…" }` |
| POST | `/v1/friend-requests/{id}/accept` | 수락 |
| POST | `/v1/friend-requests/{id}/decline` | 거절 |
| DELETE | `/v1/friends/{user_id}` | 친구 삭제 |
| PUT | `/v1/friends/{user_id}/nickname` | 별명 `{ "nickname": "소연이" }` (빈 값이면 별명 제거) |

```json
GET /v1/friends →
{ "items": [
  { "user_id": "…", "display_name": "박소연", "handle": "@soyeon.zip",
    "nickname": null, "photo_url": "…" }
] }
```
> 화면의 친구별 배경색(`Color(0xFFFFF9C7)`)과 이니셜은 서버가 주지 않고 앱이 `user_id`로 정한다.

## 3. 모임

| 메서드 | 경로 | 화면 | 설명 |
|---|---|---|---|
| GET | `/v1/groups` | 홈·모임 목록 | 내가 참여한 모임 |
| POST | `/v1/groups` | 새 모임 만들기 | `{ "name", "invitee_ids": [...] }`. 친구만 초대 가능. 같은 멤버 구성의 모임이 있으면 `duplicate_of`를 함께 돌려줌 |
| GET | `/v1/groups/{id}` | 모임 | 모임 정보 + 멤버(초대 상태 포함) + 최근 활동 |
| PATCH | `/v1/groups/{id}` | 모임 (추가 예정) | 이름, 표지 문구 수정 |
| POST | `/v1/groups/{id}/invites` | 모임 | 멤버 추가 초대 `{ "user_ids": [...] }` |
| GET | `/v1/group-invites` | 초대 받기 (추가 예정) | 받은 모임 초대 |
| POST | `/v1/group-invites/{group_id}/accept` · `/decline` | 초대 받기 | 수락·거절 |
| DELETE | `/v1/groups/{id}/members/me` | 모임 (탈퇴 버튼 추가 예정) | 모임 탈퇴 = 녹음 동의 철회. 녹음 중이면 409 |

```json
GET /v1/groups →
{ "items": [
  { "id": "…", "name": "망원동 삼총사", "member_count": 3, "cover_index": 0,
    "headline": ["비만 오면", "더 신나는 사람들"],
    "has_activity": true, "latest_episode_no": 3 }
] }
```

```json
GET /v1/groups/{id} →
{ "id": "…", "name": "망원동 삼총사", "headline": ["비만 오면", "더 신나는 사람들"],
  "members": [
    { "user_id": "…", "display_name": "박소연", "status": "joined" },
    { "user_id": "…", "display_name": "오서준", "status": "invited" }
  ],
  "recent": {
    "session": { "id": "…", "status": "analyzed", "duration_ms": 72000,
                 "participant_count": 3, "started_at": "…" },
    "episode": { "id": "…", "episode_no": 3, "created_at": "…" }
  } }
```

## 4. 녹음 세션 · 동의 (핵심 규칙)

### 상태 흐름
```
waiting_consent ──(전원 동의)──▶ ready ──start──▶ recording ──업로드──▶ uploaded
      │                                                          │
      └──(누구든 거절·철회)──▶ discarded ◀──다시 녹음── ─────────┘
uploaded ──analyze──▶ analyzing ──▶ analyzed   (실패 시 failed → 재시도 가능)
```

**녹음 동의는 회원가입 때 받는다 (팀 결정, 2026-12-02).** 가입 약관의 `recording_ai`(대화 녹음 및 AI 분석, 필수)에 동의해 둔 참여자는 세션을 만들 때 바로 `agreed`로 들어가고, 전원이 그렇다면 세션이 처음부터 `ready`다. `recording_ai` 동의 기록이 없는 참여자만 `pending`으로 남아 아래 세션별 동의를 거친다 (동의 기록이 없는 기존 계정 대비).

**서버가 반드시 지키는 규칙**
1. 참여자 **전원**의 `consent_status`가 `agreed`가 아니면 `start`와 녹음 업로드를 **409 `CONSENT_INCOMPLETE`**로 거절한다.
2. 동의는 **본인만** 할 수 있다. 세션을 만든 사람이 다른 사람의 동의를 대신 처리할 수 없다.
3. **녹음 중에는 철회할 수 없다** (409). 녹음 전·후에 철회하면 세션을 `discarded`로 바꾸고 원본이 있으면 삭제한다.
   - **모임 탈퇴 = 동의 철회**: 탈퇴하면 그 모임에서 참여한 세션을 모두 철회 처리하고 원본을 삭제한다. 녹음 중에는 탈퇴할 수 없다 (409).
   - 이미 저장된 회차의 처리는 [추후 협의].
   - **`recording_ai` 철회 = 동의 철회**: `PUT /v1/me/agreements`로 `recording_ai: false`를 보내면 녹음 전(`waiting_consent`·`ready`) 세션의 동의를 철회하고 폐기한다. 녹음 중인 세션이 있으면 409로 거절한다.
4. 녹음 원본은 **분석이 끝난 뒤 7일 안에 자동 삭제**한다. 세션 응답의 `recording.delete_after`에 삭제 예정 시각이 있다. 원본이 지워져도 장면 후보·회차 만들기는 계속할 수 있고, 화자 음성 샘플만 들을 수 없다.
5. 감정·취한 정도·심리 상태를 판단하는 값은 **어떤 API도 돌려주지 않는다**.

| 메서드 | 경로 | 화면 | 설명 |
|---|---|---|---|
| POST | `/v1/groups/{id}/sessions` | 참여자 선택 | `{ "participant_ids": [...] }` → 전원이 가입 때 `recording_ai`에 동의했으면 `ready`, 아니면 `waiting_consent`. 만든 사람도 참여자다. `"creator_consent": true`는 가입 동의 기록이 없을 때만 쓰는 예비 경로 |
| GET | `/v1/sessions/{id}` | 녹음 동의 | 참여자별 동의 상태 (앱이 주기적으로 조회) |
| GET | `/v1/me/consent-requests` | 동의 요청 받기 (추가 예정) | 내가 응답해야 할 동의 요청 |
| POST | `/v1/sessions/{id}/consent` | 동의 요청 받기 | 본인 동의·거절 `{ "agree": true }` |
| POST | `/v1/sessions/{id}/consent/withdraw` | 녹음 확인 등 (추가 예정) | 본인 동의 철회 (녹음 중 불가) |
| PATCH | `/v1/sessions/{id}` | 녹음 시간 | `{ "duration_limit_sec": 300 }` |
| POST | `/v1/sessions/{id}/start` | 녹음 | 녹음 시작 기록. 전원 동의가 아니면 409 |
| PUT | `/v1/sessions/{id}/recording` | 녹음 마치기 | 녹음 파일 업로드 (multipart `file`, **m4a(AAC) 권장**, mp3·wav·aac·ogg·flac·webm도 받음, 90MB 이하(Cloudflare 100MB 상한 대비, 1시간 m4a ≈ 58MB), 넘으면 413) → `uploaded`. 서버 비공개 저장소에 저장 |
| DELETE | `/v1/sessions/{id}/recording` | 녹음 확인 (추가 예정) | **원본 삭제** (파일까지 바로 지움). 참여자 누구나 요청 가능. AI 서버 쪽 원본도 지운다 (아래 "AI 서버 쪽 지우기") |
| POST | `/v1/sessions/{id}/discard` | 녹음 확인 "다시 녹음" | 세션 폐기 + 원본 삭제 |
| POST | `/v1/sessions/{id}/analyze` | 녹음 확인 → 분석 중 | `202` 분석 시작. AI 연결 시 `analyzing`을 바로 돌려주고 서버가 뒤에서 AI 서버에 녹음을 보내 분석한다 (10분 녹음 약 1~2분). `failed` 세션도 다시 부를 수 있다 |

```json
GET /v1/sessions/{id} →
{ "id": "…", "group_id": "…", "status": "waiting_consent", "duration_limit_sec": null,
  "participants": [
    { "user_id": "…(나)", "display_name": "정하은", "consent_status": "agreed" },
    { "user_id": "…", "display_name": "박소연", "consent_status": "pending" },
    { "user_id": "…", "display_name": "김민지", "consent_status": "agreed" }
  ],
  "all_agreed": false, "analysis_error": null }
```
- `analysis_error`: `status`가 `failed`일 때 앱에 보여 줄 문구 (예: "AI 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요."). AI 내부 오류 내용은 넣지 않는다.

### AI 서버 쪽 지우기 (AI_MODE=remote)

우리 쪽에서 지우면 AI 서버(`ai.episo.net`)에 보낸 것도 지운다. AI 서버가 꺼져 있거나 처리 중이면 표시만 남기고 30초마다(`AI_SWEEP_INTERVAL_SEC`) 다시 시도한다.

| 우리 쪽 일 | AI 서버 |
|---|---|
| 원본 삭제 요청, 7일 보관 기간 지남, 계정 탈퇴 | 원본만 지움 (화자·장면 후보·웹툰은 남음, 웹툰 만들기 계속 가능) |
| 세션 폐기(다시 녹음), 동의 철회·거절, 분석 전 원본 삭제 | 녹음과 결과 모두 지움 |
| 사진 AI 참고 동의 철회, 사진 삭제·변경, 계정 탈퇴 | 그 사람이 화자로 연결된 녹음에 이름·사진을 다시 보냄 (사진이 없으면 AI 쪽 사진도 지워짐, 탈퇴하면 이름은 "탈퇴한 사용자") |

이미 저장한 회차의 그림은 백엔드에 복사돼 있어서 AI 쪽을 지워도 남는다 (회차를 지우면 같이 지움).

## 5. 분석 결과 · 목소리 연결 · 장면 후보

| 메서드 | 경로 | 화면 | 설명 |
|---|---|---|---|
| GET | `/v1/sessions/{id}` | 분석 중 | **2~3초마다** 조회. `analyzed`면 다음 화면, `failed`면 `analysis_error`를 보여 주고 다시 시도(`POST /analyze`) |
| GET | `/v1/sessions/{id}/speakers` | 목소리 연결 | 화자 A~D, 예시 대사, 현재 연결된 사람 |
| GET | `/v1/sessions/{id}/speakers/{label}/sample` | 목소리 연결 ▶ | 화자별 짧은 음성 샘플(wav 4~10초, AI 서버에서 받아 전달). **세션 참여자만** 들을 수 있다. 원본이 지워졌으면 404, AI 서버가 꺼져 있으면 503 `AI_UNAVAILABLE` |
| PUT | `/v1/sessions/{id}/speakers` | 목소리 연결 | 연결 저장. 모든 화자에 서로 다른 참여자를 지정해야 함. AI 연결 시 서버가 뒤에서 화자마다 **이름과 프로필 사진**(가입 약관 `photo_ai` 동의자만)을 AI 서버에 보낸다 (웹툰 인물 참고용). 바뀐 화자만 다시 보낸다 |
| GET | `/v1/sessions/{id}/candidates` | 장면 고르기 | 장면 후보 (시간 구간 + 추천 근거) |

```json
GET /v1/sessions/{id}/speakers →
{ "items": [
  { "label": "A", "sample_text": "비 온다, 우산 있는 사람?", "user_id": null },
  { "label": "B", "sample_text": "내 우산에 다 들어와!", "user_id": null }
] }

PUT /v1/sessions/{id}/speakers
{ "assignments": { "A": "<user_id>", "B": "<user_id>", "C": "<user_id>" } }
→ 200 · 400 (참여자가 아닌 사람 / 같은 사람 중복 / 빠진 화자)
```

```json
GET /v1/sessions/{id}/candidates →
{ "items": [
  { "id": "…", "rank": 1, "start_ms": 198000, "end_ms": 242000,
    "title": "비 오는 날의 우산 작전",
    "quote": "“분명 셋이 들어갈 수 있다며?”\n“마음만은 가능했지.”",
    "rationale": "서로 젖으면서도 웃음을 멈추지 못한 순간이라 추천했어요.",
    "rationale_kind": "estimate",
    "observed_features": ["웃음", "박수"] }
] }
```
> `rationale_kind: "estimate"`는 이 근거가 **모델의 추정**임을 뜻한다. 앱에서 "AI 추천" 같은 표시로 구분할 수 있다.
> `observed_features`는 그 구간에서 **관찰된 특징** 이름(웃음·박수·감탄사·음높이·발화 속도)이다. 감정·취한 정도 같은 판단 값이 아니다.
> AI 연결 시 후보는 3~4개 (AI 서버 기준). `quote`는 AI가 고른 대사 앞 2줄.

## 6. 그림체 · 웹툰 생성 · 수정

| 메서드 | 경로 | 화면 | 설명 |
|---|---|---|---|
| GET | `/v1/comic-styles` | 그림체 고르기 | 그림체 목록 (데이터로 관리) |
| POST | `/v1/sessions/{id}/episodes` | 그림체 고르기 → 생성 중 | `{ "candidate_id", "style_key" }` → `202` + 회차. AI 연결 시 `generating`으로 시작하고 서버가 뒤에서 AI에 그리기를 요청한다 (약 30~50초). 같은 장면이 그리는 중이면 409 |
| GET | `/v1/episodes/{id}` | 생성 중·완성된 웹툰·웹툰 보기 | 상태와 4컷. 생성 중에는 **3초마다** 조회 → `ready`면 완성 화면, `failed`면 `error` 문구 + 다시 만들기 |
| GET | `/v1/episodes/{id}/image` | 완성된 웹툰·웹툰 보기 | 2×2 완성 그림 PNG (번호·말풍선·이름표 포함). **모임 멤버만**, 로그인 토큰 필요 |
| GET | `/v1/episodes/{id}/panels/{order}/image` | 패널 수정 | 컷 하나 그림 PNG. 모임 멤버만 |
| POST | `/v1/episodes/{id}/retry` | AI 오류 화면 | 다시 만들기. 실패한 회차, 또는 AI 회차는 저장 전(`ready`)이면 다시 그리기 (사람·사진을 바꾼 뒤 등) |
| PATCH | `/v1/episodes/{id}/panels/{order}` | 패널 수정 | `{ "dialogue", "speaker_user_id" }` (order = 1~4). AI 회차는 대사 **40자 이하**, 인물은 이 대화의 화자로 연결된 사람만. 그림은 다시 그리지 않고 글자만 바꿔 1초 안팎에 반영 (그림 주소의 `v`가 바뀜). AI 서버가 꺼져 있으면 503 `AI_UNAVAILABLE` |
| POST | `/v1/episodes/{id}/save` | 완성된 웹툰 → 저장 완료 | 확정 저장. 이때 모임 회차 번호가 붙는다 |
| PATCH | `/v1/episodes/{id}` | (추가 예정) | 제목, 공개 범위 `visibility` 변경 (기본 `group`) |
| DELETE | `/v1/episodes/{id}` | 웹툰 보기 🗑 | 회차 삭제 (번호는 재사용 안 함) |

회차 상태: `generating → ready(생성 완료, 저장 전) → saved` · 실패 시 `failed`

- AI 그림은 완성되는 즉시 백엔드 저장소로 복사한다 (AI 서버는 집 PC라 꺼질 수 있음). 저장(`save`)과 그 뒤 보기는 AI 서버가 꺼져 있어도 된다.
- AI 서버는 장면 하나에 웹툰 하나만 들고 있다. 같은 장면으로 새 회차를 만들면, 예전 회차의 그림은 그대로 남지만 **대사 수정은 새 회차만** 된다 (예전 회차는 409).
- 회차를 지우면 그림 파일도 지운다.

```json
GET /v1/episodes/{id} →
{ "id": "…", "group_id": "…", "status": "ready", "episode_no": null,
  "title": "비 오는 날의 우산 작전", "style_key": "retro-anime",
  "visibility": "group", "created_at": "…",
  "image_url": "/v1/episodes/…/image?v=3f9a1c2e", "sample_image": false, "error": null,
  "panels": [
    { "order": 1, "speaker_user_id": "…", "speaker_name": "민지",
      "dialogue": "비 온다! 우산 있는 사람?", "image_url": "/v1/episodes/…/panels/1/image?v=3f9a1c2e",
      "edited_by_user": false },
    { "order": 2, "speaker_user_id": "…", "speaker_name": "소연",
      "dialogue": "내 우산에 셋 다 들어와!", "image_url": "/v1/episodes/…/panels/2/image?v=3f9a1c2e",
      "edited_by_user": false }
  ] }
```
- `image_url`은 서버 주소 뒤에 붙이는 경로다. 받을 때 로그인 토큰(`Authorization`)을 붙인다. `null`이면 아직 그림이 없다 (생성 중, 또는 AI_MODE=mock의 예시 회차).
- `sample_image: true`면 그림 AI를 못 써서 AI 서버가 샘플 그림으로 대신 그렸다는 뜻이다. 앱에서 안내하거나 다시 만들기를 권할 수 있다.
- `error`: `failed`일 때 앱에 보여 줄 문구.

## 7. 아카이브 (만화책 · 차례)

| 메서드 | 경로 | 화면 | 설명 |
|---|---|---|---|
| GET | `/v1/archive?q=검색어` | 아카이브 | 모임별 만화책 목록 (모임 이름 검색) |
| GET | `/v1/groups/{id}/episodes` | 차례 | 저장된 회차 목록 (최신순) |

```json
GET /v1/groups/{id}/episodes →
{ "items": [
  { "id": "…", "episode_no": 3, "title": "우산 하나, 마음은 셋",
    "style_key": "retro-anime", "created_at": "2026-06-14T11:00:00Z",
    "thumbnail_url": "…" }
] }
```

---

## 8. 화면 → API 순서 요약

```
스플래시      POST /auth/device → GET /me
프로필 만들기  PUT /me/profile, PUT /me/photo
홈            GET /groups
친구          GET /friends, GET /friend-requests, GET /users/search, POST /friend-requests
새 모임       POST /groups
모임          GET /groups/{id}
참여자 선택    POST /groups/{id}/sessions
녹음 동의      GET /sessions/{id} (반복 조회)   ← 다른 참여자: GET /me/consent-requests, POST /sessions/{id}/consent
녹음 시간      PATCH /sessions/{id}
녹음          POST /sessions/{id}/start → PUT /sessions/{id}/recording
녹음 확인      POST /sessions/{id}/analyze  (또는 POST /discard)
분석 중        GET /sessions/{id} (반복 조회)
목소리 연결    GET /speakers, GET /speakers/{label}/sample, PUT /speakers
장면 고르기    GET /candidates
그림체 고르기  GET /comic-styles → POST /sessions/{id}/episodes
생성 중        GET /episodes/{id} (반복 조회)
완성·패널 수정 PATCH /episodes/{id}/panels/{order}
저장 완료      POST /episodes/{id}/save
아카이브·차례  GET /archive, GET /groups/{id}/episodes, GET /episodes/{id}, DELETE /episodes/{id}
설정          PATCH /me, DELETE /me/photo, DELETE /me
```

## 9. 구현 순서 (서버)
1. **목업 API**: 위 응답 형식 그대로 `data.dart`와 같은 예시 데이터를 돌려준다 → 프론트 연결 테스트용
2. 녹음 세션·동의 규칙(§4)을 테스트와 함께 구현
3. 파일 업로드·삭제 (녹음 원본, 프로필 사진) — 완료. 1안: 서버 폴더(`STORAGE_DIR`) 저장, 클라우드 저장소는 [추후 협의]
4. DB 연결 (1안 MySQL 8)
5. AI 모듈 연결 (도헌) → 분석·장면 후보·웹툰 생성을 실제 결과로 교체

## 10. MVP 범위와 남은 결정

**MVP = 지금 앱 화면으로 할 수 있는 기능** (결정 내용은 ERD 문서 §5 참고)
- 포함: 프로필(기기 계정), 친구, 모임, 녹음 동의·녹음, 분석·목소리 연결, 장면 후보, 4컷 생성·수정, 저장·아카이브
- 서버만 반영: 모임 멤버 자동 공유, 원본 7일 자동 삭제, 녹음 중 철회 불가, 모임 탈퇴 = 철회, 화자 4명
- MVP 이후: 이메일·비밀번호 가입, 가입 시 동의, 초대 링크(앱 설치·방 참여), 놀이·정산·막차

**[추후 협의]**
- 모임 탈퇴 시 이미 저장된 회차 처리
- 비밀번호 찾기 포함 여부
- 실시간 알림: 주기 조회로 충분한지 (MVP는 주기 조회)
- 업로드 용량·녹음 최대 길이, 음성 파일 형식 (프론트 녹음 패키지와 함께 결정)

## 11. QR 초대 코드 (2026-12-02 추가)
> 앱의 'QR 초대'·'QR로 모임 참여' 화면용. 코드는 **10분** 유효, 같은 모임에서 새로 발급하면 이전 코드는 바로 못 쓴다. **모임은 최대 4명**(참여 + 초대 중).
> QR 내용은 앱이 쓰던 형식 그대로 `episo://join?group=<모임 id>&code=<코드>` — 응답의 `join_url` 을 그대로 QR로 그리면 된다.

| 메서드 | 경로 | 화면 | 설명 |
|---|---|---|---|
| POST | `/v1/groups/{id}/invite-code` | 모임 초대(QR) | 코드 발급. 모임 멤버만. `201` |
| GET | `/v1/invites/{code}` | QR 스캔 직후 | 어떤 모임인지 미리 보기. 만료·없는 코드면 404 |
| POST | `/v1/invites/{code}/join` | QR 스캔 → 참여 | 모임 참여. 친구가 아니어도 됨. 이미 멤버면 그대로 200. 꽉 찼으면 409 `GROUP_FULL` |

```json
POST /v1/groups/{id}/invite-code →
{ "code": "K7Q2MXRA", "group_id": "…",
  "join_url": "episo://join?group=…&code=K7Q2MXRA",
  "expires_at": "2026-12-02T07:10:00Z" }

GET /v1/invites/K7Q2MXRA →
{ "group": { "id": "…", "name": "망원동 삼총사", "member_count": 3 },
  "expires_at": "2026-12-02T07:10:00Z", "already_member": false }
```
- 코드는 대문자·숫자 8자리(헷갈리는 0/O, 1/I 없음). 소문자로 보내도 된다.
- 모임 만들기(`POST /v1/groups`)와 친구 초대(`POST /v1/groups/{id}/invites`)도 4명을 넘으면 거절한다.

## 12. 가입 약관 동의 (2026-12-02 추가)
> 앱의 '약관동의' 화면용. 서버에 **언제, 어떤 버전에 동의했는지, 언제 철회했는지**를 남긴다.

| 키 | 앱 표시 | 필수 |
|---|---|---|
| `terms` | 서비스이용약관 | ✅ |
| `privacy` | 개인정보 수집·이용 | ✅ |
| `recording_ai` | 대화 녹음 및 AI 분석 | ✅ |
| `photo_ai` | 프로필 사진 AI 참고 — 웹툰 캐릭터를 그릴 때 얼굴 참고 이미지로 사용 (그림 AI(OpenAI)로 전송) | ✅ |
| `camera` | 카메라 | 선택 |
| `photo` | 사진 | 선택 |
| `notification` | 알림 | 선택 |

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/v1/me/agreements` | 내 동의 상태 (`all_required_agreed` 로 필수 4개 완료 여부). 항목마다 앱에 보일 `label`·`description`이 온다 |
| PUT | `/v1/me/agreements` | 동의·철회 기록. **보낸 항목만** 바뀐다. `false` = 철회 |

```json
PUT /v1/me/agreements
{ "version": "2026-12", "items": { "terms": true, "privacy": true, "recording_ai": true, "photo_ai": true, "camera": false } }
→ { "version": "2026-12", "all_required_agreed": true,
    "items": [ { "key": "terms", "label": "서비스이용약관", "description": "", "required": true, "agreed": true, "agreed_at": "…" }, … ] }
```
- 앱에서 선택 항목(카메라·사진·알림)을 나중에 켜거나 끌 때도 같은 API에 그 항목만 보내면 된다.
- 프로필 사진 AI 참고 동의는 `photo_ai`로 받는다 (팀 결정, 2026-12-02). 동의가 없으면 `PUT /v1/me/photo`가 409 `PHOTO_AI_CONSENT_REQUIRED`. `photo_ai`를 철회하면 올려 둔 사진도 지운다.
- 녹음 동의는 이 가입 동의(`recording_ai`)로 받는다 (§4). `recording_ai`를 철회하면 녹음 전 세션은 폐기되고, 녹음 중에는 철회할 수 없다 (409).

