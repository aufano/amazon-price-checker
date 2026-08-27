from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    database_path: str = "./data/prices.db"
    check_interval_seconds: int = 3600
    host: str = "0.0.0.0"
    port: int = 8002


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
    return settings
