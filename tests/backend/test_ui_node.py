"""Run the pure-logic tests of the page under `node --test` (skipped when node is missing)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_node_tests_of_the_page_logic_pass():
    files = sorted(str(p) for p in (ROOT / "ui" / "test").glob("*.test.mjs"))
    assert files, "ui/test has no tests"
    done = subprocess.run(
        ["node", "--test", *files],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        cwd=ROOT,
    )
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-1000:]
    assert "fail 0" in done.stdout
