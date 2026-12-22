"""Bounce drawn smoothly (pitato/bounce.py's Easel, screens/bounce.py's render_bounce and bounce_frame, screen.py's
show_own). The shape and its balls drawn straight in a screen's own pixels: next to them drawn very finely, each shape
turned any way, its walls lit differently, with balls about: the same but for a few pixels on its very edges; and
nothing of the frame before left. Then in media mode, on a pretend screen like a small handheld's (1024x768, the menus
scaled up to it, on a slow machine): many frames a second, evenly, where there were ten; each touching only the shape's
part of the screen, and the rest of it put right in a few seconds if something else draws there; what's on the screen,
just the page as it's drawn whole; the web page's picture of it, made only if it's asked for; a notice over the shape,
there and gone again; a slider moved; no balls; paused, and on again; its notes still told ahead, each once; fewer
frames a second where they take long, more again when they don't; and between frames, nothing else seen to but every so
often. The same page on other kinds of screen: a GPi Case's, a TV's (drawn finely, or by a slow Pi), one on its side.
And on a screen that only takes whole pictures: drawn as those, as ever."""
import json, math, os, shutil, subprocess, sys, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
sys.path.insert(0, ROOT)
import numpy as np
from PIL import Image, ImageDraw

S = SP + "/t_bounce_smooth"
shutil.rmtree(S, ignore_errors=True)
for d in (S + "/bin", S + "/home/u", S + "/static", S + "/v4l", S + "/asound/card0/pcm0p"):
    os.makedirs(d)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


import pitato.bounce as BN  # noqa: E402

# ---- the shape and its balls in a screen's own pixels ----------------------------------------------------------------
rng = np.random.default_rng(11)
TABLE = np.arange(256, dtype="<u4")                    # (a "screen" whose pixels say how much of the colour's in them)


def finely(size, middle, r, wall, ball, sides, angle, balls, lit, k=8):
    """The same, drawn k times as big and made smaller: how much of the colour is in each pixel."""
    img = Image.new("L", (size * k, size * k), 0)
    d = ImageDraw.Draw(img)
    cx, cy = middle
    far = r * math.cos(math.pi / sides)
    outer, inner = ((far + s * wall / 2) / math.cos(math.pi / sides) for s in (1, -1))
    for q in range(sides):
        a, b = (angle + 2 * math.pi * (q + i) / sides for i in (0, 1))
        ends = ((outer, a), (outer, b), (inner, b), (inner, a))
        pts = [(cx + z * math.cos(t), cy - z * math.sin(t)) for z, t in ends]
        d.polygon([(x * k - 0.5, y * k - 0.5) for x, y in pts], fill=lit[q])
    for x, y in balls:
        px, py = cx + r * x, cy - r * y
        d.ellipse(((px - ball) * k, (py - ball) * k, (px + ball) * k, (py + ball) * k), fill=255)
    return np.asarray(img.reduce(k)).astype(int)


worst, far_off, left = {}, 0, 0
if hasattr(BN, "Easel"):
    for size, wall in ((306, 5), (474, 8)):
        middle, r = (size / 2 + 0.3, size / 2 - 0.2), size / 2 - wall - 3
        for sides in (3, 4, 5, 6):
            e = BN.Easel(TABLE, middle, r, wall, r * BN.RADIUS)
            e.lay(np.zeros((size, size), "<u4"))
            for _ in range(6):
                angle, lit = float(rng.uniform(0, 6.28)), [int(v) for v in rng.integers(140, 255, sides)]
                a, b = rng.uniform(0, 6.28, 5), rng.uniform(0, math.cos(math.pi / sides) - BN.RADIUS, 5)
                balls = [(float(z * math.cos(t)), float(z * math.sin(t))) for t, z in zip(a, b)]
                got = e.draw(sides, angle, balls, lit).astype(int)
                want = finely(size, middle, r, wall, r * BN.RADIUS, sides, angle, balls, lit)
                off = np.abs(got - want)
                worst[sides] = max(worst.get(sides, 0), round(float(off.sum() / (want > 0).sum()), 1))
                far_off = max(far_off, int((off > 64).sum()))
            fresh = BN.Easel(TABLE, middle, r, wall, r * BN.RADIUS)
            fresh.lay(np.zeros((size, size), "<u4"))
            left += int((fresh.draw(sides, angle, balls, lit) != got).sum())
