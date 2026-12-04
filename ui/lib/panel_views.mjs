// The side-panel tab's Scene Scripts and History: short lists that fit a narrow column, same look as the page.
import { React, h } from "./h.mjs"
import { areaText, useApi } from "./api.mjs"
import { WAITING } from "./connection.mjs"
import { agoLabel, renderButtonState } from "./format.mjs"
import { useLoad } from "./sections.mjs"
import { Btn, Notice } from "./win98.mjs"

const APPROVAL = { approved: "approved", changed: "changed since approval", none: "not approved" }

function useProject(api, down, refresh) {
  const projects = useLoad(() => api.get("/projects"), [refresh], !down)
  return { projects, pid: (projects.data && projects.data.default) || "" }
}

export function PanelScenes({ status, job, down, owner, onResult }) {
  const api = useApi()
  const [refresh, setRefresh] = React.useState(0)
  const { projects, pid } = useProject(api, down, refresh)
  const scenes = useLoad(() => (pid ? api.get(`/scenes?project=${pid}`) : Promise.resolve(null)), [pid, refresh], !down)
  if (down) return h("p", { className: "a98-hint" }, WAITING)
  const failure = projects.error || scenes.error
  if (failure) return h(Notice, { kind: "error" }, areaText("Scene Scripts", failure))
  if (!scenes.data) {
    return h("p", { className: "a98-hint" }, "Loading")
  }
  const render = async (body) => {
    try {
      await api.post("/render", { project: pid, ...body })
      onResult({ kind: "info", text: `Render of ${body.animation} started.` })
    } catch (error) {
      onResult({ kind: "error", text: areaText("Render", error) })
    }
  }
  return h(
    "div",
    null,
    h(
      "ul",
      { className: "a98-list a98-compact" },
      ...scenes.data.scenes.map((scene) => {
        const state = renderButtonState(status, scene, job)
        const many = scene.classes.length > 1
        return h(
          "li",
          { key: scene.name, className: "a98-compact-row" },
          h("b", { className: "a98-compact-name" }, scene.name),
          h("span", { className: "a98-hint" }, APPROVAL[scene.approval] || "not approved"),
          ...(scene.classes.length ? scene.classes : [""]).map((cls) =>
            h(
              Btn,
              {
                key: `render-${cls}`,
                disabled: owner === false || state.disabled || scene.classes.length === 0,
                title: state.title,
                onClick: () => render({ animation: scene.name, scene: many ? cls : undefined }),
              },
              many ? `${state.label} ${cls}` : state.label,
            ),
          ),
        )
      }),
    ),
    h(Btn, { onClick: () => setRefresh((n) => n + 1) }, "Refresh"),
  )
}

export function PanelHistory({ down }) {
  const api = useApi()
  const { projects, pid } = useProject(api, down, 0)
  const log = useLoad(() => (pid ? api.get(`/git/log?project=${pid}&limit=15`) : Promise.resolve(null)), [pid], !down)
  if (down) return h("p", { className: "a98-hint" }, WAITING)
  const failure = projects.error || log.error
  if (failure) return h(Notice, { kind: "error" }, areaText("History", failure))
  if (!log.data) return h("p", { className: "a98-hint" }, "Loading")
  return h(
    "ul",
    { className: "a98-list a98-compact" },
    ...log.data.commits.map((commit) =>
      h(
        "li",
        { key: commit.commit, className: "a98-compact-row" },
        h("b", null, commit.short),
        h("span", { className: "a98-compact-subject" }, commit.subject),
        h("span", { className: "a98-hint" }, agoLabel(commit.time)),
        commit.renders && commit.renders.length
          ? h("span", { className: "a98-branch" }, `${commit.renders.length} render${commit.renders.length === 1 ? "" : "s"}`)
          : null,
      ),
    ),
  )
}
