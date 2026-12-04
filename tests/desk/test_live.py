"""The live view: which source answers, version numbers, 204 and 503, and the route's headers."""

from __future__ import annotations

import socket

import pytest

from art98_crew import config, live, vnc
from art98_crew.errors import ToolError
from tests.fakes.desk import FakeDesk
from tests.fakes.vnc import wait_for

pytestmark = pytest.mark.usefixtures("fast_vnc")


class SpyDesk(FakeDesk):
    """A fake desk that records the `wait` of every screenshot and counts status calls."""

    def __init__(self, vnc_value=None):
        super().__init__()
        self.waits: list[float] = []
        self.status_calls = 0
        self.vnc_value = vnc_value

    def screenshot(self, *, wait: float = 5.0):
        self.waits.append(wait)
        return super().screenshot(wait=wait)

    def status(self):
        self.status_calls += 1
        return {**super().status(), "vnc": self.vnc_value}


def make_live(desk, clock=None):
    kw = {"clock": clock} if clock else {}
    return live.Live(config.load, lambda cfg: desk, **kw)


@pytest.fixture
def rfb(fake_rfb):
    return fake_rfb()


def test_the_screenshot_source_gives_a_png_marked_screenshot(served):
    reply = served.gateway.get("/live")
    assert reply.status == 200 and reply.data[:8] == b"\x89PNG\r\n\x1a\n"
    assert reply.headers["X-Art98-Source"] == "screenshot"
    assert reply.headers["X-Art98-Frame"] == "1"
    assert reply.headers["Cache-Control"] == "no-store"
    assert reply.headers["Content-Type"] == "image/png"


def test_since_equal_to_the_version_answers_204_with_the_headers(served):
    first = served.gateway.get("/live").headers["X-Art98-Frame"]
    same = served.gateway.get(f"/live?since={first}")
    assert same.status == 204 and same.data == b""
    assert same.headers["X-Art98-Frame"] == first and same.headers["X-Art98-Source"] == "screenshot"
    assert same.headers["Cache-Control"] == "no-store"


def test_a_changed_screen_makes_a_new_version_and_since_an_old_one_gets_the_frame(served):
    first = int(served.gateway.get("/live").headers["X-Art98-Frame"])
    served.backend.tc.desk().click(100, 100)
    changed = served.gateway.get(f"/live?since={first}")
    assert changed.status == 200 and int(changed.headers["X-Art98-Frame"]) == first + 1
    assert served.gateway.get(f"/live?since={first + 1}").status == 204
    assert served.gateway.get("/live?since=0").status == 200


def test_a_since_that_is_not_a_number_is_400(served):
    assert served.gateway.get("/live?since=abc").status == 400
    assert served.gateway.get("/live?since=-1").status == 400


def test_a_busy_desk_with_no_vnc_gives_503_busy_and_a_reason(served):
    served.backend.tc.desk().busy_for(1)
    reply = served.gateway.get("/live")
    assert reply.status == 503 and reply.json()["code"] == "busy"
    assert "busy" in reply.json()["error"]
    assert served.gateway.get("/live").status == 200


def test_the_live_route_needs_a_signature(served):
    assert served.gateway.get("/live", signed=False).status == 401


def test_the_screenshot_path_never_waits(monkeypatch):
    desk = SpyDesk()
    view = make_live(desk)
    for _ in range(3):
        view.frame()
    assert desk.waits == [0, 0, 0]
    view.close()


def test_the_screenshot_source_is_named_and_numbered_by_the_png_crc():
    desk = SpyDesk()
    view = make_live(desk)
    one = view.frame()
    two = view.frame(since=one.version)
    assert (one.source, one.version) == ("screenshot", 1)
    assert two.png is None and two.version == 1
    desk.click(10, 10)
    assert view.frame(since=1).version == 2


def test_an_unchanged_picture_keeps_its_version_for_every_caller():
    view = make_live(SpyDesk())
    assert [view.frame().version for _ in range(4)] == [1, 1, 1, 1]
    assert view.frame(since=7).png is not None


def test_a_busy_desk_raises_busy_from_live_frame():
    desk = SpyDesk()
    desk.busy_for(1)
    view = make_live(desk)
    with pytest.raises(ToolError) as caught:
        view.frame()
    assert caught.value.code == "busy"


def test_vnc_is_used_once_the_watcher_has_a_frame_and_the_screenshot_covers_the_start(rfb):
    desk = SpyDesk(vnc_value=rfb.address)
    view = make_live(desk)
    sources = []

    def got_vnc():
        frame = view.frame()
        sources.append(frame.source)
        return frame.source == "vnc"

    wait_for(got_vnc)
    assert sources[0] == "screenshot" and sources[-1] == "vnc"
    frame = view.frame()
    assert frame.png[:8] == b"\x89PNG\r\n\x1a\n" and frame.version >= 2
    waits_before = len(desk.waits)
    view.frame()
    assert len(desk.waits) == waits_before  # no screenshot while VNC answers
    view.close()


def test_vnc_keeps_working_while_the_desk_is_busy(rfb):
    desk = SpyDesk(vnc_value=rfb.address)
    view = make_live(desk)
    wait_for(lambda: view.frame().source == "vnc")
    desk.busy_for(100)
    assert view.frame().source == "vnc"
    view.close()


def test_the_vnc_address_from_status_is_cached_for_five_seconds(rfb):
    desk = SpyDesk(vnc_value=rfb.address)
    now = [10.0]
    view = make_live(desk, clock=lambda: now[0])
    view.frame()
    view.frame()
    now[0] += 4.9
    view.frame()
    assert desk.status_calls == 1
    now[0] += 0.2
    view.frame()
    assert desk.status_calls == 2
    view.close()


def test_the_vnc_address_setting_beats_art98s_status(rfb):
    config.update({"vnc_address": rfb.address})
    desk = SpyDesk(vnc_value="127.0.0.1:1")
    view = make_live(desk)
    wait_for(lambda: view.frame().source == "vnc")
    assert desk.status_calls == 0
    view.close()


def test_an_address_outside_loopback_is_never_connected_to(monkeypatch):
    attempts = []
    real = socket.create_connection
    monkeypatch.setattr(
        socket, "create_connection", lambda *a, **k: attempts.append(a) or real(*a, **k)
    )
    desk = SpyDesk(vnc_value="10.1.2.3:5900")
    view = make_live(desk)
    assert view.frame().source == "screenshot"
    assert attempts == []
    with pytest.raises(ToolError):
        vnc.Watcher("10.1.2.3:5900")
    view.close()


def test_a_numeric_vnc_value_from_status_means_loopback_on_that_port():
    assert live.vnc_address(5901) == "127.0.0.1:5901"
    assert live.vnc_address("5901") == "127.0.0.1:5901"
    assert live.vnc_address("127.0.0.1:5900") == "127.0.0.1:5900"
    assert live.vnc_address("") is None and live.vnc_address(None) is None
    assert live.vnc_address(True) is None


def test_switching_from_vnc_to_a_screenshot_changes_the_version(rfb):
    desk = SpyDesk(vnc_value=rfb.address)
    view = make_live(desk)
    wait_for(lambda: view.frame().source == "vnc")
    on_vnc = view.frame()
    config.update({"vnc_address": ""})
    desk.vnc_value = None
    view._address = None
    view.close()
    off = view.frame()
    assert off.source == "screenshot" and off.version > on_vnc.version
    assert view.frame(since=on_vnc.version).png is not None
