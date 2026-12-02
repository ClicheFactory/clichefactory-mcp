"""The list_configs tool, against a fake client (no network)."""
from __future__ import annotations

import asyncio
import json

import pytest
from clichefactory import Config, ConfigDetail
from clichefactory.errors import AuthenticationError, ErrorInfo, NotFoundError

import cliche_mcp.server as server

# The shape FactoryServer returns for GET /v1/configs (newest publish first).
CONFIGS_RESPONSE = [
    {
        "config_id": "cfg-invoices",
        "tenant_id": "42",
        "name": "Supplier invoices",
        "extraction_mode": "trained",
        "has_schema": True,
        "artifact_id": "art-7",
        "model_name": "gemini/gemini-3-flash-preview",
        "has_byok_key": True,
        "max_tokens": 4096,
        "temperature": 0.0,
        "allow_partial": False,
        "created_at": "2026-11-20T09:00:00Z",
        "updated_at": "2026-12-01T14:30:00Z",
    },
    {
        "config_id": "cfg-receipts",
        "tenant_id": "42",
        "name": "Receipts",
        "extraction_mode": None,
        "has_schema": True,
        "artifact_id": None,
        "model_name": None,
        "has_byok_key": False,
        "created_at": "2026-11-01T08:00:00Z",
        "updated_at": "2026-11-01T08:00:00Z",
    },
]

INVOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "invoice_number": {"type": "string"},
        "total": {"type": "number"},
    },
    "required": ["invoice_number"],
}

LIST_FIELDS = {
    "config_id",
    "name",
    "extraction_mode",
    "has_schema",
    "artifact_id",
    "model_name",
    "has_byok_key",
    "updated_at",
}


class _FakeClient:
    mode = "service"

    def __init__(self, error: Exception | None = None):
        self.error = error
        self.requested: list[str] = []

    async def configs_async(self):
        if self.error:
            raise self.error
        return [Config.model_validate(c) for c in CONFIGS_RESPONSE]

    async def config_async(self, config_id: str):
        self.requested.append(config_id)
        if self.error:
            raise self.error
        for c in CONFIGS_RESPONSE:
            if c["config_id"] == config_id:
                return ConfigDetail.model_validate({**c, "json_schema": INVOICE_SCHEMA})
        raise NotFoundError(
            ErrorInfo(
                code="config.not_found",
                message=f"No published config {config_id!r} in this API key's account.",
                hint="List your configs with client.configs(); a revoked config is not found.",
            )
        )


@pytest.fixture
def fake_client(monkeypatch):
    def install(error: Exception | None = None) -> _FakeClient:
        client = _FakeClient(error)
        monkeypatch.setattr(server, "build_client", lambda **kw: client)
        return client

    return install


def test_list_configs_is_registered_and_described():
    (tool,) = [t for t in asyncio.run(server.mcp.list_tools()) if t.name == "list_configs"]
    assert "config_id" in tool.inputSchema["properties"]
    assert not tool.inputSchema.get("required")
    assert "extract" in tool.description


def test_instructions_point_at_list_configs():
    text = server.mcp.instructions
    assert "- `list_configs`:" in text
    assert "mentions a saved setup but not its ID, call `list_configs`" in text
    assert "Call `extract` with `config_id` instead of `schema`" in text


def test_list_returns_the_useful_fields(fake_client):
    fake_client()
    data = json.loads(asyncio.run(server.list_configs()))
    configs = data["configs"]
    assert [c["config_id"] for c in configs] == ["cfg-invoices", "cfg-receipts"]
    assert all(set(c) == LIST_FIELDS for c in configs)
    first = configs[0]
    assert first["name"] == "Supplier invoices"
    assert first["extraction_mode"] == "trained"
    assert first["artifact_id"] == "art-7"
    assert first["has_byok_key"] is True
    assert first["updated_at"].startswith("2026-12-01T14:30:00")
    assert configs[1]["extraction_mode"] is None


def test_empty_string_config_id_lists(fake_client):
    client = fake_client()
    data = json.loads(asyncio.run(server.list_configs(config_id="  ")))
    assert len(data["configs"]) == 2
    assert client.requested == []


def test_no_configs_is_an_empty_list(monkeypatch):
    class _EmptyClient(_FakeClient):
        async def configs_async(self):
            return []

    monkeypatch.setattr(server, "build_client", lambda **kw: _EmptyClient())
    assert json.loads(asyncio.run(server.list_configs())) == {"configs": []}


def test_one_config_comes_with_its_schema(fake_client):
    client = fake_client()
    data = json.loads(asyncio.run(server.list_configs(config_id="cfg-invoices")))
    assert client.requested == ["cfg-invoices"]
    assert set(data) == LIST_FIELDS | {"json_schema"}
    assert data["config_id"] == "cfg-invoices"
    assert data["json_schema"] == INVOICE_SCHEMA


def test_unknown_config_points_back_at_list_configs(fake_client):
    fake_client()
    out = asyncio.run(server.list_configs(config_id="cfg-nope"))
    assert out.startswith("Error: No published config 'cfg-nope'")
    assert "Hint: Call list_configs without a config_id" in out
    assert "client.configs()" not in out


@pytest.mark.parametrize("config_id", [None, "cfg-invoices"])
def test_invalid_key_is_a_readable_error(fake_client, config_id):
    fake_client(
        AuthenticationError(
            ErrorInfo(code="auth.invalid_api_key", message="Invalid API key for service.")
        )
    )
    out = asyncio.run(server.list_configs(config_id=config_id))
    assert out == "Error: Invalid API key for service."


def test_without_an_api_key_explains_what_to_do(monkeypatch):
    monkeypatch.setattr("cliche_mcp.helpers.resolve_api_key", lambda **kw: None)
    out = asyncio.run(server.list_configs())
    assert out.startswith("Error: No ClicheFactory API key")
    assert "Hint:" in out


def test_never_outputs_a_model_key(fake_client, monkeypatch):
    # Even if the service ever sent a key, the tool must not pass it on.
    leaky = [{**CONFIGS_RESPONSE[0], "byok_api_key": "sk-secret", "api_key": "sk-secret"}]

    class _LeakyClient(_FakeClient):
        async def configs_async(self):
            return [Config.model_validate(c) for c in leaky]

        async def config_async(self, config_id):
            return ConfigDetail.model_validate({**leaky[0], "json_schema": INVOICE_SCHEMA})

    monkeypatch.setattr(server, "build_client", lambda **kw: _LeakyClient())
    assert "sk-secret" not in asyncio.run(server.list_configs())
    assert "sk-secret" not in asyncio.run(server.list_configs(config_id="cfg-invoices"))
