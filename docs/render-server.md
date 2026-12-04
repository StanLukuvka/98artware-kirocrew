# Render on a render server

A render server (98artware-server) only renders. It takes one scene file, renders it on its own
VM and gives back an MP4. Use one when the VM is on another machine. The app does not set the server
up. See [98artware-server](https://github.com/StanLukuvka/98artware-server).

## Render target

In **Settings**, group **Rendering**, **Render target** is `local VM` by default. Choose
`render server` to send renders to a server. With the server and no local VM, the live desktop is
not available. You can still render.

## The server address and access headers

- **Render server URL**: for example `https://artware.example.org`. It must be `https`. Plain
  `http` works for localhost only. No user name, password or query.
- **Render server headers**: only if the server sits behind a login. For Cloudflare Access write
  two lines: `CF-Access-Client-Id: ...` and `CF-Access-Client-Secret: ...`. They are stored as
  secrets and never shown again.

Press **Save**.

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
