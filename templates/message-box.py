from __future__ import annotations

import json
from pathlib import Path

from art98.anim import Backdrop, Close, Dialog, Scene

FIELDS = json.loads(Path(__file__).with_name("fields.json").read_text(encoding="utf-8"))

BUTTONS = {"ok": "ok", "yes-no": "yesno"}
PRESS = {"ok": "OK", "yes-no": "Yes"}


class MessageBox(Scene):
    output_fps = 24
    desktop = "blank"
    pointer_visible = True

    def construct(self):
        self.play(Backdrop((0, 128, 128)))
        box = Dialog(
            FIELDS["message"],
            title=FIELDS["title"],
            icon=FIELDS["icon"],
            buttons=BUTTONS[FIELDS["buttons"]],
            at=(200, 180),
        )
        self.add(box, id="box")
        self.pause(2)
        self.play(Close(box, via=box.button(PRESS[FIELDS["buttons"]])))
        self.pause(0.5)
