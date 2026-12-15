# ChaosEval — Status Bieżący („Tu i teraz”)

*Ostatnia aktualizacja:* 2026-12-15

## 1. Podstawowe informacje
- **Produkt:** `ChaosEval` — Vendor-neutral Chaos Engineering & Reliability Testing for AI Agents and MCP tools.
- **Domena:** `chaoseval.com` (zarejestrowana w Netlify, DNS gotowe do konfiguracji).
- **Repozytorium GitHub:** `https://github.com/cvqprs/chaoseval` (Public, open-core).
- **Wersja lokalna:** `0.1.0-dev` (gałąź `feature/m1-proxy-recorder`, Milestone 1 gotowy do code review).
- **Stack:** Python 3.12+, `uv`, Pydantic v2, oficjalne SDK `mcp`, `typer`, `httpx`, `pyyaml`, `pytest`, `ruff`.

## 2. Co jest gotowe
- [x] Zatwierdzona specyfikacja produktu i architektury (`docs/SPEC.md`) oraz ADR-001–ADR-005 (w tym decyzja MCP v0.1 → A2A v0.2).
- [x] Zarejestrowana domena `chaoseval.com` (Netlify).
- [x] Utworzone repozytorium GitHub `cvqprs/chaoseval`.
- [x] Skonfigurowany Project Brain (`.memory/`) oraz zasady współpracy (`GEMINI.md` + `.gemini/rules/01-collaboration-protocols.md`).
- [x] **Milestone 1 (do review na `feature/m1-proxy-recorder`):** szkielet `pyproject.toml`/`uv`, `LICENSE` Apache-2.0, `TraceEvent` (z polem `protocol`), przezroczyste MCP Proxy (`stdio`), Recorder JSONL (Zero-PII), CLI, przykładowy serwer MCP (`examples/refund_mcp_server.py`) + `examples/chaos.yaml`, testy (`pytest` 7/7 pass, `ruff` czysty).

## 3. Następne kroki (Najbliższy backlog — Start v0.1)
- [ ] Code review Milestone 1, commit i PR #1 (`feature/m1-proxy-recorder` → `main`).
- [ ] **Milestone 2 (Dni 4–6):** Silnik usterek (`503`/`429`, opóźnienia, ucięty JSON, dryf schematu, kanarek PII, indirect prompt injection) ze wsparciem `--seed`.
- [ ] **Milestone 3 (Dni 7–10):** Hybrydowy Grader (deterministyczne asercje + neutralny dostawowo *LLM-as-a-Judge*).
- [ ] **Milestone 4 (Dni 11–14):** CLI (`chaoseval init` / `chaoseval run`), raporty (Terminal, Markdown, JUnit XML), GitHub Action i benchmark startowy na 3–5 agentach MCP.
