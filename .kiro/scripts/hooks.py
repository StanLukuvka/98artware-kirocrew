"""Run guard and stop checks for this repository's Kiro hooks (standard library only)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_WS = r"(?:\s|^|[;&|(`'\"])"
GUARD_RULES: list[tuple[str, str, str]] = [
    (
        r"\bart98\s+(?:up|setup|vm\s+start|vm\s+stop)\b",
        "starts or prepares the VM",
        "The owner starts and stops the VM. Use the fake desk in tests.",
    ),
    (
        _WS + r"(?:sudo\s+)?docker(?:[\s-]compose)?\b",
        "runs docker",
        "Nothing here needs docker. Use the fake desk and temporary git repositories.",
    ),
    (
        r"\bkirocrew\s+(?:gateway|app\s+install|app\s+enable|agent\s+create)\b",
        "starts Crew or installs into it",
        "The owner installs the app. Run tools/check_manifest.py instead (read-only).",
    ),
    (
        r"\bgit\b(?:\s+-[Cc]\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+"
        r"(?:commit|push|reset|rebase|checkout|switch|merge|worktree)\b",
        "changes git history or the checked-out branch",
        "The owner commits. Use git status, git diff or git log (read-only). "
        "Tests make commits inside Python, in tmp_path repositories.",
    ),
    (
        r"(?:98artware/(?:work|examples)\b|(?:^|[\s'\"=:])(?:\./)?work/)",
        "reads or writes under the art98 work/ or examples/ folder",
        "Never open work/ or examples/. Read art98's docs and core/art98/ only.",
    ),
    (
        r"(?:~|\$HOME|\$\{HOME\}|/home/[^/\s]+)/art98-scenes\b",
        "touches the owner's scenes repository",
        "Tests use temporary repositories under tmp_path.",
    ),
]

TEST_CMD = [
    "uv",
    "run",
    "--python",
    "3.12",
    "--no-project",
    "--with",
    "pytest",
    "--with",
    "ruff",
    "python",
    "-m",
    "pytest",
    "-q",
]
WATCHED_DIRS = ("tests/", "art98_crew/", "ui/", "skills/", "agents/")
WATCHED_SUFFIXES = (".py", ".mjs", ".json", ".md")


_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
_SEPARATORS = re.compile(r"&&|\|\||[;|\n]")


_PYTHON = re.compile(r"\s*(?:uv\s+run\s+(?:\S+\s+)*?)?python3?(?:\.\d+)?\b")
_SPAWNS = re.compile(
    r"subprocess|os\.(?:system|popen|exec\w*|spawn\w*|posix_spawn\w*)|\bpty\b|Popen|"
    r"check_output|__import__|importlib|\bexec\s*\(|\beval\s*\("
)


def _feeds_a_file(before: str, after: str, body: str = "") -> bool:
    """True when a heredoc is only text: for `cat`, `tee`, or Python code that starts no process.

    A pipe after the heredoc sends the text onward, so it counts as a command.
    """
    if "|" in after:
        return False
    last = _SEPARATORS.split(before)[-1]
    if re.match(r"\s*(?:cat|tee)\b", last):
        return True
    return bool(_PYTHON.match(last)) and not _SPAWNS.search(body)


def without_file_bodies(command: str) -> str:
    """Drop heredoc bodies that are only text: file content, or Python code that starts nothing."""
    lines = command.split("\n")
    kept: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        kept.append(line)
        index += 1
        found = _HEREDOC.search(line)
        if found:
            end = index
            while end < len(lines) and lines[end].strip() != found.group(2):
                end += 1
            body = "\n".join(lines[index:end])
            if _feeds_a_file(line[: found.start()], line[found.end() :], body):
                index = end + 1  # skip the body and the closing tag
    return "\n".join(kept)


def guard_message(command: str) -> str | None:
    """Return a refusal message for a shell command that breaks a run rule, else None."""
    command = without_file_bodies(command)
    for pattern, what, instead in GUARD_RULES:
        if re.search(pattern, command):
            return f"Refused: this command {what}. {instead}"
    return None


def _command_from(payload: dict) -> str | None:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    command = tool_input.get("command")
    return command if isinstance(command, str) else None


def run_guard(stdin_text: str) -> int:
    """Exit 2 (block) for a refused shell command, 0 for everything else."""
    try:
        payload = json.loads(stdin_text) if stdin_text.strip() else {}
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0
    command = _command_from(payload)
    if command is None:
        return 0
    message = guard_message(command)
    if message:
        print(message, file=sys.stderr)
        return 2
    return 0


def changed_files() -> list[str]:
    """List paths from `git status --porcelain` (read-only)."""
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    paths: list[str] = []
    for line in out.splitlines():
        if len(line) < 4:
            continue
        path = line[3:].split(" -> ")[-1].strip().strip('"')
        if path:
            paths.append(path)
    return paths


def _tail(text: str, lines: int = 40) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def _ruff_cmd() -> list[str] | None:
    if shutil.which("ruff"):
        return ["ruff"]
    if shutil.which("uvx"):
        return ["uvx", "ruff"]
    return None


def _run(cmd: list[str], timeout: int) -> tuple[int, str]:
    try:
        done = subprocess.run(
            cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, f"could not run {cmd[0]}: {type(exc).__name__}"
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def needs_tests(paths: list[str]) -> bool:
    """True when a changed path is code, a test, a skill, an agent or the manifest."""
    for path in paths:
        if path == "app.json":
            return True
        if path.startswith(WATCHED_DIRS) and path.endswith(WATCHED_SUFFIXES):
            return True
    return False


def run_stop() -> int:
    """Run ruff on changed Python and the full test run when code changed; exit 1 on failure."""
    paths = changed_files()
    failures: list[str] = []
    py = [p for p in paths if p.endswith(".py") and (ROOT / p).is_file()]
    ruff = _ruff_cmd()
    if py and ruff:
        for sub in (["check", "--force-exclude"], ["format", "--check", "--force-exclude"]):
            code, out = _run([*ruff, *sub, *py], 300)
            if code:
                failures.append(f"ruff {' '.join(sub)}:\n{_tail(out)}")
    if needs_tests(paths) and (ROOT / "tests").is_dir() and shutil.which("uv"):
        code, out = _run(TEST_CMD, 800)
        if code:
            failures.append(f"pytest:\n{_tail(out)}")
    if failures:
        print("\n\n".join(failures), file=sys.stderr)
        return 1
    return 0


def main(argv: list[str]) -> int:
    """Dispatch `guard` or `stop`."""
    mode = argv[1] if len(argv) > 1 else ""
    if mode == "guard":
        return run_guard(sys.stdin.read())
    if mode == "stop":
        return run_stop()
    print("usage: hooks.py guard|stop", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
