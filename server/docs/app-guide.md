# 앱 연동 안내 (프론트용)

앱 화면 순서대로 어떤 API 를 부르면 되는지 정리했다. 요청·응답의 전체 모양은 [api.md](api.md), 서버를 켜면 `/docs` 에서 직접 눌러 볼 수 있다.

> 앱은 **백엔드만** 부른다. AI 서버 주소와 팀 키(TEAM_KEY)는 앱에 넣지 않는다.

## 0. 서버 주소

주소는 `env.json` 의 `API_BASE_URL` 로 바꿔 끼운다.

| 어디서 시험하나 | `API_BASE_URL` |
|---|---|
| 개발자 Mac 의 크롬 (Flutter 웹) | `http://127.0.0.1:8000` |
| 안드로이드 에뮬레이터 | `http://10.0.2.2:8000` |
| iOS 시뮬레이터 | `http://127.0.0.1:8000` |
| **실제 폰 (추천)** | 서버 담당이 알려 주는 `https://….trycloudflare.com` (아래) |
| 배포 | `https://api.episo.net` (백엔드 운영 위치가 정해진 뒤) |

**실제 폰에서 시험할 때 (서버 담당이 하는 일)**
서버 PC 에서 서버와 터널을 켜면 `https://무작위-단어.trycloudflare.com` 주소가 나온다. 이 주소는 같은 와이파이가 아니어도, LTE 여도 되고, `https` 라서 안드로이드·iOS 의 http 예외 설정이 필요 없다. 터널을 껐다 켜면 주소가 바뀐다.

```
uvicorn app.main:app --host 0.0.0.0 --port 8000
cloudflared tunnel --url http://localhost:8000
```

- 이 주소는 링크를 아는 누구나 부를 수 있다. 시험이 끝나면 끈다.
- 앱을 **웹으로** 띄워 시험할 때도 개발 서버는 `localhost` 와 `….trycloudflare.com` 에서 오는 요청을 허용한다 (CORS). 휴대폰 앱은 CORS 와 상관없다.
- 에뮬레이터·시뮬레이터에서 `http` 로 시험하면 개발 중에만 http 예외 설정이 필요하다.

## 1. 첫 실행: 기기 계정과 토큰

로그인 화면은 없다 (MVP 는 기기 계정, 이메일·비밀번호 로그인은 MVP 이후).

1. 처음 켤 때 무작위 문자열(8~200자, 예: UUID)을 만들어 **`flutter_secure_storage`** 에 `device_id` 로 저장한다.
2. `POST /v1/auth/device` `{ "device_id": "…" }` → `{ "access_token", "user_id", "is_new" }`
3. `access_token` 도 보안 저장소에 둔다. 이후 **모든 요청**에 `Authorization: Bearer <access_token>`.
4. 토큰은 만료되지 않는다. 그래도 `401 UNAUTHORIZED` 가 오면 같은 `device_id` 로 2번을 다시 부르면 **같은 계정**의 새 토큰이 온다.

`is_new: true` 면 약관 → 프로필 화면으로, `false` 면 `GET /v1/me` 의 `profile_completed` 를 보고 홈으로 보낸다.

## 2. 약관 동의 (가입)

녹음 동의와 프로필 사진 AI 참고 동의를 **여기서** 받는다. 녹음할 때 따로 묻지 않는다.

1. `GET /v1/me/agreements` → 항목 7개. 화면에 `label`(이름)과 `description`(작은 설명)을 그대로 쓰면 된다.

   | key | 이름 | 필수 |
   |---|---|---|
   | `terms` | 서비스이용약관 | ✅ |
   | `privacy` | 개인정보 수집·이용 | ✅ |
   | `recording_ai` | 대화 녹음 및 AI 분석 | ✅ |
   | `photo_ai` | 프로필 사진 AI 참고 (그림 AI(OpenAI)로 전송) | ✅ |
   | `camera` | 카메라 | |
   | `photo` | 사진 | |
   | `notification` | 알림 | |

