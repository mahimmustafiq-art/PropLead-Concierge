# Test Plan (historical integration plan and current offline checks)
Historical live-run results and caveats are in `test_results.md`. No live integration tests were rerun for the current update. Nothing is PASS without evidence.

**Offline checks (no credentials or network):** `python3 scripts/check_docs.py`, `python3 scripts/validate_artifacts.py`, and `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests` (prevents Python bytecode-cache creation).

**Live integration runner:** repository-root `proplead_tests.py` (modes `labeled`, `edge`, `manchester`). Requires `WEBHOOK_URL`, `PROPLEAD_HEADER`, and `PROPLEAD_TOKEN`. It sends requests that may create/update records or send alerts; use only a disposable test environment. Result files use unique names and exclusive creation to protect committed historical evidence.

The workflow exports, SQL reset/evidence queries, and database implementation artifacts referenced by the historical plan are not included in this checkout. Historical tests therefore cannot be reproduced from this repository alone.

1. Labeled dataset: 20 London leads (7 HOT, 7 WARM, 6 COLD), target >= 17/20.
2. Edge cases: E01 duplicate, E02 missing email, E03 malformed JSON, E04 long message, E05 non-English, E06 prompt injection, E07 no match, E08 out of area, E09 LLM failure (wrong Groq key), E10 Supabase unavailable (wrong Postgres credential), E11 wrong/missing token. Extra: X01 SPAM, X02 INVALID.
3. Manchester portability: 3 leads, DB config only, no workflow edit.
4. WF-B digest: normal data, then stale-lead data. WF-C: forced error.
