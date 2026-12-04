---
inclusion: always
---

# Tests

Nothing here needs a VM, the Crew gateway, Docker or the network. Tests use `FakeDesk`, the fake
art98 tree in `tests/fake_art98/`, and temporary git repositories made by `tests/git_env.py`.

Check command (the repo has no `pyproject.toml` by design):

```bash
uv run --python 3.12 --no-project --with pytest python -m pytest -q
ruff check . && ruff format --check .
```

Manifest and agent check, with Crew's own validators (read-only):

```bash
~/.kiro/crew-venv/bin/python tools/check_manifest.py
```

- Name a test after the behaviour, as a sentence: `test_a_click_outside_the_screen_is_refused`.
- The contract test (`tests/test_art98_contract.py`) skips unless `ART98_DIR` names a checkout.
- git tests skip when `git` is missing, ffmpeg tests when `ffmpeg` is missing.
- Never run git by hand in this repository except read-only (`status`, `diff`, `log`).
