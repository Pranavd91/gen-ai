import os

from dotenv import load_dotenv
from llama_index.core import (
    SimpleDirectoryReader,
    StorageContext,  # <--- Required to connect Qdrant
    VectorStoreIndex,
)
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.fastembed import FastEmbedEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

load_dotenv()

COLLECTION_NAME = "it-issues"

client = QdrantClient(
    url=os.environ.get("VECTOR_DB_URL"),
    api_key=os.environ.get("VECTOR_DB_API_KEY"),
)

# Delete existing collection so LlamaIndex recreates it cleanly with 384 dims + sparse vectors
if client.collection_exists(collection_name=COLLECTION_NAME):
    client.delete_collection(collection_name=COLLECTION_NAME)

documents = SimpleDirectoryReader("knowledge_base").load_data()

embed_model = FastEmbedEmbedding(
    model_name="BAAI/bge-small-en-v1.5"  # Outputs 384 dimensions
)

vector_store = QdrantVectorStore(
    client=client,
    collection_name=COLLECTION_NAME,
    enable_hybrid=True,
    fastembed_sparse_model="Qdrant/bm25",
)

# Wrap vector_store in StorageContext so LlamaIndex actually writes to Qdrant
storage_context = StorageContext.from_defaults(vector_store=vector_store)

index = VectorStoreIndex.from_documents(
    documents,
    storage_context=storage_context,  # <--- Use storage_context, NOT vector_store=
    embed_model=embed_model,
    transformations=[
        SentenceSplitter(
            chunk_size=512,
            chunk_overlap=50,
        )
    ],
    show_progress=True,
)

print("Document saved successfully.")
client.close()
