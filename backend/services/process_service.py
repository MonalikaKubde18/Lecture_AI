import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from datetime import datetime

from services.whisper_service import transcribe_audio
from services.ollama_service import generate_notes
from services.pdf_service import generate_pdf
from services.youtube_service import download_audio
from services.event_service import publish_update

logger = logging.getLogger(__name__)
EXPORT_FOLDER = "exports"
LECTURE_DATA_FOLDER = "lecture_data"
os.makedirs(EXPORT_FOLDER, exist_ok=True)
os.makedirs(LECTURE_DATA_FOLDER, exist_ok=True)

job_executor = ThreadPoolExecutor(max_workers=2)
jobs = {}
jobs_lock = threading.Lock()


def _now_iso():
    return datetime.utcnow().isoformat() + "Z"


def update_job(job_id, stage=None, status=None, error=None, result=None, progress=None):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return
        if stage is not None:
            job["stage"] = stage
        if status is not None:
            job["status"] = status
        if error is not None:
            job["error"] = error
        if result is not None:
            job["result"] = result
        if progress is not None:
            job["progress"] = int(progress)
        job["last_update"] = _now_iso()

    publish_update(job_id, "status", {
        "stage": job.get("stage"),
        "status": job.get("status"),
        "progress": job.get("progress", 0),
        "last_update": job.get("last_update"),
        "error": job.get("error"),
        "result": job.get("result") if job.get("status") == "completed" else None,
    })


def create_job(step_message):
    job_id = uuid4().hex
    with jobs_lock:
        jobs[job_id] = {
            "status": "processing",
            "stage": step_message,
            "error": None,
            "result": None,
            "progress": 0,
            "last_update": _now_iso(),
        }
    return job_id


def get_job_status(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return None
        # return a shallow copy to avoid accidental external mutation
        return dict(job)


def save_lecture_assets(transcript, notes):
    with open(os.path.join(LECTURE_DATA_FOLDER, "transcript.txt"), "w", encoding="utf-8") as f:
        f.write(transcript)
    with open(os.path.join(LECTURE_DATA_FOLDER, "notes.txt"), "w", encoding="utf-8") as f:
        f.write(notes)


def write_pdf_copy(src_path, job_id):
    export_path = os.path.join(EXPORT_FOLDER, f"lecture_notes_{job_id}.pdf")
    with open(src_path, "rb") as source_file, open(export_path, "wb") as target_file:
        target_file.write(source_file.read())
    return export_path


def process_audio(file_path, job_id):
    try:
        logger.info("[%s] Transcribing audio", job_id)
        update_job(job_id, stage="Transcribing Audio...", progress=20)

        transcript_data = transcribe_audio(file_path)
        transcript = transcript_data["transcript"]

        logger.info("[%s] Generating notes", job_id)
        update_job(job_id, stage="Generating AI Notes...", progress=60)

        # create a callback to receive text chunks from Ollama and update progress
        def _ollama_progress_cb():
            total_chars = 0

            def _cb(chunk_text):
                nonlocal total_chars
                total_chars += len(chunk_text or "")
                # Map chars to progress: start at 60, allow up to 90 during generation
                # Increase ~1% per 200 chars (tunable)
                computed = 60 + min(30, int(total_chars / 200))
                update_job(job_id, stage="Generating AI Notes...", progress=computed)
                publish_update(job_id, "notes", {"chunk": chunk_text or ""})

            return _cb

        notes = generate_notes(transcript, progress_callback=_ollama_progress_cb())

        logger.info("[%s] Saving lecture assets", job_id)
        update_job(job_id, stage="Saving Assets...", progress=80)
        save_lecture_assets(transcript, notes)

        logger.info("[%s] Creating PDF", job_id)
        update_job(job_id, stage="Creating PDF...", progress=90)

        temp_pdf_path = os.path.join(EXPORT_FOLDER, f"lecture_notes_{job_id}_tmp.pdf")
        generate_pdf(temp_pdf_path, "Lecture Notes", transcript, notes)
        pdf_path = write_pdf_copy(temp_pdf_path, job_id)

        result = {
            "transcript": transcript,
            "notes": notes,
            "pdf_file": pdf_path,
            "language": transcript_data.get("language"),
            "duration": transcript_data.get("duration")
        }

        logger.info("[%s] Completed", job_id)
        update_job(job_id, result=result, status="completed", stage="Completed.", progress=100)
    except Exception as exc:
        error_message = str(exc)
        logger.exception("[%s] Job failed: %s", job_id, error_message)
        update_job(job_id, status="failed", stage="Processing failed.", error=error_message, progress=0)


def process_youtube_audio(youtube_url, job_id):
    try:
        logger.info("[%s] Downloading YouTube audio: %s", job_id, youtube_url)
        update_job(job_id, stage="Downloading Audio...", progress=5)

        audio_file = download_audio(youtube_url)
        if not audio_file:
            raise ValueError("Failed to download audio from YouTube")

        logger.info("[%s] Audio downloaded to %s", job_id, audio_file)
        process_audio(audio_file, job_id)
    except Exception as exc:
        error_message = str(exc)
        logger.exception("[%s] YouTube job failed: %s", job_id, error_message)
        update_job(job_id, status="failed", stage="Processing failed.", error=error_message, progress=0)
