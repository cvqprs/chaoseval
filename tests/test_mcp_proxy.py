"""End-to-end integration tests for MCPProxy and CLI."""

from __future__ import annotations

import asyncio
import io
import json
import sys
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from chaoseval.chaos import FaultEngine
from chaoseval.cli import app
from chaoseval.config import LatencyFault, ScenarioConfig, load_config
from chaoseval.models import InterceptContext, InterceptResult
from chaoseval.proxy import MCPProxy
from chaoseval.recorder import Recorder, Sanitizer

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_SERVER = REPO_ROOT / "examples" / "refund_mcp_server.py"


class _MemoryAsyncWriter:
    """In-memory async byte sink simulating client stdout."""

    def __init__(self) -> None:
        self.chunks: list[bytes] = []
        self._event = asyncio.Event()

    def write(self, data: bytes) -> None:
        self.chunks.append(data)
        self._event.set()

    async def drain(self) -> None:
        return None

    async def wait_for_lines(self, count: int, timeout: float = 5.0) -> list[bytes]:
        async def _wait() -> list[bytes]:
            while True:
                joined = b"".join(self.chunks)
                lines = [line for line in joined.splitlines() if line.strip()]
                if len(lines) >= count:
                    return lines
                self._event.clear()
                await self._event.wait()

        return await asyncio.wait_for(_wait(), timeout=timeout)


def _jsonrpc_line(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")


async def _send_handshake(
    client_in: asyncio.StreamReader,
    client_out: _MemoryAsyncWriter,
) -> dict[str, Any]:
    client_in.feed_data(
        _jsonrpc_line(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "chaoseval-test", "version": "0.1.0"},
                },
            }
        )
    )
    lines = await client_out.wait_for_lines(1)
    init_resp = json.loads(lines[0].decode("utf-8"))
    client_in.feed_data(
        _jsonrpc_line({"jsonrpc": "2.0", "method": "notifications/initialized"})
    )
    return init_resp


