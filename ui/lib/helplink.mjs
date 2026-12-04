// A small grey help link to a page in docs/, opening in a new tab.
import { h } from "./h.mjs"
import { helpUrl } from "./links.mjs"

export function HelpLink({ to, children = "How to set this up", label, className = "a98-help" }) {
  return h("a", { className, href: helpUrl(to), target: "_blank", rel: "noopener noreferrer", title: label || undefined, "aria-label": label || undefined }, children)
}
