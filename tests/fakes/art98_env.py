"""Fixtures that put a copy of the fake art98 tree in `tmp_path` and a config that names it."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from art98_crew import desk
from art98_crew.config import Config

FAKE = Path(__file__).resolve().parent / "fake_art98"
TOKEN = "vm-token-1234567890-abcdef"


@pytest.fixture
def fake_root(tmp_path, monkeypatch) -> Path:
    """A copy of the fake art98 checkout (with its own `work/` folder and token file)."""
    root = tmp_path / "art98_root"
    shutil.copytree(FAKE, root)
    work = root / "work"
    work.mkdir()
    (work / "vm.token").write_text("file-token-the-app-must-never-read\n")
    monkeypatch.setenv("FAKE_ART98_LOG", str(tmp_path / "fake.log"))
    for name in ("SETTLE_S", "OPEN_PAUSE_S"):
        monkeypatch.setattr(desk, name, 0.0)
    monkeypatch.setattr(desk, "ACTION_WAIT_S", 0.2)
    monkeypatch.setattr(desk, "REVERT_WAIT_S", 0.2)
    return root


def make_cfg(root: Path, **kw) -> Config:
    kw.setdefault("vm_token", TOKEN)
    return Config(art98_dir=str(root), **kw)


@pytest.fixture
def fake_flag(monkeypatch):
    """Return `fake_flag("FAIL_KEY", "3")`: set the `FAKE_ART98_FAIL_KEY` switch of the fake."""

    def set_flag(name: str, value: str) -> None:
        monkeypatch.setenv(f"FAKE_ART98_{name}", value)

    return set_flag


@pytest.fixture
def fake_cfg(fake_root):
    """Return `fake_cfg(**kw)`: a Config that names the fake art98 copy and has a VM token."""

    def make(**kw) -> Config:
        return make_cfg(fake_root, **kw)

    return make


@pytest.fixture
def fake_art_desk(fake_cfg):
    """Return `fake_art_desk(**kw)`: an Art98Desk on the fake art98 copy (see `fake_cfg`)."""

    def make(**kw) -> desk.Art98Desk:
        cfg = fake_cfg(**kw)
        return desk.Art98Desk(lambda: cfg)

    return make


def log_lines(tmp_path: Path) -> list[str]:
    path = tmp_path / "fake.log"
    return path.read_text().splitlines() if path.exists() else []


def counts(tmp_path: Path) -> tuple[int, int]:
    lines = log_lines(tmp_path)
    return (
        sum(1 for line in lines if line.startswith("enter")),
        sum(1 for line in lines if line == "exit"),
    )
