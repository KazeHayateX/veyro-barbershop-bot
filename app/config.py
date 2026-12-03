from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDER_BOT_TOKEN = "123456:REPLACE_ME"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    bot_token: str = Field(default="", alias="BOT_TOKEN")
    bot_proxy_url: str | None = Field(default=None, alias="BOT_PROXY_URL")
    miniapp_url: str | None = Field(default=None, alias="MINIAPP_URL")
    database_url: str = Field(
        default="postgresql+asyncpg://barber:barber@localhost:5433/barber",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    secret_key: str = Field(default="change-me", alias="SECRET_KEY")
    admin_login: str = Field(default="admin", alias="ADMIN_LOGIN")
    admin_password_hash: str = Field(default="", alias="ADMIN_PASSWORD_HASH")
    admin_telegram_id: int | None = Field(default=None, alias="ADMIN_TELEGRAM_ID")
    business_timezone: str = Field(default="Europe/Moscow", alias="BUSINESS_TIMEZONE")
    sentry_dsn: str | None = Field(default=None, alias="SENTRY_DSN")
    environment: str = Field(default="dev", alias="ENVIRONMENT")

    admin_host: str = Field(default="0.0.0.0", alias="ADMIN_HOST")
    admin_port: int = Field(default=8000, alias="ADMIN_PORT")

    @field_validator("admin_password_hash")
    @classmethod
    def unescape_docker_hash(cls, value: str) -> str:
        # Docker Compose interpolates $ in .env, so the hash is stored as $$.
        return value.replace("$$", "$") if value else value

    @field_validator("admin_telegram_id", "bot_proxy_url", "miniapp_url", mode="before")
    @classmethod
    def empty_to_none(cls, value):
        return None if value in ("", None) else value

    @property
    def bot_token_configured(self) -> bool:
        return bool(self.bot_token) and self.bot_token != PLACEHOLDER_BOT_TOKEN


@lru_cache
def get_settings() -> Settings:
    return Settings()
