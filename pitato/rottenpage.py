"""Rotten's page (the Games tab: rotten.py has the game, rottenplay.py one Pietato's part in it, rottenlook.py the
pictures): who's playing and how, then the night, a meeting, and who won. screens/rotten.py says what's on it (rows,
part, crowd...), and has its buttons and its sounds.

The farmhouse is cut out of its two pictures and laid together small, then shown two or three times that size; the words
over it are pictures too, kept. The pages between (who you are, a meeting, how it ended) are drawn when something on
them changes, and kept as they are till then."""
import collections
import math
import threading
import time

from .rotten import BREATH, farmhouse, FUSES, HIGH, in_room, ROOMS, SKIP, WIDE, words
from .rottenlook import (CARD, DEEP, EDGE, FAINT, GLOW, HUES, INK, Lantern, mashed, NIGHT, paint, potato, RED, shade,
                         SICK,
                         SOFT, SPUD, T)
from .rottenplay import JOB, WAYS
from .sims import Sim
from .theme import co_mix, FONT_UI, FONT_UI_BOLD

PADS = {"A": (224, 84, 78), "B": (222, 222, 226), "X": (226, 122, 172), "Y": (226, 180, 70)}   # as the menus have them
KEPT = 400                       # small pictures (words, potatoes) kept, at most
FARM = {}                        # the farmhouse, painted: one for every page ("house", "lit", "dark")


