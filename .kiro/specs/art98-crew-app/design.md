# Design: Artware98

## Overview

The app is three kinds of process around one shared VM, plus a browser UI. Round 2 adds a git
repository for scene scripts (the "scenes repo") and two bots that use it:

```
 Crew chat (art98-director) | a Bot's worker           Crew dashboard (browser)
 (Studio bot, Request desk)   |                           |  /apps/art98/ui/*.mjs
        |  MCP over stdio     |                           |  /apps/art98/api/*  (Crew's reverse proxy,
        v                     v                           |   signs every request)
 [1] MCP servers "desk" and "requests"  (one of each per    |
      session, spawned by kiro-cli, Crew's Python 3.12;     v
      cwd = the session's project = its worktree)
        |                                              [2] backend  (one, spawned by the gateway)
        |  import <checkout>/core   (in process)             |  import <checkout>/core   (in process)
        |  python -m art98.cli render  (child) ---+          |  python -m art98.cli render  (child)
        v                                         v          v
 +--------------------------------------------------------------------------+
 | art98 VM service (docker/podman container, started by the owner)       |
 |   one client at a time: the control connection IS the lock              |
 +--------------------------------------------------------------------------+
        ^                                         ^
        |  data folder: config.json, recordings/<sha12>/, screenshots/,     |
        |  prompts.txt, history.jsonl, approvals.json, activity.json,       |
        |  projects.json, captures.json, queue.json                          |
        |  (shared by [1], [2] and the render children)                      |
        |                                                                    |
        |  scenes repo (git): scenes/ states/ assets/  - one main checkout,  |
        |  plus one linked worktree per Crew Bot, each on its own branch     |
```

Rules the design is built on:

- **One seam to art98.** `art98_crew/art98_api.py` is the only module that imports art98. Every
  other module talks to a `Desk` (look and act) or a `Renderer` (play a scene). Both have a fake.
- **Attach briefly.** Every desk action is one `with attach(...)` block that ends in a release.
  Nothing holds the VM between two tool calls.
- **Files are the coordination.** The MCP server, the backend and the render children share
  nothing in memory. They share the data folder, with locks where two writers can meet.
- **Gates are decided in one place** (`gates.py`) and checked by the MCP tools, the backend and
  the render runner alike.
- **Scenes are commits.** `art98_save_scene` commits, a render is filed under the commit it ran
  from, and history is keyed by commit. Videos and GIFs stay out of git.
- **One seam to git.** `art98_crew/gitcmd.py` is the only module that runs git. It allows a short
  list of commands and refuses the destructive ones, so "never reset, force or rewrite" is a
  property of the code and is tested.
- **One queue for the VM.** Every render takes its turn in `queue.json`, whoever asks.
- **People other than the owner get templates, not Python.** The Request desk runs app-owned
  scene files with the requester's text as data.

## What this design rests on

### What I checked, and where

Kiro Crew 0.14.0, in `~/.kiro/crew-venv/lib/python3.12/site-packages/kiro_crew/`:

| Question | Where I looked | What I found |
| --- | --- | --- |
| Which Python starts an app's MCP server, and with what | `apps/bridges_mcp.py` (`resolve_stdio_command`, `_resolve_app_launcher_arg`), `apps/interpreter.py`, `platform_compat_runtime.py` (`isolated_python_argv`) | A bare `python3` becomes an absolute interpreter: the app's `.venv/bin/python3` if a probe says it works, else Crew's own `sys.executable` (3.12 here). A relative `.py` argument is anchored to the app root. `-s` (no user site) is added in some cases (`isolated_python_argv`). A `requirements.txt` would be provisioned with `pip install --target`; the app has none. |
| Is the `mcp` SDK there | `site-packages` listing; `mcp_shared.run_mcp_stdio_loop` | No `mcp` package. Crew's own servers use a hand-written stdio loop (`protocolVersion` `2024-11-05`, in `mcp_shared_listing.py`). The app writes its own, stdlib only. |
| How tool results carry images | `mcp_gateway/image_budget.py`, `acp/_dispatch_parts/tool_result_events.py` | A tool result's `content` may hold `{"type": "image", "data": <base64>, "mimeType": ...}`. Crew downscales an image over 2000 px on a side or 5 MiB, and Pillow is installed. A 1280x1024 PNG passes unchanged. |
| Does the MCP server run in the sandbox | `mcp_secrets.py` docstring, `apps/credential_masks.py` | The docstring says Crew's own servers run "directly inside the agent sandbox". A file an app masks is hidden from them. I did not run an app server to confirm for a third-party app. |
| Where an app's config and data live | `apps/manager_records.py` (`app_dir`, `app_data_dir`), `apps/routes_listing.py` (`handle_app_config`) | `<Crew home>/apps/<name>/data/`, with `config.json` and `config.json.lock` (an exclusive `flock` that backends hold across read-modify-write). `PUT /api/apps/<name>/config` replaces the file; `kirocrew app config <name> set` sets one key. |
| What a spawned backend gets | `apps/backend.py` (spawn env), `apps/registry_pipeline/subprocess_env.py` (`_SAFE_ENV_KEYS`) | `PORT`, `KIROCREW_APP_NAME`, `KIROCREW_HOME`, `KIROCREW_PROXY_SECRET`, and `PATH`, `HOME`, `LANG`, `XDG_RUNTIME_DIR`, `TMPDIR` among the safe keys. `PYTHONPATH` passes too. |
| How the proxy signs | `apps/routes_proxy.py`, `apps/proxy_auth.py` | `X-KiroCrew-Proxy: <ts>:<hmac>` over `ts:METHOD:target:sha256(body)`, `target` being the raw request target the backend sees (`/api/x?y=1`). Also `X-KiroCrew-Proxy-V2` with a nonce, and, when `backend.signedPrincipal` is true, `X-KiroCrew-Principal`. Request headers such as `Range` pass through; response headers other than hop-by-hop ones are returned as sent. The total time for an ordinary response is 30 s; only `text/event-stream` is exempt. |
| Who counts as the owner | `routes_proxy._proxy_principal` | `owner-session` only for a dashboard cookie session that is the owner and not a `?token=` link. `agent-tool` is checked first, so an agent can never inherit the owner's trust. |
| UI contracts | `static/dist/apps/demo-app/ui/*.mjs`, `static/dist/vendor/kirocrew-app-sdk.d.ts`, `apps/manifest_contributes.py`, `apps/routes_static.py` | A page module's default export is a React component; `React` and the SDK come from `window.__kirocrew_modules`. A session control's default export is a component taking `{session, onClose}`. `ui.entry`, `entryPoint` and `entry` are relative to the app's `ui/` folder (not the app root, as the docs say). A UI file is capped at 8 MiB; the extensions served include `.mjs`, `.js`, `.css`, `.json`, `.svg`, `.png`. `AppApi.raw(path)` returns a `Response`. `useAppInfo().session` is set in a side-panel tab. |
| Manifest limits | `apps/manifest_contributes.py` | At most 8 panel tabs, 2 session controls, 20 commands. A command's `agent` must name one of the app's own agents. `statusPath` is a path inside the backend and gets `?session_key=`; it answers `{state: ok|warn|none, tooltip}`. |
| What a git-URL install does | `apps/git_install.py` | Clones with the operator's own git, then installs the folder "like any local directory". No build step. The registry install (`apps/registry.py`, `_build...`) does run `npm install` or `pip install .` on a root `package.json`, `pyproject.toml`, `setup.py` or `requirements.txt`. |
| What a local install copies | `apps/manager_tree.py` (`_COPY_IGNORE`) | Everything except `node_modules`, `.git`, `__pycache__`, `.venv` and Crew's own files. `.lad/` would be copied. A `data/` folder in the source is Crew's. |
| Delivering a file | `mcp_tools/catalog/messaging.py` (`file_send`) | `file_send(path, description?)` copies to the outbox, links it on the dashboard, and sends natively to a linked Telegram, Discord, WeCom or Feishu chat; Slack when its identity allows. Video is an allowed binary type. |
| Cron fields | `apps/manifest_sections.py` (`CronEntry`) | `name`, `every` or `cron_expr`, `agent`, `message`, `persistent_session`, `silent`, `timezone`, `enabled` and more. |
| Agent spec and refs | `agent_spec_schema.py`, `apps/builtins/mochi/agents/mochi-bg.json` | Fields as in "Agent". An app's own MCP server is referred to as `@<app>:<server>` (`@mochi:mochi`). Core tools as `@kirocrew-core/<tool>`. |

Two things I ran (read-only, in the Crew venv, nothing installed): the manifest in "Manifest"
below went through `AppManifest.from_dict(...).validate()` and returned no errors, and the agent
spec in "Agent" went through `agent_spec_schema.check_spec(...)` and returned none.

art98, at `core/art98/` on branch `dev` (the checked-out branch is `spec/desktop-options`, and
`git diff --stat dev HEAD` shows only spec and experiment files differ, no code):

| Question | Where | What I found |
| --- | --- | --- |
| How a client attaches | `container/service.py` | `attach(settings=None, *, revert=True, wait=0.0)` is a context manager that yields a `Session` (`.vm` a `RemoteVM`, `.bridge` a `Bridge`) and closes it in `finally`: "the server ejects, drops the relay, pauses, frees the lock". `Busy`, `NotRunning`, `Unhealthy` are `ServiceError`s. `wait` retries only `Busy`. `status(settings)` takes no lock and returns `running, busy, paused, snapshots, started_at, vnc, image_stale, container`. |
| Where the socket is | `container/compose.py` (`socket_dir`) | `$XDG_RUNTIME_DIR/art98/vm-<hash of work path>/serve.sock`, or a folder under the temp dir when `XDG_RUNTIME_DIR` is unset. So the client must run with the same `XDG_RUNTIME_DIR` and resolve to the same work path as `art98 vm start` did. |
| Where the token comes from | `service._token` | `Settings.token`, else `ART98_TOKEN`, else the token file, which is `work/vm.token` unless `[vm] token_file` says otherwise. |
| Settings | `settings.py` | `load()` finds `art98.toml` from the current directory upward. `Settings` is a frozen dataclass with `token`. |
| Keys and clicks | `actions/keyboard.py`, `guest/win32.py`, `actions/pointer.py` | `key_chord`, `char_chord`, `KEY_HOLD_MS`, `KEY_SETTLE`; `mouse_button(guest, button, down)`, `screen_size`, `cursor_pos`; the pointer uses `SetCursorPos` and `mouse_event`. |
| Rendering | `cli.py` | `art98 render FILE [SCENE] -o OUT [--section NAME] [--wait S] [--gif ...]`; one `error:` line on failure ending in `(file.py:LINE, in func)`; `python -m art98.cli` works (`if __name__ == "__main__"`). The CLI reads `art98.toml` from the working directory. |
| Scene API | `docs/scenes/scene-api.md`, `animations.md`, `anim/__init__.py` | `output_fps`, `desktop` (`"blank"` default, `"stock"`), `state`, sections, `claim`, tracking, the programs and animations the skill lists. |
| What "done" means for the VM | `docs/design/decisions.md` section 6 | The control connection is the lock; a killed client frees it at once on a Unix socket, in about a minute over TCP. |
| `legacy.py` | `core/art98/legacy.py` | Keeps old private names alive only for the Hermes plugin, and says to delete it when the plugin is re-vendored. The app does not use those private names. |

The Hermes plugin (github.com/StanLukuvka/98artware-hermes): I read every file. "Hermes plugin
mapping" below says what carries over.

### Where the docs and the source disagree

| Topic | Docs say | Source says | The app follows |
| --- | --- | --- | --- |
| Proxy signature header | `X-Crew-Proxy`, over `/api/path` | `X-KiroCrew-Proxy` (and `-V2`), over the raw target with query | Source; accepts the docs' header name too |
| `ui.entry` base | "relative to app root" | relative to `ui/` | Source: `ui/index.mjs` is `"entry": "index.mjs"` |
| Install builds the app | "runs the build step, then copies" | Only the registry install builds; `kirocrew app install <url or folder>` does not | Source, and the repo has no root build file anyway |
| Permissions | `permissions.api` entries | The shipped apps use the prefix `/apps/<name>/api` | `["/apps/art98/api"]` |
| Bots an app imports start in Normal | `bots-manage-bots.md`: "except bots imported by an app" | The `crewmate.import` card creates every imported bot with `approval_mode: "normal"`, whoever raised it (`change_card_catalog_plans._import_preview`); the app path is off anyway (`apps/crewmate_sdk.py`: `PREVIEW_ENABLED = False`) | A bot the owner imports from a file starts in Normal |
| `keyResults` in a `.kirobot` | The research said `goals.json` carries them | `crewmate_import_params` lists `keyResults` in `not_imported`; no apply step writes them (I ran the reader on a test bundle, in memory) | The file carries `longTerm` only; milestones come from chat |
| The Crewmates preview | `bots.md` still says Settings, Developer, Feature Previews, Crewmates | `FEATURE_PREVIEW_FLAGS` in 0.14.0 has no such flag | No preview to turn on for bots. Only `bot_chat_app_tools` exists, and the app does not use it |
| Discord `!bot` for other people | Research: "details unverified" | `discord/commands.py` and `session_resume.py`: "owner only" | Discord does not serve the Request desk |

### Round 2: the research on bots, checked against 0.14.0

The research (`additions.md`, "Bot-centred additions") was written by another agent. I read the
files it cites in `~/.kiro/crew-venv/lib/python3.12/site-packages/kiro_crew/`, plus a few it
does not, and ran the bundle reader on a test bundle held in memory (no file written, nothing
installed).

| Claim | Verdict | What the source says |
| --- | --- | --- |
| An app cannot create a bot: `ctx.crewmate` is always `None` | Confirmed | `apps/crewmate_sdk.py`: `PREVIEW_ENABLED = False`, "Off until the dashboard lists and cancels `app:` cards" |
| No manifest field and no template for bots | Confirmed | `AppManifest` has no bot field; `dashboard_templates/` lists built-in pages only |
| A `.kirobot` is a zip with `kirobot.json`, `agent.json`, `rules.json`, `goals.json`, `crons.json`, `skills/<name>/<file>`, `crons/<file>.py`, an avatar | Confirmed | `crewmate_bundle.py`. Caps: file 8 MiB, 64 entries, each JSON part 64 KB, each carried file 256 KB, a skill folder 1 MiB, 32 skills, 16 crons. A folder entry, a link, an encrypted entry or a repeated name is refused |
| A bundle never carries `allowedTools`, `autoApprove`, `permissions`, and refuses MCP servers | Confirmed | `_GRANT_KEYS`; `agent.json` may hold only `mcpServers`/`skills`, and any value there raises `needs_mate_config` ("this version cannot import MCP servers yet") |
| `goals.json` carries `keyResults` | **Corrected** | They are read, then reported as "Not brought over" |
| Imported bots start in Normal | Confirmed, and wider than the docs | The card's create step sets `approval_mode: "normal"` |
| Crons in a bundle | Refined | A message cron is created paused and bound to the new bot. A cron with a `script` is a code-execution import that needs the owner's acknowledgement, so the files here use message crons only |
| Skills in a bundle | Refined | Written to the new bot's own workspace, `.kiro/skills/<name>/`, behind the owner's project-skill trust. A skill `source` of `app:<name>` is shown on the card and not applied |
| A bot's conductor gets only Crew's own MCP servers | Confirmed | `mate_worker.conductor_mcp_servers` docstring. The one exception is the `bot_chat_app_tools` preview, which is off on LTS |
| Workers get an app's tools only through "Add abilities" | Confirmed, and answers an open question | `write_mate_config`: a new bot's worker is "the source-defined worker exactly, so neither the machine's `mcp.json` servers nor a template's prompt, servers, skills or limits reach it". `ADDITION_KEYS = ("prompt", "mcpServers", "resources", "skills", "allowedTools")` |
| Add abilities copies an app agent | Confirmed in part | An app agent is registered as `art98--art98-director.json` in `~/.kiro/agents` with the app's own servers merged in (`bridges_agents._own_mcp_servers`), so the copy has a launch line. Whether the picker lists it by its declared name is not verified |
| Add abilities copies the agent's skills | **Refined** | The copy reads `skills` and `resources`. Crew's agent checker flags a top-level `skills` key as unknown (`check_spec` on a test spec), so agents carry skills as `resources: ["skill://..."]`; the URI form is not verified |
| A bot gets its own worktree per repository on `crew/<slug>/<repo>` | Confirmed, with conditions | `crewmate_worktree.ensure`: one worktree per bot and repository, shared by all that bot's workers; made only when a path in the worker's message or its current project is inside the repository; needs at least one commit; cut from `origin/HEAD`, else `main`, else `master`, else `HEAD`; refused when the repository declares a checkout filter; skipped when the repository holds the bot's workspace |
| Workers start inside the worktree | Confirmed | `dashboard/crewmate_worktree_scope.scope_worker_turn` sets the worker slot's project before the first turn. The first message must name a path in the repo |
| Our tools can find that worktree | Confirmed by a comment, not run | `apps/bridges_mcp.py`: "kiro-cli spawns these servers under the session cwd". The worker's cwd is the worktree. Other harnesses: not verified |
| `spawn_run isolate: "worktree"` | Confirmed, not used | `subagent_worktree`/`crewmate_worktree.make_run_worktree`: detached HEAD, beside the repo, only under `agent.subagent_cwd_allowed_roots`. A conductor may not spawn (`conductor_spawn_refusal`); a worker's right to is not verified |
| An app can wake a bot | Confirmed, not useful here | `dashboard/app_bot_wake.py`: one hidden turn in the conductor's thread with a fixed line, 20 wakes per window, 10 held refs. The line says "if you have this app's tools, read the messages there", and the conductor has none without the preview |
| Slack: `!channel bot <name>` | Confirmed, with limits | `slack/channel_handler.py`: owner-only to set; only an open Bot chat answers; users must be allowed or shared users (`is_allowed_user`, `is_shared_user`); one thread at a time, a message from another thread gets "answering another thread, send this again when it is done"; busy includes the bot's workers still running |
| Slack `!bot` join | Confirmed | `slack/bot_chat.py`: one Slack thread per Bot chat |
| Discord `!bot` serves others | **Corrected** | Owner only |
| Telegram | Confirmed: none | No bot routing in `telegram/` |
| Shared crews | Confirmed in the changelog, not the docs | `CHANGELOG.md` 0.14.0: "with Shared Crew on a teammate can use Bots, Bot Dashboards, apps and settings like the owner". `shared-crews.md` says everyone has the same machine access and needs IAM Identity Center; it never mentions bots |
| "Share Slack access" | New, important | Changelog 0.14.0: people you add "use the Crew's Slack bot as you, run `!bot`...". They act as the owner |
| `file_send` in a bot chat | New | It sends to the owner's Slack DM unless a `channel` is given; an image appears inline in a reply only when written as `![alt](/abs/path)` from the session's working directory |
| The bot merges the take to `main` | **Corrected** | `main` is checked out in the owner's checkout, and git refuses to check a branch out twice. The owner's click does the merge |
| Section captures sit beside the scene as `<stem>.<Scene>.sections/` and art98 refuses stale ones | Confirmed | `anim/renderer.py` line 162; `scene-api.md` "What makes a capture stale" |
| art98 does not track helpers or class attributes | Confirmed | Same page |
| Layout `scenes/ states/ assets/ helpers/` works | **Corrected** | `cli.py` line 154 puts the scene's own folder on `sys.path`, so helpers must sit in `scenes/`. `Scene._find_state` looks beside the scene file, then in the working directory, so states are named `../states/x.json` |
| States pin files by sha256 | Confirmed | `state.py`: "relative to the state file, and their hash must match" |
| The conductor hands work over with `session_create` / `session_send` / `session_read_message` | New | `subagent_parts/agent_policy.conductor_spawn_refusal` text. The brief is the first message, which is what the worktree scope reads |

Things I could not settle are in "Not verified".

## How the app reaches art98

### What Crew gives an app process

