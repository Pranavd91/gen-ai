from tools.orders import ORDER_STATUS_SCHEMA, get_order_status
from tools.search import TAVILY_SEARCH_SCHEMA, web_search
from tools.schemas import MovieInfoResponse

AVAILABLE_TOOLS = {
    "get_order_status": get_order_status,
    "tavily_search": web_search,
}

TOOLS_SCHEMA = [
    ORDER_STATUS_SCHEMA,
    TAVILY_SEARCH_SCHEMA,
]

__all__ = [
    "AVAILABLE_TOOLS",
    "TOOLS_SCHEMA",
    "MovieInfoResponse",
    "get_order_status",
    "web_search",
]