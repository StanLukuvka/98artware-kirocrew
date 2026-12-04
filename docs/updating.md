# Updating

From GitHub: `git -C ~/.kiro/crew/app-git-checkouts/<repo>-<id> pull`, then `kirocrew app update
art98`. After a `git pull` in your art98 checkout, the app sees the new code at the next chat
session; or run `kirocrew app disable art98` and `enable` to reload it.

### Keeping tests and specs out of the installed copy

Crew copies everything in the folder except `.git`, `__pycache__`, `node_modules` and `.venv`. An
installed copy therefore holds `tests/`, `ui/test/`, `.kiro/` (specs and hooks), `seed/` and any
`.pytest_cache`, and every update copies them again. The UI test files are even served by Crew's
static route. Nothing is moved yet. Two ways to ship less:

- Install from an export, after deleting what you do not want from the temporary copy (`seed/`
  must stay: the app copies it into a new scenes repository):
  `git -C /path/to/98artware-kirocrew archive HEAD --prefix=art98/ | tar -x -C /tmp`, then
  `rm -r /tmp/art98/tests /tmp/art98/ui/test /tmp/art98/.kiro`, then
  `kirocrew app install /tmp/art98`.
- Or move the specs and the tests to a folder beside the app and point the check commands at it.
