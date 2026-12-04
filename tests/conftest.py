"""Shared fixtures: every test gets its own data folder and a clean environment."""

from __future__ import annotations

import contextlib
import json
from pathlib import Path

import pytest

GROUPS = ("scenes", "render", "desk", "backend", "tools", "bots_agents", "docs_repo", "settings")


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    """Point ART98_APP_DATA at `tmp_path/data` and drop variables that could leak in."""
    for name in ("KIROCREW_HOME", "ART98_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    folder = tmp_path / "data"
    monkeypatch.setenv("ART98_APP_DATA", str(folder))
    return folder


from tests.fakes.art98_env import fake_root  # noqa: E402,F401  (the fake art98 tree)
from tests.git_env import (  # noqa: E402,F401  (git_env is autouse: a private git config)
    git_env,
    new_bare,
    new_repo,
    new_worktree,
)


@pytest.fixture(autouse=True)
def _fake_art_info(monkeypatch):
    """With no art98 checkout set, a render records a fake art98 version (the fakes need no VM)."""
    from art98_crew import render
    from tests.fakes.desk import patch_art_info

    patch_art_info(render, monkeypatch)


@pytest.fixture(autouse=True)
def _forget_art98():
    """Drop any art98 (fake or real) a test loaded, and the adapter's cache, around each test."""
    import sys

    from art98_crew import art98_api

    def purge():
        for name in [n for n in sys.modules if n == "art98" or n.startswith("art98.")]:
            del sys.modules[name]
        sys.path[:] = [p for p in sys.path if "fake_art98" not in p and "art98_root" not in p]
        art98_api._reset()

    purge()
    yield
    purge()


from tests.gateway import project, served  # noqa: E402,F401  (a running backend, a repo)


@pytest.fixture
def fake_server():
    """Start fake render servers (`fake_server("denied")`); every one is stopped after the test."""
    from tests.fakes.render_server import FakeRenderServer

    started = []

    def make(mode: str = "ok", **kw):
        server = FakeRenderServer(mode, **kw)
        started.append(server)
        return server

    yield make
    for server in started:
        server.stop()


@pytest.fixture
def write_config(data):
    """Return `write_config(**values)`: write `config.json` in the data folder from `values`."""

    def write(**values):
        data.mkdir(parents=True, exist_ok=True)
        (data / "config.json").write_text(json.dumps(values))

    return write


@pytest.fixture
def tool_context(tmp_path):
    """Return `tool_context(cwd=None, **kw)`: a ToolContext in `cwd` (default `tmp_path`)."""
    from art98_crew import tools

    def make(cwd=None, **kw):
        return tools.ToolContext(cwd=str(tmp_path if cwd is None else cwd), **kw)

    return make


@pytest.fixture
def render_context(tool_context):
    """Return `render_context(cwd=None)`: a ToolContext whose renders go to the FakeRenderer."""
    from tests.fakes.desk import FakeRenderer

    def make(cwd=None):
        return tool_context(cwd, runner_factory=lambda cfg: FakeRenderer())

    return make


@pytest.fixture
def mcp_client(data, tmp_path):
    """Return `mcp_client(cwd=None, **kw)`: a McpClient on the data folder, closed after the test.

    The default `cwd` is a new folder `tmp_path/cwd`. A test may also close one early with
    `with mcp_client(cwd) as client:`.
    """
    from tests.mcp_client import McpClient

    with contextlib.ExitStack() as stack:

        def start(cwd=None, **kw):
            if cwd is None:
                cwd = tmp_path / "cwd"
                cwd.mkdir(exist_ok=True)
            return stack.enter_context(McpClient(data, cwd, **kw))

        yield start


@pytest.fixture
def fast_queue(monkeypatch):
    """Poll the render queue every 20 ms."""
    from art98_crew import queue

    monkeypatch.setattr(queue, "POLL_S", 0.02)


@pytest.fixture
def fast_remote(monkeypatch):
    """Poll the render server every 10 ms, so a test of a running job does not wait two seconds."""
    from art98_crew import remote

    monkeypatch.setattr(remote, "POLL_S", 0.01)


@pytest.fixture
def fake_desk():
    """A new FakeDesk."""
    from tests.fakes.desk import FakeDesk

    return FakeDesk()


@pytest.fixture
def fake_context(tool_context):
    """Return `fake_context(cwd=None)`: a ToolContext with the fake desk, runner and VNC."""
    from tests.fakes.desk import FAKES

    def make(cwd=None):
        return tool_context(cwd, **FAKES)

    return make


@pytest.fixture
def saved_scene(data):
    """Return `saved_scene(text, name="hello.py", message="first")`: save a scene in the scenes
    repository (made on the way); return `(project id, main checkout)`."""
    from art98_crew import config, projects, scenes

    def save(text, name="hello.py", message="first"):
        result = scenes.save(None, config.load(), name, text, message)
        return result["project"], projects.by_id(result["project"]).path

    return save


def pytest_collection_modifyitems(items):
    """Mark every test with its group (the folder under tests/), so `pytest -m scenes` runs one."""
    for item in items:
        parts = item.path.relative_to(Path(__file__).parent).parts
        if len(parts) > 1 and parts[0] in GROUPS:
            item.add_marker(getattr(pytest.mark, parts[0]))