- **MCP server.** `kiro-cli` spawns it per agent session, from the manifest's `command` and
  `args`, with a working directory the app does not choose (the session's), and, per a comment
  in `resolve_stdio_command`, a stripped environment. The interpreter is Crew's Python 3.12.
  There is no `mcp` package and no art98.
- **Backend.** The gateway spawns it once, with `minimal_env()`: a short list of safe variables
  plus `PORT`, `KIROCREW_HOME` and `KIROCREW_PROXY_SECRET`. Same interpreter rule.
- **art98.** Needs Python 3.11 or newer, has no runtime dependencies, is "run from a checkout
  with `uv run`", and its CLI has `render`, `ping`, `vm start|stop|status`, `up`, `setup`,
  `doctor` and `serve`. It has no screenshot, click, type or key command.

### The three ways

| | A. Import `<checkout>/core` in the process | B. `uv run --project <checkout>` | C. The `art98` CLI |
| --- | --- | --- | --- |
| Covers screenshot, click, type, key, windows, open, revert | Yes, through `attach()` | Only through a helper script the app would ship and run per call | No: the CLI has `render`, `ping` and `vm status` |
| Cost per tool call | None after the first import | `uv` start, Python start, an `attach` in a new process: hundreds of ms | A process per call |
| Needs `uv` on PATH under Crew's stripped environment | No | Yes. `~/.local/bin` is not on a minimal PATH | `art98` is not installed; it needs `uv` too |
| Side effects in the checkout | `__pycache__` unless disabled (the app disables it) | `uv run` makes `.venv` and may sync the dev group (network); `--no-dev --frozen` limits it | Same as B |
| Python | Crew's 3.12, which meets art98's 3.11 floor | The checkout's `requires-python` | Same as B |
| Errors | Typed: `Busy`, `NotRunning`, `Unhealthy`, `Art98Error` | One text line to parse | One text line to parse |
| Release of the VM | `with attach()` in the process | The child's exit closes the socket | Same |
| Isolation of scene code | None, so never use it for scenes | Separate process | Separate process |
| Depends on | `art98.attach`, `container.service.status`, `settings.load`, `actions.keyboard`, `guest.win32` (the last two are internal modules) | Same, inside the helper | The documented CLI only |
| Testing with no VM | A small fake tree on `sys.path` | A fake script | A fake script |

### Recommendation

Use **A for status and every desk action** and **C, run as `python -m art98.cli render` under
Crew's Python, for renders**. Use **B for renders only** when `uv` is on PATH (no setting).

- A is the only way to reach screenshot, click, type and key, and it keeps the attach in a
  `with` block in the process that needs it. It costs nothing to start, needs neither `uv` nor
  the `mcp` SDK, and gives typed errors. Its risk is the two internal modules; the one-file seam
  and the contract test (Requirement 2.9) contain that.
- A scene is agent-written Python. It must never run in the MCP server or the backend, so a
  render is a child process, and the render command is art98's documented interface.
- `python -m art98.cli` with `PYTHONPATH=<checkout>/core` needs no `uv`, so it works in the
  stripped environment. `uv run --project` is better only if the checkout ever needs its own
  interpreter or a dependency, so it is a setting, not the default.
- Running the MCP server itself under `uv run --project` is not possible: Crew rewrites only a
  bare `python3`, and any other command is left as written, so it would need `uv` on a PATH the
  server may not have, and art98's environment has no MCP library.

### How the two environments meet

Crew's interpreter is Python 3.12 with no art98 on its path. art98 is pure standard-library
Python for 3.11 and later. The app inserts `<art98_dir>/core` into `sys.path` in its own
process, after checking that no other `art98` is loaded or would be found. That is the whole
join: no `pip`, no virtual environment, no copy. It uses whatever the checkout holds when the
process starts. The MCP server starts per chat session and the backend at enable, so a
`git pull` in the checkout reaches the app at the next session or the next
`kirocrew app disable` and `enable`.

If art98 ever adds a runtime dependency, the contract test fails (it asserts the checkout's
`dependencies` is empty) and `art98_status` lists it under `problems`. The answer then is a
worker process under `uv run --project` for desk actions too. That is not built (Open
questions).

### Starting an art98 call (the same in both processes)

```python
cfg = config.load()                       # settings, with defaults and problems
art = art98_api.load(cfg)                 # sys.path, conflict check, Python check; cached by path
with art.cwd():                           # chdir to client_dir or art98_dir under a lock
    settings = art.settings_load()        # art98.settings.load(): finds art98.toml from cwd
settings = art.with_token(settings, cfg)  # see "The token"
with art.attach(settings, revert=False, wait=5.0) as session:
    ...
```

- **Working directory.** `settings.load()` finds `art98.toml` from the current directory upward,
  and the socket folder is derived from the resolved work path. So the process changes into
  `client_dir` (or `art98_dir`) while it loads settings, under one process-wide lock, and every
  path the app uses is absolute.
- **`XDG_RUNTIME_DIR`.** The socket folder is under it, and a stripped environment may lack it.
  The app sets it to `/run/user/<uid>` when it is unset and that folder exists. If the socket is
  still not found, `not_running` carries art98's message, and the README points at the TCP
  transport as the fallback (art98 `docs/setup/config.md`, "Attach from another container").
- **Bytecode.** `sys.dont_write_bytecode = True` before the import.

### The token

1. `vm_token` set: `dataclasses.replace(settings, token=vm_token)` in process, `ART98_TOKEN` in a
   render child. art98's `_token()` then never opens a file.
2. `vm_token` empty and `settings.token_file` set (the owner's own `[vm] token_file`): art98 reads
   that file. The app first resolves `settings.token_path` and refuses with `no_token` if it lies
   inside `settings.work_dir` (the owner put the token back in `work/`).
3. Neither: `no_token`, and no attach. art98's fallback would read `work/vm.token`, which the app
   never touches.

The token reaches the app only through the Settings tab or `kirocrew app config art98 set
vm_token ...`, typed or pasted by the owner. The owner copies it from their token file; the app
and the agent do not.

## Processes and data

| Process | Started by | Lifetime | Touches the VM | Writes |
| --- | --- | --- | --- | --- |
| MCP server `desk` | kiro-cli, per agent session (the owner's chats and a Bot's workers) | The session | Yes, one attach per action | Scene commits in the session's worktree, screenshots, recordings (render, combine), history, activity, captures, queue |
| MCP server `requests` | kiro-cli, per Request desk worker | The session | Only through a queued render of a template | Per-request scratch, recordings, history, activity, queue |
| Backend | Crew gateway, at enable | Until disable | Screenshots for the live view (no wait), reverts, renders | Recordings, history, activity, approvals, config, prompts, projects, queue; owner-only git actions in a project's main checkout |
| Render child | Any of the above | One render | Holds the VM for the whole render | The output files, section captures beside the scene (ignored by git) |

Several MCP servers can run at once (two chats, a Bot's worker). Desk actions take turns through
the VM lock; an action that finds it held waits up to 5 s. Renders take turns through the queue
(see "The VM queue").

### The data folder

```
<Crew home>/apps/art98/data/
  config.json            settings (Crew's own file; lock file config.json.lock)
  recordings/            videos and GIFs, filed by the commit they were rendered from
    <sha12>/<stem>[_<Scene>][_<section>].mp4 | .gif | .mp4.json | .gif.json   (sidecar)
    combined/<name>.mp4  output of art98_combine
    requests/<ticket>.mp4 | .gif | .json                                       (Request desk)
  screenshots/           saved frames (.png)
  prompts.txt            the daily prompts, one per line (seeded from seed/)
  history.jsonl          one JSON line per render, keyed by commit
  approvals.json         {"version": 1, "approved": {"intro.py": ["<digest>", ...]}}
  activity.json          who holds the VM: {"pid", "kind", "name", "since", "source"}
  projects.json          {"version": 1, "default": "<id>", "projects": {"<id>": {"path", "default_branch", "created", "by"}}}
  captures.json          per worktree, scene file and class: commit and two digests
  queue.json             the VM queue and the recent durations
  baselines.json         (optional keeper) accepted baselines
  requests/<ticket>/     scratch for one request: scene.py and fields.json; removed after the render
  tmp/                   screenshot scratch files
```

`paths.data_dir()` answers, in order: `ART98_APP_DATA` (tests), then `KIROCREW_HOME/apps/art98/data`
when `KIROCREW_HOME` is set (the backend), then the `data/` folder of the app root (two levels above the launcher script) when the root's
folder is named `art98` and its parent is named `apps` (the MCP server, whose environment may be
stripped). It never guesses a path when none matches: it raises `no_data_dir`
and says to set `ART98_APP_DATA`.

Concurrency rules: `history.jsonl`, `approvals.json`, `projects.json`, `captures.json` and
`queue.json` are written under `fcntl.flock` on a `.lock` file beside them; history takes one
`write()` per line, the others an atomic replace. `activity.json` is replaced atomically.
`config.json` is read-modify-written under Crew's `config.json.lock`, which is the lock Crew's own
`PUT` holds.

## The scenes repo

This section answers the owner's round 2 direction: "a repo should be the working script
location, to allow native versioning and iterations."

### Where it lives, and how a call finds it (scenes storage)

Replaces the earlier rule (a repository per working folder, `scenes_root`, `scenes_repo` and a
four-source search). The review found that rule sent the director's save to a different
repository than the page showed. Approved by the owner after a design review.

There is one repository, `<data>/scenes`, made on the first save or the first page load. The
owner sees "versions" and "takes"; nobody sees a branch, a checkout or a dirty tree.

`repo.resolve(cwd, cfg, create, take)` returns a `Ctx(project, worktree, kind, branch, head)`:

```python
def resolve(cwd, cfg=None, *, create=False, take=None):
    project = ensure_project(create=create)            # <data>/scenes; made when `create`; registers; imports old repos once
    top, common = gitcmd.toplevel_and_common_dir(cwd)
    if top and main_checkout(common) == project.path:  # cwd is a checkout of this repository (a Bot's)
        base = Ctx(project, top, "main" if top == project.path else "linked", ...)
    else:                                              # any other cwd, in a repository or not, is ignored
        base = Ctx(project, project.path, "main", ...)
    return take_checkout(base, take) if take else base
```

- **The main checkout stays on `main`.** Nothing switches or checks out on it: `art98_switch`
  and every `switch` or `checkout` path are gone, and so is the `switch` entry of the allowlist.
- **A take is a linked checkout**: `git worktree add <data>/takes/<name> -b take/<name> <from>`
  (`from` is `main` or a commit). A Bot's take is `<prefix>/<bot>/take-<name>` in
  `takes/<prefix>.<bot>.take-<name>`. `take_checkout` finds the checkout of a take's version, and
  makes it again (`worktree add <path> <branch>`) when only the version exists (after Use this take,
  or after an import). `ctx.fields()` carries `project`, `worktree`, `branch` and `take`.
- **Tools** `art98_save_scene`, `art98_render`, `art98_read_scene`, `art98_media`, `art98_diff` and
  `art98_contact_sheet` take an optional `take` (default `main`) and act in that checkout.
  `art98_new_take(take, from)` replaces `art98_branch`. The `wrong_branch` guard stays: a worker whose
  call lands in another checkout than the `branch` its brief names is refused, so `main` is not
  written by a misplaced worker.
- **Renders run in the take's checkout**, so the section captures beside the scene file, the
  absolute state and asset paths and the stale-capture check (keyed by the real checkout path) work
  as before. Revert is `git revert` in the checkout it is given.
- **Nobody but the app writes in a checkout.** Leftover uncommitted changes in `scenes/`, `states/`
  and `assets/` (a crash) are reset by the next save, render, revert or use in that checkout
  (`restore --source=HEAD --staged --worktree` for the tracked folders, `clean -fdq` for untracked
  files, never `-x`, so section captures stay) and one line goes to the log. There is no
  `dirty_tree` and no `would_lose_changes`, no dirty banner and no Commit button.
- **One lock for the repository**: `art98.lock` in the common git folder (`git rev-parse
  --git-common-dir`), an exclusive `flock` taken by every write, so the backend and the MCP
  servers cannot race (a per-checkout lock would not stop a Use this take against a save).
- **Use this take** runs in the main checkout: `merge --ff-only`, else `merge --no-edit -m "Use take
  <name>"`, and on a conflict `merge --abort` and `merge_conflict`. Then `worktree remove --force`
  of the take's checkout; the take stays. **Discard take** (owner only, a confirm on the page)
  removes the checkout (`worktree remove --force`) and the take (`branch -D` of a take name only).
- **Existing repositories.** The app never commits into a repository of the owner's. `remote_url`
  is the Advanced setting **Sync with a git remote**, the remote the Push button uses. Fetching
  from it is not built.
- **Migration, once** (`repo.import_old_repos`, marker `<data>/scenes-import.json`, run by the
  first `ensure_project` after the update and by the backend at start): each repository in the old
  registry, and the one named in a saved `scenes_repo`, is fetched from its folder into the new
  repository (`fetch -- <folder> refs/heads/<a>:refs/heads/<b>`): its main version becomes the take
  `imported-<folder>` and each `take/<x>` becomes `<folder>-<x>`. A name already taken is skipped.
  One log line says what came in. The old folders are not changed. The saved `scenes_root` and
  `scenes_repo` are ignored with the existing one-line log (`config.migrate_removed`).
- `projects.json` holds the one repository (id `p-` plus 8 hex digits of the sha256 of the real
  path); `GET /projects` answers with it alone and a route given another id answers 404. History
  is read by commit, so renders of imported commits still show.

Creation, in order, all through `gitcmd`: `git init -b main`; write `.gitignore`, `README.md`,
`scenes/hello.py` and `states/clean.json` from `seed/`; set `user.name`/`user.email` in the repo's
own config only when `git config user.name` is empty; `git add` the files by name; commit
`Start scenes repo`.

### Layout and what is ignored

```
<repo>/
  scenes/<name>.py        scenes, and the helper modules they import (art98 puts this folder first on sys.path)
  states/*.json           hand-written states; they pin files by sha256
  assets/*                pictures and texts the states and props open
  README.md               three lines: what this is, "made by Artware98"
  .gitignore              *.sections/   __pycache__/   art98-out/   *.mp4   *.gif   .art98-tmp/
```

Committed: scenes, helpers, states, assets. A state names its files relative to itself
(`../assets/flower.bmp`), so a changed picture shows in `git diff` as a changed `sha256` in the
state, which is readable even though the picture is binary. Ignored: section captures (they hold
copies of the pictures and every full render rewrites them), bytecode, `art98-out/` (GIF copies
for chat), and any video or GIF. A scene says `state = "../states/clean.json"`, because
`Scene._find_state` looks beside the scene file first and the working directory second.

### The git runner (`gitcmd.py`)

One function, `run(worktree, args, *, timeout=20, env_extra=None)`, and nothing else in the app
starts git.

- **Fixed prefix**: `git -c core.hooksPath=<sink> -c core.fsmonitor=false -c core.editor=true -c
  commit.gpgsign=false -c protocol.ext.allow=never --no-pager -C <worktree>`. The sink is
  `/dev/null/art98-no-hooks` (not a directory, as Crew's runner does).
- **Environment**: `PATH`, `HOME`, `LANG`, `LC_ALL`, `TZ`, `TMPDIR`, `GIT_TERMINAL_PROMPT=0`,
  `GIT_OPTIONAL_LOCKS=0` for reads, `GIT_CONFIG_NOSYSTEM=1`. `GIT_DIR`, `GIT_WORK_TREE`,
  `GIT_INDEX_FILE` are never passed. Tests add `GIT_CONFIG_GLOBAL`.
- **Allowlist**, each with an argument checker (revs through `valid_rev`, paths through
  `valid_path` and always after `--`):

  | Command | Allowed forms |
  | --- | --- |
  | `init` | `-b main` only |
  | `add` | `-- <paths>` (scenes, states, assets, .gitignore, README.md) |
  | `commit` | `-m <msg> -- <paths>`, `--no-verify`, `--no-gpg-sign` |
  | `status` | `--porcelain=v1 -z -- <paths>` |
  | `diff`, `log`, `show` | `--no-ext-diff --no-textconv`, `--stat`, `--numstat`, `--name-only`, `--format=...`, `<rev>..<rev>`, `-- <path>`, `-n <limit>` |
  | `rev-parse` | `--show-toplevel`, `--git-common-dir`, `--git-dir`, `--abbrev-ref`, `--verify`, `<rev>` |
  | `for-each-ref` | `refs/heads` with `--format` |
  | `ls-files`, `check-ignore` | read only |
  | `config` | `--local --get`, `--local --list` (read), and `--local user.name/user.email` set at creation |
  | `worktree` | `list --porcelain` |
  | `branch` | `<new> <base>` (create only; no `-d`, `-D`, `-m`, `-f`) |
  | `switch` | `<existing>` or `-c <new> <base>`; on a clean tree |
  | `merge` | `--ff-only <branch>` |
  | `revert` | `--no-edit <commit>`; `--abort` after its own failure |
  | `remote` | `add origin <url>` and `get-url origin` |
  | `push` | `-- origin refs/heads/<b>:refs/heads/<b>` (no `+`, no `--force`, no `--all`, `--mirror`, `--delete`, `--tags`) |

- **Refused**: everything else, and in particular `reset`, `rebase`, `checkout`, `restore`,
  `clean`, `stash`, `cherry-pick`, `tag`, `update-ref`, `reflog`, `gc`, `prune`, `filter-branch`,
  `rm`, `mv`, and any argument that is `-f`, `--force`, `--force-with-lease`, or starts with `+`.
- **Config guard**: `check_repo(worktree)` runs `config --local --list` once per process and path
  and refuses (`unsafe_repo`) a repository whose own config sets `filter.*`, `core.fsmonitor`,
  `core.hookspath`, `core.sshcommand`, `diff.*.command`, `diff.*.textconv`, `include.path` or
  `includeif.*`. This is the check Crew's own git runner makes before it adds a worktree
  (`dashboard/handlers/worktree._checkout_filter`), applied to every call.
- **Operation guard**: `busy_reason(worktree)` looks for `MERGE_HEAD`, `REVERT_HEAD`,
  `CHERRY_PICK_HEAD`, `rebase-merge/`, `rebase-apply/` in the worktree's git directory and for a
  detached `HEAD`, and the write paths answer `repo_busy` or `detached_head`.
- **Result**: `(returncode, stdout, stderr)`, output capped at 1 MiB, never the user's config in an
  error. A timeout kills the process group.

Why an allowlist: "never resets, force-pushes or rewrites history" then holds for every caller,
including tools written later, and the test is one table.

### Saving a scene

`art98_save_scene(name, source, message?, branch?)`:

1. `ctx = repo.resolve(cwd, cfg, create=True)`; check the name and source (Requirement 7.4, 7.5).
2. `branch` given and not `ctx.branch` -> `wrong_branch`. `busy_reason` -> `repo_busy` or
   `detached_head`.
3. Take the worktree's lock (`<git dir>/art98.lock`, `flock`).
4. The file exists and is untracked or has changes (`status` for that path) -> `would_lose_changes`.
5. Write atomically, `git add -- scenes/<name>`, and if `git diff --cached --quiet` shows no
   change answer `{"committed": false, "note": "unchanged"}`.
6. `git commit -m "scene <name>: <summary>" -- scenes/<name>`. The summary is the `message`
   argument cut to 72 characters, with control characters and newlines removed, default `save`.
7. Answer `{ok, saved, commit, short, branch, worktree, project, scenes, sections, note?}`.

A failed commit leaves the file written and the tree dirty; the answer is `commit_failed` with
git's one-line reason, and the next render refuses with `dirty_tree`, which names the file.

### Renders keyed by commit (`render.py`)

`render.run` gains these steps before the child starts (after the gates and approval, inside the
queue turn):

1. `ctx` from the request's working directory (the MCP server's, or the project's main checkout for
   the dashboard); `scene_path = ctx.worktree / "scenes" / name`.
2. `status -- scenes states assets`: any line -> `dirty_tree` (up to 10 paths). From the
   dashboard the owner's "Commit and render" does the commit of Requirement 18.8 first.
3. `head = rev-parse HEAD`, `branch = current branch`. Output paths:
   `recordings/<head[:12]>/<stem>[_<Scene>][_<section>].mp4` and `.gif`. A file there is
   `replaced`.
4. Section request: `captures.check(ctx, scene_file, scene_class)` (below). It answers
   `stale_capture` or lets the child run.
5. The child runs with `FILE` the absolute scene path in the worktree. `--gif <out>.gif`
   and `--gif-fps/--gif-scale/--gif-colors` come from `gif_quality` (default medium: 10, 0.5, 128).
6. After the child: `rev-parse HEAD` and `status` again. A difference sets `moved`.
7. On success write the sidecar `<file>.json`, then one history line, then (full render and not
   `moved`) `captures.record(...)`.

The history line, one per render:

```json
{"t": "2026-12-03T10:15:00-08:00", "project": "p-3fa91c20", "commit": "<40 hex>", "branch": "take/w49-a",
 "scene_file": "week49.py", "scene": "Hello", "section": null,
 "recording": "3fa91c20ab12/week49_Hello.mp4", "gif": "3fa91c20ab12/week49_Hello.gif",
 "ok": true, "code": null, "message": "", "ms": 41230, "moved": false, "source": "tool",
 "art98": {"version": "0.2.0", "commit": "abc1234"}}
```

History is keyed by `(commit, scene_file, scene, section)`. "Which commit made this video" is the
`commit` field of its sidecar and of its history line; "which videos did this commit make" is a
filter on history; two takes compare as `diff(a, b)` next to their two GIFs. A reader needs no
git to find the video of a commit, and no data folder to find the commit of a video (the sidecar
is beside it). Rejected: a `git notes` entry per render, because notes are repo data that can be
pushed by accident and videos should leave no trace in the repo.

### Section captures and the helper gap (`captures.py`)

art98 writes `<stem>.<Scene>.sections/` beside the scene on a full render, and `--section`
starts from it. It refuses a stale one when the scene's state file, a `set_state` file, a prop's
file, `setup()` or an earlier section changes. It does not see helper modules or class attributes.
So:

- Captures are not committed (`*.sections/` is ignored). They are per worktree. A fresh worktree
  or branch has none, and `--section` there answers art98's `MissingFile`, which the app maps to
  `no_capture`. A capture that survives a branch switch is judged by the next rule.
- After each full render the app records, in `captures.json` under the key
  `<real worktree path>|<scene file>|<Scene>`: the commit, `helpers` (sha256 of the text of every
  `scenes/*.py` module the scene imports, found by the same import walk as the approval digest,
  not the scene itself) and `class_level` (sha256 of `ast.dump` of every statement in the scene
  class body that is not a `def`, so `desktop`, `output_fps`, `state`, `pointer_visible` and
  `strict_placement` are covered).
- Before a `--section` render it recomputes both digests from the clean working tree. A
  difference answers `stale_capture` ("a helper or a class attribute changed since the last full
  render; render the whole scene first") and renders nothing. A missing record answers
  `no_capture`. art98 still makes the rest of the checks itself.
- A render that sets `moved` records nothing.

### Pushing, and the owner's git actions

- `remote_url` is empty by default. When set, the dashboard shows Push on a branch row. The
  confirm dialog names the remote URL, the branch and the number of commits ahead. The backend
  adds `origin` if missing (a different existing `origin` URL is refused: `remote_mismatch`) and
  runs the one allowed push form with `GIT_TERMINAL_PROMPT=0` and a 60 s limit.
- URLs: `https://`, `ssh://`, `git@host:path`, or an absolute local path (tests use a bare repo
  in `tmp_path`). `ext::`, `file://`, `-`-prefixed and whitespace-bearing values are refused.
- The backend's environment is minimal (no `SSH_AUTH_SOCK`), so an ssh push may fail there. The
  README says to push from a terminal in that case. Not verified.
- **Commit changes** (`POST /git/commit`): `add -- scenes states assets`, `commit -m "edits
  outside art98 (<n> files)" -- scenes states assets`, on a clean-enough tree (nothing staged
  outside those paths).
- **Use this take** (`POST /git/use-take`): the main checkout must be on its default branch and
  clean; `merge --ff-only <take>`. A refusal says "main has moved since this take was cut" and
  what to do.
- **Revert this commit** (`POST /git/revert`): `revert --no-edit <commit>` on a clean default
  branch; a merge commit or a conflict gives `revert --abort` and a refusal.

## Worktrees and takes

### How a call finds its checkout

1. kiro-cli starts an app's stdio server "under the session cwd" (a comment in
   `apps/bridges_mcp.py`). For a chat that is its project; for a Bot's worker it is
   `slot.project`, which `crewmate_worktree_scope.scope_worker_turn` sets to the Bot's checkout of
   the repository named in the first message of the brief (a path in the message, else the slot's
   project).
2. The MCP process calls `repo.resolve(os.getcwd(), cfg, create=..., take=...)`. In a Bot's
   checkout, `rev-parse --show-toplevel --git-common-dir` gives the checkout root and the main
   repository's `.git`; when that main repository is the app's one, `kind` is `linked` and the
   version is `crew/<bot>/<repo>`. Any other folder gives the main checkout.
3. The result of every repo-touching tool carries `project`, `worktree`, `branch` and `take`.
4. `art98_save_scene` and `art98_render` take `take` (the checkout to work in) and the guard
   `branch`; the Studio briefs set both, so a worker that was not moved gets `wrong_branch` instead
   of a save on `main`.
5. A different harness (KAS, Claude, Codex) may start the server elsewhere. Not verified. The
   fallback is the same rule: the one repository.

Crew's own conditions apply, and the README states them: the repo needs a commit (the app's first
commit does that), `main` is the default branch Crew cuts from unless `origin/HEAD` exists, a repo
that holds the bot's workspace gets no checkout, and a repo with a checkout filter is refused (the
app refuses such a repo too).

### Takes

- `art98_new_take(take, from="main")` runs `worktree add <data>/takes/<name> -b take/<name> <from>`
  under the repository lock. From a Bot's checkout the version is `<prefix>/<bot>/take-<take>`,
  keeping Crew's advice to stay under the bot's prefix. `from` is `main`, an existing take's full
  name or a commit.
- The Studio bot's takes start from `main`, so every take is `main` plus its own saves, and each has
  its own checkout. Takes no longer share one checkout, so a worker for take b does not wait for
  take a; the bot still runs one worker at a time because there is one VM.
- `art98_takes` is the check-in's data source: for each take (`take/*`, `*/take-*`, plus the bot's
  own version) it returns ahead and behind against `main`, the latest commit, the subject,
  `numstat` per file, a 60-line excerpt of `diff main...<take>`, the take's name and the newest
  recording rendered from it with its GIF.
- "Use this take" and "Discard take" are the owner's clicks (see above).
- Rejected: the bot using a take (it cannot: the routes are owner only), and Crew's
  `isolate: "worktree"` for parallel takes (detached HEAD, only under allowed roots, one VM).

## The VM queue (`queue.py`)

A file, `queue.json`, changed under `flock`:

```json
{"version": 1,
 "entries": [{"ticket": "q-1733245000-1", "kind": "render", "priority": 0, "requester": "owner",
              "label": "week49.py", "pid": 4321, "enqueued": 1733245000.1, "beat": 1733245010.3,
              "state": "running"}],
 "recent": {"render": [41.2, 38.0, 44.5], "notepad-says": [22.1, 20.4]}}
```

- `enqueue(kind, priority, requester, label)` prunes dead entries, applies the limits of
  Requirement 20.3, appends, and returns the ticket or raises `queue_full`, `requester_busy` or
  `rate_limited`. Hourly counts come from `history.jsonl`.
