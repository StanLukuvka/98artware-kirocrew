// A unified diff as classified lines, and the component that draws them as text nodes.
import { h } from "./h.mjs"

export const DIFF_LINES = 400

// Classify each line of a unified diff: meta (file headers), hunk, add, remove, context, notice
// (a binary file). A `+++` or `---` line is a header only before the first hunk of a file, so an
// added line that starts with `++` is still an addition.
export function diffLines(text) {
  const lines = []
  let added = 0
  let removed = 0
  let inHunk = false
  for (const raw of String(text || "").split("\n")) {
    let kind
    if (raw.startsWith("diff --git ")) {
      inHunk = false
      kind = "meta"
    } else if (raw.startsWith("@@")) {
      inHunk = true
      kind = "hunk"
    } else if (raw.startsWith("Binary files ") || raw.startsWith("GIT binary patch")) {
      inHunk = false
      kind = "notice"
    } else if (raw.startsWith("\\")) {
      kind = "meta"
    } else if (inHunk) {
      kind = raw[0] === "+" ? "add" : raw[0] === "-" ? "remove" : "context"
    } else {
      kind = "meta"
    }
    if (kind === "add") added += 1
    if (kind === "remove") removed += 1
    lines.push({ kind, text: raw })
  }
  if (lines.length && lines[lines.length - 1].text === "") lines.pop()
  return { lines, added, removed }
}

const MARK = { add: "added", remove: "removed", hunk: "hunk", meta: "header", notice: "binary", context: "unchanged" }

// The diff as text nodes only (never HTML). Shows the first `limit` lines and says how many more
// there are, and says so when the backend cut the diff at 200 KB.
export function DiffView({ text, truncated, limit = DIFF_LINES, label = "Diff" }) {
  const parsed = diffLines(text)
  if (!parsed.lines.length) return h("p", { className: "a98-hint" }, "There are no changes in this diff.")
  const shown = parsed.lines.slice(0, limit)
  const hidden = parsed.lines.length - shown.length
  return h(
    "div",
    { className: "a98-diff-box" },
    h("div", { className: "a98-hint" }, `${parsed.added} added, ${parsed.removed} removed`),
    h(
      "div",
      { className: "a98-code a98-sunken a98-diff", tabIndex: 0, role: "region", "aria-label": label },
      ...shown.map((line, index) =>
        h("div", { key: index, className: `a98-diff-line a98-diff-${line.kind}`, title: MARK[line.kind] }, line.text || " "),
      ),
    ),
    hidden > 0 ? h("p", { className: "a98-hint" }, `${hidden} more line(s) are not shown.`) : null,
    truncated ? h("p", { className: "a98-hint" }, "This diff is longer than 200 KB and was cut there.") : null,
  )
}
