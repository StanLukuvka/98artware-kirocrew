import assert from "node:assert/strict"
import test from "node:test"

import {
  agoLabel,
  bytesLabel,
  checklist,
  firstProblem,
  groupByCommit,
  groupRecordings,
  needsSetup,
  noLiveDesktop,
  orderPair,
  pairRenders,
  renderButtonState,
  statLabel,
  takeGif,
  takeLabel,
  takeScenes,
  togglePick,
} from "../lib/format.mjs"
import { nextTabId } from "../lib/win98.mjs"
import { errorCode, errorText, mediaPath } from "../lib/api.mjs"

const ready = {
  desk: "art98",
  vm: "running",
  token: "set",
  vnc: null,
  ffmpeg: true,
  art98: { version: "0.4.1", commit: "abc1234" },
  problems: [],
  settings: { allow_render: true },
}

test("bytesLabel names bytes, kilobytes, megabytes and gigabytes", () => {
  assert.equal(bytesLabel(0), "0 B")
  assert.equal(bytesLabel(1023), "1023 B")
  assert.equal(bytesLabel(1536), "1.5 KB")
  assert.equal(bytesLabel(5 * 1024 * 1024), "5.0 MB")
  assert.equal(bytesLabel(3 * 1024 ** 3), "3.0 GB")
  assert.equal(bytesLabel(-1), "")
  assert.equal(bytesLabel("x"), "")
})

test("agoLabel reads ISO times and epoch seconds", () => {
  const now = Date.parse("2026-12-03T10:00:00-08:00")
  assert.equal(agoLabel("2026-12-03T09:59:50-08:00", now), "just now")
  assert.equal(agoLabel("2026-12-03T09:55:00-08:00", now), "5 min ago")
  assert.equal(agoLabel("2026-12-03T07:00:00-08:00", now), "3 h ago")
  assert.equal(agoLabel(now / 1000 - 2 * 86400, now), "2 d ago")
  assert.equal(agoLabel("not a time", now), "")
})

test("checklist puts the required items first, in the order to fix them, and marks each", () => {
  const items = checklist({ desk: "art98", vm: "stopped", token: "missing", art98: {}, problems: [] })
  assert.deepEqual(
    items.map((item) => item.id),
    ["checkout", "python", "token", "vm", "vnc", "ffmpeg", "render"],
  )
  assert.deepEqual(
    items.map((item) => item.order),
    [1, 2, 3, 4, 5, 6, 7],
  )
  assert.deepEqual(
    items.map((item) => item.required),
    [true, true, true, true, false, false, false],
  )
  assert.equal(items[0].ok, false)
  assert.equal(items[0].setting, "art98_dir")
  assert.equal(items[2].setting, "vm_token")
  assert.ok(items.every((item) => typeof item.text === "string" && item.text.length > 0))
})

test("checklist marks a ready setup done and the optional items by what is present", () => {
  const items = Object.fromEntries(checklist(ready).map((item) => [item.id, item]))
  for (const id of ["checkout", "python", "token", "vm", "ffmpeg", "render"]) assert.equal(items[id].ok, true, id)
  assert.equal(items.vnc.ok, false)
  assert.equal(items.vnc.required, false)
  assert.equal(needsSetup(ready), false)
})

test("checklist blames Python when a problem names it", () => {
  const sick = { ...ready, problems: ["The checkout needs Python 3.12 but Crew runs 3.11"] }
  assert.equal(checklist(sick).find((item) => item.id === "python").ok, false)
  assert.equal(needsSetup(sick), true)
  assert.equal(needsSetup({ ...ready, token: "missing" }), true)
  assert.equal(needsSetup({ ...ready, vm: "stopped" }), true)
  assert.equal(needsSetup(null), false)
})

test("renderButtonState is disabled while a job runs and when allow_render is false", () => {
  const scene = { name: "a.py", approved: true, dirty: false }
  assert.deepEqual(renderButtonState(ready, scene, { running: false }), {
    label: "Render",
    disabled: false,
    title: "Render runs this script as Python on this PC",
  })
  const running = renderButtonState(ready, scene, { running: true })
  assert.equal(running.disabled, true)
  assert.match(running.title, /running/)
  const off = renderButtonState({ ...ready, settings: { allow_render: false } }, scene, null)
  assert.equal(off.disabled, true)
  assert.match(off.title, /allow_render/)
})

