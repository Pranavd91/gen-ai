import os

from dotenv import load_dotenv

from llama_index.core import Settings
from llama_index.llms.groq import Groq

from llama_index.embeddings.huggingface import (
    HuggingFaceEmbedding
)

load_dotenv()

llm = Groq(
    model=os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-20b"
    ),
    api_key=os.environ["GROQ_API_KEY"],
    temperature=0.1,
    context_window=131072,
    max_tokens=4096,
    additional_kwargs={
        "reasoning_effort": "low"
    }
)

embed_model = HuggingFaceEmbedding(
    model_name="BAAI/bge-small-en-v1.5",
    device="cpu"
)

Settings.llm = llm
Settings.embed_model = embed_model

Settings.chunk_size = 384
Settings.chunk_overlap = 50