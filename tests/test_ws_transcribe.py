import asyncio
from collections.abc import AsyncIterator
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.routes.ws import ws_rate_limiter
from app.core.database import AsyncSessionLocal
from app.main import app
from app.providers.base import TranscriptEvent, TranscriptionProvider, TranscriptionSession


class MockSession(TranscriptionSession):
    def __init__(self) -> None:
        self._queue: asyncio.Queue[TranscriptEvent | None] = asyncio.Queue()

    async def start(self) -> None:
        return None

    async def send_audio(self, pcm_bytes: bytes) -> None:
        if pcm_bytes:
            await self._queue.put(
                TranscriptEvent(text="नमस्ते team ", is_final=False, languages=["hi", "en"])
            )

    async def finish_audio(self) -> None:
        await self._queue.put(TranscriptEvent(text="", is_final=True))
        await self._queue.put(None)

    async def receive(self) -> AsyncIterator[TranscriptEvent]:
        while True:
            item = await self._queue.get()
            if item is None:
                break
            yield item

    async def close(self) -> None:
        await self._queue.put(None)


class MockProvider(TranscriptionProvider):
    name = "mock-gemini"

    def create_session(self) -> TranscriptionSession:
        return MockSession()


def test_websocket_transcribe_and_save(test_session_maker):
    ws_rate_limiter.reset()

    with (
        patch("app.api.routes.ws.get_transcription_provider", return_value=MockProvider()),
        patch("app.api.routes.ws.AsyncSessionLocal", test_session_maker),
    ):
        with TestClient(app) as client:
            with client.websocket_connect("/ws/transcribe") as ws:
                ready = ws.receive_json()
                assert ready["type"] == "status"
                assert ready["status"] == "ready"
                assert ready["provider"] == "mock-gemini"

                ws.send_bytes(b"\x01\x02" * 320)
                interim = ws.receive_json()
                assert interim["type"] == "interim"
                assert "नमस्ते team" in interim["text"]
                assert interim["languages"] == ["hi", "en"]

                ws.send_json(
                    {
                        "type": "stop",
                        "title": "WS Hinglish Test",
                        "duration_seconds": 3.5,
                        "save": True,
                    }
                )
                final = ws.receive_json()
                assert final["type"] == "final"
                assert final["text"] == "नमस्ते team"
                assert final["saved"] is not None
                assert final["saved"]["title"] == "WS Hinglish Test"


def test_websocket_rate_limiting():
    ws_rate_limiter.reset()
    original_max = ws_rate_limiter.max_requests
    ws_rate_limiter.max_requests = 1

    try:
        with patch("app.api.routes.ws.get_transcription_provider", return_value=MockProvider()):
            with TestClient(app) as client:
                with client.websocket_connect("/ws/transcribe") as ws1:
                    assert ws1.receive_json()["type"] == "status"

                with client.websocket_connect("/ws/transcribe") as ws2:
                    msg = ws2.receive_json()
                    assert msg["type"] == "error"
                    assert msg["code"] == "rate_limited"
    finally:
        ws_rate_limiter.max_requests = original_max
        ws_rate_limiter.reset()
