from .base import Transcriber

DEFAULT_MODELS = {"local": "small", "dashscope": "fun-asr"}


def get_transcriber(backend: str, model: str | None = None) -> Transcriber:
    model = model or DEFAULT_MODELS[backend]
    if backend == "local":
        from .whisper_local import LocalWhisperTranscriber

        return LocalWhisperTranscriber(model)
    if backend == "dashscope":
        from .dashscope import DashScopeTranscriber

        return DashScopeTranscriber(model)
    raise ValueError(f"Unknown ASR backend: {backend}")


__all__ = ["DEFAULT_MODELS", "Transcriber", "get_transcriber"]
