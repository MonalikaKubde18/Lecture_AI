from services.youtube_service import download_audio
from services.whisper_service import transcribe_audio

url = input("Enter YouTube URL: ")

audio_file = download_audio(url)

print("\nAudio Downloaded:")
print(audio_file)

result = transcribe_audio(audio_file)

print("\nTranscript:")
print(result["transcript"][:1000])