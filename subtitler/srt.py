"""断句、折行和 SRT 读写。"""

import re
from collections.abc import Iterable
from pathlib import Path

from .models import Cue, Segment

SENTENCE_END = tuple(".?!。？！…")
CJK_LANGS = {"zh", "ja", "ko", "yue"}


CJK_NAMES = ("chinese", "japanese", "korean", "cantonese", "中", "日", "韩", "粤")


def is_cjk(language: str | None) -> bool:
    """接受语言代码（zh、zh-CN）或自然语言名称（Simplified Chinese、简体中文）。"""
    lang = (language or "").strip().lower()
    return lang.split("-")[0].split("_")[0] in CJK_LANGS or any(
        n in lang for n in CJK_NAMES
    )


def default_max_line(language: str | None) -> int:
    return 20 if is_cjk(language) else 42


def guess_language(text: str) -> str | None:
    """后端没有返回语种时的粗略判断：CJK 字符占比高就当作中文。"""
    if not text:
        return None
    cjk = sum(1 for ch in text if "぀" <= ch <= "鿿" or "가" <= ch <= "힯")
    return "zh" if cjk / len(text) > 0.3 else "en"


def build_cues(
    segments: Iterable[Segment],
    max_chars: int,
    max_duration: float = 6.0,
    max_gap: float = 1.0,
) -> Iterable[Cue]:
    """把转写出来的长段落按词级时间戳重新切成适合屏幕显示的短字幕。"""
    for seg in segments:
        words = []
        for w in seg.words:
            if words:
                text_len = len("".join(x.text for x in words).strip() + w.text)
                if (
                    text_len > max_chars  # 太长
                    or w.end - words[0].start > max_duration  # 显示太久
                    or w.start - words[-1].end > max_gap  # 中间有停顿
                    or words[-1].text.strip().endswith(SENTENCE_END)  # 上一句已结束
                ):
                    yield _make_cue(words)
                    words = []
            words.append(w)
        if words:
            yield _make_cue(words)


def _make_cue(words) -> Cue:
    # 部分后端的词文本和标点都可能自带空格，拼接后合并连续空白
    text = re.sub(r"\s{2,}", " ", "".join(w.text for w in words)).strip()
    return Cue(words[0].start, words[-1].end, text)


def wrap(text: str, max_line: int, cjk: bool) -> str:
    """超过一行长度时，在靠近中间的位置折成两行。"""
    if len(text) <= max_line:
        return text
    mid = len(text) // 2
    if cjk:
        # 优先在中间附近的标点后折行，找不到就直接从中间切
        for offset in range(0, mid):
            for i in (mid + offset, mid - offset):
                if 0 < i < len(text) and text[i - 1] in "，、,；;":
                    return text[:i] + "\n" + text[i:]
        return text[:mid] + "\n" + text[mid:]
    spaces = [i for i, ch in enumerate(text) if ch == " "]
    if not spaces:
        return text
    cut = min(spaces, key=lambda i: abs(i - mid))
    return text[:cut] + "\n" + text[cut + 1 :]


def format_timestamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def parse_timestamp(ts: str) -> float:
    h, m, rest = ts.strip().replace(".", ",").split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def write_srt(
    cues: Iterable[Cue],
    path: Path,
    language: str | None,
    max_line: int | None = None,
    echo: bool = True,
) -> None:
    cjk = is_cjk(language)
    max_line = max_line or default_max_line(language)
    with open(path, "w", encoding="utf-8") as f:
        for i, cue in enumerate(cues, 1):
            start_ts, end_ts = format_timestamp(cue.start), format_timestamp(cue.end)
            text = wrap(cue.text, max_line, cjk)
            f.write(f"{i}\n{start_ts} --> {end_ts}\n{text}\n\n")
            if echo:
                print(f"[{start_ts} --> {end_ts}] {text.replace(chr(10), ' / ')}")


_TIME_LINE = re.compile(r"(\S+)\s*-->\s*(\S+)")


def read_srt(path: Path) -> list[Cue]:
    """读取 SRT，多行文本合并为一行（CJK 直接拼接，其他语言用空格）。"""
    content = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    cues = []
    for block in re.split(r"\n\s*\n", content.strip()):
        lines = block.split("\n")
        for idx, line in enumerate(lines):
            m = _TIME_LINE.search(line)
            if m:
                text_lines = [l.strip() for l in lines[idx + 1 :] if l.strip()]
                joiner = (
                    ""
                    if text_lines and guess_language("".join(text_lines)) == "zh"
                    else " "
                )
                cues.append(
                    Cue(
                        parse_timestamp(m[1]),
                        parse_timestamp(m[2]),
                        joiner.join(text_lines),
                    )
                )
                break
    return cues
