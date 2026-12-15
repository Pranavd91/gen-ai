from config import llm

response = llm.complete(
    "Explain Retrieval Augmented Generation."
)

print(response.text)