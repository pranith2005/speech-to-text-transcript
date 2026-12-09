import math
import re
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transcription import Transcription
from app.schemas.transcription import (
    TranscriptionCreate,
    TranscriptionListResponse,
    TranscriptionResponse,
    TranscriptionUpdate,
)

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def detect_languages(text: str) -> list[str]:
    """Detect Hindi (Devanagari) and English (Latin) scripts present in text."""
    detected: list[str] = []
    if _DEVANAGARI_RE.search(text):
        detected.append("hi")
    if _LATIN_RE.search(text):
        detected.append("en")
    return detected


async def create_transcription(
    db: AsyncSession,
    payload: TranscriptionCreate,
) -> Transcription:
    """Create and persist a new transcription record."""
    languages = payload.languages or detect_languages(payload.text)
    record = Transcription(
        title=payload.title,
        text=payload.text,
        languages=languages,
        duration_seconds=payload.duration_seconds,
        provider=payload.provider,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


async def get_transcription(db: AsyncSession, transcription_id: UUID) -> Optional[Transcription]:
    """Fetch a single transcription by UUID."""
    stmt = select(Transcription).where(Transcription.id == transcription_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def list_transcriptions(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 10,
    search: Optional[str] = None,
    language: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> TranscriptionListResponse:
    """Return a paginated, filtered list of transcriptions."""
    filters = []

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Transcription.title.ilike(pattern),
                Transcription.text.ilike(pattern),
            )
        )

    if language and language.strip():
        lang_code = language.strip().lower()
        filters.append(cast(Transcription.languages, String).ilike(f'%"{lang_code}"%'))

    if date_from is not None:
        if date_from.tzinfo is None:
            date_from = date_from.replace(tzinfo=timezone.utc)
        filters.append(Transcription.created_at >= date_from)

    if date_to is not None:
        if date_to.tzinfo is None:
            date_to = date_to.replace(tzinfo=timezone.utc)
        filters.append(Transcription.created_at <= date_to)

    count_stmt = select(func.count()).select_from(Transcription)
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int((await db.execute(count_stmt)).scalar_one() or 0)

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size

    data_stmt = (
        select(Transcription)
        .where(*filters)
        .order_by(Transcription.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    rows = (await db.execute(data_stmt)).scalars().all()

    return TranscriptionListResponse(
        items=[TranscriptionResponse.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


async def update_transcription(
    db: AsyncSession,
    transcription_id: UUID,
    payload: TranscriptionUpdate,
) -> Optional[Transcription]:
    """Update an existing transcription's fields."""
    record = await get_transcription(db, transcription_id)
    if record is None:
        return None

    if payload.title is not None:
        record.title = payload.title
    if payload.text is not None:
        record.text = payload.text
        if payload.languages is None:
            record.languages = detect_languages(payload.text)
    if payload.languages is not None:
        record.languages = payload.languages
    if payload.duration_seconds is not None:
        record.duration_seconds = payload.duration_seconds

    record.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(record)
    return record


async def delete_transcription(db: AsyncSession, transcription_id: UUID) -> bool:
    """Delete a transcription by UUID. Returns True if deleted, False if not found."""
    record = await get_transcription(db, transcription_id)
    if record is None:
        return False
    await db.delete(record)
    await db.commit()
    return True
