# clichefactory-mcp

<!-- mcp-name: io.github.ClicheFactory/clichefactory-mcp -->

MCP (Model Context Protocol) server for [ClicheFactory](https://clichefactory.com) — structured data extraction from documents.

This server exposes ClicheFactory's extraction and document conversion capabilities as MCP tools, allowing AI assistants in Cursor, Claude Desktop, OpenClaw, and other MCP-compatible clients to extract structured data from PDFs, images, DOCX, XLSX, CSV, EML, and more.

## Quick start (recommended — service mode)

Service mode uses the ClicheFactory cloud for the best extraction quality. You only need one API key.

1. **Sign up** at [clichefactory.com](https://clichefactory.com) — free pages included, no credit card required.
2. **Create an API key** in [Settings → API Keys](https://clichefactory.com) (format: `cliche-...`).
3. **Install** the MCP server:

   ```bash
   pip install clichefactory-mcp
   ```

4. **Configure** — either paste the key into your MCP client (see below) **or** run once in a terminal:

   ```bash
   pip install clichefactory   # if you don't have the CLI yet
   clichefactory configure
   ```

   The interactive wizard saves credentials to `~/.clichefactory/config.toml`, which the MCP server reads automatically.

That's it — one env var (`CLICHEFACTORY_API_KEY`) or a config file, and you're on hosted extraction.

## Tools

| Tool | Description |
|------|-------------|
| `extract` | Extract structured JSON from a document using a schema |
| `draft_model` | Draft a schema from a plain-language list of fields (service mode) |
| `to_markdown` | Convert a document to markdown text |
| `doctor` | Check configuration, dependencies, and system binaries |
| `balance` | Show your credit balance and how many pages it still buys (service mode) |
| `list_configs` | List the configs saved in the web app, or show one with its schema (service mode) |

### `extract`

The main tool. Pass a document file and a JSON schema, or a saved config, and get structured data back.

Supports all extraction modes:

| Mode | Description | Requires |
|------|-------------|----------|
| *(default)* | OCR + LLM extraction | Service API key (recommended) |
| `fast` | Fastest pipeline | Service API key |
| `trained` | Trained pipeline artifact | Service + `artifact_id` (or a `config_id` that has one) |
| `robust` | Two-stage extract + verify | Service only |
| `robust-trained` | Trained extract + verification | Service + `artifact_id` (or a `config_id` that has one) |

The schema can be provided as:
- **File path**: absolute path to a `.json` schema file
- **Inline dict**: the LLM constructs a JSON schema from the conversation (e.g., the user says *"extract the invoice number and total"* and the LLM builds `{"type": "object", "properties": {"invoice_number": {"type": "string"}, "total": {"type": "number"}}}`)

**Saved configs (`config_id`).** Instead of a schema, pass the ID of a setup saved and
published in the [ClicheFactory web app](https://clichefactory.com) (Library → Configs,
`cfg-...`). It brings the schema, the extraction mode, a trained model if the user has one,
and their own model key, so changing the fields in the web app needs nothing in the
conversation. This is how a model trained in the web app is used from an assistant. Anything
passed inline (`schema`, `extraction_mode`, `model`) overrides the config's value. Service mode only.

In service mode, pass `include_cost: true` to see what the call cost. The output is then
`{"result": <extracted data>, "cost": {"pages": 3, "credits_used": 30, "credits_per_page": 10}}`
(`credits_used` is 0 when free pages covered it). Without it, the output is the extracted data as before.

What the schema can say, and what comes back:

| In the schema | In the output |
|---|---|
| `"type": "string"` / `"integer"` / `"number"` | a JSON string / whole number / number |
| `"type": "boolean"` | `true` or `false` (never `"yes"` / `"no"`) |
| `"enum": [...]` on a string | one of the listed values; anything else is a validation error |
| `pattern`, `minLength` / `maxLength`, `minimum` / `maximum` | checked; a value that breaks one is a validation error naming the field |
| a field left out of `required` | may be `null` when the document doesn't have it |

### `draft_model`

For when there is no schema yet. Describe the fields in any language (*"from vehicle registration photos: the VIN, the owner, the document type, and whether the photo is sharp"*) and get back:

- `json_schema`: pass it to `extract` as `schema`, unchanged;
- `model`: send it back as `current_model` with a change (*"also the first registration date"*) to refine the draft;
- `summary` and `notes`: what the draft assumed or could not express. Worth reading before a large batch.

Billed per draft (see `balance`); a draft that can't be turned into a valid model is not billed and returns the problems.

### `to_markdown`

Converts any supported document to markdown. Useful for inspecting document contents or feeding them to the LLM for analysis before deciding on an extraction schema.

### `doctor`

Runs diagnostics on the ClicheFactory setup — config file, API keys, Python dependencies, system binaries. Call this when things aren't working.

### `balance`

The credit balance of the account your `CLICHEFACTORY_API_KEY` belongs to: credits, free extraction pages left, and for each extraction mode (`fast`, `balanced`, `robust`) and to-markdown, how many pages the balance still buys. Useful before a large batch. Service mode only.

### `list_configs`

The configs saved and published in the [ClicheFactory web app](https://clichefactory.com) for the account your `CLICHEFACTORY_API_KEY` belongs to, so the assistant can find the `config_id` for *"use my invoice setup"* instead of asking for it. Without an argument it lists them, newest publish first: `config_id`, `name`, `extraction_mode`, `has_schema`, `artifact_id` (a trained model), `model_name`, `has_byok_key` and `updated_at`. Pass a `config_id` to get that one config plus its `json_schema`, the fields `extract` will return with it. The model key is never returned (`has_byok_key` only says whether there is one). Service mode only, not billed.

## Execution Modes

The server defaults to **service mode** (ClicheFactory cloud). Local mode is available for BYOK / air-gapped use.

- **`service`** *(recommended)* — Uses the ClicheFactory cloud service. Requires a ClicheFactory API key. Supports all extraction modes including trained pipelines and robust verification. Best extraction quality out of the box.

- **`local`** *(advanced)* — Runs extraction on your machine. You bring your own LLM key (BYOK). Requires the `local` extras, ~2 GB of parsing/OCR dependencies (`pip install "clichefactory-mcp[local]"`, or `uvx --from "clichefactory-mcp[local]" clichefactory-mcp`; see [Local mode](#local-mode-advanced)), plus system binaries (tesseract, LibreOffice). Quality depends on your local setup.

## Installation

### Prerequisites

- Python ≥ 3.12
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

### From PyPI

```bash
pip install clichefactory-mcp
```

For local-mode extraction (BYOK, runs on your machine), install with the local extras:

```bash
pip install "clichefactory-mcp[local]"
```

The client configs below start the server with `uvx`, which runs it in its own
environment and ignores what you installed with `pip`. Plain `uvx clichefactory-mcp`
installs the server **without** the local extras; for local mode, name them with
`--from` (see [Local mode](#local-mode-advanced)).

## Configuration

### Environment Variables

Set these in your MCP client configuration (see below) or in `~/.clichefactory/config.toml` via `clichefactory configure`.

| Variable | Required | Description |
|----------|----------|-------------|
| `CLICHEFACTORY_API_KEY` | **Yes** (service mode) | ClicheFactory API key from Settings → API Keys (`cliche-...`) |
| `CLICHEFACTORY_API_URL` | No | Override the default service URL (`https://api.clichefactory.com`); useful for local development against a self-hosted ClicheFactory backend |
| `LLM_MODEL_NAME` | Local mode only | Model name, e.g. `gemini/gemini-3-flash-preview` |
| `LLM_API_KEY` | Local mode only | API key for the LLM provider |
| `OCR_MODEL_NAME` | No | Separate OCR/VLM model (defaults to main model) |
| `OCR_API_KEY` | No | API key for OCR model (defaults to main key) |

Environment variables take precedence over the config file at `~/.clichefactory/config.toml`.

### Cursor

Add to `.cursor/mcp.json` in your project (or global Cursor settings):

```json
{
  "mcpServers": {
    "clichefactory": {
      "command": "uvx",
      "args": ["clichefactory-mcp"],
      "env": {
        "CLICHEFACTORY_API_KEY": "cliche-your-key-here"
      }
    }
  }
}
```

For local development from a git checkout, replace `uvx` with:

```json
"command": "uv",
"args": ["--directory", "/absolute/path/to/cliche-mcp", "run", "clichefactory-mcp"]
```

### Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "clichefactory": {
      "command": "uvx",
      "args": ["clichefactory-mcp"],
      "env": {
        "CLICHEFACTORY_API_KEY": "cliche-your-key-here"
      }
    }
  }
}
```

### OpenClaw

Register the MCP server with your [OpenClaw](https://github.com/openclaw/openclaw) agent:

```bash
openclaw mcp set clichefactory '{"command":"uvx","args":["clichefactory-mcp"],"env":{"CLICHEFACTORY_API_KEY":"cliche-your-key-here"}}'
```

Verify with `openclaw mcp list`. The agent can now use the `extract`, `draft_model`, `to_markdown`, `doctor`, `balance` and `list_configs` tools in any conversation.

An OpenClaw skill with agent instructions is also available in [`integrations/openclaw/`](integrations/openclaw/SKILL.md). To install it into your workspace:

```bash
cp -r /path/to/cliche-mcp/integrations/openclaw ~/.openclaw/skills/clichefactory
```

Or, once published to ClawHub:

```bash
openclaw skills install clichefactory
```

### Local mode (advanced)

If you prefer BYOK extraction on your machine, start the server with the local extras and set LLM credentials:

```json
{
  "mcpServers": {
    "clichefactory": {
      "command": "uvx",
      "args": ["--from", "clichefactory-mcp[local]", "clichefactory-mcp"],
      "env": {
        "LLM_MODEL_NAME": "gemini/gemini-3-flash-preview",
        "LLM_API_KEY": "your-gemini-api-key"
      }
    }
  }
}
```

`uvx` keeps the local extras out unless `--from "clichefactory-mcp[local]"` names them: with
plain `"args": ["clichefactory-mcp"]`, local-mode calls fail with missing modules (the
`doctor` tool lists them). The first start downloads about 2 GB, so it can take a few
minutes. You still need the system binaries (tesseract, LibreOffice).

Without `uvx`, run the copy you installed with `pip install "clichefactory-mcp[local]"`:
set `"command"` to the absolute path of its `clichefactory-mcp` executable (`which
clichefactory-mcp` in the environment you installed it into) and leave `"args"` empty.

Pass `mode="local"` explicitly in tool calls, or run `clichefactory configure --local` to set local as the default in `~/.clichefactory/config.toml`.

<!-- agent-docs:file-types -->
## Supported files

PDF (with a text layer or scanned), images (PNG, JPG, WebP, GIF, BMP), Word (DOCX, DOC, ODT), Excel (XLSX, and XLS from Excel 97-2003), CSV, emails (EML, and Outlook MSG) with their attachments, TXT and MD. XLS and MSG are read by the service only, not in local mode.
<!-- /agent-docs:file-types -->

## Differences from the CLI

This MCP server covers the core extraction and conversion workflows. The following CLI features are **not included** in v1:

| Feature | Reason |
|---------|--------|
| Batch operations (`extract-batch`, `to-markdown-batch`) | MCP tools are typically called one-at-a-time by the LLM. For multiple documents, the LLM calls `extract` in sequence. Batch support may be added in a future version. |
| `configure` | Interactive prompts don't work in MCP. Use env vars or run `clichefactory configure` in a terminal. |
| `--output` / `-o` flag | MCP tools return results directly to the LLM rather than writing to files. |
| `allow_partial` | Not exposed as a tool parameter in v1. |
| OCR engine selection | Uses the SDK defaults (RapidOCR). Configure via `~/.clichefactory/config.toml` or pass parsing options through the SDK if needed. |

## Development

```bash
# Install in development mode
uv sync

# Run the server directly (stdio transport, for testing with MCP clients)
uv run clichefactory-mcp

# Inspect available tools (requires mcp CLI)
uv run mcp dev cliche_mcp/server.py
```

### Generated docs

The two `SKILL.md` files, the server's instructions (`cliche_mcp/docs/instructions.md`),
the schema rules in `extract`'s description (`cliche_mcp/docs/schema.md`) and the
"Supported files" section above are generated. The workflows and reference in them are
written once in the `clichefactory` package (`clichefactory/agent_docs`), where Emio's
`llms.txt` and the SDK's published skill come from too; the frames in `docs_src/` hold
what is this server's own, and the tool lists come from the tools' descriptions. Edit
those, then:

```bash
uv run python scripts/render_docs.py
```

`tests/test_docs.py` fails while a generated file is stale, or when a workflow names a
tool or parameter the server does not have. After bumping the `clichefactory` pin, run
the script and commit what changed.

## License

[MIT](LICENSE) — Copyright (c) 2026 Urban Susnik s.p.
