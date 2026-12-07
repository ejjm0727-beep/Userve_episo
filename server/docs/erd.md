# episo 데이터 구조 (ERD) 초안

> 상태: **초안 v0.2** (2026-11-25 MVP 결정 반영) · 작성: 서버(이영현) · 기준: `app/flutter-init` 브랜치의 프론트 화면(2026-11-25)
> DB는 **MySQL 8**(1안, 2026-11-25 변경)이다. 테이블 정의는 `server/app/db/models.py`, 생성 스크립트는 `server/migrations/`. 표에는 테이블 19개가 있다 (12/02: `group_invite_codes`, `user_agreements` 추가).

## 1. 설계 원칙 → 테이블 반영

| 프로젝트 원칙 | 반영 위치 |
|---|---|
| 참여자 **전원 동의 전에는 녹음 시작 금지** | `session_participants.consent_status`가 전원 `agreed`일 때만 `recording_sessions.status`를 `recording`으로 바꿀 수 있음 (서버 규칙) |
| 동의 철회·원본 삭제 경로 | `session_participants.withdrawn_at`, `recordings.deleted_at`, `profile_photos.deleted_at`. MVP: **모임 탈퇴 = 동의 철회**, 녹음 중에는 철회 불가 |
| 녹음 원본 최소 보관 | `recordings.delete_after` = 분석 완료 + 7일. 지나면 자동 삭제 |
| 감정·취한 정도·심리 상태를 판단하지 않음 | 해당 컬럼을 **두지 않음**. 음량·웃음 등은 `segment_observations`에 **관찰값**으로만 저장 |
| 모델 해석은 '추정'으로 구분 | `scene_candidates.rationale`(추천 근거)은 모델 추정임을 `source`, `model_version`으로 표시 |
| AI는 추천만, 선택·수정은 사용자 | 후보(`scene_candidates`)와 결과(`episodes`, `panels`)를 분리, 사용자 수정 여부 `panels.edited_by_user` |
| 후보에 원본 시간 구간과 근거 | `scene_candidates.start_ms`, `end_ms`, `rationale` |
| 웹툰 공개 범위 | `episodes.visibility` 기본값 `group` (모임 멤버 자동 공유, MVP 결정). 모임 밖 공개는 사용자가 켤 때만 → **CLAUDE.md 문구 수정 필요** |
| 프로필 사진은 AI 참고용으로만 | `profile_photos.ai_reference_consented_at`, 철회·삭제 시각 |

## 2. 다이어그램

### 2-1. 한눈에 보기

```mermaid
flowchart LR
  subgraph A[계정]
    users[users<br/>사용자]
    auth[auth_identities<br/>로그인 수단]
    photo[profile_photos<br/>프로필 사진·동의]
  end
  subgraph B[친구·모임]
    fr[friendships<br/>친구 요청·수락]
    nick[friend_nicknames<br/>별명]
    groups[groups<br/>모임 = 만화책]
    gm[group_members<br/>초대·참여]
  end
  subgraph C[녹음·분석]
    sess[recording_sessions<br/>대화 기록 1회]
    sp[session_participants<br/>참여자별 동의]
    rec[recordings<br/>원본 파일]
    spk[speakers<br/>화자 A~D ↔ 사람]
    seg[transcript_segments<br/>발화 구간]
    obs[segment_observations<br/>관찰된 특징만]
  end
  subgraph D[장면·웹툰]
    cand[scene_candidates<br/>장면 후보·시간·근거]
    cstyle[comic_styles<br/>그림체 정의]
    ep[episodes<br/>회차]
    pan[panels<br/>4컷]
  end
  users --> auth
  users --> photo
  users --> fr
  users --> nick
  users --> gm
  groups --> gm
  groups --> sess
  sess --> sp
  users --> sp
  sess --> rec
  sess --> spk
  sess --> seg
  seg --> obs
  sess --> cand
  groups --> ep
  cand -. 사용자가 선택 .-> ep
  cstyle --> ep
  ep --> pan
```

### 2-2. 컬럼까지 보기

