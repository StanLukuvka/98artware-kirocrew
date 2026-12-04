"""Check app.json, the agents and the skills with Crew's own validators (read-only)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT_KEYS = ("name", "description", "triggers", "always")
SKILL_PREFIX = "/skills/art98/"


def front_matter(text: str) -> dict[str, str]:
    """Return the top-level keys of a SKILL.md front matter block (values as raw text)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    keys: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return keys
        if ":" in line and not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            keys[key.strip()] = value.strip()
    return {}


def named_paths(data: dict) -> list[tuple[str, str, str]]:
    """List (what, path, base) for every file or folder the manifest names."""
    found: list[tuple[str, str, str]] = []
    if data.get("iconPath"):
        found.append(("iconPath", data["iconPath"], ""))
    for path in data.get("agents", []):
        found.append(("agents", path, ""))
    for path in data.get("skills", []):
        found.append(("skills", path, ""))
    backend = data.get("backend") or {}
    if backend.get("entryPoint"):
        found.append(("backend.entryPoint", backend["entryPoint"], ""))
    for name, server in (data.get("mcpServers") or {}).items():
        args = server.get("args") or []
        if args and str(args[0]).endswith(".py"):
            found.append((f"mcpServers.{name}", args[0], ""))
    ui = data.get("ui") or {}
    if ui.get("entry"):
        found.append(("ui.entry", ui["entry"], "ui"))
    contributes = data.get("contributes") or {}
    for key in ("panelTabs", "sessionControls"):
        for item in contributes.get(key, []):
            for field in ("entry", "entryPoint"):
                if item.get(field):
                    found.append((f"contributes.{key}.{field}", item[field], "ui"))
    return found


def problems_for(root: Path) -> list[str]:
    """Return every problem found; imports kiro_crew, so it needs Crew's Python."""
    from kiro_crew.agent_spec_schema import check_spec
    from kiro_crew.apps.manifest import AppManifest

    problems: list[str] = []
    try:
        data = json.loads((root / "app.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [f"app.json: {error}"]
    manifest = AppManifest.from_dict(data)
    problems += [f"manifest: {e}" for e in manifest.validate(root)]

    for what, path, base in named_paths(data):
        if not (root / base / path).exists():
            problems.append(f"{what}: {path} does not exist")

    skill_dirs = {Path(p).name for p in data.get("skills", [])}
    for path in data.get("agents", []):
        file = root / path
        if not file.is_file():
            continue
        try:
            spec = json.loads(file.read_text(encoding="utf-8"))
        except ValueError as error:
            problems.append(f"{path}: {error}")
            continue
        problems += [f"{path}: {field}: {msg}" for field, msg in check_spec(spec)]
        for entry in spec.get("resources", []):
            if isinstance(entry, str) and entry.startswith("skill://"):
                tail = entry.split(SKILL_PREFIX, 1)[-1]
                folder = tail.split("/", 1)[0]
                if SKILL_PREFIX not in entry or folder not in skill_dirs:
                    problems.append(f"{path}: resources entry {entry} names no skill the app ships")

    for path in data.get("skills", []):
        skill = root / path / "SKILL.md"
        if not skill.is_file():
            problems.append(f"{path}: no SKILL.md")
            continue
        keys = front_matter(skill.read_text(encoding="utf-8"))
        for key in FRONT_KEYS:
            if key not in keys:
                problems.append(f"{path}/SKILL.md: front matter lacks {key}")
    return problems


def bot_problems(root: Path) -> tuple[list[str], list[str]]:
    """Return (problems, card lines) for every `bots/*.kirobot`, read with Crew's own reader."""
    try:
        from tools import build_bots
    except ImportError:
        import build_bots  # type: ignore[no-redef]  # run as a script: tools/ is on sys.path

    problems: list[str] = []
    lines: list[str] = []
    for file in sorted((root / "bots").glob("*.kirobot")):
        try:
            card = build_bots.card_lines(file.read_bytes())
        except Exception as error:  # noqa: BLE001 - a bot file that cannot be read is a problem
            problems.append(f"{file.name}: {error}")
            continue
        lines += [f"{file.name}: {line}" for line in card]
    return problems, lines


def main(argv: list[str]) -> int:
    """Print `ok` or each problem; exit 1 on a problem and 2 when kiro_crew is missing."""
    root = Path(argv[1]).resolve() if len(argv) > 1 else ROOT
    try:
        import kiro_crew  # noqa: F401
    except ImportError:
        print("kiro_crew cannot be imported; run this with ~/.kiro/crew-venv/bin/python")
        return 2
    problems = problems_for(root)
    bot_errors, card = bot_problems(root)
    problems += bot_errors
    if problems:
        print("\n".join(problems))
        return 1
    if card:
        print("\n".join(card))
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
