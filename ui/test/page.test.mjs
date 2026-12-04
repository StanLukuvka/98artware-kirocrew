// Runs the page's real components under node with a fake React and a fake API, to catch mistakes
// a browser would only show at run time. It checks what the page draws and which calls it makes.
import assert from "node:assert/strict"
import test, { afterEach } from "node:test"
import { readFileSync } from "node:fs"

import { createFake, findAll, textOf } from "./fake_react.mjs"

const fake = createFake()
const notices = []
const opened = []
const calls = []
const world = {}

const HASH = "a".repeat(40)
const PNG = Uint8Array.from([137, 80, 78, 71, 13, 10, 26, 10])

function fresh() {
  calls.length = 0
  notices.length = 0
  opened.length = 0
  world.fail = {}
  world.liveError = ""
  world.jobPolls = {}
  world.jobResults = {}
  world.jobRunning = 0
  world.checks = {
    checkout: { id: "checkout", label: "art98 checkout", ok: true, message: "art98 0.4 (abc1234) found in /x." },
    vm: { id: "vm", label: "VM", ok: false, message: "The VM is not running. You start it yourself (art98 vm start)." },
    render_server: { id: "render_server", label: "Render server", ok: true, message: "The render server at render.example.org answers." },
  }
  world.status = {
    ok: true,
    vm: "running",
    token: "set",
    vnc: null,
    ffmpeg: true,
    ready_snapshot: true,
    art98: { version: "1.0", commit: null },
    problems: [],
    owner: true,
    activity: null,
    render: { running: false },
    target: { render: "local", host: null, live: true },
    restart_needed: [],
    settings: { allow_render: true, live_interval_ms: 1000, remote_url: "" },
  }
  world.projects = { default: "p-1", projects: [{ id: "p-1", exists: true }] }
  world.scenes = {
    project: "p-1",
    branch: "main",
    scenes: [
      {
        name: "a.py",
        classes: ["A"],
        sections: ["intro"],
        captures: [],
        committed: true,
        approval: "none",
        approved: false,
        digest: "d".repeat(64),
        bytes: 10,
        mtime: 1,
        syntax_error: false,
      },
    ],
  }
  world.log = {
    project: "p-1",
    branch: "main",
    remote: false,
    commits: [
      {
        commit: HASH,
        short: "aaaaaaa",
        subject: "scene a: first",
        time: new Date().toISOString(),
        files: 1,
        branches: ["main"],
        on: ["main"],
        renders: [
          { t: new Date().toISOString(), commit: HASH, scene_file: "a.py", ok: true, recording: "aaaaaaaaaaaa/a.mp4", gif: "aaaaaaaaaaaa/a.gif" },
        ],
      },
    ],
  }
  world.takes = {
    project: "p-1",
    base: "main",
    default_branch: "main",
    takes: [
      {
        branch: "take/b",
        take: "b",
        ahead: 2,
        behind: 0,
        head: "b".repeat(40),
        subject: "scene a: other ending",
        files: [
          { path: "scenes/a.py", added: 4, removed: 1 },
          { path: "states/x.json", added: 1, removed: 0 },
        ],
        diff_excerpt: "",
        recordings: [{ ref: "bbbbbbbbbbbb/a.mp4", gif_ref: "bbbbbbbbbbbb/a.gif", scene: "A", section: null }],
      },
      {
        branch: "crew/art98-studio/take-w1-a",
        take: "w1-a",
        ahead: 0,
        behind: 1,
        head: "c".repeat(40),
        subject: "Start scenes repo",
        files: [],
        diff_excerpt: "",
        recordings: [],
      },
    ],
  }
  world.diff = {
    project: "p-1",
    a: "main",
    b: "take/b",
    stat: [],
    truncated: false,
    diff: "diff --git a/scenes/a.py b/scenes/a.py\n--- a/scenes/a.py\n+++ b/scenes/a.py\n@@ -1,2 +1,2 @@\n same\n-old ending\n+new ending\n",
  }
  world.settings = {
    values: {
      allow_render: true,
      render_approval: "owner",
      live_interval_ms: 1000,
      vm_token: { set: true },
      art98_dir: "/x",
      render_target: "local",
      render_server_url: "",
      render_server_headers: { set: false, names: [] },
      gif_quality: "medium",
      allow_requests: false,
      request_per_hour: 20,
      client_dir: "",
    },
    schema: [
      { key: "art98_dir", kind: "dir", default: "", choices: [], doc: "The art98 checkout (the folder with core/art98).", label: "art98 checkout", group: "art98", apply: "restart", secret: false },
      { key: "vm_token", kind: "secret", default: "", choices: [], doc: "The VM token; leave it empty to keep the one that is set.", label: "VM token", group: "art98", apply: "now", secret: true },
      { key: "allow_render", kind: "bool", default: false, choices: [], doc: "Lets renders run on this PC, as Python and not in a sandbox.", label: "Allow renders on this PC", group: "render", apply: "now", secret: false },
      { key: "render_approval", kind: "enum", default: "owner", choices: ["owner", "off"], doc: "`owner` asks you to approve an agent's exact script; `off` skips the check.", label: "Render approval", group: "render", apply: "now", secret: false },
      { key: "render_target", kind: "enum", default: "local", choices: ["local", "server"], doc: "Where a render runs: the VM on this PC, or the render server.", label: "Render target", group: "render", apply: "now", secret: false },
      { key: "render_server_url", kind: "serverurl", default: "", choices: [], doc: "An https address (http only for localhost), with no user name or password.", label: "Render server URL", group: "render", apply: "now", secret: false },
      { key: "render_server_headers", kind: "headers", default: [], choices: [], doc: "One `Name: value` per line, for example Cloudflare Access.", label: "Render server headers", group: "render", apply: "now", secret: true },
      { key: "live_interval_ms", kind: "int", default: 1000, lo: 250, hi: 10000, choices: [], doc: "How often the screenshot live view refreshes, in ms.", label: "Live view refresh (ms)", group: "art98", apply: "page", secret: false },
      { key: "gif_quality", kind: "enum", default: "medium", choices: ["small", "medium", "large"], doc: "GIF size and detail.", label: "GIF quality", group: "render", apply: "now", secret: false, fold: "" },
      { key: "allow_requests", kind: "bool", default: false, choices: [], doc: "Lets the Request desk render the fixed templates.", label: "Allow requests", group: "requests", apply: "now", secret: false, fold: "" },
      { key: "request_per_hour", kind: "int", default: 20, lo: 1, hi: 200, choices: [], doc: "All requests per hour.", label: "Requests per hour", group: "requests", apply: "now", secret: false, fold: "Limits" },
      { key: "client_dir", kind: "dir", default: "", choices: [], doc: "Only needed when art98.toml is not in the art98 checkout.", label: "Client folder", group: "advanced", apply: "now", secret: false, fold: "Advanced" },
    ],
    groups: [
      { id: "art98", label: "The VM and art98" },
      { id: "render", label: "Rendering" },
      { id: "requests", label: "Request desk" },
      { id: "advanced", label: "Advanced" },
    ],
    problems: [],
    restart_needed: [],
  }
  world.prompts = { text: "an idea\n" }
  world.media = {
    files: [
      { name: "aaaaaaaaaaaa/a.mp4", bytes: 2048, modified: new Date().toISOString(), clip: false, scene: "A", scene_file: "a.py" },
      { name: "bbbbbbbbbbbb/a.mp4", bytes: 4096, modified: new Date().toISOString(), clip: false, scene: "A", scene_file: "a.py" },
      { name: "bbbbbbbbbbbb/a.gif", bytes: 1024, modified: new Date().toISOString(), clip: false, scene: "A", scene_file: "a.py" },
    ],
  }
}

const refuse = (status, code, error) => Object.assign(new Error(`HTTP ${status}`), { status, body: JSON.stringify({ ok: false, error, code }) })

const strip = (path) => path.replace(/^\/apps\/art98\/api/, "")

