---
name: clichefactory
description: Extract structured data from documents (PDF, images, DOCX, XLSX, CSV, EML) into validated JSON using ClicheFactory
metadata: {"openclaw": {"requires": {"bins": ["uvx"]}, "primaryEnv": "CLICHEFACTORY_API_KEY", "install": [{"id": "uv", "kind": "uv", "package": "clichefactory-mcp", "bins": ["clichefactory-mcp"], "label": "Install ClicheFactory MCP server (uv)"}]}}
---

<!--
The frame of integrations/openclaw/SKILL.md. scripts/render_docs.py fills it:
the tool sections from the server's tool descriptions, the workflows and
reference from the clichefactory package's agent docs, rendered for MCP.
-->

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

<!-- mcp-tools: sections level=3 -->

## Workflows

<!-- include: workflows level=3 -->

## Local mode (advanced)

For BYOK / on-machine extraction, start the server with the local extras and set LLM credentials:

```bash
openclaw mcp set clichefactory '{"command":"uvx","args":["--from","clichefactory-mcp[local]","clichefactory-mcp"],"env":{"LLM_MODEL_NAME":"gemini/gemini-3-flash-preview","LLM_API_KEY":"YOUR_KEY"}}'
```

`uvx` runs the server in its own environment, so a `pip install` elsewhere doesn't reach it: the
`--from "clichefactory-mcp[local]"` is what brings the local extras (about 2 GB on first start).
With plain `"args":["clichefactory-mcp"]`, local-mode calls fail with missing modules.

<!-- include: reference/schema -->

<!-- include: reference/file-types -->

## More Information

- SDK and CLI: [clichefactory on PyPI](https://pypi.org/project/clichefactory/)
- MCP server: [clichefactory-mcp on PyPI](https://pypi.org/project/clichefactory-mcp/)
- Website: [clichefactory.com](https://clichefactory.com)
