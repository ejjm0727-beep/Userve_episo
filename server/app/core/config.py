"""서버 설정값. 값은 server/.env 파일이나 환경 변수에서 읽습니다."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    database_url: str = "postgresql://user:password@localhost:5432/episo"


@lru_cache
def get_settings() -> Settings:
    return Settings()
