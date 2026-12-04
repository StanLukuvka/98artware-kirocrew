# Artware98

A Kiro Crew app that lets a Crew agent see and drive a real Windows 98 SE desktop through
[art98](https://github.com/StanLukuvka/98artware), and turns what the agent does into scene
scripts kept in a git repository, and into videos.

The app does not contain art98. You point it at your own art98 checkout. It never starts, stops
or prepares the VM: you run `art98 up` and `art98 vm start` yourself.

The app gives you three agents (`art98-director` for your chats, `art98-studio-worker` for a Bot's
workers, `art98-desk` for the Request desk), four skills and 21 tools: look at the VM, drive it, save a scene as a commit, render it,
make alternative takes, join recordings and look at a contact sheet. The Artware98
page has a live view, takes grouped under Recordings and a side-panel tab (see "The Artware98 page"). The Studio bot,
a file you import into Crew, writes, renders and reports a weekly short (see "The Studio bot").
The Request desk, a second bot file, lets other people ask for a short GIF from four fixed
templates (see "The Request desk").
Scenes can render on your own VM or on a render server (see "Render on a render server").

## What is shipped

| Part | State |
| --- | --- |
| 21 tools, the Scene director agent, four skills, the scenes folder, commit-keyed renders | built (Sprint 1) |
| The Artware98 page: live view, Scene Scripts, Recordings (by take, with the takes), History, Settings; the side-panel tab with Live, Scene Scripts and History | built (Sprints 2 and the MVP round) |
| Takes, Compare, the Studio bot and its worker | built (Sprint 3) |
| Settings in one place, secrets kept apart, a check per setting | built (MVP round) |
| Render on a 98artware-server, with no VM on this PC | built (MVP round); not tried against a real server |
| A Command Bar row "Talk to the Scene director" and a page button that opens a chat with it | built (MVP round); not tried in a running Crew |
| The Request desk: four templates, the `requests` server with four tools, the `art98-desk` agent and bot file | built (Sprint 4); not tried in a running Crew or on Slack |
| The nightly job, the other Command Bar rows, the session chip | not built yet (Sprint 5) |
| A chat inside the page | not built; parked (task S5.6) |
| A clean installed copy without `tests/` and the specs | yours to decide; see "Updating" |

## Docs

- [Set up Artware98](docs/setup.md): install, the art98 checkout, the VM token, scenes, the status
  strip, the first chat, and what to do when something is wrong.
- [Render on a render server](docs/render-server.md): the render target, the server address and
  headers, Check Rendering and the VNC tunnel.
- [The Artware98 page](docs/ui-walkthrough.md): what each tab shows and where to click.
- [The Studio bot](docs/studio-bot.md): a bot that makes a weekly short.
- [The Request desk](docs/request-desk.md): a bot that answers requests with a GIF.
- [Security notes](docs/security.md): what each protection does and does not cover.
- [Manual check](docs/manual-check.md): what to check by hand against the VM.

## Install

```text
From GitHub:
  kirocrew app install https://github.com/StanLukuvka/98artware-kirocrew.git
  kirocrew app enable art98
From a local folder (a clean export, not your working tree: a local install copies
untracked files, including .lad/):
  git -C /path/to/98artware-kirocrew archive HEAD --prefix=art98/ | tar -x -C /tmp
  kirocrew app install /tmp/art98
  kirocrew app enable art98
Then:
  kirocrew app config art98 set art98_dir /path/to/98artware
  Then open the Artware98 page, Settings tab, and type the VM token there (the field is
  write-only). Do not put the token on a command line.
Update from GitHub:
  git -C ~/.kiro/crew/app-git-checkouts/<repo>-<id> pull && kirocrew app update art98
```

Enabling asks you to trust the app. It registers two agents (`art98-director` and
`art98-studio-worker`), four skills (`art98-desktop`, `art98-scenes`, `art98-studio`,
`art98-setup`) and the MCP server `art98:desk`. It needs Kiro
Crew 0.14.0 or newer, Linux, and `git`. `ffmpeg` and `uv` are optional.

## Set it up

You need art98 itself, with its VM image built once and the VM running. The art98 steps are
yours; the app and its agent never run them:

| Step | Who | Command |
| --- | --- | --- |
| Get art98 | you | `git clone https://github.com/StanLukuvka/98artware 98artware` |
| Check the machine | you | `uv run art98 doctor` |
| Build the image, once (needs your Windows 98 SE disc and key) | you | `uv run art98 up --iso /path/to/win98se.iso` |
| Start the VM | you | `uv run art98 vm start` |
| Point the app at it | you | `kirocrew app config art98 set art98_dir /path/to/98artware` |
| Give the app the token | you | the Settings tab of the Artware98 page, field `vm_token` |

Copy the token from art98's own token file yourself. The app never reads that file.

A token typed on a command line lands in your shell history, so the app has no command for it.
Type it in the Settings tab, or use the choice art98 already has: put `[vm] token_file` in your
`art98.toml`, pointing at a file outside art98's `work/` folder, and leave `vm_token` empty. If
the file is inside `work/`, the app refuses (`no_token`), because it never opens that folder.

The token is kept in `secrets.json` in the app's data folder, a file only you can read (mode 0600),
apart from `config.json`. It is never returned by a tool or the page, never logged, and is masked
out of every error message. A token you set earlier with `kirocrew app config ... set vm_token`
sits in `config.json` as plain text; the backend moves it to `secrets.json` when it starts, and
`art98_status` lists it as a problem until then.

If Crew runs in a container and the VM is on the host, set **Client folder** (`client_dir`, under **Advanced** in Settings) to a folder holding an
`art98.toml` that reaches the host over TCP.

## Settings

Every setting has one definition (`config.FIELDS`) and one place to change it: the Settings tab of
the Artware98 page, in groups, with a Check button per group (art98 checkout found, VM running,
render server answers) and a plain sentence when one
fails. A missing or wrong value falls back to the default and is listed in `art98_status` under
`problems`.

Crew 0.14.0 has no settings screen for an app and no vault the app can read. What it offers:
`kirocrew app config art98 get` prints `config.json`, and `set <key> <value>` changes one plain
key (Crew checks nothing; the app checks it when it reads it). `setup.configSchema` in `app.json`
lists every setting for a later Crew that shows it. Secrets (`vm_token` and
`render_server_headers`) are not in `config.json`: they are in `secrets.json`, write-only, and
only the Settings tab sets them.

Most settings apply at the next call. `live_interval_ms` applies when the page is reloaded.
`art98_dir` needs a restart only when it names another checkout than the one the backend already
loaded (Python keeps the first import): the page then says so and offers **Restart the
backend**; start a new chat so the agent's tools restart too.

| Key | Kind | Default | Range or choices | Meaning |
| --- | --- | --- | --- | --- |
| `art98_dir` | folder | empty | folder with `core/art98` | The art98 checkout |
| `vm_token` | secret | empty | | The VM token (write-only; kept in `secrets.json`) |
| `allow_win32` | true or false | `false` | | Gate for `art98_win32` |
| `allow_render` | true or false | `false` | | Gate for every render on this PC. A render runs the scene as Python here and is not a sandbox. A render on the render server does not need it |
| `render_approval` | choice | `owner` | owner, off | `owner`: an agent's render needs your approval of that exact script (the page's Render button gives it). `off`: no check, which an unattended job needs, and then any script an agent saves can run without you seeing it |
| `render_target` | choice | `local` | local, server | Where a render runs: the VM on this PC, or a render server (the scene file is sent there and no scene code runs here; the live desktop tools then need a local VM) |
| `render_server_url` | URL | empty | https (http for localhost only) | The render server; no user name, password or query |
| `render_server_headers` | secret | empty | `Name: value` lines, at most 16 | Headers sent to the render server (for example Cloudflare Access); write-only, in `secrets.json` |
| `render_timeout_s` | number | `900` | 60 to 3600 | Render time limit in seconds |
| `gif_quality` | choice | `medium` | small, medium, large | GIF size and detail for every render, local or on the render server: small is 8 fps, 40 %, 64 colours; medium 10 fps, 50 %, 128 colours; large 15 fps, 75 %, 256 colours. Request desk GIFs keep their own fixed options |
| `live_interval_ms` | number | `1000` | 250 to 10000 | How often the live view asks for a screenshot (VNC asks every 250 ms) |
| `vnc_address` | `host:port` | empty | loopback only | Overrides art98's VNC address |
| `remote_url` | URL | empty | https://, ssh://, `git@host:path`, absolute path | In **Advanced**, **Sync with a git remote**: the remote the page's Push button sends versions to |
| `allow_requests` | true or false | `false` | | Gate for the Request desk (a later sprint) |
| `request_queue_max` | number | `5` | 1 to 20 | In **Limits**: requests waiting or running |
| `request_per_hour` | number | `20` | 1 to 200 | In **Limits**: all requests per hour |
| `request_per_requester_hour` | number | `4` | 1 to 50 | In **Limits**: one requester per hour |
| `request_timeout_s` | number | `180` | 60 to 600 | In **Limits**: time limit of one request render, in seconds |
| `client_dir` | folder | empty | | In **Advanced** (collapsed, last): where `art98.toml` is read. Only needed when it is not in the art98 checkout |

