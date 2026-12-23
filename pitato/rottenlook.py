"""How Rotten looks (the Games tab: rotten.py has the game, rottenpage.py its page): the farmhouse at night, painted
once from its tiles (paint), the potatoes, and what one of them can see by its lantern (Lantern).

It's drawn small, 16 pixels to a tile, and shown two or three times that size, so a Pi Zero 2 W keeps up: a frame is a
piece cut out of the farmhouse's two pictures, by lantern light and by moonlight, one laid on the other as far as the
light reaches, and the potatoes pasted where they are."""
import math
import random

from .rotten import HIDES, HIGH, HOLES, THINGS, WIDE

T = 16                           # pixels to a tile
HUES = {                         # the potatoes' overalls
    "Blue": (74, 132, 214), "Green": (84, 168, 92), "Gold": (226, 176, 58), "Red": (206, 72, 66), "Purple": (146, 98,
            200),
    "Teal": (58, 166, 160), "Pink": (232, 128, 172), "White": (222, 224, 226), "Orange": (228, 126, 50),
    "Lime": (166, 204, 74), "Brown": (128, 88, 60), "Grey": (128, 134, 142)}
SKIN, SKIN_DARK, SKIN_LIGHT = (205, 164, 112), (160, 120, 78), (226, 190, 142)
ROT, ROT_DARK, ROT_LIGHT = (142, 150, 96), (98, 104, 66), (170, 178, 122)   # a rotten one, where that's to be seen
LEAF, LEAF_DARK = (112, 178, 82), (74, 128, 58)
MASH, MASH_DARK = (236, 216, 164), (196, 172, 118)
MOON = (0.27, 0.31, 0.44)        # what's left of its colours by moonlight
NIGHT = (9, 11, 18)              # beyond the walls
FLOORS = {"straw": (122, 100, 58), "grass": (52, 78, 54), "soil": (104, 90, 74), "plank": (118, 88, 60),
          "tile": (138, 140, 134), "stone": (94, 94, 100), "path": (96, 84, 66)}
FACES = {"barn": "board", "coop": "board", "yard": "hedge", "glass": "pane"}   # what a room's walls are (else plaster)


# its page's own colours, whatever the menus' are
INK, SOFT, FAINT = (234, 228, 214), (160, 156, 150), (98, 98, 108)      # words; quieter ones; what can't be done now
CARD, EDGE, DEEP = (28, 30, 42), (62, 64, 82), (14, 16, 26)             # a card, its edge, and what's behind it
GLOW, SICK, RED = (242, 188, 92), (172, 194, 98), (218, 92, 78)         # lamplight; a rotten one; no


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


