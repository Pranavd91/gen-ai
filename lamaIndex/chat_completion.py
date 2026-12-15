from config import llm
from llama_index.core.llms import ChatMessage

messages = [
    ChatMessage(
        role="system",
        content="You are a senior AI engineer."
    ),
    ChatMessage(
        role="user",
        content="Explain HNSW with an example."
    )
]

response = llm.chat(messages)

print(response.message.content)