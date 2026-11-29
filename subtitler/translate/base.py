import json
import logging
from abc import ABC, abstractmethod
from typing import Protocol

from ..errors import SubtitlerError
from ..models import Cue

logger = logging.getLogger(__name__)


class Translator(Protocol):
    """返回列表与 texts 一一对应，不能合并或拆分条目。"""

    def translate(
        self, texts: list[str], target_lang: str, source_lang: str | None = None
    ) -> list[str]: ...


SYSTEM_PROMPT = """You are a professional subtitle translator.
Translate each subtitle item into {target}{source_hint}.

Rules:
- Items are consecutive fragments of the same video, and a sentence often spans several items. \
Use the surrounding items and the read-only "context" for meaning, but translate each item on its own \
so the output still lines up with the original timing.
- Return exactly one translation per input id, in the same order. Never merge, split, drop or add items.
- Keep it natural and concise, the way subtitles read. Keep product names, code and commands as-is \
when they are usually left untranslated.
- Output only JSON in this shape: {{"translations": [{{"id": 1, "text": "..."}}]}}"""


class LLMTranslator(ABC):
    def __init__(
        self,
        model: str,
        batch_size: int = 40,
        context_size: int = 5,
        max_attempts: int = 3,
    ):
        self.model = model
        self.batch_size = batch_size
        self.context_size = context_size
        self.max_attempts = max_attempts

    @abstractmethod
    def _complete(self, system: str, user: str) -> str:
        """发送一次请求，返回模型输出的 JSON 字符串。"""

    def translate(
        self, texts: list[str], target_lang: str, source_lang: str | None = None
    ) -> list[str]:
        system = SYSTEM_PROMPT.format(
            target=target_lang,
            source_hint=f" from {source_lang}" if source_lang else "",
        )
        results: list[str] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            payload = {
                "context": texts[max(0, start - self.context_size) : start],
                "items": [{"id": i + 1, "text": t} for i, t in enumerate(batch)],
            }
            results.extend(self._translate_batch(system, payload, len(batch)))
            logger.info("Translated %d/%d", len(results), len(texts))
        return results

    def _translate_batch(self, system: str, payload: dict, n: int) -> list[str]:
        user = json.dumps(payload, ensure_ascii=False)
        error = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                raw = self._complete(system, user)
                items = json.loads(_strip_fence(raw))["translations"]
                by_id = {int(it["id"]): str(it["text"]).strip() for it in items}
                missing = [i for i in range(1, n + 1) if i not in by_id]
                if missing:
                    raise ValueError(f"missing ids {missing}")
                return [by_id[i] for i in range(1, n + 1)]
            # json.JSONDecodeError 是 ValueError 的子类
            except (ValueError, KeyError, TypeError) as e:
                error = e
                logger.warning(
                    "Bad translation output (attempt %d/%d): %s",
                    attempt,
                    self.max_attempts,
                    e,
                )
        raise SubtitlerError(
            f"Translation failed after {self.max_attempts} attempts: {error}"
        )


def _strip_fence(text: str) -> str:
    """有些模型会把 JSON 包在 ```json 代码块里。"""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text


def translate_cues(
    cues: list[Cue],
    translator: Translator,
    target_lang: str,
    source_lang: str | None = None,
) -> list[Cue]:
    translated = translator.translate([c.text for c in cues], target_lang, source_lang)
    return [Cue(c.start, c.end, t) for c, t in zip(cues, translated)]
