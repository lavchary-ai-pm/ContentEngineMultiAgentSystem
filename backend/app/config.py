import os
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    database_url: str = "sqlite+aiosqlite:///./data/contentengine.db"
    gmail_address: str = ""
    gmail_app_password: str = ""
    notification_email: str = ""
    allowed_origins: str = "http://localhost:3000"
    app_url: str = "http://localhost:3000"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    # Railway injects env vars at runtime; override pydantic-settings if present
    for field in settings.model_fields:
        env_val = os.environ.get(field.upper())
        if env_val:
            object.__setattr__(settings, field, env_val)
    return settings
