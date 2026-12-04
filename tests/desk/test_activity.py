"""The activity record: atomic, cleared only by its writer, ignored when stale or dead."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

from art98_crew import activity


def test_mark_then_read_returns_the_record_and_clear_removes_it(data):
    activity.mark("action", "click")
    record = activity.read()
    assert record["kind"] == "action" and record["name"] == "click" and record["pid"] == os.getpid()
    assert activity.holder_text() == "this app: action click"
    activity.clear()
    assert activity.read() is None and not (data / "activity.json").exists()


def test_clear_does_not_remove_another_process_s_record(data):
    activity.mark("render", "a.py", pid=os.getpid())
    path = data / "activity.json"
    record = json.loads(path.read_text())
    record["owner"] = os.getpid() + 1
    path.write_text(json.dumps(record))
    activity.clear()
    assert path.exists() and activity.read()["name"] == "a.py"


def test_a_dead_pid_is_ignored():
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    activity.mark("render", "a.py", pid=child.pid)
    assert activity.read() is None


def test_an_old_action_record_is_ignored_but_a_render_record_is_not(data):
    activity.mark("action", "type")
    path = data / "activity.json"
    record = json.loads(path.read_text())
    record["since"] = time.time() - 500
    path.write_text(json.dumps(record))
    assert activity.read() is None
    record["kind"] = "render"
    path.write_text(json.dumps(record))
    assert activity.read()["kind"] == "render"
    assert "render of this app" in activity.holder_text()


def test_a_damaged_file_reads_as_no_record(data):
    data.mkdir(parents=True)
    (data / "activity.json").write_text("{nope")
    assert activity.read() is None
    activity.clear()
