import logging
import os

from ..dashscope_config import dashscope_compatible_base
from ..errors import SubtitlerError
from .base import LLMTranslator, Translator, translate_cues

logger = logging.getLogger(__name__)

# 预设：(base_url 工厂, API key 环境变量, 默认模型)
OPENAI_COMPAT_PRESETS = {
    "openai": (lambda: None, "OPENAI_API_KEY", None),
    "dashscope": (dashscope_compatible_base, "DASHSCOPE_API_KEY", "qwen-plus"),
}
PROVIDERS = [*OPENAI_COMPAT_PRESETS, "anthropic"]


def get_translator(
    provider: str,
    model: str | None = None,
    base_url: str | None = None,
    batch_size: int = 40,
) -> Translator:
    # TRANSLATE_API_KEY 与 TRANSLATE_BASE_URL 配对使用，优先于各家默认的 key 变量，
    # 避免自定义地址（如 DeepSeek）被发去 provider 预设的 key
    override_key = os.environ.get("TRANSLATE_API_KEY") or None
    if provider == "anthropic":
        from .anthropic_api import AnthropicTranslator

        t = AnthropicTranslator(
            model or "claude-opus-5-5",
            base_url=base_url,
            api_key=override_key,
            batch_size=batch_size,
        )
        _describe(
            provider, t.model, t.client.base_url, override_key, "ANTHROPIC_API_KEY"
        )
        return t
    if provider in OPENAI_COMPAT_PRESETS:
        from .openai_compat import OpenAICompatTranslator

        preset_url, key_env, preset_model = OPENAI_COMPAT_PRESETS[provider]
        model = model or preset_model
        if not model:
            raise SubtitlerError(
                f"--translate-model is required for provider '{provider}'"
            )
        t = OpenAICompatTranslator(
            model,
            base_url=base_url or preset_url(),
            api_key=override_key,
            api_key_env=key_env,
            batch_size=batch_size,
        )
        _describe(provider, model, t.client.base_url, override_key, key_env)
        return t
    raise ValueError(f"Unknown translation provider: {provider}")


def _describe(provider, model, base_url, override_key, key_env):
    key_src = "TRANSLATE_API_KEY" if override_key else key_env
    logger.info(
        "Translator: %s / %s @ %s (key from %s)", provider, model, base_url, key_src
    )


__all__ = [
    "PROVIDERS",
    "LLMTranslator",
    "Translator",
    "get_translator",
    "translate_cues",
]
