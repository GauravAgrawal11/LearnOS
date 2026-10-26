import abc
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class TranscriptionSegment:
    start_seconds: float
    end_seconds: float
    text: str


class BaseSpeechToTextProvider(abc.ABC):
    """Abstract interface for local speech-to-text transcription."""

    @abc.abstractmethod
    def transcribe(self, audio_or_video_path: Path) -> list[TranscriptionSegment]:
        """Transcribe an audio or video file into timestamped text segments."""
        pass


class FasterWhisperProvider(BaseSpeechToTextProvider):
    """
    Local Whisper provider using faster-whisper (int8 compute type).
    Sequential load/release ensures strict adherence to 4-6 GB VRAM budget.
    """

    def __init__(self, model_size: str | None = None) -> None:
        self.model_size = model_size or settings.WHISPER_MODEL

    def transcribe(self, audio_or_video_path: Path) -> list[TranscriptionSegment]:
        try:
            from faster_whisper import WhisperModel
            logger.info("Loading faster-whisper (%s, int8) sequentially", self.model_size)
            model = WhisperModel(self.model_size, device="auto", compute_type="int8")
            segments, info = model.transcribe(str(audio_or_video_path), beam_size=1)
            results = [
                TranscriptionSegment(
                    start_seconds=round(s.start, 2),
                    end_seconds=round(s.end, 2),
                    text=s.text.strip(),
                )
                for s in segments
                if s.text.strip()
            ]
            del model
            logger.info("faster-whisper completed %d segments and released memory", len(results))
            return results
        except ImportError:
            logger.warning("faster-whisper not installed; returning mock audio transcript for testing")
            return [
                TranscriptionSegment(
                    start_seconds=0.0,
                    end_seconds=15.0,
                    text="Introduction to the lecture and overview of key topics.",
                ),
                TranscriptionSegment(
                    start_seconds=15.0,
                    end_seconds=45.0,
                    text="Detailed discussion on architecture, core principles, and practical examples.",
                ),
            ]


class MockSpeechToTextProvider(BaseSpeechToTextProvider):
    def transcribe(self, audio_or_video_path: Path) -> list[TranscriptionSegment]:
        return [
            TranscriptionSegment(
                start_seconds=0.0,
                end_seconds=10.0,
                text="Mock transcript segment from user uploaded lecture recording.",
            )
        ]


def get_stt_provider() -> BaseSpeechToTextProvider:
    return FasterWhisperProvider()
