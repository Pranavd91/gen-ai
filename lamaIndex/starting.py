import logging
from dotenv import load_dotenv
from llama_index.core import Settings
from embeddings import embeddings
from langchain_groq import ChatGroq


for noisy_logger in ("httpx","llama_index"):
    logging.getLogger(noisy_logger).setLevel(logging.WARNING)

load_dotenv()

# llm = ChatGroq(
#     model="openai/gpt-oss-20b",
#     temperature=0
# )

Settings.llm = ChatGroq