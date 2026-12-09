from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Optional


class ProviderConfigError(RuntimeError):
    """Raised when a transcription provider is misconfigured (e.g. missing API key)."""


@dataclass
class TranscriptEvent:
    """Normalized streaming transcription event emitted by any provider."""

    text: str
    is_final: bool = False
    languages: list[str] = field(default_factory=list)
    error: Optional[str] = None
    error_code: Optional[str] = None


class TranscriptionSession(ABC):
    """Active streaming session for sending 16 kHz PCM audio and receiving transcripts."""

    @abstractmethod
    async def start(self) -> None:
        """Open the upstream provider session."""

    @abstractmethod
    async def send_audio(self, pcm_bytes: bytes) -> None:
        """Send a chunk of raw 16-bit little-endian 16 kHz mono PCM audio."""

    @abstractmethod
    async def finish_audio(self) -> None:
        """Signal end of the audio stream."""

    @abstractmethod
    def receive(self) -> AsyncIterator[TranscriptEvent]:
        """Yield TranscriptEvent items as they arrive."""

    @abstractmethod
    async def close(self) -> None:
        """Close the session and release resources."""


class TranscriptionProvider(ABC):
    """Factory interface for creating streaming transcription sessions."""

    name: str

    @abstractmethod
    def create_session(self) -> TranscriptionSession:
        """Create a new streaming transcription session."""
