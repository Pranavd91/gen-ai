import requests
from dotenv import load_dotenv
import os
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams,Distance


load_dotenv()

COLLECTION_NAME= "demo"
VECTOR_SIZE = 1024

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
dummy_data = [
        "My Name is Pranav",
        "I live in India",
        "My hobby is Agriculture"
]    

def main():
    response = requests.post(
        "http://localhost:11434/api/embed",
        json={
            "model": "mxbai-embed-large",
            "input": dummy_data
        },
    )
    embeddings = response.json()["embeddings"]
    
    points = [
        PointStruct(id=i, vector=emb, payload={"text": text})
        for i, (text, emb) in enumerate(zip(dummy_data, embeddings))
    ]

    client.upsert(
        collection_name=COLLECTION_NAME,
        wait=True,
        points=points
    )


if __name__== "__main__":
    main()   