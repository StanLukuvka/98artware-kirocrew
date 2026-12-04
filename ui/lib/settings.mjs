// The Settings tab: every setting of the app in groups, a Check button per group that answers in one
// plain sentence, and the restart note. A secret is write-only: the page never gets it.
import { React, h } from "./h.mjs"
import { areaText, useApi } from "./api.mjs"
import { HelpLink } from "./helplink.mjs"
import { APP_REPO_URL, ART98_REPO_URL, GROUP_HELP } from "./links.mjs"
import { Btn, Check, Field, Icon, Input, Notice, Select, TextArea } from "./win98.mjs"

const APPLY_NOTES = {
  page: "Applies when the page is reloaded.",
  restart: "Switching to another checkout needs a restart.",
}

const OPTION_LABELS = { render_target: { local: "local VM", server: "render server" } }

// The width class of a field's control, by kind: a path or URL about 52 characters, host:port 22, a
// number 9, a select as wide as its longest option, headers the full width of the group by 3 rows, no soft wrap.
export function widthClass(field) {
  if (field.kind === "bool") return ""
  if (field.kind === "enum") return "a98-w-select"
  if (field.kind === "int") return "a98-w-num"
  if (field.kind === "hostport") return "a98-w-host"
  if (field.kind === "headers") return "a98-w-text"
  return "a98-w-path"
}

// The plain name, then the key in small grey text so the owner can match it to `kirocrew app config`.
export function FieldName({ field }) {
  return h(React.Fragment, null, field.label || field.key, " ", h("span", { className: "a98-key" }, field.key))
}

// Which checks belong to which group of settings.
export const GROUP_CHECKS = { art98: ["checkout", "vm"], render: ["render_server"], requests: ["requests"] }

// The icon for a check: done, failed or not needed.
const markFor = (ok) => (ok === true ? "check" : ok === false ? "cross" : "warn")

// Lower-case a leading capital that starts an ordinary word ("The" -> "the"; "VM" and "art98" stay).
const lowerFirst = (text) => (/^[A-Z][a-z]/.test(text) ? text[0].toLowerCase() + text.slice(1) : text)

// A group's answer in one plain sentence: each check's sentence (the backend sends one per check),
// joined with semicolons. The group fails if one check fails, works if one works, else is not needed.
export function groupAnswer(rows) {
  const list = (rows || []).filter(Boolean)
  if (!list.length) return null
  const parts = list.map((row) => String(row.message || "").trim().replace(/\.$/, "")).filter(Boolean)
  const message = parts.length ? `${[parts[0], ...parts.slice(1).map(lowerFirst)].join("; ")}.` : ""
  const ok = list.some((row) => row.ok === false) ? false : list.some((row) => row.ok === true) ? true : null
  return { ok, message }
}

export function RestartNotice({ keys, owner, onResult }) {
  const api = useApi()
  const [sent, setSent] = React.useState(false)
  if (!keys || !keys.length) return null
  const go = async () => {
    try {
      await api.post("/restart")
      setSent(true)
      onResult({ kind: "info", text: "The backend is restarting. This page reconnects by itself in a few seconds." })
    } catch (error) {
      onResult({ kind: "error", text: areaText("Restart", error) })
    }
  }
  return h(
    "div",
    { className: "a98-restart" },
    h(
      Notice,
      { kind: "warn" },
      `Restart needed: ${keys.join(", ")} now names another checkout than the one this backend loaded. Restart the backend, and start a new chat so its tools restart too.`,
    ),
    owner === false || sent ? null : h(Btn, { onClick: go }, "Restart the backend"),
  )
}

