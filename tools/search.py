import os
from tavily import TavilyClient

def web_search(query: str) -> list[dict]:
    client = TavilyClient(api_key=os.environ.get("TAVILY_API_KEY"))
    response = client.search(query=query, max_results=3)
    return [
        {
            "title": r["title"],
            "url": r["url"],
            "content": r["content"],
        }
        for r in response.get("results", [])
    ]

TAVILY_SEARCH_SCHEMA = {
    "type": "function",
    "function": {
        "name": "tavily_search",
        "description": "Search the live internet using Tavily by passing a search query string.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query to look up on the web",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}