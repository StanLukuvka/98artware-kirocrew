# Artware98

An app for Kiro Crew, the Kiro program that runs a team of agents on your PC, built on [art98](https://github.com/StanLukuvka/98artware). It lets a Crew agent see and
drive a real Windows 98 SE desktop, keeps what the agent does as scene scripts in a git
repository, and renders those scripts to videos.

![On a Windows 98 desktop, a window with the title "98artware" opens, then one with the Kiro logo, then one that says "Artware98, a Kiro Crew app"](docs/assets/title.gif)

The app's Scene director made that clip: it wrote the scene, saved it and rendered it, from a
short chat that asked for a title. That is how the app works. You ask
in a chat ("open Notepad and type hello, then save that as a scene"), watch the desktop in a live
view, and press Render.

## What you need

- Kiro Crew 0.14.0 or newer, on Linux, and `git`.
- art98 0.3.0 (today's `dev` branch), with its Windows 98 VM running on the same PC. The app does not contain art98 and never
  starts, stops or builds the VM: that part is yours. Or a
  [render server](docs/render-server.md), if you only want to render.
- Optional: `ffmpeg` (GIFs, joining videos, contact sheets) and `uv`.

## Quick start

**1. Get art98 running.** Follow the
[98artware quick start](https://github.com/StanLukuvka/98artware#try-it) up to and including
`uv run art98 vm start`. You need your own Windows 98 SE disc and key for that.

**2. Install the app and turn it on.** Install from the terminal:

```bash
kirocrew app install https://github.com/StanLukuvka/98artware-kirocrew.git
```

Then trust and enable it in the dashboard. `kirocrew app enable art98` is refused for a
third-party app that is not yet trusted ("third-party app execution is disabled; trust this app
alone from the dashboard's App Store"), and the App Store's Discover page does not list git
installs. Open the **Library** page (`http://localhost:<port>/apps/library`), find **Artware98**
under **Disabled**, click **Enable**, then click **Trust this app and enable**. Once the app is
trusted, the CLI `enable` works. You can revoke the trust in Settings, Security, Third-party apps.

**3. Point it at your art98 checkout.**

```bash
kirocrew app config art98 set art98_dir /path/to/98artware
```

Quote a path that contains spaces: `kirocrew app config art98 set art98_dir "/home/me/my art/98artware"`.

To render on a [render server](docs/render-server.md) instead of a local VM, set these two keys
(the request headers can only be typed on the app's Settings page, not from the CLI):

```bash
kirocrew app config art98 set render_target server
kirocrew app config art98 set render_server_url https://artware.example.org
```

**4. Give it the VM token.** Open **Windows 98** in the Crew sidebar, go to the Settings tab, and
paste the contents of art98's `work/vm.token` into the `vm_token` field. The field is write-only.
Do not put the token on a command line, where it would land in your shell history; the app has no
command for it.

**5. Talk to the Scene director.** On the page, press **Open chat with the Scene director** and
ask "What do you see on the desktop?".

**6. Allow renders, when you want a video.** Renders are off at first, because a render runs the
scene as Python on your PC. Turn on **Allow renders on this PC** in the Settings tab (the
`allow_render` setting), then press **Render** on the Scene Scripts tab.

[Set up Artware98](docs/setup.md) has every step in detail, and what to do when the status strip
shows a problem.

### Installing from a local folder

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

## What you get

- **Three agents.** `art98-director` for your own chats, `art98-studio-worker` for the Studio
  bot's workers, and `art98-desk` for the Request desk.
- **21 tools** on the `art98:desk` server: look at the desktop, click, type, press keys, open
  programs, save a scene, render it, make alternative takes, compare versions, join recordings.
  [The tools](docs/tools.md) lists them.
- **Four skills**: `art98-desktop`, `art98-scenes`, `art98-studio` and `art98-setup`.
- **The Artware98 page**, drawn like a Windows 98 window: a live view of the desktop, your scene
  scripts, every recording under the version that made it, the history, and the settings. See
  [The Artware98 page](docs/ui-walkthrough.md).
- **A scenes folder the app looks after.** Every save is one version in a git repository the app
  makes by itself. An alternative version is a *take*, and `main` only changes when you press
  **Use this take**. See [The scenes folder and takes](docs/scenes-and-takes.md).
- **Two bots**, each a file you import into Crew:
  - the Studio bot (`bots/art98-studio.kirobot`) writes, renders and reports one short a week:
    [The Studio bot](docs/studio-bot.md);
  - the Request desk (`bots/art98-desk.kirobot`) lets other people ask for a short GIF from four
    fixed templates, on Slack or in a shared crew: [The Request desk](docs/request-desk.md).
- **Two places to render**: the VM on your PC, or a
  [98artware-server](https://github.com/StanLukuvka/98artware-server). See
  [Render on a render server](docs/render-server.md).

## Safety

A render runs the scene as Python on your PC. It is not a sandbox. So:

- Renders on your PC are off until you turn on `allow_render`.
- An agent's render needs your approval of that exact script. You give it by pressing Render on
  the page. If the script changes, the agent is refused again until you press Render once more.
- Direct Win32 calls (`art98_win32`) are off until you turn on `allow_win32`.
- The VM token is kept in a file only you can read. No tool, log line or error message returns it.
- Render, Revert, Push and every settings change work only from your own Crew session.

[Security notes](docs/security.md) says what each protection covers and what it does not.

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

The app uses the art98 in your checkout, so that checkout must be current: art98 0.3.0. The two
plugins need an older art98 commit, so they cannot share a checkout with this app; keep a second
clone for them. After a `git pull` in your checkout, the app sees the new code at the next chat
session.

## Docs

| You want to | Read |
| --- | --- |
| Set the app up, step by step | [Set up Artware98](docs/setup.md) |
| Find your way round the page | [The Artware98 page](docs/ui-walkthrough.md) |
| Look up a setting | [Settings](docs/settings.md) |
| Look up a tool | [The tools](docs/tools.md) |
| Understand saves, versions and takes | [The scenes folder and takes](docs/scenes-and-takes.md) |
| Render without a VM on this PC | [Render on a render server](docs/render-server.md) |
| Run a bot that makes a weekly short | [The Studio bot](docs/studio-bot.md) |
| Let other people ask for a GIF | [The Request desk](docs/request-desk.md) |
| Know what is protected and what is not | [Security notes](docs/security.md) |
| Understand an error code | [Troubleshooting](docs/troubleshooting.md) |
| Update the app | [Updating](docs/updating.md) |
| Check the app by hand against the VM | [Manual check](docs/manual-check.md) |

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

## Licence

MIT. See [LICENSE](LICENSE). Windows 98 comes from your own disc and key, and stays under
Microsoft's licence.
