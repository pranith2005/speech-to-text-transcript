import logging
from collections.abc import AsyncIterator
from typing import Any, Optional

from google import genai
from google.genai import types

from app.providers.base import (
    ProviderConfigError,
    TranscriptEvent,
    TranscriptionProvider,
    TranscriptionSession,
)
from app.services.transcription_service import detect_languages

logger = logging.getLogger(__name__)

HINGLISH_SYSTEM_PROMPT = (
    "You are a silent, verbatim speech-to-text listener. Do not speak, answer, or "
    "generate conversational replies. Only listen to the user's audio. "
    "Transcribe code-mixed Hindi and English (Hinglish) accurately as spoken: "
    "write Hindi words in Devanagari script and English words in Latin script. "
    "Never translate between Hindi and English."
)


def _classify_gemini_error(exc: Exception) -> tuple[str, str]:
    """Map Gemini SDK / WebSocket exceptions to user-friendly error codes and messages."""
    msg = str(exc)
    lower = msg.lower()
    if "429" in lower or "quota" in lower or "resource_exhausted" in lower or "rate" in lower:
        return (
            "quota_exceeded",
            "Gemini Live API quota or rate limit reached. Please wait a moment and try again.",
        )
    if "401" in lower or "403" in lower or "api_key" in lower or "permission" in lower:
        return (
            "auth_error",
            "Gemini API authentication failed. Please verify GEMINI_API_KEY on the server.",
        )
    return ("upstream_error", f"Gemini Live stream error: {msg}")


class GeminiLiveSession(TranscriptionSession):
    """Streaming session backed by the Gemini Live API via google-genai."""

    def __init__(self, api_key: str, model: str) -> None:
        if not api_key or api_key == "your_gemini_api_key_here":
            raise ProviderConfigError(
                "GEMINI_API_KEY is not set. Add a valid key to .env to use Gemini Live."
            )
        self.api_key = api_key
        self.model = model
        self._client = genai.Client(
            api_key=self.api_key,
            http_options={"api_version": "v1beta"},
        )
        self._ctx: Any = None
        self._session: Any = None
        self._closed = False
        self._audio_ended = False

    async def start(self) -> None:
        config = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            system_instruction=types.Content(
                parts=[types.Part(text=HINGLISH_SYSTEM_PROMPT)]
            ),
        )
        self._ctx = self._client.aio.live.connect(model=self.model, config=config)
        self._session = await self._ctx.__aenter__()

    async def send_audio(self, pcm_bytes: bytes) -> None:
        if self._session is None or self._closed or not pcm_bytes:
            return
        await self._session.send_realtime_input(
            audio=types.Blob(data=pcm_bytes, mime_type="audio/pcm;rate=16000")
        )

    async def finish_audio(self) -> None:
        if self._session is None or self._closed:
            return
        self._audio_ended = True
        try:
            await self._session.send_realtime_input(audio_stream_end=True)
        except Exception as exc:
            logger.debug("Ignoring error on audio_stream_end: %s", exc)

    async def receive(self) -> AsyncIterator[TranscriptEvent]:
        if self._session is None:
            return
        try:
            while not self._closed:
                received_any = False
                async for response in self._session.receive():
                    received_any = True
                    if self._closed:
                        break
                    server_content = getattr(response, "server_content", None)
                    if server_content is None:
                        continue

                    input_tx = getattr(server_content, "input_transcription", None)
                    if input_tx and getattr(input_tx, "text", None):
                        text = input_tx.text
                        yield TranscriptEvent(
                            text=text,
                            is_final=False,
                            languages=detect_languages(text),
                        )

                    if getattr(server_content, "turn_complete", False):
                        yield TranscriptEvent(text="", is_final=True)

                if self._closed or self._audio_ended or not received_any:
                    break
        except Exception as exc:
            if not self._closed:
                code, message = _classify_gemini_error(exc)
                logger.warning("Gemini Live receive failed (%s): %s", code, exc)
                yield TranscriptEvent(
                    text="",
                    is_final=True,
                    error=message,
                    error_code=code,
                )

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._ctx is not None:
            try:
                await self._ctx.__aexit__(None, None, None)
            except Exception as exc:
                logger.debug("Error closing Gemini Live context: %s", exc)
            finally:
                self._ctx = None
                self._session = None


class GeminiLiveProvider(TranscriptionProvider):
    """Gemini Live API transcription provider."""

    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-3.1-flash-live-preview") -> None:
        self.api_key = api_key
        self.model = model

    def create_session(self) -> GeminiLiveSession:
        return GeminiLiveSession(api_key=self.api_key, model=self.model)
