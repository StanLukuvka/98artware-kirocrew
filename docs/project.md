# About the project

## Status

The app is version 0.1.0.

| Part | State |
| --- | --- |
| The tools, the Scene director, the skills, the scenes folder, renders filed by version | Built |
| The page and its side-panel tab, takes, Compare, the Studio bot | Built |
| Rendering on a 98artware-server | Built; not tried against a real server |
| The "Talk to the Scene director" row in the Command Bar, and the page button that opens that chat | Built; not tried in a running Crew |
| The Request desk | Built; not tried in a running Crew or on Slack |
| A nightly job, more Command Bar rows, a session chip | Not built |
| A chat inside the page | Not built |

## The art98 family

`art98` is the library and the command. `98artware` is the name its repositories share, and
Artware98 is this app.

| Repository | What it is |
| --- | --- |
| [98artware](https://github.com/StanLukuvka/98artware) | art98 itself: the library, the `art98` command, the VM and the scene docs. Start here. |
| [98artware-server](https://github.com/StanLukuvka/98artware-server) | A render server. Whoever hosts it runs the VM; everyone else sends a scene file over HTTP and gets an MP4 back, with no VM of their own. |
| **98artware-kirocrew** (this one) | Artware98, a Kiro Crew app. Agents see and drive the desktop, keep scenes in git and render them. |
| [98artware-hermes](https://github.com/StanLukuvka/98artware-hermes) | A plugin for the Hermes agent: tools to drive the desktop and render scenes, a dashboard tab with a live view, and a scene-writing skill. |
| [98artware-claude](https://github.com/StanLukuvka/98artware-claude) | A plugin for Claude Code with the same tools as the Hermes plugin. |

The app uses the art98 in your checkout, so keep it at 0.3.0 or newer. The two plugins need an
older art98 commit, so they cannot share a checkout with this app; keep a second clone for them.
After a `git pull` in your checkout, the app sees the new code at the next chat session.

## Installing from a local folder

Install from a clean export, not from your working tree: a local install copies every file in the
folder, tracked or not, such as editor files and work notes.

```bash
git -C /path/to/98artware-kirocrew archive HEAD --prefix=art98/ | tar -x -C /tmp
```

```bash
kirocrew app install /tmp/art98
```

```bash
kirocrew app enable art98
```

Trust the app first, as in the [README's step 2](../README.md#quick-start).

## Development

Nothing here needs a VM, the Crew gateway, Docker or the network. The repository has no
`pyproject.toml` by design, so the tests run through `uv` without a project:

```bash
uv run --python 3.12 --no-project --with pytest python -m pytest -q
```

```bash
ruff check . && ruff format --check .
```

```bash
node --test ui/test/*.test.mjs
```

The tests are in one folder per area under `tests/`, and each folder is a pytest marker
(`scenes`, `render`, `desk`, `backend`, `tools`, `bots_agents`, `docs_repo`, `settings`), so one
group runs alone:

```bash
uv run --python 3.12 --no-project --with pytest python -m pytest -m scenes
```
