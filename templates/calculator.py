from __future__ import annotations

import json
from pathlib import Path

from art98.anim import Backdrop, Close, Scene, TypeKeys, Win

FIELDS = json.loads(Path(__file__).with_name("fields.json").read_text(encoding="utf-8"))


class Calculator(Scene):
    output_fps = 24
    desktop = "blank"
    pointer_visible = True

    def construct(self):
        self.play(Backdrop((0, 128, 128)))
        calc = Win(command="calc.exe", class_name="SciCalc", at=(240, 120))
        self.add(calc, id="calc")
        calc.activate()
        self.pause(0.5)
        self.play(TypeKeys(FIELDS["expression"] + "="))
        self.pause(2.5)
        self.play(Close(calc))