const client = {
  async get(full) {
    const path = strip(full)
    calls.push(["GET", path])
    if (world.fail[path]) throw world.fail[path]
    if (path === "/status") return world.status
    if (path === "/projects") return world.projects
    if (path.startsWith("/scenes/")) {
      return { name: "a.py", source: "class A(Scene):\n    pass\n", digest: "d".repeat(64), approval: "none", approved: false, files: [{ path: "scenes/a.py", source: "class A(Scene):\n    pass\n" }] }
    }
    if (path.startsWith("/scenes")) return world.scenes
    if (path.startsWith("/git/log")) return world.log
    if (path.startsWith("/git/takes")) return world.takes
    if (path.startsWith("/git/diff")) return world.diff
    if (path.startsWith("/media/recordings?")) return world.media
    if (path === "/settings") return world.settings
    if (path === "/prompts") return world.prompts
    if (path === "/render/current") return world.current || { running: false }
    if (path.startsWith("/jobs/")) {
      const id = path.slice("/jobs/".length)
      world.jobPolls[id] = (world.jobPolls[id] || 0) + 1
      if (world.jobPolls[id] <= (world.jobRunning || 0)) return { id, running: true }
      return { id, running: false, result: world.jobResults[id] || { ok: true, reverted: "ready", pushed: "main" } }
    }
    throw new Error(`unexpected GET ${path}`)
  },
  async post(full, body) {
    const path = strip(full)
    calls.push(["POST", path, body])
    if (world.fail[path]) throw world.fail[path]
    if (path === "/render") return { ok: true, job: "r-1", position: 1, replaces: false }
    if (path === "/git/discard-take") return { ok: true, discarded: body.take }
    if (path === "/git/revert") return { ok: true, head: "c".repeat(40) }
    if (path === "/git/push") return { ok: true, job: "push-1", kind: "push" }
    if (path === "/revert") return { ok: true, job: "revert-1", kind: "revert" }
    if (path === "/restart") return { ok: true, restarting: true }
    if (path === "/settings/check") return { ok: true, checks: [world.checks[body.only]] }
    if (path === "/git/use-take") return { ok: true, branch: "main", take: body.take, head: "b".repeat(40) }
    if (path === "/approve") return { ok: true, approved: true, digest: "e".repeat(64), rev: body.rev, files: [] }
    return { ok: true }
  },
  async put(full, body) {
    const path = strip(full)
    calls.push(["PUT", path, body])
    if (world.fail[path]) throw world.fail[path]
    return { ok: true }
  },
  async raw(full) {
    const path = strip(full)
    calls.push(["RAW", path])
    if (path.startsWith("/live")) {
      if (world.liveError) throw Object.assign(new Error("503"), { status: 503, body: JSON.stringify({ error: world.liveError }) })
      return new Response(PNG, { status: 200, headers: { "X-Art98-Frame": "1", "X-Art98-Source": "screenshot" } })
    }
    return new Response(PNG, { status: 200, headers: { "Content-Length": "8" } })
  },
}

globalThis.window = {
  __kirocrew_modules: {
    react: fake.React,
    "@kirocrew/app-sdk": {
      useAppApi: () => client,
      useAppInfo: () => ({ active: true, version: "0.1.0" }),
      useNotify: () => (text, options) => notices.push([text, options]),
      useNavigate: () => () => {},
      useChatLauncher: () => ({ openChat: (options) => opened.push(options) }),
    },
  },
}

const { jobTiming } = await import("../lib/jobs.mjs")
const { APP_REPO_URL, ART98_REPO_URL } = await import("../lib/links.mjs")
jobTiming.ms = 5
const { default: Page } = await import("../index.mjs")
const { default: Panel } = await import("../panel.mjs").catch(() => ({ default: null }))
const h = fake.React.createElement

// Every root is unmounted after its test, even a failed one, so no timer or state leaks on.
const roots = []
const mount = (element) => {
  const root = fake.mount(element)
  roots.push(root)
  return root
}
afterEach(() => {
  while (roots.length) roots.pop().unmount()
})

async function open(Component = Page) {
  fresh()
  const root = mount(h(Component, null))
  await root.flush()
  return root
}

const click = (node) => node.props.onClick({})

test("the page shows the window, the status, the tabs and the live frame", async () => {
  const root = await open()
  const text = root.text()
  assert.match(text, /Artware98/)
  for (const tab of ["Scene Scripts", "Recordings", "History", "Settings"]) assert.match(text, new RegExp(tab))
  assert.match(text, /VM: running/)
  const image = root.all((n) => n.tag === "img" && n.props.className === "a98-live-img")[0]
  assert.ok(image, "the live frame is drawn")
  assert.match(image.props.alt, /screenshot view/)
  assert.equal(root.all((n) => n.props && n.props.role === "tablist").length, 1)
  root.unmount()
})

test("the scenes tab lists a scene with its approval state and Render, and View source", async () => {
  const root = await open()
  const text = root.text()
  assert.match(text, /a\.py/)
  assert.match(text, /not approved/)
  assert.match(text, /committed/)
  assert.equal(root.button("Render").length, 1)
  assert.equal(root.button("View source").length, 1)
  assert.equal(root.button("Render")[0].props.title.includes("Render runs this script as Python on this PC"), true)
  root.unmount()
})

test("pressing Render posts the project and scene, then says the render started", async () => {
  const root = await open()
  click(root.button("Render")[0])
  await root.flush()
  const post = calls.find((c) => c[0] === "POST" && c[1] === "/render")
  assert.deepEqual(post[2], { project: "p-1", animation: "a.py", scene: undefined })
  assert.match(root.text(), /Render of a\.py started at once/)
  root.unmount()
})

test("when a render ends the page notifies and says how it went", async () => {
  const root = await open()
  click(root.button("Render")[0])
  await root.flush()
  world.current = { running: false, last: { job: "r-1", result: { ok: true, gif: "aaaaaaaaaaaa/a.gif" } } }
  await new Promise((resolve) => setTimeout(resolve, 1200))
  await root.flush()
  assert.deepEqual(notices[0], ["Render of a.py finished.", { type: "success" }])
  assert.match(root.text(), /finished: aaaaaaaaaaaa\/a\.gif/)
  delete world.current
  root.unmount()
})

test("a status that answers vm unknown leaves Loading status and shows the VM item", async () => {
  fresh()
  world.status.vm = "unknown"
  world.status.note = "The VM status failed (TypeError)."
  const root = mount(h(Page, null))
  await root.flush()
  assert.doesNotMatch(root.text(), /Loading status/)
  assert.match(root.text(), /VM: unknown/)
  root.unmount()
})

test("a refusal for a caller who is not the owner shows the backend's sentence", async () => {
  fresh()
  world.fail["/render"] = refuse(403, "owner_only", "Only you, in your own Crew session, can do this.")
  const root = mount(h(Page, null))
  await root.flush()
  click(root.button("Render")[0])
  await root.flush()
  assert.match(root.text(), /Only you, in your own Crew session, can do this\./)
  assert.ok(root.all((n) => n.props && n.props.role === "alert").length >= 1)
  root.unmount()
})

test("while a job runs every Render button is disabled and says why", async () => {
  fresh()
  world.status.render = { running: true, job: "r-9", position: 2 }
  world.current = world.status.render
  const root = mount(h(Page, null))
  await root.flush()
  const button = root.button("Render")[0]
  assert.equal(button.props.disabled, true)
  assert.match(button.props.title, /running/)
  assert.match(root.text(), /position 2/)
  delete world.current
  root.unmount()
})

test("the setup checklist replaces the live view while the token is missing", async () => {
  fresh()
  world.status = { ...world.status, desk: "art98", token: "missing", vm: "stopped", art98: { version: "0.4", commit: "abc" } }
  const root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /Set up art98/)
  assert.match(root.text(), /Set the VM token/)
  assert.equal(root.all((n) => n.props && n.props.className === "a98-live-img").length, 0)
  const box = root.all((n) => n.tag === "input" && n.props["aria-label"] === "vm_token")[0]
  assert.equal(box.props.type, "password")
  box.props.onChange({ target: { value: "secret-value" } })
  await root.flush()
  click(root.button("Save vm_token")[0])
  await root.flush()
  assert.deepEqual(calls.find((c) => c[0] === "PUT")[2], { vm_token: "secret-value" })
  root.unmount()
})

test("View source opens a dialog with the script and its digest", async () => {
  const root = await open()
  click(root.button("View source")[0])
  await root.flush()
  assert.match(root.text(), /Source of a\.py/)
  assert.match(root.text(), /class A\(Scene\):/)
  assert.match(root.text(), /Digest dddddddddddd/)
  click(root.button("Close")[0])
  await root.flush()
  assert.doesNotMatch(root.text(), /Source of a\.py/)
  root.unmount()
})

