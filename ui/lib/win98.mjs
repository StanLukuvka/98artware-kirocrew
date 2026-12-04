// Windows 98 look: small components over art98.css. Every class starts with a98-.
import { React, h } from "./h.mjs"

export const cx = (...parts) => parts.filter(Boolean).join(" ")

const ICON_SHAPES = {
  monitor: [
    ["rect", { x: 1, y: 2, width: 14, height: 9, fill: "#c0c0c0", stroke: "#000" }],
    ["rect", { x: 3, y: 4, width: 10, height: 5, fill: "#008080" }],
    ["rect", { x: 5, y: 12, width: 6, height: 2, fill: "#808080" }],
  ],
  check: [["polygon", { points: "2,8 4,6 6,9 12,2 14,4 6,13", fill: "#000" }]],
  cross: [["polygon", { points: "3,2 8,7 13,2 14,3 9,8 14,13 13,14 8,9 3,14 2,13 7,8 2,3", fill: "#a00000" }]],
  warn: [
    ["polygon", { points: "8,1 15,14 1,14", fill: "#ffff00", stroke: "#000" }],
    ["rect", { x: 7, y: 5, width: 2, height: 5, fill: "#000" }],
    ["rect", { x: 7, y: 11, width: 2, height: 2, fill: "#000" }],
  ],
  play: [["polygon", { points: "4,2 13,8 4,14", fill: "#000080" }]],
  film: [
    ["rect", { x: 2, y: 2, width: 12, height: 12, fill: "#000", stroke: "#000" }],
    ["rect", { x: 5, y: 4, width: 6, height: 8, fill: "#c0c0c0" }],
    ["rect", { x: 3, y: 3, width: 1, height: 2, fill: "#fff" }],
    ["rect", { x: 3, y: 7, width: 1, height: 2, fill: "#fff" }],
    ["rect", { x: 3, y: 11, width: 1, height: 2, fill: "#fff" }],
  ],
  folder: [
    ["polygon", { points: "1,3 6,3 8,5 15,5 15,13 1,13", fill: "#ffff80", stroke: "#000" }],
  ],
  cog: [
    ["rect", { x: 6, y: 1, width: 4, height: 14, fill: "#808080" }],
    ["rect", { x: 1, y: 6, width: 14, height: 4, fill: "#808080" }],
    ["rect", { x: 4, y: 4, width: 8, height: 8, fill: "#c0c0c0", stroke: "#000" }],
    ["rect", { x: 7, y: 7, width: 2, height: 2, fill: "#000" }],
  ],
}

export function Icon({ name, size = 16, title }) {
  const shapes = ICON_SHAPES[name] || []
  return h(
    "svg",
    {
      className: "a98-icon",
      width: size,
      height: size,
      viewBox: "0 0 16 16",
      shapeRendering: "crispEdges",
      role: title ? "img" : undefined,
      "aria-label": title,
      "aria-hidden": title ? undefined : "true",
      focusable: "false",
    },
    ...shapes.map(([tag, props], index) => h(tag, { key: index, ...props })),
  )
}

export function TitleBar({ title, icon }) {
  return h(
    "div",
    { className: "a98-titlebar" },
    icon ? h(Icon, { name: icon }) : null,
    h("span", { className: "a98-title" }, title),
  )
}

export function Window({ title, icon, strip, children, className }) {
  return h(
    "div",
    { className: cx("a98 a98-window", className) },
    h(TitleBar, { title, icon }),
    strip || null,
    h("div", { className: "a98-window-body" }, children),
  )
}

export function Btn({ children, onClick, disabled, title, type = "button", ariaLabel, className, primary }) {
  return h(
    "button",
    {
      type,
      className: cx("a98-btn", primary && "a98-btn-default", className),
      onClick,
      disabled,
      title,
      "aria-label": ariaLabel,
    },
    children,
  )
}

export function Sunken({ children, className, ...rest }) {
  return h("div", { className: cx("a98-sunken", className), ...rest }, children)
}

// The id after `current` for a key press on a tab list, or `current` for any other key.
export function nextTabId(ids, current, key) {
  if (!ids.length) return current
  const at = Math.max(0, ids.indexOf(current))
  if (key === "ArrowRight" || key === "ArrowDown") return ids[(at + 1) % ids.length]
  if (key === "ArrowLeft" || key === "ArrowUp") return ids[(at - 1 + ids.length) % ids.length]
  if (key === "Home") return ids[0]
  if (key === "End") return ids[ids.length - 1]
  return current
}

