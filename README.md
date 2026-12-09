# PropLead Concierge

**AI lead qualification, property matching and instant escalation, built with n8n, Supabase, Groq, OpenRouter, Mistral and Telegram.**

Author: **Khalid Mostafiq Mahim**

> **Please read first**
> - This is a **self-initiated portfolio project**. It is **not** a paid client project and **not** a production deployment.
> - All demonstration data is **synthetic**: a fictional agency (Harbor & Pine Realty), invented leads, `example.com` email addresses and reserved test phone numbers.
> - It was **built and tested on an n8n Cloud trial**. It is not live.

> **Repository scope:** This checkout is a portfolio evidence and documentation snapshot. It does not include the n8n workflow exports or SQL implementation artifacts, so it cannot independently rebuild or reproduce the live-tested system. Historical integration results below are preserved as reported; live tests have not been rerun as part of this documentation update.

## Current project status

**Archived historical portfolio build.** The original n8n Cloud trial has ended. Access to the original Supabase project is unconfirmed. No active deployment or live webhook is claimed, and no request should be sent to an old or unknown webhook URL. The n8n workflow JSON exports and SQL implementation artifacts are absent from this checkout. Historical integration evidence is preserved; current offline repository validation is possible using the checks below. A future redeployment requires recovering or rebuilding those implementation artifacts, configuring fresh credentials and services, and performing new integration and security testing. Historical results are not proof of a current deployment.

---

## The problem

When a property enquiry arrives, the agency that replies first usually wins the client. Small agencies often read enquiries by hand, so urgent buyers and renters wait hours while casual browsers take the same attention. Replies written in a hurry can also promise things the agency cannot deliver, such as a listing that is already let.

## The solution

PropLead Concierge is an automation that receives each website enquiry, checks it, scores how serious and urgent it is, matches it to **available** properties only, drafts a **grounded reply**, and alerts the sales team on Telegram when the lead is HOT.

## What it does

1. Accepts an enquiry through a **token-protected webhook**.
2. **Validates and cleans** the data (email, phone, length) and rejects spam and invalid requests.
3. Flags **prompt-injection attempts** and keeps AI out of those cases.
4. **Detects duplicates** by email or phone and updates the existing lead instead of creating a new row.
5. **Matches available properties** by area, budget and bedrooms.
6. **Retrieves policy text** from a 17-document knowledge base (embeddings stored in Supabase pgvector).
7. Asks **Groq** for a score and a draft reply. **OpenRouter** is the only backup. If both fail, a **rules-only** score is used.
8. Combines **business rules (0-60)** with the **AI score (0-40)** and applies deterministic caps.
9. Checks the reply with a **guard** (no invented numbers or listings, no viewing promises, length limit). A safe template is used if the guard rejects it.
10. Stores the lead and returns the result and the **draft reply in the webhook response**.
11. Routes the lead:

| Category | Meaning | Action |
|---|---|---|
| HOT (score 70+) | Urgent, serious, matches a property | Instant Telegram alert (no email, phone or message text) |
| WARM (40-69) | Interested, no urgency | Included in the daily digest |
| COLD (below 40) | Browsing, no match or out of area | Saved and logged |
| SPAM / INVALID | Rejected by deterministic rules | HTTP 422 and logged |

> **Note:** the draft reply is returned to whatever system calls the webhook. PropLead Concierge does **not** send emails, SMS or WhatsApp messages to leads. Telegram is the only notification channel.

## Architecture

The editable overview is [architecture.mmd](architecture.mmd); [architecture.md](architecture.md) contains the narrative. The PNG and SVG are static illustrations and are not generated from the Mermaid file.

## The four workflows

| Workflow | Nodes | Purpose |
|---|---|---|
| WF-A Intake Pipeline | 34 | The main pipeline described above |
| WF-B Daily Digest | 20 (historically reported; export not included for verification) | Category counts, WARM list, stale leads, short AI summary, Telegram, database keep-alive (manual run verified; schedule kept inactive) |
| WF-C Global Error Handler | 6 | Error trigger, scrubs personal data, Telegram error notice, error log |
| WF-D KB Ingestion | 13 | Embeds only new or changed knowledge-base documents with Mistral |

## Results (see [test_results.md](test_results.md) for the evidence and its limits)

| Check | Result | Important caveat |
|---|---|---|
| 20 labeled London leads (7 HOT, 7 WARM, 6 COLD) | Run 1: 16/20. Runs 2, 3 and 4: **20/20** | The score caps were designed after seeing Run 1 on the **same 20 leads**, so 20/20 is a tuned result, not an independent test |
| HOT alert speed | 7 of 7 alerts recorded **1.5 to 5.9 seconds** after the lead was saved (Run 4) | Measured from database insert to the recorded Telegram success; excludes webhook authentication and delivery to a phone |
| AI and embedding calls per new lead | **At most 3** (2 normally, 3 when Groq fails) | Duplicates and injection-flagged leads use 0 |
| Reply safety (Run 4) | SQL audit: all 20 replies passed the reference and promise checks; 7 HOT replies were also read by hand | The audit uses the same patterns as the guard; third-person phrases such as "an agent will confirm a slot" are allowed on purpose |
| Edge cases | Duplicate, missing email, long message, Spanish, prompt injection, no match, out of area, spam, invalid were exercised | Wrong token returned 403 and malformed JSON returned 422 from n8n; the latter differed from the original 400 expectation |
| Database unavailable | 503 response, Telegram error alert and error log row | Proven on an earlier version (v1.0), not re-run on v1.1 |
| Fallback chain | Groq to OpenRouter (FALLBACK) and rules-only (UNAVAILABLE) both observed | OpenRouter free models are unstable |
| Portability | A second agency (Manchester) worked by changing database rows only, no workflow edit | Tested on v1.0 with three leads |

