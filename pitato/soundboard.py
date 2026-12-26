"""Apps' Soundboard: a sound on every button. The d-pad's four and A, B, X and Y each play the sound that's on them,
as many at once as you like (pressed again while it plays, a sound starts again); SELECT goes through the banks of
eight; L and R go round its three pages (these buttons, the Sequencer, Bounce). START has the rest: a new sound
recorded with a microphone and put on a button, a loop recorded, the bank, the volume. HOME goes back (B is a button
like the others here).

The sounds: a starter pack that comes with Pietato (pitato/sounds, public domain), and your own, wav, mp3 or ogg files
in the Soundboard folder of your home folder. A new file there is on a button a moment later (My sounds' first free
one). The web page's Soundboard adds, records, renames and deletes them, and puts them on the buttons.

This draws the page: its line (its picture and name, ‹ › for L and R, its other pages; at the right, in a pill, the
bank's name and a dot for each bank), and the buttons laid out as they are on a controller, two crosses (each one's
button and its sound's name in its tile's middle, the tile outlined in its button's colour),
each with its sound's name, lit from behind in its button's colour, brightly while it plays; the loop, recording or
playing, with the beat it's on, how far round it is and the tempo; and a note played with A, B, X or Y held, on that
button's tile. Bounce instead, while it's up: its shape and balls, and its sliders beside them (bounce.py). Or the
Sequencer: its grid of sounds and steps, and the sound as bars under it (sequencer.py).
(soundbank.py: the sounds and banks. soundplay.py: the player, a process of its own. screens/soundboard.py: its
buttons, and what media mode does for it.)"""
import math
import time

from . import bounce as BN
from . import sequencer as SQ
from .sims import Sim
from .theme import ACCENTS, BG, BODY, co_mix, FONT_UI, FONT_UI_BOLD, LINE, MUTED, ROW, TEXT, WARN

_HUES = dict(ACCENTS)
PAD_NAME = {"up": "▲", "left": "◀", "right": "▶", "down": "▼", "x": "X", "y": "Y", "a": "A", "b": "B"}
PAD_PLACE = {"up": (0, 0.5, 0), "left": (0, 0, 1), "right": (0, 1, 1), "down": (0, 0.5, 2),     # (which side, how far
             "x": (1, 0.5, 0), "y": (1, 0, 1), "a": (1, 1, 1), "b": (1, 0.5, 2)}                # across it, which row)
TOP = 40                         # px for its line (the page's name, the bank, the loop)
PAGE_NAME = "Soundboard"         # its buttons' page, as its line names it (the others: Sequencer, Bounce)
EDGE = 12                        # px round the page's own things
KNOB_GAP = 8                     # px between the Sequencer's buttons, on its line
SPACE = (0.15, 1.15, 0.2, 0.05)  # its buttons are square, with room to breathe. Of a button's side: between two of
                                 # them, between the d-pad's and the letters' (about as far as a cross's left button
                                 # is from its right: two crosses, apart), at the page's sides at least, and above and
                                 # under them at least
TILE_MOST = 170                  # ...and no bigger than this, px (a big screen): as big as what's on it needs, no more
STILL = 30.0                     # seconds between its frames when nothing changes (it's drawn again when something does)
REC_CARD = (344, 118)
INK = (16, 19, 23)               # the words on a tile in a light accent: dark, whatever the page is
BANK_DOTS = 8                    # banks shown as a dot each, at most (more: which, of how many)
DIM = 0.3                        # a tile whose sound can't play yet (or at all): this much of the accent, on the page


