from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.transcription import (
    TranscriptionCreate,
    TranscriptionListResponse,
    TranscriptionResponse,
    TranscriptionUpdate,
)
from app.services import transcription_service

router = APIRouter(prefix="/api/transcriptions", tags=["transcriptions"])


@router.get("", response_model=TranscriptionListResponse)
async def list_transcriptions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    search: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> TranscriptionListResponse:
    """List transcriptions with pagination, text search, and date/language filters."""
    return await transcription_service.list_transcriptions(
        db,
        page=page,
        page_size=page_size,
        search=search,
        language=language,
        date_from=date_from,
        date_to=date_to,
    )


@router.post("", response_model=TranscriptionResponse, status_code=status.HTTP_201_CREATED)
async def create_transcription(
    payload: TranscriptionCreate,
    db: AsyncSession = Depends(get_db),
) -> TranscriptionResponse:
    """Create a new transcription record."""
    record = await transcription_service.create_transcription(db, payload)
    return TranscriptionResponse.model_validate(record)


@router.get("/{transcription_id}", response_model=TranscriptionResponse)
async def get_transcription(
    transcription_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> TranscriptionResponse:
    """Retrieve a single transcription by UUID."""
    record = await transcription_service.get_transcription(db, transcription_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )
    return TranscriptionResponse.model_validate(record)


@router.put("/{transcription_id}", response_model=TranscriptionResponse)
async def update_transcription(
    transcription_id: UUID,
    payload: TranscriptionUpdate,
    db: AsyncSession = Depends(get_db),
) -> TranscriptionResponse:
    """Update a transcription's title, text, languages, or duration."""
    record = await transcription_service.update_transcription(db, transcription_id, payload)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )
    return TranscriptionResponse.model_validate(record)


@router.delete("/{transcription_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transcription(
    transcription_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a transcription by UUID."""
    deleted = await transcription_service.delete_transcription(db, transcription_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )
