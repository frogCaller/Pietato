"""The bot's face: two big eyes and a little mouth, drawn as shapes (sharp at any size), that blink, glance about,
and show what it's doing (listening, thinking, talking) and how it feels (happy, sorry, curious, sleepy, cool). In
the colour you pick, on the background you pick, its eyes and mouth the shape you make them, with eyelashes if you
like (the Bot's Character).
face_state() says how it looks at a moment; draw_face() draws it; face_wait() says when it next changes, so the
screen is only drawn again when it does (a blink, a glance), not all the time. FacePaint draws it with soft edges, to
a part of a pixel, each of its parts (an eye, its mouth) kept once it's drawn: many times a second, on a small Pi too.
Just its face, on the whole screen (screens/bot.py): it looks round the room, going from one place on the screen to
another now and then, its eyes first (roam_at, Roam)."""
import math

from .fine import big_font
from .theme import BG

LOOKS = ("idle", "happy", "sad", "cool", "curious", "sleepy", "thinking", "listening", "talking", "alert")
MOODS = {   # the bot's moods (bot.py's friend_face) as looks
    "happy": "happy", "pleased": "idle", "cool": "cool", "curious": "curious", "sorry": "sad", "worried": "sad",
    "sleepy": "sleepy", "thinking": "thinking", "plain": "idle", "surprised": "alert"}
BLINK = 0.16               # seconds a blink takes
GLANCE = 0.28              # ...and a glance, from one place to the next
BUSY_FPS = 12              # frames a second while it's talking, thinking or listening (the rest: as it changes)...
MOVE_FPS = 20              # ...through a blink or a glance...
SLEEPY_FPS = 5             # ...and while it dozes (its eyes and its z's drift slowly)
SLEEPY_MOST = 15           # (where it's drawn smoothly, as many as the machine manages; dozing, no more than this)
STILL = ("thinking", "listening", "talking", "alert")   # (looks whose eyes don't glance about)
LISTEN_GAP = 0.05          # listening: its sound's arcs start this far (of its size) past the eye's edge
THINK_DOTS = 0.5           # thinking: its dots this far (of its size) above its middle, a gap above its eyes
THINK_RATE = 3.0           # ...as many of them light up a second, one after another, each swelling and fading
LASH_WIDE = 0.032          # an eyelash: a short stroke this wide (of its size) where it leaves the eye...
LASH_TIP = 0.5             # ...narrowing to this much of that at its end, rounded off there
LASHES = ((38, 0.06), (60, 0.065), (82, 0.06))   # three on each eye's top outer corner: where (degrees round from
                           # straight up), and how long (of its size); each pointing a little further out than that

# its shape (the Bot's Character): each a step from 0 to 10, as bot.txt keeps them. Their defaults: as it's always looked
SHAPE_DEFAULTS = {"eye_size": 5, "eye_height": 5, "eye_corners": 10, "eye_gap": 3, "mouth_size": 5}
LISTEN_MOST = 0.58         # listening: its sound's arcs start no further out than this (of its size), eyes far apart
SHAPE_MOST = 10
ROAM_SLOT = 9.0            # looking round the room: every so many seconds it may go somewhere else on the screen...
ROAM_SECS = 1.1            # ...taking this long to get there...
ROAM_LEAD = 0.25           # ...its eyes turning that way this long before it sets off...
ROAM_HOME = 0.4            # ...and this long back to the middle, when it has something to do (listening, thinking)
ROAM_LOOKS = ("idle", "happy", "sad", "cool", "curious")   # the looks it goes about with (the rest: in the middle)
ROAMS = ((0, 0), (0, 0), (0, 0), (0, 0), (-1, 0), (1, 0), (-0.8, -1), (0.8, -1), (-0.9, 0.9), (0.9, 0.9), (0, -1))

# Its colours (the Bot's Character: Face, Background), each picked on its own: on just its face, up and down go from
# one face colour to the next, left and right from one background to the next
FACE_COLOURS = (("White", (236, 239, 243)), ("Sky", (128, 196, 255)), ("Aqua", (94, 224, 222)),
                ("Mint", (120, 230, 168)), ("Lime", (196, 236, 110)), ("Lemon", (255, 226, 102)),
                ("Peach", (255, 178, 128)), ("Coral", (255, 128, 112)), ("Pink", (255, 140, 196)),
                ("Lilac", (196, 164, 255)), ("Black", (26, 28, 34)))
