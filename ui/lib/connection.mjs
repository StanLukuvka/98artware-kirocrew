// What the page says when the backend itself cannot be reached: one banner with the cause and what to do.
import { h } from "./h.mjs"
import { errorCode, errorText } from "./api.mjs"
import { Notice } from "./win98.mjs"

export const CONNECTED = { state: "ok" }

const BANNERS = {
  no_route: {
    title: "Artware98's backend does not know this address.",
    todo: "This is a fault in the app, not in your settings. Update the app in Crew (kirocrew app update art98), then reload this page. Report it if it stays.",
  },
  unauthorized: {
    title: "The backend refused this request.",
    todo: "Reload the page. If it stays, disable and enable Artware98 in Crew's Library so Crew and the backend share a key again.",
  },
  unreachable: {
    title: "Artware98's backend is not answering.",
    todo: "Crew may still be starting it. Reload in a few seconds. If it stays, disable and enable Artware98 in Crew's Library.",
  },
  disabled: {
    title: "Artware98 is not running.",
    todo: "Enable it in Crew's Library, and approve any permission it waits for on the app's detail page.",
  },
}

// Sort a failed call into a connection state, or `other` when the backend answered about a thing
// (a missing scene, a busy VM): that is an error of its area, not of the connection.
export function classify(error) {
  const status = error && error.status
  const code = errorCode(error)
  let state = "other"
  if (code === "no_route") state = "no_route"
  else if (code === "unauthorized" || (status === 401 && !code)) state = "unauthorized"
  else if (code === "app_not_enabled" || code === "app_startup_approval_required") state = "disabled"
  else if (!code && (status === 502 || status === 504 || status === 503)) state = "unreachable"
  else if (!status) state = "unreachable"
  return { state, detail: errorText(error) }
}

export const isDown = (connection) => Boolean(connection) && connection.state !== "ok" && connection.state !== "other"

export function bannerText(connection) {
  const banner = BANNERS[connection && connection.state]
  return banner ? { ...banner, detail: connection.detail || "" } : null
}

// One banner for the page and the panel. It draws nothing while the backend answers.
export function ConnectionBanner({ connection }) {
  const banner = bannerText(connection)
  if (!banner) return null
  return h(
    Notice,
    { kind: "error" },
    h("b", null, banner.title),
    " ",
    banner.todo,
    banner.detail ? h("span", { className: "a98-hint a98-banner-detail" }, ` (${banner.detail})`) : null,
  )
}

// The grey line the lists and the live view show instead of repeating the error.
export const WAITING = "Waiting for the backend."
