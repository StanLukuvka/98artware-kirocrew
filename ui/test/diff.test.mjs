import assert from "node:assert/strict"
import test from "node:test"

import { diffLines } from "../lib/diff.mjs"

const kinds = (text) => diffLines(text).lines.map((l) => l.kind)

test("diffLines classifies header, hunk, context, remove and add lines and counts them", () => {
  const out = diffLines("diff --git a/x b/x\nindex 1..2 100644\n--- a/x\n+++ b/x\n@@ -1,2 +1,2 @@\n same\n-old\n+new\n")
  assert.deepEqual(out.lines.map((l) => l.kind), ["meta", "meta", "meta", "meta", "hunk", "context", "remove", "add"])
  assert.equal(out.added, 1)
  assert.equal(out.removed, 1)
  assert.equal(out.lines[6].text, "-old")
})

test("an empty diff has no lines", () => {
  assert.deepEqual(diffLines("").lines, [])
  assert.deepEqual(diffLines(undefined).lines, [])
})

test("a diff with no trailing newline keeps its last line", () => {
  const out = diffLines("diff --git a/x b/x\n@@ -1 +1 @@\n-a\n+b")
  assert.deepEqual(out.lines.map((l) => l.text), ["diff --git a/x b/x", "@@ -1 +1 @@", "-a", "+b"])
  assert.equal(out.added, 1)
  assert.equal(out.removed, 1)
})

test("a diff with one trailing newline has no empty last line, and a blank context line stays", () => {
  assert.equal(diffLines("@@ -1 +1 @@\n+a\n").lines.length, 2)
  assert.deepEqual(kinds("diff --git a/x b/x\n@@ -1,3 +1,3 @@\n a\n\n-b\n+c\n"), ["meta", "hunk", "context", "context", "remove", "add"])
})

test("a binary notice is its own kind and counts nothing", () => {
  const out = diffLines("diff --git a/a.png b/a.png\nBinary files a/a.png and b/a.png differ\n")
  assert.deepEqual(out.lines.map((l) => l.kind), ["meta", "notice"])
  assert.equal(out.added + out.removed, 0)
})

test("inside a hunk a line that starts with ++ or -- is still an addition or a removal", () => {
  const out = diffLines("diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1,2 +1,2 @@\n--- not a header\n+++ not a header\n")
  assert.deepEqual(out.lines.map((l) => l.kind).slice(-2), ["remove", "add"])
  assert.equal(out.added, 1)
  assert.equal(out.removed, 1)
})

test("a second file starts a new header, and the no-newline marker is a header line", () => {
  const out = diffLines("diff --git a/x b/x\n@@ -1 +1 @@\n-a\n+b\n\\ No newline at end of file\ndiff --git a/y b/y\n--- a/y\n+++ b/y\n@@ -1 +1 @@\n+c\n")
  assert.deepEqual(out.lines.map((l) => l.kind), ["meta", "hunk", "remove", "add", "meta", "meta", "meta", "meta", "hunk", "add"])
  assert.equal(out.added, 2)
})