test("renderButtonState reads Render and says it approves a version that is not approved", () => {
  const state = renderButtonState(ready, { name: "a.py", approved: false }, null)
  assert.equal(state.label, "Render")
  assert.equal(state.disabled, false)
  assert.match(state.title, /Render runs this script as Python on this PC/)
  assert.match(state.title, /approves/)
  assert.doesNotMatch(state.title, /commit/i)
})

test("renderButtonState refuses a file with a syntax error", () => {
  const state = renderButtonState(ready, { name: "a.py", syntax_error: true }, null)
  assert.equal(state.disabled, true)
})

test("groupByCommit keeps the commit order and joins renders to their commits", () => {
  const commits = [
    { commit: "c".repeat(40), short: "ccccccc", subject: "third" },
    { commit: "b".repeat(40), short: "bbbbbbb", subject: "second" },
    { commit: "a".repeat(40), short: "aaaaaaa", subject: "first" },
  ]
  const rows = [
    { commit: "a".repeat(40), scene_file: "x.py", t: 1 },
    { commit: "c".repeat(40), scene_file: "y.py", t: 2 },
    { commit: "a".repeat(40), scene_file: "z.py", t: 3 },
  ]
  const groups = groupByCommit(rows, commits)
  assert.deepEqual(groups.map((g) => g.subject), ["third", "second", "first"])
  assert.deepEqual(groups.map((g) => g.renders.length), [1, 0, 2])
  assert.deepEqual(groups[2].renders.map((r) => r.scene_file), ["x.py", "z.py"])
  assert.equal(commits[0].renders, undefined)
})

test("groupByCommit matches a recording folder to its commit and keeps stray renders last", () => {
  const commits = [{ commit: "abcdef012345" + "0".repeat(28), short: "abcdef0", subject: "s" }]
  const rows = [
    { name: "abcdef012345/a.mp4" },
    { commit: "f".repeat(40), scene_file: "gone.py" },
    { scene_file: "nothing.py" },
  ]
  const groups = groupByCommit(rows, commits)
  assert.equal(groups.length, 2)
  assert.deepEqual(groups[0].renders, [{ name: "abcdef012345/a.mp4" }])
  assert.equal(groups[1].commit, null)
  assert.equal(groups[1].renders.length, 2)
  assert.equal(groupByCommit([], commits).length, 1)
})

test("groupRecordings groups by folder and keeps the order", () => {
  const groups = groupRecordings([
    { name: "bbbbbbbbbbbb/x.mp4" },
    { name: "bbbbbbbbbbbb/x.gif" },
    { name: "aaaaaaaaaaaa/y.mp4" },
    { name: "combined/z.mp4" },
  ])
  assert.deepEqual(groups.map((g) => g.key), ["bbbbbbbbbbbb", "aaaaaaaaaaaa", "combined"])
  assert.deepEqual(groups.map((g) => g.rows.length), [2, 1, 1])
})

test("takeLabel names the take and how far it is ahead", () => {
  assert.equal(takeLabel({ name: "take/week49-b", ahead: 3 }), "week49-b (3 ahead)")
  assert.equal(takeLabel({ name: "crew/studio/take-a" }), "studio/take-a (0 ahead)")
  assert.equal(takeLabel(null), "")
})

test("nextTabId moves with the arrow keys, wraps, and goes to the ends", () => {
  const ids = ["scenes", "recordings", "history", "settings"]
  assert.equal(nextTabId(ids, "scenes", "ArrowRight"), "recordings")
  assert.equal(nextTabId(ids, "settings", "ArrowRight"), "scenes")
  assert.equal(nextTabId(ids, "scenes", "ArrowLeft"), "settings")
  assert.equal(nextTabId(ids, "history", "Home"), "scenes")
  assert.equal(nextTabId(ids, "history", "End"), "settings")
  assert.equal(nextTabId(ids, "history", "a"), "history")
  assert.equal(nextTabId([], "x", "ArrowRight"), "x")
})