check(f"the shape and its balls drawn in the screen's own pixels, their edges smooth: as they are drawn very finely "
      f"(each of their pixels within {worst} of 255 on average, by how many sides; at most {far_off} pixels of a "
      f"picture far off)", len(worst) == 4 and max(worst.values()) < 6 and far_off <= 12)
check(f"...and nothing of the frame before left on it ({left} pixels)", len(worst) == 4 and left == 0)

# ---- in media mode ---------------------------------------------------------------------------------------------------
# a pretend aplay: takes the sound as fast as a sound card plays it
open(S + "/bin/aplay", "w").write('''#!/usr/bin/env python3
import os, time
t = time.monotonic()
while os.read(0, 3840):
    t += 3840 / 4 / 48000
    time.sleep(max(0.0, t - time.monotonic() - 0.03))
''')
os.chmod(S + "/bin/aplay", 0o755)
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]
import pietato_all as g  # noqa: E402
import pitato.beatlink as BL  # noqa: E402
import pitato.listen as L  # noqa: E402
import pitato.screen as SCR  # noqa: E402
import pitato.screens.bounce as SBN  # noqa: E402
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"; g.STATIC = S + "/static"
json.dump({"settings": {}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: S + "/home/u"
open(S + "/asound/cards", "w").write(" 0 [vc4hdmi0       ]: vc4-hdmi - vc4-hdmi-0\n                      vc4-hdmi-0\n")
L.ASOUND, L.V4L = S + "/asound", S + "/v4l"
BL.BEAT_HOST, BL.BEAT_PORT = "127.0.0.3", 25473
real_run = subprocess.run
subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
                                       if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) in
                                       {"chvt", "fgconsole", "setterm", "amixer", "iw", "iwgetid", "nmcli", "vcgencmd"}
                                       else real_run(cmd, *a, **k))
B32, B16 = [(16, 8), (8, 8), (0, 8)], [(11, 5), (5, 6), (0, 5)]