async function openTab(label) {
  const root = await open()
  const tab = root.all((n) => n.tag === "button" && n.props.role === "tab" && n.children.some((c) => c.text === label))[0]
  click(tab)
  await root.flush()
  return root
}

test("the history tab shows commits with branches, renders and a confirmed revert", async () => {
  const root = await openTab("History")
  assert.match(root.text(), /scene a: first/)
  assert.match(root.text(), /main/)
  assert.match(root.text(), /a\.py/)
  assert.equal(root.button("Watch").length, 1)
  assert.equal(root.button("Push").length, 0)
  click(root.button("Revert this commit")[0])
  await root.flush()
  assert.match(root.text(), /adds a new commit that undoes it/)
  assert.equal(calls.some((c) => c[1] === "/git/revert"), false)
  const confirm = root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0]
  click(confirm)
  await root.flush()
  assert.deepEqual(calls.find((c) => c[1] === "/git/revert")[2], { project: "p-1", commit: HASH })
  assert.match(root.text(), /Reverted aaaaaaa in a new commit/)
  root.unmount()
})

test("the history tab offers Push when a remote is set and never Commit changes", async () => {
  fresh()
  world.log.remote = true
  world.status.settings.remote_url = "/tmp/r.git"
  const root = mount(h(Page, null))
  await root.flush()
  const tab = root.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === "History"))[0]
  click(tab)
  await root.flush()
  assert.equal(root.button("Commit changes").length, 0)
  click(root.button("Push")[0])
  await root.flush()
  assert.match(root.text(), /Push main to \/tmp\/r\.git/)
  const confirm = root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0]
  click(confirm)
  await root.flush()
  assert.deepEqual(calls.find((c) => c[1] === "/git/push")[2], { project: "p-1", branch: "main" })
  root.unmount()
})

// A commit that only the take take/b has, for the tests that group recordings by branch.
const takeCommit = () => ({
  commit: "b".repeat(40),
  short: "bbbbbbb",
  subject: "scene a: other ending",
  time: new Date().toISOString(),
  files: 1,
  branches: ["take/b"],
  on: ["take/b"],
  renders: [],
})
const withTake = () => world.log.commits.unshift(takeCommit())

const flatText = (n) => (n.text !== undefined ? n.text : (n.children || []).map(flatText).join(""))
const headings = (root) => root.all((n) => n.props && n.props.className === "a98-branch-head").map((n) => flatText(n.children[0]))

test("there is no Takes tab, on the page or in the side panel", { skip: !Panel }, async () => {
  const root = await open()
  assert.equal(tabButton(root, "Takes"), undefined)
  assert.doesNotMatch(root.text(), /Takes/)
  root.unmount()
  const panel = await open(Panel)
  assert.equal(tabButton(panel, "Takes"), undefined)
  panel.unmount()
})

test("Recordings groups by take with main first, then each take with its commits and renders", async () => {
  fresh()
  withTake()
  const root = mount(h(Page, null))
  await root.flush()
  click(tabButton(root, "Recordings"))
  await root.flush()
  assert.ok(calls.find((c) => c[0] === "GET" && c[1] === "/git/takes?project=p-1"))
  assert.deepEqual(headings(root), ["main", "Take b", "Take w1-a"])
  const text = root.text()
  assert.match(text, /2 ahead, 1 files?|2 ahead, 2 files, \+5 -1/)
  assert.match(text, /1 behind main/)
  // main's commit first, then the take's commit and its render
  assert.ok(text.indexOf("scene a: first") < text.indexOf("scene a: other ending"))
  assert.match(text, /No recordings of this take yet/)
  root.unmount()
})

test("main has no take buttons; each take group has Compare with main, Use this take and Discard take", async () => {
  fresh()
  withTake()
  const root = mount(h(Page, null))
  await root.flush()
  click(tabButton(root, "Recordings"))
  await root.flush()
  assert.equal(root.button("Compare with main").length, 2)
  assert.equal(root.button("Use this take").length, 2)
  assert.equal(root.button("Use this take")[1].props.disabled, true)
  const heads = root.all((n) => n.props && n.props.className === "a98-branch-head")
  assert.equal(findAll(heads[0], (m) => m.tag === "button").length, 0)
  assert.equal(findAll(heads[1], (m) => m.tag === "button" && flatText(m) === "Use this take").length, 1)
  root.unmount()
})

test("Compare with main draws the take's diff beside its GIF and asks for the fork point", async () => {
  const root = await openTab("Recordings")
  click(root.button("Compare with main")[0])
  await root.flush()
  assert.ok(calls.find((c) => c[1] === "/git/diff?project=p-1&a=main&b=take%2Fb&from_fork=1"))
  const lines = root.all((n) => n.tag === "div" && n.props.className && n.props.className.includes("a98-diff-line"))
  assert.deepEqual(lines.map((n) => n.props.className.split(" ")[1]).slice(-3), ["a98-diff-context", "a98-diff-remove", "a98-diff-add"])
  assert.match(root.text(), /1 added, 1 removed/)
  assert.match(root.text(), /Compare main with take b/)
  const side = root.all((n) => n.props && n.props.className === "a98-compare-side")
  assert.equal(side.length, 2)
  const gif = root.all((n) => n.tag === "img" && n.props.src && n.props.src.endsWith("/bbbbbbbbbbbb/a.gif"))
  assert.ok(gif.length >= 1)
  click(root.button("Close")[0])
  await root.flush()
  assert.doesNotMatch(root.text(), /Compare main with/)
  root.unmount()
})

test("Approve posts the take's changed scene at the branch tip and says what it allows", async () => {
  const root = await openTab("Recordings")
  click(root.button("Approve")[0])
  await root.flush()
  const posts = calls.filter((c) => c[1] === "/approve")
  assert.deepEqual(posts.map((c) => c[2]), [{ project: "p-1", animation: "a.py", rev: "take/b" }])
  assert.match(root.text(), /Approved a\.py at bbbbbbb of take b/)
  assert.equal(root.button("Approve")[1].props.disabled, true)
  root.unmount()
})

test("Use this take asks first, says main gets the take's latest save, and posts only when confirmed", async () => {
  const root = await openTab("Recordings")
  click(root.button("Use this take")[0])
  await root.flush()
  assert.match(root.text(), /Use take b\? main gets its latest save/)
  assert.match(root.text(), /stays in the list/)
  assert.equal(calls.some((c) => c[1] === "/git/use-take"), false)
  const confirm = root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0]
  click(confirm)
  await root.flush()
  assert.deepEqual(calls.find((c) => c[1] === "/git/use-take")[2], { project: "p-1", take: "take/b" })
  assert.match(root.text(), /main now has take b \(bbbbbbb\)\. The take is still in the list/)
  assert.doesNotMatch(root.text(), /gets its latest save/)
  root.unmount()
})

test("a refused Use this take shows the backend's sentence and Cancel posts nothing", async () => {
  fresh()
  world.fail["/git/use-take"] = refuse(409, "merge_conflict", "main has changed since this take was made, and the two change the same lines. Make a new take from main and redo it there.")
  const root = mount(h(Page, null))
  await root.flush()
  click(tabButton(root, "Recordings"))
  await root.flush()
  click(root.button("Use this take")[0])
  await root.flush()
  click(root.button("Cancel")[0])
  await root.flush()
  assert.equal(calls.some((c) => c[1] === "/git/use-take"), false)
  click(root.button("Use this take")[0])
  await root.flush()
  click(root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0])
  await root.flush()
  assert.match(root.text(), /Make a new take from main/)
  root.unmount()
})

test("Discard take asks first and posts the take only when confirmed", async () => {
  const root = await openTab("Recordings")
  click(root.button("Discard take")[0])
  await root.flush()
  assert.match(root.text(), /Discard take b\?/)
  assert.equal(calls.some((c) => c[1] === "/git/discard-take"), false)
  click(root.button("Cancel")[0])
  await root.flush()
  assert.equal(calls.some((c) => c[1] === "/git/discard-take"), false)
  click(root.button("Discard take")[0])
  await root.flush()
  click(root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0])
  await root.flush()
  assert.deepEqual(calls.find((c) => c[1] === "/git/discard-take")[2], { project: "p-1", take: "take/b" })
  assert.match(root.text(), /Take b was discarded/)
  root.unmount()
})