Render launcher: a render starts with `uv` when `uv` is on PATH, else with `python`. The Check under **Rendering** says which one it found.

The action tools take `screenshot_after` as an argument; it is on when a call leaves it out. Joining videos (`art98_combine`) uses 30 fps.

An older install may still have `"desk": "demo"` saved. The setting is gone: the backend ignores that value and logs one line saying so, and the app uses the art98 VM.

Saved values of the removed settings `record_fps`, `launcher`, `screenshot_after`, `gif_fps`, `gif_scale_pct` and `gif_colors` are ignored, not an error. The backend logs one line listing the ones it found. When `gif_fps`, `gif_scale_pct` or `gif_colors` were saved and `gif_quality` is not, the backend saves the nearest preset as `gif_quality` once and says so in that line.

## The tools

| Tool | What it does |
| --- | --- |
| `art98_status` | VM state, who holds it, art98 version, token state, the scenes repository, running render, problems. `wait_s` waits for a running render |
| `art98_screenshot` | A picture of the desktop, 1:1 with the guest. `save` keeps a copy |
| `art98_click` | Click, right click, double click at guest pixels |
| `art98_type` | Type up to 300 characters on the real keyboard |
| `art98_key` | Press keys and chords such as `alt+f4` |
| `art98_windows` | List the visible, titled windows |
| `art98_open` | Start a program in the guest |
| `art98_win32` | Call a Win32 function. Off until `allow_win32` is true |
| `art98_revert` | Restore the `ready` snapshot; every open window is lost |
| `art98_actions` | What was done since the last revert, to turn into a scene |
| `art98_save_scene` | Save `scenes/<name>.py` as one new version, in `main` or in the `take` named |
| `art98_read_scene` | Read a scene: the current text of `main` or of a `take`, or an older version with `rev` |
| `art98_media` | List scenes, states, recordings, screenshots or the render history |
| `art98_render` | Render a saved scene (of `main`, or of the `take` named) to a video and a GIF, filed under its commit |
| `art98_new_take` | Start an alternative take from `main` (or from a commit given as `from`). It gets its own copy to work in; `main` never moves |
| `art98_takes` | The takes (and the Bot's): saves ahead of and behind `main`, the diff stat, a 60-line excerpt and the newest GIFs. `copy_to_cwd` copies them into `art98-out/` |
| `art98_diff` | The unified diff of two versions (`main`, a take or a commit; `take` picks the checkout `HEAD` means), at most 200 KB |
| `art98_combine` | Join recordings into one silent video under `recordings/combined/` (needs ffmpeg) |
| `art98_contact_sheet` | One image of 2 to 12 evenly spaced frames of a recording, or of the newest one of `main` or a `take` (needs ffmpeg) |
| `art98_daily_prompt` | One scene idea, chosen by the date |
| `art98_help` | The text of a skill (`scenes`, `desktop`, `studio`, `setup`) or, with `templates`, the Request desk's templates |

The read-only tools (`art98_status`, `art98_screenshot`, `art98_windows`, `art98_actions`,
`art98_media`, `art98_read_scene`, `art98_daily_prompt`, `art98_help`, `art98_takes`,
`art98_diff`, `art98_contact_sheet`) run without an approval
card. Everything that acts, saves or renders follows your approval mode in Crew.

The Request desk has its own server, `art98:requests`, with four tools. It is not in the 22:

| Tool | What it does |
| --- | --- |
| `art98_request_templates` | The four templates, their fields and limits, whether requests are on, and the queue limits |
| `art98_request_scene` | Fill a template with the requester's words, wait in the VM queue, render, and answer with the ticket, the position and the GIF's path |
| `art98_request_status` | Where a request stands, waiting up to `wait_s` for it |
| `art98_help` | Only the topic `templates` on this server |

Every action attaches to the VM for that one action and lets go. Between two calls the VM is
free, so you can run `uv run art98 render` or `uv run art98 ping` yourself.

## The scenes folder

Scene scripts are kept in one git repository the app makes by itself, with one saved version per
save. There is nothing to set up and nobody has to run git.

- The folder is `scenes/` in the app's data folder (`<Crew data>/apps/art98/data/scenes`). The
  first save, or the first time you open the Artware98 page, makes it. Where a chat runs does not
  matter: the page, the director and a Studio bot all use that one folder. A code repository you
  work in is never read or written.
- `main` is the version you use. It stays as it is until you press **Use this take**.
- Each take is its own copy of the scenes in `takes/<name>` in the data folder, started from `main`
  (or from an older version). Saves, renders and diffs name the take; the others do not move.
- Nobody but the app writes in these folders. If a crash leaves half-saved edits, the next save in
  that copy resets them and the log says so in one line.
- It holds `scenes/*.py` (scenes and the helper modules they import), `states/*.json`, `assets/`,
  `README.md` and `.gitignore`. Videos, GIFs, section captures (`*.sections/`), `__pycache__/` and
  `art98-out/` are ignored; recordings live in the app's data folder.
- A save is `scene <name>: <summary>`; the first one is `Start scenes repo`. A save of the same
  text makes no new version.
- A render is filed under the commit it ran from: `recordings/<sha12>/<scene>.mp4` and `.gif`,
  with a sidecar `.json` beside each. The history says which commit made which video.
- The app never resets, rebases, force-pushes or rewrites history of a version you keep. It runs
  git only through one module that allows a short list of commands. It resets only the leftovers
  of a crash, and removes only a take you discard.
- Settings **Scenes folder** and **Use an existing repository** are gone; saved values are ignored
  with one line in the log. The first time the backend starts, the repositories those settings
  named (and any the app made before) are imported once: each one's main version becomes the take
  `imported-<folder>` and each of its takes becomes `<folder>-<name>`. The old folders are not
  changed.
- **Sync with a git remote** (`remote_url`, in Advanced) is the place the Push button sends
  versions to. The app never commits into a repository of your own.
- Pushing is yours. It happens only when you press Push on the Artware98 page and confirm; no tool, job or bot pushes, and `remote_url` must be set first.

## What the gates do

| Gate | Default | What it controls | To turn it on |
| --- | --- | --- | --- |
| `allow_render` | off | Every render on this PC. Off means `disabled` and nothing runs. A render on the render server does not need it | the Settings tab, or `kirocrew app config art98 set allow_render true` |
| `render_approval` | `owner` | Whether an agent's render needs your approval of that exact script | `... set render_approval off` |
| `allow_win32` | off | `art98_win32` | `... set allow_win32 true` |

A render runs the scene as Python on your PC. It is not a sandbox. It starts only when
`allow_render` is on, the scene is committed with no uncommitted edits, you approved its exact
text (or `render_approval` is `off`), and it has its turn in the VM queue. It runs as a child
process with a scrubbed environment (no other variable of yours) and its own process group, and
is killed whole at `render_timeout_s`.

The approval click is the Render button on the Artware98 page. Pressing it records the digest
of that exact script (the scene and the modules it imports), then renders. After that, an agent's
render of the same content works. Edit the script and the agent is told `not_approved` again until
you press Render once more. With `render_approval` set to `off` there is no check: an unattended
nightly job or Studio bot needs that, and then any script an agent saves can be rendered without
you seeing it first. Turn it back to `owner` when you are not watching.

## Render on a render server

A [98artware-server](https://github.com/StanLukuvka/98artware-server) only renders: it takes one
scene file, renders it on its own VM and gives back an MP4. To use one, open Settings and set:

- `render_target` to `server` (`local` is the default and stays the old behaviour),
- `render_server_url`, for example `https://artware.example.org`,
- `render_server_headers`, if it sits behind a login. For Cloudflare Access: two lines,
  `CF-Access-Client-Id: ...` and `CF-Access-Client-Secret: ...`. They are stored as secrets and
  never shown again.

Then press **Check Rendering**: the app asks the server's `GET /health` with those headers and
tells you in a sentence whether it works. After that the Render button and `art98_render` send the
scene, wait for the job, save the MP4 under the scene's commit like a local render, and make the
GIF with ffmpeg when it is installed.

What is different from a local render:

- No scene Python runs on this PC, so `allow_render` is not asked for. Your approval of the exact
  script still applies to an agent's render, and says the script goes to the server's host.
- The server takes one file. A scene that imports another file of `scenes/` is refused
  (`remote_helpers`, naming the files), and so is a section render (`remote_section`). Put what the
  scene needs into that one file, or render it on the local VM. The app does not merge files for you.
- The client never follows a redirect (it would send your headers to another host), gives each
  request 60 s and the whole render `render_timeout_s`, and never prints a header value.
- With no art98 checkout set, there is no live desktop: the tools `art98_screenshot`, `click`,
  `type`, `key`, `windows`, `open` and `revert` answer "The live desktop needs a local art98 VM.
  Renders go to <host>." and the page shows the live view as not available, not as an error.
  With an art98 checkout set and a VM running, everything except the render stays local.

## The Artware98 page

Open **Windows 98** in the Crew sidebar, in your own session. The page is drawn like a Windows 98
window and has a live view of the desktop, the VM state, the art98 version and the token state
(never its value). Its tabs are Scene Scripts (each scene with its approval state, View source, Recordings, and a
Render button per scene class and per section), Recordings (every video under its commit, grouped by
take with `main` first and each take after it, with seek, View script and Try a variation), History (commits newest first with their renders, GIF previews, Revert this commit,
Push, and Compare) and Settings (every setting, the prompts file, and a note on each gate). The same
live view, the VM state and a Revert button also sit in a side-panel tab, "Open the Windows 98
desktop", beside a chat.

- **Live view.** With VNC (art98's `vm start` with the VNC override, or `vnc_address` set to a
  loopback `host:port`) the view moves during a render. Status polling never asks the container
  engine, so art98's own VNC address is found only after you press Refresh; `vnc_address` is the
  reliable way. Without it the view takes a screenshot
  every `live_interval_ms` and says "busy" over the last picture while a render holds the VM.
  The reader only watches; it never sends a key or a pointer event.
- **Render** starts at once and shows the job and its place in the VM queue.
- **Owner only.** Render, Revert, the buttons that change versions (Revert this commit, Use this
  take, Discard take, Push) and every Settings write need your own Crew session. An agent, or the
  page opened through a link with `?token=`, gets a sentence saying so and nothing happens.
- **Settings tab.** The second way to set the VM token: a password field that shows only "set" and
  sends a value when you type one. It is write-only; nothing returns the token.
- **Takes in Recordings.** There is no Takes tab. Recordings is grouped by take: `main` first, then
  each take (and each Studio bot take), each with its saves (short id, message, time) and their
  renders. A take's heading shows its saves ahead of and behind `main` and the diff stat.
  **Compare with main** puts the first 400 lines of that take's diff (what it added since it left
  `main`) next to its GIF. **Approve** records the digest of the take's changed scenes (and the
  modules they import) as they are in the take, so a worker's render of exactly that text is
  allowed. **Use this take** asks first, then puts the take's latest save into `main`: a
  fast-forward, or one new save that joins the two when `main` has moved. The take's own copy is
  then removed and the take stays in the list. If the two change the same lines, nothing changes
  and the message says to make a new take from `main`. **Discard take** asks first, then removes
  the take and its copy; recordings already made stay. These buttons are owner only.
