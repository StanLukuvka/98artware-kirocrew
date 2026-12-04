import assert from "node:assert/strict"
import test from "node:test"

import { HIDDEN_DELAY, STATUS_INTERVAL, createPoller, emptyLive, isAbort, liveAlt, liveReason, liveReducer, nextFrameDelay, shownReason } from "../lib/live.mjs"

test("the screenshot source asks every interval and VNC every 250 ms", () => {
  assert.equal(nextFrameDelay("screenshot", 1000, { ok: true }), 1000)
  assert.equal(nextFrameDelay("vnc", 1000, { ok: true }), 250)
  assert.equal(nextFrameDelay("vnc", 5000, undefined), 250)
})

test("the interval is kept inside the range the setting allows", () => {
  assert.equal(nextFrameDelay("screenshot", 10, { ok: true }), 250)
  assert.equal(nextFrameDelay("screenshot", 99999, { ok: true }), 10000)
  assert.equal(nextFrameDelay("screenshot", "abc", { ok: true }), 1000)
})

test("after errors the wait doubles up to 5000 ms and one success resets it", () => {
  const waits = [1, 2, 3, 4, 5].map((failures) => nextFrameDelay("screenshot", 1000, { ok: false, failures }))
  assert.deepEqual(waits, [2000, 4000, 5000, 5000, 5000])
  const vnc = [1, 2, 3, 4, 5, 6].map((failures) => nextFrameDelay("vnc", 1000, { ok: false, failures }))
  assert.deepEqual(vnc, [500, 1000, 2000, 4000, 5000, 5000])
  assert.equal(nextFrameDelay("screenshot", 1000, { ok: true }), 1000)
  assert.equal(nextFrameDelay("screenshot", 1000, { ok: false }), 2000)
})

test("a frame becomes the shown frame and clears an earlier reason", () => {
  const failed = liveReducer(emptyLive, { type: "unavailable", reason: "busy" })
  const state = liveReducer(failed, { type: "frame", url: "blob:1", version: 4, source: "vnc" })
  assert.deepEqual(state.frame, { url: "blob:1", version: 4, source: "vnc" })
  assert.equal(state.reason, "")
  assert.equal(state.failures, 0)
  assert.equal(state.source, "vnc")
})

test("a 204 keeps the frame and clears the reason", () => {
  const shown = liveReducer(emptyLive, { type: "frame", url: "blob:1", version: 1, source: "screenshot" })
  const failed = liveReducer(shown, { type: "unavailable", reason: "busy: a render holds the VM" })
  const same = liveReducer(failed, { type: "unchanged", source: "screenshot" })
  assert.equal(same.frame.url, "blob:1")
  assert.equal(same.reason, "")
  assert.equal(same.failures, 0)
})

test("a 503 keeps the last frame and shows the reason over it", () => {
  const shown = liveReducer(emptyLive, { type: "frame", url: "blob:9", version: 2, source: "screenshot" })
  const busy = liveReducer(shown, { type: "unavailable", reason: "busy: a render holds the VM" })
  assert.equal(busy.frame.url, "blob:9")
  assert.equal(busy.reason, "busy: a render holds the VM")
  assert.equal(busy.failures, 1)
  assert.equal(liveReducer(busy, { type: "error", reason: "network" }).failures, 2)
  assert.equal(liveReducer(emptyLive, { type: "error" }).reason, "The live view is not available.")
  assert.equal(liveReducer(shown, { type: "other" }), shown)
})

test("liveReason reads the error sentence from a 503 body", () => {
  assert.equal(liveReason({ status: 503, body: JSON.stringify({ error: "the VM is not running" }) }), "the VM is not running")
  assert.equal(liveReason({ body: "oops", message: "network down" }), "network down")
  assert.equal(liveReason(undefined), "The live view is not available.")
})

test("the text alternative names the source and the size", () => {
  const state = liveReducer(emptyLive, { type: "frame", url: "blob:1", version: 1, source: "vnc" })
  assert.equal(liveAlt(state, [1024, 768]), "Windows 98 desktop, vnc view, 1024 by 768 pixels")
  assert.equal(liveAlt(emptyLive, null), "Windows 98 desktop, screenshot view, size not known yet")
})

