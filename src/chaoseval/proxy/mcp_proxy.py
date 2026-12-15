"""Transparent async MCP proxy over stdio (JSON-RPC 2.0).

Strict stdout hygiene: ONLY JSON-RPC 2.0 frames destined for the MCP client
are ever written to stdout. All diagnostics and upstream stderr go to stderr.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Protocol

from chaoseval.models import (
    InterceptContext,
    ResponseInterceptor,
    TraceDirection,
    TraceEvent,
)
from chaoseval.recorder import Recorder

# Python's default StreamReader limit is 64 KiB, which breaks on large tool outputs
# or intentional context-bomb payloads. 16 MiB handles real-world MCP traffic safely.
STREAM_BUFFER_LIMIT = 16 * 1024 * 1024


class AsyncByteWriter(Protocol):
    """Minimal async binary writer interface (client stdout or in-memory test sink)."""

    def write(self, data: bytes) -> None: ...

    async def drain(self) -> None: ...


class _BinaryStreamWriter:
    """Thin async wrapper around a standard binary stream such as sys.stdout.buffer."""

    def __init__(self, stream: BinaryIO) -> None:
        self._stream = stream

    def write(self, data: bytes) -> None:
        self._stream.write(data)

    async def drain(self) -> None:
        self._stream.flush()


@dataclass(slots=True)
class _PendingRequest:
    """Tracks an in-flight JSON-RPC request so we can pair it with its response."""

    method: str | None
    tool_name: str | None
    started_monotonic: float
    call_index: int
    request_payload: dict[str, Any]


def _decode_json_line(raw_line: bytes) -> dict[str, Any] | None:
    try:
        parsed = json.loads(raw_line.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _valid_jsonrpc_id(message: dict[str, Any]) -> str | int | None:
    value = message.get("id")
    # bool subclasses int in Python, so exclude booleans explicitly.
    return value if isinstance(value, (str, int)) and not isinstance(value, bool) else None


def _extract_tool_name(method: str | None, message: dict[str, Any]) -> str | None:
    if method != "tools/call":
        return None
    params = message.get("params")
    if isinstance(params, dict) and isinstance(params.get("name"), str):
        return params["name"]
    return None


def _is_error_response(message: dict[str, Any]) -> bool:
    if message.get("error") is not None:
        return True
    result = message.get("result")
    return isinstance(result, dict) and result.get("isError") is True


def _encode_json_line(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"


class MCPProxy:
    """Transparent stdio JSON-RPC 2.0 proxy between an MCP client and an upstream server."""

    def __init__(
        self,
        command: Sequence[str],
        recorder: Recorder | None = None,
        response_interceptor: ResponseInterceptor | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        stderr_stream: BinaryIO | None = None,
    ) -> None:
        if not command:
            raise ValueError("Upstream MCP server command must not be empty.")
        self.command = list(command)
        self.recorder = recorder
        self.response_interceptor = response_interceptor
        self.cwd = str(cwd) if cwd is not None else None
        self.env = env
        self._stderr_stream = stderr_stream or sys.stderr.buffer
        self._pending: dict[str | int, _PendingRequest] = {}
        self._tool_call_counts: dict[str, int] = {}

    async def run(
        self,
        client_reader: asyncio.StreamReader | None = None,
        client_writer: AsyncByteWriter | None = None,
    ) -> int:
        """Start the upstream MCP server and proxy traffic until EOF. Returns exit code."""
        reader = client_reader or await self._connect_stdin_reader()
        writer = client_writer or _BinaryStreamWriter(sys.stdout.buffer)

        process = await asyncio.create_subprocess_exec(
            *self.command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.cwd,
            env=self.env,
            limit=STREAM_BUFFER_LIMIT,
        )
        if process.stdin is None or process.stdout is None or process.stderr is None:
            raise RuntimeError("Failed to attach stdio pipes to upstream MCP server.")

        if self.recorder is not None:
            self.recorder.open()

        try:
            # MCP stdio is full-duplex: pump client->server, server->client, and stderr in parallel.
            await asyncio.gather(
                self._pump_client_to_server(reader, process.stdin),
                self._pump_server_to_client(process.stdout, writer),
                self._pump_stderr(process.stderr),
            )
            return await process.wait()
        finally:
            await self._terminate_process(process)
            if self.recorder is not None:
                self.recorder.close()

    async def _pump_client_to_server(
        self,
        client_reader: asyncio.StreamReader,
        upstream_stdin: asyncio.StreamWriter,
    ) -> None:
        try:
            while raw_line := await client_reader.readline():
                self._handle_request(raw_line)
                upstream_stdin.write(raw_line)
                await upstream_stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            if not upstream_stdin.is_closing():
                upstream_stdin.close()

    async def _pump_server_to_client(
        self,
        upstream_stdout: asyncio.StreamReader,
        client_writer: AsyncByteWriter,
    ) -> None:
        try:
            while raw_line := await upstream_stdout.readline():
                outgoing_bytes = await self._handle_response(raw_line)
                client_writer.write(outgoing_bytes)
                await client_writer.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass

    async def _pump_stderr(self, upstream_stderr: asyncio.StreamReader) -> None:
        while chunk := await upstream_stderr.read(4096):
            self._stderr_stream.write(chunk)
            self._stderr_stream.flush()

    def _handle_request(self, raw_line: bytes) -> None:
        """Record an outgoing client->server message and track pending tool calls."""
        parsed = _decode_json_line(raw_line)
        if parsed is None:
            self._record(
                TraceEvent(
                    direction=TraceDirection.CLIENT_TO_SERVER,
                    payload=raw_line.decode("utf-8", errors="replace"),
                )
            )
            return

        jsonrpc_id = _valid_jsonrpc_id(parsed)
        method = parsed.get("method")
        method_str = method if isinstance(method, str) else None
        tool_name = _extract_tool_name(method_str, parsed)

        call_index = 0
        if tool_name is not None:
            call_index = self._tool_call_counts.get(tool_name, 0) + 1
            self._tool_call_counts[tool_name] = call_index

        if jsonrpc_id is not None:
            self._pending[jsonrpc_id] = _PendingRequest(
                method=method_str,
                tool_name=tool_name,
                started_monotonic=time.monotonic(),
                call_index=call_index,
                request_payload=parsed,
            )

        self._record(
            TraceEvent(
                direction=TraceDirection.CLIENT_TO_SERVER,
                jsonrpc_id=jsonrpc_id,
                method=method_str,
                tool_name=tool_name,
                payload=parsed,
            )
        )

    async def _handle_response(self, raw_line: bytes) -> bytes:
        """Pair a server->client response, run optional fault interceptor, and record it."""
        parsed = _decode_json_line(raw_line)
        if parsed is None:
            self._record(
                TraceEvent(
                    direction=TraceDirection.SERVER_TO_CLIENT,
                    payload=raw_line.decode("utf-8", errors="replace"),
                )
            )
            return raw_line

        jsonrpc_id = _valid_jsonrpc_id(parsed)
        pending = self._pending.pop(jsonrpc_id, None) if jsonrpc_id is not None else None

        method = pending.method if pending is not None else parsed.get("method")
        method_str = method if isinstance(method, str) else None
        tool_name = pending.tool_name if pending is not None else None
        latency_ms = (
            round((time.monotonic() - pending.started_monotonic) * 1000.0, 3)
            if pending is not None
            else None
        )

        ctx = InterceptContext(
            jsonrpc_id=jsonrpc_id,
            method=method_str,
            tool_name=tool_name,
            call_index=pending.call_index if pending is not None else 0,
            request_payload=pending.request_payload if pending is not None else {},
        )
        outgoing_bytes, recorded_payload, fault_applied, is_error = await self._apply_interceptor(
            ctx=ctx,
            parsed=parsed,
            default_bytes=raw_line,
        )

        self._record(
            TraceEvent(
                direction=TraceDirection.SERVER_TO_CLIENT,
                jsonrpc_id=jsonrpc_id,
                method=method_str,
                tool_name=tool_name,
                latency_ms=latency_ms,
                fault_applied=fault_applied,
                is_error=is_error,
                payload=recorded_payload,
            )
        )
        return outgoing_bytes

    async def _apply_interceptor(
        self,
        ctx: InterceptContext,
        parsed: dict[str, Any],
        default_bytes: bytes,
    ) -> tuple[bytes, dict[str, Any] | str, str | None, bool]:
        """Run optional ResponseInterceptor hook and return bytes + trace metadata."""
        if self.response_interceptor is None:
            return default_bytes, parsed, None, _is_error_response(parsed)

        intercepted = await self.response_interceptor.on_response(ctx, parsed)
        if intercepted is None:
            return default_bytes, parsed, None, _is_error_response(parsed)

        if intercepted.raw_bytes is not None:
            raw = intercepted.raw_bytes
            if not raw.endswith(b"\n"):
                raw += b"\n"
            return raw, raw.decode("utf-8", errors="replace"), intercepted.fault_applied, True

        if intercepted.payload is not None:
            return (
                _encode_json_line(intercepted.payload),
                intercepted.payload,
                intercepted.fault_applied,
                _is_error_response(intercepted.payload),
            )

        return default_bytes, parsed, intercepted.fault_applied, _is_error_response(parsed)

    def _record(self, event: TraceEvent) -> None:
        if self.recorder is not None:
            self.recorder.record(event)

    @staticmethod
    async def _connect_stdin_reader() -> asyncio.StreamReader:
        loop = asyncio.get_running_loop()
        reader = asyncio.StreamReader(limit=STREAM_BUFFER_LIMIT)
        protocol = asyncio.StreamReaderProtocol(reader)
        await loop.connect_read_pipe(lambda: protocol, sys.stdin.buffer)
        return reader

    @staticmethod
    async def _terminate_process(process: asyncio.subprocess.Process) -> None:
        if process.returncode is not None:
            return
        try:
            process.terminate()
            await asyncio.wait_for(process.wait(), timeout=2.0)
        except TimeoutError:
            process.kill()
            await process.wait()
        except ProcessLookupError:
            pass
