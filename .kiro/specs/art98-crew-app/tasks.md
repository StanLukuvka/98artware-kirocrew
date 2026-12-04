# Tasks: Artware98

This is the round 2 plan, cut into five sprints: first the core, then one sprint per feature
group. Each sprint is one Kiro run. It starts from the end of the previous sprint and ends with
the app installable, `CHECK` and `MANIFEST` green, nothing half done, and a short demo check the
owner can run in Crew. The deadline is Friday 2026-12-04, 2:00 PM Pacific.

Sprint 1 is the smallest app that is worth installing on its own. Sprints 2 to 5 each add one
group of features on top of it, most valuable first.

## Rules for the run

- Work only in this repository. art98 (your art98 checkout, the `art98_dir` setting)
  is read-only: read its docs and `core/art98/` when a task says to, never edit it, never open its
  `examples/` or `work/`, and never run `art98`, `uv run art98`, `docker` or `docker compose`.
- Do not start the Crew gateway, install or enable the app into the owner's Crew, import a bot,
  start a VM, commit to this repository, push, or switch branches in this repository. The owner
  does those, and so does the demo check at the end of each sprint.
- The app's own git code and its tests make commits, branches and worktrees. That is the feature,
  not a commit to this repository. They do it only in temporary repositories under `tmp_path`
  (with `tests/git_env.py`), never in this repository, never in `~/art98-scenes`, and never
  through the network. Do not run git by hand anywhere except read-only in this repository
  (`git status`, `git diff`, `git log`).
- No AI attribution in any file, comment, test fixture or commit message the app writes. Write
  "Kiro" and "Windows 98" as plain text.
- Never put a token, a product key or a path under `work/` in a file, a test or a log line.
- Do not cite `.lad/` paths in any committed file. Name what the thing is ("the Crew docs",
  "the plugin") instead.
- Standard library only in `art98_crew/`. `pytest` and `ruff` are dev tools, run with `uv`.
- Python 3.11 floor in the code (`from __future__ import annotations` at the top of every
  module that has code, and a one-line module docstring that says what the module is for).
- Crew's own modules (`kiro_crew`) may be imported by tests and by `tools/` scripts that run
  under `~/.kiro/crew-venv/bin/python`, read-only (the manifest validator, the agent checker, the
  bot-file reader). Never call a function of theirs that writes, and never start anything.

## How to read this list

- `CHECK` is the check command for every task unless it names a narrower one:

  ```bash
  uv run --no-project --with pytest python -m pytest -q
  ruff check . && ruff format --check .
  ```

  (`ruff` is on PATH on this machine; `uvx ruff` otherwise.)
- `MANIFEST` validates the manifest, the agents, the skills and the bot files with Crew's own
  checkers. It is the stand-in for "the app installs", since no task installs it:

  ```bash
  ~/.kiro/crew-venv/bin/python tools/check_manifest.py
  ```

  It exits 1 and prints each error. S1.2 writes it; S3.5 teaches it the bot files.
- A task id `Sn.m` is task m of Sprint n. `Requires` names the tasks that must be done first.
  `Covers` names the requirement criteria the task meets. `Size`: S under 30 minutes, M under 90, L under 3 hours of Kiro work.
- Test names are sentences (`test_a_click_outside_the_screen_is_refused_with_the_screen_size`).
- Every task that changes Python ends with `CHECK` passing. Every task that changes `app.json`
  also ends with `MANIFEST` passing.
- Each sprint adds to `app.json` only the keys whose files now exist.
- Design references are to design.md section names.
- A sprint's last task closes it (see "Closing a sprint"). A sprint is done only when its close
  task is done.

### Closing a sprint

Every sprint's last task does these, in this order. Each task's own "Done when" is separate and
comes first.

1. Run `CHECK` and `MANIFEST`. Both must pass. Fix what fails; do not start the next sprint's work.
2. Run the sprint's hand checkpoint (named in the close task) once, in a temporary folder, and say
   what came back.
3. Update `README.md` with the sprint's section, and `docs/manual-check.md` with the sprint's
   demo check and VM steps (copy them from this file; leave the Result column empty). The README
   test (`tests/test_readme.py`, S1.13) fails while a code, a setting or a bot file is missing from it.
4. Read the files the sprint made once for leftovers (TODO, debugging prints, commented-out code,
   a path under `/home/`, a token-looking string). Run `git status` (read-only) and list the new
   files. Delete every temporary file you made. Do not commit.
5. Write the report: what was done; what was cut and why (task ids, in the cut order below);
   what was skipped (node, ffmpeg or git tests); which "Not verified" items of design.md the
   sprint's VM steps will settle.

A sprint that starts finds the previous one green: run `CHECK` and `MANIFEST` first. If either
fails, stop and report; do not build on red.

## Order, time and cuts

| Sprint | Goal in one sentence | Tasks | Size (upper bound, person pace) | Rough Kiro run |
| --- | --- | --- | --- | --- |
| 1. Core | A user installs the app in Crew from the git URL and, from chat, looks at the VM, drives it, saves a scene as a commit and renders it. | S1.1 to S1.13 | 5 L, 8 M: about 27 h | 8 to 9 h |
| 2. Dashboard and live view | The owner watches the desktop, sees scenes, recordings and history by commit, and renders, reverts and commits from a Windows 98 page and a side-panel tab. | S2.1 to S2.7 | 5 L, 1 M, 1 S: about 17 h | 5 to 6 h |
| 3. Takes and the Studio bot | The owner compares alternative takes on branches and lets a bot write, render and report weekly shorts. | S3.1 to S3.7 | 2 L, 4 M, 1 S: about 12.5 h | 4 h |
| 4. The Request desk | Other people ask a bot in chat for a short GIF from four fixed templates, queued behind the owner's own renders. | S4.1 to S4.3 | 1 L, 1 M, 1 S: about 5 h | 1.5 to 2 h |
| 5. Extras | A nightly scene, Command Bar rows, a VM chip in the session bar, and an optional frame-check bot. | S5.1 to S5.5 | 2 M, 3 S: about 4.5 h | 1.5 h |

The 35 tasks add up to about 66 hours at a person's pace (the earlier plan had 58; the
difference is the new S3.4 and the close task of each sprint). "Rough Kiro run" divides the upper bound by about three,
the ratio the earlier plan assumed for one long run; it is a guess, not a measurement. Sprint 1 is
the largest and has the most risk, so start it first and do not trim it to make room for later work.

Why this order:

1. **Core first.** Everything else needs the repo, the tools and the director agent, and these alone
   already make a useful app.
2. **Dashboard and live view.** The owner's own daily use: watching the VM, approving and starting
   renders, seeing history. It also makes the default `render_approval: owner` usable (until it
   exists, a chat render needs `render_approval: off`).
3. **Takes and the Studio bot.** The first thing that works without the owner at the keyboard. It
   needs the dashboard's Takes tab to be useful, so it comes after the dashboard.
4. **The Request desk.** Reaches other people, which is valuable but exposes the most surface
   (Slack, templates, limits), so it comes after the owner's own tools are solid.
5. **Extras.** Each is small and independent, and none is needed by the others.

**Clock.** Run the sprints in order, one run each. Nothing new starts after Friday 09:00 Pacific:
the owner's VM check takes about two hours (30, 30, 25, 20 and 15 minutes for sprints 1 to 5), so the last
report must be ready by then. Every sprint ends installable, so the owner can stop after any of them.

**What to cut, in order, if time runs short.** Say so in the report, with the task ids.

1. Sprint 5, whole. If it is started and must be trimmed: S5.4 (the frame-check bot), then S5.3
   (session control), then S5.2 (Command Bar rows), then S5.1 (the cron).
2. Sprint 4, whole. If it is started: the `calculator` and `paint-doodle` templates (S4.1, S4.2),
   then the rest. The queue stays: renders need it (S1.10).
3. Inside Sprint 3: the contact sheet (S3.3; the reviewer brief then uses `art98_diff` only), then
   the History "Compare" view (S3.4).
4. Inside Sprint 2: the VNC reader (S2.3; the screenshot source stays), then the Recordings blob
   fallback (S2.5).
5. Nothing else in Sprints 2 and 3 is cut. They are the last to lose anything, and only the named
   tasks above.

**Never cut:** Sprint 1 (all of it: the git runner and repo layer S1.4, commit-keyed renders S1.11,
the gates, every test of them, the release tests), and in Sprint 3 the Studio bot (S3.5, S3.6) and
its README steps.

**Stages in design.md and requirements.md.** Those two files still say "stage" (Requirement 17.1
lists five). The mapping: stages 1 and 2 are Sprint 1, stage 3 is Sprint 2, stage 4 is Sprints 3
and 4, stage 5 is Sprint 5.

---

## Sprint 1: Core

**Goal.** The smallest app worth installing: it installs from the git URL, and from chat a user can
look at the VM, drive it, save a scene as a commit and render it.

**Starts from.** An empty repository (the design and the requirements only).

**Requirements covered.** 1.1 to 1.8, 2, 3, 4 (all but 4.8), 5, 6, 7, 8, 10 (director side), 13.2,
15.5, 15.7 (the `desk` server), 16.1 to 16.4 and 16.6, 18 (all but 18.7 and the owner buttons of
18.8), 19.1, 20, and the README parts of 8.5, 16.5. Exact criteria are in each task and in the
coverage table at the end.

**Includes:** the manifest and settings; finding the art98 checkout; attach and release; the scenes
repo (save as a commit, history by commit); the 16 desk and scene tools against the fake desk and
the real adapter, with their tests; the VM queue; renders keyed by commit; the director agent and
its three skills; README, LICENSE, the repo's own `.kiro` steering and hook.

**Leaves out (later sprints):** the dashboard, the live view and the side-panel tab (Sprint 2);
branches, takes, combine and the contact sheet (Sprint 3); the bots (Sprints 3 and 4); the cron,
Command Bar rows and session control (Sprint 5). Until Sprint 2 the owner sets the VM token with
`kirocrew app config art98 set vm_token ...` and a chat render needs `render_approval` set to `off`
(the approval click is on the dashboard).

### S1.1 Repository skeleton, rules and hooks

- [x] Done

- Size: M. Requires: none. Covers: 1.2, 1.3, 1.5, 1.6, 1.8, 2.1, 13.2, 16.3, 16.4.
- Files:
  - `LICENSE`: the MIT text with `Copyright (c) 2026 Stan Lukuvka`.
  - `.gitignore`: `.lad/`, `__pycache__/`, `.venv/`, `node_modules/`, `.pytest_cache/`,
    `.ruff_cache/`.
  - `pytest.ini` (`pythonpath = .`, `testpaths = tests`, `addopts = -q`), `ruff.toml`
    (`line-length = 100`, `target-version = "py311"`, `select = ["E", "F", "I", "B", "UP", "SIM"]`).
  - `README.md`: the first version, with what the app is, the two install routes below, the
    settings, a "What it will not do" list (Scope rules in requirements.md), and a link to
    `docs/manual-check.md`. Task S1.13 finishes the Sprint 1 version, and the last task of each later sprint adds its own section.
  - `.kiro/steering/product.md` (inclusion: always): what the app is, who it is for, the scope
    rules, the "never" list.
  - `.kiro/steering/architecture.md`: the seam rules (only `art98_api.py` imports art98; only
    `gitcmd.py` runs git, with an allowlist and no destructive command), attach in a `with`,
    gates in `gates.py`, no root build files, no `data/` folder, never touch a repository the
    app did not create.
  - `.kiro/steering/security.md`: the token, `work/`, the gates, the owner principal, what a
    render is.
  - `.kiro/steering/tests.md`: fakes, no VM, no network, how to run `CHECK`, the contract test.
  - `.kiro/hooks/check-on-stop.json` and `.kiro/scripts/hooks.py` (stdlib only): on Stop, list
    changed files with `git status --porcelain`; run `ruff check` and `ruff format --check` on
    changed `.py` files (`ruff`, else `uvx ruff`); run the whole `pytest` command above when any
    `.py`, `.mjs`, `.json` or `.md` under `tests/`, `art98_crew/`, `ui/`, `skills/`, `agents/`
    or `app.json` changed; on a failure print the last 40 lines to stderr and exit 1 (the repo's
    sibling art98 found that exit 1 reaches the agent and 2 does not).
  - `.kiro/hooks/guard.json` (PreToolUse) and `guard` in `hooks.py`: refuse a shell command that
    matches `art98 (up|setup|vm start|vm stop)`, `docker`, `kirocrew (gateway|app install|app
    enable|agent create)`, `git (commit|push|reset|rebase|checkout|switch|merge|worktree)`, or that
    writes to or reads under `work/` or `~/art98-scenes`; the message says what to do instead.
    The guard sees shell commands only; the tests' own git calls run inside Python.
  - `tests/test_repo_rules.py`: the rules in Requirement 16.4. It lists files with `git
    ls-files` when the repo has a commit, else walks the tree skipping `.git` and `.lad`.
    It checks: no `pyproject.toml`, `setup.py`, `requirements.txt` or `package.json` at the root;
    no top-level `data/`; no `art98/__init__.py` and no `vendor/`; no file with a suffix in
    `.ico .cur .ttf .otf .woff .woff2 .fon .wav .bmp`; no `@font-face` or `url(` in any `.css`;
    `.gitignore` has `.lad/`; `LICENSE` starts with `MIT License`; only `art98_crew/gitcmd.py`
    (and `tests/`, `tools/`, `.kiro/scripts/`) contain a `"git"` argv literal or `subprocess` use
    with git; no `.kirobot` file outside `bots/`; no tracked text file has an
    attribution line (build the patterns by concatenation so the test file does not match
    itself: "Co-authored" + "-by", "Generated" + " with", and the names of AI assistants).
- README install section (exact text to write):

  ```text
  From GitHub:
    kirocrew app install https://github.com/StanLukuvka/98artware-kirocrew.git
    kirocrew app enable art98
  From a local folder (a clean export, not your working tree: a local install copies
  untracked files, including .lad/):
    git -C /path/to/98artware-kirocrew archive HEAD --prefix=art98/ | tar -x -C /tmp
    kirocrew app install /tmp/art98
    kirocrew app enable art98
  Then:
    kirocrew app config art98 set art98_dir /path/to/98artware
    kirocrew app config art98 set vm_token <token>
    (Sprint 2 adds the Settings tab of the Windows 98 page as the other way to set it)
  Update from GitHub:
    git -C ~/.kiro/crew/app-git-checkouts/<repo>-<id> pull && kirocrew app update art98
  ```

- Done when: `CHECK` passes (the repo-rules test passes on the skeleton), and `python3
  .kiro/scripts/hooks.py stop < /dev/null` exits 0 on a clean tree.

### S1.2 Icon, manifest and the manifest checker

- [x] Done

- Size: M. Requires: S1.1. Covers: 1.1, 1.7, 13.2, 15.7 (part), 17.2.
- Files: `tools/make_icon.py`, `assets/icon.png`, `app.json`, `tools/check_manifest.py`,
  `agents/art98-director.json`, `skills/art98-desktop/SKILL.md`, `skills/art98-scenes/SKILL.md`,
  `skills/art98-setup/SKILL.md`, `tests/test_manifest.py`.
- `make_icon.py`: writes a 256x256 RGBA PNG with `zlib` and `struct`: a grey (`#c0c0c0`)
  bevelled monitor, teal screen, a small navy title bar on the screen, on a transparent
  background. Deterministic (same bytes every run). Commit the PNG.
- `app.json`: the manifest in design.md "Manifest" with only these keys: `name`, `version`,
  `displayName`, `description`, `author`, `license`, `minKiroCrewVersion`, `tags`, `iconPath`,
  `agents` (the director file), `skills` (the three folders), `platform`, `dependencies` (with
  `git`). Later tasks add the rest: the `desk` server in S1.6; in later sprints the backend, UI,
  panel tab, the other agents and skills, `requests`, commands, crons and session control, each
  in the task that adds the files.
- Stubs: the agent file is the JSON of design.md "Agents" with a one-line prompt (S1.12 writes the
  real one); each skill is a `SKILL.md` with the four front matter keys and one line of body
  (S1.12 fills them). Sprint 1 ships no agent or skill for the bots: S3.6 adds the Studio worker
  and skill, S4.2 the desk agent.
