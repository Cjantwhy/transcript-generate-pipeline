import logging
import shutil
from dataclasses import dataclass
from pathlib import Path

from .asr import get_transcriber
from .errors import SubtitlerError
from .srt import build_cues, default_max_line, guess_language, read_srt, write_srt
from .translate import get_translator, translate_cues

logger = logging.getLogger(__name__)

CONCURRENT_FRAGMENTS = 4


@dataclass
class Job:
    source: str
    output_dir: Path
    asr: str
    translate_to: str | None = None
    translator: str | None = None
    translate_model: str | None = None


def run(job: Job) -> Path:
    """返回最后写出的字幕文件：开了翻译就是译文，否则是原文。"""
    # 构造翻译器放在最前面，API key 缺失等配置错误不必等转写完才发现
    translator = None
    if job.translate_to:
        translator = get_translator(job.translator, job.translate_model)

    source = Path(job.source).expanduser()
    if source.suffix.lower() == ".srt" and source.is_file():
        if not translator:
            raise SubtitlerError("Input is an .srt file; turn on translation for it.")
        srt_path = source.resolve()
        cues = read_srt(srt_path)
        language = guess_language(" ".join(c.text for c in cues))
    else:
        media_path = _obtain_media(job)
        cues, language, srt_path = _transcribe(media_path, job.asr)

    if not translator:
        return srt_path
    logger.info("Translating %d cues into %s ...", len(cues), job.translate_to)
    translated = translate_cues(cues, translator, job.translate_to, language)
    out = srt_path.with_name(
        f"{srt_path.stem}.{job.translate_to.replace(' ', '_')}.srt"
    )
    write_srt(translated, out, job.translate_to)
    logger.info("Translated subtitles saved: %s", out)
    return out


def _obtain_media(job: Job) -> Path:
    local = Path(job.source).expanduser()
    if local.is_file():
        return local.resolve()

    import yt_dlp

    output_dir = job.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if shutil.which("ffmpeg") is None:
        logger.warning(
            "ffmpeg not found; HD video and audio may fail to merge. "
            "Mac: brew install ffmpeg; Windows: winget install ffmpeg"
        )
    try:
        video_path = _download(job.source, output_dir)
    except yt_dlp.utils.DownloadError as e:
        raise SubtitlerError(f"Download failed: {e}") from e
    logger.info("Video saved: %s", video_path)
    return video_path


def _download(url: str, output_dir: Path) -> Path:
    import yt_dlp

    opts = {
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mkv",
        "paths": {"home": str(output_dir)},
        "outtmpl": "%(title).80s [%(id)s].%(ext)s",
        "concurrent_fragment_downloads": CONCURRENT_FRAGMENTS,
        # B 站多 P 视频会被识别成合集：只下载链接里 ?p= 指定的那一 P（默认第 1 P）
        "noplaylist": True,
        # yt-dlp 默认直接写 stdout/stderr；交给 logging 后才能进 GUI 日志框和日志文件
        "logger": logging.getLogger("subtitler.yt_dlp"),
        "noprogress": True,
        "progress_hooks": [_ProgressLogger()],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if "entries" in info:  # 仍返回合集时取第一个条目
            info = next(e for e in info["entries"] if e)
        return Path(info["requested_downloads"][0]["filepath"])


class _ProgressLogger:
    """每个文件（视频流、音频流分开下载）按 10% 一档记一行。"""

    def __init__(self):
        self.last: dict[str, int] = {}

    def __call__(self, d: dict) -> None:
        if d["status"] != "downloading":
            return
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        if not total:
            return
        step = int(d["downloaded_bytes"] * 10 / total)
        name = d.get("filename", "")
        if step > self.last.get(name, 0):
            self.last[name] = step
            logger.info("Downloading %s: %d%%", Path(name).name, min(step, 10) * 10)


def _transcribe(media_path: Path, asr: str):
    transcript = get_transcriber(asr).transcribe(media_path, None)
    segments = transcript.segments
    language = transcript.language
    if language is None:  # 后端没给语种：先物化，用文本猜
        segments = list(segments)
        language = guess_language("".join(w.text for s in segments for w in s.words))

    srt_path = media_path.with_suffix(".srt")
    cues = list(build_cues(segments, max_chars=default_max_line(language) * 2))
    write_srt(cues, srt_path, language)
    logger.info("Subtitles saved: %s", srt_path)
    return cues, language, srt_path