```mermaid
erDiagram
    users ||--o{ auth_identities : "로그인 수단"
    users ||--o{ profile_photos : "프로필 사진"
    users ||--o{ friendships : "요청 보냄"
    users ||--o{ friendships : "요청 받음"
    users ||--o{ friend_nicknames : "별명 지정"
    users ||--o{ group_members : "참여"
    groups ||--o{ group_members : "멤버"
    groups ||--o{ recording_sessions : "대화 기록"
    groups ||--o{ episodes : "회차"
    recording_sessions ||--o{ session_participants : "참여자·동의"
    users ||--o{ session_participants : ""
    recording_sessions ||--o| recordings : "원본 파일"
    recording_sessions ||--o{ speakers : "화자 A~D"
    users |o--o{ speakers : "사용자가 연결"
    recording_sessions ||--o{ transcript_segments : "발화 구간"
    transcript_segments ||--o{ segment_observations : "관찰된 특징"
    recording_sessions ||--o{ scene_candidates : "장면 후보"
    scene_candidates |o--o| episodes : "선택된 장면"
    comic_styles ||--o{ episodes : "그림체"
    episodes ||--|{ panels : "4컷"
    users |o--o{ panels : "말하는 사람"

    users {
        uuid id PK
        string display_name "이름 또는 닉네임 (최대 12자)"
        string handle UK "@soyeon.zip"
        bool notifications_enabled
        datetime created_at
        datetime deleted_at "탈퇴"
    }
    auth_identities {
        uuid id PK
        uuid user_id FK
        string provider "device | kakao | google | apple (미정)"
        string provider_subject
        datetime created_at
    }
    profile_photos {
        uuid id PK
        uuid user_id FK
        string storage_key "비공개 저장소 경로"
        datetime ai_reference_consented_at
        datetime withdrawn_at
        datetime deleted_at
    }
    friendships {
        uuid id PK
        uuid requester_id FK
        uuid addressee_id FK
        string status "pending | accepted | declined | removed"
        datetime created_at
        datetime responded_at
    }
    friend_nicknames {
        uuid owner_id PK
        uuid friend_id PK
        string nickname
    }
    groups {
        uuid id PK
        string name "망원동 삼총사"
        string headline_1
        string headline_2
        int cover_index
        uuid created_by FK
        datetime created_at
    }
    group_members {
        uuid group_id PK
        uuid user_id PK
        string role "owner | member"
        string status "invited | joined | declined | left"
        datetime invited_at
        datetime joined_at
    }
    recording_sessions {
        uuid id PK
        uuid group_id FK
        uuid created_by FK
        int duration_limit_sec
        string status "waiting_consent | ready | recording | uploaded | analyzing | analyzed | failed | discarded"
        datetime started_at
        datetime ended_at
        string ai_recording_id "AI 서버 쪽 녹음 id"
        string analysis_error "분석 실패 시 앱 문구"
        string ai_cleanup "AI 쪽에서 지울 것: audio | all (지우면 비움)"
    }
    session_participants {
        uuid session_id PK
        uuid user_id PK
        string consent_status "pending | agreed | declined | withdrawn"
        datetime consented_at
        datetime withdrawn_at
    }
    recordings {
        uuid id PK
        uuid session_id FK
        string storage_key
        int duration_ms
        datetime uploaded_at
        datetime delete_after "분석 완료 + 7일"
        datetime deleted_at "원본 삭제"
    }
    speakers {
        uuid id PK
        uuid session_id FK
        string label "A | B | C | D"
        uuid user_id FK "사용자가 지정, 비어 있을 수 있음"
        string sample_text "목소리 연결 화면의 예시 대사"
        int ai_index "AI 서버의 화자 번호"
        datetime ai_synced_at "연결한 사람을 AI 서버에 보낸 시각"
    }
    transcript_segments {
        uuid id PK
        uuid session_id FK
        string speaker_label
        int start_ms
        int end_ms
        string text
    }
    segment_observations {
        uuid id PK
        uuid segment_id FK
        string feature "volume | laughter | overlap ..."
        float value
    }
    scene_candidates {
        uuid id PK
        uuid session_id FK
        int rank
        int start_ms
        int end_ms
        string title
        string quote
        string rationale "추천 근거 (모델 추정)"
        string observed_features "관찰된 특징 이름 JSON (웃음·박수 등)"
        string ai_webtoon_episode_id "AI 서버의 이 장면 웹툰이 지금 어느 회차 것인지"
        string source "ai"
        string model_version
    }
    comic_styles {
        string key PK "retro-anime | kitsch-doodle | 3d-anime"
        string name
        string description
        string image
        bool active
    }
    episodes {
        uuid id PK
        uuid group_id FK
        uuid session_id FK
        uuid scene_candidate_id FK
        int episode_no "모임별 1화, 2화 ..."
        string title
        string style_key FK
        string status "generating | ready | saved | failed"
        string visibility "group(기본) | private | public"
        uuid created_by FK
        datetime created_at
        datetime saved_at
        datetime deleted_at
        string image_key "2×2 완성 그림 파일 (AI 그림 복사본)"
        bool image_sample "AI 가 샘플 그림으로 대신했는지"
        string generation_error "생성 실패 시 앱 문구"
        int ai_rank "AI 서버의 장면 번호"
        datetime ai_requested_at
    }
    panels {
        uuid id PK
        uuid episode_id FK
        int panel_order "1~4"
        uuid speaker_user_id FK "말하는 사람"
        string dialogue "말풍선 대사"
        string scene_desc
        string image_key "컷 그림 파일 (AI 그림 복사본)"
        bool edited_by_user
    }
```

