---
name: art98-desktop
description: Drive the Windows 98 desktop with the art98 tools: look, act one step, look again. Coordinates, pacing, busy handling and what never to do.
triggers: [windows 98, win98, art98, screenshot the vm, desktop]
always: false
---

# Driving the Windows 98 desktop

You see and drive a real Windows 98 SE desktop in a virtual machine through the `art98_*` tools.
The guest has no network, audio does not exist, and only the base Windows 98 SE programs are
installed (Notepad, Paint, Minesweeper, Calculator, the screensavers and the like).

**The status is the truth.** `art98_status` is the only source of truth for the VM, the desk and the scenes repo. Call it at the start of a task and before any render, and never answer from remembered VM, desk or repo state. If a memory disagrees with `art98_status`, trust the tool and say so. There is no demo desk.

## The loop

1. `art98_status`. Read `vm`, `busy`, `token`, `problems` and `render`. If `vm` is `none`, `off`
   or `problems` is not empty, tell the owner what the problem text says and stop.
2. `art98_screenshot`. Look at it. The picture is 1:1 with the guest screen.
3. One action: `art98_click`, `art98_type`, `art98_key`, `art98_open`.
4. Look at the screenshot that comes back. Decide the next single step.

Do not chain several actions on a guess. After each one, confirm on screen that it did what you
meant. Say in a sentence what you see before you act.

## Coordinates

- `(x, y)` are Windows 98 guest pixels in the screenshot, origin at the top left.
- The screen is 640x480, 800x600, 1024x768 or 1280x1024. Read the size from the `size` field of
  the screenshot result. A click outside the screen is refused, and the answer names the size.
- Use `art98_windows` for exact window rectangles. Aim at the middle of a button, not its edge.

## Pacing

- `art98_type` types on the real keyboard, a key every 0.14 s or so, so about 7 characters a
  second. At most 300 characters per call; split longer text and look between the parts.
- It types printable ASCII, newline and tab. A character a US keyboard cannot type (such as
  `é`) is refused before anything is typed.
- `art98_open` waits a second for the window to appear and returns the window list.
- Every action waits for the guest to handle the input before it returns.

## When a call says busy

`busy` means another client holds the VM, often a render. Wait a few seconds and try once or
twice more. Never loop. If it stays busy, tell the owner what holds it (the answer says).

## Windows 98 facts

- Notepad has no Ctrl+A. Select with the keyboard (`shift+home`, `shift+end`) or the mouse.
- Windows times a double click at 500 ms. Use `double: true` on `art98_click`, not two clicks.
- A menu stays open until something dismisses it. After a right click, press `esc` when you are
  done with the menu.
- A Yes/No box has no Cancel button and ignores the close button in its title bar. Press Yes or
  No (or the key for it).
- The Start menu and taskbar exist on the normal desktop. Scenes that need them use
  `desktop = Desktop("stock")`.

## What revert does

`art98_revert` restores the `ready` snapshot. Every open window and process is lost and the list
of actions `art98_actions` shows is cleared (it then holds only the revert). Use it to start
clean, not to undo one step.

## Writing it down

`art98_actions` lists what you did since the last revert: tool, arguments, time, ok. When the owner
wants a video of it, turn that list into a scene with the `art98-scenes` skill.

## What never to do

- Never run or suggest running the VM's own start, stop or setup commands for yourself. The owner
  does that. If the VM is off, say so.
- Never ask for, print or guess the VM token or a product key.
- Never call `art98_win32` unless the owner has said it is allowed; it answers `disabled` until
  they turn it on, and then you stop.
- Never try another way around `disabled`, `not_approved`, `no_token` or
  `not_configured`. Tell the owner and wait.
