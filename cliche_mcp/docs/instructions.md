ClicheFactory MCP server: structured data from documents.

Tools:

- `extract`: Extract structured data from a document using a JSON schema or a saved config.
- `draft_model`: Draft an extraction schema from a plain-language description of the fields.
- `to_markdown`: Convert a document to markdown text.
- `doctor`: Check ClicheFactory configuration, dependencies, and system binaries.
- `balance`: Show the ClicheFactory credit balance and how many pages it still buys.
- `list_configs`: List the setups the user saved in the ClicheFactory web app, or show one.

Default execution mode is service (ClicheFactory cloud): best quality, needs CLICHEFACTORY_API_KEY from clichefactory.com → Settings → API Keys. Local mode (BYOK) is available with mode="local" for advanced users.

If the user has a setup saved in the web app (a config_id, cfg-...), or mentions one, use a saved config. If they describe the fields but have no schema, draft one. Before a large batch, check the balance. How schemas behave is in the extract tool's description.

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

# Process many documents, emails included

1. **Check the balance first.** `balance` returns `pages_remaining`: per extraction mode, how many pages the balance still buys. Free pages (`free_extraction_pages_remaining`) are used before credits. An email counts as one page plus the pages of its attachments.
2. **Use one setup for the whole batch**: the same `config_id` (or `schema`) on every call, so every result has the same fields.
3. **Call `extract` once per document.** With `include_cost` set, each result comes with what it cost.

**Emails** (EML, and Outlook MSG) are read with their attachments: the body, every attached document (PDFs, scans, spreadsheets) and attached emails go into one extraction. So one schema can take the order number from the body and the totals from the attached invoice. MSG and the old Excel XLS are read by the service, not in local mode.

# When an extraction fails

- **A validation error** names the field whose value broke the schema (a type, `enum`, `pattern` or a limit). Look at the document as `to_markdown` returns it, then fix the field's type or `description` in the schema and try again. If the schema came from `draft_model`, describe the fix to `draft_model` with `current_model` instead of editing it by hand.
- **The fields are empty or wrong but valid.** Read the document as markdown first: what is not in the markdown cannot be extracted. Add a `description` to the field saying where the value is and in what format. A harder document type may need `extraction_mode` `robust` (extract, then verify), or a model the user trains in the web app and passes as a config.
- **No API key, or an invalid one**: call `doctor`, which shows what is configured. The user sets `CLICHEFACTORY_API_KEY` in the MCP server's environment, or runs `clichefactory configure` once.
- **Not enough credits**: call `balance`; the user tops up at clichefactory.com.