test("Recordings turns Approve and Use this take off for a caller who is not the owner", async () => {
  fresh()
  world.status.owner = false
  const root = mount(h(Page, null))
  await root.flush()
  click(tabButton(root, "Recordings"))
  await root.flush()
  assert.ok(root.button("Approve").every((b) => b.props.disabled))
  assert.ok(root.button("Use this take").every((b) => b.props.disabled))
  assert.match(root.text(), /only for your own Crew session/)
  root.unmount()
})

test("with no recordings and no takes the tab says so and how to make a take", async () => {
  fresh()
  world.media = { files: [] }
  world.takes = { ...world.takes, takes: [] }
  const root = mount(h(Page, null))
  await root.flush()
  click(tabButton(root, "Recordings"))
  await root.flush()
  assert.match(root.text(), /No recordings yet/)
  assert.match(root.text(), /alternative version/)
  assert.doesNotMatch(root.text(), /branch/)
  root.unmount()
})

test("Try a variation opens a new director chat, not sent, with a draft naming the commit and scene", async () => {
  const root = await openTab("Recordings")
  click(root.button("Try a variation")[0])
  assert.deepEqual(opened, [{ agent: "art98-director", message: "Make a new take from commit aaaaaaa (a.py): ", autoSend: false }])
  assert.equal(opened[0].autoSend, false)
  assert.equal(opened[0].slotKey, undefined)
  assert.equal(calls.some((c) => c[0] === "POST"), false, "the page runs no git and posts nothing")
  root.unmount()
})

test("View script requests the scene at the recording's commit and shows it beside the player", async () => {
  const root = await openTab("Recordings")
  click(root.button("View script")[0])
  await root.flush()
  assert.ok(calls.find((c) => c[0] === "GET" && c[1] === `/scenes/a.py?project=p-1&ref=${HASH}`))
  assert.match(root.text(), /Script: a\.py at aaaaaaa/)
  assert.match(root.text(), /class A\(Scene\)/)
  assert.match(root.text(), /Now playing: a\.mp4/)
  click(root.button("Close").find((b) => b.props.title === "Close the script"))
  await root.flush()
  assert.doesNotMatch(root.text(), /Script: a\.py/)
  root.unmount()
})

test("a Scene Scripts row has a Recordings link that opens Recordings for that scene only", async () => {
  fresh()
  world.media.files.push({ name: "aaaaaaaaaaaa/other.mp4", bytes: 10, modified: new Date().toISOString(), clip: false, scene: "O", scene_file: "other.py" })
  const root = mount(h(Page, null))
  await root.flush()
  click(root.all((n) => n.tag === "button" && n.props.title === "Show the recordings of a.py")[0])
  await root.flush()
  assert.match(root.text(), /Showing the recordings of a\.py/)
  assert.equal(root.button("Try a variation").length, 2)
  assert.doesNotMatch(root.text(), /\bother\b/)
  click(root.all((n) => n.tag === "button" && n.props.className === "a98-link" && flatText(n) === "Show all recordings")[0])
  await root.flush()
  assert.equal(root.button("Try a variation").length, 3)
  assert.match(root.text(), /\bother\b/)
  root.unmount()
})

test("the tabs are Scene Scripts, Recordings, History and Settings, with no repository picker even for two projects", async () => {
  fresh()
  world.projects = { default: "p-1", projects: [{ id: "p-1", exists: true }, { id: "p-2", exists: true }] }
  const root = mount(h(Page, null))
  await root.flush()
  const labels = root.all((n) => n.tag === "button" && n.props.role === "tab").map(flatText)
  assert.deepEqual(labels, ["Scene Scripts", "Recordings", "History", "Settings"])
  assert.equal(root.all((n) => n.tag === "select").length, 0)
  assert.doesNotMatch(root.text(), /Scenes repo|New scenes repo|Commit changes|Commit and render/)
  root.unmount()
})

test("History: picking two revisions and pressing Compare shows their diff text in the tab, with both picks kept", async () => {
  fresh()
  const second = "d".repeat(40)
  world.log.commits.push({
    commit: second,
    short: "ddddddd",
    subject: "Start scenes repo",
    time: new Date().toISOString(),
    files: 3,
    branches: [],
    renders: [{ t: new Date().toISOString(), commit: second, scene_file: "a.py", ok: true, recording: "dddddddddddd/a.mp4", gif: "dddddddddddd/a.gif" }],
  })
  const root = mount(h(Page, null))
  await root.flush()
  const tab = root.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === "History"))[0]
  click(tab)
  await root.flush()
  assert.equal(root.button("Compare")[0].props.disabled, true)
  const boxes = () => root.all((n) => n.tag === "input" && n.props.type === "checkbox")
  boxes()[0].props.onChange({ target: { checked: true } })
  await root.flush()
  assert.equal(root.button("Compare")[0].props.disabled, true)
  boxes()[1].props.onChange({ target: { checked: true } })
  await root.flush()
  assert.equal(root.button("Compare")[0].props.disabled, false)
  click(root.button("Compare")[0])
  await root.flush()
  assert.ok(calls.find((c) => c[1] === `/git/diff?project=p-1&a=${second}&b=${HASH}`))
  assert.match(root.text(), /Compare two commits/)
  assert.match(root.text(), /Older: ddddddd Start scenes repo/)
  assert.match(root.text(), /Newer: aaaaaaa scene a: first/)
  assert.match(root.text(), /1 added, 1 removed/)
  assert.match(root.text(), /-old ending/)
  assert.match(root.text(), /\+new ending/)
  // In the History tab itself, not an overlay that can open out of view.
  assert.equal(root.all((n) => n.props && n.props.role === "dialog").length, 0)
  assert.deepEqual(boxes().map((b) => b.props.checked), [true, true])
  const gifs = root.all((n) => n.tag === "img" && n.props.src && n.props.src.endsWith(".gif") && n.props.alt)
  assert.ok(gifs.length >= 2)
  click(root.button("Close")[0])
  await root.flush()
  assert.doesNotMatch(root.text(), /Compare two commits/)
  assert.deepEqual(boxes().map((b) => b.props.checked), [true, true])
  root.unmount()
})

test("an aborted status poll is not a lost backend: the History tab stays, with no banner", async () => {
  fresh()
  world.fail["/status"] = Object.assign(new Error("The user aborted a request."), { name: "AbortError" })
  const root = mount(h(Page, null))
  await root.flush()
  const tab = root.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === "History"))[0]
  click(tab)
  await root.flush()
  assert.match(root.text(), /scene a: first/)
  assert.doesNotMatch(root.text(), /Waiting for the backend|not answering/)
  root.unmount()
})

test("the recordings tab groups files under their commit and plays one", async () => {
  const root = await openTab("Recordings")
  assert.match(root.text(), /aaaaaaa/)
  assert.match(root.text(), /scene a: first/)
  assert.match(root.text(), /2\.0 KB/)
  assert.equal(root.all((n) => n.tag === "video").length, 0)
  click(root.button("Play")[0])
  await root.flush()
  const video = root.all((n) => n.tag === "video")[0]
  assert.equal(video.props.controls, true)
  assert.equal(video.props.src, "/apps/art98/api/media/recordings/aaaaaaaaaaaa/a.mp4")
  assert.match(root.text(), /Download a\.mp4/)
  root.unmount()
})

test("the player section has a legend naming the file, a caption with commit and size, and a Close button", async () => {
  const root = await openTab("Recordings")
  click(root.button("Play")[0])
  await root.flush()
  const sets = root.all((n) => n.tag === "fieldset")
  const flat = (n) => (n.text !== undefined ? n.text : (n.children || []).map(flat).join(""))
  const legends = sets.map((n) => flat(n.children.find((c) => c.tag === "legend")))
  assert.ok(legends.some((t) => /Now playing: a\.mp4/.test(t)))
  assert.ok(legends.some((t) => t === "Recordings"))
  const caption = root.all((n) => n.props && n.props.className === "a98-media-note")[0]
  assert.match(flat(caption), /Commit aaaaaaa scene a: first/)
  assert.match(flat(caption), /2\.0 KB/)
  click(root.button("Close")[0])
  await root.flush()
  assert.equal(root.all((n) => n.tag === "video").length, 0)
  assert.doesNotMatch(root.text(), /Now playing/)
  root.unmount()
})

