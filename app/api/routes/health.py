from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    """Health check endpoint reporting database connectivity and active STT provider."""
    settings = get_settings()
    db_ok = True
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "provider": settings.STT_PROVIDER,
        "gemini_model": settings.GEMINI_LIVE_MODEL if settings.STT_PROVIDER == "gemini" else None,
    }
