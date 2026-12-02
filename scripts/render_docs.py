"""Regenerate every doc this repo generates from the clichefactory package's agent docs.

    uv run python scripts/render_docs.py

The workflows (draft then extract, a saved config, batches and emails, what to
do when it fails) and the reference (schemas, file types) are written once in
the clichefactory package (clichefactory/agent_docs) and rendered here for the
MCP tools. The frames in docs_src/ hold what is this server's own. The tool
lists and sections come from the tools' own descriptions, so they cannot
disagree with the server either.

tests/test_docs.py fails while a generated file differs from what this script
writes, so after bumping the clichefactory pin, run it and commit the result.
"""

from __future__ import annotations

import asyncio
import inspect
import re
import sys
from pathlib import Path

from clichefactory.agent_docs import render, render_source, shift_headings, with_notice

ROOT = Path(__file__).resolve().parents[1]
FRAMES = ROOT / "docs_src"
HOW = "uv run python scripts/render_docs.py (clichefactory-mcp)"

# The server reads schema.md at import (it is part of extract's description), so
# it is written before the tools are read; everything else reads the tools.
SCHEMA = "cliche_mcp/docs/schema.md"
INSTRUCTIONS = "cliche_mcp/docs/instructions.md"
SKILLS = {
    "skills/clichefactory/SKILL.md": "skill.md",
    "integrations/openclaw/SKILL.md": "openclaw.md",
}
README = "README.md"
_README_BLOCK = re.compile(
    r"(<!-- agent-docs:file-types -->\n).*?(\n<!-- /agent-docs:file-types -->)", re.S
)
_TOOLS = re.compile(r"^<!--\s*mcp-tools:\s*(list|sections)(?:\s+level=([1-6]))?\s*-->[ \t]*$", re.M)


# ── The tools, from their own descriptions ───────────────────────────────


def tools() -> list[tuple[str, str]]:
    """``(name, description)`` of every tool, in the order the server lists them."""
    from cliche_mcp.server import mcp

    return [(t.name, t.description or "") for t in asyncio.run(mcp.list_tools())]


def parse_doc(doc: str) -> tuple[str, list[tuple[str, list[str]]], list[str]]:
    """A Google-style docstring as (intro, [(arg, lines)], returns lines).

    Text after the Args/Returns sections (extract's schema rules) is dropped:
    the skills include those rules from the agent docs themselves.
    """
    intro: list[str] = []
    args: list[tuple[str, list[str]]] = []
    returns: list[str] = []
    section = "intro"
    for line in inspect.cleandoc(doc).split("\n"):
        if line in ("Args:", "Returns:"):
            section = line[:-1].lower()
            continue
        if section == "intro":
            intro.append(line)
        elif line and not line.startswith(" "):
            section = "after"
        elif section == "args":
            if m := re.match(r"^ {4}(\w+): ?(.*)$", line):
                args.append((m.group(1), [m.group(2)]))
            elif args and line.strip():
                args[-1][1].append(line[8:])
        elif section == "returns" and line.strip():
            returns.append(line[4:])
    return "\n".join(intro).strip(), args, returns


def _join(lines: list[str]) -> str:
    """Docstring lines as Markdown: wrapped text joined, "- " lines kept as sub-bullets."""
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("- "):
            out.append(f"\n  {stripped}")
        elif out:
            out[-1] += f" {stripped}"
        else:
            out.append(stripped)
    return "".join(out).strip()


def tool_list() -> str:
    lines = []
    for name, doc in tools():
        summary = _join(parse_doc(doc)[0].split("\n\n")[0].split("\n"))
        lines.append(f"- `{name}`: {summary}")
    return "\n".join(lines)


def tool_sections(level: int) -> str:
    hashes = "#" * level
    parts = []
    for name, doc in tools():
        intro, args, returns = parse_doc(doc)
        part = [f"{hashes} {name}", "", intro]
        if args:
            part += ["", "**Parameters:**", ""]
            part += [f"- `{arg}`: {_join(lines)}" for arg, lines in args]
        if returns:
            part += ["", f"**Returns:** {_join(returns)}"]
        parts.append("\n".join(part))
    return "\n\n".join(parts)


# ── Rendering ────────────────────────────────────────────────────────────


def render_frame(name: str) -> str:
    """A frame from docs_src/ with its tool placeholders filled, rendered for MCP."""
    text = (FRAMES / name).read_text(encoding="utf-8")

    def fill(m: re.Match[str]) -> str:
        if m.group(1) == "list":
            return tool_list()
        return tool_sections(int(m.group(2) or 2))

    # Tool descriptions are not agent-docs markup, so they go in after render().
    placeholders: dict[str, str] = {}

    def hold(m: re.Match[str]) -> str:
        key = f"MCPTOOLS{len(placeholders)}"
        placeholders[key] = fill(m)
        return key

    out = render(_TOOLS.sub(hold, text), "mcp", where=f"docs_src/{name}")
    for key, value in placeholders.items():
        out = out.replace(key, value)
    return out


def readme(current: str) -> str:
    """README.md with its file-types block regenerated."""
    block = shift_headings(render_source("reference/file-types", "mcp"), 2).strip()
    if not _README_BLOCK.search(current):
        raise SystemExit("README.md has no <!-- agent-docs:file-types --> block")
    return _README_BLOCK.sub(lambda m: f"{m.group(1)}{block}{m.group(2)}", current)


def schema_doc() -> str:
    return render_source("reference/schema", "mcp")


def generated_docs() -> dict[str, str]:
    """Everything that reads the tools: call once schema.md is current."""
    out = {INSTRUCTIONS: render_frame("instructions.md")}
    out.update({path: with_notice(render_frame(frame), HOW) for path, frame in SKILLS.items()})
    out[README] = readme((ROOT / README).read_text(encoding="utf-8"))
    return out


def main() -> None:
    if "cliche_mcp.server" in sys.modules:  # it would hold the old schema rules
        raise SystemExit("run this script on its own, not after importing the server")
    (ROOT / SCHEMA).write_text(schema_doc(), encoding="utf-8")
    print(SCHEMA)
    for path, text in generated_docs().items():
        (ROOT / path).write_text(text, encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()
