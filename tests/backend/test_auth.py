"""The backend refuses what the gateway did not sign, and tells the owner from anyone else."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.signing import OWNER, SECRET, principal_value, sign

ROOT = Path(__file__).resolve().parents[2]


CREW_PYTHON = Path.home() / ".kiro/crew-venv/bin/python"


def test_health_needs_no_signature(served):
    reply = served.gateway.get("/health", signed=False, principal=None)
    assert reply.status == 200 and reply.json() == {"ok": True, "status": "ok", "app": "art98"}


def test_a_missing_signature_is_refused_with_401(served):
    reply = served.gateway.get("/status", signed=False)
    assert reply.status == 401 and reply.json()["code"] == "unauthorized"


def test_a_stale_signature_of_61_seconds_is_refused(served):
    assert served.gateway.get("/status", ts=int(time.time()) - 61).status == 401
    assert served.gateway.get("/status", ts=int(time.time()) - 30).status == 200


def test_a_signature_made_for_another_body_is_refused(served):
    forged = {"X-KiroCrew-Proxy": sign("PUT", "/api/settings", b'{"allow_render": false}')}
    reply = served.gateway.put(
        "/settings", {"allow_render": True}, signed=False, headers=forged, principal=None
    )
    assert reply.status == 401


def test_a_signature_made_for_another_target_is_refused(served):
    forged = {"X-KiroCrew-Proxy": sign("GET", "/api/projects", b"")}
    assert served.gateway.get("/status", signed=False, headers=forged).status == 401


def test_a_signature_made_for_another_method_is_refused(served):
    forged = {"X-KiroCrew-Proxy": sign("POST", "/api/status", b"")}
    assert served.gateway.get("/status", signed=False, headers=forged).status == 401


def test_a_signature_made_with_another_secret_is_refused(served):
    assert served.gateway.get("/status", secret="not-the-secret").status == 401


def test_the_signature_must_cover_the_query_string_as_received(served):
    forged = {"X-KiroCrew-Proxy": sign("GET", "/api/scenes", b"")}
    assert (
        served.gateway.get("/scenes?project=p-00000000", signed=False, headers=forged).status == 401
    )


def test_without_a_secret_in_the_environment_every_route_is_refused(served, monkeypatch):
    monkeypatch.delenv("KIROCREW_PROXY_SECRET")
    assert served.gateway.get("/status").status == 401
    assert served.gateway.get("/projects").status == 401
    assert served.gateway.get("/health", signed=False, principal=None).status == 200


def test_the_x_crew_proxy_header_name_is_accepted_too(served):
    reply = served.gateway.get("/status", proxy_header="X-Crew-Proxy")
    assert reply.status == 200


def test_a_garbage_signature_with_non_ascii_text_is_a_401_not_a_crash(served):
    reply = served.gateway.get("/status", signed=False, headers={"X-KiroCrew-Proxy": "12:é"})
    assert reply.status == 401


def test_the_owner_session_is_reported_as_the_owner_and_nobody_else(served):
    kinds = {OWNER: True, "agent-tool": False, "app-token": False, "none": False}
    for kind, expected in kinds.items():
        reply = served.gateway.get("/status", principal=kind)
        assert reply.status == 200 and reply.json()["owner"] is expected, kind
    assert served.gateway.get("/api/status", principal=None).json()["owner"] is False


def test_a_forged_principal_is_not_the_owner(served):
    good = principal_value(OWNER, "GET", "/api/status", b"")
    forged = good[:-4] + ("0000" if not good.endswith("0000") else "1111")
    reply = served.gateway.get(
        "/api/status", principal=None, headers={"X-KiroCrew-Principal": forged}
    )
    assert reply.json()["owner"] is False


def test_a_principal_signed_for_another_request_is_not_the_owner(served):
    other = principal_value(OWNER, "GET", "/api/projects", b"")
    reply = served.gateway.get(
        "/api/status", principal=None, headers={"X-KiroCrew-Principal": other}
    )
    assert reply.json()["owner"] is False


def test_a_principal_with_the_wrong_secret_is_not_the_owner(served):
    other = principal_value(OWNER, "GET", "/api/status", b"", secret="another-secret")
    reply = served.gateway.get(
        "/api/status", principal=None, headers={"X-KiroCrew-Principal": other}
    )
    assert reply.json()["owner"] is False


def test_an_old_principal_is_not_the_owner(served):
    old = principal_value(OWNER, "GET", "/api/status", b"", issued=int(time.time()) - 120)
    reply = served.gateway.get("/api/status", principal=None, headers={"X-KiroCrew-Principal": old})
    assert reply.json()["owner"] is False


def test_a_replayed_principal_is_accepted_once(served):
    value = principal_value(OWNER, "GET", "/api/status", b"", request_id="a" * 32)
    headers = {"X-KiroCrew-Principal": value}
    first = served.gateway.get("/status", principal=None, headers=headers)
    second = served.gateway.get("/status", principal=None, headers=headers)
    assert first.json()["owner"] is True and second.json()["owner"] is False


def test_a_principal_claim_with_extra_keys_is_refused(served):
    import base64
    import hashlib
    import hmac
    import json

    claim = {"version": 1, "kind": OWNER, "ownerId": "o", "issuedAt": int(time.time()),
             "requestId": "b" * 32, "extra": 1}  # fmt: skip
    encoded = base64.urlsafe_b64encode(json.dumps(claim, sort_keys=True).encode()).decode()
    encoded = encoded.rstrip("=")
    message = "\n".join(
        ("kirocrew-proxy-principal-v1", str(claim["issuedAt"]), "GET", "/status",
         hashlib.sha256(b"").hexdigest(), encoded)
    )  # fmt: skip
    value = f"{encoded}.{hmac.new(SECRET.encode(), message.encode(), hashlib.sha256).hexdigest()}"
    reply = served.gateway.get("/status", principal=None, headers={"X-KiroCrew-Principal": value})
    assert reply.json()["owner"] is False


@pytest.mark.skipif(not CREW_PYTHON.exists(), reason="Crew's Python is not installed here")
def test_the_signatures_agree_with_crews_own_functions_for_twenty_random_inputs():
    script = r"""
