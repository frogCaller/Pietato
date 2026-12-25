"""The Soundboard's Bounce (Apps > Soundboard, START's card > Bounce): a shape turning slowly in the middle of the page,
balls bouncing about inside it, and each of its walls a note. A ball that hits a wall plays that wall's note, and the
wall lights up a moment (the shape and its balls in the accent you picked). The notes are a scale's, from its key up,
wall after wall round the shape, so whatever's hit
sounds right with the rest: a ball that hits a wall straight on louder than one that grazes it, and heard from where
it hits, left or right. Beside it, its sliders. (screens/bounce.py: its buttons, its notes to the player, the web
page's say. soundplay.py and soundfx.py: the notes played, a few at a time, and its space, echo, tone and drone.
soundboard.py: its page, drawn with this.)

The shape's corners are 1 from its middle, and everything's measured that way: the page draws it as big as it fits.
A ball goes in a straight line at the speed it's set to, and comes off a wall as off a mirror; off one that's turning
into it, a little sooner, but never faster than it's set to (the shape turning doesn't speed the balls up).

It's drawn two ways: draw, on a picture of the page (its card's up, or the web page is looking); and an Easel, straight
in the screen's own pixels, just the shape and its balls, many times a second while they move."""
import itertools
import math
import random

SHAPES = (("Triangle", 3), ("Square", 4), ("Pentagon", 5), ("Hexagon", 6))
SCALES = {"Major": (0, 2, 4, 5, 7, 9, 11), "Minor": (0, 2, 3, 5, 7, 8, 10), "Pentatonic": (0, 2, 4, 7, 9),
          "Blues": (0, 3, 5, 6, 7, 10)}
KEYS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
TONES = ("Bell", "Marimba", "Kalimba", "Glass", "Pluck", "Pad")   # its own sounds (the player makes them):
                                                                   # Tones/Bell and so on
TONE_ROOT = 60                         # ...each made at this note (MIDI: middle C)
BALLS_MOST = 8
BALLS_FIRST = 3                        # balls in it the first time
RADIUS = 0.05                          # a ball's (of the shape's corners' distance from its middle)
SPIN_STEP, SPIN_MOST = 0.15, 1.5       # radians a second: a step of its Spin slider, and at most either way round
SPEED_STEP, SPEEDS = 0.2, (0.2, 2.4)   # (its corners' distance from its middle) a second: a step of Speed's
STEP = 1 / 120                         # seconds of each step of the balls
AGAIN = 0.06                           # seconds before a ball's heard on the same wall again (a corner: one note)
LIT = 0.3                              # seconds a wall stays lit after a ball hits it
DIM = 0.55                             # a wall's colour, not lit: this much of it (the rest the page's)
WALL = (5, 7)                          # px thick, its walls: on the GPi Case's screen, and a bigger one
MARGIN = 12                            # px from its corners to the edge of its part of the page, at least
PHASES = 8                             # an Easel's balls: drawn at this many places across a pixel, and down one
SLIDERS = (("spin", "Spin", -10, 10, 2), ("speed", "Speed", 1, 12, 4), ("space", "Reverb", 0, 10, 4),
           ("echo", "Echo", 0, 10, 3), ("tone", "Tone", 0, 10, 5), ("drone", "Drone", 0, 10, 0))
SAYS = {"spin": "Which way it turns, how fast", "speed": "How fast the balls go", "space": "A small room to a big hall",
        "echo": "Each note again, side to side", "tone": "◀ darker, ▶ brighter", "drone": "A soft note held under it"}
SLIDER = {key: (low, high, usual) for key, _, low, high, usual in SLIDERS}   # its sliders: each from, to, and as it
LEVELS = ("space", "echo", "tone", "drone")   # starts. Spin and Speed: steps of how fast; these: of its sound
ECHO_WAS = {"On": 3, "Off": 0}         # its echo, before it had a slider: on or off
QUIET = ("space", "echo", "drone")     # sliders that are off at 0
PANEL = (196, 340)                     # px wide, its sliders: on the GPi Case's screen, and a bigger one


def shape_sides(name):
    return dict(SHAPES).get(name, 6)


