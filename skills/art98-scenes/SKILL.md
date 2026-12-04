---
name: art98-scenes
description: Write art98 scene scripts for the current API, save each as a version, render them, and fix a failed render. Templates, the action-to-scene table, programs, animations and pitfalls.
triggers: [scene, render, art98 scene, animation, video of]
always: false
---

# Writing and rendering scenes

A scene is a Python file with one `Scene` subclass. art98 plays it on the real Windows 98 desktop
and records a video. You never run the script yourself: `art98_save_scene` only parses it, and
`art98_render` runs it on the owner's PC through art98. The signatures are in `reference.md`
(`art98_help` with topic `scenes` returns both files).

**The status is the truth.** `art98_status` is the only source of truth for the VM, the desk and the scenes repo. Call it at the start of a task and before any render, and never answer from remembered VM, desk or repo state. If a memory disagrees with `art98_status`, trust the tool and say so. There is no demo desk.

## The template

```python
from art98.anim import *


class Hello(Scene):
    output_fps = 24
    desktop = Desktop()  # black, no icons, taskbar or pointer; Desktop("stock") is the normal desktop

    def construct(self):
        self.play(Backdrop((120, 128, 176)))
        self.pause(0.5)
        pad = Notepad(at=(160, 120), size=(420, 240))
        self.add(pad, id="pad")
        self.play(TypeWithCursor(pad, "Hello from Kiro Crew."))
        self.pause(1)
        self.play(Close(pad))
```

- Scene settings are class attributes: `output_fps` (not `fps`), `desktop` (always a `Desktop(...)`,
  never a string), `state` (a state file), `strict_placement`. `pointer_visible` is removed.
- `desktop = Desktop()` is the default: a black screen, no icons, no taskbar, no pointer; the work
  area is the whole screen. Use `Desktop("stock")` when the scene needs the Start menu, the
  taskbar, desktop icons or the pointer. `Desktop(pointer=True)` is blank with the pointer drawn,
  and `Desktop("blank", taskbar=True, buttons=False)` writes single parts over a preset (the
  options are `icons`, `pointer`, `taskbar`, `buttons`, `quick_launch`, `tray`, `clock`, keyword
  only). A string (`"blank"`, `"stock"`) is refused, and so is a render of that scene. `Desktop` comes with
  `from art98.anim import *`. Set it on the class: changing it during a run is an error.
- `self.add(prop, id="name")` starts the program. Give an id to any window you want to find again
  or to use with sections.
- `self.pause(s)` holds the last frame. `self.wait(s)` lets the guest run in view (a blinking
  caret, a screensaver).