export function Tabs({ tabs, value, onChange, children, label = "Sections" }) {
  const ids = tabs.map((tab) => tab.id)
  const refs = React.useRef({})
  const onKey = (event) => {
    const next = nextTabId(ids, value, event.key)
    if (next !== value) {
      event.preventDefault()
      onChange(next)
      const node = refs.current[next]
      if (node) node.focus()
    }
  }
  return h(
    "div",
    { className: "a98-tabs" },
    h(
      "div",
      { className: "a98-tablist", role: "tablist", "aria-label": label, onKeyDown: onKey },
      ...tabs.map((tab) =>
        h(
          "button",
          {
            key: tab.id,
            type: "button",
            role: "tab",
            id: `a98-tab-${tab.id}`,
            "aria-selected": tab.id === value ? "true" : "false",
            "aria-controls": `a98-panel-${tab.id}`,
            tabIndex: tab.id === value ? 0 : -1,
            className: cx("a98-tab", tab.id === value && "a98-tab-active"),
            ref: (node) => {
              refs.current[tab.id] = node
            },
            onClick: () => onChange(tab.id),
          },
          tab.label,
        ),
      ),
    ),
    h(
      "div",
      {
        className: "a98-tabpanel a98-sunken",
        role: "tabpanel",
        id: `a98-panel-${value}`,
        "aria-labelledby": `a98-tab-${value}`,
      },
      children,
    ),
  )
}

export function Field({ label, hint, children, htmlFor }) {
  return h(
    "div",
    { className: "a98-field" },
    h("label", { className: "a98-label", htmlFor }, label),
    children,
    hint ? h("div", { className: "a98-hint" }, hint) : null,
  )
}

export function Input({ value, onChange, type = "text", id, disabled, placeholder, ariaLabel, min, max, className }) {
  return h("input", {
    className: cx("a98-input", className),
    type,
    id,
    value: value === undefined || value === null ? "" : value,
    disabled,
    placeholder,
    min,
    max,
    "aria-label": ariaLabel,
    onChange: (event) => onChange(event.target.value),
  })
}

export function TextArea({ value, onChange, id, disabled, rows = 8, ariaLabel, placeholder, className, wrap }) {
  return h("textarea", {
    className: cx("a98-input a98-textarea", className),
    id,
    value,
    rows,
    wrap,
    placeholder,
    disabled,
    "aria-label": ariaLabel,
    onChange: (event) => onChange(event.target.value),
  })
}

export function Check({ label, checked, onChange, disabled, id }) {
  return h(
    "label",
    { className: "a98-check" },
    h("input", {
      type: "checkbox",
      id,
      checked: Boolean(checked),
      disabled,
      onChange: (event) => onChange(event.target.checked),
    }),
    h("span", null, label),
  )
}

export function Select({ value, options, onChange, label, disabled, id, className }) {
  return h(
    "select",
    {
      className: cx("a98-input a98-select", className),
      id,
      value,
      disabled,
      "aria-label": label,
      onChange: (event) => onChange(event.target.value),
    },
    ...options.map((option) => {
      const item = typeof option === "string" ? { value: option, label: option } : option
      return h("option", { key: item.value, value: item.value }, item.label)
    }),
  )
}

// A line for a result or a refusal. It uses words and an icon, so colour is never the only signal.
export function Notice({ kind = "info", children }) {
  if (!children) return null
  const icon = kind === "error" ? "cross" : kind === "warn" ? "warn" : "check"
  return h(
    "div",
    { className: cx("a98-notice", `a98-notice-${kind}`), role: kind === "error" ? "alert" : "status" },
    h(Icon, { name: icon }),
    h("span", null, children),
  )
}

export function Progress({ label = "Working" }) {
  return h("div", { className: "a98-progress a98-sunken", role: "progressbar", "aria-label": label, "aria-busy": "true" })
}

export function Dialog({ title, children, buttons, onClose }) {
  const first = React.useRef(null)
  React.useEffect(() => {
    if (first.current) first.current.focus()
  }, [])
  const onKey = (event) => {
    if (event.key === "Escape") onClose()
  }
  return h(
    "div",
    { className: "a98-overlay", onKeyDown: onKey },
    h(
      "div",
      { className: "a98 a98-window a98-dialog", role: "dialog", "aria-modal": "true", "aria-label": title },
      h(TitleBar, { title }),
      h("div", { className: "a98-dialog-body" }, children),
      h(
        "div",
        { className: "a98-dialog-buttons" },
        ...(buttons || []).map((button, index) =>
          h(
            "button",
            {
              key: button.label,
              type: "button",
              className: cx("a98-btn", button.primary && "a98-btn-default"),
              ref: index === 0 ? first : undefined,
              onClick: button.onClick,
              disabled: button.disabled,
            },
            button.label,
          ),
        ),
      ),
    ),
  )
}
