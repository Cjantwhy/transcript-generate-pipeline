"""base_url 可指向 Anthropic 兼容的第三方接口（如百炼 /apps/anthropic）。这类接口通常不支持
结构化输出和服务端 fallbacks 等 beta 功能，因此非官方地址只发基础请求，靠提示词约束 JSON。
"""

from urllib.parse import urlparse

import anthropic

from ..errors import SubtitlerError
from .base import LLMTranslator

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "translations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "integer"}, "text": {"type": "string"}},
                "required": ["id", "text"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["translations"],
    "additionalProperties": False,
}


class AnthropicTranslator(LLMTranslator):
    def __init__(
        self,
        model: str = "claude-opus-5-5",
        base_url: str | None = None,
        api_key: str | None = None,
        effort: str = "medium",
        **kwargs,
    ):
        super().__init__(model, **kwargs)
        # 参数为 None 时 SDK 自己读 ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL 等，默认官方地址
        self.client = anthropic.Anthropic(base_url=base_url, api_key=api_key)
        self.official = (
            urlparse(str(self.client.base_url)).hostname == "api.anthropic.com"
        )
        self.effort = effort

    def _complete(self, system: str, user: str) -> str:
        try:
            return self._request(system, user)
        except anthropic.APIError as e:
            raise SubtitlerError(
                f"Translation request to {self.client.base_url} failed: {e}"
            ) from e

    def _request(self, system: str, user: str) -> str:
        if not self.official:
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            return self._text(resp)

        resp = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
            },
            # 安全分类器误拒时，服务端自动换模型重试同一请求
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        return self._text(resp)

    @staticmethod
    def _text(resp) -> str:
        if resp.stop_reason == "refusal":
            raise ValueError(f"model refused: {resp.stop_details}")
        if resp.stop_reason == "max_tokens":
            raise ValueError("output hit max_tokens; try a smaller --translate-batch")
        return "".join(b.text for b in resp.content if b.type == "text")
