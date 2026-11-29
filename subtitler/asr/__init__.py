from ..dashscope_config import HOST_HINT, dashscope_api_base
from ..services import Field, Service, registry
from .base import Transcriber


def _local(model: str) -> Transcriber:
    from .whisper_local import LocalWhisperTranscriber

    return LocalWhisperTranscriber(model)


def _dashscope(model: str, api_key: str, api_host: str | None) -> Transcriber:
    from .dashscope import DashScopeTranscriber

    return DashScopeTranscriber(model, api_key, dashscope_api_base(api_host))


ASR_SERVICES = registry(
    Service("local", "本地 (faster-whisper)", "转写", _local, "small"),
    Service(
        "dashscope",
        "DashScope",
        "转写",
        _dashscope,
        "fun-asr",
        (
            Field(
                "api_key",
                "API Key",
                "ASR_DASHSCOPE_API_KEY",
                secret=True,
                required=True,
            ),
            Field("api_host", "API Host", "ASR_DASHSCOPE_API_HOST", hint=HOST_HINT),
        ),
    ),
)


def get_transcriber(name: str, model: str | None = None) -> Transcriber:
    return ASR_SERVICES[name].build(model)


__all__ = ["ASR_SERVICES", "Transcriber", "get_transcriber"]
