# Requirements: Artware98

Written 2026-12-02 and revised the same day with the owner's round 2 direction: scene scripts
live in a git repository, and the app ships two bots (a Studio bot and a Request desk). Kiro
implements this spec on Thursday 2026-12-03. The deadline is Friday 2026-12-04, 2:00 PM Pacific.

## Introduction

art98 plays scripted animations on a real Windows 98 SE desktop that runs in a virtual machine
(VM). The VM is a long-lived service that `art98 vm start` brings up; a client attaches to it,
does its work, and releases it. This app, "Artware98", is a Kiro Crew app that lets a
Crew agent attach to that VM, look at the desktop and drive it, and turn what it did into art98
scene scripts and videos. It also gives the owner a dashboard page and a chat side-panel tab
with a live view of the VM.

It is the Crew version of the owner's art98 plugin for the Hermes agent
(github.com/StanLukuvka/98artware-hermes). The plugin is the inspiration. This app follows its
ideas, not its code layout, and it targets the current art98 (branch `dev`, release 0.2.0
next), not the old copy the plugin vendors.

The repository is github.com/StanLukuvka/98artware-kirocrew. It is public, MIT-licensed and
starts empty. The app is built there from scratch. Nothing from the Hermes plugin or from art98
is copied into it.

### What the app contributes to Crew

| Contribution | What it is |
| --- | --- |
| Scenes repo | A git repository where scene scripts are written, saved and rendered from. Each saved revision is a commit, takes are branches, and every render is recorded against its commit |
| MCP server `desk` | Tools the agent calls: status, screenshot, click, type, key, windows, open, revert, an action log, scene files in the repo, branches and takes, diffs, render, combine, media listing, help and a daily prompt |
| MCP server `requests` | A second, smaller server for the Request desk: only fixed templates, a queue, and help. It has no scene-writing, no render and no desktop tool |
| Agents | `art98-director` (the "scene director" for the owner's chats), `art98-studio-worker` (the kit the Studio bot's workers take) and `art98-desk` (the kit the Request desk's workers take) |
| Skills | `art98-desktop` (drive the desktop), `art98-scenes` (write a scene and use the repo), `art98-studio` (takes and check-ins), `art98-setup` (set art98 up) |
| Bots | Two importable bot files, `bots/art98-studio.kirobot` (Studio bot) and `bots/art98-desk.kirobot` (Request desk), plus an optional third (regression keeper) |
| Backend | A small loopback HTTP server behind Crew's reverse proxy: live frames, videos, history by commit, diffs and owner-only actions |
| Dashboard page | `/art98`: status, live view, scenes, takes, recordings, history by commit, settings |
| Side-panel tab | The live view beside a chat |
| Session control | A composer chip showing the VM state, with Revert |
| Command Bar rows | Two rows that open a chat seeded with a prompt |
| Cron job | "Haunted desktop of the day", shipped paused |

### Scope rules that come from art98

These hold for the whole spec. They are art98's own rules (`AGENTS.md`, `docs/design/decisions.md`
sections 6, 10 and 16), and the app must not work against them.

- Only base Windows 98 SE programs. No installers, no add-on programs, no plugin system.
- Audio is out of scope. The app does not record, render or play sound.
- Resolutions are art98's four fixed modes: 640x480, 800x600, 1024x768 and 1280x1024.
- The VM is a service. The app attaches to it and releases it. It never starts it, stops it or
  prepares its image.
- The VM token is the one real secret. The Windows product key and `work/` are never touched.
- The app never resets, force-pushes or rewrites history in a git repository, and never pushes
  unless the owner clicks (Requirement 18).
- People other than the owner never cause agent-written Python to run. They fill fixed,
  app-owned templates with their text as data (Requirement 22).

## Glossary

- **Checkout**: the art98 git checkout on this machine. The owner points the app at it with the
  `art98_dir` setting. The app uses its current code and carries no copy.
- **Guest**: the Windows 98 SE desktop inside the VM. Coordinates are guest pixels, origin top
  left, y down.
- **VM service**: the container `art98 vm start` runs. It holds one client at a time (the
  control connection is the lock) and pauses the VM between clients.
- **Attach / release**: take the VM's lock through `art98.attach()` and give it back. A release
  must happen on every path out of an attach.
- **Desk**: the one seam between the app and art98. It has a real implementation (`Art98Desk`)
  and a fake (`FakeDesk`) that lives under `tests/` and is never shipped.
- **Scenes repo**: the git repository scene scripts are written, saved and rendered from
  (Requirement 18). It holds `scenes/`, `states/` and `assets/`. Videos never enter it.
- **Project**: one registered scenes repo, with an id the app derives from its path.
- **Worktree**: a git working tree of a project. The project's own folder is its **main
  checkout**. Crew gives each Bot its own **linked worktree** of a repository on a branch of its
  own (`crew/<bot>/<repo>`).
- **Take**: an alternative version of a scene, kept on its own branch (`take/<name>`).
- **Scene file**: an art98 Python script in the repo's `scenes/` folder. A scene has
  **sections** (`Scene.section(name, method)`), which `art98 render --section NAME` can play
  alone. A module that scenes import (a helper) is a `.py` file in the same folder.
- **Section capture**: the `<stem>.<Scene>.sections/` folder art98 writes beside a scene on a
  full render so `--section` can start from it. It is ignored by git.
- **Recording**: an `.mp4` or `.gif` in the data folder's `recordings/`, filed under the commit
  it was rendered from. A **recording ref** names one (`<sha12>/<file>`).
- **Bot**: a Kiro Crew bot (the product also calls it a Crewmate): a persistent agent with a
  goal, a conductor chat and worker sessions. **Conductor**: the bot's own chat. **Worker**: a
  session the conductor opens to do one task.
- **Studio bot** and **Request desk**: the two bots this app ships as `.kirobot` files.
- **Template**: a fixed, app-owned scene script the Request desk fills with text from a request.
  **Request**, **ticket**: one filled template waiting for or holding the VM, and its id.
- **VM queue**: the app's first-come queue for renders, which share the one VM.
- **Owner**: the person at the Crew dashboard. Crew tells a backend who is calling through a
  signed principal claim (`owner-session`, `agent-tool`, `app-token` or `none`).
- **Gate**: a setting or approval that must allow an action before the app does it.
  `allow_render`, `allow_win32` and the render approval are gates.
- **Data folder**: `<Crew home>/apps/art98/data/`, which Crew creates and keeps across updates.
  It holds settings, recordings, screenshots, history and the app's bookkeeping, not scene
  scripts.

## Requirements

### Requirement 1: The app installs from git and from a local path

**User story:** As the owner, I want to install the app with one `kirocrew app install` command,
from the GitHub URL or from a folder, so that I can try it without building anything.

#### Acceptance criteria

1. THE APP SHALL have an `app.json` at the repository root that passes Crew's own manifest
   validation (`AppManifest.validate()` returns no errors) and names only files that exist.
2. THE APP SHALL need no build step and no network at install or enable time: no `package.json`,
   `pyproject.toml`, `setup.py` or `requirements.txt` at the repository root, and no
   `setup.onInstall` hook. (Crew's registry build step runs `npm install` or `pip install .` on
   any of those files.)
3. THE APP SHALL NOT ship a top-level `data/` folder, because Crew owns `<app>/data/`.
4. WHEN `kirocrew app install https://github.com/StanLukuvka/98artware-kirocrew.git` runs, THE
   APP SHALL install and start disabled, like any app. `kirocrew app enable art98` then
   registers its agent, skills, MCP server, backend, UI and cron.
5. WHEN `kirocrew app install <folder>` runs on a clean checkout of the repository, THE APP SHALL
   install the same way. THE README SHALL say that a local install copies untracked files too
   (including `.lad/`), and show an install from `git archive` output.
6. THE REPOSITORY SHALL contain an MIT `LICENSE`, a `.gitignore` that keeps `.lad/` out, a
   `README.md` with both install routes, and its own `.kiro/` folder (steering, and a hook that
   runs the tests and lint when the agent stops).
7. THE APP SHALL set `minKiroCrewVersion` to `0.14.0`, `platform.os` to `["linux"]`, and list
   `ffmpeg`, `ffprobe` and `uv` under `dependencies.optionalCommands` (reported, never blocking).
8. NO file, commit message or document in the repository SHALL carry an AI attribution line.
   "Kiro" and "Windows 98" appear as plain text, with no logos. The same holds for every commit
   the app itself makes in a scenes repo (Requirement 18.4).
9. THE REPOSITORY SHALL contain the two bot files `bots/art98-studio.kirobot` and
   `bots/art98-desk.kirobot`, each built by `tools/build_bots.py` from a folder of plain files
   under `bots/`. A test SHALL rebuild each file and fail when the committed bytes differ, and,
   when `kiro_crew` is importable, SHALL read each one with Crew's own bundle reader and import
   check (Requirement 21.2).

### Requirement 2: The app finds art98 from a setting and uses its current code

**User story:** As the owner, I want the app to use the art98 checkout I already have, so that
it never runs an old vendored copy.

#### Acceptance criteria

1. THE APP SHALL contain no copy of art98. A repository test SHALL fail if a file named
   `art98/__init__.py` or a `vendor/` folder appears.
2. THE APP SHALL read the checkout path from the `art98_dir` setting. WHEN the setting is empty,
   or the folder has no `core/art98/__init__.py`, every VM tool SHALL answer `not_configured`
   with one sentence that says which setting to set and how (`kirocrew app config art98 set
   art98_dir /path/to/98artware`). No other tool is affected.
3. THE APP SHALL import art98 from `<art98_dir>/core` under the Python that Crew starts (3.12 on
   this machine), and SHALL refuse with `python_too_old` when the running Python is older than
   the `requires-python` that the checkout's `pyproject.toml` states (3.11 today).
4. WHEN another module named `art98` is already loaded from a different folder, THE APP SHALL
   refuse with `art98_conflict` and name both paths.
5. THE APP SHALL import art98 in exactly one module (`art98_crew/art98_api.py`). Every other
   module reaches art98 through that module's functions.
