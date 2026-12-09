from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.config import Settings
from app.providers.base import ProviderConfigError
from app.providers.factory import get_transcription_provider
from app.providers.gemini_live import GeminiLiveProvider, GeminiLiveSession
from app.providers.whisper_local import FasterWhisperProvider


def test_provider_factory_selection():
    gemini_cfg = Settings(STT_PROVIDER="gemini", GEMINI_API_KEY="test-key")
    provider = get_transcription_provider(gemini_cfg)
    assert isinstance(provider, GeminiLiveProvider)
    assert provider.name == "gemini"

    whisper_cfg = Settings(STT_PROVIDER="whisper", WHISPER_MODEL_SIZE="small")
    w_provider = get_transcription_provider(whisper_cfg)
    assert isinstance(w_provider, FasterWhisperProvider)
    assert w_provider.name == "whisper"

    bad_cfg = Settings(STT_PROVIDER="unknown")
    with pytest.raises(ProviderConfigError):
        get_transcription_provider(bad_cfg)


def test_gemini_requires_api_key():
    with pytest.raises(ProviderConfigError):
        GeminiLiveSession(api_key="", model="gemini-3.1-flash-live-preview")
    with pytest.raises(ProviderConfigError):
        GeminiLiveSession(
            api_key="your_gemini_api_key_here",
            model="gemini-3.1-flash-live-preview",
        )


@pytest.mark.asyncio
async def test_gemini_live_session_streams_hinglish_transcript():
    fake_responses = [
        SimpleNamespace(
            server_content=SimpleNamespace(
                input_transcription=SimpleNamespace(text="मेरा "),
                turn_complete=False,
            )
        ),
        SimpleNamespace(
            server_content=SimpleNamespace(
                input_transcription=SimpleNamespace(text="deploy done है"),
                turn_complete=True,
            )
        ),
    ]

    async def fake_receive():
        for item in fake_responses:
            yield item

    fake_session = MagicMock()
    fake_session.send_realtime_input = AsyncMock()
    fake_session.receive = fake_receive

    fake_ctx = MagicMock()
    fake_ctx.__aenter__ = AsyncMock(return_value=fake_session)
    fake_ctx.__aexit__ = AsyncMock(return_value=None)

    fake_client = MagicMock()
    fake_client.aio.live.connect.return_value = fake_ctx

    with patch("app.providers.gemini_live.genai.Client", return_value=fake_client):
        session = GeminiLiveSession(
            api_key="fake-valid-key",
            model="gemini-3.1-flash-live-preview",
        )
        await session.start()
        await session.send_audio(b"\x00\x01" * 160)
        await session.finish_audio()

        events = [ev async for ev in session.receive()]
        await session.close()

    assert len(events) == 3
    assert events[0].text == "मेरा "
    assert events[0].languages == ["hi"]
    assert events[1].text == "deploy done है"
    assert events[1].languages == ["hi", "en"]
    assert events[2].is_final is True
    assert fake_session.send_realtime_input.await_count == 2


@pytest.mark.asyncio
async def test_gemini_live_quota_error_mapping():
    async def failing_receive():
        raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded")
        yield  # pragma: no cover

    fake_session = MagicMock()
    fake_session.receive = failing_receive

    fake_ctx = MagicMock()
    fake_ctx.__aenter__ = AsyncMock(return_value=fake_session)
    fake_ctx.__aexit__ = AsyncMock(return_value=None)

    fake_client = MagicMock()
    fake_client.aio.live.connect.return_value = fake_ctx

    with patch("app.providers.gemini_live.genai.Client", return_value=fake_client):
        session = GeminiLiveSession(
            api_key="fake-valid-key",
            model="gemini-3.1-flash-live-preview",
        )
        await session.start()
        events = [ev async for ev in session.receive()]
        await session.close()

    assert len(events) == 1
    assert events[0].error_code == "quota_exceeded"
    assert "quota" in events[0].error.lower()


@pytest.mark.asyncio
async def test_gemini_live_session_continues_across_multiple_turns():
    turn1 = [
        SimpleNamespace(
            server_content=SimpleNamespace(
                input_transcription=SimpleNamespace(text="First sentence."),
                turn_complete=True,
            )
        )
    ]
    turn2 = [
        SimpleNamespace(
            server_content=SimpleNamespace(
                input_transcription=SimpleNamespace(text="Second sentence."),
                turn_complete=True,
            )
        )
    ]
    turns = [turn1, turn2]

    def fake_receive():
        items = turns.pop(0) if turns else []

        async def _gen():
            for item in items:
                yield item

        return _gen()

    fake_session = MagicMock()
    fake_session.send_realtime_input = AsyncMock()
    fake_session.receive = fake_receive

    fake_ctx = MagicMock()
    fake_ctx.__aenter__ = AsyncMock(return_value=fake_session)
    fake_ctx.__aexit__ = AsyncMock(return_value=None)

    fake_client = MagicMock()
    fake_client.aio.live.connect.return_value = fake_ctx

    with patch("app.providers.gemini_live.genai.Client", return_value=fake_client):
        session = GeminiLiveSession(
            api_key="fake-valid-key",
            model="gemini-3.1-flash-live-preview",
        )
        await session.start()
        events = [ev async for ev in session.receive()]
        await session.close()

    texts = [ev.text for ev in events if ev.text]
    assert texts == ["First sentence.", "Second sentence."]
