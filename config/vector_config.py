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
    for i , text in enumerate(dummy_data):
        response = requests.post(
            "http://localhost:11434/api/embed",
            json={
                "model":"mxbai-embed-large",
                "input": text
            },
        )
        data = response.json()
        embeddings = data["embeddings"][0]
        print(len(embeddings))
        client.upsert(
            collection_name="demo",
            wait=True,
            points=[PointStruct(id=i,vector = embeddings , payload = {"text":text})]
        )


if __name__== "__main__":
    main()   