test("the playing row is marked and the video box takes the video's aspect ratio", async () => {
  const root = await openTab("Recordings")
  assert.equal(root.all((n) => n.props && n.props["aria-current"] === "true").length, 0)
  click(root.button("Play")[0])
  await root.flush()
  const rows = root.all((n) => n.props && n.props["aria-current"] === "true")
  assert.equal(rows.length, 1)
  assert.match(rows[0].props.className, /a98-row-selected/)
  const box = () => root.all((n) => n.props && /a98-video-box/.test(n.props.className || ""))[0]
  assert.equal(box().props.style.aspectRatio, "4 / 3")
  assert.equal(box().props.style.width, undefined)
  assert.equal(box().props.style.height, undefined)
  const video = root.all((n) => n.tag === "video")[0]
  video.props.onLoadedMetadata({ target: { videoWidth: 640, videoHeight: 480 } })
  await root.flush()
  assert.equal(box().props.style.aspectRatio, "640 / 480")
  root.unmount()
})

test("the settings tab hides the token, sends only what changed and keeps the token write-only", async () => {
  const root = await openTab("Settings")
  assert.doesNotMatch(root.text(), /hunter2/)
  const token = root.all((n) => n.tag === "input" && n.props.type === "password")[0]
  assert.equal(token.props.value, "")
  assert.equal(token.props.placeholder, "set (type to replace)")
  assert.match(root.text(), /leave it empty to keep the one that is set/)
  assert.match(root.text(), /not in a sandbox/)
  const interval = root.all((n) => n.tag === "input" && n.props.type === "number")[0]
  interval.props.onChange({ target: { value: "500" } })
  await root.flush()
  click(root.button("Save")[0])
  await root.flush()
  assert.deepEqual(calls.find((c) => c[0] === "PUT" && c[1] === "/settings")[2], { live_interval_ms: 500 })
  assert.equal(calls.some((c) => c[1] === "/prompts" && c[0] === "PUT"), false)
  assert.match(root.text(), /Saved\./)
  root.unmount()
})

test("the settings tab is read-only for a caller who is not the owner, and says why", async () => {
  fresh()
  world.status.owner = false
  const root = mount(h(Page, null))
  await root.flush()
  const tab = root.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === "Settings"))[0]
  click(tab)
  await root.flush()
  assert.match(root.text(), /settings are read-only/)
  assert.ok(root.all((n) => n.tag === "input").every((n) => n.props.disabled))
  assert.equal(root.button("Save")[0].props.disabled, true)
  root.unmount()
})

test("the toolbar Revert asks first and then posts the revert", async () => {
  const root = await open()
  click(root.button("Revert")[0])
  await root.flush()
  assert.match(root.text(), /Every open window in the guest is lost/)
  assert.equal(calls.some((c) => c[1] === "/revert"), false)
  const confirm = root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0]
  click(confirm)
  await root.flush()
  assert.ok(calls.find((c) => c[0] === "POST" && c[1] === "/revert"))
  assert.match(root.text(), /back to the ready snapshot/)
  root.unmount()
})

test("the page stops polling when it unmounts", async () => {
  const root = await open()
  root.unmount()
  const before = calls.length
  await new Promise((resolve) => setTimeout(resolve, 1300))
  assert.equal(calls.length, before)
})

test("the side-panel tab draws the live view, the status strip and Revert", { skip: !Panel }, async () => {
  const root = await open(Panel)
  assert.ok(root.all((n) => n.tag === "img" && n.props.className === "a98-live-img")[0])
  assert.match(root.text(), /VM: running/)
  assert.equal(root.button("Revert").length, 1)
  root.unmount()
})

// ---------------------------------------------------------------- the connection banner and areas

const crewDown = (status, error) => Object.assign(new Error(`HTTP ${status}`), { status, body: JSON.stringify({ error }) })
const count = (text, needle) => text.split(needle).length - 1

test("an unknown route shows one banner with the cause and what to do, and the lists only wait", async () => {
  fresh()
  const failure = refuse(404, "no_route", "No route for GET /api/status. The app's backend does not know that address.")
  world.fail["/status"] = failure
  world.fail["/projects"] = failure
  world.fail["/render/current"] = failure
  const root = mount(h(Page, null))
  await root.flush()
  const text = root.text()
  assert.match(text, /backend does not know this address/)
  assert.match(text, /kirocrew app update art98/)
  assert.equal(count(text, "No route for GET"), 1)
  assert.match(text, /Waiting for the backend\./)
  assert.equal(root.all((n) => n.props && n.props.className === "a98-live-img").length, 0)
  root.unmount()
})

test("Crew's own 502 says the backend is not answering and that Crew may still be starting it", async () => {
  fresh()
  world.fail["/status"] = crewDown(502, "backend unreachable")
  const root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /backend is not answering/)
  assert.match(root.text(), /Crew may still be starting it/)
  assert.match(root.text(), /backend unreachable/)
  root.unmount()
})

test("a 401 and a disabled app each get their own words", async () => {
  fresh()
  world.fail["/status"] = refuse(401, "unauthorized", "The request is not signed by the Crew gateway.")
  let root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /refused this request/)
  root.unmount()
  fresh()
  world.fail["/status"] = refuse(403, "app_not_enabled", "app is not enabled")
  root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /Artware98 is not running/)
  assert.match(root.text(), /Enable it in Crew's Library/)
  root.unmount()
})

test("the banner goes away when the backend answers again", async () => {
  fresh()
  world.fail["/status"] = crewDown(502, "backend unreachable")
  const root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /not answering/)
  world.fail = {}
  await new Promise((resolve) => setTimeout(resolve, 3200))
  await root.flush()
  assert.doesNotMatch(root.text(), /not answering/)
  assert.ok(root.all((n) => n.props && n.props.className === "a98-live-img")[0])
  root.unmount()
})

test("an error about one thing is that area's error, with the area in front, and no banner", async () => {
  fresh()
  world.fail["/scenes?project=p-1"] = refuse(404, "not_found", "No such project.")
  const root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /Scene Scripts: No such project\./)
  assert.doesNotMatch(root.text(), /not answering|does not know this address/)
  root.unmount()
})

test("a failed render and approve name their area", async () => {
  fresh()
  world.fail["/render"] = refuse(409, "not_approved", "The owner has not approved this version of a.py.")
  const root = mount(h(Page, null))
  await root.flush()
  click(root.button("Render")[0])
  await root.flush()
  assert.match(root.text(), /Render: The owner has not approved/)
  root.unmount()
})

// ---------------------------------------------------------------- chat, jobs

test("Open chat with the Scene director opens a new art98-director chat with an empty box", async () => {
  const root = await open()
  const button = root.button("Open chat with the Scene director")[0]
  assert.ok(button)
  click(button)
  // autoSend false with no slotKey is Crew's new-chat shape; no message means nothing is pre-filled.
  assert.deepEqual(opened, [{ agent: "art98-director", autoSend: false }])
  assert.equal("message" in opened[0], false)
  assert.equal(opened[0].slotKey, undefined)
  root.unmount()
})

test("Revert polls its job until it ends and then says so", async () => {
  fresh()
  world.jobRunning = 2
  const root = mount(h(Page, null))
  await root.flush()
  click(root.button("Revert")[0])
  await root.flush()
  click(root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0])
  await root.flush()
  assert.equal(calls.filter((c) => c[0] === "GET" && c[1] === "/jobs/revert-1").length, 3)
  assert.match(root.text(), /back to the ready snapshot/)
  root.unmount()
})

test("a revert job that fails says Revert and the sentence", async () => {
  fresh()
  world.jobResults["revert-1"] = { ok: false, error: "A render holds the VM. Wait for it to finish.", code: "busy" }
  const root = mount(h(Page, null))
  await root.flush()
  click(root.button("Revert")[0])
  await root.flush()
  click(root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0])
  await root.flush()
  assert.match(root.text(), /Revert: A render holds the VM/)
  root.unmount()
})

