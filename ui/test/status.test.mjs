// The status strip: which state (colour) each situation gets, and that every item says it in words.
import assert from "node:assert/strict"
import test from "node:test"

import { CONNECTED, classify } from "../lib/connection.mjs"
import { LEGEND, STATE_COLOURS, elapsedLabel, statusItems } from "../lib/status.mjs"

const ready = {
  desk: "art98",
  vm: "running",
  token: "set",
  vnc: null,
  art98: { version: "0.4.1", commit: "abc1234" },
  activity: null,
  problems: [],
  render: { running: false },
  jobs: [],
  server_check: null,
  target: { render: "local", host: null, live: true },
  settings: { allow_render: true },
}
const by = (items, id) => items.find((i) => i.id === id)
const items = (status, extra = {}) => statusItems(status, extra.connection || CONNECTED, extra.job, extra.now || 1_000_000)

test("a running VM, local renders and a screenshot live view are green, green and grey", () => {
  const list = items(ready)
  assert.deepEqual([by(list, "vm").state, by(list, "renders").state, by(list, "live").state], ["ok", "ok", "off"])
  assert.equal(by(list, "vm").text, "VM: running")
  assert.deepEqual(list.map((i) => i.id), ["vm", "renders", "live"])
})

test("VNC on makes the live item green", () => {
  assert.deepEqual([by(items({ ...ready, vnc: "127.0.0.1:5900" }), "live").state, by(items({ ...ready, vnc: "127.0.0.1:5900" }), "live").text], ["ok", "Live: VNC"])
})

test("a busy VM is amber and names the scene being rendered", () => {
  const vm = by(items({ ...ready, vm: "rendering", activity: { kind: "render", name: "intro.py" } }), "vm")
  assert.deepEqual([vm.state, vm.text], ["busy", "VM: rendering intro.py"])
})

test("a revert or push holding the VM leaves it running and names the holder in the tooltip", () => {
  const held = { ...ready, vm: "running", vm_holder: "a revert", jobs: [{ kind: "revert", started: 1 }] }
  const vm = by(items(held), "vm")
  assert.deepEqual([vm.state, vm.text], ["ok", "VM: running"])
  assert.match(vm.detail, /A revert holds it/)
  assert.equal(by(items(held), "job-revert").state, "busy")
  const other = by(items({ ...ready, vm: "running", vm_holder: "another client" }), "vm")
  assert.equal(other.text, "VM: running")
  assert.match(other.detail, /Another client holds it/)
})

test("no VM item ever says busy or paused, and each one says what to do", () => {
  const states = ["running", "rendering", "stopped", "unknown"]
  for (const vm of states) {
    const entry = by(items({ ...ready, vm }), "vm")
    assert.doesNotMatch(`${entry.text} ${entry.detail}`, /busy|paused/i, vm)
    assert.match(entry.detail, /You can|Start it|Check the|Other actions wait/, vm)
  }
  assert.match(by(items({ ...ready, vm: "stopped" }), "vm").detail, /art98 vm start/)
})

test("a running VM is green, a stopped VM is grey", () => {
  const stopped = by(items({ ...ready, vm: "stopped", problems: ["The VM is not running."] }), "vm")
  assert.deepEqual([stopped.state, stopped.text], ["off", "VM: stopped"])
  assert.deepEqual([by(items(ready), "vm").state, by(items(ready), "vm").text], ["ok", "VM: running"])
})

test("an unknown VM is grey, and red only when it blocks a render the owner started", () => {
  const lost = { ...ready, vm: "unknown", art98: { dir: null, version: null, commit: null }, note: "No art98 checkout." }
  const idle = by(items(lost), "vm")
  assert.deepEqual([idle.state, idle.text], ["off", "VM: unknown"])
  assert.match(idle.detail, /No art98 checkout/)
  assert.match(idle.detail, /looked for the art98 checkout/)
  assert.match(idle.detail, /Check the art98 checkout, the VM token/)
  const failed = { ...lost, render: { running: false, last: { result: { ok: false, error: "x" } } } }
  assert.equal(by(items(failed), "vm").state, "bad")
  const unanswered = by(items({ ...ready, vm: "unknown" }), "vm")
  assert.equal(unanswered.text, "VM: unknown")
  assert.match(unanswered.detail, /asked art98 for the VM state/)
})

