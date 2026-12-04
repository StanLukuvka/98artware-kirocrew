# After the MVP

Ideas that are parked on purpose. Nothing in this file is built, planned into a sprint or tested.

**Gate for every item: start only when the MVP list is done.** The MVP list is Sprints 1 to 5 of
`tasks.md` and the "MVP round" before Sprint 4, each with its quick check run by the owner. Until
then, no new look work (Requirement 13 is "built; no new look work until the MVP is done").

Each item says what it is, why, which files it would touch, and a size (S a few hours, M a day or
two). The owner did not name particular look ideas, so the items below are the ones the review of
the page found worth keeping. Replace or add to them.

## The Windows 98 look

### Skin the page with Crew's own components, keep the look as a theme

- What: draw the page with the host's components (`Card`, `Btn`, `Badge`, `Modal`,
  `SegmentedControl`, `EmptyState`, `ErrorNotice`, `useTheme()`) and bring the Windows 98 look back
  as an optional skin.
- Why: it would follow Crew's light and dark themes and fit narrow columns without custom CSS. The
  cost is that Requirement 13.5 (no host classes or variables) and its tests are rewritten.
- Touches: `ui/lib/win98.mjs`, `ui/lib/sections.mjs`, `ui/index.mjs`, `ui/panel.mjs`,
  `ui/art98.css`, `tests/test_ui_static.py`, `ui/test/page.test.mjs`.
- Size: M to L. Choose it only if the existing look gets in the way of a layout.

### A second skin for the panel

- What: a plainer look for the side-panel tab, which is narrow and sits beside a chat, and the full
  Windows 98 look for the page only.
- Why: bevels and a title bar use width a 360 px column does not have.
- Touches: `ui/art98.css` (a `.a98-sidepanel` block already exists), `ui/panel.mjs`.
- Size: S.

### Dark and high-contrast variants

- What: variables for a dark face colour and a high-contrast set, chosen by the `useTheme()` value
  or a setting.
- Why: the page ignores the host theme on purpose (13.5). A variant the owner picks keeps that rule.
- Touches: `ui/art98.css` (the `--face`, `--hi`, `--lo` variables), the setting list.
- Size: S.

### More of the era in the details

- What: a busy cursor while a render runs, a Recycle Bin look for Revert, a "Welcome" dialog on the
  first start, all drawn with CSS and inline SVG only.
- Why: charm. It must not add a Microsoft asset, a font file, `@font-face` or `url(...)` (13.2).
- Touches: `ui/lib/win98.mjs`, `ui/art98.css`, `tests/test_ui_static.py`.
- Size: S each.

## Chat

### Embedded chat in the page

- What: the Scene director's chat inside the Artware98 page beside the live view (`createChat`,
  then `ChatEmbed` or `ChatPanel` from the SDK).
- Why: "one screen". The chat in the side-panel tab and the "Open chat with the Scene director"
  button cover most of it; try them for a week first.
- Needs: `permissions.chatLaunch` and `/api/chat` entries (held back until the owner presses
  "Approve new permissions"), and a check that a chat made with `createChat` works inside
  `ChatEmbed` on a page of an installed app (not verified). The embed cannot draw change cards or
  browser questions, so the person opens the full chat for those.
- Touches: `app.json`, `ui/index.mjs`, a new `ui/lib/chat.mjs`, `ui/test/page.test.mjs`.
- Size: M to L. In the task list as S5.6.

## Install and layout

### A clean installed copy

- What: keep `tests/`, `.kiro/` (specs, hooks), `ui/test/`, `seed/` and `.pytest_cache` out of the
  folder Crew installs. Crew copies everything except `.git`, `__pycache__`, `node_modules` and
  `.venv`.
- Why: every update copies them, and the UI test files are served by Crew's static route.
- How: install from `git archive HEAD` with an exclude list, or move specs and tests to a sibling
  folder once the owner has made the first commit. The README says how, without moving anything.
- Size: S. The owner's call.
