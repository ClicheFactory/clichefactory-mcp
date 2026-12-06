ClicheFactory MCP server: structured data from documents.

Tools:

- `extract`: Extract structured data from a document using a JSON schema or a saved config.
- `draft_model`: Draft an extraction schema from a plain-language description of the fields.
- `to_markdown`: Convert a document to markdown text.
- `doctor`: Check ClicheFactory configuration, dependencies, and system binaries.
- `balance`: Show the ClicheFactory credit balance and how many pages it still buys.
- `list_configs`: List the setups the user saved in the ClicheFactory web app, or show one.
- `create_review_batch`: Start customising extraction: sample documents, prefilled for a person to review.
- `get_review_batch`: Read a review batch: its status, its review link and how many documents are reviewed.
- `start_training`: Train a model on a review batch's reviewed documents, with the user's own model key.
- `get_training`: Read a training run: its status, progress and scores, and once published, its config_id.

Default execution mode is service (ClicheFactory cloud): best quality, needs CLICHEFACTORY_API_KEY from clichefactory.com → Settings → API Keys. Local mode (BYOK) is available with mode="local" for advanced users.

If the user has a setup saved in the web app (a config_id, cfg-...), or mentions one, use a saved config. If they describe the fields but have no schema, draft one. Before a large batch, check the balance. If extraction works but is not accurate enough on the user's documents, customise it: a person who knows the documents reviews samples, and a model is trained on them. How schemas behave is in the extract tool's description.

# Draft a schema, then extract

Use this when the user says what they want from their documents but has no schema.

1. **Draft the data model.** Call `draft_model` with the user's description of the fields as `description`, in any language, for example "From transport orders: customer, loading and unloading place and date, goods, weight, agreed price".
2. **Read the notes to the user.** The result has `json_schema` (the schema for extraction, unchanged), `model` (the same model in the web app's editor format), `summary` and `notes`. The notes say what the draft assumed and what a schema could not express: tell the user about them before extracting many documents.
3. **Change it if needed.** Call `draft_model` again with the change as `description` and the previous `model` as `current_model`. Each call is independent, so always send the latest model back.
4. **Extract.** Call `extract` with the document as `file` and the `json_schema` as `schema`.
   The result is JSON with the schema's fields.

Each draft is one flat charge, and asking again with the same arguments within 24 hours returns the same draft without a second one. A description that cannot become a valid schema is an error and is not billed.

# Use a saved config

The user may keep a setup in the web app: a model saved and published as a config (Library → Configs), with a `config_id` (`cfg-...`). The config brings the schema, the extraction mode, a model they trained and their own model key, so you do not rebuild the schema in the conversation, and what they change there needs nothing here. This is also how a trained model is used from an assistant.

1. **Find the ID.** If the user mentions a saved setup but not its ID, call `list_configs`: it lists the configs published for the API key's account, newest first, with each one's `config_id` and `name`. Never the model key.
2. **See what it extracts.** `list_configs` with the `config_id` returns that config with its `json_schema`: the fields an extraction with it returns. It is empty when a trained model brings its own schema.
3. **Extract with it.** Call `extract` with `config_id` instead of `schema`.

Anything passed with the call, such as `schema` or `extraction_mode`, overrides the config's value; the config fills the rest. The service always uses the most recently published version, so re-publishing in the web app changes what the next call does. An unknown or revoked ID, or one from another account, is not found; these are not told apart.
Configs are service-side, so they do not work in local mode.

# Customise extraction for the user's documents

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

# Process many documents, emails included

1. **Check the balance first.** `balance` returns `pages_remaining`: per extraction mode, how many pages the balance still buys. Free pages (`free_extraction_pages_remaining`) are used before credits. An email counts as one page plus the pages of its attachments.
2. **Use one setup for the whole batch**: the same `config_id` (or `schema`) on every call, so every result has the same fields.
3. **Call `extract` once per document.** With `include_cost` set, each result comes with what it cost.

**Emails** (EML, and Outlook MSG) are read with their attachments: the body, every attached document (PDFs, scans, spreadsheets) and attached emails go into one extraction. So one schema can take the order number from the body and the totals from the attached invoice. MSG and the old Excel XLS are read by the service, not in local mode.

# When an extraction fails

- **A validation error** names the field whose value broke the schema (a type, `enum`, `pattern` or a limit). Look at the document as `to_markdown` returns it, then fix the field's type or `description` in the schema and try again. If the schema came from `draft_model`, describe the fix to `draft_model` with `current_model` instead of editing it by hand.
- **The fields are empty or wrong but valid.** Read the document as markdown first: what is not in the markdown cannot be extracted. Add a `description` to the field saying where the value is and in what format. A harder document type may need `extraction_mode` `robust` (extract, then verify), or a model trained on the user's own documents (see customising extraction, above).
- **No API key, or an invalid one**: call `doctor`, which shows what is configured. The user sets `CLICHEFACTORY_API_KEY` in the MCP server's environment, or runs `clichefactory configure` once.
- **Not enough credits**: call `balance`; the user tops up at clichefactory.com.
