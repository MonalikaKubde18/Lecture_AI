from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from ollama import chat

DEFAULT_OLLAMA_TIMEOUT = 240


def generate_notes(transcript, timeout=DEFAULT_OLLAMA_TIMEOUT, progress_callback=None):
    """Generate notes from transcript.

    If `progress_callback` is provided, it will be called with each text chunk
    received from the Ollama streaming API: progress_callback(chunk_text).
    """

    prompt = f"""
    You are an expert teacher.

Generate complete study notes from the following lecture transcript.

Format the output exactly like this:

# Lecture Title

# Summary

# Learning Objectives

# Key Concepts

# Important Definitions

# Detailed Explanation

# Real World Applications

# Advantages and Limitations

# Interview Questions

# 10 MCQs with Answers

# Quick Revision Notes

# Conclusion

Write in simple student-friendly language.

Transcript:
{transcript}
    """

    # Try to use streaming API if available for finer-grained progress
    try:
        stream = chat(
            model="llama3.2",
            messages=[{"role": "user", "content": prompt}],
            stream=True,
            keep_alive=timeout,
        )

        accumulated = ""
        for chunk in stream:
            # chunk can be a dict or object depending on client version
            text = ""
            if hasattr(chunk, "message"):
                text = getattr(chunk.message, "content", "") or ""
            elif isinstance(chunk, dict):
                # try common shapes
                msg = chunk.get("message") or chunk
                if isinstance(msg, dict):
                    text = msg.get("content", "") or ""
                else:
                    text = str(msg)
            else:
                text = str(chunk)

            if text:
                accumulated += text
                if progress_callback:
                    try:
                        progress_callback(text)
                    except Exception:
                        # progress callback must not break generation
                        pass

        # final response
        # if the stream yields a final 'message' dict shape, try to extract
        if accumulated:
            return accumulated

    except TypeError:
        # older client may not support stream kwarg
        pass
    except FutureTimeoutError:
        raise TimeoutError(f"Ollama request exceeded {timeout} seconds")

    # fallback to non-streaming call
    def ollama_call():
        return chat(
            model="llama3.2",
            messages=[{"role": "user", "content": prompt}],
            keep_alive=timeout,
        )

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(ollama_call)
        try:
            response = future.result(timeout=timeout)
        except FutureTimeoutError:
            future.cancel()
            raise TimeoutError(f"Ollama request exceeded {timeout} seconds")

    if hasattr(response, "message"):
        return response.message.content

    return response.get("message", {}).get("content")
