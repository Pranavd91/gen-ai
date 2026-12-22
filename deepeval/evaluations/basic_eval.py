from deepeval.metrics import AnswerRelevancyMetric
from deepeval.test_case import LLMTestCase

from config.models import JUDGE_MODEL
from deepeval import evaluate

test_case = LLMTestCase(
    input="What is Snowflake?",
    actual_output=(
        "Snowflake is a cloud-based data platform for analytics and data warehousing."
    ),
)

metric = AnswerRelevancyMetric(threshold=0.7, model=JUDGE_MODEL, include_reason=True)

evaluate(test_cases=[test_case], metrics=[metric])
