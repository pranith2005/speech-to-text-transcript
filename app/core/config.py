from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "VoiceScript Live STT"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./stt.db"

    # Speech-to-Text Provider
    STT_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_LIVE_MODEL: str = "gemini-3.1-flash-live-preview"

    # Optional faster-whisper settings
    WHISPER_MODEL_SIZE: str = "small"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://localhost:8080"

    # WebSocket Rate Limiting
    WS_RATE_LIMIT_CONNECTIONS: int = 10
    WS_RATE_LIMIT_WINDOW_SECONDS: int = 60
    WS_MAX_SESSION_SECONDS: int = 600

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Convert standard postgres:// or postgresql:// URLs to asyncpg driver URLs."""
        if not value:
            return "sqlite+aiosqlite:///./stt.db"
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+asyncpg://", 1)
        if value.startswith("postgresql://") and "+asyncpg" not in value:
            return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        """Return parsed list of allowed CORS origins without trailing slashes."""
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [
            origin.strip().rstrip("/")
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
