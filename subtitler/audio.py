import shutil
import subprocess
from pathlib import Path

from .errors import SubtitlerError


def extract_audio(media_path: Path, out_dir: Path) -> Path:
    if shutil.which("ffmpeg") is None:
        raise SubtitlerError(
            "API transcription needs ffmpeg to extract audio. "
            "Mac: brew install ffmpeg; Windows: winget install ffmpeg"
        )
    out = out_dir / f"{media_path.stem}.asr.mp3"
    try:
        _run_ffmpeg(media_path, out)
    except subprocess.CalledProcessError as e:
        # ffmpeg 自己已经把具体原因打到了 stderr（-loglevel error）
        raise SubtitlerError(
            f"ffmpeg failed to extract audio from {media_path} (exit code {e.returncode})"
        ) from e
    return out


def _run_ffmpeg(media_path: Path, out: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(media_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "48k",
            str(out),
        ],
        check=True,
    )
