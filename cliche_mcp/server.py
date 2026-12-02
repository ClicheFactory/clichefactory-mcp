"""
ClicheFactory MCP server.

Exposes document extraction and conversion tools via the Model Context Protocol.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from clichefactory.errors import ModelDraftError, NotFoundError

from cliche_mcp.helpers import (
    build_client,
    format_error,
    resolve_schema,
    run_doctor,
)

mcp = FastMCP(
    "clichefactory-mcp",
    instructions=(
        "ClicheFactory MCP server for structured data extraction from documents.\n\n"
        "Tools:\n"
        "- extract: Pull structured JSON from a document using a schema.\n"
        "- draft_model: Turn a plain-language list of fields into a schema for extract.\n"
        "- to_markdown: Convert a document to readable markdown.\n"
        "- doctor: Check configuration and dependencies.\n"
        "- balance: Show the credit balance and how many pages it still buys.\n"
        "- list_configs: List the setups saved in the ClicheFactory web app, or show "
        "one with its schema.\n\n"
        "Default execution mode is service (ClicheFactory cloud) — best quality, "
        "requires CLICHEFACTORY_API_KEY from clichefactory.com → Settings → API Keys.\n"
        "Local mode (BYOK) is available via mode=\"local\" for advanced users.\n\n"
        "No schema yet? Call draft_model with what the user wants extracted, read its "
        "notes, then pass its json_schema to extract as the schema.\n\n"
        "If the user has a setup saved in the ClicheFactory web app (a config_id, "
        "cfg-...), pass it to extract instead of a schema: it brings the schema, the "
        "mode, any model they trained and their own model key. This is how a trained "
        "model is used from here. If the user mentions a saved setup, call "
        "list_configs and pass the matching config_id to extract.\n\n"
        "Schemas are JSON Schema. enum limits a field to listed values; pattern, "
        "minLength/maxLength and minimum/maximum are checked; a boolean field comes "
        "back as JSON true or false (null when an optional one isn't answered). "
        "A value that breaks enum or pattern is a validation error naming the field.\n\n"
        "If extraction fails, call doctor to check credentials. "
        "If extract returns a validation error, try to_markdown first to inspect the "
        "document, then build a better schema from what you see.\n\n"
        "Run doctor when something fails to check what is configured. "
        "Before a large batch, call balance to check there are enough pages left; "
        "pass include_cost=true to extract to see what each call cost."
    ),
)


@mcp.tool()
async def extract(
    file: str,
    schema: str | dict[str, Any] | None = None,
    config_id: str | None = None,
    mode: str | None = None,
    extraction_mode: str | None = None,
    artifact_id: str | None = None,
    model: str | None = None,
    model_api_key: str | None = None,
    ocr_model: str | None = None,
    ocr_api_key: str | None = None,
    include_cost: bool = False,
) -> str:
    """Extract structured data from a document using a JSON schema or a saved config.

    Takes a document file (PDF, image, DOCX, XLSX, CSV, EML, etc.) and either a
    JSON schema describing the fields to extract or a config_id. Returns the
    extracted data as JSON.

    If extraction fails or returns a validation error, try:
    1. Calling doctor to verify the ClicheFactory API key is configured.
    2. Using to_markdown first to inspect the document, then adjusting the schema.
    3. Using extraction_mode="fast" for simpler documents.

    Args:
        file: Absolute path to the document file.
        schema: Either an absolute file path to a JSON schema, or an inline
            JSON schema object, e.g. the json_schema from draft_model. Required
            unless config_id or artifact_id is given. Example:
            {"type": "object", "properties": {
                "invoice_number": {"type": "string"},
                "total": {"type": "number"},
                "document_type": {"type": "string", "enum": ["invoice", "credit_note", "other"]},
                "is_paid": {"type": "boolean", "description": "True if marked as paid"}},
             "required": ["invoice_number", "document_type"]}
            Fields not in "required" may come back null. enum values are the
            only ones accepted; pattern, minLength/maxLength and minimum/maximum
            are checked too, and a value that breaks one is a validation error.
            A boolean comes back as true or false, never as "yes"/"no".
        config_id: ID of a setup the user saved and published in the
            ClicheFactory web app (cfg-..., Library → Configs). It supplies the
            schema, the extraction mode, a trained model if they have one, and
            their own model key, so changes they make there need nothing here.
            This is how a trained model reaches you. Anything you also pass
            (schema, extraction_mode, model) overrides the config's value.
            Service mode only.
        mode: Execution mode — "service" (ClicheFactory cloud, default) or
            "local" (BYOK, runs on user's machine). Auto-detected from credentials
            when omitted.
        extraction_mode: Extraction strategy. Options:
            - omit for standard OCR + LLM extraction (most reliable).
            - "fast" — send raw bytes to a multimodal LLM, skipping OCR (faster).
            - "trained" — use a trained pipeline artifact (service only, needs artifact_id).
            - "robust" — two-stage extract + verify (service only).
            - "robust-trained" — trained extract + verify (service only, needs artifact_id).
        artifact_id: Trained pipeline artifact ID from ClicheFactory / Emio.
            Required when extraction_mode is "trained" or "robust-trained".
        model: LLM model override (e.g. "gemini/gemini-3-flash-preview", "openai/gpt-4o").
        model_api_key: API key for the model override.
        ocr_model: Separate model for OCR/VLM tasks (optional, defaults to main model).
        ocr_api_key: API key for the OCR model.
        include_cost: Service mode only. When true, the result is wrapped as
            {"result": <extracted data>, "cost": {"pages", "credits_used",
            "credits_per_page"}}. credits_used is 0 when free pages covered it.

    Returns:
        JSON string with the extracted data matching the provided schema
        (wrapped with its cost when include_cost is true).
    """
    try:
        p = Path(file)
        if not p.is_file():
            return f"Error: File not found: {file}"
        if schema is None and not config_id and not artifact_id:
            return (
                "Error: extract needs a schema, or a config_id saved in the ClicheFactory "
                "web app.\nHint: No schema yet? Call draft_model with the fields the user wants."
            )

        schema_dict = resolve_schema(schema) if schema is not None else None

        client = build_client(
            mode=mode,
            model=model,
            model_api_key=model_api_key,
            ocr_model=ocr_model,
            ocr_api_key=ocr_api_key,
        )

        if config_id and client.mode != "service":
            return (
                "Error: config_id needs service mode: the config is stored on ClicheFactory.\n"
                'Hint: Drop mode="local", and set CLICHEFACTORY_API_KEY if it is not set.'
            )

        cliche = client.cliche(schema_dict, artifact_id=artifact_id, config_id=config_id)
        cost = None
        if include_cost:
            if client.mode != "service":
                return (
                    "Error: include_cost needs service mode. Local (BYOK) extractions "
                    "run on your own model key, so ClicheFactory bills nothing for them."
                )
            result, cost = await cliche.extract_async(
                file=file, mode=extraction_mode, return_cost=True
            )
        else:
            result = await cliche.extract_async(file=file, mode=extraction_mode)

        if hasattr(result, "model_dump"):
            data = result.model_dump(mode="json")
        elif hasattr(result, "raw"):
            data = {"raw": result.raw, "validation_errors": result.validation_errors}
        else:
            data = result

        if cost is not None:
            data = {"result": data, "cost": cost.model_dump(mode="json")}

        return json.dumps(data, indent=2, ensure_ascii=False, default=str)

    except Exception as e:
        return format_error(e)


@mcp.tool()
async def draft_model(
    description: str,
    current_model: dict[str, Any] | None = None,
    language: str | None = None,
) -> str:
    """Draft an extraction schema from a plain-language description of the fields.

    Use it when the user says what they want from their documents but has no
    schema. Then pass the returned json_schema to extract as `schema`. Service
    mode only (needs CLICHEFACTORY_API_KEY); one flat charge per draft, see
    balance. If a model and its key are configured (LLM_MODEL_NAME and
    LLM_API_KEY), the draft runs on them at the BYOK rate. The same request
    within 24 hours returns the same draft without a second charge.

    Args:
        description: What to extract, in any language, e.g. "From vehicle
            registration photos: the VIN, the owner, the document type
            (registration, insurance or other), and whether the photo is sharp".
            With current_model, the change to make instead.
        current_model: The "model" from an earlier draft_model result, to change
            it rather than start over. Each call is independent: send the latest
            model back each time.
        language: Two-letter code for summary and notes. Detected when omitted.

    Returns:
        JSON with:
        - json_schema: the schema to pass to extract unchanged. Field types are
          string (with enum when the answer is one of fixed options), integer,
          number, date strings, boolean (true / false) and arrays of objects.
        - model: the same model in ClicheFactory's editor format; send it back
          as current_model to refine.
        - summary and notes: what was assumed or could not be expressed. Read
          the notes and tell the user about them before a large batch.
        - credits_used.
    """
    try:
        client = build_client(mode="service")
        draft = await client.draft_model_async(
            description, current_model=current_model, language=language
        )
        return json.dumps(draft.model_dump(mode="json"), indent=2, ensure_ascii=False)
    except ModelDraftError as e:
        if e.info.code == "draft.insufficient_credits":
            return (
                "Error: Not enough credits to draft a schema.\n"
                "Hint: Call balance to see what is left; the user tops up at clichefactory.com."
            )
        return format_error(e)
    except Exception as e:
        return format_error(e)


@mcp.tool()
async def to_markdown(
    file: str,
    mode: str | None = None,
    conversion_mode: str | None = None,
    model: str | None = None,
    model_api_key: str | None = None,
    ocr_model: str | None = None,
    ocr_api_key: str | None = None,
) -> str:
    """Convert a document to markdown text.

    Takes any supported document (PDF, image, DOCX, XLSX, CSV, EML, etc.) and
    returns its content as readable markdown. Use this to inspect a document
    before extraction, or when extract fails and you need to see the content
    to build a better schema.

    Args:
        file: Absolute path to the document file.
        mode: Client mode — "service" (default) or "local". Auto-detected from
            credentials when omitted.
        conversion_mode: Conversion mode (service mode only). Options:
            - omit for standard OCR + LLM conversion (most reliable).
            - "fast" — send raw bytes to a multimodal LLM, skipping OCR (faster).
        model: LLM model override (e.g. "gemini/gemini-3-flash-preview").
        model_api_key: API key for the model override.
        ocr_model: Separate model for OCR/VLM tasks.
        ocr_api_key: API key for the OCR model.

    Returns:
        The document content as markdown text.
    """
    try:
        p = Path(file)
        if not p.is_file():
            return f"Error: File not found: {file}"

        client = build_client(
            mode=mode,
            model=model,
            model_api_key=model_api_key,
            ocr_model=ocr_model,
            ocr_api_key=ocr_api_key,
        )

        doc = await client.to_markdown_async(
            file=file,
            conversion_mode=conversion_mode,
        )

        return doc.get_markdown() if hasattr(doc, "get_markdown") else str(doc)

    except Exception as e:
        return format_error(e)


@mcp.tool()
def doctor() -> str:
    """Check ClicheFactory configuration, dependencies, and system binaries.

    Returns a diagnostic report showing:
    - Config file status and API key / model settings
    - Installed Python dependencies (core + local mode)
    - System binaries (tesseract, pandoc, LibreOffice)

    Call this tool first when extraction fails, or to verify the setup is correct.
    """
    return run_doctor()


_BALANCE_FIELDS = {
    "balance_credits",
    "currency",
    "free_extraction_pages_remaining",
    "pages_remaining",
}


@mcp.tool()
async def balance() -> str:
    """Show the ClicheFactory credit balance and how many pages it still buys.

    Call it before a large batch to check there is enough left. Service mode
    only: it reads the account of the configured CLICHEFACTORY_API_KEY.

    Returns:
        JSON with balance_credits, currency, free_extraction_pages_remaining
        (used before credits), and pages_remaining: for each extraction mode
        ("fast", "balanced", "robust", under "extract" and "extract_byok") and
        for "to_markdown", the credits_per_page and the pages the balance
        still buys (null when the rate is 0).
    """
    try:
        client = build_client(mode="service")
        bal = await client.balance_async()
        data = bal.model_dump(mode="json", include=_BALANCE_FIELDS)
        return json.dumps(data, indent=2, ensure_ascii=False)
    except Exception as e:
        return format_error(e)


# What list_configs shows per config. Leaves out tenant_id and the generation
# settings; the model key itself is never in the API response.
_CONFIG_FIELDS = {
    "config_id",
    "name",
    "extraction_mode",
    "has_schema",
    "artifact_id",
    "model_name",
    "has_byok_key",
    "updated_at",
}


@mcp.tool()
async def list_configs(config_id: str | None = None) -> str:
    """List the setups the user saved in the ClicheFactory web app, or show one.

    Use it when the user mentions a saved setup ("my invoice config", "the
    trained model") instead of asking them for its ID: find the matching
    config_id here and pass it to extract. Service mode only: it reads the
    account of the configured CLICHEFACTORY_API_KEY. Not billed.

    Args:
        config_id: Omit to list all configs. Pass one (cfg-...) to see that
            config with its json_schema: the fields extract returns with it.

    Returns:
        Without config_id: JSON {"configs": [...]}, newest publish first, each
        with config_id, name, extraction_mode (null for the default),
        has_schema, artifact_id (a trained model, or null), model_name,
        has_byok_key (whether it carries the user's own model key; the key is
        never shown) and updated_at (last publish). An empty list means
        nothing is published yet: the user saves configs in the web app under
        Library → Configs.
        With config_id: the same fields for that config plus json_schema
        (null when it has none, e.g. a trained model that brings its own).
    """
    try:
        client = build_client(mode="service")
        if not (config_id and config_id.strip()):  # "" from an assistant means "list"
            configs = await client.configs_async()
            data: dict[str, Any] = {
                "configs": [c.model_dump(mode="json", include=_CONFIG_FIELDS) for c in configs]
            }
        else:
            cfg = await client.config_async(config_id)
            data = cfg.model_dump(mode="json", include=_CONFIG_FIELDS | {"json_schema"})
        return json.dumps(data, indent=2, ensure_ascii=False)
    except NotFoundError as e:
        # The SDK's hint names client.configs(); point the assistant at this tool instead.
        return (
            f"Error: {e}\n"
            "Hint: Call list_configs without a config_id to see the IDs in this account. "
            "A revoked config, or one from another account, is not found either."
        )
    except Exception as e:
        return format_error(e)
