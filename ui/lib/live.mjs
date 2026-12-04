// The live view: pure poller logic (tested with `node --test`), the polling hook and LiveView.
import { React, h, useAppInfo } from "./h.mjs"
import { errorCode, useApi } from "./api.mjs"

// Wait `ms` (the one place besides the poller that uses a timer).
export const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

export const VNC_INTERVAL = 250
export const MAX_DELAY = 5000

// How long to wait before asking for the next frame. VNC asks every 250 ms and a screenshot source
// every `interval` ms. After errors the wait doubles each time up to 5000 ms; one success resets it.
export function nextFrameDelay(source, interval, result) {
  if (source === "absent") return ABSENT_DELAY
  const wanted = Number(interval)
  const base = source === "vnc" ? VNC_INTERVAL : Number.isFinite(wanted) ? Math.min(10000, Math.max(250, wanted)) : 1000
  if (!result || result.ok !== false) return base
  const failures = Math.max(1, Number(result.failures) || 1)
  return Math.min(MAX_DELAY, base * 2 ** failures)
}

export const emptyLive = { frame: null, reason: "", failures: 0, source: "screenshot", absent: false }
export const ABSENT_DELAY = 5000
export const ABSENT_TEXT = "Live view not available: renders go to the render server."

// The state after one answer: a new frame, "nothing changed" (204: keep the frame), or a failure
// (503 or a network error: keep the last frame and show the reason over it).
export function liveReducer(state, event) {
  switch (event.type) {
    case "frame":
      return {
        frame: { url: event.url, version: event.version, source: event.source },
        reason: "",
        failures: 0,
        source: event.source,
      }
    case "unchanged":
      return { ...state, reason: "", failures: 0, source: event.source || state.source }
    case "absent":
      // No local VM at all: not an error, so no failure count and no red text.
      return { ...emptyLive, absent: true, reason: event.reason || ABSENT_TEXT, source: "absent" }
    case "unavailable":
    case "error":
      return { ...state, reason: event.reason || "The live view is not available.", failures: state.failures + 1 }
    default:
      return state
  }
}

// The one-line reason out of a failed call (the backend sends {"error": "..."} with a 503).
export function liveReason(error) {
  try {
    const parsed = JSON.parse(error && error.body)
    if (parsed && typeof parsed.error === "string" && parsed.error) return parsed.error
  } catch {
    // not JSON
  }
  return (error && error.message) || "The live view is not available."
}

// The reason to show in the live box: none when the page already says it as a problem line.
export function shownReason(reason, known) {
  return reason && (known || []).includes(reason) ? "" : reason
}

export function liveAlt(state, size) {
  const source = state.frame ? state.frame.source : state.source
  const where = size ? `${size[0]} by ${size[1]} pixels` : "size not known yet"
  return `Windows 98 desktop, ${source} view, ${where}`
}

export const STATUS_INTERVAL = 2500
export const HIDDEN_DELAY = 15000

// True for a request the browser or Crew cancelled (a tab change, a newer request): not a failure.
export function isAbort(error) {
  if (!error) return false
  return error.name === "AbortError" || error.code === 20 || /\babort(ed)?\b|ERR_ABORTED/i.test(String(error.message || ""))
}

// The scheduling logic of usePolling, with no React and no real clock: `fn` runs, then the next run
// is booked `delay` ms later. Only one run is ever in flight (a visibility change while one runs
// does not start a second), nothing runs while the tab is hidden (it looks again every
// HIDDEN_DELAY ms, and at once when the tab shows), and `stop` cancels everything.
export function createPoller({ fn, delay, visible = () => true, setTimer = setTimeout, clearTimer = clearTimeout }) {
  let stopped = false
  let inFlight = false
  let timer = null
  const tick = async () => {
    if (stopped || inFlight) return
    inFlight = true
    let last
    let ran = false
    try {
      if (visible()) {
        ran = true
        try {
          last = await fn()
        } catch {
          last = { ok: false, failures: 1 }
        }
      }
    } finally {
      inFlight = false
    }
    if (stopped) return
    const wait = !ran ? HIDDEN_DELAY : typeof delay === "function" ? delay(last) : delay
    timer = setTimer(tick, wait)
  }
  return {
    start: () => tick(),
    // The tab became visible: look now instead of waiting out the slow hidden delay.
    wake: () => {
      if (stopped || inFlight) return
      clearTimer(timer)
      tick()
    },
    stop: () => {
      stopped = true
      clearTimer(timer)
    },
  }
}