test("Push starts a job, polls it and reports the pushed branch; a failed job names Push", async () => {
  fresh()
  world.log.remote = true
  world.status.settings.remote_url = "/tmp/r.git"
  world.jobRunning = 1
  const root = mount(h(Page, null))
  await root.flush()
  click(root.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === "History"))[0])
  await root.flush()
  click(root.button("Push")[0])
  await root.flush()
  click(root.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0])
  await root.flush()
  assert.ok(calls.filter((c) => c[1] === "/jobs/push-1").length >= 2)
  assert.match(root.text(), /Pushed main\./)
  root.unmount()
  fresh()
  world.log.remote = true
  world.status.settings.remote_url = "/tmp/r.git"
  world.jobResults["push-1"] = { ok: false, error: "This repository's origin is a different URL.", code: "remote_mismatch" }
  const again = mount(h(Page, null))
  await again.flush()
  click(again.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === "History"))[0])
  await again.flush()
  click(again.button("Push")[0])
  await again.flush()
  click(again.all((n) => n.tag === "button" && n.props.className.includes("a98-btn-default"))[0])
  await again.flush()
  assert.match(again.text(), /Push: This repository's origin is a different URL\./)
  again.unmount()
})

// ---------------------------------------------------------------- no local VM

test("with a render server and no local VM the live view says so and Revert is off", async () => {
  fresh()
  world.status.desk = "art98"
  world.status.vm = "none"
  world.status.token = "missing"
  world.status.art98 = { version: null, commit: null }
  world.status.target = { render: "server", host: "render.example.org", live: false }
  const root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /Live view not available: renders go to the render server \(render\.example\.org\)/)
  assert.doesNotMatch(root.text(), /Set the VM token/)
  assert.equal(root.all((n) => n.props && n.props.className === "a98-live-img").length, 0)
  assert.equal(root.button("Revert")[0].props.disabled, true)
  assert.match(root.text(), /render server \(render\.example\.org\)/)
  root.unmount()
})

test("with the server as target and an art98 checkout set there is no live view and no VM error", async () => {
  fresh()
  const token = "No VM token is set. Ask the owner to enter the VM token in the Settings tab."
  world.status.vm = "unknown"
  world.status.token = "missing"
  world.status.problems = []
  world.status.target = { render: "server", host: "render.example.org", live: true }
  const root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /Live view not available: renders go to the render server \(render\.example\.org\)/)
  assert.equal(root.all((n) => n.props && n.props.className === "a98-live-img").length, 0)
  assert.equal(root.all((n) => n.props && n.props.className === "a98-live").length, 0)
  assert.equal(root.text().split(token).length - 1, 0)
  root.unmount()
})

test("with a local VM and no token the error shows once, not in the live box and under it", async () => {
  fresh()
  const token = "No VM token is set. Ask the owner to enter the VM token in the Settings tab."
  world.status.token = "file"
  world.status.problems = [token]
  world.liveError = token
  const root = mount(h(Page, null))
  await root.flush()
  assert.equal(root.text().split(token).length - 1, 1)
  root.unmount()
})

test("a render to the server needs no allow_render and says where the script goes", async () => {
  fresh()
  world.status.settings.allow_render = false
  world.status.target = { render: "server", host: "render.example.org", live: true }
  const root = mount(h(Page, null))
  await root.flush()
  const button = root.button("Render")[0]
  assert.equal(button.props.disabled, false)
  assert.match(button.props.title, /sends this script to the render server \(render\.example\.org\)/)
  root.unmount()
})

// ---------------------------------------------------------------- the settings tab

test("the settings tab groups every setting, and checks and secrets are shown without values", async () => {
  const root = await openTab("Settings")
  const text = root.text()
  assert.match(text, /The VM and art98/)
  assert.match(text, /Rendering/)
  const headers = root.all((n) => n.tag === "textarea" && n.props.id === "a98-set-render_server_headers")[0]
  assert.equal(headers.props.value, "")
  assert.equal(headers.props.placeholder, "not set")
  const target = root.all((n) => n.tag === "select" && n.props.id === "a98-set-render_target")[0]
  assert.deepEqual(target.children.map((o) => o.children.map((c) => c.text).join("")), ["local VM", "render server"])
  assert.match(text, /A check saves your unsaved edits first/)
  root.unmount()
})

test("Limits and Advanced are collapsed parts, Advanced is last, and allow_requests stays visible", async () => {
  const root = await openTab("Settings")
  const folds = root.all((n) => n.tag === "details")
  assert.deepEqual(folds.map((d) => d.children[0].children.map((c) => c.text).join("")), ["Limits", "Advanced"])
  assert.ok(folds.every((d) => !d.props.open), "both are closed until opened")
  const inside = (d, id) => findAll(d.children, (n) => n.props && n.props.id === id).length > 0
  assert.ok(inside(folds[0], "a98-set-request_per_hour"))
  assert.ok(inside(folds[1], "a98-set-client_dir"))
  const requests = root.all((n) => n.tag === "fieldset").find((n) => findAll(n.children, (c) => c.props && c.props.id === "a98-set-allow_requests").length)
  assert.ok(requests, "allow_requests sits in the Request desk group")
  assert.equal(findAll(folds[0].children, (n) => n.props && n.props.id === "a98-set-allow_requests").length, 0)
  const quality = root.all((n) => n.tag === "select" && n.props.id === "a98-set-gif_quality")[0]
  assert.deepEqual(quality.children.map((o) => o.children.map((c) => c.text).join("")), ["small", "medium", "large"])
  for (const key of ["record_fps", "launcher", "screenshot_after", "gif_fps", "gif_scale_pct", "gif_colors"]) {
    assert.equal(root.all((n) => n.props && n.props.id === `a98-set-${key}`).length, 0, key)
  }
  root.unmount()
})

test("each group's Check answers in one sentence, with each check's answer under Details", async () => {
  fresh()
  world.checks.vm.message = "The VM is not running; you start it yourself (art98 vm start)."
  const root = mount(h(Page, null))
  await root.flush()
  const tab = root.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === "Settings"))[0]
  click(tab)
  await root.flush()
  click(root.button("Check Rendering")[0])
  await root.flush()
  assert.deepEqual(calls.find((c) => c[1] === "/settings/check")[2], { only: "render_server" })
  const answers = () => root.all((n) => n.props && n.props.className === "a98-check-row")
  assert.equal(answers().length, 1)
  assert.equal(textOf(answers()[0]).trim(), "The render server at render.example.org answers.")
  click(root.button("Check The VM and art98")[0])
  await root.flush()
  const vm = answers().find((n) => /art98 0\.4/.test(textOf(n)))
  const line = textOf(vm.children.find((c) => c.tag === "span")).trim()
  assert.equal(line, "art98 0.4 (abc1234) found in /x; the VM is not running; you start it yourself (art98 vm start).")
  assert.match(vm.props.title, /art98 checkout: art98 0\.4/)
  assert.match(textOf(vm), /Details/)
  assert.match(textOf(vm), /VM: The VM is not running/)
  root.unmount()
})

test("Refresh asks the container engine once and a status poll never does", async () => {
  const root = await openTab("Scene Scripts")
  assert.equal(calls.filter((c) => c[1] === "/engine/check").length, 0)
  click(root.button("Refresh")[0])
  await root.flush()
  assert.equal(calls.filter((c) => c[1] === "/engine/check").length, 1)
  root.unmount()
})

test("typing headers and a token sends them once, and Clear sends null; nothing is echoed back", async () => {
  const root = await openTab("Settings")
  const headers = root.all((n) => n.tag === "textarea" && n.props.id === "a98-set-render_server_headers")[0]
  headers.props.onChange({ target: { value: "CF-Access-Client-Id: abc\nCF-Access-Client-Secret: def" } })
  click(root.button("Clear vm_token")[0])
  await root.flush()
  assert.match(root.text(), /Save/)
  click(root.button("Save")[0])
  await root.flush()
  const put = calls.find((c) => c[0] === "PUT" && c[1] === "/settings")
  assert.deepEqual(put[2], { render_server_headers: "CF-Access-Client-Id: abc\nCF-Access-Client-Secret: def", vm_token: null })
  assert.doesNotMatch(root.text(), /CF-Access-Client-Secret: def/)
  root.unmount()
})

test("Check Rendering saves unsaved edits first, then checks", async () => {
  const root = await openTab("Settings")
  const headers = root.all((n) => n.tag === "textarea" && n.props.id === "a98-set-render_server_headers")[0]
  headers.props.onChange({ target: { value: "CF-Access-Client-Id: abc" } })
  await root.flush()
  click(root.button("Check Rendering")[0])
  await root.flush()
  const order = calls.filter((c) => c[0] !== "GET" && (c[1] === "/settings" || c[1] === "/settings/check")).map((c) => `${c[0]} ${c[1]}`)
  assert.deepEqual(order, ["PUT /settings", "POST /settings/check"])
  root.unmount()
})

