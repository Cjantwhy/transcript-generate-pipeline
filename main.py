import argparse
import logging
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

from subtitler.asr import DEFAULT_MODELS, get_transcriber
from subtitler.errors import SubtitlerError
from subtitler.log import setup_logging
from subtitler.srt import (
    build_cues,
    default_max_line,
    format_timestamp,
    guess_language,
    read_srt,
    write_srt,
)
from subtitler.translate import PROVIDERS, get_translator, translate_cues

logger = logging.getLogger("subtitler.cli")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Download a video, generate same-named SRT subtitles, and optionally translate them"
    )
    parser.add_argument(
        "source",
        help="Video URL, a local video/audio file, or an existing .srt file (translation only)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default=".",
        help="Directory for downloaded videos (default: current directory; created if missing)",
    )
    parser.add_argument(
        "--asr",
        choices=list(DEFAULT_MODELS),
        default="local",
        help="Transcription backend: local faster-whisper or Alibaba Cloud DashScope API (default: local)",
    )
    parser.add_argument(
        "-m",
        "--model",
        default=None,
        help="Transcription model (default: small for local, e.g. tiny / medium / large-v3; "
        "fun-asr for dashscope)",
    )
    parser.add_argument(
        "-l",
        "--language",
        default=None,
        help="Source language code, e.g. en, ja; auto-detected if omitted",
    )
    parser.add_argument(
        "--max-line",
        type=int,
        default=None,
        help="Max characters per subtitle line (default: 20 for CJK, 42 otherwise); at most two lines per cue",
    )
    parser.add_argument(
        "-c",
        "--concurrent-fragments",
        type=int,
        default=4,
        help="Number of fragments to download in parallel (default: 4); "
        "increase it for long m3u8 videos",
    )
    parser.add_argument(
        "--cookies",
        metavar="FILE",
        default=None,
        help="Netscape-format cookies file, for videos that need a login (e.g. Bilibili 1080P+ / members-only)",
    )
    parser.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER",
        default=None,
        help="Read cookies from a browser, e.g. firefox, edge, chrome",
    )

    tr = parser.add_argument_group("translation")
    tr.add_argument(
        "-t",
        "--translate",
        metavar="LANG",
        default=None,
        help="Translate subtitles into this language, e.g. zh, ja, 'Simplified Chinese'; "
        "writes <name>.<LANG>.srt",
    )
    tr.add_argument(
        "--translator",
        choices=PROVIDERS,
        default="dashscope",
        help="Translation provider (default: dashscope). openai also works with any "
        "OpenAI-compatible endpoint via --translate-base-url",
    )
    tr.add_argument(
        "--translate-model",
        default=None,
        help="Translation model (default: qwen-plus for dashscope, claude-opus-5-5 for anthropic; "
        "required for openai)",
    )
    tr.add_argument(
        "--translate-base-url",
        default=os.environ.get("TRANSLATE_BASE_URL") or None,
        help="Override the translator's API base URL (any provider), e.g. http://localhost:11434/v1 "
        "for Ollama. Defaults to TRANSLATE_BASE_URL, then the provider preset "
        "(OPENAI_BASE_URL / ANTHROPIC_BASE_URL are also honored by their SDKs)",
    )
    tr.add_argument(
        "--translate-batch",
        type=int,
        default=40,
        help="Subtitle cues per translation request (default: 40)",
    )
    return parser.parse_args()


def download(
    url: str,
    output_dir: Path,
    concurrent_fragments: int,
    cookies: str | None = None,
    cookies_from_browser: str | None = None,
) -> Path:
    import yt_dlp

    opts = {
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mkv",
        "paths": {"home": str(output_dir)},
        "outtmpl": "%(title).80s [%(id)s].%(ext)s",
        "concurrent_fragment_downloads": concurrent_fragments,
        # B 站多 P 视频会被识别成合集：只下载链接里 ?p= 指定的那一 P（默认第 1 P）
        "noplaylist": True,
    }
    if cookies:
        opts["cookiefile"] = cookies
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if "entries" in info:  # 仍返回合集时取第一个条目
            info = next(e for e in info["entries"] if e)
        return Path(info["requested_downloads"][0]["filepath"])


def obtain_media(args) -> Path:
    local = Path(args.source).expanduser()
    if local.is_file():
        return local.resolve()

    import yt_dlp

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if shutil.which("ffmpeg") is None:
        logger.warning(
            "ffmpeg not found; HD video and audio may fail to merge. "
            "Mac: brew install ffmpeg; Windows: winget install ffmpeg"
        )
    try:
        video_path = download(
            args.source,
            output_dir,
            args.concurrent_fragments,
            args.cookies,
            args.cookies_from_browser,
        )
    except yt_dlp.utils.DownloadError as e:
        raise SubtitlerError(f"Download failed: {e}") from e
    logger.info("Video saved: %s", video_path)
    return video_path


def transcribe(media_path: Path, args):
    transcriber = get_transcriber(args.asr, args.model)
    transcript = transcriber.transcribe(media_path, args.language)
    segments = transcript.segments
    language = transcript.language or args.language
    if language is None:  # 后端没给语种：先物化，用文本猜
        segments = list(segments)
        language = guess_language("".join(w.text for s in segments for w in s.words))

    max_line = args.max_line or default_max_line(language)
    srt_path = media_path.with_suffix(".srt")
    cues = []

    def collect():
        for cue in build_cues(segments, max_chars=max_line * 2):
            cues.append(cue)
            logger.info(
                "[%s --> %s] %s",
                format_timestamp(cue.start),
                format_timestamp(cue.end),
                cue.text,
            )
            yield cue

    write_srt(collect(), srt_path, language, args.max_line)
    logger.info("Subtitles saved: %s", srt_path)
    return cues, language, srt_path


def main():
    args = parse_args()
    log_file = setup_logging()
    logger.debug("argv: %s", sys.argv)
    logger.debug("Log file: %s", log_file)
    try:
        run(args)
    except SubtitlerError as e:
        logger.error("%s", e)
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Interrupted")
        sys.exit(130)
    except Exception as e:
        logger.error(
            "Unexpected error: %s: %s (details: %s)", type(e).__name__, e, log_file
        )
        logger.debug("Traceback:", exc_info=True)
        sys.exit(1)


def run(args):
    # 构造翻译器放在最前面，API key 缺失等配置错误不必等转写完才发现
    translator = None
    if args.translate:
        translator = get_translator(
            args.translator,
            args.translate_model,
            args.translate_base_url,
            args.translate_batch,
        )

    source = Path(args.source).expanduser()
    if source.suffix.lower() == ".srt" and source.is_file():
        if not translator:
            raise SubtitlerError("Input is an .srt file; pass -t LANG to translate it.")
        srt_path = source.resolve()
        cues = read_srt(srt_path)
        language = args.language or guess_language(" ".join(c.text for c in cues))
    else:
        media_path = obtain_media(args)
        cues, language, srt_path = transcribe(media_path, args)

    if translator:
        logger.info(
            "Translating %d cues into %s with %s ...",
            len(cues),
            args.translate,
            args.translator,
        )
        translated = translate_cues(cues, translator, args.translate, language)
        out = srt_path.with_name(
            f"{srt_path.stem}.{args.translate.replace(' ', '_')}.srt"
        )
        write_srt(translated, out, args.translate, args.max_line)
        logger.info("Translated subtitles saved: %s", out)

    logger.info("Open the video in VLC to load the same-named subtitles automatically.")


if __name__ == "__main__":
    main()
