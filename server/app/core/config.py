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


@lru_cache
def get_settings() -> Settings:
    return Settings()
