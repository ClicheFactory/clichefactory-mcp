"""
ClicheFactory MCP server.

Exposes document extraction and conversion tools via the Model Context Protocol.
"""
from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from clichefactory.errors import (
    ModelDraftError,
    NotEnoughReviewedError,
    NotFoundError,
    ReviewBatchError,
    TrainingError,
    TrainingInProgressError,
)

from cliche_mcp.helpers import (
    build_client,
    format_error,
    resolve_schema,
    run_doctor,
    training_llm,
)

# The instructions and the schema rules in extract's description are generated
# from the clichefactory package's agent docs by scripts/render_docs.py, with
# docs_src/ as the frames; tests/test_docs.py fails when they are stale.
_DOCS = Path(__file__).parent / "docs"


def _doc(name: str) -> str:
    return (_DOCS / name).read_text(encoding="utf-8").strip()


def _with_schema_rules(fn: Any) -> Any:
    """Put the shared schema rules where the docstring says ``{schema_rules}``."""
    fn.__doc__ = inspect.cleandoc(fn.__doc__ or "").replace("{schema_rules}", _doc("schema.md"))
    return fn


mcp = FastMCP("clichefactory-mcp", instructions=_doc("instructions.md"))


@mcp.tool()
@_with_schema_rules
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
            unless config_id or artifact_id is given. How schemas behave is
            below.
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

    {schema_rules}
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


# ── Customising: a review batch, reviewed by a person, then trained ──────
#
# The four steps of the SDK's "customise" workflow (clichefactory-sdk#25); the
# names and parameters are fixed by its agent_docs/_operations.py and checked
# by tests/test_docs.py. The model key for training is read from the server's
# environment, never taken as a tool argument, and never put in a result.

_CREATED_BATCH_FIELDS = {"batch_id", "review_url", "status"}
_STARTED_FIELDS = {"training_id", "batch_id", "status"}


def _json(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)


def _hinted(e: Exception, hint: str) -> str:
    return f"Error: {e}\nHint: {hint}"


def _customise_error(
    e: Exception, *, batch_id: int | None = None, provider_model: str | None = None
) -> str:
    """A refusal as text, with hints that name this server's tools (the SDK's name client methods)."""
    if isinstance(e, TrainingInProgressError):
        if e.info.code == "training.account_busy":
            return _hinted(
                e,
                f"The account already has a training run started through the API "
                f"(training_id {e.training_id}). Wait for it to finish before starting this "
                "one; do not retry at once.",
            )
        return _hinted(
            e,
            f"This batch is already training: read that run with get_training(batch_id="
            f"{batch_id}, training_id={e.training_id}) and wait for it instead of starting another.",
        )
    if isinstance(e, NotEnoughReviewedError):
        counts = (
            f"{e.reviewed} of the {e.required} needed are reviewed. "
            if e.reviewed is not None and e.required is not None
            else ""
        )
        return _hinted(
            e,
            f"{counts}Ask the user to have the reviewer finish more documents: only "
            "'Save and complete' counts. get_review_batch shows items.reviewed.",
        )
    if isinstance(e, NotFoundError):
        return _hinted(
            e,
            "Check the IDs: only batches made with create_review_batch (or the API) with "
            "this account's key are found, not ones made in the web app.",
        )
    if isinstance(e, (ReviewBatchError, TrainingError)):
        if e.info.code.endswith(".insufficient_credits"):
            return _hinted(
                e,
                "This needs a paid account with credits. Call balance to see what is left; "
                "the user tops up at clichefactory.com.",
            )
        if e.info.code == "training.rejected" and not provider_model:
            return _hinted(
                e,
                'Pass provider_model (an openai/, anthropic/ or gemini/ model, e.g. '
                '"openai/gpt-4o-mini"), with the user\'s key for it set where this MCP '
                "server runs (CLICHEFACTORY_LLM_API_KEY).",
            )
    return format_error(e)