// Call `fn` now and then again after `ms` (a number, or `(lastResult) => number`). It waits while
// the browser tab is hidden or Crew says the surface is not active, and stops on unmount.
export function usePolling(fn, ms, enabled = true) {
  const info = useAppInfo()
  const active = info.active !== false
  const latest = React.useRef(fn)
  const delay = React.useRef(ms)
  latest.current = fn
  delay.current = ms
  React.useEffect(() => {
    if (!enabled || !active) return undefined
    const visible = () => typeof document === "undefined" || document.visibilityState !== "hidden"
    const poller = createPoller({
      fn: () => latest.current(),
      delay: (last) => (typeof delay.current === "function" ? delay.current(last) : delay.current),
      visible,
    })
    const onVisible = () => {
      if (visible()) poller.wake()
    }
    if (typeof document !== "undefined") document.addEventListener("visibilitychange", onVisible)
    poller.start()
    return () => {
      poller.stop()
      if (typeof document !== "undefined") document.removeEventListener("visibilitychange", onVisible)
    }
  }, [enabled, active])
}

// The time in ms, refreshed every second while `active` and the browser tab is visible (for elapsed times).
export function useClock(active) {
  const [now, setNow] = React.useState(() => Date.now())
  React.useEffect(() => {
    if (!active) return undefined
    setNow(Date.now())
    const timer = setInterval(() => {
      if (typeof document === "undefined" || document.visibilityState !== "hidden") setNow(Date.now())
    }, 1000)
    return () => clearInterval(timer)
  }, [active])
  return now
}

export function LiveView({ interval = 1000, compact = false, known = [] }) {
  const api = useApi()
  const [state, dispatch] = React.useReducer(liveReducer, emptyLive)
  const [size, setSize] = React.useState(null)
  const version = React.useRef(0)
  const current = React.useRef(null)
  const failures = React.useRef(0)
  const lastSource = React.useRef(undefined)

  // One AbortController for the whole view: leaving the page cancels the frame in flight, and the
  // poll below reads that as an abort (no error, no failure count).
  const controller = React.useRef(null)
  React.useEffect(
    () => () => {
      if (controller.current) controller.current.abort()
      if (current.current) URL.revokeObjectURL(current.current)
      current.current = null
    },
    [],
  )

  const poll = React.useCallback(async () => {
    try {
      if (!controller.current && typeof AbortController !== "undefined") controller.current = new AbortController()
      const signal = controller.current ? controller.current.signal : undefined
      if (signal && signal.aborted) return { ok: true, source: lastSource.current }
      const response = await api.raw(`/live?since=${version.current}`, signal ? { signal } : undefined)
      const source = response.headers.get("X-Art98-Source") || "screenshot"
      lastSource.current = source
      failures.current = 0
      if (response.status === 204) {
        dispatch({ type: "unchanged", source })
        return { ok: true, source }
      }
      const number = Number(response.headers.get("X-Art98-Frame") || 0)
      const url = URL.createObjectURL(await response.blob())
      if (current.current) URL.revokeObjectURL(current.current)
      current.current = url
      version.current = number
      dispatch({ type: "frame", url, version: number, source })
      return { ok: true, source }
    } catch (error) {
      // A cancelled request is not a failure: keep the frame, the count and the pace as they are.
      if (isAbort(error)) return { ok: true, source: lastSource.current }
      if (error && error.status === 503 && errorCode(error) === "no_local_vm") {
        dispatch({ type: "absent", reason: ABSENT_TEXT })
        return { ok: true, source: "absent" }
      }
      failures.current += 1
      dispatch({ type: error && error.status === 503 ? "unavailable" : "error", reason: liveReason(error) })
      return { ok: false, failures: failures.current, source: undefined }
    }
  }, [api])

  const wait = React.useCallback(
    (last) => nextFrameDelay(last && last.source, interval, last),
    [interval],
  )
  usePolling(poll, wait, true)

  const alt = liveAlt(state, size)
  const reason = shownReason(state.reason, known)
  // The box takes the shape of the desktop (4:3 until the first frame says otherwise), so the image
  // fills it with no black bars.
  const style = { aspectRatio: size ? `${size[0]} / ${size[1]}` : "4 / 3" }
  return h(
    "div",
    { className: `a98-live${compact ? " a98-live-compact" : ""}`, style },
    state.frame
      ? h("img", {
          className: "a98-live-img",
          src: state.frame.url,
          alt,
          onLoad: (event) => setSize([event.target.naturalWidth, event.target.naturalHeight]),
        })
      : h(
          "div",
          { className: state.absent ? "a98-live-empty a98-live-absent" : "a98-live-empty", role: "status" },
          reason || "Waiting for the first frame",
        ),
    state.frame && reason ? h("div", { className: "a98-live-overlay", role: "status" }, reason) : null,
    state.frame ? h("span", { className: "a98-live-source" }, state.frame.source) : null,
  )
}
