// Pure functions for the Artware98 page: no DOM, no React, tested with `node --test`.

export function bytesLabel(n) {
  const size = Number(n)
  if (!Number.isFinite(size) || size < 0) return ""
  if (size < 1024) return `${Math.round(size)} B`
  const units = ["KB", "MB", "GB"]
  let value = size / 1024
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  return `${value.toFixed(1)} ${units[unit]}`
}

// `when` is an ISO time or epoch seconds; `now` is epoch milliseconds (a parameter, for tests).
export function agoLabel(when, now = Date.now()) {
  const at = typeof when === "number" ? when * 1000 : Date.parse(when)
  if (!Number.isFinite(at)) return ""
  const seconds = Math.max(0, Math.round((now - at) / 1000))
  if (seconds < 45) return "just now"
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} h ago`
  return `${Math.round(hours / 24)} d ago`
}

export function holderLabel(activity) {
  if (!activity) return "another client"
  if (activity.kind === "render") return `a render of ${activity.name || "a scene"}`
  if (activity.kind === "another client") return "another client"
  return `${activity.kind} ${activity.name || ""}`.trim()
}

const RUNNING = ["running", "rendering"]

// True when renders go to a render server: there is no VM to drive and no desktop to show here,
// whether or not an art98 checkout is set.
export function noLiveDesktop(status) {
  return Boolean(status && status.target && (status.target.live === false || status.target.render === "server"))
}

// The text the live view shows in place of a desktop when there is none.
export function noLiveText(status) {
  const host = status && status.target && status.target.host
  return `Live view not available: renders go to the render server${host ? ` (${host})` : ""}.`
}

// True when renders go to the render server (with or without a local VM).
export function serverTarget(status) {
  return Boolean(status && status.target && status.target.render === "server")
}

export const NOT_NEEDED = "not needed: renders go to the render server"

// The setup list: one entry per thing the page needs, in the order to fix them.
export function checklist(status) {
  const s = status || {}
  if (noLiveDesktop(s)) {
    const host = s.target.host
    return [
      {
        id: "server",
        required: true,
        ok: Boolean(host),
        text: host ? `Renders go to ${host}` : "Set the render server URL (render_server_url)",
        setting: "render_server_url",
      },
      {
        id: "ffmpeg",
        required: false,
        ok: s.ffmpeg === true,
        text: s.ffmpeg === true ? "ffmpeg is installed" : "ffmpeg is missing (optional): no GIFs of server renders",
      },
    ].map((item, index) => ({ ...item, order: index + 1 }))
  }
  const problems = s.problems || []
  const art = s.art98 || {}
  const hasArt = Boolean(art.version)
  const hasToken = (s.token !== undefined && s.token !== "missing")
  const vmUp = RUNNING.includes(s.vm)
  const items = [
    {
      id: "checkout",
      required: true,
      ok: hasArt,
      text: hasArt ? "art98 checkout found" : "Set art98_dir to your art98 checkout",
      setting: "art98_dir",
    },
    {
      id: "python",
      required: true,
      ok: hasArt && !problems.some((p) => /python/i.test(p)),
      text: "Python 3.11 or newer for art98",
    },
    {
      id: "token",
      required: true,
      ok: hasToken,
      text: hasToken ? "VM token is set" : "Set the VM token (write-only)",
      setting: "vm_token",
    },
    {
      id: "vm",
      required: true,
      ok: vmUp,
      text: vmUp ? "The VM is running" : "Start the VM yourself (you run `art98 vm start`; on a new machine run `art98 up` once first)",
    },
    {
      id: "vnc",
      required: false,
      ok: Boolean(s.vnc),
      text: s.vnc ? "VNC live view is on" : "VNC is off (optional): the live view uses screenshots",
      setting: "vnc_address",
    },
    {
      id: "ffmpeg",
      required: false,
      ok: s.ffmpeg === true,
      text: s.ffmpeg === true ? "ffmpeg is installed" : "ffmpeg is missing (optional): no MP4 joins",
    },
    {
      id: "render",
      required: false,
      ok: Boolean(s.settings && s.settings.allow_render),
      text: renderAllowed(s) ? "Rendering is allowed" : "Rendering is off",
      setting: "allow_render",
    },
  ]
  if (serverTarget(s)) {
    // Renders go to the server: the VM-only items that are not done are "not needed", not required.
    const vmOnly = ["checkout", "python", "token", "vm"]
    const host = s.target.host
    const server = {
      id: "server",
      required: true,
      ok: Boolean(host),
      text: host ? `Renders go to ${host}` : "Set the render server URL (render_server_url)",
      setting: "render_server_url",
    }
    const rest = items.map((item) =>
      vmOnly.includes(item.id) && !item.ok
        ? { ...item, required: false, notNeeded: true, setting: undefined, text: `${item.text.split(" (")[0]} (${NOT_NEEDED})` }
        : item,
    )
    return [server, ...rest].map((item, index) => ({ ...item, order: index + 1 }))
  }
  return items.map((item, index) => ({ ...item, order: index + 1 }))
}

// True while a required item is not done: the page then shows the list instead of the live view.
export function needsSetup(status) {
  return status ? checklist(status).some((item) => item.required && !item.ok) : false
}

// A render goes to the server (no local Python runs), or the owner turned on allow_render.
export function renderAllowed(status) {
  const toServer = Boolean(status && status.target && status.target.render === "server")
  return toServer || Boolean(status && status.settings && status.settings.allow_render)
}

export function renderButtonState(status, scene, job) {
  const allowed = renderAllowed(status)
  const toServer = Boolean(status && status.target && status.target.render === "server")
  const running = Boolean(job && job.running)
  const approved = Boolean(scene && scene.approved)
  const label = "Render"
  let title = toServer
    ? `Render sends this script to the render server${status.target.host ? ` (${status.target.host})` : ""}`
    : "Render runs this script as Python on this PC"
  if (!approved) title += " and approves this version of it first"
  let disabled = false
  if (running) {
    disabled = true
    title = "A render is running"
  } else if (!allowed) {
    disabled = true
    title = "Rendering is off: turn on allow_render in Settings"
  } else if (scene && scene.syntax_error) {
    disabled = true
    title = "This file has a syntax error"
  }
  return { label, disabled, title }
}

// The first problem, with how to fix it, shown under the status strip.
export function firstProblem(status) {
  const list = (status && status.problems) || []
  return list.length ? list[0] : ""
}

export function takeLabel(take) {
  if (!take) return ""
  const base = take.name.replace(/^take\//, "").replace(/^crew\//, "")
  return `${base} (${take.ahead || 0} ahead)`
}

// The scene files a take changes (`scenes/<name>.py`), as bare names: what Approve covers.
export function takeScenes(take) {
  const names = ((take && take.files) || [])
    .map((file) => /^scenes\/([^/]+\.py)$/.exec(file.path))
    .filter(Boolean)
    .map((match) => match[1])
  return [...new Set(names)]
}

// The newest GIF reference of a take's renders, or "".
export function takeGif(take) {
  const row = ((take && take.recordings) || []).find((r) => r.gif_ref)
  return row ? row.gif_ref : ""
}

// "2 files, +10 -3" for the numstat rows of a take (a binary file counts as a file only).
export function statLabel(files) {
  const rows = files || []
  const added = rows.reduce((sum, f) => sum + (f.added || 0), 0)
  const removed = rows.reduce((sum, f) => sum + (f.removed || 0), 0)
  return `${rows.length} file${rows.length === 1 ? "" : "s"}, +${added} -${removed}`
}

// The two commits of a Compare, older first, given the log's order (newest first).
export function orderPair(picked, commits) {
  const order = (commits || []).map((c) => c.commit)
  const pair = [...picked].sort((a, b) => order.indexOf(b) - order.indexOf(a))
  return pair.length === 2 ? pair : []
}

// Tick a commit (or untick it); at most two stay ticked, the oldest tick drops out.
export function togglePick(picked, commit) {
  if (picked.includes(commit)) return picked.filter((c) => c !== commit)
  return [...picked, commit].slice(-2)
}

// Join renders to commits and keep the commit order. A row belongs to a commit when its `commit`
// (or the `<sha12>/` folder of its `name`) is a prefix of the commit's hash or the other way round.
// Rows that match no listed commit go in a last group.
export function groupByCommit(rows, commits) {
  const list = (commits || []).map((c) => ({ ...c, renders: [] }))
  const orphans = []
  for (const row of rows || []) {
    const key = String(row.commit || (row.name ? row.name.split("/")[0] : "") || "")
    const home = key
      ? list.find((c) => c.commit && (c.commit.startsWith(key) || key.startsWith(c.commit)))
      : undefined
    if (home) home.renders.push(row)
    else orphans.push(row)
  }
  if (orphans.length) {
    list.push({ commit: null, short: "", subject: "Renders from commits that are not listed", renders: orphans })
  }
  return list
}

// Recordings in the order given, grouped by their folder (the commit's first 12 digits).
export function groupRecordings(rows) {
  const groups = []
  const byKey = new Map()
  for (const row of rows || []) {
    const key = String((row.name || "").split("/")[0])
    if (!byKey.has(key)) {
      const group = { key, commit: row.commit || null, rows: [] }
      byKey.set(key, group)
      groups.push(group)
    }
    byKey.get(key).rows.push(row)
  }
  return groups
}

// One row per render: the MP4 and the GIF with the same stem (the name without its extension) share a row.
export function pairRenders(rows) {
  const out = []
  const byStem = new Map()
  for (const row of rows || []) {
    const name = row.name || ""
    const stem = name.replace(/\.(mp4|gif)$/, "")
    if (!byStem.has(stem)) {
      const entry = { stem, video: null, gif: null, clip: false }
      byStem.set(stem, entry)
      out.push(entry)
    }
    const entry = byStem.get(stem)
    if (name.endsWith(".gif")) entry.gif = row
    else entry.video = row
    if (row.clip) entry.clip = true
  }
  return out
}

// Recordings by branch: the default branch first, then each take, then whatever no listed commit owns.
// A commit belongs to the first group whose branch it is on (`on`, or `branches` for an older log); a take
// owns only the commits that are not on the default branch. A commit counts only when it has recordings.
// With `scene` set, only that scene's recordings stay (matched on the file or the class name).
export function groupByBranch(files, commits, takes, base = "main", scene = "") {
  const rows = (files || []).filter((f) => !scene || f.scene_file === scene || f.scene === scene)
  const known = new Map((commits || []).map((c) => [c.commit.slice(0, 12), c]))
  const onOf = (c) => (c.on && c.on.length ? c.on : c.branches || [])
  const folders = groupRecordings(rows)
  const placed = new Set()
  const take = (wanted) =>
    folders
      .filter((g) => !placed.has(g.key) && known.has(g.key) && wanted(known.get(g.key)))
      .map((g) => {
        placed.add(g.key)
        return { key: g.key, commit: known.get(g.key), rows: g.rows }
      })
  const groups = [{ branch: base, take: null, commits: take((c) => onOf(c).includes(base)) }]
  for (const row of takes || []) {
    groups.push({ branch: row.branch, take: row, commits: take((c) => onOf(c).includes(row.branch) && !onOf(c).includes(base)) })
  }
  const rest = folders.filter((g) => !placed.has(g.key)).map((g) => ({ key: g.key, commit: known.get(g.key) || null, rows: g.rows }))
  if (rest.length) groups.push({ branch: null, take: null, commits: rest })
  return scene ? groups.filter((g) => g.commits.length) : groups
}

// The scene file a recording came from, as a bare name ("a.py"), or "".
export const recordingScene = (file) => (file && (file.scene_file || file.scene)) || ""

