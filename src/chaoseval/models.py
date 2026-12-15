"""Core Pydantic data models and interceptor contracts for ChaosEval."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, Field


class TraceDirection(StrEnum):
    """Direction of a JSON-RPC 2.0 message passing through the proxy."""

    CLIENT_TO_SERVER = "client_to_server"
    SERVER_TO_CLIENT = "server_to_client"


class TraceEvent(BaseModel):
    """Single sanitized JSON-RPC 2.0 event recorded by the Recorder."""

    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    protocol: str = "mcp"
    direction: TraceDirection
    jsonrpc_id: str | int | None = None
    method: str | None = None
    tool_name: str | None = None
    latency_ms: float | None = None
    fault_applied: str | None = None
    is_error: bool = False
    payload: dict[str, Any] | str


class InterceptContext(BaseModel):
    """Context passed to fault/mutation hooks for an in-flight MCP call."""

    jsonrpc_id: str | int | None = None
    method: str | None = None
    tool_name: str | None = None
    call_index: int = 0
    request_payload: dict[str, Any] = Field(default_factory=dict)


class InterceptResult(BaseModel):
    """Result returned by a response hook.

    If `raw_bytes` is set, those exact bytes (plus trailing newline if omitted)
    are forwarded to the client — enabling Milestone 2 faults like truncated JSON.
    Otherwise `payload` is serialized to compact JSON-RPC 2.0.
    """

    payload: dict[str, Any] | None = None
    raw_bytes: bytes | None = None
    fault_applied: str | None = None


class ResponseInterceptor(Protocol):
    """Extension hook for Milestone 2 Chaos Fault Engine."""

    async def on_response(
        self,
        context: InterceptContext,
        response: dict[str, Any],
    ) -> InterceptResult | None:
        """Optionally mutate an upstream JSON-RPC response before forwarding."""
        ...
