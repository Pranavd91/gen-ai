from qdrant_client import QdrantClient, models
from qdrant_client.models import PointStruct, VectorParams,Distance
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.node_parser import SemanticSplitterNodeParser
from llama_index.core import Document
from transformers import AutoTokenizer
from pathlib import Path
import requests
from dotenv import load_dotenv
import os
import json

load_dotenv()

COLLECTION_NAME = "movies"
MAX_TOKEN = 512
VECTOR_SIZE = 1024
tokenizer = AutoTokenizer.from_pretrained("mixedbread-ai/mxbai-embed-large-v1")

client = QdrantClient(
    url=os.environ.get("VECTOR_DB_URL"),
    api_key=os.environ.get("VECTOR_DB_API_KEY"),
    #cloud_inference=True,
)
client.delete_collection(collection_name=COLLECTION_NAME)

if not client.collection_exists(collection_name=COLLECTION_NAME):
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(
            size=VECTOR_SIZE,distance=Distance.COSINE
        )
    )
    
embed_model = OllamaEmbedding(
    model_name="mxbai-embed-large",
    base_url="http://localhost:11434",
)

def create_embeddings(text: str) -> list[float]:
    response = requests.post(
            "http://localhost:11434/api/embed",
            json={
                "model": "mxbai-embed-large",
                "input": text
            },
        )
    response.raise_for_status()
    embeddings = response.json()["embeddings"][0]
    print(f"Tokens sent: {len(text)} | Embedding dimensions: {len(embeddings)}")
    return embeddings

def fixed_size_chunks(text: str, size: int = 512) -> list[str]:
    "Split the text into fixed size chunks"
    tokens = tokens = tokenizer.encode(text, add_special_tokens=False)
    return [
        tokenizer.decode(tokens, skip_special_tokens=True) 
        for i in range(0,len(tokens),size)
    ]
    
def semantic_splitter(text:str):
    
    semantic_splitter = SemanticSplitterNodeParser(
        buffer_size=1,
        breakpoint_percentile_threshold=95,
        embed_model=embed_model,
    )
    doc = Document(text=text)
    nodes = semantic_splitter.get_nodes_from_documents([doc])
    return [n.text for n in nodes]

points = []
idx = 0
raw_content = Path("knowledge_base/movie.txt").read_text(encoding="utf-8")
raw_content = Path("knowledge_base/movie.txt").read_text(encoding="utf-8")
movies = json.loads(raw_content)
for movie in movies:
    for chunk in semantic_splitter(movie["description"]):
        points.append(
            PointStruct(
                id=idx,
                vector= create_embeddings(chunk),
                payload={**movie,"chunk":chunk,"chunking":"semantic"}
            )
        )
        idx +=1
        
client.upload_points(collection_name=COLLECTION_NAME,points=points)
print(f"Uploaded {idx}")