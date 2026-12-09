# Archived Historical Setup Reference

> **Do not treat this as an executable deployment guide.** It records how the November 2026 trial environment was configured. The original n8n Cloud trial has ended, access to the original Supabase project is unconfirmed, and this checkout lacks the workflow JSON exports and SQL implementation files (as well as `.env.example` and the referenced `database/` directory). Do not send requests to an old or unknown webhook. Historical tests have not been rerun. A future deployment requires recovering or rebuilding those artifacts, creating fresh service projects and credentials, and conducting new integration and security testing. **Never paste real keys into any file in this repository or into a chat.**

The instructions below are retained as historical context only. They refer to missing files and a prior environment; steps that activate workflows or send requests are not usable until a rebuild has been independently reviewed.

The original setup was estimated at 60 to 90 minutes; that estimate does not include the separately required artifacts or current provider setup time.

## What you need

| Service | Used for | Free option |
|---|---|---|
| n8n (Cloud trial or self-hosted) | Runs the four workflows | Historical trial: 14 days and 1000 executions at original build time |
| Supabase | Postgres database and pgvector | Historical free-project behavior; current terms may differ |
| Groq | Primary AI model | Historical free-tier use; current terms may differ |
| OpenRouter | Backup AI model | Historical free-model use; availability changes |
| Mistral AI | Embeddings | Historical free/experiment-tier use; current terms may differ |
| Telegram | Alerts | Historical use of Bot API; check current terms |

These are historical provider details, not current availability or quota promises. Limits and model IDs change; check provider consoles before a new deployment. A model used in this project was retired during the build, so confirm the IDs in step 5.

## Step 1. Create the database

1. Create a free Supabase project.
2. Open **SQL Editor** and run `database/schema.sql` (safe to run more than once).
3. Run `database/seed_london.sql`. This creates the London agency, 20 properties and 17 knowledge-base documents.
4. Check: `select (select count(*) from properties) props, (select count(*) from kb_documents) kb;` should show 20 and 17.

## Step 2. Collect the credentials

Make a list using `.env.example` as the checklist. You need:

1. **Postgres connection details** from Supabase, Project Settings, Database (host, port, database, user, password).
2. **Groq API key**, **OpenRouter API key**, **Mistral API key** from each console.
3. **Telegram bot token**: in Telegram, talk to `@BotFather`, send `/newbot`, and copy the token.
4. **Telegram chat id**: send any message to your new bot, then open `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in a browser (replace `<YOUR_TOKEN>` yourself) and read the `chat` `id` number. Do not share that URL.
5. **A webhook token**: any random string of 32 or more characters.

## Step 3. Put the chat id in the database

Run in the SQL Editor (replace the number with your own chat id):

```sql
update public.agency_config
set settings = jsonb_set(settings, '{telegram_chat_id}', '"123456789"')
where is_active;
```

## Step 4. Create the n8n credentials

In n8n, open **Credentials** and create these, using exactly these names so the imported workflows can find them:

| Credential name | Type | What to enter |
|---|---|---|
| Postgres account | Postgres | Supabase connection details (enable SSL if required) |
| Groq API | Header Auth | Name `Authorization`, value `Bearer <your Groq key>` |
| Openrouter LLM Fallback | Header Auth | Name `Authorization`, value `Bearer <your OpenRouter key>` |
| Mistral Cloud account | Mistral Cloud API | Your Mistral key |
| Telegram PropLead | Telegram API | Your bot token |
| Webhook Header Auth | Header Auth | Name `X-API-Key` (or any header name you prefer), value = your webhook token |

## Step 5. Check model settings

The model IDs are stored in the database, not in the workflow. The seed sets:

- Groq: `openai/gpt-oss-120b`
- OpenRouter: `openrouter/free`
- Mistral embeddings: `mistral-embed` (1024 dimensions; the database column must match)

If a provider has retired a model, update `agency_config.settings.llm` in the database. Do not edit the workflow.

## Step 6. Import the workflows

1. In n8n, import the four files from `workflows/`: `WF-D_KB_Ingestion.json`, `WF-C_Global_Error_Handler.json`, `WF-A_Intake_Pipeline.json`, `WF-B_Daily_Digest.json`.
2. Open each workflow and check that every node that needs a credential shows the correct one. Select it manually if a node shows a warning.
3. In **WF-C**, open the node **Alert Config** and replace `REPLACE_WITH_TELEGRAM_CHAT_ID` with your chat id.
4. In **WF-A**, **WF-B** and **WF-D**, open Settings and set **Error workflow** to **WF-C Global Error Handler**.

## Step 7. Embed the knowledge base

1. Open **WF-D KB Ingestion** and click **Execute workflow** once.
2. Check in Supabase: `select count(*) filter (where embedding is not null) from kb_documents;` should equal 17.
3. Running WF-D again should report "no pending docs".

## Historical Step 8. Activate (do not use without a reviewed rebuild)

1. Activate (publish) **WF-C** and **WF-A**.
2. Leave **WF-B** inactive. You can run it manually with **Execute workflow**.
3. Open the Webhook node in WF-A and copy the **Production URL** (it contains `/webhook/`, not `/webhook-test/`).

## Historical Step 9. Send a test enquiry (do not send to an old or unknown endpoint)

**Live operation:** this request writes a lead and a HOT result may send a Telegram alert. Use a disposable test deployment and synthetic data only. Do not run it against production or real customer data.

Replace the two placeholders (the header name must match step 4):

```bash
curl -i -X POST "YOUR_PRODUCTION_WEBHOOK_URL" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_WEBHOOK_TOKEN" \
  -d '{"name":"Test Client","email":"test.client@example.com","phone":"+44 7700 900199","message":"I would like to view the 2 bed flat in Camden this week. Budget 2600 a month, I need to move by 1 December.","preferred_area":"Camden","budget":"2600/month","bedrooms":2,"source":"website"}'