def root_of(key):
    """The key's own note (MIDI): from G below middle C up to F# above it, so the notes sit near the middle."""
    k = KEYS.index(key) if key in KEYS else 0
    return 60 + k if k <= 6 else 48 + k


def wall_note(k, key, scale):
    """Wall k's note (MIDI): the scale's k-th, from the key up (past the scale's top: the next octave's)."""
    steps = SCALES.get(scale, SCALES["Major"])
    octave, i = divmod(k, len(steps))
    return root_of(key) + 12 * octave + steps[i]


def note_semis(note, own, key):
    """Semitones from a sound's own note (own: MIDI, as near as the player could tell; None: it hasn't one, a drum
    say) to a wall's note, the key's notes moved to the octave nearest the sound, so it's played near its own pitch.
    With no note of its own: the scale from wherever it is."""
    root = root_of(key)
    if own is None:
        return float(note - root)
    return float(note + 12 * round((own - root) / 12) - own)


def note_name(note):
    return KEYS[note % 12]


class World:
    """The shape and the balls in it. step moves them on, and says which walls were hit, when."""

    def __init__(self, sides=6, spin=0.3, speed=0.8, rng=None):
        self.sides, self.spin, self.speed = sides, spin, speed
        self.angle = 0.0
        self.t = 0.0                    # seconds it's run
        self.balls = []                 # [its number, x, y, which way (a unit's x, y)]
        self.last = {}                  # (a ball's number, a wall) -> when it was last heard there
        self.rng = rng or random.Random()
        self.numbers = itertools.count()

    def add(self):
        """A ball, near the middle, going any way. False: there are as many as there can be."""
        if len(self.balls) >= BALLS_MOST:
            return False
        a, r = self.rng.uniform(0, 2 * math.pi), 0.2 * self.rng.random()
        self.balls.append([next(self.numbers), r * math.cos(a + 2.0), r * math.sin(a + 2.0), math.cos(a), math.sin(a)])
        return True

    def drop(self):
        """The newest ball gone. False: there's none."""
        if not self.balls:
            return False
        gone = self.balls.pop()[0]
        self.last = {k: t for k, t in self.last.items() if k[0] != gone}
        return True

    def reshape(self, sides):
        """Another shape: the balls stay where they are, pushed inside it if they're out."""
        self.sides = sides
        self.last = {}
        self.step(0.0)

    def clone(self):
        """A copy to look ahead with: where the balls will be, if nothing's pressed meanwhile."""
        c = World.__new__(World)
        c.sides, c.spin, c.speed, c.angle, c.t = self.sides, self.spin, self.speed, self.angle, self.t
        c.balls = [list(b) for b in self.balls]
        c.last, c.rng, c.numbers = dict(self.last), self.rng, self.numbers
        return c

    def walls(self):
        """Each wall's outward way (unit x, y), wall k between corners k and k + 1."""
        n, a = self.sides, self.angle
        return [(math.cos(a + math.pi * (2 * k + 1) / n), math.sin(a + math.pi * (2 * k + 1) / n)) for k in range(n)]

    def corners(self):
        return corners_of(self.sides, self.angle)

    def step(self, dt):
        """dt seconds on (a step at a time): [(the wall, when it was hit, the ball, how hard, where across)]: a ball
        that's come off it, how straight on (1: head on, as fast as it goes; less, a glancing blow), and how far left
        or right it was (-1 to 1, as the shape's drawn)."""
        hits = []
        n = max(1, math.ceil(dt / STEP - 1e-9))
        h = dt / n
        far = math.cos(math.pi / self.sides) - RADIUS     # how far a ball's middle can be from the shape's, along a
        clear = far * far                                 # wall's way out (nearer than that every way: no wall near)
        for _ in range(n):
            self.t += h
            self.angle = (self.angle + self.spin * h) % (2 * math.pi)
            ways = None
            for b in self.balls:
                num, x, y, dx, dy = b
                x += dx * self.speed * h
                y += dy * self.speed * h
                if x * x + y * y > clear:                 # (near a wall: which, if any)
                    ways = ways or self.walls()
                    for _ in range(3):                    # (in a corner, pushed in off one wall and out of the other:
                        moved = False                     #  the walls again)
                        for k, (ux, uy) in enumerate(ways):
                            out = x * ux + y * uy - far
                            if out <= 0:
                                continue
                            moved = True
                            wn = -self.spin * (y * ux - x * uy)    # (the wall's own speed, outward, where the ball is)
                            vx, vy = dx * self.speed, dy * self.speed
                            vn = vx * ux + vy * uy
                            if vn > wn:                   # (going out faster than the wall: off it, as off a mirror)
                                vx -= 2 * (vn - wn) * ux
                                vy -= 2 * (vn - wn) * uy
                                sp = math.hypot(vx, vy)
                                if sp > 1e-9:
                                    dx, dy = vx / sp, vy / sp
                                key = (num, k)
                                if self.t - self.last.get(key, -1.0) >= AGAIN:
                                    hard = min(1.0, (vn - wn) / self.speed) if self.speed > 0 else 1.0
                                    hits.append((k, self.t, num, round(hard, 3), round(x - out * ux, 3)))
                                self.last[key] = self.t
                            x -= out * ux                 # (inside again)
                            y -= out * uy
                        if not moved:
                            break
                    else:                                 # (still out, deep in a sharp corner: towards the middle
                        most = max(x * ux + y * uy for ux, uy in ways) / far   # till it's in)
                        if most > 1.0:
                            x, y = x / most, y / most
                b[1:] = x, y, dx, dy
        return hits

    def inside(self, slack=1e-6):
        """Every ball inside every wall (the tests')."""
        far = math.cos(math.pi / self.sides) - RADIUS
        return all(x * ux + y * uy <= far + slack for _, x, y, _, _ in self.balls for ux, uy in self.walls())