function control(field, current, draft, readOnly, change) {
  const id = `a98-set-${field.key}`
  if (field.kind === "bool") {
    return h(Check, { id, label: h(FieldName, { field }), checked: Boolean(current), disabled: readOnly, onChange: (v) => change(field.key, v) })
  }
  if (field.kind === "enum") {
    const labels = OPTION_LABELS[field.key] || {}
    const options = field.choices.map((value) => ({ value, label: labels[value] || value }))
    return h(Select, { id, className: widthClass(field), label: field.label || field.key, value: current, options, disabled: readOnly, onChange: (v) => change(field.key, v) })
  }
  if (field.kind === "int") {
    return h(Input, {
      id,
      className: widthClass(field),
      type: "number",
      min: field.lo,
      max: field.hi,
      value: current,
      disabled: readOnly,
      onChange: (v) => change(field.key, v === "" ? "" : Number(v)),
    })
  }
  if (field.secret) {
    const set = current && current.set
    const names = current && current.names && current.names.length ? `: ${current.names.join(", ")}` : ""
    const cleared = draft[field.key] === null
    const placeholder = cleared ? "will be cleared when you save" : set ? `set${names} (type to replace)` : "not set"
    const props = {
      id,
      className: widthClass(field),
      value: typeof draft[field.key] === "string" ? draft[field.key] : "",
      placeholder,
      disabled: readOnly,
      onChange: (v) => change(field.key, v),
    }
    const box = field.kind === "headers" ? h(TextArea, { ...props, rows: 3, wrap: "off" }) : h(Input, { ...props, type: "password" })
    return h(
      "span",
      { className: field.kind === "headers" ? "a98-secret a98-secret-wide" : "a98-secret" },
      box,
      set && !readOnly && !cleared ? h(Btn, { onClick: () => change(field.key, null) }, `Clear ${field.key}`) : null,
    )
  }
  return h(Input, { id, className: widthClass(field), value: current, disabled: readOnly, onChange: (v) => change(field.key, v) })
}

// One line per group: the icon and the one sentence; with more than one check, the answer of each
// sits in a collapsed "Details" line and in the tooltip.
function CheckAnswer({ rows }) {
  const answer = groupAnswer(rows)
  if (!answer) return null
  const each = rows.map((row) => `${row.label}: ${row.message}`)
  return h(
    "div",
    { className: "a98-check-row", title: each.join("\n") },
    h(Icon, { name: markFor(answer.ok), title: answer.ok === true ? "works" : answer.ok === false ? "does not work" : "not needed" }),
    h("span", null, answer.message),
    rows.length > 1
      ? h("details", { className: "a98-fold" }, h("summary", null, "Details"), h("ul", { className: "a98-list" }, ...each.map((line, i) => h("li", { key: rows[i].id }, line))))
      : null,
  )
}

// One quiet grey line at the foot of the tab: the version and the two repositories.
export function AboutLine({ version }) {
  const link = (href, text) => h("a", { href, target: "_blank", rel: "noopener noreferrer" }, text)
  return h(
    "p",
    { className: "a98-about" },
    version ? `Artware98 ${version}. ` : "Artware98. ",
    link(APP_REPO_URL, "Artware98 on GitHub"),
    " \u00b7 ",
    link(ART98_REPO_URL, "art98 library"),
  )
}

