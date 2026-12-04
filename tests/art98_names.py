"""Pinned names from art98 (branch dev), used to check the skills and the seed scene."""

from __future__ import annotations

# `art98.anim.__all__`, as read from art98 0.3.0 (the checkout the owner names).
ANIM_NAMES = [
    "DL", "DOWN", "DR", "LEFT", "ORIGIN", "RIGHT", "UL", "UP", "UR", "Animate", "Animation",
    "AnimationGroup", "Backdrop", "BigText", "Box", "Click", "Close", "Desktop", "DesktopIcon",
    "Dialog", "DoubleClick", "Drag", "GifOptions", "Glide", "Hop", "Hover", "Instant", "Keys",
    "LaggedStart", "Maximize", "Menu", "Minesweeper", "Minimize", "MoveAlongPath", "Notepad",
    "Paint", "Picture", "Pointer", "Prop", "RestoreWindow", "RightClick", "Scene", "Screensaver",
    "Shake", "Spot", "Stroke", "Succession", "Teleport", "TypeKeys", "TypeWithCursor",
    "UntypeWithCursor", "Vec", "Wait", "Win", "lerp", "linear", "render", "rush_from",
    "rush_into", "smooth", "smoothstep", "there_and_back",
]  # fmt: skip

# Class attributes of a scene that the docs name.
SCENE_ATTRS = ["output_fps", "desktop", "state", "strict_placement"]