test("a refused save shows the server's reason next to Save, and a check does not run", async () => {
  const root = await openTab("Settings")
  world.fail["/settings"] = { status: 400, body: JSON.stringify({ ok: false, error: "render_server_url must start with https:// (http is for localhost only)", code: "bad_arguments" }) }
  const url = root.all((n) => n.tag === "input" && n.props.id === "a98-set-render_server_url")[0]
  url.props.onChange({ target: { value: "http://example.org" } })
  await root.flush()
  click(root.button("Check Rendering")[0])
  await root.flush()
  assert.equal(calls.filter((c) => c[1] === "/settings/check").length, 0)
  const alert = root.all((n) => n.props && n.props.role === "alert" && n.props.className === "a98-save-error")[0]
  assert.match(textOf(alert), /Not saved: render_server_url must start with https/)
  click(root.button("Save")[0])
  await root.flush()
  assert.match(root.text(), /Not saved: render_server_url must start with https/)
  root.unmount()
})

test("a setting that needs a restart shows the note and the Restart button posts /restart", async () => {
  fresh()
  world.status.restart_needed = ["art98_dir"]
  const root = mount(h(Page, null))
  await root.flush()
  assert.match(root.text(), /Restart needed: art98_dir/)
  click(root.button("Restart the backend")[0])
  await root.flush()
  assert.ok(calls.find((c) => c[0] === "POST" && c[1] === "/restart"))
  assert.match(root.text(), /backend is restarting/)
  root.unmount()
})

// ---------------------------------------------------------------- the side-panel tab

const tabButton = (root, label) => root.all((n) => n.props && n.props.role === "tab" && n.children.some((c) => c.text === label))[0]

test("the side-panel tab has Live, Scene Scripts and History, and each fits a narrow column", { skip: !Panel }, async () => {
  const root = await open(Panel)
  assert.match(root.text(), /Artware98 - this chat/)
  for (const label of ["Live", "Scene Scripts", "History"]) assert.ok(tabButton(root, label), label)
  click(tabButton(root, "Scene Scripts"))
  await root.flush()
  assert.match(root.text(), /a\.py/)
  assert.match(root.text(), /not approved/)
  assert.equal(root.button("Render").length, 1)
  assert.equal(root.all((n) => n.tag === "table").length, 0)
  click(root.button("Render")[0])
  await root.flush()
  assert.deepEqual(calls.find((c) => c[0] === "POST" && c[1] === "/render")[2], { project: "p-1", animation: "a.py", scene: undefined })
  assert.match(root.text(), /Render of a\.py started\./)
  click(tabButton(root, "History"))
  await root.flush()
  assert.match(root.text(), /aaaaaaa/)
  assert.match(root.text(), /scene a: first/)
  assert.match(root.text(), /1 render/)
  root.unmount()
})

test("the side-panel tab shows the connection banner instead of swallowing the error", { skip: !Panel }, async () => {
  fresh()
  world.fail["/status"] = refuse(404, "no_route", "No route for GET /api/status.")
  const root = mount(h(Panel, null))
  await root.flush()
  assert.match(root.text(), /backend does not know this address/)
  assert.match(root.text(), /Waiting for the backend\./)
  assert.doesNotMatch(root.text(), /Loading/)
  root.unmount()
})

test("the side-panel tab says the live view is not available when renders go to a server", { skip: !Panel }, async () => {
  fresh()
  world.status.target = { render: "server", host: "render.example.org", live: false }
  const root = mount(h(Panel, null))
  await root.flush()
  assert.match(root.text(), /Live view not available: renders go to the render server \(render\.example\.org\)/)
  assert.equal(root.button("Revert")[0].props.disabled, true)
  root.unmount()
})

// ---------------------------------------------------------------- the cleanup: one strip, no menu, plain settings

const classesOf = (root) => new Set(root.all((n) => n.props && typeof n.props.className === "string").flatMap((n) => n.props.className.split(/\s+/)))
const stripOf = (root) => root.all((n) => n.props && n.props.role === "status" && n.props["aria-label"] === "Status")[0]

test("the page has one status strip with a polite live region, a dot and words in every item", async () => {
  const root = await open()
  const strip = stripOf(root)
  assert.ok(strip, "the strip is drawn")
  assert.equal(strip.props["aria-live"], "polite")
  assert.equal(root.all((n) => n.props && n.props["aria-label"] === "Status").length, 1, "one strip, not three places")
  const cells = root.all((n) => n.props && typeof n.props.className === "string" && n.props.className.includes("a98-stat "))
  assert.ok(cells.length >= 3)
  for (const cell of cells) {
    assert.match(cell.props.title, /Green: working\. Amber: busy or waiting\. Red: broken and blocking\. Grey: off or not used\./)
    assert.ok(cell.children.some((c) => c.props && c.props.className.startsWith("a98-dot ") && c.props["aria-hidden"] === "true"))
    assert.ok(textOf(cell.children).trim().length > 3, "the item says its state in words")
  }
  root.unmount()
})

test("the strip shows a red token item and a running render when those are the facts", async () => {
  fresh()
  world.status = { ...world.status, desk: "art98", vm: "rendering", token: "missing", art98: { version: "0.4", commit: "a" }, activity: { kind: "render", name: "a.py" }, render: { running: true, started: Date.now() / 1000 - 5, position: 1 } }
  const root = mount(h(Page, null))
  await root.flush()
  const text = textOf(stripOf(root).children)
  assert.match(text, /VM: rendering a\.py/)
  assert.match(text, /Token missing/)
  assert.match(text, /Render a\.py\s*0:0\d/)
  assert.ok(root.all((n) => n.props && n.props.className === "a98-dot a98-dot-bad").length >= 1)
  assert.ok(root.all((n) => n.props && n.props.className === "a98-dot a98-dot-busy").length >= 2)
  root.unmount()
})

test("while the backend does not answer the strip shows one red item and no stale values", async () => {
  fresh()
  world.fail["/status"] = Object.assign(new Error("HTTP 502"), { status: 502 })
  const root = mount(h(Page, null))
  await root.flush()
  const strip = stripOf(root)
  assert.equal(textOf(strip.children).trim(), "Backend: not answering ?")
  assert.equal(root.all((n) => n.tag === "a" && n.props.href.endsWith("#backend-not-answering")).length, 1)
  assert.equal(root.all((n) => n.props && n.props.className === "a98-dot a98-dot-bad").length, 1)
  assert.match(root.text(), /backend is not answering/)
  root.unmount()
})

test("the menu bar, the fake window buttons, the status table, the VM text and the bottom bar are gone", async () => {
  const root = await open()
  const classes = classesOf(root)
  for (const gone of ["a98-menubar", "a98-menu-item", "a98-caption", "a98-caption-btn", "a98-status-area", "a98-desktop"]) assert.ok(!classes.has(gone), gone)
  assert.equal(root.all((n) => n.props && (n.props.role === "menubar" || n.props.role === "menuitem")).length, 0)
  assert.equal(root.all((n) => n.props && n.props["aria-hidden"] === "true" && typeof n.props.className === "string" && n.props.className.includes("caption")).length, 0)
  assert.equal(root.all((n) => n.props && n.props.className === "a98-statusbar").length, 0, "no second status bar at the bottom")
  assert.doesNotMatch(root.text(), /ready snapshot|art98 library|Render allowed/)
  assert.equal(root.button("Refresh").length, 1, "Refresh stays as the one button")
  assert.equal(root.all((n) => n.tag === "button" && n.props.role === "tab").length, 4)
  root.unmount()
})

test("Help is a small link in the toolbar and opens the About dialog", async () => {
  const root = await open()
  const link = root.all((n) => n.tag === "button" && n.props.className.includes("a98-link"))[0]
  assert.equal(textOf(link.children), "Help")
  click(link)
  await root.flush()
  assert.match(root.text(), /About this page/)
  assert.equal(root.all((n) => n.props && typeof n.props.className === "string" && n.props.className.includes("caption")).length, 0)
  root.unmount()
})

test("the page window is the capped main block and the live view sits in its own column, with no teal wrapper", async () => {
  const root = await open()
  const classes = classesOf(root)
  for (const wanted of ["a98-main", "a98-page", "a98-live-col"]) assert.ok(classes.has(wanted), wanted)
  const live = root.all((n) => n.props && typeof n.props.className === "string" && n.props.className.startsWith("a98-live"))[0]
  assert.ok(live)
  const box = root.all((n) => n.props && n.props.className === "a98-live")[0]
  assert.equal(box.props.style.aspectRatio, "4 / 3", "the box is 4:3 until a frame says otherwise")
  root.unmount()
})

