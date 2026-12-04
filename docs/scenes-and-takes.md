# The scenes folder and takes

Where the app keeps scene scripts, and how an alternative version of a scene works.

## The scenes folder

Scene scripts are kept in one git repository the app makes by itself, with one saved version per
save. There is nothing to set up and nobody has to run git.

- The folder is `scenes/` in the app's data folder (`<Crew data>/apps/art98/data/scenes`). The
  first save, or the first time you open the Artware98 page, makes it. Where a chat runs does not
  matter: the page, the director and a Studio bot all use that one folder. A code repository you
  work in is never read or written.
- `main` is the version you use. It stays as it is until you press **Use this take**.
- Each take is its own copy of the scenes in `takes/<name>` in the data folder, started from `main`
  (or from an older version). Saves, renders and diffs name the take; the others do not move.
- Nobody but the app writes in these folders. If a crash leaves half-saved edits, the next save in
  that copy resets them and the log says so in one line.
- It holds `scenes/*.py` (scenes and the helper modules they import), `states/*.json`, `assets/`,
  `README.md` and `.gitignore`. Videos, GIFs, section captures (`*.sections/`), `__pycache__/` and
  `art98-out/` are ignored; recordings live in the app's data folder.
- A save is `scene <name>: <summary>`; the first one is `Start scenes repo`. A save of the same
  text makes no new version.
- A render is filed under the commit it ran from: `recordings/<sha12>/<scene>.mp4` and `.gif`,
  with a sidecar `.json` beside each. The history says which commit made which video.
- The app never resets, rebases, force-pushes or rewrites history of a version you keep. It runs
  git only through one module that allows a short list of commands. It resets only the leftovers
  of a crash, and removes only a take you discard.
- Settings **Scenes folder** and **Use an existing repository** are gone; saved values are ignored
  with one line in the log. The first time the backend starts, the repositories those settings
  named (and any the app made before) are imported once: each one's main version becomes the take
  `imported-<folder>` and each of its takes becomes `<folder>-<name>`. The old folders are not
  changed.
- **Sync with a git remote** (`remote_url`, in Advanced) is the place the Push button sends
  versions to. The app never commits into a repository of your own.
- Pushing is yours. It happens only when you press Push on the Artware98 page and confirm; no tool, job or bot pushes, and `remote_url` must be set first.

## Takes

A take is an alternative version of the scenes with its own copy to work in. Ask the director for
"a second take with a different ending": `art98_new_take` makes it from `main`, each save into it
(`take` on `art98_save_scene`) is a new version of the take, and `main` does not change. Nothing
is switched, so there is nothing to switch back. From a Bot's checkout the take is named
`<prefix>/<bot>/take-<name>`, so it stays under the Bot's prefix. `art98_takes` lists every take
with its numbers and its newest GIF; `art98_diff` shows the diff of two versions (200 KB at most);
`art98_combine` joins recordings into one video under `recordings/combined/`, and
`art98_contact_sheet` makes one image of up to 12 frames of a recording. The last two need `ffmpeg`.

`art98_save_scene`, `art98_render`, `art98_read_scene`, `art98_media` and `art98_diff` take an
optional `take` (default `main`) and act in that take's copy. `art98_save_scene` and
`art98_render` also take the `branch` a Studio brief gives: if the copy they land in is another
one they answer `wrong_branch` and do nothing. Every tool that touches the scenes returns
`project`, `worktree` (`main` or `linked`), `branch` and `take`, so a worker in the wrong place can
see it. Only you use or discard a take: **Use this take** and **Discard take** in the take's
heading on the Recordings tab.
