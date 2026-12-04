"""A fake `art98.cli render`: its behaviour comes from the first comment line of the scene."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00"
    b"\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="art98")
    commands = parser.add_subparsers(dest="command", required=True)
    render = commands.add_parser("render")
    render.add_argument("file", type=Path)
    render.add_argument("scene", nargs="?")
    render.add_argument("-o", "--output", type=Path)
    render.add_argument("--gif", type=Path)
    render.add_argument("--gif-fps", type=int)
    render.add_argument("--gif-colors", type=int)
    render.add_argument("--gif-scale", type=float)
    render.add_argument("--section")
    render.add_argument("--wait", type=float, default=0.0)
    return parser


def _class_name(source: str, wanted: str | None) -> str:
    if wanted:
        return wanted
    match = re.search(r"^class\s+(\w+)\(", source, re.M)
    return match.group(1) if match else "Scene"


def _write(args: argparse.Namespace) -> None:
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(b"fake mp4")
    if args.gif:
        args.gif.write_bytes(GIF)
    args.output.with_name(args.output.name + ".argv").write_text(json.dumps(sys.argv[1:]))
    print(f"Wrote {args.output}" + (f" and {args.gif}" if args.gif else ""))


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    source = args.file.read_text()
    mode = source.splitlines()[0].lstrip("# ").strip() if source else "ok"
    here = args.file.parent
    if mode == "fail":
        print("error: boom (x.py:3, in construct)", file=sys.stderr)
        return 1
    if mode == "busy":
        print("error: the VM is busy: another render holds it", file=sys.stderr)
        return 1
    if mode == "notrunning":
        print("error: the VM is not running (nothing answers on x); run `art98 vm start`")
        return 1
    if mode == "stale":
        print(
            "error: section 'a' starts from a capture made before the scene changed",
            file=sys.stderr,
        )
        return 1
    if mode == "nofile":
        print("Wrote nothing")
        return 0
    if mode == "sleep":
        grandchild = subprocess.Popen(["sleep", "60"])
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.with_name(args.output.name + ".pids").write_text(
            f"{os.getpid()} {grandchild.pid}"
        )
        time.sleep(60)
        return 0
    if mode == "slow":
        time.sleep(1.5)
    if args.section:
        capture = here / f"{args.file.stem}.{_class_name(source, args.scene)}.sections"
        if not capture.is_dir():
            print(
                f"error: no capture for section {args.section!r}; render the whole scene first",
                file=sys.stderr,
            )
            return 1
    if mode == "env":
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.with_name(args.output.name + ".env").write_text(
            json.dumps({"env": dict(os.environ), "cwd": os.getcwd()})
        )
    if mode == "commit":
        extra = here / "child_made.py"
        extra.write_text("X = 1\n")
        git = ["git", "-c", "user.name=child", "-c", "user.email=child@example.test"]
        subprocess.run(
            [*git, "-C", str(here), "add", "--", extra.name], check=True, capture_output=True
        )
        subprocess.run(
            [*git, "-C", str(here), "commit", "-q", "-m", "child commit", "--", extra.name],
            check=True,
            capture_output=True,
        )
    if mode == "sections" and not args.section:
        capture = here / f"{args.file.stem}.{_class_name(source, args.scene)}.sections"
        capture.mkdir(exist_ok=True)
        (capture / "00.state.json").write_text("{}")
    _write(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
