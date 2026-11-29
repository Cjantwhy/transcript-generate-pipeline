import logging
from urllib.parse import urlparse

import anthropic

from ..errors import SubtitlerError
from .base import LLMTranslator

logger = logging.getLogger(__name__)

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
        model: str,
        base_url: str,
        api_key: str,
        effort: str = "medium",
        **kwargs,
    ):
        super().__init__(model, **kwargs)
        self.client = anthropic.Anthropic(base_url=base_url, api_key=api_key)
        self.official = (
            urlparse(str(self.client.base_url)).hostname == "api.anthropic.com"
        )
        self.effort = effort
        logger.info("Translator: %s @ %s", model, self.client.base_url)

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
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        return self._text(resp)

    @staticmethod
    def _text(resp) -> str:
        if resp.stop_reason == "refusal":
            raise ValueError(f"model refused: {resp.stop_details}")
        if resp.stop_reason == "max_tokens":
            raise ValueError("output hit max_tokens; try a smaller batch size")
        return "".join(b.text for b in resp.content if b.type == "text")