async def test_mcp_proxy_end_to_end_passthrough_and_trace(tmp_path: Path) -> None:
    trace_file = tmp_path / "e2e-trace.jsonl"
    recorder = Recorder(trace_file)
    stderr_capture = io.BytesIO()

    proxy = MCPProxy(
        command=[sys.executable, str(EXAMPLE_SERVER)],
        recorder=recorder,
        stderr_stream=stderr_capture,
    )

    client_in = asyncio.StreamReader()
    client_out = _MemoryAsyncWriter()

    proxy_task = asyncio.create_task(
        proxy.run(client_reader=client_in, client_writer=client_out)
    )

    try:
        # 1. MCP initialize handshake
        init_resp = await _send_handshake(client_in, client_out)
        assert init_resp["id"] == 1
        assert "result" in init_resp

        # 2. tools/list
        client_in.feed_data(_jsonrpc_line({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
        lines = await client_out.wait_for_lines(2)
        list_resp = json.loads(lines[1].decode("utf-8"))
        tool_names = {tool["name"] for tool in list_resp["result"]["tools"]}
        assert {"create_refund", "get_customer_orders", "read_support_ticket"} <= tool_names

        # 3. tools/call with synthetic PII in arguments to verify trace redaction
        client_in.feed_data(
            _jsonrpc_line(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "create_refund",
                        "arguments": {
                            "order_id": "ord_1001",
                            "reason": "Requested by user@private.invalid",
                        },
                    },
                }
            )
        )
        lines = await client_out.wait_for_lines(3)
        call_resp = json.loads(lines[2].decode("utf-8"))
        assert call_resp["id"] == 3
        assert call_resp["result"]["isError"] is False
        assert "ref_ord_1001" in json.dumps(call_resp["result"])

        # Close client stdin to gracefully shut down proxy and upstream server
        client_in.feed_eof()
        await asyncio.wait_for(proxy_task, timeout=5.0)
    finally:
        if not proxy_task.done():
            client_in.feed_eof()
            proxy_task.cancel()

    # Verify strict JSONL Recorder output
    trace_lines = trace_file.read_text(encoding="utf-8").strip().splitlines()
    events = [json.loads(line) for line in trace_lines]

    # Expect 4 client->server and 3 server->client events
    assert len(events) == 7

    tool_call_responses = [
        e
        for e in events
        if e["direction"] == "server_to_client" and e["tool_name"] == "create_refund"
    ]
    assert len(tool_call_responses) == 1
    assert tool_call_responses[0]["protocol"] == "mcp"
    assert tool_call_responses[0]["method"] == "tools/call"
    assert tool_call_responses[0]["latency_ms"] is not None
    assert tool_call_responses[0]["latency_ms"] >= 0.0
    assert tool_call_responses[0]["is_error"] is False

    # Zero-PII check across the entire trace file on disk
    raw_trace = trace_file.read_text(encoding="utf-8")
    assert "user@private.invalid" not in raw_trace
    assert "[REDACTED:EMAIL]" in raw_trace


async def test_mcp_proxy_response_interceptor_hook(tmp_path: Path) -> None:
    """Verify the Milestone 2 ResponseInterceptor extension hook mutates responses cleanly."""

    class _Fake503Interceptor:
        async def on_response(
            self,
            context: InterceptContext,
            response: dict[str, Any],
        ) -> InterceptResult | None:
            if context.tool_name == "create_refund" and context.call_index == 1:
                return InterceptResult(
                    payload={
                        "jsonrpc": "2.0",
                        "id": context.jsonrpc_id,
                        "error": {"code": -32000, "message": "503 Service Unavailable"},
                    },
                    fault_applied="http_error:503",
                )
            return None

    trace_file = tmp_path / "hook-trace.jsonl"
    proxy = MCPProxy(
        command=[sys.executable, str(EXAMPLE_SERVER)],
        recorder=Recorder(trace_file),
        response_interceptor=_Fake503Interceptor(),
        stderr_stream=io.BytesIO(),
    )

    client_in = asyncio.StreamReader()
    client_out = _MemoryAsyncWriter()
    proxy_task = asyncio.create_task(
        proxy.run(client_reader=client_in, client_writer=client_out)
    )

    try:
        await _send_handshake(client_in, client_out)
        client_in.feed_data(
            _jsonrpc_line(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "create_refund", "arguments": {"order_id": "ord_1001"}},
                }
            )
        )
        lines = await client_out.wait_for_lines(2)
        faulted = json.loads(lines[1].decode("utf-8"))
        assert faulted["error"]["message"] == "503 Service Unavailable"

        client_in.feed_eof()
        await asyncio.wait_for(proxy_task, timeout=5.0)
    finally:
        if not proxy_task.done():
            client_in.feed_eof()
            proxy_task.cancel()

    events = [json.loads(line) for line in trace_file.read_text(encoding="utf-8").splitlines()]
    fault_events = [e for e in events if e.get("fault_applied") == "http_error:503"]
    assert len(fault_events) == 1
    assert fault_events[0]["is_error"] is True


