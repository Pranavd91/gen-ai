import json
import os
from dotenv import load_dotenv
from groq import Groq

from tools import AVAILABLE_TOOLS, TOOLS_SCHEMA
from tools.schemas import MovieInfoResponse

load_dotenv()

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

messages = [
    {
        "role": "system",
        "content": "You have access to get_movie_info, tavily_search, and get_order_status. Use get_movie_info for movie details. Never call web_search or web_open.",
    },
    {
        "role": "user",
        "content": "Tell me about the Jitendra Kumar.",
    }
]

while True:
    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=messages,
        tools=TOOLS_SCHEMA,
        tool_choice="auto",
    )

    response_message = response.choices[0].message
    messages.append(response_message)

    # Stop looping once the model gives a final answer without calling tools
    if not response_message.tool_calls:
        print(response_message.content)
        break

    for tool_call in response_message.tool_calls:
        func_name = tool_call.function.name
        func = AVAILABLE_TOOLS.get(func_name)
        if not func:
            raise ValueError(f"Unknown tool: {func_name}")

        args = json.loads(tool_call.function.arguments)
        result = func(**args)
        
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "name": func_name,
            "content": json.dumps(result),
        })
        #print(messages)


structured_response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=messages,
    response_format={
        "type": "json_schema",
        "json_schema": {
            "name": "movie_info_response",
            "schema": MovieInfoResponse.model_json_schema(),
        },
    },
)

movie = MovieInfoResponse.model_validate_json(
    structured_response.choices[0].message.content
)
print(movie.model_dump_json(indent=2))