- `check_manifest.py` (stdlib; run with Crew's Python so it can import `kiro_crew`): load
  `app.json`; `AppManifest.from_dict(...).validate()`; every path named in `agents`, `skills`,
  `iconPath`, `backend.entryPoint`, `mcpServers.*.args[0]` (when it ends in `.py`), `ui.entry`
  and every `contributes` `entry` and `entryPoint` (relative to `ui/`) exists; for each agent
  file `check_spec`; for each skill the `SKILL.md` has `name`, `description`, `triggers` and
  `always`; every `resources` `skill://` entry of an agent names a skill folder the app ships
  (the part after `.../skills/art98/` against `skills/`). Prints `ok` or each problem. When
  `kiro_crew` cannot be imported it says so and exits 2. S3.5 adds the bot files.
- `test_manifest.py`: the same file-exists and shape checks without `kiro_crew` (so `CHECK`
  covers them), plus, when `kiro_crew` is importable, `validate()` is empty. Limits: at most 8
  panel tabs, 2 session controls; a command's `agent` is the name in one of the app's agent
  files; `dependencies.optionalCommands` holds `git`; the manifest never names a feature that
  Requirement 15.6 excludes (`agentTools`, `credentialMasks`, `agentReadOnlyDirs`,
  `permissions.proposeCrewmate`, `permissions.bots`, `contributes.botChatServers`).
- Done when: `CHECK` passes and `MANIFEST` prints `ok`.

### S1.3 Foundations: errors, redaction, paths, settings, gates

- [x] Done

- Size: M. Requires: S1.2. Covers: 4.1, 4.2, 4.4 (library part), 4.5, 4.6, 4.7, 4.9, 7.1, 7.2.
- Files: `art98_crew/__init__.py` (`__version__`), `errors.py`, `redact.py`, `paths.py`,
  `config.py`, `gates.py`, `seed/prompts.txt` (placeholder, S1.5 fills), `tests/test_paths.py`,
  `tests/test_config.py`, `tests/test_gates.py`, `tests/conftest.py`.
- `errors.py`: `ToolError(message, code, **extra)` with `.as_result()` giving the `ok: false`
  dict. `redact.py`: `redact(text, secrets)` replaces each non-empty secret and each run of 24 or
  more `[0-9a-f]` characters that is not a git commit shown by the app (callers pass
  `keep=[...]`) with `***`; `Redactor` bound to the current config.
- `paths.py`: `data_dir()` as in design.md "The data folder" (`ART98_APP_DATA`, then
  `KIROCREW_HOME`, then the launcher path rule, else `ToolError("no_data_dir")`);
  `check_name(kind, name)` for kinds `scene` (`.py`), `state` (`.json`) and `screenshot` (`.png`)
  with the rules of Requirement 7.2; `check_recording_ref(ref)` (`<sha12>/<file>`,
  `combined/<file>`, `requests/<file>`; each part checked); `recordings_dir()`,
  `screenshots_dir()`, `tmp_dir()`, `resolve_recording(ref)`, `listing(kind)` for recordings and
  screenshots. Folders are created on first use. Nothing here knows about the repo.
- `config.py`: `FIELDS` (key, type, default, range) exactly as the table in design.md
  "Settings", including the round 2 keys; `load()` returning a frozen `Config` plus `problems`;
  `public_view(cfg)` (secret as `{"set": bool}`); `update(changes)` (all-or-nothing, under
  `config.json.lock` with `fcntl.flock`, atomic replace, keeps unknown keys); `token_state(cfg)`;
  `expand_dir(value)` (`~` expanded, must be absolute afterwards). `remote_url` is validated
  against the forms in design.md "Pushing".
- `gates.py`: `render_allowed`, `win32_allowed`, `requests_allowed`, `approval_required`, each
  raising `ToolError("disabled" ...)` with a sentence that names the setting.
- `conftest.py`: a `data` fixture that sets `ART98_APP_DATA` to `tmp_path / "data"`.
- Tests: name table for `check_name` (`..`, `a/b`, `a\\b`, `.hidden`, NUL, a 200-character name,
  wrong suffix, empty, a name with a newline); the recording ref table (`0123456789ab/x.mp4` ok,
  uppercase hex, 11 digits, `../x.mp4`, `combined/../x.mp4`, `combined/a/b.mp4`, `requests/x.gif`
  ok, `other/x.mp4`); `data_dir` order; defaults; each range fallback adds one `problems` entry;
  a wrong type adds one; a `remote_url` of `ext::sh -c x`, `file:///x` or `-oProxy=x` is refused;
  `update` with one bad key changes nothing; two threads updating different keys keep both;
  `public_view` never contains the token (assert on the JSON text); gates answer the right code
  with the right setting name.
- Done when: `CHECK` passes.

### S1.4 The git runner, the repo layer and the project registry

- [x] Done

- Size: L. Requires: S1.3. Covers: 18.1 to 18.6, 18.8 (library part), 18.9, 18.10, 18.12, 19.1
  (library part), 16.1.
- Read first: design.md "The scenes repo" and "Worktrees and takes". Read-only, in Crew's source:
  `dashboard/handlers/worktree.py` (`_git_no_repo_code`, `_checkout_filter`, `_run_git`) for the
  guards Crew's own runner uses.
- Files: `art98_crew/gitcmd.py`, `repo.py`, `projects.py`, `seed/repo/.gitignore`,
  `seed/repo/README.md`, `seed/scenes/hello.py` (the template scene of design.md "art98-scenes",
  checked against the pinned names in S1.12), `seed/states/clean.json` (a minimal valid state;
  read `core/art98/state.py` and `docs/scenes/scene-api.md` "States" for the shape),
  `tests/git_env.py`, `tests/test_gitcmd.py`, `tests/test_repo.py`.
- `gitcmd.py`: `run(worktree, args, timeout=20, env_extra=None)` with the fixed prefix,
  environment, allowlist and refusals of design.md "The git runner"; `valid_rev`, `valid_path`;
  `check_repo` (config guard); `busy_reason`; typed helpers `toplevel_and_common_dir`,
  `status_paths`, `head`, `branch`, `branches`, `ahead_behind`, `numstat`, `diff`, `log`, `show`.
  Returns `Result(code, out, err)`; raises `ToolError("refused")` for anything off the list,
  before any process starts.
- `projects.py`: the registry file `projects.json` (read, register, by path, by id, default,
  `default_branch`), under a lock; ids `p-<8 hex>` of the real path's sha256.
- `repo.py`: `resolve(cwd, cfg, create)` as in design.md (returns `Ctx`), `ensure_project`
  (creation order in design.md, including the repo-local identity only when git has none, and
  `not_empty`), `save_scene_file`, `dirty_paths`, `commit_paths`, `create_branch`, `switch`,
  `use_take` (ff-only), `revert_commit`, `commit_outside_changes`, `push`, each holding the
  worktree lock (`flock` on `<git dir>/art98.lock`), each checking `busy_reason` and refusing
  with the codes of the requirements (`repo_busy`, `detached_head`, `would_lose_changes`,
  `dirty_tree`, `exists`, `not_fast_forward`, `no_remote`, `remote_mismatch`, `unsafe_repo`).
- `seed/repo/.gitignore`: `*.sections/`, `__pycache__/`, `art98-out/`, `*.mp4`, `*.gif`,
  `.art98-tmp/`. `seed/repo/README.md`: three lines.
- `tests/git_env.py`: fixtures from design.md "Testing" (a global config with an identity and
  `init.defaultBranch = main`, `GIT_CONFIG_NOSYSTEM=1`, a bare repo as remote, a helper that makes
  a linked worktree with `git worktree add`, which stands in for Crew's Bot worktree). Skip all
  git tests when `git` is missing.
- Tests (all in `tmp_path`): the allowlist table, each allowed form working and each refused form
  (`reset`, `rebase`, `checkout`, `restore`, `clean`, `stash`, `branch -D`, `tag`, `update-ref`,
  `gc`, `--force`, `-f`, `+refs`, `push --all`, `push --delete`) raising `refused` before spawning,
  with the repo's `HEAD` and files unchanged; a repo config with `core.fsmonitor` pointing at a
  script, a `filter.x.clean`, a `core.hooksPath` or an `include.path` gives `unsafe_repo` and the
  script never runs (the script writes a marker file; assert it is absent); a `post-commit` hook
  in `.git/hooks` does not run during `commit_paths`; the environment passed to git has no
  `GIT_DIR`; output cap and timeout (a `sleep` via a test-only `--exec-path`? no: monkeypatch
  `subprocess.Popen` to a sleeper); `valid_rev` and `valid_path` tables (`-x`, `a..b`, `@{1}`,
  space, `../x`, `/abs`, a 41-digit hex, a branch that does not exist);
  `resolve` for every case in design.md (registered main checkout; linked worktree of it
  -> `kind == "linked"` and the same project; a foreign repo never touched, no file or ref
  created there; no repo -> per-project path with the 8 hex digits; `scenes_repo`; default);
  creation makes exactly one commit `Start scenes repo` with the five seed files and the identity
  fallback only when `GIT_CONFIG_GLOBAL` has none; an existing owner repo gets `scenes/` and the
  ignore lines in one commit and `not_empty` for a folder with other files and no repo;
  `busy_reason` for `MERGE_HEAD`, `REVERT_HEAD` and a detached head; two threads saving to one
  worktree take turns; `use_take` fast-forwards, refuses a diverged branch and a dirty `main`;
  `revert_commit` makes a new commit and refuses a merge commit; `push` to the bare remote
  sends one branch, never with `+`, refuses `remote_mismatch`; `commit_outside_changes` commits
  only `scenes states assets` and not a stray file at the root.
- Done when: `CHECK` passes.

### S1.5 Scenes in the repo, media listing and history

- [x] Done

- Size: M. Requires: S1.4. Covers: 7.1 to 7.9, 8.11 (read side), 18.3, 18.4.
- Files: `art98_crew/scenes.py`, `media.py`, `history.py` (read side and `by_commit`),
  `prompts.py`, `seed/prompts.txt` (12 lines, haunted-desktop ideas using only base Windows 98
  programs), `tests/test_scenes.py`, `tests/test_media.py`, `tests/test_prompts.py`.
- `scenes.py` as in design.md "Scene files": `check_name`, `scene_info`, `collect(reader, name)`
  where `reader` reads a working tree or a git revision, `digest`, `helpers_digest`,
  `class_level_digest`, and `save` (the flow of design.md "Saving a scene", calling `repo.py`).
- `media.py`: listing for `scenes` (working tree of the resolved worktree, with `committed` and
  the last commit from `git log -1 -- path`), `states`, `recordings` (from the sidecar files),
  `screenshots`, and `history` with the filters of Requirement 7.3.
- `history.py`: `recent(limit, filters)`, `by_commit(project, commits)`, corrupt lines skipped.
- Tests: classes found through an alias base (`class B(Scene)`, `class C(B)`); `x.Scene`; no class
  gives the helper note; sections found from `self.section("a", self.a)`; a syntax error names the
  line; 256 KB limit; `random.py`, `art98.py`, `helpers.py` refused; a failed write leaves no
  `.tmp` file; a save makes one commit with the right message (summary cut at 72, newline and
  control characters removed, default `save`); a second identical save makes no commit; a changed
  save makes a second commit and the first stays reachable (`git show HEAD~1`); a file with an
  uncommitted edit gives `would_lose_changes` and is unchanged; a failed commit (a pre-commit
  failure simulated by a read-only index lock file) leaves the file written and answers
  `commit_failed`; `digest` changes when an imported module in `scenes/` changes and not when an
  unrelated file does, and is the same from a working tree and from `git show`;
  `class_level_digest` ignores a method body and sees a changed `desktop`; the listing marks an
  untracked file `committed: false`; `daily_prompt` is the same all day and differs on
  consecutive days, ignores comments and blanks, and answers `not_found` for an empty file;
  history by commit returns the renders of a list of commits and skips a corrupt line.
- Done when: `CHECK` passes.

### S1.6 Tool registry, MCP server and the scene tools in demo mode

- [x] Done

- Size: M. Requires: S1.5. Covers: 5.12, 3.1 (signal part), 7 (tools), 10.7 (part), 16.1, 19.1 (tool resolution).
- Files: `art98_crew/tools.py`, `help.py`, `mcp_wire.py`, `mcp_server/server.py`,
  `tests/mcp_client.py`, `tests/test_mcp_wire.py`, `tests/test_tools_scenes.py`, `app.json` (add
  `mcpServers.desk`).
- `tools.py`: the registry `TOOLS: dict[str, Tool]` with `Tool(name, description, schema,
  handler, read_only, profiles)`, and `call(name, args, ctx)` which validates arguments against the
  schema (types, required, enums, ranges, `additionalProperties: false`), runs the handler,
  never raises, converts `ToolError` and any other exception into `ok: false` (`internal` for the
  latter, with the traceback on stderr, redacted), and returns `(result_dict, png_or_none)`.
  `ctx` holds the config loader, the desk factory (a placeholder that answers `vm: "none"` until
  S1.8), the working directory (`os.getcwd()` of the MCP process), the action log and the
  redactor. One profile now, `desk`; Sprint 4 adds `requests`.
- `help.py`: `art98_help(topic)` reads `skills/<name>/SKILL.md` from the app root and returns its
  body (stubs for now), refusing an unknown topic.
- Tools in this task: `art98_status` (the repo block of design.md "Tools", `desk` from config,
  `problems`; the desk and render blocks arrive in S1.8 and S1.11), `art98_save_scene`,
  `art98_read_scene`, `art98_media`, `art98_daily_prompt`, `art98_help`. Descriptions and schemas
  as in design.md "Tools"; each repo-touching result carries `project`, `worktree`, `branch`.
- `mcp_wire.py` as in design.md "Wire": the private stdout descriptor, the worker thread,
  `ping`, `notifications/cancelled`, progress notifications, SIGTERM and SIGINT handling with the
  3 s wait, result building (text block, image block, `isError`). `server.py`: compute the app
  root from `__file__`, put it on `sys.path`, set `sys.dont_write_bytecode`, parse
  `--profile`, run `serve(profile_tools, ctx)`.
- `app.json`: add `mcpServers.desk` with `autoApprove` as in the manifest (only names of tools
  that exist so far need to exist; the checker does not verify tool names).
- Tests (a subprocess with `ART98_APP_DATA`, `ART98_DESK=demo` and a `scenes_root` under
  `tmp_path` set, started with its cwd in a folder that is in no git repository):
  initialize result; `tools/list` has the six tool names and each schema is valid JSON Schema
  (`type: object`); saving a scene creates the per-project repo under `scenes_root`, one commit
  `Start scenes repo` and one `scene ...`, and `art98_status` shows the branch and a clean tree;
  the same server started with its cwd inside a different git repository (a code project made in
  `tmp_path`) leaves that repository untouched (compare `git status` and refs before and after)
  and saves into `scenes_repo` or the default repo; started with its cwd in a linked worktree of a
  registered project it saves there and says `worktree: "linked"` (Requirement 19.1); `branch`
  mismatch gives `wrong_branch`; a tool that prints to stdout does not break the stream (a
  test-only tool); an invalid JSON line gets `-32700`; an unknown method `-32601`; a call with a
  progress token and a slow tool gets a progress notification; SIGTERM during a slow call exits
  within 5 s; an unknown `--profile` value exits with code 2 and a message (the `requests` profile arrives in Sprint 4).
- Done when: `CHECK` and `MANIFEST` pass.

### S1.7 The desk seam: protocol, fake desk, action log, activity

- [x] Done

- Size: M. Requires: S1.6. Covers: 3.2 (fake side), 5.1, 5.13, 8.12, 16.2.
- Files: `art98_crew/desk.py` (`Desk`, `Shot`, `translate()` table as a function taking an
  exception and returning a `ToolError`; the art98 exception classes are matched by class name
  and module so this file imports no art98), `fake.py`, `actionlog.py`, `activity.py`,
  `tests/test_desk_fake.py`, `tests/test_actionlog.py`, `tests/test_activity.py`.
- `FakeDesk` as in design.md "FakeDesk": drawn PNG (size 640x480, pointer dot, window rectangles),
  windows, typed text, `fail_next`, `busy_for`, `slow`, `sessions_entered` and `sessions_exited`
  counters, a call log; `status()` reports `vm: "paused"`, `desk: "demo"`. Each method opens
  and closes a counted session in a `try/finally`, the way `Art98Desk` will, so the same release
  assertions run on both.
- `actionlog.py`: `ActionLog.add(tool, args, ok)`, `.clear()`, `.since_revert()`, truncation of
  typed text, 200 limit. `activity.py`: `mark`, `clear` (only own pid), `read` (pid alive,
  120 s age rule), atomic write.
- Tests: a click moves the pointer in the PNG (different bytes before and after); `revert` clears
  windows and the action log; `busy_for(2)` fails twice then works; the entered and exited counts
  match after a failure; the log keeps 200 and drops the oldest; typed text is cut with the
  length kept; `clear` does not remove another process's record; a dead pid is ignored.
- Done when: `CHECK` passes.

### S1.8 Tools for the desk

- [x] Done

- Size: L. Requires: S1.7. Covers: 5.1 to 5.12, 6, 4.4.
- Files: `art98_crew/tools.py`, `tests/test_tools.py`.
- `tools.py`: add the handlers to the registry that S1.6 made. The desk factory in `ctx` changes
  from the placeholder to `FakeDesk` when `desk == "demo"`, else `Art98Desk` from S1.9 (which
  until then raises `art98_missing`).
- Tools in this task: `art98_status` (gains the desk block; the `render` block arrives in S1.11),
  `art98_screenshot`, `art98_click`, `art98_type`, `art98_key`, `art98_windows`, `art98_open`,
  `art98_win32`, `art98_revert`, `art98_actions`. Descriptions and schemas as in design.md
  "Tools". `screenshot_after`: the call's value wins, else the setting. `art98_type` refuses more
  than 300 characters before any desk call.
- Tests (all against `FakeDesk`): each tool's result keys; an image is returned exactly when
  expected; `screenshot_after` precedence in four combinations; a click outside the screen says
  the size; `art98_type` with `é` is refused before any key; 301 characters refused; `art98_win32`
  answers `disabled` and the fake saw no call, and works with `allow_win32`; `art98_revert`
  clears `art98_actions`; every tool with `{}`, with a wrong type, with an extra key, and with
  `None` returns `ok: false` and does not raise; the token string never appears in any result
  when the config holds one (feed it through `fail_next` messages too).
- Done when: `CHECK` passes.

### S1.9 The art98 adapter and the real desk

- [x] Done

- Size: L. Requires: S1.8. Covers: 2, 3, 4.3, 4.4 (adapter part), 5 (real desk), 16.1, 16.6.
- Read first (art98): `core/art98/container/service.py`, `core/art98/settings.py`,
  `core/art98/actions/keyboard.py`, `core/art98/guest/win32.py`, `core/art98/guest/bridge.py`.
- Files: `art98_crew/art98_api.py`, additions to `desk.py` (`Art98Desk`), `tests/fake_art98/`
  (the fake tree in design.md "Testing"), `tests/test_art98_api.py`, `tests/test_release.py`,
  `tests/test_art98_contract.py`.
- `art98_api.py`: the only module that imports art98.
  - `load(cfg)`: checks `art98_dir` (`not_configured`), the checkout's `requires-python` against
    `sys.version_info` (`python_too_old`), a conflicting `art98` already loaded
    (`art98_conflict`), then inserts `core` into `sys.path` and imports `art98`; cached per path;
    sets `sys.dont_write_bytecode`.
  - `cwd()`: a context manager that changes into `client_dir` or `art98_dir` under a lock and
    restores the old directory. `settings_load()`, `with_token(settings, cfg)` (rules in design.md
    "The token", including the `token_file` inside `work_dir` refusal), `attach(...)`, `status(...)`,
    `key_chord`, `char_chord`, `KEY_HOLD_MS`, `KEY_SETTLE`, `mouse_button`, `screen_size`,
    `cursor_pos`, `version_info()` (version from `pyproject.toml`, commit from git, cached 60 s),
    `child_env(cfg)` (Requirement 8.3).
  - `XDG_RUNTIME_DIR` fallback to `/run/user/<uid>` when unset and the folder exists.
- `Art98Desk` as in design.md "Art98Desk", with `translate()` from S1.7 mapping the real
  exception classes by name.
- `tests/fake_art98/core/art98/...`: `service.attach` is a context manager that appends
  `enter` and `exit` lines to a file named by `FAKE_ART98_LOG`, raises `Busy` while the file
  `busy` exists, and yields a session whose `bridge` and `vm` record calls; `settings.load`
  reads a `art98.toml` in the cwd; `status` returns a dict like art98's.
- Tests: import works from a folder named in config; no `art98_dir` -> `not_configured` and the
  message names the setting; a checkout with `requires-python = ">=3.99"` -> `python_too_old`;
  `art98` already in `sys.modules` from elsewhere -> `art98_conflict` naming both; cwd restored
  after an exception; `vm_token` set -> the session's `Settings.token` is it; no token and no
  `token_file` -> `no_token` and the log has no `enter`; `token_file` under `work/` -> `no_token`
  with the "move it" sentence; no code path opens anything under the fake `work/` (a tracer on
  `builtins.open`, `os.open`, `os.scandir`, `os.listdir` and `pathlib.Path.open`);
  `test_release.py`: enter and exit counts equal after a successful click, a guest error in the
  middle of typing (the fake bridge raises on the 3rd key), `Busy` after `wait`, a timeout from
  the fake, `SystemExit` raised from inside the block, and `KeyboardInterrupt`; `Busy` answers
  `busy` and, when `activity.json` names a render, says so; the token never appears in the
  result of any failure; the contract test skips without `ART98_DIR`, and with it asserts that
  `attach`, `container.service.status`, `settings.load`, `actions.keyboard.key_chord`,
  `char_chord`, `KEY_HOLD_MS`, `KEY_SETTLE`, `guest.win32.mouse_button`, `screen_size`,
  `cursor_pos`, `guest.bridge.Bridge.spawn/windows/sync/call` exist, `Settings` has `token`, the
  checkout's `dependencies` is empty, and every name in `ANIM_NAMES` is in `art98.anim.__all__`.
- The adapter is wired into `tools.ctx` as the default desk when `desk == "art98"`.
- Done when: `CHECK` passes. (With a checkout at hand the owner can also run
  `ART98_DIR=/path/to/98artware uv run --no-project --with pytest python -m pytest
  tests/test_art98_contract.py`; Kiro does not need to.)

### S1.10 The VM queue

- [x] Done

- Size: M. Requires: S1.9. Covers: 20.
- Files: `art98_crew/queue.py`, `tests/test_queue.py`.
- `queue.py` as in design.md "The VM queue": `enqueue`, `wait_turn`, `turn(ticket)` (a context
  manager that waits and always leaves), `finish`, `position`, `eta`, `prune`, the limits of
  Requirement 20.3 (the hourly counts read `history.jsonl`), the `recent` durations. All file
  changes under `flock` on `queue.json.lock`, written with an atomic replace.
- Tests: three entries ordered by priority then arrival; an owner entry added later jumps a waiting
  request but not the running one; `queue_full`, `requester_busy`, `rate_limited` with the
  numbers from the settings; an entry whose pid is dead and one whose heartbeat is 31 s old are
  pruned by the next reader (monkeypatch the clock); `turn` removes the entry when the body
  raises, on `SystemExit` and on `KeyboardInterrupt`; two real subprocesses contending: the
  second starts only after the first leaves, and the order is as enqueued; the ETA sums the
  medians ahead; the file stays valid JSON under 8 threads hammering it.
- Done when: `CHECK` passes.

### S1.11 Rendering, keyed by commit

- [x] Done

- Size: L. Requires: S1.10, S1.5. Covers: 8, 4.6, 4.7, 18.11, 20.1, 20.5.
- Read first: design.md "Renders keyed by commit", "Section captures and the helper gap", "The
  render runner". Read-only in art98: `core/art98/cli.py` (the `render` parser and
  `cmd_render`), `core/art98/anim/renderer.py` (the captures path).
- Files: `art98_crew/approvals.py`, `captures.py`, `history.py` (write side), `render.py`,
  additions to `tools.py` and `fake.py`, `tests/test_approvals.py`, `tests/test_captures.py`,
  `tests/test_render.py`, `tests/fake_art98/core/art98/cli.py`.
- `approvals.py`: `is_approved(name, digest)`, `approve(name, digest)`, keeps 20 digests per
  scene, `fcntl.flock`, atomic replace. `history.py`: `log(entry)` (one `write()` of one line
  under a lock) with the fields of design.md. `captures.py`: `record`, `check` as in design.md.
- `render.py` as in design.md "The render runner": `RenderRequest`, `RenderResult`, `run()`
  (gates, repo, approval, queue turn, clean-tree check, commit key, captures check, child,
  `moved` check, sidecar, history, captures record), `build()` for both launchers with the GIF
  options, failure parsing, `Jobs` (`start`, `wait`, `current`), the 90 s and 100 s rule.
  `FakeRenderer` in `fake.py` for the demo desk (writes a small clip with ffmpeg when present,
  else a 1x1 GIF, and the sidecar, following the real rules).
- Tool `art98_render` (`animation`, `scene`, `section`, `branch`, `wait_s`); `art98_status`
  gains the `render` block, `repo.dirty` and `wait_s`.
- The fake `cli.py` (`python -m art98.cli render FILE [SCENE] -o OUT --gif GIF [--gif-fps N ...]
  --wait N [--section S]`): reads the first comment line of the scene to choose a behaviour:
  `# ok` writes OUT and GIF and prints `Wrote OUT and GIF`; `# fail` prints `error: boom
  (x.py:3, in construct)` and exits 1; `# busy` prints `error: the VM is busy: another render
  holds it`; `# sleep` sleeps 60 s and starts a grandchild that also sleeps; `# env` writes the
  child's environment to a file beside OUT; `# commit` makes a commit in the worktree while it
  runs (for `moved`); `# sections` writes `<stem>.<Scene>.sections/00.state.json` beside the
  scene (for captures).
- Tests (temp repos from `tests/git_env.py`): `disabled` while `allow_render` is false and nothing
  started; `not_approved` with the digest when `render_approval` is `owner`; approval by digest
  then render works; editing the scene (or an imported module) asks again; `render_approval:
  off` skips it; a scene with an uncommitted edit gives `dirty_tree` with the path and the child
  never starts; a clean scene renders and the outputs are `recordings/<sha12>/...mp4` and
  `.gif` with a sidecar whose commit and branch match `git rev-parse`; the same commit renders
  again and says `replaced`; a new commit renders into a new folder and the old files stay; the
  history line has the commit, branch, scene, recording and GIF refs; `moved` is set when the
  child commits, and then `captures.json` is not updated; `wrong_branch`; argv, env and cwd for
  `python` and for `uv` (the `uv` path is faked with `PATH`), with `--gif` and the GIF options
  from settings; `no_uv` when absent; the failure line is parsed and the code is
  `render_failed`, `busy`, `not_running`, `no_capture`, `stale_capture` for the matching texts;
  a full render records a capture; a `--section` render then passes; after a helper module
  changes and is committed, `--section` gives `stale_capture` and the child never starts; after
  a class attribute (`desktop`) changes it does too; after only a section method changes the
  app lets the child run (art98 judges that itself); a sleeping render with `render_timeout_s`
  set to 60 (minimum) is replaced in the test by monkeypatching the minimum, and both the child
  and the grandchild are dead after the timeout; the child's environment has none of a set
  canary variable and has `ART98_TOKEN`; no `.mp4`, `.gif` or `.sections` entry is ever added to
  the repo by the app (assert `git status --ignored` and `git ls-files`); a render takes its
  queue turn and the entry is gone after a failure; activity is set during the render and gone
  after, also after a failure; `art98_render` with `wait_s=1` on a slow fake returns `running`, a
  job and a position, and `art98_status wait_s=5` returns its result; a second render while one
  runs answers `busy` with the job id.
- Done when: `CHECK` passes.

### S1.12 The skills and the director agent

- [x] Done

- Size: L. Requires: S1.11. Covers: 10.1 to 10.6 (director side), 10.7 (part), 15.5.
- Files: `skills/art98-desktop/SKILL.md`, `skills/art98-scenes/SKILL.md`,
  `skills/art98-scenes/reference.md`, `skills/art98-setup/SKILL.md`, `agents/art98-director.json`,
  `tests/art98_names.py`, `tests/test_skills.py`, `tests/test_agent.py`, `tests/test_help.py`.
  (The studio skill and agent are S3.6 and the desk agent is S4.2. Sprint 1 ships none of them.)
- Read first (art98, read-only): `docs/scenes/scene-api.md`, `docs/scenes/animations.md`,
  `docs/scenes/tutorial.md`, `docs/setup/cli.md`, `core/art98/anim/__init__.py`.
- Write the skills as outlined in design.md "The agent and the skills". Required content:
  - `art98-scenes`: the template scene, the sections example, the action-to-scene table, the
    programs and animations lists, `Dialog` and `Menu` examples, the save/render/fix
    workflow with the repo (every save is a commit, read the commit and branch in every result,
    states as `../states/x.json`, helpers as top-level `scenes/<helper>.py`), the stale-capture
    rule, and the pitfalls list. `reference.md` is the animation signatures table (name,
    arguments, one line), taken from `animations.md`. Every claim is checked against the docs;
    none is invented. Say where the colour-rounding advice came from.
  - `art98-desktop`: the loop, coordinates, pacing, `busy`, the Windows 98 facts, what never to do.
  - `art98-setup`: the who-runs-what table. The agent never runs `art98 up`, `setup`, `vm start`
    or `vm stop`, never reads `work/` or the token. Add the rows for `scenes_repo`, `git`, and
    pushing (the owner's own git until Sprint 2 adds the Push button; the agent never pushes).
  - Front matter: `name`, `description`, `triggers: [...]`, `always: false`.
- `agents/art98-director.json`: design.md "Agents" with the prompt written out (about 25 lines,
  the points listed there) and the `resources` lines. `tools` has no `execute_bash`, `fs_read`,
  `fs_write` or `web_*` entry.
- `tests/art98_names.py`: `ANIM_NAMES`, the list in `art98.anim.__all__` as read from `dev`, and
  `SCENE_ATTRS` (`output_fps`, `desktop`, `state`, `pointer_visible`, `strict_placement`).
- `test_skills.py`: front matter keys; every ```python block parses (`ast.parse`); every
  top-level name used in a block that is not defined in it, not a builtin and not an attribute is
  in `ANIM_NAMES`; a block defines at most one `Scene` subclass unless it is marked
  ```` ```python no-scene ````; every block that defines a `Scene` imports `from art98.anim import *`;
  `seed/scenes/hello.py` passes the same checks; the setup skill contains neither "art98 up" as a
  command it runs nor a `cat` of a token file; no skill contains `work/` as a path the agent
  should open; no skill tells an agent to run `git` (the tools do it).
- `test_agent.py` (director): the tools list is exactly `@art98:desk`, `@kirocrew-core/file_send`,
  `@kirocrew-core/send_message`, `thinking`; the prompt mentions `disabled`, `not_approved`,
  `no_token`, `dirty_tree`, never asks for a token, and contains no host path; `includeMcpJson`
  is false; every `resources` entry names an existing skill; with `kiro_crew` importable,
  `check_spec` is empty.
- `test_skills.py` also checks that every `art98_...` tool name a skill mentions is in the registry
  now. Sprints 3 and 4 add their tools to the skills in the same task that adds the tools.
- `test_help.py`: `art98_help` returns each skill's body and refuses an unknown topic.
- Done when: `CHECK` and `MANIFEST` pass.

### S1.13 README, security notes and close Sprint 1

- [x] Done

- Size: M. Requires: S1.12. Covers: 8.5, 16.5 (Sprint 1 part), 17.2.
- Files: `README.md`, `docs/security.md`, `docs/manual-check.md`, `tests/test_readme.py`.
- README (finish the Sprint 1 version): what it is; install (both routes, from S1.1); setup (the
  setup skill's table in short, with `kirocrew app config art98 set art98_dir ...` and `set
  vm_token ...`, the `token_file` alternative, and the warning that a token typed on a command
  line lands in the shell history); the settings table (every key in `config.FIELDS`); the tools
  table (the 16 tools); the scenes repo in a paragraph (where it is, what is committed and
  ignored, that the app never resets, force-pushes or rewrites history, that pushing is the
  owner's own git until Sprint 2); what the gates do and how to turn each on, including that until
  Sprint 2 a chat render needs `render_approval` set to `off` (Requirement 8.5 says the README
  explains this); troubleshooting by code (every code the code can return, one line each); "What it
  will not do"; updating; licence. Later sprints add their own sections and rows.
- `docs/security.md`: the table from design.md "Security notes" in prose: the plain-text token in
  `config.json`, the `token_file` alternative, what a render is (it runs the scene as Python on
  this PC), what the approval does and does not cover, the git rules, and the scope rules. Later
  sprints add what they introduce (the dashboard owner principal, the bots, the templates).
- `docs/manual-check.md`: the file's intro and prerequisites (copy the "Manual VM check" intro of
  Sprint 1 below), then the Sprint 1 demo check and VM steps, Result column empty. Later sprints
  append theirs.
- `tests/test_readme.py` (this test grows by itself as later sprints add codes, settings and bot
  files): the README contains both install commands, `art98_dir`, `vm_token`, every key of
  `config.FIELDS`, every error code literal found in `art98_crew/` (a regex on `code=` and
  `ToolError(` strings), the name of every `bots/*.kirobot` present, and each click label named in
  the `docs/` bot files present; `docs/manual-check.md` exists and has a section for each sprint
  that has shipped (it reads the sprint list from a constant at the top of the test, which each
  close task updates).
- Hand checkpoint: `ART98_APP_DATA=$(mktemp -d) ART98_DESK=demo python3 mcp_server/server.py`; pipe
  an `initialize`, a `tools/list`, an `art98_screenshot`, an `art98_save_scene` and an
  `art98_render` (with `allow_render` on and `render_approval` off in that data folder's
  `config.json`). Say what came back: 16 tools, an image block, a commit, a render with a commit
  key. Show the new repo's `git log --oneline` (read-only, in that temporary folder).
- Then do "Closing a sprint".
- Done when: `CHECK` and `MANIFEST` pass and the report is written.

### Sprint 1 demo check (no VM; the owner runs it)

Prerequisite: a clean export of the repository at `/tmp/art98` (see the README) or the GitHub URL.
Everything here uses the fake desk, so the VM can stay off.

1. `kirocrew app install /tmp/art98` (or the URL), then `kirocrew app enable art98`, and accept the
   trust dialog. Expect: installed, then enabled; one agent (`art98-director`), three skills, the
   MCP server `art98:desk`.
2. `kirocrew app config art98 set desk demo`, `set scenes_root /tmp/art98-demo`, `set allow_render
   true`, `set render_approval off`.
3. Open a chat with Scene director. Ask: "Is the VM up?" Expect: the status says desk `demo`, VM
   running, no problems.
4. "Take a screenshot." Expect: a drawn 640x480 picture in the chat. "Open Notepad and type hello,
   then show me the windows." Expect: a screenshot after each action and a window list with Notepad.
   "Revert the desktop." Expect: the windows are gone.
5. "Save a scene called hello that opens Notepad and types hello." Expect: a result with a short
   commit and branch `main`. Then, in a terminal: `git -C /tmp/art98-demo/<folder>-<hex> log
   --oneline` shows `Start scenes repo` and `scene hello: ...`.
6. "Render it." Expect: a render result with a commit key and files under `recordings/<sha12>/`
   (a GIF, and an MP4 when ffmpeg is installed). Ask for a change to the text and "render again".
   Expect: a second commit and a second `<sha12>` folder; the first stays.
7. Ask: "Show me the history of renders." Expect: both renders, each with its commit.

### Sprint 1 manual VM check (the owner runs it; about 30 minutes)

Kiro writes this table into `docs/manual-check.md` in S1.13. Nothing here is automated and Kiro
does not run it.

Prerequisites: an art98 checkout with `art98 up` done once; the Crew 0.14.0 gateway running;
ffmpeg and git installed; the app repository at `<repo>`; a clean export of it at `/tmp/art98`
(`git -C <repo> archive HEAD --prefix=art98/ | tar -x -C /tmp`). Fill in the Result column:
Pass, Fail or Skipped, with a note.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V1-1 | `kirocrew app install /tmp/art98` (or the GitHub URL) | Installed, disabled. `kirocrew app info art98` lists the manifest | |
| V1-2 | `kirocrew app enable art98`, accept the trust dialog in the dashboard | Agent `art98-director`; three skills; MCP server `art98:desk`; the app's icon shows (Not verified 12). Note the registered skill folder names under `~/.kiro/crew/skills/art98/` (Not verified 17) | |
| V1-3 | From the art98 checkout: `uv run art98 vm start` | VM up and paused | |
| V1-4 | `kirocrew app config art98 set art98_dir /path/to/98artware`, then `set vm_token <token>` (copy the token yourself from its file) | In a chat, `art98_status` shows VM paused, token set, the art98 version and commit | |
| V1-5 | Try `kirocrew app config art98 set allow_win32 false` and `set live_interval_ms 1000`, then `get` | Record whether booleans and integers keep their type (Not verified 5) | |
| V1-6 | Chat with Scene director: "Is the VM up?" | `art98_status` says connected, VM paused. In a shell, `uv run art98 vm status` still says paused, not busy: the lock is free (Not verified 1) | |
| V1-7 | "Take a screenshot and describe it" | You see an image in the chat, 1:1 with the guest; the description matches (Not verified 1) | |
| V1-8 | "Open Notepad and type hello" | Notepad opens, text appears, a screenshot follows each action. Right after, `uv run art98 ping` from the shell works at once (Not verified 1) | |
| V1-9 | "Click the Start button, then press escape" | The click lands where the screenshot shows the button. `art98_actions` lists everything done | |
| V1-10 | "Revert the desktop" | Back to the stock desktop; the action log is empty; the VM is paused | |
| V1-11 | Ask for a long type (about 250 characters) and, while it runs, run `uv run art98 ping` | `ping` says busy (art98's message) or waits, the agent's call finishes, and `ping` works right after | |
| V1-12 | Start another typing request, then `pgrep -f apps/art98/mcp_server/server.py` and `kill <pid>` (never `pkill -f qemu`) | Within a second `uv run art98 ping` works | |
| V1-13 | `kirocrew app disable art98` | `art98 vm status` is unchanged: still up. Nothing was stopped. Enable it again | |
| V1-14 | `kirocrew app config art98 set allow_render true`; leave `render_approval` on `owner` | Both keep their type | |
| V1-15 | In a chat whose folder is in no git repository: "Make a 10 second video where Notepad types 'hello' on a teal desktop" | The agent saves `scenes/<name>.py`; the result shows a short commit and branch `main`. `git -C ~/art98-scenes/<folder>-<hex> log --oneline` shows `Start scenes repo` and `scene <name>: ...`. `.gitignore` is there | |
| V1-16 | The agent calls `art98_render` | `not_approved` with a digest; the agent tells you. (The approval click is on the Sprint 2 page; for now go on with the next step) | |
| V1-17 | `kirocrew app config art98 set render_approval off`, then "render it" | The call waits or answers `running` with a job and a position, then the result (Not verified 3). Files: `recordings/<sha12>/<name>.mp4` and `.gif`; `git status` in the repo is clean (no video, GIF or `.sections` folder tracked). Look at the desktop colours: dotted lines mean colour rounding (Not verified 11) | |
| V1-18 | Open the MP4 and the GIF from the data folder in any player | They play. Note the GIF size (Not verified 26) | |
| V1-19 | Ask the agent to change the text and render again | A second commit and a second `<sha12>` folder; the first video is still there | |
| V1-20 | A scene with two sections: ask for a `--section` render before any full render | `no_capture`, with the sentence to render the whole scene first. Then a full render, then the section: works | |
| V1-21 | Ask the agent to change a helper module the scene imports (it commits it) and render the section | `stale_capture` ("a helper or a class attribute changed...") and nothing renders. A full render, then the section, works | |
| V1-22 | In a chat linked to Telegram, Discord, WeCom or Feishu: "render it and send me the video" | The agent calls `file_send` with the recording's path; the video arrives. Note any size refusal (Not verified 7) | |
| V1-23 | Start a chat in a folder that is a code repository (one you do not mind) and ask for a scene | The scene is saved in the default repo (or `scenes_repo`); `git status` and `git log` in the code repository are unchanged | |
| V1-24 | Run the same full render twice with no change | The second says `replaced` and the files sit in the same `<sha12>` folder (optional for the keeper: compare their frames, Not verified 24) | |

If a step fails, the README's troubleshooting table says what each error code means. File what
you find as a note under the step, and tell Kiro. Leave the VM paused.

---

## Sprint 2: Dashboard and live view

**Goal.** The owner watches the desktop and works from a Windows 98 page and a side-panel tab:
scenes, recordings, history by commit, settings, and the owner-only buttons (render, revert, commit,
push).

**Starts from.** The end of Sprint 1: installable, `CHECK` and `MANIFEST` green, 16 tools, the
director agent, three skills.

**Requirements covered.** 4.8, 11 (all but 11.6's two-commit Compare and 11.7, which are S3.4), 12,
13 (all but 13.2, done in Sprint 1), 14 (14.9's diff cap joins in S3.4), 15.2 (the revert route),
18.7, 18.8 (create a repo, commit outside changes, revert a commit, push).

**Adds to `app.json`:** `backend`, `permissions`, `ui`, `contributes.panelTabs`.

**Leaves out:** the Takes tab, "Use this take", Compare, `git/takes`, `git/diff` (S3.4); the
session control and its `session-status` route (S5.3); `permissions.cron` (S5.1).

### S2.1 Backend core: server, authentication, read routes

- [x] Done
- Size: L. Requires: Sprint 1. Covers: 14.1, 14.2, 14.4 to 14.6, 14.8, 14.9, 11 (data side), 12.3.
- Files: `art98_crew/proxyauth.py`, `http_server.py`, `routes.py`, `backend/server.py`,
  `tests/gateway.py`, `tests/test_backend_auth.py`, `tests/test_backend_routes.py`, `app.json`
  (add `backend`, `permissions`).
- `proxyauth.py` and `http_server.py` as in design.md "The backend". `routes.py`: `health`,
  `status`, `projects`, `scenes`, `scene source`, `media` list and file (with Range and the
  recording refs), `history`, `git/log`, `git/branches`, `git/status`,
  `queue`, `settings` (GET), `prompts` (GET). `status` is cached 2 s. (`git/takes` and `git/diff`
  arrive in S3.4, `session-status` in S5.3.)
  `backend/server.py` reads `PORT`, builds the server on `127.0.0.1`, handles SIGTERM by shutting
  down. Git read routes call `repo.py` and `gitcmd.py` with a `project` id and the revision
  rules of Requirement 14.9.
- `app.json`: `backend` (`entryPoint`, `type`, `port`, `healthCheck`, `signedPrincipal`) and
  `permissions` (`api`, `storage`, `network: false`; `cron: true` waits for S5.1).
- Tests (server on port 0 in a thread, the gateway helper signing like the proxy): health needs
  no signature; every other route refuses a missing, stale (61 s), wrong-body, wrong-target and
  wrong-secret signature with 401; no secret in the environment refuses all; `X-Crew-Proxy` is
  accepted too; a path with `..`, `%2e%2e`, a slash, an unknown kind or a hidden name is 404;
  a recording ref with a bad folder is 404 and a valid one serves; a `project` that is a path or
  unknown is 404 and nothing is read; a revision of `-x`, `a..b`, `@{1}`, a space or a missing
  branch is 400 on every route that takes one; a body over 1 MiB is 413; Range:
  `bytes=0-9` gives 206 with `Content-Range`, `bytes=5-` ok, `bytes=-5` ok, `bytes=999999-`
  416, `bytes=0-1,5-6` gives 200 whole file; `Accept-Ranges` is present; the scenes listing shows
  classes, sections, `approved` and `committed` flags and the dirty paths; `git/log` joins
  renders to commits; settings never contain the token; a
  recording listing marks `clip` for `<stem>-01.mp4`; when `kiro_crew` is importable the
  signature and principal functions agree with `kiro_crew.apps.proxy_auth` for 20 random inputs.
- Done when: `CHECK` and `MANIFEST` pass.

### S2.2 Backend owner routes

- [x] Done
- Size: L. Requires: S2.1. Covers: 4.8, 11.8, 11.9, 11.11, 14.3, 14.7, 15.2 (the revert route), 18.7, 18.8 (create a repo, commit outside changes, revert a commit, push).
- Files: additions to `routes.py`, `render.py` (the dashboard job registry reuse),
  `tests/test_backend_routes.py`, `tests/test_backend_owner.py`, `tests/test_backend_git.py`.
- Routes: `POST /render` (with `commit_first`), `POST /approve`, `POST /revert`, `POST
  /projects`, `POST /git/commit`, `POST /git/revert`, `POST /git/push`,
  `PUT /settings`, `PUT /prompts`, `GET /render/current`. The owner check is one decorator that
  reads the principal from `proxyauth` and answers 403 `owner_only` for anything but
  `owner-session`. `POST /render` records the digest approval, then starts the job through
  `render.Jobs`, answers 202. `POST /approve` computes the digest of a scene and its imports at a
  revision with the git reader of S1.5. `PUT /settings` ignores an unchanged `vm_token` marker
  (`{"set": true}`) and writes a new one only when a string is sent.
- Tests: for each owner route, the five principal kinds (`owner-session` passes; `agent-tool`,
  `app-token`, `none`, and a missing or forged header get 403, and the action did not happen:
  no history line, no settings change, no commit or branch change in the temp repo, the fake desk
  saw no call); a second render while one runs is 409; a render with `allow_render` off is 403
  `disabled` (JSON `code`), writes no approval; a render of a dirty tree is 409 `dirty_tree`
  without `commit_first` and with it makes one commit `edits outside art98 (1 files)` and then
  renders; rendering approves the digest, and `art98_render` by tool then works with
  `render_approval: owner`; `POST /approve` for a branch tip (a branch the test makes) lets the tool render that content
  and a one-line edit asks again; revert calls the desk once; `git/revert` adds a commit and
  refuses a merge commit; `git/push` pushes one branch to the bare test remote, answers
  `no_remote` when `remote_url` is empty, and never accepts a force flag, an extra ref or a
  non-registered project; creating a project twice is 409; `PUT /settings` all-or-nothing,
  rejects an unknown `desk` and an unsafe `remote_url`; prompts over 64 KB refused; the render
  job finishes and `render/current` shows the last result.
- Done when: `CHECK` passes.

### S2.3 VNC reader and the live route

- [x] Done
- Size: L. Requires: S2.1. Covers: 12.1 to 12.5, 12.7 (server side).
- Read first: the plugin's `vnc.py` is the model; rewrite rather than copy, keeping the protocol
  handling.
- Files: `art98_crew/vnc.py`, `live.py`, a route in `routes.py`, `tests/fake_vnc.py`,
  `tests/test_vnc.py`, `tests/test_live.py`.
- `vnc.py`: `Watcher(address)`, `frame(since)`, `close()`, as in design.md "Live view". The
  address must be loopback (`127.0.0.0/8` or `::1`); anything else raises `bad_arguments`.
- `live.py`: `frame(since)` choosing VNC, screenshot or demo, the PNG CRC version counter, the
  5 s cache of the VNC address from `status()`, headers.
- Tests: the fake RFB server sends a 16x8 frame; the watcher's PNG decodes to those pixels
  (compare to `zlib`-decoded rows); a resize makes a new version; a refused password security
  type gives an error and a retry no sooner than 5 s; the client sent only the handshake, a
  `SetPixelFormat`, a `SetEncodings` and `FramebufferUpdateRequest` messages (assert on message
  type bytes: never 4 or 5); idle stop after 30 s (monkeypatched clock) closes the socket;
  an oversize screen is refused; a 1 MiB+ skipped message is refused; `vnc_address` outside
  loopback is refused; `live.frame` with VNC unavailable and a `busy` desk gives 503 `busy`;
  `since` equal to the version gives 204; the screenshot path never waits (the fake asserts
  `wait == 0`); demo gives source `demo`.
- Done when: `CHECK` passes.

### S2.4 UI foundation: CSS, helpers, components, pure logic

- [x] Done
- Size: L. Requires: S2.1. Covers: 13, 11.11 (logic), 12.5 (poller logic).
- Files: `ui/art98.css`, `ui/lib/h.mjs`, `api.mjs`, `win98.mjs`, `live.mjs`, `format.mjs`,
  `ui/test/format.test.mjs`, `ui/test/live.test.mjs`, `tests/test_ui_static.py`,
  `tests/test_ui_node.py`.
- `art98.css`: the tokens and parts in design.md "Windows 98 look". Class names start `a98-`.
  No `url(`, no `@font-face`, no host variables.
- `h.mjs`: `React`, `sdk`, `h`, `useAppApi` re-exports from `window.__kirocrew_modules`; `api.mjs`:
  `get`, `post`, `put`, `raw`, `errorText(e)` (reads `AppApiError.body`), `blobUrl(path)` with a
  size cap.
- `win98.mjs`: `Window`, `TitleBar`, `MenuBar`, `Btn`, `Tabs` (role `tablist`, arrow keys),
  `Sunken`, `Field`, `Check`, `Select`, `StatusBar`, `Dialog`, `Icon` (the icon set), `Progress`.
  `live.mjs`: `LiveView` (poller using `nextFrameDelay`, blob URL management, revoke on unmount,
  alt text with source and size, the 503 overlay), `usePolling(fn, ms, enabled)` that honours
  `document.visibilityState` and `useAppInfo().active`.
- `format.mjs`: the pure functions in design.md "Pure logic".
- Tests: `format.test.mjs` and `live.test.mjs` under `node --test` (back-off doubles to 5000 and
  resets; 204 keeps the frame; 503 shows the reason; `checklist` orders and marks items;
  `renderButtonState` disabled while a job runs or `allow_render` is false, and reads "Commit and
  render" when the tree is dirty; `groupByCommit`
  keeps the order and joins renders to commits);
  `test_ui_node.py` runs them and skips when `node` is missing; `test_ui_static.py` (with node:
  `node --check` on every `.mjs`; always: every relative import resolves to a file, the
  modules read React and the SDK only from `window.__kirocrew_modules`, CSS has `--face: #c0c0c0`
  and the font stack, no `url(`).
- Done when: `CHECK` passes (node tests run if node exists; say in the report if they were
  skipped).

### S2.5 The dashboard page

- [x] Done
- Size: L. Requires: S2.2, S2.3, S2.4. Covers: 11 (all but 11.6's Compare and 11.7), 12.4, 12.7, 13.4.
- Files: `ui/index.mjs`, `app.json` (add `ui`), `tests/test_ui_static.py` (additions).
- Build the page in design.md "Page": window frame, menu bar, toolbar (Revert, Refresh, project
  selector), live view, tabs (Scenes, Recordings, History, Settings; the Takes tab is S3.4), status bar, the setup
  checklist, the source viewer dialog, the confirm dialogs (Revert, Revert this
  commit, Push), the dirty banner and "Commit and render", History by commit, `useNotify` on render end, polling rules.
  Owner-only actions show the 403 sentence from the backend in a message line. WHEN the project
  has no repo the Scenes tab shows "New scenes repo".
- `app.json`: add `ui` (`entry: "index.mjs"`, the page with route `/apps/art98`, label
  "Windows 98", icon `Monitor`).
- Tests: static checks only (the page is a default export function; it imports only from `./lib/`
  and the Crew modules; every `fetch`/`api` path starts `/apps/art98/api/`; no `innerHTML` or
  `dangerouslySetInnerHTML` anywhere in `ui/`; every `button` has text or an `aria-label`; every
  owner action's label appears: "New scenes repo", "Commit and render", "Revert this commit", "Commit changes", "Push"). A text file `docs/ui-walkthrough.md`
  lists what to click to see each state, for the owner's check. Run the page once in demo mode
  for a screenshot check: not possible here; leave to the owner's check.
- The Scenes tab shows each scene's approval state, and Render approves the digest as it starts
  (Requirement 11.8). The stand-alone "Approve" button for a branch tip is on the Takes tab (S3.4).
- Cut line: the Recordings blob fallback goes first.
- Done when: `CHECK` and `MANIFEST` pass.

### S2.6 Side-panel tab

- [x] Done
- Size: S. Requires: S2.5. Covers: 12.6.
- Files: `ui/panel.mjs`, `app.json` (add `contributes.panelTabs`), `tests/test_ui_static.py`
  (additions), `tests/test_manifest.py` (additions).
- `panel.mjs`: a compact window with `LiveView`, the one-line status, Revert with confirm. Label
  from `useAppInfo().session`. It uses the same modules as the page.
- Tests: the manifest entry is valid (id, label and entry lengths; at most 8 panel tabs); the
  module default-exports a function; it imports only from `./lib/` and the Crew modules.
- Done when: `CHECK` and `MANIFEST` pass.

### S2.7 Docs and close Sprint 2

- [x] Done
- Size: M. Requires: S2.6. Covers: 16.5 (Sprint 2 part), 17.2.
- Files: `README.md`, `docs/security.md`, `docs/manual-check.md`, `docs/ui-walkthrough.md` (from
  S2.5), `skills/art98-setup/SKILL.md` (one row), `tests/test_readme.py` (the sprint list constant).
- README: the dashboard in six sentences (the tabs, the live view, the side-panel tab, what Render
  does, what is owner-only); the Settings tab as the second way to set the token (write-only);
  the approval flow now that it exists (Render on the page approves that script's digest, then a
  chat render of the same content works; a changed script asks again); the Push button and
  `remote_url`; new codes and rows in the troubleshooting table.
- `docs/security.md`: the owner principal and what a signed backend request is; the owner-only list.
- `art98-setup` skill: the pushing row now says "the owner presses Push on the page" (the agent
  still never pushes). `art98_help("setup")` returns it.
- Hand checkpoint: the backend once in demo mode (`ART98_APP_DATA=$(mktemp -d) ART98_DESK=demo
  PORT=0 KIROCREW_PROXY_SECRET=x python3 backend/server.py`); use the test gateway helper to call
  `/status`, `/live`, `/projects` and `/git/log`. Say what came back.
- Then do "Closing a sprint". Done when: `CHECK` and `MANIFEST` pass and the report is written.

### Sprint 2 demo check (no VM)

Starts from the Sprint 1 install with `desk` set to `demo`, `allow_render` true.

1. `git -C <repo> archive HEAD --prefix=art98/ | tar -x -C /tmp` again, then `kirocrew app update
   art98` (or disable and enable). Accept the trust dialog if it asks again. Expect: "Windows 98"
   in the sidebar; the app's backend healthy.
2. Open the page. Expect: the status area says desk `demo`; the live view shows the drawn desktop
   (source `demo`). In a chat ask Scene director to click somewhere; the live view shows the
   pointer move.
3. Scenes tab: the `hello` scene from the Sprint 1 demo is listed as committed, with its class and
   an approval state. "View source" shows the file.
4. Press Render on it (set `render_approval` to `owner` first). Expect: a message that the render
   starts at once, a running state, then a result; History shows its commit with the render and a
   GIF thumbnail; Recordings lists the clip under its commit.
5. Edit `scenes/hello.py` in the scenes repo by hand (add a blank line). Expect: the dirty banner
   and a "Commit and render" button. Press it: a commit `edits outside art98 (1 files)`, then the
   render.
6. History: "Revert this commit" on that commit, confirm. Expect: a new revert commit.
7. Open a chat and the side panel's "Windows 98" tab. Expect: the same live view and a Revert button.
8. Open the page through a link with `?token=` instead of your normal session and press Render.
   Expect: a sentence that it is owner-only.
9. Settings tab: change `live_interval_ms`; the token shows as set, never as a value.
10. With a scenes repo and `remote_url` set to a bare repo (`git init --bare /tmp/r.git`), press
    Push on a branch and confirm. Expect: `git -C /tmp/r.git branch` lists it.

### Sprint 2 manual VM check (the owner runs it; about 30 minutes)

Starts from the Sprint 1 check's setup. Kiro writes this into `docs/manual-check.md` in S2.7.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V2-1 | Re-export the app to `/tmp/art98` and `kirocrew app update art98`, accept the trust dialog | "Windows 98" in the sidebar; backend healthy. With `art98_dir` and the token set, the page's setup checklist is all green and the status shows VM paused, token set, art98 version and commit | |
| V2-2 | Settings tab: turn on `allow_render`, leave `render_approval` on `owner` | Saved; a sentence says what each gate does; the token field says "set", not the value | |
| V2-3 | Scenes tab: View source on the Sprint 1 scene, then Render | Source is what the agent wrote. Render answers at once; a running state shows with a queue position; History gets a commit with an `ok` render; Recordings lists `<sha12>/<name>.mp4` and `.gif`; `git status` in the repo is clean (Not verified 25) | |
| V2-4 | In a chat: "render it" (same content), then ask the agent to change the text and render | The first works at once (the page approved that digest). After the change `not_approved` again; after your Render on the page, History shows both commits with their renders | |
| V2-5 | Play a recording; seek back and forward | It plays and seeks. Note whether `<video>` played directly or through the blob fallback (Not verified 6) | |
| V2-6 | Live view with no VNC override | Source `screenshot`; during a render it shows "busy" over the last frame | |
| V2-7 | Restart the VM with the VNC override (`art98 vm stop`, then `start`), reload the page | Source `vnc`; the view keeps moving during a render. Note whether `vnc` is found without `vnc_address` (Not verified 2, 10) | |
| V2-8 | In a chat, open the side panel and "Open the Windows 98 desktop" | The tab shows the same live view; Revert works (Not verified 4) | |
| V2-9 | Open the page through a `?token=` link instead of your normal session | Render, Revert, git buttons and Settings writes say they are owner-only (Not verified 9) | |
| V2-10 | Edit a scene by hand in an editor (add a blank line) | The Scenes tab shows the dirty banner; a chat render answers `dirty_tree`; the button reads "Commit and render". Press it: a commit `edits outside art98 (1 files)` and then the render | |
| V2-11 | History: "Revert this commit" on one commit | The revert is a new commit; `git reflog` shows no reset | |
| V2-12 | Scenes tab: "New scenes repo" (or set `scenes_repo`) | The repo exists with one commit | |
| V2-13 | Set `remote_url` to a bare repository path (`git init --bare /tmp/r.git`), then Push a branch | A confirm dialog names the remote and the branch; afterwards `git -C /tmp/r.git branch` lists it. With `remote_url` empty there is no Push button. Try an https remote later if you want (Not verified 23) | |
| V2-14 | The toolbar's Revert, after a chat has opened Notepad | A confirm dialog; the desktop goes back to the stock one | |

---

## Sprint 3: Takes and the Studio bot

**Goal.** The owner compares alternative takes on branches (in chat and on the dashboard) and lets
a Studio bot write, render and report weekly shorts, with the owner pressing "Use this take".

**Starts from.** The end of Sprint 2: the page and the side-panel tab work, the owner routes exist.

**Requirements covered.** 1.9 (the Studio bot file), 9, 10.1 and 10.3 (studio worker and skill),
10.7 (part), 11.6 (Compare), 11.7 (Takes), 14.9 (diff cap), 18.8 (use a take), 19.2 to 19.8, 21,
and the README parts of 21.6, 21.7.

**Adds to `app.json`:** the agent `art98-studio-worker`, the skill `art98-studio`, and the tool
names of this sprint to `mcpServers.desk.autoApprove` (only the read-only ones: `art98_takes`,
`art98_diff`, `art98_contact_sheet`). The desk server goes from 16 to 22 tools: `art98_branch`,
`art98_switch`, `art98_takes`, `art98_diff`, `art98_combine`, `art98_contact_sheet`.

**Leaves out:** the Request desk (Sprint 4); the frame-check bot (S5.4).

### S3.1 Branch, switch, takes and diff

- [x] Done

- Size: M. Requires: Sprint 1. Covers: 19.2 to 19.8, 14.9 (tool side), 18.8 (tool side).
- Files: `art98_crew/deliver.py`, additions to `repo.py` and `tools.py`, `tests/test_takes.py`,
  `tests/test_worktree_resolution.py`.
- Tools: `art98_branch`, `art98_switch`, `art98_takes`, `art98_diff` as in design.md "Takes" and
  "Tools". `deliver.copy_to_cwd(src, name)` implements the rules of Requirement 19.6.
- `art98_takes` finds takes by name (`take/*`, `*/take-*`) and the Bot's branches (`crew/*` by the
  `member_branch_prefix` shape: any branch with two or more slashes whose first part is the
  prefix of the current branch), and joins each head to the history by commit.
- Tests: from a main checkout and from a linked worktree (the `git_env` helper): `art98_branch`
  makes `take/a` from `main` in the first and `<prefix>/<bot>/take-a` in the second, from a
  clean tree only, `exists` on a second call, `base` must exist; `art98_switch` refuses a dirty
  tree and a branch checked out elsewhere with git's sentence, and never creates; saves on two
  takes in turn leave two branches with one commit each beyond `main`; `art98_takes` numbers
  (ahead, behind, numstat) match `git` run by the test, the excerpt is capped at 60 lines and
  4000 characters, recordings join by commit; `art98_diff` caps at 200 KB and refuses `-x`,
  `a..b` as a revision argument, `@{1}`, a space and a missing branch; `copy_to_cwd` copies into
  `art98-out/` in a registered repo (ignored there) and outside any repository, and refuses in a
  foreign repository; `wrong_branch` for save and render; `test_worktree_resolution.py` runs the
  MCP server as a subprocess with its cwd in (a) the main checkout, (b) a subfolder of it, (c) a
  linked worktree, (d) a foreign repository, (e) a plain folder, and asserts the `project`,
  `worktree` and `branch` fields and that (d) is never written.
- Done when: `CHECK` passes.
- Also in this task: add the take workflow (when to branch, how a take is saved and rendered, how
  to read `art98_takes`) to `skills/art98-scenes/SKILL.md`, and the new read-only tools to
  `mcpServers.desk.autoApprove`. The skill test from S1.12 then covers the new names.

### S3.2 Combine

- [x] Done

- Size: M. Requires: Sprint 1. Covers: 9, 7.2 (refs).
- Files: `art98_crew/combine.py`, addition to `tools.py`, `tests/test_combine.py`.
- Port the plugin's `combine.py` as described in design.md "Combine". Inputs are recording
  refs (Requirement 7.2); the output is `recordings/combined/<name>`; the temporary file is
  `<stem>.part<suffix>` in `recordings/combined/`.
- Tests: argument checks (one input, a bad recording ref, output equals an input, existing output
  without `overwrite`, fade too long, size out of range); the built `ffmpeg` command for mp4 and
  gif (monkeypatched `subprocess.run`); `no_ffmpeg` when `shutil.which` finds nothing; with
  ffmpeg present: two `testsrc` clips of different sizes join, the output has the first clip's
  size and the summed duration within 0.2 s; fade shortens it by the fade; a gif is produced;
  a failing ffmpeg (a corrupt input) leaves no `.part` file and the inputs unchanged. Tests that
  need ffmpeg use `pytest.mark.skipif(shutil.which("ffmpeg") is None, ...)`.
- Done when: `CHECK` passes.
- Also in this task: one paragraph on `art98_combine` in `skills/art98-scenes/SKILL.md`.

### S3.3 The contact sheet

- [x] Done

- Size: S. Requires: S3.2. Covers: 21.8. Cut first inside this sprint.
- Files: `art98_crew/contact_sheet.py`, an addition to `tools.py` (`art98_contact_sheet`),
  `tests/test_contact_sheet.py`.
- `contact_sheet.py`: with `ffprobe` for the duration and `ffmpeg` (`select` of `count` evenly
  spaced frames, `scale` to a width that keeps the sheet at most 1600 pixels wide, `tile`), one
  PNG in memory, 2 to 12 frames, 30 s limit; `no_ffmpeg` when missing; the recording ref is
  checked as everywhere; no VM; no file left behind. The tool returns a text block (frame
  times) and an image block.
- Tests (skip without ffmpeg): a `testsrc` clip gives a PNG of the expected size; `count` below 2
  or above 12 is refused; a missing file is `not_found`; a path as the ref is refused.
- Done when: `CHECK` passes.
- Also in this task: one line on `art98_contact_sheet` in `skills/art98-scenes/SKILL.md`, and the
  tool name in `autoApprove`.

### S3.4 Takes and Compare on the dashboard

- [x] Done

- Size: L. Requires: S3.1, S2.5. Covers: 11.6 (Compare), 11.7, 14.9 (diff cap), 14.3 (use a take), 18.8 (use a take).
- Files: additions to `routes.py`, `ui/lib/diff.mjs`, `ui/test/diff.test.mjs`, additions to
  `ui/index.mjs`, `tests/test_backend_routes.py`, `tests/test_backend_git.py`,
  `tests/test_ui_static.py`, `tests/test_ui_node.py`.
- Routes: read routes `GET /git/takes` (the same function `art98_takes` uses, so the two cannot
  drift) and `GET /git/diff`; owner route `POST /git/use-take` (`repo.use_take`, fast-forward only).
  The revision rules of Requirement 14.9 apply to `git/diff`. A diff is capped at 200 KB and
  answered as text.
- `diff.mjs`: `diffLines` and a `DiffView` component that renders classified lines as text nodes
  (never `innerHTML`).
- Page: the Takes tab (each take branch and each Studio bot branch with its commits ahead of `main`,
  the last commit's subject, the diff stat and the newest GIF; for the chosen take, its diff (first
  400 lines) next to its GIF); the "Approve" button (records the digest of the take's scene and its
  imports at the branch tip, read from git, through the S2.2 route); "Use this take" with a confirm
  dialog that says it fast-forwards `main`; History's two-commit Compare (the diff beside the two
  GIFs).
- Tests: `git/takes` matches `art98_takes` for the same repo (the test makes the takes with the
  S3.1 tools); a diff over 200 KB is truncated and says so; a revision of `-x`, `a..b`, `@{1}`, a
  space or a missing branch is 400 on `git/diff`; `use-take` fast-forwards `main`, leaves the take
  branch in place, and refuses a diverged `main` and a dirty `main` with a sentence that says what
  to do; for `use-take`, the five principal kinds of S2.2 (only `owner-session` passes, and the
  others change nothing); `POST /approve` for a take's tip lets `art98_render` render that content
  and a one-line edit asks again. Node tests: `diffLines` classifies add, remove, hunk and context
  lines and counts them, and handles a diff with no trailing newline and a binary notice. Static:
  the labels "Approve" and "Use this take" appear, and `DiffView` uses no `innerHTML`.
- Cut line: History's Compare goes first; the Takes tab stays.
- Done when: `CHECK` and `MANIFEST` pass.

### S3.5 The bot-file builder and checker

- [x] Done

- Size: M. Requires: Sprint 1. Covers: 1.9 (builder), 21.1, 21.2, 16.1.
- Read first: design.md "The bot files". In Crew's source, read-only: `crewmate_bundle.py`
  (`read_crewmate_file`, `crewmate_import_params`), `change_card_catalog_plans.py`
  (`_import_preview`).
- Files: `tools/build_bots.py`, additions to `tools/check_manifest.py`, `tests/test_bots.py`,
  `tests/fixtures/bots/tiny/` (a minimal valid bot folder for the builder's own tests).
- `build_bots.py <folder>... [--check]`: builds `<folder>.kirobot` from a folder, deterministically
  (sorted names, fixed 1980-01-01 timestamps, deflate, mode 0644, no folder entries, JSON with a
  two-space indent and a trailing newline); copies `skills/<name>/SKILL.md` from the app's own
  skill folder when the bot folder's `skills/<name>/` has a file named `SKILL.md.link` (so the
  bot and the app never drift); enforces the caps of design.md and the rule that `agent.json`
  holds no `mcpServers`, no `skills`, and none of `allowedTools`, `autoApprove`, `permissions`;
  no `script` in any cron; `--check` rebuilds in memory and compares with the committed file.
- `check_manifest.py` gains: for each `bots/*.kirobot`, `read_crewmate_file` and
  `crewmate_import_params`, fail on any error code or any `not_imported` entry, and print the
  card's title, goal, number of crons and approval (`normal`) so a human can see what the card
  will say.
- `test_bots.py`: the tiny fixture builds twice to the same bytes; each cap is enforced (a 65 KB
  JSON part, a 33rd skill, a 17th cron, rules of 4001 characters, a 25-character name, an MCP
  server in `agent.json`, a `script` cron, a grant key); the reader of Crew accepts the output
  when `kiro_crew` is importable and the test checks `not_imported` is absent (and, as a
  guard, that adding `keyResults` makes it appear); zip entry names are only `kirobot.json`,
  `agent.json`, `rules.json`, `goals.json`, `crons.json`, `skills/...`.
- Done when: `CHECK` passes (and `MANIFEST` once a bot file exists, from S3.6).

### S3.6 The Studio bot

- [x] Done

- Size: L. Requires: S3.5, S3.1, S3.2, S3.3, S3.4. Covers: 1.9 (Studio file), 21, 10.1 (studio worker), 10.3 (`art98-studio`), 10.7.
- Read first: design.md "The Studio bot", "Takes", "The agent and the skills". Write the README
  steps as a separate file now, `docs/studio-bot.md`; S3.7 links it from the README and copies
  the click list.
- Files: `bots/art98-studio/kirobot.json`, `agent.json`, `rules.json`, `goals.json`,
  `crons.json`, `bots/art98-studio/skills/art98-studio/SKILL.md.link`, `bots/art98-studio.kirobot`
  (built), `skills/art98-studio/SKILL.md`, `agents/art98-studio-worker.json`,
  `docs/studio-bot.md`, `app.json` (add the worker agent to `agents` and the skill to `skills`),
  additions to `tests/test_bots.py`, `tests/test_agent.py`, `tests/test_skills.py`.
- `kirobot.json`: name `art98-studio`, a one-sentence description, `skills` naming `art98-studio`
  as `bundled`, `sender.label` `98artware-kirocrew`. `goals.json`: the goal of design.md, nothing
  else. `crons.json`: the two crons of design.md, `cron_expr` with five fields, no timezone (the
  card shows it; the owner's zone applies). `rules.json`: written out in full, at most 4000
  characters, with every point of design.md "The Studio bot" Rules, in the order given, in plain
  sentences, the `Scenes repo:` and `Branch:` lines shown as an example. No credential-looking
  string (run Crew's `needs_redaction` in the test when importable).
- `skills/art98-studio/SKILL.md`: front matter (`name`, `description`, `triggers`, `always:
  false`), the three briefs as fill-in text (each starts with the two lines), the take workflow
  with the tool names, the check-in format with a worked example, the handling of every code
  (`not_approved`: report the digest and stop; `dirty_tree`; `wrong_branch`; `stale_capture`;
  `busy`; `disabled`), the three-round limit, and the rule that the owner presses "Use this
  take". Python blocks (if any) pass the S1.12 checks.
- `agents/art98-studio-worker.json`: design.md "Agents" with the prompt written out (about 20
  lines).
- `docs/studio-bot.md`: the eight clicks of design.md "What the owner clicks", each with the exact
  label, what the card or page shows and what to do if it does not; the risks list; the
  one-sentence chat message that makes the bot propose milestones; a table of the codes a worker
  may report and what the owner does.
- Tests: the built file equals the committed one; the card parameters (when `kiro_crew` is
  importable) have goal, rules, two crons, one carried skill and no `not_imported`; the rules
  contain the strings `Scenes repo:`, `Branch:`, `session_create`, `never`, and none of `push` as
  a thing to do; the skill in the bundle equals `skills/art98-studio/SKILL.md`; the worker agent's
  tools are exactly `@art98:desk` and `thinking`, its `allowedTools` hold only tools that exist
  in the registry, and none is a drive tool; the skill's three briefs each name only tools in
  the `desk` profile (parse the backticked `art98_...` names and compare with the registry);
  `art98_help("studio")` returns the skill text; an end-to-end test with the fake desk in temp
  repos plays the worker flow: a linked worktree, `art98_branch`, two saves with `branch`,
  `art98_render` (fake CLI), `art98_takes` showing the commit, the diff excerpt and the GIF, and
  `use_take` fast-forwarding `main` through the owner route.
- Done when: `CHECK` and `MANIFEST` pass.

### S3.7 Docs and close Sprint 3

- [x] Done

- Size: M. Requires: S3.6. Covers: 16.5 (Sprint 3 part), 17.2, 21.6, 21.7.
- Files: `README.md`, `docs/security.md`, `docs/manual-check.md`, `docs/ui-walkthrough.md`
  (Takes and Compare), `tests/test_readme.py` (the sprint list constant, and the click labels of
  `docs/studio-bot.md`).
- README: the tools table (22 tools); the Takes tab; **"The Studio bot" with the exact clicks**
  (copied from `docs/studio-bot.md`, so a reader needs one file: Import from file, Add abilities,
  Workers at once 1, Weekly report, and the rest of the eight clicks); a link to
  `docs/studio-bot.md`; new codes in the troubleshooting table (`not_fast_forward`, `exists`,
  `wrong_branch` and the rest the new tools can return).
- `docs/security.md`: what a Studio bot's worker can and cannot do (Crew's default tools on its
  worker, the approval cards in Normal mode, never push, never use a take).
- Hand checkpoint: `python3 tools/build_bots.py --check bots/art98-studio` says it matches;
  `MANIFEST` prints the card (title, goal, two crons, approval `normal`); the demo server lists 22
  tools. Say what came back.
- Then do "Closing a sprint". Done when: `CHECK` and `MANIFEST` pass and the report is written.

### Sprint 3 demo check (no VM)

Starts from the Sprint 2 demo setup (`desk` `demo`, `allow_render` true, `render_approval` `owner`).
The bot steps use Crew's chat model and cost credits.

1. Update the app as in Sprint 2 step 1. Chat with Scene director: "Make a second take of the hello
   scene with a different ending." Expect: a branch `take/<name>` (the result says so), a save on
   it, no change on `main`.
2. Open the Takes tab. Expect: the take with its commits ahead, the diff stat and its diff.
   Press Approve, ask the director to render the take, expect a render and its GIF beside the diff.
3. Press "Use this take" and confirm. Expect: `git log main` in the scenes repo now holds the
   take's commits; the take branch still exists.
4. History: tick two commits and press Compare. Expect: their diff beside the two GIFs.
5. Ask the director: "Join the last two recordings into one video." Expect (with ffmpeg
   installed): a file under `recordings/combined/`. "Show me a contact sheet of it." Expect a grid image.
6. Create the scenes repo from the Scenes tab if the project has none. Bots, "Import from file",
   choose `bots/art98-studio.kirobot`. Expect: a card with the name `art98-studio`, the goal, the
   rules, two paused schedules, "Skills it brings: art98-studio", Approval Normal, nothing under
   "Not brought over". Confirm.
7. Edit the bot, Abilities, Add abilities, pick `art98-studio-worker`. Expect: the preview lists
   `art98:desk`. In Profile, set Workers at once 1. Ask the bot: "The scenes repo is at <path>.
   Propose milestones for your goal." Approve the cards. Ask it for "this week's short, two
   takes". Expect, with the fake desk: two branches under `crew/art98-studio/`, a GIF per take
   in History, and a check-in message with the diff and the GIF. Press "Use this take" on one.

### Sprint 3 manual VM check (the owner runs it; about 25 minutes)

Starts from the Sprint 2 VM setup (VM up, `art98_dir` and the token set, `allow_render` on).
Kiro writes this into `docs/manual-check.md` in S3.7.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V3-1 | Ask the agent for an alternative: "make a second take of that scene with a different ending" | `art98_branch` makes `take/<name>`; the save lands on it (`git -C <repo> branch`); render it (approve if asked). The Takes tab lists it with a diff on the left and its GIF on the right | |
| V3-2 | In the Takes tab press "Use this take" | A confirm dialog says it fast-forwards `main`; afterwards `git log` shows the take's commits on `main` and `take/<name>` still exists. Press it for a take whose `main` has moved: a refusal that says what to do | |
| V3-3 | History: tick two commits and Compare | The diff sits beside the two GIFs | |
| V3-4 | Bots, Import from file, choose `bots/art98-studio.kirobot` | An import card: name `art98-studio`, the goal, the rules, two schedules (paused), "Skills it brings: art98-studio", Approval: Normal, no "Not brought over". Confirm it (Not verified 19) | |
| V3-5 | Edit bot (pencil), Abilities, Add abilities, pick `art98-studio-worker` | The preview lists the `art98:desk` server (and, if it works, the skills; Not verified 17). Add | |
| V3-6 | Profile, Settings: Workers at once 1; permissions stay Normal; Heartbeat off | Saved | |
| V3-7 | In the bot's chat: "The scenes repo is at <path>. Propose milestones for your goal: ..." | A goal card (approve) and a milestones card (approve) appear. Under Goals turn on Weekly report; under Schedules resume the two imported schedules | |
| V3-8 | "Start this week's short. Ask for two takes." | The conductor opens a writer worker. In that worker's first tool result `art98_status` shows `worktree: "linked"` and a branch starting `crew/art98-studio/` (Not verified 16). `git -C <path> worktree list` shows a worktree under the bot's workspace `worktrees/art98-studio/`. Approval cards appear for tool calls (Normal mode); approve them (Not verified 18: commits work) | |
| V3-9 | Let the takes finish | Two branches (`crew/art98-studio/take-...-a` and `-b`), one worker at a time; a render of an unapproved scene reports `not_approved`; press Approve on the Takes tab and tell the bot; the renderer worker finishes; History shows each commit with its GIF | |
| V3-10 | Run the check-in now (Schedules, run "Studio check-in", or say "post this week's check-in") | The chat shows per take: branch, commit, `+N -M` per file, one sentence, and the GIF. Record whether the GIF shows inline (Not verified 20). The Takes tab shows the real diff beside the GIF | |
| V3-11 | Press "Use this take" on one | `main` fast-forwards; the other take stays a branch. The bot did not merge, push, reset or rebase (`git reflog`; no Crew card for them) | |
| V3-12 | Ask the director: "join the two takes' recordings into one video", then "show me a contact sheet of the first" | A file under `recordings/combined/` that plays; a grid of evenly spaced frames in the chat | |

---

## MVP round (before Sprint 4)

**Goal.** The installed app worked in tests but failed in a real Crew gateway (every call 404),
and the owner asked for a better name, chat beside the desktop, one proper place for settings, and
a render path that does not need a VM on this machine. This round applies the recommendations of
the owner's review, plus two additions: settings (B) and rendering on a 98artware-server (C).

**Starts from.** The end of Sprint 3, green.

**Requirements.** New: 24 (settings in one place, secrets stored apart), 25 (render server). Changed:
4, 8, 11, 12, 13 (frozen), 14 (route prefix, error codes) and 5 (live desktop without a VM).
See "Changed while building" in design.md for each design change.

**Leaves out:** the embedded chat (S5.6), the clean install (the owner's), everything in Sprints 4 and 5.

Each task ends with the tests and `ruff` green. Run the UI tests with `node --test ui/test/*.test.mjs`
(Node 24 does not take a folder).

### M1 Route prefix

- [x] Done

- Size: S. Covers: 14 (route table).
- `Router(prefix="/api")` prepends the prefix in `add`; `/health` stays outside. `tests/gateway.py`
  sends `/api/...` for every call. A bare `/status` answers 404. A static test pulls every
  `api.get/post/put/raw("...")` path out of `ui/` and checks that the route table answers it under
  `/api`.
- Done when: the whole suite passes against the prefixed table.

### M2 Errors that say what to do

- [x] Done

- Size: S. Covers: 11 (errors), 12.6.
- Code `no_route` (404) naming the method and the path. One connection banner in the page and the
  panel (`ui/lib/connection.mjs`): states `no_route`, `unauthorized`, `unreachable`, `disabled`,
  with the cause and what to do; the lists and the live view show a grey "waiting" line, not the
  error again. Every other error carries its area ("Scenes: ...", "Render: ..."). The panel no
  longer swallows errors.
- Done when: node tests cover each state and the area prefixes; a backend test covers `no_route`.

### M3 The name Artware98

- [x] Done

- Size: S. Covers: 1, 11, 12 (display strings only).
- Display strings only, as listed in the review: `app.json` (`displayName`, description start,
  page label, panel tab title and menu text), page and panel titles, the status row "art98 library",
  `render.py` approval text, `seed/repo/README.md`, README, docs, skills and the Studio bot's
  `rules.json`. Kept: the app id `art98`, tool, agent, skill and bot names, setting keys, `art98_dir`,
  the library, its CLI and the `X-Art98-*` headers. Pinned tests updated; `bots/art98-studio.kirobot`
  rebuilt with `tools/build_bots.py`; `.kiro/steering/product.md` and the spec titles say Artware98.
- Done when: `CHECK`, `MANIFEST` and `tools/build_bots.py --check` pass.

### M4 Chat beside the desktop

- [x] Done

- Size: M. Covers: 12.6, 15.1 (first row, pulled forward from S5.2).
- The side-panel tab grows tabs Live, Scenes, History (compact lists that fit a narrow column; the
  existing look). A Command Bar row "Talk to the Scene director" (`agent: art98-director`). An "Open
  chat with the Scene director" button on the page that calls `openChat`.
- Done when: node tests cover the panel tabs and the button; `MANIFEST` passes.

### M5 The look: freeze and park

- [x] Done

- Size: XS. Covers: 13.
- `.kiro/specs/art98-crew-app/after-mvp.md` holds the ideas. Requirement 13 says "built; no new look
  work until the MVP is done". The narrow panel uses the existing look (CSS rules only).
- Done when: the static CSS tests pass.

### M6 Director approvals, log volume, long calls

- [x] Done

- Size: M. Covers: 10, 14, 8.
- The director's `allowedTools` lists the read-only tool refs, as the Studio worker's does (a test
  compares it with `autoApprove`). The backend logs non-200 answers and one in 50 polls. `POST
  /revert` and `POST /git/push` start jobs (`GET /jobs/<id>`) that the page polls, so no call
  waits near Crew's 30 s proxy limit.
- Done when: backend tests cover the 202 and the job states; node tests cover the polling.

### M7 Settings in one place (B)

- [x] Done

- Size: L. Covers: 4, 24.
- One schema (`config.FIELDS`) with kind, default, range, group, how a change applies and secret
  flag; `setup.configSchema` in `app.json` is generated from it and a test compares them. Secrets
  (`vm_token`, `render_server_headers`) live in `data/secrets.json` (mode 0600), never in
  `config.json`, a result, a log line or the page; a plain value found in `config.json` is moved.
  `GET/PUT /settings` and `POST /settings/check` (checkout, scenes repository, VM, render server);
  a Settings tab with one Check button per group and a plain sentence for a failure; a restart
  note and `POST /restart` for the one setting that needs it (`art98_dir`, when another checkout is
  already loaded).
- Done when: tests prove no secret appears in `config.json`, in a response, in a log line or in an
  error.

### M8 Render on a 98artware-server (C)

- [x] Done

- Size: L. Covers: 25, 8.
- Setting `render_target` (`local` default, or `server`), `render_server_url`,
  `render_server_headers` (secret). `art98_crew/remote.py` (the client's ideas, not its file): no
  redirects, timeouts, error text, one file, the MP4 saved into the media folder under the scenes
  commit. Same job states, history and approval; `allow_render` is not asked for a remote render
  (no scene Python runs on this host). A scene with helper modules, or a section render, is
  refused with a clear message. The live-desktop tools answer "The live desktop needs a local
  art98 VM. Renders go to <host>." and the page shows the live view as "not available".
- Tests use a fake server in the test process: success, failure with an error, timeout, redirect
  refused, headers sent and never logged.
- Done when: those tests, `CHECK` and `MANIFEST` pass.

### M9 README, docs and close the round

- [x] Done

- Size: S. Covers: 16.5.
- README says what is shipped and how to keep tests and specs out of an installed copy (not moved
  yet). Docs: settings, render server, manual-check steps for the owner. Run `CHECK`, `MANIFEST`
  and the node tests; delete temporary files; do not commit.

### M10 MVP cleanup

- [x] Done

- Size: M. Covers: 13 (inside the frozen look), 24.
- Layout and wording only; no new feature. The page sits on Crew's background (no teal wrapper; teal
  stays in the guest's desktop inside the live view). The window is at most 1400 px; the live view
  keeps 4:3 and sits beside the tabs from 900 px of window width, else everything stacks. The menu
  bar, the fake window buttons, the status table, the bottom status bar and the "VM:" text are gone;
  one status strip (sunken panels with a coloured dot and words, `role="status"`) replaces them, on
  the page and, shorter, in the side panel. Help is a small link. Settings: a form capped at 720 px,
  a width class per kind of field, a plain label with the key in small grey text, and one short help
  sentence per field (from `config.FIELDS`, which now has a `label`). `GET /status` adds `jobs`
  (running revert and push) and `server_check` (the last render-server check).
- Correction (owner review): the VM item has four states only (running green, rendering amber,
  stopped grey, unknown grey or red when it blocks); no demo or remote-only state, and no VM item
  when renders go to a server. `desk` moves to a collapsed Developer group. A quiet
  "Artware98 on GitHub" link (and "art98 library") at the foot of Settings, from `ui/lib/links.mjs`.
- Done when: node tests pin the strip's state-to-colour mapping, the removed pieces, the field
  widths and labels, the four VM states and the link; static tests pin the CSS (no teal fill, capped widths); the backend test covers
  the two new status fields; `CHECK` and `MANIFEST` pass.
- [x] Layout fix from Crew 0.14.0: `.a98-main` gets `width: 100%; box-sizing: border-box`, and a static test requires a width on every `container-type` rule.

---

## Sprint 4: The Request desk

**Goal.** Other people ask a bot in chat (Slack, or a shared crew) for a short GIF from one of four
fixed templates, and each request waits its turn in the VM queue behind the owner's own renders.

**Starts from.** The end of Sprint 3: the bot-file builder, the queue, `copy_to_cwd`, the takes tools.

**Requirements covered.** 1.9 (the desk bot file), 10.1 (desk agent), 10.7 (templates), 15.7 (the
`requests` server), 20.3 (request limits at the tool), 22, and the README parts of 22.7, 22.8.

**Adds to `app.json`:** `mcpServers.requests` (started with `--profile requests`, four tools) and
the agent `art98-desk`.

**Leaves out:** everything in Sprint 5.

### S4.1 Request templates, the request desk and the `requests` server

- [x] Done

- Size: L. Requires: S1.11, S3.1. Covers: 22 (templates, tools, limits), 20.3, 15.7, 10.7 (templates).
- Read first: design.md "The Request desk", "Request templates". Read-only in art98:
  `docs/scenes/animations.md` and `core/art98/anim/__init__.py` for the names each template uses
  (`Notepad`, `TypeWithCursor`, `Dialog`, `Calculator` via `Win(command="calc.exe", ...)`,
  `Paint`, `Stroke`, `Backdrop`, `Close`, `Click`, `Keys`).
- Files: `art98_crew/request_templates.py`, `request_desk.py`, `templates/notepad-says.py`,
  `message-box.py`, `calculator.py`, `paint-doodle.py`, additions to `render.py` and `tools.py`
  (the `requests` profile tools), `app.json` (add `mcpServers.requests`), `tests/test_requests.py`,
  `tests/test_templates.py`, additions to `tests/test_help.py` and `tests/test_manifest.py`.
- `request_templates.py`: per template the id, title, field schema and validators of design.md,
  the limits, and `render_template(id, fields, ticket)` that makes `requests/<ticket>/`, copies the
  template to `scene.py`, writes `fields.json`, and returns the paths. `request_desk.py`: the
  six steps of design.md "The queue and the request, step by step", calling `render.run` with
  `source = "request"` (extend `render.run` for it: no repo, no approval, GIF options fixed, a
  `request_timeout_s` child timeout, scratch cleanup in a `finally`).
- Tools: `art98_request_templates`, `art98_request_scene`, `art98_request_status`, `art98_help`
  (topic `templates`), in the `requests` profile only. `server.py --profile requests` serves
  these four and nothing else.
- Templates: write the four against art98's docs. Each is self-contained, reads
  `fields.json` beside itself, uses a literal colour table of multiples of 8, makes at most 20
  seconds of video, and has the shape of design.md's example. If a name a template needs is not
  in `art98.anim.__all__`, change the template, not the pinned list, and say so in the report.
  Run no art98 code; the fake CLI runs the file under a fake `art98.anim` in tests.
- Tests: `test_templates.py` as in design.md "Testing" (the AST rules, the pinned names, each
  template built with a fake `art98.anim` from sample fields); `test_requests.py`: the
  `requests` profile lists exactly the four tools and `tools/call` of `art98_save_scene`, of
  `art98_render` and of every drive tool is an unknown-tool error; `disabled` without
  `allow_requests`, and `allow_render` alone does not enable requests; every validator with good,
  boundary and bad values (a 121-character text, a control character, `é`, a tab, leading space,
  an unknown colour, an extra field, a missing field, a number where text is expected, nested
  JSON); the injection strings (a triple quote, `{x}`, `%s`, `$(id)`, a backslash run, 10 KB)
  leave the copied scene byte-identical to the template and are stored only in `fields.json`;
  the render goes through the queue (a second request waits; `requester_busy` for the same
  requester; `queue_full` at `request_queue_max`; `rate_limited` at the hourly caps); the fake
  CLI runs the private copy and the scratch folder is gone afterwards, also after a failure and
  after a timeout; a GIF over 8 MB is `too_large`; `copy_to_cwd` copies when the cwd is in no
  repo and skips (with a note) in any repo; the history line has `source: "request"`, the
  template and the fields' digest and no commit.
- Cut line: `calculator` and `paint-doodle` go first (cut the files, the validators, the rule
  lines in S4.2 and the tests together, and say so).
- Done when: `CHECK` and `MANIFEST` pass.

### S4.2 The Request desk agent and bot

- [x] Done

- Size: M. Requires: S4.1, S3.5. Covers: 22 (agent, bot, docs), 10.1 (desk agent), 1.9 (desk file).
- Files: `agents/art98-desk.json`, `bots/art98-desk/kirobot.json`, `agent.json`, `rules.json`,
  `goals.json`, `crons.json` (an empty list), `bots/art98-desk.kirobot` (built),
  `docs/request-desk.md`, `app.json` (add the agent to `agents`), additions to `tests/test_bots.py`
  and `tests/test_agent.py`.
- `agents/art98-desk.json`: design.md "Agents", prompt written out (about 12 lines).
  `bots/art98-desk/rules.json`: every point of design.md "The Request desk" Rules, at most 4000
  characters, no credential-looking text. `goals.json`: its one sentence.
- `docs/request-desk.md`: the seven clicks of design.md, the reach table (Slack yes, Discord no,
  Telegram no, shared crew documented), the warning about Share Slack access, the Normal-mode and
  "Workers at once" advice, what the app guarantees and what it does not.
- Tests: `test_bots.py` and `test_agent.py`: the desk bundle is accepted by
  Crew's reader, has no cron and no carried skill, its rules name the four template ids and
  forbid shell and Python.
- Done when: `CHECK` and `MANIFEST` pass (`MANIFEST` now prints the desk bot's card too).

### S4.3 Docs and close Sprint 4

- [x] Done

- Size: S. Requires: S4.2. Covers: 16.5 (Sprint 4 part), 17.2, 22.7, 22.8.
- Files: `README.md`, `docs/security.md`, `docs/manual-check.md`, `tests/test_readme.py` (the sprint
  list constant and the click labels of `docs/request-desk.md`).
- README: **"The Request desk" with the exact clicks** (copied from `docs/request-desk.md`: Import
  from file, Add abilities, Workers at once, `!channel bot`, the rest of the seven), the reach
  table, the Share Slack access warning, the limits and their codes (`queue_full`,
  `requester_busy`, `rate_limited`, `bad_fields`, `too_large`).
- `docs/security.md`: what the templates protect and what they do not (Crew's default tools on a
  Bot's worker), and Share Slack access.
- Hand checkpoint: `python3 tools/build_bots.py --check bots/art98-studio bots/art98-desk` says
  both match; `MANIFEST` prints both cards; run the `requests` server once in demo mode and list its
  tools: exactly four. Say what came back.
- Then do "Closing a sprint". Done when: `CHECK` and `MANIFEST` pass and the report is written.

### Sprint 4 demo check (no VM)

Starts from the Sprint 3 demo setup. The demo desk does not run the template, so the GIF is a
stand-in; the real picture needs the VM (see the VM steps).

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

### Sprint 4 manual VM check (the owner runs it; about 20 minutes)

Starts from the Sprint 3 VM setup. Parts that need Slack say so. Kiro writes this into
`docs/manual-check.md` in S4.3. For the Slack parts: a Slack workspace with the Crew's Slack app
installed and a second person (or a second Slack account) to send requests.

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

---

## State pass (after the owner's walkthrough)

**Goal.** Fix the state problems found in `.lad/kiro/walkthrough-1.md`. Approvals are not touched:
no pre-allowed tools, no auto-approve, no trust change, no approval indicator; the owner approves
cards by hand.

### SP.1 One VM state, the scenes repo after the button, the director chat, the Request desk check, polling

- [x] Done

- `art98_crew/vmstate.py` names the VM state (running, rendering, stopped, unknown; `none` only
  when renders go to a server). `art98_status`, `/status`, the Settings VM check and the strip read it.
  The demo desk is `running`. "VM: busy" is gone; a revert or push shows in the job item and the VM
  tooltip names the holder.
- New scenes repo records the owner's repo in the registry (`by = owner`); `repo.owner_repo()` finds
  it, so the Check, the tabs and the agents see it with no setting and no restart.
- The director button opens `art98-director` through `openChat` with no `slotKey` (a new
  chat each time, no manifest permission).
- Follow-up: the button now passes `autoSend: false` and a draft message (no `slotKey`), because Crew
  opens a new draft chat only then; with `{ agent }` alone it kept the last chat. The agent name is the bare `art98-director`: the `art98--` form is only the registered filename and does not resolve.
- Request desk Check button (`requests` check); polling through `createPoller` (one run in flight,
  hidden tab paused, status every 2.5 s, an aborted live frame is not an error).
- Tests: `tests/test_state_pass.py`, `ui/test/status.test.mjs`, `ui/test/live.test.mjs`,
  `ui/test/page.test.mjs`.

## Walkthrough 2 fixes and demo removal

**Goal.** Retire the demo desk, and fix the bugs found in `.lad/kiro/walkthrough-2.md`. Approvals are
not touched. The tester's "renders are not on disk" is wrong: renders are in the app data folder
(`~/.kiro/crew/apps/art98/data/recordings/`), so it is not a bug.

### WF2.1 Demo desk removed, five walkthrough bugs fixed

- [x] Done

- No `desk` setting (`config.FIELDS`, the `developer` group, `app.json`, README, the page). A saved
  `"desk": "demo"` is ignored and the backend logs one line (`config.removed_desk_note()`). With no
  token or checkout the app shows the plain `unknown` state with what to set.
- `fake.py` moved to `tests/fake_desk.py` (`FakeDesk`, `FakeRenderer`, `FAKES`). Tests inject it
  through `Backend(...)` and `ToolContext(...)` factories; a stdio server under test starts through
  `tests/server_with_fake_desk.py`.
- Docs, skills, agents and the spec describe checks against the real art98 VM.
- B1: the New scenes repo registers the owner's repo as the default, and `repo.owner_repo()` finds the
  owner's newest repo even when an app-made repo is the registry default (and fixes the default).
- B2: the director prompt and the `art98-scenes` skill say: change only the named section, keep the
  rest byte-for-byte, render only that section when a full render of the parent exists, and ask
  before a full render.
- B3: every refusal names the Settings-tab label (`config.setting_label`), not a CLI command; the
  code is its own field; `not_approved` has the digest in its sentence; `stale_capture` and
  `no_capture` are plain sentences that say to ask the owner first.
- B4: rule: after a take the director returns to `main` unless the owner asked to keep working on
  it. A save says `committed_to`, and a save, `art98_branch` or `art98_switch` that lands on a take
  carries a `note` saying so (`repo.take_note`).
- B5: US10 says `recordings/combined/`.
- Tests: `tests/test_walkthrough2.py`, and the changed `test_config.py`, `test_gates.py`,
  `test_captures.py`, `test_render.py`, `test_art98_api.py`, `ui/test/*.test.mjs`.

---

## Engine-free status

**Goal.** Stop the status poll from reaching the container engine. Crew runs the backend with
NoNewPrivs=1, so every `service.status()` call that ran the engine produced an SELinux denial
(about 480 an hour at one poll every 2.5 s) and a desktop notification for each.

### EF.1 Status without the container engine

- [x] Done

- `Art98.status` calls art98's `service.status(settings, engine=_NoEngine(...))`. The stand-in raises
  art98's `ContainerError` on any use and starts no process, so the socket facts (running, busy,
  paused, snapshots, started_at) come through and nothing runs the engine.
- The engine-only facts (`vnc`, `container`, `image_stale`) are fetched only by
  `Art98.engine_check` with the real engine: never on a poll and never at backend start, only on the
  owner's explicit action (`POST /engine/check` from the Refresh button, and the Settings "Check The
  VM and art98" button). One check asks the engine once. The answer is cached in `art98_api`
  (`engine_facts()`); a failure (engine, OS or permission error) is cached too and not retried until
  the owner asks again. `vnc_address` still wins for VNC.
- `image_stale` and its warning appear only when the cached check found it. The desk status gains
  `engine: {checked, ok, at, error}`.
- Other paths checked: the live view address (`live.py`) reads `desk.status()`, so it is the same
  cached, engine-free status; `attach` (every desk action and every render child) does not call the
  engine in art98 (`_connect` reads the socket and opens channels); `settings_check` only runs the
  engine on the owner's button; `gates`, the render queue, the request desk and `vmstate` do not
  touch art98's status or the engine. Nothing runs the engine on a timer.
- Tests: `tests/test_art98_api.py` (a fake engine in `tests/fake_art98` that logs each call;
  polls make no call, the explicit check makes one status's worth, a failed check is not retried,
  the socket facts survive), `ui/test/page.test.mjs` (Refresh).

### EF.2 Agents ignore stale memory

- [x] Done

- The director, studio worker and request desk prompts and the four skills say that `art98_status` is the
  only source of truth for the VM, the desk and the scenes repo, and that there is no demo desk.
  Test: `tests/test_stale_memory.py`. Bots rebuilt with `tools/build_bots.py`.

### EF.3 Engine stand-ins must be callable

- [x] Done

- art98 runs the engine by calling it (`compose.run`: `engine(*command, *args, ...)`), and Python
  looks `__call__` up on the type, so `__getattr__` alone gave `TypeError` in `service.status`
  and every status answered "The VM status failed (TypeError)."
- `_NoEngine.__call__` raises the given `ContainerError` at once (no process). `_Probe.__call__`
  forwards to the wrapped engine and records a failure like its methods do.
- The fake art98 `status` calls the engine object itself (`engine("ps")`), so a stand-in without
  `__call__` fails the tests like the real library.
- Page: the backend already answered 200 with `vm: "unknown"` and a note, and the strip draws
  "VM: unknown" for it; "Loading status" only shows before the first answer. No separate page bug
  was found. Tests pin it (`ui/test/status.test.mjs`, `ui/test/page.test.mjs`).
- Tests: `tests/test_art98_api.py` (polls with the real call shape, a non-callable stand-in fails,
  the explicit check calls the engine, a failing art98 status gives the desk `unknown`).

---

## Help links

**Goal.** A new owner can tell how to set the app up: one docs page per part, and small grey links to them in the page.

### HL.1 Docs and links in the page

- [x] Done

- Docs: `docs/setup.md` (new: install and trust, the art98 checkout, the VM token, scenes, the status strip,
  the first chat, "If something is wrong" with one heading per strip message), `docs/render-server.md` (new:
  render target, address and headers, Check Rendering, the VNC tunnel), `docs/ui-walkthrough.md` (stale `desk`
  step fixed, a "Help links" section), `docs/studio-bot.md` and `docs/request-desk.md` (a link to setup), README
  "Docs" list.
- Links: `ui/lib/links.mjs` builds every URL as `${APP_REPO_URL}/blob/main/docs/<file>#<anchor>` (`HELP`, `DOCS`,
  `docUrl`, `helpUrl`); `ui/lib/helplink.mjs` draws the small grey link (`target="_blank"`, `rel="noopener noreferrer"`).
  Added at: each Settings group header, the status strip items that are red or missing (a "?" in the cell;
  not in the side panel's strip), the problem line and the setup list on the page, the empty Scenes, History,
  Recordings and Takes tabs (Takes also names the Studio bot), and the Help dialog (an index of every doc and
  the version). The side panel has only a Help link to the README's Docs list.
- Tests: `ui/test/links.test.mjs` (every file and heading exists in docs/, README lists every doc),
  `ui/test/page.test.mjs` (each group's link, the Help index, the strip mark, the panel's single link).

## Recordings player

**Goal.** A recording plays in a proper centred section, and the list beside it reads as one row per render.

### RP.1 The "Now playing" section and the Recordings list

- [x] Done

- `ui/lib/sections.mjs`: `PlayerSection` (a `fieldset.a98-group` whose legend is "Now playing: <file>", the
  `Player`, and a caption with scene, commit short id and message, time, size, the Download link and a Close
  button). `Player` wraps the media in `.a98-video-box`, whose inline `aspect-ratio` is 4 / 3 until
  `loadedmetadata` (or the GIF's `load`) gives the real size. `RecordingsTab` is the section above a
  "Recordings" group box; `Gif` (Takes and Compare) uses the same section without Close.
- `ui/lib/format.mjs`: `pairRenders` joins the MP4 and GIF of one render into one row.
- `ui/art98.css`: `.a98-now-playing`, `.a98-video-box`, `.a98-media-note`, `.a98-row-selected`.
- Tests: `ui/test/page.test.mjs` (legend, caption, Close, marked row, aspect ratio), `ui/test/format.test.mjs`.

## Settings cleanup

**Goal.** Every setting left changes something a person using the app would notice.

### SC.1 Remove, fold and rename settings

- [x] Done

- Removed: `record_fps`, `launcher`, `screenshot_after`, `gif_fps`, `gif_scale_pct`, `gif_colors`. The launcher is
  detected (`render.detect_launcher`: uv when on PATH, else python) and the Rendering check names it.
  `gif_quality` (small, medium, large) replaces the gif numbers on the local and render-server paths.
- Page: `Field.fold`; "Limits" (Request desk) and "Advanced" (`client_dir`, last) are closed `<details>`.
  Labels: "Scenes folder" (`scenes_root`) and "Use an existing repository (optional)" (`scenes_repo`).
- Old values: ignored, one log line from `config.migrate_removed()`, old gif values mapped once to the nearest
  `gif_quality` when it is not saved.
- Updated: `config.FIELDS` and `GROUPS`, `app.json`, README table, `docs/setup.md`, `render-server.md`,
  `ui-walkthrough.md`, the `art98-setup` skill, requirements 8, 13 and 31, design settings table.
- Tests: `tests/test_config.py`, `test_settings.py`, `test_render.py`, `test_requests.py`, `test_tools.py`,
  `test_backend_owner.py`, `ui/test/page.test.mjs`.

---

## Takes into Recordings

**Goal.** The owner has fewer tabs: a take is a branch of Recordings, every recording leads to its script and every script to its recordings.

### TR.1 Rename Scenes, fold Takes into Recordings, link scripts and recordings

- [x] Done

- Rename: the tab is "Scene Scripts" on the page and in the side panel (ids stay `scenes`). The toolbar's
  repository picker has a visible label, "Scenes repo:". Docs, README, user stories, the `art98-studio` skill and
  the render refusal sentence say "Scene Scripts tab".
- Takes tab removed (page and side panel). `RecordingsTab` groups by branch (`format.groupByBranch`): the default
  branch first, then each take from `GET /git/takes`, then commits the log does not list. Each take heading has
  **Compare with main** (diff from the fork point via `diff.mjs`, beside the take's GIF), **Approve** and **Use this
  take** (same confirm, same guard text). Backend routes unchanged.
- Each recording row: **Play**, **GIF**, **View script** (the scene at that commit, `GET /scenes/<name>?project=&ref=`
  through `git show`; the route already took `ref`, now tested) and **Try a variation** (`links.variationChatOptions`:
  agent `art98-director`, `autoSend: false`, draft "Make a new take from commit <short id> (<scene>): ").
- Each Scene Scripts row has **Recordings**: the Recordings tab narrowed to that scene, with a "Show all recordings" link.
- Updated: `docs/ui-walkthrough.md` ("Takes in Recordings", help anchor `takes-in-recordings`), `studio-bot.md`,
  `setup.md`, `manual-check.md`, `security.md`, README, `user-stories.md` (US1a, US1b, US4), `art98-studio` skill (the bot
  is rebuilt with `tools/build_bots.py`).
- Tests: `ui/test/page.test.mjs`, `tests/test_backend_routes.py` (`ref`), `tests/test_readme.py`, `tests/test_walkthrough2.py`.

---

## Scenes storage

**Goal.** Nobody sees a repository, a branch, a checkout or a dirty tree. Scenes are "versions" and "takes", kept in one repository the app makes in its own data folder.

### SS.1 One repository in the data folder, takes as linked checkouts

- [x] Done

- One repository: `<data>/scenes`, made on the first save or the first page load (`repo.ensure_project`). `repo.resolve`
  no longer looks at the working folder, `scenes_root`, `scenes_repo` or the registry; it returns that repository, or a
  checkout of it when the working folder already is one (a Bot's checkout). Removed: the cwd-digest folder, the
  four-source search, `owner_repo`, `planned_path`, adoption of a named repository, the Scenes folder and Use an
  existing repository settings (saved values ignored, one log line from `config.migrate_removed`), the check for
  `scenes_repo`, `POST /projects`, **New scenes repo**, the repository picker.
- The main checkout stays on `main`: `art98_switch`, `repo.switch`, `repo.create_branch` and the `switch` entry of the git
  allowlist are gone, and so is every `branch` creation form.
- A take is `git worktree add <data>/takes/<name> -b take/<name> <from>` (`repo.start_take`; a Bot's take is
  `<prefix>/<bot>/take-<name>` in `takes/<prefix>.<bot>.take-<name>`). `art98_save_scene`, `art98_render`,
  `art98_read_scene`, `art98_media`, `art98_diff` and `art98_contact_sheet` take an optional `take` (default main);
  `art98_branch` became `art98_new_take(take, from)`. The `wrong_branch` guard stays on save and render (`branch`).
- Renders run in the take's own checkout, so section captures, absolute state paths and the stale-capture check are as before.
- Nobody but the app writes in these checkouts: a save, a render, a revert and a use reset leftover edits in the scene
  folders (`git restore` and `git clean` on `scenes`, `states`, `assets`; ignored files stay) and log one line. `dirty_tree`,
  `would_lose_changes`, the dirty banner, **Commit changes**, **Commit and render**, `POST /git/commit` and
  `repo.commit_outside_changes` are gone.
- One lock for the whole repository (`art98.lock` in the common git folder, `repo.repo_lock`), taken by saves, renders
  (the reset), takes, use, discard, revert and push.
- **Use this take** merges in the main checkout (fast-forward, else `merge --no-edit -m "Use take <name>"`; a conflict aborts
  and answers `merge_conflict`), then removes the take's checkout and keeps the take. **Discard take**
  (`POST /git/discard-take`, a confirm on the page) removes the checkout and the take.
- Existing repository is the Advanced setting **Sync with a git remote** (`remote_url`, the push remote). The app never
  commits into a repository of the owner's.
- Migration, once (`repo.import_old_repos`, marker `scenes-import.json`): the repositories of the old registry and the one named
  in the old `scenes_repo` are fetched from their local folder: the main version becomes the take `imported-<folder>`,
  each `take/<x>` becomes `<folder>-<x>`. One log line each. The old folders are not changed.
- Words: tool descriptions, `ToolError` sentences, `agents/`, `skills/`, the Studio bot (rebuilt with `tools/build_bots.py`),
  README, `docs/`, user stories and the page say version and take. The field names `branch` (the guard, result fields) stay.
- Updated: `art98_crew/{repo,gitcmd,paths,config,scenes,render,media,routes,tools,settings_check,http_server}.py`,
  `backend/server.py`, `app.json`, `ui/index.mjs`, `ui/lib/{sections,panel_views,format,settings,links}.mjs`.
- Tests: `tests/test_repo.py`, `test_gitcmd.py`, `test_takes.py`, `test_backend_git.py`, `test_captures.py`, `test_render.py`,
  `test_tools_scenes.py`, `test_bots.py`, `test_worktree_resolution.py` and the others that named the removed settings;
  new `tests/test_scenes_storage.py`; `ui/test/page.test.mjs`, `format.test.mjs`.

---

## Tests 1: fixtures

**Goal.** Phase 1 of 3 of the test refactor (fixtures, then groups, then removing the pointless tests). Setup moves into
fixtures; no test is renamed, moved between files or removed, and each still checks what it checked.

### T1.1 Tests 1: fixtures

- [x] Done

- Shared fixtures in `tests/conftest.py` (function scope; none is session scope, because every one touches the per-test
  data folder or `tmp_path`): `write_config`, `tool_context`, `render_context`, `fake_context`, `mcp_client`,
  `saved_scene`, `fast_vnc`, `fast_queue`, `fast_remote`, `fake_rfb`, `vnc_watcher`, `fake_desk`, `default_cfg`.
  Next to the helper they wrap: `new_repo`, `new_bare`, `new_worktree` (`git_env.py`); `fake_cfg`, `fake_art_desk`,
  `fake_flag` (`fake_art98_env.py`).
- Replaced by them: the `write_config`, `tc_in`, `director`, `desk_for`, `cfg_for` and repo `make_cfg` helpers, the
  copied `quick` fixtures, the `McpClient` blocks, the `make_repo`/`make_bare`/`add_worktree` calls on `tmp_path`, the
  `ToolContext(cwd=str(...))` lines, `FakeDesk()` lines and the `FAKE_ART98_*` monkeypatches. `tool_env` (test_render)
  and `make_cfg`/`make_env` (test_remote) became fixtures in their file.
- Same 1358 test ids before and after (compared as sorted lists); the full suite passes.
- Measured: 13,645 lines in `tests/` before, 13,831 after (fixtures cost lines; the groups phase removes more). Suite
  wall time 251 s before (one timing failure in `test_a_slow_git_is_stopped_at_the_timeout_with_its_whole_group`), 249 s after.

---

## Tests 2: groups

**Goal.** Phase 2 of 3 of the test refactor. The tests move into one folder per area; no test is removed and none
changes what it checks.

### T2.1 Tests 2: groups

- [x] Done

- Folders under `tests/`, each also a pytest marker registered in `pytest.ini` (`pytest -m scenes`; documented in the
  README's development section): `scenes` (7 files), `render` (5), `desk` (10), `backend` (6), `tools` (4),
  `bots_agents` (6), `docs_repo` (4), `settings` (2). `conftest.py` adds the marker from the folder name.
- Per-round files (state pass, walkthrough) were folded into the area they test; files are named after what they test.
- Fixtures: shared ones stay in `tests/conftest.py` (now including `saved_scene`, which `tests/gateway.py` also uses);
  `scenes/conftest.py` holds `default_cfg`; `desk/conftest.py` holds the VNC and fake art98 fixtures.
- Fake helpers are in the `tests/fakes/` package.
- Test count unchanged: 1358 before and after.

---

## Tests 3: prune

**Goal.** Phase 3 of 3 of the test refactor. The owner asked for "removing a lot of the pointless ones". Every
removal, its rule and what still covers it are in `test-prune.md`, which ends with a "Requirement -> tests" map.

### T3.1 Tests 3: prune

- [x] Done

- Rules: duplicate, pins wording or layout, tests the library or the fake, over-parametrised, internal helper already
  covered through the public path. Kept: gates, auth and owner checks, path and git hardening, secret redaction, the Crew
  contract, data-loss paths, walkthrough regressions, and everything a requirement's acceptance criteria name (the CSS
  colours of 13.1, the fake desk's failure and counting tests of 16.2, the README tests of Requirements 1, 8, 21, 22).
- Removed 262 test ids: duplicate 53, wording or layout 37, library or fake 13, internal helper 3, over-parametrised 156.
  Parametrised tests keep at least one case per branch.
- Measured: 1358 test ids before, 1096 after. `tests/` 13,743 lines before, 12,891 after. Full suite wall time 204.6 s
  before, 187.2 s after (most of the time is process and server start-up, not test count). `node --test`: 147 pass.

---

## Walkthrough 3 fixes

**Goal.** Fix the problems in `.lad/kiro/walkthrough-3.md` and `.lad/kiro/walkthrough-3b.md` that are the app's
own. Design changes are under "Changed while building" in design.md (rows "Walkthrough 3: ...").

### WF3.1 Walkthrough 3 fixes

- [x] Done

- History Compare: the diff is a "Compare two commits" section inside the History tab (`ComparePanel`), not a
  fixed overlay that could open out of view, and the ticks stay. An aborted `/status` poll no longer counts as a
  lost backend, which had replaced the tab with "Waiting for the backend." and cleared the ticks (`index.mjs`,
  `panel.mjs`). Tests: a page test picks two revisions and reads the diff lines in the tab; a page test for an
  aborted status poll; a route test diffs two commit hashes (full and short).
- Video length: `art98_render` returns `video_seconds` (the recording's length, from ffprobe) beside
  `render_seconds` (wall time; was `seconds`). Both are in the sidecars and the history line; `null` when the
  file cannot be read. The director prompt, the `art98-scenes` skill and the tool description say to report
  length from `video_seconds`. Tests in `tests/render/test_render.py`, one with a real ffmpeg clip.
- Director chat button: `openChat({ agent: "art98-director", autoSend: false })` with no `message`, so a new chat
  opens with an empty box. Try a variation keeps its draft. `ui/lib/links.mjs`, its test, `docs/setup.md`,
  `docs/ui-walkthrough.md`.
- Console errors: the three "An unknown error occurred when fetching the script." errors are Chrome's message for
  Crew's own service worker (`/sw.js`), not the app's code; nothing changed for them. The live view now cancels
  its frame request on unmount with its own `AbortController`, and an abort is not shown or counted.
- Check replies: each Settings group answers in one sentence (`settings_check.one_sentence`, `groupAnswer` in
  `settings.mjs`); with two checks, each check's answer is under a collapsed Details line and in the tooltip.
- US11 wording: the leftover row names `scenes/`, `states/` and `assets/` (`SCENE_DIRS`) and says files elsewhere
  in the checkout are left alone.
- Settings textareas: the Render server headers box is the full width of its group and `prompts.txt` and the
  headers box use `wrap="off"` (one visual line is one item, long lines scroll sideways); page test added.
- Fresh-install findings (Crew 0.14.1): docs say to trust the app from the Library page (CLI `enable` is
  refused), how to update a git install (`git pull` in `app-git-checkouts`, then `app update`), the server CLI
  keys, headers only on the Settings page, and quoting `art98_dir`. With `render_target=server` the checklist and
  status strip show the VM items (VM token, start the VM, VM chip, token chip) as grey "not needed". Check
  buttons save unsaved edits first; a refused save shows the server's reason next to Save. Tests in `ui/test/`.

---

## Sprint 5: Extras

**Goal.** A nightly scene, two Command Bar rows, a VM chip in the session bar, and an optional
frame-check bot, each small and independent.

**Starts from.** The end of Sprint 4. These tasks do not depend on each other except S5.5, which
closes the sprint and the project.

**Requirements covered.** 15.1, 15.2, 15.3, 15.4, 15.6 (no excluded feature),
23, and the last parts of 16.4, 16.5 and 17.2.

**Adds to `app.json`:** `crons`, `permissions.cron`, `contributes.commands`,
`contributes.sessionControls`.

### S5.1 Cron

- Size: S. Requires: Sprint 1. Covers: 15.3, 15.4.
- Files: `app.json` (add `crons`, and `permissions.cron: true`), `seed/prompts.txt` (final 12
  prompts), `README.md` (a "Nightly haunted desktop" section), `tests/test_manifest.py`
  (additions).
- The cron entry in design.md "Cron", with the message written out in full. `enabled: false`,
  `persistent_session: false`, `cron_expr: "0 3 * * *"`.
- The README section says: resume it on Crew's Schedule page; it needs the VM running,
  `allow_render` on, `render_approval` `off`, `git` and `ffmpeg`, and Crew's approval mode set to
  Automatic (the default); the nightly scenes are commits in the default scenes repo; a chat
  channel must be linked for the video to reach a phone; disabling and enabling the app resets it
  to paused.
- Tests: the cron has exactly one of `every` and `cron_expr`; `enabled` is the JSON boolean
  `false`; the message mentions `art98_status`, `art98_daily_prompt`, `file_send` and the three
  tries; the 12 seed prompts are non-empty, under 200 characters each, and none mentions a
  program outside base Windows 98 (a deny list: `chrome`, `firefox`, `word`, `excel`, `office`,
  `photoshop`, `winamp`).
- Done when: `CHECK` and `MANIFEST` pass.

### S5.2 Command Bar rows

- Note: the row `talk-to-scene-director` was built in the MVP round (M4). This task adds the
  other two rows and the argument tests; the test for ids and agents already covers all rows.

- Size: S. Requires: Sprint 1. Covers: 15.1.
- Files: `app.json` (add `contributes.commands`), `tests/test_manifest.py` (additions).
- The two rows in design.md "Manifest". Prompt text at most 4000 characters, titles 120.
- Tests: ids match `^[a-z0-9][a-z0-9-]*$`; `agent` names `art98-director`; only `make-a-video`
  has an `argument` and `autoSend`.
- Done when: `CHECK` and `MANIFEST` pass.

### S5.3 Session control and its status route

- Size: S. Requires: S2.5. Covers: 15.2.
- Files: `ui/session-control.mjs`, `app.json` (add `contributes.sessionControls`), `routes.py` (the
  `GET /session-status` route), `tests/test_ui_static.py` (additions),
  `tests/test_backend_routes.py` (the `session-status` states).
- `session-control.mjs`: default export taking `{session, onClose}`; the popover shows the VM
  line, a Revert button and a link to the page.
- Tests: `session-status` answers `ok` for a paused VM with a token, `warn` for busy and for a
  missing `ready` snapshot, `none` for not configured, always with a `tooltip` string; the
  manifest entry is valid (id and length limits; at most 2 session controls); the module
  default-exports a function.
- Done when: `CHECK` and `MANIFEST` pass.

### S5.4 The frame-check bot (optional, cut first)

- Size: M. Requires: S1.11, S3.5, S2.5. Covers: 23.
- Do this only if S5.1 to S5.3 are done and green and the clock allows (see "Order, time and
  cuts"). Otherwise skip it and say so in the report.
- Files: `art98_crew/keeper.py`, an addition to `tools.py` (`art98_check`), a baseline route and
  button (`POST /baseline`, owner only; a button on a History row), `bots/art98-keeper/*`,
  `bots/art98-keeper.kirobot` (built), `docs/keeper.md`, `tests/test_keeper.py`.
- `keeper.py` as in design.md "The regression keeper": `frame_hash(recording)` through
  `ffmpeg -f framemd5`, `accept(...)` (owner only, `baselines.json`), `check(scenes)`.
- Tests (ffmpeg needed, skip otherwise): two identical clips hash equal and a one-frame
  difference gives its index; a check renders through the fake CLI at `HEAD` and reports `same`;
  after a commit that changes the scene it reports the commit among the suspects from `git log`;
  a different ffmpeg version string is reported, not compared; no tool accepts a baseline; the
  bot bundle passes S3.5's checks with one paused cron.
- Done when: `CHECK` and `MANIFEST` pass.

### S5.5 Final pass and close the project

- Size: M. Requires: S5.1 to S5.4 (or their cut; S5.6 is optional). Covers: 15.6, 16.1, 16.4, 16.5, 17.2.
- Files: `README.md`, `docs/hermes-mapping.md` (short, for people coming from the plugin),
  `docs/manual-check.md`, `tests/test_readme.py` (the sprint list constant).
- README: the nightly cron section (done in S5.1), the Command Bar rows and the session chip in one
  paragraph each, the frame-check bot row if S5.4 was done, a last read for order and links.
- Do: run `CHECK` and `MANIFEST`; read every file once for leftovers (TODO, debugging prints,
  commented-out code, a path under `/home/`, a token-looking string); confirm the repo has none of
  the forbidden root files and no `__pycache__` committed; confirm that only `gitcmd.py` runs git
  (the repo-rules test); confirm the manifest names none of the features Requirement 15.6
  excludes (the S1.2 test checks it); run `git status` and report which files are new (do not
  commit); delete any temporary file you made; confirm `.lad/` is untouched and that nothing was
  created in `~/art98-scenes`; run each sprint's hand checkpoint once more; make sure
  `docs/manual-check.md` holds all five sprints' demo checks and VM steps, with the Result column
  empty and the "Not verified" list below at its end; write the report: what was done in each
  sprint, what was cut and why (by task id, in the cut order), what was skipped (node, ffmpeg or
  git tests), and the list of "Not verified" items in design.md that the run could not settle,
  which the VM steps do.
- Then do "Closing a sprint" for Sprint 5. Done when: the report is written and `CHECK` and
  `MANIFEST` pass.

### S5.6 Embedded chat in the page (optional)

- Size: M. Requires: M4. Covers: 11 (a later addition). Parked in `after-mvp.md`.
- Only if the owner still wants one screen after a week with the side-panel tab and the "Open chat
  with the Scene director" button. `permissions.chatLaunch` (`keyPrefix`, `agents`) and `/api/chat`
  entries in `permissions.api`, which Crew holds back until the owner presses "Approve new
  permissions"; `createChat` and `ChatEmbed` from the SDK in a new `ui/lib/chat.mjs`; the full chat
  stays one click away for change cards and browser questions.
- Not verified: that a chat made with `createChat` works inside `ChatEmbed` on a page of an
  installed app. Try it by hand first.
- Done when: `CHECK` and `MANIFEST` pass and the owner has seen it work.

### Sprint 5 demo check (no VM)

1. Update the app. `kirocrew app config art98 set desk demo`, `render_approval off`, `allow_render
   true`. Open the Schedule page. Expect: the cron `art98-haunted-desktop` listed and paused.
2. `kirocrew cron trigger art98-haunted-desktop`. Expect: a run in `kirocrew cron history`; a scene
   saved as a commit and rendered with the fake desk; the video offered with `file_send` (only
   reaches a phone if a chat channel is linked).
3. Press Ctrl+K (or Cmd+K): "Make a Windows 98 video" with an argument opens a chat with Scene
   director and sends; "Look at the Windows 98 desktop" seeds a prompt.
4. Look at the session chip. Expect: a state and a tooltip that match the demo desk; its popover
   has Revert and a link to the page.
5. If S5.4 was done: History, "Accept as baseline" on a row; import `bots/art98-keeper.kirobot`
   and ask it to check that scene. Expect: `same`; after a committed edit to the scene, the check
   names the commit among the suspects (needs ffmpeg).

### Sprint 5 manual VM check (the owner runs it; about 15 minutes)

Kiro writes this into `docs/manual-check.md` in S5.5.

| # | Step | Expect | Result |
| --- | --- | --- | --- |
| V5-1 | Look at the session chip | Its colour and tooltip match the VM state; Revert works | |
| V5-2 | Press Ctrl+K (or Cmd+K): "Make a Windows 98 video" with an argument; then "Look at the Windows 98 desktop" | The first opens a chat with Scene director and sends; the second seeds a prompt. Note whether the icons show (Not verified 12) | |
| V5-3 | Set `render_approval` to `off`; `kirocrew cron trigger art98-haunted-desktop` | A run appears in `kirocrew cron history`; a video is made and sent. Decide whether to resume the schedule (Not verified 8) | |
| V5-4 | (If S5.4 was done and V1-24 showed identical frames) Accept a baseline on a History row, import `bots/art98-keeper.kirobot`, ask it to check; commit an edit to the scene and check again | `same`, then the commit named among the suspects. If V1-24 showed different frames, skip this and drop the keeper | |
| V5-5 | Turn `allow_render` and `allow_requests` off; pause the two Studio schedules; `kirocrew app disable art98` | The VM is still up. Stop it yourself if you want: `uv run art98 vm stop`. The repos under `~/art98-scenes` stay | |

Settle the "Not verified" items in design.md while you go, and note the answers in the tables:
1 (sandbox and `XDG_RUNTIME_DIR`: V1-6 to V1-8), 2 (`docker` inside the sandbox: is `vnc` found
without `vnc_address`: V2-7), 3 (long calls: V1-16 and V1-17), 4 (panel tab: V2-8), 5 (V1-5), 6
(V2-5), 7 (V1-22), 8 (V5-3), 9 (V2-9), 10 (V2-7), 11 (colours in V1-17: look for dotted lines on
the desktop), 12 (icons: V1-2 and V5-2), 16 (V3-8), 17 (V1-2 and V3-5), 18 (V3-8), 19 (V3-4), 20
(V3-10 and V4-8), 21 (V4-8), 22 (not checked), 23 (V2-13), 24 (V1-24), 25 (V2-3), 26 (V1-18), 27
(every step that names a Crew button; fix the README where it differs), 28 (V4-3).

### Fixes from the fresh-install test (art98 0.3.0)

- [x] Skills, templates and the seed scene use `Desktop(...)`, not `desktop = "blank"` or `pointer_visible`; with render_target=server the page hides the live view and VM errors, shows a VM error once, and the last render check survives a restart (`server_check.json`, stale when the target, URL or headers change).

---

## Requirement coverage

Every requirement in requirements.md, with the task that meets it. "Part" means the criterion is
split across tasks. The README and manual-check parts of a requirement are met by the close task of
the sprint that ships the feature.

| Req | Subject | Tasks |
| --- | --- | --- |
| 1 | Installs from git and from a path | 1.1 to 1.3, 1.5, 1.6, 1.8: S1.1. 1.1, 1.7: S1.2. 1.4: Crew's own install, shown by the Sprint 1 demo and V1-1, V1-2. 1.9: builder S3.5, Studio file S3.6, desk file S4.2 |
| 2 | Finds art98 from a setting | S1.9 |
| 3 | Attach briefly, release on every path | S1.9. 3.1 (signal handling): also S1.6. 3.2 (the fake counts enters and exits): also S1.7 |
| 4 | Settings, token, gates | 4.1, 4.2, 4.5, 4.6, 4.7, 4.9: S1.3. 4.3: S1.9. 4.4: S1.3, S1.8, S1.9. 4.8: S2.2. Render gate tests also S1.11; requests gate tool S4.1 |
| 5 | Look at and drive the desktop | 5.1: S1.7, S1.8. 5.2 to 5.11: S1.8. 5.12: S1.6. 5.13: S1.7. Real desk: S1.9 |
| 6 | `art98_win32` off by default | S1.3 (gate), S1.8 (tool) |
| 7 | Scene files and media | 7.1, 7.2: S1.3. 7.1 to 7.9: S1.5. Tools: S1.6. Recording refs in combine: S3.2 |
| 8 | Rendering gated, isolated, keyed by commit | S1.11. 8.11: S1.5 (read side). 8.12: S1.7. 8.5 (README): S1.13 |
| 9 | Joining videos | S3.2 |
| 10 | The director and its skills | 10.1 to 10.6 (director): S1.12. 10.7 (part): S1.6, S3.6, S4.1. Studio worker and skill (10.1, 10.3): S3.6. Desk agent (10.1): S4.2 |
| 11 | The dashboard page | 11.1 to 11.5, 11.8 to 11.13: S2.1, S2.2, S2.4, S2.5. 11.6 (list and thumbnails): S2.5; Compare: S3.4. 11.7: S3.4 |
| 12 | Live view and side-panel tab | 12.1 to 12.5, 12.7: S2.3 (server), S2.4 (poller), S2.5 (page). 12.3: S2.1. 12.6: S2.6 |
| 13 | Windows 98 look | 13.2: S1.1, S1.2. 13.1, 13.3, 13.5: S2.4. 13.4: S2.4, S2.5 |
| 14 | Private, authenticated backend | 14.1, 14.2, 14.4 to 14.6, 14.8: S2.1. 14.3, 14.7: S2.2. 14.9: S2.1 (read routes), S3.1 (tools), S3.4 (diff cap and `git/diff`) |
| 15 | Crew features | 15.1: S5.2. 15.2: route for Revert S2.2, control S5.3. 15.3, 15.4: S5.1. 15.5: S1.12 (director's `file_send`). 15.6: S1.2 test, S5.5 check. 15.7: `desk` S1.6, `requests` S4.1 |
| 16 | Tests, tooling, manual check | 16.1: S1.4, S1.6, S1.9, S3.5, S5.5. 16.2: S1.7. 16.3, 16.4: S1.1, S5.5. 16.5: S1.13, S2.7, S3.7, S4.3, S5.5 (one VM section per sprint). 16.6: S1.9 |
| 17 | Order of delivery | This file. 17.2: each sprint's close task. 17.3: "Rules for the run". 17.4: "Order, time and cuts". 17.1 says five stages; see the stage mapping there |
| 18 | Scenes in a git repository | 18.1 to 18.6, 18.9, 18.10, 18.12: S1.4. 18.3, 18.4: S1.5. 18.11: S1.11. 18.7: S2.2. 18.8: library S1.4; create repo, commit outside changes, revert a commit, push S2.2; use a take S3.4 (tool side S3.1) |
| 19 | Worktrees and takes | 19.1: S1.4 (library), S1.6 (tools), S3.1 (all five places). 19.2 to 19.8: S3.1 |
| 20 | One VM, one queue | 20: S1.10. 20.1, 20.5: S1.11. 20.3 at the request tools: S4.1 |
| 21 | The Studio bot | 21.1, 21.2: S3.5. 21.3 to 21.7: S3.6 (README parts S3.7). 21.8: S3.3 |
| 22 | The Request desk | S4.1 (templates, tools, limits), S4.2 (agent, bot, docs); README parts 22.7, 22.8: S4.3 |
| 23 | The regression keeper (optional) | S5.4 |
| 24 | Every setting in one place, secrets apart | M7 |
| 25 | Rendering on a 98artware-server | M8. 25.7 also M4 (page and panel) |
| MVP | Route prefix, errors, name, chat, look freeze, long calls | M1 to M6, M9 |

---

## What changed from the earlier plan

- The five stages and 30 tasks became five sprints and 35 tasks. Task numbers are now `Sn.m`.
  Old task to new task: 1 to S1.1, 2 to S1.2, 3 to S1.3, 4 to S1.4, 5 to S1.5, 6 to S1.6, 7 to
  S1.7, 8 to S1.8, 9 to S1.9, 10 to S1.10, 11 to S1.11, 14 to S1.12, 15 to S2.1, 16 to S2.2, 17 to
  S2.3, 18 to S2.4, 19 to S2.5, 20 (first half) to S2.6, 20 (second half) to S5.3, 13 to S3.1, 12
  to S3.2, 23 to S3.3, 21 to S3.5, 22 to S3.6, 24 to S4.1 and S4.2, 26 to S5.1, 25 to S5.2, 27 to
  S5.4, 28 to the close tasks (S1.13, S2.7, S3.7, S4.3) and S5.5, 29 to S5.5, 30 to the five
  manual VM checks.
- New tasks: S3.4 (Takes and Compare on the dashboard, split out of the old tasks 15, 16, 18, 19),
  and the close task of each sprint.
- Sprint 1 ships one agent and three skills; the Studio worker agent and skill come with the Studio
  bot (S3.6) and the desk agent with the Request desk (S4.2), instead of stubs in Sprint 1.
- The old Task 8 repeated the tool registry that the old Task 6 builds; S1.8 now only adds the
  drive tools.
- The README, the manual check and the security notes grow sprint by sprint instead of being
  written at the end.

## Docs pass 2

- [x] Docs only: README cut to the path to a first render, with the two render paths said up front; setup, render-server, updating and manual-check fixed after two new-user walkthroughs; Status, art98 family and Development moved to `docs/project.md`, "What it will not do" to `docs/security.md`.

- [x] Wording: the VM-stopped hints now say to run `art98 up` once on a new machine before `art98 vm start`.