## 3. 테이블 설명

### 계정
- **users**: 프로필 만들기 화면(사진, 이름)과 설정 화면(알림, 이름 변경)에 대응한다. `handle`은 친구 검색에 쓴다(`@soyeon.zip`).
- **auth_identities**: 로그인 방식이 아직 정해지지 않아서 분리했다. 처음에는 `provider = device`(기기 기반 익명 계정)로 쓰고, 나중에 카카오 같은 수단을 **같은 사용자에 추가로 연결**할 수 있다. **[추후 협의]**
- **profile_photos**: 얼굴 사진이라 따로 관리한다. 사진 사용 동의 시각, 철회 시각, 삭제 시각을 남긴다.

### 친구·모임
- **friendships**: 친구 요청과 수락. 한 쌍당 한 줄만 둔다.
- **friend_nicknames**: 내가 친구에게 붙인 별명. 상대에게는 보이지 않는다.
- **groups**: 모임이자 "우리의 만화책" 표지. `headline_1`과 `headline_2`는 표지의 두 줄 문구(예: "비만 오면 / 더 신나는 사람들")다.
- **group_members**: 초대와 수락 상태를 함께 둔다.

### 녹음·분석
- **recording_sessions**: "새로운 대화 기록하기" 1회. 상태는 이 순서로 흐른다.
  `waiting_consent → ready → recording → uploaded → analyzing → analyzed`
  - 실패하면 `failed`, 다시 녹음하거나 폐기하면 `discarded`가 된다.
  - **`ready`는 참여자 전원이 `agreed`일 때만** 될 수 있다.
- **session_participants**: 참여자별 동의 상태. 녹음 중에는 철회할 수 없다. 모임을 탈퇴하면 그 모임에서 참여한 세션의 동의가 `withdrawn`이 되고, 원본을 지우고, 저장 전 세션은 폐기한다.
- **recordings**: 원본 음성 파일의 위치만 저장한다. 파일 자체는 비공개 저장소에 둔다. 분석이 끝나면 `delete_after`(7일 뒤)를 적고, 그 시각이 지나면 주기 작업이 파일을 지우고 `deleted_at`을 남긴다. 원본이 지워져도 장면 후보·회차는 남는다.
- **speakers**: AI가 나눈 화자 A~D를 사용자가 실제 사람과 연결한다(목소리 연결 화면).
- **transcript_segments**: 누가 언제 무슨 말을 했는지. 장면 후보의 시간 구간이 이 구간들을 가리킨다.
- **segment_observations**: 음량, 웃음, 말 겹침처럼 **관찰된 특징만** 저장한다. 감정, 취기, 심리 상태 같은 판단 값은 저장하지 않는다.

