"""Drawing for the pages shown while a computer or a TV's controlled (screens/mouse.py): words in Barlow, rounded boxes
with smooth corners, little arrows, a button's cap. Places and sizes are for a 640 x 480 screen and grow with a bigger
one; it draws on the menus' picture (or a finely drawn one, fine.py)."""
import math

from .theme import bundled_font, FONT, FONT_BOLD

COAL, SLATE, CAP, RIM = (12, 12, 13), (21, 21, 23), (31, 31, 34), (52, 52, 58)   # the page, a bar, a button, a line
CHALK, SOFT, ASH, FAINT = (240, 238, 233), (201, 198, 192), (155, 153, 149), (92, 90, 87)   # words, less and less
LIT, LIT_INK, LIT_SOFT = (226, 59, 52), (255, 255, 255), (255, 217, 214)   # what's pressed or picked, and its words
CAPS_SAID = {"up": "▲", "down": "▼", "left": "◀", "right": "▶", "select": "SEL"}   # a button, on its cap
ARROWS = {"▲": 0, "▶": 270, "▼": 180, "◀": 90}         # ...its little arrow: the up one turned this far
PEN_FONTS = {"small": ("Barlow-Medium.ttf", 16), "text": ("Barlow-Medium.ttf", 19), "bold": ("Barlow-SemiBold.ttf", 19),
             "head": ("Barlow-SemiBold.ttf", 21), "big": ("Barlow-SemiBold.ttf", 31), "key": ("Barlow-Medium.ttf", 21)}
OTHER_FONT = "⌫✓⚡"                                     # letters Barlow hasn't: DejaVu's
SMOOTH = 4                                             # a corner's drawn this many times bigger, then made small


