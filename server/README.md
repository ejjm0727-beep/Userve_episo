# server (FastAPI)

## 실행

```bash
cd server
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

브라우저에서 http://127.0.0.1:8000/health → `{"status":"ok"}` 이 나오면 정상입니다.
API 문서는 http://127.0.0.1:8000/docs 에서 볼 수 있습니다.

## 환경 변수
`.env.example`을 복사해 `.env`를 만들고 값을 채웁니다. `.env`는 커밋하지 않습니다.

## 예정 구성
- API: 모임·동의, 녹음 업로드, 분석 작업 상태, 장면 후보, 웹툰, 히스토리
- AI 처리: 전처리 → STT → 화자 구분 → 음향 특징 → 장면 선정 → 웹툰 생성 (작업 큐로 비동기 처리)
