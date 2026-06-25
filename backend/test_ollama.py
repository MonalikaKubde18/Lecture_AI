from ollama import chat

response = chat(
    model="llama3.2",
    messages=[
        {
            "role": "user",
            "content": "Explain Artificial Intelligence in 2 lines."
        }
    ]
)

print(response["message"]["content"])