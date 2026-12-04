"""Runs only with ART98_DIR set: every name the adapter uses exists in the real art98."""

from __future__ import annotations

import importlib
import inspect
import os
import sys
import tomllib
from pathlib import Path

import pytest

ART98_DIR = os.environ.get("ART98_DIR")


pytestmark = pytest.mark.skipif(not ART98_DIR, reason="ART98_DIR does not name a checkout")


@pytest.fixture
def real():
    root = Path(ART98_DIR).expanduser().resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root / "core"))
    try:
        yield root
    finally:
        sys.path.remove(str(root / "core"))
        for name in [n for n in sys.modules if n == "art98" or n.startswith("art98.")]:
            del sys.modules[name]


def test_every_name_the_adapter_uses_exists(real):
    service = importlib.import_module("art98.container.service")
    settings = importlib.import_module("art98.settings")
    keyboard = importlib.import_module("art98.actions.keyboard")
    win32 = importlib.import_module("art98.guest.win32")
    bridge = importlib.import_module("art98.guest.bridge")
    assert callable(service.attach) and callable(service.status)
    assert (
        callable(settings.load) and callable(keyboard.key_chord) and callable(keyboard.char_chord)
    )
    assert isinstance(keyboard.KEY_HOLD_MS, int) and isinstance(keyboard.KEY_SETTLE, float | int)
    for name in ("mouse_button", "screen_size", "cursor_pos"):
        assert callable(getattr(win32, name))
    for name in ("spawn", "windows", "sync", "call"):
        assert callable(getattr(bridge.Bridge, name))
    for name in ("Busy", "NotRunning", "Unhealthy", "ServiceError"):
        assert hasattr(service, name)
    assert "token" in {f.name for f in settings.Settings.__dataclass_fields__.values()}


def test_the_signatures_match_how_the_adapter_calls_them(real):
    service = importlib.import_module("art98.container.service")
    keyboard = importlib.import_module("art98.actions.keyboard")
    win32 = importlib.import_module("art98.guest.win32")
    attach = inspect.signature(service.attach).parameters
    assert {"settings", "revert", "wait"} <= set(attach)
    assert list(inspect.signature(keyboard.key_chord).parameters) == ["combo"]
    assert list(inspect.signature(keyboard.char_chord).parameters) == ["char"]
    assert list(inspect.signature(win32.mouse_button).parameters) == ["guest", "button", "down"]


def test_the_checkout_has_no_runtime_dependencies(real):
    data = tomllib.loads((real / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"].get("dependencies", []) == []


def test_every_animation_name_the_skills_use_is_exported(real):
    anim = importlib.import_module("art98.anim")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        names = importlib.import_module("art98_names")
    except ImportError:
        pytest.skip("tests/art98_names.py arrives with the skills")
    finally:
        sys.path.pop(0)
    assert set(names.ANIM_NAMES) <= set(anim.__all__)
