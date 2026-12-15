# ChaosEval — Status Bieżący („Tu i teraz”)

*Ostatnia aktualizacja:* 2026-12-15

## 1. Podstawowe informacje
- **Produkt:** `ChaosEval` — Vendor-neutral Chaos Engineering & Reliability Testing for AI Agents and MCP tools.
- **Domena:** `chaoseval.com` (zarejestrowana w Netlify, DNS gotowe do konfiguracji).
- **Repozytorium GitHub:** `https://github.com/cvqprs/chaoseval` (Public, open-core).
- **Wersja lokalna:** `0.0.0-bootstrap` (przed pierwszą implementacją v0.1).
- **Stack:** Python 3.12+, `uv`, Pydantic v2, oficjalne SDK `mcp`, `typer`, `httpx`, `pyyaml`, `pytest`, `ruff`.

## 2. Co jest gotowe
- [x] Zatwierdzona specyfikacja produktu i architektury (`docs/SPEC.md`).
- [x] Zarejestrowana domena `chaoseval.com` (Netlify).
- [x] Utworzone repozytorium GitHub `cvqprs/chaoseval`.
- [x] Skonfigurowany Project Brain (`.memory/`) oraz zasady współpracy (`GEMINI.md` + `.gemini/rules/01-collaboration-protocols.md`).

## 3. Następne kroki (Najbliższy backlog — Start v0.1)
- [ ] Inicjalny szkielet paczki Python (`pyproject.toml`, `src/chaoseval/`, `examples/`, `tests/`, `LICENSE` Apache-2.0).
- [ ] **Milestone 1 (Dni 1–3):** Przezroczyste MCP Proxy (`stdio`) + Flight Recorder JSONL (z maskowaniem Zero-PII) + przykładowy serwer MCP (`examples/refund_mcp_server.py`).
- [ ] **Milestone 2 (Dni 4–6):** Silnik usterek (`503`/`429`, opóźnienia, ucięty JSON, dryf schematu, kanarek PII, indirect prompt injection) ze wsparciem `--seed`.
- [ ] **Milestone 3 (Dni 7–10):** Hybrydowy Grader (deterministyczne asercje + neutralny dostawowo *LLM-as-a-Judge*).
- [ ] **Milestone 4 (Dni 11–14):** CLI (`chaoseval init` / `chaoseval run`), raporty (Terminal, Markdown, JUnit XML), GitHub Action i benchmark startowy na 3–5 agentach MCP.
