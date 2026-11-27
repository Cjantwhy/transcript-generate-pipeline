import shutil
import subprocess
from pathlib import Path


def extract_audio(media_path: Path, out_dir: Path) -> Path:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError(
            "API transcription needs ffmpeg to extract audio. "
            "Mac: brew install ffmpeg; Windows: winget install ffmpeg"
        )
    out = out_dir / f"{media_path.stem}.asr.mp3"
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
    return out