Evidence files: [results_labeled.csv](results_labeled.csv) (Run 4), [results_edge.csv](results_edge.csv) (v1.1), [results_manchester.csv](results_manchester.csv). The CSVs are historical evidence, not fresh test output.

## Not included (not built, not claimed)

Sending replies to leads by email, SMS or WhatsApp; CRM integration; a dashboard or user interface; voice or multi-agent features; payments; independent holdout testing; production hosting.

## Technology

n8n Cloud trial, Supabase Postgres with pgvector, Groq (`openai/gpt-oss-120b`), OpenRouter free router (`openrouter/free`), Mistral `mistral-embed` (1024 dimensions), Telegram Bot API. Everything ran on free tiers; free limits were not re-verified, so check current limits before relying on them.

## Repository contents

```
PropLead-Concierge/
├── README.md
├── PROJECT_STATUS.md
├── MASTER_CASE_STUDY.md
├── SETUP_GUIDE.md
├── TROUBLESHOOTING_GUIDE.md
├── SECURITY_NOTES.md
├── architecture.md / architecture.mmd / architecture.png / architecture.svg
├── data_contracts.md / database_design.md / test_plan.md / test_results.md
├── proplead_tests.py / labeled_leads_london.json / historical results_*.csv
├── scripts/ (offline documentation and artifact validators)
├── tests/ (offline automated tests)
└── other project notes and historical portfolio assets
```

The n8n workflow exports, SQL schema/functions/seeds, `.env.example`, and `database/` implementation directory are **not included** in this checkout. The `tests/` directory contains offline repository tests; these do not reproduce the historical n8n and Supabase integrations. Setup instructions describe the historical project and require those implementation artifacts separately; they are not a turnkey rebuild procedure for this repository.

## Inspect and validate this archive

This checkout is not a runnable deployment package. To inspect and validate the committed portfolio artifacts locally:

- Read the archived setup reference and system notes in [SETUP_GUIDE.md](SETUP_GUIDE.md) and [architecture.md](architecture.md).
- Run `PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_docs.py`, `PYTHONDONTWRITEBYTECODE=1 python3 scripts/validate_artifacts.py`, and `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v` for offline checks without creating Python bytecode caches. These checks do not reproduce the historical integrations.
- Do not use the historical webhook test runner without first rebuilding and verifying a disposable deployment and reviewing the archived setup guide.

## Demo video

Demo video link: https://youtu.be/-UA4sExxeng?si=qHDeKfLeqlMsOoo9

## Screenshots

One genuine screenshot is included: [Telegram daily digest and error alert](telegram_daily_digest_and_error_alert.png) (phone screenshot of the bot chat). The full write-up is in [PropLead_Concierge_Case_Study.pdf](PropLead_Concierge_Case_Study.pdf).

## Security

No keys, tokens, chat ids or instance URLs are stored in this repository. See [SECURITY_NOTES.md](SECURITY_NOTES.md).

## Known limitations

English-only timeline rules. The reply guard blocks invented facts and first-person viewing promises but cannot catch every possible phrasing. Two database steps continue on error without a dedicated alert. The digest runs at a fixed 08:00 instead of reading the configured hour. One agency is active at a time. Rejections for a wrong token or malformed JSON happen inside n8n and are not written to the run log. There is no rate limit and no daily cap on AI calls. Free-tier AI providers may change, throttle or retain prompts. Full list: [MASTER_CASE_STUDY.md](MASTER_CASE_STUDY.md) and [test_results.md](test_results.md).

## Troubleshooting

See [TROUBLESHOOTING_GUIDE.md](TROUBLESHOOTING_GUIDE.md).

## Historical evidence and its limits

The November 2026 live integration runs, deviations, untested scenarios, and version caveats are documented in [test_results.md](test_results.md). The final London labeled runs scored 20/20 after scoring caps were tuned against the same 20 leads; this is not independent holdout validation. E09 and E10 were tested on v1.0 and were not rerun on v1.1. Malformed JSON returned 422 instead of the expected 400, and wrong or missing webhook tokens returned 403 instead of the expected 401. Telegram unavailability, Mistral failure, the WF-B no-activity template path, and the WF-B scheduled trigger were not tested. These are historical results, not newly run checks.

## License

MIT. See [LICENSE](LICENSE).

## Author

**Khalid Mostafiq Mahim**, AI automation developer.