test("errorText reads the backend's sentence from the error body", () => {
  const owner = { status: 403, body: JSON.stringify({ ok: false, error: "Only you can do this.", code: "owner_only" }) }
  assert.equal(errorText(owner), "Only you can do this.")
  assert.equal(errorCode(owner), "owner_only")
  assert.equal(errorText({ status: 403, body: "<html>" }), "Only you, in your own Crew session, can do this.")
  assert.equal(errorText({ status: 500, body: "", message: "boom" }), "boom")
  assert.equal(errorText(null), "Something went wrong.")
  assert.equal(errorCode({ body: "nope" }), "")
})

test("mediaPath encodes each part and picks the folder", () => {
  assert.equal(mediaPath("abcdef012345/a b.mp4"), "/media/recordings/abcdef012345/a%20b.mp4")
  assert.equal(mediaPath("combined/j.mp4"), "/media/combined/j.mp4")
  assert.equal(mediaPath("requests/r.gif"), "/media/requests/r.gif")
})

test("takeScenes lists the scene files a take changes by bare name and skips other files", () => {
  const take = { files: [{ path: "scenes/a.py" }, { path: "states/x.json" }, { path: "scenes/sub/b.py" }, { path: "scenes/a.py" }, { path: "scenes/c.py" }] }
  assert.deepEqual(takeScenes(take), ["a.py", "c.py"])
  assert.deepEqual(takeScenes(null), [])
})

test("takeGif gives the newest GIF of a take or an empty string", () => {
  assert.equal(takeGif({ recordings: [{ ref: "a/x.mp4", gif_ref: null }, { ref: "b/y.mp4", gif_ref: "b/y.gif" }] }), "b/y.gif")
  assert.equal(takeGif({ recordings: [] }), "")
  assert.equal(takeGif(undefined), "")
})

test("statLabel sums the numstat rows and counts binary files as files", () => {
  assert.equal(statLabel([{ added: 3, removed: 1 }, { added: null, removed: null }]), "2 files, +3 -1")
  assert.equal(statLabel([{ added: 1, removed: 0 }]), "1 file, +1 -0")
  assert.equal(statLabel([]), "0 files, +0 -0")
})

test("togglePick keeps at most two commits ticked and unticks on a second click", () => {
  assert.deepEqual(togglePick([], "a"), ["a"])
  assert.deepEqual(togglePick(["a"], "b"), ["a", "b"])
  assert.deepEqual(togglePick(["a", "b"], "c"), ["b", "c"])
  assert.deepEqual(togglePick(["a", "b"], "a"), ["b"])
})

test("orderPair puts the older commit first by the log order, and needs exactly two", () => {
  const log = [{ commit: "new" }, { commit: "mid" }, { commit: "old" }]
  assert.deepEqual(orderPair(["new", "old"], log), ["old", "new"])
  assert.deepEqual(orderPair(["mid", "new"], log), ["mid", "new"])
  assert.deepEqual(orderPair(["new"], log), [])
})

test("pairRenders puts the MP4 and the GIF of one render on one row", () => {
  const rows = pairRenders([
    { name: "aaa/a.mp4", bytes: 5 },
    { name: "aaa/a.gif", bytes: 2 },
    { name: "aaa/b.gif", bytes: 1, clip: true },
  ])
  assert.equal(rows.length, 2)
  assert.equal(rows[0].video.name, "aaa/a.mp4")
  assert.equal(rows[0].gif.name, "aaa/a.gif")
  assert.equal(rows[1].video, null)
  assert.equal(rows[1].clip, true)
})

test("with the server as target the VM-only checklist items are not needed and setup is not blocked", () => {
  const server = { desk: "art98", vm: "unknown", token: "missing", art98: {}, problems: [], target: { render: "server", host: "render.example.org", live: true } }
  const items = checklist(server)
  assert.equal(items[0].id, "server")
  assert.equal(items[0].ok, true)
  // Even with an art98 checkout set (live: true), a server target lists no VM item at all.
  for (const id of ["checkout", "python", "token", "vm"]) assert.equal(items.find((i) => i.id === id), undefined, id)
  assert.equal(noLiveDesktop(server), true)
  assert.equal(noLiveDesktop({ target: { render: "local", live: true } }), false)
  assert.equal(needsSetup(server), false)
  assert.equal(needsSetup({ ...server, target: { render: "server", host: null, live: true } }), true)
  assert.equal(checklist({ ...server, target: { render: "local", host: null, live: true } }).some((i) => i.notNeeded), false)
})