test("a remote-only setup has no VM item", () => {
  const remote = { ...ready, vm: "unknown", target: { render: "server", host: "render.example.org", live: false } }
  const list = items(remote)
  assert.equal(by(list, "vm"), undefined)
  assert.deepEqual([by(list, "live").state, by(list, "live").text], ["off", "Live: not available"])
  assert.equal(by(list, "token"), undefined, "no token item without a local VM")
  const vnc = by(items({ ...remote, vnc: "127.0.0.1:5900" }), "live")
  assert.deepEqual([vnc.state, vnc.text], ["ok", "Live: VNC"])
})

test("renders on a server show the host and whether the last check passed", () => {
  const remote = { ...ready, target: { render: "server", host: "render.example.org", live: false } }
  const pick = (check) => by(items({ ...remote, server_check: check }), "renders")
  assert.deepEqual([pick({ ok: true, at: 1 }).state, pick({ ok: true, at: 1 }).text], ["ok", "Renders: render.example.org, check passed"])
  assert.deepEqual([pick({ ok: false, at: 1 }).state, pick({ ok: false, at: 1 }).text], ["bad", "Renders: render.example.org, check failed"])
  assert.deepEqual([pick(null).state, pick(null).text], ["off", "Renders: render.example.org, not checked"])
  const stale = by(items({ ...remote, server_check: { ok: true, at: 1, stale: true } }), "renders")
  assert.deepEqual([stale.state, stale.text], ["off", "Renders: render.example.org, not checked"])
  assert.match(stale.detail, /settings changed since the last check/)
  const kept = by(items({ ...remote, server_check: { ok: true, at: 1, stale: false } }), "renders")
  assert.equal(kept.text, "Renders: render.example.org, check passed")
  const unset = by(items({ ...remote, target: { render: "server", host: null, live: false } }), "renders")
  assert.deepEqual([unset.state, unset.text], ["bad", "Renders: server not set"])
})

test("a missing token is red and render off is amber, and both show only when they block", () => {
  assert.equal(by(items(ready), "token"), undefined)
  assert.equal(by(items(ready), "render"), undefined)
  const token = by(items({ ...ready, token: "missing" }), "token")
  assert.deepEqual([token.state, token.text], ["bad", "Token missing"])
  const off = by(items({ ...ready, settings: { allow_render: false } }), "render")
  assert.deepEqual([off.state, off.text], ["busy", "Render off"])
})

test("a running render is amber with the scene and the time since it started", () => {
  const status = { ...ready, vm: "rendering", activity: { kind: "render", name: "intro.py" }, render: { running: true, started: 1000 - 125, position: 1 } }
  const job = by(items(status, { now: 1_000_000 }), "job-render")
  assert.deepEqual([job.state, job.text, job.elapsed], ["busy", "Render intro.py", "2:05"])
  const queued = by(items({ ...status, render: { ...status.render, position: 2 } }), "job-render")
  assert.match(queued.text, /waiting, place 2/)
})

test("a revert or a push in the backend's job list is amber with its own time", () => {
  const list = items({ ...ready, jobs: [{ kind: "revert", job: "revert-1", started: 990 }, { kind: "push", job: "push-1", started: 900 }] })
  assert.deepEqual([by(list, "job-revert").text, by(list, "job-revert").elapsed, by(list, "job-revert").state], ["Revert", "0:10", "busy"])
  assert.deepEqual([by(list, "job-push").text, by(list, "job-push").elapsed], ["Push", "1:40"])
})

test("a failed last render is red until the next one runs", () => {
  const failed = { ...ready, render: { running: false, last: { job: "r-1", result: { ok: false, error: "The scene raised an error." } } } }
  const item = by(items(failed), "job-render")
  assert.deepEqual([item.state, item.text], ["bad", "Last render failed"])
  assert.match(item.detail, /scene raised an error/)
  assert.equal(by(items({ ...ready, render: { running: false, last: { job: "r-1", result: { ok: true } } } }), "job-render"), undefined)
})

test("while the backend does not answer the strip is one red item, not stale values", () => {
  const down = classify(Object.assign(new Error("x"), { status: 502 }))
  const list = items(ready, { connection: down })
  assert.equal(list.length, 1)
  assert.deepEqual([list[0].state, list[0].text], ["bad", "Backend: not answering"])
  const noRoute = items(ready, { connection: classify(Object.assign(new Error("x"), { status: 404, body: JSON.stringify({ code: "no_route", error: "x" }) })) })
  assert.equal(noRoute[0].text, "Backend: unknown address")
})

