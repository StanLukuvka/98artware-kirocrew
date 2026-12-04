# Artware98 user stories

What the owner wants Artware98 to do, as stories with checks. They sit beside requirements.md: the
requirements say what the app must do, these say what a person gets done with it. Each story ends
with "Done when", a list someone (or an agent playing the owner) can walk through and tick.

How each check is confirmed:

- **chat**: an agent playing the owner sends `kirocrew chat --agent art98-director -m "..."` (then
  `--continue`) against the art98 VM, and reads the scenes folder with git.
- **page**: on the Artware98 page or side panel in the Crew dashboard, by a person.
- **VM**: needs the real art98 VM (or, for US5, the render server).
- **not built**: specified in tasks.md but not built yet; check after that sprint.

## Setup for a walkthrough

Before the chat checks, with the art98 VM running (start it yourself):

1. Settings: **VM token** entered, **art98 checkout** set, **Allow renders on this PC** on,
   **Render approval** `off`. US11 turns approval back on.
2. Open the Artware98 page. The scenes folder is made by itself, `scenes/` in the app's data
   folder; the Scene Scripts tab names it. Every chat, the page and the bots use that one folder,
   with no button and no setting. Note the path; the git checks read it.
3. The chat runs in Crew's Automatic approval mode, or a person approves the cards for
   `art98_save_scene`, `art98_render`, `art98_new_take` and `art98_combine`, which are
   not auto-approved.

## US1a. The Scene director builds and iterates a multi-step animation (chat)

As the owner, I want the Scene director to develop a multi-step Windows 98 animation and change it
from my feedback, so that I direct the short instead of writing every line.

The brief: "A 30 second short in three steps: the desktop idles, Notepad opens and someone types a
haunted letter, then the screensaver takes over."

Done when:
- [ ] (chat) Given the brief once, the director saves one scene with one section per step. The save
      is a commit on `main` whose message says what it is.
- [ ] (chat) "Render the whole scene" records a render against that commit. A full render comes
      first: a single section can't be rendered until one exists.
- [ ] (chat) "Make the typing slower" changes only the typing section, commits it, and renders only
      that section. The reply says what changed.
- [ ] (chat) "Try a second take where the screensaver is Flying Windows" makes a take
      with its own save and render, and leaves `main` as it was.
- [ ] (chat) `git log --all` in the scenes folder shows each iteration as its own commit, with the
      takes kept apart from `main`.
- [ ] (page) Recordings lists `main` first and then both takes, each with its commits and renders. **Compare with
      main** in a take's heading shows its diff beside its GIF. **Use this take** brings the chosen take into `main`;
      **Discard take** removes one after a confirm.
- [ ] (page) History lists every revision with its render. The video plays (VM for real video).

## US1b. The Studio bot builds and iterates a short on its own (page)

As the owner, I want a Kiro bot to own the weekly short, so that alternative takes are written,
rendered and reviewed by its workers and I only choose.

Done when:
- [ ] (page) The eight clicks in docs/studio-bot.md import the bot and give it the
      art98-studio-worker abilities, with **Workers at once** set to 1.
- [ ] (page) "Start this week's short" opens a writer worker whose `art98_status` shows
      `worktree: "linked"` and a take name starting `crew/art98-studio/`.
- [ ] (page) Its takes land in `crew/art98-studio/take-<name>` takes, never on `main`.
- [ ] (page, VM) The check-in shows each take's diff next to its GIF.
- [ ] (page) I choose with **Use this take** in the take's heading on the Recordings tab. The bot never uses, discards, pushes or
      resets.

## US2. Talk to the Scene director while watching the desktop

As the owner, I want to chat with the Scene director while the live desktop, the scenes and the
history sit next to the chat, so that I can steer it without switching pages.

Done when:
- [ ] (page) **Open chat with the Scene director** on the Artware98 page opens a chat with that agent.
- [ ] (page) In that chat, the side panel's Artware98 tab shows Live, Scene Scripts and History.
- [ ] (chat) "What do you see?" is answered from a screenshot with no approval card, because the
      screenshot is a read-only tool.
- [ ] (page, VM) Clicks, typing and programs opened by the agent show in the live view as they happen.

## US3. Fix one step without starting over

As the owner, I want to change one step of a long scene and re-render only that step, so that
iterating is quick.

Done when:
- [ ] (chat) After a full render, a change to one named step edits only that section, commits, and
      renders that section alone.
- [ ] (chat) After a helper the scene imports is changed, a section render is refused with a plain
      reason (the capture is stale), and a full render fixes it.
- [ ] (chat) The next full render includes the changed step.

