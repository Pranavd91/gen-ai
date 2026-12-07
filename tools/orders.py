def get_order_status(order_id: str) -> dict:
    # Your existing order lookup logic
    return {"order_id": order_id, "status": "Shipped"}

ORDER_STATUS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_order_status",
        "description": "Retrieve the status of an order",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"}
            },
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
}