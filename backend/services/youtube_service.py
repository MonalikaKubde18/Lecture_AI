import os
import yt_dlp
from uuid import uuid4


def download_audio(youtube_url):
    os.makedirs("uploads", exist_ok=True)
    token = uuid4().hex
    output_file = os.path.join("uploads", f"youtube_audio_{token}.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_file,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([youtube_url])

    for file in os.listdir("uploads"):
        if file.startswith(f"youtube_audio_{token}"):
            return os.path.join("uploads", file)

    return None
