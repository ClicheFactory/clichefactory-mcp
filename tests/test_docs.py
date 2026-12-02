"""The skills, the instructions and the schema rules come from one source (#8).

They are rendered from the workflows in the clichefactory package
(clichefactory.agent_docs) by scripts/render_docs.py. These tests fail when a
generated copy is stale (regenerate and commit), and when a workflow names a
tool or a parameter this server does not have.
"""
from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

from clichefactory.agent_docs import check_mcp

from cliche_mcp.server import mcp

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("render_docs", ROOT / "scripts" / "render_docs.py")
render_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(render_docs)

REGENERATE = "run: uv run python scripts/render_docs.py"


def _tools():
    return asyncio.run(mcp.list_tools())


def test_workflows_name_only_tools_and_parameters_that_exist():
    tools = {t.name: set(t.inputSchema.get("properties", {})) for t in _tools()}
    assert check_mcp(tools) == []


def test_schema_rules_are_current():
    assert (ROOT / render_docs.SCHEMA).read_text() == render_docs.schema_doc(), REGENERATE


def test_generated_docs_are_current():
    for path, expected in render_docs.generated_docs().items():
        assert (ROOT / path).read_text() == expected, f"{path} is stale; {REGENERATE}"


def test_the_server_serves_the_generated_instructions():
    assert mcp.instructions == (ROOT / render_docs.INSTRUCTIONS).read_text().strip()
    assert "draft_model" in mcp.instructions and "list_configs" in mcp.instructions


def test_extract_describes_the_schema_rules():
    (extract,) = [t for t in _tools() if t.name == "extract"]
    assert "{schema_rules}" not in extract.description
    assert "## Schemas" in extract.description
    assert '"enum"' in extract.description


def test_every_tool_is_in_both_skills():
    names = [t.name for t in _tools()]
    for path in render_docs.SKILLS:
        text = (ROOT / path).read_text()
        assert all(f"`{name}`" in text or f"### {name}" in text for name in names), path


def test_tool_docstrings_parse():
    intro, args, returns = render_docs.parse_doc(
        """Do a thing.

        More about it.

        Args:
            file: The file,
                over two lines.
            mode: One of:
                - "a" — first.
                - "b" — second.

        Returns:
            JSON.

        ## After
        Dropped.
        """
    )
    assert intro == "Do a thing.\n\nMore about it."
    assert [a for a, _ in args] == ["file", "mode"]
    assert render_docs._join(args[0][1]) == "The file, over two lines."
    assert render_docs._join(args[1][1]) == 'One of:\n  - "a" — first.\n  - "b" — second.'
    assert render_docs._join(returns) == "JSON."