class Screen(SCR.Framebuffer):
    """A pretend screen: a file with its pixels, a line of them as long as it's wide."""
    made = 0

    def __init__(self, w=1024, h=768, bits=32, turn=0):
        Screen.made += 1
        self.path, self.how = f"{S}/screen{Screen.made}", (w, h, bits, turn)
        open(self.path, "wb").write(bytes(w * h * bits // 8))
        self.f = open(self.path, "r+b", buffering=0)
        self.turn, self.at = turn, []                  # (at: when each new picture came)
        self.setup(w, h, 0, 0, bits, B32 if bits == 32 else B16, w * bits // 8)

    def show(self, img):
        self.at.append(time.monotonic())
        super().show(img)

    def show_part(self, img, box):
        self.at.append(time.monotonic())
        super().show_part(img, box)

    def show_own(self, a, own, later=None):
        if later is not None:
            self.at.append(time.monotonic())
        super().show_own(a, own, later)

    def dots(self):
        w, h, bits, _ = self.how
        return np.fromfile(self.path, "<u4" if bits == 32 else "<u2").reshape(h, w)

    def seen(self):
        """What's on it, as it's seen: rows of (red, green, blue)."""
        a = SCR.unturn_pixels(self.dots(), self.turn).astype(int)
        wide = ((16, 255, 0), (8, 255, 0), (0, 255, 0))
        cut = wide if self.how[2] == 32 else ((11, 31, 3), (5, 63, 2), (0, 31, 3))
        return np.stack([((a >> at) & mask) << up for at, mask, up in cut], axis=2)


SCR.slow_pi = lambda: True                             # (a small handheld: Pietato's slow kind of machine)
g.Framebuffer = Screen
m = g.Media()
m.enter()
m.pi_slow = True
m.saves_peers = lambda addr=None: []
told = []
was_tell = m.board_tell
m.board_tell = lambda **c: (told.append((time.monotonic(), c)), was_tell(**c))[1]


def spin(secs, cond=None):
    """Media mode's loop, as it goes round: waiting as long as it says, then a look round, and drawing."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        time.sleep(max(0.0, min(m.tick_limit(), end - time.monotonic())))
        m.tick()
        m.flush()
        if cond is not None and cond():
            return True
    return bool(cond()) if cond is not None else None


def tap(name):
    m.press(name)
    m.release(name)


def as_whole(fb):
    """The page as it is on the screen just now, drawn whole, as a picture of the menus, on another screen the same."""
    other = Screen(*fb.how)
    SCR.Framebuffer.show(other, fb.last)
    out = other.seen()
    os.remove(other.path)
    return out


def where(fb):
    """The shape's part of the screen, as it's seen: (rows, columns)."""
    x, y, w, h, _, _, rep = m.board.frames.own
    return slice(fb.oy + y * rep, fb.oy + (y + h) * rep), slice(fb.ox + x * rep, fb.ox + (x + w) * rep)


def beside(fb):
    """What's on the screen next to the page drawn whole: (the most any pixel's off by outside the shape's part, how
    much its own are off by on average, how many of them in a hundred are far off: its smooth edges)."""
    off = np.abs(fb.seen() - as_whole(fb)).max(axis=2)
    its = off[where(fb)].copy()
    off[where(fb)] = 0
    return int(off.max()), round(float(its.mean()), 2), round(float((its > 60).mean() * 100), 2)


def same(got):
    return got[0] <= 2 and got[1] < 3 and got[2] < 2.5


apps = next(t for t in g.LIBRARY if t["name"] == "Apps")
ai = g.LIBRARY.index(apps)
m.open_app(ai)
m.sels[ai] = next(k for k, it in enumerate(m.tab_items()) if it["title"] == "Sequencer")
m.press("a")
spin(5, lambda: m.board is not None and m.board.proc is not None and m.board.sound_ok)
while m.board_mode() != "bounce":
    m.board_cycle(1)
b, fb = m.board, m.fb
spin(1.5)
rounds = [0]
was_group = m.group_tick
m.group_tick = lambda now: (rounds.__setitem__(0, rounds[0] + 1), was_group(now))[1]
looks = [0]
was_clone = BN.World.clone
BN.World.clone = lambda w: (looks.__setitem__(0, looks[0] + 1), was_clone(w))[1]
fb.at.clear(); told.clear(); rounds[0] = looks[0] = 0
t0 = time.monotonic()
spin(3.0)
secs = time.monotonic() - t0
rate, gaps = len(fb.at) / secs, sorted(y - x for x, y in zip(fb.at, fb.at[1:]))
usual, most = (gaps[len(gaps) // 2], gaps[int(len(gaps) * 0.9)]) if gaps else (9, 99)
check(f"on a screen like a small handheld's (1024x768, on a slow machine), {len(b.bounce.balls)} balls: "
      f"{rate:.0f} frames a second (there were 10)", rate >= 18)
check(f"...evenly: one every {usual * 1000:.0f} ms, nine in ten within {most * 1000:.0f}", most < 2 * usual)
check(f"...the rest of the loop's work not done for each of them ({rounds[0] / secs:.0f} looks round a second), nor "
      f"the balls looked ahead at ({looks[0] / secs:.0f})", rounds[0] / secs <= 22 and looks[0] / secs <= 27)
BN.World.clone = was_clone
spin(3.0)
notes = [(at, c) for at, c in told if c.get("do") == "note"]
ahead = sorted(c["at"] - SBN.BOUNCE_LATE - at for at, c in notes)
twice = [c for k, (_, c) in enumerate(notes) for _, d in notes[k + 1:]
         if (c["semis"], c["pan"]) == (d["semis"], d["pan"]) and abs(c["at"] - d["at"]) < 0.03]
check(f"...its notes told before their balls get there as ever ({len(notes)} of them, {ahead[0] if ahead else 0:.3f} "
      f"to {ahead[-1] if ahead else 0:.3f} s before), each once", len(notes) >= 4 and ahead[len(ahead) // 10] > 0.03
      and not twice)

ready = getattr(m, "bounce_ready", lambda: False)()
check("its page is drawn its own way there: just the shape's part of the screen each time", ready)
if not ready:                                          # (nothing further to look at)
    print("some FAILED", flush=True)
    m.board_stop()
    sys.exit(1)
got = beside(fb)
check(f"what's on the screen is the page as it's drawn whole: the same outside the shape's part (off by {got[0]} at "
      f"most), and in it but for its edges, smooth now (off by {got[1]} of 255 on average, {got[2]}% of its pixels far "
      f"off)", same(got))
frames, drew = fb.frames, []
SBN.bounce_picture, was_picture = (lambda *a, **k: (drew.append(1), was_picture(*a, **k))[1]), SBN.bounce_picture
spin(0.6)
some = fb.frames - frames
none = len(drew)
one, two = fb.last, fb.last
check(f"the web page's picture of it: made only when it's asked for ({none} in {some} frames; then {len(drew)}, the "
      f"menus' own size: {one.size})", some >= 6 and none == 0 and len(drew) == 1 and one is two
      and one.size == (640, 480))
shot = m.web_shot(None, 0.0, 640)
check(f"...and what the page is given ({shot[1]}, {len(shot[0])} bytes, picture {shot[2]})", shot[1] == "image/png"
      and Image.open(__import__("io").BytesIO(shot[0])).size == (640, 480))
rows, cols = where(fb)
mark = (rows.start - 40, cols.start + 20)              # (something else draws on the screen: over the shape, beside it)
fb.f.seek((mark[0] * 1024 + mark[1]) * 4)
fb.f.write(b"\x11\x22\x33\xff" * 30)
spin(0.1)
still = (fb.dots()[mark[0], mark[1]:mark[1] + 30] == 0xFF332211).all()
back = spin(SBN.BOUNCE_AGAIN + 2.0, lambda: not (fb.dots()[mark[0], mark[1]:mark[1] + 30] == 0xFF332211).any())
check(f"a frame touches only the shape's part (what something else drew above it is there still: {still}), and the "
      f"rest is put right in a few seconds, a piece at a time ({back})", still and back and same(beside(fb)))

sound = m.bounce_sound_name(m.bounce_sound_id())
tap("x")
spin(0.3)
pill = m.board.frames.over
got = beside(fb)
sx, sy = fb.tw / fb.w, fb.th / fb.h
x0, y0, x1, y1 = pill[0] if pill else (0, 0, 1, 1)
part = (slice(int(y0 * sy) + 5, int(y1 * sy) - 5), slice(int(x0 * sx) + 32, int(x1 * sx) - 32))   # (in from its ends)
seen = [fb.seen()[part].copy()]
for _ in range(8):
    spin(0.05)
    seen.append(fb.seen()[part].copy())
check(f"X: a notice over the shape ({m.msg!r}), as it is on the page drawn whole ({got}), the same in every frame", pill
      and m.msg and m.msg != sound and same(got) and all((s == seen[0]).all() for s in seen[1:]))
gone = spin(SBN.BOUNCE_SAID + 1.5, lambda: m.msg is None and m.board.frames.over is None)
got = beside(fb)
check(f"...gone again after its time, and nothing left of it ({got})", gone and same(got))
was = fb.seen()
count = fb.frames
m.press("down"); m.release("down"); m.press("right"); m.release("right")
m.flush()
now, got = fb.seen(), beside(fb)
right = np.abs(now - was).max(axis=2)[:, cols.stop + 10:]
check(f"▼ and ▶: its slider moved, on the screen at once ({int((right > 20).sum())} pixels of its sliders), the page "
      f"as it's drawn whole ({got})", (right > 20).sum() > 200 and same(got) and m.bounce_ready())
while b.bounce.balls:
    tap("b")
spin(0.3)
got, turning = beside(fb), b.bounce.angle
spin(0.3)
check(f"B till there are no balls: it says how to have one, the shape still turning ({got})", same(got)
      and m.board.frames.over is not None and b.bounce.angle != turning)
for _ in range(3):
    tap("a")
spin(2.5)
got = beside(fb)
check(f"A: balls again ({len(b.bounce.balls)}, {got})", same(got) and len(b.bounce.balls) == 3
      and m.board.frames.over is None)

tap("start")
spin(0.3)
count, at = fb.frames, list(b.bounce.balls)
spin(1.0)
check(f"START: its card, paused: nothing drawn ({fb.frames - count} pictures in a second), nothing moved",
      b.card == "bounce" and fb.frames - count <= 1 and at == b.bounce.balls and not m.bounce_ready())
tap("start")
spin(0.4)
count = fb.frames
spin(1.0)
got = beside(fb)
check(f"...START: on it goes, as before ({fb.frames - count} frames in a second, {got})", b.card is None
      and fb.frames - count >= 15 and same(got))

# how many frames a second: as many as it draws in part of its time
q = b.frames
real_draw = BN.Easel.draw
wait = [0.012]
BN.Easel.draw = lambda e, *a: (time.sleep(wait[0]), real_draw(e, *a))[1]
some = spin(6, lambda: q.rate <= 30)
first = q.rate
wait[0] = 0.040
spin(6, lambda: q.rate <= 15)
slowest = q.rate
BN.Easel.draw = real_draw
better = spin(12, lambda: q.rate >= 30)
check(f"a frame that takes long: fewer of them a second ({first} at 12 ms more, {slowest} at 40), and more again when "
      f"it doesn't ({q.rate})", some and first <= 30 and slowest <= 15 and better)
check(f"...each rate a whole number of times into a usual screen's 60 ({SBN.BOUNCE_RATES})",
      all(60 % r == 0 for r in SBN.BOUNCE_RATES))

# ---- on other kinds of screen ----------------------------------------------------------------------------------------
for what, how, slow, detail in (("a GPi Case's (640x480, 16 bits a pixel)", (640, 480, 16, 0), True, 1),
                                ("a 1080p TV, the menus drawn finely", (1920, 1080, 32, 0), False, 2),
                                ("a 1080p TV on a slow Pi: each pixel shown twice over", (1920, 1080, 16, 0), True, 1),
                                ("a 720p TV", (1280, 720, 32, 0), False, 1),
                                ("one on its side (600x1024, a quarter turn)", (600, 1024, 32, 90), True, 1),
                                ("one upside down", (1024, 768, 32, 180), True, 1)):
    SCR.slow_pi = lambda slow=slow: slow
    m.pi_slow = slow
    m.fb = fb = Screen(*how)
    m.fine_scale()
    m.forget_kept()                                    # (another screen: as media mode does, going to one)
    m.dirty = True
    spin(0.5)
    count = fb.frames
    spin(0.5)
    some, got = fb.frames - count, beside(fb)
    m.toast("A few words over it, so wide", 9)
    spin(0.3)
    over = beside(fb)
    m.msg, m.dirty = None, True
    spin(0.2)
    after = beside(fb)
    check(f"on {what}: the page as it's drawn whole ({got}), with a notice over it ({over}), and without again "
          f"({after}); {some} frames in half a second", same(got) and same(over) and same(after) and some >= 5
          and fb.s == detail and m.bounce_ready())


class Pictures:
    """A screen that only takes whole pictures (none there: they're the web page's; or a small LCD's)."""
    w, h, real_w, real_h, s = 640, 480, 640, 480, 1
    last, frames = None, 0

    def show(self, img):
        self.last, self.frames = img, self.frames + 1

    def show_part(self, img, box):
        self.show(img)


m.fb = Pictures()
m.pi_slow = False
m.fine_scale()
m.forget_kept()
m.dirty = True
spin(0.3)
count, one = m.fb.frames, m.fb.last.copy()
spin(1.0)
moved = np.abs(np.asarray(one).astype(int) - np.asarray(m.fb.last)).max()
check(f"on a screen that only takes whole pictures: those, as ever ({m.fb.frames - count} in a second, the balls "
      f"moving on them)", 10 <= m.fb.frames - count <= 22 and moved > 50 and not m.bounce_ready())

m.board_stop()
print("ALL OK" if all(ok_all) else "some FAILED", flush=True)
sys.exit(0 if all(ok_all) else 1)
