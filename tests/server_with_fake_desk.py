"""Run the real MCP server with the test fakes (a drawn desk, a fake renderer) in its context."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "mcp_server"))

import server  # noqa: E402

from art98_crew import render, tools  # noqa: E402
from tests.fakes import desk as fake_desk  # noqa: E402


def fake_context() -> tools.ToolContext:
    """Return the context the server serves with: the fakes in place of the VM."""
    return tools.ToolContext(cwd=os.getcwd(), **fake_desk.FAKES)


tools.default_context = fake_context
fake_desk.patch_art_info(render)

if __name__ == "__main__":
    sys.exit(server.main(sys.argv))
