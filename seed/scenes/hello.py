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
