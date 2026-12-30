from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    frontend_origin: str = "http://localhost:5173"
    max_upload_mb: int = 100
    upload_dir: Path = Path("./runtime/uploads")
    output_dir: Path = Path("./runtime/outputs")
    gemini_api_key: str = ""
    app_password: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_max_retries: int = 3

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    return settings
