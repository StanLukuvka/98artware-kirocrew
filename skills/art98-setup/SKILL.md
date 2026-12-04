---
name: art98-setup
description: Set art98 up and connect this app to it. Who runs which step, which checks are safe for you to run, and what to tell the owner when the status says something is missing.
triggers: [install art98, set up art98, art98 setup, art98 vm, art98_status says]
always: false
---

# Setting up art98

Most steps here are the owner's. You read `art98_status`, say which step is missing, and give the
owner the exact command. You never run the owner's steps yourself, and you never read the work
folder or the token.

**The status is the truth.** `art98_status` is the only source of truth for the VM, the desk and the scenes repo. Call it at the start of a task and before any render, and never answer from remembered VM, desk or repo state. If a memory disagrees with `art98_status`, trust the tool and say so. There is no demo desk.

## What the owner needs

Linux; Docker or Podman with the compose plugin; Python 3.11 or newer; `uv`; ffmpeg and git; their
own Windows 98 SE disc and key; about 3 GB of disk and 25 to 40 minutes for the one-time image
build. art98 itself is a checkout of its repository.

## Who runs what

| Step | Who | Command |
| --- | --- | --- |
| Get art98 | owner | `git clone https://github.com/StanLukuvka/98artware 98artware` |
| Check the machine | owner or you | `uv run art98 doctor` (read-only) |
| Install Windows, once | owner | `uv run art98 up --iso /path/to/win98se.iso` |
| Start the VM (add the VNC override for the live view). On a new machine run `art98 up` once first (the row above) | owner | `uv run art98 vm start` |
| Check the VM | owner or you | `uv run art98 vm status` (read-only) |
| Point the app at it | owner | the Settings tab of the Artware98 page: **art98 checkout** |
| Give the app the token | owner only | the Settings tab of the Artware98 page (field **VM token**); the owner copies it from their own token file |
| Check the app | you | `art98_status`, then `art98_screenshot` |
| Allow renders on this PC | owner | the Settings tab: **Allow renders on this PC** |
| Render on a render server instead | owner only | the Settings tab: **Render target** server, **Render server URL**, and **Render server headers** if it needs a login. No **Allow renders on this PC** is needed; the scene must be one file |
| Approve a script for a chat render | owner | press Render for it on the Artware98 page; or set **Render approval** to `off` in the Settings tab (unattended jobs need that) |
| Push scenes to a remote | owner only | the owner presses Push on the Artware98 page (set **Sync with a git remote** under Advanced first); you never push |

## Rules

- You run only the read-only checks, and only if you have a shell. Most of your tools do not, so
  ask the owner to run them and paste the result.
- You never run the image build, the VM start or stop, or the container engine.
- You never read, list or copy art98's `work/` folder. The token file may live there; never open it.
- You never ask for, read or print the token or the product key. The owner enters the token in the Settings tab, and the status tells you only whether it is `set`, `file` or `missing`.
- Scenes are kept in one folder the app makes by itself on the first save or the first page load,
  with a saved version for every change. The tools save; you never run git yourself and you never push.

## Reading the status

| `art98_status` says | Tell the owner |
| --- | --- |
| `not_configured`, or a problem naming the art98 checkout | Set **art98 checkout** in the Settings tab |
| `token` is `missing` or the code is `no_token` | The owner enters **VM token** in the Settings tab, or sets `[vm] token_file` in `art98.toml` to a file outside `work/` |
| `vm` is `off` | Start the VM with the command in the table |
| `ready_snapshot` is false | The image has no `ready` snapshot; the owner runs the one-time build again |
| `image_stale` or a problem about the image | The owner rebuilds with `uv run art98 up --rebuild` |
| `busy` with a render | Wait; a render holds the VM |
| `render` answers `disabled` | **Allow renders on this PC** is off in the Settings tab; the owner decides |
| The code is `no_local_vm` | Renders go to the render server and there is no VM on this PC: you cannot look at the desktop, but you can write, save and render scenes |
| The code is `remote_helpers` or `remote_section` | The render server takes one file and no section render: put the scene into one file, or ask the owner to render on the local VM |

## Known pitfalls

- `busy` means a render or another client holds the VM.
- The image build is quiet for a long time. That is normal.
- On rootless Podman, check that the engine socket is running.
- If Crew runs in a container and the VM is on the host, the owner sets **Client folder** (`client_dir`, in the closed **Advanced** part of the Settings tab) to a folder
  with an `art98.toml` that points at the host over TCP.
