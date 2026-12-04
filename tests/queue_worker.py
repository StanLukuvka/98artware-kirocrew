"""A test helper process: enqueue, take a turn, log start and end to a file, then leave."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from art98_crew import queue  # noqa: E402
from art98_crew.config import Config  # noqa: E402


def main(label: str, hold: float, log: str) -> int:
    queue.POLL_S = 0.05
    ticket = queue.enqueue("render", queue.PRIORITY_OWNER, "owner", label, Config())
    with open(log, "a") as handle:
        handle.write(f"{label} queued\n")
    with queue.turn(ticket):
        with open(log, "a") as handle:
            handle.write(f"{label} start\n")
        time.sleep(hold)
        with open(log, "a") as handle:
            handle.write(f"{label} end\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], float(sys.argv[2]), sys.argv[3]))