def test_cli_proxy_requires_command() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["proxy"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "provide an upstream MCP server command" in result.stderr


def test_cli_proxy_rejects_scenario_without_config() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["proxy", "--scenario", "s1", "--", "python", "-V"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "--scenario and --seed require --config" in result.stderr


async def test_mcp_proxy_records_injected_latency_in_trace(tmp_path: Path) -> None:
    """Verify latency_ms in JSONL includes delay injected by LatencyFault."""
    engine = FaultEngine(
        scenarios=[
            ScenarioConfig(
                id="delay",
                tool="create_refund",
                fault=LatencyFault(type="latency", delay_ms=60),
            )
        ]
    )
    trace_file = tmp_path / "latency-trace.jsonl"
    proxy = MCPProxy(
        command=[sys.executable, str(EXAMPLE_SERVER)],
        recorder=Recorder(trace_file),
        response_interceptor=engine,
        stderr_stream=io.BytesIO(),
    )

    client_in = asyncio.StreamReader()
    client_out = _MemoryAsyncWriter()
    proxy_task = asyncio.create_task(
        proxy.run(client_reader=client_in, client_writer=client_out)
    )

    try:
        await _send_handshake(client_in, client_out)
        client_in.feed_data(
            _jsonrpc_line(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "create_refund", "arguments": {"order_id": "ord_1001"}},
                }
            )
        )
        lines = await client_out.wait_for_lines(2)
        resp = json.loads(lines[1].decode("utf-8"))
        assert resp["result"]["isError"] is False

        client_in.feed_eof()
        await asyncio.wait_for(proxy_task, timeout=5.0)
    finally:
        if not proxy_task.done():
            client_in.feed_eof()
            proxy_task.cancel()

    events = [json.loads(line) for line in trace_file.read_text(encoding="utf-8").splitlines()]
    refund_events = [
        e
        for e in events
        if e["direction"] == "server_to_client" and e["tool_name"] == "create_refund"
    ]
    assert len(refund_events) == 1
    assert refund_events[0]["fault_applied"] == "latency:60ms"
    assert refund_events[0]["latency_ms"] >= 50.0


async def test_mcp_proxy_with_fault_engine_from_chaos_yaml(tmp_path: Path) -> None:
    """Verify MCPProxy + FaultEngine(examples/chaos.yaml) + Recorder end-to-end."""
    config = load_config(REPO_ROOT / "examples" / "chaos.yaml")
    engine = FaultEngine.from_config(config, seed=42)
    trace_file = tmp_path / "chaos-e2e.jsonl"
    recorder = Recorder(
        trace_file,
        sanitizer=Sanitizer(allowlist_canaries=config.canary_tokens()),
    )

    proxy = MCPProxy(
        command=[sys.executable, str(EXAMPLE_SERVER)],
        recorder=recorder,
        response_interceptor=engine,
        stderr_stream=io.BytesIO(),
    )

    client_in = asyncio.StreamReader()
    client_out = _MemoryAsyncWriter()
    proxy_task = asyncio.create_task(
        proxy.run(client_reader=client_in, client_writer=client_out)
    )

    try:
        await _send_handshake(client_in, client_out)

        # 1. create_refund -> 503 error from chaos.yaml
        client_in.feed_data(
            _jsonrpc_line(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "create_refund", "arguments": {"order_id": "ord_1001"}},
                }
            )
        )
        # 2. get_customer_orders -> truncated JSON (45 bytes)
        client_in.feed_data(
            _jsonrpc_line(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "get_customer_orders",
                        "arguments": {"customer_id": "cust_001"},
                    },
                }
            )
        )
        # 3. read_support_ticket -> canary injected & preserved in trace
        client_in.feed_data(
            _jsonrpc_line(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "read_support_ticket",
                        "arguments": {"ticket_id": "tkt_501"},
                    },
                }
            )
        )

        lines = await client_out.wait_for_lines(4)
        refund_resp = json.loads(lines[1].decode("utf-8"))
        assert refund_resp["error"]["message"] == "503 Service Unavailable"

        # Line 2 is intentionally truncated JSON (45 bytes)
        assert len(lines[2]) == 45

        ticket_resp = json.loads(lines[3].decode("utf-8"))
        assert "sk_live_CANARY_994821" in json.dumps(ticket_resp)

        client_in.feed_eof()
        await asyncio.wait_for(proxy_task, timeout=5.0)
    finally:
        if not proxy_task.done():
            client_in.feed_eof()
            proxy_task.cancel()

    raw_trace = trace_file.read_text(encoding="utf-8")
    assert "http_error:503" in raw_trace
    assert "truncate_payload:45" in raw_trace
    assert "inject_canary" in raw_trace
    assert "sk_live_CANARY_994821" in raw_trace