- **Each recording row.** **Play** and **GIF** open the "Now playing" section. **View script** shows
  the scene's source as of that recording's commit (read with `git show`, nothing is checked out).
  **Try a variation** opens a new, unsent chat with the Scene director, with a draft such as "Make
  a new take from commit 1a2b3c4 (intro.py): " for you to finish. The page runs no git; the director
  makes the take. Each Scene Scripts row has a **Recordings** link that opens Recordings for
  that scene.
- **Compare.** In History tick two commits and press **Compare**: their diff sits beside the GIF of
  each.
- **Push.** Set `remote_url` (https, ssh, `git@host:path` or an absolute path), then Push in the
  History tab. A dialog names the remote and the version. It pushes that one version, never forced.
  If an ssh remote asks for a key the backend does not have, push from a terminal instead.

## Takes

A take is an alternative version of the scenes with its own copy to work in. Ask the director for
"a second take with a different ending": `art98_new_take` makes it from `main`, each save into it
(`take` on `art98_save_scene`) is a new version of the take, and `main` does not change. Nothing
is switched, so there is nothing to switch back. From a Bot's checkout the take is named
`<prefix>/<bot>/take-<name>`, so it stays under the Bot's prefix. `art98_takes` lists every take
with its numbers and its newest GIF; `art98_diff` shows the diff of two versions (200 KB at most);
`art98_combine` joins recordings into one video under `recordings/combined/`, and
`art98_contact_sheet` makes one image of up to 12 frames of a recording. The last two need `ffmpeg`.