class Rotten(Sim):
    """Rotten, on one Pietato's screen."""
    key = "rotten"
    blurb = "One or two of you are rotten, and nobody knows who. Do your jobs, hide, and find them out."
    whole = True                        # (the whole screen, always)
    backdrop = NIGHT

    def __init__(self, w, h, rng=None, values=None):
        super().__init__(w, h, rng, values)
        self.fonts, self.kept = {}, {}
        self.page = (None, None, [])                   # a page that seldom changes, kept: (what's on it, it, its taps)
        self.painter = None
        self.moved_at = time.monotonic()
        self.taps = []
        self.settle()

    @property
    def paced(self):
        """Only the night's a moving picture: the pages between are drawn a few times a second."""
        return self.part is None or self.part.phase() != "night"

    def frame_in(self, wall):
        return 0.2

    def settle(self):
        """Nobody's playing: what screens/rotten.py says of it, from the start."""
        self.part = None                               # this one's part, while there's a game
        self.rows, self.row, self.top = [], 0, 0       # who's playing: [(words, value, what it is, colour, dim)...]
        self.crowd = []                                # ...the ones that are in: [(name, colour)]
        self.lead, self.host, self.words = True, "", ""   # this one's starting it; who is, if not; a line at the top
        self.card, self.card_rows = None, []           # START's card: the row picked, [(words, value)]
        self.notice, self.notice_till = "", 0.0        # something that's just happened, in words

    # -- the farmhouse: painted once, on a thread of its own (a second, on a Pi Zero) ----------------------------------
    def farm(self, wait=True):
        """The farmhouse and its pictures; or, not to wait for them (wait: False), None till they're there."""
        if "lantern" not in FARM:
            if self.painter is None or not self.painter.is_alive():
                self.painter = threading.Thread(target=self.paint_it, daemon=True, name="rotten-farm")
                self.painter.start()
            if not wait:
                return None
            self.painter.join()
        return FARM["house"]

    @staticmethod
    def paint_it():
        house = farmhouse()
        lit, dark = paint(house)
        FARM.update(house=house, lit=lit, dark=dark, lantern=Lantern(house))

    def refit(self, w, h):
        self.w, self.h = w, h
        self.kept, self.page = {}, (None, None, [])

    def font(self, size, bold=False):
        key = (size, bold)
        if key not in self.fonts:
            from PIL import ImageFont
            from .fine import quick_font               # (one that keeps the words it's drawn: they come again)
            try:
                basic = ImageFont.Layout.BASIC if hasattr(ImageFont, "Layout") else ImageFont.LAYOUT_BASIC
                self.fonts[key] = quick_font(FONT_UI_BOLD if bold else FONT_UI, size, layout_engine=basic)
            except OSError:
                self.fonts[key] = ImageFont.load_default()
        return self.fonts[key]

    # -- shapes the pages share ----------------------------------------------------------------------------------------
    @staticmethod
    def arrow(d, cx, cy, way, r, c):
        x, y = WAYS[way]
        d.polygon([(cx + x * r, cy + y * r), (cx - x * r * 0.6 + y * r * 0.9, cy - y * r * 0.6 + x * r * 0.9),
                   (cx - x * r * 0.6 - y * r * 0.9, cy - y * r * 0.6 - x * r * 0.9)], fill=c)

    @staticmethod
    def tick_mark(d, cx, cy, c=SICK, k=1.0):
        d.line([(cx - 5 * k, cy), (cx - 1.5 * k, cy + 4 * k), (cx + 5 * k, cy - 4 * k)], fill=c, width=max(2,
                int(2.5 * k)))

    def pad(self, d, cx, cy, name, r=11):
        """One of the controller's buttons."""
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=PADS.get(name, INK))
        d.text((cx, cy), name, font=self.font(max(11, int(r * 1.25)), True), fill=DEEP, anchor="mm")

    @staticmethod
    def gauge(d, box, level, c, low=None, high=None):
        x0, y0, x1, y1 = box
        r = (y1 - y0) / 2
        d.rounded_rectangle(box, radius=r, fill=DEEP, outline=EDGE, width=2)
        if low is not None:
            d.rectangle((x0 + (x1 - x0) * low, y0 + 2, x0 + (x1 - x0) * high, y1 - 2), fill=(70, 98, 66))
        if level > 0.02:
            x = x0 + 3 + (x1 - x0 - 6) * level
            d.rounded_rectangle((x0 + 3, y0 + 4, max(x0 + 3 + 2 * r - 8, x), y1 - 4), radius=max(1, r - 4), fill=c)
        if low is not None:
            for f in (low, high):
                x = x0 + (x1 - x0) * f
                d.line((x, y0 + 1, x, y1 - 1), fill=SICK, width=2)

    @staticmethod
    def egg(d, cx, cy, r, good, first):
        """Something to be sorted: a good one, or one with a crack across it."""
        c = (222, 206, 170) if good else (150, 132, 104)
        d.ellipse((cx - r * 0.82, cy - r, cx + r * 0.82, cy + r), fill=c, outline=shade(c, 0.6), width=2)
        d.ellipse((cx - r * 0.45, cy - r * 0.6, cx - r * 0.1, cy - r * 0.15), fill=shade(c, 1.12))
        if not good:
            d.line([(cx - r * 0.7, cy - r * 0.1), (cx - r * 0.25, cy + r * 0.2), (cx + r * 0.1, cy - r * 0.2),
                    (cx + r * 0.7, cy + r * 0.15)], fill=(62, 48, 40), width=3 if first else 2)

    def keep(self, key, pic):
        if len(self.kept) >= KEPT:
            self.kept.clear()
        self.kept[key] = pic
        return pic

    def spud(self, colour, k=1, mash=False, step=0, face=1, rotten=False, ghost=False):
        """A potato's picture, k times as big: kept."""
        key = ("spud", colour, k, mash, step, face, rotten, ghost)
        pic = self.kept.get(key)
        if pic is None:
            from PIL import Image
            pic = mashed(colour) if mash else potato(colour, step, rotten, ghost, face)
            if k != 1:
                pic = pic.resize((int(pic.width * k), int(pic.height * k)), Image.NEAREST)
            self.keep(key, pic)
        return pic

    def pill(self, text, button="", c=INK, dim=False):
        """Some words on a rounded card, with the button that does it: a picture, kept."""
        key = ("pill", text, button, c, dim)
        pic = self.kept.get(key)
        if pic is None:
            from .fine import Image, ImageDraw
            f = self.font(15, True)
            w = int(f.getlength(text)) + 24 + (26 if button else 0)
            pic = Image.new("RGBA", (w, 32), (0, 0, 0, 0))
            d = ImageDraw.Draw(pic)
            d.rounded_rectangle((0, 0, w - 1, 31), radius=15, fill=CARD + (232,), outline=EDGE + (255,))
            x = 12
            if button:
                self.pad(d, 18, 16, button, 11)
                x = 36
            d.text((x, 16), text, font=f, fill=FAINT if dim else c, anchor="lm")
            self.keep(key, pic)
        return pic

    def label(self, name, c):
        """A name over a potato: its words with a dark edge, on nothing."""
        key = ("label", name, c)
        pic = self.kept.get(key)
        if pic is None:
            from .fine import Image, ImageDraw
            f = self.font(13, True)
            name = self.fit(name, f, 110)
            pic = Image.new("RGBA", (int(f.getlength(name)) + 8, 18), (0, 0, 0, 0))
            d = ImageDraw.Draw(pic)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
                d.text((4 + dx, 9 + dy), name, font=f, fill=(8, 9, 14, 220), anchor="lm")
            d.text((4, 9), name, font=f, fill=c, anchor="lm")
            self.keep(key, pic)
        return pic

    @staticmethod
    def fit(text, font, width):
        if font.getlength(text) <= width:
            return text
        while len(text) > 1 and font.getlength(text + "…") > width:
            text = text[:-1]
        return text.rstrip() + "…"

    @staticmethod
    def wrap(text, font, width):
        lines, line = [], ""
        for word in text.split():
            more = f"{line} {word}".strip()
            if line and font.getlength(more) > width:
                lines.append(line)
                line = word
            else:
                line = more
        return lines + [line] if line else lines

    # -- each frame ----------------------------------------------------------------------------------------------------
    def update(self, dt):
        now = time.monotonic()                         # (by its own clock: dt's never more than a tenth of a second)
        dt, self.moved_at = min(0.4, now - self.moved_at), now
        self.clock += dt
        if self.part is not None:
            self.part.tick(dt, now)
        return None

    def say(self, text, secs=3.5):
        """Something that's just happened, said over the farmhouse for a moment."""
        self.notice, self.notice_till = text, time.monotonic() + secs

    def draw(self, img, x0, y0):
        self.taps = []
        p = self.part
        phase = p.phase() if p is not None else ""
        if not phase:
            self.whole_page(img, x0, y0, ("lobby", tuple(self.rows), tuple(self.crowd), self.row, self.lead, self.host,
                                          self.words, self.farm(wait=False) is not None), self.lobby)
        elif phase == "night":
            self.night(img, x0, y0)
        elif phase == "roles":
            self.whole_page(img, x0, y0, ("roles", p.n, tuple(p.v["bad"])), self.roles)
        elif phase == "gather":
            m = p.v["meeting"]
            self.whole_page(img, x0, y0, ("gather", m["by"], m["whose"], m["room"]), self.gather)
        elif phase in ("talk", "count"):
            m = p.v["meeting"]
            self.whole_page(img, x0, y0, (phase, p.sel, p.menu is not None and (p.menu_at, len(p.menu)), len(m["says"]),
                                          tuple(m["voted"]), m["mine"], tuple(p.v["lost"]), p.me["alive"],
                                          m.get("out")),
                            self.meeting)
            if phase == "talk":                        # (how long's left)
                from .fine import ImageDraw
                left = max(0, math.ceil(p.v["left"] - (time.monotonic() - p.told_at)))
                ImageDraw.Draw(img).text((x0 + self.w - 18, y0 + 28), str(left), font=self.font(22, True), fill=GLOW,
                                         anchor="rm")
        else:
            self.whole_page(img, x0, y0, ("over", p.v["over"]["won"], self.lead, p.n, self.host), self.over)
        if self.card is not None:
            self.start_card(img, x0, y0)

    def whole_page(self, img, x0, y0, key, draw):
        """A page that changes only now and then: drawn when it does, and kept."""
        from .fine import Image, ImageDraw
        if self.page[0] != key:
            pic = Image.new("RGB", (self.w, self.h), DEEP)
            draw(pic, ImageDraw.Draw(pic))
            self.page = (key, pic, self.taps)
        else:
            self.taps = list(self.page[2])
        img.paste(self.page[1], (x0, y0))

    def start_card(self, img, x0, y0):
        """START's card: what can be done about the game as a whole."""
        from .fine import ImageDraw
        d = ImageDraw.Draw(img)
        w, h = min(360, self.w - 40), 58 + 38 * len(self.card_rows)
        a, b = x0 + (self.w - w) // 2, y0 + (self.h - h) // 2
        d.rounded_rectangle((a - 3, b - 3, a + w + 3, b + h + 3), radius=17, fill=DEEP)
        d.rounded_rectangle((a, b, a + w, b + h), radius=15, fill=CARD, outline=EDGE, width=2)
        d.text((a + 20, b + 25), "Rotten", font=self.font(18, True), fill=INK, anchor="lm")
        self.taps = []
        for i, (text, value) in enumerate(self.card_rows):
            y, on = b + 46 + i * 38, i == self.card
            if on:
                d.rounded_rectangle((a + 8, y, a + w - 8, y + 34), radius=9, fill=co_mix(CARD, GLOW, 0.22))
            d.text((a + 20, y + 17), text, font=self.font(16, on), fill=INK if on else SOFT, anchor="lm")
            if value:
                d.text((a + w - 20, y + 17), value, font=self.font(15, on), fill=GLOW if on else SOFT, anchor="rm")
            self.taps.append(((a + 8, y, a + w - 8, y + 34), ("rotten", "card", i)))

    # -- the night -----------------------------------------------------------------------------------------------------
    def zoom(self):
        return max(1, int(min(self.w / 320, self.h / 240) + 0.5))

    def night(self, img, x0, y0):
        from PIL import Image
        from .fine import ImageDraw
        p, me, now = self.part, self.part.me, time.monotonic()
        house = self.farm()
        s, W, H = self.zoom(), self.w, self.h
        vw, vh = -(-W // s), -(-H // s)                # (what's seen of it, in its own pixels; and where)
        cx = int(max(-T, min(WIDE * T + T - vw, p.x * T - vw / 2))) if vw < WIDE * T else (WIDE * T - vw) // 2
        cy = int(max(-T, min(HIGH * T + T - vh, p.y * T - 8 - vh / 2))) if vh < HIGH * T else (HIGH * T - vh) // 2
        box = (cx, cy, cx + vw, cy + vh)
        lit, pic = FARM["lit"].crop(box), FARM["dark"].crop(box)
        hidden = me["hide"] is not None or bool(me["hole"])
        far = min(p.light, 2.2) if hidden else p.light
        there, bad = p.places(now), set(p.v["bad"])
        for m in p.v["mash"]:
            q = self.spud(m[3], mash=True)
            lit.paste(q, (int(m[1] * T) - cx - q.width // 2, int(m[2] * T) - cy - q.height + 6), q)
        ghost, names = not me["alive"], []
        for n in sorted(there, key=lambda n: there[n][1]):
            x, y, face, moving, dead = there[n]
            px, py = int(x * T) - cx, int(y * T) - cy
            if not (-20 < px < vw + 20 and -10 < py < vh + 40):
                continue
            step = 1 + int(self.clock * 7 + n) % 2 if moving else 0
            q = self.spud(p.colour(n), step=step, face=face, rotten=n in bad and not dead, ghost=dead)
            lit.paste(q, (px - SPUD[0] // 2, py - SPUD[1] + 6), q)
            if ghost or house.sees(p.x, p.y, x, y, far - 0.5):
                names.append((n, px, py, dead))
        if ghost:                                      # (a ghost sees all of it, as on a grey day)
            pic.paste(lit, (0, 0), Image.new("L", (vw, vh), 150))
        pic.paste(lit, (0, 0), FARM["lantern"].light((vw, vh), p.x, p.y, far, (cx, cy)))
        if not hidden:
            step = 1 + int(p.stride * 1.9) % 2 if p.moving else 0
            q = self.spud(p.colour(p.n), step=step, face=p.face, rotten=me["rotten"] and p.plain(), ghost=ghost)
            pic.paste(q, (int(p.x * T) - cx - SPUD[0] // 2, int(p.y * T) - cy - SPUD[1] + 6), q)
        if s > 1:
            pic = pic.resize((vw * s, vh * s), Image.NEAREST)
        if pic.size != (W, H):
            pic = pic.crop((0, 0, W, H))
        img.paste(pic, (x0, y0))
        for n, px, py, dead in names:
            q = self.label(p.name(n), SICK if n in bad else SOFT if dead else INK)
            img.paste(q, (x0 + px * s - q.width // 2, y0 + (py - SPUD[1] + 5) * s - q.height), q)
        d = ImageDraw.Draw(img)
        self.lamps(d, p, x0 - cx * s, y0 - cy * s, s, x0, y0)
        self.around(img, d, x0, y0, now)

    def lamps(self, d, p, ox, oy, s, x0, y0):
        """Where its jobs are (with the lights out, the fuse box): a little lamp over each, and one at the edge of the
        picture towards the nearest that's off it. ox, oy: where the farmhouse's top left corner would be; s: how much
        bigger than its picture it's shown."""
        me, W, H, k = p.me, self.w, self.h, T * s
        if me["hole"]:
            return
        todo = [(JOB[key][1], GLOW) for key in me["jobs"] if key not in me["done"]] if not me["rotten"] else []
        if p.v["dark"] and me["alive"] and not me["rotten"]:
            todo = [(FUSES, RED)]
        near, bob = None, math.sin(self.clock * 3) * 2
        for (x, y), c in todo:
            px, py = ox + (x + 0.5) * k, oy + y * k - 26 + bob
            if x0 + 8 < px < x0 + W - 8 and y0 + 44 < py < y0 + H - 8:
                d.polygon(((px, py + 10), (px - 8, py - 1), (px, py - 11), (px + 8, py - 1)), fill=c, outline=(40, 28,
                        16))
            else:
                far = (x - p.x) ** 2 + (y - p.y) ** 2
                if near is None or far < near[0]:
                    near = (far, x + 0.5 - p.x, y - p.y, c)
        if near is None:
            return
        _, dx, dy, c = near
        f = min((W / 2 - 22) / max(1e-3, abs(dx)), (H / 2 - 80) / max(1e-3, abs(dy)))
        px, py, a = x0 + W / 2 + dx * f, y0 + H / 2 + dy * f, math.atan2(dy, dx)
        d.polygon([(px + math.cos(a + t) * r, py + math.sin(a + t) * r) for t, r in ((0, 13), (2.4, 11), (math.pi, 4),
                (-2.4, 11))],
                  fill=c, outline=(40, 28, 16))

    def around(self, img, d, x0, y0, now):
        """What's round the edges of the picture: how the night's going, its jobs, and what its buttons do."""
        p, me, W = self.part, self.part.me, self.w
        w = min(220, W // 3)                           # the night: from the moon to the sun
        a, b, y = x0 + (W - w) // 2, x0 + (W + w) // 2, y0 + 20
        d.rounded_rectangle((a - 26, y - 14, b + 26, y + 14), radius=14, fill=CARD, outline=EDGE)
        d.rounded_rectangle((a, y - 3, b, y + 3), radius=3, fill=DEEP)
        d.rounded_rectangle((a, y - 3, max(a + 6, a + (b - a) * p.v["sky"]), y + 3), radius=3, fill=GLOW)
        d.ellipse((a - 18, y - 6, a - 6, y + 6), fill=(206, 212, 226))
        d.ellipse((a - 14, y - 8, a - 3, y + 3), fill=CARD)
        d.ellipse((b + 8, y - 5, b + 18, y + 5), fill=GLOW)
        chip = None                                    # who it is, and its jobs
        if not me["alive"]:
            chip = self.pill("You're a ghost", c=SOFT)
        elif me["rotten"]:
            mates = [p.name(n) for n in p.v["bad"] if n != p.n and n not in p.v["lost"]]
            chip = self.pill("Rotten" + (f", with {self.fit(mates[0], self.font(15, True), 90)}" if mates else ""),
                             c=SICK)
        if chip is not None:
            img.paste(chip, (x0 + 10, y0 + 4), chip)
        if not me["rotten"]:
            n, r = len(me["jobs"]), 4
            right = x0 + W - 12
            wide = n * 13 + 12
            d.rounded_rectangle((right - wide, y0 + 6, right, y0 + 34), radius=14, fill=CARD, outline=EDGE)
            for k in range(n):
                cx = right - wide + 12 + k * 13
                d.ellipse((cx - r, y - r, cx + r, y + r), fill=GLOW if k < len(me["done"]) else None, outline=GLOW)
        if self.notice and now < self.notice_till:
            q = self.pill(self.notice)
            img.paste(q, (x0 + (W - q.width) // 2, y0 + 44), q)
        if p.map:
            self.map_page(img, d, x0, y0)
        elif p.job is not None:
            self.job_card(d, x0, y0)
        else:
            self.buttons(img, d, x0, y0, now)

    def buttons(self, img, d, x0, y0, now):
        """What its buttons do, where it is."""
        p, me, W, foot = self.part, self.part.me, self.w, y0 + self.h - 42
        does, pills = p.does(now), []
        if me["hide"] is not None:
            bw = 180
            self.gauge(d, (x0 + (W - bw) // 2, foot - 22, x0 + (W + bw) // 2, foot - 8), me["breath"] / BREATH,
                       (150, 196, 214))
        for name in ("a", "x", "y"):
            if name in does:
                text, what, arg, wait = does[name]
                off = wait > 0 or (what == "mash" and arg is None)
                if 0 < wait < 90 and what in ("mash", "dark", "bell"):
                    text = f"{text}  {math.ceil(wait)}"
                pills.append((self.pill(text, name.upper(), dim=off, c=SICK if what == "mash" else INK), name))
        if "left" in does:
            pills.append((self.pill("◀ ▶ Along the tunnel"), "right"))
        if me["busy"]:
            pills = [(self.pill("Looking…", c=SICK), "")]
        rows, row, wide = [], [], 0                    # (too many for a narrow screen: one row over another)
        for q, name in pills:
            if row and wide + 8 + q.width > W - 12:
                rows.append((row, wide))
                row, wide = [], 0
            wide += q.width + (8 if row else 0)
            row.append((q, name))
        rows.append((row, wide))
        for k, (row, wide) in enumerate(reversed(rows)):
            x, y = x0 + (W - wide) // 2, foot - 36 * k
            for q, name in row:
                img.paste(q, (int(x), y), q)
                if name:
                    self.taps.append(((x, y, x + q.width, y + 32), name))
                x += q.width + 8

    def job_card(self, d, x0, y0):
        p, W, H = self.part, self.w, self.h
        w, h = min(400, W - 24), 156
        a, b = x0 + (W - w) // 2, y0 + H - h - 14
        d.rounded_rectangle((a, b, a + w, b + h), radius=16, fill=CARD, outline=EDGE, width=2)
        title = "Mend the lights" if p.job_key == "mend" else JOB[p.job_key][2]
        d.text((a + 18, b + 22), title, font=self.font(17, True), fill=INK, anchor="lm")
        d.text((a + 18, b + h - 18), p.job.how, font=self.font(14), fill=SOFT, anchor="lm")
        d.text((a + w - 18, b + h - 18), "B  Leave it", font=self.font(14), fill=FAINT, anchor="rm")
        inside = (a + 10, b + 40, a + w - 10, b + h - 34)
        p.job.draw(self, d, inside)
        self.taps += [((a, b, a + w, b + h - 34), "a"), ((a + w - 110, b + h - 34, a + w, b + h), "b")]
        self.taps += [(box, name) for box, name in p.job.taps(inside)]

    def map_page(self, img, d, x0, y0):
        """SELECT: the farmhouse, where it is in it, and its jobs."""
        from PIL import Image
        p, me, W, H = self.part, self.part.me, self.w, self.h
        s = min((W - 40) / (WIDE * T), (H - 110) / (HIGH * T))
        size = (int(WIDE * T * s), int(HIGH * T * s))
        pic = self.kept.get(("map", size))
        if pic is None:
            pic = self.keep(("map", size), Image.blend(FARM["dark"], FARM["lit"], 0.45).resize(size, Image.BILINEAR))
        a, b = x0 + (W - size[0]) // 2, y0 + 48 + (H - 100 - size[1]) // 2
        d.rounded_rectangle((a - 8, b - 8, a + size[0] + 8, b + size[1] + 8), radius=10, fill=NIGHT, outline=EDGE)
        img.paste(pic, (a, b))
        for _, name, (rx0, ry0, rx1, ry1), _ in ROOMS:
            x, y, f = a + (rx0 + rx1 + 1) / 2 * T * s, b + (ry0 + ry1 + 1) / 2 * T * s, self.font(13, True)
            for dx, dy in ((1, 1), (-1, 0), (0, -1)):
                d.text((x + dx, y + dy), name, font=f, fill=NIGHT, anchor="mm")
            d.text((x, y), name, font=f, fill=INK, anchor="mm")
        lamps = [(JOB[k][1], GLOW) for k in me["jobs"] if k not in me["done"]] if not me["rotten"] else []
        if p.v["dark"]:
            lamps.append((FUSES, RED))
        for (jx, jy), c in lamps:
            x, y = a + (jx + 0.5) * T * s, b + (jy + 0.5) * T * s
            d.polygon(((x, y + 7), (x - 6, y), (x, y - 7), (x + 6, y)), fill=c, outline=NIGHT)
        x, y = a + p.x * T * s, b + p.y * T * s
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=HUES[p.colour(p.n)], outline=INK, width=2)
        q = self.pill("Back", "B")
        img.paste(q, (x0 + (W - q.width) // 2, y0 + H - 42), q)
        self.taps.append(((x0, y0, x0 + W, y0 + H), "b"))

    # -- the pages in between ------------------------------------------------------------------------------------------
    def line_up(self, img, d, people, y, bad=(), lost=(), k=2):
        """A row of them, their names under them: as big as there's room for. (people: [(number, name, colour)])"""
        W, n = self.w, max(1, len(people))
        while k > 1 and n * (SPUD[0] * k + 14) > W - 20:
            k -= 1
        step = min(SPUD[0] * k + 34, (W - 20) / n)
        x, f = (W - step * n) / 2 + step / 2, self.font(13)
        for m, name, colour in people:
            q = self.spud(colour, k, mash=True) if m in lost else self.spud(colour, k, rotten=m in bad)
            img.paste(q, (int(x - q.width / 2), int(y - q.height)), q)
            d.text((x, y + 13), self.fit(name, f, step - 4), font=f, fill=SICK if m in bad else SOFT, anchor="mm")
            x += step

    def people(self):
        return [(n, "You" if n == self.part.n else c[0], c[1]) for n, c in self.part.cast.items()]

    def roles(self, img, d):
        p, W, H = self.part, self.w, self.h
        me, everyone, bad = p.me, self.people(), p.v["bad"]
        if me["rotten"]:
            mates = [p.name(n) for n in bad if n != p.n]
            head, c = "You're rotten", SICK
            lines = [f"So is {mates[0]}." if mates else "Nobody else is.",
                     "Find the others, and mash them." if p.plain() else "Mash the others while nobody's looking."]
            shown = [q for q in everyone if q[0] in bad]
        else:
            many = p.v["rotten"]
            head, c = "You're a good one", GLOW
            lines = [("One" if many == 1 else "Two") + f" of these {len(everyone)} " + ("is" if many == 1 else "are")
                     + " rotten.", "Do your jobs, hide, and last till sunrise."]
            shown = everyone
        d.text((W / 2, H * 0.24), head, font=self.font(38 if W >= 560 else 30, True), fill=c, anchor="mm")
        f, y = self.font(18), H * 0.24 + 40
        for line in lines:
            d.text((W / 2, y), line, font=f, fill=INK if line is lines[0] else SOFT, anchor="mm")
            y += 26
        self.line_up(img, d, shown, H * 0.74, bad if me["rotten"] or p.plain() else (), k=3 if len(shown) < 7 else 2)

    def gather(self, img, d):
        p, W, H = self.part, self.w, self.h
        m = p.v["meeting"]
        by = "You" if m["by"] == p.n else p.name(m["by"])
        if m["whose"]:
            whose = "you" if m["whose"] == p.n else p.name(m["whose"])
            head, line = f"{by} found {whose}", f"Mashed, in {in_room(m['room'])}."
            q = self.spud(p.colour(m["whose"]), 5, mash=True)
        else:
            head, line = f"{by} rang the bell", "Everyone, to the table."
            q = self.spud(p.colour(m["by"]), 4)
        img.paste(q, ((W - q.width) // 2, int(H * 0.5 - q.height)), q)
        d.text((W / 2, H * 0.6), head, font=self.font(28 if W >= 560 else 22, True), fill=INK, anchor="mm")
        d.text((W / 2, H * 0.6 + 34), line, font=self.font(18), fill=SOFT, anchor="mm")

    def meeting(self, img, d):
        """Who's there, who's voted, what's been said; and in the end, who it's to be."""
        p, W, H = self.part, self.w, self.h
        m, v, talk = p.v["meeting"], p.v, p.phase() == "talk"
        votes = collections.defaultdict(list)
        for a, b in m.get("votes", ()):
            votes[b].append(a)
        out, small = m.get("out"), self.font(16)
        if talk:
            title, c = "Who's rotten?", SOFT
            line = f"{p.name(m['by'])} found {p.name(m['whose'])} in {in_room(m['room'])}" if m["whose"] else ""
        elif out:
            you = out == p.n
            title = ("You go" if you else f"{p.name(out)} goes") + " on the compost heap"
            line = f"{'You were' if you else p.name(out) + ' was'} {'rotten' if m['was'] else 'a good one'}."
            c = SICK if m["was"] else SOFT
        else:
            title, c, most = "Nobody goes", SOFT, max([len(x) for n, x in votes.items() if n != SKIP], default=0)
            line = "Nobody voted" if not votes else "The votes were split" if most >= len(votes[SKIP]) + sum(
                1 for n in p.there() if n not in m["voted"]) else "Most of you didn't say who"
        d.text((18, 28), self.fit(title, self.font(22, True), W - 80), font=self.font(22, True), fill=INK, anchor="lm")
        d.text((18, 54), self.fit(line, small, W - 40), font=small, fill=c, anchor="lm")
        side = W >= 560                                # (what's said beside them, or under them)
        lw, lost = int(W * 0.56) if side else W, set(v["lost"])
        order = p.there() + [n for n in p.cast if n in lost]
        rows = -(-len(order) // 2)
        rh = min(62, (H - 74 - 48) * (1 if side else 0.6) / max(1, rows))
        for i, n in enumerate(order):
            cw = (lw - 28) / 2
            box = (14 + (i % 2) * (cw + 4), 74 + (i // 2) * rh, 14 + (i % 2) * (cw + 4) + cw - 4, 74 + (i // 2) * rh
                   + rh - 6)
            self.face_card(img, d, box, n, n in lost, talk and p.me["alive"] and i == p.sel and n not in lost,
                           votes.get(n, ()))
            if n not in lost and talk:
                self.taps.append((box, ("rotten", "pick", i)))
        self.said(d, m, (lw + 6, 74, W - 14, H - 50) if side else (14, 74 + rows * rh + 6, W - 14, H - 50), talk)
        if not talk:
            quiet = len(votes.get(SKIP, ()))
            if quiet:
                d.text((18, H - 24), f"{quiet} didn't say who", font=self.font(15), fill=SOFT, anchor="lm")
        elif p.menu is not None:
            self.talk_menu(d)
        elif p.me["alive"]:
            more = not p.said_enough()
            self.foot(d, ([("A", "Vote, or say something" if more else "Vote")] if more or not p.voted() else [])
                      + ([("X", "Vote for nobody")] if not p.voted() else []) + ([("Y", "Where I was")] if more
                              else []))
        else:
            d.text((18, H - 24), "Ghosts can listen, but not speak", font=self.font(15), fill=SOFT, anchor="lm")

    def face_card(self, img, d, box, n, dead, on, votes):
        """One of them, in a meeting: its face, its name, that it's voted; and, once they're counted, who voted for
        it."""
        p, (x0, y0, x1, y1) = self.part, box
        m, talk, rh = p.v["meeting"], p.phase() == "talk", y1 - y0
        k, going = 2 if rh >= 52 else 1, not talk and n == m["out"]
        d.rounded_rectangle(box, radius=10, fill=CARD if not dead or going else DEEP,
                            outline=GLOW if on else RED if going else CARD if dead else EDGE, width=2 if on or going
                            else 1)
        q = self.spud(p.colour(n), k, mash=True) if dead and not going else \
            self.spud(p.colour(n), k, rotten=n in p.v["bad"] or (going and m["was"]))
        q = q.crop((0, 0, q.width, min(q.height, int(rh - 3))))
        img.paste(q, (int(x0 + 6 + (22 * k - q.width) / 2), int(y1 - 1 - q.height)), q)
        tx, f = x0 + 14 + 22 * k, self.font(15, True)
        if n != p.n and f.getlength(p.name(n)) > x1 - tx - 26:
            f = self.font(13, True)                    # (a long one)
        d.text((tx, (y0 + y1) / 2 - (7 if votes else 0)), self.fit("You" if n == p.n else p.name(n), f, x1 - tx - 26),
               font=f,
               fill=FAINT if dead and not going else SICK if n in p.v["bad"] else INK, anchor="lm")
        if talk and n in m["voted"]:
            self.tick_mark(d, x1 - 16, (y0 + y1) / 2)
        for j, a in enumerate(votes):
            vx, vy = tx + 5 + j * 13, (y0 + y1) / 2 + 12
            d.ellipse((vx - 5, vy - 5, vx + 5, vy + 5), fill=HUES[p.colour(a)], outline=DEEP)

    def said(self, d, m, box, talk):
        """What's been said, the last of it at the foot."""
        p, f, (x0, y0, x1, y1) = self.part, self.font(15), box
        y = y1
        for who, kind, about, room in reversed(m["says"][-24:]):
            lines = self.wrap(words(kind, "" if about == p.n else p.name(about) if about else "", room), f,
                              x1 - x0 - 16)
            need = 25 + 19 * len(lines)
            if y - need < y0:
                break
            y -= need
            d.text((x0 + 8, y + 10), "You" if who == p.n else p.name(who), font=self.font(13, True),
                   fill=co_mix(HUES[p.colour(who)], INK, 0.35), anchor="lm")
            for j, line in enumerate(lines):
                d.text((x0 + 8, y + 29 + j * 19), line, font=f, fill=INK, anchor="lm")
        if not m["says"] and talk:
            d.text((x0 + 8, y0 + 14), "Nobody's said anything yet", font=f, fill=FAINT, anchor="lm")

    def talk_menu(self, d):
        """What to say (or the vote) for the one that's picked."""
        p, W, H = self.part, self.w, self.h
        n = min(len(p.menu), max(4, (H - 150) // 34))
        top = max(0, min(p.menu_at - n // 2, len(p.menu) - n))
        w, h = min(380, W - 40), n * 34 + 20
        x, y = (W - w) / 2, (H - h) / 2
        d.rounded_rectangle((x - 3, y - 3, x + w + 3, y + h + 3), radius=16, fill=DEEP)
        d.rounded_rectangle((x, y, x + w, y + h), radius=14, fill=CARD, outline=EDGE, width=2)
        self.taps = []
        for i in range(top, top + n):
            text, does = p.menu[i]
            ry, on, vote = y + 10 + (i - top) * 34, i == p.menu_at, does["do"] == "vote"
            f = self.font(16, on or vote)
            if on:
                d.rounded_rectangle((x + 8, ry, x + w - 8, ry + 32), radius=9, fill=co_mix(CARD, GLOW, 0.22))
            d.text((x + 20, ry + 16), self.fit(text, f, w - 40), font=f, fill=GLOW if vote else INK if on else SOFT,
                   anchor="lm")
            self.taps.append(((x + 8, ry, x + w - 8, ry + 32), ("rotten", "say", i)))
        self.foot(d, [("A", "That one"), ("B", "Never mind")])

    def foot(self, d, hints):
        """The buttons along the bottom."""
        x, y, f = 16, self.h - 24, self.font(15)
        d.rectangle((0, y - 14, self.w, self.h), fill=DEEP)
        for name, does in hints:
            wide = 30 + f.getlength(does)
            if x + wide > self.w - 6:
                break
            if name in PADS:
                self.pad(d, x + 11, y, name, 11)
                tx = x + 28
            else:
                w = int(self.font(13, True).getlength(name)) + 14
                d.rounded_rectangle((x, y - 11, x + w, y + 11), radius=11, fill=CARD, outline=EDGE)
                d.text((x + w / 2, y), name, font=self.font(13, True), fill=INK, anchor="mm")
                tx = x + w + 7
            d.text((tx, y), does, font=f, fill=SOFT, anchor="lm")
            end = tx + f.getlength(does)
            if name == "◀▶":
                self.taps += [((x, y - 16, tx - 20, y + 16), "left"), ((tx - 20, y - 16, end, y + 16), "right")]
            else:
                self.taps.append(((x, y - 16, end, y + 16), name.lower()))
            x = end + 22

    def over(self, img, d):
        p, W, H = self.part, self.w, self.h
        o, bad = p.v["over"], p.v["bad"]
        won, good = (o["won"] == "rotten") == p.me["rotten"], o["won"] == "good"
        head = "The good ones win" if good else "The rotten one wins" if len(bad) == 1 else "The rotten ones win"
        d.text((W / 2, H * 0.17), "You win" if won else "You lose", font=self.font(38 if W >= 560 else 30, True),
               fill=GLOW if good else SICK, anchor="mm")
        d.text((W / 2, H * 0.17 + 38), head, font=self.font(18, True), fill=INK, anchor="mm")
        d.text((W / 2, H * 0.17 + 64), o["why"], font=self.font(16), fill=SOFT, anchor="mm")
        everyone = self.people()
        gone = {q[0] for q in everyone} - set(o["alive"])
        self.line_up(img, d, [q for q in everyone if q[0] in bad], H * 0.62, bad, k=3 if H > 440 else 2)
        self.line_up(img, d, [q for q in everyone if q[0] not in bad], H * 0.84, (), gone, k=2)
        self.foot(d, [("A", "Play again"), ("B", "Who's playing")] if self.lead else [("B", "Leave")])
        if not self.lead:
            d.text((W - 18, H - 24), f"{self.host} can start another", font=self.font(15), fill=SOFT, anchor="rm")

    # -- who's playing -------------------------------------------------------------------------------------------------
    def lobby(self, img, d):
        W, H = self.w, self.h
        w = min(W - 32, 400) if W >= 560 else W - 32
        if self.farm(wait=False) is not None:
            self.scene(img, w + 16 if W >= 560 else 0)
        d.text((22, 40), "Rotten", font=self.font(36, True), fill=INK, anchor="lm")
        f, y = self.font(15), 70
        for line in self.wrap(self.words or self.blurb, f, w - 12):
            d.text((22, y), line, font=f, fill=SOFT, anchor="lm")
            y += 20
        y += 4
        rh, foot = 34, 46
        n = max(3, int((H - foot - y) // rh))
        self.top = max(0, min(self.top, len(self.rows) - n))
        under = self.row and self.rows[self.row - 1][2] == "head"
        first = self.row - 1 if under else self.row    # (with what it's under)
        if first < self.top:
            self.top = first
        elif self.row >= self.top + n:
            self.top = self.row - n + 1
        for i in range(self.top, min(len(self.rows), self.top + n)):
            self.lobby_row(img, d, i, 16, y + (i - self.top) * rh, w, rh)
        if self.top + n < len(self.rows):              # (more, further down)
            self.arrow(d, 16 + w / 2, y + n * rh + 3, "down", 5, FAINT)
        kind = self.rows[self.row][2] if self.lead and self.row < len(self.rows) else ""
        hints = {"start": [("A", "Start")], "ask": [("A", "Ask them all")], "pick": [("A", "Ask it"), ("◀▶", "Change")],
                 "asked": [("◀▶", "Change")], "option": [("◀▶", "Change")]}.get(kind, []) if self.lead else [("◀▶",
                         "Your colour")]
        if self.lead and kind != "start":
            hints.append(("START", "Start"))
        self.foot(d, hints + [("B", "Back" if self.lead else "Leave")])

    def lobby_row(self, img, d, i, x0, y, w, rh):
        text, value, kind, colour, dim = self.rows[i]
        on = i == self.row and (self.lead or kind == "option")
        if kind == "head":
            d.text((x0 + 6, y + rh - 14), text, font=self.font(13, True), fill=FAINT, anchor="lm")
            return
        d.rounded_rectangle((x0, y, x0 + w, y + rh - 4), radius=9, fill=co_mix(CARD, GLOW, 0.16) if on else CARD,
                            outline=GLOW if on else EDGE, width=2 if on else 1)
        x, vx, mid, f = x0 + 14, x0 + w - 14, y + rh / 2 - 2, self.font(16, True)
        if colour:
            q = self.spud(colour, 1)
            q = q.crop((0, 0, q.width, 27))
            img.paste(q, (int(x0 + 8), int(y + rh - 5 - 27)), q)
            x = x0 + 38
        if value:
            g, turns = self.font(15, on), on and kind in ("pick", "asked", "option")
            if turns:
                self.arrow(d, vx - 4, mid, "right", 6, GLOW)
                self.taps.append(((vx - 22, y, x0 + w, y + rh - 4), "right"))
                vx -= 18
            d.text((vx, mid), value, font=g, fill=GLOW if on else FAINT if dim else SOFT, anchor="rm")
            vx -= g.getlength(value) + 14
            if turns:
                self.arrow(d, vx + 2, mid, "left", 6, GLOW)
                self.taps.append(((vx - 12, y, vx + 16, y + rh - 4), "left"))
        d.text((x, mid), self.fit(text, f, vx - x - 10), font=f, fill=INK if not dim else SOFT, anchor="lm")
        if self.lead and not on:
            self.taps.append(((x0, y, x0 + w, y + rh - 4), ("rotten", "row", i)))

    def scene(self, img, x0):
        """Beside who's playing: them, together in the farmhouse by lamplight (behind it all, on a small screen)."""
        from PIL import Image
        W, H = self.w - x0, self.h
        k = 2 if H < 700 else 3
        vw, vh = -(-W // k), -(-H // k)
        front = int(25.4 * T)                          # (in the dining room, before the table: the front row's feet)
        at = (29 * T - vw // 2, front - int(vh * 0.66))
        box = (at[0], at[1], at[0] + vw, at[1] + vh)
        pic, lit = FARM["dark"].crop(box), FARM["lit"].crop(box)
        glow = FARM["lantern"].light((vw, vh), 29, 23.4, 10.5, at)
        pic.paste(lit, (0, 0), glow.point(lambda v: int(v * (0.8 if x0 else 0.3))))
        if x0:                                         # (them, in rows, the first in front)
            across = max(2, min(4, (vw - 8) // 26))
            rows = [self.crowd[i:i + across] for i in range(0, len(self.crowd), across)]
            for r, row in reversed(list(enumerate(rows))):
                y = front - at[1] - r * 21
                for j, (_, colour) in enumerate(row):
                    q = self.spud(colour, 1)
                    pic.paste(q, (int(vw / 2 + (j - (len(row) - 1) / 2) * 26 - SPUD[0] / 2), y - SPUD[1]), q)
        pic = pic.resize((vw * k, vh * k), Image.NEAREST).crop((0, 0, W, H))
        fade = Image.new("L", (W, 1), 255 if x0 else 90)
        if x0:
            for x in range(min(W, 60)):
                fade.putpixel((x, 0), int(255 * x / 60))
        img.paste(pic, (x0, 0), fade.resize((W, H)))
