import logging
from pathlib import Path

from ..models import Segment, Transcript, Word

logger = logging.getLogger(__name__)


class LocalWhisperTranscriber:
    def __init__(self, model: str = "small"):
        self.model_name = model

    def transcribe(self, media_path: Path, language: str | None) -> Transcript:
        from faster_whisper import WhisperModel

        logger.info("Loading model %s ...", self.model_name)
        model = WhisperModel(self.model_name, device="auto", compute_type="int8")
        segments, info = model.transcribe(
            str(media_path), language=language, vad_filter=True, word_timestamps=True
        )
        logger.info(
            "Detected language: %s (confidence %.2f)",
            info.language,
            info.language_probability,
        )
        logger.info("Transcribing ...")
        return Transcript(
            language=info.language,
            segments=(
                Segment([Word(w.start, w.end, w.word) for w in seg.words or []])
                for seg in segments
            ),
        )