- `wait_turn(ticket, timeout)` polls every 0.5 s, refreshes `beat` every 5 s, and returns when
  the entry is first in `(priority, enqueued)` order. The head becomes `running`.
- `finish(ticket, seconds)` removes the entry in a `finally`, and records the duration (last 5 per
  kind).
- `position(ticket)` and `eta(ticket)`: position 1 is running; the estimate is the sum of the
  medians of the entries ahead, plus its own.
- A process that dies leaves its entry; the next reader drops it (pid gone or `beat` older
  than 30 s).
- Fairness: priority first (the owner's own render before a request, a request before the
  cron), then arrival; one active or waiting request per requester; a cap on the whole queue.
  The requester id comes from the bot's brief and is advisory, so the global caps back it up.
- Desk actions (click, type, screenshot) are not queued; they use art98's lock and `busy`.

Crew adds its own rule above this on Slack: a channel Bot answers one thread at a time, and a
message from another thread is told to send it again when the first is done. So on Slack the
queue's job is the rest of the machine's users (the dashboard, the owner's chats, the Studio
bot, the cron) and the requests inside one thread.

## Repository layout

```
98artware-kirocrew/
  app.json
  README.md  LICENSE  .gitignore  pytest.ini  ruff.toml
  assets/icon.png                      256x256, drawn by tools/make_icon.py
  agents/art98-director.json  art98-studio-worker.json  art98-desk.json
  skills/art98-desktop/SKILL.md
  skills/art98-scenes/SKILL.md  (+ reference.md: the animation list)
  skills/art98-studio/SKILL.md
  skills/art98-setup/SKILL.md
  mcp_server/server.py                 launcher: sets sys.path, runs the MCP loop (--profile desk|requests)
  backend/server.py                    launcher: sets sys.path, runs the HTTP server
  art98_crew/                          the Python package (standard library only)
    __init__.py  errors.py  redact.py  paths.py  config.py  gates.py
    art98_api.py  desk.py  actionlog.py  activity.py
    gitcmd.py  repo.py  projects.py  captures.py  deliver.py
    scenes.py  media.py  approvals.py  history.py  render.py  queue.py  combine.py  prompts.py
    request_templates.py  request_desk.py  contact_sheet.py  keeper.py (optional)
    tools.py  help.py  mcp_wire.py
    proxyauth.py  routes.py  http_server.py  vnc.py  live.py
  templates/                           the Request desk's four scene files (app-owned, fixed)
    notepad-says.py  message-box.py  calculator.py  paint-doodle.py
  bots/                                plain folders, built into .kirobot files by tools/build_bots.py
    art98-studio/  kirobot.json agent.json rules.json goals.json crons.json skills/art98-studio/SKILL.md
    art98-desk/    kirobot.json agent.json rules.json goals.json crons.json
    art98-keeper/  (optional)
    art98-studio.kirobot  art98-desk.kirobot  (art98-keeper.kirobot)   built, committed
  ui/
    index.mjs  panel.mjs  session-control.mjs  art98.css
    lib/  h.mjs  api.mjs  win98.mjs  live.mjs  format.mjs  diff.mjs
    test/ *.test.mjs                   run by node --test when node exists
  seed/  prompts.txt  states/clean.json  scenes/hello.py  repo/.gitignore  repo/README.md
  tools/  make_icon.py  build_bots.py  check_manifest.py
  docs/manual-check.md                 the owner's VM check (the last task)
  tests/ ...                           see "Testing"
  .kiro/  steering/*.md  hooks/check-on-stop.json  scripts/hooks.py
  .lad/                                reference material, gitignored
```

Notes:

- No root `pyproject.toml`, `requirements.txt`, `setup.py` or `package.json`, and no top-level
  `data/`. `tests/test_repo_rules.py` fails on any of them.
- `mcp_server/` is not called `mcp/` so it can never shadow an `mcp` package when its folder is
  `sys.path[0]`.
- The Request desk's code is `request_desk.py`, so it can never shadow the third-party
  `requests` package; `requests` is only the name of the MCP server.
- `templates/` and `bots/` are inside the app root, which an agent with file tools could edit
  (Security notes). `templates/*.py` are run only from a private copy.
- `tools/make_icon.py` writes `assets/icon.png` with `zlib` and `struct`: a grey bevelled monitor
  with a teal screen, drawn pixel by pixel. No asset from Windows.

## Manifest

This is the final manifest. The version below passed `AppManifest.validate()` (I ran it again
after the round 2 changes, with the three agent specs passing `check_spec`).

```json
{
  "name": "art98",
  "version": "0.1.0",
  "displayName": "Artware98",
  "description": "Let a Crew agent see and drive a real Windows 98 SE desktop through art98, and turn what it does into scene scripts, kept in a git repository, and videos.",
  "author": "StanLukuvka",
  "license": "MIT",
  "minKiroCrewVersion": "0.14.0",
  "tags": ["windows98", "retro", "video", "animation", "vm", "git"],
  "iconPath": "assets/icon.png",
  "agents": ["agents/art98-director.json", "agents/art98-studio-worker.json", "agents/art98-desk.json"],
  "skills": ["skills/art98-desktop", "skills/art98-scenes", "skills/art98-studio", "skills/art98-setup"],
  "mcpServers": {
    "desk": {
      "command": "python3",
      "args": ["mcp_server/server.py"],
      "autoApprove": ["art98_status", "art98_screenshot", "art98_windows", "art98_media",
                      "art98_read_scene", "art98_actions", "art98_daily_prompt", "art98_help",
                      "art98_diff"]
    },
    "requests": {
      "command": "python3",
      "args": ["mcp_server/server.py", "--profile", "requests"],
      "autoApprove": ["art98_request_templates", "art98_request_status", "art98_help"]
    }
  },
  "backend": {
    "entryPoint": "backend/server.py",
    "type": "python",
    "port": "auto",
    "healthCheck": "/health",
    "signedPrincipal": true
  },
  "ui": {
    "entry": "index.mjs",
    "pages": [{ "route": "/apps/art98", "label": "Windows 98", "icon": "Monitor" }]
  },
  "contributes": {
    "panelTabs": [{
      "id": "desktop", "title": "Windows 98", "menuLabel": "Open the Windows 98 desktop",
      "menuDescription": "Live view of the art98 VM, with Revert", "icon": "Monitor",
      "entry": "panel.mjs"
    }],
    "sessionControls": [{
      "id": "vm", "entryPoint": "session-control.mjs", "label": "Windows 98 VM",
      "icon": "Monitor", "statusPath": "session-status"
    }],
    "commands": [
      {
        "id": "make-a-video", "title": "Make a Windows 98 video",
        "subtitle": "Describe a scene; art98 renders it", "icon": "Film",
        "keywords": ["art98", "windows 98", "video", "scene"],
        "prompt": "Make a Windows 98 video of this: {argument}",
        "autoSend": true, "agent": "art98-director",
        "argument": { "kind": "text", "placeholder": "Notepad types a haunted poem",
                      "hint": "What should happen on the desktop" }
      },
      {
        "id": "look-at-the-desktop", "title": "Look at the Windows 98 desktop",
        "subtitle": "Take a screenshot and say what is on screen", "icon": "Monitor",
        "keywords": ["art98", "screenshot", "vm"],
        "prompt": "Take a screenshot of the Windows 98 desktop and tell me what is on screen.",
        "agent": "art98-director"
      }
    ]
  },
  "crons": [{
    "name": "art98-haunted-desktop", "cron_expr": "0 3 * * *", "agent": "art98-director",
    "persistent_session": false, "enabled": false,
    "message": "<see Cron>"
  }],
  "permissions": { "api": ["/apps/art98/api"], "storage": true, "cron": true, "network": false },
  "platform": { "os": ["linux"] },
  "dependencies": { "optionalCommands": ["ffmpeg", "ffprobe", "uv", "git"] }
}
```

What each part is for, and what stage adds it:

| Part | Why | Stage |
| --- | --- | --- |
| `name`, `version`, `displayName`, `description`, `author`, `license`, `minKiroCrewVersion`, `tags`, `iconPath`, `platform`, `dependencies` | Installable shell | 1 |
| `agents`, `skills` | The three agent files and four skills. Stage 1 ships short stubs with valid front matter; stage 2 writes them in full | 1 (stubs), 2 |
| `mcpServers.desk` | The tools. `autoApprove` holds the read-only tools only (`art98_diff` is read-only too), so actions and renders follow the owner's approval mode. Crew removes `autoApprove` on a governed host. | 1 (scene tools), 2 |
| `mcpServers.requests` | The Request desk's four tools. Added with the bots | 4 |
| `backend`, `ui`, `permissions`, `contributes.panelTabs`, `contributes.sessionControls` | Page, live view, tab, chip | 3 |
| `contributes.commands`, `crons` | Extras | 5 |
| `signedPrincipal` | Lets the backend tell the owner from an agent | 3 |
| `permissions.network: false` | Everything the app talks to is on loopback. Crew does not enforce this field yet. A push by the owner leaves the machine; it is the owner's click | 1 |
| `dependencies.optionalCommands` gains `git` | Reported, never blocking. Without git the repo tools answer `no_git` | 1 |

Not in the manifest: `setup.*` hooks (nothing to build), `agentTools` (ignored for third-party
apps), `credentialMasks`, `agentReadOnlyDirs`, `repo`, `heroImage`, `screenshots` (add when the
owner has screenshots to show; Open questions). Also not: `permissions.proposeCrewmate`,
`permissions.bots`, `contributes.botChatServers` (see "Bots").

## Settings

Stored in `config.json`. Read with defaults and range checks by `config.load()`. A bad value is
replaced by the default and listed in `problems`. Unknown keys are kept and ignored.

| Key | Type | Default | Range | Meaning |
| --- | --- | --- | --- | --- |
| `art98_dir` | string | `""` | folder with `core/art98/__init__.py` | The art98 checkout |
| `vm_token` | secret string | `""` | | The VM token (write-only; kept in `secrets.json`) |
| `allow_win32` | bool | `false` | | Gate for `art98_win32` |
| `allow_render` | bool | `false` | | Gate for every render path |
| `render_approval` | string | `owner` | `owner`, `off` | Whether an agent's render needs the owner's approval of that script |
| `render_target` | string | `local` | `local`, `server` | Where a render runs: the VM on this PC, or a 98artware-server |
| `render_server_url` | string | `""` | `https://host` (`http://` for localhost only) | The render server; no user name, password or query |
| `render_server_headers` | secret | none | up to 16 `Name: value` lines | Sent to the render server (for example the two Cloudflare Access headers); write-only |
| `render_timeout_s` | int | `900` | 60 to 3600 | |
| `live_interval_ms` | int | `1000` | 250 to 10000 | Screenshot live view refresh |
| `vnc_address` | string | `""` | `host:port` on loopback | Overrides the VNC address from art98's status |
| `scenes_root` | string | `~/art98-scenes` | folder | "Scenes folder", the main setting: parent of the repos the app creates; `~` is expanded at use |
| `scenes_repo` | string | `""` | absolute folder | "Use an existing repository (optional)": overrides the Scenes folder and New scenes repo when set |
| `remote_url` | string | `""` | `https://`, `ssh://`, `git@host:path` or an absolute path | Turns on the dashboard's Push button |
| `gif_quality` | string | `medium` | `small`, `medium`, `large` | GIF size and detail for every render, local and on the render server: 8 fps 40 % 64 colours, 10 fps 50 % 128 colours, 15 fps 75 % 256 colours (`config.GIF_PRESETS`) |
| `allow_requests` | bool | `false` | | Gate for the Request desk's renders |
| `request_queue_max` | int | `5` | 1 to 20 | Requests waiting or running |
| `request_per_hour` | int | `20` | 1 to 200 | All requests |
| `request_per_requester_hour` | int | `4` | 1 to 50 | One requester |
| `request_timeout_s` | int | `180` | 60 to 600 | One request render |
| `client_dir` | string | `""` | folder | "Client folder", in the collapsed Advanced group: where `art98.toml` is read when it is not in the checkout (Crew in a container, VM over TCP) |

The four request limits sit in a collapsed "Limits" part of the Request desk group (`Field.fold`). There is no `desk`, `record_fps`, `launcher`, `screenshot_after`, `gif_fps`, `gif_scale_pct` or `gif_colors` setting: saved values are ignored (`config.migrate_removed()`).

There is no `desk` setting. A saved `"desk": "demo"` is ignored, and the backend logs one line
when it starts (`config.removed_desk_note()`).

`gates.py` holds `render_allowed(cfg)`, `win32_allowed(cfg)`, `requests_allowed(cfg)` and
`approval_required(cfg, source)`.
`vnc_address` must resolve to a loopback address, so the reader can never be pointed at another
machine (it has no password).

**Where settings live (MVP round).** Plain settings are in `config.json`, secrets (`vm_token`,
`render_server_headers`) in `secrets.json` (mode 0600), both in the data folder and both read by
`config.load()` in the backend and in the MCP server. `config.FIELDS` is the one table: key, kind,
default, range, group, how a change applies (`now`, `page`, `restart`) and whether it is a secret.
`setup.configSchema` in `app.json` is generated from it (`config.json_schema()`) and a test compares
the two. Crew 0.14.0 shows `configSchema` nowhere and offers apps no settings screen or vault, so the
app's Settings tab is the screen; `kirocrew app config art98 get|set <key> <value>` still sets one
plain top-level key (Crew does not validate it; `config.load()` does, and lists the problem).

## The desk

### Interface

```python
class Desk(Protocol):
    name: str                                   # "art98"
    def status(self) -> dict: ...               # DeskStatus below; takes no VM lock
    def screenshot(self, *, wait: float = 5.0) -> Shot: ...      # png bytes, size, cursor
    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> dict: ...
    def type_text(self, text: str) -> dict: ...
    def key(self, keys: str) -> dict: ...
    def windows(self) -> list[dict]: ...
    def open(self, program: str) -> dict: ...
    def win32(self, dll: str, function: str, args: list) -> dict: ...
    def revert(self) -> dict: ...

class Renderer(Protocol):
    def render(self, request: RenderRequest, on_start: Callable[[int], None]) -> RenderResult: ...
```

`DeskStatus` is `{connected, vm, busy, activity, ready_snapshot, vnc, image_stale, note}` where
`vm` is `off`, `paused`, `running`, `busy` or `none` (not configured). `Shot` is
`(png: bytes, width: int, height: int, cursor: tuple | None)`; the size is read from the PNG
header, so a screenshot costs no guest call. Errors are `ToolError(message, code)`.

### `Art98Desk`

One method per action, each in the shape:

```python
def click(self, x, y, button="left", double=False):
    with self._session("click") as s:             # one attach, revert=False, wait=5
        w, h = art.screen_size(s.bridge)
        if not (0 <= x < w and 0 <= y < h):
            raise ToolError(f"({x}, {y}) is outside the {w}x{h} screen", "bad_arguments")
        s.bridge.user32.SetCursorPos(x, y)
        for _ in range(2 if double else 1):
            art.mouse_button(s.bridge, button, True)
            art.mouse_button(s.bridge, button, False)
        self._settle(s)                           # sleep 0.3, bridge.sync()
    return {"clicked": [x, y], "button": button, "double": double}
```

`_session(what, revert=False, wait=5.0)` is a context manager:

```python
@contextmanager
def _session(self, what, *, revert=False, wait=5.0):
    activity.mark("action", what)
    try:
        with art.attach(self._settings(), revert=revert, wait=wait) as session:
            yield session
    except Exception as error:
        raise translate(error) from None      # ToolError, with the code from the table below
    finally:
        activity.clear()                      # BaseException passes through; attach() closes first
```

Other actions:

- `screenshot(wait)`: `attach(revert=False)`, `session.vm.screenshot(tmp/"shot.png")`, read the
  bytes, read the cursor with `art.cursor_pos`, delete the file. The VM is left paused with the
  desktop as it was.
- `type_text`: build every chord with `char_chord` first (a `ValueError` for a character the US
  layout cannot type is raised before any key goes), then `send_keys(*chord, hold_ms=KEY_HOLD_MS)`
  and `sleep(KEY_SETTLE)` for each.
