"""Text drawn before, kept (pitato/fine.py's quick_font, which the menus' fonts are made with): most of drawing a screen
is drawing its text, and from one picture of a screen to the next nearly all of it is the same text in the same font.
A font made by quick_font keeps each line it has made (its picture, for any colour, by its text, how it's anchored
and the part of a pixel it starts at) and each line's length, so FreeType's asked once for a line, not every time the
screen's drawn. What's drawn is pixel for pixel what PIL's own font draws, and measures the same: checked here line by
line (every anchor, whole pixels and parts of one, several colours, both of the first drawing and of the kept one), and
for whole screens (the home screen in each look, lists, a TV's finer picture). An outline's made afresh each time, as
before. A screen drawn again makes no line afresh; a list with the next row picked, only the few that changed. What's
kept has its limits (so many lines, so many pixels): past either, all of it's let go, and made again as it's drawn."""
import functools, itertools, json, os, random, shutil, subprocess, sys, time

from paths import SP, TESTS
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import pietato_all as g
from pitato import fine
from PIL import Image, ImageDraw, ImageFont

S = SP + "/t_quick_text"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Music"); os.makedirs(HOME + "/Pictures")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"
json.dump({"settings": {"location": {"name": "Portland", "admin1": "Oregon", "country": "US", "lat": 45.5,
                                     "lon": -122.6}}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for key in ("files", "dirs"):
        if key in t:
            t[key] = [x.replace("/home/*", HOME) for x in t[key]]
import gk_static; gk_static.use_home(g, HOME)   # noqa: E402,E702  (its own settings' files: none of static/'s)
real_run = subprocess.run
subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
                                       if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) in
                                       {"chvt", "fgconsole", "setterm", "amixer", "iw", "iwgetid", "nmcli", "vcgencmd"}
                                       else real_run(cmd, *a, **k))
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond)); print(("ok   " if cond else "FAIL ") + what, flush=True)


class FB:
    w, h = 640, 480
    real_w, real_h = 640, 480
    s = 1
    count = 0

    def __init__(self):
        self.frames, self.last = FB.count, None

    def show(self, img):
        self.last = img.copy(); FB.count += 1; self.frames = FB.count

    def show_part(self, img, box):
        self.show(img)

    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB
g.wifi_quality = lambda: 75
g.wifi_bars = lambda q: 3
g.is_handheld = lambda: False
PLAIN = ImageFont.FreeTypeFont
basic = ImageFont.Layout.BASIC if hasattr(ImageFont, "Layout") else ImageFont.LAYOUT_BASIC
QUICK = type(fine.quick_font(g.FONT_UI, 17, layout_engine=basic))
made, measured = [], []                           # each line FreeType's asked to make, or to measure: (a quick font's?,
                                                  # the text)


def counting(name, into):
    """PIL's own font's method, counted (still saying what its arguments are, as quick_font reads them)."""
    real = getattr(PLAIN, name)

    @functools.wraps(real)
    def spy(self, text, *a, **k):
        into.append((type(self) is not PLAIN, text))
        return real(self, text, *a, **k)
    setattr(PLAIN, name, spy)


counting("getmask2", made)
counting("getlength", measured)


def quick_made():
    return [t for q, t in made if q]


# ---- line by line: what PIL's own font draws, and measures --------------------------------------------------------
check(f"quick_font: PIL's font still (ImageFont.FreeTypeFont), of a kind of its own ({QUICK.__name__})",
      issubclass(QUICK, PLAIN) and QUICK is not PLAIN)
random.seed(7)
TEXTS = ["Settings", "Wi-Fi  ·  Home", "12:48", "Ünïcödé — ok…", "▶ Play", "gjpqy", "A", "", "  spaced  ",
         "ffi fl Tj AV",
         "68°", "Partly cloudy  ·  72° / 55°"]
ANCHORS = [None, "la", "ls", "lm", "mm", "ms", "rs", "rm", "ra", "lt", "mb"]
PLACES = [(40, 30), (40.5, 30.5), (40 + 1 / 3, 30.1), (37.25, 29.75), (3.9999, 60.0001), (0, 0),
          (120.015625, 44.984375)]