```

Expected: HTTP 200 with `"status": "accepted"`, a category, `"duplicate": false` and a `reply`. A HOT result also sends a Telegram alert. Sending the same email again returns `"duplicate": true`.

## Offline validation in this checkout

These checks do not contact services, write evidence files, or require credentials:

```bash
python3 scripts/check_docs.py
python3 scripts/validate_artifacts.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests
```

## Historical Step 10. Live webhook integration tests (not a current instruction)

The historical runner sends requests that can create or update records and may trigger Telegram alerts. **Do not run it against an old or unknown endpoint.** A future run requires a newly rebuilt, reviewed, disposable environment. The current checkout does not include the workflow or database artifacts needed to create that service.

```bash
export WEBHOOK_URL="YOUR_PRODUCTION_WEBHOOK_URL"
export PROPLEAD_HEADER="X-API-Key"
export PROPLEAD_TOKEN="YOUR_WEBHOOK_TOKEN"
python3 proplead_tests.py labeled            # 20 London leads
python3 proplead_tests.py edge               # edge cases
```

The runner writes each new result to a uniquely named CSV using exclusive file creation, leaving committed historical evidence untouched. Repeated labeled runs may be treated as duplicates unless the test database is reset; reset SQL is not included in this checkout. The expected labels were tuned on these 20 leads, so a high score here is not an independent measure. No live tests were run for this update.

## Step 11. Try a second agency (optional)

1. Run `database/seed_manchester.sql`. It makes Manchester the only active agency.
2. If the model settings look wrong, run `database/fix_manchester_llm.sql`.
3. Run WF-D again to embed the Manchester documents.
4. Send a Manchester-style enquiry. No workflow edit is needed.
5. To return to London, run `database/seed_london.sql` and WF-D again.

## Future rebuild requirements

Recover or rebuild and review all four workflow exports and the SQL schema, functions, seeds, and supporting queries; configure fresh n8n, database, model-provider, and Telegram credentials; verify current provider/model behavior; inspect access policies and data handling; then run new integration and security tests on a disposable environment. Self-hosting and independent reproducibility have not been demonstrated.

## Before you publish your own copy

Follow `SECURITY_NOTES.md`: scan for secrets, keep the chat id and instance URL out of files and screenshots, and keep all data synthetic.
