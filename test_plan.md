# Test Plan (Historical Integration Plan and Current Offline Checks)

This file covers two distinct kinds of validation. Historical integration results and caveats are in [test_results.md](test_results.md). No live integration tests were rerun for this update. Nothing is PASS without evidence.

**Current offline repository validation (no credentials or service access):** `PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_docs.py`, `PYTHONDONTWRITEBYTECODE=1 python3 scripts/validate_artifacts.py`, and `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v`. These checks validate repository files and tests only; passing them does not re-run or verify the historical integration system.

**Historical live integration plan (do not run against an old or unknown endpoint):** repository-root `proplead_tests.py` has modes `labeled`, `edge`, and `manchester`; it requires `WEBHOOK_URL`, `PROPLEAD_HEADER`, and `PROPLEAD_TOKEN` and can create/update records or trigger alerts. It is not a current deployment check. Only use after recovering or rebuilding and reviewing the missing implementation artifacts and configuring a disposable environment.

The workflow exports, SQL reset/evidence queries, and database implementation artifacts referenced by the historical plan are not included in this checkout. Historical tests therefore cannot be reproduced from this repository alone. The original n8n Cloud trial has ended and access to the original Supabase project is unconfirmed.

1. Labeled dataset: 20 London leads (7 HOT, 7 WARM, 6 COLD), target >= 17/20.
2. Edge cases: E01 duplicate, E02 missing email, E03 malformed JSON, E04 long message, E05 non-English, E06 prompt injection, E07 no match, E08 out of area, E09 LLM failure (wrong Groq key), E10 Supabase unavailable (wrong Postgres credential), E11 wrong/missing token. Extra: X01 SPAM, X02 INVALID.
3. Manchester portability: 3 leads, DB config only, no workflow edit.
4. WF-B digest: normal data, then stale-lead data. WF-C: forced error.
