"""Pinned names from art98 (branch dev), used to check the skills and the seed scene."""

from __future__ import annotations

# `art98.anim.__all__`, as read from the art98 checkout on branch `dev`.
ANIM_NAMES = [
    "DL", "DOWN", "DR", "LEFT", "ORIGIN", "RIGHT", "UL", "UP", "UR", "Animate", "Animation",
    "AnimationGroup", "Backdrop", "Box", "Click", "Close", "Dialog", "DoubleClick", "Drag",
    "GifOptions", "Glide", "Hover", "Instant", "Keys", "LaggedStart", "Maximize", "Menu",
    "Minesweeper", "Minimize", "MoveAlongPath", "Notepad", "Paint", "Picture", "Pointer", "Prop",
    "RestoreWindow", "RightClick", "Scene", "Screensaver", "Spot", "Stroke", "Succession",
    "Teleport", "TypeKeys", "TypeWithCursor", "UntypeWithCursor", "Vec", "Wait", "Win", "lerp",
    "linear", "render", "rush_from", "rush_into", "smooth", "smoothstep", "there_and_back",
]  # fmt: skip

# Class attributes of a scene that the docs name.
SCENE_ATTRS = ["output_fps", "desktop", "state", "pointer_visible", "strict_placement"]
