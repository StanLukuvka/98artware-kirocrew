"""The stdio server as a subprocess: handshake, listing, errors, clean stdout, progress, signals."""

from __future__ import annotations

import json
import queue
import signal
import subprocess
import sys
import time

import pytest

from tests.mcp_client import SERVER, TEST_SERVER

SCENE_TOOLS = {
    "art98_status",
    "art98_save_scene",
    "art98_read_scene",
    "art98_media",
    "art98_daily_prompt",
    "art98_help",
}


@pytest.fixture
def client(mcp_client):
    return mcp_client()


@pytest.fixture
def noisy(mcp_client):
    return mcp_client(script=TEST_SERVER, env={"ART98_PROGRESS_INTERVAL": "0.3"})


def test_initialize_answers_the_protocol_version_and_server_info(client):
    reply = client.initialize()["result"]
    assert reply["protocolVersion"] == "2024-11-05"
    assert reply["serverInfo"]["name"] == "art98"
    assert "art98_status" in reply["instructions"]
    assert reply["capabilities"] == {"tools": {}}


def test_tools_list_has_the_scene_tools_and_each_schema_is_an_object_schema(client):
    client.initialize()
    tools = client.request("tools/list")["result"]["tools"]
    names = {t["name"] for t in tools}
    assert names >= SCENE_TOOLS
    for tool in tools:
        schema = tool["inputSchema"]
        assert schema["type"] == "object" and isinstance(schema["properties"], dict)
        assert schema["additionalProperties"] is False
        assert tool["description"]
        json.dumps(schema)


def test_ping_answers_an_empty_result(client):
    client.initialize()
    assert client.request("ping")["result"] == {}


def test_an_invalid_json_line_gets_a_parse_error_and_the_server_goes_on(client):
    client.initialize()
    client.send_raw(b"{not json\n")
    reply = client.read()
    assert reply["error"]["code"] == -32700 and reply["id"] is None
    assert client.request("ping")["result"] == {}


def test_an_unknown_method_gets_method_not_found(client):
    client.initialize()
    assert client.request("no/such/method")["error"]["code"] == -32601


def test_an_unknown_tool_gets_an_error_and_a_tool_outside_the_profile_too(client):
    client.initialize()
    assert client.call("art98_nope")["error"]["code"] == -32602
    assert client.call("art98_request_scene")["error"]["code"] == -32602


def test_a_tool_error_is_a_result_with_is_error_set(client):
    client.initialize()
    reply = client.call("art98_read_scene", {})
    assert reply["isError"] is True and reply["result"]["code"] == "bad_arguments"


def test_a_tool_that_prints_to_stdout_does_not_break_the_stream(noisy):
    noisy.initialize()
    reply = noisy.call("art98_test_noisy")
    assert reply["result"] == {"ok": True, "printed": True}
    assert noisy.request("ping")["result"] == {}
    for line in list(noisy.raw):
        assert json.loads(line)["jsonrpc"] == "2.0"
    assert noisy.close() == 0
    time.sleep(0.2)
    assert b"stray print on stdout" in noisy.stderr


def test_a_slow_call_with_a_progress_token_gets_progress_notifications(noisy):
    noisy.initialize()
    noisy.send(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "art98_test_slow",
                "arguments": {"seconds": 1.5},
                "_meta": {"progressToken": "t1"},
            },
        }
    )
    seen = []
    while True:
        message = noisy.read()
        seen.append(message)
        if message.get("id") == 99:
            break
    progress = [m for m in seen if m.get("method") == "notifications/progress"]
    assert progress and progress[0]["params"]["progressToken"] == "t1"
    assert "id" not in progress[0]


def test_ping_is_answered_while_a_call_is_running(noisy):
    noisy.initialize()
    noisy.send(
        {"jsonrpc": "2.0", "id": 50, "method": "tools/call",
         "params": {"name": "art98_test_slow", "arguments": {"seconds": 1.5}}}
    )  # fmt: skip
    started = time.monotonic()
    assert noisy.request("ping")["result"] == {}
    assert time.monotonic() - started < 1.0


def test_a_cancelled_call_finishes_but_its_response_is_dropped(noisy):
    noisy.initialize()
    noisy.send(
        {"jsonrpc": "2.0", "id": 60, "method": "tools/call",
         "params": {"name": "art98_test_slow", "arguments": {"seconds": 0.6}}}
    )  # fmt: skip
    noisy.send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 60}})
    time.sleep(1.5)
    assert noisy.request("ping")["result"] == {}
    ids = []
    while True:
        try:
            ids.append(noisy.lines.get_nowait())
        except queue.Empty:
            break
    assert all(json.loads(line).get("id") != 60 for line in ids)
    assert all(json.loads(line).get("id") != 60 for line in noisy.raw)


def test_sigterm_during_a_slow_call_exits_within_five_seconds_and_unwinds_the_call(
    tmp_path, mcp_client
):
    marker = tmp_path / "unwound.txt"
    client = mcp_client(script=TEST_SERVER)
    client.initialize()
    client.send(
        {"jsonrpc": "2.0", "id": 70, "method": "tools/call",
         "params": {"name": "art98_test_slow", "arguments": {"seconds": 30, "marker": str(marker)}}}
    )  # fmt: skip
    time.sleep(0.8)
    started = time.monotonic()
    client.proc.send_signal(signal.SIGTERM)
    code = client.proc.wait(timeout=8)
    assert time.monotonic() - started < 5
    assert code == 0
    assert marker.read_text() == "unwound"


def test_closing_stdin_ends_the_server(client):
    client.initialize()
    assert client.close() == 0


def test_an_unknown_profile_exits_with_code_two_and_a_message(tmp_path):
    done = subprocess.run(
        [sys.executable, str(SERVER), "--profile", "bogus"],
        capture_output=True,
        text=True,
        timeout=20,
        env={"PATH": "/usr/bin:/bin", "ART98_APP_DATA": str(tmp_path)},
    )
    assert done.returncode == 2 and "unknown --profile" in done.stderr and done.stdout == ""
