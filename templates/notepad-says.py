from __future__ import annotations

import json
from pathlib import Path

from art98.anim import Backdrop, Close, Desktop, Notepad, Scene, TypeWithCursor

FIELDS = json.loads(Path(__file__).with_name("fields.json").read_text(encoding="utf-8"))

COLOURS = {
    "teal": (0, 128, 128),
    "navy": (0, 0, 128),
    "grey": (128, 128, 128),
    "maroon": (128, 0, 0),
    "olive": (128, 128, 0),
    "black": (0, 0, 0),
}


class NotepadSays(Scene):
    output_fps = 24
    desktop = Desktop()

    def construct(self):
        self.play(Backdrop(COLOURS[FIELDS["backdrop"]]))
        pad = Notepad(at=(160, 120), size=(420, 240))
        self.add(pad, id="pad")
        self.pause(0.5)
        seconds = max(1.0, min(8.0, len(FIELDS["text"]) / 15))
        self.play(TypeWithCursor(pad, FIELDS["text"], run_time=seconds))
        self.pause(1.5)
        self.play(Close(pad))
