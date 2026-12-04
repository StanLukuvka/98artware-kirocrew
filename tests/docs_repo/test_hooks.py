"""The guard hook refuses run-rule commands, and does not read a file's text as a command."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


SCRIPT = ROOT / ".kiro" / "scripts" / "hooks.py"


@pytest.fixture(scope="module")
def hooks():
    spec = importlib.util.spec_from_file_location("kiro_hooks", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "command",
    [
        "art98 vm start",
        "docker compose ps",
        "kirocrew app install /tmp/art98",
        "git commit -m x",
        "git -C . push origin main",
        "cat work/vm.token",
        "ls ~/art98-scenes",
        "python3 - <<'EOF'\nimport os\nos.system('art98 vm start')\nEOF",
        "cat <<EOF | bash\nart98 vm start\nEOF",
    ],
)
def test_a_command_that_breaks_a_run_rule_is_refused(hooks, command):
    assert hooks.guard_message(command) is not None


@pytest.mark.parametrize(
    "command",
    [
        "cat > ui/lib/format.mjs <<'EOF'\nStart the VM yourself: art98 vm start\nEOF",
        "cat <<'EOF' >> README.md\nRun `git commit` yourself. art98 setup is yours too.\nEOF",
        "cat > a.txt <<-EOF\n\tart98 up\n\tEOF\necho done",
        "git status --short",
        "ls ui/test",
    ],
)
def test_the_text_of_a_file_written_with_cat_or_tee_is_not_a_command(hooks, command):
    assert hooks.guard_message(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "python3 - <<'EOF'\ns = 'the owner runs art98 vm stop'\nopen('x.md', 'w').write(s)\nEOF",
    ],
)
def test_python_code_that_starts_no_process_is_text_not_a_command(hooks, command):
    assert hooks.guard_message(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "python3 - <<'EOF'\nimport subprocess\nsubprocess.run(['docker', 'ps'])\nEOF",
        "python3 - <<'EOF'\n__import__('os').system('art98 vm start')\nEOF",
        "python3 - <<'EOF' | sh\nprint('art98 up')\nEOF",
    ],
)
def test_python_code_that_can_start_a_process_is_still_checked(hooks, command):
    assert hooks.guard_message(command) is not None


def test_a_command_after_a_file_heredoc_is_still_checked(hooks):
    command = "cat > a.txt <<'EOF'\nharmless\nEOF\nart98 vm start"
    assert hooks.guard_message(command) is not None


def test_a_heredoc_that_is_piped_onward_is_still_checked(hooks):
    assert hooks.guard_message("cat <<'EOF' | sh\ndocker ps\nEOF") is not None


def test_the_guard_exits_2_with_a_message_for_a_refused_command(hooks, capsys):
    payload = json.dumps({"tool_input": {"command": "art98 up"}})
    assert hooks.run_guard(payload) == 2
    assert "Refused" in capsys.readouterr().err


def test_the_guard_exits_0_for_a_file_write_that_mentions_a_rule(tmp_path):
    command = "cat > x.md <<'EOF'\nart98 vm start is the owner's step\nEOF"
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "guard"],
        input=json.dumps({"tool_input": {"command": command}}),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 0 and done.stderr == ""
