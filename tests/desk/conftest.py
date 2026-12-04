"""Fixtures of the desk group: the fake VNC server and reader, and the fake art98 switches."""

from __future__ import annotations

import pytest

from tests.fakes.art98_env import fake_art_desk, fake_cfg, fake_flag  # noqa: F401


@pytest.fixture
def fast_vnc(monkeypatch):
    """Short VNC read timeouts and a fast refresh, so idle checks and updates take milliseconds."""
    from art98_crew import vnc

    monkeypatch.setattr(vnc, "READ_TIMEOUT", 0.05)
    monkeypatch.setattr(vnc, "MAX_FPS", 1000)


@pytest.fixture
def fake_rfb():
    """Return `fake_rfb(**kw)`: a started FakeRFB (a VNC server); every one is stopped after."""
    from tests.fakes.vnc import FakeRFB

    servers = []

    def make(**kw):
        server = FakeRFB(**kw)
        servers.append(server)
        return server

    yield make
    for server in servers:
        server.stop()


@pytest.fixture
def vnc_watcher():
    """Return `vnc_watcher(address)`: a vnc.Watcher; every one is closed after the test."""
    from art98_crew import vnc

    made = []

    def make(address):
        item = vnc.Watcher(address)
        made.append(item)
        return item

    yield make
    for item in made:
        item.close()
