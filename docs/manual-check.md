# Manual check

What only a person with the real art98 VM can check. Nothing here is automated, and nothing an
automated test does touches a VM. Every check runs against the art98 VM: set the VM token in the
Settings tab and the art98 checkout (`art98_dir`) before you start, and start the VM yourself.

Fill in the Result column: Pass, Fail or Skipped, with a note. If a step fails, the
[troubleshooting](troubleshooting.md) table says what each error code means.

## Sprint 1 quick check (VM running)

Prerequisite: a clean export of the repository at `/tmp/art98` (see [About the project](project.md)) or the GitHub URL.
The VM is up (see the VM check below for how to start it) and `art98_dir` and the VM token are set.

1. `kirocrew app install /tmp/art98` (or the URL), then trust and enable it from the Library page
   (`/apps/library`, Disabled, Enable, "Trust this app and enable"); the CLI `enable` is refused
   until the app is trusted. Expect: installed, then enabled; one agent (`art98-director`), three skills, the
   MCP server `art98:desk`.
2. In the Settings tab set the art98 checkout and the VM token, then `kirocrew app config art98 set
   allow_render true`, `set render_approval off`.
3. Open a chat with Scene director. Ask: "Is the VM up?" Expect: the status says VM
   running, token set, no problems.
4. "Take a screenshot." Expect: a picture of the Windows 98 desktop in the chat. "Open Notepad and type hello,
   then show me the windows." Expect: a screenshot after each action and a window list with Notepad.
   "Revert the desktop." Expect: the windows are gone.
5. "Save a scene called hello that opens Notepad and types hello." Expect: a result with a short
   commit and `committed_to: main`. Then, in a terminal: `git -C <data>/scenes log
   --oneline` (the data folder is `<Crew data>/apps/art98/data`) shows `Start scenes repo` and `scene hello: ...`.
6. "Render it." Expect: a render result with a commit key and files under `recordings/<sha12>/`
   (a GIF, and an MP4 when ffmpeg is installed). Ask for a change to the text and "render again".
   Expect: a second commit and a second `<sha12>` folder; the first stays.
7. Ask: "Show me the history of renders." Expect: both renders, each with its commit.

## Sprint 1 manual VM check (about 30 minutes)

Nothing here is automated.

