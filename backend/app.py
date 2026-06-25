import json
import logging
import os
import queue
from uuid import uuid4
from werkzeug.utils import secure_filename
from flask import Flask, request, jsonify, send_file, Response
from flask_cors import CORS
from services.process_service import (
    create_job,
    get_job_status,
    process_audio,
    process_youtube_audio,
    job_executor,
    EXPORT_FOLDER,
)
from services.event_service import add_subscriber, remove_subscriber

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("LectureAI")


@app.route("/")
def home():
    return """
    <h2>Lecture AI Upload Test</h2>

    <form action="/upload" method="post" enctype="multipart/form-data">
        <input type="file" name="file">
        <button type="submit">Upload</button>
    </form>
    """


@app.route("/upload", methods=["POST"])
def upload_audio():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Uploaded file has no filename"}), 400

    filename = secure_filename(file.filename)
    file_path = os.path.join(UPLOAD_FOLDER, f"{uuid4().hex}_{filename}")
    file.save(file_path)

    job_id = create_job("Uploading file...")
    job_executor.submit(process_audio, file_path, job_id)

    return jsonify({"job_id": job_id})


@app.route("/youtube", methods=["POST"])
def youtube_notes():
    data = request.get_json(force=True)
    if not data or "url" not in data:
        return jsonify({"error": "YouTube URL is required"}), 400

    youtube_url = data["url"].strip()
    if not youtube_url:
        return jsonify({"error": "YouTube URL cannot be empty"}), 400

    job_id = create_job("Starting YouTube processing...")
    job_executor.submit(process_youtube_audio, youtube_url, job_id)

    return jsonify({"job_id": job_id})


@app.route("/status/<job_id>")
def status(job_id):
    job = get_job_status(job_id)

    if not job:
        return jsonify({"error": "Job not found"}), 404

    response = {
        "job_id": job_id,
        "status": job["status"],
        "stage": job.get("stage"),
        "progress": job.get("progress", 0),
        "last_update": job.get("last_update"),
        "error": job.get("error")
    }

    if job.get("status") == "completed" and job.get("result"):
        response.update(job["result"])

    return jsonify(response)


@app.route("/stream-status/<job_id>")
def stream_status(job_id):
    job = get_job_status(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    def event_stream(q):
        try:
            while True:
                event_type, payload = q.get()
                if payload is None:
                    continue
                yield f"event: {event_type}\n"
                yield f"data: {json.dumps(payload)}\n\n"
        finally:
            remove_subscriber(job_id, q)

    def stream():
        q = queue.Queue()
        add_subscriber(job_id, q)
        # send initial status immediately
        initial_payload = {
            "stage": job.get("stage"),
            "status": job.get("status"),
            "progress": job.get("progress", 0),
            "last_update": job.get("last_update"),
            "error": job.get("error"),
            "result": job.get("result") if job.get("status") == "completed" else None,
        }
        yield f"event: status\n"
        yield f"data: {json.dumps(initial_payload)}\n\n"
        yield from event_stream(q)

    return Response(stream(), mimetype="text/event-stream")


@app.route("/download-pdf")
def download_pdf():
    job_id = request.args.get("job_id")
    if job_id:
        pdf_path = os.path.join(EXPORT_FOLDER, f"lecture_notes_{job_id}.pdf")
    else:
        pdf_path = os.path.join(EXPORT_FOLDER, "lecture_notes.pdf")

    if not os.path.exists(pdf_path):
        return jsonify({"error": "PDF not found"}), 404

    return send_file(pdf_path, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True, threaded=True)
