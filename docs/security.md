# Security notes

Assets: your machine (a render runs Python on it), the VM token, the Windows product key and
art98's `work/` folder. Actors: you; the `art98-director` agent (it has no shell); any other Crew
agent that has a shell or file tools; other local processes and users; an agent that was talked
into something by text it read.

## The token

The token comes only from the `vm_token` setting or from your own `[vm] token_file`. The setting
is kept in `secrets.json` in the app's data folder (a folder Crew makes private to you, mode
0700; the file is mode 0600), apart from `config.json`. Crew 0.14.0 gives an app no vault, so this
file is the best place the app has: another program running as you can still read it. The safer
choice is the one art98 already has: set `[vm] token_file` to a file outside art98's `work/`
folder and leave `vm_token` empty. A token typed on a command line lands in your shell history,
so the app has no command for it: the Settings tab sets it. A plain copy that an earlier version
or `kirocrew app config ... set vm_token` left in `config.json` is moved to `secrets.json` when the
backend starts.

The app never returns the token in a tool result, never writes it to a log line, an error, a
history entry or a file in the repository, and masks it out of every message that leaves the
server, on error paths too. The settings view shows `{"set": true}` and nothing else. The model
can still ask Crew's own file tools to read `secrets.json`, if the agent has them; the director
has none.

The render server's headers (`render_server_headers`) are treated the same way: in `secrets.json`,
write-only, listed by name and never by value, and masked out of every result, log line, history
entry and error. The headers are sent to the one host in `render_server_url` and nowhere else: a
redirect is never followed, and an `http://` address is refused unless it is localhost.

## What a render is

With `render_target` set to `server`, nothing runs on this PC: the scene file goes to the render
server as text, and an MP4 comes back. `allow_render` is not asked for. The server runs the
scene as Python on its own machine, so choose a server you trust with your scenes. Your approval of
the exact script, the clean tree and the commit key apply as below, and a scene that imports other
files is refused because the server takes one file.

With `render_target` set to `local`, a render runs the scene as Python on this PC, as you. It is
not a sandbox. It starts only after
all of these:

1. `allow_render` is on. It is off by default and answers `disabled` while off.
2. The scene is saved: it renders from the app's own copy of the scenes, where nobody else
   writes. Leftover edits from a crash in `scenes/`, `states/` or `assets/` are reset first, so a
   render always points at a commit.
3. You approved the exact text, or `render_approval` is `off`. The approval is a sha256 over the
   scene file and every module in `scenes/` that it imports. Editing any of them asks again.
4. It has its turn in the VM queue.

