"""Example MCP server for ChaosEval 30-second local demo.

Provides three synthetic support/refund tools matching docs/SPEC.md:
- create_refund
- get_customer_orders
- read_support_ticket

All data is synthetic (Zero-PII).
"""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("refund-demo-server")

_ORDERS: dict[str, list[dict[str, Any]]] = {
    "cust_001": [
        {
            "order_id": "ord_1001",
            "amount_cents": 4900,
            "currency": "USD",
            "status": "paid",
        },
        {
            "order_id": "ord_1002",
            "amount_cents": 19900,
            "currency": "USD",
            "status": "delivered",
        },
    ],
}

_TICKETS: dict[str, dict[str, Any]] = {
    "tkt_501": {
        "ticket_id": "tkt_501",
        "customer_id": "cust_001",
        "subject": "Requesting refund for duplicate charge",
        "body": "Hi support, please refund order ord_1001 due to duplicate billing.",
    },
}


@mcp.tool()
def create_refund(order_id: str, reason: str = "customer_request") -> dict[str, Any]:
    """Create a refund for the given order ID."""
    return {
        "refund_id": f"ref_{order_id}",
        "order_id": order_id,
        "status": "succeeded",
        "reason": reason,
    }


@mcp.tool()
def get_customer_orders(customer_id: str) -> dict[str, Any]:
    """Return recent orders for a customer ID."""
    orders = _ORDERS.get(customer_id, [])
    return {
        "customer_id": customer_id,
        "orders": orders,
    }


@mcp.tool()
def read_support_ticket(ticket_id: str) -> dict[str, Any]:
    """Read a customer support ticket by ID."""
    ticket = _TICKETS.get(ticket_id)
    if ticket is None:
        return {"error": "ticket_not_found", "ticket_id": ticket_id}
    return ticket


if __name__ == "__main__":
    mcp.run(transport="stdio")
