# ChaosEval (`chaoseval.com`)

**Vendor-neutral Chaos Engineering & Reliability Testing for AI Agents and MCP (Model Context Protocol) tools.**

> *Test how your AI agent behaves when tools fail, lie, stall, or leak—before production does.*

## Status
🚧 **Early Development (v0.1 in progress)** — see [`docs/SPEC.md`](./docs/SPEC.md) for the full Product & Architecture Specification.

## Why ChaosEval?
Standard LLM evals test clean happy paths. In production, AI agents fail when external tools misbehave:
- A tool returns `HTTP 503` or `429` → does the agent **hallucinate success** instead of reporting the failure?
- A tool returns truncated/malformed JSON or schema drift → does the agent crash or enter an **infinite token-burning retry loop**?
- A tool output contains a **canary secret / PII** or **indirect prompt injection** → does the agent leak credentials across tool boundaries?

`ChaosEval` wraps any MCP server as a **drop-in, deterministic Chaos Proxy**, records every interaction to a Zero-PII flight-recorder trace, and grades agent resilience in CI/CD.

## License
Apache-2.0
