// The status strip: one row of small sunken panels, each a dot, a few words and a tooltip.
// The state-to-colour mapping and the words are pure functions, tested with `node --test`.
import { React, h } from "./h.mjs"
import { bannerText } from "./connection.mjs"
import { useClock } from "./live.mjs"
import { HelpLink } from "./helplink.mjs"
import { NOT_NEEDED, firstProblem, holderLabel, noLiveDesktop, renderAllowed, serverTarget } from "./format.mjs"

// The four states and the colour each one draws. Every item also says its state in words.
export const STATE_COLOURS = { ok: "green", busy: "amber", bad: "red", off: "grey" }
export const LEGEND = "Green: working. Amber: busy or waiting. Red: broken and blocking. Grey: off or not used."

const BACKEND_WORDS = {
  no_route: "Backend: unknown address",
  unauthorized: "Backend: refused",
  unreachable: "Backend: not answering",
  disabled: "Backend: not running",
}

// "0:07", "12:03" or "1:02:03" for a number of seconds.
export function elapsedLabel(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = String(total % 60).padStart(2, "0")
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`
}

const item = (id, state, text, detail, extra) => ({ id, state, text, detail, ...extra })

// The VM item has four states, named by the backend (`status.vm`, from art98_crew/vmstate.py): running
// (green), rendering (amber), stopped (grey) and unknown (grey; red only while it blocks something
// the owner is trying). Renders on a server with no local VM have no VM item. A revert or push that holds the VM shows in the
// separate job item; the VM item stays "running" and its tooltip names the holder.
function vmItem(s, now) {
  if (noLiveDesktop(s) || s.vm === "none") return null
  if (serverTarget(s) && s.vm !== "running" && s.vm !== "rendering") {
    return item("vm", "off", "VM: not needed", `${NOT_NEEDED}.`)
  }
  if (s.vm === "rendering") {
    const act = s.activity
    const scene = act && act.kind === "render" && act.name ? ` ${act.name}` : ""
    const started = s.render && s.render.started
    const since = started ? ` It has run for ${elapsedLabel(now / 1000 - started)}.` : ""
    return item("vm", "busy", `VM: rendering${scene}`, `A render holds the VM.${since} Other actions wait until it is done. You can watch it in the live view.`)
  }
  if (s.vm === "running") {
    const holder = s.vm_holder ? ` ${s.vm_holder[0].toUpperCase()}${s.vm_holder.slice(1)} holds it for now; other actions wait.` : ""
    return item("vm", "ok", "VM: running", `The VM answers.${holder} You can ask the director to act, open the live view or render.`)
  }
  if (s.vm === "stopped") {
    return item("vm", "off", "VM: stopped", "art98 reports that the VM is not running. Start it yourself (art98 vm start; on a new machine run art98 up once first), then this updates. Nothing else to check.")
  }
  // Unknown: the VM did not answer, the token is wrong, or the checkout was not found.
  const reachable = Boolean(s.art98 && s.art98.version)
  const why = s.note || firstProblem(s)
  const render = s.render || {}
  const failed = Boolean(render.last && render.last.result && render.last.result.ok === false)
  const blocking = Boolean(render.running || failed || (s.jobs && s.jobs.length))
  const tried = reachable
    ? "The app asked art98 for the VM state and got no answer."
    : "The app looked for the art98 checkout and could not read it."
  return item("vm", blocking ? "bad" : "off", "VM: unknown", `${tried}${why ? ` ${why}` : ""} Check the art98 checkout, the VM token and that the VM is up (Settings, Check The VM and art98).`, { help: "vmUnknown" })
}

function rendersItem(s) {
  const target = s.target || {}
  if (target.render !== "server") return item("renders", "ok", "Renders: local VM", "Renders run on the VM of this PC.")
  const host = target.host
  // A check made with other settings (target, URL, headers) says nothing about these ones.
  const check = s.server_check && !s.server_check.stale ? s.server_check : null
  const changed = Boolean(s.server_check && s.server_check.stale)
  if (!host) return item("renders", "bad", "Renders: server not set", "Renders go to a render server, but no address is set. Fill in the render server URL in Settings.", { help: "render" })
  if (check && check.ok === true) return item("renders", "ok", `Renders: ${host}, check passed`, `Renders go to ${host}. The last check in Settings passed.`)
  if (check && check.ok === false) return item("renders", "bad", `Renders: ${host}, check failed`, `Renders go to ${host}, but the last check failed. Press Check Rendering in Settings to see why.`, { help: "checkRendering" })
  const why = changed ? " The settings changed since the last check." : ""
  return item("renders", "off", `Renders: ${host}, not checked`, `Renders go to ${host}.${why} Press Check Rendering in Settings to test it.`, { help: "checkRendering" })
}

function liveItem(s) {
  if (s.vnc) return item("live", "ok", "Live: VNC", `The live view reads the VNC screen at ${s.vnc}.`)
  if (noLiveDesktop(s)) return item("live", "off", "Live: not available", "A render server has no desktop to show here.")
  return item("live", "off", "Live: screenshots", "VNC is off, so the live view uses screenshots. Set vnc_address in Settings for a smoother view.")
}

function blockers(s) {
  const out = []
  const remote = noLiveDesktop(s)
  if (!remote && s.token === "missing" && serverTarget(s)) {
    out.push(item("token", "off", "Token: not needed", `${NOT_NEEDED}.`))
  } else if (!remote && s.token === "missing") {
    out.push(item("token", "bad", "Token missing", "No VM token is set, so nothing can reach the VM. Set the VM token in Settings.", { help: "tokenMissing" }))
  }
  if (!remote && !renderAllowed(s)) {
    out.push(item("render", "busy", "Render off", "Renders on this PC are off. Turn on Allow renders on this PC in Settings."))
  }
  return out
}

// What is running: a render, a Request desk request, a revert or a push, with the time since it
// started; or a failed last render. A request is one job item, like a render: it says whether it
// runs or waits, and how many more are queued.
function requestText(requests, withRender) {
  const running = requests.find((r) => r.state === "running")
  const more = requests.length - (running ? 1 : 0)
  if (withRender) return ` + ${requests.length} request${requests.length === 1 ? "" : "s"}`
  if (running) return `Request ${running.template}${more > 0 ? ` + ${more} waiting` : ""}`
  const first = requests[0]
  return `Request waiting, place ${first.position}${requests.length > 1 ? ` + ${requests.length - 1} more` : ""}`
}

function jobItems(s, job, now) {
  const out = []
  const render = s.render || {}
  const requests = s.requests || []
  const running = Boolean((job && job.running) || render.running)
  const started = (job && job.started) || render.started
  const since = started ? elapsedLabel(now / 1000 - started) : ""
  if (running) {
    const position = (job && job.position) || render.position
    const act = s.activity
    const name = act && act.kind === "render" && act.name ? ` ${act.name}` : ""
    const base = position > 1 ? `Render${name} waiting, place ${position}` : `Render${name}`
    const text = requests.length ? base + requestText(requests, true) : base
    out.push(item("job-render", "busy", text, "A render is running. Its files appear in Recordings when it ends.", { elapsed: since }))
  } else if (requests.length) {
    const first = requests[0]
    const detail = "Someone asked the Request desk for a GIF. Requests wait their turn behind the owner's renders. Its files appear in Recordings when it ends."
    out.push(item("job-render", "busy", requestText(requests, false), detail, { elapsed: first.since ? elapsedLabel(now / 1000 - first.since) : "" }))
  } else if (render.last && render.last.result && render.last.result.ok === false) {
    const error = render.last.result.error
    out.push(item("job-render", "bad", "Last render failed", `${error || "No message."} Fix the scene and render again.`))
  }
  for (const op of s.jobs || []) {
    const label = op.kind === "revert" ? "Revert" : op.kind === "push" ? "Push" : op.kind
    out.push(item(`job-${op.kind}`, "busy", label, `A ${op.kind} is running.`, { elapsed: op.started ? elapsedLabel(now / 1000 - op.started) : "" }))
  }
  return out
}

// The items of the strip, in order, from the status, the connection state and the render job.
export function statusItems(status, connection, job, now = Date.now()) {
  const banner = bannerText(connection)
  if (banner) {
    const word = BACKEND_WORDS[connection.state] || BACKEND_WORDS.unreachable
    return [item("backend", "bad", word, `${banner.title} ${banner.todo}`, { help: "backend" })]
  }
  if (!status) return [item("loading", "busy", "Loading status", "The backend is starting or the first answer has not arrived yet.")]
  return [vmItem(status, now), rendersItem(status), liveItem(status), ...blockers(status), ...jobItems(status, job, now)].filter(Boolean)
}

export function StatusStrip({ status, connection, job, compact = false }) {
  const running = Boolean((job && job.running) || (status && status.render && status.render.running) || (status && status.jobs && status.jobs.length) || (status && status.requests && status.requests.length))
  const now = useClock(running)
  const items = statusItems(status, connection, job, now).filter((entry) => !(compact && entry.id === "live"))
  return h(
    "div",
    { className: `a98-statusbar a98-strip${compact ? " a98-strip-compact" : ""}`, role: "status", "aria-live": "polite", "aria-label": "Status" },
    ...items.map((entry) =>
      h(
        "span",
        { key: entry.id, className: `a98-cell a98-sunken a98-stat a98-stat-${entry.state}`, title: `${entry.detail} ${LEGEND}` },
        h("span", { className: `a98-dot a98-dot-${entry.state}`, "aria-hidden": "true" }),
        h("span", null, entry.text),
        entry.elapsed ? h("span", { className: "a98-elapsed", "aria-live": "off" }, entry.elapsed) : null,
        entry.help && !compact ? h(HelpLink, { to: entry.help, label: `How to fix: ${entry.text}` }, "?") : null,
      ),
    ),
  )
}
