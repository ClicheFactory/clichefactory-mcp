"""The customise tools (#14): review batch, training, config_id.

They run the real SDK client against a fake service (httpx.MockTransport), so
the refusals are the SDK's own mapping of the service's answers. The model key
for training comes from the server's environment; every test that sets it also
checks it is in no tool result.
"""
from __future__ import annotations

import asyncio
import json
from functools import partial

import httpx
import pytest
from clichefactory._config import CLIConfig

import cliche_mcp.helpers as helpers
import cliche_mcp.server as server

KEY = "sk-test-SECRET-model-key-1234"
BASE = "http://svc.test"

CREATED = {"batch_id": 7, "review_url": "https://clichefactory.com/review/tok/", "status": "prefilling"}
STATUS = {
    "batch_id": 7,
    "name": "Invoices",
    "status": "ready",
    "error": None,
    "items": {"total": 3, "prefilled": 2, "failed": 1, "reviewed": 1, "corrected": 1},
    "review_url": "https://clichefactory.com/review/tok/",
    "created_at": "2026-12-01T10:00:00+00:00",
}
STARTED = {"training_id": 3, "status": "queued"}
RUN = {
    "training_id": 3,
    "batch_id": 7,
    "status": "succeeded",
    "progress": {"percent": 100.0, "phase": "done", "message": "Finished"},
    "error": None,
    "scores": {"untrained": 0.61, "trained": 0.88},
    "config_id": "cfg-trained",
    "created_at": "2026-12-05T10:00:00+00:00",
}
SCHEMA = {"type": "object", "properties": {"number": {"type": "string"}}}

BATCHES = "/v1/review-batches"
TRAINING = "/v1/review-batches/7/training"


class Service:
    """A fake service: one answer per ``(method, path)``; records requests."""

    def __init__(self) -> None:
        self.answers: dict[tuple[str, str], httpx.Response] = {}
        self.requests: list[httpx.Request] = []

    def on(self, method: str, path: str, status: int, body, headers=None) -> None:
        self.answers[(method, path)] = httpx.Response(status, json=body, headers=headers)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path == "/v1/uploads/presign":
            name = json.loads(request.content)["filename"]
            return httpx.Response(
                200,
                json={"upload_url": f"https://storage.test/{name}?sig=x", "file_uri": f"s3://bucket/t/{name}"},
            )
        if request.method == "PUT":
            return httpx.Response(200)
        return self.answers[(request.method, request.url.path)]

    def sent(self, method: str, path: str) -> list[dict]:
        return [
            json.loads(r.content or b"{}")
            for r in self.requests
            if r.method == method and r.url.path == path
        ]