6. THE APP SHALL NOT write bytecode into the checkout: `sys.dont_write_bytecode` is set in its
   own processes and `PYTHONDONTWRITEBYTECODE=1` in the render child.
7. THE APP SHALL report the checkout's version and short commit (read from `pyproject.toml` and
   `git rev-parse --short HEAD`, 5 s limit, failure is shown as unknown) in `art98_status` and on
   the dashboard.
8. WHEN `client_dir` is set, THE APP SHALL read `art98.toml` from that folder instead of the
   checkout. This is how a Crew that runs in a container reaches a VM on the host over TCP.
9. A contract test, skipped unless `ART98_DIR` names a checkout, SHALL import the real art98 and
   assert that every name the adapter uses exists with a signature the adapter accepts.

### Requirement 3: The VM is attached briefly, released on every path, and never managed

**User story:** As the owner, I want the VM free for my own `art98 render` between the agent's
actions, and I want the app never to start, stop or prepare it.

#### Acceptance criteria

1. EVERY use of the VM SHALL happen inside one `with attach(...)` block (or the `Art98Desk`
   context manager that wraps it), so the lock is released when the block ends, whether it ends
   normally, by an exception, by a timeout, by `KeyboardInterrupt` or by SIGTERM.
2. A test with a fake `attach` SHALL assert that enter and exit counts match after each of: a
   successful action, a guest error, a `Busy` on attach, an exception in the middle of a typed
   string, a timeout, and a signal-raised `SystemExit`.