def slider_words(key, v):
    """A slider's value, as its page says it: Spin either way (+ anticlockwise), Off for the sound's at 0."""
    if key == "spin":
        return f"{v:+d}" if v else "0"
    return "Off" if key in QUIET and v == 0 else str(v)


def draw_panel(d, box, view, fonts):
    """Its sliders, at the right of the page: X and Y at the top (its sound, its scale: each button's the next),
    then each slider, the one ▲▼ picked lit, its value at its right (◀▶ move it), and under them a few words on what
    it does."""
    from .theme import ACCENT, ACCENTS, BG, BODY, co_mix, MUTED, ROW, TEXT
    x0, y0, x1, y1 = box
    hues = dict(ACCENTS)
    ih = fonts["info_h"]
    r = ih * 0.32
    rows = view["sliders"]
    says = SAYS.get(rows[view["sel"] % len(rows)][0], "") if rows else ""
    f = fonts["caption"]
    while len(says) > 3 and f.getlength(says) > x1 - x0 - 12:
        says = says[:-2].rstrip() + "…"
    d.text((x0 + 12, y1 - ih * 0.4), says, font=f, fill=MUTED, anchor="lm")
    y1 -= ih * 0.8
    for (letter, colour), words in ((("X", hues["Pink"]), view["sound"]), (("Y", hues["Gold"]), view["scale"])):
        mid = y0 + ih / 2
        d.ellipse((x0 + 6, mid - r, x0 + 6 + 2 * r, mid + r), fill=colour)
        d.text((x0 + 6 + r, mid), letter, font=fonts["badge"], fill=co_mix(colour, (16, 19, 23), 0.85), anchor="mm")
        f = fonts["info"]
        room = x1 - x0 - 2 * r - 22
        while len(words) > 3 and f.getlength(words) > room:
            words = words[:-2].rstrip() + "…"
        d.text((x0 + 2 * r + 16, mid), words, font=f, fill=TEXT, anchor="lm")
        y0 += ih
    y0 += 6
    rh = (y1 - y0) / max(1, len(rows))
    knob, thick = fonts["knob"], fonts["track"]
    for i, (key, label, v, low, high) in enumerate(rows):
        on = i == view["sel"]
        top = y0 + i * rh
        if on:
            d.rounded_rectangle((x0, top + 1, x1, top + rh - 2), radius=10, fill=ROW)
        ly, ty = top + rh * 0.36, top + rh * 0.72
        tx0, tx1 = x0 + 12 + knob, x1 - 12 - knob
        d.text((x0 + 12, ly), label, font=fonts["label_b" if on else "label"], fill=TEXT if on else BODY, anchor="lm")
        words = slider_words(key, v)
        f = fonts["label_b" if on else "label"]
        vx = x1 - 12
        if on:                                         # (◀ and ▶ either side of it: they move it)
            a = knob * 0.7
            d.polygon([(vx, ly), (vx - a, ly - a), (vx - a, ly + a)], fill=ACCENT)
            vx -= a + 8
            d.text((vx, ly), words, font=f, fill=TEXT, anchor="rm")
            lx = vx - f.getlength(words) - 8
            d.polygon([(lx - a, ly), (lx, ly - a), (lx, ly + a)], fill=ACCENT)
        else:
            d.text((vx, ly), words, font=f, fill=MUTED, anchor="rm")
        at = (v - low) / (high - low) if high > low else 0.0
        kx = tx0 + (tx1 - tx0) * at
        zero = tx0 + (tx1 - tx0) * ((0 - low) / (high - low) if low < 0 else 0.0)   # (Spin: from the middle)
        d.rounded_rectangle((tx0, ty - thick / 2, tx1, ty + thick / 2), radius=thick / 2,
                            fill=co_mix(BG, TEXT, 0.14))
        a, b = sorted((zero, kx))
        if b - a >= 1:
            d.rounded_rectangle((a, ty - thick / 2, b, ty + thick / 2), radius=thick / 2,
                                fill=ACCENT if on else co_mix(BG, TEXT, 0.38))
        k = knob if on else knob * 0.8
        d.ellipse((kx - k, ty - k, kx + k, ty + k), fill=TEXT if on else co_mix(BG, TEXT, 0.6))


