"""A little world to watch that only the tests have: bubbles going up in a box, with the numbers beside it, a chart of
them, and two options (Size: it starts again for that; Light). It's for the page any world in Apps can have (pitato/
sims.py, screens/sims.py): put_in(g), before media mode's started, has it in Apps' list, after the Clock."""
import random

from pitato.library import LIBRARY
from pitato.screens.sims import SIMS
from pitato.sims import Sim, SIM_SAMPLE

NAME = "Bubbles"


class Bubbles(Sim):
    key = "bubbles"
    blurb = "Bubbles, going up. X makes some more."
    poke_label = "More"
    options = (("size", "Size", ("Small", "Big"), "Small"), ("light", "Light", ("Day", "Night"), "Day"))
    restart_for = ("size",)
    backdrop = (12, 60, 96)

    def __init__(self, w, h, rng=None, values=None):
        super().__init__(w, h, rng or random.Random(7), values)   # (the same bubbles each time)
        self.restart()

    def restart(self):
        super().restart()
        self.bubbles = []
        self.more(16)

    def more(self, n):
        self.bubbles += [[self.rng.uniform(0.05, 0.95), self.rng.random(), self.rng.uniform(0.1, 0.3)]
                         for _ in range(n)]

    def refit(self, w, h):
        self.w, self.h = w, h                          # (on it goes, in the box as it is now)

    def poke(self):
        self.more(4)

    def update(self, dt):
        if self.paused or dt <= 0:
            return
        self.clock += dt
        for b in self.bubbles:
            b[1] = (b[1] - b[2] * dt) % 1.0
        if self.clock - self.sampled >= SIM_SAMPLE:
            self.sampled = self.clock
            self.sample((len(self.bubbles),))

    def draw(self, img, x0, y0):
        from pitato.fine import ImageDraw
        d = ImageDraw.Draw(img)
        d.rectangle((x0, y0, x0 + self.w - 1, y0 + self.h - 1),
                    fill=self.backdrop if self.values["light"] == "Day" else (6, 22, 44))
        r = 4 if self.values["size"] == "Small" else 9
        for x, y, _ in self.bubbles:
            cx, cy = x0 + r + x * (self.w - 1 - 2 * r), y0 + r + y * (self.h - 1 - 2 * r)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(150, 210, 240))

    def stats(self):
        return [("Bubbles", str(len(self.bubbles))), ("Time", f"{int(self.clock)} s")]

    def chart(self):
        return self.history, ((150, 210, 240),), 2 * len(self.bubbles)


def put_in(g):
    """In Apps, as one of Pietato's own would be."""
    if Bubbles.key not in SIMS:
        SIMS[Bubbles.key] = Bubbles
        LIBRARY.append({"name": NAME, "type": "sim", "sim": Bubbles.key, "parent": "Apps", "badge": "TOY",
                        "about": "Only the tests have it", "empty": ""})
        apps = next(t for t in LIBRARY if t["name"] == "Apps")["children"]
        apps.insert(apps.index("Clock") + 1, NAME)
    g.Bubbles = Bubbles
    return NAME
