import os
import re

# Set telemetry opt-out BEFORE importing deepeval
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"

from deepeval.metrics import AnswerRelevancyMetric
from deepeval.models import OllamaModel
from deepeval.test_case import LLMTestCase
from openai import OpenAI

from deepeval import evaluate

# Option A: Use local Ollama DeepSeek as the DeepEval judge
JUDGE_MODEL = OllamaModel(
    model="llama3.1:8b",
    base_url="http://localhost:11434",
)
# Option B: If you already configured JUDGE_MODEL in config.models, keep:
# from config.models import JUDGE_MODEL


def generate_answer(question: str) -> str:
    client = OpenAI(
        api_key="ollama",  # Required by OpenAI SDK, ignored by local Ollama
        base_url="http://localhost:11434/v1",
    )

    response = client.chat.completions.create(
        model="llama3.1:8b",
        messages=[
            {"role": "system", "content": "You are a helpful technical assistant."},
            {"role": "user", "content": question},
        ],
        temperature=0,
    )

    raw_output = response.choices[0].message.content or ""

    # Strip DeepSeek-R1's internal <think>...</think> block before evaluation
    clean_output = re.sub(r"<think>.*?</think>\s*", "", raw_output, flags=re.DOTALL)
    return clean_output.strip()


if __name__ == "__main__":
    question = "Explain Snowflake Time Travel."
    answer = generate_answer(question)

    test_case = LLMTestCase(input=question, actual_output=answer)

    evaluate(
        test_cases=[test_case],
        metrics=[AnswerRelevancyMetric(threshold=0.8, model=JUDGE_MODEL)],
    )
