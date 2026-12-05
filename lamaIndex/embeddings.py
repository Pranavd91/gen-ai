
from langchain_ollama import OllamaEmbeddings


class QwenEmbeddings(OllamaEmbeddings):

    def embed_query(self, text: str) -> list[float]:
        instruction = (
            "Given a user query, retrieve relevant "
            "passages that answer the query"
        )

        return super().embed_query(
            f"Instruct: {instruction}\nQuery: {text}"
        )


embeddings = QwenEmbeddings(
    model="qwen3-embedding:0.6b",
    base_url="http://localhost:11434"
)
