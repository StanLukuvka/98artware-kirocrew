// The page's only way to the backend: Crew's scoped client, with this app's prefix on every path.
import { React, useAppApi } from "./h.mjs"

export const BASE = "/apps/art98/api"
export const BLOB_CAP = 64 * 1024 * 1024

// The sentence for a failed call: the backend's own `error` text when it sent JSON, else the message.
export function errorText(error) {
  if (!error) return "Something went wrong."
  const body = typeof error.body === "string" ? error.body : ""
  if (body) {
    try {
      const parsed = JSON.parse(body)
      if (parsed && typeof parsed.error === "string" && parsed.error) return parsed.error
    } catch {
      // not JSON: fall through to the message
    }
  }
  if (error.status === 403) return "Only you, in your own Crew session, can do this."
  return typeof error.message === "string" && error.message ? error.message : "Something went wrong."
}

// The `code` of a failed call (`owner_only`, `merge_conflict`, ...), or "".
export function errorCode(error) {
  try {
    const parsed = JSON.parse(error && error.body)
    return parsed && typeof parsed.code === "string" ? parsed.code : ""
  } catch {
    return ""
  }
}

// The sentence for a failed call with the area in front: "Scenes: ...", "Render: ...".
export function areaText(area, error) {
  return `${area}: ${errorText(error)}`
}

export function makeApi(client) {
  const url = (path) => `${BASE}${path}`
  return {
    get: (path) => client.get(url(path)),
    post: (path, body) => client.post(url(path), body === undefined ? {} : body),
    put: (path, body) => client.put(url(path), body === undefined ? {} : body),
    raw: (path, init) => client.raw(url(path), init),
    // Fetch a file through the scoped client and return an object URL for it (caller revokes).
    async blobUrl(path, cap = BLOB_CAP) {
      const response = await client.raw(url(path))
      const length = Number(response.headers.get("Content-Length") || 0)
      if (length > cap) throw new Error("That file is too large to play here.")
      const blob = await response.blob()
      if (blob.size > cap) throw new Error("That file is too large to play here.")
      return URL.createObjectURL(blob)
    },
  }
}

export function useApi() {
  const client = useAppApi()
  return React.useMemo(() => makeApi(client), [client])
}

// A path for a media file, with every part of the reference encoded.
export function mediaPath(ref) {
  const parts = String(ref).split("/").map(encodeURIComponent)
  if (parts[0] === "combined" || parts[0] === "requests") return `/media/${parts.join("/")}`
  return `/media/recordings/${parts.join("/")}`
}

// The URL a <video>, <img> or link uses for a media file (the browser sends the session cookie).
export const mediaHref = (ref) => `${BASE}${mediaPath(ref)}`
