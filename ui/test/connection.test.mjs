// The pure parts of the connection banner, the job poller and the no-local-VM text.
import assert from "node:assert/strict"
import test from "node:test"

import { bannerText, classify, isDown } from "../lib/connection.mjs"
import { checklist, noLiveDesktop, noLiveText, renderAllowed, renderButtonState } from "../lib/format.mjs"
import { jobTiming, waitForJob } from "../lib/jobs.mjs"
import { ABSENT_DELAY, emptyLive, liveReducer, nextFrameDelay } from "../lib/live.mjs"

const failure = (status, body) => Object.assign(new Error(`HTTP ${status}`), { status, body: JSON.stringify(body) })

test("each way a call can fail lands in one connection state", () => {
  assert.equal(classify(failure(404, { code: "no_route", error: "No route" })).state, "no_route")
  assert.equal(classify(failure(401, { code: "unauthorized", error: "x" })).state, "unauthorized")
  assert.equal(classify(failure(502, { error: "backend unreachable" })).state, "unreachable")
  assert.equal(classify(failure(504, { error: "backend timeout" })).state, "unreachable")
  assert.equal(classify(new TypeError("Failed to fetch")).state, "unreachable")
  assert.equal(classify(failure(403, { code: "app_not_enabled", error: "off" })).state, "disabled")
  assert.equal(classify(failure(409, { code: "app_startup_approval_required", error: "wait" })).state, "disabled")
})

test("an answer from the backend about a thing is not a connection fault", () => {
  for (const [status, code] of [[404, "not_found"], [409, "busy"], [503, "not_running"], [403, "owner_only"], [400, "bad_arguments"]]) {
    const found = classify(failure(status, { code, error: "x" }))
    assert.equal(found.state, "other", code)
    assert.equal(isDown(found), false)
  }
})

test("every banner names the cause, what to do and keeps the backend's own sentence", () => {
  for (const state of ["no_route", "unauthorized", "unreachable", "disabled"]) {
    const banner = bannerText({ state, detail: "the detail" })
    assert.ok(banner.title && banner.todo && banner.detail === "the detail", state)
  }
  assert.equal(bannerText({ state: "ok" }), null)
  assert.equal(bannerText({ state: "other" }), null)
})

test("waitForJob polls until the job ends and returns its result", async () => {
  let polls = 0
  const api = { get: async (path) => (++polls < 3 ? { running: true } : { running: false, result: { ok: true, path } }) }
  const slept = []
  const result = await waitForJob(api, "revert-9", { sleep: async (ms) => slept.push(ms) })
  assert.deepEqual(result, { ok: true, path: "/jobs/revert-9" })
  assert.equal(polls, 3)
  assert.deepEqual(slept, [jobTiming.ms, jobTiming.ms])
})

test("waitForJob gives up with a sentence when a job runs past the limit", async () => {
  const api = { get: async () => ({ running: true }) }
  const before = jobTiming.limitMs
  jobTiming.limitMs = -1
  const result = await waitForJob(api, "push-1", { sleep: async () => {} })
  jobTiming.limitMs = before
  assert.equal(result.ok, false)
  assert.match(result.error, /still running/)
})

test("no local VM: the text, the checklist and the render button follow the server", () => {
  const status = { desk: "art98", ffmpeg: false, settings: { allow_render: false }, target: { render: "server", host: "render.example.org", live: false } }
  assert.equal(noLiveDesktop(status), true)
  assert.equal(noLiveText(status), "Live view not available: renders go to the render server (render.example.org).")
  const items = checklist(status)
  assert.deepEqual(items.map((i) => i.id), ["server", "ffmpeg"])
  assert.equal(items[0].ok, true)
  assert.equal(renderAllowed(status), true)
  assert.equal(renderButtonState(status, { approved: true }, { running: false }).disabled, false)
  assert.equal(checklist({ ...status, target: { render: "server", host: null, live: false } })[0].ok, false)
})

test("a local target is unchanged: allow_render gates the button", () => {
  const status = { settings: { allow_render: false }, target: { render: "local", host: null, live: true } }
  assert.equal(noLiveDesktop(status), false)
  assert.equal(renderButtonState(status, {}, { running: false }).disabled, true)
})

test("a live answer of no_local_vm is a quiet absent state and polls slowly", () => {
  const state = liveReducer(emptyLive, { type: "absent", reason: "none" })
  assert.equal(state.absent, true)
  assert.equal(state.failures, 0)
  assert.equal(nextFrameDelay("absent", 1000, { ok: true }), ABSENT_DELAY)
})
