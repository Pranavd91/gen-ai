import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[
        {
            "role": "system",
            "content": """
            Before returning the answer, check:
            - Does it handle zero?
            - Does it handle negative numbers?
            - Is the syntax correct?

             write in the local file.
            """,
        },
        {"role": "user", "content": "Write a Python function to calculate factorial."},
    ],
)

print(response.choices[0].message.content)
