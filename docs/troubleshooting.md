# Troubleshooting: the error codes

If the page's status strip shows a problem, start with
[If something is wrong](setup.md#if-something-is-wrong). This page explains every error code a tool
or the page can answer with.

Every tool answers `{"ok": true, ...}` or `{"ok": false, "error": "...", "code": "..."}`. The
codes:

| Code | Meaning and what to do |
| --- | --- |
| `art98_conflict` | Another art98 is already loaded or would be found on the path; fix `art98_dir` or remove the other copy |
| `bad_arguments` | The call was wrong (a name, a range, a coordinate off the screen); the message says what |
| `bad_fields` | A Request desk field does not fit its template (a length, a character, a choice, a missing or extra field); the message names the field and the limit |
| `bad_path` | A path was not a plain relative file inside the repository |
| `bad_range` | The page asked for bytes of a recording that the file does not have (HTTP 416); reload the page |
| `bad_rev` | A commit or take name was not usable, or the take does not exist |
| `busy` | The VM, or a render in this session, is held; wait and retry |
| `commit_failed` | The file was written but git could not commit it (for example a lock file); the next save in that copy resets it |
| `detached_head` | A copy of the scenes is on a detached HEAD; that is not the app's doing: fix it with your own git |
| `discard_failed` | git could not remove the take; the message has git's sentence |
| `disabled` | A gate is closed (`allow_render`, `allow_win32` or `allow_requests`); the message names it |
| `exists` | The take, or the combined recording, already exists |
| `ffmpeg_failed` | ffmpeg could not read an input or make the output; the message has its last line, and no half file is left |
| `foreign_repo` | `copy_to_cwd` was used from a git repository this app did not make; work in a plain folder or in the scenes folder |
| `git_error` | A git command failed; the message has its first line |
| `git_timeout` | git took longer than its time limit and was stopped |
| `guest_error` | The guest or the connection to it failed; the message has art98's text |
| `internal` | A bug; the details went to the server's standard error without the token |
| `no_capture` | A section render needs one full render of the scene in this copy of the scenes first |
| `no_data_dir` | The app cannot tell where its data folder is; set `ART98_APP_DATA` |
| `no_ffmpeg` | ffmpeg or ffprobe is not installed; install it (for example `sudo apt install ffmpeg`) |
| `no_gif` | A request's video could not be turned into a GIF, because ffmpeg is missing (a render server sends only the video); install ffmpeg |
| `no_git` | git is not installed |
| `no_remote` | Pushing is off; set `remote_url` |
| `no_local_vm` | Renders go to a render server and there is no local VM, so the live desktop tools cannot work; set `art98_dir` for a local VM, or only render |
| `no_route` | The backend does not know the address the page asked for. It is a fault in the app, not in your settings: update the app and reload the page |
| `no_token` | No VM token: enter `vm_token` in the Settings tab, or set `[vm] token_file` outside `work/` |
| `owner_only` | The dashboard refused an action because the caller is not your own Crew session (an agent or a `?token=` link); open the page normally |
| `not_approved` | You have not approved this exact script; the answer carries its digest |
| `not_configured` | `art98_dir` is empty or wrong; set it |
| `merge_conflict` | `main` has changed since the take was made and both change the same lines; nothing changed. Make a new take from `main` |
| `not_empty` | The scenes folder exists, has other files and is no git repository; move it away |
| `not_found` | No such scene, recording, repository or prompt |
| `not_ignored` | `art98-out/` is not in this repository's `.gitignore`, so nothing was copied |
| `not_running` | The VM is not running; start it yourself |
| `push_failed` | The push failed; the message has git's first line |
| `python_too_old` | The checkout needs a newer Python than Crew runs |
| `queue_full` | The VM queue is full; try later |
| `queue_lost` | The render's place in the queue was lost (its entry was dropped) |
| `queue_timeout` | The queue did not reach the render in time |
| `rate_limited` | Too many requests in the last hour |
| `refused` | The command is not on the git allowlist (a safety rule, not a fault) |
| `remote_bad_reply` | The render server answered with something that is not its JSON or not an MP4 (a login page, a wrong URL); check `render_server_url` |
| `remote_failed` | The render server's job failed or it answered an error; the message is the server's own text |
| `remote_helpers` | The scene imports other files of `scenes/` and the render server takes one file; the message names them |
| `remote_mismatch` | The repository's `origin` is a different URL from `remote_url` |
| `remote_redirect` | The render server redirected the request; it is not followed, because it would send your headers to another host. Check the URL and the headers (Cloudflare Access login page) |
| `remote_refused` | The render server refused access (HTTP 401 or 403); check `render_server_headers` |
| `remote_section` | A section render starts from a capture on the local VM and cannot go to the render server |
| `remote_unreachable` | The render server did not answer or cannot be reached; check `render_server_url` and the network |
| `render_failed` | art98 failed; the message is its one-line error ending with the file and line |
| `repo_busy` | A merge, revert, cherry-pick or rebase is unfinished; finish or abort it yourself |
| `requester_busy` | That requester already has a request waiting or running |
| `revert_failed` | A revert did not apply cleanly and was aborted; nothing changed |
| `stale_capture` | A helper or a class attribute changed since the last full render; render the whole scene first |
| `take_failed` | git could not make a take's copy; the message has git's sentence |
| `syntax_error` | The scene is not valid Python; the message names the line |
| `timeout` | A render ran past `render_timeout_s` and was stopped with its child processes |
| `too_large` | A scene is larger than 256 KB, or a request's GIF is over 8 MB |
| `unauthorized` | The dashboard backend got a request the Crew gateway did not sign; open the page through Crew, not the backend's port |
| `unknown_template` | The Request desk has four templates, `notepad-says`, `message-box`, `calculator` and `paint-doodle`; the request named another |
| `unknown_tool` | No such tool for this server |
| `unsafe_repo` | The repository's own git config declares a filter, hook path, fsmonitor or include |
| `vm_unhealthy` | The VM is up but sick (no `ready` snapshot, or the image is old); the message says what to run |
| `wrong_branch` | The copy the call landed in is not the one it named (`branch`); nothing was done |
