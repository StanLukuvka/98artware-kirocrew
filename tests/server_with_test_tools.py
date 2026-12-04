"""Run the real MCP server with two extra test-only tools (one prints, one sleeps)."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "mcp_server"))
sys.path.insert(0, str(ROOT / "tests"))

import server_with_fake_desk  # noqa: E402,F401  (puts the fakes in the server context)

from art98_crew import tools  # noqa: E402


def noisy(args, tc):
    print("stray print on stdout")
    os.write(1, b"raw write to fd 1\n")
    return {"printed": True}


def slow(args, tc):
    marker = args.get("marker")
    try:
        for _ in range(int(args.get("seconds", 1) * 10)):
            time.sleep(0.1)  # short sleeps, so an injected SystemExit lands quickly
    finally:
        if marker:
            Path(marker).write_text("unwound")
    return {"slept": args.get("seconds", 1)}


SCHEMA = {
    "type": "object",
    "properties": {"seconds": {"type": "number"}, "marker": {"type": "string"}},
    "additionalProperties": False,
}
tools.register(tools.Tool("art98_test_noisy", "test only", SCHEMA, noisy))
tools.register(tools.Tool("art98_test_slow", "test only", SCHEMA, slow))

if __name__ == "__main__":
    sys.exit(server_with_fake_desk.server.main(sys.argv))
