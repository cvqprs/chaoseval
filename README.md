# ChaosEval (`chaoseval.com`)

**Vendor-neutral Chaos Engineering & Reliability Testing for AI Agents and MCP (Model Context Protocol) tools.**

> *Test how your AI agent behaves when tools fail, lie, stall, or leak—before production does.*

## Status
🚧 **Early Development (`v0.1` — Milestone 1 ready)**

- **Milestone 1 (Done):** Transparent MCP `stdio` Proxy (`proxy/mcp_proxy.py`), Zero-PII JSONL Recorder (`recorder/`), CLI (`chaoseval proxy`), and 30-second local demo (`examples/refund_mcp_server.py`).
- **Milestone 2 (Next):** Deterministic Chaos Fault Engine (`--seed`, `503`/`429`, latency/timeout, truncated JSON, schema drift, canary PII, indirect prompt injection).
- **Milestone 3–4 (Planned):** Hybrid Grader (deterministic assertions + vendor-neutral LLM-as-a-Judge), `chaoseval init` / `run`, Terminal/Markdown/JUnit reports, GitHub Action.
- **v0.2 (Planned):** A2A (`Agent2Agent`) HTTP/SSE Reverse Proxy & Streamable HTTP MCP Proxy.

See [`docs/SPEC.md`](./docs/SPEC.md) for the full Product & Architecture Specification.

## Why ChaosEval?
Standard LLM evals test clean happy paths. In production, AI agents fail when external tools misbehave:
- A tool returns `HTTP 503` or `429` → does the agent **hallucinate success** instead of reporting the failure?
- A tool returns truncated/malformed JSON or schema drift → does the agent crash or enter an **infinite token-burning retry loop**?
- A tool output contains a **canary secret / PII** or **indirect prompt injection** → does the agent leak credentials across tool boundaries?

`ChaosEval` wraps any MCP server as a **drop-in, deterministic Chaos Proxy**, records every interaction to a Zero-PII JSONL trace, and grades agent resilience in CI/CD.

## Quickstart (30-Second Local Demo)

### Prerequisites
- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/)

### 1. Install & Verify
```bash
git clone https://github.com/cvqprs/chaoseval.git
cd chaoseval
uv sync
uv run pytest -v && uv run ruff check .
```

### 2. Wrap Any MCP Server with `chaoseval proxy`
Instead of launching your MCP server directly, prefix it with `chaoseval proxy`:

```bash
uv run chaoseval proxy --trace trace.jsonl -- uv run python examples/refund_mcp_server.py
```

Or test it end-to-end from your terminal in one command:
```bash
(printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"demo","version":"0.1.0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"create_refund","arguments":{"order_id":"ord_1001","reason":"customer@private.invalid"}}}'; sleep 2) \
| uv run chaoseval proxy --trace /tmp/chaoseval-demo.jsonl -- uv run python examples/refund_mcp_server.py
```

Inspect `/tmp/chaoseval-demo.jsonl` — you will see every JSON-RPC 2.0 frame with measured `latency_ms` and `customer@private.invalid` automatically scrubbed to `[REDACTED:EMAIL]` before hitting disk.

## Project Structure
```text
src/chaoseval/
├── cli.py              # Typer CLI (chaoseval proxy, version)
├── models.py           # Pydantic v2 contracts (TraceEvent, InterceptContext/Result)
├── proxy/
│   └── mcp_proxy.py    # Async stdio MCP JSON-RPC 2.0 proxy
└── recorder/
    ├── recorder.py     # Thread-safe JSONL trace recorder
    └── sanitizer.py    # Zero-PII & secret scrubber (with canary allowlist)
examples/
├── refund_mcp_server.py # Synthetic 3-tool MCP server for local demos
└── chaos.yaml           # Example chaos suite configuration (Milestone 2+)
tests/                   # Unit & end-to-end integration tests
```

## Contributing
We welcome PRs! Please run the test suite and linter before submitting:
```bash
uv run pytest -v
uv run ruff check .
```

## License
[Apache-2.0](./LICENSE)
