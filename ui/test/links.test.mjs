// Every help link the page builds points at a file and a heading that exist in docs/.
import assert from "node:assert/strict"
import { existsSync, readFileSync } from "node:fs"
import test from "node:test"
import { fileURLToPath } from "node:url"

import { APP_REPO_URL, DOCS, GROUP_HELP, HELP, HELP_INDEX_URL, directorChatOptions, docUrl, helpUrl, problemHelp, variationChatOptions } from "../lib/links.mjs"

const root = fileURLToPath(new URL("../../", import.meta.url))

// GitHub's rule: lower case, drop punctuation except hyphens and spaces, spaces to hyphens.
const slug = (heading) =>
  heading
    .replace(/[`*_]/g, "")
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\- ]/gu, "")
    .replace(/ /g, "-")

function anchors(file) {
  const path = `${root}docs/${file}`
  assert.ok(existsSync(path), `docs/${file} exists`)
  const seen = new Map()
  const out = new Set()
  let fenced = false
  for (const line of readFileSync(path, "utf8").split("\n")) {
    if (line.startsWith("```")) fenced = !fenced
    const m = !fenced && /^#{1,6}\s+(.*?)\s*#*$/.exec(line)
    if (!m) continue
    const base = slug(m[1])
    const n = seen.get(base) || 0
    seen.set(base, n + 1)
    out.add(n ? `${base}-${n}` : base)
  }
  return out
}

test("doc urls are the repository's blob url on main", () => {
  assert.equal(docUrl("setup.md", "scenes"), `${APP_REPO_URL}/blob/main/docs/setup.md#scenes`)
  assert.equal(docUrl("security.md"), `${APP_REPO_URL}/blob/main/docs/security.md`)
})

test("every linked file and heading exists in docs/", () => {
  for (const [key, [file, anchor]] of Object.entries(HELP)) {
    assert.ok(anchors(file).has(anchor), `${key}: docs/${file} has a heading for #${anchor}`)
    assert.equal(helpUrl(key), docUrl(file, anchor))
  }
  for (const doc of DOCS) assert.ok(existsSync(`${root}docs/${doc.file}`), doc.file)
})

test("every Settings group and every problem sentence maps to a known link", () => {
  for (const key of Object.values(GROUP_HELP)) assert.ok(HELP[key], key)
  assert.equal(problemHelp("The VM image is older than the code (`art98 up --rebuild`)."), "imageOlder")
  assert.equal(problemHelp("No VM token."), "tokenMissing")
  assert.equal(problemHelp("art98_dir is empty"), "art98NotSetUp")
  assert.ok(HELP[problemHelp("something else")])
})

test("the README has a Docs list that links every doc, and the index link points at it", () => {
  const readme = readFileSync(`${root}README.md`, "utf8")
  assert.ok(/^## Docs$/m.test(readme))
  assert.equal(HELP_INDEX_URL, `${APP_REPO_URL}#docs`)
  for (const doc of DOCS) assert.ok(readme.includes(`(docs/${doc.file})`), doc.file)
})

test("the director button asks for a new chat with no draft, and Try a variation keeps its draft naming the commit", () => {
  assert.deepEqual(directorChatOptions(), { agent: "art98-director", autoSend: false })
  assert.deepEqual(variationChatOptions("1a2b3c4", "intro.py"), {
    agent: "art98-director",
    message: "Make a new take from commit 1a2b3c4 (intro.py): ",
    autoSend: false,
  })
})