2. 동의 버튼을 누르면 `PUT /v1/me/agreements`
   ```json
   { "version": "2026-12", "items": { "terms": true, "privacy": true, "recording_ai": true,
     "photo_ai": true, "camera": false, "photo": true, "notification": true } }
   ```
   → 응답의 `all_required_agreed` 가 `true` 면 다음 화면.
3. 보낸 항목만 바뀐다. 설정 화면에서 철회할 때는 그 항목만 `false` 로 보낸다.
   - `recording_ai` 철회: 녹음 중이면 409 (녹음이 끝난 뒤 가능). 녹음 전 세션은 폐기된다.
   - `photo_ai` 철회: 올려 둔 프로필 사진도 지워진다.

> `version` 값(`"2026-12"`)은 약관 문서가 바뀔 때마다 팀에서 정해 올린다 [추후 협의].
> 앱 설정의 "카메라·사진·알림" 동의는 서버 기록일 뿐이고, 휴대폰의 실제 권한 팝업은 따로 뜬다. 처음 쓸 때 권한이 왜 필요한지 한 줄 안내를 띄우면 좋다.

## 3. 프로필 만들기

1. 이름: `PUT /v1/me/profile` `{ "display_name": "정하은" }` (1~12자)
2. 사진: `PUT /v1/me/photo` multipart `file`
   - **JPG·PNG·WEBP, 10MB 이하.** 아이폰 사진은 HEIC 일 수 있으니 `image_picker` 에서 `imageQuality`·`maxWidth` 를 지정해 JPEG 로 받는다.
   - `ai_reference_consent` 는 **보내지 않는다** (약관의 `photo_ai` 로 판단).
   - 응답 `{ "photo_url": "/v1/users/…/photo?v=…" }`
3. `GET /v1/me` 의 `profile_completed` 가 `true` 면 프로필 완료 (이름과 사진 모두 있을 때).

**사진 보여 주기**: 내 정보·친구·모임 멤버 응답의 `photo_url` 은 경로다. `API_BASE_URL + photo_url` 로 받고 **토큰 헤더를 붙인다**. 본인·친구·같은 모임 멤버만 받을 수 있다 (아니면 404).

```dart
CachedNetworkImage(
  imageUrl: '$baseUrl$photoUrl',
  httpHeaders: {'Authorization': 'Bearer $token'},
  cacheKey: photoUrl, // ?v= 가 바뀌면 새 사진
)
```
`photo_url` 이 `null` 이면 사진 없음 → 이니셜 아바타.

## 4. 홈 · 친구 · 모임

| 화면 | API |
|---|---|
| 홈 (내 모임) | `GET /v1/groups` |
| 친구 찾기 | `GET /v1/users/search?handle=@…` (정확히 일치할 때만) |
| 친구 요청 | `POST /v1/friend-requests` `{ "user_id" }`, 받은 요청 `GET /v1/friend-requests?direction=incoming`, 수락 `POST /v1/friend-requests/{id}/accept` |
| 친구 목록 | `GET /v1/friends` |
| 새 모임 | `POST /v1/groups` `{ "name", "invitee_ids": [친구 user_id …] }` — **나 포함 최대 4명**, 친구만 초대 가능 |
| 모임 상세 | `GET /v1/groups/{id}` |
| 받은 모임 초대 | `GET /v1/group-invites`, 수락 `POST /v1/group-invites/{group_id}/accept` |
| 모임 나가기 | `DELETE /v1/groups/{id}/members/me` (녹음 중이면 409) |

### QR 초대 (친구가 아니어도 참여)

| 단계 | API |
|---|---|
| QR 띄우기 | `POST /v1/groups/{id}/invite-code` → `{ "code", "join_url", "expires_at" }`. **QR 에는 `join_url`(`episo://join?group=…&code=…`)을 그대로 넣는다.** 10분 유효, 새로 받으면 예전 코드는 바로 만료 |
| QR 스캔 후 미리 보기 | `GET /v1/invites/{code}` → 모임 이름, 인원, 이미 멤버인지 |
| 참여 | `POST /v1/invites/{code}/join` → 모임 상세. 404 = 만료·없는 코드, 409 `GROUP_FULL` = 4명 가득 |

## 5. 녹음

