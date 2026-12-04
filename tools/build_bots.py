"""Build `<folder>.kirobot` bundles from bot folders, with the same bytes every time."""

from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "kirocrew.kirobot"
FORMAT_VERSION = 1
LINK = "SKILL.md.link"
JSON_PARTS = ("kirobot.json", "agent.json", "rules.json", "goals.json", "crons.json")
REQUIRED = ("kirobot.json", "agent.json")
STAMP = (1980, 1, 1, 0, 0, 0)

MAX_FILE = 8 * 1024 * 1024
MAX_ENTRIES = 64
MAX_JSON = 64 * 1024
MAX_CARRIED = 256 * 1024
MAX_SKILL_FOLDER = 1024 * 1024
MAX_SKILLS = 32
MAX_CRONS = 16
MAX_RULES = 4000
MAX_NAME = 24
GRANT_KEYS = ("allowedTools", "autoApprove", "permissions")


class BotError(Exception):
    """A bot folder breaks a rule of the bundle format; the message says which."""


def _json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise BotError(f"{path.name}: {error}") from None


def _dump(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _skill_files(folder: Path, name: str, root: Path) -> dict[str, bytes]:
    """Return the files of `skills/<name>/`, `SKILL.md` taken from the app when linked."""
    found: dict[str, bytes] = {}
    for path in sorted((folder / "skills" / name).iterdir()):
        if not path.is_file():
            raise BotError(f"skills/{name}/{path.name} is not a plain file")
        if path.name == LINK:
            source = root / "skills" / name / "SKILL.md"
            if not source.is_file():
                raise BotError(f"skills/{name}/{LINK}: the app has no skills/{name}/SKILL.md")
            found["SKILL.md"] = source.read_bytes()
        else:
            found[path.name] = path.read_bytes()
    if "SKILL.md" not in found:
        raise BotError(f"skills/{name} has no SKILL.md")
    return found


def _check_parts(parts: dict[str, object], skills: dict[str, dict[str, bytes]]) -> None:
    manifest = parts["kirobot.json"]
    if not isinstance(manifest, dict):
        raise BotError("kirobot.json must be an object")
    if manifest.get("format") != FORMAT or manifest.get("formatVersion") != FORMAT_VERSION:
        raise BotError(f'kirobot.json: format is "{FORMAT}" and formatVersion is {FORMAT_VERSION}')
    name = manifest.get("name")
    if not isinstance(name, str) or not name or len(name) > MAX_NAME:
        raise BotError(f"kirobot.json: name is 1 to {MAX_NAME} characters")
    refs = manifest.get("skills") or []
    if len(refs) > MAX_SKILLS:
        raise BotError(f"a bot names at most {MAX_SKILLS} skills")
    bundled = {r.get("name") for r in refs if isinstance(r, dict) and r.get("source") == "bundled"}
    if bundled != set(skills):
        raise BotError("each bundled skill needs its folder, and each folder a skill")
    agent = parts["agent.json"]
    if not isinstance(agent, dict):
        raise BotError("agent.json must be an object")
    for key in ("mcpServers", "skills", *GRANT_KEYS):
        if key in agent:
            raise BotError(
                f"agent.json holds {key}; a bot file carries no servers, skills or grants"
            )
    rules = parts.get("rules.json")
    if isinstance(rules, dict) and len(str(rules.get("rules", ""))) > MAX_RULES:
        raise BotError(f"rules.json: the rules are over {MAX_RULES} characters")
    crons = parts.get("crons.json") or []
    if not isinstance(crons, list) or len(crons) > MAX_CRONS:
        raise BotError(f"crons.json is a list of at most {MAX_CRONS} crons")
    for job in crons:
        if isinstance(job, dict) and "script" in job:
            raise BotError("a cron with a script is not allowed in a bot file")


def build_bundle(folder: Path, root: Path = ROOT) -> bytes:
    """Return the bytes of the `.kirobot` for `folder`; raise BotError on a broken rule."""
    folder = Path(folder)
    if not folder.is_dir():
        raise BotError(f"{folder} is not a folder")
    entries: dict[str, bytes] = {}
    parts: dict[str, object] = {}
    for name in JSON_PARTS:
        path = folder / name
        if path.exists():
            parts[name] = _json(path)
            entries[name] = _dump(parts[name])
    for name in REQUIRED:
        if name not in parts:
            raise BotError(f"the folder has no {name}")
    skills: dict[str, dict[str, bytes]] = {}
    if (folder / "skills").is_dir():
        for path in sorted((folder / "skills").iterdir()):
            if path.is_dir():
                skills[path.name] = _skill_files(folder, path.name, root)
    for skill, files in skills.items():
        for file, blob in files.items():
            if len(blob) > MAX_CARRIED:
                raise BotError(f"skills/{skill}/{file} is over 256 KB")
            entries[f"skills/{skill}/{file}"] = blob
        if sum(len(b) for b in files.values()) > MAX_SKILL_FOLDER:
            raise BotError(f"skills/{skill} is over 1 MiB")
    stray = sorted(
        p.name for p in folder.iterdir() if p.name not in JSON_PARTS and p.name != "skills"
    )
    if stray:
        raise BotError(f"the folder holds files a bot file does not carry: {', '.join(stray[:3])}")
    _check_parts(parts, skills)
    for name, blob in entries.items():
        if name in JSON_PARTS and len(blob) > MAX_JSON:
            raise BotError(f"{name} is over 64 KB")
    if len(entries) > MAX_ENTRIES:
        raise BotError(f"a bot file has at most {MAX_ENTRIES} entries")
    if sum(len(b) for b in entries.values()) > MAX_FILE:
        raise BotError("a bot file unpacks to at most 8 MiB")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            archive.writestr(info, entries[name])
    return out.getvalue()


def same_bundle(a: bytes, b: bytes) -> bool:
    """Return True when two bundles hold the same entries, stamps and modes and the same bytes.

    The deflate stream itself depends on the zlib a Python was built with, so it is the unpacked
    content that is compared, never the compressed bytes.
    """

    def entries(data: bytes) -> list[tuple]:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return [
                (i.filename, i.date_time, i.external_attr, i.compress_type, archive.read(i))
                for i in archive.infolist()
            ]

    try:
        return entries(a) == entries(b)
    except (zipfile.BadZipFile, OSError):
        return False


def bundle_path(folder: Path) -> Path:
    """Return where the built file goes: `<folder>.kirobot` beside the folder."""
    folder = Path(folder)
    return folder.with_name(folder.name + ".kirobot")


def card_lines(data: bytes) -> list[str]:
    """Return what Crew's import card will say, read with Crew's own reader (needs kiro_crew)."""
    try:
        from kiro_crew import change_card_catalog_plans as plans
        from kiro_crew.crewmate_bundle import crewmate_import_params, read_crewmate_file
    except ImportError:
        raise BotError("--card needs Crew's Python (~/.kiro/crew-venv/bin/python)") from None
    try:
        files = read_crewmate_file(data)
        params = crewmate_import_params(files.bundle, files)
        if params.get("not_imported"):
            raise BotError(f"Crew would not bring over: {', '.join(params['not_imported'])}")
        preview = plans._import_preview(params, {"exists": False})
    except BotError:
        raise
    except Exception as error:  # noqa: BLE001 - Crew's reader raises its own error type
        raise BotError(f"Crew's reader refuses it: {getattr(error, 'code', '')} {error}") from None
    approval = next((c["after"] for c in preview["changes"] if "approval" in c["field"]), "?")
    crons = params.get("crons") or []
    skills = [s["name"] for s in (params.get("carried") or {}).get("skills", [])]
    return [
        f"title: {preview['title']}",
        f"goal: {params.get('goal') or '(none)'}",
        f"crons: {len(crons)} " + ", ".join(f"{c['name']} ({c['cron_expr']})" for c in crons),
        f"skills it brings: {', '.join(skills) or '(none)'}",
        f"approval: {approval}",
        f"risk: {preview['risk']}",
    ]


def main(argv: list[str]) -> int:
    """Build each folder (or, with --check, compare); exit 1 on a broken rule or a difference."""
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = {a for a in argv[1:] if a.startswith("--")}
    if not args or flags - {"--check", "--card"}:
        print("usage: build_bots.py <folder>... [--check] [--card]")
        return 2
    status = 0
    for name in args:
        folder = Path(name).resolve()
        target = bundle_path(folder)
        try:
            data = build_bundle(folder)
            if "--card" in flags:
                print("\n".join(card_lines(data)))
        except BotError as error:
            print(f"{folder.name}: {error}")
            status = 1
            continue
        if "--check" in flags:
            if not target.is_file() or not same_bundle(target.read_bytes(), data):
                print(f"{target.name} does not match {folder.name}; run build_bots.py {name}")
                status = 1
            else:
                print(f"{target.name} matches {folder.name}")
        elif "--card" not in flags:
            target.write_bytes(data)
            print(f"wrote {target.name} ({len(data)} bytes)")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv))
