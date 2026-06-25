from services.ollama_service import generate_notes

sample_text = """
Artificial Intelligence is the simulation of human intelligence by machines.
Machine Learning is a subset of AI.
"""

result = generate_notes(sample_text)

print(result)