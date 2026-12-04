# Animation and prop reference

From art98's `docs/scenes/animations.md` and `scene-api.md`. Every animation takes `run_time` and
`rate_func` as keywords. Start every scene file with `from art98.anim import *`.

## Animations

| Name | Arguments | What it does |
| --- | --- | --- |
| `Animate` | `prop.animate.<layout call>` | Moves or resizes a prop; calls chain, such as `pad.animate.shift(200 * RIGHT).resize(400, 300)` |
| `Teleport` | `(target, to=None, *, aligned_edge=ORIGIN, size=None)` | Puts a window somewhere else in one frame |
| `MoveAlongPath` | `(target, path, *, run_time=1.0, rate_func=smooth)` | Carries a prop's centre along a list of points or a function of 0..1 |
| `Wait` | `(run_time=1.0)` | Does nothing for a while, for use in a `Succession` |
| `AnimationGroup` | `(*animations, lag_ratio=0.0, run_time=None, rate_func=None)` | Runs animations together or staggered |
| `Succession` | `(*animations)` | One after another, as one animation |
| `LaggedStart` | `(*animations, lag_ratio=0.05)` | Starts each a fraction of the way through the one before |
| `Glide` | `(target, *, run_time=0.5, rate_func=smooth)` | Moves the pointer, no buttons |
| `Hover` | `(target, *, hold=1.0, travel_time=0.5)` | Moves the pointer there and stays, so a tooltip can appear |
| `Click` | `(target, *, button=None, run_time=0.65, rate_func=smooth)` | Travels, presses, releases; button `left`, `right` or `middle` |
| `RightClick` | `(target, *, menu=True, run_time=0.65, rate_func=smooth)` | A right click; the menu stays up until dismissed (`Keys("esc")`) |
| `DoubleClick` | `(target, *, run_time=0.75, rate_func=smooth)` | Two clicks inside Windows' 500 ms double-click time |
| `Drag` | `(source, to=None, *, by=None, button="left", run_time=1.2, rate_func=smooth)` | Presses on `source`, carries the pointer to `to` or by an offset |
| `Stroke` | `(path, *, button="left", steps_per_frame=4, travel_time=0.4, run_time=2.0, rate_func=smooth)` | Holds a button down along a path, as a pen does |
| `Menu` | `(window, *labels, step=0.45)` | Opens a window's menu with real clicks and picks an item |
| `TypeWithCursor` | `(target, text, *, run_time=None, rate_func=linear)` | Types into a Notepad or Edit control, ten letters a second |
| `UntypeWithCursor` | `(target, count, *, run_time=None, rate_func=linear)` | Deletes `count` letters with Backspace |
| `Keys` | `(*combos, run_time=None, rate_func=linear)` | Presses keys or chords (`"alt+tab"`, `"enter"`) on whatever has the focus |
| `TypeKeys` | `(text, *, run_time=None, rate_func=linear)` | Types on the real keyboard, 0.15 s a key |
| `Minimize` | `(window)` | Sends a window to the taskbar |
| `Maximize` | `(window)` | Fills the desktop |
| `RestoreWindow` | `(window)` | Brings a window back |
| `Close` | `(window, via=None, *, run_time=None, rate_func=None)` | The only way a window ends; `via` is a spot or control to press |
| `Backdrop` | `(colour)` | Sets the desktop colour in one frame; `(r, g, b)` or `teal`, `red`, `dark_red`, `white`, `black` |
| `Instant` | subclass and write `act()` | Base for something Windows does at once |
| `Animation` | subclass and write `interpolate(alpha)` | Base for your own animation |

## Programs and props

| Name | Arguments | Notes |
| --- | --- | --- |
| `Notepad` | `(title=None, *, open=None, at=None, size=None)` | `set_text`, `text`, `title_bar`, `client(x, y)` |
| `Paint` | `(*, at=None, size=None)` | `tool(name)`, `color(name)`, `canvas(x, y)` |
| `Minesweeper` | `(*, at=None, size=None)` | `cell(column, row)`, `clear()` |
| `Screensaver` | `(name="3D Pipes")` | Follow with `self.wait(seconds)`; end with `Close` |
| `Picture` | `(title="Picture", *, image=None, at=None, size=None)` | Shows one BMP at 1:1 |
| `Dialog` | `(text, title="art98", *, icon=None, buttons="ok", at=None, size=None, disabled=False)` | A real message box; `button(label)`, `answer` |
| `Win` | `(title=None, *, class_name=None, hwnd=None, command=None, at=None, size=None)` | Any real window |
| `Desktop` | `(preset="blank", *, icons=None, pointer=None, taskbar=None, buttons=None, quick_launch=None, tray=None, clock=None)` | The scene's `desktop` value; presets `"blank"` and `"stock"`; an off part hides the parts under it |
| `Spot` | a place worked out when an animation begins | `pad.title_bar`, `pad.corner(DR)`, `pad.client(x, y)` |

## Scene

| Member | Meaning |
| --- | --- |
| `construct()` | The scene. `setup()` runs before it and `tear_down()` after |
| `add(*props, id=None)` | Brings props on stage; an id names one prop |
| `prop(id)` | The prop with that id, including one a state opened |
| `play(*animations, run_time=None, rate_func=None, live=False)` | Runs animations together |
| `pause(duration=1.0)` | Holds the last frame |
| `wait(duration=1.0)` | Lets the guest run in view |
| `wait_until(stop_condition, max_time=60.0)` | Waits for a condition |
| `section(name, method)` | A named part that can be rendered alone |
| `claim(owner, matches, *, hint="")` | Lets a window the scene has no prop for be there for a while |
| `cut(path=None)` | Ends the current clip and starts another |
| `set_state(path)`, `get_state(path)` | Set the desktop from a state file, or write it as one |
| `output_fps`, `desktop`, `state`, `strict_placement` | Class attributes. `desktop` must be a `Desktop`: `Desktop()` (blank, the default), `Desktop("stock")`, `Desktop(pointer=True)`. `pointer_visible` is removed |

## Rate functions and constants

`smooth` (the default), `linear`, `smoothstep`, `rush_into`, `rush_from`, `there_and_back`. Directions:
`UP`, `DOWN`, `LEFT`, `RIGHT`, `UL`, `UR`, `DL`, `DR`, `ORIGIN`. Helpers: `Vec`, `lerp`.