- `key`: `key_chord(k)` for each space-separated key, same pacing.
- `windows`: `bridge.windows()`, keep `visible and title`.
- `open`: `bridge.spawn(program)`, sleep 1.0, settle, then the window list.
- `win32`: `bridge.call(dll, function, *args)`; the gate is checked by the tool before this.
- `revert`: `attach(revert=True, wait=10)` then settle.
- `status`: `art.status(settings)` (art98's `status()`; it takes no lock). Cached for 2 s. Any
  exception becomes `{"connected": False, "vm": "off", "note": ...}`.

`translate()` returns a `ToolError` unchanged. Everything art98 raises is an `Art98Error` or an
`OSError` subclass, so for those it is a table:

| art98 raises | Code | Message |
| --- | --- | --- |
| `service.Busy` | `busy` | art98's text, plus who holds it if `activity.json` says |
| `service.NotRunning` | `not_running` | art98's text (it says `run art98 vm start`) |
| `service.Unhealthy`, other `ServiceError` | `vm_unhealthy` | art98's text |
| other `Art98Error` (`BridgeError`, `QemuError`, `UsageError`) | `guest_error` | art98's text |
| `ValueError`, `TypeError`, `KeyError` from the app's own checks | `bad_arguments` | |
| anything else | `internal` | type and message, no traceback in the result; the traceback goes to stderr |

### `FakeDesk` and `FakeRenderer` (`tests/fakes/desk.py`)

Test doubles only. They are not in the shipped package; tests hand them to `Backend` and
`ToolContext` as `desk_factory` and `runner_factory` (`tests/fakes/desk.py` has `FAKES`), and a
stdio server under test starts through `tests/server_with_fake_desk.py`.

- A 640x480 teal PNG drawn with `zlib`, plus one grey rectangle per "open window" and a red dot at
  the pointer, so a click visibly moves something and tests can compare frames.
- A tiny state: a list of windows (`open` adds one with a title taken from the program name),
  a pointer, a typed-text buffer for the foreground window, `revert` clears them.
- Failure injection: `fail_next(code, message)`, `busy_for(n)`, `slow(seconds)`.
- A counter of sessions entered and exited, and a log of calls, for the release tests.
- `FakeRenderer` writes a 2 s `testsrc` clip when `ffmpeg` exists, else a fixed 1x1 GIF, and
  follows the real renderer's rules (names, history, activity).

## The MCP server

### Wire (`mcp_wire.py`)

A stdlib JSON-RPC 2.0 loop over stdin and stdout, one JSON object per line:

- `initialize` answers `{"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
  "serverInfo": {"name": "art98", "version": ...}, "instructions": ...}`. `instructions` is two
  sentences: look first, and the gates.
- `notifications/initialized` and other notifications get no answer. `ping` answers `{}`.
  `tools/list` answers the schemas. `tools/call` runs a handler. An unknown method answers
  `-32601`; a line that is not JSON, `-32700`.
- Before anything is served, the real stdout file descriptor is duplicated for responses and
  fd 1 is pointed at stderr, so a stray `print` (in the app or in art98) cannot corrupt the
  stream. Crew's own loop does the same.
- A tool call runs on one worker thread; the main thread keeps reading, so `ping` and
  `notifications/cancelled` are answered at once. A cancelled call finishes (an action is short;
  a half-done click is worse) and its response is dropped.
- While a call runs longer than 10 s and its request carried `_meta.progressToken`, the loop
  sends `notifications/progress` every 10 s. No call blocks longer than about 100 s (the render
  rule), because the per-call timeout of kiro-cli is not documented (Not verified).
- SIGTERM and SIGINT set a stop flag; the loop waits up to 3 s for the worker, then exits. A
  worker inside `with attach()` unwinds and releases. If the process is killed harder, the
  closed socket frees the lock (art98 decision 6).
- Tool results are `{"content": [...], "isError": bool}`. A handler that returns a dict becomes
  one `text` block holding its JSON. A handler that returns `(dict, png_bytes)` becomes a `text`
  block and an `image` block with `mimeType` `image/png`.

### Tools

Names carry the `art98_` prefix. "RO" marks the read-only tools listed in `autoApprove`. The
server `desk` serves the first table; the server `requests` serves the second. `server.py
--profile desk|requests` picks the registry, and a call to a tool outside the profile is an
unknown-tool error.

Every tool that touches the repo also returns `project`, `worktree` (`main` or `linked`) and
`branch` (Requirement 19.2). They are left out of the "Returns" column below to keep it short.

| Tool | Arguments | Returns | Gate or notes |
| --- | --- | --- | --- |
| `art98_status` (RO) | `wait_s` 0 to 100 | `connected, vm, busy, activity, ready_snapshot, vnc, art98{dir,version,commit}, desk, token("set"/"file"/"missing"), repo{project, worktree, branch, head, dirty, default_branch, remote}, render{running,job,position,last}, media{counts}, settings{non-secret}, problems[]` | With `wait_s`, blocks until the running render ends or the time passes |
| `art98_screenshot` (RO) | `save` bool | text `{ok, size, cursor, saved?}` + PNG | Revert never; waits up to 5 s for a busy VM |
| `art98_click` | `x, y, button, double, screenshot_after` | `{ok, clicked, ...}` (+ PNG) | Bounds-checked against the guest screen |
| `art98_type` | `text` (at most 300 chars), `screenshot_after` | `{ok, typed}` (+ PNG) | |
| `art98_key` | `keys`, `screenshot_after` | `{ok, pressed}` (+ PNG) | |
| `art98_windows` (RO) | none | `{ok, windows:[{hwnd,class,title,rect,visible,pid}]}` | |
| `art98_open` | `program`, `screenshot_after` | `{ok, opened, pid, windows}` (+ PNG) | `program` up to 260 chars, no control characters |
| `art98_win32` | `dll, function, args[]` | `{ok, value}` | `allow_win32` |
| `art98_revert` | `screenshot_after` | `{ok, reverted: "ready"}` (+ PNG) | Clears the action log |
| `art98_actions` (RO) | `limit` (default 200) | `{ok, since_revert, count, actions[]}` | |
| `art98_media` (RO) | `kind` (`scenes`, `states`, `recordings`, `screenshots`, `history`), `scene`, `branch`, `commit`, `limit` | `{ok, kind, files[]}`; `history` returns runs keyed by commit | Recordings carry commit, branch and scene from the sidecar |
| `art98_read_scene` (RO) | `name`, `rev` | `{ok, name, source, bytes, digest, approved, rev}` | `rev` is a commit or branch; default the working tree |
| `art98_save_scene` | `name, source, message, branch` | `{ok, saved, commit, short, bytes, scenes, sections, note?}` or `{ok, committed: false, note}` | 256 KB; `ast.parse`; stdlib-name check; commits; `wrong_branch`, `would_lose_changes`, `repo_busy`, `detached_head`, `commit_failed` |
| `art98_branch` | `take, base` | `{ok, branch, base, head}` | Clean tree; `exists` |
| `art98_switch` | `branch` | `{ok, branch, head}` | Clean tree; existing branch |
| `art98_takes` | `copy_to_cwd` | `{ok, base, takes[{branch, ahead, behind, head, subject, files[{path, added, removed}], diff_excerpt, recordings[{ref, gif_ref, scene, section}]}], gifs_in_cwd[]?}` | Not RO: it can copy into `art98-out/` |
| `art98_diff` (RO) | `a, b, path` | `{ok, a, b, stat, diff, truncated}` | 200 KB cap; revs per Requirement 14.9 |
| `art98_render` | `animation, scene, section, branch, wait_s` | `{ok, recording, gif, path, gif_path, bytes, seconds, replaced, commit, branch}` or `{ok, running, job, position, eta_s}` | `allow_render`, approval, clean tree, queue |
| `art98_combine` | `recordings[], output, fade, size, overwrite` | `{ok, recording, path, size, duration, bytes}` | ffmpeg; no VM |
| `art98_contact_sheet` (RO) | `recording, count` (2 to 12) | text + PNG of evenly spaced frames in a grid | ffmpeg; no VM; cut early |
| `art98_check` (optional) | `scenes[]` | per scene `{same, first_diff_frame, baseline_commit, head_commit, suspects[]}` | Requirement 23; first to cut |
| `art98_daily_prompt` (RO) | `date` (`YYYY-MM-DD`, optional) | `{ok, prompt, index, of, date}` | |
| `art98_help` (RO) | `topic` (`scenes`, `desktop`, `studio`, `setup`) | `{ok, topic, text}` | Text of the skill, so a worker without the skills still has it |

The `requests` profile:

| Tool | Arguments | Returns | Gate or notes |
| --- | --- | --- | --- |
| `art98_request_templates` (RO) | none | `{ok, templates[{id, title, fields[{name, kind, max, choices}]}], limits}` | |
| `art98_request_scene` | `template, fields{}, requester, wait_s, copy_to_cwd` | `{ok, ticket, state, position, eta_s, gif?, gif_path?, gif_in_cwd?}` | `allow_requests`; validation; queue limits |
| `art98_request_status` (RO) | `ticket, wait_s` | same shape, blocks up to `wait_s` | |
| `art98_help` (RO) | `topic` (`templates`) | `{ok, text}` | |

Descriptions are written for a model. Examples: `art98_click` says "(x, y) are Windows 98
guest pixels in the screenshot, origin top left"; `art98_revert` says it loses every open
window; `art98_render` says it "runs the script as Python on the owner's PC, needs the owner's
`allow_render`, may need their approval of this exact script, and renders only committed work";
`art98_save_scene` says each save is a commit on the current branch and names `art98_branch` for
alternatives. `art98_request_scene` says its fields are data, that anything outside the
templates must be refused, and that it queues behind other renders.

### The action log (`actionlog.py`)

A list of `{t, tool, args, ok}` in the MCP process, appended by every action tool (`click, type,
key, open, win32, revert`) after it ends. A revert clears it, then records itself as the first
entry. At most 200 entries are kept (oldest dropped). `type` text is cut to 200 characters with
`text_len` kept. Nothing is written to disk.

### Daily prompt (`prompts.py`)

`prompts.txt` is the file, blank lines and `#` comment lines skipped. `index = date.toordinal() %
len(lines)` for the local date. An empty list answers `not_found` ("add prompts on the Settings
tab").

## Scenes, approvals, render

### Scene files (`scenes.py`)

- `check_name(name)`: bare name ending `.py`, matching `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.py$`,
  stem not in `sys.stdlib_module_names`, not `art98`, not `helpers`. A helper module is a scene
  file with no `Scene` class.
- `scene_info(source)`: `ast.parse`; classes whose base is `Scene`, `x.Scene` or another scene
  class in the file (as the plugin did); sections as the string literals in the first argument of
  calls to `.section(...)`. The script is never run.
- `collect(worktree, name)`: the scene and every module or package it imports that exists in
  `scenes/` of that worktree, `{relative path: text}`. `digest(files)`: sha256 over
  length-prefixed names and texts, sorted. `helpers_digest` is the same without the scene itself.
- `class_level_digest(source, scene_class)`: sha256 of `ast.dump` of each statement of the class
  body that is not a function definition.
- `save(...)`: the flow in "The scenes repo, Saving a scene". The write is `.<name>.tmp` then
  `replace`, under the worktree lock.

### Approval (`approvals.py`, `gates.py`)

`approval_required(cfg, source)` is true when `render_approval == "owner"` and the source is
`tool` (an MCP server). The dashboard is the owner. A request render (`source == "request"`)
runs app-owned code and is gated by `allow_requests` instead.

- The agent calls `art98_render`. The runner computes the digest of `collect(scene)` at the
  worktree's current files (the tree is clean, so that is `HEAD`). If it is not in
  `approvals.json` under that scene's name, the tool answers `{"ok": false, "code":
  "not_approved", "digest": "...", "error": "The owner has not approved this version of
  intro.py. Ask them to open the Windows 98 page, Scenes tab, and press Render for it. It runs
  as Python on their PC."}`.
- The dashboard's Render button on a scene records the digest (owner only) and then starts the
  render in the project's main checkout. A take lives on a branch that is checked out in a Bot's
  worktree, not in the main checkout, so the Takes tab has "Approve" only: the backend reads the
  take's files at the branch tip with `git show <branch>:scenes/<name>` (the import walk takes a
  reader function, so it works on a working tree or on a revision), records the digest, and the
  Bot's worker renders afterwards. A "View source" button shows exactly what was hashed.
- Editing the scene or a module it imports changes the digest. `approvals.json` keeps the last
  20 digests per scene.
- With `render_approval: off` there is no check. The cron and an unattended Studio bot need this.

What the digest does not cover: data files a scene reads (state JSON, pictures) and anything it
computes. That is the plugin's limit too, and the README says it. The check and the run are not
atomic: a process that can write the worktree between the check and the child's import can swap
the script. That process can already run code as the owner, so I did not copy the plugin's
snapshot directory. The clean-tree rule narrows the window (a changed file is refused), and
sections need the scene to stay at one path, because art98 writes its captures beside the scene
file, which a temporary snapshot would break.

### The render runner (`render.py`)

`RenderRequest(animation, scene, section, branch, source, ctx)` and `RenderResult(ok, code,
message, recording, gif, path, gif_path, bytes, seconds, replaced, commit, branch, moved)`.

```
def run(req, cfg, art, on_start):
    gates.render_allowed(cfg)                         # disabled   (requests: gates.requests_allowed)
    ctx = repo.resolve(req.cwd, cfg, create=False)    # not_found when there is no repo yet
    if req.branch and req.branch != ctx.branch: raise wrong_branch
    path = scenes.check_name(req.animation) in ctx.worktree/"scenes"      # not_found
    if gates.approval_required(cfg, req.source): approvals.require(path)  # not_approved
    ticket = queue.enqueue(kind, priority, requester, path.name)          # queue_full, ...
    with queue.turn(ticket):                                              # waits; leaves on every path
        dirty = repo.dirty_paths(ctx, ("scenes", "states", "assets"))     # dirty_tree (up to 10 paths)
        head, branch = repo.head(ctx), repo.branch(ctx)
        out = recordings_dir / head[:12] / default_name(path, scene, section)
        if req.section: captures.check(ctx, path, scene)                  # no_capture, stale_capture
        argv, env, cwd = build(cfg, art, path, req, out)
        child = Popen(argv, cwd=cwd, env=env, stdout=PIPE, stderr=PIPE, text=True,
                      start_new_session=True)
        on_start(child.pid); activity.mark("render", path.name, pid=child.pid)
        try: stdout, stderr = child.communicate(timeout=cfg.render_timeout_s)
        except TimeoutExpired: killpg(child.pid, SIGKILL); child.communicate(); -> timeout
        finally: activity.clear()
        moved = repo.head(ctx) != head or repo.dirty_paths(ctx, ...)
        ... parse, sidecar, history.log(...), captures.record(...) when a full render and not moved
```

- `build` when `uv` is not on PATH (`render.detect_launcher`):
  `[sys.executable, "-m", "art98.cli", "render", FILE, *( [SCENE] ), "-o", OUT.mp4, "--gif",
  OUT.gif, "--gif-fps", N, "--gif-scale", S, "--gif-colors", C, "--wait", "60",
  *( ["--section", NAME] )]`, `cwd` = `client_dir` or `art98_dir`, env as in Requirement 8.3 with
  `PYTHONPATH=<art98_dir>/core`. When `uv` is on PATH:
  `[uv, "run", "--project", art98_dir, "--no-dev", "--frozen", "art98", "render", ...]` with the
  same env plus `PATH`. `uv` is looked up with `shutil.which`; the `no_uv` code is gone.
  `--gif` and the three `--gif-*` options exist in `cli.py`'s `render` parser (I read it).
- Parsing a failure: the last line starting `error:` (prefix removed), else the last non-empty
  line. Codes by substring: `the VM is busy` -> `busy`; `the VM is not running` ->
  `not_running`; `no capture for section` -> `no_capture` (render the whole scene once first);
  `starts from a capture made before` -> `stale_capture`; otherwise `render_failed`.
- A success needs both outputs to exist (else `render_failed`, "wrote no file"). `replaced` is
  whether either existed before. `bytes` is the video's size.
- Output names are built by the app, never taken from a tool argument.
- Jobs: `jobs.start(req)` runs `run` on a thread and returns a job id (`r-<time>-<n>`).
  `jobs.wait(job_id, seconds)` joins. The MCP server keeps jobs in memory; one render job per
  process (a second call while one runs answers `busy` with the job id). The backend has the
  same registry and answers 409 for a second dashboard render. Across processes the queue orders
  them. If the MCP process dies during a render the child still finishes (it has its own process
  group) but no history line is written by the dead process; the files are in `recordings/` with
  no sidecar, and the queue drops its entry.
- A request render (`request_desk.py`) calls the same `run` with `source = "request"`: the scene
  is the private copy of a template, the "worktree" is its scratch folder, there is no repo, no
  approval, no capture and no commit (`commit` is `null`, `template` and a digest of the fields
  are in the history line instead).

### History (`history.py`)

One JSON object per line, as in "The scenes repo, Renders keyed by commit".
`recent(limit, filters)` reads the file from the end, skips lines it cannot parse, and filters by
`commit`, `branch`, `scene` and `project`. `by_commit(project, commits)` returns the renders of a
list of commits, which is what the dashboard's History and Takes tabs call. It does not delete
anything. An entry written before round 2's fields existed (none exists yet) would read as
`commit: null`.

### Activity (`activity.py`)

`mark(kind, name, pid=None)` writes `activity.json` atomically. `clear()` removes it only if the
record's pid is this process's pid (another process may have replaced it). `read()` returns the
record only when its pid is alive (`os.kill(pid, 0)`) and, for kinds other than `render`, it is
less than 120 s old. `art98_status` merges it with art98's `busy`: `busy` true with no record
reads as "another client".

## Combine (`combine.py`)

Inputs are recording refs; the output is `recordings/combined/<name>`. A port of the plugin's
`combine.py`, kept in one file with no import from the rest of the app:
`probe()` with `ffprobe`, `combine(inputs, out, size, fps, fade)` building one `filter_complex`
(scale with `flags=neighbor`, pad on black, `fps`, `yuv420p`, `concat` or `xfade`), `.gif` output
through `palettegen`/`paletteuse`, `-an`, `libx264 -crf 18 -movflags +faststart` for `.mp4`.
Differences: the temporary output is `<stem>.part<suffix>` in `recordings/combined/`, renamed on success and
removed on every failure; `FileNotFoundError` for a missing tool becomes `no_ffmpeg` with the
install hint; the whole run has a 900 s limit. Its tests make clips with `ffmpeg -f lavfi -i
testsrc` and skip without ffmpeg.

## The backend

### Server (`http_server.py`)

`ThreadingHTTPServer` on `127.0.0.1:$PORT`, as the scaffold does, with `allow_reuse_address`
off on Windows. No third-party library. One handler class, a route table
`(method, regex) -> function(request) -> response`, JSON in and out, bodies capped at 1 MiB.
Logging to stderr, one line per request: method, path without the query, status, milliseconds.

### Authentication (`proxyauth.py`)

- `verify_gateway(headers, method, raw_target, body)`: header `X-KiroCrew-Proxy` or `X-Crew-Proxy`,
  value `<ts>:<hex>`, secret from `KIROCREW_PROXY_SECRET`, message `f"{ts}:{method}:{raw_target}:
  {sha256(body)}"`, HMAC-SHA256, `abs(now - ts) <= 60`, `hmac.compare_digest` on bytes. No secret
  means every request is refused. `raw_target` is `self.path` exactly as received.
- `principal(headers, method, raw_target, body)`: the `X-KiroCrew-Principal` value is
  `<base64url(canonical JSON)>.<hex hmac>`; the claim has exactly `version, kind, ownerId,
  issuedAt, requestId`; the HMAC covers `"kirocrew-proxy-principal-v1"`, `issuedAt`, method,
  target, `sha256(body)` and the encoded claim, one per line. The claim is valid for 60 s and its
  `requestId` is accepted once (a process-lifetime replay cache). It returns the kind, or `none`
  when anything is wrong.
- `GET /health` skips both (the gateway's health probe is unsigned).
- A conformance test recomputes both signatures from the formulas above. When `kiro_crew` is
  importable it also checks against `kiro_crew.apps.proxy_auth`, and skips otherwise.

### Routes

"Owner" means the principal must be `owner-session`; others get 403 `{"error": ..., "code":
"owner_only"}`. All others need only a valid gateway signature.

| Method and path | Auth | What |
| --- | --- | --- |
| `GET /health` | none | `{"status": "ok", "app": "art98"}` |
| `GET /status` | signed | Desk status + `problems` + render job + activity + media counts + `owner` (true when this request's principal is `owner-session`); the desk part is cached 2 s |
| `GET /live?since=N` | signed | PNG (200), 204 if unchanged, 503 with `{"error"}`; headers `X-Art98-Frame`, `X-Art98-Source` |
| `POST /revert` | owner | `{ok}`; 409 `busy` if a render of this app runs |
| `GET /projects` | signed | `{default, projects: [{id, name, path, default_branch, exists}]}` |
| `POST /projects` | owner | `{name?}` makes the repo of Requirement 18.1 (c or d) and registers it; 409 if it exists |
| `GET /scenes?project=` | signed | `{project, scenes: [{name, classes, sections, captures, digest, approved, committed, last_commit, mtime, bytes}], dirty: [paths]}` for the project's main checkout |
| `GET /scenes/<name>?project=&rev=` | signed | `{name, source, digest, files}` for the source viewer; `rev` reads from git |
| `POST /render` | owner | `{project, animation, scene?, section?, commit_first?}` -> 202 `{job, position, replaces}`; `commit_first` does Requirement 8.8's "Commit and render"; 409 if one runs; 400 for a bad name; 409 `dirty_tree` without it |
| `POST /approve` | owner | `{project, animation, rev?}` records the digest of the scene and its imports at a branch tip |
| `GET /render/current` | signed | `{running, job, started, position, eta_s, last}` |
| `GET /queue` | signed | The queue entries (without requester text) and the recent durations |
| `GET /media/<kind>` | signed | Listing |
| `GET /media/recordings/<sha12>/<file>` and `.../combined/<file>`, `.../requests/<file>` | signed | The file; `Range` |
| `GET /media/<kind>/<name>` | signed | Other kinds: `screenshots` |
| `GET /history?project=&commit=&branch=&scene=&limit=` | signed | The last N runs (default 50, at most 500), each with its sidecar fields |
| `GET /git/log?project=&branch=&limit=` | signed | Commits newest first (sha, short, subject, author, time, branches, files changed) with the renders from each commit |
| `GET /git/branches?project=` | signed | Branches with ahead and behind against the default branch, head, subject, which worktree has it checked out, take or bot flags |
| `GET /git/takes?project=` | signed | The same data as `art98_takes` for the Takes tab (diff excerpt 400 lines) |
| `GET /git/diff?project=&a=&b=&path=` | signed | `{stat, diff, truncated}` (200 KB cap) |
| `GET /git/status?project=` | signed | Dirty paths in the main checkout, the current branch, `repo_busy` reason |
| `POST /git/commit` | owner | `{project}`: commit outside changes (Requirement 18.8) |
| `POST /git/use-take` | owner | `{project, branch}`: `merge --ff-only` |
| `POST /git/revert` | owner | `{project, commit}`: `revert --no-edit` |
| `POST /git/push` | owner | `{project, branch}`: Requirement 18.7; 400 `no_remote` when `remote_url` is empty |
| `GET /settings` | signed | `{values, schema, problems}`; `vm_token` as `{"set": bool}` |
| `PUT /settings` | owner | Changed keys only; checked all-or-nothing; writes under `config.json.lock` |
| `GET /prompts` / `PUT /prompts` | signed / owner | The text of `prompts.txt` (at most 64 KB) |
| `GET /session-status?session_key=` | signed | `{state, tooltip}`: `ok` when the VM is paused or running and the token is set, `warn` when busy or the `ready` snapshot is missing, `none` when not configured |

`POST /render` runs the same `render.run` as the tool, with `source = "dashboard"`, which
records the approval first. It starts the job on a thread and answers 202 at once, inside Crew's
30 s proxy limit. The git routes call `repo.py` and `gitcmd.py`, never a shell, and take a
project id, never a path (Requirement 14.9). A read route takes no lock; each owner route takes
the main checkout's write lock and answers 409 `repo_busy` when git is mid-operation.

### Serving files

`send_file(path, range_header)`: single `bytes=a-b`, `a-` or `-n` ranges answer 206 with
`Content-Range`; anything else that is malformed answers 416; several ranges are ignored and the
whole file is sent with 200. `Content-Type` from the suffix (`video/mp4`, `image/gif`,
`image/png`, `application/json`, `text/x-python` for scenes). `Accept-Ranges: bytes`.
`Cache-Control: no-store` on `live` and `status`.

## Live view (`vnc.py`, `live.py`)

`live.frame(since)` picks the source on each call:

1. The VNC address: `vnc_address` if set, else the `vnc` value in art98's status (cached 5 s). If
   there is one, the `Watcher` supplies the frame. The `Watcher` is the plugin's `vnc.py`, kept
   as it was, with three changes: the address comes from the caller; the frame version is a
   counter that also bumps on a resize; and the idle stop (30 s without a request) closes the
   socket and joins the thread.
2. Otherwise a screenshot through the desk with `wait=0`. A `busy` becomes a 503 `busy: a render
   holds the VM`, and the page keeps the last frame. The version is a counter that bumps when the
   PNG's CRC changes; an unchanged frame answers 204.

The reader implements RFB 3.8 for what a view needs: security type `None` only, 32-bit raw
pixels, `DesktopSize`, `FramebufferUpdateRequest` (incremental) and nothing else. It never sends
`KeyEvent` or `PointerEvent`. The test uses a small RFB server thread that sends a 16x8 frame,
then a resize, and records every byte the client sends to prove none is an input event.

## The user interface

### Files and loading

Plain ES modules and one CSS file under `ui/`. Each entry module does:

```js
const React = window.__kirocrew_modules.react
const sdk = window.__kirocrew_modules['@kirocrew/app-sdk']
```

and injects `art98.css` once with a `<link rel="stylesheet" href="/apps/art98/ui/art98.css">`.
Relative imports (`./lib/win98.mjs`) resolve under `/apps/art98/ui/`. Components use `h =
React.createElement` through `lib/h.mjs`. Hooks used: `useAppApi`, `useAppInfo`, `useNotify`,
`useNavigate`. Paths all start `/apps/art98/api/`.

Why no JSX and no build: no Node at install, nothing to commit but source, and the files can be
read as they run. The cost is verbose component code, which the small helpers in `win98.mjs`
absorb.

### Page (`index.mjs`)

```
+-- art98 - Windows 98 ------------------------------------ [_][[]][x] --+
| File  View  Help      (menu bar: decorative labels are real buttons)    |
| [Revert] [Refresh]                                    VM: paused  ...   |
|+------------------------------------+--+------------------------------+|
|| Live view (sunken, teal frame)     |  | [Scenes][Takes][Recordings]  ||
||                                    |  | [History][Settings]          ||
||     (the guest screen)             |  |  tab body                    ||
|+------------------------------------+--+------------------------------+|
| status bar:  art98 0.2.0 abc1234 | token set | VNC on | render off      |
+-------------------------------------------------------------------------+
```

- **Setup checklist.** While `status.problems` has an entry that stops use, the live view is
  replaced by a checklist (the plugin's install skill, as a wizard-looking dialog): checkout set
  and valid, Python 3.11+, token set, VM running (`art98 vm start`), VNC (optional), ffmpeg
  (optional), render allowed (optional). Each line is a mark, a sentence and, where it is a
  setting, a field to fix it.
- **Project selector.** A drop-down in the toolbar, shown when more than one repo is registered.
  With no repo yet the Scenes tab shows "New scenes repo" (owner only) and a sentence that says
  where it will be made.
- **Scenes tab.** A table: name, classes, sections, committed, approval (`approved`, `changed
  since approval`, `not approved`), buttons: View source, Render (one per class), and one per
  section that has a capture. WHEN `dirty` is not empty a banner lists the paths and the button
  reads "Commit and render". A render in progress disables all Render buttons and shows the
  queue position.
- **Takes tab.** A list of takes (branch, ahead of `main`, last subject, diff stat, time of the
  newest render). Choosing one fills a split view: left, its diff (`lib/diff.mjs` colours `+` and
  `-` lines; text nodes only, no `innerHTML`; first 400 lines, "Open full diff" fetches the
  rest up to the cap); right, its newest GIF (fetched with `api.raw()` into a blob URL, so
  cookies are not an issue) with the commit and the scene. Buttons: Approve (owner), Use this take
  (owner, confirm dialog that says it fast-forwards `main`).
- **Recordings tab.** A list grouped by commit (name, size, time, clip mark). The chosen one
  plays in a `<video controls>` in a sunken frame. If the video element fails (an auth problem on
  direct media requests, Not verified) the page fetches it with `api.raw()` into a blob and
  plays that, capped at 64 MB.
- **History tab.** Commits newest first with branch labels, each with its renders (time, scene,
  section, result, Watch, GIF thumbnail). Tick two commits and "Compare" opens the diff beside
  the two GIFs. Owner buttons: "Revert this commit" (confirm), "Commit changes" (shown when the
  main checkout is dirty), and, when `remote_url` is set, Push (confirm dialog showing remote,
  branch and commits ahead).
- **Settings tab.** One field per setting, a note per gate, `vm_token` as a password field that
  shows "set" and sends a value only when typed, a text area for the prompts, a Save button.
  When the caller is not the owner the fields are read-only and a sentence says why.
- **Polling.** `status` every 3 s, `render/current` every 1 s while a job runs, `live` as
  Requirement 12.5, all stopped when `useAppInfo().active === false` or
  `document.visibilityState === "hidden"`, and on unmount.

### Pure logic (`lib/format.mjs`, `lib/live.mjs`)

Functions with no DOM, tested with `node --test`: `bytesLabel`, `agoLabel`, `vmLabel(status)`,
`checklist(status)`, `renderButtonState(status, scene, job)` (disabled while a job runs or
`allow_render` is false; "Commit and render" when dirty), `nextFrameDelay(source, interval,
result)` (the poller's back-off: 250 ms or `interval`, doubling to 5 s after errors, reset on
success), `statusLine(...)`, `diffLines(text)` (classifies each line as add, remove, hunk or
context, and counts), `groupByCommit(history, commits)`, `takeLabel(take)`.

### Side-panel tab and session control

`panel.mjs` renders the same `LiveView` and a one-line status with Revert in a compact window.
It reads `useAppInfo().session` only to label the tab ("chat <key>"). The tab is global: the VM
is global. `session-control.mjs` renders `{session, onClose}` as a small popover: the state line
from `GET status`, Revert (with a confirm line), "Open the page" (`useNavigate()("/apps/art98")`)
and Close. The chip's colour comes from `session-status`, so it is correct before it is opened.

### Windows 98 look (`art98.css`)

Tokens (CSS custom properties on `.a98`, so nothing leaks to the host):

| Token | Value |
| --- | --- |
| `--face` | `#c0c0c0` |
| `--hi` / `--hi2` | `#ffffff` / `#dfdfdf` |
| `--lo` / `--lo2` | `#808080` / `#0a0a0a` |
| `--title-a` / `--title-b` | `#000080` / `#1084d0` |
| `--desk` | `#008080` |
| `--text` | `#000000`, disabled text `#808080` with a white offset shadow |
| `--font` | `"MS Sans Serif", Tahoma, "Microsoft Sans Serif", Arial, sans-serif` at `11px/14px` |

Parts:

- **Raised** `box-shadow: inset -1px -1px var(--lo2), inset 1px 1px var(--hi), inset -2px -2px
  var(--lo), inset 2px 2px var(--hi2)`. **Sunken** is the same with the pairs swapped.
  **Pressed** button: sunken, content moved 1px.
- **Window**: raised frame, a 18px title bar with the gradient, white bold 11px title, three
  caption buttons drawn with pseudo-elements (minimise bar, maximise box, close cross) that do
  nothing and are `aria-hidden` (the host owns the window), an optional menu bar and a status
  bar of sunken cells.
- **Tabs**: raised tabs, the active one 2px taller and joined to the sunken body.
- **Fields**: sunken, white, 1px inner padding. **Scrollbars**: `::-webkit-scrollbar` in face
  colour with a checkered track made by two `linear-gradient`s.
- **Focus**: a 1px dotted black outline inset 3px. No glow.
- **Progress**: a sunken bar of navy blocks (`repeating-linear-gradient`).
- **Live frame**: black, `image-rendering: pixelated`, the frame's own aspect.
- **Reduced motion**: nothing animates except the progress blocks, and that stops under
  `prefers-reduced-motion`.

Icons (`win98.mjs`): `monitor`, `check`, `cross`, `warn`, `play`, `film`, `folder`, `cog`, each an
inline `<svg>` of rectangles and polygons on a 16x16 grid with `shape-rendering: crispEdges`.

## Crew features: used, and skipped

| Feature | Decision | Why |
| --- | --- | --- |
| MCP server | Use | The agent's only way to see and act |
| Agent | Use | A role with exactly the tools it needs, and none it should not have |
| Skills | Use | The scene API is large and changes; skills load only when the words match |
| Backend process | Use | The browser cannot reach the VM, and live frames, ranged video and owner-only actions need a server |
| Dashboard page | Use | Status, history and video playback are not chat-shaped |
| Side-panel tab | Use | Watching the agent act beside its chat is the app's best demo |
| Session control | Use, cut first | A busy or paused VM matters while chatting, and Revert is one click; it is small |
| Command Bar rows | Use, two | Starting a video chat without knowing the agent's name saves a step; more rows would be noise |
| Cron | Use, paused | A nightly render is unattended content, which only a schedule gives. It ships paused because it needs the VM up and the render gates relaxed |
| App config + `kirocrew app config` | Use | Crew stores it and keeps it across updates; the CLI sets it without opening the dashboard |
| `file_send` delivery | Use | Crew already sends video to a linked chat; writing our own would copy its channel logic |
| Signed principal | Use | The only trustworthy way to tell the owner's click from an agent's call |
| `useNotify` | Use | One toast when a dashboard render finishes |
| File-menu items ("Render this .py") | Skip | It would post an arbitrary file path to a backend that runs Python. Scenes come only from a scenes repo's `scenes/` |
| In-gateway backend hooks | Skip | They run inside the gateway, unsandboxed; art98 code and scene children must not |
| `agentTools` | Skip | Third-party apps' declarations are ignored by Crew |
| `credentialMasks`, `agentReadOnlyDirs` | Skip | They would hide the data from the MCP server too, which runs in the same sandbox (Not verified), and the token must be readable by it |
| Job SDK (`permissions.jobs`) | Skip | The render child outlives the page already |
| Notification channels, badge | Skip | The chat already says a render ended; the toast covers the page |
| Link previews, message actions, composer actions | Skip | Nothing to preview or act on |
| Second MCP server (`requests`) | Use | The Request desk's workers must hold no tool that writes scenes or renders agent code. Two servers make that a fact of the tool list, not a rule in a prompt |
| Bots, shipped as `.kirobot` files | Use | The only route 0.14.0 leaves an app (`ctx.crewmate` is off, no manifest field, no template). The owner imports the file; Crew's card shows everything it brings |
| Bot "Add abilities" from an app agent | Use | The documented way a Bot's workers get an app's MCP server and skills |
| `permissions.proposeCrewmate`, `ctx.crewmate` | Skip | `PREVIEW_ENABLED = False` in `apps/crewmate_sdk.py` |
| `permissions.bots` wake and read | Skip | A wake reaches only the conductor, which has no app tools without the `bot_chat_app_tools` preview; the Bot polls through its worker instead |
| `contributes.botChatServers` ("App tools in bot chats") | Skip | Needs a feature preview that is off on LTS, an owner grant and a tick per bot. A worker with the tools does the same job |
| `isolate: "worktree"` runs for parallel takes | Skip | Detached HEAD, restricted roots, and one VM serialises renders anyway |
| Session label (`x-kirocrew-session-label`) | Skip | On kiro-cli Crew leaves the label off a server that declares `autoApprove` (`acp/session_label.py`); the working directory already names the worktree |
| Git panel of the dashboard | Not used by the app | Crew's own Git panel and Edited files tabs already show a worktree's changes, and the owner can use them next to the app's Takes tab |

## The agent and the skills

### Agents

Three files in `agents/`, all with `includeMcpJson: false`, `mcpServers: {}` (Crew merges the
app's own servers into the registered copy, `bridges_agents._own_mcp_servers`), and no shell, file
or web tool. All three passed `check_spec` when I ran it (the director with the `resources` line).

`agents/art98-director.json`, for the owner's chats:

```json
{
  "name": "art98-director",
  "description": "Scene director: drives a real Windows 98 SE desktop through art98 and turns it into scene scripts and videos.",
  "model": "auto",
  "prompt": "<see below>",
  "tools": ["@art98:desk", "@kirocrew-core/file_send", "@kirocrew-core/send_message", "thinking"],
  "allowedTools": [],
  "resources": ["skill://~/.kiro/crew/skills/art98/art98-scenes/SKILL.md",
                "skill://~/.kiro/crew/skills/art98/art98-desktop/SKILL.md"],
  "includeMcpJson": false,
  "mcpServers": {}
}
```

The prompt, in about 25 lines: role; look before you act (`art98_status`, then
`art98_screenshot`); coordinates are guest pixels; one step, then look; when a call answers
`busy`, wait and retry once or twice, never in a loop; on `disabled`, `not_approved`, `no_token`,
`dirty_tree` or `not_configured` stop and tell the owner what to change, and never try another
route; never ask for or repeat a token or product key; every save is a commit, so say the short
commit and branch; name files as `scenes/intro.py`, `recordings/<sha12>/intro_Hello.mp4`; the
guest has no network and only base Windows 98 programs; finish by saying what file was made and
send the video with `file_send` only when asked or when the job says so. The skills carry the
detail.

`agents/art98-studio-worker.json`, the kit a Studio bot's workers take:

```json
{
  "name": "art98-studio-worker",
  "description": "Kit for the Studio bot's workers: write scene takes on branches, render them, and report the commit and the GIF.",
  "model": "auto",
  "prompt": "<the worker's procedure, about 20 lines, see \"The Studio bot\">",
  "tools": ["@art98:desk", "thinking"],
  "allowedTools": ["@art98:desk/art98_save_scene", "@art98:desk/art98_branch",
                   "@art98:desk/art98_switch", "@art98:desk/art98_render",
                   "@art98:desk/art98_takes", "@art98:desk/art98_combine"],
  "resources": ["skill://~/.kiro/crew/skills/art98/art98-scenes/SKILL.md",
                "skill://~/.kiro/crew/skills/art98/art98-studio/SKILL.md"],
  "includeMcpJson": false,
  "mcpServers": {}
}
```

Its prompt replaces the bot's behaviour directions for workers (Crew's rule for an added agent's
instructions), and says: read `art98_status` first and stop if `repo.worktree` is `main`; every
save and render passes `branch`; render only what is saved; never push, reset or rebase; report
the commit, the branch, the recording ref and the GIF path. `allowedTools` lets the worker save,
branch, render and read takes without a card. They write only into the scenes repo, and a render
is still behind `allow_render` and the owner's approval. Drive tools (click, type, key, open,
revert, win32) are in the server but not in `allowedTools`, so each one raises a card.

`agents/art98-desk.json`, the kit the Request desk's workers take:

```json
{
  "name": "art98-desk",
  "description": "Kit for the Request desk's workers: fill one fixed Windows 98 template and return the GIF.",
  "model": "auto",
  "prompt": "<about 12 lines, see \"The Request desk\">",
  "tools": ["@art98:requests", "thinking"],
  "allowedTools": ["@art98:requests/art98_request_scene"],
  "includeMcpJson": false,
  "mcpServers": {}
}
```

`art98_request_scene` is in `allowedTools` because its input is validated data and its code is the
app's own. The gate is `allow_requests`. The desk agent carries no skill: the tool descriptions
and `art98_help("templates")` hold everything it needs.

What none of this controls: a Crew Bot's worker also has Crew's default worker tools. The app
cannot remove a shell from it. In Normal mode those tools raise approval cards for the owner,
which is the real control, and the README says so.

### `art98-desktop`

Triggers: `windows 98`, `win98`, `art98`, `screenshot the vm`, `desktop`. Contents: the loop
(status, screenshot, act, look); coordinates and modes (the screen may be 640x480 to 1280x1024,
read the size from the screenshot result; the image is 1:1); pacing (type about 10 characters a
second, split long text); `busy` handling; Windows 98 facts (Notepad has no Ctrl+A; double-click
timing is 500 ms; a menu stays open until dismissed; right click then `esc`); what `revert` does;
how to read `art98_actions`; what never to do.

### `art98-scenes`

Triggers: `scene`, `render`, `art98 scene`, `animation`, `video of`. Contents, each checked
against `docs/scenes/*.md` on `dev`:

1. The template (checked for names and attributes):

   ```python
   from art98.anim import *


   class Hello(Scene):
       output_fps = 24
       desktop = "blank"  # black, no icons or taskbar; "stock" is the normal desktop

       def construct(self):
           self.play(Backdrop((120, 128, 176)))
           self.pause(0.5)
           pad = Notepad(at=(160, 120), size=(420, 240))
           self.add(pad, id="pad")
           self.play(TypeWithCursor(pad, "Hello from Kiro Crew."))
           self.pause(1)
           self.play(Close(pad))
   ```

2. A sections example (`self.section("write", self.write)`, `self.prop("pad")` in the next
   section, ids required, `--section` needs one full render first, a capture goes stale when the
   scene's inputs change).
3. Mapping from the action log to a scene:

   | Live action (`art98_actions`) | In a scene |
   | --- | --- |
   | `open notepad.exe` | `pad = Notepad(at=(x, y), size=(w, h))` then `self.add(pad)`; take `at` and `size` from `art98_windows` |
   | `open mspaint.exe`, `winmine.exe` | `Paint(...)`, `Minesweeper(...)` |
   | another base program, such as `calc.exe` | `Win(command="calc.exe", class_name="SciCalc", at=...)` |
   | `click x y` | `self.play(Click((x, y)))`, with `pointer_visible = True` |
   | `click ... double` / `right` | `DoubleClick((x, y))` / `RightClick((x, y))` |
   | `type "..."` into Notepad | `TypeWithCursor(pad, "...")`; elsewhere `TypeKeys("...")` |
   | `key enter alt+f4` | `Keys("enter", "alt+f4")` |
   | Start menu or taskbar clicks | needs `desktop = "stock"`; the blank desktop has neither |
   | `revert` | nothing: every scene starts from `ready` |

   A window that a click opens is not tracked: wrap the click in `with self.claim(...)` and add
   the window as a prop, or art98 raises `UntrackedWindow`.
4. The programs that exist, the animations, `Menu`, `Dialog` (icons, buttons, `Close(box,
   via=box.button("Yes"))`), `Backdrop`, `set_state` and `get_state`, `cut()`.
5. Workflow: `art98_save_scene` (a commit; give a one-line `message`), `art98_render`, read the
   error (it ends with the file and line), `art98_read_scene`, fix, save again (each save is a
   commit; the old text stays in history), render again, at most three tries. Read the commit
   and branch in every result. For an alternative, `art98_branch`; to compare, `art98_takes` and
   `art98_diff`. States and pictures are the owner's files in `states/` and `assets/`; a scene
   names a state as `../states/clean.json`. Put shared code in a top-level `scenes/<helper>.py`
   (art98 puts `scenes/` first on `sys.path`).
6. Pitfalls: `busy`; `disabled`, `not_approved` and `dirty_tree` are the owner's call; a render of
   the same commit, scene and section replaces its earlier recording; a `--section` render needs
   a full render of the same commit first, and a changed helper or class attribute makes the
   capture stale (`stale_capture`: render the whole scene); `output_fps`, not `fps`; the screen is 16-bit and Windows
   rounds colours (use values that are multiples of 8, such as 120 or 248, for a flat desktop;
   carried from the plugin's skill, to re-check, Not verified); Notepad has no Ctrl+A; a
   Yes/No box has no Cancel and ignores the close button; audio does not exist; only base
   Windows 98 programs; a scene that defines no `Scene` subclass is a helper module.
7. Delivery: `file_send` with the `path` (video) or `gif_path` from the render result; chat
   channels may refuse a large video, so prefer the GIF and keep scenes short (limits not
   verified).

### `art98-studio`

Triggers: `studio`, `weekly short`, `take`, `check-in`, `art98 studio`. Contents: the Studio bot's
procedure (see "The Studio bot"): the three worker briefs; the take workflow; the check-in
format; the rules about the repo path and the branch; what to do on `not_approved`, `dirty_tree`,
`wrong_branch`, `stale_capture` and `busy`. Its text is also what `art98_help("studio")`
returns and what the bundle carries (the same file, copied by `tools/build_bots.py`; a test
compares them).

### `art98-setup`

Triggers: `install art98`, `set up art98`, `art98 setup`, `art98 vm`, `art98_status says`.
Contents: what the owner needs (Linux, Docker or Podman with the compose plugin, Python 3.11+,
`uv`, ffmpeg, their own Windows 98 SE disc and key, about 3 GB and 25 to 40 minutes for
`art98 up`); the steps, each marked who runs it:

| Step | Who | Command |
| --- | --- | --- |
| Get art98 | owner | `git clone https://github.com/StanLukuvka/98artware 98artware` |
| Check the machine | agent or owner | `uv run art98 doctor` (read-only) |
| Install Windows, once | owner | `uv run art98 up --iso /path/to/win98se.iso` |
| Start the VM (add the VNC override for the live view) | owner | `uv run art98 vm start` |
| Check it | agent or owner | `uv run art98 vm status` (read-only) |
| Point the app at it | agent or owner | `kirocrew app config art98 set art98_dir /path/to/98artware` |
| Give the app the token | owner only | paste it into the Settings tab, or `kirocrew app config art98 set vm_token ...` |
| Check | agent | `art98_status`, then `art98_screenshot` |

Rules in the skill: never run `art98 up`, `art98 setup`, `art98 vm start` or `art98 vm stop`;
never read, list or copy `work/`; never read or print the token or the product key; the agent
asks the owner to run those. Pitfalls from the plugin's install skill that still hold: `busy`
means a render holds the VM; `art98 up` is quiet for a long time; on rootless Podman check the
engine socket; a stale image needs `art98 up --rebuild` (art98's own message says so).

## Bots

Round 1 had no bots. The owner picked two (B1 and B4, in the research's numbering) and, optionally,
a third (B2). This section is what 0.14.0 lets an app do, then each bot.

### What an app can do with bots in 0.14.0

| Want | Possible? | How the app does it |
| --- | --- | --- |
| Create a bot from the app | No | `ctx.crewmate.propose` is `None` for every app (`PREVIEW_ENABLED = False`) |
| Ship a bot | Yes, as a file | A `.kirobot` zip in the repo. The owner clicks Bots, Import from file. The card lists everything it brings and creates the bot in Normal mode |
| Give a bot's workers the app's tools and skills | Yes, by the owner | Edit bot, Abilities, Add abilities, pick the app's agent. The copy takes servers, skills, resources and `allowedTools`; the agent's prompt replaces the worker's behaviour directions |
| Give a bot's own chat the app's tools | No, by default | `bot_chat_app_tools` is a feature preview, off on LTS. The conductor hands tool work to a worker |
| Let people other than the owner reach a bot | Slack and shared crews | `!channel bot <name>` (owner sets it); a shared crew's teammates. Not Discord (`!bot` is owner-only), not Telegram |
| Make bots talk to each other | No | "One bot cannot read another bot's memory, send messages to another bot's thread, or control its workers" (`bots-how-bots-work.md`). Director, writer and reviewer are worker briefs under one bot |

### The bot files (`bots/`, `tools/build_bots.py`)

Each bot is a plain folder, built into `<name>.kirobot`:

```
bots/art98-studio/
  kirobot.json        {"format": "kirocrew.kirobot", "formatVersion": 1, "name": "art98-studio",
                       "description": "...", "skills": [{"name": "art98-studio", "source": "bundled"}],
                       "sender": {"label": "98artware-kirocrew"}}
  agent.json          {}
  rules.json          {"rules": "<text, at most 4000 characters>"}
  goals.json          {"longTerm": "<one sentence>"}
  crons.json          [{"name": "...", "cron_expr": "0 9 * * 1", "message": "..."}]
  skills/art98-studio/SKILL.md
```

- `build_bots.py` writes a zip with sorted entry names, fixed timestamps (1980-01-01), deflate, no
  folder entries, mode 0644, JSON with two-space indent and a trailing newline, so the bytes are
  the same on every run and the test can compare them. It copies `skills/art98-studio/SKILL.md`
  from the app's own skill folder, so the bot and the app never drift.
- It checks the caps itself (8 MiB, 64 entries, JSON parts under 64 KB, skill file under 256 KB,
  rules under 4000 characters, name under 25) and, when `kiro_crew` is importable, runs
  `read_crewmate_file` and `crewmate_import_params` and asserts `not_imported` is absent. I ran
  both on a test bundle in memory: they accept this layout, list `keyResults` as not imported, and
  refuse `agent.json` with an MCP server (`needs_mate_config`).
- What the import card does with it (`change_card_catalog_plans._import_preview`): creates the bot
  with `approval_mode: "normal"`, sets the goal, writes the rules, writes the skill folder under
  the bot's workspace `.kiro/skills/`, and creates each cron paused and bound to the bot. A bot
  with the same name already refuses (`already_exists`).
- No `allowedTools`, `autoApprove`, `permissions`, MCP server, avatar or script cron, so the card
  is "normal risk" with no code-execution acknowledgement.

### The Studio bot (`art98-studio`)

**Goal** (`goals.json`): "Publish one 20 to 40 second Windows 98 short a week. Each is written as
scenes in the scenes repo and rendered with art98."

**Rules** (`rules.json`, written out in full by the task; the points, in this order):
scope (base programs, no audio, four resolutions, one VM, never ask for the token); you are the
director, you never write scenes yourself, you hand each task to one worker at a time with
`session_create`, `session_send` and `session_read_message`; every brief starts with
`Scenes repo: <absolute path>` and `Branch: <name>` (Crew moves the worker into your worktree only
when the brief names a path in the repo; ask the owner once for the path and keep it in notes);
the three briefs are in the skill; takes for a hard brief (two or three, `take-<week>-a`, `-b`,
`-c`, started from `main`, one after another); at most three fix rounds; the check-in format;
you cannot merge, the owner presses "Use this take"; never `git push`, `reset`, `rebase`,
`clean`, `checkout --` or `--force`; on `disabled`, `not_approved`, `no_token` or `dirty_tree`
stop and tell the owner.

**Crons** (message crons, imported paused):

| Name | `cron_expr` | Message |
| --- | --- | --- |
| Studio weekly brief | `0 9 * * 1` | "Start this week's short. Pick a brief in one sentence. For a hard brief plan two takes. Then hand the first take to a writer worker as the art98-studio skill says." |
| Studio check-in | `0 16 * * 5` | "Weekly check-in. Hand a worker the reviewer brief for every take of this week, then post the check-in in the format of the art98-studio skill." |

**The three worker briefs** (the skill holds them as fill-in text; every one starts with the repo
and branch lines):

| Role | Brief says | Tools it uses |
| --- | --- | --- |
| Writer | `art98_status`; stop if `repo.worktree` is `main`; `art98_branch` or `art98_switch`; write `scenes/<week>_<a>.py` for the brief; `art98_save_scene` with `branch` and a `message`; report commit, branch, file, section names. Do not render | status, branch, switch, save, read, screenshot, windows |
| Renderer | `art98_switch` to the branch; `art98_render` the scene; on `not_approved` report the digest and stop; on a failure read the error, fix with `art98_save_scene`, render again, at most three rounds; report commit, `recording`, `gif` | status, switch, read, save, render |
| Reviewer | `art98_takes`; `art98_contact_sheet` of the take's recording; `art98_diff main` to the branch; check a short list (a window off screen, an unexpected message box, text cut off, a section far longer than the rest, anything but base programs); report pass or the problems with the frame number | takes, contact_sheet, diff, media |

**Flow of a week:**

```
Mon 09:00 cron "Studio weekly brief" wakes the conductor
  conductor: picks a brief, maybe 2 takes
  conductor -> worker (writer, take a) -> commit on take/w49-a                [one worktree, one worker]
  conductor -> worker (renderer, take a) -> render -> GIF filed under the commit
  (a render of an unapproved scene answers not_approved: the owner presses Approve on the Takes tab)
  ... same for take b
Fri 16:00 cron "Studio check-in"
  conductor -> worker (reviewer) -> art98_takes: diff stat, excerpt, GIF path per take
  conductor posts the check-in: per take branch, commit, +N -M, ![GIF](path), one sentence
owner: opens Windows 98 -> Takes, sees diff beside GIF, presses "Use this take" (fast-forward main)
```

**What the owner clicks, in order** (the README carries this list):

1. Windows 98 page, Settings tab: set `art98_dir` and the token (done once), tick `allow_render`.
   For an unattended week also set `render_approval` to `off`; otherwise leave `owner` and press
   Approve on the Takes tab when a worker reports `not_approved`.
2. Windows 98 page, Scenes tab: press **New scenes repo**. Copy the folder it shows.
3. Crew, Bots, **Import from file**, choose `art98-studio.kirobot` (in the app folder under
   `bots/`, or from the repo checkout). Read the import card (it shows the goal, the rules, two
   paused schedules, the skill it brings, and Approval: Normal) and confirm it.
4. Open the bot, select its name, then the pencil (**Edit bot**), **Abilities**, under **Add
   abilities** pick **art98-studio-worker**, read the preview, press **Add**.
5. Profile card, **Profile**, **Settings**: set **Workers at once** to 1. Leave permissions on
   Normal and Heartbeat off.
6. In the bot's chat send: "The scenes repo is at <folder>. Propose milestones for your goal: a
   brief picked, a take rendered, a final cut chosen, a weekly check-in posted." Approve the goal
   card and the milestones card.
7. Profile card, **Goals**: turn on the **Weekly report**. **Schedules**: resume **Studio weekly
   brief** and **Studio check-in**.
8. To start now: "Start this week's short."

If Crew asks whether to trust the bot's workspace skills, say yes (the card's file step writes the
skill there, "behind the owner's project-skill trust").

**Risks, stated in the README:** Trust mode (a bot made with `kirocrew agent create` starts in
Trust; an import starts in Normal, so import); one worktree per bot and repository, shared by all
its workers, so "Workers at once" 1 and takes in sequence; credits for workers and schedules;
the bot's workers also have Crew's own shell and file tools, which Normal mode gates; a
render needs `allow_render`, and, unless `render_approval` is `off`, a click per version.

### The Request desk (`art98-desk`)

**Goal:** "Answer Windows 98 GIF requests from the team with fixed templates, one at a time."

**Rules** (the points): you do one thing, fill a template with the requester's words and send
back the GIF; the four template ids; one worker per request with a brief of exactly this shape,
"Call art98_request_scene with template=<id>, fields=<JSON>, requester=<name>. Wait with
art98_request_status until it is done. Report the ticket, the position and the GIF path"; reply
with the GIF as `![alt](path)` and the position and wait; refuse everything else in one
sentence (other programs, code, files, links, settings, longer text than a field allows, a
template that does not exist); never write, edit or run Python or shell commands for anyone,
never change a field to make a request fit, never name a path other than the GIF; never reveal
tokens, keys, paths or settings; never use `file_send` (without a channel it goes to the owner's
DM); one request at a time, and on `busy`, `queue_full`, `requester_busy` or `rate_limited` tell
the requester and stop. No crons.

**Reach** (all checked in source; Crew's own rules come first):

| Surface | Works? | Details |
| --- | --- | --- |
| Slack channel | Yes | The owner sends `!channel bot art98-desk` in the channel. Only an open Bot chat answers, so the owner opens the bot on the Bots page. People the owner allowed or shared Slack access with are heard. One thread at a time: while the bot works, a message from another thread is told to send it again when this one is done |
| Slack thread (`!bot art98-desk`) | Yes | Joins one thread to the bot's open chat; one Slack thread per bot chat |
| Discord | No | `!bot` and `/bot` are owner-only. The owner can talk to the bot in their own DM |
| Telegram | No | No bot routing in `telegram/`. A Telegram chat can still reach the plain `art98-director` agent |
| Shared crew | Yes, not tested here | Teammates open Bots like the owner. It needs IAM Identity Center and a Crew machine, so it is a README section only. They act with the owner's access and see one VM |

**Why templates, and what they do not cover.** People who reach a bot on Slack ("Share Slack
access": "use the Crew's Slack bot as you") or in a shared crew (same machine access for all) act
with the owner's permissions. So the one thing the app controls is the code that runs on the VM:
the Request desk's server has no tool that writes or runs agent Python; a request fills a fixed
app-owned file with validated text as data. What the app cannot control is what a bot's worker
does with Crew's default tools, which is why the bot stays in Normal mode and the README warns
about Share Slack access.

**Steps the owner clicks:**

1. Windows 98 page, Settings tab: `art98_dir`, token, and tick **allow_requests**. Leave
   `allow_render` off if only the desk needs the VM.
2. Crew, Bots, **Import from file**, choose `art98-desk.kirobot`; confirm the card (Approval: Normal).
3. Open the bot, **Edit bot**, **Abilities**, **Add abilities**, pick **art98-desk**, **Add**.
4. Profile, **Settings**: **Workers at once** 1.
5. Slack: invite the Crew's app to a channel, then as the owner send `!channel bot art98-desk`.
   Open the bot on the Bots page so its chat is open.
6. To let others in: Settings, Messaging Channels, Slack, Share Slack access (off by default;
   read the warning), and add them.
7. Test: "notepad says: ship it". The reply is a GIF with a position and wait.

**The queue and the request, step by step** (`request_desk.py`):

1. Validate `template` and `fields` (below). Refuse on `disabled` (no `allow_requests`),
   `bad_fields`, `queue_full`, `requester_busy`, `rate_limited`.
2. `queue.enqueue("request", priority=1, requester, template)`; ticket `r-<epoch>-<n>`.
3. Wait up to `wait_s` (default 90, at most 100) for the head of the queue; on timeout answer
   `{"ok": true, "state": "queued", "ticket", "position", "eta_s"}` and the worker asks again
   with `art98_request_status(ticket, wait_s)`.
4. At the head: make `requests/<ticket>/`, copy `templates/<id>.py` to `scene.py`, write
   `fields.json`, and call `render.run` with `source = "request"` and the settings of
   Requirement 22.5. Output `recordings/requests/<ticket>.mp4` and `.gif`.
5. Remove the scratch folder. Check the GIF is at most 8 MB (`too_large`). If `copy_to_cwd` and
   the worker's working directory is in no git repository, copy the GIF to
   `art98-out/<ticket>.gif` there.
6. Answer `{"ok": true, "state": "done", "ticket", "gif_path", "gif_in_cwd"?}`; history gets a
   line with `source: "request"`, `template`, a sha256 of the canonical fields, and no commit.

### Request templates (`templates/`, `request_templates.py`)

Four app-owned scene files, base Windows 98 programs only, 800x600 on a blank desktop (a setting
of the template, not of the request), each at most 20 seconds, silent. `request_templates.py`
holds, per template, the field schema and the validators; the `.py` files hold only the scene.

| Template | Fields | What happens |
| --- | --- | --- |
| `notepad-says` | `text` (1 to 120, printable ASCII, one line), `backdrop` (`teal`, `navy`, `grey`, `maroon`, `olive`, `black`) | Notepad opens on that colour, types the text, pauses, closes |
| `message-box` | `title` (1 to 40), `message` (1 to 120), `icon` (`info`, `warning`, `error`, `question`), `buttons` (`ok`, `yes-no`) | A Windows 98 message box appears, the pointer presses a button, it closes |
| `calculator` | `expression` (digits and `+ - * /`, at most 24 characters, at most 3 operators, each number at most 6 digits) | Calculator opens, the keys are pressed, the result stays on screen |
| `paint-doodle` | `shape` (`smiley`, `heart`, `house`, `star`), `colour` (`red`, `blue`, `green`, `black`, `yellow`, `purple`) | Paint opens, draws the fixed shape with strokes in that colour |

The colour names map to RGB values that are multiples of 8, because the guest screen is 16-bit and
Windows rounds other values (the plugin's advice, to re-check, Not verified).

A template looks like this (the task writes the four against art98's docs and checks every name
against `art98.anim.__all__`):

```python
from __future__ import annotations

import json
from pathlib import Path

from art98.anim import *

FIELDS = json.loads(Path(__file__).with_name("fields.json").read_text(encoding="utf-8"))


class NotepadSays(Scene):
    output_fps = 24
    desktop = "blank"

    def construct(self):
        self.play(Backdrop(COLOURS[FIELDS["backdrop"]]))
        pad = Notepad(at=(160, 120), size=(420, 240))
        self.add(pad, id="pad")
        self.play(TypeWithCursor(pad, FIELDS["text"]))
        self.pause(1)
        self.play(Close(pad))
```

`COLOURS` is a literal dict in the template. The text is only ever an argument to a typing
animation; it is never parsed, formatted into code or used as a path. A test reads each template
with `ast` and fails on any import other than `art98.anim`, `json`, `pathlib` and `__future__`,
any call to `eval`, `exec`, `compile`, `__import__`, `getattr` with a non-literal name,
`open`, `os` or `subprocess` use, and any `Path` argument other than `fields.json`.

Validation (`validate(template, fields)`): the field names must match exactly (no extras, none
missing); a text field must be `str`, `1..max` characters, every character 0x20 to 0x7E (so US
keyboard typeable, which also matches `art98_type`'s rule), no leading or trailing space; a choice
must be one of the listed values; the expression must match
`^[0-9]{1,6}([+\-*/][0-9]{1,6}){0,3}$`. The fields are written with `json.dumps` and read back
with `json.loads`; a test feeds quotes, backslashes, `"""`, `{`, `%s`, `$(x)` and a 10 KB string
and asserts the scene file is byte-identical to the template.

### The regression keeper (optional, first to cut)

Falls out of the commit-keyed history at a small cost, so it is described and marked.

- **Baseline.** The owner presses "Accept as baseline" on a History row (owner only). The app
  runs `ffmpeg -i <recording> -f framemd5 -` once and stores `{scene_key, commit, recording,
  frames_sha256, frames, ffmpeg_version}` in `baselines.json`. The scene key is
  `<project>|<scene file>|<Scene>|<section>`.
- **Check.** `art98_check(scenes)` renders each listed scene at the worktree's HEAD (through the
  queue, `source = "tool"`), hashes its frames the same way, and compares. A difference gives the
  first differing frame index and `git log --format=%h %s <baseline commit>..HEAD -- scenes/
  states/ assets/` as suspects. Different ffmpeg versions are reported, not compared.
- **Bot.** `bots/art98-keeper/` follows the same layout as the Studio bot: a goal ("Every listed
  scene renders frame-identical to its accepted baseline"), rules (never accept a baseline, never
  `git revert` yourself, report suspects), and one nightly message cron, paused. It asks the owner
  to press Accept or Revert on the dashboard.
- **Not verified:** that art98's renders are frame-deterministic between two runs. The first
  manual check renders one scene twice and compares. If that fails, the keeper is dropped.
- **Cut:** delete `keeper.py`, `art98_check`, the baseline button and the bot folder; nothing
  else refers to them.

## Cron

`message` (written out in full in the manifest by the cron task):

> "It is the nightly haunted desktop. 1. Call art98_status. If the VM is not connected, call
> send_message with the reason and stop. 2. Call art98_daily_prompt. 3. Follow the art98-scenes
> skill: write one scene of 10 to 20 seconds for that prompt and save it as haunted-<date>.py (a
> commit in the scenes repo), then render it. If the render fails, fix the script and try again,
> at most three times, then send_message what went wrong and stop. 4. Call file_send with the
> render's gif_path (or path) and a one-line caption. Do not revert the desktop and do not call any tool not needed for
> these steps."

It needs `allow_render` on and `render_approval` `off` (nobody is there to approve at 03:00), a
running VM, `git`, and `ffmpeg` for the GIF. The cron's chat has some working folder; the repo is
found by Requirement 18.1, so nightly scenes go into the same repo as the owner's other work
unless the cron's folder is in a code repository (then `scenes_repo` or the default repo). A paused cron stays visible on
Crew's Schedule page and is resumed there. Disabling the app deletes its cron; enabling it
re-registers it paused.

## Security notes

Assets: the owner's machine (a render runs Python on it), the VM token, the Windows product key,
`work/`. Actors: the owner; `art98-director` (no shell); any other Crew agent with a shell or
file tools; other local processes and users; a prompt-injected agent.

| Control | What it stops | What it does not |
| --- | --- | --- |
| `allow_render` off | Any agent or button running scene code | Nothing once the owner turns it on |
| Owner approval by digest | An agent without a shell running code the owner has not seen | A process that can write the worktree's `scenes/` at the instant between check and run; data files a scene reads |
| Render child with a scrubbed environment and its own process group | A scene reading Crew's API keys from the environment; a hung render outliving the timeout | A scene reading files the owner can read, or the token it is given. A render is not a sandbox |
| `allow_win32` off | The director reaching further than clicks | |
| The director has no shell or file tool | Reading `config.json` (the token) or `work/`; running art98 around the gates | Any other agent the owner runs with a shell. Such an agent can run `art98` itself, token or not (it can read `work/vm.token`); the app's gates do not bind it |
| Signed principal on the backend | An agent or a `?token=` link changing settings, approving a script or starting a render | A local process that can read the app secret (Crew keeps it out of the sandbox) |
| Bare-name media paths | Reading or writing outside the media folders | |
| Token never returned or logged | The token reaching the model through the app | The model asking Crew's file tools to read `config.json`, if the agent has them |
| No `work/` access, no docker | The app reading the image or key | art98's own `status()` runs `docker compose ps` |
| VNC reader sends no input, loopback only | The live view changing what the VM does | |
| Scenes are committed before they run (`dirty_tree`) | A render of text nobody saved or approved; a recording with no commit to point at | A process that edits the worktree between the status check and the child's import |
| The git allowlist and hardened runner | Any caller of the app resetting, force-pushing or rewriting history; repo hooks, fsmonitor and external diff programs running in the app's git calls | A bot's own shell running `git reset` (Crew's approval card is its control) |
| Foreign repos are never touched | The app committing into a code project the chat happens to be in | |
| Push only by the owner's click | A tool, cron or bot sending the owner's work to a remote | Anyone who can click as the owner |
| Two MCP servers, and `art98-desk` mounts only `requests` | The Request desk's workers saving, rendering or driving anything | The worker's own Crew shell and file tools; Normal mode and the cards are the control |
| Templates read validated data from `fields.json` and never evaluate it | A requester's text becoming code | A change to `templates/*.py` by a process that can write the installed app tree; the manifest notes the tree is writable inside the sandbox |
| `allow_requests`, queue caps, per-hour caps | A channel filling the VM's queue or the disk with GIFs | A determined insider with the owner's permissions |
| Import in Normal mode, no grants in the bundle | A bot file widening permissions by itself | The owner pressing the card |
| Share Slack access | | People added there use the bot as the owner. The README warns |

The token sits in `config.json` as plain text, in a folder Crew makes owner-only (0700). The README
says so and names the safer option the owner already has: `[vm] token_file` outside `work/` in
their art98 settings, with no `vm_token` set.

## Testing

Everything runs with `pytest` from the repository root, with no VM, gateway, Docker or network.
`pytest.ini` sets `pythonpath = .` and `testpaths = tests`.

The tests sit in one folder per area under `tests/` (`scenes`, `render`, `desk`, `backend`, `tools`,
`bots_agents`, `docs_repo`, `settings`). Each folder is also a pytest marker, set on its tests by
`tests/conftest.py` and registered in `pytest.ini`, so `pytest -m scenes` runs one group. Fixtures used
by several groups are in `tests/conftest.py`; a group's own are in its `conftest.py`. The fakes (the
desk and renderer, the VNC and render servers, the fake art98 tree) are in the `tests/fakes/` package.

| Test file | What it proves |
| --- | --- |
| `docs_repo/test_repo_rules.py` | No forbidden root files, no `data/`, no vendored art98, no Microsoft asset types, no `@font-face` or `url(` in CSS, `.lad/` ignored, MIT licence text, no attribution text in any tracked text file, every manifest path exists |
| `docs_repo/test_manifest.py` | `app.json` shape; with `kiro_crew` importable, `AppManifest.validate()` is empty and the agent spec passes `check_spec` (skipped otherwise); command `agent` names an app agent; limits (8 tabs, 2 controls) |
| `bots_agents/test_skills.py` | Front matter keys; every python block parses; every name used is in the pinned `art98.anim` name list |
| `scenes/test_paths.py`, `scenes/test_media.py` | Name validation table (`..`, `/`, NUL, long, hidden, wrong suffix), `data_dir` resolution order, seeds copied once |
| `settings/test_config.py` | Defaults, range fallbacks with `problems`, secret masking, update all-or-nothing, the lock |
| `desk/test_fake_desk.py`, `tools/test_desk_tools.py` | Each tool's result shape against `FakeDesk`; gates; `art98_actions` after a revert; the 300 character limit; `screenshot_after` precedence; the VM state |
| `desk/test_art98_api.py` | The adapter against `tests/fakes/fake_art98/`: import, conflict, Python check, `cwd` restore, token rules (including `token_file` inside `work/`), no touch of `work/` (a tracer on `open`, `os.scandir`, `Path.open`), bytecode off |
| `desk/test_release.py` | Enter/exit counts after success, guest error, `Busy`, an exception halfway through typing, a timeout, `SystemExit`, and a SIGTERM to a real MCP subprocess mid-call |
| `tools/test_mcp_wire.py` | A subprocess speaks JSON-RPC: initialize, list, call; an image block; stdout stays clean when a tool prints; a bad line; progress; cancel |
| `scenes/test_gitcmd.py` | Every allowed command in a temp repo; every refused command and flag (`reset`, `rebase`, `checkout`, `restore`, `clean`, `stash`, `branch -D`, `--force`, `-f`, `+refspec`, `update-ref`, `gc`) answers `refused` and changes nothing; hooks and fsmonitor in the repo's own config do not run; an `include.path` or filter config is `unsafe_repo`; env scrub; output cap; timeout kills the group |
| `scenes/test_repo.py` | `resolve` for each case: registered main checkout, a linked worktree (made with `git worktree add` in the test), a foreign repo (never touched, nothing written), no repo (per-project folder), `scenes_repo`, default; creation commit, layout, `.gitignore`, identity fallback; `repo_busy` on `MERGE_HEAD`; detached head; the write lock; the commit message rules; unchanged save makes no commit; `would_lose_changes` |
| `scenes/test_scenes.py` | Classes, sections, name rules, stdlib names refused, syntax error line, atomic save, digest changes with an imported module, digest the same from a working tree and from `git show`, `class_level_digest` ignores method bodies and sees `desktop` |
| `scenes/test_captures.py` | A helper change or a class-attribute change makes `stale_capture`; a section-method change does not (art98's own rule); a branch switch with a surviving capture; `moved` records nothing |
| `scenes/test_takes.py` | `art98_branch` from `main` in a main checkout and in a linked worktree (prefix rule), `exists`, `switch` on a clean and a dirty tree, `art98_takes` numbers and excerpt cap, `art98_diff` caps and bad revs (`-x`, `a..b`, `@{`, a space, a missing branch), `copy_to_cwd` allowed in a registered repo and outside any repo and refused in a foreign repo, `wrong_branch` |
| `desk/test_gates.py` | Approve, change, re-ask, history cap |
| `render/test_render.py` | argv/env/cwd for both launchers (with `--gif` and the three GIF options); a real child against the fake CLI: success, failure line parsing, busy, `no_capture`, timeout kill of the whole group, canary variable absent, history line with commit and branch, sidecar written, outputs under `recordings/<sha12>/`, the same commit replaces, a new commit does not, `dirty_tree`, `moved`, activity cleared |
| `render/test_queue.py` | Order by priority then arrival, limits and codes, dead entry pruned, heartbeat, two processes (a subprocess) taking turns, `finish` in a `finally`, ETA from recent durations, hourly caps from history |
| `bots_agents/test_request_desk.py` | Template list; each field validator with good and bad values; the injection strings leave the scene byte-identical; `disabled` without `allow_requests`; request render through the fake CLI with `source = "request"`; scratch folder removed; GIF over 8 MB refused; `copy_to_cwd` skipped inside a git repo; the `requests` profile lists exactly four tools and refuses any other |
| `bots_agents/test_templates.py` | The AST rules on every `templates/*.py` (allowed imports, no `eval` and friends, only `fields.json` is read); every name used is in the pinned `art98.anim` list; each template, run with a fake `art98.anim`, builds a scene from sample fields |
| `bots_agents/test_bots.py` | `build_bots.py` output equals the committed `.kirobot` bytes; the caps; with `kiro_crew` importable: `read_crewmate_file` and `crewmate_import_params` accept each file with no `not_imported`; no grant keys, no MCP server, no script cron; the Studio skill in the bundle equals `skills/art98-studio/SKILL.md`; the Studio rules contain the `Scenes repo:` brief line, the Desk rules name the four template ids; names at most 24 characters |
| `tools/test_help_tool.py` | `art98_help` returns each skill's body, refuses an unknown topic, and the `requests` profile serves only `templates` |
| `render/test_combine.py` | Command building; with ffmpeg: two clips of different sizes join; fade; gif; a failure leaves no `.part` file |
| `backend/test_auth.py` | Signature accept and refuse (stale, wrong body, wrong target, missing secret); principal kinds; replay; owner-only routes |
| `backend/test_routes.py` | Every route, with the server on port 0: statuses, 413, 404, Range (206/416/ignored multi), `since` 204, 409 on a second render, settings masking, prompts |
| `desk/test_vnc.py` | The watcher against a fake RFB server: frames, resize, sends no input, idle stop, retry limit |
| `desk/test_live.py` | Source choice (VNC, screenshot), busy -> 503, version counters |
| `bots_agents/test_agents.py` | The three agents' tools are exactly as named and none has a shell, file or web tool; the director's prompt names the stop codes; no host path; `check_spec` is empty for each when `kiro_crew` is importable; every `resources` entry names a skill the app ships |
| `backend/test_owner_routes.py` | Each owner route against all five principal kinds: only `owner-session` acts, and a refusal changes nothing |
| `desk/test_art98_contract.py` | With `ART98_DIR` set: every adapter name exists, signatures match, `dependencies == []`, `anim.__all__` covers the skill's names. Skipped otherwise |
| `ui/test/*.test.mjs` | The pure functions, run by `node --test` when `node` exists; a Python wrapper test runs them and skips without node |
| `backend/test_ui_static.py` | Every `.mjs` passes `node --check` (when node exists); relative imports resolve; CSS has the tokens and no `url(`; the page imports only `window.__kirocrew_modules` |

Fakes:

- `tests/fakes/fake_art98/core/art98/`: `__init__.py`, `container/service.py` (`attach`, `status`,
  `Busy`, `NotRunning`, `Unhealthy`, counters written to a file the test reads),
  `settings.py` (`load`, `Settings`), `actions/keyboard.py`, `guest/win32.py`, `cli.py` (`main`
  writes the output file and prints `Wrote ...`, or an `error:` line, or sleeps, per the
  scene's first line; it writes the `--gif` file too), and a `pyproject.toml` with
  `requires-python = ">=3.11"` and `dependencies = []`.
- `tests/git_env.py`: a fixture that makes `tmp_path` repos with `GIT_CONFIG_GLOBAL` pointing at a
  test config (an identity, `init.defaultBranch = main`), `GIT_CONFIG_NOSYSTEM=1`, and a bare
  repository in `tmp_path` as the only remote. Tests that need `git` skip when it is missing.
- `tests/gateway.py` signs requests the way the proxy does.
- `tests/mcp_client.py` runs `mcp_server/server.py` as a subprocess.
- `tests/fakes/vnc.py` is the RFB server.

Hook: `.kiro/hooks/check-on-stop.json` runs `python3 .kiro/scripts/hooks.py stop`, which lists
changed files with `git status --porcelain`, runs `uvx ruff check` and `ruff format --check` on
changed Python, then `uv run --no-project --with pytest python -m pytest -q`. A failure exits 1
with the last 40 lines so Kiro gets it. `ruff.toml`: `line-length = 100`, `target-version =
"py311"`, rules `E, F, I, B, UP, SIM`.

## Hermes plugin mapping

| Plugin | In this app |
| --- | --- |
| 13 tools (`art98_status` ... `art98_combine`) | The same names, plus `art98_actions`, `art98_read_scene`, `art98_daily_prompt`. `art98_set_state` and `art98_record` stay out, as they were unregistered in the plugin |
| `vendor/art98` | None. `art98_dir` points at the checkout |
| `desk.py` (`StubDesk`, `DemoDesk`, `DriveDesk`) | `desk.py` (`Art98Desk`) and `tests/fakes/desk.py` (`FakeDesk`, tests only). The plugin's private-name calls (`_connect`, `_read_status`, `_address`, `_token`) are replaced by `attach(revert=False)`, `status()` and `settings.load()` |
| `pre_tool_call` approval hook into Hermes's gate | The owner's approval of a digest on the dashboard |
| `config.py` and `plugin.yaml` schema | `config.py` over Crew's `config.json`; `backend` is dropped; `desktop` and `host_folder` dropped |
| `media.py`, `history.py`, `combine.py` | Same ideas, same folder names; names stricter; the temporary file and the activity record improved |
| `vnc.py` | `vnc.py`, address from art98's status |
| `dashboard/` (tab) and `desktop/plugin.js` (pane) | Page and side-panel tab, with the Windows 98 look instead of the host theme |
| Skills `art98` and `art98-install` | `art98-scenes`, `art98-desktop`, `art98-setup`, updated to the current API |
| `states/clean.json` | `seed/states/clean.json` |
| `demo.py` seeding script | Dropped |

## Traceability

| Requirement | Design |
| --- | --- |
| 1 | Manifest, Repository layout |
| 2 | How the app reaches art98 |
| 3 | The desk (`_session`), Processes and data, Security notes |
| 4 | Settings, The token, Security notes |
| 5 | The desk, The MCP server (Tools, action log) |
| 6 | Tools (`art98_win32`) |
| 7 | Scene files, Daily prompt, Data folder, The scenes repo |
| 8 | The render runner, Renders keyed by commit, Approval, History, Activity |
| 9 | Combine |
| 10 | The agent and the skills |
| 11 | The user interface (Page), Routes |
| 12 | Live view, Side-panel tab |
| 13 | Windows 98 look |
| 14 | The backend (Authentication, Routes, Serving files) |
| 15 | Crew features, Manifest, Cron |
| 16 | Testing |
| 17 | tasks.md |
| 18 | The scenes repo, Security notes |
| 19 | Worktrees and takes, The MCP server (Tools) |
| 20 | The VM queue |
| 21 | Bots (the bot files, The Studio bot), The agent and the skills |
| 22 | Bots (The Request desk), Request templates |
| 23 | Bots (The regression keeper) |

## Requirement issues

None stops the design. Three are tight.

1. **3.1 and a hard kill.** `with attach()` cannot run when a process is killed with SIGKILL.
   art98 frees the lock when the socket closes (at once on a Unix socket, about a minute over
   TCP), so the requirement is met by art98's design, and `desk/test_release.py` covers the cases the
   app can handle itself.
2. **3.4 and `status()`.** art98's `status()` runs `docker compose ps`, so "the app never runs
   docker" is true of the app's code and not of every process it causes. The alternative is the
   private `_read_status`, which art98 keeps only for the Hermes plugin and plans to delete.
3. **11.5 and cookie-authenticated media.** Whether `<video src>` through Crew's proxy carries the
   dashboard cookie is not verified. The page has a blob fallback, so playback works either way,
   and seeking is only guaranteed on the direct path.

Round 2 adds four tight spots:

4. **21.5 and 18.8: who merges a take.** The research had the bot merge it. A Bot's worktree
   cannot (git refuses to check out `main` twice), so the owner's click does, as a fast-forward.
   A `main` that moved on makes the click refuse, and the owner then asks for a new take.
5. **22 and "other people cannot run Python".** The app guarantees it for the app's own tools and
   templates. It cannot remove Crew's default shell and file tools from a Bot's worker.
   Normal mode and the owner's cards are the control, and the README says so plainly.
6. **19.1 and other harnesses.** The worktree is found from the server's working directory. That
   is read from a comment about kiro-cli; the KAS, Claude and Codex harnesses may start servers
   elsewhere. The `branch` guard and the `worktree` field make a miss visible, and the manual
   check settles it.
7. **8.8 and the owner's convenience.** "Never render uncommitted work" costs the owner one
   extra click when they edit a scene by hand. "Commit and render" is that click.

## Not verified

Things I could not check against source or by running, each with how the plan copes:

1. **Whether an app's stdio MCP server runs inside the agent sandbox, and with what environment.**
   Read only as a comment in Crew's own `mcp_secrets.py` and `resolve_stdio_command`. The plan
   sets `XDG_RUNTIME_DIR` itself and reaches nothing the sandbox hides, except what art98's
   `status()` needs from `docker`. The manual check covers it.
2. **`docker` from inside the sandbox.** `.docker` is hidden in `auto` mode. A failure only loses
   the VNC address; `vnc_address` is the fallback.
3. **kiro-cli's per-call timeout for MCP tools and whether it honours `notifications/progress`.**
   No call blocks longer than about 100 s, and a render longer than that is polled.
4. **The panel-tab module contract.** The docs say only "an ESM module". The host code mounts it
   through the same app host as pages, and the d.ts says a panel tab reads `useAppInfo().session`.
   The plan treats the default export as a component, as pages and session controls are.
5. **How `kirocrew app config set` types its value.** The manual check records which spelling
   works for `true` and for integers; until then the README shows only string settings.
6. **Same-origin media requests through the proxy** (cookie) and **`Range` end to end** (206
   passes through; the proxy forwards the `Range` header and the status, but I did not run it).
7. **`file_send` and the app data folder**, and the size limits of each channel for video. The
   README says to keep videos short. Crew's inbound attachment default for video is 50 MB.
8. **Approval behaviour for unattended runs.** Whether a cron's MCP tool calls need a prompt
   depends on the owner's approval mode ("Automatic" is the default per the security page). In
   interactive mode the cron stalls. The README says so.
9. **`signedPrincipal` for a third-party app.** The proxy code has no first-party check and the
   manifest parser accepts it, but I did not run an install.
10. **The plugin's VNC reader against the current art98.** I read it and kept its assumptions
    (no password, raw 32-bit pixels, DesktopSize). The manual check covers it.
11. **The plugin's colour advice** (multiples of 8 stay flat on the 16-bit screen). The current
    Backdrop doc says Windows rounds to 5-6-5 and does not mention dither. The skill carries the
    advice with that note.
12. **That `kiro_crew` icons `Monitor` and `Film` exist** in the host's icon set. The manifest
    validator does not check icon names. Both are long-standing Lucide icons.
13. **Behaviour I read but did not run:** Crew's rewrite of `python3`, the `-s` rule, the anchoring
    of `mcp_server/server.py`, `AppApi.raw`, `useAppInfo().active`.
14. **art98 itself:** I did not run any art98 code, import it, or touch `examples/`, `work/` or the
    VM. Every API fact is from reading `dev`.
15. **The Hermes plugin:** I read it and did not run it.

Round 2 settled three of the research's open points from source, so they are not here: workers do
not get the global `mcp.json` servers without an added ability; bots need no feature preview in
0.14.0; the wake route has no preview gate (and is not used). What is left:

16. **That a Bot's worker's MCP server starts in the worktree.** Read from a comment in
    `apps/bridges_mcp.py` (kiro-cli) and from `scope_worker_turn` (it sets the worker's project).
    Other harnesses (KAS, Claude, Codex) may differ. The plan: the `branch` guard, the `worktree`
    field in every result, and manual check steps. If it fails the fallback is the main checkout,
    and the Studio bot's briefs would have to name the branch only.
17. **That the Add abilities picker lists an app's agent and copies its server and skills.**
    The registered file is `art98--art98-director.json` with the app's server merged in, which
    `template_kit` can read; the picker's list and the form of a `skill://` entry for an app
    skill (`~/.kiro/crew/skills/art98/<skill>/SKILL.md`, assuming the default Crew home) are not
    verified. The fallback is `art98_help`, which serves the skills' text from the tool.
18. **That a sandboxed MCP server can run git in a Bot's worktree.** The worktree's `.git` points
    into the owner's repository, whose object store and refs the commit must write. Crew
    expects workers to commit there, so I expect it to work. The manual check covers it.
19. **That Crew's trust prompt for a bot's workspace skills appears and is answered once.** The
    import writes the skill to `.kiro/skills/` of the bot's workspace "behind the owner's
    project-skill trust". The README says to accept it.
20. **Whether an image written as `![alt](/abs/path)` appears in a Slack thread**, and from which
    folder. Crew's text says "from the session's working directory". The plan copies the GIF to
    `art98-out/` in the worker's directory, which is under the bot's workspace for the desk, and
    the reply embeds that path. If the conductor's own working directory is not above it, the
    fallback is `file_send` with the Slack channel id, and the manual check records which works.
21. **Whether `!trust` for a Share Slack user survives joining a bot chat.** `slack/bot_chat.py`
    ends the sender's grants on a `!bot` join; I did not read the channel-bot path to the end.
    The README says to use Normal mode and not to share Slack access with anyone who should not
    act as the owner.
22. **Whether a Bot's worker can start `spawn_run` with `isolate: "worktree"`**, and the default
    of `agent.subagent_cwd_allowed_roots`. Not used.
23. **That an ssh push works from the backend.** Its environment is minimal and probably has no
    `SSH_AUTH_SOCK`. The README says to push from a terminal if the button fails; an https
    remote with a credential helper is the likelier success.
24. **That art98 renders are frame-identical between two runs.** Only the optional keeper
    depends on it. The first manual check for it renders one scene twice.
25. **That art98's `--gif-*` options apply together with `-o x.mp4 --gif y.gif`.** The parser
    has all four options (read in `cli.py`); I did not run a render.
26. **The size of a 10 fps, half-size, 128-colour GIF of a 20 s Windows 98 scene.** Estimated well
    under 8 MB; the `too_large` refusal and the manual check cover it. Slack's own file limit
    is not known here.
27. **The exact text of Crew's buttons** ("Import from file", "Add abilities", "Workers at once",
    "Weekly report", "Share Slack access"). I used the names in the 0.14.0 docs and changelog.
    The README is checked against the screen in the manual check.
28. **That `__file__` is set for a scene art98 loads.** It is: `cli._load_scene` uses
    `spec_from_file_location`, so the templates can find `fields.json` beside themselves. Read, not run.
29. **That `POST /restart` makes Crew start the backend again.** Read in `backend_runtime/restart.py`
    (an exited backend of an enabled app is restarted); not run against a gateway. The fallback is
    to disable and enable the app.
30. **That a screenshot now asks no approval for the director.** Read in `bridges_agents.py` (the
    worker's `allowedTools` survive into its registered file); not run in a chat.
31. **How long a VM revert takes.** It is a job now, so the 30 s proxy limit no longer matters; the
    manual check M-5 records the time.
32. **That the hosted render server (Cloudflare Access) accepts the client.** The tests use a fake
    server only; the owner tries the real one. A redirect to a login page is refused with a
    sentence that says so.
33. **That `setup.configSchema` is shown by a later Crew.** 0.14.0 parses it and shows it nowhere; the
    app declares it from the one settings table.
34. **That a `blob:` or direct media URL of a server render plays on the page.** Same as item 6 of
    the page; a server render's MP4 is saved like a local one, so the Recordings tab reads it the same way.
35. **How the side-panel tab looks in Crew's real narrow column.** The CSS wraps rows and tabs; it was not
    seen in a browser.
36. **That `openChat({agent})` accepts `art98-director` from a third-party page**, and that the Command
    Bar row opens a chat with it. Read in the SDK types; not run.

## Open questions

Each has my recommended answer. None blocks the work.

1. **Add an `art98_drag` tool?** Dragging a title bar or drawing in Paint needs it. Recommend:
   yes, after the manual check shows pointer events register with the 0.3 s settle; it is about
   30 lines.
2. **Generate a draft scene from the action log?** Recommend: no for 0.1.0. The mapping table in
   the skill gets a model most of the way, and replaying clicks needs `claim` handling that a
   generator would get wrong. Revisit after real use.
3. **Persist the action log?** Recommend: no. In memory per session is enough.
4. **Keep the token in `config.json`?** Recommend: yes for now, with the `token_file` route
   documented. A vault reference (`secret://`) is resolved only on servers routed through
   Crew's MCP gateway, which is off by default.
5. **If art98 gains a dependency**, should desk actions move to a `uv` worker? Recommend: build
   it then; the seam is one file.
6. **Delete recordings from the dashboard?** Recommend: add later, owner-only, with a confirm.
   A nightly cron makes this worth having within a month.
7. **Retention for the cron's output?** Recommend: none now; keep and let the owner clear.
8. **List in Crew's App Store registry?** Recommend: later. The repo has no root build file, so
   the registry's build step will do nothing. Add screenshots and `heroImage` first.
9. **macOS and Windows?** Recommend: Linux only, as art98 says.
10. **Several art98 checkouts or VMs?** Recommend: one `art98_dir`.
11. **A badge for scenes waiting for approval?** Recommend: no. The agent tells the owner in the
    chat, and the Scenes tab shows the state.
12. **Show the action log in the side-panel tab?** Recommend: later, if people ask.
13. **`screenshot_after` default.** Recommend: keep `true`. A blind action costs more turns than
    an image costs tokens. The owner can turn it off.
14. **Should `render_approval = owner` also cover `art98_combine`?** Recommend: no. It runs a
    fixed ffmpeg command on files the owner's recordings folder holds.
15. **Should the app wake the Studio bot when a render finishes?** Recommend: no. The wake line
    reaches only the conductor, which has no app tools, so it would only prompt a worker to poll.
    A weekly cron costs less. Revisit if "App tools in bot chats" leaves preview.
16. **Should a take be merged by a fast-forward only?** Recommend: yes for 0.1.0. A merge commit
    needs conflict handling the app should not guess at.
17. **Should the Request desk's GIFs also be kept as commits?** Recommend: no. A request has no
    author the repo should name and the fields may hold other people's words. History keeps a
    digest of the fields and the template id.
18. **A fifth template (Minesweeper opens a game)?** Recommend: later. Four cover text, a dialog,
    a program with buttons and a drawing, and each one is a thing to test.
19. **One project selector, or one repo per bot?** Recommend: one registry with a selector. A bot
    names its repo in each brief and the app resolves it by path.
20. **Several scenes repos on one machine?** Recommend: yes, `projects.json` allows it; `scenes_repo`
    names the owner's favourite and per-folder repos cover the rest.
21. **Should the Studio bot have its own VNC-style view of what the worker sees?** Recommend:
    no; the side-panel tab already shows the VM.
22. **Is a Shared Crew run worth a manual check?** Recommend: only if the owner already has one;
    it needs IAM Identity Center. Slack is the tested route.
23. **Where should `art98_diff`'s text reach a chat?** Recommend: the 60-line excerpt in
    `art98_takes`; the full diff stays on the Takes tab.

## Changed while building

Points where the code showed the design was wrong, incomplete or needed a detail. Sprints 1 to 4, the MVP round and the MVP cleanup.

| Where | What the design said | What the code does, and why |
| --- | --- | --- |
| Tooling | `ruff format --check .` over the repository | `ruff.toml` excludes `*.md` and `seed/`. Ruff 0.17 formats the Python blocks inside Markdown, which reformats the spec's pseudo-code and the skills' excerpts; the seed scenes use art98's star import by design |
| The git runner | Requirement 2.7 reads the checkout's short commit with `git rev-parse --short HEAD` in `art98_api` | Only `gitcmd.py` starts git, so `gitcmd.short_head(path)` does it (read-only, 5 s, no config guard, `None` on any failure) and `art98_api.version_info` calls it |
| The git runner | The allowlist table | Added read forms the code needs: `branch --show-current`, `rev-parse --absolute-git-dir`, `rev-parse --short`, `config --get user.name\|user.email` (any scope, to decide the identity fallback), `status --untracked-files=all`, `log -n 1 --format=%P` (to refuse a merge commit), `diff --cached --quiet`. Nothing that writes was added |
| The git runner | `check_repo` runs once per process and path | It runs on every call, with no cache, because a cache can hide a config edited after the first call. It fails closed: git follows `include.path` even when listing, so an unreadable config means `unsafe_repo` |
| Settings | A wrong type adds a problem and the default | The strings `"true"`, `"false"` and whole-number text are read as a boolean and an integer first, because how `kirocrew app config set` types a value is Not verified (item 5). Any other wrong type still gives the default and a problem |
| The desk | `translate()` maps `UsageError` to `guest_error` | `UsageError` and `NotFound` map to `bad_arguments`: they are the caller's mistake (an unknown key name), not a guest failure |
| The desk | `activity.mark` before the attach | The record is written after the attach succeeds and cleared only if it was written, so a `busy` attempt never overwrites another process's record. The record has `pid` (who holds the VM, a render child for renders) and `owner` (who wrote it, the only one that may clear it) |
| Render | `render.run` starts a child | `run` takes a child runner: `SubprocessRunner` for the real desk and, in tests, a `FakeRenderer` (`tests/fakes/desk.py`) handed in as `runner_factory`. Everything else (gates, queue, clean tree, commit key, sidecar, history, captures) is the same code for both. The test renderer's MP4 is optional (ffmpeg), its GIF always exists |
| Render | Approval checked before the queue | Also checked again inside the queue turn, after the clean-tree check, so a script edited while it waited asks again |
| State pass: VM state | The desk reports `running`, `paused`, `busy`, `off` or `none`, and each surface words it | `art98_crew/vmstate.py` names four states (running, rendering, stopped, unknown) and `none` for a server-only setup. `art98_status`, `/status` (`vm`, `vm_sentence`, `vm_holder`), the Settings check and the strip read it. An idle paused VM is `running`; a holder that is not a render (revert, push, another client) leaves it `running` and is named in the tooltip. |
| State pass: scenes repo | New scenes repo makes a repo; the setting stays empty | The registry remembers it (`by = owner`) and `repo.owner_repo()` resolves it for a chat outside any repository, so the setting stays the owner's. A repo made by a chat with no button press is still `<folder>-<8 hex>`; the button makes `default` (or the typed name) |
| State pass: director chat | `openChat({ agent: "art98-director" })` | Crew registers the agent in the file `art98--art98-director.json`, but a chat resolves the name declared inside it, `art98-director`. `openChat` without `slotKey` starts a new chat and needs no `chatLaunch` permission, so the manifest is unchanged |
| State pass: Request desk | No Check button | A `requests` check: templates found, renders allowed, queue state, one sentence |
| State pass: director chat, follow-up | `openChat({ agent })` starts a new chat | Without `slotKey`, Crew's launch opens a new draft only with `autoSend: false`, a `memoryMode` or `sessionFolder: false`; `{ agent }` alone kept the last chat. The button passes `{ agent, message: "What do you see on the desktop?", autoSend: false }`; the owner sends. The agent name is the bare `art98-director`; the `art98--` form is only the filename and fails with "Bot is unavailable" |
| State pass: polling | `usePolling` timer loop | `createPoller` (pure, tested): one run in flight, a hidden tab looks again every 15 s and wakes at once, status every 2.5 s; an aborted live request does not count as a failure |
| History | The fields listed in the example line | Adds `requester` (the queue's hourly caps count by it) and writes the time as `2026-12-03T10:15:00-08:00`, with the colon |
| Queue | A waiting entry shows a heartbeat | Only waiting entries are dropped for a stale heartbeat. A running entry is dropped only when its process is dead, because a render that takes 15 minutes does not refresh its beat |
| MCP wire | SIGTERM unwinds a worker inside `with attach()` | A blocking call cannot be interrupted from the main thread, so after the 3 s wait the loop raises `SystemExit` inside the worker thread (`PyThreadState_SetAsyncExc`) and waits 1 s more. The test proves the call's `finally` ran. `ART98_PROGRESS_INTERVAL` (seconds) overrides the 10 s progress interval, for tests |
| Tools | `art98_revert` clears `art98_actions` | It clears the log and then records itself, so the log holds one entry (the revert), as "The action log" says |
| Tools | `art98_help` returns a skill's body | For `scenes` it also appends `reference.md`, because a worker without the skills has no other way to read the signature table |
| Seed | Five seed files in the first commit | `.gitignore`, `README.md`, `scenes/hello.py`, `states/clean.json` and `assets/.gitkeep` (so the `assets/` folder exists) |
| Tests | `tests/fakes/fake_art98/` has a `work/` folder | The fake `work/` folder and its token file are made by the test fixture in `tmp_path`, never committed, so no path under `work/` appears in a file of the repository |
| Hooks | The guard "refuses" a shell command | The guard exits 2 (which blocks the tool call and shows the message). The Stop check exits 1 (which reaches the agent). The guard reads shell commands only, so a file written with a file tool is not inspected |
| Hooks (Sprint 2) | The guard reads the whole command text | A heredoc body is text, not a command, when it feeds `cat` or `tee`, or is Python code that names no process-starting call (`subprocess`, `os.system`, `Popen`, `exec`, `__import__` and the like). Writing a doc that says "the owner runs `art98 vm start`" was refused. A pipe after the heredoc, or any such word in a Python body, still gets the full check. `tests/test_hooks.py` covers both sides |
| Backend | `live.frame` numbers a screenshot by its PNG CRC and the VNC watcher numbers its own frames | One counter in `Live` covers every source: it bumps when the source or the frame behind it changes, so a `since` from one source can never match another source's number |
| VNC reader | The plugin's `vnc.py` kept as it was, with three changes | Two more: the frame is offered only after the first update has arrived (right after the handshake the screen is still black), and the version never goes back to 0 when the connection drops, so a `since` from before a reconnect cannot match a new frame. Reads use a 1 s timeout between messages so the idle check runs on a still screen |
| Backend | `GET /git/log` lists commits of all branches | `gitcmd` refuses `--all`, so the route runs `log` once per local branch and merges by commit. It also returns `dirty`, `remote` and `default_branch`, which the History tab needs for Commit changes and Push |
| Git runner | The allowlist and its typed helpers | Three read helpers for the page: `branch_tips`, `worktrees` (`worktree list --porcelain`) and `log_detail` (`log --name-only`, to count files). Nothing that writes was added |
| Backend | `GET /status` is the desk status plus problems, render job, activity, media counts and `owner` | Adds `ffmpeg` (found on PATH or not), which the setup checklist needs. The desk part is cached 2 s; `render`, `owner` and `app` are added after the cache so they are never stale |
| Backend | A body over 1 MiB answers 413 | The server reads and drops up to 16 MiB of a refused body before it answers, because a client that is still writing sees a reset instead of the 413. A larger body closes the connection |
| Backend | `POST /projects` makes the repo and answers 409 if it exists | A repository the owner named in `scenes_repo` that is not registered yet is adopted (201) rather than refused, because that is the only way the button reaches it. Any other existing folder is 409 `exists`. With `name`, the folder is `<scenes_root>/<slug>` |
| Backend | `POST /render` answers 202 `{job, position, replaces}` | Also returns the approved `digest`. The job registry is the one in `render.Jobs`; the position is 1 until the queue ticket exists. Names that routes needed from other modules are now public: `render.check_names`, `media.repo_files`, `tools.scrub`, `captures.usable`, `approvals.state` |
| Page | The Push confirm dialog shows the remote, the branch and commits ahead | The app never fetches, so it cannot know how far a branch is ahead of the remote. The dialog shows the remote, the branch and its head commit |
| Page | Files: `index.mjs` and the `lib/` helpers | The tab bodies, the confirm dialogs, the setup list and the Revert button live in `lib/sections.mjs`, so the side-panel tab reuses them. `ui/test/fake_react.mjs` and `page.test.mjs` run the real components under node with a fake React and a fake API; they are the only check of the page's code paths until the owner opens it in a browser |
| Page | Media in `<video>` and `<img>` read the backend directly | The first try is the direct URL (the browser sends its cookie); on an error the page fetches the file through the scoped client into a blob. GIF previews in History always use the blob path, capped at 8 MB. Whether the host's image rules allow `blob:` is Not verified; V2-5 records it |
| Takes (Sprint 3) | `art98_takes` is not read-only, because `copy_to_cwd` can copy | It is read-only and in `autoApprove`, as the task says. `copy_to_cwd` writes only a GIF into `art98-out/` of the session's folder, and only where `deliver.copy_to_cwd` allows it (a registered scenes repository that ignores `art98-out/`, or a folder outside any repository). The ignore check is new: a registered repository that does not ignore it answers `not_ignored` |
| Takes (Sprint 3) | `art98_diff(a, b, path)` | Adds `from_fork` (and `from_fork=1` on `GET /git/diff`): `a...b`, what `b` added since it left `a`. Without it a `main` that has moved shows as removed lines in a take's diff. The Takes tab and the reviewer brief use it. `diff` and `numstat` pass `--no-renames`, so a stat names real files |
| Takes (Sprint 3) | `GET /git/diff` answers text | It answers JSON `{project, a, b, stat, diff, truncated}`: the diff is text inside it, capped at 200 KB, and `truncated` says so. The page needs the stat and the flag too |
| Takes (Sprint 3) | `art98_switch` goes to an existing branch | It accepts a branch name only, never a hash, so it cannot detach HEAD. `art98_branch` checks that a hash given as `base` is a commit (`bad_rev`), because `rev-parse --verify` accepts any 40 hex digits. `repo.use_take` takes an existing branch name for the same reason |
| Takes (Sprint 3) | Bot branches are those under the prefix of the current branch | A Bot branch is `<prefix>/<x>/<y>` where the prefix is the first part of the current branch when that has three parts, else `crew`. The main checkout (on `main`) therefore lists `crew/...` branches, as the dashboard does |
| Takes (Sprint 3) | `deliver.copy_to_cwd(src, name)` | It takes the session folder as a third argument, because the server's own folder is not always the tool context's. New codes: `foreign_repo`, `not_ignored` |
| Combine (Sprint 3) | The port can import from the app | `combine.py` imports nothing from the app. It raises its own `CombineError(message, code)` and the tool maps it to `ToolError`. New codes: `no_ffmpeg`, `ffmpeg_failed` |
| Contact sheet (Sprint 3) | `select` of evenly spaced frames | It selects by frame number (`eq(n,N)`), from the frame count `ffprobe` gives, so the frame times it reports are exact. The sheet has at most 4 columns, each frame at most `1600 / columns` wide. A clip with fewer frames than `count` gives one cell per frame |
| Page (Sprint 3) | `diffLines` in `format.mjs` | It moved to `lib/diff.mjs` with `DiffView`. A line is a file header only before the first hunk, so an added line that starts `++` is still an addition. A binary notice is its own kind |
| Page (Sprint 3) | Approve records the take's scene | It approves every `scenes/*.py` the take changes, each at the branch tip, through the S2.2 route with `rev` set to the branch. A take that changes no scene has the button disabled |
| Bot files (Sprint 3) | `--check` compares the built bytes with the committed file | It compares the unpacked entries, their stamps and modes. The deflate stream depends on the zlib a Python was built with (3.12 and 3.14 differ), so the compressed bytes are not stable across machines. A second build on one machine is byte-identical (a test). `build_bots.py --card` prints what Crew's card will say (it needs Crew's Python), and `check_manifest.py` prints that for each bot file before `ok` |
| Help (Sprint 3) | `art98_help` topics are `scenes`, `desktop`, `setup` | `studio` is a fourth topic: the Studio skill's text |
| MVP round | Routes registered as `/status`, `/live` | Every route is `/api/<path>`, because Crew's proxy sends `/apps/<name>/api/<path>` as `/api/<path>` (the signed string has it too). `Router(prefix="/api")` adds it in `add`; `GET /health` is answered before the router, without it. The test gateway sends `/api` by default (`bare=True` sends the path as is) and a bare `/status` answers 404 `no_route`. A static test pulls every `api.get/post/put/raw(...)` path out of `ui/` and checks the route table answers it under `/api` and not without it |
| MVP round | An unknown route answers `not_found` "There is no such route." | Code `no_route` (404) with a sentence naming the method and the path and saying it is a fault in the app, so the page can tell a broken app from a scene that is gone. `ui/lib/connection.mjs` sorts a failed status call into `no_route`, `unauthorized`, `unreachable` (Crew's 502/504/503 without a `code`, or no HTTP status) or `disabled` (`app_not_enabled`, `app_startup_approval_required`); our own errors always carry a `code`, so they are never mistaken for Crew's. One banner (page and panel) with the cause and what to do; lists and the live view show "Waiting for the backend." The panel no longer swallows the status error. Other errors carry their area ("Scenes: ...") |
| MVP round | The name "art98 for Kiro Crew" and "Windows 98" for the page | Display strings only: Artware98 is the app, Windows 98 the operating system in the guest, art98 the library and its CLI. The app id, `art98_*` tools, agent, skill and bot names, setting keys, `art98_dir`, `X-Art98-*` headers and `a98-` CSS classes keep their names. The status row for the library reads "art98 library" |
| MVP round | The side-panel tab shows the live view and Revert | It has three tabs, Live, Scenes and History (`ui/lib/panel_views.mjs`): compact lists with wrapping rows instead of the page's tables, and the existing look (a `.a98-sidepanel` CSS block, no new look work). A Command Bar row `talk-to-scene-director` (agent `art98-director`, no `autoSend`, which Crew refuses without an argument) was pulled forward from S5.2, and the page has "Open chat with the Scene director" (`useChatLauncher().openChat({agent})`; hidden when the host has no launcher). The embedded chat is S5.6 |
| MVP round | The director has no `allowedTools` | It lists `@art98:desk/<tool>` for the eleven read-only tools of `autoApprove`, as the Studio worker does, because Crew drops an app server's `autoApprove` and keeps only what the agent spec itself lists (`bridges_agents.py`). A test compares the list with `autoApprove` and with `read_only` in the registry. Not verified in a real chat |
| MVP round | One log line per request | A line for every answer that is not 200, 204, 206 or 304, and for the first and then every 50th answer of a polling route (`/status`, `/live`, `/render/current`, `/jobs/<id>`); no query, no token, no header value |
| MVP round | `POST /revert` and `POST /git/push` answer when done | Both start a job (`render.Jobs(kind, prefix)`, one per kind) and answer 202 `{job, kind}`; the page polls `GET /jobs/<id>` (`{id, kind, running, result}`) once a second. The reason is Crew's 30 s proxy limit: a VM revert has no known upper bound. Checks that cost nothing (project, branch, `remote_url`, no local VM, a render holding the VM) still answer at once. The MCP tool `art98_revert` stays synchronous |
| MVP round | `GET /settings` returns values, schema and problems | Adds `groups`, per-field `group`, `apply` and `secret`, and `restart_needed`. New: `POST /settings/check` (owner; `only` is `checkout`, `scenes_repo`, `vm` or `render_server`; each answer `{id, label, ok, message}` with `ok` true, false or null for "not needed"; it never raises and redacts the message) and `POST /restart` (owner; ends the process half a second after answering, and Crew's supervisor starts the backend again, which is read from its source and not verified). `GET /status` adds `restart_needed` and `target` |
| MVP round | Secrets in `config.json` (`vm_token` as `{"set": true}` in the API) | Crew 0.14.0 gives an app no vault: an app's `secret://` env value reaches the process as literal text (a logged warning in `bridges_mcp.py`). The app keeps `secrets.json` (0600, atomic replace, same lock as `config.json`). `config.load()` reads a secret from it and falls back to a plain copy in `config.json` with a problem; `config.migrate()` (at backend start) and `config.update()` move it. An empty value clears a secret. `Config.secret_values()` feeds every `Redactor` and `redact` call, so header values are masked like the token. The token error text points to the Settings tab instead of the command line, where the token would sit in shell history |
| MVP round | Render runs on the local VM only | `render_target = server` sends the scene to a 98artware-server (`art98_crew/remote.py`). The client's ideas are reused, not its file: it is a command-line tool with its own config file and `${VAR}` expansion, and the app needs typed errors (`ToolError` codes), streamed downloads with a size cap, no environment proxy for localhost, the host in every message and redaction of the header values, so a copy would be rewritten anyway. What was kept: no redirect is followed (a redirect would send the headers elsewhere), 60 s per request, an `ftyp` check on the video, a JSON check on every reply, the Cloudflare Access hint. Differences: the whole render is bounded by `render_timeout_s`, a header value is never in a message, and `http://` is allowed for localhost only |
| MVP round | A render takes the queue turn, marks the VM busy and runs a child | A remote render does none of that: the server has its own queue and no local VM is used. `render.run` checks the scene (`remote.check_request`: one file, no section), the approval, and then calls `RemoteRunner` directly. `Outcome` gets `failure=(code, message)` so a runner can name its own error in the history, and a runner may set `requires_gif = False`: the GIF of a server render is made with ffmpeg when it exists, and an older GIF for that commit is removed when ffmpeg cannot make one. The history line gets `target: server` and the sidecar `renderer: <host>`. A server render records no capture (`captures.record`), because section renders start from a capture made on the local VM |
| MVP round | `allow_render` gates every render | It gates every local render. A server render needs no `allow_render` because no scene Python runs on this PC; choosing the server and its URL is the consent to send scenes there, and the approval of the exact script still applies to an agent's render |
| MVP round | The server takes one file | A scene whose import closure (`scenes.collect`) holds another file of `scenes/` is refused with `remote_helpers` naming the files, and a section render with `remote_section` (it starts from a capture of the local VM). The app does not inline helper modules: merging files changes names and order and could change what the script does |
| MVP round | Live-desktop tools need a VM | With `render_target = server`, an empty `art98_dir`, `tools.default_desk_factory` returns `NoLocalDesk`: every tool answers code `no_local_vm` (503 on the live route) with "The live desktop needs a local art98 VM. Renders go to <host>.", and `status()` has no problem. `ToolContext.desk` caches by "missing" so a settings change takes effect at once. `art98_status` adds `target: {render, host, live}` and the page, panel and checklist read it |
| MVP round | Tests sign `/status` | `tests/gateway.py` signs and sends `/api/<path>`; `tests/fake_render_server.py` is a stdlib `http.server` fake of the render server; `tests/test_settings.py`, `tests/test_remote.py` and `tests/test_ui_routes.py` are new. `node --test ui/test/` fails on Node 24 (it takes a file or a glob): use `node --test ui/test/*.test.mjs` |
| MVP cleanup | The page's status in a status table, a bottom status bar, a menu bar and "VM:" text; the side panel's three-cell bar | One status strip under the title bar (`ui/lib/status.mjs`): sunken panels with a coloured dot and words (green working, amber busy or waiting, red broken and blocking, grey off or not used), a tooltip with the detail and the legend, `role="status"` and `aria-live="polite"` (the clock inside is `aria-live="off"`). Token and render-off items show only when they block. The side panel has the same strip without the live item. The menu bar and the fake window buttons are removed (Help is a small link) |
| MVP cleanup | `GET /status` is the desk status plus problems, render job, activity, media counts and `owner` | Adds `jobs` (running revert and push: `{kind, job, started}`) and `server_check` (`{ok, at}` of the last render-server check since the backend started, or null), so the strip needs no new poll |
| MVP cleanup | A 5:6 split of the page, the live view in a letterboxed black box | The window is at most 1400 px and centred; a container query at 900 px puts the live view (5 parts) beside the tabs (7); below it everything stacks. The live box takes the desktop's aspect ratio (4:3 until a frame says otherwise), so the image fills it. The teal wrapper is gone |
| MVP cleanup | Settings labels are the keys; the help is `doc` plus a UI note per gate | `config.Field` has a `label`, `schema()` returns it, the page shows the label with the key in small grey text. The per-gate notes in the UI are gone: `doc` is one short sentence and the longer explanation is in the README. The form is at most 720 px, with a width class per kind (path 52 characters, `host:port` 22, number 10, select to its longest option, headers 60 by 3 rows) |
| MVP cleanup (correction) | The VM item had remote only and not reachable states | Four states only: running (green), rendering (amber, scene name, elapsed time in the tooltip; "busy" when another client holds it), stopped (grey, art98 says the VM is not running), unknown (grey; red only when it blocks something the owner started, a running or failed render or a running job; the tooltip says what the app tried and what to check). With renders on a server and no local VM there is no VM item; the Live item says "not available" (grey) or "VNC" (green) when `vnc_address` is set. The side panel's strip follows the same rules |
| MVP cleanup (correction) | `desk` sat in the first Settings group | Removed with the demo desk (see "Walkthrough 2 fixes and demo removal" below): there is no `desk` setting and no Developer group |
| MVP cleanup (correction) | No link to the project | One grey line at the foot of the Settings tab: the version, "Artware98 on GitHub" and "art98 library", opening in a new tab with `rel="noopener noreferrer"`. The URLs are constants in `ui/lib/links.mjs` (the manifest has no homepage field). Not in the side panel |
| MVP cleanup (layout fix) | `.a98-main` was `max-width: 1400px; margin: 0 auto; container-type: inline-size` | In Crew's column flexbox the auto side margins stop the stretch and `container-type: inline-size` ignores content width, so the window collapsed to 6 px. It now also sets `width: 100%; box-sizing: border-box`; a static test requires a width on every rule with `container-type` (`.a98-main` is the only one) |
| Request desk (Sprint 4) | Ticket `r-<epoch>-<n>` | The queue's own ticket `q-<epoch>-<pid>-<n>` is the request's ticket. It is unique across processes, and one id then names the queue entry, the `requests/<ticket>/` scratch folder, `recordings/requests/<ticket>.gif` and the answer. `request_templates.TICKET` is the one pattern a ticket must match before it names a file |
| Request desk (Sprint 4) | `render.run` is extended for `source = "request"` and cleans the scratch folder in a `finally` | `render.run` hands a request to `_run_request` (no repository, no approval, no queue turn: `request_desk` holds the turn). The scratch folder is made by `request_desk`, so its `finally` removes it, also when the render fails, times out or is refused for size. The GIF options and the time limit come from `render.request_cfg(cfg)`, a copy of the settings with `gif_fps 10`, `gif_scale_pct 50`, `gif_colors 64` and `render_timeout_s = request_timeout_s`, so the subprocess runner and the render server runner both use them and the owner's settings are untouched |
| Request desk (Sprint 4) | The templates read `fields.json` beside themselves; a request works with either render target | A render server takes one file, so `fields.json` would not arrive. For `render_target = server` the copy is the template with its one `FIELDS = json.loads(Path(__file__)...)` line replaced by `FIELDS = json.loads("<json.dumps of json.dumps(fields)>")`: a string literal in which `json.dumps` escaped every quote, backslash and non-ASCII character. A test parses it with `ast` and shows that only that one statement differs and that the literal decodes to the fields. The local copy is still the template's bytes. With no ffmpeg a server's video has no GIF, and the request answers `no_gif` |
| Request desk (Sprint 4) | The templates use the stock Calculator keys by control id | `calculator.py` types the expression with `TypeKeys` (a name in `art98.anim.__all__`) on a `Win(command="calc.exe", class_name="SciCalc")`, because only four of Calculator's control ids are in art98's docs. The other templates import their names explicitly, not with a star. Whether `TypeKeys` reaches Calculator, the Paint swatch names (`green`, `purple`) and the template pictures are Not verified until the VM check (V4-4) |
| Request desk (Sprint 4) | `art98_help` is a desk tool; the `requests` server serves four tools including it | `art98_help` is in both profiles. A new topic `templates` is built from `request_templates.help_text()` (it is not a skill). On the `requests` server it answers only `templates` (`ToolContext.profile`, set by `tools.call`). The wire's `instructions` text is chosen by the profile, because the desk text tells a worker to call `art98_status`, which the requests server does not have |
| Request desk (Sprint 4) | The `requests` server auto-approves its read-only tools | It auto-approves all four, `art98_request_scene` too: a Slack requester cannot press an approval card, and the tool can only fill a template. The test that every read-only tool is in the desk's `autoApprove` now checks the desk profile only |
| Request desk (Sprint 4) | The history line has `source`, `template` and the fields' digest | History's columns gain `template` and `fields_digest`. `scene_file` is `<template>.py`, `project`, `commit` and `branch` are empty. The hourly caps count these rows by `requester`, so a request that failed also counts |
| Request desk (Sprint 4) | A queued request shows in the status strip | `GET /status` adds `requests` (`queue.requests()`: template, state, place and when it queued, never the requester). The strip has no new item: the one job item (`job-render`) reads "Request waiting, place 2", "Request calculator + 1 waiting" or, beside an owner render, "Render intro.py + 2 requests" |
| Request desk (Sprint 4) | A worker asks again with `art98_request_status(ticket, wait_s)` | The request runs on a thread of the `requests` server's process, so the status is answered from this process's own table of requests (the last 50). A ticket from another session answers `not_found`. A scratch folder an earlier process left behind (killed during a render) is removed by the next request when it is over an hour old |
| Walkthrough 2 and demo removal | `desk` setting with `art98` and `demo` | Removed. No `desk` field, no Developer group, no `ART98_DESK`, no `demo` source badge. `config.removed_desk_note()` gives the one log line the backend prints when `config.json` still has `"desk": "demo"`. `FakeDesk` and `FakeRenderer` moved to `tests/fakes/desk.py`; tests inject them (`Backend`, `ToolContext`, `tests/server_with_fake_desk.py`) |
| Walkthrough 2 | The director saved to `<scenes_root>/<folder>-<8 hex>` after the owner made `default` | `projects.register` defaults only the first repo ever made, so an earlier app-made repo stayed the default and `repo.owner_repo()` (which reads the default) found nothing. The button's repo is now set as default, and `owner_repo()` also finds the owner's newest repo when the default is not theirs and makes it the default |
| Walkthrough 2 | Refusals quoted codes and `kirocrew app config` commands | Each `ToolError` is a plain sentence naming the Settings-tab label (`config.setting_label`); the code and `setting` stay separate fields. `not_approved` puts the digest in the sentence. `no_capture` and `stale_capture` say a section cannot be rendered on its own and to ask the owner before a full render |
| Walkthrough 2 | The next edit after a take landed on the take branch | Rule: after making a take the director returns to `main` (`art98_switch`) unless the owner asked to keep working on it. `art98_save_scene` adds `committed_to`; a save, `art98_branch` or `art98_switch` that ends on a take adds a `note` (`repo.take_note`) |
| Engine-free status | `status()` reads the socket and the container engine on every poll; `vnc` and `image_stale` come from it | Under Crew's NoNewPrivs the engine start is refused by SELinux, once per poll, and each denial raised a desktop notification. `Art98.status` passes `engine=` a stand-in that raises `ContainerError` at once (no process), so a poll gives only the socket facts. `vnc`, `container` and `image_stale` come from `Art98.engine_check` (real engine), run only on the owner's Refresh button or Settings check (`POST /engine/check`), never on a poll or at start, cached with its failure and not retried until the owner asks again. The stale-image warning shows only when that check found it; `vnc_address` stays the way to get VNC |
| Help links | The page had no pointers to instructions; Help was two sentences | `docs/setup.md` and `docs/render-server.md` are the pages a new owner needs, and every in-app link is built in `ui/lib/links.mjs` as `${APP_REPO_URL}/blob/main/docs/<file>#<anchor>` from one `HELP` table. `ui/test/links.test.mjs` reads docs/ and fails when a file or heading is missing, so a renamed heading breaks the build. The link is a small grey text link (no button, no colour) in a new tab with `rel="noopener noreferrer"`. A strip tooltip is plain `title` text and cannot hold a link, so a red or missing item gets a small "?" beside its words; the side panel's strip has none, and the panel has one Help link to the README's Docs list. The Help dialog lists every doc |
| Recordings player | A raw `<video>` above the list, 640 px wide, 360 px high at most | A "Now playing" group box centred in the tab (at most 800 px, never wider than the column). The box takes the media's aspect ratio (`aspect-ratio` 4 / 3 until the metadata gives the real one), so there are no black bars. The caption carries scene, commit and message (from the history data the page already has, no backend field), time, size and Download. The list is a "Recordings" group box with one row per render (Play and GIF buttons), and the playing row uses the selected-row colours. History's Watch, Takes and Compare use the same section; the side panel plays no video |
| Settings cleanup | `record_fps`, `launcher`, `screenshot_after`, `gif_fps`, `gif_scale_pct` and `gif_colors` were settings | All six are gone. `art98_combine` uses 30 fps. The render child starts with `uv` when `shutil.which("uv")` finds it, else python (`render.detect_launcher`), and the Rendering check says which. The tools' `screenshot_after` argument stays, on by default. `gif_quality` (small, medium, large; `config.GIF_PRESETS`) replaces the three gif numbers; `Config.gif_options` returns (fps, scale %, colours) and both `render.build` and `remote.make_gif` read it. The Request desk's fixed 10 fps, 50 %, 64 colours is the internal preset `request` (`render.request_cfg` sets it; it is not a choice) |
| Settings cleanup | A saved value of a removed key | Ignored, not a problem. `config.migrate_removed()` (called by `backend/server.py`, like `removed_desk_note`) logs one line listing the keys it found. When any gif_* value was saved and `gif_quality` was not, it saves the nearest preset (smallest summed log ratio over fps, scale and colours) once and says so in that line; when `gif_quality` was saved, the old values are only ignored |
| Settings cleanup | `client_dir` sat in the first group; four limits sat beside `allow_requests` | `Field.fold` (and `schema()["fold"]`) names a collapsed part. The page draws a closed `<details>` for it: "Limits" at the end of the Request desk group, and the new last group "Advanced" (`client_dir`, with its one-line help) drawn as a bare `<details>` and no fieldset. `scenes_root` is labelled "Scenes folder"; `scenes_repo` is labelled "Use an existing repository (optional)" with the same key |
| Takes into Recordings | A Takes tab beside Recordings, a tab named Scenes | No Takes tab: Recordings is grouped by branch (`main`, then each take) and a take's heading carries Compare with main, Approve and Use this take, so a take is chosen where its renders are. The tab is "Scene Scripts" and the repository picker reads "Scenes repo:". `groupByBranch` uses each log commit's `on` list and gives a take only the commits not on `main`. The backend routes are unchanged; `GET /git/takes` is now read when Recordings opens |
| Takes into Recordings | A recording had no link to its script | Each row has View script (`GET /scenes/<name>?ref=<commit>`, read through `git show`, never a checkout) and Try a variation (a draft director chat that names the commit; the page runs no git). A Scene Scripts row's Recordings link narrows Recordings to that scene |
| Scenes storage | A repository per working folder, `scenes_root`, `scenes_repo`, a picker and **New scenes repo**; takes were branches switched in one checkout; a dirty tree refused renders and saves | One repository in `<data>/scenes`; a take is a linked checkout in `<data>/takes/<name>`; the main checkout stays on `main`; one repository-wide lock; leftovers of a crash are reset with one log line; Use this take merges in the main checkout, Discard take removes a take; old repositories are imported once as takes. See "Where it lives, and how a call finds it" |
| Walkthrough 3: History Compare | Tick two commits and Compare opens a dialog | The comparison is a "Compare two commits" section inside the History tab (`ComparePanel` in `sections.mjs`), not a fixed overlay, and its state lives in `HistoryTab` with the ticks. The overlay was centred in Crew's page container, so with a long History list it could open out of view. Separately, an aborted `/status` poll (no HTTP status) was classed as "backend not answering", which swapped the History tab for "Waiting for the backend." and dropped the ticks; the page and the panel now skip an abort (`isAbort`) before `classify` |
| Walkthrough 3: render length | `RenderResult.seconds`, the render's wall time, in the `art98_render` result | `seconds` is renamed `render_seconds` (wall time) and `video_seconds` is the recording's own length, read with `combine.probe` (ffprobe) from the MP4, else the GIF; `null` when it cannot be read. It is also in the `.mp4.json`/`.gif.json` sidecars and the history line. The Request desk result says `render_seconds` and `video_seconds` too. The director prompt and the `art98-scenes` skill give a video's length from `video_seconds` only |
| Walkthrough 3: director chat | The button passes `{ agent, message: "What do you see on the desktop?", autoSend: false }` | It passes `{ agent: "art98-director", autoSend: false }` with no `message`. `autoSend: false` without `slotKey` is Crew's documented new-draft shape (`chatLaunchOpensDraft` in the app SDK), and `message` is optional, so the new chat opens with an empty box and nothing gets glued to what the owner types. Try a variation keeps its draft naming the commit |
| Walkthrough 3: Settings checks | One sentence for each check | One sentence for each group. `settings_check.one_sentence` joins any multi-sentence message with semicolons, and the Rendering and VM sentences are written as one clause chain. The page joins a group's checks into one line (`groupAnswer` in `settings.mjs`) with the worst mark; with more than one check, each check's answer is in a collapsed Details line and the tooltip |
| Walkthrough 3: live view | The live poll had no cancel | `LiveView` holds one `AbortController` and passes its signal to `api.raw`; unmounting aborts the frame in flight, and the poll reads that as an abort, not an error. The page's three "An unknown error occurred when fetching the script." console errors are Chrome's service-worker registration message for Crew's own `/sw.js` (registered in Crew's `index.html`); the app registers no worker and has no dynamic import, so nothing in the app changed for them |
