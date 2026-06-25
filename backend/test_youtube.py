from services.youtube_service import download_audio

url = input("Enter YouTube URL: ")

audio_file = download_audio(url)

print(audio_file)