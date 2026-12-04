# Set up Artware98

The short path is in the [README](../README.md#quick-start). This page has the detail. Artware98
lets a Crew agent see and drive a Windows 98 desktop, and renders scenes either on a VM on your PC
(the local path) or on a [render server](render-server.md) (the server path, with no VM and no VM
token). Parts marked **Local VM only** can be skipped on the server path.

## Install the app

Install it and trust it as in the [README, step 2](../README.md#quick-start). Then open
**Artware98** in the Crew sidebar (the entry that opens the Artware98 page). The page opens with a
status strip at the top.

## The art98 checkout

**Local VM only.** art98 is the library that runs the VM. The app never runs these steps. Follow
art98's [Try it](https://github.com/StanLukuvka/98artware#try-it) steps, which list what you need
(Docker or Podman, Python 3.11 or newer, uv, ffmpeg, your own disc and key, about 3 GB, 20 to 40
minutes), up to `uv run art98 vm start`. Use art98 0.3.0 or newer.

The one app step: tell it where the checkout is.

```bash
kirocrew app config art98 set art98_dir "/path/to/98artware"
```

Or open the page's **Settings** tab, group **The VM and art98**, type the folder into **art98
checkout** (`art98_dir`), press **Save**, then **Check The VM and art98**. The check says in one
sentence whether the checkout was found and the VM answers.

To go back to the VM after a server setup, see [Switching paths](render-server.md#switching-paths).

## The VM token

**Local VM only.** The token is the password between the app and the VM. art98 keeps it in
`work/vm.token` in your art98 checkout. The app never opens `work/`.

1. Open that file yourself and copy the token.
2. In **Settings**, group **The VM and art98**, paste it into **VM token** and press **Save**.

The field is write-only. After saving it says "set" and never shows the token again. Do not use
`kirocrew app config art98 set vm_token ...`. It works, but the shell keeps the token in its
history and `config.json` holds it in plain text until the backend moves it to `secrets.json`.

If you keep the token in another file outside `work/`, put `[vm] token_file = "..."` in your
`art98.toml` and leave **VM token** empty.

## Scenes

A scene is a Python script that tells the desktop what to do. The app keeps every scene, with a
saved version for each change, in one folder it makes by itself: `scenes/` in the app's data
folder. There is nothing to set up. The first save, or the first time you open the Artware98 page,
makes it with one example scene. The Scene Scripts tab shows where it is.

- **Sync with a git remote** (Settings, Advanced) names the remote the **Push** button sends
  versions to. The app never saves into a repository of your own.

## The status strip

The strip under the title bar has one panel per item (VM, Renders, Live, and "Token missing" or
"Render off" when they block something). A dot shows the state: green works, amber is busy, red is
broken and blocks something, grey is off or not used. A **?** opens the matching part of
[If something is wrong](#if-something-is-wrong).

The VM item uses its own words. Next to what `art98 vm status` prints:

| Strip says | `art98 vm status` says |
| --- | --- |
| running | `state: running` or `state: paused` (art98 pauses an idle VM) |
| rendering | `state: busy` |
| stopped | `down: the VM is not running` |
| unknown | no answer: the checkout, the token or the VM is wrong |

## The first chat

1. Local VM only: on the Artware98 page press **Open chat with the Scene director**. A new chat
   with the director opens, with an empty message box.
2. Type "What do you see on the desktop?" and send it. The director looks at the desktop and
   describes it.
3. Ask for something small, for example "Open Notepad and type hello". Watch the live view.
4. Ask it to save that as a scene. The first save makes the scenes folder.
5. Press **Render** on the Scene Scripts tab. On a local VM the render runs the script as Python
   on this PC, so turn on **Allow renders on this PC** in Settings first. On a render server that is not needed;
   see [render-server.md](render-server.md).

## If something is wrong

Find the words in the status strip.

### VM unknown

The app asked art98 for the VM state and got no answer.

- Is the VM running? Start it yourself: `uv run art98 vm start`. On a fresh machine, build the
  VM image first with `uv run art98 up --iso /path/to/win98se.iso` (see art98's
  [Try it](https://github.com/StanLukuvka/98artware#try-it)).
- Is **art98 checkout** right? Press **Check The VM and art98** in Settings.
- Is the token right? See [The VM token](#the-vm-token).

### Token missing

No VM token is set, so nothing can reach the VM. On the server path you do not need one. Otherwise copy the token from `work/vm.token` in the
art98 checkout into **Settings, VM token** and Save. See [The VM token](#the-vm-token).

### art98 not set up

The app cannot find or read the art98 checkout. Set **art98 checkout** to the folder that holds
art98 (it contains `core/art98`) and Save. See [The art98 checkout](#the-art98-checkout). If the
page then says a restart is needed, press **Restart the backend** and start a new chat.

### Image older than the code

The VM image was built before the last update of art98. Rebuild it yourself:
`uv run art98 up --rebuild`. The app shows this only after you press Refresh or Check The VM and
art98.

### Backend not answering

The page cannot reach the app's backend. It reconnects by itself. If it does not, reload the page.
If it still fails, disable and enable the app in Crew, or update it. "Unknown address" means the
page is newer than the backend: update the app and reload. "Refused" means you opened the page
outside Crew: open it from the Crew sidebar.

The full error code list is in [Troubleshooting](troubleshooting.md).
