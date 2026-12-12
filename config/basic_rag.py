import requests
from dotenv import load_dotenv
import os
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

load_dotenv()

COLLECTION_NAME= "demo"
VECTOR_SIZE = 1024

client = QdrantClient(
    url=os.environ.get("VECTOR_DB_URL"),
    api_key=os.environ.get("VECTOR_DB_API_KEY"),
)
client.delete_collection(collection_name=COLLECTION_NAME)

if not client.collection_exists(collection_name=COLLECTION_NAME):
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(
            size=VECTOR_SIZE,distance=Distance.COSINE
        )
    )


def generate_response(prompt: str):
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": "gemma3:12b-it-qat",
            "prompt": prompt,
            "stream": False
        }
    )
    return response.json()["response"]


def main():
    
    prompt = input("Enter a prompt: ")
  
    adjusted_prompt = f"Represent this sentence for searching relevant passages: {prompt}"

    response = requests.post(
        "http://localhost:11434/api/embed",
        json={"model": "mxbai-embed-large", "input": adjusted_prompt},
    )
    data = response.json()
    embeddings = data["embeddings"][0]
    
    results = client.query_points(
        collection_name="demo",
        query=embeddings,
        with_payload=True,
        limit=2
    )

    relevant_passages = "\n".join([f"- {point.payload['text']}" for point in results.points])

    augmented_prompt = f"""
      The following are relevant passages: 
      <retrieved-data>
      {relevant_passages}
      </retrieved-data>
      
      Here's the original user prompt, answer with help of the retrieved passages:
      <user-prompt>
      {prompt}
      </user-prompt>
    """

    response = generate_response(augmented_prompt)
    print(response)



if __name__ == "__main__":
    main()