class Painter:
    """The farmhouse's picture, by lantern light: painted a floor, a wall and a thing at a time."""

    def __init__(self, house, seed=4):
        from PIL import Image, ImageDraw
        self.house, self.rng = house, random.Random(seed)
        self.img = Image.new("RGB", (WIDE * T, HIGH * T), NIGHT)
        self.d = ImageDraw.Draw(self.img)

    def paint(self):
        self.floors()
        self.walls()
        self.shadows()
        for box, what in THINGS:
            if what:
                x0, y0, x1, y1 = box
                self.thing(what, x0 * T, y0 * T, (x1 + 1) * T, (y1 + 1) * T)
        for net in HOLES:
            for x, y in net:
                self.hole(x * T, y * T)
        for (x, y), what in HIDES:
            self.thing(what, x * T, y * T, x * T + T, y * T + T)
        return self.img

    # -- floors --------------------------------------------------------------------------------------------------------
    def floors(self):
        h = self.house
        for i, floor in enumerate(h.floor):
            if floor:
                getattr(self, "floor_" + floor)((i % WIDE) * T, (i // WIDE) * T, FLOORS[floor])
        # rugs, where one's wanted
        self.rug(33, 33, 38, 36, (112, 58, 62))
        self.rug(23, 18, 34, 22, (84, 62, 84))

    def speckle(self, x, y, c, n, spread=0.12, long=1):
        for _ in range(n):
            px, py = x + self.rng.randrange(T), y + self.rng.randrange(T)
            k = 1 + self.rng.uniform(-spread, spread)
            self.d.line((px, py, min(x + T - 1, px + self.rng.randrange(long)), py), fill=shade(c, k))

    def floor_plank(self, x, y, c):
        for row in range(4):
            k = 1 + ((x // T * 7 + (y // 4 + row) * 13) % 9 - 4) * 0.018
            self.d.rectangle((x, y + row * 4, x + T - 1, y + row * 4 + 3), fill=shade(c, k))
            self.d.line((x, y + row * 4 + 3, x + T - 1, y + row * 4 + 3), fill=shade(c, 0.78))
            if (x // T + (y // T) * 3 + row) % 4 == 0:
                self.d.line((x + (row * 5) % T, y + row * 4, x + (row * 5) % T, y + row * 4 + 3), fill=shade(c, 0.72))

    def floor_tile(self, x, y, c):
        for a in (0, 1):
            for b in (0, 1):
                k = 1.0 if (a + b) % 2 else 0.86
                self.d.rectangle((x + a * 8, y + b * 8, x + a * 8 + 7, y + b * 8 + 7), fill=shade(c, k))
        self.d.line((x, y + 7, x + T - 1, y + 7), fill=shade(c, 0.78))
        self.d.line((x + 7, y, x + 7, y + T - 1), fill=shade(c, 0.78))

    def floor_stone(self, x, y, c):
        self.d.rectangle((x, y, x + T - 1, y + T - 1), fill=shade(c, 0.74))
        for row in (0, 1):
            off = 0 if (y // T * 2 + row) % 2 else 8
            for a in range(-1, 2):
                x0, x1 = max(x, x + off + a * T), min(x + T - 1, x + off + a * T + T - 2)
                if x1 > x0:
                    k = 0.95 + ((x0 // 8 * 5 + (y + row * 8) // 8 * 11) % 7) * 0.022
                    self.d.rectangle((x0, y + row * 8, x1, y + row * 8 + 6), fill=shade(c, k))

    def floor_straw(self, x, y, c):
        self.d.rectangle((x, y, x + T - 1, y + T - 1), fill=c)
        self.speckle(x, y, c, 16, 0.24, 6)

    def floor_grass(self, x, y, c):
        self.d.rectangle((x, y, x + T - 1, y + T - 1), fill=shade(c, 1 + ((x // T + y // T) % 2) * 0.05))
        for _ in range(7):
            px, py = x + self.rng.randrange(T), y + self.rng.randrange(3, T)
            self.d.line((px, py, px, py - self.rng.randrange(1, 4)), fill=shade(c, self.rng.uniform(1.1, 1.45)))
        if self.rng.random() < 0.06:
            px, py = x + self.rng.randrange(2, 14), y + self.rng.randrange(2, 14)
            self.d.rectangle((px, py, px + 1, py + 1), fill=self.rng.choice(((214, 206, 160), (190, 158, 206))))

    def floor_soil(self, x, y, c):
        self.d.rectangle((x, y, x + T - 1, y + T - 1), fill=c)
        self.speckle(x, y, c, 22, 0.2, 2)

    def floor_path(self, x, y, c):
        self.d.rectangle((x, y, x + T - 1, y + T - 1), fill=c)
        self.speckle(x, y, c, 18, 0.18, 3)

    def rug(self, x0, y0, x1, y1, c):
        box = (x0 * T + 4, y0 * T + 4, (x1 + 1) * T - 5, (y1 + 1) * T - 5)
        self.d.rectangle(box, fill=c)
        for k, tone in ((2, 1.35), (5, 0.8), (7, 1.18)):
            self.d.rectangle((box[0] + k, box[1] + k, box[2] - k, box[3] - k), outline=shade(c, tone))
        for x in range(box[0], box[2], 3):             # (its fringe)
            self.d.point((x, box[1] - 1), fill=shade(c, 1.3))
            self.d.point((x, box[3] + 1), fill=shade(c, 1.3))

    # -- walls ---------------------------------------------------------------------------------------------------------
    def walls(self):
        h, d = self.house, self.d
        at = lambda x, y: 0 <= x < WIDE and 0 <= y < HIGH and h.clear[y * WIDE + x]   # noqa: E731
        for y in range(HIGH):
            for x in range(WIDE):
                if at(x, y) or not any(at(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1, 2)):
                    continue
                px, py = x * T, y * T
                out = [r for r in (h.room[j] for j in ((y + b) * WIDE + x + a for a in (-1, 0, 1) for b in (-1, 0, 1, 2)
                                                       if 0 <= x + a < WIDE and 0 <= y + b < HIGH)) if r]
                kind = "hedge" if out and all(r == "yard" for r in out) else FACES.get(out[0],
                        "plaster") if out else "plaster"
                top = {"hedge": (44, 74, 50), "board": (66, 48, 36), "pane": (74, 86, 82)}.get(kind, (58, 48, 46))
                d.rectangle((px, py, px + T - 1, py + T - 1), fill=top)
                if kind == "hedge":
                    self.leaves(px, py, top)
                else:
                    d.line((px, py, px + T - 1, py), fill=shade(top, 1.18))
                if at(x, y + 1):                       # (its front, seen from the room below it)
                    room = h.room[(y + 1) * WIDE + x]
                    face = FACES.get(room, kind if not room else "plaster")
                    getattr(self, "face_" + face)(px, py)

    def leaves(self, px, py, c):
        for _ in range(12):
            x, y = px + self.rng.randrange(T - 2), py + self.rng.randrange(T - 2)
            self.d.ellipse((x, y, x + 3, y + 2), fill=shade(c, self.rng.uniform(0.82, 1.4)))

    def face_hedge(self, px, py):
        self.d.rectangle((px, py + 2, px + T - 1, py + T - 1), fill=(38, 64, 44))
        self.leaves(px, py, (50, 84, 56))
        self.leaves(px, py + 2, (42, 72, 48))

    def face_plaster(self, px, py):
        c = (152, 134, 110)
        self.d.rectangle((px, py, px + T - 1, py + T - 1), fill=c)
        self.d.rectangle((px, py, px + T - 1, py + 1), fill=(74, 54, 42))
        self.d.rectangle((px, py + 11, px + T - 1, py + T - 1), fill=(96, 70, 50))
        self.d.line((px, py + 11, px + T - 1, py + 11), fill=(122, 92, 66))
        if (px // T) % 4 == 0:
            self.d.rectangle((px, py, px + 2, py + T - 1), fill=(84, 60, 44))

    def face_board(self, px, py):
        for k in range(4):
            self.d.rectangle((px + k * 4, py, px + k * 4 + 3, py + T - 1), fill=shade((112, 78, 52), 0.92
                    + (k * 5 + px // T) % 4 * 0.05))
            self.d.line((px + k * 4 + 3, py, px + k * 4 + 3, py + T - 1), fill=(70, 48, 34))
        self.d.line((px, py + 4, px + T - 1, py + 4), fill=(82, 56, 40))

    def face_pane(self, px, py):
        self.d.rectangle((px, py, px + T - 1, py + T - 1), fill=(108, 142, 140))
        self.d.polygon(((px + 3, py + T - 1), (px + 9, py), (px + 12, py), (px + 6, py + T - 1)), fill=(134, 168, 164))
        self.d.rectangle((px, py, px + T - 1, py + 1), fill=(206, 210, 200))
        self.d.rectangle((px, py + 13, px + T - 1, py + T - 1), fill=(132, 128, 118))
        self.d.line((px, py, px, py + T - 1), fill=(206, 210, 200))

    def shadows(self):
        """The foot of each wall and thing: a little darker."""
        from PIL import Image
        h = self.house
        dark = Image.new("L", self.img.size, 0)
        from PIL import ImageDraw
        d = ImageDraw.Draw(dark)
        for i, clear in enumerate(h.clear):
            x, y = i % WIDE, i // WIDE
            if clear and y and not h.clear[i - WIDE]:
                for k in range(6):
                    d.line((x * T, y * T + k, x * T + T - 1, y * T + k), fill=90 - k * 15)
            if clear and x and not h.clear[i - 1]:
                for k in range(3):
                    d.line((x * T + k, y * T, x * T + k, y * T + T - 1), fill=60 - k * 18)
        self.img.paste(Image.new("RGB", self.img.size, (18, 14, 20)), (0, 0), dark)

    # -- what's in it --------------------------------------------------------------------------------------------------
    def box(self, x0, y0, x1, y1, c, tall=6, r=0):
        """Something with a top and a front, as tall as that: its top's (x0, y0 - tall) to its foot (y1)."""
        d = self.d
        d.rectangle((x0 + 1, y1 - 1, x1, y1 + 1), fill=shade((30, 24, 28), 1))
        d.rounded_rectangle((x0, y0 - tall, x1 - 1, y1 - 1), radius=r, fill=shade(c, 0.72), outline=shade(c, 0.45))
        d.rounded_rectangle((x0, y0 - tall, x1 - 1, y1 - tall - 1), radius=r, fill=c, outline=shade(c, 0.45))
        d.line((x0 + 1 + r, y0 - tall + 1, x1 - 2 - r, y0 - tall + 1), fill=shade(c, 1.22))

    def round_thing(self, x0, y0, x1, y1, c, rings=()):
        d = self.d
        d.ellipse((x0, y1 - 6, x1 - 1, y1), fill=(26, 20, 24))
        d.rectangle((x0 + 1, y0 + 3, x1 - 2, y1 - 4), fill=shade(c, 0.8))
        d.ellipse((x0 + 1, y1 - 8, x1 - 2, y1 - 1), fill=shade(c, 0.8))
        d.rectangle((x0 + 1, y0 + 3, x0 + 4, y1 - 4), fill=shade(c, 1.05))
        d.rectangle((x1 - 4, y0 + 3, x1 - 2, y1 - 4), fill=shade(c, 0.6))
        for ry in rings:
            d.line((x0 + 1, ry, x1 - 2, ry), fill=(70, 72, 78))
        d.ellipse((x0 + 1, y0 - 1, x1 - 2, y0 + 6), fill=shade(c, 0.95), outline=shade(c, 0.5))

    def thing(self, what, x0, y0, x1, y1):
        getattr(self, "a_" + what)(x0, y0, x1, y1)

    def a_table(self, x0, y0, x1, y1):
        self.box(x0 + 2, y0 + 4, x1 - 2, y1 - 2, (142, 98, 62), 8, 3)
        d = self.d
        d.rectangle((x0 + 12, y0 + 6, x1 - 13, y1 - 18), fill=(196, 188, 166))   # its cloth
        for x in range(x0 + 12, x1 - 12, 6):
            d.line((x, y0 + 6, x, y1 - 18), fill=(184, 174, 152))
        for x in (x0 + 26, x0 + 48, x1 - 50, x1 - 28):                           # plates, and a candle each end
            for y in (y0 + 10, y1 - 26):
                d.ellipse((x - 5, y - 3, x + 5, y + 4), fill=(220, 218, 206), outline=(152, 146, 134))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 - 6                              # the bell
        d.ellipse((cx - 8, cy + 3, cx + 8, cy + 8), fill=(120, 88, 40))
        d.pieslice((cx - 7, cy - 7, cx + 7, cy + 9), 180, 360, fill=(222, 176, 70), outline=(132, 96, 34))
        d.rectangle((cx - 1, cy - 9, cx + 1, cy - 7), fill=(232, 198, 104))
        d.line((cx - 4, cy - 3, cx - 2, cy - 5), fill=(250, 232, 170))

    def a_well(self, x0, y0, x1, y1):
        d = self.d
        d.ellipse((x0 + 1, y0 + 6, x1 - 2, y1), fill=(24, 26, 26))
        d.ellipse((x0 + 1, y0 + 2, x1 - 2, y1 - 3), fill=(118, 118, 120), outline=(66, 66, 70))
        for k in range(8):
            a = k * math.pi / 4
            px, py = (x0 + x1) / 2 + math.cos(a) * 11, (y0 + y1) / 2 - 1 + math.sin(a) * 9
            d.ellipse((px - 3, py - 2, px + 3, py + 2), fill=shade((128, 128, 128), 0.9 + (k % 3) * 0.08))
        d.ellipse((x0 + 7, y0 + 8, x1 - 8, y1 - 9), fill=(22, 34, 48))
        d.line((x0 + 11, y0 + 14, x1 - 14, y0 + 14), fill=(70, 98, 122))
        for x in (x0 + 2, x1 - 5):
            d.rectangle((x, y0 - 14, x + 2, y0 + 12), fill=(100, 72, 48))
        d.polygon(((x0 - 2, y0 - 12), (x0 + 6, y0 - 22), (x1 - 7, y0 - 22), (x1 + 1, y0 - 12)), fill=(122, 58, 48),
                  outline=(74, 36, 32))

    def a_wagon(self, x0, y0, x1, y1):
        d = self.d
        self.box(x0 + 2, y0 + 6, x1 - 2, y1 - 6, (128, 84, 52), 8)
        for x in (x0 + 10, x1 - 11):
            d.ellipse((x - 7, y1 - 13, x + 7, y1 + 1), fill=(62, 44, 34), outline=(36, 26, 22))
            d.ellipse((x - 4, y1 - 10, x + 4, y1 - 2), fill=(110, 82, 58))
            d.ellipse((x - 1, y1 - 7, x + 1, y1 - 5), fill=(44, 32, 26))
        for k in range(14):                            # hay in it
            x, y = x0 + 6 + self.rng.randrange(x1 - x0 - 14), y0 + self.rng.randrange(8)
            d.line((x, y, x + self.rng.randrange(2, 7), y - self.rng.randrange(3)),
                   fill=self.rng.choice(((206, 176, 92), (178, 146, 70))))

    def a_scarecrow(self, x0, y0, x1, y1):
        d, cx = self.d, (x0 + x1) // 2
        d.rectangle((cx - 1, y0 - 6, cx + 1, y1 - 2), fill=(96, 70, 48))
        d.rectangle((cx - 9, y0 - 2, cx + 9, y0), fill=(96, 70, 48))
        d.polygon(((cx - 6, y0 - 2), (cx + 6, y0 - 2), (cx + 5, y0 + 8), (cx - 5, y0 + 8)), fill=(134, 62, 56))
        d.ellipse((cx - 4, y0 - 11, cx + 4, y0 - 3), fill=(212, 184, 128))
        d.rectangle((cx - 6, y0 - 11, cx + 6, y0 - 10), fill=(120, 90, 52))
        d.rectangle((cx - 3, y0 - 15, cx + 3, y0 - 11), fill=(120, 90, 52))

    def a_bed(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 2, x1 - 1, y1 - 1, (110, 80, 54), 5)
        d = self.d
        d.rectangle((x0 + 4, y0 - 1, x1 - 5, y1 - 10), fill=(62, 46, 36))
        for y in range(y0 + 3, y1 - 10, 7):
            for x in range(x0 + 8, x1 - 6, 8):
                d.line((x, y + 2, x, y - 1), fill=LEAF_DARK)
                d.ellipse((x - 3, y - 3, x, y - 1), fill=LEAF)
                d.ellipse((x, y - 4, x + 3, y - 2), fill=shade(LEAF, 0.86))

    def a_counter(self, x0, y0, x1, y1):
        self.box(x0, y0 + 3, x1, y1, (178, 168, 146), 7)
        d = self.d
        for x in range(x0 + 14, x1 - 8, 20):
            d.rectangle((x, y1 - 7, x + 1, y1 - 3), fill=(96, 88, 74))
        sx = x0 + 2 * T                                # the stove, two tiles along
        d.rectangle((sx, y0 - 6, sx + T + 6, y1 - 1), fill=(52, 54, 60), outline=(28, 28, 32))
        d.rectangle((sx + 3, y1 - 8, sx + T + 3, y1 - 3), fill=(222, 116, 46))
        d.rectangle((sx + 5, y1 - 7, sx + T + 1, y1 - 5), fill=(246, 190, 84))
        for k in (5, 14):
            d.ellipse((sx + k - 3, y0 - 4, sx + k + 4, y0 + 1), outline=(104, 106, 112))
        d.rectangle((x1 - 20, y0 - 6, x1 - 12, y0 + 1), fill=(168, 82, 62))    # a pot
        d.line((x1 - 21, y0 - 6, x1 - 11, y0 - 6), fill=(206, 122, 96))

    def a_island(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 4, x1 - 1, y1 - 1, (150, 106, 68), 8, 1)
        d = self.d
        d.ellipse((x0 + 8, y0 + 2, x0 + 20, y0 + 10), fill=(206, 198, 178), outline=(142, 132, 112))
        for k, c in enumerate(((190, 74, 60), (212, 160, 70), (120, 164, 84))):
            d.ellipse((x0 + 26 + k * 7, y0 + 3 + k % 2 * 3, x0 + 32 + k * 7, y0 + 8 + k % 2 * 3), fill=c)

    def a_sink(self, x0, y0, x1, y1):
        self.box(x0 + 2, y0 + 2, x1, y1 - 1, (186, 188, 184), 6)
        d = self.d
        d.rectangle((x0 + 7, y0 + 4, x1 - 5, y1 - 16), fill=(96, 118, 128), outline=(140, 146, 146))
        d.line((x0 + 9, y0 + 9, x1 - 9, y0 + 9), fill=(150, 178, 186))
        d.rectangle((x1 - 5, y0 + 14, x1 - 3, y0 + 20), fill=(110, 112, 116))
        for k in range(3):
            d.ellipse((x0 + 6 + k * 3, y1 - 14 - k * 2, x0 + 15 + k * 3, y1 - 9 - k * 2), fill=(224, 222, 212),
                      outline=(160, 156, 146))

    def a_sofa(self, x0, y0, x1, y1):
        c, d = (108, 74, 104), self.d
        self.box(x0 + 1, y0 + 2, x1 - 1, y1 - 2, c, 8, 4)
        d.rounded_rectangle((x0 + 7, y0 + 4, x1 - 8, y1 - 9), radius=3, fill=shade(c, 1.2))
        d.line(((x0 + x1) // 2, y0 + 4, (x0 + x1) // 2, y1 - 9), fill=shade(c, 0.8))

    def a_tub(self, x0, y0, x1, y1):
        d = self.d
        d.ellipse((x0 + 2, y0 + 6, x1 - 2, y1 - 1), fill=(26, 24, 26))
        d.ellipse((x0 + 2, y0, x1 - 3, y1 - 5), fill=(150, 154, 158), outline=(86, 90, 96))
        d.ellipse((x0 + 6, y0 + 3, x1 - 7, y1 - 11), fill=(98, 138, 158))
        for k in range(7):
            x, y = x0 + 8 + self.rng.randrange(14), y0 + 5 + self.rng.randrange(8)
            d.ellipse((x, y, x + 4, y + 3), fill=(222, 232, 236))

    def a_bench(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 3, x1 - 3, y1 - 1, (126, 92, 60), 7)
        d = self.d
        d.ellipse((x0 + 5, y0 + 8, x0 + 21, y0 + 24), fill=(132, 132, 136), outline=(84, 84, 90))   # the grindstone
        d.ellipse((x0 + 11, y0 + 14, x0 + 15, y0 + 18), fill=(70, 66, 66))
        d.line((x0 + 6, y1 - 14, x0 + 22, y1 - 17), fill=(186, 190, 196), width=2)
        d.rectangle((x0 + 4, y1 - 15, x0 + 8, y1 - 12), fill=(98, 62, 40))

    def a_sacks(self, x0, y0, x1, y1):
        for k, x in enumerate(range(x0 + 1, x1 - 8, 11)):
            c = shade((168, 140, 98), 1 - k * 0.06)
            self.d.ellipse((x, y0 - 2, x + 13, y1 - 1), fill=c, outline=shade(c, 0.55))
            self.d.rectangle((x + 4, y0 - 5, x + 9, y0), fill=shade(c, 0.8))

    def a_shelf(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 2, x1 - 1, y1 - 1, (112, 78, 52), 9)
        d = self.d
        for row in (y0 - 5, y0 + 4):
            for k, x in enumerate(range(x0 + 4, x1 - 8, 7)):
                c = ((176, 74, 58), (206, 160, 70), (112, 146, 84), (150, 100, 130), (196, 182, 150))[(k + row) % 5]
                d.rectangle((x, row, x + 4, row + 5), fill=c)
                d.line((x, row, x + 4, row), fill=(216, 212, 200))

    def a_sideboard(self, x0, y0, x1, y1):
        self.box(x0, y0 + 2, x1, y1, (124, 82, 54), 9)
        d = self.d
        for x in range(x0 + 15, x1 - 4, 16):
            d.line((x, y0 + 5, x, y1 - 2), fill=(76, 50, 36))
        for k, x in enumerate(range(x0 + 8, x1 - 6, 12)):
            d.ellipse((x - 3, y0 - 6, x + 3, y0), fill=(204, 208, 212), outline=(140, 144, 150))

    def a_clock(self, x0, y0, x1, y1):
        d = self.d
        x0 += 6
        d.rectangle((x0, y0 - 22, x0 + 19, y1 - 1), fill=(104, 66, 44), outline=(62, 40, 30))
        d.polygon(((x0 - 1, y0 - 22), (x0 + 9, y0 - 28), (x0 + 20, y0 - 22)), fill=(122, 80, 54))
        d.ellipse((x0 + 3, y0 - 19, x0 + 16, y0 - 6), fill=(232, 224, 200), outline=(84, 60, 42))
        d.line((x0 + 9, y0 - 12, x0 + 9, y0 - 17), fill=(50, 40, 40))
        d.line((x0 + 9, y0 - 12, x0 + 13, y0 - 11), fill=(50, 40, 40))
        d.rectangle((x0 + 5, y0 - 3, x0 + 14, y1 - 4), fill=(62, 42, 34))
        d.ellipse((x0 + 7, y0 + 4, x0 + 12, y0 + 9), fill=(214, 172, 74))

    def a_radio(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 5, x1 - 1, y1 - 1, (112, 78, 56), 4)
        d = self.d
        d.rounded_rectangle((x0 + 5, y0 - 12, x1 - 6, y0 + 4), radius=4, fill=(150, 96, 62), outline=(84, 54, 38))
        d.ellipse((x0 + 8, y0 - 9, x0 + 17, y0 + 1), fill=(74, 58, 50), outline=(186, 150, 100))
        d.rectangle((x0 + 19, y0 - 8, x1 - 9, y0 - 5), fill=(236, 206, 128))

    def a_hay(self, x0, y0, x1, y1):
        for k, x in enumerate(range(x0, x1 - 8, T)):
            self.box(x + 1, y0 + 4, x + T - 1, y1 - 1, (204, 170, 84), 7)
            self.d.line((x + 5, y0 - 3, x + 5, y1 - 2), fill=(150, 98, 58))
            self.d.line((x + 11, y0 - 3, x + 11, y1 - 2), fill=(150, 98, 58))
        self.box(x0 + 9, y0 - 6, x0 + 9 + T - 2, y0 + 5, (212, 180, 96), 6)

    def a_wheel(self, x0, y0, x1, y1):
        d, cx, cy = self.d, x0 + 13, y0 + 6
        d.ellipse((cx - 11, cy - 11, cx + 11, cy + 10), outline=(108, 78, 54), width=3)
        for k in range(3):
            a = k * math.pi / 3 + 0.3
            d.line((cx - math.cos(a) * 9, cy - math.sin(a) * 9, cx + math.cos(a) * 9, cy + math.sin(a) * 9),
                   fill=(108, 78, 54), width=2)
        d.rectangle((x1 - 8, y0 + 2, x1 - 2, y1 - 2), fill=(76, 84, 92), outline=(44, 48, 54))

    def a_window(self, x0, y0, x1, y1):
        d = self.d
        d.rectangle((x0 + 1, y0 - 9, x1 - 2, y1 - 3), fill=(86, 118, 128), outline=(214, 216, 206))
        d.line(((x0 + x1) // 2, y0 - 9, (x0 + x1) // 2, y1 - 3), fill=(214, 216, 206))
        d.rectangle((x0 - 1, y1 - 3, x1, y1 - 1), fill=(188, 188, 178))

    def a_nests(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 3, x1 - 1, y1 - 1, (118, 84, 56), 9)
        d = self.d
        for x in range(x0 + 4, x1 - 8, 15):
            d.rectangle((x, y0 - 3, x + 11, y1 - 4), fill=(62, 44, 34))
            d.ellipse((x, y1 - 12, x + 11, y1 - 5), fill=(198, 164, 88))
            for k in (3, 7):
                d.ellipse((x + k - 2, y1 - 13, x + k + 2, y1 - 8), fill=(238, 226, 204))

    def a_trough(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 5, x1 - 1, y1 - 2, (112, 82, 56), 5)
        self.d.rectangle((x0 + 5, y0 + 2, x1 - 6, y0 + 8), fill=(206, 176, 96), outline=(70, 50, 36))

    def a_scales(self, x0, y0, x1, y1):
        self.box(x0 + 1, y0 + 4, x1 - 1, y1 - 1, (118, 84, 56), 6)
        d, cx = self.d, (x0 + x1) // 2
        d.rectangle((cx - 1, y0 - 12, cx + 1, y0), fill=(150, 124, 70))
        d.line((cx - 10, y0 - 10, cx + 10, y0 - 13), fill=(196, 164, 92), width=2)
        for x, y in ((cx - 10, y0 - 5), (cx + 10, y0 - 8)):
            d.ellipse((x - 5, y - 1, x + 5, y + 3), fill=(210, 180, 104), outline=(130, 104, 56))
        d.ellipse((cx - 14, y0 - 9, cx - 6, y0 - 3), fill=(236, 232, 222))

    def a_line(self, x0, y0, x1, y1):
        d = self.d
        d.line((x0, y0 - 8, x1, y0 - 8), fill=(210, 204, 190))
        for k, x in enumerate(range(x0 + 3, x1 - 10, 12)):
            c = ((196, 204, 210), (176, 92, 84), (92, 122, 168), (214, 190, 126))[k % 4]
            d.rectangle((x, y0 - 8, x + 8, y0 + 4 + k % 2 * 3), fill=c)
            d.line((x, y0 - 8, x + 8, y0 - 8), fill=shade(c, 0.7))
        self.box(x0 + 2, y0 + 10, x1 - 2, y1, (142, 118, 84), 2)

    def a_fuses(self, x0, y0, x1, y1):
        d = self.d
        d.rectangle((x0 + 2, y0 - 12, x1 - 3, y1 - 4), fill=(96, 104, 108), outline=(48, 52, 56))
        d.rectangle((x0 + 4, y0 - 10, x1 - 5, y0 - 1), fill=(58, 62, 66))
        for k in range(3):
            d.rectangle((x0 + 5 + k * 2, y0 - 9 + k, x0 + 6 + k * 2, y0 - 3), fill=(222, 176, 66))
        d.polygon(((x0 + 8, y0 + 1), (x0 + 5, y0 + 6), (x0 + 8, y0 + 6), (x0 + 7, y0 + 10), (x0 + 11, y0 + 4),
                   (x0 + 8, y0 + 4)),
                  fill=(238, 202, 70))

    # -- somewhere to hide, and the tunnels ----------------------------------------------------------------------------
    def a_haystack(self, x0, y0, x1, y1):
        d = self.d
        d.ellipse((x0 - 1, y1 - 6, x1, y1 + 1), fill=(28, 22, 20))
        d.pieslice((x0 - 1, y0 - 8, x1, y1 + 12), 180, 360, fill=(196, 160, 76), outline=(126, 98, 46))
        d.rectangle((x0, y1 - 7, x1 - 1, y1 - 3), fill=(196, 160, 76))
        d.ellipse((x0, y1 - 7, x1 - 1, y1 - 1), fill=(176, 142, 66))
        for _ in range(18):
            x, y = x0 + self.rng.randrange(1, 14), y0 - 3 + self.rng.randrange(11)
            d.line((x, y, x + self.rng.randrange(-3, 4), y + self.rng.randrange(1, 4)),
                   fill=self.rng.choice(((224, 192, 106), (164, 130, 58))))

    def a_barrel(self, x0, y0, x1, y1):
        self.round_thing(x0 + 1, y0 - 3, x1 - 1, y1, (146, 100, 62), (y0 + 3, y1 - 6))

    def a_crate(self, x0, y0, x1, y1):
        self.box(x0, y0 + 4, x1, y1, (158, 116, 72), 8)
        d = self.d
        d.rectangle((x0 + 2, y1 - 9, x1 - 3, y1 - 3), outline=(98, 70, 44))
        d.line((x0 + 2, y0 + 2, x1 - 3, y0 + 2), fill=(108, 78, 48))

    def a_bush(self, x0, y0, x1, y1):
        d = self.d
        d.ellipse((x0 - 1, y1 - 6, x1, y1 + 1), fill=(22, 30, 24))
        for k, (a, b, r) in enumerate(((4, 9, 6), (11, 9, 6), (8, 4, 7), (5, 3, 4), (11, 3, 4))):
            c = shade((74, 122, 66), 0.85 + k * 0.07)
            d.ellipse((x0 + a - r, y0 + b - r, x0 + a + r, y0 + b + r), fill=c)
        for _ in range(9):
            x, y = x0 + self.rng.randrange(1, 14), y0 - 2 + self.rng.randrange(13)
            d.point((x, y), fill=(136, 184, 104))

    def a_pot(self, x0, y0, x1, y1):
        d = self.d
        d.ellipse((x0 + 1, y1 - 5, x1 - 2, y1), fill=(26, 22, 22))
        d.polygon(((x0 + 1, y0 + 2), (x1 - 2, y0 + 2), (x1 - 4, y1 - 2), (x0 + 3, y1 - 2)), fill=(168, 92, 62),
                  outline=(104, 54, 38))
        d.rectangle((x0, y0 - 1, x1 - 1, y0 + 3), fill=(190, 108, 74), outline=(104, 54, 38))
        for k, (a, b) in enumerate(((-4, -9), (0, -12), (4, -9), (-6, -5), (6, -5))):
            cx = (x0 + x1) // 2
            d.line((cx, y0 - 1, cx + a, y0 + b), fill=LEAF_DARK)
            d.ellipse((cx + a - 3, y0 + b - 2, cx + a + 3, y0 + b + 2), fill=shade(LEAF, 0.85 + k % 3 * 0.1))

    def a_cupboard(self, x0, y0, x1, y1):
        d = self.d
        d.rectangle((x0 + 1, y0 - 15, x1 - 2, y1 - 1), fill=(118, 78, 52), outline=(66, 44, 32))
        d.rectangle((x0, y0 - 17, x1 - 1, y0 - 14), fill=(140, 96, 64), outline=(66, 44, 32))
        d.line(((x0 + x1) // 2, y0 - 13, (x0 + x1) // 2, y1 - 2), fill=(66, 44, 32))
        for x in (x0 + 5, x1 - 7):
            d.rectangle((x, y0 - 3, x + 1, y0), fill=(220, 184, 98))

    def a_chest(self, x0, y0, x1, y1):
        self.box(x0, y0 + 5, x1, y1, (136, 84, 50), 8, 1)
        d = self.d
        d.rectangle((x0 + 6, y0 + 4, x0 + 9, y0 + 9), fill=(222, 184, 88))
        d.line((x0 + 1, y0 + 5, x1 - 2, y0 + 5), fill=(80, 50, 34))

    def a_basket(self, x0, y0, x1, y1):
        self.round_thing(x0 + 1, y0 + 1, x1 - 1, y1, (190, 156, 104), (y0 + 8, y0 + 11))
        d = self.d
        d.ellipse((x0 + 3, y0 - 2, x1 - 4, y0 + 5), fill=(214, 220, 226))
        d.ellipse((x0 + 6, y0 - 4, x1 - 3, y0 + 2), fill=(126, 150, 186))

    def hole(self, x, y):
        """A mole's tunnel: a dark mouth in a ring of earth."""
        d = self.d
        d.ellipse((x - 1, y + 1, x + T, y + T - 1), fill=(98, 72, 50))
        for k in range(12):
            a = k * math.pi / 6
            px, py = x + 7.5 + math.cos(a) * 7, y + 8 + math.sin(a) * 5.5
            d.ellipse((px - 2, py - 2, px + 2, py + 1), fill=shade((122, 90, 62), 0.85 + (k * 5 % 4) * 0.1))
        d.ellipse((x + 2, y + 4, x + T - 4, y + T - 4), fill=(20, 14, 16))


def paint(house):
    """The farmhouse by lantern light, and by moonlight (two pictures, T pixels to a tile)."""
    from PIL import Image
    lit = Painter(house).paint()
    dark = lit.convert("L").convert("RGB")
    dark = Image.blend(lit, dark, 0.55)
    dark = Image.merge("RGB", [ch.point([int(v * k) for v in range(256)]) for ch, k in zip(dark.split(), MOON)])
    return lit, dark


# ---- the potatoes ----------------------------------------------------------------------------------------------------
BIG = 6                          # they're drawn this many times bigger, and made smaller, so their edges are smooth
SPUD = (22, 30)                  # a potato's picture, across and down: its feet are at the middle of its foot


def potato(colour, step=0, rotten=False, ghost=False, face=1, px=1):
    """One of them: in overalls of its colour, standing (step 0) or walking (1, 2). px: that many times the size, drawn
    as finely."""
    from PIL import Image, ImageDraw
    k = max(BIG, math.ceil(3 * px))
    W, H = SPUD
    img = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    skin, dark, light = (ROT, ROT_DARK, ROT_LIGHT) if rotten else (SKIN, SKIN_DARK, SKIN_LIGHT)
    cloth = HUES.get(colour, HUES["Blue"])

    def oval(x0, y0, x1, y1, c, line=None):
        d.ellipse((x0 * k, y0 * k, x1 * k, y1 * k), fill=c, outline=line, width=k // 2 if line else 0)
    edge = shade(cloth, 0.42)
    lift = (0, 1.6, 0)[step], (0, 0, 1.6)[step]
    for n, x in enumerate((6.6, 12.4)):                # its feet
        oval(x, 25.6 - lift[n], x + 5, 29.2 - lift[n], (58, 44, 40))
    oval(3.2, 7.2, 19.0, 27.4, skin, dark)             # itself: a little wider at the foot
    oval(4.6, 8.2, 11.6, 17.0, light)
    oval(4.2, 8.6, 18.2, 26.6, skin)
    mask = Image.new("L", img.size, 0)                 # its overalls: the lower half of it, and two straps
    m = ImageDraw.Draw(mask)
    m.ellipse((3.0 * k, 7.0 * k, 19.2 * k, 27.6 * k), fill=255)
    m.rectangle((0, 0, W * k, 17.4 * k), fill=0)
    d.bitmap((0, 0), mask, fill=cloth + (255,))
    for x in (6.4, 13.6):
        d.rectangle((x * k, 13.8 * k, (x + 2.2) * k, 18 * k), fill=cloth + (255,))
    d.rectangle((6.4 * k, 16.4 * k, 15.8 * k, 18.4 * k), fill=cloth + (255,))
    d.line((6.4 * k, 16.4 * k, 15.8 * k, 16.4 * k), fill=shade(cloth, 1.25) + (255,), width=k // 2)
    for x in (7.5, 14.7):
        oval(x - 0.6, 16.9, x + 0.6, 18.1, shade(cloth, 1.5))
    d.arc((3.2 * k, 7.2 * k, 19.0 * k, 27.4 * k), 20, 160, fill=edge + (255,), width=k // 2)
    look = 0.9 * face
    for x in (8.2, 13.2):                              # its eyes
        oval(x - 1.25 + look, 10.2, x + 1.25 + look, 13.6, (44, 32, 34) if not rotten else (120, 32, 30))
        oval(x - 0.2 + look, 10.7, x + 0.7 + look, 11.7, (250, 244, 232))
    for x, y in ((5.8, 13.8), (16.0, 10.2), (11.3, 14.6)):   # a potato's eyes
        oval(x - 0.5, y - 0.35, x + 0.5, y + 0.35, dark)
    if rotten:
        for x, y, r in ((16.2, 12.6, 1.3), (6.0, 10.6, 1.0), (14.8, 8.8, 0.9)):
            oval(x - r, y - r, x + r, y + r, (86, 82, 58))
    for a, b, c in ((-3.2, -4.6, LEAF_DARK), (3.0, -4.9, LEAF), (0.2, -6.2, shade(LEAF, 1.12))):   # its sprout
        cx, cy = 11.1, 7.8
        d.line((cx * k, cy * k, (cx + a * 0.6) * k, (cy + b * 0.6) * k), fill=LEAF_DARK, width=int(0.8 * k))
        oval(cx + a - 1.7, cy + b - 0.9, cx + a + 1.7, cy + b + 1.3, c)
    img = img.resize((round(W * px), round(H * px)), Image.LANCZOS)
    if ghost:
        pale = Image.new("RGBA", SPUD, (214, 226, 240, 255))
        pale.putalpha(img.getchannel("A").point(lambda v: int(v * 0.5)))
        img = Image.blend(img, Image.composite(pale, Image.new("RGBA", SPUD, (0, 0, 0, 0)), pale), 0.6)
    return img


def mashed(colour):
    """One that's been mashed: a mound of it, its sprout, and a scrap of its overalls."""
    from PIL import Image, ImageDraw
    k, W, H = BIG, 26, 18
    img = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cloth = HUES.get(colour, HUES["Blue"])

    def oval(x0, y0, x1, y1, c):
        d.ellipse((x0 * k, y0 * k, x1 * k, y1 * k), fill=c)
    oval(1, 9.5, 25, 17.5, (40, 30, 30, 120))
    oval(1.5, 7.5, 24.5, 16.5, MASH_DARK)
    for x, y, r in ((6.5, 10, 4.6), (12.5, 7.6, 5.4), (18.8, 10, 4.4), (12.5, 11.4, 5)):
        oval(x - r, y - r * 0.8, x + r, y + r * 0.8, MASH)
    for x, y, r in ((10.6, 5.4, 1.7), (17.4, 7.6, 1.3), (6, 8.2, 1.2)):
        oval(x - r, y - r * 0.7, x + r, y + r * 0.7, (250, 238, 202))
    d.polygon([(x * k, y * k) for x, y in ((15.5, 11.2), (22.4, 9.8), (23.6, 13.6), (17.2, 15.2))], fill=cloth,
              outline=shade(cloth, 0.5))
    oval(18.6, 11.4, 20, 12.8, shade(cloth, 1.5))
    d.line((9.6 * k, 5.4 * k, 8.4 * k, 1.8 * k), fill=LEAF_DARK, width=k)
    oval(5.2, 0.6, 9.0, 2.8, LEAF)
    oval(8.2, 0.2, 11.6, 2.2, LEAF_DARK)
    return img.resize((W, H), Image.LANCZOS)


def rotten_card(size, fine=1):
    """Rotten's picture in the Games list, as Snake has its own: three of them by lamplight, one of them not what it
    seems, on a card like the apps' (fine: size is that many times the card's: fine.py)."""
    from PIL import Image, ImageDraw
    from .home import mix, tile_tint
    S = size * 2
    pic = Image.new("RGB", (S, S), NIGHT)
    glow = Image.new("L", (S // 4, S // 4), 0)         # (the lamplight, worked out small: it's soft anyway)
    d, r = ImageDraw.Draw(glow), S // 4
    for k in range(r, 0, -1):
        f = k / r
        d.ellipse((r * 0.5 - k * 0.62, r * 0.6 - k * 0.62, r * 0.5 + k * 0.62, r * 0.6 + k * 0.62),
                  fill=int(190 * (1 - f) ** 0.8))
    pic.paste((150, 108, 58), (0, 0), glow.resize((S, S), Image.BILINEAR))
    them = (("Teal", 0.24, 0.70, 0.52, False), ("Purple", 0.77, 0.70, 0.52, True), ("Blue", 0.5, 0.92, 0.68, False))
    for colour, x, foot, tall, bad in them if size >= 64 * fine else (("Blue", 0.5, 0.97, 0.88, False),):
        q = potato(colour, rotten=bad, face=-1 if x > 0.6 else 1, px=S * tall / SPUD[1])
        pic.paste(q, (int(S * x - q.width / 2), int(S * foot - q.height)), q)
    shape = Image.new("L", (S, S), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.23), fill=255)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(pic, (0, 0), shape)
    edge = mix((66, 72, 84), tile_tint("Games"), 0.5)
    ImageDraw.Draw(out).rounded_rectangle((1, 1, S - 2, S - 2), radius=int(S * 0.23), outline=edge + (255,),
                                          width=2 * fine)
    return out.resize((size, size), Image.LANCZOS)


# ---- what one can see ------------------------------------------------------------------------------------------------
RAYS = 96                        # rays of its lantern, all round


class Lantern:
    """How far one of them sees, from where it is: as far as its light goes, or a wall."""

    def __init__(self, house):
        self.house = house
        self.glow = {}                                 # a radius in pixels -> its light, brightest in the middle
        self.turns = [(math.cos(2 * math.pi * k / RAYS), math.sin(2 * math.pi * k / RAYS)) for k in range(RAYS)]

    def ends(self, x, y, far):
        """Where each ray stops, in tiles: a little way into the wall it comes to (so that's lit too)."""
        clear, out = self.house.clear, []
        for cx, cy in self.turns:
            d, step = 0.4, 0.34
            while d < far:
                if not clear[int(y + cy * d) * WIDE + int(x + cx * d)]:
                    d = min(far, d + (1.0 if cy < -0.25 else 0.5))
                    break
                d += step
            else:
                d = far
            out.append((x + cx * d, y + cy * d))
        return out

    def light(self, size, x, y, far, at):
        """Its light on a picture of that size: 0 (none) to 255. x, y, far: in tiles; at: the picture's top left
        corner, in the farmhouse's pixels. Worked out at a quarter of the size: its edges come out soft."""
        from PIL import Image, ImageChops, ImageDraw
        q = 4
        w, h = (size[0] + q - 1) // q, (size[1] + q - 1) // q
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon([((a * T - at[0]) / q, (b * T - at[1]) / q) for a, b in self.ends(x, y, far)],
                                     fill=255)
        r = max(2, int(far * T / q))
        glow = self.glow.get(r)
        if glow is None:
            glow = Image.new("L", (2 * r + 1, 2 * r + 1), 0)
            d = ImageDraw.Draw(glow)
            for k in range(r, 0, -1):
                f = k / r
                d.ellipse((r - k, r - k, r + k, r + k), fill=int(255 * min(1.0, (1 - f) * 2.6) ** 0.75))
            self.glow[r] = glow
        round_ = Image.new("L", (w, h), 0)
        round_.paste(glow, (int((x * T - at[0]) / q) - r, int((y * T - at[1]) / q) - r))
        return ImageChops.multiply(mask, round_).resize((w * q, h * q), Image.BILINEAR).crop((0, 0, size[0], size[1]))