INKS = [(255, 255, 255), (12, 200, 90), (236, 239, 243), "#3a8cf0", 77]
FONTS = [(path, size, how) for path, size, how in (
    (g.FONT, 20, {}), (g.FONT_BOLD, 13, {}), (g.FONT_UI, 17, {"layout_engine": basic}),
    (g.FONT_UI_BOLD, 18, {"layout_engine": basic}), (g.FONT_THIN, 52, {"layout_engine": basic}),
    (g.FONT_MONO, 15, {})) if os.path.isfile(path)]
drawn, wrong = 0, []
for path, size, how in FONTS:
    plain = ImageFont.truetype(path, size, **how)
    quick = fine.quick_font(path, size, **how)
    for text, anchor in itertools.product(TEXTS, ANCHORS):
        for _ in range(3):
            xy, ink = random.choice(PLACES), random.choice(INKS)
            pics = []
            for font, times in ((plain, 1), (quick, 2)):       # (the quick one twice: made, then kept)
                for _ in range(times):
                    im = Image.new("RGB", (260, 90), (20, 24, 40))
                    ImageDraw.Draw(im).text(xy, text, fill=ink, font=font, anchor=anchor)
                    pics.append(im.tobytes())
            drawn += 1
            lengths = (plain.getlength(text), quick.getlength(text), quick.getlength(text))
            if not pics[0] == pics[1] == pics[2] or not lengths[0] == lengths[1] == lengths[2]:
                wrong.append((os.path.basename(path), size, text, anchor, xy, ink))
check(f"a line drawn with it: pixel for pixel PIL's own, the first time and from what's kept, and as long ({drawn} "
      f"lines, {len(FONTS)} fonts, every anchor, whole pixels and parts of one, {len(INKS)} colours; wrong: "
      f"{wrong[:3]})", drawn >= 2 * len(TEXTS) * len(ANCHORS) * 3 and len(FONTS) >= 3 and not wrong)

quick = fine.quick_font(g.FONT_UI, 20, layout_engine=basic)
plain = ImageFont.truetype(g.FONT_UI, 20, layout_engine=basic)
fine.forget_text(); made.clear(); measured.clear()
for k in range(50):
    im = Image.new("RGB", (260, 90))
    d = ImageDraw.Draw(im)
    d.text((10, 10), "The same line", fill=(255, 255, 255) if k % 2 else (40, 90, 200), font=quick)
    d.textlength("The same line", font=quick)
check(f"the same line 50 times, in two colours: FreeType's asked for it once ({len(made)}), and once how long it is "
      f"({len(measured)}); kept: {fine.kept_text()}", len(made) == 1 and len(measured) == 1
      and fine.kept_text()[0] == 2 and fine.kept_text()[1] > 500)
made.clear()
for xy in ((10, 10), (11, 30), (10.5, 10), (10.5, 12), (10, 10.25)):
    ImageDraw.Draw(im).text(xy, "The same line", fill="white", font=quick)
ImageDraw.Draw(im).text((10, 10), "The same line", fill="white", font=quick, anchor="rs")
check(f"...a whole pixel along or down: the kept one; a part of a pixel, or anchored another way: made for that, "
      f"once ({len(made)} made for 6)", len(made) == 3)
made.clear()
pics = []
for font in (plain, quick, quick):
    im = Image.new("RGB", (260, 90))
    ImageDraw.Draw(im).text((30, 30), "Outlined", fill="white", font=font, stroke_width=2, stroke_fill="red")
    pics.append(im.tobytes())
check(f"an outline: made afresh each time, as before ({len(quick_made())} for 2), and as PIL's own",
      len(quick_made()) >= 2 and pics[0] == pics[1] == pics[2])