FACE_BACKS = (("Dark", BG), ("Black", (0, 0, 0)), ("Navy", (18, 32, 66)), ("Teal", (12, 58, 62)),
              ("Forest", (16, 52, 34)), ("Plum", (54, 26, 66)), ("Wine", (74, 20, 38)), ("Sky", (58, 124, 196)),
              ("Pink", (206, 86, 142)), ("Gold", (200, 150, 40)), ("White", (232, 235, 240)))


def _hash(n):
    """A steady pseudo-random number in [0, 1) for each whole n: the same face at the same moment."""
    n = (int(n) * 2654435761 + 0x9E3779B9) & 0xFFFFFFFF
    n ^= n >> 15
    n = (n * 2246822519) & 0xFFFFFFFF
    n ^= n >> 13
    return (n & 0xFFFF) / 65536.0


def _blink_at(k):
    """When the blink in the k-th four seconds starts (and whether it's a double one)."""
    return k * 4.0 + 0.4 + _hash(k) * 2.8, _hash(k + 7919) < 0.18


def _openness(t, look):
    """How open the eyes are at t: 1 open, 0 shut (a blink every few seconds)."""
    if look == "sleepy":
        return 0.18 + 0.06 * math.sin(t * 1.3)
    k = math.floor(t / 4.0)
    for kk in (k - 1, k):
        start, double = _blink_at(kk)
        for s in ((start, start + BLINK + 0.12) if double else (start,)):
            if s <= t < s + BLINK:
                return abs(math.cos(math.pi * (t - s) / BLINK))
    return 1.0


GAZES = ((0, 0), (0, 0), (0, 0), (-1, 0), (1, 0), (-0.7, -0.6), (0.7, -0.6), (0, 0.5), (-1, 0.3), (1, 0.3))


def _gaze_at(k):
    """Where the eyes rest in the k-th three seconds."""
    return GAZES[int(_hash(k + 101) * len(GAZES))]


def _gaze(t, look):
    """Where the eyes look at t ((-1..1, -1..1): left to right, up to down), moving from one place to the next."""
    if look == "thinking":
        return 0.75, -0.75
    if look in STILL:
        return 0.0, 0.0
    k = math.floor(t / 3.0)
    here, was = _gaze_at(k), _gaze_at(k - 1)
    into = t - k * 3.0
    if into < GLANCE:
        e = into / GLANCE
        e = e * e * (3 - 2 * e)
        return was[0] + (here[0] - was[0]) * e, was[1] + (here[1] - was[1]) * e
    return here


def roam_at(k):
    """Where the face rests in the k-th ROAM_SLOT seconds, of how far it can go from the screen's middle ((-1..1,
    -1..1): left to right, up to down): more often in the middle than anywhere else."""
    return ROAMS[int(_hash(k + 4099) * len(ROAMS))]


def _ease(e):
    e = max(0.0, min(1.0, e))
    return e * e * (3 - 2 * e)


class Roam:
    """Its way from one place on the screen to another (each of how far it can go: roam_at's), setting off at t0 and
    there secs later. led: its eyes turn that way first, ROAM_LEAD before it sets off, and look about again as it
    gets there."""

    def __init__(self, was, to, t0, secs, led=False):
        self.was, self.to, self.t0, self.secs, self.led = tuple(was), tuple(to), t0, secs, led

    def at(self, t):
        """Where it is at t."""
        e = 1.0 if self.secs <= 0 else _ease((t - self.t0) / self.secs)
        return tuple(a + (b - a) * e for a, b in zip(self.was, self.to))

    def moving(self, t):
        """It's on its way at t (or its eyes are, before it)."""
        return self.was != self.to and (self.t0 - ROAM_LEAD if self.led else self.t0) <= t < self.t0 + self.secs

    def lead(self, t):
        """Where its eyes are led at t, and how much (dx, dy, 0..1): None when they aren't (it isn't on its way)."""
        if not self.led or not self.moving(t):
            return None
        dx, dy = self.to[0] - self.was[0], self.to[1] - self.was[1]
        m = max(abs(dx), abs(dy)) or 1.0
        there = self.t0 + self.secs
        k = min(_ease((t - (self.t0 - ROAM_LEAD)) / GLANCE), 1.0 - _ease((t - (there - self.secs * 0.45))
                                                                         / (self.secs * 0.45)))
        return dx / m, dy / m, k


