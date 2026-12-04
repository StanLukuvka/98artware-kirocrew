"""Launcher for the dashboard backend: binds loopback on $PORT and serves until SIGTERM."""

from __future__ import annotations

import os
import signal
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def port_from(environ: dict[str, str]) -> int | None:
    """Return the port in `PORT` (0 to 65535), or None when it is missing or not a number."""
    raw = environ.get("PORT", "")
    return int(raw) if raw.isdigit() and int(raw) <= 65535 else None


def main(environ: dict[str, str] | None = None) -> int:
    """Serve the backend on 127.0.0.1; return 2 when PORT is not usable."""
    environ = dict(os.environ if environ is None else environ)
    port = port_from(environ)
    if port is None:
        print("PORT must be a port number", file=sys.stderr)
        return 2
    from art98_crew import config, http_server, repo, routes

    try:
        moved = config.migrate()
    except Exception as error:  # noqa: BLE001 - a settings problem must not stop the backend
        print(f"settings migration skipped ({type(error).__name__})", file=sys.stderr)
    else:
        if moved:
            print("moved to secrets.json: " + ", ".join(moved), file=sys.stderr)
    note = config.removed_desk_note()
    if note:
        print(note, file=sys.stderr)
    try:
        ignored = config.migrate_removed()
    except Exception as error:  # noqa: BLE001 - a settings problem must not stop the backend
        print(f"old settings check skipped ({type(error).__name__})", file=sys.stderr)
    else:
        if ignored:
            print(ignored, file=sys.stderr)
    try:
        repo.ensure_project(create=True)  # the one scenes repository; imports the old ones once
    except Exception as error:  # noqa: BLE001 - a repository problem must not stop the backend
        print(f"scenes repository check skipped ({type(error).__name__})", file=sys.stderr)
    backend = routes.Backend()
    server = http_server.make_server(backend.router, port, backend.redact)
    print(f"art98 backend on 127.0.0.1:{server.server_address[1]}", file=sys.stderr, flush=True)

    def stop(signum: int, frame: object) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        server.serve_forever()
    finally:
        backend.live.close()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