twice, plain2 = quick.font_variant(size=40), plain.font_variant(size=40)
made.clear()
pics = []
for font in (plain2, twice, twice):
    im = Image.new("RGB", (400, 120))
    ImageDraw.Draw(im).text((30.5, 80), "Twice as big", fill="white", font=font, anchor="ls")
    pics.append(im.tobytes())
check(f"another size of it (a TV's finer picture draws with one): a font that keeps its lines too "
      f"({len(quick_made())} made for 2), drawing as PIL's own", type(twice) is QUICK and type(plain2) is PLAIN
      and len(quick_made()) == 1 and pics[0] == pics[1] == pics[2])
fine.forget_text(); made.clear()
ImageDraw.Draw(im).text((10, 10), "The same line", fill="white", font=quick)
check(f"forget_text: nothing kept, each line made again as it's drawn ({len(made)})",
      len(made) == 1 and fine.kept_text()[0] == 1)
was = fine.KEEP_LINES, fine.KEEP_MOST
fine.forget_text()
fine.KEEP_LINES = 8
pics = []
for k in range(30):
    for font in (plain, quick):
        im = Image.new("RGB", (260, 90))
        ImageDraw.Draw(im).text((10, 10), f"Line {k}", fill="white", font=font)
        pics.append(im.tobytes())
most = fine.kept_text()[0]
fine.KEEP_LINES, fine.KEEP_MOST = was[0], 20000
fine.forget_text()
seen = []
for k in range(30):
    for font in (plain, quick):
        im = Image.new("RGB", (260, 90))
        ImageDraw.Draw(im).text((10, 10), f"A longer line, number {k}", fill="white", font=font)
        pics.append(im.tobytes())
    seen.append(fine.kept_text())
fine.KEEP_LINES, fine.KEEP_MOST = was
check(f"what's kept has its limits: so many lines ({most} of 8 at most), so many pixels ({max(p for _, p in seen)} "
      f"of 20000, {max(n for n, _ in seen)} lines of them at once); past either, all let go, and every line still "
      f"drawn right", 0 < most <= 8 and all(0 < p <= 20000 for _, p in seen) and 2 <= max(n for n, _ in seen) < 30
      and all(pics[i] == pics[i + 1] for i in range(0, len(pics), 2)))
fine.forget_text()
import threading  # noqa: E402
fine._keep(("a line", 1), "its picture", 300)
fine._keep(("a line", 1), "its picture", 300)       # (made on two threads at once: each keeps what it made)
once = fine.kept_text()
fine.forget_text()
wrong, pics = [], {}
for k in range(40):
    im = Image.new("RGB", (260, 90))
    ImageDraw.Draw(im).text((10, 10), f"Line {k}", fill="white", font=plain)
    pics[k] = im.tobytes()


def draws(n):
    for turn in range(6):
        for k in range(40):
            im = Image.new("RGB", (260, 90))
            ImageDraw.Draw(im).text((10, 10), f"Line {(k + n) % 40}", fill="white", font=quick)
            if im.tobytes() != pics[(k + n) % 40]:
                wrong.append((n, k))


threads = [threading.Thread(target=draws, args=(n,)) for n in range(4)]
for t in threads:
    t.start()
for t in threads:
    t.join()
real = sum(v[0].size[0] * v[0].size[1] for v in fine._kept.values() if isinstance(v, tuple))
check(f"the same line kept twice (two threads made it at once): its pixels counted once ({once}); four threads "
      f"drawing the same 40 lines at once: each drawn right ({len(wrong)} wrong), and the pixels kept as counted "
      f"({fine.kept_text()[1]}, {real})", once == (1, 300) and not wrong and fine.kept_text()[1] == real > 0)
fine.forget_text()

