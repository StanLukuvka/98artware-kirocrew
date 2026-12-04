"""The view-only VNC reader against a small RFB server that records everything it is sent."""

from __future__ import annotations

import socket
import struct
import time
import zlib

import pytest

from art98_crew import vnc
from art98_crew.errors import ToolError
from tests.fakes.vnc import expected_rgb, wait_for

pytestmark = pytest.mark.usefixtures("fast_vnc")


def decode(png: bytes) -> tuple[int, int, list[bytes]]:
    """Decode a PNG made by the reader (8-bit RGB, filter 0) into its size and rows."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos, data, size = 8, b"", (0, 0)
    while pos < len(png):
        length = struct.unpack(">I", png[pos : pos + 4])[0]
        kind = png[pos + 4 : pos + 8]
        body = png[pos + 8 : pos + 8 + length]
        assert struct.unpack(">I", png[pos + 8 + length : pos + 12 + length])[0] == zlib.crc32(
            kind + body
        )
        if kind == b"IHDR":
            size = struct.unpack(">II", body[:8])
        elif kind == b"IDAT":
            data += body
        pos += 12 + length
    raw = zlib.decompress(data)
    width, height = size
    stride = width * 3 + 1
    rows = []
    for y in range(height):
        assert raw[y * stride] == 0
        rows.append(raw[y * stride + 1 : (y + 1) * stride])
    return width, height, rows


def first_frame(watcher):
    return wait_for(lambda: watcher.frame())


def test_the_png_decodes_to_the_pixels_the_server_sent(fake_rfb, vnc_watcher):
    server = fake_rfb()
    version, png = first_frame(vnc_watcher(server.address))
    width, height, rows = decode(png)
    assert (width, height) == (16, 8)
    assert rows == expected_rgb(16, 8)
    assert version >= 1


def test_an_update_of_part_of_the_screen_changes_those_pixels_and_the_version(
    fake_rfb, vnc_watcher
):
    server = fake_rfb()
    reader = vnc_watcher(server.address)
    version, _ = first_frame(reader)
    server.queue_paint(2, 1, 3, 2, (250, 10, 20))
    changed = wait_for(lambda: (f := reader.frame()) and f[0] > version and f)
    _, _, rows = decode(changed[1])
    assert rows[1][2 * 3 : 3 * 3] == bytes((250, 10, 20))
    assert rows[0] == expected_rgb(16, 8)[0]


def test_a_resize_makes_a_new_version_and_a_new_size(fake_rfb, vnc_watcher):
    server = fake_rfb()
    reader = vnc_watcher(server.address)
    version, _ = first_frame(reader)
    server.queue_resize(32, 12)
    resized = wait_for(lambda: (f := reader.frame()) and f[0] > version and f)
    assert decode(resized[1])[:2] == (32, 12)


def test_since_the_current_version_answers_no_png(fake_rfb, vnc_watcher):
    reader = vnc_watcher(fake_rfb().address)
    version, _ = first_frame(reader)
    assert reader.frame(since=version) == (version, None)
    assert reader.frame(since=version - 1)[1] is not None


def test_a_server_that_wants_a_password_is_refused_with_a_reason(fake_rfb, vnc_watcher):
    server = fake_rfb(security=(2,))
    reader = vnc_watcher(server.address)
    reader.frame()
    wait_for(lambda: reader.error)
    assert "password" in reader.error and reader.frame() is None


def test_a_failed_connect_is_not_retried_sooner_than_five_seconds(
    fake_rfb, vnc_watcher, monkeypatch
):
    server = fake_rfb(security=(2,))
    now = [1000.0]
    monkeypatch.setattr(vnc, "_clock", lambda: now[0])
    reader = vnc_watcher(server.address)
    reader.frame()
    wait_for(lambda: reader.error and not reader.running)
    assert server.connections == 1
    for step in (0.0, 1.0, 4.0):
        now[0] = 1000.0 + step
        reader.frame()
    time.sleep(0.2)
    assert server.connections == 1
    now[0] = 1000.0 + 6.0
    reader.frame()
    wait_for(lambda: server.connections == 2)


def test_a_refused_port_gives_an_error_and_no_frame(vnc_watcher):
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    reader = vnc_watcher(f"127.0.0.1:{port}")
    assert reader.frame() is None
    wait_for(lambda: reader.error)
    assert reader.frame() is None


def test_the_client_sends_only_the_handshake_and_the_three_allowed_messages(fake_rfb, vnc_watcher):
    server = fake_rfb()
    reader = vnc_watcher(server.address)
    version, _ = first_frame(reader)
    server.queue_paint(0, 0, 2, 2, (1, 2, 3))
    wait_for(lambda: (f := reader.frame()) and f[0] > version)
    reader.close()
    assert server.handshake == [b"RFB 003.008\n", b"\x01", b"\x01"]
    assert server.messages[:3] == [0, 2, 3] and set(server.messages) == {0, 2, 3}
    assert 4 not in server.messages and 5 not in server.messages and 6 not in server.messages


def test_after_thirty_seconds_without_a_request_the_reader_closes_the_socket(
    fake_rfb, vnc_watcher, monkeypatch
):
    server = fake_rfb()
    now = [50.0]
    monkeypatch.setattr(vnc, "_clock", lambda: now[0])
    reader = vnc_watcher(server.address)
    first_frame(reader)
    assert reader.running
    now[0] += vnc.IDLE_S + 1
    wait_for(lambda: not reader.running)
    assert server.closed.wait(3)
    assert reader.frame() is None or reader.running  # the next request starts it again


def test_a_request_inside_the_idle_window_keeps_it_going(fake_rfb, vnc_watcher, monkeypatch):
    server = fake_rfb()
    now = [50.0]
    monkeypatch.setattr(vnc, "_clock", lambda: now[0])
    reader = vnc_watcher(server.address)
    first_frame(reader)
    now[0] += 20
    reader.frame()
    now[0] += 20
    time.sleep(0.3)
    assert reader.running and not server.closed.is_set()


def test_the_version_does_not_go_back_after_a_reconnect(fake_rfb, vnc_watcher, monkeypatch):
    server = fake_rfb()
    now = [50.0]
    monkeypatch.setattr(vnc, "_clock", lambda: now[0])
    reader = vnc_watcher(server.address)
    version, _ = first_frame(reader)
    now[0] += vnc.IDLE_S + 1
    wait_for(lambda: not reader.running)
    now[0] += 1
    again = wait_for(lambda: reader.frame())
    assert again[0] > version


def test_a_screen_larger_than_2048_is_refused(fake_rfb, vnc_watcher):
    reader = vnc_watcher(fake_rfb(width=2049, height=100).address)
    reader.frame()
    wait_for(lambda: reader.error)
    assert "implausible" in reader.error and reader.frame() is None


def test_a_screen_of_exactly_2048_by_2048_is_allowed_by_the_size_check(fake_rfb, vnc_watcher):
    reader = vnc_watcher(fake_rfb(width=2048, height=4).address)
    version, png = first_frame(reader)
    assert decode(png)[:2] == (2048, 4)


def test_a_server_message_to_skip_of_over_one_mebibyte_is_refused(fake_rfb, vnc_watcher):
    reader = vnc_watcher(fake_rfb(cut_text=(1 << 20) + 1).address)
    reader.frame()
    wait_for(lambda: reader.error)
    assert "too long" in reader.error


def test_a_name_of_over_one_mebibyte_is_refused(fake_rfb, vnc_watcher):
    reader = vnc_watcher(fake_rfb(name_length=(1 << 20) + 1).address)
    reader.frame()
    wait_for(lambda: reader.error)
    assert "too long" in reader.error


@pytest.mark.parametrize("address", ["10.0.0.1:5900", "example.com:5900", "x"])
def test_an_address_outside_loopback_is_refused(address):
    with pytest.raises(ToolError) as caught:
        vnc.Watcher(address)
    assert caught.value.code == "bad_arguments"


@pytest.mark.parametrize("address", ["127.0.0.1:5900", "[::1]:5900", "5900"])
def test_a_loopback_address_is_accepted(address):
    assert vnc.Watcher(address).address[1] > 0


def test_the_png_encoder_makes_a_valid_png_for_a_tiny_picture():
    rgb = bytes([255, 0, 0, 0, 255, 0])
    assert decode(vnc.png_bytes(2, 1, rgb)) == (2, 1, [rgb])