def face_state(look, t, lead=None):
    """How the face is at time t: (how open the eyes are, where they look (dx, dy), how open the mouth is,
    how much bigger the eyes are). lead: where its eyes are led instead, and how much (Roam's)."""
    look = look if look in LOOKS else "idle"
    opened = _openness(t, look)
    dx, dy = _gaze(t, look)
    if lead:
        dx, dy = dx + (lead[0] - dx) * lead[2], dy + (lead[1] - dy) * lead[2]
    mouth = 0.0
    if look == "talking":                              # (a beat to its words: never quite the same twice)
        mouth = max(0.0, 0.55 + 0.45 * math.sin(t * 13.0) * math.sin(t * 4.1 + 1.0))
    grow = 1.0
    if look == "listening":
        grow = 1.08 + 0.03 * math.sin(t * 5.0)
    elif look == "alert":
        grow = 1.14
    return opened, (dx, dy), mouth, grow


def face_wait(look, t, fps=None):
    """Seconds until the face looks different from how it looks at t (for when to draw it next): a frame every
    twentieth of a second through a blink or a glance, none between them. fps: as many frames a second as that instead,
    while it moves (where it's drawn smoothly)."""
    if look in ("talking", "thinking", "listening"):
        return 1.0 / (fps or BUSY_FPS)
    if look == "sleepy":
        return 1.0 / (min(fps, SLEEPY_MOST) if fps else SLEEPY_FPS)
    k = math.floor(t / 4.0)
    soon = []
    for kk in (k - 1, k, k + 1):
        start, double = _blink_at(kk)
        end = start + BLINK + (BLINK + 0.12 if double else 0)
        if start <= t < end:
            return 1.0 / (fps or MOVE_FPS)
        if start > t:
            soon.append(start - t)
    if look not in STILL:
        g = math.floor(t / 3.0)
        if t - g * 3.0 < GLANCE and _gaze_at(g) != _gaze_at(g - 1):
            return 1.0 / (fps or MOVE_FPS)
        n = g + 1
        while _gaze_at(n) == _gaze_at(n - 1) and n < g + 8:   # (the next time they move)
            n += 1
        soon.append(n * 3.0 - t)
    return max(0.02, min(soon))


def thinking_dot(k, t):
    """How lit the k-th of its three thinking dots is at t, 0 to 1: each swells as its turn comes, and fades into the
    next one's."""
    off = abs((t * THINK_RATE - k - 0.5 + 1.5) % 3.0 - 1.5)        # (of a turn, from the middle of its own)
    return _ease(1.25 - off * 1.25)


def _mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def shape_step(v, default):
    """A step of its shape (0 to 10) from what bot.txt says: its default if it isn't a number."""
    try:
        return max(0, min(SHAPE_MOST, int(round(float(str(v).split()[0])))))
    except (TypeError, ValueError, IndexError):
        return default


def face_shape(steps=None):
    """Its shape from its steps (the Bot's Character; one not given: its default): how big its eyes are (size), how
    tall (tall), how round their corners (round: of the smaller of their width and height), how far apart their
    middles (gap: of the face's size: from close together at 0, by way of as it's always been at 3, to near its
    sides at 10), and how big its mouth (mouth)."""
    s = {k: shape_step((steps or {}).get(k), d) for k, d in SHAPE_DEFAULTS.items()}
    return {"size": 1 + (s["eye_size"] - 5) * 0.06, "tall": 1 + (s["eye_height"] - 5) * 0.09,
            "round": 0.48 - (10 - s["eye_corners"]) * 0.048, "gap": 0.46 + (s["eye_gap"] - 3) * 0.04,
            "mouth": 1 + (s["mouth_size"] - 5) * 0.08}


def face_colours(colour, back):
    """(its face's colour, its background's) for a face colour and a background, by their names (one that isn't:
    the first of them)."""
    return dict(FACE_COLOURS).get(colour, FACE_COLOURS[0][1]), dict(FACE_BACKS).get(back, FACE_BACKS[0][1])


