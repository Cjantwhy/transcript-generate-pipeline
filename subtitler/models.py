"""各转写后端统一输出的数据结构。"""

from collections.abc import Iterable
from dataclasses import dataclass, field


@dataclass
class Word:
    start: float  # 秒
    end: float
    # 可直接拼接的文本：英文等语言自带前导/尾随空格和标点，例如 " Hello" 或 "world, "
    text: str


@dataclass
class Segment:
    """一段语音（通常是一句话），包含词级时间戳。"""

    words: list[Word] = field(default_factory=list)


@dataclass
class Transcript:
    language: str | None
    segments: Iterable[Segment]  # 本地模型返回惰性生成器，可边转写边输出


@dataclass
class Cue:
    """一条字幕；text 不含换行，写文件时再按目标语言折行。"""

    start: float
    end: float
    text: str
