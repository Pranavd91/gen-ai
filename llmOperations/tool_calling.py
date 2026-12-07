import json
import os
from dotenv import load_dotenv
from groq import Groq
from pathlib import Path

from tools.orders import get_order_status

load_dotenv()

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# 1. Nest tool details inside a "function" key
tools = [{
    "type": "function",
    "function": {
        "name": "get_order_status",
        "description": "Retrieve the status of an order",
        "parameters": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
}]

messages = [{"role": "user", "content": "What is the status of ORD101?"}]

# 2. Use `messages=` instead of `input=`
response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=messages,
    tools=tools,
)

response_message = response.choices[0].message
messages.append(response_message)

# 3. Parse `tool_calls` and append results with `role: "tool"`
if response_message.tool_calls:
    for tool_call in response_message.tool_calls:
        if tool_call.function.name != "get_order_status":
            raise ValueError("Unknown tool")

        args = json.loads(tool_call.function.arguments)
        result = get_order_status(args["order_id"])

        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "name": tool_call.function.name,
            "content": json.dumps(result),
        })

    final_response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=messages,
    )
    print(final_response.choices[0].message.content)
else:
    print(response_message.content)