test("each settings field has the width class of its kind, a plain label and its key in grey, and the form is the capped one", async () => {
  const root = await openTab("Settings")
  assert.ok(classesOf(root).has("a98-settings"))
  const widthOf = (id) => root.all((n) => n.props && n.props.id === id)[0].props.className
  assert.match(widthOf("a98-set-art98_dir"), /a98-w-path/)
  assert.match(widthOf("a98-set-render_server_url"), /a98-w-path/)
  assert.match(widthOf("a98-set-vm_token"), /a98-w-path/)
  assert.match(widthOf("a98-set-live_interval_ms"), /a98-w-num/)
  assert.match(widthOf("a98-set-render_target"), /a98-w-select/)
  assert.match(widthOf("a98-set-render_server_headers"), /a98-w-text/)
  assert.match(widthOf("a98-prompts"), /a98-w-full/)
  const headers = root.all((n) => n.props && n.props.id === "a98-set-render_server_headers")[0]
  assert.equal(headers.props.rows, 3)
  assert.equal(headers.props.wrap, "off", "one visual line is one header")
  assert.equal(root.all((n) => n.props && n.props.id === "a98-prompts")[0].props.wrap, "off")
  const css = readFileSync(new URL("../art98.css", import.meta.url), "utf8")
  const secretClass = (id) => root.all((n) => n.tag === "span" && /a98-secret/.test(n.props.className || "") && (Array.isArray(n.children) ? n.children : [n.children]).some((m) => m && m.props && m.props.id === id))[0].props.className
  assert.match(secretClass("a98-set-render_server_headers"), /a98-secret-wide/)
  assert.doesNotMatch(secretClass("a98-set-vm_token"), /a98-secret-wide/)
  assert.match(css, /\.a98-secret-wide\s*\{[^}]*align-self:\s*stretch/)
  assert.match(css, /\.a98-w-text\s*\{[^}]*width:\s*100%/, "the headers box spans its group")
  assert.match(css, /\.a98-textarea\[wrap="off"\]\s*\{[^}]*white-space:\s*pre;[^}]*overflow-x:\s*auto/)
  const labelOf = (id) => root.all((n) => n.tag === "label" && n.props.htmlFor === id)[0]
  for (const [id, plain, key] of [
    ["a98-set-art98_dir", "art98 checkout", "art98_dir"],
    ["a98-set-vm_token", "VM token", "vm_token"],
    ["a98-set-render_server_headers", "Render server headers", "render_server_headers"],
  ]) {
    const label = labelOf(id)
    assert.equal(textOf(label.children).trim(), `${plain} ${key}`)
    const small = findAll(label.children, (n) => n.props && n.props.className === "a98-key")[0]
    assert.equal(textOf(small.children), key)
  }
  const check = root.all((n) => n.tag === "input" && n.props.id === "a98-set-allow_render")[0]
  assert.ok(check, "a switch has no width class and no label above it")
  assert.match(root.text(), /Allow renders on this PC allow_render/)
  root.unmount()
})

test("a field's help says each thing once and the secrets do not say write-only twice", async () => {
  const root = await openTab("Settings")
  const text = root.text()
  assert.equal(count(text, "Write-only"), 0)
  assert.equal(count(text, "write-only"), 0)
  assert.equal(count(text, "does not need it"), 0)
  assert.equal(count(text, "leave it empty to keep the one that is set"), 1)
  root.unmount()
})

test("the side panel has the compact strip, no window buttons and no VM text", { skip: !Panel }, async () => {
  const root = await open(Panel)
  const strip = stripOf(root)
  assert.ok(strip && strip.props.className.includes("a98-strip-compact"))
  assert.equal(strip.props["aria-live"], "polite")
  assert.doesNotMatch(textOf(strip.children), /Live:/, "the compact strip leaves out the live item")
  assert.equal(root.all((n) => n.props && typeof n.props.className === "string" && n.props.className.includes("caption")).length, 0)
  root.unmount()
})

test("the Settings tab has no Desk setting and no Developer group, and nothing says demo", async () => {
  const page = await open(Page)
  assert.doesNotMatch(page.text(), /demo/i)
  page.unmount()
  const root = await openTab("Settings")
  assert.equal(root.all((n) => n.tag === "details").length, 2) // Limits and Advanced, both closed
  assert.equal(root.all((n) => n.props && n.props.id === "a98-set-desk").length, 0)
  assert.doesNotMatch(root.text(), /Developer|Desk|demo/)
  root.unmount()
})

test("the Settings tab ends with one quiet link to the app's GitHub repository", async () => {
  const root = await openTab("Settings")
  const links = root.all((n) => n.tag === "a" && n.props.href && !String(n.props.className || "").includes("a98-help"))
  const app = links.find((n) => textOf(n) === "Artware98 on GitHub")
  assert.equal(app.props.href, APP_REPO_URL)
  assert.equal(APP_REPO_URL, "https://github.com/StanLukuvka/98artware-kirocrew")
  assert.equal(app.props.target, "_blank")
  assert.equal(app.props.rel, "noopener noreferrer")
  const lib = links.find((n) => textOf(n) === "art98 library")
  assert.equal(lib.props.href, ART98_REPO_URL)
  assert.equal(lib.props.rel, "noopener noreferrer")
  assert.equal(links.length, 2)
  root.unmount()
  const panel = await open(Panel)
  assert.equal(panel.all((n) => n.tag === "a" && !String(n.props.className).includes("a98-help")).length, 0, "no other link in the side panel")
  panel.unmount()
})

const isHelp = (n) => n.tag === "a" && typeof n.props.className === "string" && n.props.className.includes("a98-help")
const opensSafely = (n) => n.props.target === "_blank" && n.props.rel === "noopener noreferrer"

test("each Settings group has a quiet help link that opens in a new tab with noopener", async () => {
  const root = await openTab("Settings")
  const groups = root.all((n) => n.tag === "fieldset" && n.props.className === "a98-group")
  assert.equal(groups.length, 3)
  const expected = ["setup.md#the-art98-checkout", "render-server.md#render-target", "request-desk.md#the-four-templates"]
  groups.forEach((group, i) => {
    const link = findAll(group.children, isHelp)[0]
    assert.ok(link, `group ${i} has a help link`)
    assert.ok(link.props.href.endsWith(`/blob/main/docs/${expected[i]}`), link.props.href)
    assert.ok(opensSafely(link))
  })
  root.unmount()
})

test("Help lists every doc, the version and opens each in a new tab", async () => {
  const root = await open()
  click(root.all((n) => n.tag === "button" && n.props.className.includes("a98-link"))[0])
  await root.flush()
  const { DOCS } = await import("../lib/links.mjs")
  for (const doc of DOCS) {
    const link = root.all((n) => n.tag === "a" && n.props.href === `${APP_REPO_URL}/blob/main/docs/${doc.file}`)[0]
    assert.ok(link, doc.file)
    assert.ok(opensSafely(link))
    assert.equal(textOf(link.children), doc.title)
  }
  assert.match(root.text(), /This page is /)
  root.unmount()
})

test("a missing token gets a How to fix mark in the strip that opens the matching part", async () => {
  fresh()
  world.status.token = "missing"
  const root = mount(h(Page, null))
  await root.flush()
  const links = root.all(isHelp).filter((n) => n.props.href.endsWith("#token-missing"))
  assert.equal(links.length, 1)
  assert.match(links[0].props["aria-label"], /How to fix/)
  assert.ok(opensSafely(links[0]))
  root.unmount()
})

test("a healthy strip has no How to fix marks", async () => {
  fresh()
  const root = mount(h(Page, null))
  await root.flush()
  assert.equal(root.all((n) => isHelp(n) && n.props["aria-label"] && n.props["aria-label"].startsWith("How to fix")).length, 0)
  root.unmount()
})

test("the side panel has one Help link and no other help links", async () => {
  const root = await open(Panel)
  const links = root.all((n) => n.tag === "a" && n.props.target === "_blank")
  assert.equal(links.length, 1)
  assert.equal(links[0].props.href, `${APP_REPO_URL}#docs`)
  assert.ok(opensSafely(links[0]))
  root.unmount()
})