### 장면·웹툰
- **scene_candidates**: "장면 고르기" 화면의 카드다. 화면의 `03:18–04:02`가 `start_ms`/`end_ms`, "~라서 추천했어요"가 `rationale`에 해당한다.
- **comic_styles**: 그림체 정의(데이터). 코드에 박지 않고 행으로 관리해서, 그림체를 추가할 때 코드를 바꾸지 않아도 된다.
- **episodes**: 모임별 회차다. 상태는 `generating → ready(저장 전) → saved`이고, 실패하면 `failed`다. `episode_no`는 저장할 때 붙고, 모임 안에서 1화, 2화…로 이어진다. 삭제는 `deleted_at`으로 처리하고, 번호는 다시 쓰지 않는다.
- **panels**: 4컷 각각이다. "패널 수정" 화면에서 대사와 인물을 바꾸면 `edited_by_user = true`가 된다.

### 초대 · 약관 동의 (2026-12-02 추가)
- **group_invite_codes**: QR 초대 코드. `code`(8자리, 기본키), `group_id`, `created_by`, `created_at`, `expires_at`(발급 + 10분), `revoked_at`(새 코드 발급 시). 모임은 최대 4명.
- **user_agreements**: 가입 약관 동의. (`user_id`, `item`) 기본키, `version`, `agreed`, `agreed_at`, `withdrawn_at`. 항목: `terms`·`privacy`·`recording_ai`·`photo_ai`(필수), `camera`·`photo`·`notification`(선택). `photo_ai` 동의 시각이 `profile_photos.ai_reference_consented_at`에 들어간다. 철회해도 행을 남긴다.

## 4. 화면 ↔ 테이블

| 화면 | 주로 쓰는 테이블 |
|---|---|
| 프로필 만들기 · 설정 | users, profile_photos, auth_identities |
| 친구 | users, friendships, friend_nicknames |
| 홈 · 모임 목록 · 새 모임 · 모임 | groups, group_members, recording_sessions, episodes |
| 참여자 선택 · 녹음 동의 · 녹음 시간 | recording_sessions, session_participants |
| 녹음 · 녹음 확인 | recording_sessions, recordings |
| 분석 중 · 목소리 연결 | transcript_segments, speakers |
| 장면 고르기 | scene_candidates |
| 그림체 고르기 | comic_styles |
| 생성 중 · 완성된 웹툰 · 패널 수정 · 저장 완료 | episodes, panels |
| 아카이브 · 차례 · 웹툰 보기(삭제) | groups, episodes, panels |

## 5. 결정 사항 (2026-11-25)

**MVP 범위 = 지금 앱에 있는 화면으로 할 수 있는 기능만.** 새 화면이 필요한 것은 MVP 이후로 미룬다.

| 항목 | 결정 | MVP에서 | MVP 이후 |
|---|---|---|---|
| 로그인 | 이메일·비밀번호 | 화면이 없어 **기기 계정(`provider = device`)**으로 운영 | `provider = password` 행 추가 (비밀번호는 해시로만 저장) |
| 회차 공개 범위 | 모임 멤버에게 자동 공유 | `visibility` 기본값 `group` | 모임 밖 공개는 사용자가 켤 때만 |
| 동의 철회 | 녹음 중 불가, 모임 탈퇴 = 철회 | 반영 (탈퇴 API. 화면의 탈퇴 버튼은 아직 없음) | 탈퇴 버튼·안내 문구 |
| 원본 보관 | 분석 후 7일 안에 자동 삭제 | 반영 (`delete_after`) | 작업 큐(1안 Celery) 예약 작업으로 이전 |
| 화자 수 | 최대 4명 | 반영 | — |
| 동의·알림 | 회원가입 때 동의, 초대 링크로 앱 설치·방 참여 | 지금 화면(녹음 동의) + 데모 버튼 유지 | 가입 동의 기록, 초대 링크 테이블 추가, 세션별 동의 요청 제거 |
| 놀이·정산·막차 | 프로토타입 이후 | 없음 | 별도 테이블 묶음 (정산 계좌번호는 정산 종료 후 삭제) |

### 아직 정하지 않은 것 [추후 협의]
1. 모임 탈퇴 시 이미 저장된 회차 처리 (그대로 / 탈퇴한 사람 이름 가리기)
2. 비밀번호 찾기 포함 여부 (넣으면 이메일 발송 서비스 필요)
3. 앱 배포 방식 (스토어 / TestFlight·APK) → 초대 링크 설정이 달라짐
4. CLAUDE.md 원칙 문구 수정 (공유 범위, 동의 시점)