// A fake clock: timers are kept in a list and fired by hand.
function clock() {
  const timers = []
  return {
    timers,
    setTimer: (fn, ms) => {
      const timer = { fn, ms, live: true }
      timers.push(timer)
      return timer
    },
    clearTimer: (timer) => {
      if (timer) timer.live = false
    },
    fire: async () => {
      const next = timers.filter((t) => t.live).pop()
      next.live = false
      await next.fn()
    },
    pending: () => timers.filter((t) => t.live),
  }
}

test("status is polled every 2 to 3 seconds", () => {
  assert.ok(STATUS_INTERVAL >= 2000 && STATUS_INTERVAL <= 3000)
})

test("the poller runs now, then books the next run after the delay", async () => {
  const c = clock()
  let runs = 0
  const poller = createPoller({ fn: async () => { runs += 1 }, delay: 2500, setTimer: c.setTimer, clearTimer: c.clearTimer })
  await poller.start()
  assert.equal(runs, 1)
  assert.deepEqual(c.pending().map((t) => t.ms), [2500])
  await c.fire()
  assert.equal(runs, 2)
})

test("a delay function sees the last result, so live_interval_ms keeps its meaning", async () => {
  const c = clock()
  const poller = createPoller({
    fn: async () => ({ ok: true, source: "screenshot" }),
    delay: (last) => nextFrameDelay(last && last.source, 1500, last),
    setTimer: c.setTimer,
    clearTimer: c.clearTimer,
  })
  await poller.start()
  assert.deepEqual(c.pending().map((t) => t.ms), [1500])
})

test("a new run never starts while one is in flight", async () => {
  const c = clock()
  let runs = 0
  let release
  const poller = createPoller({
    fn: () => { runs += 1; return new Promise((resolve) => { release = resolve }) },
    delay: 1000,
    setTimer: c.setTimer,
    clearTimer: c.clearTimer,
  })
  const first = poller.start()
  poller.wake()
  poller.start()
  assert.equal(runs, 1)
  release({ ok: true })
  await first
  assert.equal(runs, 1)
  assert.equal(c.pending().length, 1)
})

test("a hidden tab makes no request, looks again slowly, and wakes at once when shown", async () => {
  const c = clock()
  let shown = false
  let runs = 0
  const poller = createPoller({ fn: async () => { runs += 1 }, delay: 2500, visible: () => shown, setTimer: c.setTimer, clearTimer: c.clearTimer })
  await poller.start()
  assert.equal(runs, 0)
  assert.deepEqual(c.pending().map((t) => t.ms), [HIDDEN_DELAY])
  shown = true
  await poller.wake()
  assert.equal(runs, 1)
  assert.deepEqual(c.pending().map((t) => t.ms), [2500])
})

test("stop cancels the booked run and a failed run is retried at the delay", async () => {
  const c = clock()
  const poller = createPoller({ fn: async () => { throw new Error("x") }, delay: (last) => (last && last.ok === false ? 7 : 1), setTimer: c.setTimer, clearTimer: c.clearTimer })
  await poller.start()
  assert.deepEqual(c.pending().map((t) => t.ms), [7])
  poller.stop()
  assert.equal(c.pending().length, 0)
})

test("an aborted request is recognised and is not a failure", () => {
  assert.equal(isAbort({ name: "AbortError", message: "x" }), true)
  assert.equal(isAbort({ message: "The user aborted a request." }), true)
  assert.equal(isAbort(new Error("net::ERR_ABORTED")), true)
  assert.equal(isAbort({ status: 503, message: "busy" }), false)
  assert.equal(isAbort(null), false)
})

test("a reason the page already shows as a problem line is not repeated in the live box", () => {
  const problem = "No VM token is set. Ask the owner to enter the VM token in Settings."
  assert.equal(shownReason(problem, [problem]), "")
  assert.equal(shownReason("busy: a render holds the VM", [problem]), "busy: a render holds the VM")
  assert.equal(shownReason("busy", undefined), "busy")
})
