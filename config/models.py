import os

from deepeval.models import LocalModel
from dotenv import load_dotenv

load_dotenv()

APP_MODEL = LocalModel(
    model="openai/gpt-oss-120b",
    base_url="https://api.groq.com/openai/v1",
    api_key=os.environ["JUDGE_API_KEY"],
)
JUDGE_MODEL = LocalModel(
    model="qwen/qwen3.8-27b",
    base_url="https://api.groq.com/openai/v1",
    api_key=os.environ["JUDGE_API_KEY"],
)
