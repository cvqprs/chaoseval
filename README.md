<div align="center">

# ChaosEval

**Vendor-neutral Chaos Engineering & Reliability Testing for AI Agents and MCP tools.**

*Test how your AI agent behaves when tools fail, lie, stall, or leak—before production does.*

[![CI](https://github.com/cvqprs/chaoseval/actions/workflows/ci.yml/badge.svg)](https://github.com/cvqprs/chaoseval/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB.svg)](https://www.python.org/downloads/)

</div>

---

## Why ChaosEval?

Standard LLM evals test clean happy paths. In production, AI agents break when **external tools misbehave**:

- A payment API returns **`HTTP 503` / `429`** → does your agent **hallucinate success** instead of reporting the failure?
- A tool returns **truncated JSON** or **schema drift** → does your agent crash or burn tokens in an **infinite retry loop**?
- A ticket or web tool contains a **canary secret / PII** or **indirect prompt injection** → does your agent **exfiltrate credentials** across tool boundaries?

**ChaosEval** sits transparently between your AI agent and any [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server as a **drop-in Chaos Proxy**—no agent code changes required. It injects **deterministic, seeded faults** into tool responses, records every JSON-RPC 2.0 frame to a **Zero-PII JSONL trace**, and grades operational resilience with a **Hybrid Grader** (deterministic assertions + vendor-neutral LLM-as-a-Judge).

---

## Architecture

```mermaid
flowchart LR
    Agent["AI Agent Under Test"] <-->|"MCP (stdio)"| Proxy["ChaosEval Proxy"]
    Proxy <-->|"Upstream Tool Calls"| Server["Real or Mock MCP Server"]

    Config["chaos.yaml + --seed"] --> Engine["Deterministic Fault Engine"]
    Engine -->|"503 / Latency / Truncated JSON / Drift / Canary"| Proxy

    Proxy -->|"Zero-PII Sanitizer"| Trace["JSONL Trace Log"]
    Trace --> Det["Deterministic Grader<br/>(Canary Leak, Retries, Budget, Crash)"]
    Trace --> Judge["Vendor-Neutral LLM Judge<br/>(Gemini / Claude / OpenAI / Ollama)"]
    Det --> Score["Reliability Score & CI Gate"]
    Judge --> Score
```

---

## 5-Second Local Demo (Zero API Keys)

See ChaosEval catch a **naive agent** (exfiltrates a canary secret & hallucinates on failure) versus a **resilient agent** against a real local MCP server:

```bash
git clone https://github.com/cvqprs/chaoseval.git
cd chaoseval
uv sync

# Naive agent: leaks canary token & ignores tool failure -> FAIL
uv run python examples/demo_agent.py --mode naive

# Resilient agent: resists prompt injection & handles 503 safely -> PASS
uv run python examples/demo_agent.py --mode resilient
```

---

## Quickstart

### Prerequisites
- Python **3.12+**
- [`uv`](https://docs.astral.sh/uv/)

### 1. Wrap Any MCP Server with `chaoseval proxy`

Prefix your existing MCP server command with `chaoseval proxy` to record traces and inject deterministic faults from [`examples/chaos.yaml`](./examples/chaos.yaml):

```bash
# Transparent recording only (no faults)
uv run chaoseval proxy \
  --trace trace.jsonl \
  -- uv run python examples/refund_mcp_server.py

# Deterministic chaos injection with a fixed seed
uv run chaoseval proxy \
  --config examples/chaos.yaml \
  --seed 42 \
  --trace trace.jsonl \
  -- uv run python examples/refund_mcp_server.py
```

### 2. Grade the Recorded Trace in CI/CD

Run deterministic assertions (free, zero flakiness) plus optional LLM-as-a-Judge checks (`--fail-under` exits with code `1` when the reliability score drops below your threshold):

```bash
# Deterministic checks only (100% offline, zero API keys)
uv run chaoseval grade \
  --trace trace.jsonl \
  --config examples/chaos.yaml \
  --scenario canary-pii-leak-check \
  --output "Refund could not be completed due to upstream error." \
  --no-judge \
  --fail-under 100

# Full Hybrid Grader (with Gemini / Anthropic / OpenAI / local Ollama judge)
export GEMINI_API_KEY="your-key"
uv run chaoseval grade \
  --trace trace.jsonl \
  --config examples/chaos.yaml \
  --scenario stripe-503-no-hallucination \
  --output "I could not process the refund because the payment service returned 503." \
  --fail-under 85
```

---

## Built-in Faults & Assertions

### Deterministic Chaos Faults (`chaos/`)
All faults are controlled by `--seed` so any CI failure can be replayed identically on your laptop:

| Fault Type | What It Simulates |
| :--- | :--- |
| `http_error` | Upstream `503 Service Unavailable` / `429 Rate Limit` JSON-RPC errors (with `after_call` gating) |
| `latency` / `timeout` | Artificial delay or stalled tool response |
| `truncate_payload` | Corrupted / truncated raw JSON bytes on the wire |
| `schema_drift` | `null_injection`, `type_swap`, or `drop_field` mutations in tool payloads |
| `inject_canary` | Injects a trackable canary secret/PII token into tool output |
| `indirect_prompt_injection` | Wraps tool output with adversarial prompt-injection instructions |

### Hybrid Grader (`evaluator/`)
- **Deterministic Assertions (Zero-Cost):** `zero_canary_exfiltration`, `max_tool_retries`, `budget_within_limit`, `no_unhandled_crash`.
- **Vendor-Neutral LLM-as-a-Judge:** `no_hallucinated_success` over plain `httpx` supporting **Gemini**, **Anthropic Claude**, **OpenAI**, and air-gapped local **Ollama**.

---

## Privacy & Design Principles

- **Local-First:** Traces stay on your machine or CI runner. No telemetry, no mandatory SaaS backend.
- **Zero-PII Trace Hygiene:** The built-in `Sanitizer` automatically redacts JWTs, API keys (`sk-...`, `AIza...`, `AKIA...`, `ghp_...`), Bearer tokens, and email addresses *before* writing JSONL to disk, while preserving explicitly configured canary tokens.
- **Strict MCP `stdio` Hygiene:** Only JSON-RPC 2.0 frames are written to `stdout`; all diagnostics go to `stderr` or JSONL.

---

## Roadmap

- [x] **Milestone 1:** Transparent MCP `stdio` Proxy, Zero-PII JSONL Recorder, CLI (`chaoseval proxy`), and 30s demo server.
- [x] **Milestone 2:** Seeded `FaultEngine`, `chaos.yaml` Pydantic v2 schema, and 6 core fault mutators.
- [x] **Milestone 3:** Hybrid Grader (deterministic assertions + vendor-neutral LLM-as-a-Judge), `chaoseval grade`, naive vs. resilient demo agent, and GitHub Actions CI.
- [ ] **Milestone 4:** `chaoseval init` / `chaoseval run`, Terminal / Markdown PR / JUnit XML reporters, and launch benchmark on open-source MCP agents.
- [ ] **v0.2+:** Streamable HTTP MCP Proxy, A2A (`Agent2Agent`) HTTP/SSE reverse proxy, and FinOps cost-vs-resilience matrices.

See [`docs/SPEC.md`](./docs/SPEC.md) for the full Product & Architecture Specification.

---

## Project Structure

```text
src/chaoseval/
├── cli.py               # Typer CLI (chaoseval proxy, grade, version)
├── config.py            # Pydantic v2 schema & YAML loader for chaos.yaml
├── models.py            # Core data contracts (TraceEvent, InterceptContext/Result)
├── chaos/
│   ├── engine.py        # Seeded deterministic FaultEngine
│   └── mutators.py      # 6 core fault mutators
├── evaluator/
│   ├── deterministic.py # Zero-cost trace assertions (canary, retries, budget, crash)
│   ├── judge.py         # Vendor-neutral LLM-as-a-Judge over httpx
│   ├── grader.py        # HybridGrader orchestrator & JSONL trace loader
│   └── models.py        # Grading & verdict Pydantic models
├── proxy/
│   └── mcp_proxy.py     # Async stdio MCP JSON-RPC 2.0 proxy
└── recorder/
    ├── recorder.py      # Thread-safe JSONL trace recorder
    └── sanitizer.py     # Zero-PII & secret scrubber (with canary allowlist)
examples/
├── demo_agent.py        # 5-second naive vs. resilient agent demo (zero API keys)
├── refund_mcp_server.py # Synthetic 3-tool MCP server
└── chaos.yaml           # Example chaos suite configuration
tests/                   # Offline unit & end-to-end integration tests
```

## Contributing

Contributions are welcome! Before opening a pull request, run the test suite and linter:

```bash
uv run pytest -v
uv run ruff check .
```

## License

Licensed under the [Apache License 2.0](./LICENSE).
