import os
from dotenv import load_dotenv
from llama_index.core import VectorStoreIndex
from llama_index.embeddings.fastembed import FastEmbedEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

load_dotenv()

COLLECTION_NAME = "it-issues"

embed_model = FastEmbedEmbedding(
    model_name="BAAI/bge-small-en-v1.5"
)

client = QdrantClient(
    url=os.environ.get("VECTOR_DB_URL"),
    api_key=os.environ.get("VECTOR_DB_API_KEY"),
)

vector_store = QdrantVectorStore(
    client=client,
    collection_name=COLLECTION_NAME,
    enable_hybrid=True,
    fastembed_sparse_model="Qdrant/bm25",  # <--- Match the ingestion sparse model
)

index = VectorStoreIndex.from_vector_store(
    vector_store=vector_store,
    embed_model=embed_model,
)

retriever = index.as_retriever(
    vector_store_query_mode="hybrid",
    similarity_top_k=5,
    sparse_top_k=5,
)

results = retriever.retrieve("What is the leave policy?")

for result in results:
    print(f"Score: {result.score:.4f}")
    print(result.node.get_content())
    print("-" * 40)

client.close()
