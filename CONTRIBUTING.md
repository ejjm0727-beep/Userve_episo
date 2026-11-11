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
