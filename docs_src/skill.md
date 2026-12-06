---
name: clichefactory
description: Extract structured JSON from PDFs, images, DOCX, XLSX, CSV, EML with attachments, train DSPy pipelines, and convert documents to markdown using ClicheFactory.
---

<!--
The frame of skills/clichefactory/SKILL.md (the Claude plugin's skill).
scripts/render_docs.py fills it: the tool list from the server's tool
descriptions, the workflows and reference from the clichefactory package's
agent docs (clichefactory/agent_docs), rendered for the MCP tools.
-->

# ClicheFactory Document Intelligence

Use ClicheFactory when the user needs structured data extracted from documents, emails with attachments, scanned files, spreadsheets, or images.

The plugin provides the `clichefactory` MCP server with these tools:

<!-- mcp-tools: list -->

## Configuration

**Default: service mode** (ClicheFactory cloud — best extraction quality).

1. User needs a ClicheFactory API key from [clichefactory.com → Settings → API Keys](https://clichefactory.com) (`cliche-...`).
2. Set `CLICHEFACTORY_API_KEY` in the MCP server environment, or run `clichefactory configure` once in a terminal (saves to `~/.clichefactory/config.toml`).

**Advanced: local mode** (BYOK) — requires `LLM_MODEL_NAME` and `LLM_API_KEY`, plus the server started with the local extras (`uvx --from "clichefactory-mcp[local]" clichefactory-mcp`; plain `uvx clichefactory-mcp` leaves them out, and `doctor` then lists them as not installed). Only use when the user explicitly wants on-machine extraction.

**Training** (`start_training`, to customise extraction) runs on the user's own model key, read from `CLICHEFACTORY_LLM_API_KEY` in the MCP server environment. Never ask the user to paste a key into the conversation; if it is missing, ask them to add it to the server's environment.

Environment variables take precedence over the config file.

## Which workflow

1. The user has a setup saved in the web app, or mentions one: **Use a saved config**.
2. The user describes the fields but has no schema: **Draft a schema, then extract**.
3. The user gives a document and no description: call `to_markdown`, build a schema from what they ask for and what the document holds, then `extract`.
4. Many documents, or emails: **Process many documents**.
5. Something failed: **When an extraction fails**.
6. Extraction works but is not accurate enough on the user's documents, and fixing the schema has not been enough: **Customise extraction for the user's documents**.

<!-- include: workflows -->

<!-- include: reference/schema -->

<!-- include: reference/file-types -->
