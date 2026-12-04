"""Fixtures of the scenes group: a default Config."""

from __future__ import annotations

import pytest


@pytest.fixture
def default_cfg():
    """A Config with every default (Config is frozen, so tests may share it)."""
    from art98_crew.config import Config

    return Config()