def place(box):
    """Where the shape goes in its part of the page (box: x0, y0, x1, y1), as big as fits: (its middle's x, y, how far
    its corners are from there, how thick its walls are, how far a ball's edge is from its middle), px."""
    x0, y0, x1, y1 = box
    r = min(x1 - x0, y1 - y0) / 2 - MARGIN
    return (x0 + x1) / 2, (y0 + y1) / 2, r, WALL[r > 220], max(4, r * RADIUS)


def glow_of(lit, now):
    """How lit a wall is (lit: when a ball last hit it): 1 as it's hit, down to 0 LIT seconds after."""
    return min(1.0, max(0.0, 1.0 - (now - lit) / LIT)) if lit else 0.0


def corners_of(sides, angle):
    """The shape's corners, turned to angle, 1 from its middle."""
    return [(math.cos(angle + 2 * math.pi * k / sides), math.sin(angle + 2 * math.pi * k / sides))
            for k in range(sides)]


def wall_shapes(corners, cx, cy, r, width):
    """Each wall as the page draws it: a four-cornered piece of the shape's outline, `width` thick, cut along the
    line from the shape's middle through each of its corners, so two walls meet exactly, in a point (corners: the
    shape's, 1 from its middle; r: that 1 in px). Wall k: between corners k and k + 1."""
    n = len(corners)
    half = (width - 0.5) / 2 / math.cos(math.pi / n)      # (along a corner's line: further than across a wall. A
                                                          #  piece's edge is drawn too: a little less, to be as thick)
    out = [(cx + (r + half) * x, cy - (r + half) * y) for x, y in corners]   # (the page's y goes down)
    inn = [(cx + (r - half) * x, cy - (r - half) * y) for x, y in corners]
    return [[out[k], out[(k + 1) % n], inn[(k + 1) % n], inn[k]] for k in range(n)]