- A window ends only through `Close(window)`. A window that goes another way (the X button, a
  menu's Exit, Alt+F4, a click on a dialog button) raises `ImplicitClose`.
- Every visible window must be a prop. A window a click opens needs `with self.claim(...)` and
  then `self.add(Win(...))`, or art98 raises `UntrackedWindow`.

## Programs

`Notepad`, `Paint`, `Minesweeper`, `Screensaver`, `Picture`, `Dialog`, and `Win(command=...)`
for another base program such as Calculator:

```python
from art98.anim import *


class Calc(Scene):
    desktop = Desktop(pointer=True)

    def construct(self):
        calc = Win(command="calc.exe", class_name="SciCalc", at=(240, 120))
        self.add(calc)
        self.play(Glide(calc.title_bar))
        self.pause(1)
        self.play(Close(calc))
```

## Dialog and Menu

```python
from art98.anim import *


class AskAndMenu(Scene):
    desktop = Desktop(pointer=True)

    def construct(self):
        box = Dialog("Keep this?", icon="question", buttons="yesno", at=(280, 200))
        self.add(box)
        self.pause(0.5)
        self.play(Close(box, via=box.button("No")))
        pad = Notepad(at=(120, 90), size=(300, 220))
        self.add(pad)
        pad.set_text("A line long enough to reach past the right edge of this window.")
        self.play(Menu(pad, "Edit", "Word Wrap"))
        self.pause(1)
        self.play(Close(pad))
```

A Yes/No box has no Cancel and ignores its title bar close, so end it with `Close(box,
via=box.button("No"))`; `box.answer` then reads the answer. `Dialog` icons are `error`,
`question`, `warning`, `info`; buttons are `ok`, `okcancel`, `abortretryignore`, `yesnocancel`,
`yesno`, `retrycancel`.

## Sections

A section is a named part of a scene that can be rendered alone. Each window made in a section
needs an id, and a later section finds it with `self.prop("id")`.

```python
from art98.anim import *


class Notes(Scene):
    def construct(self):
        self.section("write", self.write)
        self.section("tidy", self.tidy)

    def write(self):
        pad = Notepad(at=(60, 60), size=(360, 220))
        self.add(pad, id="pad")
        self.play(TypeWithCursor(pad, "first draft"))

    def tidy(self):
        pad = self.prop("pad")
        self.play(pad.animate.shift(200 * RIGHT))
        self.play(Close(pad))
```

`art98_render` with `section` plays one section from the capture of an earlier full render of the
same commit. A section render needs one full render first (`no_capture` otherwise). The capture
goes stale when the scene's state file, `setup()` or an earlier section changes; art98 refuses it
itself. It does not see a changed helper module or class attribute, so this app does
(`stale_capture`: a helper or a class setting changed since the last full render).

When the owner names one section ("make the typing slower"):

- Change only that section. Keep every other section byte-for-byte as it was: do not retime,
  reword or tidy the idle part, the saver or anything else. Save the whole file with just that
  section's lines different.
- Render only that section (`section` set) when a full render of that commit's parent exists
  (`art98_media` lists renders by commit). Do not render the whole scene for a one-section change.
- If a section render is refused (`no_capture` or `stale_capture`), tell the owner why in the
  plain sentence the result carries, without quoting the code, and ask before you run a full
  render. Never run one on your own.

## From what you did to a scene

Take positions and sizes from `art98_windows` and the order from `art98_actions`.

| Live action (`art98_actions`) | In a scene |
| --- | --- |
| `open notepad.exe` | `pad = Notepad(at=(x, y), size=(w, h))` then `self.add(pad)`; take `at` and `size` from `art98_windows` |
| `open mspaint.exe`, `winmine.exe` | `Paint(...)`, `Minesweeper(...)` |
| another base program, such as `calc.exe` | `Win(command="calc.exe", class_name="SciCalc", at=...)` |
| `click x y` | `self.play(Click((x, y)))`, with `desktop = Desktop(pointer=True)` to show the pointer |
| `click ... double` or `right` | `DoubleClick((x, y))` or `RightClick((x, y))` |
| `type "..."` into Notepad | `TypeWithCursor(pad, "...")`; elsewhere `TypeKeys("...")` |
| `key enter alt+f4` | `Keys("enter", "alt+f4")` |
| Start menu or taskbar clicks | needs `desktop = Desktop("stock")`; the blank desktop has neither |
| `revert` | nothing: every scene starts from the `ready` snapshot |

A window that a click opens is not tracked. Wrap the click in `with self.claim(...)` and add the
window as a prop, or art98 raises `UntrackedWindow`.

## Save, render, fix

1. `art98_save_scene` with the whole file and a one-line `message`. Every save that changes the
   file is one new version; the old text stays in history. The result gives the short `commit`,
   the scene classes and the sections it found. Read them and say them to the owner. Saving the
   same text again makes no new version. `committed_to` names where the save went (`main`, or the
   take); tell the owner, and say so when it is a take and not `main`.
2. `art98_render` with `animation` (the file name, such as `intro.py`). It needs the owner's
   **Allow renders on this PC** setting and may need their approval of that exact text
   (`not_approved` carries the digest to show them). It renders what was saved. A render of the
   same commit, scene and section replaces its earlier files. The result's `video_seconds` is
   the length of the recording itself; `render_seconds` is how long the render took. Give the
   owner the video's length from `video_seconds` only (null means it is not known).
3. If it answers `running`, call `art98_status` with `wait_s` to wait for the result.
4. If it fails, the message ends with the file and line. Read the scene with `art98_read_scene`,
   fix it, save again (a new version), render again. At most three tries, then tell the owner.
5. States (`state = "../states/clean.json"`) and pictures are the owner's files in `states/` and
   `assets/`. A state names its files relative to itself. Put shared code in a top-level
   `scenes/<helper>.py`, because art98 puts `scenes/` first on `sys.path`; a helper file has no
   `Scene` class.
6. A recording is filed under the commit it came from: `recordings/<sha12>/intro_Hello.mp4` and
   `.gif`. Name files by that ref, never by a host path.

## Takes

A take is an alternative version of the scenes, kept beside `main` with its own copy to work in.
Use one when the owner asks for "another version", "a second take" or "a different ending", or
before a change that may be worse than what is there. A small fix to the current scene needs no
take. `main` never moves while you work in a take: there is nothing to switch back.

1. `art98_new_take` with a `take` name (`a-z`, `0-9`, `-`, at most 40 characters). It makes the
   take from `main`, or from `from` (a commit of 7 to 40 hex digits). `exists` means the name is
   taken: pick another, or keep working in that take.
2. `art98_save_scene` with `take` set to the take's name. Each save is a new version of the take.
   `main` does not change. A save without `take` goes to `main`. In the Studio, a worker also
   passes the `branch` value `art98_new_take` returned, so a call in the wrong checkout answers
   `wrong_branch` instead of saving there.
3. `art98_render` with the same `take`. The recording is filed under the take's commit. A render
   of an unapproved script answers `not_approved`: show the owner the digest and stop.
4. `art98_read_scene`, `art98_media` (scenes and states) and `art98_diff` also take `take`, to
   read or compare the take's own text. `art98_contact_sheet` without a `recording` looks at the
   newest recording of `main`, or of the `take` you name.
5. `art98_takes` lists every take: saves ahead of and behind `main`, the latest commit and
   subject, each changed file as `+N -M`, the first lines of the diff, and the newest recordings
   rendered from the latest commit with their GIF. Read it and say the numbers; the owner compares
   takes on the Artware98 page, and presses "Use this take" or "Discard take" there. You never use
   or discard a take.
6. `art98_diff` gives the full diff of two versions (`main`, a take's full name from
   `art98_takes`, or 7 to 40 hex digits). It is cut at 200 KB and says `truncated`.
7. `art98_takes` with `copy_to_cwd` copies each take's newest GIF into `art98-out/` in your
   working folder, which only works there when it is a plain folder or the scenes folder.

## Joining recordings

`art98_combine` joins two or more recordings, in the order given, into one silent video under
`recordings/combined/`. Pass refs such as `1a2b3c4d5e6f/intro_Hello.mp4`, an `output` name ending
`.mp4` or `.gif`, and optionally `fade` (up to 3 seconds), `size` (`1280x720`) and `overwrite`.
Clips of other sizes are scaled sharply and letterboxed on black. It needs ffmpeg and no VM
(`no_ffmpeg` says how to install it). `art98_contact_sheet` returns one image of 2 to 12 evenly
spaced frames of a recording, with the frame times, so you can check a render at a glance.

## Pitfalls

- `busy` means another client holds the VM. Wait and retry once or twice.
- `disabled` and `not_approved` are the owner's call.
  Never work around them. Relay the sentence in the result's `error` field, which names the
  Settings-tab label to change (for example **Allow renders on this PC**) and, for `not_approved`,
  the script's digest. Never suggest a `kirocrew` command and never quote the code as the reason.
- `output_fps`, not `fps`. A scene that defines no `Scene` subclass is a helper module.
- Windows rounds colours: the screen is 16-bit, so a colour goes to the nearest 5-6-5 value
  (128 becomes 120, 255 becomes 248). Use values such as 120 or 248 for a flat desktop colour.
  (art98's `Backdrop` documentation gives these numbers.)
- Notepad has no Ctrl+A. A Yes/No box has no Cancel and ignores the close button.
- Audio does not exist. The guest has no network. Only base Windows 98 programs exist.
- A `Picture` shows a BMP, found beside the scene file first.
- Keep scenes short. A long scene renders slowly and a chat may refuse a large video.

## Delivery

Send the result with `file_send` and the absolute `path` (video) or `gif_path` from the render
result, only when asked or when the job says so. A chat channel may refuse a large video, so
prefer the GIF.