## US4. Go back to an earlier version

As the owner, I want to see how a scene changed and return to an earlier version, so that no
experiment is ever lost.

Done when:
- [ ] (page) History lists every saved revision with its message, time and render.
- [ ] (page) On Recordings, **View script** on a render shows that scene's script as it was at the render's
      commit, and **Try a variation** opens a Scene director draft chat naming the commit. A Scene Scripts
      row's **Recordings** link opens Recordings for that scene.
- [ ] (page) **Compare** shows the diff between two revisions. In chat, `art98_diff` gives the same.
- [ ] (page) **Revert this commit** in History makes a new commit that undoes a change. Nothing is
      reset or force-pushed. (The chat tool `art98_revert` resets the VM's desktop, not git.)

## US5. Render on my render server

As the owner, I want renders to run on my 98artware-server (the Oracle host) when there is no VM on
this PC, so that I can work from any machine.

Done when:
- [ ] (page) In Settings I set **Render target** to "render server" and enter the URL and access
      headers. **Check Rendering** says the server answered.
- [ ] (chat, VM) A render of a one-file scene goes to the server, and its MP4 comes back into History
      against the commit.
- [ ] (chat) A scene that imports helper files, or a single-section render, is refused with a sentence
      that says why.
- [ ] (page, VM) With an SSH tunnel and **VNC address** set, the live view shows the server's desktop.
- [ ] (page) The header values never show on the page, in the backend log or in tool output.

## US6. Friends ask for a GIF (not built: Sprint 4)

As the owner, I want friends to ask the Request desk bot (in Slack or a shared crew) for a short GIF,
so that they can play with Artware98 without being able to run code on my PC.

Done when:
- [ ] A friend picks one of the fixed templates and gives only text. No Python they write runs.
- [ ] Their request waits behind my own renders, and they can ask where it is in the queue.
- [ ] The finished GIF is posted back in the same chat.
- [ ] (page) A running request shows in the status strip.

## US7. A haunted desktop every night (not built: Sprint 5)

As the owner, I want one short scene made each night from a prompt list and sent to my phone, so
that Artware98 makes something without me asking.

Done when:
- [ ] (page) I resume the nightly schedule on Crew's Schedule page.
- [ ] (VM) Each night's scene is a saved version in the scenes folder with its render.
- [ ] (VM) The video reaches my linked chat channel.

## US8. Set it up from nothing

As a new user, I want to install Artware98 and be told exactly what is missing, so that I don't have
to read the code to get started.

Done when:
- [ ] (page) Installing from the GitHub URL and trusting the app in Library is all Crew asks for.
- [ ] (page) The page loads with no errors. Anything missing shows once in the status strip, in
      words, with what to do. A wrong VM token gives one status line, not an error in every pane.
- [ ] (page) Each Settings group has a **Check** button that answers in one plain sentence.
- [ ] (page) If the backend stops answering, one banner says so and says what to do.

## US9. Know what the VM is doing

As the owner, I want to see at a glance whether the VM is running, rendering, stopped or unknown,
so that I know whether I can start something.

Done when:
- [ ] (page) The status strip names the VM state in words with a colour: green for running, amber
      for rendering, grey for stopped. Unknown is grey, or red while it blocks a render or revert.
      The tooltip says what to do.
- [ ] (page) A running render, revert or push shows with its elapsed time.
- [ ] (page) When renders go to a server and no local VM is set, there is no VM item.

## US10. Assemble and review

As the owner, I want to put rendered clips together and check them at a glance, so that a short
made of several scenes becomes one video.

Done when:
- [ ] (chat) `art98_contact_sheet` returns one image of frames from a render.
- [ ] (chat) `art98_combine` joins two renders into one video under `recordings/combined/`. This needs
      ffmpeg.
- [ ] (page) The Recordings tab lists the combined video, and History lists each render under its
      commit.

## US11. Stay in control of what runs

As the owner, I want nothing to run scene code or touch Windows internals without my say, so that an
agent or a friend can't do more than I allowed.

Done when:
- [ ] (chat) With **Allow renders on this PC** off, `art98_render` answers `disabled` and names the setting.
- [ ] (chat, page) With **Render approval** `owner`, an agent's render answers `not_approved` with
      the script's digest. After I press **Approve** on the page, the same script renders.
- [ ] (chat) With **Allow Win32 calls** off, `art98_win32` answers `disabled`.
- [ ] (chat) Leftover uncommitted changes under `scenes/`, `states/` or `assets/` of the scenes
      checkout (a crash) do not block a render: the next save or render resets those three folders
      and the log says so in one line. Files elsewhere in the checkout are left alone.