def draw(d, box, view, fonts, now):
    """The shape and its balls, in one colour (the accent: its walls dim, lit a moment when hit), as big as fits in box
    (the page under its top line). Its walls are one outline, as thick all the way round: a wall that's hit is
    brighter from corner to corner, and nothing shows where two walls meet. view: what screens/soundboard.py says of
    it (soundboard.py's Soundboard.bounce)."""
    from .theme import BG, co_mix
    cx, cy, r, wall, br = place(box)
    colour = view["colour"]
    dim = co_mix(BG, colour, DIM)
    for shape, lit in zip(wall_shapes(view["corners"], cx, cy, r, wall), view["lit"]):
        glow = glow_of(lit, now)
        d.polygon(shape, fill=co_mix(dim, colour, glow) if glow else dim)
    for x, y in view["balls"]:
        bx, by = cx + r * x, cy - r * y
        d.ellipse((bx - br, by - br, bx + br, by + br), fill=colour)
    draw_words(d, box, view, fonts)


def draw_words(d, box, view, fonts):
    """What's said in the middle of the shape: that it's paused, or that there are no balls in it."""
    from .theme import BG, co_mix, TEXT
    cx, cy = place(box)[:2]
    if view["paused"]:
        d.text((cx, cy), "Paused", font=fonts["bold"], fill=TEXT, anchor="mm")
    elif not view["balls"]:
        d.text((cx, cy), "A adds a ball", font=fonts["small"], fill=co_mix(BG, TEXT, 0.6), anchor="mm")


def filled(mask):
    """Rows of True and False: each row True all the way from its first to its last (a notice's shape, from where
    it's changed the page: the words in it too)."""
    import numpy as np
    return (np.maximum.accumulate(mask, axis=1)
            & np.maximum.accumulate(mask[:, ::-1], axis=1)[:, ::-1])


