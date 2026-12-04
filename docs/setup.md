# Set up Artware98

This page is for someone who has never seen the app. Follow it from the top. Each part has its own
heading, and the app's "How to set this up" links open the part you need.

Artware98 lets a Crew agent see and drive a Windows 98 desktop that runs in a VM on your PC. The
app does not start or build the VM. You do that with art98, a separate project.

## Install the app

1. Install it in Crew from this address: `https://github.com/StanLukuvka/98artware-kirocrew.git`.
   In a terminal that is `kirocrew app install https://github.com/StanLukuvka/98artware-kirocrew.git`.
2. Trust and enable it from the dashboard. Open the **Library** page
   (`http://localhost:<port>/apps/library`), find **Artware98** under **Disabled**, click **Enable**,
   then click **Trust this app and enable**. The app does nothing until you trust it. The App
   Store's Discover page does not list git installs. `kirocrew app enable art98` is refused for a
   third-party app unless it is already trusted. You can revoke the trust in Settings, Security,
   Third-party apps.
3. Open **Windows 98** in the Crew sidebar. The page opens with a status strip at the top.

You need Crew 0.14.0 or newer, Linux and `git`. `ffmpeg` is optional and makes GIFs.

## The art98 checkout

art98 is the library that runs the VM. Get it and build its VM once. These steps are yours. The app
never runs them.

1. `git clone https://github.com/StanLukuvka/98artware 98artware`
2. In that folder: `uv run art98 doctor`
3. Build the image once. It needs your own Windows 98 SE disc and key: `uv run art98 up --iso /path/to/win98se.iso`
4. Start the VM: `uv run art98 vm start`

Then tell the app where the checkout is. From the terminal that is
`kirocrew app config art98 set art98_dir "/path/to/98artware"`; quote the path if it contains spaces.
The other keys you can set there: `render_target` (`local` or `server`) and `render_server_url`
for a render server (see [Render on a render server](render-server.md)), and `vm_token` for the VM. Open the Artware98 page, then the **Settings** tab, group
**The VM and art98**, field **art98 checkout** (`art98_dir`). Type the folder, press **Save**, then
**Check The VM and art98**. The check says in one sentence whether the checkout was found and the
VM answers.

## The VM token

The token is the password between the app and the VM. art98 keeps it in the file
`work/vm.token` inside your art98 checkout. The app never opens the `work/` folder.

1. Open that file yourself and copy the token.
2. In **Settings**, group **The VM and art98**, paste it into **VM token** and press **Save**.

The field is write-only. After saving it says "set" and never shows the token again. Do not put
the token on a command line, because the shell keeps a history.

If you keep the token in another file outside `work/`, put `[vm] token_file = "..."` in your
`art98.toml` and leave **VM token** empty.

## Scenes

A scene is a Python script that tells the desktop what to do. The app keeps every scene, with a
saved version for each change, in one folder it makes by itself: `scenes/` in the app's data
folder. There is nothing to set up. The first save, or the first time you open the Artware98 page,
makes it with one example scene. The Scene Scripts tab shows where it is.

- A take is an alternative version with its own copy to work in. `main` stays as it is until you
  press **Use this take** on the Recordings tab.
- Builds of the app from before 0.1.0 kept scenes in `~/art98-scenes` or in a repository you named. The
  first time the backend starts, those are imported once as takes (the main version as
  `imported-<folder>`) and the old folders are left alone. The old settings **Scenes folder** and
  **Use an existing repository** are ignored.
- **Sync with a git remote** (Settings, Advanced) names the remote the **Push** button sends
  versions to. The app never saves into a repository of your own.

## The status strip

The strip under the title bar shows one small panel per item. Each has a coloured dot and words.
Point at a panel for more detail.

| Colour | Meaning |
| --- | --- |
| Green | Working |
| Amber | Busy or waiting, for example a render is running |
| Red | Broken, and it blocks something you started |
| Grey | Off or not used |

Items: VM (running, rendering, stopped, unknown), Renders (local VM or a render server), Live
(VNC or screenshots), and "Token missing" or "Render off" when they block something. A red or
missing item has a small **?** that opens the matching part of "If something is wrong" below.

## The first chat

1. On the Artware98 page press **Open chat with the Scene director**. A new chat with the director
   opens, with an empty message box.
2. Type "What do you see on the desktop?" and send it. The director looks at the desktop and
   describes it.
3. Ask for something small, for example "Open Notepad and type hello". Watch the live view.
4. Ask it to save that as a scene. The first save makes the scenes folder.
5. Press **Render** on the Scene Scripts tab. Rendering runs the script as Python on this PC, so you must
   turn on **Allow renders on this PC** in Settings and trust the exact script first. To render on
   another machine, see [render-server.md](render-server.md).

## If something is wrong

Find the words in the status strip.

### VM unknown

The app asked art98 for the VM state and got no answer.

- Is the VM running? Start it yourself: `uv run art98 vm start`.
- Is **art98 checkout** right? Press **Check The VM and art98** in Settings.
- Is the token right? See [The VM token](#the-vm-token).

### Token missing

No VM token is set, so nothing can reach the VM. Copy the token from `work/vm.token` in the art98
checkout into **Settings, VM token** and Save. See [The VM token](#the-vm-token).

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

More: the full error code list is in the README under "Troubleshooting".
