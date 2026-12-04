---
inclusion: always
---

# Security rules

- The VM token comes only from the `vm_token` setting or the owner's own `token_file`. It never
  appears in a result, a log line, an error, a history entry or a test fixture. Redact on every
  error path.
- Nothing under the art98 checkout's `work/` is opened, listed or copied. A test traces file access.
- The owner principal is the only caller allowed to approve a script, change settings or push
  (from Sprint 2). An agent never is.
- A render is not a sandbox: it runs the scene as Python on the owner's PC. It starts only after
  the gates, the approval by digest and the clean-tree check, with a scrubbed environment and its
  own process group.
- Bare names for every file an agent names. No path separators, no leading dot, no NUL.
- Quote and validate every value that reaches git or a child process. Git revs and paths go through
  `gitcmd.valid_rev` and `gitcmd.valid_path`.
