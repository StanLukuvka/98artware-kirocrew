# Settings

Every setting of Artware98, where to change it and what it means. To set the app up for the first
time, follow [Set up Artware98](setup.md).

Every setting has one definition (`config.FIELDS`) and one place to change it: the Settings tab of
the Artware98 page, in groups, with a Check button per group (art98 checkout found, VM running,
render server answers) and a plain sentence when one
fails. A missing or wrong value falls back to the default and is listed in `art98_status` under
`problems`.

Crew 0.14.0 has no settings screen for an app and no vault the app can read. What it offers:
`kirocrew app config art98 get` prints `config.json`, and `set <key> <value>` changes one plain
key (Crew checks nothing; the app checks it when it reads it). `setup.configSchema` in `app.json`
lists every setting for a later Crew that shows it. Secrets (`vm_token` and
`render_server_headers`) are not in `config.json`: they are in `secrets.json`, write-only, and
only the Settings tab sets them.

Most settings apply at the next call. `live_interval_ms` applies when the page is reloaded.
`art98_dir` needs a restart only when it names another checkout than the one the backend already
loaded (Python keeps the first import): the page then says so and offers **Restart the
backend**; start a new chat so the agent's tools restart too.

| Key | Kind | Default | Range or choices | Meaning |
| --- | --- | --- | --- | --- |
| `art98_dir` | folder | empty | folder with `core/art98` | The art98 checkout |
| `vm_token` | secret | empty | | The VM token (write-only; kept in `secrets.json`) |
| `allow_win32` | true or false | `false` | | Gate for `art98_win32` |
| `allow_render` | true or false | `false` | | Gate for every render on this PC. A render runs the scene as Python here and is not a sandbox. A render on the render server does not need it |
| `render_approval` | choice | `owner` | owner, off | `owner`: an agent's render needs your approval of that exact script (the page's Render button gives it). `off`: no check, which an unattended job needs, and then any script an agent saves can run without you seeing it |
| `render_target` | choice | `local` | local, server | Where a render runs: the VM on this PC, or a render server (the scene file is sent there and no scene code runs here; the live desktop tools then need a local VM) |
| `render_server_url` | URL | empty | https (http for localhost only) | The render server; no user name, password or query |
| `render_server_headers` | secret | empty | `Name: value` lines, at most 16 | Headers sent to the render server (for example Cloudflare Access); write-only, in `secrets.json` |
| `render_timeout_s` | number | `900` | 60 to 3600 | Render time limit in seconds |
| `gif_quality` | choice | `medium` | small, medium, large | GIF size and detail for every render, local or on the render server: small is 8 fps, 40 %, 64 colours; medium 10 fps, 50 %, 128 colours; large 15 fps, 75 %, 256 colours. Request desk GIFs keep their own fixed options |
| `live_interval_ms` | number | `1000` | 250 to 10000 | How often the live view asks for a screenshot (VNC asks every 250 ms) |
| `vnc_address` | `host:port` | empty | loopback only | Overrides art98's VNC address |
| `remote_url` | URL | empty | https://, ssh://, `git@host:path`, absolute path | In **Advanced**, **Sync with a git remote**: the remote the page's Push button sends versions to |
| `allow_requests` | true or false | `false` | | Gate for the Request desk |
| `request_queue_max` | number | `5` | 1 to 20 | In **Limits**: requests waiting or running |
| `request_per_hour` | number | `20` | 1 to 200 | In **Limits**: all requests per hour |
| `request_per_requester_hour` | number | `4` | 1 to 50 | In **Limits**: one requester per hour |
| `request_timeout_s` | number | `180` | 60 to 600 | In **Limits**: time limit of one request render, in seconds |
| `client_dir` | folder | empty | | In **Advanced** (collapsed, last): where `art98.toml` is read. Only needed when it is not in the art98 checkout |

Render launcher: a render starts with `uv` when `uv` is on PATH, else with `python`. The Check under **Rendering** says which one it found.

The action tools take `screenshot_after` as an argument; it is on when a call leaves it out. Joining videos (`art98_combine`) uses 30 fps.

An older install may still have `"desk": "demo"` saved. The setting is gone: the backend ignores that value and logs one line saying so, and the app uses the art98 VM.

Saved values of the removed settings `record_fps`, `launcher`, `screenshot_after`, `gif_fps`, `gif_scale_pct` and `gif_colors` are ignored, not an error. The backend logs one line listing the ones it found. When `gif_fps`, `gif_scale_pct` or `gif_colors` were saved and `gif_quality` is not, the backend saves the nearest preset as `gif_quality` once and says so in that line.
