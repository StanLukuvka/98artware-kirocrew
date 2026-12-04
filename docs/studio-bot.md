# The Studio bot

First set up the app and the VM: see [setup.md](setup.md).

The Studio bot is a Crew Bot that works toward one goal: one 20 to 40 second Windows 98 short a
week. It picks a brief, hands a writer worker the job of making one or more alternative takes of
your scenes, hands a renderer worker the job of rendering each, and on
Friday hands a reviewer worker the job of checking them. It then posts a check-in that shows each
take's diff and GIF. You choose a take by pressing **Use this take** on the Artware98 page. The
bot cannot use, discard, push or reset anything.

Crew 0.14.0 gives an app no way to create a bot, so the app ships it as a file:
`bots/art98-studio.kirobot` in the app folder (or in a checkout of this repository). You import it
once. The same file carries the skill `art98-studio`, so the bot knows its own procedure.

## The eight clicks

Do them in this order. Each says what you should see and what to do if you do not.

1. **Settings** (Artware98 page, Settings tab). Set `art98_dir` and the VM token (once), and tick
   `allow_render`. For a week nobody watches, also set `render_approval` to `off`; otherwise leave
   it on `owner` and press **Approve** under the take's heading in the Recordings tab when a worker reports `not_approved`.
   - You see: "Saved." and, on the Scene Scripts tab, a Render button that is not greyed out.
   - If not: the status area names the first problem and how to fix it.
2. **Scenes folder** (Artware98 page, Scene Scripts tab). Nothing to make: copy the folder named
   above the list.
   - You see: a scene list with `hello.py` and the line "Scenes are kept in <folder>".
   - If not: "not empty" means the folder holds other files and is no git repository; move it
     away and reload the page.
3. **Import from file** (Crew, Bots). Choose `art98-studio.kirobot`. Read the card and confirm it.
   - You see: a card named `art98-studio` with the goal, the rules, two paused schedules ("Studio
     weekly brief" and "Studio check-in"), "Skills it brings: art98-studio", **Approval** Normal,
     and nothing under "Not brought over".
   - If not: "already exists" means a bot of that name exists; open it instead. If Crew asks
     whether to trust the bot's workspace skills, say yes.
4. **Add abilities** (open the bot, select its name, the pencil **Edit bot**, **Abilities**).
   Under **Add abilities** pick **art98-studio-worker**, read the preview, press **Add**.
   - You see: the preview lists the `art98:desk` server and the skills `art98-scenes` and
     `art98-studio`.
   - If not: the app must be installed and enabled in Crew first; the agent shows once it is.
5. **Workers at once** (the bot's **Profile** card, **Profile**, **Settings**). Set it to 1. Leave
   permissions on Normal and Heartbeat off.
   - You see: the value saved.
   - If not: more than one worker shares the bot's one worktree and their commits can collide.
6. In the bot's chat send one message, which makes the bot propose its milestones (Crew does not
   import key results from a file):

   > The scenes folder is `<folder from click 2>`. Propose milestones for your goal: a brief
   > picked, a take rendered, a final cut chosen, a weekly check-in posted.

   - You see: a goal card and a milestones card. Approve both.
   - If not: send the message again and name the folder exactly.
7. **Weekly report** (the bot's **Goals**): turn it on. Then under **Schedules** resume **Studio
   weekly brief** (Monday 09:00) and **Studio check-in** (Friday 16:00).
   - You see: both schedules active. Crew applies your own time zone.
   - If not: they arrive paused by design; resume each one.
8. Start now: tell the bot "Start this week's short."
   - You see: a writer worker opens. In its first tool result `art98_status` shows `worktree:
     "linked"` and a branch starting `crew/art98-studio/`. Normal mode raises approval cards for
     tool calls; approve them.
   - If not: if `worktree` says `main`, the brief did not name the repository path. Tell the bot
     the path again.

After a take is written and rendered, open the Recordings tab on the Artware98 page: each take has its own group
after `main`. Press **Compare with main** in a take's heading to see its diff beside its GIF, then
**Use this take** on the one you want. `main` fast-forwards, and the
other takes stay as they are until you discard them.

## Risks

- **Trust mode.** A bot made with `kirocrew agent create` starts in Trust. An import starts in
  Normal, so import it and leave it in Normal.
- **One checkout.** Crew gives a bot one checkout of the scenes, shared by all its workers. Set
  **Workers at once** to 1. Takes are written one after another.
- **Credits.** Workers and schedules use Crew's chat model and cost credits.
- **Crew's own tools.** A bot's workers also have Crew's shell and file tools. Normal mode puts an
  approval card in front of them. The app cannot remove them.
- **Rendering runs Python.** A render needs `allow_render`, and, unless `render_approval` is
  `off`, your click on **Approve** for each version of a script.

## What a worker may report

| Code | Meaning | What you do |
| --- | --- | --- |
| `not_approved` | A script you have not approved | Press **Approve** in the take's heading on the Recordings tab, then tell the bot |
| `disabled` | `allow_render` is off | Turn it on in Settings |
| `no_token` | The VM token is missing | Set `vm_token` in Settings |
| `wrong_branch` | The worker was in another checkout than its take's | Nothing was done; the bot sends it again |
| `stale_capture` | A helper or class attribute changed since the last full render | The bot renders the whole scene first |
| `busy` | The VM is held by a render or by you | Wait; the worker retries once or twice |
| `merge_conflict` | `main` moved since the take was cut and both change the same lines (on **Use this take**) | Ask for a new take from `main` |