export function SettingsTab({ settings, prompts, owner, version, onSaved, onResult }) {
  const api = useApi()
  const [draft, setDraft] = React.useState({})
  const [text, setText] = React.useState(null)
  const [results, setResults] = React.useState({})
  const [checking, setChecking] = React.useState("")
  const [saveError, setSaveError] = React.useState("")
  React.useEffect(() => {
    if (prompts && text === null) setText(prompts.text)
  }, [prompts, text])
  if (!settings) return h("p", null, "Loading")
  const readOnly = owner === false
  const value = (field) => (draft[field.key] === undefined ? settings.values[field.key] : draft[field.key])
  const change = (key, v) => setDraft((d) => ({ ...d, [key]: v }))
  const dirty = Object.keys(draft).length > 0 || (prompts && text !== null && text !== prompts.text)

  // Save the edits. Returns true when there was nothing to save or the save worked; a refusal
  // shows the server's reason next to the Save button.
  const save = async () => {
    const changes = {}
    for (const [key, v] of Object.entries(draft)) {
      if (v === undefined) continue
      if (v === "" && settings.schema.find((f) => f.key === key && f.secret)) continue // empty keeps a secret
      changes[key] = v
    }
    try {
      if (Object.keys(changes).length) await api.put("/settings", changes)
      if (prompts && text !== null && text !== prompts.text) await api.put("/prompts", { text })
      setDraft({})
      setSaveError("")
      onResult({ kind: "info", text: "Saved." })
      onSaved()
      return true
    } catch (error) {
      const reason = areaText("Not saved", error)
      setSaveError(reason)
      onResult({ kind: "error", text: areaText("Settings", error) })
      return false
    }
  }

  const check = async (group) => {
    setChecking(group)
    try {
      if (dirty && !(await save())) return // checks use the saved settings: save the edits first
      for (const id of GROUP_CHECKS[group] || []) {
        const answer = await api.post("/settings/check", { only: id })
        const row = answer.checks[0]
        setResults((r) => ({ ...r, [row.id]: row }))
      }
    } catch (error) {
      onResult({ kind: "error", text: areaText("Check", error) })
    } finally {
      setChecking("")
    }
  }

  return h(
    "div",
    { className: "a98-settings" },
    readOnly
      ? h(Notice, { kind: "warn" }, "You opened this page without your own Crew session (for example from a link with ?token=), so settings are read-only. Open it from the Crew sidebar.")
      : null,
    settings.problems.length ? h(Notice, { kind: "warn" }, settings.problems[0]) : null,
    h(RestartNotice, { keys: settings.restart_needed, owner, onResult }),
    h("p", { className: "a98-hint" }, "A check saves your unsaved edits first, then checks the saved settings."),
    ...settings.groups.map((group) => {
      const fields = settings.schema.filter((f) => f.group === group.id)
      const checks = GROUP_CHECKS[group.id] || []
      const row = (field) => {
        const hint = [field.doc, APPLY_NOTES[field.apply]].filter(Boolean).join(" ")
        const id = `a98-set-${field.key}`
        return h(
          Field,
          { key: field.key, label: field.kind === "bool" ? "" : h(FieldName, { field }), hint, htmlFor: id },
          control(field, value(field), draft, readOnly, change),
        )
      }
      // A setting with a `fold` sits in a collapsed part (a closed <details>) at the end of its group.
      const folds = [...new Set(fields.filter((f) => f.fold).map((f) => f.fold))]
      const parts = folds.map((title) =>
        h("details", { key: `fold-${title}`, className: "a98-fold" }, h("summary", null, title), ...fields.filter((f) => f.fold === title).map(row)),
      )
      if (group.id === "advanced") return h("div", { key: group.id, className: "a98-group-advanced" }, ...parts)
      return h(
        "fieldset",
        { key: group.id, className: "a98-group" },
        h(
          "legend",
          null,
          group.label,
          GROUP_HELP[group.id] ? h(HelpLink, { to: GROUP_HELP[group.id], label: `How to set this up: ${group.label}` }) : null,
        ),
        ...fields.filter((f) => !f.fold).map(row),
        ...parts,
        checks.length
          ? h(
              "div",
              { className: "a98-check-block" },
              h(Btn, { onClick: () => check(group.id), disabled: readOnly || checking !== "" }, checking === group.id ? "Checking" : `Check ${group.label}`),
              h(CheckAnswer, { rows: checks.filter((id) => results[id]).map((id) => results[id]) }),
            )
          : null,
      )
    }),
    h(
      Field,
      { label: "prompts.txt", hint: "One scene idea per line. Lines starting with # are ignored. At most 64 KB.", htmlFor: "a98-prompts" },
      h(TextArea, { id: "a98-prompts", className: "a98-w-full", wrap: "off", value: text === null ? "" : text, disabled: readOnly, onChange: setText }),
    ),
    h(Btn, { onClick: save, disabled: readOnly || !dirty, primary: true }, "Save"),
    saveError ? h("span", { className: "a98-save-error", role: "alert" }, saveError) : null,
    h(AboutLine, { version }),
  )
}
