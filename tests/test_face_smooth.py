"""The Bot's face moving smoothly (pitato/face.py's FacePaint, screens/smoothface.py). Each look, with lashes or not
and in other shapes, next to it drawn very finely: the same but for a few pixels on its very edges. Gone a tenth of a
pixel at a time, it goes evenly (it went a whole pixel at a time before), and a part of it that's been drawn is only
put somewhere else. Then in media mode, on a pretend screen like a TrimUI Brick Pro's (1024x768, the menus scaled up
to it, a slow machine): just its face, looking round the room, many frames a second, evenly, where there were 8 at
most; what's on the screen, the page as it's drawn whole, at any moment of it, nothing left where it was; between
frames nothing else seen to but every so often; still, nothing drawn; the web page's picture of it, made only if it's
asked for; the page again, whole, after something else has been on the screen; another colour. On its chat page:
talking, just its mouth; starting to think, its eyes go there, not there at once; its Character's face. As many
frames a second as the machine manages. The same on a GPi Case's screen, a TV's (drawn finely, or by a slow Pi) and
one on its side. And on a screen that only takes whole pictures, as before: a few frames a second, as part of the
page."""
import json, math, os, shutil, sys, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
sys.path.insert(0, ROOT)
import numpy as np
from PIL import Image

S = SP + "/t_face_smooth"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Music")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


import pitato.face as F  # noqa: E402
import pitato.fine as fine  # noqa: E402

if not hasattr(F, "FacePaint"):
    check("the face can be drawn smoothly", False)
    sys.exit(1)

# ---- drawn smoothly, next to drawn very finely -----------------------------------------------------------------------
LEVELS = np.arange(256, dtype=np.uint8)                # (a "screen" whose pixels say how much of the colour's in them)
FONT = fine.quick_font(__import__("pitato.theme", fromlist=["FONT"]).FONT, 16)
W, H = 260, 230


def smooth(paint, cx, cy, size, look, t, **how):
    a = np.zeros((H, W), np.uint8)
    for x, y, _, part in paint.parts(cx, cy, size, look, t, font=FONT, letters=size / 96, **how):
        h, w = part.shape
        a[y:y + h, x:x + w] = part
    return a


def finely(cx, cy, size, look, t, k=12, **how):
    im = fine.Fine(Image.new("L", (W * k, H * k), 0), k)
    font = FONT.font_variant(size=round(16 * size / 96))

    class Pen(fine.FineDraw):                          # (its colours: how much of it)
        pass
    for name in ("rounded_rectangle", "ellipse", "arc", "chord", "line", "polygon", "text"):
        was = getattr(fine.FineDraw, name)
        setattr(Pen, name, lambda self, *a, _was=was, **kw: _was(self, *a, **{
            n: v[0] if n in ("fill", "outline") and v is not None else v for n, v in kw.items()}))
    F.draw_face(Pen(im), cx, cy, size, look, t, (F.SOLID,), (0,), font=font, **how)
    return np.asarray(im.pic.reduce(k))


paint = F.FacePaint(LEVELS)
worst, blank = {}, []
SHAPES = (None, F.face_shape({"eye_size": 10, "eye_height": 9, "eye_corners": 0, "eye_gap": 0, "mouth_size": 10}),
          F.face_shape({"eye_size": 0, "eye_height": 0, "eye_corners": 6, "eye_gap": 10, "mouth_size": 0}))
for look in F.LOOKS:
    for lashes in (False, True):
        for n, shape in enumerate(SHAPES):
            for t in (0.05, 2.71, 5.52):
                how = dict(lashes=lashes, shape=shape)
                at = (128.3 + t, 128.7 - t / 3, 124.0)
                a, b = smooth(paint, *at, look, t, **how).astype(int), finely(*at, look, t, **how).astype(int)
                off = np.abs(a - b)
                got = (int((off > 70).sum()), round(float(off.sum() / max(1, b.sum())) * 100, 1))
                worst[look] = max(worst.get(look, (0, 0)), got, key=lambda g: g[1])
                if a.sum() < 1000:
                    blank.append((look, lashes, n))
check(f"every look, as it's drawn very finely: its edges' pixels off by a little, few by much (each look's worst: how "
      f"many by more than a third, and in all, of a hundred: {worst})", not blank
      and all(far <= 60 and part <= 8 for far, part in worst.values()))
