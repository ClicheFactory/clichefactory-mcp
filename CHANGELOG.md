# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
(pre-1.0: minor for additive features, patch for bugfix / dependency
bump / docs).

## [0.7.0] — 2026-12-06

### Added

- **Customise extraction: four tools.** When extraction works but is not
  accurate enough on the user's documents, an assistant can now run the same
  four steps as the SDK and the REST API:
  ([#14](https://github.com/ClicheFactory/clichefactory-mcp/issues/14))
  - `create_review_batch`: local `files` (uploaded first) and one of
    `schema`, a drafted `model` or a saved `config_id`, plus an optional
    `name`. Returns `batch_id`, `review_url` and `status`. The link is for a
    person who knows the documents, not for the assistant; the tool says so.
  - `get_review_batch`: `status`, `review_url` and the `items` counts
    (`total`, `prefilled`, `failed`, `reviewed`, `corrected`).
  - `start_training`: `batch_id` and `provider_model`. The model key is read
    from the server's environment (`CLICHEFACTORY_LLM_API_KEY`, or
    `LLM_API_KEY`), never taken as a tool argument and never put in a
    result, so it stays out of the conversation. Leave `provider_model` out
    when the batch came from a `config_id` with a model key. A key configured
    with `LLM_MODEL_NAME` for another provider is refused before anything is
    sent. A batch or account that is already training, too few reviewed
    documents, or no credits come back with a hint naming these tools.
  - `get_training`: `status`, `progress`, `error`, `scores.untrained` vs
    `scores.trained` and, once published, the trained `config_id`.
- **The "customise" workflow** in the skills and the server instructions,
  rendered from the clichefactory package's agent docs like the others, and
  `tests/test_docs.py` holds the tools to the names the workflow uses.

### Changed

- `LLM_API_KEY` is no longer described as local mode only: `start_training`
  sends it (README, `server.json`, `smithery.yaml`).
- Requires `clichefactory>=0.15.0` (for the review batch and training
  methods, and the workflow).

## [0.6.0] — 2026-12-02

### Changed

- **The skills, the instructions and the shared tool docs are generated** from
  the workflows written once in the clichefactory package
  (`clichefactory.agent_docs`), which Emio's `llms.txt` and the SDK's
  published skill are rendered from too. `skills/clichefactory/SKILL.md`,
  `integrations/openclaw/SKILL.md`, the server's instructions and the schema
  rules in `extract`'s description come from there, rendered for these tools;
  the tool lists and the OpenClaw tool sections come from the tools' own
  descriptions. `scripts/render_docs.py` regenerates them, with `docs_src/` as
  the frames, and `tests/test_docs.py` fails when a copy is stale or when a
  workflow names a tool or parameter this server does not have.
  ([#8](https://github.com/ClicheFactory/clichefactory-mcp/issues/8))
- **More in the instructions.** Assistants get the same workflows as the
  skills: drafting a schema, using a saved config, many documents and emails
  (check `balance` first; an email is one page plus its attachments), and what
  to do when an extraction fails.
- Requires `clichefactory>=0.13.0` (for `clichefactory.agent_docs`).

## [0.5.0] — 2026-12-02

### Added

- **`list_configs` tool.** An assistant can now find a saved `config_id`
  instead of asking the user to copy `cfg-...` out of the web app. Without an
  argument it lists the configs published in the web app for the API key's
  account, newest first: `config_id`, `name`, `extraction_mode`, `has_schema`,
  `artifact_id`, `model_name`, `has_byok_key` and `updated_at`. With a
  `config_id` it returns that config plus its `json_schema`, so the assistant
  can see which fields `extract` will return. The model key is never shown.
  Service mode only, not billed. The server instructions now say to call it
  when the user mentions a saved setup.
  ([#11](https://github.com/ClicheFactory/clichefactory-mcp/issues/11))

### Changed

- Requires `clichefactory>=0.12.0` (for `client.configs()` /
  `client.config()`).

## [0.4.1] — 2026-12-01

### Fixed

- **Docs: local mode with `uvx`.** The local-mode client config ran
  `uvx clichefactory-mcp`, which installs the server without the `local`
  extras, so local extraction failed with missing modules however the extras
  had been installed with `pip`. It is now
  `uvx --from "clichefactory-mcp[local]" clichefactory-mcp`, in the README and
  both skills, with a note on running a `pip`-installed copy instead.
  ([#1](https://github.com/ClicheFactory/clichefactory-mcp/issues/1))

## [0.4.0] — 2026-12-01

### Added

- **`config_id` on `extract`.** Pass the ID of a setup saved and published in
  the ClicheFactory web app (`cfg-...`) instead of a schema: it brings the
  schema, the extraction mode, a trained model and the user's own model key,
  so changes made there need nothing in the conversation. This is how a
  trained model is used from an assistant. Anything passed inline (`schema`,
  `extraction_mode`, `model`) overrides the config. Service mode only.
  `schema` is now optional when `config_id` or `artifact_id` is given.

### Changed

- **`draft_model` calls the SDK** (`client.draft_model_async`) instead of its
  own HTTP code. Same tool, same output. Retries after a lost response now
  replay the draft instead of billing a second one, the same request within 24
  hours returns the same draft, and a configured BYOK model and key are used
  for the draft as they are for extraction.
- Requires `clichefactory>=0.11.0`, which adds `draft_model`.

## [0.3.0] — 2026-11-23

### Added

- **`draft_model` tool.** Describe the fields you need in plain language (any
  language) and get a schema back: `json_schema` goes straight into
  `extract`, `model` is sent back as `current_model` to refine the draft, and
  `notes` say what the draft assumed or could not express. Service mode
  (`POST /v1/models/draft`), billed per draft.

### Changed

- **Schemas can say more, and the tool descriptions say so.** `enum` limits a
  field to the listed values; `pattern`, `minLength` / `maxLength` and
  `minimum` / `maximum` are checked, so a value that breaks one is a
  validation error naming the field. A `boolean` field comes back as `true` /
  `false`, never as "yes" / "no". The example schema shows both.
- Requires `clichefactory>=0.10.0`, which enforces these keywords in local mode
  too (service mode enforces them server-side).

## [0.2.0] — 2026-11-14

Same code as 0.2.0rc1. This release also updates the MCP registry entry (it was at 0.1.7).

### Added

- **`balance` tool:** the credit balance of the configured API key's
  account, the free extraction pages left, and how many pages the balance
  still buys per extraction mode (`fast`, `balanced`, `robust`) and for
  to-markdown. Lets an agent check it can afford a batch before starting.
  Service mode only.
- **`extract(include_cost=true)`:** wraps the output as
  `{"result": ..., "cost": {"pages", "credits_used", "credits_per_page"}}`.
  Without it the output is unchanged. Service mode only; local (BYOK)
  extractions return a clear error, since nothing is billed.

### Changed

- Requires `clichefactory>=0.9.0`, which also reads each email attachment
  once (forwarded emails included, with their text) and skips signature
  logos.
- Releases are published by GitHub Actions from version tags; final
  releases also update the MCP registry entry, which had stayed at 0.1.7.

## [0.2.0rc1] — 2026-11-14

Release candidate: try it with `uvx clichefactory-mcp==0.2.0rc1`.

### Added

- **`balance` tool:** the credit balance of the configured API key's
  account, the free extraction pages left, and how many pages the balance
  still buys per extraction mode (`fast`, `balanced`, `robust`) and for
  to-markdown. Lets an agent check it can afford a batch before starting.
  Service mode only.
- **`extract(include_cost=true)`:** wraps the output as
  `{"result": ..., "cost": {"pages", "credits_used", "credits_per_page"}}`.
  Without it the output is unchanged. Service mode only; local (BYOK)
  extractions return a clear error, since nothing is billed.

### Changed

- Requires `clichefactory>=0.9.0`, which also reads each email attachment
  once (forwarded emails included, with their text) and skips signature
  logos.
- Releases are published by GitHub Actions from version tags; final
  releases also update the MCP registry entry, which had stayed at 0.1.7.

## [0.1.9] — 2026-06-16

### Changed

- **Service mode is now the documented default.** README, skills, Smithery
  config, and MCP server instructions all lead with
  `CLICHEFACTORY_API_KEY` instead of local BYOK credentials.
- Added a Quick Start section covering signup, API key creation, and
  `clichefactory configure` as the one-time setup path.
- `build_client()` auto-detects mode from credentials when the `mode`
  tool parameter is omitted (API key → service, LLM key → local).
- Improved missing-API-key error hint with a direct onboarding path
  (clichefactory.com → Settings → API Keys).
- `doctor` is quieter for service-mode users — local parsing deps and
  system binaries are reported as informational instead of warnings.

## [0.1.8] — 2026-05-18

### Added

- Added Open Plugins metadata for cursor.directory discovery, including
  `.plugin/plugin.json`, root `.mcp.json`, and a discoverable
  `skills/clichefactory/SKILL.md`.

### Changed

- Updated Open Plugins description to:
  "Extract structured JSON from PDFs, images, DOCX, XLSX, CSV, EML with
  attachments, train your DSPy pipelines and more using ClicheFactory."
- Updated MCP Registry description with a shorter variant to fit the
  registry's 100-character limit.

## [0.1.7] — 2026-05-18

### Added

- Added MCP Registry verification metadata for
  `io.github.ClicheFactory/clichefactory-mcp`.
- Added `server.json` for publishing `clichefactory-mcp` to the
  official MCP Registry, including discovery metadata for document
  extraction, emails with attachments, and custom DSPy-trained
  pipelines.

## [0.1.6] — 2026-05-14

### Changed

- Bumped `clichefactory` floor to `>=0.6.1` to pick up the SDK's
  parser-registry fixes. `XlsxParser` and `DocxParser` can now be
  instantiated through `MediaParserRegistry` (prior versions raised
  `TypeError: __init__() got an unexpected keyword argument
  'media_parser_registry'` the moment an `.xlsx` or `.docx` went
  through the canonical `MediaRouter` path, so local-mode `extract`
  and `to_markdown` on those formats silently fell out of the
  parser pipeline). Also picks up `.odt` going through LibreOffice
  (`soffice`) instead of pandoc — local-mode users now only need
  `libreoffice-core` on PATH for `.doc` / `.odt` conversion.
  No public MCP tool surface changed.

## [0.1.5] — 2026-05-11

### Changed

- Bumped `clichefactory` floor to `>=0.6.0` to pick up the SDK's
  in-flight 409 polling and the new
  `clichefactory.AlreadyInFlightError` typed error. Service-mode
  `extract` and `to_markdown` calls no longer crash with an opaque
  `ParsingError` / `ExtractionError` when an identical request is
  still being processed by the ClicheFactory service — the SDK now
  polls with a more generous attempt budget (default 6 attempts ×
  60 s cap) until the original attempt finishes and replays. Plain
  client-side 409s (e.g. fingerprint mismatches on a reused
  idempotency key) still fail fast. No public MCP tool surface
  changed.

## [0.1.4] — 2026-05-10

### Changed

- Bumped `clichefactory` floor to `>=0.5.1` to pick up the SDK's
  Docling-adapter page-marker fix. The SDK now emits canonical
  `<!-- cf:page N -->` markers from `to_markdown()`, so
  `PageChunker(pages_per_chunk=N)` actually splits multi-page
  documents on page boundaries instead of falling back to
  `TokenChunker` and producing a single chunk for any multi-page
  document under the token cap. The MCP server's local-mode
  `extract` and `to_markdown` tools route through this code path,
  so fresh installs of the MCP server now pick up the fix
  transparently. No public MCP tool surface changed.

## [0.1.3] — 2026-05-10

### Changed

- Bumped `clichefactory` floor to `>=0.5.0` to track the SDK's latest
  minor. No public MCP tool surface changed — this is purely a
  dependency-floor bump. See the SDK's CHANGELOG for SDK-side details.

## [0.1.2] — 2026-05-10

### Changed

- Bumped `clichefactory` floor to `>=0.4.2` to pick up the SDK's new
  default service base URL. Service-mode MCP installs now talk to
  `https://api.clichefactory.com` out of the box — `CLICHEFACTORY_API_KEY`
  is the only env var most users need. `CLICHEFACTORY_API_URL` remains
  available as the override for local development and
  self-hosted instances.

### Documentation

- Dropped the redundant `"CLICHEFACTORY_API_URL": "https://api.clichefactory.com"`
  from the Cursor and OpenClaw service-mode example snippets — it was
  always equivalent to the SDK default since the floor is now `>=0.4.2`.
- Tightened the env-vars table description for `CLICHEFACTORY_API_URL`
  to make it explicit that it overrides the default rather than enables
  it.

## [0.1.1] — 2026-05-09

### Changed

- Bumped `clichefactory` floor to `>=0.4.0` to pick up the SDK's
  fast-mode MIME degradation. `mode="fast"` extract calls on EML,
  DOCX, XLSX, CSV, ODT and DOC inputs now succeed transparently
  instead of raising the vendor's `400 INVALID_ARGUMENT: Unsupported
  MIME type` (the SDK pre-flights `AIClient.supports_bytes(mime)`
  and parses unsupported types to markdown locally before a single
  `extract(text, schema)` call). PDFs and common image MIMEs keep
  the multimodal raw-bytes path unchanged. No public MCP tool
  surface changed.

## [0.1.0] — 2026-05-05

### Added

- Initial public release. MCP server exposing `extract`,
  `to_markdown` and `doctor` tools backed by the `clichefactory`
  SDK in either local (BYOK) or service (ClicheFactory cloud) mode.