class Pen:
    """Draws on one picture after another (on), all of one size."""

    def __init__(self, w, h):
        from .fine import quick_font
        from PIL import ImageFont
        self.s = min(w / 640, h / 480)                 # the menus' pixels to each of this page's (a 1.69 inch LCD's
        if self.s < 1:                                 # are half of its own already: no smaller than that)
            self.s = min(1.0, w / 480, h / 440)
        self.w, self.h = w / self.s, h / self.s
        basic = ImageFont.Layout.BASIC if hasattr(ImageFont, "Layout") else ImageFont.LAYOUT_BASIC
        self.fonts, self.caps, self.others = {}, {}, {}
        for name, (file, size) in PEN_FONTS.items():
            instead = FONT_BOLD if "SemiBold" in file else FONT
            size = max(7, round(size * self.s))
            self.fonts[name] = font = quick_font(bundled_font(file, instead), size, layout_engine=basic)
            self.caps[name] = -font.getbbox("H", anchor="ls")[1]   # (how tall a capital is)
            self.others[name] = quick_font(FONT, round(size * 0.9))
        self.img = self.d = None
        self.masks = {}

    def on(self, img):
        from .fine import ImageDraw
        self.img, self.d = img, ImageDraw.Draw(img)
        return self

    def u(self, v):
        """A size of this page's, in the menus' pixels."""
        return int(v * self.s + 0.5)

    def place(self, rect):
        """Where a box of this page's is, in the menus' pixels: (x, y, wide, high)."""
        x, y, w, h = rect
        x0, y0 = self.u(x), self.u(y)
        return x0, y0, self.u(x + w) - x0, self.u(y + h) - y0

    # -- shapes ----------------------------------------------------------------------------------------------------
    def fill(self, x, y, w, h, colour):
        if w > 0 and h > 0:
            self.d.rectangle((x, y, x + w - 1, y + h - 1), fill=colour)

    def mask(self, key, w, h, paint):
        """A shape to draw through, its edges smooth: paint draws it SMOOTH times bigger. Kept."""
        from PIL import Image, ImageDraw
        from .fine import made_fine
        fine = getattr(self.d, "s", 1)
        got = self.masks.get((key, w, h, fine))
        if got is None:
            k = SMOOTH * fine
            big = Image.new("L", (w * k, h * k), 0)
            paint(ImageDraw.Draw(big), w * k, h * k)
            got = self.masks[(key, w, h, fine)] = made_fine(big.reduce(SMOOTH), fine)
        return got

    def box(self, x, y, w, h, r, colour, edge=None, thick=1):
        """A rounded box, with a line round it if edge is a colour."""
        if w <= 0 or h <= 0:
            return
        if edge is not None:
            self.box(x, y, w, h, r, edge)
            self.box(x + thick, y + thick, w - 2 * thick, h - 2 * thick, r - thick, colour)
            return
        r = max(0, min(int(r), w // 2, h // 2))
        self.fill(x, y + r, w, h - 2 * r, colour)
        if not r:
            return
        self.fill(x + r, y, w - 2 * r, r, colour)
        self.fill(x + r, y + h - r, w - 2 * r, r, colour)
        for i, (cx, cy) in enumerate(((0, 0), (w - r, 0), (w - r, h - r), (0, h - r))):
            left, top = i in (0, 3), i in (0, 1)
            self.d.bitmap((x + cx, y + cy), self.mask(("corner", i), r, r, lambda d, a, b: d.ellipse(
                (0 if left else -a, 0 if top else -b, 2 * a - 1 if left else a - 1, 2 * b - 1 if top else b - 1),
                fill=255)), fill=colour)

    def disc(self, cx, cy, r, colour):
        self.d.bitmap((cx - r, cy - r), self.mask("disc", 2 * r, 2 * r, lambda d, a, b: d.ellipse(
            (0, 0, a - 1, b - 1), fill=255)), fill=colour)

    def arrow(self, cx, cy, size, way, colour):
        """A little filled arrow, size across, its middle at cx, cy."""
        def paint(d, a, b):
            turn, half = math.radians(ARROWS[way]), a / 2
            points = [(0, -0.42), (0.5, 0.42), (-0.5, 0.42)]
            d.polygon([(half + a * (x * math.cos(turn) + y * math.sin(turn)),
                        half + a * (y * math.cos(turn) - x * math.sin(turn))) for x, y in points], fill=255)
        size = max(4, size)
        self.d.bitmap((cx - size // 2, cy - size // 2), self.mask(("arrow", way), size, size, paint), fill=colour)

    # -- words -----------------------------------------------------------------------------------------------------
    def wide(self, words, font="text"):
        """How wide some words are."""
        if words and all(c in ARROWS for c in words):
            return self.u(13) * len(words)
        return math.ceil((self.others if words in OTHER_FONT else self.fonts)[font].getlength(words)) if words else 0

    def fit(self, words, font, room):
        """Words cut short with … where they're wider than room."""
        if self.wide(words, font) <= room:
            return words
        while words and self.wide(words.rstrip() + "…", font) > room:
            words = words[:-1]
        return words.rstrip() + "…" if words else ""

    def text(self, x, mid, words, font="text", colour=CHALK, align="l", room=None):
        """Words, a capital's middle at the height mid. align: x is their left ("l"), right ("r") or middle ("c").
        How wide they are."""
        if room is not None:
            words = self.fit(words, font, room)
        if not words:
            return 0
        wide = self.wide(words, font)
        x -= {"r": wide, "c": wide / 2}.get(align, 0)
        if all(c in ARROWS for c in words):
            step = self.u(13)
            for i, c in enumerate(words):
                self.arrow(int(x + step * i + step / 2), mid, self.u(10), c, colour)
        elif words in OTHER_FONT:
            self.d.text((x + wide / 2, mid), words, font=self.others[font], fill=colour, anchor="mm")
        else:
            self.d.text((round(x), mid + (self.caps[font] + 1) // 2), words, font=self.fonts[font], fill=colour,
                        anchor="ls")
        return wide

    def cap_wide(self, name):
        """How wide a small cap is."""
        return max(self.u(24), self.wide(CAPS_SAID.get(name, name), "small") + self.u(14))

    def cap(self, x, mid, name, on=False, align="l", small=False):
        """A button's name in its rounded cap (small: along the bottom). How wide it is."""
        w = self.cap_wide(name) if small else self.u(54)
        name = CAPS_SAID.get(name, name)
        font = "small" if small or len(name) > 3 else "bold"
        h = self.u(24 if small else 30)
        x = x - w if align == "r" else x
        self.box(x, mid - h // 2, w, h, h // 2 if small else self.u(8), LIT if on else CAP)
        self.text(x + w // 2, mid, name, font, LIT_INK if on else CHALK, "c")
        return w
