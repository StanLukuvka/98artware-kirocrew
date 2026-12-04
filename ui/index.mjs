// The Artware98 page: live view, scene scripts, recordings, history and settings in one window.
import { React, h, useAppInfo, useChatLauncher, useNotify } from "./lib/h.mjs"
import { areaText, useApi } from "./lib/api.mjs"
import { CONNECTED, ConnectionBanner, WAITING, classify, isDown } from "./lib/connection.mjs"
import { firstProblem, needsSetup, noLiveDesktop, noLiveText, takeScenes } from "./lib/format.mjs"
import { jobError, waitForJob } from "./lib/jobs.mjs"
import { HelpLink } from "./lib/helplink.mjs"
import { DOCS, directorChatOptions, docUrl, problemHelp, variationChatOptions } from "./lib/links.mjs"
import { LiveView, STATUS_INTERVAL, usePolling } from "./lib/live.mjs"
import {
  CompareDialog,
  Confirm,
  HistoryTab,
  RecordingsTab,
  RevertButton,
  ScenesTab,
  SetupList,
  SourceDialog,
  useLoad,
} from "./lib/sections.mjs"
import { RestartNotice, SettingsTab } from "./lib/settings.mjs"
import { StatusStrip } from "./lib/status.mjs"
import { Btn, Dialog, Notice, Sunken, Tabs, Window } from "./lib/win98.mjs"

const CSS_HREF = "/apps/art98/ui/art98.css"
const TABS = [
  { id: "scenes", label: "Scene Scripts" },
  { id: "recordings", label: "Recordings" },
  { id: "history", label: "History" },
  { id: "settings", label: "Settings" },
]

function useStylesheet() {
  React.useEffect(() => {
    if (typeof document === "undefined" || document.querySelector("link[data-art98-css]")) return
    const link = document.createElement("link")
    link.rel = "stylesheet"
    link.href = CSS_HREF
    link.setAttribute("data-art98-css", "")
    document.head.appendChild(link)
  }, [])
}