solid = smooth(paint, 130, 130, 124, "idle", 0.05)
check(f"its colour whole in its eyes, and on to white only for their glint (up to {solid.max()})",
      (solid == F.SOLID).sum() > 1500 and F.SOLID < solid.max() <= 240)
shades = F.FacePaint.shades((255, 140, 196), (18, 32, 66))
check(f"...as colours: its background's, its own, white's ({shades[0]}, {shades[F.SOLID]}, {shades[255]})",
      (shades[0], shades[F.SOLID], shades[255]) == ((18, 32, 66), (255, 140, 196), (255, 255, 255))
      and len(shades) == 256 and set(F.FacePaint.shades((1, 2, 3), (1, 2, 3))) == {(1, 2, 3)})


def middle(a):
    a = a.astype(float)
    return float((a.sum(axis=0) * np.arange(a.shape[1])).sum() / a.sum())


drawn = [0]
was_draw = F.FacePaint.draw
F.FacePaint.draw = staticmethod(lambda *a: (drawn.__setitem__(0, drawn[0] + 1), was_draw(*a))[1])
paint = F.FacePaint(LEVELS)
ats = [middle(smooth(paint, 120 + k / 10, 130, 124, "idle", 0.05)) for k in range(41)]
first, drawn[0] = drawn[0], 0
again = [middle(smooth(paint, 124 + k / 10, 130, 124, "idle", 0.05)) for k in range(41)]
steps = [b - a for a, b in zip(ats, ats[1:])]
check(f"gone four pixels, a tenth at a time: it goes evenly, {max(steps):.2f} of one at most at once, {sum(steps):.2f} "
      f"in all", max(steps) < 0.3 and min(steps) > -0.02 and abs(sum(steps) - 4) < 0.15)
check(f"...each of its parts drawn once for each place within a pixel ({first} drawings), and the next four pixels are "
      f"those again ({drawn[0]})", first <= 14 and drawn[0] == 0 and abs(again[-1] - ats[-1] - 4) < 0.02)
F.FacePaint.draw = staticmethod(was_draw)
for k in range(400):
    paint.parts(130, 130, 100 + k / 3, "talking", k / 50)
check(f"...what's kept of them never more than it should be ({paint.held} bytes, {len(paint.kept)} parts)",
      paint.held <= F.KEPT_MOST and paint.held == sum(p.nbytes for p in paint.kept.values()))
swell = [F.thinking_dot(1, k / 60) for k in range(61)]
check(f"thinking: a dot swells and fades, not on and off ({max(swell):.2f} at most, "
      f"{max(abs(b - a) for a, b in zip(swell, swell[1:])):.2f} from one sixtieth of a second to the next)",
      max(swell) > 0.98 and min(swell) == 0 and max(abs(b - a) for a, b in zip(swell, swell[1:])) < 0.12)

