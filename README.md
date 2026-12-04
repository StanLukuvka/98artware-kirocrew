# Artware98

An app for Kiro Crew, the Kiro program that runs a team of agents on your PC, built on
[art98](https://github.com/StanLukuvka/98artware). It lets a Crew agent see and drive a real
Windows 98 SE desktop, keeps what the agent does as scene scripts in a git repository, and renders
those scripts to videos.

![On a Windows 98 desktop, a window with the title "98artware" opens, then one with the Kiro logo, then one that says "Artware98, a Kiro Crew app"](docs/assets/title.gif)

The Scene director made that clip from a short chat. You ask in a chat ("open Notepad and type
hello, then save that as a scene"), watch the desktop, and press Render.

## Two ways to render

Pick one before you start. You can switch later (see [Switching paths](docs/render-server.md#switching-paths)).

| | Local VM | Render server |
| --- | --- | --- |
| Where the video is made | In a Windows 98 VM on this PC | On someone else's [render server](docs/render-server.md) |
| Live desktop and the agent driving it | Yes | No |
| Needs the art98 VM and its VM token | Yes | **No. Skip steps 1 and 4.** |
| Needs Docker or Podman | Yes | No |
| Needs your own Windows 98 SE disc and key | Yes | No |

## What you need

- Both paths: Kiro Crew 0.14.0 or newer, on Linux, and `git`. `ffmpeg` is optional (GIFs, joining
  videos, contact sheets).
- Local VM only:
  - art98 0.3.0 or newer, in a checkout on this PC. The app does not contain art98 and never
    starts, stops or builds the VM. That part is yours.
  - Docker with its compose plugin, or Podman with the `podman-docker` and `docker-compose`
    packages. `art98 up` uses it.
  - Python 3.11 or newer, [uv](https://docs.astral.sh/uv/) and ffmpeg. art98's steps all run as
    `uv run art98 ...`.
  - Your own Windows 98 SE disc image and its product key.
  - About 3 GB of free disk space and 20 to 40 minutes for the one-time install (art98's own
    figures).
- Render server only: the server's address, and its request headers if it has an access gate.

## Quick start

**1. Local VM only: get art98 running.** Follow art98's
[Try it](https://github.com/StanLukuvka/98artware#try-it) steps up to and including
`uv run art98 vm start`. On a new machine that includes `uv run art98 up`, which builds the VM
image once. Server path: skip this step.

**2. Install the app and turn it on.**

```bash
kirocrew app install https://github.com/StanLukuvka/98artware-kirocrew.git
```

`kirocrew app enable art98` is refused until you trust the app, and the App Store's Discover page
does not list git installs. So trust it in the dashboard once. Open the **Library** page (your
dashboard's address plus `/apps/library`; the default is `http://localhost:5476/apps/library`),
find **Artware98** under **Disabled**, click **Enable**, then click **Trust this app and enable**.
After that the CLI `enable` works. You can revoke the trust in Settings, Security, Third-party
apps.

**3. Tell it where to render.**

Local VM:

```bash
kirocrew app config art98 set art98_dir /path/to/98artware
```

Quote a path that has spaces. Render server:

```bash
kirocrew app config art98 set render_target server
kirocrew app config art98 set render_server_url https://artware.example.org
```

The server's request headers go in on the Settings page, in **Render server headers**. You need
them only if the server sits behind an access gate such as Cloudflare Access. The server's owner
gives you the values. See [Render on a render server](docs/render-server.md).

**4. Local VM only: give it the VM token.** Open **Artware98** in the Crew sidebar, go to the
Settings tab, and paste the contents of art98's `work/vm.token` into **VM token**. The field is
write-only. Do not set it from the CLI (see [The VM token](docs/setup.md#the-vm-token)). Server
path: the VM token is not needed.

**5. Talk to the Scene director.** Local VM only: on the page, press **Open chat with the Scene
director** and ask "What do you see on the desktop?".

**6. Render.** Save a scene (ask the director, or use the example scene), then press **Render**
on the Scene Scripts tab. On a local VM, first turn on **Allow renders on this PC** in Settings
(`allow_render`), because a render runs the scene as Python on your PC. A render server does not
need that.

If the status strip shows a problem, see [Set up Artware98](docs/setup.md#if-something-is-wrong).

## What you get

Three agents, 21 tools on the `art98:desk` server ([The tools](docs/tools.md)), and the Artware98
page, drawn like a Windows 98 window ([The page](docs/ui-walkthrough.md)). Every save goes into a
git repository the app keeps, and an alternative version is a *take* ([Scenes and
takes](docs/scenes-and-takes.md)). Two bots: the Studio bot (`bots/art98-studio.kirobot`,
[The Studio bot](docs/studio-bot.md)) makes a weekly short, and the Request desk
(`bots/art98-desk.kirobot`, [The Request desk](docs/request-desk.md)) lets others ask for a GIF.

## Safety

A render runs the scene as Python on your PC. It is not a sandbox, so renders on your PC are off
until you turn on `allow_render`, and an agent's render needs your approval of that exact script.
See [Security notes](docs/security.md), including what the app will not do.

## Docs

[Set up](docs/setup.md), [Render server and switching paths](docs/render-server.md),
[The page](docs/ui-walkthrough.md), [Settings](docs/settings.md), [Tools](docs/tools.md),
[Troubleshooting](docs/troubleshooting.md), [Updating](docs/updating.md),
[Security](docs/security.md), [Manual check](docs/manual-check.md), and
[About the project](docs/project.md) (status, the art98 family, install from a folder,
development).

## Licence

MIT. See [LICENSE](LICENSE). Windows 98 comes from your own disc and key, and stays under
Microsoft's licence.
