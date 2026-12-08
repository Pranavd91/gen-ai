import os
from dotenv import load_dotenv
from mem0 import Memory

load_dotenv()

config = {
    "llm": {
        "provider": "ollama",
        "config": {
            "model": "llama3.1:8b",  # Change to any model from `ollama list`
            "temperature": 0,
            "max_tokens": 2000,
            "ollama_base_url": "http://localhost:11434",
        },
    },
    "embedder": {
        "provider": "ollama",
        "config": {
            "model": "nomic-embed-text:latest",
            "ollama_base_url": "http://localhost:11434",
        },
    },
    "vector_store": {
        "provider": "qdrant",
        "config": {
            "collection_name": "ai_agent_memory_ollama",  # Fresh collection for 768-dim nomic-embed-text
            "path": "./qdrant_memory_db",
            "embedding_model_dims": 768,
            "on_disk": True,
        },
    },
}

memory = Memory.from_config(config)

def get_user_memories(query: str, user_id: str = "pranav") -> str:
    results = memory.search(query=query, filters={"user_id": user_id}, limit=5)
    memories = [item["memory"] for item in results.get("results", [])]
    return "\n".join(f"- {m}" for m in memories)

def save_interaction(user_msg: str, assistant_msg: str, user_id: str = "pranav") -> None:
    memory.add(
        [
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": assistant_msg},
        ],
        user_id=user_id,
    )
