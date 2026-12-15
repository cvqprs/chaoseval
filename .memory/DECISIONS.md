# ChaosEval — Rejestr Decyzji Architektonicznych (ADR)

## ADR-001: Pozycjonowanie produktu — Operational Agent Reliability > Generic Jailbreak Red-Teaming
- **Data:** 2026-12-15
- **Status:** Zatwierdzona
- **Kontekst:** Rynek skanerów jailbreaków/red-teamingu jest mocno zagospodarowany (Garak, PyRIT, Check Point/Lakera), a narzędzia takie jak `mcp-fuzzer` atakują *serwer MCP* od strony wejścia. Ponadto Promptfoo zostało przejęte przez OpenAI, co stworzyło lukę na narzędzia neutralne dostawowo (*vendor-neutral*).
- **Decyzja:** `ChaosEval` pozycjonuje się jako **Chaos Engineering & Reliability Testing dla Agentów AI i MCP** — atakuje **odpowiedzi narzędzi wracające do agenta** (`503`, ucięty JSON, dryf schematu, timeouty, kanarki PII, indirect prompt injection) i ocenia odporność operacyjną (*Hallucination-under-Failure*, pętle ponowień, koszt pod stresem, Zero-PII).
- **Konsekwencje:** Nie konkurujemy z Check Point/NVIDIA na bazę 10 000 jailbreaków; budujemy przewagę w niezawodności CI/CD, FinOps (bezpieczny downgrade modeli) oraz raportach compliance (ISO 27001 / EU AI Act).

---

## ADR-002: Stack technologiczny — Python 3.12+ (`uv`, Pydantic v2, `mcp` SDK)
- **Data:** 2026-12-15
- **Status:** Zatwierdzona
- **Kontekst:** Wybór między Pythonem a TypeScriptem dla v0.1 CLI i Proxy.
- **Decyzja:** Rdzeń projektu powstaje w **Pythonie 3.12+** zarządzanym przez `uv`, z walidacją konfiguracji w Pydantic v2, CLI w `typer` oraz oficjalnym SDK `mcp`.
- **Konsekwencje:** Naturalna integracja z ekosystemem AI/ML/Eval, prosta ścieżka do warstwy serwerowej (FastAPI) dla wersji Cloud/Enterprise oraz strategiczne wzmocnienie kompetencji backendowego Pythona AI.

---

## ADR-003: Architektura Proxy-First i Local-First (Zero-PII)
- **Data:** 2026-12-15
- **Status:** Zatwierdzona
- **Kontekst:** Deweloperzy rezygnują z narzędzi testowych, które wymagają przepisywania kodu agenta lub wysyłania prywatnych danych do zewnętrznej chmury.
- **Decyzja:** Integracja odbywa się bez zmian w kodzie agenta przez **MCP Proxy** (`stdio` w v0.1, `Streamable HTTP` / REST HTTP w v0.2). Wersja OSS działa w 100% lokalnie (Zero-PII scrubbing przed zapisem JSONL; opcjonalny lokalny sędzia przez Ollamę).
- **Konsekwencje:** Czas wdrożenia poniżej 2 minut i brak barier bezpieczeństwa w firmach.

---

## ADR-004: Marka, domena i model Open-Core
- **Data:** 2026-12-15
- **Status:** Zatwierdzona
- **Decyzja:** Nazwa produktu i paczki: **`chaoseval`**, domena **`chaoseval.com`**, repozytorium **`github.com/cvqprs/chaoseval`**, licencja OSS: **Apache-2.0**.
- **Konsekwencje:** Spójny branding 1:1 we wszystkich kanałach i bezpieczna licencja korporacyjna pod przyszłe monetyzowane warstwy Cloud/Enterprise.

---

## ADR-005: Kolejność protokołów — Rdzeń Protocol-Agnostic (MCP w v0.1 → A2A w v0.2)
- **Data:** 2026-12-15
- **Status:** Zatwierdzona
- **Kontekst:** Wybór pierwszego protokołu dla warstwy proxy: MCP (Agent ↔ Narzędzia, komunikacja pionowa, szeroka adopcja devów) vs. A2A (Agent ↔ Agent, komunikacja pozioma, nisza multi-agent enterprise). Oba protokoły opierają się na wspólnym fundamencie JSON-RPC 2.0.
- **Decyzja:** Wybieramy **Opcję A**:
  - Rdzeń (`chaos/`, `recorder/`, `evaluator/`, `models.py`) projektujemy jako **protocol-agnostic** na poziomie JSON-RPC 2.0 (w tym pole `protocol` w `TraceEvent`, domyślnie `"mcp"`).
  - **v0.1:** Pierwszy adapter to `proxy/mcp_proxy.py` (`MCPProxy`) dla **MCP (`stdio`)** — maksymalna szybkość walidacji i adopcji.
  - **v0.2:** Kolejny adapter to **A2A HTTP/SSE Reverse Proxy** (`proxy/a2a_proxy.py`, FastAPI/`httpx`) obok MCP `Streamable HTTP`, otwierający scenariusze multi-agent (Infinite Delegation / Ping-Pong, Byzantine subagent, Cross-Agent PII Leak, SSE Stream Drop).
- **Konsekwencje:** Szybki start z szeroką bazą użytkowników MCP bez zamykania drogi do rynku Multi-Agent A2A i bez przepisywania rdzenia w v0.2.