1. 녹음 참여자 선택 → `POST /v1/groups/{id}/sessions`
   ```json
   { "participant_ids": ["(나를 뺀) 모임 멤버 user_id …"], "creator_consent": false }
   ```
   - 참여자 목록에는 **그 모임 멤버만** 보여 준다 (서버도 모임 멤버만 받는다).
   - 모두 가입 때 `recording_ai` 에 동의했으면 바로 `status: "ready"`.
   - `waiting_consent` 면 가입 동의가 없는 사람이 있다는 뜻 (예전 계정). 그 사람은 `GET /v1/me/consent-requests` → `POST /v1/sessions/{id}/consent` `{ "agree": true }` 로 따로 동의한다.
2. 시간 정하기: `PATCH /v1/sessions/{id}` `{ "duration_limit_sec": 300 }` (30~3600초, 화면의 5분·10분)
3. 시작: `POST /v1/sessions/{id}/start` → `recording`. 전원 동의 전이면 409 `CONSENT_INCOMPLETE`.
4. 끝나면 파일 올리기: `PUT /v1/sessions/{id}/recording` multipart `file`, `duration_ms`(선택)
   - **m4a(AAC) 로 녹음해서 올린다.** `record` 패키지 기본값(AAC 128kbps)이면 된다. mp3·wav 등도 받는다.
   - **90MB 이하** (Cloudflare 무료 요금제 상한 대비). 1시간 녹음이 약 58MB 라 실제로 걸릴 일은 거의 없다. 넘으면 413.
   - `MultipartFile.fromPath` 로 파일을 통째로 메모리에 올리지 않고 보낸다. 실패하면 다시 시도 안내.
   - 마이크 권한: 안드로이드 `RECORD_AUDIO`, iOS `NSMicrophoneUsageDescription`.
   - 웹(크롬)에서는 m4a 가 아닌 형식으로 녹음될 수 있어 녹음 시험은 폰·에뮬레이터에서.
5. 다시 녹음: `POST /v1/sessions/{id}/discard` (원본도 지워짐)

## 6. 분석 → 목소리 연결 → 장면 고르기

| 단계 | API | 앱이 할 일 |
|---|---|---|
| 분석 시작 | `POST /v1/sessions/{id}/analyze` → `202` | "분석 중" 화면 |
| 기다리기 | `GET /v1/sessions/{id}` **2~3초마다** | `analyzed` → 다음 화면 / `failed` → `analysis_error` 문구 + 다시 시도(`POST /analyze`) |
| 목소리 연결 | `GET /v1/sessions/{id}/speakers` → 화자 A~D 와 예시 대사 | |
| 샘플 듣기 | `GET /v1/sessions/{id}/speakers/{A~D}/sample` → wav | 토큰 헤더 필요. 원본이 지워졌으면 404, AI 서버가 꺼져 있으면 503 |
| 연결 저장 | `PUT /v1/sessions/{id}/speakers` `{ "assignments": { "A": user_id, "B": user_id } }` | 모든 화자에 서로 다른 참여자 |
| 장면 후보 | `GET /v1/sessions/{id}/candidates` | 후보 3~4개. `quote`(대사 2줄), `rationale`(추천 근거), `observed_features`(웃음·박수 같은 **관찰된 특징**), 시작·끝 ms |

- 10분 녹음 기준 분석은 약 1~2분 걸린다.
- 추천 근거(`rationale`)는 **AI 의 추정**이다 (`rationale_kind: "estimate"`). 화면에 "AI 추천" 정도로 구분해 주면 좋다.
- 감정·취한 정도 같은 판단 값은 서버가 주지 않는다.

## 7. 웹툰