test("before the first answer the strip is one amber item", () => {
  const list = items(null)
  assert.deepEqual(list.map((i) => [i.state, i.text]), [["busy", "Loading status"]])
})

test("any answer from the backend, unknown or running, takes the strip out of Loading status", () => {
  for (const vm of ["unknown", "running"]) {
    const list = items({ ...ready, vm, note: vm === "unknown" ? "The VM status failed (TypeError)." : undefined })
    assert.ok(list.length > 0 && !list.some((i) => i.text === "Loading status"), vm)
  }
})

test("every item has words, a known state and a tooltip with the legend, whatever the situation", () => {
  const situations = [
    ready,
    { ...ready, vm: "rendering", activity: { kind: "render", name: "a.py" }, render: { running: true, started: 1, position: 1 }, jobs: [{ kind: "push", started: 1 }] },
    { ...ready, vm: "stopped", token: "missing", settings: { allow_render: false }, render: { running: false, last: { result: { ok: false } } } },
    { ...ready, target: { render: "server", host: "h.example.org", live: false }, server_check: { ok: false } },
    null,
  ]
  for (const status of situations) {
    for (const entry of items(status)) {
      assert.ok(entry.text && entry.text.trim().length > 3, `${entry.id} has words`)
      assert.ok(Object.hasOwn(STATE_COLOURS, entry.state), `${entry.id} has a known state`)
      assert.ok(entry.detail.length > 10, `${entry.id} has a detail for the tooltip`)
    }
  }
  assert.deepEqual(STATE_COLOURS, { ok: "green", busy: "amber", bad: "red", off: "grey" })
  for (const word of ["Green", "Amber", "Red", "Grey"]) assert.match(LEGEND, new RegExp(word))
})

test("elapsedLabel counts minutes and seconds, and hours when needed", () => {
  assert.equal(elapsedLabel(7), "0:07")
  assert.equal(elapsedLabel(723), "12:03")
  assert.equal(elapsedLabel(3723), "1:02:03")
  assert.equal(elapsedLabel(-5), "0:00")
})

test("a queued request is one amber job item with its place, and a running one names its template", () => {
  const waiting = by(items({ ...ready, requests: [{ ticket: "q-1", template: "calculator", state: "waiting", position: 2, since: 990 }] }), "job-render")
  assert.deepEqual([waiting.state, waiting.text, waiting.elapsed], ["busy", "Request waiting, place 2", "0:10"])
  const running = by(items({ ...ready, requests: [{ ticket: "q-1", template: "calculator", state: "running", position: 1, since: 990 }, { ticket: "q-2", template: "paint-doodle", state: "waiting", position: 2, since: 995 }] }), "job-render")
  assert.equal(running.text, "Request calculator + 1 waiting")
  const more = by(items({ ...ready, requests: [{ state: "waiting", position: 1 }, { state: "waiting", position: 2 }] }), "job-render")
  assert.equal(more.text, "Request waiting, place 1 + 1 more")
})

test("an owner render and a request share the one job item", () => {
  const status = { ...ready, render: { running: true, started: 900, position: 1 }, activity: { kind: "render", name: "intro.py" }, requests: [{ state: "waiting", position: 2 }, { state: "waiting", position: 3 }] }
  const list = items(status)
  assert.equal(list.filter((i) => i.id === "job-render").length, 1)
  assert.equal(by(list, "job-render").text, "Render intro.py + 2 requests")
})

test("no request in the status adds no job item and a failed render still shows", () => {
  assert.equal(by(items({ ...ready, requests: [] }), "job-render"), undefined)
  const failed = { ...ready, requests: [], render: { running: false, last: { result: { ok: false, error: "x" } } } }
  assert.equal(by(items(failed), "job-render").text, "Last render failed")
})

test("with the server as target there is no VM or token chip, whether or not art98_dir is set", () => {
  const server = { ...ready, vm: "unknown", token: "missing", art98: { version: null }, target: { render: "server", host: "render.example.org", live: true } }
  const list = items(server)
  assert.equal(by(list, "vm"), undefined)
  assert.equal(by(list, "token"), undefined)
  assert.equal(by(list, "live").text, "Live: not available")
  assert.ok(!list.some((i) => i.state === "bad"), "nothing is red")
  const local = items({ ...server, target: { render: "local", host: null, live: true } })
  assert.equal(by(local, "token").state, "bad")
  assert.notEqual(by(local, "vm").text, "VM: not needed")
})