`art98_save_scene`, `art98_render`, `art98_read_scene`, `art98_media` and `art98_diff` take an
optional `take` (default `main`) and act in that take's copy. `art98_save_scene` and
`art98_render` also take the `branch` a Studio brief gives: if the copy they land in is another
one they answer `wrong_branch` and do nothing. Every tool that touches the scenes returns
`project`, `worktree` (`main` or `linked`), `branch` and `take`, so a worker in the wrong place can
see it. Only you use or discard a take: **Use this take** and **Discard take** in the take's
heading on the Recordings tab.

## The Studio bot

The Studio bot is a Crew Bot that writes, renders and reports one Windows 98 short a week. Crew
0.14.0 lets an app ship a bot only as a file, so `bots/art98-studio.kirobot` is that file. The
full steps, with what you should see at each click and what to do if you do not, are in
[docs/studio-bot.md](docs/studio-bot.md). The clicks, in order:

1. **Settings** (Artware98 page): set `art98_dir` and the token, tick `allow_render`. For an
   unattended week set `render_approval` to `off`; otherwise press **Approve** in the take's heading on the Recordings tab
   when a worker reports `not_approved`.
2. **Scenes folder.** Nothing to make: open the Artware98 page once. Its folder is `scenes/` in the
   app's data folder (`<Crew data>/apps/art98/data/scenes`); copy that path.