export default function Art98Page() {
  const api = useApi()
  const info = useAppInfo()
  const notify = useNotify()
  const chat = useChatLauncher()
  useStylesheet()

  const [status, setStatus] = React.useState(null)
  const [connection, setConnection] = React.useState(CONNECTED)
  const [statusError, setStatusError] = React.useState("")
  const [job, setJob] = React.useState({ running: false })
  const [tab, setTab] = React.useState("scenes")
  const [message, setMessage] = React.useState(null)
  const [refresh, setRefresh] = React.useState(0)
  const [confirm, setConfirm] = React.useState(null)
  const [viewing, setViewing] = React.useState("")
  const [chosen, setChosen] = React.useState("")
  const [sceneFilter, setSceneFilter] = React.useState("")
  const [comparing, setComparing] = React.useState(null)
  const [helping, setHelping] = React.useState(false)
  const [busy, setBusy] = React.useState(false)
  const started = React.useRef(null)
  const startedName = React.useRef("")

  const say = React.useCallback((next) => setMessage(next), [])

  // -- polling: status every 2.5 s, the render job every second while one runs
  usePolling(
    async () => {
      try {
        const next = await api.get("/status")
        setStatus(next)
        setConnection(CONNECTED)
        setStatusError("")
        if (!started.current) setJob(next.render || { running: false })
        return { ok: true }
      } catch (error) {
        const found = classify(error)
        setConnection(found)
        setStatusError(isDown(found) ? "" : areaText("Status", error))
        return { ok: false }
      }
    },
    STATUS_INTERVAL,
    true,
  )
  const down = isDown(connection)
  usePolling(
    async () => {
      const current = await api.get("/render/current")
      setJob(current)
      const last = current.last
      if (!current.running && started.current && last && last.job === started.current) {
        const result = last.result || {}
        const name = startedName.current
        started.current = null
        if (result.ok) {
          notify(`Render of ${name} finished.`, { type: "success" })
          say({ kind: "info", text: `Render of ${name} finished: ${result.gif || "done"}.` })
        } else {
          notify(`Render of ${name} failed.`, { type: "error" })
          say({ kind: "error", text: `Render of ${name} failed: ${result.error || "no message"}` })
        }
        setRefresh((n) => n + 1)
      }
      return { ok: true }
    },
    1000,
    Boolean(job.running || started.current),
  )

  // -- data
  const projects = useLoad(() => api.get("/projects"), [refresh])
  const pid = (projects.data && projects.data.default) || ""
  const scenes = useLoad(() => (pid ? api.get(`/scenes?project=${pid}`) : Promise.resolve(null)), [pid, refresh], tab === "scenes")
  const log = useLoad(() => (pid ? api.get(`/git/log?project=${pid}&limit=100`) : Promise.resolve(null)), [pid, refresh], tab === "history" || tab === "recordings")
  const takes = useLoad(() => (pid ? api.get(`/git/takes?project=${pid}`) : Promise.resolve(null)), [pid, refresh], tab === "recordings")
  const files = useLoad(() => api.get("/media/recordings?limit=200"), [refresh], tab === "recordings")
  const settings = useLoad(() => api.get("/settings"), [refresh], tab === "settings")
  const prompts = useLoad(() => api.get("/prompts"), [refresh], tab === "settings")

  const reload = () => setRefresh((n) => n + 1)
  // Refresh is the owner's explicit ask of the container engine (VNC address, stale image); a poll never is.
  const refreshAll = () => {
    reload()
    Promise.resolve(api.post("/engine/check", {})).catch(() => {})
  }
  const owner = status ? status.owner : undefined
  const wasDown = React.useRef(false)
  React.useEffect(() => {
    if (wasDown.current && !down) reload()
    wasDown.current = down
  }, [down])

  // Run one action, say how it went, and name the area in front of a failure ("Commit: ...").
  const wrap = async (work, done, area = "Action") => {
    setBusy(true)
    try {
      const result = await work()
      if (done) say({ kind: "info", text: done(result) })
      reload()
    } catch (error) {
      say({ kind: "error", text: error && error.jobFailed ? `${area}: ${jobError(error.jobFailed)}` : areaText(area, error) })
    } finally {
      setBusy(false)
    }
  }

  const startRender = async (body) => {
    try {
      const answer = await api.post("/render", { project: pid, ...body })
      started.current = answer.job
      startedName.current = body.animation
      setJob({ running: true, job: answer.job, position: answer.position })
      const more = answer.replaces ? " It replaces the earlier files for this commit." : ""
      say({ kind: "info", text: `Render of ${body.animation} started at once (position ${answer.position}).${more}` })
      reload()
    } catch (error) {
      say({ kind: "error", text: areaText("Render", error) })
    }
  }

  const approveTake = (take) =>
    wrap(
      async () => {
        const names = takeScenes(take)
        for (const name of names) await api.post("/approve", { project: pid, animation: name, rev: take.branch })
        return names
      },
      (names) => `Approved ${names.join(", ")} at ${take.head.slice(0, 7)} of take ${take.take || take.branch}. A render of exactly that text is allowed now.`,
      "Approve",
    )
  const doConfirmed = async () => {
    const action = confirm
    if (!action) return
    if (action.kind === "revert-commit") {
      await wrap(
        () => api.post("/git/revert", { project: pid, commit: action.commit.commit }),
        (r) => `Reverted ${action.commit.short} in a new commit.`,
        "Revert commit",
      )
    } else if (action.kind === "use-take") {
      await wrap(
        () => api.post("/git/use-take", { project: pid, take: action.take.branch }),
        (r) => `${r.branch} now has take ${action.take.take || action.take.branch} (${r.head.slice(0, 7)}). The take is still in the list.`,
        "Use this take",
      )
    } else if (action.kind === "discard-take") {
      await wrap(
        () => api.post("/git/discard-take", { project: pid, take: action.take.branch }),
        () => `Take ${action.take.take || action.take.branch} was discarded.`,
        "Discard take",
      )
    } else if (action.kind === "push") {
      await wrap(
        async () => {
          const started = await api.post("/git/push", { project: pid, branch: action.branch })
          const result = await waitForJob(api, started.job)
          if (!result.ok) throw Object.assign(new Error(jobError(result)), { jobFailed: result })
          return result
        },
        (r) => `Pushed ${r.pushed}.`,
        "Push",
      )
    }
    setConfirm(null)
  }

  // The Recordings link of a Scene Scripts row: the Recordings tab, narrowed to that scene.
  const recordingsOf = (name) => {
    setSceneFilter(name)
    setChosen("")
    setTab("recordings")
  }
  const openTab = (id) => {
    setSceneFilter("")
    setTab(id)
  }

  const watch = (recording) => {
    setChosen(recording)
    setTab("recordings")
  }

  let body
  if (tab === "scenes") {
    body = h(ScenesTab, {
      project: scenes.data ? scenes.data.project : null,
      scenes: scenes.data,
      status,
      job,
      owner,
      onRender: startRender,
      onView: setViewing,
      onRecordings: recordingsOf,
    })
  } else if (tab === "recordings") {
    body = h(RecordingsTab, {
      files: files.data ? files.data.files : null,
      commits: log.data ? log.data.commits : [],
      takes: takes.data,
      base: takes.data ? takes.data.base : undefined,
      project: pid,
      owner,
      busy,
      chosen,
      onChoose: setChosen,
      scene: sceneFilter,
      onClearScene: () => setSceneFilter(""),
      onApprove: approveTake,
      onUse: (take) => setConfirm({ kind: "use-take", take }),
      onDiscard: (take) => setConfirm({ kind: "discard-take", take }),
      onVariation: chat ? (short, scene) => chat.openChat(variationChatOptions(short, scene)) : undefined,
    })
  } else if (tab === "history") {
    body = h(HistoryTab, {
      log: log.data,
      status,
      owner,
      onRevert: (commit) => setConfirm({ kind: "revert-commit", commit }),
      onPush: () => setConfirm({ kind: "push", branch: log.data && log.data.branch }),
      onWatch: watch,
      onCompare: (older, newer) => setComparing({ older, newer }),
    })
  } else {
    body = h(SettingsTab, {
      settings: settings.data,
      prompts: prompts.data,
      owner,
      version: info && info.version,
      onSaved: reload,
      onResult: say,
    })
  }

  if (down) body = h("p", { className: "a98-hint" }, WAITING)

  // One error line, with its area in front. While the backend is down only the banner speaks.
  const errorLine = down
    ? ""
    : [statusError, scenes.error && areaText("Scene Scripts", scenes.error), log.error && areaText("History", log.error), takes.error && areaText("Recordings", takes.error)].find(Boolean)
  // One problem line with its fix, unless the setup list already says it.
  const problem = down || !status || needsSetup(status) ? "" : firstProblem(status)
  const remote = status && status.settings ? status.settings.remote_url : ""
  const head = log.data && confirm && confirm.kind === "push" ? log.data.commits.find((c) => c.branches.includes(confirm.branch)) : null

  return h(
    Window,
    {
      title: "Artware98",
      icon: "monitor",
      className: "a98-main",
      strip: h(StatusStrip, { status, connection, job }),
    },
    h(
      "div",
      { className: "a98-toolbar" },
      h(RevertButton, { onResult: say, status }),
      h(Btn, { onClick: refreshAll }, "Refresh"),
      chat
        ? h(Btn, { onClick: () => chat.openChat(directorChatOptions()), title: "Start a chat with the Scene director, who sees and drives the desktop" }, "Open chat with the Scene director")
        : null,
      h("button", { type: "button", className: "a98-link a98-toolbar-end", onClick: () => setHelping(true) }, "Help"),
    ),
    h(ConnectionBanner, { connection }),
    message ? h(Notice, { kind: message.kind }, message.text) : null,
    errorLine ? h(Notice, { kind: "error" }, errorLine) : null,
    status && status.restart_needed && status.restart_needed.length
      ? h(RestartNotice, { keys: status.restart_needed, owner, onResult: say })
      : null,
    h(
      "div",
      { className: "a98-page" },
      h(
        "div",
        { className: "a98-live-col" },
        down
          ? h(Sunken, { className: "a98-live-empty a98-live-absent", role: "status" }, WAITING)
          : status && needsSetup(status)
            ? h(
                "div",
                null,
                h(SetupList, { status, owner, onSaved: reload, onResult: say }),
                h("p", { className: "a98-hint" }, h(HelpLink, { to: "art98NotSetUp" }, "How to fix")),
              )
            : noLiveDesktop(status)
              ? h(Sunken, { className: "a98-live-empty a98-live-absent", role: "status" }, noLiveText(status))
              : h(LiveView, { interval: (status && status.settings && status.settings.live_interval_ms) || 1000 }),
        problem ? h(Notice, { kind: "warn" }, problem, " ", h(HelpLink, { to: problemHelp(problem) }, "How to fix")) : null,
      ),
      h("div", { className: "a98-panel" }, h(Tabs, { tabs: TABS, value: tab, onChange: openTab }, body)),
    ),
    viewing ? h(SourceDialog, { name: viewing, project: pid, onClose: () => setViewing("") }) : null,
    confirm && confirm.kind === "revert-commit"
      ? h(
          Confirm,
          { title: "Revert this commit", confirmLabel: "Revert this commit", busy, onCancel: () => setConfirm(null), onConfirm: doConfirmed },
          h("p", null, `Revert ${confirm.commit.short} "${confirm.commit.subject}"? This adds a new commit that undoes it. Nothing is deleted.`),
        )
      : null,
    confirm && confirm.kind === "use-take"
      ? h(
          Confirm,
          { title: "Use this take", confirmLabel: "Use this take", busy, onCancel: () => setConfirm(null), onConfirm: doConfirmed },
          h("p", null, `Use take ${confirm.take.take || confirm.take.branch}? ${(takes.data && takes.data.base) || "main"} gets its latest save (${confirm.take.head.slice(0, 7)}). If main has changed since the take was made, the two are joined in one new save.`),
          h("p", null, "Nothing is deleted: the take stays in the list, and no history is rewritten."),
        )
      : null,
    confirm && confirm.kind === "discard-take"
      ? h(
          Confirm,
          { title: "Discard this take", confirmLabel: "Discard take", busy, onCancel: () => setConfirm(null), onConfirm: doConfirmed },
          h("p", null, `Discard take ${confirm.take.take || confirm.take.branch}? Its saves and its recordings' scripts are removed from the scenes. This cannot be undone.`),
          h("p", null, "Recordings already made stay in the Recordings list."),
        )
      : null,
    comparing
      ? h(CompareDialog, { project: pid, older: comparing.older, newer: comparing.newer, commits: log.data ? log.data.commits : [], onClose: () => setComparing(null) })
      : null,
    confirm && confirm.kind === "push"
      ? h(
          Confirm,
          { title: "Push", confirmLabel: "Push", busy, onCancel: () => setConfirm(null), onConfirm: doConfirmed },
          h("p", null, `Push ${confirm.branch} to ${remote || "the remote"}?`),
          head ? h("p", null, `Its head is ${head.short}: ${head.subject}. History is never rewritten and nothing is forced.`) : null,
        )
      : null,
    helping
      ? h(
          Dialog,
          { title: "About this page", onClose: () => setHelping(false), buttons: [{ label: "Close", onClick: () => setHelping(false) }] },
          h("p", null, "Scene Scripts lists your scene scripts. Render runs a script as Python on this PC (or sends it to your render server, when Settings say so), so it asks you to trust that exact text first."),
          h("p", null, "Recordings shows every render under the commit it came from, grouped by take: main first, then each take, with Compare with main, Use this take, View script and Try a variation. History lists the commits. Revert restores the ready snapshot of the VM."),
          h("p", null, "Instructions, in plain words. Each opens in a new tab:"),
          h(
            "ul",
            { className: "a98-list a98-docs" },
            ...DOCS.map((doc) =>
              h("li", { key: doc.file }, h("a", { href: docUrl(doc.file), target: "_blank", rel: "noopener noreferrer" }, doc.title)),
            ),
            h("li", { key: "fix" }, h(HelpLink, { to: "troubleshooting" }, "If something is wrong")),
          ),
          h("p", null, `This page is ${info && info.version ? `version ${info.version}` : "Artware98"}.`),
        )
      : null,
  )
}
