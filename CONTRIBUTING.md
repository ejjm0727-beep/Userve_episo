# 협업 가이드

## 1. main 규칙
- **`main`에는 아무도 직접 push하지 않습니다.**
- 모든 변경은 **브랜치 → PR → 리뷰 → 머지** 순서로만 `main`에 들어갑니다.
- `main`은 항상 실행되는 상태로 유지합니다.

## 2. 담당과 브랜치

브랜치 이름은 `영역/작업내용` 형식입니다. 영어 소문자와 `-`만 씁니다.

| 영역 | 담당 | 작업 폴더 | 브랜치 예시 |
|---|---|---|---|
| 프론트(앱 화면·기능) | 이민용, 김정호 | `app/` (`app/lib/ui/` 제외) | `app/consent-screen`, `app/recording` |
| UI(공통 디자인) | 윤지수 | `app/lib/ui/`, Figma | `ui/theme`, `ui/common-button` |
| 서버 | 이영현 | `server/` | `server/upload-api`, `server/auth` |
| AI | 송도헌 | `ai/` | `ai/stt-pipeline`, `ai/scene-select` |

- **작업 하나 = 브랜치 하나.** 머지가 끝난 브랜치는 지웁니다.
- **내 영역 폴더만 수정합니다.** 다른 영역의 파일을 고쳐야 하면 담당자에게 요청하거나 PR에서 함께 확인합니다.
- UI와 프론트: UI 담당이 색상·글꼴·공통 부품을 `app/lib/ui/`에 먼저 올리고, 프론트는 그것을 가져다 화면을 만듭니다. 새 공통 부품이 필요하면 UI 담당에게 요청합니다.
- 서버와 AI: AI 로직은 `ai/`에만 두고, 서버는 그 기능을 불러다 씁니다.

## 3. 작업 순서
```bash
git switch main
git pull                              # 최신 main 받기
git switch -c app/consent-screen      # 새 브랜치 만들기
# ... 작업 ...
git add .
git commit -m "동의 안내 화면 추가"
git push -u origin app/consent-screen # 내 브랜치 올리기
```
그다음 GitHub에서 **Pull request**를 만들고, **팀원 1명 이상**이 확인한 뒤 머지합니다.
리뷰는 같은 영역 담당끼리 먼저 봐 주고, 영역이 겹치는 변경이면 관련 담당자도 함께 봅니다.

## 4. 충돌 줄이는 방법
- 작업은 작게 나눠 1~2일 안에 PR을 올립니다.
- 시작 전에 GitHub **Issues**에 작업과 담당자를 적어, 같은 화면·같은 API를 두 사람이 동시에 맡지 않게 합니다.
- 충돌이 나면 내 브랜치에서 `git pull origin main`으로 최신 main을 받아 해결한 뒤 다시 push합니다. 어려우면 혼자 고치지 말고 팀에 공유합니다.

## 5. 절대 올리지 않는 것
녹음 파일, API 키, `.env`, 연락처·계좌 등 개인정보가 담긴 문서. (`.gitignore`에 등록되어 있지만, 커밋 전에 한 번 더 확인합니다.)

## 6. 프론트(Flutter) 작업 규칙

### 처음 한 번: 이미 만든 Flutter 프로젝트를 레포에 올리기 (한 사람만)
프론트에서 이미 만들어 둔 프로젝트를 `app/` 폴더에 넣어 올립니다. **두 사람이 각자 올리면 충돌하므로 한 명만** 올리고, 다른 한 명은 머지 후 그걸 받아서 이어 작업합니다.

```bash
git clone https://github.com/ejjm0727-beep/Userve_episo.git
cd Userve_episo
git switch -c app/flutter-init
# 내 Flutter 프로젝트 폴더의 내용물을 app/ 안으로 복사
#  - app/pubspec.yaml 위치가 되도록 (app/내프로젝트/pubspec.yaml 이 아님)
#  - 복사하지 말 것: .git/, build/, .dart_tool/, .idea/ (자동 생성 폴더)
cd app && flutter pub get && flutter run   # 실행 확인
cd .. && git add app && git commit -m "Flutter 프로젝트 추가" && git push -u origin app/flutter-init
```
그다음 PR을 올립니다. PR을 올리면 GitHub에서 `flutter analyze`와 `flutter test`가 자동으로 실행되니, 실패 표시(빨간 X)가 없는지 확인합니다.

### 폴더 구조 (권장)
```
app/lib/
  main.dart
  ui/                 공통 디자인: 색상·글꼴·공통 부품 (UI 담당 윤지수)
  features/           화면·기능별 폴더 (프론트)
    meeting/          모임 생성·초대
    consent/          동의 안내
    recording/        녹음·놀이 진행
    candidates/       장면 후보 목록·선택
    webtoon/          웹툰 생성·확인
    history/          히스토리
  data/               서버 연결: API 주소, 요청 코드, 가짜 데이터(mock)
```
- **화면 하나는 한 사람이 맡습니다.** 이민용·김정호 님은 `features/` 아래 폴더 단위로 나눠 작업하면 같은 파일을 건드릴 일이 줄어듭니다.
- 화면에서 색·글꼴·버튼을 직접 만들지 말고 `ui/`의 공통 값을 씁니다.
- 서버가 준비되기 전에는 `data/`의 가짜 데이터로 화면을 띄우고, 서버 API가 나오면 그 부분만 실제 요청으로 바꿉니다.
- `pubspec.yaml`에 패키지를 추가할 때는 PR 설명에 적어 주세요. 두 사람이 동시에 추가하면 이 파일에서 충돌이 잘 납니다.
- 이미 만든 프로젝트의 구조가 다르면 억지로 옮기지 말고, 팀에서 정한 뒤 별도 PR로 정리합니다.