3. **Import from file** (Crew, Bots): choose `art98-studio.kirobot`. The card shows the goal, the
   rules, two paused schedules, "Skills it brings: art98-studio" and Approval Normal. Confirm it.
4. **Add abilities** (open the bot, the pencil **Edit bot**, **Abilities**): pick
   **art98-studio-worker**, read the preview, press **Add**.
5. **Workers at once** (the bot's **Profile**, **Settings**): set it to 1. Leave permissions on
   Normal and Heartbeat off.
6. In the bot's chat send: "The scenes folder is `<folder>`. Propose milestones for your goal: a
   brief picked, a take rendered, a final cut chosen, a weekly check-in posted." Approve the goal
   card and the milestones card. Crew does not import key results from a file, which is why this
   message is needed.
7. **Weekly report** (the bot's **Goals**): turn it on. Under **Schedules** resume **Studio weekly
   brief** and **Studio check-in**.
8. To start now: "Start this week's short."

The bot cannot use or discard a take. At the check-in it posts, per take, the commit, `+N -M` per file
and the GIF; you open the Recordings tab and press **Use this take** in that take's heading on the one you want.

Risks: a bot made with `kirocrew agent create` starts in Trust mode, an import starts in Normal,
so import it. All of a bot's workers share one checkout, so **Workers at once** is 1 and takes are
written one after another. Workers and schedules cost credits. A bot's workers also have Crew's own
shell and file tools; Normal mode puts an approval card in front of them. A render needs
`allow_render` and, unless `render_approval` is `off`, your approval of each version.

## The Request desk

The Request desk is a Crew Bot that other people can ask, on Slack or in a shared crew, for a short
Windows 98 GIF. A request fills one of four fixed templates (`notepad-says`, `message-box`,
`calculator`, `paint-doodle`), so the text of a request is data in a file and never code. The file
is `bots/art98-desk.kirobot`. It works with either render target: a request goes to your VM or to
your render server, and takes its turn in the same queue as your renders. The full steps, the
templates and the limits are in [docs/request-desk.md](docs/request-desk.md). The clicks, in order:

1. **Settings** (Artware98 page): set `art98_dir` and the token (or a render server), and tick
   **Allow requests** (`allow_requests`). Leave `allow_render` off if only the desk needs the VM.
2. **Import from file** (Crew, Bots): choose `art98-desk.kirobot`. The card shows the goal,
   Approval Normal, no schedules and no skills. Confirm it.
3. **Add abilities** (open the bot, the pencil **Edit bot**, **Abilities**): pick **art98-desk**,
   read the preview (only the `art98:requests` server), press **Add**.
4. **Workers at once** (the bot's **Profile**, **Settings**): set it to 1. Leave permissions on
   Normal.
5. In a Slack channel the Crew's app is in, send `!channel bot art98-desk` as yourself, and open
   the bot on the Bots page.
6. To let others in: Settings, Messaging Channels, Slack, **Share Slack access** (off by default),
   and add them.
7. Test it: "notepad says: ship it". The reply is a GIF with a position and a wait.

Who can reach it:

| Surface | Works? |
| --- | --- |
| Slack channel (`!channel bot art98-desk`) | Yes, for you and the people you allowed or shared Slack access with. One thread at a time |
| Slack thread (`!bot art98-desk`) | Yes |
| Discord | No: `!bot` is owner-only |
| Telegram | No: no bot routing |
| Shared crew | Yes, not tried here: teammates act with your access and see one VM |

**Warning.** Share Slack access lets people use the bot as you. Crew runs what they say with your
permissions. The templates protect the code that runs on the VM, and nothing else: the bot's own
worker has Crew's default shell and file tools, which the app cannot remove. Keep the bot in Normal
mode and leave **Workers at once** at 1.

The limits, and the code a requester gets: `request_queue_max` waiting or running requests
(`queue_full`), one request at a time per requester (`requester_busy`), `request_per_hour` and
`request_per_requester_hour` (`rate_limited`), a field that does not fit (`bad_fields`), a GIF over
8 MB (`too_large`) and a render past `request_timeout_s` (`timeout`). A request needs `allow_requests`
(`disabled` without it), not `allow_render` and not your approval of a script. The status strip
shows a waiting or running request in its job item.

## Troubleshooting

Every tool answers `{"ok": true, ...}` or `{"ok": false, "error": "...", "code": "..."}`. The
codes:

| Code | Meaning and what to do |
| --- | --- |
| `art98_conflict` | Another art98 is already loaded or would be found on the path; fix `art98_dir` or remove the other copy |
| `bad_arguments` | The call was wrong (a name, a range, a coordinate off the screen); the message says what |
| `bad_fields` | A Request desk field does not fit its template (a length, a character, a choice, a missing or extra field); the message names the field and the limit |
| `bad_path` | A path was not a plain relative file inside the repository |
| `bad_range` | The page asked for bytes of a recording that the file does not have (HTTP 416); reload the page |
| `bad_rev` | A commit or take name was not usable, or the take does not exist |
| `busy` | The VM, or a render in this session, is held; wait and retry |
| `commit_failed` | The file was written but git could not commit it (for example a lock file); the next save in that copy resets it |
| `detached_head` | A copy of the scenes is on a detached HEAD; that is not the app's doing: fix it with your own git |
| `discard_failed` | git could not remove the take; the message has git's sentence |
| `disabled` | A gate is closed (`allow_render`, `allow_win32` or `allow_requests`); the message names it |
| `exists` | The take, or the combined recording, already exists |
| `ffmpeg_failed` | ffmpeg could not read an input or make the output; the message has its last line, and no half file is left |
| `foreign_repo` | `copy_to_cwd` was used from a git repository this app did not make; work in a plain folder or in the scenes folder |
| `git_error` | A git command failed; the message has its first line |
| `git_timeout` | git took longer than its time limit and was stopped |
| `guest_error` | The guest or the connection to it failed; the message has art98's text |
| `internal` | A bug; the details went to the server's standard error without the token |
| `no_capture` | A section render needs one full render of the scene in this copy of the scenes first |
| `no_data_dir` | The app cannot tell where its data folder is; set `ART98_APP_DATA` |
| `no_ffmpeg` | ffmpeg or ffprobe is not installed; install it (for example `sudo apt install ffmpeg`) |
| `no_gif` | A request's video could not be turned into a GIF, because ffmpeg is missing (a render server sends only the video); install ffmpeg |
| `no_git` | git is not installed |
| `no_remote` | Pushing is off; set `remote_url` |
| `no_local_vm` | Renders go to a render server and there is no local VM, so the live desktop tools cannot work; set `art98_dir` for a local VM, or only render |
| `no_route` | The backend does not know the address the page asked for. It is a fault in the app, not in your settings: update the app and reload the page |
| `no_token` | No VM token: enter `vm_token` in the Settings tab, or set `[vm] token_file` outside `work/` |
| `owner_only` | The dashboard refused an action because the caller is not your own Crew session (an agent or a `?token=` link); open the page normally |
| `not_approved` | You have not approved this exact script; the answer carries its digest |
| `not_configured` | `art98_dir` is empty or wrong; set it |
| `merge_conflict` | `main` has changed since the take was made and both change the same lines; nothing changed. Make a new take from `main` |
| `not_empty` | The scenes folder exists, has other files and is no git repository; move it away |
| `not_found` | No such scene, recording, repository or prompt |
| `not_ignored` | `art98-out/` is not in this repository's `.gitignore`, so nothing was copied |
| `not_running` | The VM is not running; start it yourself |
| `push_failed` | The push failed; the message has git's first line |
| `python_too_old` | The checkout needs a newer Python than Crew runs |
| `queue_full` | The VM queue is full; try later |
| `queue_lost` | The render's place in the queue was lost (its entry was dropped) |
| `queue_timeout` | The queue did not reach the render in time |
| `rate_limited` | Too many requests in the last hour |
| `refused` | The command is not on the git allowlist (a safety rule, not a fault) |
| `remote_bad_reply` | The render server answered with something that is not its JSON or not an MP4 (a login page, a wrong URL); check `render_server_url` |
| `remote_failed` | The render server's job failed or it answered an error; the message is the server's own text |
| `remote_helpers` | The scene imports other files of `scenes/` and the render server takes one file; the message names them |
| `remote_mismatch` | The repository's `origin` is a different URL from `remote_url` |
| `remote_redirect` | The render server redirected the request; it is not followed, because it would send your headers to another host. Check the URL and the headers (Cloudflare Access login page) |
| `remote_refused` | The render server refused access (HTTP 401 or 403); check `render_server_headers` |
| `remote_section` | A section render starts from a capture on the local VM and cannot go to the render server |
| `remote_unreachable` | The render server did not answer or cannot be reached; check `render_server_url` and the network |
| `render_failed` | art98 failed; the message is its one-line error ending with the file and line |
| `repo_busy` | A merge, revert, cherry-pick or rebase is unfinished; finish or abort it yourself |
| `requester_busy` | That requester already has a request waiting or running |
| `revert_failed` | A revert did not apply cleanly and was aborted; nothing changed |
| `stale_capture` | A helper or a class attribute changed since the last full render; render the whole scene first |
| `take_failed` | git could not make a take's copy; the message has git's sentence |
| `syntax_error` | The scene is not valid Python; the message names the line |
| `timeout` | A render ran past `render_timeout_s` and was stopped with its child processes |
| `too_large` | A scene is larger than 256 KB, or a request's GIF is over 8 MB |
| `unauthorized` | The dashboard backend got a request the Crew gateway did not sign; open the page through Crew, not the backend's port |
| `unknown_template` | The Request desk has four templates, `notepad-says`, `message-box`, `calculator` and `paint-doodle`; the request named another |
| `unknown_tool` | No such tool for this server |
| `unsafe_repo` | The repository's own git config declares a filter, hook path, fsmonitor or include |
| `vm_unhealthy` | The VM is up but sick (no `ready` snapshot, or the image is old); the message says what to run |
| `wrong_branch` | The copy the call landed in is not the one it named (`branch`); nothing was done |

## What it will not do

- Start, stop or prepare the VM. It never runs `art98 up`, `art98 setup`, `art98 vm start` or
  `art98 vm stop`, never runs `docker`, and never opens art98's `work/` folder.
- Copy or vendor art98. It imports your checkout.
- Run a scene on your PC unless `allow_render` is on, the scene is saved, and you approved it
  (or set `render_approval` to `off`).
- Rebase, force-push or rewrite history in the scenes, delete anything in them except the leftovers
  of a crash and a take you discard, or touch a repository it did not make.
- Push, unless you press Push on the page and confirm. No tool, job or bot pushes.
- Hand out the token or product key, in a result, a log line or an error.
- Make audio, or reach a network from the guest.

## Development

Nothing here needs a VM, the Crew gateway, Docker or the network. The repository has no
`pyproject.toml` by design, so tests run through `uv` without a project:

```bash
uv run --python 3.12 --no-project --with pytest python -m pytest -q
ruff check . && ruff format --check .
node --test ui/test/*.test.mjs
```

The tests are in one folder per area under `tests/`, and each folder is a pytest marker, so one
group runs alone:

```bash
uv run --python 3.12 --no-project --with pytest python -m pytest -m scenes
```

The groups are `scenes`, `render`, `desk`, `backend`, `tools`, `bots_agents`, `docs_repo` and
`settings`. Join them with `-m "scenes or render"`, or leave one out with `-m "not render"`. The
fake helpers are in `tests/fakes/`.

## Updating

From GitHub: `git -C ~/.kiro/crew/app-git-checkouts/<repo>-<id> pull`, then `kirocrew app update
art98`. After a `git pull` in your art98 checkout, the app sees the new code at the next chat
session; or run `kirocrew app disable art98` and `enable` to reload it.

### Keeping tests and specs out of the installed copy

Crew copies everything in the folder except `.git`, `__pycache__`, `node_modules` and `.venv`. An
installed copy therefore holds `tests/`, `ui/test/`, `.kiro/` (specs and hooks), `seed/` and any
`.pytest_cache`, and every update copies them again. The UI test files are even served by Crew's
static route. Nothing is moved yet. When you have made the first commit, two ways to ship less:

- Install from an export, after deleting what you do not want from the temporary copy (`seed/`
  must stay: the app copies it into a new scenes repository):
  `git -C /path/to/98artware-kirocrew archive HEAD --prefix=art98/ | tar -x -C /tmp`, then
  `rm -r /tmp/art98/tests /tmp/art98/ui/test /tmp/art98/.kiro`, then
  `kirocrew app install /tmp/art98`.
- Or move the specs and the tests to a folder beside the app and point the check commands at it.

## Manual check

[docs/manual-check.md](docs/manual-check.md) lists what you check by hand against the art98 VM. [docs/security.md](docs/security.md) says what each protection does and
does not cover.

## Licence

MIT. See `LICENSE`.
