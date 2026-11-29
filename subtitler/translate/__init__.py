from urllib.parse import urlparse

from ..dashscope_config import HOST_HINT, dashscope_compatible_base
from ..services import Field, Service, missing_setting, registry
from .base import LLMTranslator, Translator, translate_cues

OPENAI_OFFICIAL = "https://api.openai.com/v1"
ANTHROPIC_OFFICIAL = "https://api.anthropic.com"
ROLE = "翻译"


def _dashscope(
    model: str, api_key: str, api_host: str | None, batch_size: int
) -> Translator:
    from .openai_compat import OpenAICompatTranslator

    return OpenAICompatTranslator(
        model, dashscope_compatible_base(api_host), api_key, batch_size=batch_size
    )


def _openai(
    model: str, api_key: str | None, base_url: str | None, batch_size: int
) -> Translator:
    from .openai_compat import OpenAICompatTranslator

    base_url = base_url or OPENAI_OFFICIAL
    if not api_key:
        # Ollama / LM Studio 等本地服务通常不校验 key，但 SDK 要求非空
        if urlparse(base_url).hostname not in ("localhost", "127.0.0.1"):
            raise missing_setting(ROLE, "OpenAI 兼容", "API Key")
        api_key = "local"
    return OpenAICompatTranslator(model, base_url, api_key, batch_size=batch_size)


def _anthropic(
    model: str, api_key: str, base_url: str | None, batch_size: int
) -> Translator:
    from .anthropic_api import AnthropicTranslator

    return AnthropicTranslator(
        model, base_url or ANTHROPIC_OFFICIAL, api_key, batch_size=batch_size
    )


TRANSLATE_SERVICES = registry(
    Service(
        "dashscope",
        "DashScope",
        ROLE,
        _dashscope,
        "qwen-plus",
        (
            Field(
                "api_key",
                "API Key",
                "TRANSLATE_DASHSCOPE_API_KEY",
                secret=True,
                required=True,
            ),
            Field(
                "api_host", "API Host", "TRANSLATE_DASHSCOPE_API_HOST", hint=HOST_HINT
            ),
        ),
    ),
    Service(
        "openai",
        "OpenAI 兼容",
        ROLE,
        _openai,
        None,
        (
            Field(
                "api_key",
                "API Key",
                "TRANSLATE_OPENAI_API_KEY",
                secret=True,
                hint="Base URL 指向 localhost 时可留空",
            ),
            Field(
                "base_url",
                "Base URL",
                "TRANSLATE_OPENAI_BASE_URL",
                hint=f"留空则使用 {OPENAI_OFFICIAL}；如 Ollama http://localhost:11434/v1",
            ),
        ),
    ),
    Service(
        "anthropic",
        "Anthropic 兼容",
        ROLE,
        _anthropic,
        "claude-opus-5-5",
        (
            Field(
                "api_key",
                "API Key",
                "TRANSLATE_ANTHROPIC_API_KEY",
                secret=True,
                required=True,
            ),
            Field(
                "base_url",
                "Base URL",
                "TRANSLATE_ANTHROPIC_BASE_URL",
                hint=f"留空则使用 {ANTHROPIC_OFFICIAL}；非官方地址不使用结构化输出",
            ),
        ),
    ),
)


def get_translator(
    name: str, model: str | None = None, batch_size: int = 40
) -> Translator:
    return TRANSLATE_SERVICES[name].build(model, batch_size=batch_size)


__all__ = [
    "TRANSLATE_SERVICES",
    "LLMTranslator",
    "Translator",
    "get_translator",
    "translate_cues",
]