| 단계 | API | 앱이 할 일 |
|---|---|---|
| 그림체 | `GET /v1/comic-styles` → 3종 (`key`: `retro-anime`, `kitsch-doodle`, `3d-anime`) | 미리보기 그림은 앱 에셋 |
| 생성 시작 | `POST /v1/sessions/{id}/episodes` `{ "candidate_id", "style_key" }` → `202`, 회차 `id` | "생성 중" 화면 |
| 기다리기 | `GET /v1/episodes/{id}` **3초마다** | `ready` → 완성 화면 / `failed` → `error` 문구 + 다시 만들기 |
| 그림 | 회차의 `image_url`(4컷 완성) · `panels[].image_url`(컷 하나) | `API_BASE_URL + image_url` + 토큰 헤더. 모임 멤버만 |
| 대사·인물 고치기 | `PATCH /v1/episodes/{id}/panels/{1~4}` `{ "dialogue": "…", "speaker_user_id": "…" }` | 대사 **40자 이하**, 인물은 이 대화의 화자로 연결된 사람만. 1초 안팎에 그림의 글자가 바뀌고 `image_url` 의 `v` 가 바뀜 |
| 다시 만들기 | `POST /v1/episodes/{id}/retry` | 실패했거나 저장 전인 회차 |
| 저장 | `POST /v1/episodes/{id}/save` → 회차 번호 | 저장 완료 화면 |
| 삭제 | `DELETE /v1/episodes/{id}` | 그림 파일도 지워짐 |

- 웹툰 생성은 약 30~50초.
- 같은 장면을 그리는 중에 다시 요청하면 409 (AI 서버는 장면 하나에 웹툰 하나).
- `sample_image: true` 면 그림 AI 를 못 써서 샘플 그림으로 대신 그린 것 → "다시 만들기" 를 권할 수 있다.

## 8. 보관함

| 화면 | API |
|---|---|
| 아카이브 (모임별 만화책) | `GET /v1/archive?q=검색어` |
| 차례 (저장된 회차) | `GET /v1/groups/{id}/episodes` |
| 웹툰 보기 | `GET /v1/episodes/{id}` + 그림 주소 |

## 9. 오류 처리

모든 오류는 같은 모양이다. `message` 는 사용자에게 그대로 보여 줘도 되는 한국어 문장이다.

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "JPG·PNG·WEBP 이미지만 올릴 수 있어요." } }
```

| HTTP | `code` | 언제 | 앱이 할 일 |
|---|---|---|---|
| 400 | `VALIDATION_ERROR` | 형식·값이 틀림 (사진 형식, 이름 길이, 녹음 시간 범위 등) | `message` 표시 |
| 401 | `UNAUTHORIZED` | 토큰 없음·틀림 | 같은 `device_id` 로 토큰 다시 받고 한 번 재시도 |
| 403 | `FORBIDDEN` | 내 것이 아님 | `message` 표시 |
| 404 | `NOT_FOUND` | 없음, 또는 볼 권한이 없음 (사진·그림) | `message` 표시 |
| 409 | `INVALID_STATE` | 지금 상태에서 안 되는 동작 (예: 녹음 중 나가기) | `message` 표시 |
| 409 | `CONSENT_INCOMPLETE` | 전원 동의 전 녹음 시작 | 동의 대기 화면 |
| 409 | `PHOTO_AI_CONSENT_REQUIRED` | `photo_ai` 동의 없이 사진 올림 | 약관 동의 화면으로 |
| 409 | `GROUP_FULL` | 모임 4명 가득 | `message` 표시 |
| 413 | `FILE_TOO_LARGE` | 사진 10MB·녹음 90MB 초과 | `message` 표시 |
| 503 | `AI_UNAVAILABLE` | AI 서버가 꺼져 있음 (샘플·대사 수정) | "잠시 뒤 다시" 안내 |

## 10. 개발용 기능

`APP_ENV=local` 일 때만 있다 (배포 서버에는 없음).

- 데모 계정과 모임이 미리 들어 있다 (친구 소연·민지·지훈, 모임 "망원동 삼총사" 등).
- `POST /v1/dev/sessions/{id}/simulate-consents`: 다른 참여자 동의를 한 번에 처리 (혼자 시험할 때).
- `POST /v1/dev/groups/{id}/simulate-invite-accepts`: 모임 초대 수락 처리.
- 서버가 `AI_MODE=mock` 이면 분석·웹툰이 바로 예시 결과로 끝난다 (그림 주소는 `null`). 실제 AI 로 시험하려면 서버 담당에게 `AI_MODE=remote` 로 켜 달라고 한다.