@mcp.tool()
async def create_review_batch(
    files: list[str],
    schema: str | dict[str, Any] | None = None,
    model: dict[str, Any] | None = None,
    config_id: str | None = None,
    name: str | None = None,
) -> str:
    """Start customising extraction: sample documents, prefilled for a person to review.

    Use it when extraction works but is not accurate enough on the user's
    documents, not as a first step. The documents are uploaded and each is
    prefilled with an extraction, billed as extraction per page; a person who
    knows the documents then confirms or corrects the values at review_url,
    and a model is trained on what they confirmed (start_training). Service
    mode only; needs a paid account with credits (see balance).

    Args:
        files: Absolute paths of the sample documents: 20 to 50 that look like
            the ones the user extracts from (at most 100).
        schema: The schema the user extracts with: an absolute file path to a
            JSON schema, or an inline JSON schema object, e.g. the json_schema
            from draft_model. Pass exactly one of schema, model and config_id.
        model: The "model" from a draft_model result, in place of a schema.
        config_id: A saved config (cfg-..., see list_configs), in place of a
            schema. The prefill uses its settings, and training can use its
            model key.
        name: A name for the batch, e.g. "Transport orders".

    Returns:
        JSON with batch_id, review_url and status ("prefilling": read the
        batch with get_review_batch until it is "ready", usually minutes).
        The review_url is for a person who knows the documents, not for you:
        give it to the user to forward to them. Never open it or review the
        items yourself.
    """
    try:
        if not files:
            return (
                "Error: create_review_batch needs the sample documents as files.\n"
                "Hint: 20 to 50 documents like the ones the user extracts from make a good batch."
            )
        missing = [f for f in files if not Path(f).is_file()]
        if missing:
            return f"Error: File not found: {', '.join(missing)}"

        schema_dict = resolve_schema(schema) if schema else None
        if isinstance(model, dict) and "model" in model and "json_schema" in model:
            model = model["model"]  # the whole draft_model result: its editor model

        client = build_client(mode="service")
        batch = await client.create_review_batch_async(
            files,
            schema=schema_dict,
            model=model or None,
            config_id=config_id or None,
            name=name or None,
        )
        return _json(batch.model_dump(mode="json", include=_CREATED_BATCH_FIELDS))
    except Exception as e:
        return _customise_error(e)


@mcp.tool()
async def get_review_batch(batch_id: int) -> str:
    """Read a review batch: its status, its review link and how many documents are reviewed.

    Read it when the user asks, or after some time, not in a loop: the
    reviewer works at their own pace, over hours or days. Service mode only.

    Args:
        batch_id: The batch_id from create_review_batch.

    Returns:
        JSON with batch_id, name, status ("prefilling", "ready" or "failed",
        with error saying why), review_url (always a current link, for the
        reviewer only), created_at, and items: total, prefilled, failed
        (could not be prefilled; the reviewer can still fill them in),
        reviewed (saved with "Save and complete"; training needs at least 10)
        and corrected (reviewed documents where the reviewer changed a value).
    """
    try:
        client = build_client(mode="service")
        batch = await client.review_batch_async(batch_id)
        return _json(batch.model_dump(mode="json"))
    except Exception as e:
        return _customise_error(e, batch_id=batch_id)


@mcp.tool()
async def start_training(batch_id: int, provider_model: str | None = None) -> str:
    """Train a model on a review batch's reviewed documents, with the user's own model key.

    Start it once, when the batch has at least 10 reviewed documents (20 or
    more train a better model). The run takes tens of minutes: read it with
    get_training. A run that succeeds is billed a flat training fee, and the
    model calls go to the user's own provider key. Service mode only.

    The key is never a parameter: it is read from this server's environment
    (CLICHEFACTORY_LLM_API_KEY). Never ask the user to paste it into the
    conversation; if it is missing, ask them to set it where this server runs.

    Args:
        batch_id: The batch_id from create_review_batch.
        provider_model: The model to train for, one "provider/name": an
            openai/, anthropic/ or gemini/ model, e.g. "openai/gpt-4o-mini".
            Omit it only when the batch was made from a config_id that has a
            model key: training then uses that config's model and key.

    Returns:
        JSON with training_id, batch_id and status ("queued"). If the batch
        is already training, or the account already has a run started through
        the API, the error names that run: wait for it rather than start again.
    """
    provider_model = (provider_model or "").strip() or None
    try:
        llm = training_llm(provider_model) if provider_model else None
        client = build_client(mode="service")
        run = await client.start_training_async(batch_id, llm=llm)
        return _json(run.model_dump(mode="json", include=_STARTED_FIELDS))
    except Exception as e:
        return _customise_error(e, batch_id=batch_id, provider_model=provider_model)


@mcp.tool()
async def get_training(batch_id: int, training_id: int) -> str:
    """Read a training run: its status, progress and scores, and once published, its config_id.

    Read it about once a minute, no more often: training takes tens of
    minutes, and longer when it queues behind others. Service mode only.

    Args:
        batch_id: The batch_id the run belongs to.
        training_id: The training_id from start_training.

    Returns:
        JSON with training_id, batch_id, status ("queued", "running",
        "succeeded" or "failed"), progress (percent, phase and message: for
        showing only), error, scores (untrained and trained: accuracy from 0
        to 1 on reviewed documents held out from training, rough with a small
        batch), config_id and created_at. The run is done when it has failed
        (error says why) or has succeeded and has a config_id: pass that to
        extract as config_id. A succeeded run without a config_id is still
        being published; read it again later.
    """
    try:
        client = build_client(mode="service")
        run = await client.training_async(batch_id, training_id)
        return _json(run.model_dump(mode="json"))
    except Exception as e:
        return _customise_error(e, batch_id=batch_id)
