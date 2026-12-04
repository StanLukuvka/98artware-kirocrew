---
inclusion: always
---

# Product

Artware98 is a Crew app. It lets a Crew agent see and drive a real Windows 98 SE desktop
through art98 (a separate project, a checkout the owner names in the `art98_dir` setting), and turns
what the agent does into scene scripts kept in a git repository and into videos.

Who it is for: the owner of the machine, who runs the VM and the Crew gateway. Other people only
reach the app through bots in later sprints.

## Scope rules

- The app never starts, stops or prepares the VM. It never runs `art98 up`, `art98 setup`,
  `art98 vm start` or `art98 vm stop`, never runs `docker`, and never opens `work/`.
- art98 is imported in one module (`art98_crew/art98_api.py`) and never copied or vendored.
- Standard library only in `art98_crew/`. `pytest` and `ruff` are dev tools, run with `uv`.
- Scenes live in a git repository the app made or the owner named. The app never resets, rebases,
  force-pushes or rewrites history, and never touches a repository it did not create.
- Pushing is the owner's click (a later sprint). No tool pushes.
- A render runs agent-written Python on the owner's PC, so it is gated by `allow_render`, the
  owner's approval of the exact script, and a clean, committed tree.

## Never

- Put a token, a product key or a path under `work/` in a file, a test or a log line.
- Add AI attribution anywhere. Write "Kiro" and "Windows 98" as plain text.
- Add a root `pyproject.toml`, `setup.py`, `requirements.txt`, `package.json` or a top-level `data/`.
- Commit to or push this repository from an agent run. The owner commits.
