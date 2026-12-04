"""The daily prompt: one line of `prompts.txt` chosen by the local date."""

from __future__ import annotations

import re
import shutil
from datetime import date as Date

from . import paths
from .errors import ToolError


def prompts_file():
    """Return `prompts.txt` in the data folder, copied from `seed/` the first time."""
    target = paths.data_dir() / "prompts.txt"
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(paths.app_root() / "seed" / "prompts.txt", target)
    return target


def lines() -> list[str]:
    """Return the prompts: blank lines and `#` comment lines are skipped."""
    text = prompts_file().read_text(encoding="utf-8", errors="replace")
    found = [line.strip() for line in text.splitlines()]
    return [line for line in found if line and not line.startswith("#")]


def daily_prompt(day: str | None = None) -> dict:
    """Return the prompt for a date (`YYYY-MM-DD`, default today) with its index and the count."""
    if day is None:
        chosen = Date.today()
    elif isinstance(day, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        try:
            chosen = Date.fromisoformat(day)
        except ValueError:
            raise ToolError("date must be a real date, YYYY-MM-DD.", "bad_arguments") from None
    else:
        raise ToolError("date must look like 2026-12-04.", "bad_arguments")
    found = lines()
    if not found:
        raise ToolError(
            "The prompt list is empty. The owner can add lines to prompts.txt in the app's "
            "data folder.",
            "not_found",
        )
    index = chosen.toordinal() % len(found)
    return {"prompt": found[index], "index": index, "of": len(found), "date": chosen.isoformat()}
