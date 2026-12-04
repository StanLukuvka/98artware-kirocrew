"""Launcher for the art98 MCP servers: sets the import path and runs the stdio loop."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROFILES = ("desk", "requests")


def parse_profile(argv: list[str]) -> str | None:
    """Return the value of `--profile` (default `desk`), or None when it is not a known one."""
    profile = "desk"
    args = argv[1:]
    for i, arg in enumerate(args):
        if arg == "--profile" and i + 1 < len(args):
            profile = args[i + 1]
        elif arg.startswith("--profile="):
            profile = arg.split("=", 1)[1]
    return profile if profile in PROFILES else None


def main(argv: list[str]) -> int:
    """Serve the tools of one profile over stdio; exit 2 for an unknown profile."""
    profile = parse_profile(argv)
    if profile is None:
        print(f"unknown --profile; use one of: {', '.join(PROFILES)}", file=sys.stderr)
        return 2
    from art98_crew import __version__, mcp_wire, tools

    context = tools.default_context()
    served = tools.profile_tools(profile)
    notes = mcp_wire.REQUEST_INSTRUCTIONS if profile == "requests" else mcp_wire.INSTRUCTIONS
    return mcp_wire.serve(
        served,
        lambda name, args: tools.call(name, args, context, profile),
        __version__,
        instructions=notes,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv))
