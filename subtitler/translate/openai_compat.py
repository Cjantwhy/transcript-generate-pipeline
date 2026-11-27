"""OpenAI Chat Completions 兼容接口：OpenAI、百炼（compatible-mode）、DeepSeek、
以及 Ollama / LM Studio / vLLM 等本地服务都可以通过 base_url 接入。"""

import os

from openai import OpenAI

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
                raise RuntimeError(f"Set the {api_key_env} environment variable")
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def _complete(self, system: str, user: str) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
        )
        return resp.choices[0].message.content or ""
