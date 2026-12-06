<!--
The frame of cliche_mcp/docs/instructions.md, the server's instructions (what
an MCP client hands the assistant about this server). scripts/render_docs.py
fills it from the tool descriptions and the clichefactory package's agent docs.
-->
ClicheFactory MCP server: structured data from documents.

Tools:

<!-- mcp-tools: list -->

Default execution mode is service (ClicheFactory cloud): best quality, needs CLICHEFACTORY_API_KEY from clichefactory.com → Settings → API Keys. Local mode (BYOK) is available with mode="local" for advanced users.

If the user has a setup saved in the web app (a config_id, cfg-...), or mentions one, use a saved config. If they describe the fields but have no schema, draft one. Before a large batch, check the balance. If extraction works but is not accurate enough on the user's documents, customise it: a person who knows the documents reviews samples, and a model is trained on them. How schemas behave is in the extract tool's description.

<!-- include: workflows level=1 -->
