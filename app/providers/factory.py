from app.core.config import Settings, get_settings
from app.providers.base import ProviderConfigError, TranscriptionProvider
from app.providers.gemini_live import GeminiLiveProvider
from app.providers.whisper_local import FasterWhisperProvider


def get_transcription_provider(settings: Settings | None = None) -> TranscriptionProvider:
    """Instantiate the configured TranscriptionProvider based on STT_PROVIDER."""
    cfg = settings or get_settings()
    provider_name = cfg.STT_PROVIDER.strip().lower()

    if provider_name == "gemini":
        return GeminiLiveProvider(
            api_key=cfg.GEMINI_API_KEY,
            model=cfg.GEMINI_LIVE_MODEL,
        )
    if provider_name == "whisper":
        return FasterWhisperProvider(
            model_size=cfg.WHISPER_MODEL_SIZE,
            device=cfg.WHISPER_DEVICE,
            compute_type=cfg.WHISPER_COMPUTE_TYPE,
        )
    raise ProviderConfigError(
        f"Unsupported STT_PROVIDER '{cfg.STT_PROVIDER}'. Expected 'gemini' or 'whisper'."
    )
