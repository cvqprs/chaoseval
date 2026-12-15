# ChaosEval — Roadmapa i Postęp Prac

## Faza 0: Bootstrap & Fundamenty (2026-12-15)
- [x] Definicja produktu, analiza rynku i specyfikacja architektoniczna (`docs/SPEC.md`).
- [x] Rejestracja domeny `chaoseval.com` i utworzenie repozytorium `cvqprs/chaoseval`.
- [x] Konfiguracja `.memory/` (Project Brain) oraz `GEMINI.md` (Work Rules).

---

## Faza 1: MVP v0.1 — Local MCP Chaos Proxy & Hybrid Grader (Cel: 2 tygodnie)

### Milestone 1 (Dni 1–3): Szkielet + Core MCP Proxy + Recorder *(lokalnie gotowe do review na `feature/m1-proxy-recorder`)*
- [x] Konfiguracja `pyproject.toml` (`uv`, Python 3.12+, `pytest`, `ruff`) + `LICENSE` (Apache-2.0).
- [x] Przezroczyste MCP Proxy (`stdio`) przekazujące JSON-RPC 2.0 (`tools/list`, `tools/call`).
- [x] Recorder zapisujący ślady do JSONL z maskowaniem Zero-PII i polem `protocol` (gotowość pod A2A w v0.2).
- [x] Przykładowy serwer MCP (`examples/refund_mcp_server.py`) + `examples/chaos.yaml` (demo w 30 sekund).

### Milestone 2 (Dni 4–6): Silnik Usterek (Chaos Fault Engine)
- [ ] Deterministyczne ziarno losowości (`--seed`).
- [ ] 6 bazowych usterek: `http_error` (`503`/`429`), `latency`/`timeout`, `truncate_payload`, `schema_drift`, `inject_canary` (PII), `indirect_prompt_injection`.
- [ ] Testy jednostkowe pokrywające determinizm i mutacje payloadów.

### Milestone 3 (Dni 7–10): Hybrid Grader & Vendor-Neutral Judge
- [ ] Deterministyczne asercje: `zero_canary_exfiltration`, `max_tool_retries`, `budget_within_limit`, `no_unhandled_crash`.
- [ ] Warstwa *LLM-as-a-Judge* (Gemini, Claude, OpenAI, Ollama) ze strukturyzowanym JSON-em do wykrywania *Hallucination-under-Failure*.

### Milestone 4 (Dni 11–14): CLI, Raporty & Premiera Benchmarku
- [ ] Komendy CLI: `chaoseval init`, `chaoseval run --config chaos.yaml --seed 42 --fail-under 85`.
- [ ] Reportery: tabela w terminalu, Markdown (komentarz PR), JUnit XML (bramka CI/CD).
- [ ] Przykładowy workflow GitHub Actions.
- [ ] Dogfooding na 3–5 otwartych agentach MCP + publikacja artykułu z wynikami benchmarku.

---

## Faza 2: v0.2+ — Rozwój Komercyjny (Przyszłość)
- [ ] Adapter **A2A HTTP/SSE Reverse Proxy** (`proxy/a2a_proxy.py`, zgodnie z ADR-005) dla systemów Multi-Agent.
- [ ] Tryb `Streamable HTTP` MCP Proxy oraz generyczny HTTP Tool Proxy (dla agentów bez MCP).
- [ ] Porównywarka FinOps: macierz *Koszt vs. Odporność* między modelami (np. Gemini Hydrogen vs. Neon vs. Carbon).
- [ ] Podpisywany raport zgodności **ISO 27001 / EU AI Act** (PDF/HTML).
- [ ] Landing page na `chaoseval.com` (Netlify).
