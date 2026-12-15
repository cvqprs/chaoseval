"""Unit tests for JSONL Recorder."""

from __future__ import annotations

import json
from pathlib import Path

from chaoseval.models import TraceDirection, TraceEvent
from chaoseval.recorder import Recorder, Sanitizer


def test_recorder_writes_sanitized_jsonl(tmp_path: Path) -> None:
    trace_file = tmp_path / "traces" / "run.jsonl"
    canary = "sk_live_CANARY_112233"

    with Recorder(trace_file, sanitizer=Sanitizer(allowlist_canaries=[canary])) as recorder:
        recorder.record(
            TraceEvent(
                direction=TraceDirection.CLIENT_TO_SERVER,
                jsonrpc_id=1,
                method="tools/call",
                tool_name="create_refund",
                payload={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "create_refund",
                        "arguments": {
                            "order_id": "ord_1001",
                            "customer_email": "customer@private.invalid",
                            "canary": canary,
                        },
                    },
                },
            )
        )

    lines = trace_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1

    record = json.loads(lines[0])
    assert record["protocol"] == "mcp"
    assert record["direction"] == "client_to_server"
    assert record["method"] == "tools/call"
    assert record["tool_name"] == "create_refund"
    args = record["payload"]["params"]["arguments"]
    assert args["customer_email"] == "[REDACTED:EMAIL]"
    assert args["canary"] == canary
