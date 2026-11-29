import logging

import openai

from ..errors import SubtitlerError
from .base import LLMTranslator

logger = logging.getLogger(__name__)


class OpenAICompatTranslator(LLMTranslator):
    def __init__(self, model: str, base_url: str, api_key: str, **kwargs):
        super().__init__(model, **kwargs)
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url)
        logger.info("Translator: %s @ %s", model, self.client.base_url)

    def _complete(self, system: str, user: str) -> str:
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_object"},
            )
        except openai.APIError as e:
            raise SubtitlerError(
                f"Translation request to {self.client.base_url} failed: {e}"
            ) from e
        return resp.choices[0].message.content or ""