# ---- the menus: their fonts keep their lines -------------------------------------------------------------------------
real_now = time.localtime
A_TIME = time.struct_time((2026, 3, 6, 9, 41, 0, 4, 65, 0))
time.localtime = lambda *a: real_now(*a) if a else A_TIME    # (the clock in the corner: the same in every picture)
m = g.Media(); m.enter()
m.weather.data = {"code": 2, "is_day": True, "temp": 68, "days": [{"hi": 72, "lo": 55}]}
kinds = {type(f) for f in m.fonts.values()}
check(f"the menus' fonts: every one keeps its lines ({len(m.fonts)} fonts)", kinds == {QUICK} and len(m.fonts) > 40)
said = []
real_text = ImageDraw.ImageDraw.text
ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: (said.append(str(text)),
                                                            real_text(self, xy, text, *a, **k))[1]


def frame():
    """The screen drawn afresh: (how many lines it says, the lines FreeType made for it, its picture)."""
    said.clear(); made.clear()
    m.home_base = (None, None)
    m.dirty = True; m.flush()
    return len(said), quick_made(), m.fb.last.tobytes() if hasattr(m.fb.last, "tobytes") else None


def go(tab):
    m.go_home()
    m.tab = m.tab_index(tab); m.view = "list"
    m.dirty = True; m.flush()


go("settings")
frame()
lines, again, _ = frame()
check(f"Settings drawn again: {lines} lines, none made afresh ({len(again)})", lines > 20 and again == [])
m.press("down")
lines, moved, _ = frame()
m.press("up"); frame(); m.press("down")
_, back, _ = frame()
check(f"...the next row picked: {lines} lines, only what changed made afresh ({len(moved)}: {moved}); back over the "
      f"same rows, none ({len(back)})", lines > 20 and len(moved) <= 6 and back == [])
m.go_home()
frame()
lines, again, _ = frame()
check(f"the home screen drawn again: {lines} lines, none made afresh ({len(again)})", lines >= 8 and again == [])


# ---- whole screens: the same picture as with PIL's own fonts --------------------------------------------------------
def plain_of(font):
    return ImageFont.truetype(font.path, font.size, index=font.index, encoding=font.encoding,
                              layout_engine=font.layout_engine)


quick_fonts = dict(m.fonts)
plain_fonts = {k: plain_of(f) for k, f in quick_fonts.items()}
check("(PIL's own fonts, each the same file, size and layout as the menus')",
      {type(f) for f in plain_fonts.values()} == {PLAIN})


def both(label, show):
    """A screen drawn with the menus' fonts (twice: made, then kept) and with PIL's own: the same?"""
    pics = []
    for fonts in (quick_fonts, quick_fonts, plain_fonts):
        m.fonts = fonts
        m.icons.clear()
        show()
        pics.append(frame()[2])
    m.fonts = quick_fonts
    return pics[0] is not None and pics[0] == pics[1] == pics[2]


same = {}
for style in ("Bright", "Glass", "Cards", "Lines"):
    def show(style=style):
        m.set_setting("home_style", style)
        m.go_home(); m.home_sel = 2
    same[f"home, {style}"] = both(style, show)
for tab in ("settings", "system", "radio"):
    go(tab)
    m.press("down")                                   # (a row picked that isn't the first: it stays picked)
    same[tab] = both(tab, lambda tab=tab: go(tab))
check(f"whole screens, with the menus' fonts and with PIL's own: the same picture, pixel for pixel ({same})",
      len(same) == 7 and all(same.values()))
m.fb.w, m.fb.h, m.fb.s = 960, 540, 2                  # (a 1080p TV: its menus 960 x 540, drawn twice as finely)
m.fine_scale()
same = {}
for name, show in (("home", lambda: (m.set_setting("home_style", "Glass"), m.go_home())),
                   ("settings", lambda: go("settings"))):
    same[name] = both(name, show)
go("settings")
frame()
lines, again, _ = frame()
check(f"a TV's finer picture: the same too ({same}); drawn again, none of its {lines} lines made afresh "
      f"({len(again)})", all(same.values()) and len(same) == 2 and lines > 20 and again == []
      and getattr(m.fb.last, "s", 1) == 2)
del m.fb.w, m.fb.h, m.fb.s
m.fine_scale()
ImageDraw.ImageDraw.text = real_text
time.localtime = real_now

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED", flush=True)
os._exit(0)