def _lash(d, x, y, ux, uy, length, wide, colour):
    """An eyelash: a short stroke from (x, y) out along (ux, uy), wide across where it leaves the eye, narrowing
    toward its end, and rounded off there (no wider than the stroke itself)."""
    px, py = -uy, ux                                   # (square to it)
    tip = wide * LASH_TIP
    ex, ey = x + ux * (length - tip / 2), y + uy * (length - tip / 2)   # (where the rounding begins)
    pts = [(x + px * wide / 2, y + py * wide / 2), (ex + px * tip / 2, ey + py * tip / 2)]
    a0 = math.atan2(py, px)
    for k in range(1, 8):                              # (round over its end: half a circle, its own width)
        a = a0 - math.pi * k / 8
        pts.append((ex + math.cos(a) * tip / 2, ey + math.sin(a) * tip / 2))
    pts += [(ex - px * tip / 2, ey - py * tip / 2), (x - px * wide / 2, y - py * wide / 2)]
    d.polygon(pts, fill=colour)


def _corner_lashes(d, box, r, side, size, colour, down=False):
    """Eyelashes on the top outer corner of box (x0, y0, x1, y1: an eye, or a lens), its corners r round, side -1 for
    the left eye, 1 the right: three short strokes standing out from its edge. down: on its bottom outer corner
    instead, pointing down (shut eyes', asleep)."""
    x0, y0, x1, y1 = box
    r = max(0.5, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    up = 1 if down else -1                             # (which way is up, for this corner)
    ccx, ccy = (x1 - r if side > 0 else x0 + r), (y1 - r if down else y0 + r)
    wide = max(1.0, size * LASH_WIDE)
    for at, long in LASHES:
        a, b = math.radians(at), math.radians(at + 6)
        bx, by = ccx + side * math.sin(a) * (r - wide * 0.3), ccy + up * math.cos(a) * (r - wide * 0.3)
        _lash(d, bx, by, side * math.sin(b), up * math.cos(b), size * long, wide, colour)


def _slant_lashes(d, ax, ay, bx, by, side, size, colour):
    """Eyelashes on the outer end of a sorry eye's slanted top (from (ax, ay), its inner end, to (bx, by), its outer
    one): standing out from it, the outermost a little further out."""
    dx, dy = bx - ax, by - ay
    n = math.hypot(dx, dy) or 1.0
    base = math.atan2(abs(dy) / n, abs(dx) / n)        # (square to it, up and outward: degrees out from straight up)
    wide = max(1.0, size * LASH_WIDE)
    for (at, long), t, turn in zip(LASHES, (0.55, 0.74, 0.93), (0, 14, 28)):
        b = base + math.radians(turn)
        _lash(d, ax + dx * t, ay + dy * t, side * math.sin(b), -math.cos(b), size * long, wide, colour)


def draw_face(d, cx, cy, size, look, t, colour, back, font=None, lashes=False, shape=None, lead=None):
    """The face, size across, its middle at cx, cy, in colour on back (what's behind it: its eyes' shapes are cut
    with it). font: for a sleepy face's z's. lashes: eyelashes on its eyes (on its glasses, when it wears them).
    shape: its eyes' and mouth's (face_shape's; None: as it's always looked). lead: where its eyes are led (Roam's)."""
    look = look if look in LOOKS else "idle"
    sh = shape or face_shape()
    opened, (gx, gy), mouth, grow = face_state(look, t, lead)
    ew, eh = size * 0.25 * grow * sh["size"], size * 0.36 * grow * sh["size"] * sh["tall"]   # an eye
    gap = size * max(sh["gap"], 0.25 * grow * sh["size"] * 1.06)   # between their middles (never touching)
    lash = size * sh["size"]                                        # (its lashes: as big as its eyes)
    ox, oy = gx * size * 0.07, gy * size * 0.06                     # where they look
    ey = cy - size * 0.08 + oy
    soft = _mix(back, colour, 0.18)
    for side in (-1, 1):
        ex = cx + side * gap / 2 + ox
        w, h = ew, eh
        if look == "curious":                          # (one eyebrow up: one eye bigger)
            k = 1.15 if side > 0 else 0.86
            w, h = ew * k, eh * k
        hh = max(size * 0.035, h * opened)
        box = (ex - w / 2, ey - hh / 2, ex + w / 2, ey + hh / 2)
        r = min(w, hh) * sh["round"]
        if look == "cool":                             # (dark glasses: the eyes behind them)
            continue
        d.rounded_rectangle(box, radius=r, fill=colour)
        if look == "happy" and opened > 0.5:           # smiling eyes: their lower halves cut away in a curve
            cut = h * 0.62
            d.ellipse((ex - w * 0.75, ey + h * 0.5 - cut * 0.55, ex + w * 0.75, ey + h * 0.5 + cut * 1.1), fill=back)
        elif look == "sad" and opened > 0.5:           # their outer tops slanting down
            x_out = ex + side * w * 0.62
            d.polygon([(x_out, ey - h * 0.62), (ex - side * w * 0.62, ey - h * 0.62), (x_out, ey - h * 0.02)],
                      fill=back)
        elif look == "sleepy":
            pass
        elif opened > 0.6 and look not in ("happy",):  # a glint, top left of each eye
            gr = w * 0.13
            d.ellipse((ex - w * 0.22 - gr, ey - hh * 0.24 - gr, ex - w * 0.22 + gr, ey - hh * 0.24 + gr), fill=soft
                      if colour == back else _mix(colour, (255, 255, 255), 0.6))
        if lashes and look == "sad" and opened > 0.5:  # (along its slanted top)
            _slant_lashes(d, ex - side * w * 0.3, ey - h * 0.62 + h * 0.6 * 0.26, ex + side * w * 0.5,
                          ey - h * 0.62 + h * 0.6 * 0.9, side, lash, colour)
        elif lashes:
            _corner_lashes(d, box, r, side, lash, colour, down=look == "sleepy")
    if look == "cool":                                 # the glasses: a bar, two lenses, a shine
        lw, lh = min(size * 0.36 * sh["size"], gap * 0.96), size * 0.26 * sh["size"]
        lr = size * 0.08 * sh["size"] * sh["round"] / 0.48       # (their corners: as round as its eyes')
        y0 = ey - lh / 2
        d.rounded_rectangle((cx - gap / 2 - lw / 2 + ox, y0, cx + gap / 2 + lw / 2 + ox, y0 + size * 0.05),
                            radius=size * 0.02, fill=colour)
        for side in (-1, 1):
            lx = cx + side * gap / 2 + ox
            d.rounded_rectangle((lx - lw / 2, y0, lx + lw / 2, y0 + lh), radius=lr, fill=colour)
            d.line((lx - lw * 0.28, y0 + lh * 0.3, lx - lw * 0.08, y0 + lh * 0.12), fill=back, width=max(1, round(
                size * 0.02)))
            if lashes:                                 # (over its glasses, at their outer corners)
                _corner_lashes(d, (lx - lw / 2, y0, lx + lw / 2, y0 + lh), lr, side, lash, colour)
    # the mouth: under its eyes (lower, below tall ones, while it fits), as big as you made it
    low = -0.08 + 0.18 * sh["size"] * sh["tall"]                    # (its eyes' bottom, of its size, open)
    my = cy + size * min(0.36, 0.45 - 0.102 * sh["mouth"], max(0.27, low + 0.12)) + oy * 0.5
    mw = size * 0.17 * sh["mouth"]
    mx = cx + ox * 0.6
    line = max(1, round(size * 0.028))
    if look == "talking":                              # (opening no further than its eyes, when they're tall)
        mh = size * (0.03 + 0.11 * mouth) * sh["mouth"]
        mh = min(mh, max(size * 0.03, 2 * (my - cy - size * low) - size * 0.06))
        d.rounded_rectangle((mx - mw * 0.55, my - mh / 2, mx + mw * 0.55, my + mh / 2), radius=min(mh, mw) * 0.45,
                            fill=colour)
    elif look in ("happy",):
        d.chord((mx - mw, my - mw * 0.75, mx + mw, my + mw * 0.6), 10, 170, fill=colour)
    elif look == "sad":
        d.arc((mx - mw * 0.8, my, mx + mw * 0.8, my + mw * 1.1), 200, 340, fill=colour, width=line)
    elif look in ("curious", "alert"):
        r = size * (0.045 if look == "curious" else 0.06) * sh["mouth"]
        d.ellipse((mx - r, my - r, mx + r, my + r), outline=colour, width=line)
    elif look == "sleepy":
        d.line((mx - mw * 0.4, my, mx + mw * 0.4, my), fill=colour, width=line)
    elif look == "thinking":
        d.line((mx - mw * 0.2, my + size * 0.01, mx + mw * 0.6, my - size * 0.02), fill=colour, width=line)
    elif look == "cool":
        d.arc((mx - mw * 0.5, my - mw * 0.8, mx + mw * 0.9, my + mw * 0.3), 30, 120, fill=colour, width=line)
    else:                                              # idle, listening: a little smile
        d.arc((mx - mw * 0.7, my - mw * 0.9, mx + mw * 0.7, my + mw * 0.35), 25, 155, fill=colour, width=line)
    # what goes with it
    if look == "thinking":                             # three dots, one after another, well clear of its eyes
        for k in range(3):
            on = thinking_dot(k, t)
            r = size * (0.024 + 0.008 * on)
            x = cx + size * 0.36 + k * size * 0.1
            y = min(cy - size * THINK_DOTS, ey - eh / 2 - size * 0.07)   # (above tall eyes, too)
            d.ellipse((x - r, y - r, x + r, y + r), fill=_mix(back, colour, 0.18 + 0.82 * on))
    elif look == "listening":                          # sound coming in, from one side (a little way off the eye)
        for k in range(3):
            phase = (t * 1.6 - k * 0.33) % 1.0
            r = size * (0.08 + 0.05 * k)
            x = cx + min(gap / 2 + ew / 2 + size * LISTEN_GAP, size * LISTEN_MOST)
            d.arc((x - r, ey - r, x + r, ey + r), -40, 40, fill=_mix(back, colour, 1.0 - phase * 0.8),
                  width=line)
    elif look == "sleepy" and font is not None:        # z's, drifting up
        for k in range(2):
            p = (t * 0.35 + k * 0.5) % 1.0
            x = cx + size * (0.3 + 0.12 * p + 0.08 * k)
            y = cy - size * (0.3 + 0.35 * p)
            d.text((x, y), "z", font=font, fill=_mix(colour, back, p), anchor="mm")
    elif look == "alert":
        d.rounded_rectangle((cx - size * 0.022, cy - size * 0.62, cx + size * 0.022, cy - size * 0.44),
                            radius=size * 0.02, fill=colour)
        d.ellipse((cx - size * 0.024, cy - size * 0.41, cx + size * 0.024, cy - size * 0.36), fill=colour)


_REACH = {}


def face_reach(shape=None, lashes=False):
    """How far the face reaches from its middle while it goes about (ROAM_LOOKS, wherever its eyes look, wide open),
    of its size: (left, up, right, down). Found by drawing it, small, once for each shape."""
    sh = shape or face_shape()
    key = (tuple(sorted(sh.items())), bool(lashes))
    if key not in _REACH:
        from PIL import Image, ImageDraw
        n = 160
        x0 = y0 = x1 = y1 = n
        for look in ROAM_LOOKS:
            for lead in ((-1, -1, 1), (1, -1, 1), (-1, 1, 1), (1, 1, 1)):
                im = Image.new("RGB", (2 * n, 2 * n), (0, 0, 0))
                draw_face(ImageDraw.Draw(im), n, n, n, look, 0.05, (255, 255, 255), (0, 0, 0), lashes=lashes, shape=sh,
                          lead=lead)                   # (0.05: its eyes are open then, whatever the look)
                b = im.getbbox()
                if b:
                    x0, y0, x1, y1 = min(x0, b[0]), min(y0, b[1]), max(x1, b[2]), max(y1, b[3])
        if len(_REACH) > 32:
            _REACH.clear()
        _REACH[key] = ((n - x0 + 1) / n, (n - y0 + 1) / n, (x1 - n + 1) / n, (y1 - n + 1) / n)
    return _REACH[key]


# ---- drawn smoothly --------------------------------------------------------------------------------------------------
# draw_face, as it is, says what to draw; here that's noted down instead (Noted), and split into its parts: what stands
# by itself (an eye with its glint and lashes, the mouth, a dot). Each part is drawn FINE times as finely and made
# smaller, so its edges are soft and it can be anywhere within a pixel, and it's kept, in the pixels of the screen it's
# for: the same part again, a little further on, is only put there. It's drawn as how much of its colour each pixel has
# (SOLID: all of it. From there on to 255: the glint in its eyes), and a table has the screen's pixel for each.
SOLID = 200                     # how much of its colour a pixel has: all of it (0: its background's)
FINE = ((420, 4), (840, 3), (0, 2))   # drawn this many times as finely, up to so big (its size, in the screen's pixels)
KEPT_MOST = 4_000_000           # the kept parts' bytes at most (past that, all let go)
WHITE = (255, 255, 255)


def _arc_box(x0, y0, x1, y1, a0, a1, width):
    """The box the arc from a0 to a1 degrees of the ellipse in (x0, y0, x1, y1) is in, its line that wide inward."""
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    turns = [a0, a1] + [a for a in range(-360, 721, 90) if a0 < a < a1]
    xs = [cx + r * math.cos(math.radians(a)) for a in turns for r in (rx, max(0, rx - width))]
    ys = [cy + r * math.sin(math.radians(a)) for a in turns for r in (ry, max(0, ry - width))]
    return math.floor(min(xs)) - 1, math.floor(min(ys)) - 1, math.ceil(max(xs)) + 1, math.ceil(max(ys)) + 1


class Noted:
    """(draw_face's d.) What it's asked to draw, noted down: [(its box, how much of the colour, what it is, its numbers,
    the rest)], everything in whole pixels of a picture s times as fine as the screen's. (A box's corners are pixels,
    both in it, and a point's the middle of one, as in fine.py.) letters: its font's size, times this."""

    def __init__(self, s, letters):
        self.s, self.letters, self.shapes = s, letters, []

    def _note(self, box, fill, what, nums, more=()):
        self.shapes.append((box, fill[0], what, tuple(nums), more))

    def _box(self, xy):
        s = self.s
        return [round(xy[0] * s), round(xy[1] * s), round(xy[2] * s) + s - 1, round(xy[3] * s) + s - 1]

    def _wide(self, width):
        return max(1, round(width * self.s))

    def _points(self, xy):
        h = (self.s - 1) / 2
        flat = [v for p in xy for v in p] if isinstance(xy[0], tuple) else xy
        return [round(v * self.s + h) for v in flat]

    def rounded_rectangle(self, xy, radius=0, fill=None):
        b = self._box(xy)
        r = min(round(radius * self.s), (b[2] - b[0]) // 2, (b[3] - b[1]) // 2)
        self._note(tuple(b), fill, "rounded_rectangle", b, (max(0, r),))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        b = self._box(xy)
        self._note(tuple(b), fill or outline, "ellipse" if fill else "ring", b, () if fill else (self._wide(width),))

    def arc(self, xy, start, end, fill=None, width=1):
        b, w = self._box(xy), self._wide(width)
        self._note(_arc_box(*b, start, end, w), fill, "arc", b, (start, end, w))

    def chord(self, xy, start, end, fill=None):
        b = self._box(xy)
        self._note(_arc_box(*b, start, end, 0), fill, "chord", b, (start, end))

    def _spread(self, pts, by):
        return min(pts[::2]) - by, min(pts[1::2]) - by, max(pts[::2]) + by, max(pts[1::2]) + by

    def line(self, xy, fill=None, width=1):
        pts, w = self._points(xy), self._wide(width)
        self._note(self._spread(pts, w // 2 + 1), fill, "line", pts, (w,))

    def polygon(self, xy, fill=None):
        pts = self._points(xy)
        self._note(self._spread(pts, 0), fill, "polygon", pts)

    def text(self, xy, text, font=None, fill=None, anchor=None):
        big = big_font(font, self.letters)
        if big is None:
            return
        x, y = (round(v * self.s) for v in xy)
        half = big.size
        self._note((x - half, y - half, x + half, y + half), fill, "text", (x, y), (text, big, anchor))


def _meet(a, b, s):
    """Two boxes of a picture s times as fine as the screen's have one of the screen's pixels in both."""
    return a[0] // s <= b[2] // s and b[0] // s <= a[2] // s and a[1] // s <= b[3] // s and b[1] // s <= a[3] // s


def _around(a, b):
    return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])


def face_parts(shapes, s):
    """Its parts, of what draw_face drew (Noted's shapes, s times as fine): [(the box it's in, its shapes in order)].
    What meets is one part, so no two of their boxes do. A cut (none of its colour: a smiling eye's lower half) only
    takes from what it's on, however far it goes."""
    parts = []                                         # [box, {the shapes' numbers}]
    for n, (box, much, *_) in enumerate(shapes):
        if not much:
            for p in parts:
                if _meet(p[0], box, s):
                    p[1].add(n)
            continue
        it = [box, {n}]
        while True:                                    # (as it grows, it may meet another)
            on = next((k for k, p in enumerate(parts) if _meet(p[0], it[0], s)), None)
            if on is None:
                break
            p = parts.pop(on)
            it = [_around(it[0], p[0]), it[1] | p[1]]
        parts.append(it)
    return [(box, [shapes[n] for n in sorted(ns)]) for box, ns in parts]


class FacePaint:
    """The face drawn smoothly, in one face colour on one background. table: what each of a part's levels (0 to 255,
    SOLID its colour) is as a screen's pixel, or a picture's: 256 of them (shades(), packed as the screen has them)."""

    def __init__(self, table):
        self.table, self.kept, self.held = table, {}, 0

    @staticmethod
    def shades(colour, back):
        """The 256 colours of the table: from the background's to its colour (SOLID), and on to the glint's white."""
        if colour == back:
            return [tuple(back)] * 256
        return [_mix(back, colour, i / SOLID) if i <= SOLID else _mix(colour, WHITE, (i - SOLID) / (255 - SOLID))
                for i in range(256)]

    def parts(self, cx, cy, size, look, t, font=None, letters=1.0, lashes=False, shape=None, lead=None):
        """Its parts as it looks at t, its middle at cx, cy and as big as size, all in the screen's pixels: [(x, y, a
        name for it: the same for the same part, its rows of pixels)]. letters: the screen's pixels to one of font's."""
        s = next(fine for most, fine in FINE if size <= most or not most)
        noted = Noted(s, s * letters)
        draw_face(noted, cx, cy, size, look, t, (SOLID,), (0,), font=font, lashes=lashes, shape=shape, lead=lead)
        out = []
        for box, shapes in face_parts(noted.shapes, s):
            x, y = box[0] // s, box[1] // s
            w, h = box[2] // s + 1 - x, box[3] // s + 1 - y
            dx, dy = x * s, y * s
            name = (s, w, h, tuple((what, much, tuple(v - (dy if k % 2 else dx) for k, v in enumerate(nums)), more)
                                   for _, much, what, nums, more in shapes))
            out.append((x, y, name, self.part(name)))
        return out

    def part(self, name):
        """A part's pixels, kept from the last time it was drawn or drawn now."""
        got = self.kept.get(name)
        if got is None:
            got = self.table[self.draw(*name)]
            if self.held + got.nbytes > KEPT_MOST:
                self.kept, self.held = {}, 0
            self.kept[name] = got
            self.held += got.nbytes
        return got

    @staticmethod
    def draw(s, w, h, shapes):
        """How much of its colour each of a part's pixels has (w by h of them): its shapes, drawn s times as finely."""
        import numpy as np
        from PIL import Image, ImageDraw
        im = Image.new("L", (w * s, h * s), 0)
        d = ImageDraw.Draw(im)
        for what, much, nums, more in shapes:
            if what == "rounded_rectangle":
                d.rounded_rectangle(nums, more[0], fill=much)
            elif what == "ellipse":
                d.ellipse(nums, fill=much)
            elif what == "ring":
                d.ellipse(nums, outline=much, width=more[0])
            elif what == "arc":
                d.arc(nums, more[0], more[1], fill=much, width=more[2])
            elif what == "chord":
                d.chord(nums, more[0], more[1], fill=much)
            elif what == "line":
                d.line(nums, fill=much, width=more[0])
            elif what == "polygon":
                d.polygon(nums, fill=much)
            else:
                d.text(nums, more[0], fill=much, font=more[1], anchor=more[2])
        return np.asarray(im.reduce(s))
