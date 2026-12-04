"""Signing as Crew's reverse proxy does it (standard library only, so Crew's Python runs it)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

SECRET = "test-proxy-secret-0123456789"
OWNER = "owner-session"


def sign(method: str, target: str, body: bytes, secret: str = SECRET, ts: int | None = None) -> str:
    """Return the `X-KiroCrew-Proxy` value for a request."""
    stamp = str(int(time.time()) if ts is None else ts)
    message = f"{stamp}:{method}:{target}:{hashlib.sha256(body).hexdigest()}"
    return f"{stamp}:{hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()}"


def principal_value(
    kind: str,
    method: str,
    target: str,
    body: bytes,
    secret: str = SECRET,
    issued: int | None = None,
    request_id: str | None = None,
) -> str:
    """Return the `X-KiroCrew-Principal` value for a request."""
    issued = int(time.time()) if issued is None else issued
    claim = {
        "version": 1,
        "kind": kind,
        "ownerId": "owner-1" if kind == OWNER else "",
        "issuedAt": issued,
        "requestId": request_id or secrets.token_hex(16),
    }
    raw = json.dumps(claim, sort_keys=True, separators=(",", ":")).encode()
    encoded = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    message = "\n".join(
        ("kirocrew-proxy-principal-v1", str(issued), method, target,
         hashlib.sha256(body).hexdigest(), encoded)
    )  # fmt: skip
    return f"{encoded}.{hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()}"