import random, string, sys, time
from kiro_crew.apps import proxy_auth as theirs
from art98_crew import proxyauth as ours
from tests.signing import SECRET, sign, principal_value
import os
os.environ["KIROCREW_PROXY_SECRET"] = SECRET
rng = random.Random(7)
def junk(n):
    return "".join(rng.choice(string.ascii_letters + "/?=&%.-_ ") for _ in range(n))
for i in range(20):
    method = rng.choice(["GET", "POST", "PUT"])
    target = "/" + junk(rng.randint(1, 30))
    body = bytes(rng.randrange(256) for _ in range(rng.randint(0, 50)))
    mine = sign(method, target, body)
    assert theirs.verify_proxy_request(mine, method=method, target=target, body=body, secret=SECRET)
    headers = {"X-KiroCrew-Proxy": mine}
    assert ours.verify_gateway(headers, method, target, body)
    bad = sign(method, target + "x", body)
    assert not ours.verify_gateway({"X-KiroCrew-Proxy": bad}, method, target, body)
    kind = rng.choice(["owner-session", "agent-tool", "app-token", "none"])
    owner_id = "owner-1" if kind == "owner-session" else ""
    value = theirs.sign_proxy_principal_claim(kind=kind, owner_id=owner_id, method=method,
                                              target=target, body=body, secret=SECRET)
    assert ours.principal({"X-KiroCrew-Principal": value}, method, target, body) == kind
    mine_p = principal_value(kind, method, target, body)
    cache = theirs.ProxyPrincipalReplayCache()
    claim = theirs.verify_proxy_principal_claim(mine_p, method=method, target=target, body=body,
                                                replay_cache=cache, secret=SECRET)
    assert claim is not None and claim.kind == kind
print("agree")
"""
    done = subprocess.run(
        [str(CREW_PYTHON), "-B", "-c", script],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    assert done.stdout.strip() == "agree", done.stdout + done.stderr


def test_a_backend_process_serves_health_and_stops_on_sigterm(tmp_path):
    import http.client
    import signal

    env = {**os.environ, "PORT": "0", "ART98_APP_DATA": str(tmp_path / "data"),
           "KIROCREW_PROXY_SECRET": SECRET}  # fmt: skip
    child = subprocess.Popen(
        [sys.executable, "-B", str(ROOT / "backend" / "server.py")],
        env=env,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        line = child.stderr.readline()
        port = int(line.rsplit(":", 1)[1])
        assert "127.0.0.1" in line
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        connection.request("GET", "/health")
        assert connection.getresponse().status == 200
        child.send_signal(signal.SIGTERM)
        assert child.wait(timeout=10) == 0
    finally:
        if child.poll() is None:
            child.kill()
        child.stderr.close()


def test_a_backend_process_without_a_port_exits_with_2(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "PORT"}
    done = subprocess.run(
        [sys.executable, "-B", str(ROOT / "backend" / "server.py")],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 2 and "PORT" in done.stderr
