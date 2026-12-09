import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any, Optional

from app.providers.base import (
    ProviderConfigError,
    TranscriptEvent,
    TranscriptionProvider,
    TranscriptionSession,
)
from app.services.transcription_service import detect_languages

logger = logging.getLogger(__name__)

# 16 kHz, 16-bit mono = 32,000 bytes/sec. Transcribe every ~1.5 seconds of buffered audio.
_BYTES_PER_SECOND = 32000
_CHUNK_THRESHOLD_BYTES = int(_BYTES_PER_SECOND * 1.5)


class FasterWhisperSession(TranscriptionSession):
    """Buffered streaming session backed by faster-whisper."""

    def __init__(self, model: Any) -> None:
        self._model = model
        self._buffer = bytearray()
        self._events: asyncio.Queue[Optional[TranscriptEvent]] = asyncio.Queue()
        self._closed = False
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        return None

    async def send_audio(self, pcm_bytes: bytes) -> None:
        if self._closed or not pcm_bytes:
            return
        self._buffer.extend(pcm_bytes)
        if len(self._buffer) >= _CHUNK_THRESHOLD_BYTES:
            await self._flush(is_final=False)

    async def finish_audio(self) -> None:
        if self._closed:
            return
        await self._flush(is_final=True)
        await self._events.put(None)

    async def _flush(self, is_final: bool) -> None:
        async with self._lock:
            if not self._buffer:
                if is_final:
                    await self._events.put(TranscriptEvent(text="", is_final=True))
                return
            raw = bytes(self._buffer)
            self._buffer.clear()

        text = await asyncio.to_thread(self._transcribe_sync, raw)
        if text:
            await self._events.put(
                TranscriptEvent(
                    text=text + (" " if not is_final else ""),
                    is_final=is_final,
                    languages=detect_languages(text),
                )
            )
        elif is_final:
            await self._events.put(TranscriptEvent(text="", is_final=True))

    def _transcribe_sync(self, pcm_bytes: bytes) -> str:
        import numpy as np

        audio_int16 = np.frombuffer(pcm_bytes, dtype=np.int16)
        if audio_int16.size == 0:
            return ""
        audio_float32 = audio_int16.astype(np.float32) / 32768.0
        segments, _ = self._model.transcribe(
            audio_float32,
            task="transcribe",
            vad_filter=True,
            beam_size=1,
        )
        return " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()

    async def receive(self) -> AsyncIterator[TranscriptEvent]:
        while True:
            event = await self._events.get()
            if event is None:
                break
            yield event

    async def close(self) -> None:
        self._closed = True
        await self._events.put(None)


class FasterWhisperProvider(TranscriptionProvider):
    """Local faster-whisper fallback provider."""

    name = "whisper"

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model: Any = None

    def _get_model(self) -> Any:
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise ProviderConfigError(
                    "faster-whisper is not installed. Install faster-whisper and numpy to use STT_PROVIDER=whisper."
                ) from exc
            logger.info(
                "Loading faster-whisper model=%s device=%s compute_type=%s",
                self.model_size,
                self.device,
                self.compute_type,
            )
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        return self._model

    def create_session(self) -> FasterWhisperSession:
        return FasterWhisperSession(model=self._get_model())
