# Artware98 page: what to click to see each state

For the owner's check. Open **Windows 98** in the Crew sidebar, in your own Crew session. Set up the app first (see [setup.md](setup.md)): set the VM
token in the Settings tab and `art98_dir` to your art98 checkout, and start the VM yourself; some
states need a stopped or busy VM. Nothing here was
run in a browser while the page was written: the page's logic is tested under node with a fake
React, so this list is the first look at the real drawing.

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

## The window

- **Title bar, status strip, toolbar.** The title bar has the name and nothing else. Under it one
  strip is the only place for status: small sunken panels, each a coloured dot and words, with a
  tooltip that says what it means and what to do. Green is working, amber is busy or waiting, red is
  broken and blocking, grey is off or not used. Items: VM, with four states (running, green;
  rendering with the scene name and time, amber; stopped, grey; unknown, grey, or red when it blocks
  a render you started), absent when renders go to a render server and there is no local VM; Renders (local VM, or the render server's host and
  whether the last check passed), Live (VNC, screenshots, not available; grey when not available), then only when they block
  something "Token missing" or "Render off", and a running render, revert or push with its time. A
  failed last render stays red until the next one runs. When the backend does not answer, the strip
  is one red item. The side panel has the same strip, shorter.
- **Toolbar.** Revert, Refresh, the chat button and a small **Help** link (About this page) at the right.
- **Layout.** The window is at most 1400 px wide and centred. From 900 px of window width the live
  view (4:3, no black bars) sits left and the tabs right; below that they stack. Under the live view
  only the first problem, with how to fix it, shows.

## The live view

| To see | Click or do |
| --- | --- |
| The desktop | Open the page with the VM running: the Windows 98 desktop, source `screenshot` or `vnc` in the corner. In a chat, ask the director to open Notepad and the view updates within a second |
| "Waiting for the first frame" | Open the page and look before the first frame arrives |
| The reason over the last frame | No VNC, and a render holds the VM: the last frame stays and a line says the VM is busy |
| The setup checklist | Clear the token (Settings, **Clear vm_token**, Save) with an art98 checkout set: the live view is replaced by a numbered list with a mark, a sentence and a field for the setting. Optional items say so |
| The backend banner | Stop the app's backend, or open the page with an old copy of the app: one red banner says the backend is not answering (or does not know the address) and what to do; the lists say "Waiting for the backend." It goes away by itself when the backend answers |
| No local VM | Set `render_target` to `server` with a URL and an empty `art98_dir`: the live view says "Live view not available: renders go to the render server", Revert is off, the checklist asks only for the server |
| The chat button | **Open chat with the Scene director** starts a new chat with `art98-director`, with an empty message box |
| The side-panel tab | In a chat, open the side panel (Ctrl+\ or Cmd+\) and pick Artware98: tabs Live, Scene Scripts and History in a narrow column, with Revert above |

## Scene Scripts tab

| To see | Click or do |
| --- | --- |
| The list | Scene Scripts tab: name, classes, sections, committed, approval (`approved`, `changed since approval`, `not approved`) |
| A source | **View source**: the scene and every module it imports, with the digest that approval covers. **Close** to leave |
| Its recordings | **Recordings** on a row: the Recordings tab, narrowed to that scene. A line says so, and **Show all recordings** clears it |
| A render | **Render**. A line says it started at once, the buttons are disabled with a running line, then a toast and a line say how it ended |
| The approval text | Hover **Render**: "Render runs this script as Python on this PC", plus "and approves this version of it first" when it is not approved yet |
| A section button | Render a scene that has `section(...)` calls once; then a **Section <name>** button appears |
| Where scenes are kept | A grey line above the list names the folder. There is no repository picker and no New scenes repo button: the app makes the one folder itself |
| Off and refused | Turn `allow_render` off: every Render button is disabled and says why. Open the page through a `?token=` link and press Render: a red line says it is owner-only |

## Recordings tab