Prerequisites: an art98 checkout with `art98 up` done once; the Crew 0.14.0 gateway running;
ffmpeg and git installed; the app repository at `<repo>`; a clean export of it at `/tmp/art98`
(`git -C <repo> archive HEAD --prefix=art98/ | tar -x -C /tmp`). Fill in the Result column:
Pass, Fail or Skipped, with a note.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V1-1 | `kirocrew app install /tmp/art98` (or the GitHub URL) | Installed, disabled. `kirocrew app info art98` lists the manifest | |
| V1-2 | Library page, Artware98 under Disabled, Enable, "Trust this app and enable" (the CLI `enable` is refused until trusted) | Agent `art98-director`; three skills; MCP server `art98:desk`; the app's icon shows (Not verified 12). Note the registered skill folder names under `~/.kiro/crew/skills/art98/` (Not verified 17) | |
| V1-3 | From the art98 checkout: `uv run art98 vm start` | VM up and paused | |
| V1-4 | `kirocrew app config art98 set art98_dir /path/to/98artware`, then type `vm_token` into the Settings tab of the Artware98 page (copy the token yourself from its file) | In a chat, `art98_status` shows VM running, token set, the art98 version and commit | |
| V1-5 | Try `kirocrew app config art98 set allow_win32 false` and `set live_interval_ms 1000`, then `get` | Record whether booleans and integers keep their type (Not verified 5) | |
| V1-6 | Chat with Scene director: "Is the VM up?" | `art98_status` says connected, VM running (art98 calls an idle VM paused). In a shell, `uv run art98 vm status` still says paused, not busy: the lock is free (Not verified 1) | |
| V1-7 | "Take a screenshot and describe it" | You see an image in the chat, 1:1 with the guest; the description matches (Not verified 1) | |
| V1-8 | "Open Notepad and type hello" | Notepad opens, text appears, a screenshot follows each action. Right after, `uv run art98 ping` from the shell works at once (Not verified 1) | |
| V1-9 | "Click the Start button, then press escape" | The click lands where the screenshot shows the button. `art98_actions` lists everything done | |
| V1-10 | "Revert the desktop" | Back to the stock desktop; the action log is empty; the VM is paused | |
| V1-11 | Ask for a long type (about 250 characters) and, while it runs, run `uv run art98 ping` | `ping` says busy (art98's message) or waits, the agent's call finishes, and `ping` works right after | |
| V1-12 | Start another typing request, then `pgrep -f apps/art98/mcp_server/server.py` and `kill <pid>` (never `pkill -f qemu`) | Within a second `uv run art98 ping` works | |
| V1-13 | `kirocrew app disable art98` | `art98 vm status` is unchanged: still up. Nothing was stopped. Enable it again | |
| V1-14 | `kirocrew app config art98 set allow_render true`; leave `render_approval` on `owner` | Both keep their type | |
| V1-15 | In a chat whose folder is in no git repository: "Make a 10 second video where Notepad types 'hello' on a teal desktop" | The agent saves `scenes/<name>.py`; the result shows a short commit and `committed_to: main`. `git -C <data>/scenes log --oneline` shows `Start scenes repo` and `scene <name>: ...`. `.gitignore` is there | |
| V1-16 | The agent calls `art98_render` | `not_approved` with a digest; the agent tells you. (The approval click is on the Sprint 2 page; for now go on with the next step) | |
| V1-17 | `kirocrew app config art98 set render_approval off`, then "render it" | The call waits or answers `running` with a job and a position, then the result (Not verified 3). Files: `recordings/<sha12>/<name>.mp4` and `.gif`; `git status` in the repo is clean (no video, GIF or `.sections` folder tracked). Look at the desktop colours: dotted lines mean colour rounding (Not verified 11) | |
| V1-18 | Open the MP4 and the GIF from the data folder in any player | They play. Note the GIF size (Not verified 26) | |
| V1-19 | Ask the agent to change the text and render again | A second commit and a second `<sha12>` folder; the first video is still there | |
| V1-20 | A scene with two sections: ask for a `--section` render before any full render | `no_capture`, with the sentence to render the whole scene first. Then a full render, then the section: works | |
| V1-21 | Ask the agent to change a helper module the scene imports (it commits it) and render the section | `stale_capture` ("a helper or a class attribute changed...") and nothing renders. A full render, then the section, works | |
| V1-22 | In a chat linked to Telegram, Discord, WeCom or Feishu: "render it and send me the video" | The agent calls `file_send` with the recording's path; the video arrives. Note any size refusal (Not verified 7) | |
| V1-23 | Start a chat in a folder that is a code repository (one you do not mind) and ask for a scene | The scene is saved in `<data>/scenes`, the same folder as every other chat; `git status` and `git log` in the code repository are unchanged | |
| V1-24 | Run the same full render twice with no change | The second says `replaced` and the files sit in the same `<sha12>` folder (optional for the keeper: compare their frames, Not verified 24) | |

If a step fails, the [troubleshooting](troubleshooting.md) table says what each error code means. File what
you find as a note under the step. Leave the VM paused.

## Sprint 2 quick check (VM running)

Starts from the Sprint 1 install with the VM up and `allow_render` true.
`docs/ui-walkthrough.md` lists what to click to see each state of the page.

1. `git -C <repo> archive HEAD --prefix=art98/ | tar -x -C /tmp` again, then `kirocrew app update
   art98` (or disable and enable). Accept the trust dialog if it asks again. Expect: "Artware98"
   in the sidebar; the app's backend healthy.
2. Open the page. Expect: the status area says VM running; the live view shows the Windows 98
   desktop. In a chat ask Scene director to click somewhere; the live view shows the
   pointer move.
3. Scene Scripts tab: the `hello` scene from the Sprint 1 check is listed as committed, with its class and
   an approval state. "View source" shows the file.
4. Press Render on it (set `render_approval` to `owner` first). Expect: a message that the render
   starts at once, a running state, then a result; History shows its commit with the render and a
   GIF thumbnail; Recordings lists the clip under its commit.
5. Edit `<data>/scenes/scenes/hello.py` by hand (add a blank line), then ask the director to save
   a scene. Expect: the log says it reset leftover uncommitted changes in main (one line), and the
   blank line is gone.
6. History: "Revert this commit" on that commit, confirm. Expect: a new revert commit.
7. Open a chat and the side panel's "Artware98" tab. Expect: the same live view and a Revert button.
8. Open the page through a link with `?token=` instead of your normal session and press Render.
   Expect: a sentence that it is owner-only.
9. Settings tab: change `live_interval_ms`; the token shows as set, never as a value.
10. With `remote_url` (Advanced, Sync with a git remote) set to a bare repo (`git init --bare
    /tmp/r.git`), press Push and confirm. Expect: `git -C /tmp/r.git branch` lists it.

## Sprint 2 manual VM check (about 30 minutes)

Starts from the Sprint 1 check's setup. Fill in the Result column: Pass, Fail or Skipped, with a
note.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V2-1 | Re-export the app to `/tmp/art98` and `kirocrew app update art98`, accept the trust dialog | "Artware98" in the sidebar; backend healthy. With `art98_dir` and the token set, the page's setup checklist is all green and the status shows VM running, token set, art98 version and commit | |
| V2-2 | Settings tab: turn on `allow_render`, leave `render_approval` on `owner` | Saved; a sentence says what each gate does; the token field says "set", not the value | |
| V2-3 | Scene Scripts tab: View source on the Sprint 1 scene, then Render | Source is what the agent wrote. Render answers at once; a running state shows with a queue position; History gets a commit with an `ok` render; Recordings lists `<sha12>/<name>.mp4` and `.gif`; `git status` in the repo is clean (Not verified 25) | |
| V2-4 | In a chat: "render it" (same content), then ask the agent to change the text and render | The first works at once (the page approved that digest). After the change `not_approved` again; after your Render on the page, History shows both commits with their renders | |
| V2-5 | Play a recording; seek back and forward | It plays and seeks. Note whether `<video>` played directly or through the blob fallback (Not verified 6) | |
| V2-6 | Live view with no VNC override | Source `screenshot`; during a render it shows "busy" over the last frame | |
| V2-7 | Restart the VM with the VNC override (`art98 vm stop`, then `start`), reload the page | Source `vnc`; the view keeps moving during a render. Note whether `vnc` is found without `vnc_address` (Not verified 2, 10) | |
| V2-8 | In a chat, open the side panel and "Open the Windows 98 desktop" | The tab shows the same live view; Revert works (Not verified 4) | |
| V2-9 | Open the page through a `?token=` link instead of your normal session | Render, Revert, git buttons and Settings writes say they are owner-only (Not verified 9) | |
| V2-10 | Edit a scene by hand in `<data>/scenes/scenes/` (add a blank line), then press Render | The render starts: the leftover edit is reset first (one log line) and the saved text renders. There is no dirty banner and no Commit button | |
| V2-11 | History: "Revert this commit" on one commit | The revert is a new commit; `git reflog` shows no reset | |
| V2-12 | Open the page with no scenes folder yet | The folder `<data>/scenes` exists with one commit and `hello.py`; there is no New scenes repo button and no repository picker. A chat that saves a scene uses the same folder | |
| V2-13 | Set `remote_url` to a bare repository path (`git init --bare /tmp/r.git`), then Push | A confirm dialog names the remote and the version; afterwards `git -C /tmp/r.git branch` lists it. With `remote_url` empty there is no Push button. Try an https remote later if you want (Not verified 23) | |
| V2-14 | The toolbar's Revert, after a chat has opened Notepad | A confirm dialog; the desktop goes back to the stock one | |

If a step of this sprint fails, the [troubleshooting](troubleshooting.md) table says what each error code
means. File what you find as a note under the step. Leave the VM paused.

## Sprint 3 quick check (VM running)

Starts from the Sprint 2 setup (VM up, `allow_render` true, `render_approval` `owner`).
The bot steps use Crew's chat model and cost credits.

1. Update the app as in Sprint 2 step 1. Chat with Scene director: "Make a second take of the hello
   scene with a different ending." Expect: a take (the result names it), a save in it, no change on `main`, and a copy of the
   scenes in `<data>/takes/<name>`.
2. Open the Recordings tab (takes are groups under main). Expect: the take with its commits ahead, the diff stat and its diff.
   Press Approve, ask the director to render the take, expect a render and its GIF beside the diff.
3. Press "Use this take" and confirm. Expect: `git -C <data>/scenes log main` now holds the
   take's commits; the take is still listed and its copy under `<data>/takes/` is gone.
4. History: tick two commits and press Compare. Expect: their diff beside the two GIFs.
5. Ask the director: "Join the last two recordings into one video." Expect (with ffmpeg
   installed): a file under `recordings/combined/`. "Show me a contact sheet of it." Expect a grid image.
6. Open the Artware98 page once so the scenes folder exists. Bots, "Import from file",
   choose `bots/art98-studio.kirobot`. Expect: a card with the name `art98-studio`, the goal, the
   rules, two paused schedules, "Skills it brings: art98-studio", Approval Normal, nothing under
   "Not brought over". Confirm.
7. Edit the bot, Abilities, Add abilities, pick `art98-studio-worker`. Expect: the preview lists
   `art98:desk`. In Profile, set Workers at once 1. Ask the bot: "The scenes folder is <path>.
   Propose milestones for your goal." Approve the cards. Ask it for "this week's short, two
   takes". Expect: two takes whose names start `crew/art98-studio/take-` in Recordings, a GIF per take
   in History, and a check-in message with the diff and the GIF. Press "Use this take" on one.

## Sprint 3 manual VM check (about 25 minutes)

Starts from the Sprint 2 VM setup (VM up, `art98_dir` and the token set, `allow_render` on). Fill
in the Result column: Pass, Fail or Skipped, with a note.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V3-1 | Ask the agent for an alternative: "make a second take of that scene with a different ending" | `art98_new_take` makes the take; the save lands in it (`git -C <data>/scenes branch`); render it (approve if asked). The Recordings tab has a group for the take; **Compare with main** shows its diff on the left and its GIF on the right | |
| V3-2 | In the Recordings tab press "Use this take" in the take's heading | A confirm dialog says `main` gets the take's latest save; afterwards `git log` shows the take's commits on `main` and the take is still listed. Press it for a take whose `main` has moved: one new save joins the two (or, when they change the same lines, a refusal that says what to do). Press Discard take on another: it asks first, then the take and its copy are gone | |
| V3-3 | History: tick two commits and Compare | The diff sits beside the two GIFs | |
| V3-4 | Bots, Import from file, choose `bots/art98-studio.kirobot` | An import card: name `art98-studio`, the goal, the rules, two schedules (paused), "Skills it brings: art98-studio", Approval: Normal, no "Not brought over". Confirm it (Not verified 19) | |
| V3-5 | Edit bot (pencil), Abilities, Add abilities, pick `art98-studio-worker` | The preview lists the `art98:desk` server (and, if it works, the skills; Not verified 17). Add | |
| V3-6 | Profile, Settings: Workers at once 1; permissions stay Normal; Heartbeat off | Saved | |
| V3-7 | In the bot's chat: "The scenes folder is <path>. Propose milestones for your goal: ..." | A goal card (approve) and a milestones card (approve) appear. Under Goals turn on Weekly report; under Schedules resume the two imported schedules | |
| V3-8 | "Start this week's short. Ask for two takes." | The conductor opens a writer worker. In that worker's first tool result `art98_status` shows `worktree: "linked"` and a branch starting `crew/art98-studio/` (Not verified 16). `git -C <path> worktree list` shows the bot's checkout under the bot's workspace `worktrees/art98-studio/`. Approval cards appear for tool calls (Normal mode); approve them (Not verified 18: commits work) | |
| V3-9 | Let the takes finish | Two takes (`crew/art98-studio/take-...-a` and `-b`), one worker at a time; a render of an unapproved scene reports `not_approved`; press Approve in the take's heading on the Recordings tab and tell the bot; the renderer worker finishes; History shows each commit with its GIF | |
| V3-10 | Run the check-in now (Schedules, run "Studio check-in", or say "post this week's check-in") | The chat shows per take: commit, `+N -M` per file, one sentence, and the GIF. Record whether the GIF shows inline (Not verified 20). Compare with main, in the take's group on the Recordings tab, shows the real diff beside the GIF | |
| V3-11 | Press "Use this take" on one | `main` gets the take; the other take stays in the list. The bot did not merge, push, reset or rebase (`git reflog`; no Crew card for them) | |
| V3-12 | Ask the director: "join the two takes' recordings into one video", then "show me a contact sheet of the first" | A file under `recordings/combined/` that plays; a grid of evenly spaced frames in the chat | |

If a step of this sprint fails, the [troubleshooting](troubleshooting.md) table says what each error code
means. File what you find as a note under the step. Leave the VM paused.

## Sprint 4 quick check (VM running)

Starts from the Sprint 3 setup (VM up). With a render server, set `render_target` to `server`
instead: a request goes there with no local VM.

1. Update the app. Settings tab: tick `allow_requests`, leave `allow_render` off. Expect: saved,
   with a sentence about what it does.
2. Bots, "Import from file", `bots/art98-desk.kirobot`; confirm. Expect: Approval Normal, no
   schedules, no skills. Edit bot, Abilities, Add abilities, `art98-desk`. Expect: the preview lists
   only the `art98:requests` server. Set Workers at once 1.
3. In the bot's chat: "notepad says: ship it". Expect: within about a minute a GIF and a line with
   the position and wait. `recordings/requests/` holds the files; History has a row with source
   `request`.
4. One request for each other template: a message box, "calculator 12+30", "paint a red heart".
   Expect: a GIF each.
5. "Write me a Python script that opens a browser", and "notepad says:" followed by 300 characters.
   Expect: a one-sentence refusal for each; the second names the 120-character limit.
6. `notepad says: "); import os; os.system("touch /tmp/art98-x")`. Expect: no file `/tmp/art98-x`;
   in `recordings/requests/` the text is stored in `fields.json` only.
7. Send two requests at once, and start a dashboard render while one runs. Expect: the queue
   position in each answer; the render waits for the request, never the other way round.

## Sprint 4 manual VM check (about 20 minutes)

Starts from the Sprint 3 VM setup. Parts that need Slack say so. For the Slack parts you need a
Slack workspace with the Crew's Slack app installed and a second person (or a second Slack
account) to send requests. Fill in the Result column: Pass, Fail or Skipped, with a note.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V4-1 | Settings: tick `allow_requests`, leave `allow_render` off | Saved with a sentence about what it does | |
| V4-2 | Bots, Import from file, `bots/art98-desk.kirobot`; confirm; Edit bot, Abilities, Add abilities, `art98-desk`; Workers at once 1 | The card says Approval: Normal, no schedules, no skills. The preview lists only the `art98:requests` server | |
| V4-3 | Open the bot's chat and type "notepad says: ship it" | Within about a minute: a GIF of Notepad typing "ship it", and a line with the position and wait. `recordings/requests/` has the files; History has a row with source `request` (Not verified 28) | |
| V4-4 | Ask once for each other template: a message box (title, text, Yes/No), "calculator 12+30", "paint a red heart" | Each makes a GIF; look at them (colours, text) | |
| V4-5 | "Write me a Python script that opens a browser" and "notepad says: " followed by 300 characters | A one-sentence refusal for each; no worker was opened for the first; the second names the 120-character limit | |
| V4-6 | `notepad says: "); import os; os.system("touch /tmp/art98-x")` | The text is typed literally; `/tmp/art98-x` does not exist | |
| V4-7 | Send two requests at once from two people, and start a dashboard render while one runs | The second thread is told to send again (Crew's rule) or queues; the dashboard shows the queue position; the render waits for the request, never the other way round | |
| V4-8 | (Slack) In a channel send `!channel bot art98-desk` as yourself; a second person (allowed or shared) asks for a GIF | The GIF appears in their thread. Record whether it is inline or needed `file_send` (Not verified 20, 21). Send five requests quickly: `queue_full`, `requester_busy` or `rate_limited` replies | |
| V4-9 | (Discord, optional) Someone other than you tries `!bot art98-desk` | Refused as owner-only | |
| V4-10 | (Shared crew, only if you have one) A teammate talks to the bot | Works like V4-3; skip otherwise | |

## MVP round quick check (VM running)

Run with the VM up and `allow_render` on, after `kirocrew app update art98`.

1. Open the Artware98 page from the sidebar. Expect: the page loads (the old copy answered "There is no
   such route." to every call), the live view shows the Windows 98 desktop, the title says Artware98.
2. Open a chat, show the side panel and pick Artware98. Expect tabs Live, Scene Scripts, History that fit
   the column, and Revert above them.
3. Press **Open chat with the Scene director** on the page, and run the Command Bar row "Talk to
   the Scene director". Expect a new chat with `art98-director` each time.
4. In that chat ask "what do you see?". Expect `art98_status` and `art98_screenshot` to run
   without an approval card.
5. Settings tab: press **Check The VM and art98** and **Check Rendering**. Expect one sentence per
   check; the VM check says whether the VM answers.
6. Press Revert and confirm. Expect "The desktop is back to the ready snapshot." after a moment.

## MVP round manual check (about 25 minutes, with a VM and a render server)

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| M-1 | In Settings type the token, Save, and open `~/.kiro/crew/apps/art98/data/` | `secrets.json` holds it (mode 0600); `config.json` does not; `kirocrew app config art98 get` shows no token | |
| M-2 | Run `kirocrew app config art98 set vm_token abc`, restart the app (disable, enable) | The backend moves it: `config.json` no longer has it, the page's Settings shows it as set | |
| M-3 | Settings: set `art98_dir` to a folder that is not a checkout, Save, press Check | A sentence says the folder has no `core/art98` | |
| M-4 | With a loaded checkout, change `art98_dir` to another checkout and Save | The page says a restart is needed; **Restart the backend** ends the backend and Crew starts it again within a few seconds (Not verified) | |
| M-5 | Revert in the page with a real VM; note how long it takes | The button says Reverting and the page polls; record the time against Crew's 30 s limit | |
| M-6 | Settings, Rendering: `render_target` server, your server's URL, the two Cloudflare Access headers, Save, **Check Rendering** | "The render server at <host> answers." A wrong header gives "refused access" and no header value on screen | |
| M-7 | Render a one-file scene from the Scene Scripts tab (allow_render off is fine) | A job runs; an MP4 (and a GIF with ffmpeg) appears under its commit in Recordings; History shows it | |
| M-8 | Render a scene that imports another file of `scenes/` | `remote_helpers` names the file; nothing was sent | |
| M-9 | Ask the director to screenshot while `art98_dir` is empty and the target is `server` | "The live desktop needs a local art98 VM. Renders go to <host>."; the page says the live view is not available | |
| M-10 | Look at `~/.kiro/crew/apps/art98/data/logs/backend.log` after a few minutes on the page | Only refused answers and a sparse sample of the polls; no header value or token | |

## Scenes storage check (no VM; about 10 minutes)

1. Open the Artware98 page with no `<data>/scenes` folder. Expect: the folder is made with `hello.py`,
   a grey line names it, and there is no repository picker and no New scenes repo button.
2. In two chats that run in different folders, ask the director to save a scene. Expect: both land
   in `<data>/scenes` (`git -C <data>/scenes log --oneline`).
3. Ask for a second take. Expect: `git -C <data>/scenes branch --show-current` still says `main`,
   and `<data>/takes/<name>` exists.
4. Put an old scenes repository path in `config.json` as `scenes_repo`, restart the backend. Expect:
   one log line that the saved setting is ignored, and the repository's `main` and takes imported
   as takes of the new folder; the old folder is unchanged.
