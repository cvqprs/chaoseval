# ChaosEval — Memory Bank (Project Brain) 🧠

Katalog `.memory/` stanowi „zewnętrzny mózg” projektu **ChaosEval** (`chaoseval.com`). Zapewnia trwałość wiedzy projektowej, decyzji architektonicznych (ADR) i kontekstu operacyjnego pomiędzy kolejnymi sesjami pracy z asystentami AI.

---

## Struktura Memory Banku

1. **[`STATUS.md`](./STATUS.md)** — **Bieżący stan operacyjny („Tu i teraz”)**
   - Aktualna wersja, stan repozytorium, domeny i testów.
   - Aktywny milestone i najbliższe zadania.
2. **[`PROGRESS.md`](./PROGRESS.md)** — **Roadmapa i historia zmian**
   - Plan v0.1 MVP (2 tygodnie) oraz kierunki rozwoju v0.2+.
   - Zrealizowane kamienie milowe i changelog.
3. **[`DECISIONS.md`](./DECISIONS.md)** — **Rejestr Decyzji Architektonicznych (ADR)**
   - Kluczowe wybory technologiczne, produktowe i biznesowe wraz z uzasadnieniem.
   - Chroni projekt przed przypadkowym cofaniem podjętych decyzji.

---

## Wytyczne dla asystentów AI
* Przed rozpoczęciem prac nad nową funkcją lub refaktorem **zawsze zapoznaj się z plikami w tym katalogu**.
* Po zakończeniu znaczących prac zaktualizuj odpowiednie pliki (`STATUS.md`, `PROGRESS.md`, `DECISIONS.md`).
* Przy naprawianiu błędów bezwzględnie stosuj metodykę **Repro-First** (najpierw test reprodukujący błąd).
* Zasady współpracy, higieny MCP i bezpieczeństwa Git są zdefiniowane w [`../GEMINI.md`](../GEMINI.md).
