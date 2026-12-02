---
name: clichefactory
description: Extract structured JSON from PDFs, images, DOCX, XLSX, CSV, EML with attachments, train DSPy pipelines, and convert documents to markdown using ClicheFactory.
---

# ClicheFactory Document Intelligence

Use ClicheFactory when the user needs structured data extracted from documents, emails with attachments, scanned files, spreadsheets, or images.

The plugin provides the `clichefactory` MCP server with these tools:

- `extract`: Extract structured JSON from a document using a JSON schema, or a `config_id` saved in the ClicheFactory web app.
- `draft_model`: Draft a schema from the user's plain-language list of fields; its `json_schema` goes straight into `extract`.
- `to_markdown`: Convert a document to readable markdown before building a schema or debugging extraction.
- `doctor`: Check configuration, dependencies, credentials, and system binaries.
- `balance`: Show the credit balance and how many pages it still buys. Check it before a large batch; pass `include_cost: true` to `extract` to see what each call cost.
- `list_configs`: List the configs saved in the ClicheFactory web app (ID, name, mode, trained model, own model key, last publish), or pass a `config_id` to see that config's `json_schema`.

## Configuration

**Default: service mode** (ClicheFactory cloud — best extraction quality).

1. User needs a ClicheFactory API key from [clichefactory.com → Settings → API Keys](https://clichefactory.com) (`cliche-...`).
2. Set `CLICHEFACTORY_API_KEY` in the MCP server environment, or run `clichefactory configure` once in a terminal (saves to `~/.clichefactory/config.toml`).

**Advanced: local mode** (BYOK) — requires `LLM_MODEL_NAME` and `LLM_API_KEY`, plus the server started with the local extras (`uvx --from "clichefactory-mcp[local]" clichefactory-mcp`; plain `uvx clichefactory-mcp` leaves them out, and `doctor` then lists them as not installed). Only use when the user explicitly wants on-machine extraction.

Environment variables take precedence over the config file.

## Workflow

1. If the user has a setup saved in the ClicheFactory web app (a `config_id`, `cfg-...`), pass it to `extract` instead of a schema: it brings the schema, the mode, any model they trained and their own model key. If they mention a saved setup without its ID, call `list_configs` and pass the matching `config_id` to `extract`.
2. If the user describes the fields but has no schema, call `draft_model` with their description. Tell them what its `notes` say, and use its `json_schema` as the schema. To change it, call `draft_model` again with `current_model` set to the returned `model`.
3. Otherwise, if the user gives a document and no schema, call `to_markdown` first to inspect the contents, then build a JSON schema from the requested fields and the document.
4. Call `extract` with the file path and schema (service mode is the default).
5. If extraction returns validation errors, adjust the schema or field descriptions and retry.
6. If extraction fails entirely, call `doctor` to check whether the API key is configured.

## Schema Tips

Schemas follow standard JSON Schema. Add clear `description` fields for ambiguous values, normalized dates, totals, currencies, and line items.

- A yes/no question is `"type": "boolean"`; it comes back as `true` or `false`, never as "yes"/"no".
- When the answer is one of a few fixed options (document type, status), use `"type": "string"` with `"enum": [...]`. Only those values are accepted.
- `pattern` (e.g. a VIN `^[A-HJ-NPR-Z0-9]{17}$`), `minLength` / `maxLength` and `minimum` / `maximum` are checked. A value that breaks one, or an `enum`, is a validation error naming the field.
- Fields left out of `required` may come back `null`.

Example invoice schema:

```json
{
  "type": "object",
  "properties": {
    "invoice_number": {
      "type": "string"
    },
    "date": {
      "type": "string",
      "description": "Invoice date in YYYY-MM-DD format"
    },
    "vendor": {
      "type": "string"
    },
    "line_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "description": {
            "type": "string"
          },
          "quantity": {
            "type": "number"
          },
          "unit_price": {
            "type": "number"
          },
          "total": {
            "type": "number"
          }
        }
      }
    },
    "total_amount": {
      "type": "number"
    }
  }
}
```

Supported file types include PDF, PNG, JPG, JPEG, WebP, GIF, BMP, DOCX, DOC, ODT, XLSX, CSV, EML, TXT, and MD.