3. WHEN the VM is held by another client, THE APP SHALL wait up to 5 s for an agent action and
   10 s for a revert (art98's `wait=`), then answer `busy` with who holds it when the app knows
   (a render of its own, or "another client"). The dashboard's live view SHALL not wait: it
   answers busy at once.
4. THE APP SHALL NOT run `art98 up`, `art98 setup`, `art98 vm start` or `art98 vm stop`, and SHALL
   NOT run `docker` or `docker compose` itself. (art98's own `status()` call runs `docker
   compose ps` to find the VNC port; the app treats a failure there as "VNC unknown".)
5. THE APP SHALL NOT read, list, write or open anything under the checkout's `work/` folder or
   the folder named by `[vm] work`. A test SHALL run the app's code paths with a tracer on file
   access and assert no path under a fake `work/` is touched.
6. WHEN the VM is not running, THE APP SHALL answer `not_running` with art98's own message (which
   says `run art98 vm start`) and SHALL NOT try to start it.
7. WHEN the app is disabled or uninstalled, THE VM SHALL be left exactly as it was. No hook
   stops anything.
8. THE APP SHALL keep at most one attach open per process at a time, and SHALL NOT keep a session
   between two tool calls.

### Requirement 4: Settings, the VM token and the gates

**User story:** As the owner, I want settings in one place, the token kept out of the model's
sight, and the dangerous parts off until I turn them on.

#### Acceptance criteria

1. THE APP SHALL keep its settings in the data folder: `config.json` for plain values (the
   file Crew's `kirocrew app config art98 get|set` reads and writes) and `secrets.json`, mode
   0600, for the secret ones (Requirement 24). The Settings tab edits both. The keys and
   defaults are in design.md "Settings".
2. WHEN a setting is missing or has a wrong type or range, THE APP SHALL use the default for it
   and list the problem in `art98_status` (`problems`). It SHALL NOT crash.
3. THE APP SHALL take the VM token from the `vm_token` setting (kept in `secrets.json`) and hand
   it to art98 as
   `Settings.token` (in process) or `ART98_TOKEN` (in the render child). WHEN `vm_token` is empty
   and the art98 settings name no `[vm] token_file`, THE APP SHALL answer `no_token` and SHALL NOT
   attach, because art98's fallback would read `work/vm.token` (Requirement 3.5).
4. THE TOKEN SHALL NOT appear in any tool result, log line, error message, history entry or
   backend response. A test SHALL feed a known token through every error path and assert it is
   absent from the output. The backend's settings route SHALL return `"vm_token": {"set": true}`
   and never the value.
5. `allow_win32` SHALL default to `false`. WHILE it is false, `art98_win32` SHALL answer
   `disabled` and make no guest call.
6. `allow_render` SHALL default to `false`. WHILE it is false and `render_target` is `local`,
   `art98_render`, the dashboard's Render button and the cron job SHALL all refuse with
   `disabled` and make no guest call and run no scene code. A render on the render server
   (Requirement 25) does not ask for it: no scene Python runs on this PC.
7. `render_approval` SHALL default to `owner` (Requirement 8.4).
8. THE SETTINGS tab and every owner-only backend route SHALL refuse a caller whose principal is
   not `owner-session` (Requirement 14.3).
9. `allow_requests` SHALL default to `false`. WHILE it is false, `art98_request_scene` SHALL
   answer `disabled` and make no guest call and run no scene code.

### Requirement 5: The agent can look at and drive the desktop

**User story:** As an agent, I want to see the Windows 98 screen and act on it, so that I can
explore a program before I script it.

#### Acceptance criteria

1. THE APP SHALL offer these tools, named as in design.md: `art98_status`, `art98_screenshot`,
   `art98_click`, `art98_type`, `art98_key`, `art98_windows`, `art98_open`, `art98_revert`,
   `art98_actions`.
2. `art98_screenshot` SHALL return a text block (size, cursor position, and the path in
   `screenshots/` when `save` is true) and a PNG as an MCP `image` content block that the model sees at
   1:1 guest pixels. It SHALL read the screen without reverting.
3. `art98_click` SHALL take `x`, `y`, `button` (`left`, `right`, `middle`) and `double`, SHALL
   refuse a point outside the guest's screen, naming the screen size, and SHALL move the pointer
   with `SetCursorPos` and press with `mouse_event` as art98's own `Pointer` does.
4. `art98_type` SHALL type printable ASCII, `\n` and `\t` on the real keyboard, paced as art98's
   `TypeKeys` does (`KEY_HOLD_MS`, `KEY_SETTLE`), SHALL refuse a character the US layout cannot
   type before pressing anything, and SHALL refuse more than 300 characters in one call.
5. `art98_key` SHALL press space-separated keys and chords (`enter`, `alt+f4`, `ctrl+esc`).
6. `art98_windows` SHALL list visible, titled top-level windows with handle, class, title,
   rectangle and pid.
7. `art98_open` SHALL start a program in the guest by command line and return the new windows.
8. `art98_revert` SHALL restore the `ready` snapshot. The tool description SHALL say every open
   window and process is lost and that the action log is cleared.
9. Each action tool (click, type, key, open, revert) SHALL return a screenshot after the action
   unless `screenshot_after` is false in the call. The argument is on by default; there is no setting.
10. AFTER each action the app SHALL wait 0.3 s and call `bridge.sync()` before it releases the
    VM, so the guest has handled the input.
11. `art98_actions` SHALL return the actions done since the last revert in this MCP process
    (tool, arguments, time, ok), newest last, at most 200, so the agent can write a scene from
    them. Typed text longer than 200 characters is cut in the log, with its length kept.
12. EVERY tool SHALL return a result in one shape: `{"ok": true, ...}` or `{"ok": false,
    "error": "...", "code": "..."}`, with `isError` set on the MCP result when `ok` is false.
    A handler SHALL NOT raise into the protocol loop.
13. THERE SHALL BE no `desk` setting and no demo desk. WHEN `config.json` still holds
    `"desk": "demo"`, THE BACKEND SHALL ignore it, log one line saying the demo desk was removed
    and the app uses the art98 VM, and raise no problem. WHEN no VM token or art98 checkout is
    set, `art98_status` and the page SHALL show the plain `unknown` state and say what to set.

### Requirement 6: `art98_win32` is off unless the owner turns it on

**User story:** As the owner, I want raw Win32 calls to need my say-so, because they reach
further than clicks and keys.

#### Acceptance criteria

1. WHEN `allow_win32` is true, `art98_win32` SHALL call `dll.function(args...)` in the guest with
   integer and string arguments and return the integer value.
2. WHEN `allow_win32` is false, the tool SHALL answer `disabled`, telling the agent to ask the
   owner, and SHALL NOT attach.
3. THE TOOL SHALL be listed to the model in both cases, so its absence is not a surprise, with a
   description that says it is off by default.

### Requirement 7: Scene files and media

**User story:** As an agent, I want to save, read and list scene scripts and recordings by name,
so that I never need a file path or a shell.

#### Acceptance criteria

1. THE APP SHALL keep scene work in the scenes repo (Requirement 18): `scenes/` (`.py`),
   `states/` (`.json`) and `assets/`. It SHALL keep `recordings/` (`.mp4`, `.gif`), `screenshots/`
   (`.png`), history and bookkeeping in the data folder. A starter `states/clean.json` and a
   starter scene `scenes/hello.py` are copied from `seed/` into a new repo's first commit and
   never overwritten.
2. EVERY tool argument that names a scene, state or screenshot SHALL be a bare name: no `/`, `\`,
   leading `.`, control character or NUL, at most 80 characters, and an extension from the
   folder's list. A recording SHALL be named by a recording ref, `<sha12>/<file>`,
   `combined/<file>` or `requests/<file>`, where `<sha12>` is 12 lowercase hex digits and each
   part is checked as a bare name.
3. `art98_media` SHALL list a kind (`scenes`, `states`, `recordings`, `screenshots`, `history`),
   newest first, with name, bytes and modified time. Scenes SHALL also carry the scene classes
   found by `ast` (the scene code is never run), whether the file is committed and the commit
   that last changed it. Recordings SHALL also carry their commit, branch and scene from the
   sidecar file (Requirement 8.9). `history` SHALL accept `scene`, `branch`, `commit` and `limit`
   filters.
4. `art98_save_scene` SHALL refuse source over 256 KB, source that is not valid Python
   (answering `syntax_error` with the line), and an existing file that has uncommitted changes
   or is not tracked (`would_lose_changes`). It SHALL write atomically (a temporary file in the
   same folder, then a rename) and then commit the file (Requirement 18.4). Replacing a clean,
   tracked scene is allowed, because the old text stays in history.
5. `art98_save_scene` SHALL refuse a name whose stem is a standard-library module name
   (`sys.stdlib_module_names`), `art98` or `helpers`, because art98 puts the scene's folder first
   on `sys.path` when it loads a scene.
6. `art98_save_scene` SHALL answer with the commit (full and short), the branch, the scene
   classes, the section names it found (`self.section("name", ...)` string literals) and a note
   when the file has no `Scene` subclass or when nothing changed (no commit is made then).
7. `art98_read_scene` SHALL return a scene's text (at most 256 KB), by default from the working
   tree, or from a given `rev` (a commit or branch), so an agent with no file tools can fix a
   failed render.
8. `art98_daily_prompt` SHALL return one prompt from `prompts.txt`, chosen by the local date so
   the same day always gives the same prompt, with its index and the list length.
9. THE APP SHALL NOT delete recordings, scenes, history, commits or branches. (Recorded in
   Defaults chosen.)

### Requirement 8: Rendering scenes is gated, isolated, keyed by commit and logged

**User story:** As the owner, I want renders to run only when I allow them, in a child process,
from committed scripts, with a record that ties each video to the commit it came from, because a
render runs agent-written Python on my machine.

#### Acceptance criteria

1. `art98_render` SHALL take `animation` (a scene file name in `scenes/`), optional `scene` (a
   class name), optional `section` (a section name) and optional `wait_s`, and SHALL return the
   recording ref of the video and of the GIF, their absolute paths and sizes, the duration of the
   render, the `commit` and `branch` it was rendered from, and whether it replaced an earlier
   file.
2. THE APP SHALL render by running `python -m art98.cli render FILE [SCENE] -o OUT.mp4 --gif
   OUT.gif --gif-fps N --gif-scale S --gif-colors C --wait 60 [--section NAME]` in a child
   process, with the checkout as its working directory (art98 finds `art98.toml` from there) and
   `FILE` the absolute path of the scene in the resolved worktree, in its own process group. WHEN
   `uv` is on PATH (`shutil.which`), it SHALL run `uv run --project <checkout> --no-dev --frozen art98 render
   ...` instead; otherwise it uses python. The Check under Rendering says which it found. The GIF numbers
   come from the `gif_quality` setting (small 8 fps, 40 %, 64 colours; medium 10 fps, 50 %, 128 colours;
   large 15 fps, 75 %, 256 colours).
3. THE CHILD SHALL get only `PATH`, `HOME`, `LANG`, `LC_ALL`, `TZ`, `TMPDIR`, `XDG_RUNTIME_DIR`
   (with a `/run/user/<uid>` fallback), `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE`, and the token
   as `ART98_TOKEN`. It SHALL NOT inherit any other variable. A test SHALL set a canary variable
   and assert the child cannot see it.
4. WHEN `render_approval` is `owner`, THE APP SHALL render a scene through the agent's tool only
   if the owner approved that exact content. The content is the sha256 of the scene file plus
   every module in `scenes/` it imports. The owner approves on the dashboard (Requirement
   11.8). Otherwise the tool SHALL answer `not_approved` with the digest and what to ask the
   owner to do. Editing the scene changes the digest and asks again.
5. WHEN `render_approval` is `off`, THE APP SHALL render without an approval. THE README and the
   Settings tab SHALL say this is what an unattended cron job or an unattended Studio bot needs,
   and what it costs.
6. THE APP SHALL kill the child's whole process group after `render_timeout_s` (default 900) and
   answer `timeout`.
7. WHEN the child fails, THE APP SHALL answer `render_failed` with art98's one-line `error:`
   message, which already ends with the scene's file and line, `busy` when art98 says the VM is
   busy, `not_running` when it says the VM is not running, `no_capture` or `stale_capture` when a
   section has no usable capture.
8. NOTHING SHALL be rendered from uncommitted work. Before it starts the child, THE APP SHALL read
   `git status` for `scenes/`, `states/` and `assets/` in the resolved worktree. WHEN anything is
   modified or untracked there, an agent's render SHALL answer `dirty_tree` with up to 10 paths
   and the instruction to save through `art98_save_scene`. The dashboard's Render button SHALL
   offer "Commit and render", which makes one commit of those paths (Requirement 18.8) and then
   renders. There is no "render anyway".
9. THE APP SHALL file every output under the commit it was rendered from:
   `recordings/<sha12>/<stem>[_<Scene>][_<section>].mp4` and `.gif`, where `<sha12>` is the first
   12 hex digits of `HEAD` at the start of the render. Beside each file it SHALL write
   `<file>.json` (full commit, branch, project id, scene file, class and section, art98 version
   and commit, app version, time, milliseconds). A render with the same key replaces the earlier
   files and says so. Videos and GIFs are never written into the repo.
10. AFTER the child ends, THE APP SHALL read `HEAD` and `git status` again. WHEN either changed
    during the render, it SHALL record `moved: true` in the history line, keep the files, and
    NOT update the section captures record (Requirement 18.11).
11. THE APP SHALL append one line to `history.jsonl` for every render, whatever its source or
    result: time, project, commit, branch, scene file, scene class, section, recording ref, GIF
    ref, ok, code, message (300 characters), milliseconds, `moved` and `source` (`tool`,
    `dashboard`, `request`, `cron`). So history is keyed by commit. Writes SHALL be one
    `write()` of one line under a file lock, so the MCP servers and the backend never interleave a
    line.
12. A render started by the app SHALL record itself in `activity.json` (process id, kind, name,
    start time) for as long as it runs and remove the record on every path, so `art98_status`
    and the dashboard can say who holds the VM. A record whose process no longer exists SHALL be
    ignored.
13. A long render SHALL NOT block a tool call for more than 100 s. `art98_render` answers
    `{"ok": true, "running": true, "job": "..."}` after `wait_s` (default 90, at most 100) and the
    agent asks again with `art98_status` (`wait_s`), which blocks up to that long and returns the
    job's result when it ends.
14. A render SHALL write only into `recordings/` and beside the scene file, where art98 writes
    section captures (ignored by git). It SHALL NOT write anywhere under the art98 checkout.
15. EVERY render SHALL take its turn in the VM queue (Requirement 20).

### Requirement 9: Joining videos

**User story:** As an agent, I want to join several recordings into one video, because art98
joins only the clips of a single scene.

#### Acceptance criteria

1. `art98_combine` SHALL join two or more recordings (named by recording ref), in the order
   given, into a new recording `recordings/combined/<name>` with `ffmpeg`, with an optional cross-fade of at most 3 s, an optional output `size` between
   16x16 and 3840x2160, and no audio. It SHALL work with no VM.
2. Clips of other sizes SHALL be scaled with nearest-neighbour and letterboxed on black, so
   Windows 98 pixels stay sharp.
3. THE APP SHALL write to a temporary file in `recordings/combined/` and rename it on success, so a failed
   join leaves no half file and no change to any input.
4. THE APP SHALL refuse an output that is also an input, an existing output unless `overwrite`
   is true, and a missing `ffmpeg` or `ffprobe` with `no_ffmpeg` and the install hint.
5. THE APP SHALL stop `ffmpeg` after 900 s.

### Requirement 10: The scene director and its skills

**User story:** As the owner, I want an agent that is good at this out of the box, with the
knowledge it needs and nothing it should not have.

#### Acceptance criteria

1. THE APP SHALL ship three agents. `art98-director` has the tools `@art98:desk`,
   `@kirocrew-core/file_send`, `@kirocrew-core/send_message` and `thinking`. `art98-studio-worker`
   has `@art98:desk` and `thinking`, and is what the Studio bot's workers take (Requirement 21).
   `art98-desk` has `@art98:requests` and `thinking`, and is what the Request desk's workers take
   (Requirement 22). None has a shell tool or a file tool, so none can reach `work/`, the token
   in the config file, or art98 around the gates. Each lists the skills it needs as
   `skill://` entries in `resources`, so that a Bot's "Add abilities" copies them.
2. THE AGENT's prompt SHALL tell it to look before it acts, to act one step at a time, to stop
   and tell the owner on `disabled`, `not_approved` and `no_token` instead of working around
   them, to never ask for or repeat the token or a product key, and to name files by their
   folder and name (`scenes/intro.py`), never by a host path.
3. THE APP SHALL ship four skills, each with `name`, `description`, `triggers` and
   `always: false` front matter:
   - `art98-desktop`: how to drive the desktop with the tools, coordinates, pacing, `busy`.
   - `art98-scenes`: how to write a scene for the current art98 API (Requirement 10.4) and how
     to work in the scenes repo: save, branch, render, read the commit in the result.
   - `art98-studio`: the Studio bot's procedure, worker briefs and check-in format
     (Requirement 21).
   - `art98-setup`: how to set art98 up and connect this app (Requirement 10.5).
4. `art98-scenes` SHALL be ported from the Hermes plugin's art98 skill and updated for the current
   API: `output_fps` (not `fps`); `desktop = "blank"` or `"stock"`; `Backdrop`; `state` files and
   `set_state` / `get_state`; `section(name, method)` and `render --section`; `claim` and the
   tracking rule; the programs that exist today (`Notepad`, `Paint`, `Minesweeper`, `Screensaver`,
   `Dialog`, `Picture`, and `Win(command=...)` for other base programs such as Calculator); the
   animations (`Click`, `RightClick`, `DoubleClick`, `Drag`, `Glide`, `Hover`, `Stroke`,
   `TypeWithCursor`, `TypeKeys`, `Keys`, `Menu`, `Maximize`, `Minimize`, `RestoreWindow`,
   `Teleport`, `Close`); how to turn `art98_actions` into a scene; and the pitfalls list.
   Every ```` ```python ```` block in it SHALL parse, and every name it uses SHALL be in
   `art98.anim.__all__` (checked against a pinned list, and against the real art98 when
   `ART98_DIR` is set).
5. `art98-setup` SHALL be ported from the Hermes plugin's install skill and rewritten for Crew.
   It SHALL tell the agent to give the user the commands `art98 up` (needs the user's disc and
   key), `art98 vm start` (add the VNC override for the live view) and the token step, and to run
   only read-only checks itself (`art98 doctor`, `art98 vm status`). It SHALL NOT tell the agent
   to read `work/` or the token.
6. THE SKILLS SHALL state that the guest has no network, that audio is out of scope and that
   only base Windows 98 SE programs exist.
7. THE APP SHALL offer a read-only tool `art98_help(topic)` that returns the text of the matching
   skill (`scenes`, `desktop`, `studio`, `setup`), and on the `requests` server the text of the
   templates, so a worker that did not receive the skills still has the instructions.

### Requirement 11: The dashboard page

**User story:** As the owner, I want one page that shows the VM, lets me watch it, and lets me
render and revert, so that I do not need the chat for those.

#### Acceptance criteria

1. THE APP SHALL add the page `/art98` (sidebar label "Artware98") whose module is
   `ui/index.mjs`. The display name is "Artware98" everywhere a person reads it; the app id,
   tool, agent, skill and bot names, setting keys and the library name `art98` do not change.
2. THE PAGE SHALL show a status area with: VM state (`off`, `paused`, `running`, `busy` with
   what holds it), art98 version and commit, token (`set` or `missing`, never the value), `ready`
   snapshot, VNC (`on` or `off`), render allowed, and the first
   problem with how to fix it. WHILE art98 is not configured the page SHALL show a setup
   checklist (checkout, Python, token, VM, VNC, ffmpeg) instead of an empty window.
3. THE PAGE SHALL have a live view (Requirement 12) and, in a tab control, Scenes, Takes,
   Recordings, History and Settings, with a project selector when more than one scenes repo is
   registered.
4. SCENES SHALL list each scene file of the project's main checkout with its scene classes and
   sections, whether it is committed, a "View source" button, an approval state, and a Render
   button per scene class (and a Section button per section that has a capture). WHILE the
   project has no repo yet, it SHALL show a "New scenes repo" button (owner only).
5. RECORDINGS SHALL list recordings newest first, grouped under their commit, and play the chosen
   one in a `<video controls>` that can seek (the backend answers `Range`), with a download
   link. Clips that art98 writes for a scene with `cut()` (`<stem>-NN.mp4`) are marked as clips.
6. HISTORY SHALL list commits newest first (all branches, with branch labels), each with the
   renders made from it (time, scene, result or the error message, Watch button, GIF
   thumbnail). It SHALL let the owner pick two commits and open their diff beside the two GIFs.
7. TAKES SHALL list the take branches and the Studio bot's branches with commits ahead of
   `main`, the last commit's subject, the diff stat against `main`, and the newest GIF, and
   SHALL show for one chosen take its diff (first 400 lines) next to its GIF. The owner-only
   buttons are "Approve" (records the digest of the take's scene and its imports at the branch
   tip, read from git, so the Bot's worker can render it), "Use this take" (Requirement 18.8)
   and, in History, "Revert this commit" and "Commit changes".
8. THE RENDER button SHALL start a render through the backend, which answers 202 at once, and the
   page SHALL show the running job and its result. Pressing it on a scene whose digest is not yet
   approved SHALL approve that digest first, and the button's label and tooltip SHALL say so
   ("Render runs this script as Python on this PC"). WHEN the project's tree has uncommitted
   changes the button SHALL read "Commit and render" (Requirement 8.8).
9. THE REVERT button SHALL ask for confirmation, then restore `ready`.
10. THE Settings tab SHALL edit every setting in design.md "Settings", mark `vm_token` as write-only,
   edit `prompts.txt`, and say what each gate does.
11. Render, Revert, Approve, git actions (create repo, commit, use a take, revert a commit,
    push) and Settings writes SHALL be refused unless the caller is the owner (Requirement
    14.3), and the page SHALL show the refusal in words.
12. THE PAGE SHALL poll only while Crew says it is visible (`useAppInfo().active`) and the
    browser tab is visible, and SHALL stop polling when the page unmounts.
13. THE PAGE SHALL use `useNotify` to say when a render started from it finishes.

14. WHEN the backend cannot be reached, THE PAGE and THE PANEL SHALL show one banner with the
    cause and what to do, for the states `no_route`, `unauthorized`, `unreachable` and `disabled`,
    with the backend's own sentence as the detail, and every list and the live view SHALL show
    only "Waiting for the backend." until it answers. Every other error SHALL carry its area
    ("Scenes: ...", "Render: ...", "Revert: ...").
15. THE PAGE SHALL have a button "Open chat with the Scene director" that opens a new chat with
    `art98-director` through Crew's chat launcher, and SHALL hide it where the host has none.
16. Revert and Push SHALL start a job and poll it (Requirement 14.10), and the Revert button SHALL
    be off, with the reason, while there is no local VM (Requirement 25.7).

### Requirement 12: Live view and the side-panel tab

**User story:** As the owner, I want to watch the desktop while the agent works, beside the chat.

#### Acceptance criteria

1. THE BACKEND SHALL serve the guest screen as PNG at `GET /apps/art98/api/live`. WHEN the VM
   publishes VNC (art98's `status()` reports `vnc`, or the `vnc_address` setting is set), the
   frame SHALL come from a view-only VNC reader that takes no VM lock, so the view keeps moving
   during a render. OTHERWISE it SHALL come from a screenshot through the desk, with no wait for
   a busy VM.
2. THE VNC reader SHALL send no key or pointer event (it only requests frame updates), SHALL
   accept only the `None` security type, SHALL stop after 30 s without a request, SHALL cap the
   screen at 2048x2048 and every message it skips at 1 MiB, and SHALL retry a failed connect no
   more often than every 5 s.
3. `GET live?since=N` SHALL answer 204 when the frame has not changed since version N. A frame
   response SHALL carry `X-Art98-Frame` (the version) and `X-Art98-Source` (`vnc` or `screenshot`), and `Cache-Control: no-store`.
4. WHEN neither source works, THE BACKEND SHALL answer 503 with a one-line reason, and the page
   SHALL show it over the last frame instead of a broken image.
5. THE PAGE SHALL poll `live` every `live_interval_ms` (default 1000, range 250 to 10000) for the
   screenshot source and every 250 ms for VNC. (Crew's proxy cuts a non-event-stream response
   after 30 s, so there is no streaming response.)
6. THE APP SHALL add one side-panel tab, `desktop` ("Artware98"), whose module is
   `ui/panel.mjs`. It SHALL show the VM state line and a Revert button above three tabs, Live,
   Scenes and History, each a compact list that fits a narrow column beside a chat. It SHALL use
   the same modules and the same look as the page, and SHALL show a failure (Requirement 11.14)
   instead of staying on "Loading".
7. THE VIEW SHALL draw the frame with `image-rendering: pixelated`, keep the guest's aspect ratio
   (read from the frame, never assumed to be 4:3), and carry a text alternative that says the
   source and size.

### Requirement 13: The interface looks like Windows 98

**Status: built; no new look work until the MVP is done.** New ideas go to `after-mvp.md`.

**User story:** As the owner, I want the page to look like the thing it drives.

#### Acceptance criteria

1. THE UI SHALL be drawn with CSS only: face colour `#c0c0c0`, raised and sunken 2-pixel bevels
   made with `box-shadow` (white and `#dfdfdf` highlights; `#808080` and `#0a0a0a` shadows),
   a title bar in navy (`#000080` to `#1084d0`) with white bold text and three buttons, a teal
   (`#008080`) desktop area, dotted focus rectangles, and a font stack that starts with
   `"MS Sans Serif"` and falls back to `Tahoma, "Microsoft Sans Serif", Arial, sans-serif` at
   11px.
2. THE REPOSITORY SHALL contain no Microsoft asset: no icon, cursor, sound, wallpaper, bitmap or
   font file from Windows, and no `@font-face`, `url(...)` or remote request in the CSS. A test
   SHALL fail on any `.ico`, `.cur`, `.ttf`, `.otf`, `.woff*`, `.fon`, `.wav` or `.bmp` file, on
   `@font-face`, and on `url(` in the CSS.
3. ICONS SHALL be inline SVG drawn for this app from plain shapes.
4. THE UI SHALL work by keyboard (every control is a real `button`, `input` or `select`, the tab
   control has `role="tablist"` and arrow-key movement), SHALL keep text contrast at 4.5:1 or
   better (black on `#c0c0c0` is 11.7:1), and SHALL not rely on colour alone for state.
5. THE UI SHALL NOT use host Tailwind classes or host CSS variables for its look, so the host
   theme (dark or light) cannot change it.

### Requirement 14: The backend is private, authenticated and safe with paths

**User story:** As the owner, I want nothing but Crew and me to reach the backend, and nothing
reachable to read outside the media folders.

#### Acceptance criteria

1. THE BACKEND SHALL bind `127.0.0.1` on the port Crew passes in `PORT`, and SHALL NOT set
   address reuse on Windows-style platforms (the scaffold's rule).
2. EVERY route except `GET /health` SHALL sit under `/api` (Crew's proxy sends
   `/apps/art98/api/<path>` as `/api/<path>`; `/health` is probed without it) and SHALL require a
   valid gateway signature
   (`X-KiroCrew-Proxy` v1, also accepted under the name `X-Crew-Proxy` that the docs use),
   checked with the secret in `KIROCREW_PROXY_SECRET`, a 60 s window and a constant-time
   compare. A missing secret SHALL refuse everything.
3. THE MANIFEST SHALL set `backend.signedPrincipal` to `true`. EVERY route that changes anything
   (render, revert, approve, settings, prompts) SHALL also require a valid `X-KiroCrew-Principal`
   of kind `owner-session`, and SHALL answer 403 for `agent-tool`, `app-token` and `none`.
4. THE BACKEND SHALL answer a path that is not a bare media name (or, for recordings, a valid
   recording ref), or whose kind is unknown, with 404, and SHALL never open a file outside the
   data folder's media folders and the resolved projects' `scenes/`, `states/` and `assets/`.
5. THE BACKEND SHALL serve recordings with `Accept-Ranges: bytes` and answer a `Range` request
   with 206 and a `Content-Range`, and a bad range with 416.
6. THE BACKEND SHALL limit request bodies to 1 MiB and answer a larger one with 413.
7. THE BACKEND SHALL start its render child only through the same runner as the MCP tool
   (Requirement 8), and SHALL allow one dashboard render at a time (409 otherwise).
8. THE BACKEND SHALL log to stderr, one line without query strings or headers for every answer
   that is not 200, 204, 206 or 304 and for one in 50 answers of a polling route (`status`,
   `live`, `render/current`, `jobs/<id>`), and SHALL redact every secret (Requirement 24).
9. EVERY git route SHALL take a `project` id that exists in the registry, never a path, and
   revisions that are a hex commit of 7 to 40 digits or the name of a branch that exists
   (never a string that starts with `-`, holds `..`, `@{` or a space). Diffs SHALL be capped at
   200 KB and answered as text. Routes that change a repo (commit, use a take, revert, push,
   create) SHALL be owner-only and SHALL run only the allowed git commands of Requirement 18.5.
10. A request for an address no route answers SHALL get 404 with code `no_route` and a sentence
    that names the method and the path and says it is a fault in the app. Routes that outlast
    Crew's 30 s proxy limit (revert, push, render) SHALL answer 202 with a job id and be polled
    at `GET /jobs/<id>`.

### Requirement 15: Crew features that add real value

**User story:** As the owner, I want the app to use Crew where that helps and nowhere else.

#### Acceptance criteria

1. THE APP SHALL add three Command Bar rows, all run by `art98-director`: `talk-to-scene-director`
   ("Talk to the Scene director", no argument; built in the MVP round), `make-a-video` (with a
   text argument and `autoSend`) and `look-at-the-desktop` (the last two in Sprint 5).
2. THE APP SHALL add one session control (`vm`) whose `statusPath` is `session-status`. The
   backend answers `{state, tooltip}` with `state` one of `ok`, `warn`, `none`. Its popover shows
   the VM line, a Revert button and a link to the page.
3. THE APP SHALL add one cron job, `art98-haunted-desktop`, at `0 3 * * *`, run by
   `art98-director` with `persistent_session: false`, shipped with `enabled: false`. Its message
   tells the agent to check status, take `art98_daily_prompt`, write and render one short scene,
   and send the video with `file_send`, retrying a failed render at most three times.
4. THE README SHALL say what the cron needs before it is resumed: the VM running, `allow_render`
   on, `render_approval` `off`, ffmpeg, and a chat channel linked if the video should reach a
   phone. It SHALL say that disabling and re-enabling the app resets the cron to paused.
5. FINISHED videos SHALL reach chat channels through Crew's `file_send` tool, which the agent
   calls with the recording's absolute path from the render result. THE APP SHALL NOT implement
   its own delivery.
6. THE APP SHALL NOT use: file-menu items, in-gateway backend hooks, `agentTools`,
   `credentialMasks`, `agentReadOnlyDirs`, the Job SDK, notification channels, link previews,
   message actions, `permissions.proposeCrewmate` or `ctx.crewmate` (switched off in 0.14.0),
   `permissions.bots` and the wake route, or `contributes.botChatServers` (the "App tools in bot
   chats" preview). design.md "Crew features" says why for each.
7. THE MANIFEST SHALL declare two MCP servers: `desk` and `requests`. Both start from
   `mcp_server/server.py`; `requests` is started with the argument `--profile requests` and
   serves only its own four tools (Requirement 22.2).

### Requirement 16: Tests, tooling and the manual check

**User story:** As the owner, I want the tests to run with no VM and a clear list of what only a
VM can prove.

#### Acceptance criteria

1. `pytest` SHALL run every automated test with no VM, no Crew gateway, no Docker and no network,
   using `FakeDesk` (from `tests/fakes/desk.py`, injected by the tests), a fake art98 tree, a fake VNC server and temporary git repositories made in
   `tmp_path` (with `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_NOSYSTEM` set so the user's git config
   never matters, and a local bare repository as the only "remote"). ffmpeg-dependent tests and
   git-dependent tests SHALL skip when ffmpeg or git is missing.
2. THE FAKE DESK SHALL fail on request (busy, not running, guest error, slow) and SHALL count
   enters and exits of every session so release can be asserted.
3. THE HOOK in `.kiro/hooks/` SHALL run on the agent's Stop event: `ruff check` and
   `ruff format --check` on changed Python, then the full test suite, and give a failure back to
   the agent. It SHALL need no root `pyproject.toml`.
4. THE TESTS SHALL include repository rules: no forbidden root files (Requirement 1.2), no
   `data/` folder, no vendored art98, no Microsoft asset (Requirement 13.2), no AI attribution
   text, `.lad/` in `.gitignore`, the licence is MIT, and every path the manifest names exists.
5. THE LAST task SHALL be a manual VM check written as steps the owner follows: install the app
   in Crew, screenshot, click, revert, one render, and the dashboard shows it, plus the checks
   that only a VM can prove (release of the lock, the live view, Range seeking, `file_send`),
   plus the scenes repo (a commit per save, a render filed under its commit, a take on a branch,
   a diff beside two GIFs) and both bots (import the bot file, a check-in with a diff and a GIF,
   a Slack or shared-crew request answered).
6. NO automated test SHALL attach to a real VM.

### Requirement 17: Order of delivery

**User story:** As the owner, I want a working app early, every stage to leave it installable
with green tests, and a clear list of what to cut if time runs short.

#### Acceptance criteria

1. THE WORK SHALL go in five stages, in this order: (1) base app and scenes repo; (2) MCP tools;
   (3) dashboard page and live view; (4) the two bots; (5) extras, starting with the cron job.
2. AT the end of each stage the app SHALL install and enable in Crew, `pytest` SHALL pass, `ruff`
   SHALL pass, and the manifest SHALL name only files that exist.
3. NOTHING in the work SHALL start the Crew gateway, install the app into the owner's Crew,
   import a bot, start the VM or commit to the app's own git repository, unless the owner asks.
   (The app's own commits into a scenes repo, in tests or at run time, are a feature, not this.)
4. Kiro implements on Thursday 2026-12-03. The deadline is Friday 2026-12-04, 2:00 PM Pacific.
   tasks.md SHALL list what to cut, in order, if time runs short, and SHALL name what is never
   cut: the scenes repo core, the gates, the tests and the release tests.

### Requirement 18: Scene scripts live in a git repository

**User story:** As the owner, I want the place scene scripts are written, saved and rendered from
to be a git repository, so that every revision is a commit, iterations can be diffed and
reverted, and alternative takes live on branches.

#### Acceptance criteria

1. THE APP SHALL keep scenes in a **scenes repo**. It SHALL find the repo for a call in this
   order: (a) the worktree the calling session works in, when that is a registered project
   (Requirement 19.1); (b) the folder in the `scenes_repo` setting; (c) WHEN the session's working
   directory is in no git repository, a per-project repo `<scenes_root>/<folder name>-<8 hex of
   the path's sha256>` (`scenes_root` defaults to `~/art98-scenes`); (d) for the dashboard, which
   has no working directory, `<scenes_root>/default`. A repo that does not exist yet is made on
   the first save or by the owner's "New scenes repo" button, with `git init -b main`, and
   registered in `projects.json`.
2. THE APP SHALL NEVER read, write, commit or switch branches in a git repository that it did not
   create and the owner did not name in `scenes_repo`. A session working directory inside another
   repository (a code project) SHALL be ignored for this purpose.
3. THE REPO SHALL hold `scenes/*.py` (scenes and the helper modules they import, in the one
   folder art98 puts first on `sys.path`), `states/*.json`, `assets/` (pictures and texts that
   states open, which states pin by sha256), `README.md` and `.gitignore`. Scene state paths are
   written relative to the scene (`../states/clean.json`), because art98 looks beside the scene
   file first. Section captures (`*.sections/`), `__pycache__/`, `art98-out/`, `*.mp4` and `*.gif`
   SHALL be ignored.
4. EACH call of `art98_save_scene` that changes the file SHALL make one commit of that file only,
   with the message `scene <name>: <summary>` (the `message` argument, one line of at most 72
   characters with control characters removed, default `save`). The first commit of a new repo
   has the message `Start scenes repo`. A commit SHALL use the git identity the machine has; WHEN
   git has none, the app SHALL set `art98 <art98@localhost>` in the repo's own config at creation.
   Commits SHALL carry no trailer and no credit line, and SHALL be made with hooks off
   (`core.hooksPath` to a sink) and signing off for that command.
5. THE APP SHALL run git only through one module (`gitcmd.py`), which accepts only an allowlist
   of commands: `init`, `add` and `commit` (with explicit paths), `status`, `diff`, `log`, `show`,
   `rev-parse`, `for-each-ref`, `ls-files`, `check-ignore`, `config` (read), `worktree list`,
   `branch` (create only), `switch` (to an existing branch, or `-c` to a new one, on a clean tree),
   `merge --ff-only`, `revert --no-edit` (and `revert --abort` for its own failed attempt),
   `remote` (`add origin <url>` and `get-url origin` only) and `push` as in 18.7. It SHALL refuse `reset`, `rebase`, `checkout --`, `restore`, `clean`,
   `stash`, `branch -d/-D/-m`, `tag -d`, `update-ref`, `reflog`, `gc`, `filter-branch`, any
   `--force`, `-f` or `+` refspec, and any other command. A test SHALL assert each refusal.
6. EVERY git call SHALL run with `-c core.hooksPath=<sink> -c core.fsmonitor=false`, `--no-ext-diff
   --no-textconv` for diffs, `GIT_TERMINAL_PROMPT=0`, a scrubbed environment (no `GIT_DIR`,
   `GIT_WORK_TREE`, `GIT_INDEX_FILE`), a 20 s limit (60 s for push) and a 1 MiB output cap, and
   SHALL refuse a repository whose own config declares a filter, an `fsmonitor` or a `hooksPath`
   (the checks Crew's own git runner makes).
7. PUSHING SHALL be off unless the owner sets `remote_url`. A push SHALL happen only when the
   owner presses Push on the dashboard and confirms the remote and the branch, SHALL push one
   named branch with no force and no `+` refspec, and SHALL never be started by a tool, a cron,
   a bot or a timer. The app SHALL offer no tool that pushes. A Bot that pushes with its own
   shell goes through Crew's approval card.
8. THE OWNER-ONLY git actions SHALL be: create a repo; commit outside changes (`git add` of
   `scenes/ states/ assets/` and one commit `edits outside art98 (<n> files)`); use a take
   (`merge --ff-only` of the take into `main` in the main checkout, which must be on `main`
   and clean, else a refusal that says what to do); revert a commit (`revert --no-edit`, a new
   commit, on a clean tree); push. None SHALL run while the repo is in a merge, rebase, revert or
   cherry-pick (`repo_busy`) or on a detached HEAD.
9. THE APP SHALL never delete a commit, branch, worktree or file in a repo, and never change
   history. Undoing a take is leaving its branch, and undoing a commit is a revert.
10. A call that writes (save, branch, switch, owner actions) SHALL hold a lock for its worktree
    (a `flock` on a file in that worktree's own git directory) so two sessions cannot interleave.
11. ART98 REFUSES a stale section capture when the scene's state file, a `set_state` file, a
    prop's file, `setup()` or an earlier section changes. It does not track helper modules or
    class attributes. THE APP SHALL cover that gap: after each full render of a scene it SHALL
    record in `captures.json`, for that worktree, scene file and class, the commit and two
    digests (the imported helper modules; the class-level statements that are not methods).
    BEFORE a `--section` render it SHALL compare both digests with the current ones and, WHEN
    either differs, answer `stale_capture` with the sentence "a helper or a class attribute
    changed since the last full render; render the whole scene first" and render nothing. art98
    itself does not change.
12. THE REPO SHALL stay usable without the app: plain files, plain commits, `.gitignore` as
    above. Nothing in the repo names the app's data folder or a path on this machine.

### Requirement 19: Tools find the right worktree, and takes live on branches

**User story:** As the owner, I want a Bot's workers to write on their own branch in their own
worktree, and I want every tool to act in the worktree of the session that called it.

#### Acceptance criteria

1. THE MCP SERVER SHALL resolve the worktree from its own working directory, which kiro-cli sets
   to the session's project (for a Bot's worker, the worktree Crew made for it). It SHALL run
   `git rev-parse --show-toplevel --git-common-dir` there, map the common directory to a
   project in `projects.json`, and use that project's worktree. WHEN the directory is not in a
   registered project, it SHALL fall back to Requirement 18.1 (b) to (d), and the result SHALL
   say `worktree: "main"`.
2. EVERY tool that reads or writes the repo SHALL return `project`, `worktree` (`main` or
   `linked`) and `branch`, so a worker that ended up in the wrong place can see it. `art98_status`
   SHALL carry the same fields.
3. `art98_save_scene` and `art98_render` SHALL take an optional `branch`. WHEN given and not equal
   to the worktree's current branch, the tool SHALL answer `wrong_branch` with the current
   branch and do nothing.
4. `art98_branch(take, base)` SHALL create the branch `take/<take>` (or, in a worktree whose
   branch is `<prefix>/<bot>/<repo>`, the branch `<prefix>/<bot>/take-<take>`) from `base` (an
   existing local branch or a commit; default `main`) and switch the worktree to it, on a clean
   tree, and SHALL refuse a name that exists (`exists`). `take` is 1 to 40 characters from
   `[a-z0-9-]`.
5. `art98_switch(branch)` SHALL switch to an existing branch on a clean tree and SHALL answer
   what git says when the branch is checked out in another worktree.
6. `art98_takes` SHALL list the take branches and Bot branches of the project with commits ahead
   of and behind `main`, the head commit, a diff stat against `main`, an excerpt of the diff (at
   most 60 lines and 4000 characters) and the newest recordings rendered from the head; WITH
   `copy_to_cwd` it SHALL copy the newest GIF of each into `art98-out/` in the session's working
   directory, which is allowed only in a registered project (where it is ignored) or outside any
   git repository. `art98_diff(a, b, path)` SHALL return the unified diff of two revisions (200 KB
   cap) with the rules of Requirement 14.9.
7. THE APP SHALL NOT create, move or remove a Bot's worktree or branch. Crew does that. A Bot's
   workers share one worktree per repository, so the README SHALL tell the owner to set the
   bot's "Workers at once" to 1, and takes SHALL be written one after another.
8. THE APP SHALL treat the main checkout like any worktree: `art98_branch` and `art98_switch`
   work there on a clean tree (the owner's own chats use it), and a call never touches a
   worktree other than the one resolved for it. A Bot worker that finds itself in `main` (its
   `worktree` field says so) SHALL stop and report, as its skill says.

### Requirement 20: One VM, one queue

**User story:** As the owner, I want every render to take its turn, so that the dashboard, my
chats, the Studio bot, the Request desk and the cron never fight over the VM.

#### Acceptance criteria

1. EVERY render (tool, dashboard, cron, request) SHALL enter the VM queue before it starts the
   child and SHALL leave it on every path. The queue is the file `queue.json` in the data
   folder, changed under a file lock, so the MCP servers and the backend share it.
2. THE QUEUE SHALL be ordered by priority (owner 0, request 1, cron 2) and then by arrival. A
   waiting entry SHALL show a heartbeat every 5 s, and an entry whose process is gone or whose
   heartbeat is over 30 s old SHALL be dropped by whoever reads next.
3. THE QUEUE SHALL hold at most `request_queue_max` entries from requests and at most 3 from the
   owner; a request from a requester that already has one waiting or running SHALL be refused
   (`requester_busy`), and the app SHALL refuse more than `request_per_hour` requests an hour
   and `request_per_requester_hour` per requester (`rate_limited`).
4. EACH answer SHALL say the position (1 is running now) and an estimate in seconds, the median
   of the last five durations of that kind (default 60 s).
5. A waiting render's tool call SHALL follow Requirement 8.13: after `wait_s` it answers
   `running` with the job and the position.
6. THE QUEUE SHALL not hold the VM between renders: desk actions (click, type, screenshot) are
   not queued and still answer `busy` while a render runs.

### Requirement 21: The Studio bot

**User story:** As the owner, I want a bot that owns the goal "one Windows 98 short a week":
milestones, a weekly check-in, workers that write and render alternative takes on branches, and
a check-in that shows each take's diff next to its GIF.

#### Acceptance criteria

1. THE APP SHALL ship the Studio bot as `bots/art98-studio.kirobot`, because 0.14.0 gives an app
   no way to create a bot (`ctx.crewmate` is switched off, there is no manifest field and no
   app template). The file holds `kirobot.json` (name `art98-studio`), `agent.json` (`{}`),
   `rules.json`, `goals.json` (the long-term goal only), `crons.json` (two message crons) and
   `skills/art98-studio/SKILL.md`. It SHALL carry no `allowedTools`, `autoApprove`,
   `permissions`, MCP server or avatar, and no script cron.
2. THE FILE SHALL pass Crew's own reader and import check (`read_crewmate_file` and
   `crewmate_import_params`) with no `not_imported` entry. Its name SHALL be at most 24
   characters, its rules at most 4000, and each JSON part at most 64 KB.
3. THE BOT'S RULES SHALL say: base Windows 98 programs only, no audio, four resolutions, one
   VM; every worker brief starts with the line `Scenes repo: <absolute path>` (so Crew moves
   the worker into the bot's own worktree) and names the branch; the roles of director, writer
   and reviewer are worker briefs, one worker at a time; takes are written and rendered one
   after another; never push, reset, rebase or force; stop and report on `disabled`,
   `not_approved` and `no_token`; never ask for or repeat a token or key.
4. THE SKILL SHALL define the three worker briefs (writer, renderer, reviewer), the take
   workflow (`art98_branch`, `art98_save_scene` with `branch`, `art98_render`, `art98_takes`), the
   check-in format (per take: branch, commit, `+N -M` per file, the GIF, one sentence, and the
   choice "use take a, use take b, or neither"), and the three-round limit on fixes.
5. THE BOT CANNOT merge. THE OWNER picks a take with the Takes tab's "Use this take" button
   (Requirement 18.8). The bot leaves the other takes as branches.
6. THE IMPORT SHALL start the bot in Normal mode (Crew's import card sets it), and the crons
   SHALL arrive paused. The README SHALL say exactly what the owner clicks (design.md "The
   Studio bot"): import, add the abilities of `art98-studio-worker`, set "Workers at once" to 1,
   tell the bot the repo path, approve the goal and milestones, turn on the Weekly report and the
   two schedules.
7. BECAUSE `keyResults` are not imported in 0.14.0, THE README SHALL give the one chat message
   that makes the bot propose the milestones (brief picked, take rendered, final cut, weekly
   check-in).
8. THE REVIEWER role MAY use `art98_contact_sheet(recording, count)`, which returns up to 12
   evenly spaced frames of a recording as one image. It is the first extra to cut after the
   keeper bot.

### Requirement 22: The Request desk

**User story:** As the owner, I want a bot that other people can talk to on Slack (or in a
shared crew), that takes a request and replies with a GIF, with one request on the VM at a time.
Because those people act with my permissions, their requests only fill fixed templates.

#### Acceptance criteria

1. THE APP SHALL ship the Request desk as `bots/art98-desk.kirobot` (same rules as Requirement
   21.1 and 21.2, name `art98-desk`), whose rules say: answer only requests for the templates;
   refuse anything else in one sentence; never write or run Python; never use a shell, a file
   tool; put only what the requester wrote into a template field; one request per worker; reply with
   the GIF.
2. THE `requests` MCP SERVER SHALL serve exactly four tools: `art98_request_templates`,
   `art98_request_scene`, `art98_request_status` and `art98_help`. A call to any other name SHALL
   answer an unknown-tool error. The `art98-desk` agent SHALL mount only `@art98:requests`.
3. THE TEMPLATES SHALL be app-owned files under `templates/`, using only base Windows 98
   programs, and SHALL be exactly these four: `notepad-says` (Notepad types a line of text on a
   chosen desktop colour), `message-box` (a Windows 98 message box with a title, a line of
   text, an icon and OK or Yes/No), `calculator` (Calculator computes a short sum) and
   `paint-doodle` (Paint draws one of four fixed shapes in a chosen colour). Each takes only the
   fields in design.md "Request templates" and makes at most 20 seconds of video.
4. A REQUEST'S text SHALL be data. The app SHALL validate each field (printable ASCII only,
   length limits, fixed choices, no control characters) and SHALL write the fields to
   `fields.json` beside a private copy of the template; the template reads that file as JSON and
   never evaluates it. A static test SHALL fail when a template imports anything but `art98.anim`,
   `json` and `pathlib`, or calls `eval`, `exec`, `compile`, `__import__`, `open` for anything but
   `fields.json`, or builds code from text.
5. THE REQUEST path SHALL NOT need `allow_render` or the owner's script approval, because it
   runs only app-owned code, but SHALL need `allow_requests` and SHALL take its turn in the VM
   queue (Requirement 20) with the limits of 20.3. It SHALL render with the GIF options
   `--gif-scale 0.5 --gif-fps 10 --gif-colors 64`, refuse to hand back a GIF over 8 MB
   (`too_large`), and stop a render after `request_timeout_s`.
6. EACH answer SHALL carry the ticket, the position, the estimate and, when done, the GIF's
   absolute path and, WITH `copy_to_cwd` (default true), a copy in `art98-out/` in the worker's
   working directory (skipped inside any git repository), so the conductor can embed it in its
   reply.
7. REACH: Slack works: the owner sends `!channel bot art98-desk` in a channel; people the
   owner allowed or shared Slack access with are heard; one thread is answered at a time and a
   second thread is told to send its request again when the first is done. Discord's `!bot` is
   owner-only, so it does not serve other people. Telegram has no bot routing. A shared crew
   serves teammates, who act with the owner's permissions and see one VM. The README SHALL say
   so and SHALL warn that "Share Slack access" lets people use the bot as the owner.
8. THE APP SHALL NOT claim that the Request desk's fixed templates protect against what a bot's
   own worker can do with Crew's default tools. The README SHALL say to keep the bot in
   Normal mode and to leave "Workers at once" at 1.

### Requirement 23: The regression keeper (optional)

**User story:** As the owner, I want a bot that keeps listed scenes frame-identical across
renders, if that costs little once history is keyed by commit.

#### Acceptance criteria

1. THIS requirement is optional and is the first thing to cut. WHEN it is cut, nothing else
   refers to it.
2. THE OWNER SHALL accept a baseline with a button on a History row (owner only); no tool
   accepts a baseline. A baseline holds the scene key, the commit, the recording ref and the
   sha256 of the decoded frames' `framemd5` output, with the ffmpeg version.
3. `art98_check(scenes)` SHALL render each listed scene at the worktree's HEAD (through the
   queue), compute the same hash, and answer per scene `same` or the first differing frame and
   the commits since the baseline that touched the scene, its helpers, `states/` or `assets/`
   (`git log baseline..HEAD`). It SHALL NOT replay or bisect, and SHALL say when the ffmpeg
   version differs from the baseline's.
4. `bots/art98-keeper.kirobot` SHALL follow Requirement 21.1 and 21.2, with one nightly message
   cron, paused.

### Requirement 24: Every setting lives in one place, and secrets are kept apart

**User story:** As the owner, I want one list of settings I can read and change in one tab, with a
check for each, and I want the VM token and the render server's headers kept out of every file,
log and page that is not meant to hold them.

#### Acceptance criteria

1. THE APP SHALL define every setting once, in `config.FIELDS` (key, kind, default, range or
   choices, group, how a change applies, secret or not). The Settings tab, `GET /settings`,
   `art98_status`, the README test and `setup.configSchema` in `app.json` SHALL all come from or
   be compared with that one table. A test SHALL fail when `app.json` and the table differ.
2. A SECRET setting (`vm_token`, `render_server_headers`) SHALL be stored only in `secrets.json`
   in the data folder, created with mode 0600. It SHALL NOT be written to `config.json`, a
   result, a log line, an error, a history entry, a sidecar, a response or the page. The API
   SHALL show it as `{"set": bool}` (the headers also list their names, never their values).
   An empty value SHALL clear it. A plain copy found in `config.json` SHALL still work, SHALL be
   listed as a problem, and SHALL be moved to `secrets.json` when the backend starts or a setting
   is saved.
3. THE APP SHALL redact every secret value, including each header value, wherever it redacts the
   token. A test SHALL send known values through every error path of the render server client and
   the routes, and assert none appears.
4. THE SETTINGS tab SHALL group the settings, mark secrets write-only, and offer a Check button
   per group: art98 checkout found, VM reachable, scenes repository is a git repository, render
   server reachable. Each check SHALL answer in one plain sentence, with what to do when it
   fails, or "not needed" when it does not apply. A check SHALL run only when the owner presses
   it, and only for the owner.
5. A setting SHALL say how it applies: `now` (read at each call), `page` (when the page reloads)
   or `restart` (`art98_dir`, only when it names another checkout than the one this process has
   already loaded, because Python keeps the first import). WHEN a restart is needed THE PAGE SHALL
   say so and offer `POST /restart` (owner only), which ends the backend so that Crew starts it
   again; an agent session's tools restart with a new chat.
6. Crew 0.14.0 offers an app no settings screen and no vault: `setup.configSchema` is parsed but
   shown nowhere, `kirocrew app config` edits `config.json` without checks, and an app's
   `secret://` value reaches its process as literal text. THE APP SHALL therefore keep its own
   screen and its own secrets file, and SHALL still declare `setup.configSchema` so that a later
   Crew can show it.

### Requirement 25: Rendering on a 98artware-server

**User story:** As the owner, I want to send a scene to my render server and get the MP4 back,
filed against the commit like a local render, when I have no VM on this PC.

#### Acceptance criteria

1. THE SETTING `render_target` SHALL be `local` (default: today's behaviour) or `server`. WITH
   `server`, `render_server_url` (https, or http for localhost only, no user name or password, no
   query) and `render_server_headers` (secret) SHALL name the server.
2. WITH `server`, `art98_render` and the page's Render button SHALL send the scene file as one
   multipart `scene` (and `name` for the class) to `POST /render`, poll `GET /jobs/<id>` until
   `done` or `failed`, download `GET /jobs/<id>/video` into the media folder under the commit's
   first 12 characters, write the sidecar and the history line as a local render does, and
   return the same job states. The GIF is made with ffmpeg when it exists.
3. A REMOTE render SHALL NOT need `allow_render` (no scene Python runs on this PC) and SHALL NOT
   use the local queue or mark the VM busy. THE OWNER'S approval of the exact script, the clean
   tree and the commit key SHALL apply as for a local render, and the approval message SHALL say
   the script goes to the server's host.
4. THE CLIENT SHALL follow no redirect, send the headers to that host only, time out each request
   (60 s) and the whole render (`render_timeout_s`), accept only an MP4 (`ftyp`) and a JSON reply,
   and answer with a sentence that names the host and never a header value, for these codes:
   `remote_unreachable`, `remote_refused`, `remote_redirect`, `remote_bad_reply`,
   `remote_failed` (the server's own error text) and `timeout`.
5. THE SERVER takes one file. A scene that imports another file of `scenes/` SHALL be refused
   with `remote_helpers` naming the files, and a section render with `remote_section`; nothing is
   sent. THE APP SHALL NOT inline helper modules, because that could change what the script does.
6. WITH `server` and no art98 checkout, THE LIVE-DESKTOP TOOLS (`art98_screenshot`, `click`,
   `type`, `key`, `windows`, `open`, `revert`) SHALL answer code `no_local_vm` with the sentence
   "The live desktop needs a local art98 VM. Renders go to <host>." and make no call, and
   `art98_status` SHALL show `target.live` as false without a problem.
7. THE PAGE SHALL then show the live view as "Live view not available: renders go to the render
   server" (not as an error), turn Revert off with the reason, and replace the VM checklist with
   the render server item.
8. THE APP SHALL NOT call any real server in a test. Tests use a fake server in the test
   process: success, failure with an error, timeout, a refused redirect, and headers sent and
   never logged.

## Defaults chosen

Each item is a choice I made where the request left it open. Overturn one by telling me the
number. "Where" says what changes. Items 1 to 26 are from round 1. Round 2 changed 2, 6, 9, 19,
20, 21 and 26 (each says so) and added 27 to 48.

1. **Name and identity.** App name `art98`, display name "Artware98", version `0.1.0`,
   author StanLukuvka, MIT, Linux only (`platform.os: ["linux"]`), `minKiroCrewVersion` 0.14.0.
   The MCP server is `desk`, so Crew registers it as `art98:desk`. Where: `app.json`.
2. **Agent names.** `art98-director`, shown as "Scene director", for the owner's chats. Round 2
   adds `art98-studio-worker` and `art98-desk`, the kits a bot's workers take. Where: `agents/`,
   manifest, README.
3. **Tool names keep the `art98_` prefix**, as the Hermes plugin has them, though Crew already
   namespaces them under the server. It keeps the model's tool list unambiguous and lets the
   skills be written once. Where: `art98_crew/tools.py`, skills.
4. **art98 is reached by importing `<checkout>/core` into Crew's Python for the desk actions**,
   and by a `python -m art98.cli render` child for renders. `uv run --project` is used for renders
   when `uv` is on PATH. Comparison and reasons: design.md "How the app reaches
   art98". Where: `art98_api.py`, `render.py`.
5. **The token is the `vm_token` setting** (stored in Crew's app config, never returned by the
   app's own API), or art98's own `[vm] token_file` outside `work/`. The app never falls back to
   `work/vm.token`. Where: `config.py`, `art98_api.py`.
6. **Render has two gates.** `allow_render` is off by default and covers every render path. On
   top, `render_approval = owner` (the default) means an agent's render needs the owner's
   approval of that exact script on the dashboard. `off` is what the cron needs. Round 2: the
   Request desk's fixed templates need neither, because they are app-owned code; they have
   their own gate, `allow_requests`. Where: design.md "Render", "Request templates".
7. **`allow_win32` is off by default**, as in the plugin.
8. **No desk setting.** The app always drives the art98 VM; the fake desk is a test double only
   (it was a `desk = "demo"` setting until the demo removal). The plugin's `desktop` (blank or stock revert) setting is dropped:
   a revert always restores `ready`, and a scene chooses its own `desktop`.
9. **Round 2: scene scripts live in a git repo, everything else in Crew's app data folder.**
   The repo holds `scenes/`, `states/`, `assets/`. The data folder holds `recordings/`
   (filed by commit), `screenshots/`, `prompts.txt`, `history.jsonl`, `approvals.json`,
   `activity.json`, `projects.json`, `captures.json`, `queue.json`. The plugin's `host_folder`
   (Open in VS Code links) is dropped; Crew runs on the same machine and has its own file
   viewer.
10. **The UI is plain ES modules and CSS, with no build step**, written with `createElement`
    (like Crew's own demo app), served from `ui/`. No Node is needed to install. Node is only
    used, when present, to run the UI's pure-logic tests.
11. **No root `pyproject.toml`, `requirements.txt`, `setup.py` or `package.json`.** Crew's
    registry build step would run `pip install .` or `npm install` on them. Tooling lives in
    `pytest.ini` and `ruff.toml`, and the hook runs `uv run --no-project --with pytest --with ruff`.
12. **The live view polls**, 250 ms over VNC and `live_interval_ms` for screenshots, because
    Crew's proxy cuts a normal response after 30 s. VNC is used when art98 reports a VNC port.
13. **Two Command Bar rows, one session control, one side-panel tab, one cron.** The session
    control is the first thing to cut if the run is short.
14. **The cron runs at 03:00 local time and ships paused.** It needs `render_approval = off`.
15. **Prompts for the cron** are 12 starter lines in `prompts.txt`, picked by date, editable on
    the Settings tab.
16. **Delivery of videos uses Crew's `file_send`.** The app adds no delivery code.
17. **Tools I left out**: a drag tool, `set_state`, live recording (art98 has none), and a
    generator that writes a scene from the action log. The skill teaches the mapping instead.
    They are listed in design.md "Open questions" with a recommendation.
18. **The action log** is in memory, per MCP process, cleared by a revert, 200 entries.
19. **Limits**: 300 characters per `art98_type`, 256 KB per scene, 5 s wait for a busy VM on an
    action, 10 s on a revert, 90 s default and 100 s maximum wait inside one render call, 900 s
    render and combine timeout. Round 2 adds: 20 s per git call (60 s for push), 1 MiB of git
    output, 200 KB per diff, 72 characters per commit summary, 5 queued requests, 20 requests an
    hour, 4 an hour per requester, 180 s per request render, 8 MB per request GIF.
20. **Round 2: a recording is replaced only by a render with the same key** (commit, scene,
    section), and the result says `replaced`. A scene save may replace a clean, committed file,
    because the old text stays in history; it refuses a file with uncommitted changes. The
    `overwrite` argument is gone.
21. **No delete.** The app deletes no recording, scene, commit, branch or worktree, and rewrites
    no history. The owner clears old recordings in the file manager. (The one exception is a
    request's scratch folder, which the app made for one render.)
22. **`agentReadOnlyDirs` and `credentialMasks` are not used.** Both would also hide the folder
    from the MCP server, which runs in the same sandbox as the agent (not verified). The token
    is therefore readable by an agent that has file tools. The director has none.
23. **The owner gate on the backend is the signed principal**, not a password: `owner-session`
    only, for every route that changes anything.
24. **Win98 look**: palette, bevels and font stack as in Requirement 13, drawn fresh in CSS.
25. **The repository's hook** is a small Python script (`.kiro/scripts/hooks.py`) in the style of
    art98's own, run on Stop.
26. **No commits to the app's own repository.** Kiro does not commit, push or install the app
    into Crew unless asked. Round 2 clarifies: the app commits into scenes repos as its job, and
    its tests do that in temporary repositories; the hook that blocks `git commit` guards
    Kiro's shell commands only.

### Round 2 defaults

27. **Where the repo lives.** `scenes_repo` if set; else, for a chat in a folder that is in no git
    repository, `~/art98-scenes/<folder>-<8 hex>`; else `~/art98-scenes/default`. "Per Crew
    project" means per working folder. Where: `repo.py`, Settings.
28. **Layout.** `scenes/` holds scenes and helper modules together (art98 puts that one folder
    first on `sys.path`); states and assets sit beside it and scenes name them as
    `../states/x.json` (art98 looks beside the scene first). The research's top-level `helpers/`
    folder would not import, so it is not used.
29. **Commits.** `scene <name>: <summary>`, `Start scenes repo`, `edits outside art98 (<n>
    files)`, `Revert "<subject>"` (git's own). The machine's git identity; `art98
    <art98@localhost>` in the repo's own config only when git has none. No trailers.
30. **Uncommitted changes at render time: refuse.** An agent gets `dirty_tree`; the owner's
    button becomes "Commit and render". Nothing is ever rendered from an uncommitted tree, so
    every recording has a real commit.
31. **Recordings are filed by commit** (`recordings/<sha12>/...`) with a sidecar `.json`, and every
    render also writes a GIF (the `gif_quality` preset, `medium` by default: 10 fps, 50 %, 128 colours), so the Takes
    tab can put a diff next to a GIF. Videos and GIFs are never in git.
32. **Section captures are not committed** (ignored): they hold copies of pictures and are
    rewritten by every full render. The app adds one check art98 lacks: a capture is stale when
    a helper module or a class-level statement changed since the full render.
33. **No destructive git, in code.** One allowlisted runner; `reset`, `rebase`, `restore`,
    `clean`, `stash`, deletes, force and `+` refspecs are refused and tested. `revert` and
    `merge --ff-only` are the only history-changing commands, both owner-only.
34. **Push is opt-in** (`remote_url`, empty by default) and only the owner's click with a confirm
    dialog. No tool pushes. Credentials are the owner's own git setup; the backend's minimal
    environment may not have `SSH_AUTH_SOCK`, so the README says to push from a terminal if
    that fails.
35. **Tools find the worktree by the server's working directory**, which kiro-cli sets to the
    session's project. A Crew Bot's worker is moved into its worktree only when its brief names
    a path in the repo, so the Studio rules make that the first line of every brief. The
    optional session-label variable is not used: on kiro-cli it is left off a server that
    declares `autoApprove`.
36. **The owner picks the take, not the bot.** The research had the bot merge to `main`; `main`
    is checked out in the owner's checkout, so a Bot's worktree cannot, and merging is the
    owner's click (`merge --ff-only`). Takes are branched from `main` and written one after
    another.
37. **Bots ship as `.kirobot` files**, built by `tools/build_bots.py` from plain folders and
    checked by Crew's own reader. Round 1's single agent becomes three, the single MCP server
    two (`desk`, `requests`), and `art98_help` carries the skills' text in case "Add abilities"
    copies the server but not the skills.
38. **What an import does** (read from source): the bot starts in Normal, crons arrive paused,
    `keyResults` are not imported, `agent.json` may not hold MCP servers or skills, and a
    skill folder is written to the bot's own workspace. So the file carries rules, the goal, two
    message crons and one skill, and the README carries the rest as clicks.
39. **Studio bot**: "Workers at once" 1, Normal mode, Heartbeat off, the Weekly report on, two
    paused schedules (Monday brief, Friday check-in). The check-in is a chat message with a diff
    stat, the GIF and the commit per take, and the Takes tab shows the real diff beside the GIF.
40. **Request desk reach**: Slack channel bot (`!channel bot art98-desk`), documented; a shared
    crew, documented and not tested here (it needs IAM Identity Center); Discord `!bot` is
    owner-only, so no; Telegram has no bot routing in 0.14.0.
41. **Four templates**, base programs only: `notepad-says`, `message-box`, `calculator`,
    `paint-doodle`. Fields are validated data in a `fields.json`; templates never evaluate them.
42. **The VM queue is a file** (`queue.json`) that waiting processes poll, ordered by priority
    (owner, request, cron) then arrival. The requester id is advisory: the bot passes it, and a
    cap on the whole queue backs it up. Crew's own channel rule (one thread at a time) comes first.
43. **Not used**: the wake route and "App tools in bot chats" (a wake only reaches the
    conductor, which has no app tools without that preview, and the preview is off on LTS),
    `proposeCrewmate`, and Crew's `isolate: "worktree"` runs (parallel takes add nothing with one
    VM, and a bot worker's right to start them is not verified).
44. **The regression keeper is optional** and the first cut: owner-accepted baselines, a check
    that renders and compares frame hashes, `git log` for suspects, no replay and no bisect.
45. **Delivery**: five stages (base app and scenes repo, MCP tools, dashboard, bots, extras),
    each ending installable with green tests. The cut order is in tasks.md.
46. **Agents carry skills as `resources: ["skill://..."]`** because Crew's agent checker rejects
    a top-level `skills` key. The exact URI form is not verified; `art98_help` is the fallback.
47. **GIF delivery to chat** is a copy in `art98-out/` in the worker's working directory (never
    inside a code repository), because Crew embeds an image in a reply only from the session's
    working directory. `file_send` without a channel goes to the owner's Slack DM, so the desk
    does not use it.
48. **Using a take.** "Use this take" is a fast-forward only. When `main` moved on,
    the answer says so, and the owner asks the bot for a new take or merges by hand.