Recordings are grouped by take: `main` first, then each take (the heading reads `Take <name>`, for a
Studio bot's too). Under a take, each commit shows its short id, its message and how
long ago it was made, with that commit's renders. **Play** shows a `<video controls>` that seeks, and a
download link, in a "Now playing" section. A `<stem>-NN.mp4` file carries a **clip** mark. If the browser
cannot load the video directly, the page fetches it into memory (up to 64 MB) and plays that.

| To see | Click or do |
| --- | --- |
| The script behind a render | **View script** on a row: a "Script" section under the player with the scene's source as it was at that recording's commit (read through git; nothing is checked out). **Close** leaves it |
| A new take from a render | **Try a variation** on a row: a new chat with the Scene director opens with a draft such as "Make a new take from commit 1a2b3c4 (intro.py): " for you to finish and send. The page runs no git; the director makes the take |

### Takes in Recordings

There is no Takes tab. A take has its own group under Recordings. Ask the director
for a second take of a scene (or let the Studio bot write some), then open Recordings.

| To see | Click or do |
| --- | --- |
| The takes | Each take's heading names the take, its saves ahead and behind `main` and the diff stat (`2 files, +5 -1`). Its commits and their renders are listed under it. A take with no render says "No recordings of this take yet" |
| **Compare with main** | A "Compare main with `<take>`" section: the first 400 lines of what the take added since it left `main`, added lines marked `+`, removed `-`, and the take's newest GIF on the right. A diff over 200 KB says it was cut. **Close** leaves it |
| **Approve** | Records the digest of the take's changed scenes in the take. A line says what was approved. A render of exactly that text is allowed afterwards; one edited line asks again |
| **Use this take** | A confirm dialog says `main` gets the take's latest save (joined in one new save when `main` has moved) and that the take stays in the list. **Cancel** is the first button. A refusal (the two change the same lines) shows the sentence that says what to do |
| **Discard take** | A confirm dialog says the take and its copy are removed and cannot be brought back; recordings already made stay. **Cancel** is the first button |
| Not the owner | Open the page through a `?token=` link: Approve, Use this take and Discard take are disabled and a line says why |

## History tab

| To see | Click or do |
| --- | --- |
| Commits and renders | Newest first, with take labels, each with its renders (time, scene, result, **Watch**, a GIF preview) |
| A failed render | Render a scene that fails: its line says `failed:` and art98's message |
| **Revert this commit** | Press it: a confirm dialog says a new commit undoes it and nothing is deleted. Cancel is the first button |
| **Push** | Shown when `remote_url` is set. A confirm dialog names the remote and the version |

## Compare (History tab)

Each commit has a **Pick** box. Tick two (a third tick drops the oldest) and **Compare** turns on.
It opens a "Compare two commits" section at the top of the History tab, with the diff of the two
commits on the left and the GIF of each on the right. The two ticks stay. **Close** removes the
section.

## Settings tab

Settings are in groups (the VM and art98, Rendering, Request desk), one field
each. The Request desk keeps **Allow requests** in view and folds its four limits into a closed
**Limits** part. A closed **Advanced** part at the bottom holds **Client folder**, which is only needed
when `art98.toml` is not in the art98 checkout, and **Sync with a git remote** (the remote the Push button uses). **GIF quality** (small, medium, large) is in Rendering. A field shows a plain label with its key in small grey text after it (the key is what
`kirocrew app config` uses), one short help sentence and how a change applies. Each kind of field
has its own width, and the form is at most 720 px wide. `vm_token` and `render_server_headers` are
write-only: the field says "set (type to replace)" and never shows a value, and **Clear** removes
one. A text area edits `prompts.txt`. **Save** sends only what
changed. **Check ...** under a group asks the saved settings whether they work (checkout found, VM
running, render server answers) and answers in one sentence per group. When a group has more than
one check (The VM and art98), a collapsed **Details** line under it, and its tooltip, give the
answer of each check. When a setting
needs a restart a yellow note and **Restart the backend** appear. Opened without your own session,
every field is read-only and a line says why.

## Dialogs and keys

Every dialog closes with Escape or its first button. The tabs move with the arrow keys, Home and End.
Every control is a button, field or drop-down you can reach with Tab.

The Settings tab ends with a small grey line: the app version and two links, "Artware98 on GitHub"
and "art98 library".

## Help links

Each Settings group has a small grey "How to set this up" link. A red or missing item in the status
strip has a small **?**, and the problem line under the live view has "How to fix". The empty
Scene Scripts, Recordings and History tabs have one line linking to the right page. **Help** in the
toolbar lists every page of the docs and the app version. All links open in a new tab. The side
panel has only a **Help** link. The pages are [setup.md](setup.md),
[render-server.md](render-server.md), [studio-bot.md](studio-bot.md),
[request-desk.md](request-desk.md) and [security.md](security.md).
