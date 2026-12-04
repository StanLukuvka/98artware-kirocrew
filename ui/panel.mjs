// The side-panel tab: Live, Scenes and History in a narrow column beside a chat, with Revert.
import { React, h, useAppInfo } from "./lib/h.mjs"
import { areaText, useApi } from "./lib/api.mjs"
import { CONNECTED, ConnectionBanner, WAITING, classify, isDown } from "./lib/connection.mjs"
import { noLiveDesktop, noLiveText } from "./lib/format.mjs"
import { HELP_INDEX_URL } from "./lib/links.mjs"
import { LiveView, STATUS_INTERVAL, isAbort, usePolling } from "./lib/live.mjs"
import { PanelHistory, PanelScenes } from "./lib/panel_views.mjs"
import { RevertButton } from "./lib/sections.mjs"
import { StatusStrip } from "./lib/status.mjs"
import { Notice, Sunken, Tabs, Window } from "./lib/win98.mjs"

const CSS_HREF = "/apps/art98/ui/art98.css"
const TABS = [
  { id: "live", label: "Live" },
  { id: "scenes", label: "Scene Scripts" },
  { id: "history", label: "History" },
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

export default function Art98Panel() {
  const api = useApi()
  const info = useAppInfo()
  useStylesheet()
  const [status, setStatus] = React.useState(null)
  const [connection, setConnection] = React.useState(CONNECTED)
  const [message, setMessage] = React.useState(null)
  const [tab, setTab] = React.useState("live")

  usePolling(
    async () => {
      try {
        setStatus(await api.get("/status"))
        setConnection(CONNECTED)
        return { ok: true }
      } catch (error) {
        if (isAbort(error)) return { ok: true }
        const found = classify(error)
        setConnection(found)
        if (!isDown(found)) setMessage({ kind: "error", text: areaText("Status", error) })
        return { ok: false }
      }
    },
    STATUS_INTERVAL,
    true,
  )

  const session = info && info.session
  const label = session && session.sessionKey ? `chat ${String(session.sessionKey).split(":").pop()}` : "this chat"
  const interval = (status && status.settings && status.settings.live_interval_ms) || 1000
  const down = isDown(connection)
  const owner = status ? status.owner : undefined
  let body
  if (tab === "scenes") body = h(PanelScenes, { status, job: status && status.render, down, owner, onResult: setMessage })
  else if (tab === "history") body = h(PanelHistory, { down })
  else if (down) body = h("p", { className: "a98-hint" }, WAITING)
  else if (noLiveDesktop(status)) body = h(Sunken, { className: "a98-live-absent a98-live-empty", role: "status" }, noLiveText(status))
  else body = h(LiveView, { interval, compact: true, known: (status && status.problems) || [] })
  return h(
    Window,
    {
      title: `Artware98 - ${label}`,
      icon: "monitor",
      className: "a98-sidepanel",
      strip: h(StatusStrip, { status, connection, compact: true }),
    },
    h(ConnectionBanner, { connection }),
    h(
      "div",
      { className: "a98-toolbar" },
      h(RevertButton, { onResult: setMessage, status }),
      h("a", { className: "a98-help a98-toolbar-end", href: HELP_INDEX_URL, target: "_blank", rel: "noopener noreferrer" }, "Help"),
    ),
    message ? h(Notice, { kind: message.kind }, message.text) : null,
    h(Tabs, { tabs: TABS, value: tab, onChange: setTab, label: "Artware98 panel" }, body),
  )
}