# ---- in media mode, on a screen like a Brick's -----------------------------------------------------------------------
import pietato_all as g  # noqa: E402
import pitato.screen as SCR  # noqa: E402
import pitato.screens.bot as B  # noqa: E402
import pitato.screens.smoothface as SF  # noqa: E402
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.FRIEND_LOG = S + "/friend.json"; g.ASSIST_FILE = S + "/assist.json"; g.GROUP_LOG = S + "/group.json"
g.PADS_FILE = S + "/pads.json"
json.dump({"settings": {"battery": "Off", "share": "Off"}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: HOME
import gk_static  # noqa: E402
gk_static.use_home(g, HOME)
B32, B16 = [(16, 8), (8, 8), (0, 8)], [(11, 5), (5, 6), (0, 5)]


class Screen(SCR.Framebuffer):
    """A pretend screen: a file with its pixels in it."""
    kind, n = (1024, 768, 32, 0), 0

    def __init__(self, *how, **k):
        w, h, bits, turn = self.how = how if len(how) == 4 else Screen.kind
        Screen.n += 1
        self.path = f"{S}/fb{Screen.n}"
        open(self.path, "wb").write(bytes(w * h * bits // 8))
        self.f = open(self.path, "r+b", buffering=0)
        self.turn, self.at, self.boxes = turn, [], []  # (at: when each new picture came; boxes: what was put there)
        self.setup(w, h, 0, 0, bits, B32 if bits == 32 else B16, w * bits // 8)

    def power(self, on):
        return True

    def show(self, img):
        self.at.append(time.monotonic())
        self.boxes.append("page")
        super().show(img)

    def show_part(self, img, box):
        self.at.append(time.monotonic())
        super().show_part(img, box)

    def show_own(self, a, own, later=None):
        self.boxes.append(tuple(own[:4]))
        if later is not None:
            self.at.append(time.monotonic())
        super().show_own(a, own, later)

    def seen(self):
        """What's on it, as it's seen: rows of (red, green, blue)."""
        w, h, bits, _ = self.how
        a = np.fromfile(self.path, "<u4" if bits == 32 else "<u2").reshape(h, w)
        a = SCR.unturn_pixels(a, self.turn).astype(int)
        cut = ((16, 255, 0), (8, 255, 0), (0, 255, 0)) if bits == 32 else ((11, 31, 3), (5, 63, 2), (0, 31, 3))
        return np.stack([((a >> at) & mask) << up for at, mask, up in cut], axis=2)


def media(kind, slow=True):
    """Media mode on another screen, its Bot open, just its face."""
    Screen.kind = kind
    SCR.slow_pi = lambda: slow
    m = g.Media()
    m.enter()
    m.pi_slow = slow
    m.friend.say = m.friend.remark = lambda *a, **k: True
    m.open_app(m.tab_index("friend"))
    m.friend_set(server="127.0.0.1:9", model="x", chatter="off", face_only="on")
    m.dirty = True
    m.flush()
    return m


def spin(secs, cond=None, each=None):
    """Media mode's loop, as it goes round: waiting as long as it says, then a look round, and drawing."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        time.sleep(max(0.0, min(m.tick_limit(), end - time.monotonic())))
        m.tick()
        m.flush()
        if each is not None:
            each()
        if cond is not None and cond():
            return True
    return bool(cond()) if cond is not None else None


def beside(fb):
    """What's on the screen next to the page drawn whole, as it is now: (the most any pixel's off by away from the
    face's edges, how much all of them are off by on average, how many in a thousand are far off: its smooth edges)."""
    other = Screen(*fb.how)
    SCR.Framebuffer.show(other, fb.last)
    whole = other.seen()
    os.remove(other.path)
    off = np.abs(fb.seen() - whole).max(axis=2)
    flat = whole.astype(int)
    edge = np.zeros(off.shape, bool)
    for ax in (0, 1):
        for by in (1, 2, 3):
            edge |= (np.abs(flat - np.roll(flat, by, axis=ax)).max(axis=2) > 6) \
                | (np.abs(flat - np.roll(flat, -by, axis=ax)).max(axis=2) > 6)
    return int(off[~edge].max()), round(float(off.mean()), 2), round(float((off > 70).mean() * 1000), 1)


def same(got):
    return got[0] <= 9 and got[1] < 1 and got[2] < 6


g.Framebuffer = Screen
real_slot, real_roam = B.ROAM_SLOT, B.roam_at
B.ROAM_SLOT, B.roam_at = 1.6, lambda k: ((-1, 0), (1, -1), (0.9, 0.9), (-0.8, 0.4))[k % 4]   # (always off somewhere)
m = media((1024, 768, 32, 0))
fb = m.fb
check("just its face, on a screen like a Brick's: drawn straight on it", m.on_face_only() and m.face_quick is not None
      and m.face_mine())
rounds = [0]
was_group = m.group_tick
m.group_tick = lambda now: (rounds.__setitem__(0, rounds[0] + 1), was_group(now))[1]
spin(2.0)
moving, still, worst_seen = [], [0], []
fb.at.clear(); rounds[0] = 0


def look():
    way = m.face_roam
    if way is not None and way.moving(m.face_now()):
        moving.append((id(way), len(fb.at)))
        if len(moving) % 23 == 0:
            worst_seen.append(beside(fb))


t0 = time.monotonic()
spin(6.4, each=look)
secs = time.monotonic() - t0
gaps = sorted(b - a for a, b in zip(fb.at, fb.at[1:]) if b - a < 0.3)
usual, most = gaps[len(gaps) // 2], gaps[int(len(gaps) * 0.85)]
check(f"looking round the room: a frame every {usual * 1000:.0f} ms as it goes ({1 / usual:.0f} a second; there were "
      f"8), most within {most * 1000:.0f}", usual < 0.05 and most < 0.09 and len(gaps) > 60)
check(f"...what's on the screen the page as it's drawn whole, looked at {len(worst_seen)} times on its way, nothing "
      f"left where it was ({max(worst_seen, default=None)})", len(worst_seen) >= 3 and all(same(x) for x in worst_seen))
check(f"...the rest of the loop's work not done for each of them ({rounds[0] / secs:.0f} looks round a second)",
      rounds[0] / secs <= 24)
at = [m.face_only_at(k / 60)[:2] for k in range(1)]
drew = []
was_page = SF.face_page
SF.face_page = lambda *a, **k: (drew.append(1), was_page(*a, **k))[1]
frames = fb.frames
spin(1.7)
some, none = fb.frames - frames, len(drew)
one, two = fb.last, fb.last
check(f"the web page's picture of it: made only when it's asked for ({none} in {some} frames; then {len(drew)}, the "
      f"menus' own size: {one.size})", some >= 6 and none == 0 and len(drew) == 1 and one is two
      and one.size == (640, 480))
SF.face_page = was_page
fb.boxes.clear()
spin(0.5, lambda: len(fb.boxes) >= 6)
sizes = [w * h / (1024 * 768) for b in fb.boxes if b != "page" for _, _, w, h in (b,)]
check(f"a frame touches only what's moved: {max(sizes, default=1) * 100:.0f}% of the screen at most, a piece",
      sizes and max(sizes) < 0.2)
B.ROAM_SLOT, B.roam_at = real_slot, real_roam
m.face_roam = None
real_now, frozen = m.face_now, []
m.face_now = lambda: 3000.4 if not frozen else frozen[0]   # (a moment with nothing to it: no blink, no glance)
was_wait, B.face_wait = B.face_wait, lambda look, t, fps=None: F.face_wait(look, 3000.4, fps)
m.dirty = True
m.flush()
fb.at.clear()
spin(1.0)
check(f"still, it isn't drawn again ({len(fb.at)} pictures in a second)", len(fb.at) <= 1)
B.face_wait = was_wait
del m.face_now
other = Image.new("RGB", (640, 480), (90, 10, 10))
fb.show(other)                                         # (something else on the screen, for a moment)
spin(6.0, lambda: fb.seen()[5, 5].tolist() == list(m.bot_palette()[1]))
check(f"something else on the screen since: its page again, whole ({beside(fb)})", same(beside(fb)))
m.press("down")
spin(0.3)
pink = m.bot_palette()[0]
now = fb.seen().reshape(-1, 3)
check(f"▼: its next colour ({m.bot_colour()}), and none left of the one before", (np.abs(now - np.array(pink)).max(
    axis=1) < 3).sum() > 5000 and not (np.abs(now - np.array((236, 239, 243))).max(axis=1) < 2).any()
      and same(beside(fb)))

# its chat page: just its mouth, as it talks; its eyes, as it starts to think
m.press("up")
m.friend_set(face_only="off")
m.dirty = True
m.flush()
real_open = F._openness
F._openness = lambda t, look: 1.0                      # (no blinking, for now)
m.voice.speaking, m.voice.sounding = True, time.monotonic() + 60
spin(0.6)
fb.boxes.clear(); fb.at.clear()
spin(1.5)
rate = len(fb.at) / 1.5
x0, y0, x1, y1 = (v * 1.6 for v in m.face_shot[1])
tall = [h for b in fb.boxes if b != "page" for _, y, _, h in (b,)]
low = [y for b in fb.boxes if b != "page" for _, y, _, h in (b,)]
check(f"its chat page, talking: {rate:.0f} frames a second (there were 12), just its mouth ({max(tall, default=0)} "
      f"pixels tall at most, of its face's {y1 - y0:.0f}, and from {min(low, default=0):.0f} down)", rate >= 18
      and "page" not in fb.boxes and tall and max(tall) < (y1 - y0) * 0.3 and min(low) > y0 + (y1 - y0) * 0.6)
check(f"...the page beside it as it was ({beside(fb)})", same(beside(fb)))
m.voice.speaking, m.voice.sounding = False, 0
spin(0.6)
eyes = []
was_state = SF.face_state


def noted(look, t, lead=None):
    got = was_state(look, t, lead)
    eyes.append((look, got[1]))
    return got


SF.face_state = noted
m.friend.busy = True
spin(0.6)
SF.face_state = was_state
went = [xy for look, xy in eyes if look == "thinking"]
jumps = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(went, went[1:])]
check(f"starting to think: its eyes go up and to the side ({went[:1]} to {went[-1:]}), {max(jumps, default=9):.2f} at "
      f"most at once of {math.hypot(0.75, 0.75):.2f}", went and went[-1] == (0.75, -0.75)
      and max(jumps) < 0.8 and math.hypot(went[0][0] - 0.75, went[0][1] + 0.75) > 0.5)
m.friend.busy = False
F._openness = real_open
spin(0.5)

# its Character: its face there too, and as it's changed
m.press("start")
m.set_sel = [r[0] for r in m.settings_rows()].index("f_char")
m.press("a")
spin(0.4)
one = beside(fb)
m.press("right")
spin(0.4)
check(f"its Character's face, and after a slider's moved: as the page drawn whole ({one}, {beside(fb)})",
      m.on_char_page() and m.face_quick is not None and same(one) and same(beside(fb)))
m.press("b"); m.press("b")

# how many frames a second: as many as it draws in part of its time
m.friend_set(face_only="on")
m.dirty = True
m.flush()
B.ROAM_SLOT, B.roam_at = 1.2, lambda k: ((-1, 0), (1, 0))[k % 2]
real_parts, wait = F.FacePaint.parts, [0.03]
F.FacePaint.parts = lambda self, *a, **k: (time.sleep(wait[0]), real_parts(self, *a, **k))[1]
spin(6.0, lambda: m.face_pace.rate <= 20)
slow = m.face_pace.rate
wait[0] = 0.0
spin(12.0, lambda: m.face_pace.rate >= 60)
check(f"a machine that takes 30 ms for each: {slow} a second; one that doesn't: {m.face_pace.rate}", slow <= 20
      and m.face_pace.rate >= 30)
F.FacePaint.parts = real_parts
m.stop()

# ---- other screens ---------------------------------------------------------------------------------------------------
for what, kind, slowly in (("a GPi Case's", (640, 480, 16, 0), True),
                           ("a TV's, drawn finely", (1920, 1080, 32, 0), False),
                           ("a TV's, by a slow Pi", (1920, 1080, 32, 0), True),
                           ("one on its side", (480, 640, 16, 90), True)):
    m = media(kind, slowly)
    seen = []
    spin(1.3)
    spin(1.6, each=lambda: seen.append(beside(m.fb)) if m.face_moving and m.fb.frames % 9 == 0 else None)
    seen.append(beside(m.fb))
    check(f"{what} ({m.fb.w}x{m.fb.h} menus on {kind[0]}x{kind[1]}): there too ({max(seen)}, {len(seen)} looks)",
          m.face_quick is not None and m.face_mine() and all(same(x) for x in seen))
    m.stop()


class Whole:
    """A screen that only takes pictures (a small LCD's)."""
    w, h, real_w, real_h, same = 640, 480, 640, 480, True
    frames, at, last = 0, [], None

    def show(self, img): Whole.last = img.copy(); Whole.frames += 1; self.frames = Whole.frames
    def show_part(self, img, box): self.show(img); Whole.at.append(time.monotonic())
    def power(self, on): return True
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = Whole
m = g.Media()
m.enter()
m.pi_slow = False
m.friend.say = m.friend.remark = lambda *a, **k: True
m.open_app(m.tab_index("friend"))
m.friend_set(server="127.0.0.1:9", model="x", chatter="off", face_only="on")
m.dirty = True
m.flush()
spin(1.3)
Whole.at.clear()
spin(2.4)
gaps = sorted(b - a for a, b in zip(Whole.at, Whole.at[1:]))
check(f"a screen that only takes whole pictures: a frame at a time as before, {1 / gaps[len(gaps) // 2]:.0f} a second "
      f"as it goes", m.face_quick is None and 8 <= len(Whole.at) <= 52 and gaps[len(gaps) // 2] > 0.045)
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
os._exit(0 if all(ok_all) else 1)
