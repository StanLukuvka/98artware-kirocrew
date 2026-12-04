from __future__ import annotations

import json
from pathlib import Path

from art98.anim import Backdrop, Click, Close, Paint, Scene, Stroke

FIELDS = json.loads(Path(__file__).with_name("fields.json").read_text(encoding="utf-8"))

# The request's colour name picks a swatch of Paint's own palette.
SWATCHES = {
    "red": "red",
    "blue": "blue",
    "green": "green",
    "black": "black",
    "yellow": "yellow",
    "purple": "purple",
}

# Each shape is a list of strokes; each stroke is a list of canvas points.
CIRCLE = [
    (280, 130),
    (277, 156),
    (267, 180),
    (251, 201),
    (230, 217),
    (206, 227),
    (180, 230),
    (154, 227),
    (130, 217),
    (109, 201),
    (93, 180),
    (83, 156),
    (80, 130),
    (83, 104),
    (93, 80),
    (109, 59),
    (130, 43),
    (154, 33),
    (180, 30),
    (206, 33),
    (230, 43),
    (251, 59),
    (267, 80),
    (277, 104),
    (280, 130),
]
SMILE = [
    (229, 165),
    (220, 177),
    (209, 187),
    (195, 193),
    (180, 195),
    (165, 193),
    (151, 187),
    (140, 177),
    (131, 165),
]
HEART = [
    (180, 88),
    (181, 83),
    (186, 70),
    (198, 55),
    (217, 45),
    (240, 43),
    (262, 53),
    (278, 71),
    (284, 94),
    (278, 118),
    (262, 141),
    (240, 163),
    (217, 182),
    (198, 201),
    (186, 216),
    (181, 227),
    (180, 230),
    (179, 227),
    (174, 216),
    (162, 201),
    (143, 182),
    (120, 163),
    (98, 141),
    (82, 118),
    (76, 94),
    (82, 71),
    (98, 53),
    (120, 43),
    (143, 45),
    (162, 55),
    (174, 70),
    (179, 83),
    (180, 88),
]
STAR = [
    (180, 30),
    (242, 220),
    (80, 103),
    (280, 103),
    (118, 220),
    (180, 30),
]

SHAPES = {
    "smiley": [CIRCLE, [(145, 105), (145, 120)], [(215, 105), (215, 120)], SMILE],
    "heart": [HEART],
    "house": [
        [(90, 120), (270, 120), (270, 230), (90, 230), (90, 120)],
        [(70, 120), (180, 40), (290, 120)],
        [(160, 230), (160, 170), (205, 170), (205, 230)],
    ],
    "star": [STAR],
}


class PaintDoodle(Scene):
    output_fps = 24
    desktop = "blank"
    pointer_visible = True

    def construct(self):
        self.play(Backdrop((0, 128, 128)))
        paint = Paint(at=(120, 40), size=(520, 480))
        self.add(paint, id="paint")
        self.pause(0.5)
        self.play(Click(paint.tool("pencil")))
        self.play(Click(paint.color(SWATCHES[FIELDS["colour"]])))
        for stroke in SHAPES[FIELDS["shape"]]:
            points = [paint.canvas(x, y) for x, y in stroke]
            self.play(Stroke(points, run_time=0.4 + 0.1 * len(points)))
        self.pause(1.5)
        self.play(Close(paint))
