import logging
from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)
logger.info("Loading Whisper model...")

model = WhisperModel(
    "tiny",
    device="cpu",
    compute_type="int8"
)

logger.info("Whisper model loaded")


def transcribe_audio(file_path):
    segments, info = model.transcribe(file_path)
    transcript = " ".join(segment.text.strip() for segment in segments if segment.text)

    return {
        "transcript": transcript.strip(),
        "language": info.language,
        "duration": info.duration
    }