class Soundboard(Sim):
    key = "sound"
    blurb = "A sound on every button. Your own go in your Soundboard folder, or on from the web page."
    poke_label = None
    options = ()
    bare = True                         # on the page itself: no box, and nothing beside it
    paced = True                        # drawn again when something changes, not frame by frame

    def __init__(self, w, h, rng=None, values=None):
        super().__init__(w, h, rng, values)
        self.bank = (0, 1, "")          # which bank, of how many, its name
        self.pads = {}                  # button -> (its sound's name, "ready", "loading" or "bad"); none: nothing on it
        self.lit = frozenset()          # the buttons whose sounds are playing
        self.trouble = ""               # a few words at the top left when the sound can't be heard
        self.placing = None             # a sound being put on a button: (its name, the button it's on in this bank),
        self.over = frozenset()         # ...and the buttons whose sounds it would take the place of (recordings)
        self.rec = None                 # recording: (seconds so far, how loud just now, 0 to 1)
        self.own_hints = []             # its buttons
        self.loop = None                # the loop: {"rec": recording a layer, "layers", "bar", "beat", "bpm"}, or None
        self.clock = None               # ...its beat: (tempo, beat b0, heard at t0): drawn again on each beat
        self.held_note = None           # a note being played: (the button held, the note's name)
        self.bounce = None              # Bounce, while it's up (screens/bounce.py's bounce_page): drawn instead
        self.seq = None                 # the Sequencer, while it's up (screens/sequencer.py's seq_page): drawn instead
        self.seq_bars = [0.0] * SQ.BARS   # ...its bars as they're drawn (each falls back slowly), and when they were
        self.seq_bars_at = 0.0
        self.fps = 20                   # ...frames a second, while its balls move
        self.taps = []                  # where its buttons are on the screen: (box, the button)
        self.fonts = {}
        self.tiles = {}

    @property
    def backdrop(self):
        return BG                       # (the page's own colour, as it is now)

    def relook(self):
        self.tiles.clear()

    def update(self, dt):
        return None

    def frame_in(self, wall):
        if self.bounce is not None:                    # (Bounce: frame by frame while it plays, else when it changes)
            return STILL if self.bounce["paused"] else 1.0 / max(1, self.fps)
        if self.seq is not None:                       # (the Sequencer: frame by frame while there's sound to show)
            return 1.0 / max(1, self.fps) if self.seq_moving(time.monotonic()) else STILL
        if self.clock is None:
            return STILL
        bpm, b0, t0 = self.clock                       # (the loop: drawn again as each beat's heard)
        now = time.monotonic()
        beat = b0 + (now - t0) * bpm / 60.0
        return max(0.02, t0 + (math.floor(beat) + 1 - b0) * 60.0 / bpm - now + 0.005)

    def hints(self):
        return self.own_hints

    def refit(self, w, h):
        self.w, self.h = w, h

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

    def boxes(self):
        """Where each button's tile is on the page (x, y, w, h): the d-pad's four on the left as they are on a
        controller (up, left and right, down), the letters' on the right (X, Y and A, B). They're square, and each
        four a cross: left and right a button apart, up and down between them, so it's as wide as it's tall. They
        don't fill the page: as big as its height or its width lets three rows of them and six across be, with room
        between them and round them (SPACE), all of them together in its middle."""
        room = self.h - TOP - EDGE // 2
        between, apart, sides, above = SPACE
        size = max(40, int(min(TILE_MOST, room / (3 + 2 * between + 2 * above),
                               self.w / (6 + 4 * between + apart + 2 * sides))))
        gap, middle = round(size * between), round(size * apart)
        wide, along = 3 * size + 2 * gap, 2 * (size + gap)     # (a cross's width; from its left button to its right)
        left = (self.w - (2 * wide + middle)) // 2
        top = TOP + max(0, (room - (3 * size + 2 * gap)) // 2)
        out = {}
        for pad, (side, across, row) in PAD_PLACE.items():
            x = left + side * (wide + middle) + round(across * along)
            out[pad] = (x, top + row * (size + gap), size, size)
        return out

    @staticmethod
    def fitted(text, font, width, lines=2):
        """A sound's name on its tile: broken at spaces over two lines at most, what's left over cut short (…)."""
        def cut(s):
            if font.getlength(s) <= width:
                return s
            while len(s) > 1 and font.getlength(s + "…") > width:
                s = s[:-1]
            return s.rstrip() + "…"
        words, out, line = text.split(), [], ""
        for k, word in enumerate(words):
            trial = (line + " " + word).strip()
            if font.getlength(trial) <= width or not line:
                line = trial
                continue
            if len(out) == lines - 1:                  # (the last line: all the rest on it, cut to fit)
                line = line + " " + " ".join(words[k:])
                break
            out.append(line)
            line = word
        out.append(line)
        return [cut(s) for s in out[:lines]]

    @staticmethod
    def arrow(d, pad, cx, cy, r, fill):
        """The d-pad's arrows, drawn (a font may not have them)."""
        pts = {"up": [(cx, cy - r), (cx + r, cy + r * 0.8), (cx - r, cy + r * 0.8)],
               "down": [(cx, cy + r), (cx + r, cy - r * 0.8), (cx - r, cy - r * 0.8)],
               "left": [(cx - r, cy), (cx + r * 0.8, cy - r), (cx + r * 0.8, cy + r)],
               "right": [(cx + r, cy), (cx - r * 0.8, cy - r), (cx - r * 0.8, cy + r)]}[pad]
        d.polygon(pts, fill=fill)

    @staticmethod
    def flat(w, h, colour, radius):
        """A tile with round corners (smooth ones, as the Sequencer's cells have), all in one colour, on the page's
        own."""
        from .fine import Image, ImageDraw
        mask = Image.new("L", (w * 4, h * 4), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), radius=radius * 4, fill=255)
        tile = Image.new("RGB", (w, h), BG)
        tile.paste(Image.new("RGB", (w, h), colour), (0, 0), mask.resize((w, h), Image.LANCZOS))
        return tile

    def tile(self, pad, w, h):
        """A button's tile, flat in the accent as the Sequencer's cells are: whiter while its sound plays (as the
        Sequencer's are while the bar's on them), dim while it can't play; its button and its sound's name, one over
        the other in its middle. Nothing on it: an outline. Kept."""
        from .fine import Image, ImageDraw, scale
        from .theme import ACCENT
        got = self.pads.get(pad)
        lit = pad in self.lit and got is not None
        here = self.placing is not None and self.placing[1] == pad
        held = self.held_note
        note = held[1] if held is not None and held[0] == pad and got is not None else None
        over = pad in self.over and got is not None
        key = (pad, got, lit, here, over, note, w, h, scale(), BG, ACCENT)
        tile = self.tiles.get(key)
        if tile is not None:
            return tile
        colour = tint = ACCENT
        size = max(16, min(28, round(h * 0.17)))       # (a bigger screen than the GPi Case's: bigger words to match)
        size = max(13, min(size, round(w * 0.165)))    # (...a narrow tile, a square one on a small screen: smaller,
        f, small = self.font(size, bold=True), self.font(max(11, size - 3))   # so a word like Kalimba's all there)
        r, step = max(13, min(24, round(h * 0.15))), round(size * 1.22)
        edge = max(12, min(22, round(min(w, h) * 0.17)))   # (its corners: round)
        room = w - 2 * max(7, round(w * 0.09))         # (px its name has, across)
        gap = round(h * 0.07)
        two = edge - 4 + 2 * r + gap + 2 * step <= h   # (a low tile, on a small screen: one line under its button)
        if got is None:                                # nothing on it
            tile = Image.new("RGB", (w, h), BG)
            d = ImageDraw.Draw(tile)
            d.rounded_rectangle((0, 0, w - 1, h - 1), radius=edge, fill=BG, outline=co_mix(BG, LINE, 1.0), width=2)
            cap, ink, words = co_mix(BG, tint, 0.22), BG, [("Empty", MUTED)]
        else:
            name, state = got
            if lit or state == "ready":                # (in the accent, whiter while it plays; its words dark on a
                colour = co_mix(ACCENT, (255, 255, 255), SQ.HEAD_LIT) if lit else ACCENT   # light one, light on a
                tile = self.flat(w, h, colour, edge)                                         # dark one)
                d = ImageDraw.Draw(tile)
                dark = SQ.note_ink(colour) == INK
                cap = co_mix(colour, INK if dark else (255, 255, 255), 0.82)
                ink, text = colour, co_mix(colour, INK if dark else (255, 255, 255), 0.9)
            else:
                tile = self.flat(w, h, co_mix(BG, ACCENT, DIM), edge)
                d = ImageDraw.Draw(tile)
                cap, ink, text = co_mix(ROW, tint, 0.45), co_mix(tint, BG, 0.85), MUTED
            if here:
                d.rounded_rectangle((0, 0, w - 1, h - 1), radius=edge, width=2, outline=TEXT)
            short = name if f.getlength(name) <= room else SQ.brief(name)
            words = [(line, text) for line in self.fitted(name if two else short, f, room, 2 if two else 1)]
            if over and two:
                words = [(line, text) for line in self.fitted(short, f, room, 1)] + [("Replace it", text)]
            elif over:
                words = [("Replace", text)]
            elif two and state == "bad" and not lit:
                words = words[:1] + [("Can't play it", co_mix(WARN, ROW, 0.25))]
        # its button, a gap, its name: together, in its middle
        top = max(edge - 4, (h - (2 * r + gap + step * len(words))) // 2)
        cx = w // 2
        d.ellipse((cx - r, top, cx + r, top + 2 * r), fill=cap)
        if pad in ("up", "down", "left", "right"):
            self.arrow(d, pad, cx, top + r, r * 0.46, ink)
        else:
            d.text((cx, top + r), PAD_NAME[pad], font=self.font(max(14, r + 2), bold=True), fill=ink, anchor="mm")
        if note is not None:                           # (a note being played on it: which, at its top right; small,
            wide = w >= 110                            #  in the corner, on a narrow tile: clear of its button)
            d.text((w - edge, edge + 6) if wide else (w - 7, 12), note,
                   font=self.font(size + 1 if wide else size - 1, bold=True),
                   fill=text if got is not None else tint, anchor="rm")
        y = top + 2 * r + gap + step // 2
        for k, (line, fill) in enumerate(words):
            plain = got is None or (over and k == len(words) - 1) or (k and got[1] == "bad" and not lit)
            d.text((cx, y), line, font=small if plain else f, fill=fill, anchor="mm")
            y += step
        if len(self.tiles) > 300:
            self.tiles.clear()
        self.tiles[key] = tile
        return tile

    # -- a page's line: the same on its three pages ------------------------------------------------------------------
    @staticmethod
    def head_picture(d, which, cx, cy, r, colour):
        """A page's own little picture, in a box r each way from its middle: the Soundboard's (a sound's wave), the
        Sequencer's (a grid of steps), Bounce's (a ball in its shape)."""
        low = co_mix(colour, BG, 0.5)
        if which == "seq":
            c, g = r * 0.42, r * 0.62
            for k in range(9):
                x, y = cx + (k % 3 - 1) * g, cy + (k // 3 - 1) * g
                d.rounded_rectangle((x - c / 2, y - c / 2, x + c / 2, y + c / 2), radius=1,
                                    fill=colour if k in (0, 4, 5, 7) else low)
        elif which == "bounce":
            pts = [(cx + r * 0.95 * math.cos(math.pi / 3 * k), cy + r * 0.95 * math.sin(math.pi / 3 * k))
                   for k in range(6)]
            d.line(pts + pts[:1], fill=colour, width=2)
            d.ellipse((cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3), fill=colour)
        else:
            for k, tall in enumerate((0.35, 0.8, 1.0, 0.6, 0.3)):
                x = cx + (k - 2) * r * 0.42
                d.line((x, cy - r * tall, x, cy + r * tall), fill=colour if k in (1, 2, 3) else low, width=2)

    def pill_parts(self, items, big):
        """What's in a pill, measured: [(what, how wide)], and the pill's own width. A part: ("dot", colour),
        ("text", words, bold, colour), ("dots", how many, which: the banks), ("beats", which, recording: the bar's
        four), ("note", colour: a quaver), ("<",) or (">",): L or R goes on from it."""
        f, fb = self.font(15 if big else 13), self.font(15 if big else 13, bold=True)
        dot = 5 if big else 4
        out = []
        for it in items:
            kind = it[0]
            if kind == "text":
                out.append((it, (fb if it[2] else f).getlength(it[1])))
            elif kind == "dots":
                out.append((it, (it[1] - 1) * (2 * dot + 4) + 4 * dot))
            elif kind == "beats":
                out.append((it, 4 * 2 * dot + 3 * 4))
            elif kind == "dot":
                out.append((it, 2 * dot))
            elif kind == "note":
                out.append((it, 2.6 * dot))
            else:
                out.append((it, 1.4 * dot))
        pad, gap = (13, 9) if big else (11, 7)
        return out, sum(w for _, w in out) + gap * max(0, len(out) - 1) + 2 * pad

    def pill(self, d, left, mid, items, big):
        """A pill at the right of a page's line (its left edge given): what the page is set to, in a few words."""
        from .theme import ACCENT
        f, fb = self.font(15 if big else 13), self.font(15 if big else 13, bold=True)
        parts, w = self.pill_parts(items, big)
        h, dot = (30, 5) if big else (26, 4)
        pad, gap = (13, 9) if big else (11, 7)
        d.rounded_rectangle((left, mid - h / 2, left + w, mid + h / 2), radius=h / 2, fill=co_mix(BG, ROW, 0.55),
                            outline=co_mix(BG, LINE, 1.0))
        x = left + pad
        for it, wide in parts:
            kind = it[0]
            if kind == "text":
                d.text((x, mid), it[1], font=fb if it[2] else f, fill=it[3], anchor="lm")
            elif kind == "dot":
                d.ellipse((x, mid - dot, x + 2 * dot, mid + dot), fill=it[1])
            elif kind == "dots":                       # (the banks: a dot each, the one that's up a bar)
                bx = x
                for k in range(it[1]):
                    here = k == it[2]
                    bw = 4 * dot if here else 2 * dot
                    d.rounded_rectangle((bx, mid - dot + 1, bx + bw, mid + dot - 1), radius=dot,
                                        fill=ACCENT if here else co_mix(BG, MUTED, 0.6))
                    bx += bw + 4
            elif kind == "beats":
                bx = x
                for k in range(1, 5):
                    on = k == it[1]
                    d.rounded_rectangle((bx, mid - dot, bx + 2 * dot, mid + dot), radius=2,
                                        fill=(_HUES["Red"] if it[2] else TEXT) if on else LINE)
                    bx += 2 * dot + 4
            elif kind == "note":                       # (two quavers, joined: drawn, a font may not have them)
                c, a = it[1], dot * 0.55
                for nx in (x + a, x + wide - a):
                    d.ellipse((nx - a, mid + dot * 0.5, nx + a, mid + dot * 1.5), fill=c)
                    d.line((nx + a - 1, mid + dot, nx + a - 1, mid - dot * 1.4), fill=c, width=2)
                d.line((x + 2 * a - 1, mid - dot * 1.4, x + wide - 1, mid - dot * 1.4), fill=c, width=3)
            else:                                      # (‹ or ›)
                way = -1 if kind == "<" else 1
                ax, half = x + wide / 2, way * dot * 0.5
                d.line([(ax - half, mid - dot), (ax + half, mid), (ax - half, mid + dot)], fill=MUTED, width=2)
            x += wide + gap
        return w

    def head_end(self, name, arrows=True):
        """Where a page's line's own part ends (its picture, its name, ‹ ›), from its left edge: as head draws it."""
        big = self.w >= 960
        side, a = (30, 5) if big else (26, 4)
        f = self.font(22 if big else 19, bold=True)
        return EDGE + 2 + side + 10 + f.getlength(name) + (16 if big else 13) + (2 * (3 * a + 2) if arrows else 0)

    def head(self, d, x0, y0, w, name, which, pills=(), arrows=True):
        """A page's line, w wide: its picture and its name at the left, ‹ › after them (L and R: the Soundboard's
        other pages; none while they do something else), what it's set to in pills at the right (the last given
        furthest right; one marked optional, a (parts, True), left out when there isn't room), and a line across
        under it all. Where its name's part ends."""
        from .theme import ACCENT
        big = self.w >= 960
        mid = y0 + TOP // 2 - 2
        side = 30 if big else 26
        x = x0 + EDGE + 2
        d.rounded_rectangle((x, mid - side / 2, x + side, mid + side / 2), radius=7, fill=co_mix(BG, ROW, 0.9),
                            outline=co_mix(BG, LINE, 1.0))
        self.head_picture(d, which, x + side / 2, mid, side * 0.3, ACCENT)
        f = self.font(22 if big else 19, bold=True)
        x += side + 10
        d.text((x, mid), name, font=f, fill=TEXT, anchor="lm")
        x += f.getlength(name) + (16 if big else 13)
        if arrows:
            a = 5 if big else 4
            for way in (-1, 1):
                d.line([(x - way * a * 0.5, mid - a), (x + way * a * 0.5, mid), (x - way * a * 0.5, mid + a)],
                       fill=MUTED, width=2)
                x += 3 * a + 2
        end = x
        right = x0 + w - EDGE - 2
        sized = [(p[0], self.pill_parts(p[0], big)[1], True) if isinstance(p, tuple) and len(p) == 2
                 and isinstance(p[1], bool) else (p, self.pill_parts(p, big)[1], False) for p in pills]
        while sized and sum(pw for _, pw, _ in sized) + 8 * (len(sized) - 1) > right - end - 6 \
                and any(opt for _, _, opt in sized):
            sized.remove(next(p for p in sized if p[2]))
        for items, pw, _ in reversed(sized):
            self.pill(d, right - pw, mid, items, big)
            right -= pw + 8
        d.line((x0 + EDGE, y0 + TOP - 4, x0 + w - EDGE, y0 + TOP - 4), fill=co_mix(BG, LINE, 0.9))
        return end

    def top(self, d, x0, y0):
        """Its line (head): at the right, in a pill, the bank that's up (SELECT: the next) and a dot for each bank,
        this one's a bar (a lot of them: which it is, of how many). Before it, a pill too: a few words if the sound
        can't be heard; the loop (recording or playing, the beat it's on, its bar) and its tempo, and how far round
        it is on the line under them; or, putting a sound on a button, what to do (the bank's between ‹ and › then:
        L and R go through the banks)."""
        from .theme import ACCENT
        i, n, name = self.bank
        W, big = self.w, self.w >= 960
        placing = self.placing is not None
        f = self.font(15 if big else 13)
        bank = [("dot", ACCENT)] + ([("<",)] if placing and n > 1 else [])
        if name:
            while len(name) > 3 and f.getlength(name) > W * 0.2:
                name = name[:-2].rstrip() + "…"
            bank.append(("text", name, True, TEXT))
        if placing and n > 1:
            bank.append((">",))
        elif 1 < n <= BANK_DOTS:
            bank.append(("dots", n, i))
        elif n > 1:
            bank.append(("text", f"{i + 1} of {n}", False, MUTED))
        room = W - 2 * EDGE - self.pill_parts(bank, big)[1] - (f.getlength(PAGE_NAME) * 1.6 + 110)
        pills = []
        if placing:                                    # (as much of it as there's room for: its line has no ‹ › now)
            room = (W - EDGE - 2 - self.pill_parts(bank, big)[1] - 8 - 6
                    - self.head_end(PAGE_NAME, arrows=False))
            says = [f"Press a button for {self.placing[0]}", f"Press a button for {SQ.brief(self.placing[0])}",
                    "Press a button"]
            words = next((w for w in says if self.pill_parts([("text", w, False, TEXT)], big)[1] <= room), says[-1])
            pills.append([("text", words, False, TEXT)])
        elif self.trouble:
            words = self.trouble
            while len(words) > 8 and f.getlength(words) > room - 30:
                words = words[:-2].rstrip() + "…"
            pills.append([("text", words, False, WARN)])
        elif self.loop is not None:
            pills += self.loop_pills()
        self.head(d, x0, y0, W, PAGE_NAME, "pads", pills + [bank], arrows=not placing)
        if self.loop is not None:
            self.loop_track(d, x0 + EDGE, x0 + W - EDGE, y0 + TOP - 5)
        self.taps.append(((x0, y0, x0 + W // 2, y0 + TOP - 4), "l"))
        self.taps.append(((x0 + W // 2, y0, x0 + W, y0 + TOP - 4), "r"))

    def loop_pills(self):
        """The loop, in pills: recording (red) or playing, a mark for each beat of the bar (the one heard now, lit)
        and which bar of the loop it's in; and its tempo (left out where there's no room for it)."""
        lp = self.loop
        words = "Recording" if lp["rec"] else ("Loop" if lp["layers"] == 1 else f"{lp['layers']} layers")
        if lp.get("seq") and not lp["rec"] and not lp["layers"]:
            words = "Sequencer"                        # (its tune alone, playing under these buttons)
        return [[("dot", _HUES["Red"] if lp["rec"] else _HUES["Green"]), ("text", words, True, TEXT),
                 ("beats", lp["beat"], lp["rec"]), ("text", f"bar {lp['bar']}", False, MUTED)],
                ([("text", f"{lp['bpm']} BPM", False, BODY)], True)]

    def loop_track(self, d, x0, x1, y):
        """A line under the bank's: how far round the loop it is (to the beat), recording (red) or playing."""
        lp = self.loop
        beats = 4 * max(1, lp.get("bars", 1))
        done = ((lp["bar"] - 1) * 4 + lp["beat"]) / beats
        d.rounded_rectangle((x0, y, x1, y + 2), radius=1, fill=co_mix(BG, ROW, 0.9))
        d.rounded_rectangle((x0, y, x0 + max(4, round((x1 - x0) * done)), y + 2), radius=1,
                            fill=_HUES["Red"] if lp["rec"] else _HUES["Green"])

    def rec_card(self, img, x0, y0):
        """Recording: how long so far, and how loud it is just now."""
        from .fine import Image, ImageDraw
        secs, level = self.rec
        w, h = REC_CARD
        card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        red = _HUES["Red"]
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=12, fill=ROW + (255,), outline=LINE + (255,))
        d.ellipse((22, 24, 34, 36), fill=red + (255,))
        d.text((44, 30), "Recording", font=self.font(18, bold=True), fill=TEXT + (255,), anchor="lm")
        d.text((w - 22, 30), f"{int(secs) // 60}:{int(secs) % 60:02d}", font=self.font(18, bold=True),
               fill=TEXT + (255,), anchor="rm")
        d.rounded_rectangle((22, 56, w - 23, 68), radius=6, fill=BG + (255,))
        loud = max(0.0, min(1.0, level)) ** 0.5        # (quiet sounds show too)
        if loud > 0.02:
            d.rounded_rectangle((22, 56, 22 + max(12, round((w - 45) * loud)), 68), radius=6,
                                fill=(red if level > 0.94 else _HUES["Green"]) + (255,))
        d.text((22, 92), "Make your sound. The silence round it is trimmed.", font=self.font(13), fill=BODY + (255,),
               anchor="lm")
        img.paste(card, (x0 + (self.w - w) // 2, y0 + (self.h - h) // 2), card)

    def bounce_top(self, d, x0, y0, w):
        """Bounce's line, over its shape (w wide: head): at the right, in pills, its key and scale (SELECT: the next
        key; Y: the next scale) and how many balls there are."""
        from .theme import ACCENT
        v = self.bounce
        n = v["count"]
        self.head(d, x0, y0, w, "Bounce", "bounce",
                  [[("note", ACCENT), ("text", f"{v['key']} {v['scale'].lower()}", True, TEXT)],
                   ([("text", f"{n} ball" + ("" if n == 1 else "s"), False, BODY)], True)])
        self.taps.append(((x0, y0, x0 + w // 2, y0 + TOP - 4), "l"))
        self.taps.append(((x0 + w // 2, y0, x0 + w, y0 + TOP - 4), "r"))

    def bounce_panel(self, w, h, fonts):
        """Bounce's sliders, a picture kept till one of them (or what X and Y change) does: the balls are drawn
        frame by frame, and words are slow to draw on a Pi Zero."""
        from .fine import Image, ImageDraw, scale
        from .theme import ACCENT
        v = self.bounce
        key = ("panel", tuple(v["sliders"]), v["sel"], v["sound"], v["key"], v["scale"], w, h, scale(), BG, ACCENT)
        tile = self.tiles.get(key)
        if tile is None:
            tile = Image.new("RGB", (w, h), BG)
            BN.draw_panel(ImageDraw.Draw(tile), (0, 0, w, h), v, fonts)
            for k in [k for k in self.tiles if k[0] == "panel"]:
                del self.tiles[k]                      # (the one before: not wanted again soon)
            self.tiles[key] = tile
        return tile

    def bounce_box(self, x0, y0):
        """Where Bounce's shape goes on the page: under its line, beside its sliders (bounce.py's place: how big)."""
        return x0, y0 + TOP, x0 + self.w - BN.PANEL[self.w >= 960] - 2 * EDGE, y0 + self.h

    def draw_bounce(self, img, x0, y0):
        """Bounce's page but for its shape and balls, all that stays as it is from one frame to the next: its line, and
        its sliders at the right."""
        from .fine import ImageDraw
        fonts = self.bounce_fonts()
        shape_w = self.bounce_box(x0, y0)[2] - x0
        self.bounce_top(ImageDraw.Draw(img), x0, y0, shape_w)
        img.paste(self.bounce_panel(self.w - shape_w - 2 * EDGE, self.h - 12, fonts), (x0 + shape_w + EDGE, y0 + 6))

    def bounce_fonts(self):
        """Bounce's words: its shape's, and its sliders' (bigger on a bigger screen)."""
        big = self.w >= 960
        return {"bold": self.font(26 if big else 20, bold=True), "small": self.font(18 if big else 14),
                "label": self.font(19 if big else 14), "label_b": self.font(19 if big else 14, bold=True),
                "info": self.font(19 if big else 14, bold=True), "badge": self.font(15 if big else 11, bold=True),
                "caption": self.font(17 if big else 12),
                "info_h": 44 if big else 28, "knob": 9 if big else 6, "track": 6 if big else 4}

    # -- the Sequencer -------------------------------------------------------------------------------------------------
    def seq_moving(self, now):
        """Its page changes by itself just now: it's playing (the bar goes along it), or there's sound (its bars up,
        or still falling)."""
        v = self.seq
        if v["paused"]:
            return False
        heard = v["bars"] is not None and now - v["bars"][0] < SQ.BARS_KEPT and any(v["bars"][1])
        return v["playing"] or heard or max(self.seq_bars) > 0.01

    def seq_fonts(self):
        big = self.w >= 960
        return {"bold": self.font(22 if big else 18, bold=True), "small": self.font(15 if big else 13),
                "row": self.font(19 if big else 14), "row_b": self.font(19 if big else 14, bold=True),
                "note": self.font(15 if big else 11, bold=True), "arrow": 6 if big else 5,
                "step": self.font(13 if big else 10), "step_b": self.font(13 if big else 10, bold=True),
                "knob": self.font(15 if big else 13), "knob_b": self.font(15 if big else 13, bold=True)}

    def seq_knobs(self, view):
        """Its buttons (SQ.KNOBS) on its line, right of its name and ‹ ›, the last at the line's right end, where the
        pills are on its other pages: each as wide as the widest it can say, its name before that where there's room
        for all four names (else what it's set to, alone). ([their boxes], whether they're named, the gap between a
        name and what it's set to)."""
        big = self.w >= 960
        fonts = self.seq_fonts()
        f, fb = fonts["knob"], fonts["knob_b"]
        h, pad, gap = (30, 13, 9) if big else (26, 11, 7)
        can = (tuple(f"{t} BPM" for t in SQ.TEMPOS), BN.KEYS, tuple(BN.SCALES), BN.TONES)
        widest = [max(fb.getlength(v) for v in vs + (now,)) for vs, now in zip(can, SQ.knob_values(view))]
        names = [f.getlength(n) + gap for n in SQ.KNOBS]
        right = self.w - EDGE - 2
        named = sum(names) + sum(widest) + 8 * pad + 3 * KNOB_GAP <= right - self.head_end("Sequencer") - 6
        mid = TOP // 2 - 2
        boxes, x = [], right
        for n, v in zip(reversed(names), reversed(widest)):
            w = (n if named else 0) + v + 2 * pad
            boxes.insert(0, (round(x - w), mid - h // 2, round(x), mid + h // 2))
            x -= w + KNOB_GAP
        return boxes, named, gap

    def seq_layout(self):
        """Where its page's parts go (sequencer.py's layout), as many rows as it has."""
        v = self.seq
        return SQ.layout((0, TOP, self.w, self.h), self.w >= 960, len(v["grid"]),
                         bool(v["feet"]) or v["parts"][1] > 1)

    def seq_cells(self, cw, ch):
        """A cell that's on, as it's drawn (and as it is while the bar's on it), in the accent, every row's: pictures
        kept. [row: {the bar's on it: (picture, shape)}]."""
        from .fine import scale
        colour = self.seq["colour"]
        key = ("seqcell", cw, ch, BG, colour, scale())
        tiles = self.tiles.get(key)
        if tiles is None:
            lit = {head: SQ.lit_tile(cw, ch, colour, head, BG) for head in (False, True)}
            tiles = self.tiles[key] = [lit] * SQ.ROWS_MOST
        return tiles

    def seq_still(self, lay, fonts, tiles):
        """Its page with the bar nowhere on it and no bars: a picture kept till something on it changes (the bar and
        the bars are drawn frame by frame, and words are slow to draw on a Pi Zero)."""
        from .fine import Image, ImageDraw, scale
        v = self.seq
        key = ("seq", v["grid"], v["names"], v["high"], tuple(v["rows"]), v["cursor"], v["key"], v["scale"],
               v["bpm"], v["playing"], v["colour"], v["feet"], v["parts"], v["whose"], self.w, self.h, scale(), BG)
        tile = self.tiles.get(key)
        if tile is None:
            tile = Image.new("RGB", (self.w, self.h), BG)
            d = ImageDraw.Draw(tile)
            self.head(d, 0, 0, self.w, "Sequencer", "seq")
            SQ.draw_grid(tile, d, lay, v, fonts, tiles)
            boxes, named, gap = self.seq_knobs(v)
            SQ.draw_knobs(d, boxes, v, fonts, named, gap)
            big = self.w >= 960
            feet = SQ.foot_boxes(lay, v, fonts, big)
            SQ.draw_feet(d, feet, v, fonts, big)
            SQ.draw_parts(d, SQ.part_boxes(lay, v, feet, big), v, fonts, self.seq_room(lay, feet))
            for k in [k for k in self.tiles if k[0] == "seq"]:
                del self.tiles[k]                      # (the one before: not wanted again soon)
            self.tiles[key] = tile
        return tile

    @staticmethod
    def seq_room(lay, feet):
        """Where there's room from, on the line of its buttons under the grid: after the last of them."""
        return feet[-1][2] + 14 if feet else lay["feet"][0] if lay["feet"] else 0

    def seq_levels(self, now):
        """Its bars as they're drawn now: up at once to what its player last said, falling back slowly."""
        v = self.seq
        said = v["bars"]
        fresh = said[1] if said is not None and now - said[0] < SQ.BARS_KEPT else ()
        fall = SQ.BARS_FALL ** (max(0.0, min(1.0, now - self.seq_bars_at)) * 20.0)
        self.seq_bars_at = now
        self.seq_bars = [max(fresh[k] if k < len(fresh) else 0.0, self.seq_bars[k] * fall) for k in range(SQ.BARS)]
        return self.seq_bars

    def draw_seq(self, img, x0, y0):
        """The Sequencer's page: its line, its grid and its buttons (a picture kept), the column the bar's on, and the
        sound's bars. While a sound's recorded for it: how that's going, over them."""
        from .fine import ImageDraw
        v, big = self.seq, self.w >= 960
        fonts = self.seq_fonts()
        lay = self.seq_layout()
        tiles = self.seq_cells(lay["cw"], lay["ch"])
        frame = self.seq_still(lay, fonts, tiles).copy()
        d = ImageDraw.Draw(frame)
        now = time.monotonic()
        feet = SQ.foot_boxes(lay, v, fonts, big)
        parts = SQ.part_boxes(lay, v, feet, big)
        if v["playing"] and not v["paused"]:
            part, step = SQ.where(v, now)
            if part == v["parts"][0]:                  # (on another Pietato's steps: nowhere on these)
                SQ.draw_head(frame, d, lay, v, fonts, tiles, step)
            SQ.draw_parts(d, parts, v, fonts, 0, part)
        SQ.draw_bars(d, lay["bars"], self.seq_levels(now), v["colour"])
        img.paste(frame, (x0, y0))
        if self.rec is not None:                       # (its buttons are A and B then, along the bottom)
            self.rec_card(img, x0, y0)
            return
        self.taps.append(((x0, y0, x0 + self.w // 2, y0 + TOP - 4), "l"))
        self.taps.append(((x0 + self.w // 2, y0, x0 + self.w, y0 + TOP - 4), "r"))
        cw, ch = lay["cw"], lay["ch"]
        for r, y in enumerate(lay["ys"]):              # (a tap on a cell: on or off, as A there; on a row's name:
            for c, x in enumerate(lay["xs"]):          #  its sound, as X there)
                self.taps.append(((x0 + x, y0 + y, x0 + x + cw, y0 + y + ch), ("seq", r, c)))
            self.taps.append(((x0 + lay["left"], y0 + y, x0 + lay["label"], y0 + y + ch), ("seq", r, -1)))
        for row, boxes in ((SQ.KNOB_ROW, self.seq_knobs(v)[0]), (SQ.FOOT_ROW, feet), (SQ.PART_ROW, parts)):
            for k, (kx0, ky0, kx1, ky1) in enumerate(boxes):   # (on one of its buttons: its next, or it's done, as A
                at = 4 * k if row == SQ.KNOB_ROW else SQ.foot_step(v["feet"], k) if row == SQ.FOOT_ROW else k   # there;
                pad = 6 if row == SQ.PART_ROW else 0   #  on a Pietato's block: its steps)
                self.taps.append(((x0 + kx0, y0 + ky0 - pad, x0 + kx1, y0 + ky1 + pad), ("seq", row, at)))

    @staticmethod
    def cross_marks(d, x0, y0, boxes):
        """In the middle of each cross, faintly, what its four buttons are: a d-pad, and a controller's four round
        ones."""
        faint = co_mix(BG, ROW, 0.85)
        side = boxes["up"][2]
        for a, b, round_ones in (("left", "right", False), ("y", "a", True)):
            cx = x0 + (boxes[a][0] + boxes[a][2] + boxes[b][0]) / 2
            cy = y0 + boxes[a][1] + boxes[a][3] / 2
            if round_ones:
                r, far = side * 0.075, side * 0.16
                for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
                    d.ellipse((cx + dx * far - r, cy + dy * far - r, cx + dx * far + r, cy + dy * far + r), fill=faint)
            else:
                arm, half = side * 0.24, side * 0.075
                d.rounded_rectangle((cx - arm, cy - half, cx + arm, cy + half), radius=3, fill=faint)
                d.rounded_rectangle((cx - half, cy - arm, cx + half, cy + arm), radius=3, fill=faint)
                d.ellipse((cx - half * 0.5, cy - half * 0.5, cx + half * 0.5, cy + half * 0.5), fill=BG)

    def draw(self, img, x0, y0):
        from .fine import ImageDraw
        self.taps = []
        if self.seq is not None and self.bounce is None:   # (the Sequencer: its grid, and the sound's bars)
            self.draw_seq(img, x0, y0)
            return
        if self.bounce is not None:                    # (Bounce: its sliders at the right, its shape and balls)
            self.draw_bounce(img, x0, y0)
            BN.draw(ImageDraw.Draw(img), self.bounce_box(x0, y0), self.bounce, self.bounce_fonts(), time.monotonic())
            return
        d = ImageDraw.Draw(img)
        self.top(d, x0, y0)
        boxes = self.boxes()
        for pad, (x, y, w, h) in boxes.items():
            img.paste(self.tile(pad, w, h), (x0 + x, y0 + y))
            self.taps.append(((x0 + x, y0 + y, x0 + x + w, y0 + y + h), pad))
        self.cross_marks(d, x0, y0, boxes)
        if self.rec is not None:
            self.taps = []                             # (recording: its buttons are A and B, along the bottom)
            self.rec_card(img, x0, y0)
