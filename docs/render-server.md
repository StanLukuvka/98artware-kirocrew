# Render on a render server

A render server (98artware-server) only renders. It takes one scene file, renders it on its own
VM and gives back an MP4. Use one when the VM is on another machine. The app does not set the server
up. See [98artware-server](https://github.com/StanLukuvka/98artware-server).

On this path you need no art98 checkout, no VM and no VM token. Skip the VM steps in the
[README](../README.md#quick-start).

Set `render_target` and `render_server_url` from the terminal with `kirocrew app config art98 set
render_target server` and `kirocrew app config art98 set render_server_url https://...`. Enter the
request headers (`render_server_headers`) on the app's Settings page.

## Switching paths

To go back to the local VM, run:

```bash
kirocrew app config art98 set render_target local
```

`local` is the default. Then set `art98_dir`, give the VM token and start the VM, as in
[Set up Artware98](setup.md). `render_server_url` and the headers stay saved. To go to the server
again, set `render_target` to `server`.

## Render target

In **Settings**, group **Rendering**, **Render target** is `local VM` by default. Choose
`render server` to send renders to a server. With the server and no local VM, the live desktop is
not available. You can still render.

## The server address and access headers

- **Render server URL**: for example `https://artware.example.org`. It must be `https`. Plain
  `http` works for localhost only. No user name, password or query.
- **Render server headers**: only if the server sits behind an access gate such as Cloudflare
  Access. The server's owner gives you the values. For Cloudflare Access write two lines: `CF-Access-Client-Id: ...` and `CF-Access-Client-Secret: ...`. They are stored as
  secrets and never shown again.

Press **Save**. **Check Rendering** also saves any unsaved edits before it checks.

## Check Rendering

Press **Check Rendering** under the group. The app asks the server's health address with your
headers and says in one sentence if it works. The status strip then shows "Renders: <host>, check
passed" or "check failed". The same sentence says whether local renders start with `uv` (when it is on PATH) or `python`.

If it fails: a 401 or 403 means the headers are wrong. A redirect means a login page is in the way,
so check the headers. "Unreachable" means check the URL and your network.

What differs from a local render: no scene Python runs on this PC, so **Allow renders on this PC**
is not needed. The GIF is made here with ffmpeg from **GIF quality** (the same small, medium or large as a local render). A scene that imports another file of `scenes/` is refused, because the server takes one file.

## The VNC tunnel

The live view can follow the VM with VNC. The VNC port of a VM on another host is closed to the
network, so open a tunnel from your PC:

```text
ssh -L 5900:127.0.0.1:5900 <host>
```

Leave it running. Then in Settings, group **The VM and art98**, set **VNC address** to
`127.0.0.1:5900` and Save. The strip's Live item turns to "Live: VNC". Only loopback addresses are
accepted.

## What is different from a local render

- No scene Python runs on this PC, so `allow_render` is not asked for. Your approval of the exact
  script still applies to an agent's render, and says the script goes to the server's host.
- The server takes one file. A scene that imports another file of `scenes/` is refused
  (`remote_helpers`, naming the files), and so is a section render (`remote_section`). Put what the
  scene needs into that one file, or render it on the local VM. The app does not merge files for you.
- The client never follows a redirect (it would send your headers to another host), gives each
  request 60 s and the whole render `render_timeout_s`, and never prints a header value.
- With no art98 checkout set, there is no live desktop: the tools `art98_screenshot`, `click`,
  `type`, `key`, `windows`, `open` and `revert` answer "The live desktop needs a local art98 VM.
  Renders go to <host>." and the page shows the live view as not available, not as an error.
  With an art98 checkout set and a VM running, everything except the render stays local.
