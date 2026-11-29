import os

import openai

from ..errors import SubtitlerError
from .base import LLMTranslator


class OpenAICompatTranslator(LLMTranslator):
    def __init__(
        self,
        model: str,
        base_url: str | None = None,
        api_key: str | None = None,
        api_key_env: str = "OPENAI_API_KEY",
        **kwargs,
    ):
        super().__init__(model, **kwargs)
        api_key = api_key or os.environ.get(api_key_env)
        if not api_key:
            if base_url and ("localhost" in base_url or "127.0.0.1" in base_url):
                api_key = "local"  # 本地服务通常不校验 key
            else:
                raise SubtitlerError(f"Set the {api_key_env} environment variable")
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url)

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
