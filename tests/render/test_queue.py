"""The VM queue: order, limits, pruning, turns that always leave, two processes, many threads."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from art98_crew import history, queue
from art98_crew.config import Config
from art98_crew.errors import ToolError

ROOT = Path(__file__).resolve().parents[2]


CFG = Config()


pytestmark = pytest.mark.usefixtures("fast_queue")


def add(kind="render", priority=queue.PRIORITY_OWNER, requester="owner", label="a.py", cfg=CFG):
    return queue.enqueue(kind, priority, requester, label, cfg)


def other_pid():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    return child


def test_three_entries_are_ordered_by_priority_then_arrival(data):
    cron = add(priority=queue.PRIORITY_CRON, label="cron")
    request = add("notepad-says", queue.PRIORITY_REQUEST, "u1", "req")
    owner = add(label="owner")
    owner2 = add(label="owner2")
    assert [queue.position(t) for t in (owner, owner2, request, cron)] == [1, 2, 3, 4]
    assert [r["label"] for r in queue.snapshot()] == ["owner", "owner2", "req", "cron"]


def test_an_owner_entry_added_later_jumps_a_waiting_request_but_not_the_running_one(data):
    first = add("notepad-says", queue.PRIORITY_REQUEST, "u1", "running-request")
    queue.wait_turn(first, timeout=2)
    waiting = add("notepad-says", queue.PRIORITY_REQUEST, "u2", "waiting-request")
    owner = add(label="owner")
    assert queue.position(first) == 1
    assert queue.position(owner) == 2
    assert queue.position(waiting) == 3


def test_the_head_becomes_running_only_when_it_is_first(data):
    a, b = add(label="a"), add(label="b")
    queue.wait_turn(a, timeout=2)
    assert queue.snapshot()[0]["state"] == "running"
    with pytest.raises(ToolError) as caught:
        queue.wait_turn(b, timeout=0.2)
    assert caught.value.code == "queue_timeout"
    queue.finish(a)
    queue.wait_turn(b, timeout=2)


def test_a_fourth_owner_entry_is_refused(data):
    for _ in range(3):
        add()
    with pytest.raises(ToolError) as caught:
        add()
    assert caught.value.code == "queue_full"


def test_the_request_limits_use_the_numbers_from_the_settings(data):
    cfg = Config(request_queue_max=2)
    add("t", queue.PRIORITY_REQUEST, "u1", "x", cfg)
    with pytest.raises(ToolError) as caught:
        add("t", queue.PRIORITY_REQUEST, "u1", "y", cfg)
    assert caught.value.code == "requester_busy"
    add("t", queue.PRIORITY_REQUEST, "u2", "z", cfg)
    with pytest.raises(ToolError) as caught:
        add("t", queue.PRIORITY_REQUEST, "u3", "w", cfg)
    assert caught.value.code == "queue_full" and "2 requests" in caught.value.message


def log_request(requester, minutes_ago=1):
    from datetime import datetime, timedelta

    when = datetime.now().astimezone() - timedelta(minutes=minutes_ago)
    history.log(
        {"t": when.isoformat(timespec="seconds"), "source": "request", "requester": requester}
    )


def test_the_hourly_caps_come_from_the_history_file(data):
    cfg = Config(request_per_hour=3, request_per_requester_hour=2)
    log_request("u1")
    log_request("u1")
    with pytest.raises(ToolError) as caught:
        add("t", queue.PRIORITY_REQUEST, "u1", "x", cfg)
    assert caught.value.code == "rate_limited" and "2 requests an hour" in caught.value.message
    add("t", queue.PRIORITY_REQUEST, "u2", "x", cfg)
    queue.prune()
    log_request("u3")
    with pytest.raises(ToolError) as caught:
        add("t", queue.PRIORITY_REQUEST, "u4", "x", cfg)
    assert caught.value.code == "rate_limited" and "3 requests an hour" in caught.value.message


def test_requests_older_than_an_hour_do_not_count(data):
    cfg = Config(request_per_requester_hour=1)
    log_request("u1", minutes_ago=90)
    add("t", queue.PRIORITY_REQUEST, "u1", "x", cfg)


def test_an_entry_whose_process_is_gone_is_pruned_by_the_next_reader(data):
    child = other_pid()
    ticket = add()
    path = data / "queue.json"
    state = json.loads(path.read_text())
    state["entries"][0]["pid"] = child.pid
    path.write_text(json.dumps(state))
    assert queue.position(ticket) == 1
    child.kill()
    child.wait()
    assert queue.prune() == 0 and queue.position(ticket) is None


def test_a_waiting_entry_with_a_stale_heartbeat_is_pruned_but_a_running_one_is_not(
    data, monkeypatch
):
    waiting, running = add(label="w"), add(label="r")
    queue.wait_turn(waiting, timeout=2)
    queue.finish(waiting)
    waiting = add(label="w2")
    base = time.time()
    monkeypatch.setattr(queue, "_now", lambda: base + 31)
    assert queue.position(waiting) is None
    assert queue.position(running) is None
    running2 = add(label="r2")
    queue.wait_turn(running2, timeout=2)
    monkeypatch.setattr(queue, "_now", lambda: base + 31 + 500)
    assert queue.position(running2) == 1


def test_a_waiting_entry_that_keeps_its_heartbeat_survives(data, monkeypatch):
    first, second = add(label="1"), add(label="2")
    queue.wait_turn(first, timeout=2)
    monkeypatch.setattr(queue, "BEAT_S", 0.0)
    with pytest.raises(ToolError):
        queue.wait_turn(second, timeout=0.1)
    state = json.loads((data / "queue.json").read_text())
    assert {e["ticket"] for e in state["entries"]} == {first, second}


def test_turn_removes_the_entry_when_the_body_raises(data):
    ticket = add()
    with pytest.raises(RuntimeError), queue.turn(ticket):
        raise RuntimeError("boom")
    assert queue.position(ticket) is None and queue.recent_durations("render") == []


@pytest.mark.parametrize("exc", [SystemExit(1), KeyboardInterrupt()])
def test_turn_removes_the_entry_on_system_exit_and_keyboard_interrupt(data, exc):
    ticket = add()
    with pytest.raises(type(exc)), queue.turn(ticket):
        raise exc
    assert queue.position(ticket) is None


def test_turn_removes_the_entry_when_the_wait_times_out(data):
    first, second = add(label="1"), add(label="2")
    queue.wait_turn(first, timeout=2)
    with pytest.raises(ToolError), queue.turn(second, timeout=0.1):
        pass
    assert queue.position(second) is None and queue.position(first) == 1


def test_a_finished_turn_records_its_duration_and_keeps_the_last_five(data):
    for _ in range(7):
        with queue.turn(add()):
            time.sleep(0.01)
    assert len(queue.recent_durations("render")) == 5


def test_the_estimate_sums_the_medians_ahead_plus_its_own(data):
    state_file = data / "queue.json"
    first, second, third = add(label="1"), add("other", label="2"), add(label="3")
    state = json.loads(state_file.read_text())
    state["recent"] = {"render": [10, 30, 20], "other": [5]}
    state_file.write_text(json.dumps(state))
    assert queue.eta(first) == 20
    assert queue.eta(second) == 25
    assert queue.eta(third) == 45
    assert queue.eta("nope") is None
    assert [r["eta_s"] for r in queue.snapshot()] == [20, 25, 45]


def test_two_real_processes_take_turns_in_the_order_they_enqueued(data, tmp_path):
    log = tmp_path / "worker.log"
    env = {**os.environ, "ART98_APP_DATA": str(data)}

    def start(label, hold):
        return subprocess.Popen(
            [sys.executable, str(ROOT / "tests" / "queue_worker.py"), label, str(hold), str(log)],
            env=env,
        )

    first = start("A", 1.0)
    deadline = time.time() + 20
    while "A start" not in (log.read_text() if log.exists() else "") and time.time() < deadline:
        time.sleep(0.05)
    second = start("B", 0.1)
    assert first.wait(30) == 0 and second.wait(30) == 0
    assert log.read_text().split("\n")[:-1] == [
        "A queued", "A start", "B queued", "A end", "B start", "B end",
    ]  # fmt: skip
    assert queue.prune() == 0


def test_the_file_stays_valid_json_under_eight_threads(data):
    errors: list[Exception] = []
    stop = threading.Event()

    def reader():
        while not stop.is_set():
            path = data / "queue.json"
            if path.exists():
                try:
                    json.loads(path.read_text())
                except ValueError as error:  # pragma: no cover
                    errors.append(error)

    def worker(n):
        try:
            for i in range(15):
                ticket = queue.enqueue("render", queue.PRIORITY_CRON, f"t{n}", f"{n}-{i}", CFG)
                queue.position(ticket)
                queue.finish(ticket, 0.1)
        except Exception as error:  # pragma: no cover
            errors.append(error)

    watcher = threading.Thread(target=reader)
    watcher.start()
    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    stop.set()
    watcher.join()
    assert errors == []
    assert json.loads((data / "queue.json").read_text())["entries"] == []
