from pathlib import Path
from typing import Protocol

from ..models import Transcript


class Transcriber(Protocol):

    def transcribe(self, media_path: Path, language: str | None) -> Transcript: ...