@pytest.fixture
def service(monkeypatch) -> Service:
    svc = Service()
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", partial(real, transport=httpx.MockTransport(svc.handler)))
    # No config file and no model settings unless a test sets them.
    monkeypatch.setattr(helpers, "load_config", CLIConfig)
    for var in ("LLM_API_KEY", "LLM_MODEL_NAME", "CLICHEFACTORY_LLM_API_KEY", "CLICHEFACTORY_LLM_MODEL_NAME"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("CLICHEFACTORY_API_KEY", "cliche-test")
    monkeypatch.setenv("CLICHEFACTORY_API_URL", BASE)
    return svc


@pytest.fixture
def samples(tmp_path):
    paths = []
    for name in ("a.pdf", "b.pdf"):
        p = tmp_path / name
        p.write_bytes(b"%PDF-1.4 sample")
        paths.append(str(p))
    return paths


def run(coro) -> str:
    return asyncio.run(coro)


# ── The tools ────────────────────────────────────────────────────────────


def test_the_tools_take_the_parameters_the_sdk_names():
    tools = {t.name: t.inputSchema for t in asyncio.run(server.mcp.list_tools())}
    expected = {
        "create_review_batch": ({"files", "schema", "model", "config_id", "name"}, ["files"]),
        "get_review_batch": ({"batch_id"}, ["batch_id"]),
        "start_training": ({"batch_id", "provider_model"}, ["batch_id"]),
        "get_training": ({"batch_id", "training_id"}, ["batch_id", "training_id"]),
    }
    for name, (params, required) in expected.items():
        assert set(tools[name]["properties"]) == params, name
        assert sorted(tools[name].get("required", [])) == sorted(required), name


def test_no_tool_takes_a_key_for_training():
    tools = {t.name: t.inputSchema for t in asyncio.run(server.mcp.list_tools())}
    for name in ("create_review_batch", "get_review_batch", "start_training", "get_training"):
        assert not any("key" in p for p in tools[name]["properties"]), name


def test_the_review_link_is_described_as_for_a_person():
    (tool,) = [t for t in asyncio.run(server.mcp.list_tools()) if t.name == "create_review_batch"]
    text = " ".join(tool.description.split())
    assert "not for you" in text
    assert "Never open it or review the items yourself" in text


# ── create_review_batch ──────────────────────────────────────────────────


def test_create_uploads_the_files_and_returns_id_link_and_status(service, samples):
    service.on("POST", BATCHES, 201, CREATED)
    out = json.loads(run(server.create_review_batch(files=samples, schema=SCHEMA, name="Invoices")))
    assert out == CREATED
    (body,) = service.sent("POST", BATCHES)
    assert body["json_schema"] == SCHEMA
    assert body["name"] == "Invoices"
    assert body["file_uris"] == ["s3://bucket/t/a.pdf", "s3://bucket/t/b.pdf"]


def test_create_reads_a_schema_file(service, samples, tmp_path):
    path = tmp_path / "schema.json"
    path.write_text(json.dumps(SCHEMA))
    service.on("POST", BATCHES, 201, CREATED)
    run(server.create_review_batch(files=samples, schema=str(path)))
    (body,) = service.sent("POST", BATCHES)
    assert body["json_schema"] == SCHEMA


def test_create_takes_the_whole_draft_result_as_model(service, samples):
    editor_model = {"name": "Invoice", "fields": [{"name": "number", "type": "text"}]}
    draft = {"json_schema": SCHEMA, "model": editor_model, "summary": "", "notes": [], "credits_used": 20}
    service.on("POST", BATCHES, 201, CREATED)
    run(server.create_review_batch(files=samples, model=draft))
    (body,) = service.sent("POST", BATCHES)
    assert body["model"] == editor_model
    assert "json_schema" not in body


def test_create_with_a_config_id(service, samples):
    service.on("POST", BATCHES, 201, CREATED)
    run(server.create_review_batch(files=samples, config_id="cfg-invoices", schema="", name=""))
    (body,) = service.sent("POST", BATCHES)
    assert body["config_id"] == "cfg-invoices"
    assert "json_schema" not in body and "name" not in body


def test_create_names_missing_files_before_sending_anything(service, samples):
    out = run(server.create_review_batch(files=[*samples, "/no/such/c.pdf"], schema=SCHEMA))
    assert out == "Error: File not found: /no/such/c.pdf"
    assert service.requests == []


def test_create_needs_files(service):
    out = run(server.create_review_batch(files=[], schema=SCHEMA))
    assert out.startswith("Error: create_review_batch needs the sample documents")


def test_create_needs_one_source_for_the_fields(service, samples):
    out = run(server.create_review_batch(files=samples))
    assert out.startswith("Error: Pass exactly one of schema, model and config_id")
    assert service.requests == []


def test_create_without_credits_points_at_balance(service, samples):
    service.on("POST", BATCHES, 403, {"detail": {"detail": "Not enough credits."}})
    out = run(server.create_review_batch(files=samples, schema=SCHEMA))
    assert out.startswith("Error: Not enough credits.")
    assert "Call balance" in out and "client." not in out


# ── get_review_batch ─────────────────────────────────────────────────────


def test_get_review_batch_returns_status_and_counts(service):
    service.on("GET", f"{BATCHES}/7", 200, STATUS)
    out = json.loads(run(server.get_review_batch(batch_id=7)))
    assert out["status"] == "ready"
    assert out["items"] == STATUS["items"]
    assert out["review_url"] == STATUS["review_url"]


def test_get_review_batch_not_found_says_which_batches_are_found(service):
    service.on("GET", f"{BATCHES}/8", 404, {"detail": "No such batch for this API key."})
    out = run(server.get_review_batch(batch_id=8))
    assert out.startswith("Error: No such batch for this API key.")
    assert "not ones made in the web app" in out


# ── start_training ───────────────────────────────────────────────────────


def test_start_training_sends_the_key_from_the_environment(service, monkeypatch):
    monkeypatch.setenv("CLICHEFACTORY_LLM_API_KEY", KEY)
    service.on("POST", TRAINING, 202, STARTED)
    out = run(server.start_training(batch_id=7, provider_model="openai/gpt-4o-mini"))
    assert json.loads(out) == {"training_id": 3, "batch_id": 7, "status": "queued"}
    assert KEY not in out
    (body,) = service.sent("POST", TRAINING)
    assert body == {"llm": {"provider_model": "openai/gpt-4o-mini", "api_key": KEY}}


def test_start_training_reads_llm_api_key_too(service, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", KEY)
    service.on("POST", TRAINING, 202, STARTED)
    run(server.start_training(batch_id=7, provider_model="anthropic/claude-haiku-4-5"))
    (body,) = service.sent("POST", TRAINING)
    assert body["llm"]["api_key"] == KEY


@pytest.mark.parametrize("provider_model", [None, "", "  "])
def test_start_training_without_a_model_sends_no_llm(service, monkeypatch, provider_model):
    """The batch's config brings the model and key; a configured key is not sent."""
    monkeypatch.setenv("CLICHEFACTORY_LLM_API_KEY", KEY)
    service.on("POST", TRAINING, 202, STARTED)
    run(server.start_training(batch_id=7, provider_model=provider_model))
    assert service.sent("POST", TRAINING) == [{}]


def test_start_training_without_a_key_asks_for_it_in_the_environment(service):
    out = run(server.start_training(batch_id=7, provider_model="openai/gpt-4o-mini"))
    assert out.startswith("Error: No model key is configured for training openai/gpt-4o-mini.")
    assert "CLICHEFACTORY_LLM_API_KEY" in out
    assert "Never ask them to paste the key" in out
    assert service.requests == []


def test_start_training_refuses_a_key_for_another_provider(service, monkeypatch):
    monkeypatch.setenv("LLM_MODEL_NAME", "gemini/gemini-3-flash-preview")
    monkeypatch.setenv("LLM_API_KEY", KEY)
    out = run(server.start_training(batch_id=7, provider_model="openai/gpt-4o-mini"))
    assert out.startswith("Error: The model key configured for this server goes with gemini/")
    assert "Train for a gemini/ model" in out
    assert KEY not in out
    assert service.requests == []


def test_start_training_with_the_configured_provider(service, monkeypatch):
    monkeypatch.setenv("LLM_MODEL_NAME", "gemini/gemini-3-flash-preview")
    monkeypatch.setenv("LLM_API_KEY", KEY)
    service.on("POST", TRAINING, 202, STARTED)
    run(server.start_training(batch_id=7, provider_model="gemini/gemini-2.5-pro"))
    (body,) = service.sent("POST", TRAINING)
    assert body["llm"]["provider_model"] == "gemini/gemini-2.5-pro"


def test_a_batch_already_training_points_at_that_run(service, monkeypatch):
    monkeypatch.setenv("CLICHEFACTORY_LLM_API_KEY", KEY)
    service.on("POST", TRAINING, 409, {"detail": {"message": "This batch is already training.", "training_id": 3}})
    out = run(server.start_training(batch_id=7, provider_model="openai/gpt-4o-mini"))
    assert out.startswith("Error: This batch is already training.")
    assert "get_training(batch_id=7, training_id=3)" in out


def test_an_account_already_training_means_wait(service, monkeypatch):
    monkeypatch.setenv("CLICHEFACTORY_LLM_API_KEY", KEY)
    service.on(
        "POST",
        TRAINING,
        429,
        {"detail": {"message": "Your account already has a training run in progress.", "training_id": 5}},
        {"Retry-After": "600"},
    )
    out = run(server.start_training(batch_id=7, provider_model="openai/gpt-4o-mini"))
    assert "training_id 5" in out and "do not retry at once" in out
    assert len(service.sent("POST", TRAINING)) == 1  # not retried


def test_too_few_reviewed_gives_the_count(service, monkeypatch):
    monkeypatch.setenv("CLICHEFACTORY_LLM_API_KEY", KEY)
    service.on(
        "POST",
        TRAINING,
        422,
        {"detail": {"message": "Only 4 documents are reviewed; training needs 10.", "reviewed": 4, "required": 10}},
    )
    out = run(server.start_training(batch_id=7, provider_model="openai/gpt-4o-mini"))
    assert "4 of the 10 needed are reviewed" in out
    assert "Save and complete" in out


def test_no_model_and_no_config_key_asks_for_provider_model(service):
    service.on("POST", TRAINING, 400, {"detail": "No llm, and the batch's config has no model key."})
    out = run(server.start_training(batch_id=7))
    assert out.startswith("Error: No llm, and the batch's config has no model key.")
    assert "Pass provider_model" in out


@pytest.mark.parametrize(
    "status, body",
    [
        (202, STARTED),
        (400, {"detail": "A provider training does not support."}),
        (403, {"detail": {"detail": "Not enough credits."}}),
        (409, {"detail": {"message": "Busy.", "training_id": 3}}),
        (422, {"detail": [{"loc": ["body", "llm", "api_key"], "msg": "too long"}]}),
        (422, {"detail": {"message": "Too few.", "reviewed": 2, "required": 10}}),
        (429, {"detail": {"message": "Account busy.", "training_id": 5}}),
    ],
)
def test_the_key_is_in_no_result(service, monkeypatch, status, body):
    monkeypatch.setenv("CLICHEFACTORY_LLM_API_KEY", KEY)
    service.on("POST", TRAINING, status, body)
    out = run(server.start_training(batch_id=7, provider_model="openai/gpt-4o-mini"))
    assert KEY not in out


def test_the_key_is_not_in_a_refused_model(service, monkeypatch):
    monkeypatch.setenv("CLICHEFACTORY_LLM_API_KEY", KEY)
    out = run(server.start_training(batch_id=7, provider_model="openai/" + "m" * 300))
    assert out.startswith("Error: Invalid llm: provider_model")
    assert KEY not in out
    assert service.requests == []


# ── get_training ─────────────────────────────────────────────────────────


def test_get_training_returns_scores_and_config_id(service):
    service.on("GET", f"{TRAINING}/3", 200, RUN)
    out = json.loads(run(server.get_training(batch_id=7, training_id=3)))
    assert out["status"] == "succeeded"
    assert out["scores"] == {"untrained": 0.61, "trained": 0.88}
    assert out["config_id"] == "cfg-trained"
    assert out["progress"]["percent"] == 100.0


def test_get_training_rejects_a_bad_id_without_a_request(service):
    out = run(server.get_training(batch_id=7, training_id=0))
    assert out.startswith("Error: training_id must be a positive integer")
    assert service.requests == []
