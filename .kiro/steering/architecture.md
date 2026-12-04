---
inclusion: always
---

# Architecture rules

- Only `art98_crew/art98_api.py` imports art98. Everything else calls its functions.
- Only `art98_crew/gitcmd.py` starts git, through an allowlist with no destructive command.
- Attach to the VM in a `with` block, one attach per action, never between two calls.
- Gates (`allow_render`, `allow_win32`, approval) live in `art98_crew/gates.py`.
- No root build files and no `data/` folder: Crew owns `<app>/data/` and runs a build step on
  `pyproject.toml`, `setup.py`, `requirements.txt` or `package.json`.
- Never read, write, commit to or switch branches in a repository the app did not create and the
  owner did not name in `scenes_repo`.
- Every module starts with `from __future__ import annotations` and a one-line docstring.
  Python 3.11 floor.
- Every tool result is `{"ok": true, ...}` or `{"ok": false, "error": ..., "code": ...}`. A handler
  never raises into the protocol loop.
