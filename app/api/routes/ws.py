import asyncio
import json
import logging
import time
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.rate_limit import SlidingWindowRateLimiter
from app.providers.base import ProviderConfigError, TranscriptionSession
from app.providers.factory import get_transcription_provider
from app.schemas.transcription import TranscriptionCreate, TranscriptionResponse
from app.services.transcription_service import create_transcription, detect_languages

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])

_settings = get_settings()
ws_rate_limiter = SlidingWindowRateLimiter(
    max_requests=_settings.WS_RATE_LIMIT_CONNECTIONS,
    window_seconds=_settings.WS_RATE_LIMIT_WINDOW_SECONDS,
)


def _get_client_ip(websocket: WebSocket) -> str:
    forwarded = websocket.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if websocket.client and websocket.client.host:
        return websocket.client.host
    return "unknown"


@router.websocket("/ws/transcribe")
async def websocket_transcribe(websocket: WebSocket) -> None:
    """Stream 16 kHz PCM audio over WebSocket and return live Hinglish transcriptions."""
    await websocket.accept()

    client_ip = _get_client_ip(websocket)
    allowed, retry_after = ws_rate_limiter.is_allowed(client_ip)
    if not allowed:
        await websocket.send_json(
            {
                "type": "error",
                "code": "rate_limited",
                "message": f"Rate limit exceeded. Retry in {retry_after}s.",
                "retry_after": retry_after,
            }
        )
        await websocket.close(code=1008)
        return

    settings = get_settings()
    session: Optional[TranscriptionSession] = None
    provider_name = settings.STT_PROVIDER

    try:
        provider = get_transcription_provider(settings)
        provider_name = provider.name
        session = provider.create_session()
        await session.start()
    except ProviderConfigError as exc:
        await websocket.send_json(
            {"type": "error", "code": "config_error", "message": str(exc)}
        )
        await websocket.close(code=1011)
        return
    except Exception as exc:
        logger.exception("Failed to initialize STT session")
        await websocket.send_json(
            {
                "type": "error",
                "code": "upstream_error",
                "message": f"Could not connect to STT provider: {exc}",
            }
        )
        await websocket.close(code=1011)
        return

    await websocket.send_json(
        {"type": "status", "status": "ready", "provider": provider_name}
    )

    started_at = time.monotonic()
    transcript_parts: list[str] = []
    stop_requested = False
    save_requested = True
    session_title = "Live Recording"
    client_duration: Optional[float] = None

    async def forward_provider_events() -> None:
        assert session is not None
        need_turn_space = False
        async for event in session.receive():
            if event.error:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": event.error_code or "upstream_error",
                        "message": event.error,
                    }
                )
                continue

            if event.text:
                if (
                    need_turn_space
                    and transcript_parts
                    and not transcript_parts[-1].endswith((" ", "\n"))
                    and not event.text.startswith((" ", "\n", ".", ",", "?", "!", "।"))
                ):
                    transcript_parts.append(" ")
                need_turn_space = False
                transcript_parts.append(event.text)
                full_text = "".join(transcript_parts).strip()
                await websocket.send_json(
                    {
                        "type": "interim",
                        "delta": event.text,
                        "text": full_text,
                        "languages": detect_languages(full_text),
                    }
                )
            elif event.is_final:
                need_turn_space = True

    receiver_task = asyncio.create_task(forward_provider_events())

    try:
        while not stop_requested:
            elapsed = time.monotonic() - started_at
            if elapsed > settings.WS_MAX_SESSION_SECONDS:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "session_timeout",
                        "message": "Maximum recording session duration reached.",
                    }
                )
                break

            message = await websocket.receive()
            msg_type = message.get("type")
            if msg_type == "websocket.disconnect":
                break

            if message.get("bytes") is not None:
                await session.send_audio(message["bytes"])
            elif message.get("text") is not None:
                try:
                    payload = json.loads(message["text"])
                except json.JSONDecodeError:
                    continue

                action = payload.get("type")
                if action == "ping":
                    await websocket.send_json({"type": "pong"})
                elif action == "stop":
                    stop_requested = True
                    save_requested = bool(payload.get("save", True))
                    if payload.get("title"):
                        session_title = str(payload["title"])[:255]
                    if payload.get("duration_seconds") is not None:
                        client_duration = float(payload["duration_seconds"])
                    await session.finish_audio()
                    break

        # Give upstream a brief window to flush final transcription tokens
        if not receiver_task.done():
            try:
                await asyncio.wait_for(asyncio.shield(receiver_task), timeout=1.5)
            except asyncio.TimeoutError:
                pass

        final_text = "".join(transcript_parts).strip()
        duration = (
            client_duration
            if client_duration is not None
            else round(time.monotonic() - started_at, 2)
        )
        languages = detect_languages(final_text)

        saved_payload = None
        if save_requested and final_text:
            async with AsyncSessionLocal() as db:
                record = await create_transcription(
                    db,
                    TranscriptionCreate(
                        title=session_title,
                        text=final_text,
                        languages=languages,
                        duration_seconds=max(0.0, duration),
                        provider=provider_name,
                    ),
                )
                saved_payload = TranscriptionResponse.model_validate(record).model_dump(
                    mode="json"
                )

        await websocket.send_json(
            {
                "type": "final",
                "text": final_text,
                "languages": languages,
                "duration_seconds": duration,
                "saved": saved_payload,
            }
        )
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected (%s)", client_ip)
    except Exception as exc:
        logger.exception("WebSocket transcription error")
        try:
            await websocket.send_json(
                {"type": "error", "code": "server_error", "message": str(exc)}
            )
        except Exception:
            pass
    finally:
        receiver_task.cancel()
        try:
            await receiver_task
        except (asyncio.CancelledError, Exception):
            pass
        if session is not None:
            await session.close()
