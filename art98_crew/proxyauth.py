"""Verify the gateway's HMAC signature and its signed principal on a backend request."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import threading
import time
from collections.abc import Mapping

SECRET_ENV = "KIROCREW_PROXY_SECRET"
HEADERS = ("X-KiroCrew-Proxy", "X-Crew-Proxy")
PRINCIPAL_HEADER = "X-KiroCrew-Principal"
OWNER = "owner-session"
KINDS = frozenset({OWNER, "app-token", "agent-tool", "none"})
NONE = "none"
SKEW_S = 60
MAX_PRINCIPAL_BYTES = 4096
DOMAIN = "kirocrew-proxy-principal-v1"
CLAIM_KEYS = frozenset({"version", "kind", "ownerId", "issuedAt", "requestId"})
MAX_SEEN = 4096


def secret() -> str:
    """Return the per-app secret the gateway put in the environment (empty when missing)."""
    return os.environ.get(SECRET_ENV, "")


def _header(headers: Mapping[str, str], name: str) -> str:
    value = headers.get(name)
    return value if isinstance(value, str) else ""


def _equal(a: str, b: str) -> bool:
    return hmac.compare_digest(
        a.encode("utf-8", "surrogatepass"), b.encode("utf-8", "surrogatepass")
    )


def verify_gateway(
    headers: Mapping[str, str],
    method: str,
    raw_target: str,
    body: bytes,
    now: float | None = None,
) -> bool:
    """Return True when the request carries a fresh, valid gateway signature.

    The value is `<ts>:<hex>` over `<ts>:<method>:<target>:<sha256(body)>`, within 60 s. A missing
    secret refuses everything.
    """
    key = secret()
    if not key:
        return False
    value = _header(headers, HEADERS[0]) or _header(headers, HEADERS[1])
    stamp, _, signature = value.partition(":")
    if not (stamp.isascii() and stamp.isdigit()) or len(stamp) > 12 or not signature:
        return False
    clock = time.time() if now is None else now
    if abs(clock - int(stamp)) > SKEW_S:
        return False
    digest = hashlib.sha256(body or b"").hexdigest()
    message = f"{stamp}:{method}:{raw_target}:{digest}"
    expected = hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()
    return _equal(expected, signature)


class _Seen:
    """Request ids accepted once each, kept until their window closes (one per process)."""

    def __init__(self) -> None:
        self._ids: dict[str, float] = {}
        self._lock = threading.Lock()

    def accept(self, request_id: str, expires: float, now: float) -> bool:
        with self._lock:
            for key in [k for k, until in self._ids.items() if until < now]:
                del self._ids[key]
            if request_id in self._ids or len(self._ids) >= MAX_SEEN:
                return False
            self._ids[request_id] = expires
            return True


_seen = _Seen()


def _claim(encoded: str) -> dict | None:
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        claim = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (ValueError, UnicodeError):
        return None
    if not isinstance(claim, dict) or set(claim) != CLAIM_KEYS or claim["version"] != 1:
        return None
    kind, owner, issued, rid = (claim[k] for k in ("kind", "ownerId", "issuedAt", "requestId"))
    if not isinstance(kind, str) or kind not in KINDS:
        return None
    if isinstance(issued, bool) or not isinstance(issued, int):
        return None
    if not isinstance(owner, str) or len(owner) > 256 or (kind == OWNER) != bool(owner):
        return None
    if not isinstance(rid, str) or len(rid) != 32 or set(rid) - set("0123456789abcdef"):
        return None
    return claim


def principal(
    headers: Mapping[str, str],
    method: str,
    raw_target: str,
    body: bytes,
    now: float | None = None,
) -> str:
    """Return the caller's kind from the signed principal header, or `none` for any problem.

    The claim is valid for 60 s and its request id is accepted once, so call this once per request.
    """
    key = secret()
    value = _header(headers, PRINCIPAL_HEADER)
    if (
        not key
        or "." not in value
        or len(value.encode("utf-8", "surrogatepass")) > MAX_PRINCIPAL_BYTES
    ):
        return NONE
    encoded, _, signature = value.rpartition(".")
    claim = _claim(encoded) if encoded and signature else None
    if claim is None:
        return NONE
    clock = time.time() if now is None else now
    issued = claim["issuedAt"]
    if not clock - SKEW_S <= issued <= clock + SKEW_S:
        return NONE
    message = "\n".join(
        (DOMAIN, str(issued), method, raw_target, hashlib.sha256(body or b"").hexdigest(), encoded)
    )
    expected = hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()
    if not _equal(expected, signature):
        return NONE
    if not _seen.accept(claim["requestId"], issued + SKEW_S, clock):
        return NONE
    return claim["kind"]
