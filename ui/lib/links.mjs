// The two repository links the page shows, from one place.
export const APP_REPO_URL = "https://github.com/StanLukuvka/98artware-kirocrew"
export const ART98_REPO_URL = "https://github.com/StanLukuvka/98artware"

// Every help link the page shows is built here, so one test can check that the file and the heading
// exist in docs/. A heading's anchor is its text in lower case, punctuation dropped, spaces as hyphens.
export const docUrl = (file, anchor) => `${APP_REPO_URL}/blob/main/docs/${file}${anchor ? `#${anchor}` : ""}`
export const HELP_INDEX_URL = `${APP_REPO_URL}#docs`

export const DOCS = [
  { file: "setup.md", title: "Set it up" },
  { file: "render-server.md", title: "Render on a render server" },
  { file: "ui-walkthrough.md", title: "The Artware98 page" },
  { file: "studio-bot.md", title: "The Studio bot" },
  { file: "request-desk.md", title: "The Request desk" },
  { file: "security.md", title: "Security notes" },
]

// Where each help link points: [file, anchor]. Keys are used by the page; the test reads every one.
export const HELP = {
  art98: ["setup.md", "the-art98-checkout"],
  token: ["setup.md", "the-vm-token"],
  scenes: ["setup.md", "scenes"],
  statusStrip: ["setup.md", "the-status-strip"],
  firstChat: ["setup.md", "the-first-chat"],
  vmUnknown: ["setup.md", "vm-unknown"],
  tokenMissing: ["setup.md", "token-missing"],
  art98NotSetUp: ["setup.md", "art98-not-set-up"],
  imageOlder: ["setup.md", "image-older-than-the-code"],
  backend: ["setup.md", "backend-not-answering"],
  troubleshooting: ["setup.md", "if-something-is-wrong"],
  render: ["render-server.md", "render-target"],
  checkRendering: ["render-server.md", "check-rendering"],
  vnc: ["render-server.md", "the-vnc-tunnel"],
  requests: ["request-desk.md", "the-four-templates"],
  studio: ["studio-bot.md", "the-eight-clicks"],
  recordings: ["ui-walkthrough.md", "recordings-tab"],
  takes: ["ui-walkthrough.md", "takes-in-recordings"],
  history: ["ui-walkthrough.md", "history-tab"],
}
export const helpUrl = (key) => docUrl(...HELP[key])

// The Settings group that each help link belongs to.
export const GROUP_HELP = { art98: "art98", render: "render", requests: "requests" }

// The anchor for a problem sentence from the backend's status, when one matches.
export function problemHelp(text) {
  const t = String(text || "")
  if (/older than the code/i.test(t)) return "imageOlder"
  if (/token/i.test(t)) return "tokenMissing"
  if (/art98_dir|checkout|art98 folder|not set up/i.test(t)) return "art98NotSetUp"
  return "troubleshooting"
}

// Crew registers an app's agent in a file named `<app>--<agent>.json`, but a chat resolves the agent by
// the `name` declared inside it, the bare `art98-director`. With no slotKey, a launch opens a NEW chat
// only with autoSend false (or a memoryMode, or sessionFolder false); with just { agent } the routed
// chat keeps the last session. `message` is optional (ChatLaunchOptions in Crew's app SDK), so the
// button sends none: the new chat's box is empty and whatever the owner types is the whole message.
// It needs no manifest permission (createChat does).
export const DIRECTOR_AGENT = "art98-director"
export const directorChatOptions = () => ({ agent: DIRECTOR_AGENT, autoSend: false })

// "Try a variation" opens the same kind of draft chat, with a sentence naming the commit for the owner to finish.
export const variationDraft = (short, scene) => `Make a new take from commit ${short} (${scene || "this scene"}): `
export const variationChatOptions = (short, scene) => ({ agent: DIRECTOR_AGENT, message: variationDraft(short, scene), autoSend: false })