class Easel:
    """The shape and its balls drawn straight in the screen's own pixels, their edges smooth. On a piece of the page as
    it stands (lay: rows of packed pixels, the page's own colour where the shape goes), each frame draws just the
    pixels they're on: how much of each is the shape's is worked out for it (0 to 255), and table has the screen's
    pixel for that much of the shape's colour over the page's. It costs a small part of what drawing the page and
    scaling it up to the screen does, so a small chip draws it several times as often.

    middle: where the shape's middle is on that piece; r, wall, ball: how far its corners are from there, how thick its
    walls are and how far a ball's edge is from its middle: all in the screen's pixels."""

    def __init__(self, table, middle, r, wall, ball):
        import numpy as np
        self.np = np
        self.table, self.middle, self.r, self.half = table, middle, r, wall / 2
        self.sides = 0
        self.reach = math.ceil(ball) + 1               # a ball: a disc, ready drawn, at each place in a pixel its
        span = np.arange(-self.reach, self.reach + 2) + 0.5            # middle can be (PHASES across, as many down)
        off = span[None, :] - ((np.arange(PHASES) + 0.5) / PHASES)[:, None]
        far = np.sqrt(off[:, None, :, None] ** 2 + off[None, :, None, :] ** 2)
        self.disc = (np.clip(ball + 0.5 - far, 0.0, 1.0) * 255 + 0.5).astype(np.uint8)

    def lay(self, paper, over=None):
        """The piece of the page to draw on, from the next frame on; over: what's on top of it all there (a notice), as
        rows of True where it is, or None."""
        np = self.np
        self.out = np.array(paper)                     # the picture: a copy, in one piece (each frame's drawn on it)
        self.levels = np.zeros(self.out.shape, np.uint8)   # how much of the shape's colour each pixel has
        self.pixels, self.shades = self.out.reshape(-1), self.levels.reshape(-1)   # (them again, one after another)
        self.walls, self.discs = None, []              # what the last frame drew: where its walls are, and its balls
        self.over = None
        if over is not None and over.any():
            rows, cols = np.nonzero(over.any(axis=1))[0], np.nonzero(over.any(axis=0))[0]
            at = (slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1))
            self.over = (at, over[at], self.out[at].copy())

    def shape(self, sides):
        """Another shape: what's the same for each of its frames, however it's turned."""
        np = self.np
        self.sides = sides
        self.out_at = math.pi * (2 * np.arange(sides) + 1) / sides    # each wall's way out, before it's turned
        self.far, self.slope = self.r * math.cos(math.pi / sides), math.tan(math.pi / sides)
        self.edge = self.half + 0.5                    # from the middle of a wall to where there's none of it
        self.length = (self.far + self.edge) * self.slope             # from the middle of a wall to its end
        self.along = np.arange(math.ceil(2 * (self.length + 0.7072 * self.edge)) + 2)   # (as far as one goes, turned
        self.across = np.arange(math.ceil(2.8285 * self.edge) + 1)                      #  any way, and as thick)

    def draw(self, sides, angle, balls, lit):
        """The shape turned to angle, each wall lit so much (0 to 255), and the balls ((x, y), of its corners'
        distance): the paper with them on it."""
        np = self.np
        if self.walls is not None:                     # (the last frame's, gone: the page's own colour there)
            self.shades[self.walls] = 0
            self.pixels[self.walls] = self.table[0]
        for at in self.discs:
            self.levels[at] = 0
            self.out[at] = self.table[0]
        self.draw_walls(sides, angle, lit)
        self.discs = [at for x, y in balls for at in (self.draw_ball(x, y),) if at is not None]
        if self.over is not None:
            at, mask, top = self.over
            np.copyto(self.out[at], top, where=mask)
        return self.out

    def draw_walls(self, sides, angle, lit):
        """The walls. Each is gone along a line of pixels at a time (down the page a wall that's more upright than
        not, across it one that isn't), and across it at each line: as far as each pixel is from the middle of the
        wall, so much of it is the wall's; past a corner, the next one's. All of them at once: an array's row each."""
        np = self.np
        if sides != self.sides:
            self.shape(sides)
        turn = self.out_at + angle
        ux, uy = np.cos(turn), -np.sin(turn)           # its way out, on the page (y goes down)
        tall = np.abs(ux) >= np.abs(uy)                # (upright: gone along down the page)
        cx, cy = self.middle
        u, v = np.where(tall, ux, uy)[:, None], np.where(tall, uy, ux)[:, None]   # ...across a line, and along it
        mid, on = np.where(tall, cx, cy)[:, None], np.where(tall, cy, cx)[:, None]
        first = np.floor(on + self.far * v - self.edge * np.abs(v) - self.length * np.abs(u))
        b = first + self.along + 0.5 - on              # each line, from the shape's middle
        start = np.floor(mid + (self.far - b * v) / u - self.edge / np.abs(u))   # ...and its first pixel
        a = start + 0.5 - mid
        small = np.float32                             # (figures half as long: quicker, and near enough)
        u32, v32 = u.astype(small)[:, :, None], v.astype(small)[:, :, None]
        across = self.across.astype(small)
        out = (a * u + b * v).astype(small)[:, :, None] + across * u32         # how far out each pixel is, that
        side = (b * u - a * v).astype(small)[:, :, None] - across * v32        # wall's way; how far along the wall
        much = small(self.edge) - np.abs(out - small(self.far))
        its = (much > 0) & (np.abs(side) <= out * small(self.slope))
        w = self.out.shape[1]
        step, line = np.where(tall, 1, w)[:, None], np.where(tall, w, 1)[:, None]
        at = (start.astype(np.intp) * step + (first.astype(np.intp) + self.along) * line)[:, :, None] \
            + (self.across * step)[:, None, :]
        self.walls = at = at[its]
        level = (np.minimum(much, small(1)) * np.asarray(lit, small)[:, None, None])[its].astype(np.uint8)
        self.shades[at] = level
        self.pixels[at] = self.table[level]

    def draw_ball(self, x, y):
        """A ball, over what's there (where it is on the paper; None: off its edge)."""
        px, py, k = self.middle[0] + self.r * x, self.middle[1] - self.r * y, self.reach
        x0, y0 = math.floor(px), math.floor(py)
        h, w = self.out.shape
        if not (k <= x0 < w - k - 1 and k <= y0 < h - k - 1):
            return None
        at = (slice(y0 - k, y0 + k + 2), slice(x0 - k, x0 + k + 2))
        tile = self.levels[at]
        self.np.maximum(tile, self.disc[int((py - y0) * PHASES), int((px - x0) * PHASES)], out=tile)
        self.out[at] = self.table[tile]
        return at
