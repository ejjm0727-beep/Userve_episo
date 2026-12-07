"""서버 설정값. 값은 server/.env 파일이나 환경 변수에서 읽습니다."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    database_url: str = "mysql+pymysql://episo:password@localhost:3306/episo"
    # 녹음 원본은 분석이 끝난 뒤 이 기간 안에 자동 삭제한다 (MVP 결정: 7일)
    recording_retention_days: int = 7
    # 보관 기간이 지난 원본을 찾는 주기 (초). 0이면 자동 삭제 작업을 켜지 않는다 (테스트용)
    purge_interval_sec: int = 3600
    # 저장소: mock = 메모리(서버를 끄면 사라짐), db = MySQL(DATABASE_URL). db 는 먼저 `alembic upgrade head`
    store: str = "mock"
    # 로그인 토큰 서명 키. 배포 환경에서는 반드시 긴 무작위 값으로 바꾼다 (.env, 커밋 금지)
    secret_key: str = "dev-only-change-me"
    # 녹음·사진 파일을 둘 폴더 (STORE=db 일 때). server/data/ 는 .gitignore 되어 있다. STORE=mock 이면 메모리에 둔다
    storage_dir: str = "data/files"
    # AI 서버 (송도헌 PC, Cloudflare 터널). 앱이 부르는 백엔드는 api.episo.net, AI 는 ai.episo.net 으로 나눈다.
    # 앱은 AI 서버를 직접 부르지 않는다 (앱 → 백엔드 → AI). 팀 키는 .env 에만 (커밋 금지)
    ai_base_url: str = "https://ai.episo.net"
    ai_team_key: str = ""
    # mock = AI 서버를 부르지 않고 예시 분석 결과 (기본, 테스트·CI), remote = 실제 AI 서버 호출
    ai_mode: str = "mock"
    # AI 쪽 지우기(원본 삭제·폐기·탈퇴)와 사진 회수를 다시 시도하는 간격. 0 이면 끔
    ai_sweep_interval_sec: int = 30
    # 앱을 웹(브라우저)으로 띄울 때 서버를 부를 수 있는 주소 (쉼표로 여러 개). 휴대폰 앱은 필요 없다.
    # 개발(local/test)에서는 localhost 와 Cloudflare 임시 주소(https://….trycloudflare.com)를 자동 허용한다.
    cors_origins: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
