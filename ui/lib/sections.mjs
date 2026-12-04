// The page's tab bodies and shared pieces: data loading, confirm dialogs, Revert, and the tabs.
import { React, h } from "./h.mjs"
import { areaText, errorText, mediaHref, mediaPath, useApi } from "./api.mjs"
import { jobError, waitForJob } from "./jobs.mjs"
import { DiffView } from "./diff.mjs"
import { HelpLink } from "./helplink.mjs"
import {
  agoLabel,
  bytesLabel,
  checklist,
  groupByBranch,
  groupByCommit,
  noLiveDesktop,
  orderPair,
  pairRenders,
  recordingScene,
  renderButtonState,
  statLabel,
  takeGif,
  takeScenes,
  togglePick,
} from "./format.mjs"
import {
  Btn,
  Check,
  Dialog,
  Icon,
  Input,
  Notice,
} from "./win98.mjs"

// ---------------------------------------------------------------- loading

// Run `loader()` when `deps` change or `reload()` is called; keep the last data while it reloads.
// While `enabled` is false nothing is fetched and the last data stays.
export function useLoad(loader, deps, enabled = true) {
  const [state, setState] = React.useState({ data: null, error: null, loading: enabled })
  const [tick, setTick] = React.useState(0)
  React.useEffect(() => {
    if (!enabled) return undefined
    let stale = false
    setState((s) => ({ ...s, loading: true }))
    Promise.resolve()
      .then(loader)
      .then((data) => {
        if (!stale) setState({ data, error: null, loading: false })
      })
      .catch((error) => {
        if (!stale) setState((s) => ({ data: s.data, error, loading: false }))
      })
    return () => {
      stale = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick, enabled])
  return { ...state, reload: () => setTick((n) => n + 1) }
}

// ---------------------------------------------------------------- dialogs and Revert

export function Confirm({ title, children, confirmLabel, onConfirm, onCancel, busy }) {
  return h(
    Dialog,
    {
      title,
      onClose: onCancel,
      buttons: [
        { label: "Cancel", onClick: onCancel },
        { label: confirmLabel, primary: true, onClick: onConfirm, disabled: busy },
      ],
    },
    children,
  )
}

// The toolbar's Revert button: asks first, then restores the `ready` snapshot. The backend starts a
// job (a revert can take longer than Crew's 30 s limit on one call) and this polls it.
export function RevertButton({ onResult, status }) {
  const api = useApi()
  const [asking, setAsking] = React.useState(false)
  const [busy, setBusy] = React.useState(false)
  const go = async () => {
    setBusy(true)
    try {
      const started = await api.post("/revert")
      const result = await waitForJob(api, started.job)
      if (result.ok) onResult({ kind: "info", text: "The desktop is back to the ready snapshot." })
      else onResult({ kind: "error", text: `Revert: ${jobError(result)}` })
    } catch (error) {
      onResult({ kind: "error", text: areaText("Revert", error) })
    } finally {
      setBusy(false)
      setAsking(false)
    }
  }
  return h(
    React.Fragment,
    null,
    h(
      Btn,
      {
        onClick: () => setAsking(true),
        disabled: busy || noLiveDesktop(status),
        title: noLiveDesktop(status) ? "There is no local VM to revert: renders go to the render server" : "Restore the ready snapshot",
      },
      busy ? "Reverting" : "Revert",
    ),
    asking
      ? h(
          Confirm,
          {
            title: "Revert the desktop",
            confirmLabel: "Revert",
            busy,
            onCancel: () => setAsking(false),
            onConfirm: go,
          },
          h("p", null, "Revert restores the ready snapshot. Every open window in the guest is lost."),
        )
      : null,
  )
}

// ---------------------------------------------------------------- setup checklist

export function SetupList({ status, owner, onSaved, onResult }) {
  const api = useApi()
  const [draft, setDraft] = React.useState({})
  const items = checklist(status)
  const save = async (key, value) => {
    try {
      await api.put("/settings", { [key]: value })
      setDraft((d) => ({ ...d, [key]: undefined }))
      onResult({ kind: "info", text: `Saved ${key}.` })
      onSaved()
    } catch (error) {
      onResult({ kind: "error", text: areaText("Settings", error) })
    }
  }
  return h(
    "div",
    { className: "a98-wizard a98-sunken" },
    h("p", null, h("b", null, noLiveDesktop(status) ? "Renders go to a render server. There is no desktop to show." : "Set up art98 to see the desktop here.")),
    h(
      "ul",
      { className: "a98-list" },
      ...items.map((item) =>
        h(
          "li",
          { key: item.id },
          h(Icon, { name: item.ok ? "check" : item.required ? "cross" : "warn", title: item.ok ? "done" : item.notNeeded ? "not needed" : "to do" }),
          h("span", { className: item.notNeeded ? "a98-hint" : undefined }, `${item.order}. ${item.text}${item.required ? "" : " (optional)"}`),
          !item.ok && item.setting && owner !== false ? settingField(item.setting, draft, setDraft, save) : null,
        ),
      ),
    ),
  )
}

function settingField(key, draft, setDraft, save) {
  const value = draft[key] === undefined ? "" : draft[key]
  if (key === "allow_render") {
    return h(Btn, { onClick: () => save(key, true) }, "Allow rendering")
  }
  return h(
    "span",
    { className: "a98-actions" },
    h(Input, {
      value,
      type: key === "vm_token" ? "password" : "text",
      ariaLabel: key,
      onChange: (text) => setDraft((d) => ({ ...d, [key]: text })),
    }),
    h(Btn, { disabled: !value, onClick: () => save(key, value) }, `Save ${key}`),
  )
}

// ---------------------------------------------------------------- media pieces

// A small picture of a GIF, fetched through the scoped client so no cookie is needed.
export function Thumb({ gif }) {
  const api = useApi()
  const [url, setUrl] = React.useState(null)
  React.useEffect(() => {
    let live = true
    let made = null
    api
      .blobUrl(mediaPath(gif), 8 * 1024 * 1024)
      .then((value) => {
        made = value
        if (live) setUrl(value)
        else URL.revokeObjectURL(value)
      })
      .catch(() => {})
    return () => {
      live = false
      if (made) URL.revokeObjectURL(made)
    }
  }, [api, gif])
  if (!url) return h("span", { className: "a98-hint" }, "no preview")
  return h("img", { className: "a98-thumb", src: url, alt: `Preview of ${gif.split("/").pop()}` })
}

// Plays a recording with <video controls>; if the browser cannot load it directly, fetches it
// through the scoped client into a blob (at most 64 MB) and plays that. The box around the media takes
// the media's own aspect ratio (4:3 until it is known), so there are no black bars at the sides.
export function Player({ recording }) {
  const api = useApi()
  const [blob, setBlob] = React.useState(null)
  const [failed, setFailed] = React.useState("")
  const [ratio, setRatio] = React.useState("4 / 3")
  React.useEffect(() => {
    setBlob(null)
    setFailed("")
    setRatio("4 / 3")
  }, [recording])
  React.useEffect(
    () => () => {
      if (blob) URL.revokeObjectURL(blob)
    },
    [blob],
  )
  const fallback = async () => {
    if (blob) return
    try {
      setBlob(await api.blobUrl(mediaPath(recording)))
    } catch (error) {
      setFailed(errorText(error))
    }
  }
  const sized = (width, height) => {
    if (width > 0 && height > 0) setRatio(`${width} / ${height}`)
  }
  const name = recording.split("/").pop()
  const isGif = name.endsWith(".gif")
  return h(
    "div",
    { className: "a98-player" },
    h(
      "div",
      { className: "a98-video-box a98-sunken", style: { aspectRatio: ratio } },
      isGif
        ? h("img", {
            className: "a98-video",
            src: blob || mediaHref(recording),
            alt: name,
            onError: fallback,
            onLoad: (event) => sized(event.target.naturalWidth, event.target.naturalHeight),
          })
        : h("video", {
            className: "a98-video",
            controls: true,
            src: blob || mediaHref(recording),
            onError: fallback,
            onLoadedMetadata: (event) => sized(event.target.videoWidth, event.target.videoHeight),
            "aria-label": `Recording ${name}`,
          }),
    ),
    failed ? h(Notice, { kind: "error" }, failed) : null,
  )
}

// The "Now playing" group box: the file name as the legend, the player, and a caption with the scene,
// the commit, the time, the size and the Download link. `info` has what the caller knows; every part
// is optional. `onClose` adds a Close button. Every place that plays a recording uses this.
export function PlayerSection({ recording, info, onClose }) {
  const name = recording.split("/").pop()
  const meta = info || {}
  const commit = [meta.short, meta.subject].filter(Boolean).join(" ")
  const parts = [
    meta.scene ? `Scene ${meta.scene}` : "",
    commit ? `Commit ${commit}` : "",
    meta.time ? agoLabel(meta.time) : "",
    meta.bytes != null ? bytesLabel(meta.bytes) : "",
  ].filter(Boolean)
  return h(
    "fieldset",
    { className: "a98-group a98-now-playing" },
    h("legend", null, `Now playing: ${name}`),
    h(Player, { recording }),
    h(
      "p",
      { className: "a98-media-note" },
      parts.length ? h("span", { className: "a98-note-text" }, parts.join(", ")) : null,
      h("a", { href: mediaHref(recording), download: name }, `Download ${name}`),
      onClose ? h(Btn, { onClick: onClose, title: "Close the player" }, "Close") : null,
    ),
  )
}

// ---------------------------------------------------------------- Scene Scripts

export function ScenesTab({ project, scenes, status, job, owner, onRender, onView, onRecordings }) {
  if (!project || !scenes) return h("p", null, "Loading")
  const kept = status && status.repo && status.repo.path
  return h(
    "div",
    null,
    kept ? h("p", { className: "a98-hint" }, `Scenes are kept in ${kept}`) : null,
    job && job.running ? h(Notice, { kind: "info" }, `A render is running (position ${job.position || 1}).`) : null,
    h(
      "table",
      { className: "a98-table" },
      h(
        "thead",
        null,
        h("tr", null, ...["Scene", "Classes", "Sections", "Committed", "Approval", "Actions"].map((c) => h("th", { key: c }, c))),
      ),
      h(
        "tbody",
        null,
        ...scenes.scenes.map((scene) => h(SceneRow, { key: scene.name, scene, status, job, onRender, onView, onRecordings })),
      ),
    ),
    owner === false ? h("p", { className: "a98-hint" }, "Render and revert are only for your own Crew session.") : null,
  )
}

const APPROVAL = { approved: "approved", changed: "changed since approval", none: "not approved" }

function SceneRow({ scene, status, job, onRender, onView, onRecordings }) {
  const state = renderButtonState(status, scene, job)
  const many = scene.classes.length > 1
  const buttons = scene.classes.map((cls) =>
    h(
      Btn,
      {
        key: `render-${cls}`,
        disabled: state.disabled,
        title: state.title,
        onClick: () => onRender({ animation: scene.name, scene: many ? cls : undefined }),
      },
      many ? `${state.label} ${cls}` : state.label,
    ),
  )
  const sections = scene.classes.flatMap((cls) =>
    (scene.captures || []).includes(cls)
      ? scene.sections.map((section) =>
          h(
            Btn,
            {
              key: `section-${cls}-${section}`,
              disabled: state.disabled,
              title: `Render only the section ${section}`,
              onClick: () => onRender({ animation: scene.name, scene: many ? cls : undefined, section }),
            },
            many ? `Section ${section} (${cls})` : `Section ${section}`,
          ),
        )
      : [],
  )
  return h(
    "tr",
    null,
    h("td", null, scene.name),
    h("td", null, scene.classes.length ? scene.classes.join(", ") : "helper module"),
    h("td", null, scene.sections.join(", ") || "none"),
    h("td", null, scene.committed ? "committed" : "not committed"),
    h("td", null, APPROVAL[scene.approval] || "not approved"),
    h(
      "td",
      null,
      h("div", { className: "a98-actions" }, h(Btn, { onClick: () => onView(scene.name) }, "View source"),
        onRecordings ? h(Btn, { onClick: () => onRecordings(scene.name), title: `Show the recordings of ${scene.name}` }, "Recordings") : null,
        ...buttons, ...sections),
    ),
  )
}

// The files of one scene source answer: the approval line and each file in a code box.
function SourceFiles({ data }) {
  return h(
    "div",
    null,
    h("p", { className: "a98-hint" }, `Approval: ${APPROVAL[data.approval] || "not approved"}. Digest ${data.digest.slice(0, 12)} covers ${data.files.length} file(s).`),
    ...data.files.map((file) =>
      h(
        "div",
        { key: file.path },
        h("b", null, file.path),
        h("div", { className: "a98-code a98-sunken", tabIndex: 0, role: "region", "aria-label": `Source of ${file.path}` }, file.source),
      ),
    ),
  )
}

export function SourceDialog({ name, project, onClose }) {
  const api = useApi()
  const loaded = useLoad(() => api.get(`/scenes/${encodeURIComponent(name)}?project=${project}`), [name, project])
  return h(
    Dialog,
    { title: `Source of ${name}`, onClose, buttons: [{ label: "Close", onClick: onClose }] },
    loaded.error ? h(Notice, { kind: "error" }, errorText(loaded.error)) : null,
    loaded.data ? h(SourceFiles, { data: loaded.data }) : loaded.loading ? h("p", null, "Loading") : null,
  )
}

// The "Script" view of a recording: the scene's source as of the recording's commit, read through git
// (the `ref` parameter), so the working tree is never touched.
function ScriptSection({ project, scene, commit, short, onClose }) {
  const api = useApi()
  const loaded = useLoad(() => api.get(`/scenes/${encodeURIComponent(scene)}?project=${project}&ref=${encodeURIComponent(commit)}`), [project, scene, commit])
  return h(
    "fieldset",
    { className: "a98-group a98-script" },
    h("legend", null, `Script: ${scene} at ${short}`),
    loaded.error ? h(Notice, { kind: "error" }, errorText(loaded.error)) : null,
    loaded.data ? h(SourceFiles, { data: loaded.data }) : loaded.loading ? h("p", null, "Loading") : null,
    h("p", { className: "a98-media-note" }, h(Btn, { onClick: onClose, title: "Close the script" }, "Close")),
  )
}

// ---------------------------------------------------------------- Recordings

export function RecordingsTab({ files, commits, takes, base, project, owner, busy, chosen, onChoose, scene, onClearScene, onApprove, onUse, onDiscard, onVariation }) {
  const api = useApi()
  const [comparing, setComparing] = React.useState("")
  const [script, setScript] = React.useState(null)
  const list = (takes && takes.takes) || []
  const main = base || (takes && takes.base) || "main"
  const take = comparing ? list.find((t) => t.branch === comparing) : null
  const diff = useLoad(
    () => api.get(`/git/diff?project=${project}&a=${encodeURIComponent(main)}&b=${encodeURIComponent(comparing)}&from_fork=1`),
    [project, comparing, main, take ? take.head : ""],
    Boolean(take),
  )
  if (!files) return h("p", null, "Loading")
  if (!files.length && !list.length) {
    return h(
      "div",
      null,
      h("p", null, "No recordings yet. A render files its video and GIF under its commit. ", h(HelpLink, { to: "recordings" }, "How recordings work")),
      h(
        "p",
        { className: "a98-hint" },
        "A take is an alternative version of your scenes. Ask the director for a second take of a scene, or let the Studio bot write some; each take gets its own group here. ",
        h(HelpLink, { to: "takes" }, "How takes work"),
        " ",
        h(HelpLink, { to: "studio" }, "The Studio bot"),
      ),
    )
  }
  const known = new Map((commits || []).map((c) => [c.commit.slice(0, 12), c]))
  const playing = chosen ? chosen.replace(/\.(mp4|gif)$/, "") : ""
  const file = chosen ? files.find((f) => f.name === chosen) : null
  const owned = chosen ? known.get(chosen.split("/")[0]) : null
  const info = chosen
    ? {
        scene: recordingScene(file),
        short: owned ? owned.short || owned.commit.slice(0, 7) : chosen.split("/")[0],
        subject: owned ? owned.subject : "",
        time: owned ? owned.time : file ? file.modified : "",
        bytes: file ? file.bytes : null,
      }
    : null
  const blocked = owner === false
  const groups = groupByBranch(files, commits, list, main, scene)
  const choose = (name) => {
    setComparing("")
    onChoose(name)
  }
  const show = (row, group) => {
    const media = row.video || row.gif
    setScript({ scene: recordingScene(media), commit: group.commit ? group.commit.commit : group.key, short: group.key.slice(0, 7) })
    choose(media.name)
  }
  return h(
    "div",
    { className: "a98-recordings" },
    scene
      ? h(
          Notice,
          { kind: "info" },
          `Showing the recordings of ${scene}. `,
          h("button", { type: "button", className: "a98-link", onClick: onClearScene }, "Show all recordings"),
        )
      : null,
    takes && takes.note ? h(Notice, { kind: "warn" }, takes.note) : null,
    blocked && list.length ? h("p", { className: "a98-hint" }, "Approve, Use this take and Discard take are only for your own Crew session.") : null,
    chosen ? h(PlayerSection, { recording: chosen, info, onClose: () => onChoose("") }) : null,
    chosen && script ? h(ScriptSection, { project, scene: script.scene, commit: script.commit, short: script.short, onClose: () => setScript(null) }) : null,
    take
      ? h(
          "fieldset",
          { className: "a98-group a98-compare-group" },
          h("legend", null, `Compare ${main} with take ${take.take || take.branch}`),
          h(
            "div",
            { className: "a98-compare" },
            h(
              "div",
              { className: "a98-compare-side" },
              h("b", null, `Diff of take ${take.take || take.branch}`),
              diff.error ? h(Notice, { kind: "error" }, errorText(diff.error)) : null,
              diff.data ? h(DiffView, { text: diff.data.diff, truncated: diff.data.truncated, label: `Diff of take ${take.take || take.branch}` }) : h("p", null, "Loading"),
            ),
            h("div", { className: "a98-compare-side" }, h("b", null, "Its newest GIF"), h(Gif, { gif: takeGif(take), info: { short: take.head.slice(0, 7), subject: take.subject } })),
          ),
          h("p", { className: "a98-media-note" }, h(Btn, { onClick: () => setComparing(""), title: "Close the comparison" }, "Close")),
        )
      : null,
    h(
      "fieldset",
      { className: "a98-group" },
      h("legend", null, "Recordings"),
      ...groups.map((group) => {
        const row = group.take
        const scenes = row ? takeScenes(row) : []
        return h(
          "div",
          { key: group.branch || "other", className: "a98-branch-group" },
          h(
            "div",
            { className: "a98-branch-head" },
            h("b", null, group.take ? `Take ${group.take.take || group.branch}` : group.branch || "Other commits"),
            row ? h("span", { className: "a98-hint" }, `${row.ahead} ahead${row.behind ? `, ${row.behind} behind ${main}` : ""}, ${statLabel(row.files)}`) : null,
            row
              ? h(
                  "span",
                  { className: "a98-actions" },
                  h(Btn, { onClick: () => setComparing(row.branch), title: `Show what take ${row.take || row.branch} changed against ${main}, next to its GIF` }, `Compare with ${main}`),
                  h(
                    Btn,
                    {
                      onClick: () => onApprove(row),
                      disabled: blocked || busy || !scenes.length,
                      title: scenes.length
                        ? `Approve ${scenes.join(", ")} as they are in take ${row.take || row.branch}, so a render of them is allowed`
                        : "This take changes no scene",
                    },
                    "Approve",
                  ),
                  h(
                    Btn,
                    {
                      onClick: () => onUse(row),
                      disabled: blocked || busy || !row.ahead,
                      title: row.ahead ? `Bring take ${row.take || row.branch} into ${main}` : `This take has no saves beyond ${main}`,
                    },
                    "Use this take",
                  ),
                  h(
                    Btn,
                    {
                      onClick: () => onDiscard(row),
                      disabled: blocked || busy,
                      title: `Throw take ${row.take || row.branch} away`,
                    },
                    "Discard take",
                  ),
                )
              : null,
          ),
          group.commits.length ? null : h("p", { className: "a98-hint" }, row ? "No recordings of this take yet." : `No recordings on ${main} yet.`),
          ...group.commits.map((entry) => {
            const commit = entry.commit
            return h(
              "div",
              { key: entry.key, className: "a98-commit" },
              h(
                "div",
                { className: "a98-commit-head" },
                entry.key.slice(0, 7),
                commit ? h("span", null, commit.subject) : null,
                commit ? h("span", { className: "a98-hint" }, agoLabel(commit.time)) : null,
              ),
              h(
                "ul",
                { className: "a98-list" },
                ...pairRenders(entry.rows).map((render) => {
                  const selected = render.stem === playing
                  const media = render.video || render.gif
                  const sceneFile = recordingScene(media)
                  const short = entry.key.slice(0, 7)
                  return h(
                    "li",
                    {
                      key: render.stem,
                      className: selected ? "a98-render-row a98-row-selected" : "a98-render-row",
                      "aria-current": selected ? "true" : undefined,
                    },
                    h("span", { className: "a98-render-name" }, render.stem.split("/").pop()),
                    render.clip ? h("span", { className: "a98-branch" }, "clip") : null,
                    render.video ? h(Btn, { onClick: () => choose(render.video.name), title: `Play ${render.video.name}` }, "Play") : null,
                    render.gif ? h(Btn, { onClick: () => choose(render.gif.name), title: `Show ${render.gif.name}` }, "GIF") : null,
                    h(
                      Btn,
                      {
                        onClick: () => show(render, entry),
                        disabled: !sceneFile,
                        title: sceneFile ? `Show ${sceneFile} as it was at ${short}` : "This recording does not say which script made it",
                      },
                      "View script",
                    ),
                    h(
                      Btn,
                      {
                        onClick: () => onVariation(short, sceneFile),
                        disabled: !onVariation,
                        title: onVariation ? `Ask the Scene director for a new take from ${short}` : "Chat is not available here",
                      },
                      "Try a variation",
                    ),
                    h("span", { className: "a98-row-meta" }, `${bytesLabel(media.bytes)}, ${agoLabel(media.modified)}`),
                  )
                }),
              ),
            )
          }),
        )
      }),
    ),
  )
}

// ---------------------------------------------------------------- History

export function HistoryTab({ log, project, status, owner, onRevert, onPush, onWatch }) {
  const [picked, setPicked] = React.useState([])
  const [pair, setPair] = React.useState(null)
  if (!log) {
    return h("p", null, "There is no history yet. ", h(HelpLink, { to: "scenes" }, "How scenes are kept"))
  }
  const rows = log.commits.flatMap((commit) => commit.renders || [])
  const groups = groupByCommit(rows, log.commits).filter((group) => group.commit)
  return h(
    "div",
    null,
    h(
      "div",
      { className: "a98-actions" },
      log.remote ? h(Btn, { onClick: onPush, title: "Push the main version to your git remote (Settings, Sync with a git remote)" }, "Push") : null,
      h(
        Btn,
        {
          onClick: () => {
            const [older, newer] = orderPair(picked, log.commits)
            if (older && newer) setPair({ older, newer })
          },
          disabled: picked.length !== 2,
          title: "Tick two commits, then compare their diff and their GIFs",
        },
        "Compare",
      ),
    ),
    owner === false ? h("p", { className: "a98-hint" }, "Revert and push are only for your own Crew session.") : null,
    pair ? h(ComparePanel, { project, older: pair.older, newer: pair.newer, commits: log.commits, onClose: () => setPair(null) }) : null,
    ...groups.map((commit) =>
      h(
        "div",
        { key: commit.commit, className: "a98-commit" },
        h(
          "div",
          { className: "a98-commit-head" },
          h(Check, {
            id: `a98-pick-${commit.short}`,
            label: `Pick ${commit.short}`,
            checked: picked.includes(commit.commit),
            onChange: () => setPicked((now) => togglePick(now, commit.commit)),
          }),
          h("span", null, commit.short),
          h("span", null, commit.subject),
          ...commit.branches.map((b) => h("span", { key: b, className: "a98-branch" }, b)),
          h("span", { className: "a98-hint" }, `${agoLabel(commit.time)}, ${commit.files} file(s)`),
          h(Btn, { onClick: () => onRevert(commit) }, "Revert this commit"),
        ),
        h(
          "ul",
          { className: "a98-list" },
          ...commit.renders.map((row) =>
            h(
              "li",
              { key: `${row.t}-${row.scene_file}-${row.section || ""}`, className: "a98-render-row" },
              h("span", null, agoLabel(row.t)),
              h("span", null, [row.scene_file, row.scene, row.section].filter(Boolean).join(" / ")),
              row.ok
                ? h("span", null, "ok")
                : h("span", null, `failed: ${row.message || row.code || "no message"}`),
              row.recording ? h(Btn, { onClick: () => onWatch(row.recording) }, "Watch") : null,
              row.gif ? h(Thumb, { gif: row.gif }) : null,
            ),
          ),
        ),
      ),
    ),
  )
}

// ---------------------------------------------------------------- Compare

// A GIF at its own size (a <img> from the direct URL, with the blob fallback of Player).
function Gif({ gif, info }) {
  return gif ? h(PlayerSection, { recording: gif, info }) : h("p", { className: "a98-hint" }, "No render of this version yet.")
}

// The newest GIF of a commit's renders, or "".
const commitGif = (commit) => {
  const row = ((commit && commit.renders) || []).find((r) => r.ok && r.gif)
  return row ? row.gif : ""
}

// Two commits: their diff beside the GIF of each. It sits in the History tab, under the Compare
// button, so the ticked commits stay ticked and nothing covers the page.
export function ComparePanel({ project, older, newer, commits, onClose }) {
  const api = useApi()
  const loaded = useLoad(() => api.get(`/git/diff?project=${project}&a=${older}&b=${newer}`), [project, older, newer])
  const find = (hash) => (commits || []).find((c) => c.commit === hash)
  const side = (hash, label) => {
    const commit = find(hash)
    return h(
      "div",
      { className: "a98-compare-side", key: label },
      h("b", null, `${label}: ${commit ? `${commit.short} ${commit.subject}` : hash.slice(0, 7)}`),
      h(Gif, { gif: commitGif(commit), info: commit ? { short: commit.short, subject: commit.subject, time: commit.time } : null }),
    )
  }
  return h(
    "fieldset",
    { className: "a98-group a98-compare-group" },
    h("legend", null, "Compare two commits"),
    loaded.error ? h(Notice, { kind: "error" }, errorText(loaded.error)) : null,
    h(
      "div",
      { className: "a98-compare" },
      h(
        "div",
        { className: "a98-compare-side" },
        loaded.data ? h(DiffView, { text: loaded.data.diff, truncated: loaded.data.truncated, label: "Diff of the two commits" }) : loaded.error ? null : h("p", null, "Loading"),
      ),
      h("div", { className: "a98-compare-side" }, side(older, "Older"), side(newer, "Newer")),
    ),
    h("p", { className: "a98-media-note" }, h(Btn, { onClick: onClose, title: "Close the comparison" }, "Close")),
  )
}
