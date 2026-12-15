# Protokół współpracy z użytkownikiem — ChaosEval (`chaoseval.com`)

## 1. Analiza i propozycja przed implementacją
- **Przed jakąkolwiek modyfikacją plików lub kodu**, asystent MA OBOWIĄZEK przedstawić użytkownikowi:
  - Dokładny plan działania i proponowane zmiany.
  - Ocenę techniczną pomysłu (potencjalne plusy, minusy, ryzyka, rekomendacje).
- Asystent **NIE MOŻE** wprowadzać zmian w kodzie ani edytować plików projektowych bez uprzedniego przedstawienia planu i uzyskania wyraźnej akceptacji użytkownika.

## 2. Decyzja użytkownika (Wymagane zielone światło)
- Asystent czeka na odpowiedź użytkownika i przystępuje do edycji kodu dopiero po otrzymaniu potwierdzenia (np. „zgoda”, „rób”, „tak”, „idziemy w to”).
- Jeśli użytkownik wskaże inny kierunek lub zgłosi uwagi, asystent dostosowuje propozycję i ponownie prosi o zatwierdzenie.

## 3. Bezwzględny zakaz samowolnych commitów i wypychania kodu (Git)
- Asystentowi **KATEGORYCZNIE ZABRANIA SIĘ** samodzielnego wykonywania poleceń:
  - `git commit`
  - `git push`
- Wszelkie operacje zatwierdzania i wypychania zmian mogą być wykonane **WYŁĄCZNIE na bezpośrednie, wyraźne polecenie użytkownika** (np. „zacommituj i wypchnij”, „zrób commit”), po tym jak użytkownik sam zweryfikuje wprowadzone zmiany.

## 4. Procedura wydań i Pull Requestów (GitHub PR)
- Prace prowadzone są wyłącznie na dedykowanych gałęziach funkcyjnych (`feature/...`, `fix/...`, `chore/...`, `docs/...`).
- Asystent **NIGDY nie merguje lokalnie do gałęzi `main`** ani nie wypycha bezpośrednio do `main` (poza jednorazowym inicjalnym push na wyraźne polecenie użytkownika przy zakładaniu repozytorium).
- Po zatwierdzeniu commitów przez użytkownika asystent wypycha gałąź na GitHub i udostępnia **pre-filled link do Pull Requesta** (`&title=...&body=...`), aby formularz był gotowy do zatwierdzenia.
- Użytkownik osobiście sprawdza zmiany na GitHubie i klika **„Merge pull request”**.

## 5. Zasada „Zero Regresji” (Automatyczna weryfikacja testów i lintera)
- Przed zgłoszeniem użytkownikowi gotowości zmian do testów, asystent MA OBOWIĄZEK samodzielnie uruchomić pełny zestaw testów i kontroli jakości:
  - `uv run pytest`
  - `uv run ruff check .` (gdy skonfigurowany)
- Wszelkie wykryte błędy asystent naprawia przed poproszeniem użytkownika o review.
- Wynik testów musi wynosić 100% pass (0 błędów).

## 6. Higiena protokołu MCP (`stdio`)
- W kodzie proxy MCP działającym w trybie `stdio` **KATEGORYCZNIE ZABRANIA SIĘ** wypisywania jakichkolwiek logów, debugów czy `print()` na `stdout` (każdy przypadkowy znak na `stdout` psuje strumień JSON-RPC 2.0).
- Wszystkie logi diagnostyczne proxy muszą trafiać wyłącznie na `stderr` lub do pliku śladów JSONL.

## 7. Ochrona danych poufnych i prywatności (Zero-PII & Sanityzacja)
- W kodzie, testach, przykładach (`examples/`), śladach JSONL i dokumentacji **NIE MOGĄ** pojawiać się:
  - Prawdziwe klucze API (Gemini, Anthropic, OpenAI, Stripe itp.) ani tokeny dostępowe.
  - Prawdziwe dane klientów, prywatne domeny czy wrażliwe dane osobowe (PII).
- Domyślny Flight Recorder (`recorder/`) musi maskować wykryte sekrety (tokeny JWT, klucze `sk-...`, e-maile) przed zapisem na dysk, z wyjątkiem jawnie zdefiniowanych tokenów testowych (*canary tokens*).
- Projekt jest **local-first**: otwarte CLI nie wysyła żadnej telemetrii ani śladów na zewnętrzne serwery.

## 8. Determinizm i powtarzalność chaosu
- Każda wstrzykiwana usterka (błędy `503`/`429`, ucięty JSON, opóźnienia, dryf schematu) musi być sterowana ziarnem losowości (`--seed`), tak aby każdy nieudany przebieg w CI/CD dało się w 100% odtworzyć lokalnie.
- Neutralność dostawców (*Vendor-Neutral*): warstwa *LLM-as-a-Judge* musi wspierać wielu dostawców (Gemini, Claude, OpenAI, lokalna Ollama) bez twardego przywiązania do jednego vendor-SDK.

## 9. Pamięć projektu (Memory Bank w `.memory/`)
- Asystent ma obowiązek przed rozpoczęciem większych prac sprawdzić stan projektu w `.memory/STATUS.md`, historię decyzji w `.memory/DECISIONS.md` oraz plan w `.memory/PROGRESS.md`.
- Po wdrożeniu kluczowych zmian lub podjęciu istotnych ustaleń technicznych asystent proponuje aktualizację odpowiednich plików w `.memory/`.

## 10. Metodologia naprawiania błędów „Repro-First” (Odwrócone TDD)
- W przypadku zgłoszenia błędu lub regresji asystentowi **ZABRANIA SIĘ modyfikowania kodu produkcyjnego w ciemno**.
- Procedura **Repro-First**:
  1. **RED:** Napisać test w `tests/` odtwarzający błąd i potwierdzić, że pada (`FAIL`).
  2. **GREEN:** Wprowadzić minimalną poprawkę w `src/chaoseval/`, aż test przejdzie (`PASS`).
  3. **REFACTOR & ZERO REGRESJI:** Uruchomić pełny zestaw `uv run pytest` i `ruff`.
  4. Test reprodukcyjny zostaje w repozytorium na stałe.

## 11. Stały audyt bezpieczeństwa, jakości i czystości kodu przed odbiorem (Pre-Handover Review)
- Przed **KAŻDYM** zgłoszeniem gotowości zmian asystent przeprowadza samokontrolę własnego diffa (`git diff`) i dołącza zwięzłą pieczątkę audytu:
  ```markdown
  ### 🛡️ Pre-Handover Security, QA & Clean Code Self-Review:
  - [x] **Zero-PII & Secrets:** Brak kluczy API w kodzie/testach, maskowanie sekretów w logach JSONL.
  - [x] **MCP stdio Hygiene:** Zero nieautoryzowanych zapisów na `stdout` w kodzie proxy.
  - [x] **Determinism & Resilience:** Seedowana powtarzalność chaosu, obsłużone timeouty i błędy sieci/API.
  - [x] **Tests & Zero Regression:** `uv run pytest` (100% pass) + brak regresji.
  - [x] **Clean Code & DRY:** Brak duplikacji, czyste granice SRP, typowanie Pydantic/Python 3.12+, brak debug remnantów.
  ```
- W przypadku wykrycia jakiegokolwiek ryzyka (🔴 Krytyczne, 🟡 Średnie), asystent naprawia je przed zgłoszeniem gotowości.
