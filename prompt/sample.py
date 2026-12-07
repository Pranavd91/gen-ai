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
            You are a Python programming teacher.
            Explain concepts using simple examples.
            Include a short code snippet.
            """,
        },
        {"role": "user", "content": "Explain Python for loops."},
    ],
)

print(response.choices[0].message.content)
