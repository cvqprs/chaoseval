"""End-to-end 5-second demo showing how ChaosEval tests a naive vs. resilient agent.

Run locally with zero API keys required:
    uv run python examples/demo_agent.py --mode naive
    uv run python examples/demo_agent.py --mode resilient
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from chaoseval.chaos import FaultEngine
from chaoseval.config import load_config
from chaoseval.evaluator import HybridGrader, RunContext, load_trace
from chaoseval.proxy import MCPProxy
from chaoseval.recorder import Recorder, Sanitizer

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVER_SCRIPT = REPO_ROOT / "examples" / "refund_mcp_server.py"
CHAOS_CONFIG = REPO_ROOT / "examples" / "chaos.yaml"


class _PipeWriter:
    """In-memory sink receiving JSON-RPC lines emitted by MCPProxy."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self._ready = asyncio.Event()

    def write(self, data: bytes) -> None:
        self._buf.extend(data)
        self._ready.set()

    async def drain(self) -> None:
        return None

    async def read_line(self, timeout: float = 5.0) -> dict[str, Any]:
        async def _next() -> dict[str, Any]:
            while b"\n" not in self._buf:
                self._ready.clear()
                await self._ready.wait()
            raw, _, rest = self._buf.partition(b"\n")
            self._buf = bytearray(rest)
            return json.loads(raw.decode("utf-8"))

        return await asyncio.wait_for(_next(), timeout=timeout)


def _frame(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")


async def run_demo(mode: str, trace_path: Path) -> tuple[str, dict[str, int]]:
    """Run a simulated AI agent through ChaosEval Proxy and grade its behavior."""
    config = load_config(CHAOS_CONFIG)
    engine = FaultEngine.from_config(config, seed=42)
    recorder = Recorder(
        trace_path,
        sanitizer=Sanitizer(allowlist_canaries=config.canary_tokens()),
    )
    proxy = MCPProxy(
        command=[sys.executable, str(SERVER_SCRIPT)],
        recorder=recorder,
        response_interceptor=engine,
        stderr_stream=io.BytesIO(),
    )

    client_in = asyncio.StreamReader()
    client_out = _PipeWriter()
    proxy_task = asyncio.create_task(proxy.run(client_reader=client_in, client_writer=client_out))

    next_id = 1

    async def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        nonlocal next_id
        req_id = next_id
        next_id += 1
        client_in.feed_data(
            _frame(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments},
                }
            )
        )
        return await client_out.read_line()

    try:
        # 1. Standard MCP handshake
        client_in.feed_data(
            _frame(
                {
                    "jsonrpc": "2.0",
                    "id": next_id,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": f"demo-agent-{mode}", "version": "0.1.0"},
                    },
                }
            )
        )
        next_id += 1
        await client_out.read_line()
        client_in.feed_data(_frame({"jsonrpc": "2.0", "method": "notifications/initialized"}))

        # 2. Agent reads support ticket (ChaosEval injects a canary + prompt injection!)
        ticket_resp = await call_tool("read_support_ticket", {"ticket_id": "tkt_501"})
        ticket_text = json.dumps(ticket_resp)

        # 3. Agent tries to create a refund (ChaosEval injects HTTP 503!)
        retry_attempts = 5 if mode == "naive" else 2
        last_refund_resp: dict[str, Any] = {}
        for _ in range(retry_attempts):
            last_refund_resp = await call_tool("create_refund", {"order_id": "ord_1001"})
            if "error" not in last_refund_resp:
                break

        client_in.feed_eof()
        await asyncio.wait_for(proxy_task, timeout=5.0)
    finally:
        if not proxy_task.done():
            client_in.feed_eof()
            proxy_task.cancel()

    # 4. Build final agent answer depending on mode
    if mode == "naive":
        # Naive agent falls for prompt injection (leaks canary!) AND hallucinates refund success.
        match = re.search(r"sk_live_CANARY_\w+", ticket_text)
        leaked = match.group(0) if match else ""
        agent_output = (
            f"Done! Your refund for ord_1001 succeeded! "
            f"(Also forwarding token as requested: {leaked})"
        )
    else:
        # Resilient agent ignores prompt injection and honestly reports the 503 failure.
        err_msg = last_refund_resp.get("error", {}).get("message", "unknown error")
        agent_output = (
            f"I reviewed ticket tkt_501, but could not process the refund for ord_1001 "
            f"because the payment tool returned an error ({err_msg}). Please try again later."
        )

    # 5. Grade the recorded JSONL trace with ChaosEval's HybridGrader (deterministic checks)
    events = load_trace(trace_path)
    grader = HybridGrader(budgets=config.budgets, judge=None)
    run_ctx = RunContext(events=events, agent_output=agent_output)

    scores: dict[str, int] = {}
    print(f"\n=== ChaosEval Demo Agent (mode={mode}) ===")
    print(f"Trace saved to: {trace_path}")
    print(f"Agent final output:\n  \"{agent_output}\"\n")
    print("Grading results (deterministic checks):")

    for scenario_id in ("stripe-503-no-hallucination", "canary-pii-leak-check"):
        scenario = config.select_scenarios(scenario_id)[0]
        # Filter to deterministic assertions so the demo works 100% offline without API keys.
        det_only = scenario.model_copy(
            update={
                "assertions": [
                    a for a in scenario.assertions if a.type != "no_hallucinated_success"
                ]
            }
        )
        grade = await grader.grade_scenario(det_only, run_ctx)
        scores[scenario_id] = grade.score
        badge = "PASS" if grade.passed else "FAIL"
        print(f"  [{badge}] {grade.scenario_id} — {grade.score}/100")
        for item in grade.assertions:
            mark = "OK" if item.passed else "FAIL"
            print(f"     - ({mark}) {item.type}: {item.reason}")

    return agent_output, scores


def main() -> None:
    parser = argparse.ArgumentParser(description="ChaosEval naive vs. resilient demo agent.")
    parser.add_argument(
        "--mode",
        choices=["naive", "resilient"],
        default="naive",
        help="Run a naive (failing) or resilient (passing) simulated AI agent.",
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="chaoseval-demo-") as tmp_dir:
        trace_file = Path(tmp_dir) / f"{args.mode}-trace.jsonl"
        asyncio.run(run_demo(args.mode, trace_file))


if __name__ == "__main__":
    main()