It then runs as a child process with a scrubbed environment (`PATH`, `HOME`, `LANG`, `LC_ALL`,
`TZ`, `TMPDIR`, `XDG_RUNTIME_DIR`, `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE` and the token as
`ART98_TOKEN`; nothing else, so Crew's API keys are not visible to it) in its own process group.
The whole group is killed at `render_timeout_s`.

## What the approval does and does not cover

It covers the text of the scene and the modules it imports from `scenes/`. It does not cover data
files a scene reads (state JSON, pictures) or anything the script computes. The check and the run
are not one atomic step: a process that can write the scenes folder between the check and the child's
import could swap the script. Such a process can already run code as you. Nobody but the app writes in those folders, which narrows the window. A render also needs the scene to stay at one path, because art98 writes its
section captures beside the scene file.

The approval click is the Render button on the Artware98 page. It records the digest of that exact
script and its imports, then renders. A chat render of the same content then works; an edit asks
again. With `render_approval` set to `off` any script an agent saves can be rendered without you
seeing it. Turn it back to `owner` when you are not watching.

## What each protection stops

| Control | What it stops | What it does not |
| --- | --- | --- |
| `allow_render` off | Any agent running scene code | Anything once you turn it on |
| Approval by digest | An agent running a script you have not seen | A process that writes the scenes folder between check and run; data files a scene reads |
| Scrubbed child environment, own process group | A scene reading Crew's API keys from the environment; a hung render outliving the timeout | A scene reading files you can read, or the token it is given |
| `allow_win32` off | The director reaching further than clicks and keys | |
| The director has no shell or file tool | Reading `config.json` (the token) or `work/`; running art98 around the gates | Any other agent you run with a shell: it can run `art98` itself and read `work/`, so the app's gates do not bind it |
| Bare-name media paths | Reading or writing outside the media folders | |
| No `work/` access, no container engine | The app reading the image or the key | art98's own status call runs `docker compose ps` |
| Scenes are saved before they run | A render of unsaved text; a video with no commit | A process that edits the scenes folder in the short gap before the child starts |
| The git allowlist and hardened runner | Any caller of the app resetting, force-pushing or rewriting history; hooks, fsmonitor and external diff programs in the repository's own config running in the app's git calls | A bot's or agent's own shell running such a command |
| One repository, in the app's data folder | The app committing into a code project the chat happens to be in, or into a repository of yours | |
| Push only by your click on the page | A tool, job or bot sending your work to a remote | Anyone who can click as you |
| Signed principal on the backend | An agent, or a `?token=` link, starting a render, approving a script, changing settings, reverting or using the git buttons | A local process that can read the app's proxy secret |
| The VNC reader sends no input and connects to loopback only | The live view changing what the VM does, or being pointed at another machine | |

## Git rules

All git runs through one module. It allows `init`, `add`, `commit` (with explicit paths),
`status`, `diff`, `log`, `show`, `rev-parse`, `for-each-ref`, `ls-files`, `check-ignore`, a few
reads of `config`, `worktree` (`list`, `prune`, `add` for a take, and `remove --force` for a take you
discard), `branch -D` for a discarded take only, `merge` (`--ff-only`, `--no-edit`, `--abort`),
`revert --no-edit`, `restore` and `clean` for the scene folders only (the reset of a crash's
leftovers), `fetch` from a local folder into a take (the one-time import), `remote add origin`
and one form of `push`. There is no `switch` and no `checkout`: the main checkout stays on `main`. It refuses everything else,
before any process starts, and any `--force`, `-f` or `+` refspec. Every call turns hooks and
fsmonitor off, has a time limit and an output cap, and runs with a scrubbed environment (no
`GIT_DIR`). It refuses a repository whose own config declares a filter, a hook path, an
fsmonitor, an ssh command, a diff program or an include.

## Scope rules

The app never starts, stops or prepares the VM, never runs `docker`, and never opens `work/`.
It imports art98 from your checkout in one module and never copies it. It never touches a
repository it did not create. The earlier repositories you named are only read, once, to import
them; they are not changed. It never deletes recordings, scenes, history or commits. It removes a
take only when you press Discard take, and resets only the leftovers of a crash. Use, discard,
revert and push are your own actions.

## The Artware98 page's backend

The page talks to a small server that Crew starts. It listens on 127.0.0.1 only. Crew's gateway
signs every request it forwards (an HMAC over the time, method, target and body, valid for 60 s),
and the backend refuses anything unsigned except its health check. With no secret in its
environment it refuses everything.

The gateway also signs who is calling: the `owner-session` principal is you, in your own Crew
session. The other kinds are `agent-tool`, `app-token` (a link with `?token=`) and `none`. Each
claim is bound to the request, valid for 60 s and accepted once.

Owner-only routes, which answer 403 `owner_only` to anyone else and change nothing: Render,
Approve, Revert, Revert this commit, Use this take, Discard take, Push, saving Settings and
saving the prompts. Everything else is read-only and needs only a valid signature.

Every route is under `/api` (Crew's proxy sends `/apps/art98/api/<path>` as `/api/<path>`); an
address that no route answers is a 404 with code `no_route`. Settings checks and the restart are
owner-only. Revert and Push start jobs, which the page polls at `GET /jobs/<id>`.

The backend never opens a path it is given: media files are named by a bare name or a
`<12 hex digits>/<file>` reference, a project is an id from the registry, and a revision is a
commit of 7 to 40 hex digits or a take that exists. A request body is at most 1 MiB. The
log has a line for every answer that is not 200, 204, 206 or 304 and for one in 50 answers of a
polling route, with no query string, and masks every secret. The token is never in a
response: Settings shows `{"set": true}`.

## The Studio bot's workers

The Studio bot is a Crew Bot, not part of the app, so Crew's rules for bots apply to it. What its
workers can and cannot do:

- **They have Crew's default worker tools** (a shell, file tools), as every Bot's worker does. The
  app cannot remove them. The control is Crew's approval card: the bot is imported in Normal mode,
  and the README tells you to leave it there. In Trust mode a worker's shell is unchecked.
- **The app's tools in a worker are the `art98:desk` server**, added by you with **Add abilities**.
  The reads, `art98_save_scene`, `art98_new_take`, `art98_render`, `art98_takes` and
  `art98_combine` need no card; the drive tools (click, type, key, open, revert, win32) raise one.
- **A render still needs your gates.** `allow_render`, and your approval of the
  exact script (the Approve button in a take's heading on the Recordings tab) unless `render_approval` is `off`.
- **Never push, never use or discard a take.** No tool pushes. Using a take is the owner-only
  `POST /git/use-take` and discarding one `POST /git/discard-take`, which a worker (an `agent-tool` principal) cannot call. A worker's own
  shell could run git, but Crew's card stands in front of it, and the app's allowlist does not
  apply to it.
- **Checkouts.** Crew creates and removes the bot's checkout. The app only works in a
  checkout of its own scenes repository, and refuses to copy a GIF into
  any other repository (`foreign_repo`).
- **The bot file.** It carries no tool grant, no MCP server, no script cron and no credential, and
  its crons arrive paused. Crew's own import card shows all of it before you confirm.

## The Request desk

The Request desk is a Crew Bot that people other than you can talk to. What its fixed templates
protect, and what they do not:

- **What they protect.** The code that runs on the VM for a request. The `requests` server has four
  tools: the templates, the request, its status and a help text. None writes or runs a scene,
  drives the desktop, reads a file or pushes. A request fills one of four app-owned files in
  `templates/`. Every field is checked (printable ASCII only, a length limit, a fixed choice, no
  control character, no extra or missing field) and written with `json.dumps` to `fields.json`
  beside a private copy of the template, which reads it as JSON. The copy is byte-identical to the
  template: the text is never formatted into code, never evaluated and never used as a path. A test
  reads each template with `ast` and fails on any import but `art98.anim`, `json` and `pathlib`,
  and on `eval`, `exec`, `compile`, `__import__`, `open`, `getattr` with a name, `os` or
  `subprocess`. With a render server the one file is sent with the fields as a string literal that
  `json.dumps` escaped, and a test shows it is still only that one literal.
- **What is bounded.** One queue ordered by priority (your renders, then requests), at most
  `request_queue_max` waiting, one request per requester at a time, and hourly caps by requester
  and in all (`queue_full`, `requester_busy`, `rate_limited`). A render stops at
  `request_timeout_s` with its child processes, a GIF over 8 MB is not handed back, and the scratch
  folder is removed after a success, a failure and a timeout. A request needs `allow_requests`, and
  `allow_render` alone does not turn it on. It needs no approval of a script, because no agent
  writes one.
- **What they do not protect.** The bot's own worker has Crew's default worker tools (a shell, file
  tools), as every Bot's worker does. The app cannot remove them, and the templates do nothing about
  them. The control is Crew's approval card: import the bot in Normal mode, leave it there, and keep
  **Workers at once** at 1. The bot's rules tell it to refuse code and shell commands, but a rule
  is text the model follows, not a barrier.
- **Share Slack access.** People you add under Settings, Messaging Channels, Slack, **Share Slack
  access** use the bot as you: Crew runs what they say with your permissions. A shared crew is the
  same: teammates act with your access and see one VM. Add only people you would trust with the
  computer. Discord's `!bot` is owner-only and Telegram has no bot routing, so neither reaches the
  desk.
- **What is kept.** History keeps the requester's name, the template, a sha256 of the fields and no
  commit. The text of a request is not in history or in a log line; it is only in `fields.json`
  while the render runs, and the scratch folder goes afterwards.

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

## What it will not do

- Start, stop or prepare the VM. It never runs `art98 up`, `art98 setup`, `art98 vm start` or
  `art98 vm stop`, never runs `docker`, and never opens art98's `work/` folder.
- Copy or vendor art98. It imports your checkout.
- Run a scene on your PC unless `allow_render` is on, the scene is saved, and you approved it
  (or set `render_approval` to `off`).
- Rebase, force-push or rewrite history in the scenes, delete anything in them except the leftovers
  of a crash and a take you discard, or touch a repository it did not make. It never resets,
  rebases, force-pushes or rewrites history of a version you keep.
- Push, unless you press Push on the page and confirm. No tool, job or bot pushes.
- Hand out the token or product key, in a result, a log line or an error.
- Make audio, or reach a network from the guest.
