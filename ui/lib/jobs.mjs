// Long calls (revert, push) are jobs: the backend answers 202 at once and the page polls the job.
import { pause } from "./live.mjs"

export const jobTiming = { ms: 1000, limitMs: 10 * 60 * 1000 }

// Wait for a job to end and return its result (`{ok: true, ...}` or `{ok: false, error, code}`).
// A job the backend does not know any more (a restart) throws the call's own error.
export async function waitForJob(api, id, { sleep = pause } = {}) {
  const began = Date.now()
  for (;;) {
    const state = await api.get(`/jobs/${encodeURIComponent(id)}`)
    if (!state.running) return state.result || { ok: false, error: "The job ended without a result.", code: "internal" }
    if (Date.now() - began > jobTiming.limitMs) {
      return { ok: false, error: "The job is still running. Check again in a minute.", code: "busy" }
    }
    await sleep(jobTiming.ms)
  }
}

// The text of a failed job result, as `errorText` gives it for a failed call.
export const jobError = (result) => (result && typeof result.error === "string" && result.error ? result.error : "Something went wrong.")
