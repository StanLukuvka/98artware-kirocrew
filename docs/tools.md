# The tools

What an agent can call. The `art98:desk` server has 21 tools, and the Request desk has its own
server with four.

| Tool | What it does |
| --- | --- |
| `art98_status` | VM state, who holds it, art98 version, token state, the scenes repository, running render, problems. `wait_s` waits for a running render |
| `art98_screenshot` | A picture of the desktop, 1:1 with the guest. `save` keeps a copy |
| `art98_click` | Click, right click, double click at guest pixels |
| `art98_type` | Type up to 300 characters on the real keyboard |
| `art98_key` | Press keys and chords such as `alt+f4` |
| `art98_windows` | List the visible, titled windows |
| `art98_open` | Start a program in the guest |
| `art98_win32` | Call a Win32 function. Off until `allow_win32` is true |
| `art98_revert` | Restore the `ready` snapshot; every open window is lost |
| `art98_actions` | What was done since the last revert, to turn into a scene |
| `art98_save_scene` | Save `scenes/<name>.py` as one new version, in `main` or in the `take` named |
| `art98_read_scene` | Read a scene: the current text of `main` or of a `take`, or an older version with `rev` |
| `art98_media` | List scenes, states, recordings, screenshots or the render history |
| `art98_render` | Render a saved scene (of `main`, or of the `take` named) to a video and a GIF, filed under its commit |
| `art98_new_take` | Start an alternative take from `main` (or from a commit given as `from`). It gets its own copy to work in; `main` never moves |
| `art98_takes` | The takes (and the Bot's): saves ahead of and behind `main`, the diff stat, a 60-line excerpt and the newest GIFs. `copy_to_cwd` copies them into `art98-out/` |
| `art98_diff` | The unified diff of two versions (`main`, a take or a commit; `take` picks the checkout `HEAD` means), at most 200 KB |
| `art98_combine` | Join recordings into one silent video under `recordings/combined/` (needs ffmpeg) |
| `art98_contact_sheet` | One image of 2 to 12 evenly spaced frames of a recording, or of the newest one of `main` or a `take` (needs ffmpeg) |
| `art98_daily_prompt` | One scene idea, chosen by the date |
| `art98_help` | The text of a skill (`scenes`, `desktop`, `studio`, `setup`) or, with `templates`, the Request desk's templates |

The read-only tools (`art98_status`, `art98_screenshot`, `art98_windows`, `art98_actions`,
`art98_media`, `art98_read_scene`, `art98_daily_prompt`, `art98_help`, `art98_takes`,
`art98_diff`, `art98_contact_sheet`) run without an approval
card. Everything that acts, saves or renders follows your approval mode in Crew.

The Request desk has its own server, `art98:requests`, with four tools. Its tools are not among the 21:

| Tool | What it does |
| --- | --- |
| `art98_request_templates` | The four templates, their fields and limits, whether requests are on, and the queue limits |
| `art98_request_scene` | Fill a template with the requester's words, wait in the VM queue, render, and answer with the ticket, the position and the GIF's path |
| `art98_request_status` | Where a request stands, waiting up to `wait_s` for it |
| `art98_help` | Only the topic `templates` on this server |

Every action attaches to the VM for that one action and lets go. Between two calls the VM is
free, so you can run `uv run art98 render` or `uv run art98 ping` yourself.
