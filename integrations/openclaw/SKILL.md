---
name: clichefactory
description: Extract structured data from documents (PDF, images, DOCX, XLSX, CSV, EML) into validated JSON using ClicheFactory
metadata: {"openclaw": {"requires": {"bins": ["uvx"]}, "primaryEnv": "CLICHEFACTORY_API_KEY", "install": [{"id": "uv", "kind": "uv", "package": "clichefactory-mcp", "bins": ["clichefactory-mcp"], "label": "Install ClicheFactory MCP server (uv)"}]}}
---
<!-- Generated from the agent docs in the clichefactory package (clichefactory/agent_docs); edit those, not this file. Regenerate: uv run python scripts/render_docs.py (clichefactory-mcp) -->

# ClicheFactory — Structured Document Extraction

ClicheFactory extracts structured, Pydantic-validated data from documents. Give it a file and a JSON schema — it returns clean JSON.

This skill requires the `clichefactory` MCP server. Register it once:

```bash
openclaw mcp set clichefactory '{"command":"uvx","args":["clichefactory-mcp"],"env":{"CLICHEFACTORY_API_KEY":"cliche-your-key"}}'
```

Get your API key at [clichefactory.com → Settings → API Keys](https://clichefactory.com). Free pages included, no credit card.

Verify with `openclaw mcp list`.

To customise extraction (`start_training`), training runs on the user's own model key, read from the server's environment. Add it to the same `env`, never to the conversation:

```bash
openclaw mcp set clichefactory '{"command":"uvx","args":["clichefactory-mcp"],"env":{"CLICHEFACTORY_API_KEY":"cliche-your-key","CLICHEFACTORY_LLM_API_KEY":"your-openai-key"}}'
```

## MCP Tools

### extract

Extract structured data from a document using a JSON schema or a saved config.

Takes a document file (PDF, image, DOCX, XLSX, CSV, EML, etc.) and either a
JSON schema describing the fields to extract or a config_id. Returns the
extracted data as JSON.

If extraction fails or returns a validation error, try:
1. Calling doctor to verify the ClicheFactory API key is configured.
2. Using to_markdown first to inspect the document, then adjusting the schema.
3. Using extraction_mode="fast" for simpler documents.

**Parameters:**

- `file`: Absolute path to the document file.
- `schema`: Either an absolute file path to a JSON schema, or an inline JSON schema object, e.g. the json_schema from draft_model. Required unless config_id or artifact_id is given. How schemas behave is below.
- `config_id`: ID of a setup the user saved and published in the ClicheFactory web app (cfg-..., Library → Configs). It supplies the schema, the extraction mode, a trained model if they have one, and their own model key, so changes they make there need nothing here. This is how a trained model reaches you. Anything you also pass (schema, extraction_mode, model) overrides the config's value. Service mode only.
- `mode`: Execution mode — "service" (ClicheFactory cloud, default) or "local" (BYOK, runs on user's machine). Auto-detected from credentials when omitted.
- `extraction_mode`: Extraction strategy. Options:
  - omit for standard OCR + LLM extraction (most reliable).
  - "fast" — send raw bytes to a multimodal LLM, skipping OCR (faster).
  - "trained" — use a trained pipeline artifact (service only, needs artifact_id).
  - "robust" — two-stage extract + verify (service only).
  - "robust-trained" — trained extract + verify (service only, needs artifact_id).
- `artifact_id`: Trained pipeline artifact ID from ClicheFactory / Emio. Required when extraction_mode is "trained" or "robust-trained".
- `model`: LLM model override (e.g. "gemini/gemini-3-flash-preview", "openai/gpt-4o").
- `model_api_key`: API key for the model override.
- `ocr_model`: Separate model for OCR/VLM tasks (optional, defaults to main model).
- `ocr_api_key`: API key for the OCR model.
- `include_cost`: Service mode only. When true, the result is wrapped as {"result": <extracted data>, "cost": {"pages", "credits_used", "credits_per_page"}}. credits_used is 0 when free pages covered it.

**Returns:** JSON string with the extracted data matching the provided schema (wrapped with its cost when include_cost is true).

### draft_model

Draft an extraction schema from a plain-language description of the fields.

Use it when the user says what they want from their documents but has no
schema. Then pass the returned json_schema to extract as `schema`. Service
mode only (needs CLICHEFACTORY_API_KEY); one flat charge per draft, see
balance. If a model and its key are configured (LLM_MODEL_NAME and
LLM_API_KEY), the draft runs on them at the BYOK rate. The same request
within 24 hours returns the same draft without a second charge.

**Parameters:**

- `description`: What to extract, in any language, e.g. "From vehicle registration photos: the VIN, the owner, the document type (registration, insurance or other), and whether the photo is sharp". With current_model, the change to make instead.
- `current_model`: The "model" from an earlier draft_model result, to change it rather than start over. Each call is independent: send the latest model back each time.
- `language`: Two-letter code for summary and notes. Detected when omitted.

**Returns:** JSON with:
  - json_schema: the schema to pass to extract unchanged. Field types are string (with enum when the answer is one of fixed options), integer, number, date strings, boolean (true / false) and arrays of objects.
  - model: the same model in ClicheFactory's editor format; send it back as current_model to refine.
  - summary and notes: what was assumed or could not be expressed. Read the notes and tell the user about them before a large batch.
  - credits_used.

### to_markdown

Convert a document to markdown text.

Takes any supported document (PDF, image, DOCX, XLSX, CSV, EML, etc.) and
returns its content as readable markdown. Use this to inspect a document
before extraction, or when extract fails and you need to see the content
to build a better schema.

**Parameters:**

- `file`: Absolute path to the document file.
- `mode`: Client mode — "service" (default) or "local". Auto-detected from credentials when omitted.
- `conversion_mode`: Conversion mode (service mode only). Options:
  - omit for standard OCR + LLM conversion (most reliable).
  - "fast" — send raw bytes to a multimodal LLM, skipping OCR (faster).
- `model`: LLM model override (e.g. "gemini/gemini-3-flash-preview").
- `model_api_key`: API key for the model override.
- `ocr_model`: Separate model for OCR/VLM tasks.
- `ocr_api_key`: API key for the OCR model.

**Returns:** The document content as markdown text.

### doctor

Check ClicheFactory configuration, dependencies, and system binaries.

Returns a diagnostic report showing:
- Config file status and API key / model settings
- Installed Python dependencies (core + local mode)
- System binaries (tesseract, pandoc, LibreOffice)

Call this tool first when extraction fails, or to verify the setup is correct.

### balance

Show the ClicheFactory credit balance and how many pages it still buys.

Call it before a large batch to check there is enough left. Service mode
only: it reads the account of the configured CLICHEFACTORY_API_KEY.

**Returns:** JSON with balance_credits, currency, free_extraction_pages_remaining (used before credits), and pages_remaining: for each extraction mode ("fast", "balanced", "robust", under "extract" and "extract_byok") and for "to_markdown", the credits_per_page and the pages the balance still buys (null when the rate is 0).

### list_configs

List the setups the user saved in the ClicheFactory web app, or show one.

Use it when the user mentions a saved setup ("my invoice config", "the
trained model") instead of asking them for its ID: find the matching
config_id here and pass it to extract. Service mode only: it reads the
account of the configured CLICHEFACTORY_API_KEY. Not billed.

**Parameters:**

- `config_id`: Omit to list all configs. Pass one (cfg-...) to see that config with its json_schema: the fields extract returns with it.

**Returns:** Without config_id: JSON {"configs": [...]}, newest publish first, each with config_id, name, extraction_mode (null for the default), has_schema, artifact_id (a trained model, or null), model_name, has_byok_key (whether it carries the user's own model key; the key is never shown) and updated_at (last publish). An empty list means nothing is published yet: the user saves configs in the web app under Library → Configs. With config_id: the same fields for that config plus json_schema (null when it has none, e.g. a trained model that brings its own).

### create_review_batch

Start customising extraction: sample documents, prefilled for a person to review.

Use it when extraction works but is not accurate enough on the user's
documents, not as a first step. The documents are uploaded and each is
prefilled with an extraction, billed as extraction per page; a person who
knows the documents then confirms or corrects the values at review_url,
and a model is trained on what they confirmed (start_training). Service
mode only; needs a paid account with credits (see balance).

**Parameters:**

- `files`: Absolute paths of the sample documents: 20 to 50 that look like the ones the user extracts from (at most 100).
- `schema`: The schema the user extracts with: an absolute file path to a JSON schema, or an inline JSON schema object, e.g. the json_schema from draft_model. Pass exactly one of schema, model and config_id.
- `model`: The "model" from a draft_model result, in place of a schema.
- `config_id`: A saved config (cfg-..., see list_configs), in place of a schema. The prefill uses its settings, and training can use its model key.
- `name`: A name for the batch, e.g. "Transport orders".

**Returns:** JSON with batch_id, review_url and status ("prefilling": read the batch with get_review_batch until it is "ready", usually minutes). The review_url is for a person who knows the documents, not for you: give it to the user to forward to them. Never open it or review the items yourself.

### get_review_batch

Read a review batch: its status, its review link and how many documents are reviewed.

Read it when the user asks, or after some time, not in a loop: the
reviewer works at their own pace, over hours or days. Service mode only.

**Parameters:**

- `batch_id`: The batch_id from create_review_batch.

**Returns:** JSON with batch_id, name, status ("prefilling", "ready" or "failed", with error saying why), review_url (always a current link, for the reviewer only), created_at, and items: total, prefilled, failed (could not be prefilled; the reviewer can still fill them in), reviewed (saved with "Save and complete"; training needs at least 10) and corrected (reviewed documents where the reviewer changed a value).

### start_training

Train a model on a review batch's reviewed documents, with the user's own model key.

Start it once, when the batch has at least 10 reviewed documents (20 or
more train a better model). The run takes tens of minutes: read it with
get_training. A run that succeeds is billed a flat training fee, and the
model calls go to the user's own provider key. Service mode only.

The key is never a parameter: it is read from this server's environment
(CLICHEFACTORY_LLM_API_KEY). Never ask the user to paste it into the
conversation; if it is missing, ask them to set it where this server runs.

**Parameters:**

- `batch_id`: The batch_id from create_review_batch.
- `provider_model`: The model to train for, one "provider/name": an openai/, anthropic/ or gemini/ model, e.g. "openai/gpt-4o-mini". Omit it only when the batch was made from a config_id that has a model key: training then uses that config's model and key.

**Returns:** JSON with training_id, batch_id and status ("queued"). If the batch is already training, or the account already has a run started through the API, the error names that run: wait for it rather than start again.

### get_training

Read a training run: its status, progress and scores, and once published, its config_id.

Read it about once a minute, no more often: training takes tens of
minutes, and longer when it queues behind others. Service mode only.

**Parameters:**

- `batch_id`: The batch_id the run belongs to.
- `training_id`: The training_id from start_training.

**Returns:** JSON with training_id, batch_id, status ("queued", "running", "succeeded" or "failed"), progress (percent, phase and message: for showing only), error, scores (untrained and trained: accuracy from 0 to 1 on reviewed documents held out from training, rough with a small batch), config_id and created_at. The run is done when it has failed (error says why) or has succeeded and has a config_id: pass that to extract as config_id. A succeeded run without a config_id is still being published; read it again later.

## Workflows

### Draft a schema, then extract

Use this when the user says what they want from their documents but has no schema.

1. **Draft the data model.** Call `draft_model` with the user's description of the fields as `description`, in any language, for example "From transport orders: customer, loading and unloading place and date, goods, weight, agreed price".
2. **Read the notes to the user.** The result has `json_schema` (the schema for extraction, unchanged), `model` (the same model in the web app's editor format), `summary` and `notes`. The notes say what the draft assumed and what a schema could not express: tell the user about them before extracting many documents.
3. **Change it if needed.** Call `draft_model` again with the change as `description` and the previous `model` as `current_model`. Each call is independent, so always send the latest model back.
4. **Extract.** Call `extract` with the document as `file` and the `json_schema` as `schema`.
   The result is JSON with the schema's fields.

Each draft is one flat charge, and asking again with the same arguments within 24 hours returns the same draft without a second one. A description that cannot become a valid schema is an error and is not billed.

### Use a saved config

The user may keep a setup in the web app: a model saved and published as a config (Library → Configs), with a `config_id` (`cfg-...`). The config brings the schema, the extraction mode, a model they trained and their own model key, so you do not rebuild the schema in the conversation, and what they change there needs nothing here. This is also how a trained model is used from an assistant.

1. **Find the ID.** If the user mentions a saved setup but not its ID, call `list_configs`: it lists the configs published for the API key's account, newest first, with each one's `config_id` and `name`. Never the model key.
2. **See what it extracts.** `list_configs` with the `config_id` returns that config with its `json_schema`: the fields an extraction with it returns. It is empty when a trained model brings its own schema.
3. **Extract with it.** Call `extract` with `config_id` instead of `schema`.

Anything passed with the call, such as `schema` or `extraction_mode`, overrides the config's value; the config fills the rest. The service always uses the most recently published version, so re-publishing in the web app changes what the next call does. An unknown or revoked ID, or one from another account, is not found; these are not told apart.
Configs are service-side, so they do not work in local mode.

### Customise extraction for the user's documents

Use this when extraction works but is not accurate enough on the user's documents: the user has seen wrong values on real documents, and fixing the schema (see what to do when an extraction fails) has not been enough. Not as a first step.

The user collects sample documents, a person who knows them checks the values extraction found, and a model is trained on what they confirmed. The result is a `config_id` for production.

1. **Collect 20 to 50 documents** that look like the ones the user will extract from (at most 100). Prefilling them is billed as extraction, one page at a time; training is billed separately. Both need a paid account with credits: check `balance` first.
2. **Create a review batch** with the documents as `files` and the schema the user extracts with: `schema`, the drafted `model`, or the saved `config_id`. It returns `batch_id`, `review_url` and `status` `prefilling`.
3. **Wait for the prefill.** Read the batch with `get_review_batch` until its `status` is `ready`, usually minutes. `failed` comes with an `error`, such as running out of credits. The documents counted in `items.failed` could not be prefilled; the reviewer can still fill them in.
4. **Give the review link to the user, for a person.** The link is for someone who knows the documents, not for you. Give `review_url` to the user to forward to them. They open it in a browser, with no account, and confirm or correct each document's values. Never review or "correct" the items yourself, and do not open the link. Anyone with the link can review this batch (and only this one), so it goes only to the reviewer. It is valid for 30 days; reading the batch always returns a current link.

   Tell the user, for the reviewer: a document counts only when they press **Save and complete**. **Save** keeps a draft, which is not counted and not trained on.
5. **Check the progress when the user asks, or after some time**, not in a loop: the reviewer works at their own pace, over hours or days. `items.reviewed` counts the documents saved as complete, and `items.corrected` those where the reviewer changed a value: `corrected` out of `reviewed` is roughly how often extraction was wrong. Training needs at least 10 reviewed documents; 20 or more train a better model.
6. **Start training once.** Training tunes extraction for one model of the user's choice, which then runs it with the user's own key.
   Call `start_training` with the `batch_id` and the `provider_model` (one `"provider/name"`: an `openai/`, `anthropic/` or `gemini/` model). The user's model key is read from the MCP server's environment (`CLICHEFACTORY_LLM_API_KEY`). Never ask the user to paste a key into the conversation; if it is not set, tell them to set it where the MCP server runs. A batch made from a `config_id` with a model key needs neither.

   If the batch is already training, or the account already has a run started through the API, the answer names that run: read it instead, and wait for it to finish rather than starting again. Too few reviewed documents is refused with the count.

   One run per batch at a time, and one run started through the API per account at a time (runs started in the web app do not count). The key is saved, encrypted, in the user's key library in the web app (shown as "API: OpenAI …a1b2"; the same key sent again reuses that entry), and the trained `config_id` keeps its own encrypted copy. So deleting the library entry does not stop the `config_id` using the key: to stop it, the user unpublishes the config in the web app, or publishes it again with another key. A run that succeeds is billed a flat training fee from the balance, and the model calls go to the user's own provider key.
7. **Wait for the run.** Training takes tens of minutes, and longer when it has to queue behind others (`queued`). Read it with `get_training` about once a minute, no more often; `progress.percent` is for showing progress. It is done when it has `failed` (`error` says why: fix the cause and start again) or has `succeeded` **and** has a `config_id`. Publishing the trained config can lag the run: until it is published, the run reads `succeeded` with no `config_id` and an `error`, and each read retries the publish.
8. **Report the scores honestly.** `scores.untrained` and `scores.trained` are the accuracy, from 0 to 1, before and after training, on reviewed documents held out from it. With 20 to 50 documents only a few are held out, so both are rough. Training on fewer than 75 documents is light, so do not promise a large gain: a small gain, or none, is a real outcome, and say so.
9. **Use the trained setup.** Pass the `config_id` to `extract` as `config_id` in place of a schema, and continue as for a saved config.

### Process many documents, emails included

1. **Check the balance first.** `balance` returns `pages_remaining`: per extraction mode, how many pages the balance still buys. Free pages (`free_extraction_pages_remaining`) are used before credits. An email counts as one page plus the pages of its attachments.
2. **Use one setup for the whole batch**: the same `config_id` (or `schema`) on every call, so every result has the same fields.
3. **Call `extract` once per document.** With `include_cost` set, each result comes with what it cost.

**Emails** (EML, and Outlook MSG) are read with their attachments: the body, every attached document (PDFs, scans, spreadsheets) and attached emails go into one extraction. So one schema can take the order number from the body and the totals from the attached invoice. MSG and the old Excel XLS are read by the service, not in local mode.

### When an extraction fails

- **A validation error** names the field whose value broke the schema (a type, `enum`, `pattern` or a limit). Look at the document as `to_markdown` returns it, then fix the field's type or `description` in the schema and try again. If the schema came from `draft_model`, describe the fix to `draft_model` with `current_model` instead of editing it by hand.
- **The fields are empty or wrong but valid.** Read the document as markdown first: what is not in the markdown cannot be extracted. Add a `description` to the field saying where the value is and in what format. A harder document type may need `extraction_mode` `robust` (extract, then verify), or a model trained on the user's own documents (see customising extraction, above).
- **No API key, or an invalid one**: call `doctor`, which shows what is configured. The user sets `CLICHEFACTORY_API_KEY` in the MCP server's environment, or runs `clichefactory configure` once.
- **Not enough credits**: call `balance`; the user tops up at clichefactory.com.

## Local mode (advanced)

For BYOK / on-machine extraction, start the server with the local extras and set LLM credentials:

```bash
openclaw mcp set clichefactory '{"command":"uvx","args":["--from","clichefactory-mcp[local]","clichefactory-mcp"],"env":{"LLM_MODEL_NAME":"gemini/gemini-3-flash-preview","LLM_API_KEY":"YOUR_KEY"}}'
```

`uvx` runs the server in its own environment, so a `pip install` elsewhere doesn't reach it: the
`--from "clichefactory-mcp[local]"` is what brings the local extras (about 2 GB on first start).
With plain `"args":["clichefactory-mcp"]`, local-mode calls fail with missing modules.

## Schemas

Schemas are standard JSON Schema: an object with `properties`, optionally `required`, and a `description` per field. The model reads the descriptions, so use them for anything ambiguous: date formats, units, currencies, which of two similar values is meant.

- A yes/no question is `"type": "boolean"`. It comes back as `true` or `false`, never as "yes" or "no".
- When the answer is one of a few fixed options (a document type, a status), use `"type": "string"` with `"enum": [...]`. Only those values are accepted.
- `pattern` (a regular expression; anchor it with `^…$` to match the whole value), `minLength` / `maxLength` and `minimum` / `maximum` are checked. A value that breaks one, or an `enum`, is a validation error naming the field.
- A table is an array of objects.
- Fields left out of `required` may come back `null`.

```json
{
  "type": "object",
  "properties": {
    "invoice_number": {"type": "string"},
    "date": {"type": "string", "description": "Invoice date, YYYY-MM-DD"},
    "document_type": {"type": "string", "enum": ["invoice", "credit_note", "other"]},
    "is_paid": {"type": "boolean", "description": "True if the invoice is marked as paid"},
    "line_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "description": {"type": "string"},
          "quantity": {"type": "number"},
          "total": {"type": "number"}
        }
      }
    },
    "total_amount": {"type": "number"}
  },
  "required": ["invoice_number", "document_type"]
}
```

## Supported files

PDF (with a text layer or scanned), images (PNG, JPG, WebP, GIF, BMP), Word (DOCX, DOC, ODT), Excel (XLSX, and XLS from Excel 97-2003), CSV, emails (EML, and Outlook MSG) with their attachments, TXT and MD. XLS and MSG are read by the service only, not in local mode.

## More Information

- SDK and CLI: [clichefactory on PyPI](https://pypi.org/project/clichefactory/)
- MCP server: [clichefactory-mcp on PyPI](https://pypi.org/project/clichefactory-mcp/)
- Website: [clichefactory.com](https://clichefactory.com)
