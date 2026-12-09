from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TranscriptionBase(BaseModel):
    title: str = Field(default="Untitled Recording", min_length=1, max_length=255)
    text: str = Field(..., min_length=1)
    languages: list[str] = Field(default_factory=list)
    duration_seconds: float = Field(default=0.0, ge=0.0)
    provider: str = Field(default="manual", min_length=1, max_length=50)

    @field_validator("title", "text", mode="before")
    @classmethod
    def strip_strings(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("languages", mode="before")
    @classmethod
    def normalize_languages(cls, value: list[str] | None) -> list[str]:
        if not value:
            return []
        seen: list[str] = []
        for lang in value:
            code = str(lang).strip().lower()
            if code and code not in seen:
                seen.append(code)
        return seen


class TranscriptionCreate(TranscriptionBase):
    """Payload for creating a transcription."""


class TranscriptionUpdate(BaseModel):
    """Payload for updating an existing transcription."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    text: Optional[str] = Field(default=None, min_length=1)
    languages: Optional[list[str]] = None
    duration_seconds: Optional[float] = Field(default=None, ge=0.0)

    @field_validator("title", "text", mode="before")
    @classmethod
    def strip_optional_strings(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class TranscriptionResponse(BaseModel):
    """Serialized transcription returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    text: str
    languages: list[str]
    duration_seconds: float
    provider: str
    created_at: datetime
    updated_at: datetime


class TranscriptionListResponse(BaseModel):
    """Paginated list of transcriptions."""

    items: list[TranscriptionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
