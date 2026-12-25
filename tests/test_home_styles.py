"""Settings > Appearance > Home screen style: Bright (to start with), Glass and Cards (Minimal's gone: one picked before
is Glass now; Lines, the fourth, has a test of its own: test_home_lines.py), each drawn its own way, a page of apps at
a time (8 on the GPi Case's screen, bigger than when all 15 were on it at once; a dot for each page), and each with
every app's line along the bottom, what's playing popping up, and the weather there once Weather knows where you are
(and not before). Cards on a bigger screen: a TV's and an ultrawide's all 15 at once, five across in three rows, as
far apart across as down, no dots (▶, ▼ and ▲ going through them). Settings > Appearance > Background: the dark ones as
ever, and brighter ones with them (strong colours, pale ones), the home screen's words in the ink each needs; A on its
row opens a page of them all."""
import io, json, os, shutil, subprocess, sys, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.screens.home as HS
from PIL import ImageDraw
S = SP + "/t_home_styles"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Music"); os.makedirs(HOME + "/Pictures")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"
json.dump({"settings": {"location": {"name": "Portland", "admin1": "Oregon", "country": "US", "lat": 45.5, "lon": -122.6}}},
          open(g.STATE_FILE, "w"))
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for key in ("files", "dirs"):
        if key in t:
            t[key] = [x.replace("/home/*", HOME) for x in t[key]]
real_run = subprocess.run
subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
                                       if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) in
                                       {"chvt", "fgconsole", "setterm", "amixer", "iw", "iwgetid", "nmcli", "vcgencmd"}
                                       else real_run(cmd, *a, **k))
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond)); print(("ok   " if cond else "FAIL ") + what, flush=True)


class FB:
    w, h = 640, 480; real_w, real_h = 640, 480; last = None
    def show(self, img): FB.last = img.copy()
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB
said = []
inked = {}                                           # what's said: the colour it's in (the last, if said twice)
real_text = ImageDraw.ImageDraw.text


def drawn(m):
    """What the home screen says (and with which font), drawn afresh."""
    said.clear(); inked.clear()
    ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: (said.append((str(text), k.get("font"), xy)),
                                                              inked.__setitem__(str(text), k.get("fill")),
                                                              real_text(self, xy, text, *a, **k))[2]
    try:
        m.home_base = (None, None)
        m.dirty = True; m.flush()
    finally:
        ImageDraw.ImageDraw.text = real_text
    return [t for t, _, _ in said]


def near(a, b, tol=14):
    return max(abs(x - y) for x, y in zip(a[:3], b[:3])) <= tol


m = g.Media(); m.enter()
m.weather.data = {"code": 2, "is_day": True, "temp": 68, "days": [{"hi": 72, "lo": 55}]}
apps = [a for a, _ in m.home_apps()]
F = m.fonts

# ---- the setting
rows = [r[0] for r in m.settings_page_rows("appearance")]
row = m.settings_page_rows("appearance")[rows.index("home_style")]
check(f"Settings > Appearance has it, after Background ({row[1]}: {row[2]})",
      rows.index("home_style") == rows.index("wallpaper") + 1 and row[1] == "Home screen style"
      and row[2] == ["Bright", "Glass", "Cards", "Lines"]
      and "home_style" not in [r[0] for r in m.settings_root_rows()])
check("Bright to start with", m.setting("home_style") == "Bright" and m.home_style() == "Bright")
for old, new in (("Original", "Bright"), ("Style 2", "Glass"), ("Style 3", "Glass"), ("Style 4", "Cards"),
                 ("Minimal", "Glass")):
    m.state["settings"]["home_style"] = old
    assert m.setting("home_style") == new and m.home_style() == new, (old, m.setting("home_style"))
check("one picked by its earlier name (Original, Style 2...): the same one, by its name now; Minimal: Glass", True)
m.state["settings"]["home_style"] = "Glass"
m.tab = m.tab_index("settings"); m.view = "list"; m.set_page, m.set_sel = m.settings_place("home_style")
seen = []
for _ in range(4):
    m.press("right"); seen.append(m.setting("home_style"))
check(f"right goes through them all and round ({seen})", seen == ["Cards", "Lines", "Bright", "Glass"])
check("...and it's kept", json.load(open(g.STATE_FILE))["settings"]["home_style"] == "Glass")
m.state["settings"]["home_style"] = "Teletext"
check("one it doesn't know: Bright, as to start with", m.home_style() == "Bright")
m.go_home()

def box_of(name):
    """Where an app's tile (or its card) is, on its page of apps."""
    cols, rows = m.page_grid()
    k = apps.index(name)
    return m.card_box(k, g.home_layout(len(apps), cols), cols, k // (cols * rows) * rows)


shots = {}
OWN = {"Bright": 72, "Glass": 74, "Cards": 92}       # (each look's tile, or its card's height, at its own size)
for style in ["Bright", "Glass", "Cards"]:
    m.set_setting("home_style", style)
    m.view = "home"; m.home_sel = apps.index("Games")
    t0 = time.perf_counter()
    texts = drawn(m)
    took = time.perf_counter() - t0
    img = FB.last.convert("RGB"); shots[style] = img
    x0, y0, x1, y1 = box_of("Games")
    dots_y = 480 - m.FOOTER - m.PAGE_FOOT // 2
    check(f"{style}: a page of apps at a time, the first 8 on the GPi Case's screen ({m.page_grid()} of them), bigger "
          f"than its own size ({y1 - y0:.0f} px, not {OWN[style]}), a dot for each page under them, this one's lit",
          m.page_grid() == (4, 2) and all(a in texts for a in apps[:8]) and not any(a in texts for a in apps[8:])
          and y1 - y0 >= OWN[style] * 1.2 and near(img.getpixel((320 - 9, dots_y)), g.ACCENT, 30)
          and not near(img.getpixel((320 + 9, dots_y)), g.ACCENT, 60)
          and img.getpixel((320 + 9, dots_y)) != img.getpixel((320 + 40, dots_y)))
    missing = []
    for k, name in enumerate(apps):                 # every app's line along the bottom
        m.home_sel = k
        if g.HOME_ICONS[name][1] not in drawn(m):
            missing.append(name)
    m.home_sel = apps.index("Games")
    check(f"{style}: drawn ({took * 1000:.0f} ms the first time), every app's line at the bottom (missing: {missing})",
          not missing)
    texts = drawn(m)                                # (Games picked again)
    img = FB.last.convert("RGB")
    fonts = {t: f for t, f, _ in said}
    clock = next(t for t, f, _ in said if ":" in t and len(t) <= 8)
    if style == "Bright":
        date = next((t for t in texts if "day, " in t), None)
        check("...the time big and bold (the typeface the others have), the date under it",
              fonts[clock] is F["home1_clock"] and fonts.get(date) is F["home1_date"])
        check("...an accent ring round the app picked", near(img.getpixel((int(x0) - 6, int((y0 + y1) / 2))), g.ACCENT))
        check("...its name bold, the others' not", fonts.get("Games") is F["home1_label_b"]
              and fonts.get("Music") is F["home_label"])
        check("...the buttons straight on the background, a thin line over them (no bar of their own)",
              near(img.getpixel((100, 480 - m.FOOTER + 4)), g.LINE, 4)
              and img.getpixel((5, 470)) == g.wallpaper("Midnight", (640, 480)).getpixel((5, 470)))
        tile = m.home_icon("Games")
        size = m.home_geometry()[0]
        check(f"...bright tiles, white glyphs (Games: {tile.getpixel((13, 8))[:3]}, {size} px)",
              tile.size == (size, size) == (92, 92) and near(tile.getpixel((13, 8)), (58, 152, 96), 4)
              and near(img.getpixel((int(x0 + size * 0.5), int(y0 + size * 0.42))), (246, 248, 250), 40))
    elif style == "Glass":
        check("...the time thin (Inter)", fonts[clock] is F["home_clock"])
        check("...the app picked: a bright edge", sum(img.getpixel((int((x0 + x1) / 2), int(y0 + 1)))) > 450)
        check("...a thin line over the buttons", near(img.getpixel((100, 480 - m.FOOTER + 4)), g.LINE, 4)
              and not near(img.getpixel((5, 480 - m.FOOTER + 4)), g.LINE, 4))
    else:
        check("...an accent line by the time", near(img.getpixel((18, 60)), g.ACCENT))
        lift = getattr(HS, "CARD_LIFT", 0)
        inside = img.getpixel((int(x0) + 6, int((y0 + y1) / 2)))
        beside = img.getpixel((int(box_of("Videos")[0]) + 6, int((y0 + y1) / 2)))
        check(f"...cards: the picked one a little bigger ({lift} px each way), ringed in the accent "
              f"({img.getpixel((int((x0 + x1) / 2), int(y0) - lift + 1))}), and nothing more: no accent in the card, "
              f"as the others ({inside}; the one beside it: {beside})",
              lift >= 3 and near(img.getpixel((int((x0 + x1) / 2), int(y0) - lift + 1)), g.ACCENT, 30)
              and near(inside, beside, 3))
        m.set_setting("wallpaper", "Lemon")
        drawn(m)
        pale = FB.last.convert("RGB")
        ring_p = pale.getpixel((int((x0 + x1) / 2), int(y0) - lift + 1))
        mid_y = int((y0 + y1) / 2)
        in_p, other = pale.getpixel((int(x0) + 6, mid_y)), pale.getpixel((int(box_of("Videos")[0]) + 6, mid_y))
        ring_want = m.home_accent()
        m.set_setting("wallpaper", "Midnight")
        drawn(m)
        check(f"...over a pale background (Lemon), its white card as the others ({in_p}; another: {other}), ringed in "
              f"a darker accent, to stand out ({ring_p})", near(ring_p, ring_want, 30) and sum(ring_p) < 400
              and near(in_p, other, 3))
        first, last = box_of("Home"), box_of("Radio")
        check(f"...four across the screen, as wide as fit, shaped as ever ({x1 - x0:.0f} x {y1 - y0:.0f})",
              (round(x1 - x0), round(y1 - y0)) == (134, 117) and abs(first[0] - (640 - last[2])) < 1
              and abs(first[0] - m.CARD_X) < 1 and 1.05 < (x1 - x0) / (y1 - y0) < 1.25)
        check("...Home on its card", "Home" in texts)
        a_x = next(xy for t, f, xy in said if t == "A")[0]
        check("...rings round the buttons' letters", near(img.getpixel((int(a_x) - 10, 456)), (150, 158, 170), 40)
              and near(img.getpixel((int(a_x), 456 - 6)), img.getpixel((int(a_x), 456 - 6)), 0))

# ---- Bright: the app picked in a ring as far from its tile on every side -------------------------------------------
import numpy as np  # noqa: E402


def ring_room(k):
    """Bright, app k picked, as drawn: how far its ring is from its tile's own pixels (left, right, above, below)."""
    m.home_sel = k
    drawn(m)
    pic = np.asarray(FB.last.convert("RGB")).astype(int)
    cols, rows = m.page_grid()
    x0, y0, x1, y1 = box_of(apps[k])
    tx, ty, size = int(x0), int(y0), m.home_geometry()[0]
    near_it = pic[ty - 20:ty + size + 20, tx - 20:tx + size + 20]
    ring = np.abs(near_it - np.array(m.home_accent(m.home_ink())[:3])).max(axis=2) < 25
    ring[20:20 + size, 20:20 + size] = False           # (the tile's own pixels: not its ring)
    ys, xs = np.where(ring)
    return 20 - xs.min(), xs.max() + 1 - (20 + size), 20 - ys.min(), ys.max() + 1 - (20 + size)


m.set_setting("home_style", "Bright")
m.view = "home"
rooms = {}
for w, h in ((640, 480), (960, 540), (853, 480)):
    m.fb.w, m.fb.h = w, h
    rooms[f"{w}x{h}"] = {ring_room(k) for k in (0, 5, 6, 7, 10, 14)}
del m.fb.w, m.fb.h                                  # (the GPi Case's again)
check(f"Bright: the app picked in a ring as far from its tile on every side, on the GPi Case's screen and a TV's "
      f"(left, right, above, below: {rooms})",
      all(len(r) == 1 and len(set(next(iter(r)))) == 1 and min(next(iter(r))) >= 4 for r in rooms.values()))

# ---- Cards on a bigger screen: a TV's and an ultrawide's all at once, as far apart across as down -------------------
def card_gaps(cols):
    """(a card's width and height, the gap across, the gap down) for the cards just drawn."""
    slots = g.home_layout(len(apps), cols)
    a, b, c = (m.card_box(k, slots, cols, 0) for k in (0, 1, cols))
    return round(a[2] - a[0]), round(a[3] - a[1]), round(b[0] - a[2]), round(c[1] - a[3])


m.set_setting("home_style", "Cards")
m.view, m.home_sel = "home", 0
m.fb.w, m.fb.h = 960, 540                           # (a TV's, its menus 960 x 540)
texts = drawn(m)
wide, high, across, down = card_gaps(m.home_columns())
dots = [w for box, w in m.taps if w[0] == "home_page"]
check(f"Cards on a TV: all 15 at once, five across in three rows, as far apart across as down, none drawn out wide "
      f"({wide} x {high}, {across} across, {down} down), no dots for pages ({m.home_pages(len(apps))} page)",
      m.page_grid() == (5, 3) and across == down >= 20 and high <= wide <= 1.75 * high and high >= 100
      and all(a in texts for a in apps) and m.home_pages(len(apps)) == 1 and not dots)
x0, y0, x1, y1 = m.card_box(len(apps) - 1, g.home_layout(len(apps), 5), 5, 0)
check(f"...the last row clear of the buttons along the bottom ({y1:.0f}, the buttons from {540 - m.FOOTER})",
      y1 < 540 - m.FOOTER)
m.fb.w, m.fb.h = 1140, 480                          # (an ultrawide's: 3440 x 1440, its menus 1140 x 480)
texts = drawn(m)
cols = m.home_columns()
wide, high, across, down = card_gaps(cols)
check(f"...on an ultrawide: {cols} across in three rows too, as far apart across as down ({wide} x {high}, {across} "
      f"across, {down} down), all 15 on it", m.page_grid() == (5, 3) and abs(across - down) <= 1
      and high <= wide <= 1.75 * high and all(a in texts for a in apps))
name_y = next(xy for t, f, xy in said if t == "Home")[1]
x0, y0, x1, y1 = m.card_box(0, g.home_layout(len(apps), cols), cols, 0)
k = (y1 - y0) / 92
check(f"...its name as far up a bigger card as ever, to its size ({y1 - name_y:.0f} of {y1 - y0:.0f}), its glyph "
      f"bigger too ({m.card_glyph()} px)", y1 - name_y == round(16 * k) and m.card_glyph() == round(52 * k) > 52)
moves = []
for b in ("right",) * 8 + ("down", "up"):
    m.press(b); moves.append(apps[m.home_sel % len(apps)])
check(f"...▶ along the top row and on to the next; ▼ a row down, ▲ back up ({moves})",
      moves[:8] == apps[1:9] and moves[8] == apps[13] and moves[9] == apps[8])
m.set_setting("home_style", "Glass")
check(f"...Glass's on an ultrawide: the same page of them ({m.page_grid()})", m.page_grid() == (5, 3))
del m.fb.w, m.fb.h                                  # (the GPi Case's again)
m.set_setting("home_style", "Cards")
check(f"...and on the GPi Case four across ({card_gaps(4)})",
      m.home_columns() == 4 and card_gaps(4) == (134, 117, 21, 21))

# the pop-up, in each
radio = {"key": "r1", "title": "Jazz Radio", "kind": "radio", "src": "http://192.168.1.20:8000/jazz", "sub": ""}
m.spawn = lambda args, target: (setattr(m, "proc", type("P", (), {"poll": lambda self: None, "stdin": io.StringIO(),
                                                                  "wait": lambda self, timeout=None: 0,
                                                                  "kill": lambda self: None})()),
                                setattr(m, "started", time.monotonic()))
m.play([radio], 0, show=False)
m.meta["song"] = "Take Five"
for style in ["Bright", "Glass", "Cards"]:
    m.set_setting("home_style", style)
    m.view = "home"; m.home_sel = 0
    m.pop_now()
    texts = drawn(m)
    check(f"{style}: what's playing pops up, START said", "ON THE RADIO" in texts and "Jazz Radio" in texts
          and "Take Five" in texts and "Now playing" in texts)
    m.np_until = 0.0
    texts = drawn(m)
    check(f"{style}: ...and goes", "ON THE RADIO" not in texts and "Now playing" not in texts and "68°" in texts)
m.stop()

# ---- the weather on the home screen: there once Weather knows where you are, not before (no setting for it)
check("no 'On the home screen' setting", "widget" not in [r[0] for r in m.settings_rows()])
for style in ["Bright", "Glass", "Cards"]:
    m.set_setting("home_style", style)
    m.view = "home"
    texts = drawn(m)
    with_place = "68°" in texts
    loc = m.state["settings"].pop("location")
    texts = drawn(m)
    m.state["settings"]["location"] = loc
    check(f"{style}: the weather with a place ({with_place}), none without ({'68°' not in texts})",
          with_place and "68°" not in texts)
old_state = {"settings": {"widget": "Just the time", "home_style": "Minimal", "location": loc}}
json.dump(old_state, open(g.STATE_FILE, "w"))
m2 = g.Media()
check(f"a save from before: its 'Just the time' forgotten, Minimal shown as Glass ({m2.setting('home_style')})",
      "widget" not in m2.state["settings"] and m2.setting("home_style") == "Glass" and m2.home_style() == "Glass")

# ---- the backgrounds: the home screen's words take the ink each needs (as ever on a dark one; white, a soft shadow
# under them, on a strong colour; dark on a pale one), and its tiles go with it
def home_on(style, wall, pop=False):
    """The home screen drawn in this style over this background: (the picture, what it says, the time as said)."""
    m.set_setting("home_style", style); m.set_setting("wallpaper", wall)
    m.view = "home"; m.home_sel = apps.index("Games")
    if pop:
        m.pop_now()
    texts = drawn(m)
    return FB.last.convert("RGB"), texts, next(t for t in texts if ":" in t and len(t) <= 8)


def is_dark(c):
    return max(c[:3]) < 110


def tile_look(img, name="Photos"):
    """(how light an app's tile is, about; its darkest and its lightest part)."""
    x0, y0, x1, y1 = (int(v) for v in box_of(name))
    part = np.asarray(img.crop((x0 + 8, y0 + 8, x1 - 8, y1 - 8)).convert("L"))
    return float(part.mean()), int(part.min()), int(part.max())


about = g.HOME_ICONS["Games"][1]
for style in ["Bright", "Glass", "Cards"]:
    img, texts, clock = home_on(style, "Midnight")
    as_ever = texts.count(clock) == 1 and inked[clock] == g.TEXT
    dim = tile_look(img)
    tile = m.home_icon("Photos")
    img, texts, clock = home_on(style, "Candy")
    check(f"{style} on a strong colour (Candy): the time white, a soft shadow under it; on a dark one, as ever",
          as_ever and inked[clock] == (255, 255, 255) and texts.count(clock) == 2
          and (style == "Cards" or inked["Music"][0] > 240) and inked[about][0] > 230)
    check(f"...its tiles as on a dark one ({tile_look(img)[0]:.0f}, {dim[0]:.0f})",
          m.home_icon("Photos") is tile and abs(tile_look(img)[0] - dim[0]) < 12)
    img, texts, clock = home_on(style, "Peach")
    check(f"{style} on a pale one (Peach): the time, the apps' names and the line along the bottom dark, said once",
          is_dark(inked[clock]) and texts.count(clock) == 1 and is_dark(inked["Music"]) and is_dark(inked[about])
          and is_dark(inked["68°"]))
    light = tile_look(img)
    if style == "Bright":
        check("...its tiles as bright as ever", m.home_icon("Photos") is tile)
    else:
        check(f"...{'light glass tiles, their glyphs dark' if style == 'Glass' else 'white cards'} "
              f"({light[0]:.0f}, from {light[1]} to {light[2]}; on a dark one {dim[0]:.0f}, from {dim[1]} to {dim[2]})",
              light[0] > dim[0] + 50 and light[2] > 225 and light[1] < 120 and dim[0] < 120 and dim[2] > 180
              and m.home_icon("Photos") is not tile)
for wall in ("Aurora", "Snow", "Candy"):               # (Glass, the app picked: its tile's shadow fades away under
    img, texts, clock = home_on("Glass", wall)         #  it evenly, not cut short where its name is drawn afresh:
    x0, y0, x1, y1 = (int(v) for v in box_of("Games"))
    cut = y1 + m.home_geometry()[3] - 14               #  on Aurora that was a step of 22 in one row, among 1s and 2s)
    down = [sum(img.getpixel((x0 + 8, y))) for y in range(cut - 4, cut + 4)]
    steps = [b - a for a, b in zip(down, down[1:])]
    check(f"Glass on {wall}: the picked tile's shadow fades away under it evenly, no edge (row by row: {steps})",
          max(steps) - min(steps) <= 12)
m.play([radio], 0, show=False)
m.meta["song"] = "Take Five"
for style in ["Bright", "Glass", "Cards"]:
    img, texts, clock = home_on(style, "Midnight", pop=True)
    as_ever = inked["Jazz Radio"] == g.TEXT
    img, texts, clock = home_on(style, "Peach", pop=True)
    x0 = next(xy for t, f, xy in said if t == "Jazz Radio")[0]
    check(f"{style} on a pale one: what's playing pops up on a light card, its words dark (a dark one: as ever)",
          as_ever and is_dark(inked["Jazz Radio"]) and is_dark(inked["Take Five"])
          and min(img.getpixel((int(x0) + 200, 40))) > 200)
m.stop(); m.np_until = 0.0
from PIL import Image
Image.new("RGB", (800, 600), (250, 250, 250)).save(HOME + "/Pictures/white.png")
m.set_setting("picture", HOME + "/Pictures/white.png")
img, texts, clock = home_on("Glass", "Picture")
check(f"a picture of yours, even a white one: darkened, the words light as ever ({img.getpixel((5, 5))})",
      inked[clock] == g.TEXT and max(img.getpixel((5, 5))) < 160 and m.home_ink() is g.INK["light"])
m.set_setting("picture", "")
img, texts, clock = home_on("Glass", "Picture")
check("...Picture with none picked yet: Midnight's look", inked[clock] == g.TEXT
      and img.getpixel((5, 5)) == g.wallpaper("Midnight", (640, 480)).getpixel((5, 5)))
m.state["settings"]["wallpaper"] = "Teletext"
img, texts, clock = home_on("Glass", "Teletext")
check("...one it doesn't know: Midnight's too", inked[clock] == g.TEXT
      and img.getpixel((5, 5)) == g.wallpaper("Midnight", (640, 480)).getpixel((5, 5)))

# ---- Settings' first page: Appearance and Screen, each a page of settings of its own (A opens it, B goes back)
m.set_setting("wallpaper", "Midnight"); m.set_setting("home_style", "Glass")
m.tab = m.tab_index("settings"); m.view = "list"
m.set_page, m.set_sel = "root", m.settings_root_index("appearance")
texts = drawn(m)
check(f"Settings: Appearance on its first page (the background in use beside it), and Screen (its size); A opens the "
      f"one picked ({[t for t in texts if t in ('Appearance', 'Screen', 'Midnight', m.res_here(), 'Open', 'Home')]})",
      all(t in texts for t in ("Appearance", "Screen", "Midnight", m.res_here(), "Open", "Home"))
      and not any(t in texts for t in ("Background", "Accent color", "Video size", "Change", "Back")))
m.press("a")
texts = drawn(m)
check("...A: its page, Settings › Appearance, with the five of them; ◀▶ change one, B goes back",
      m.set_page == "appearance" and "Settings  ›  Appearance" in texts and "Change" in texts and "Back" in texts
      and all(t in texts for t in ("Background", "Home screen style", "Accent color", "App pages", "Full screen apps"))
      and not any(t in texts for t in ("WiFi", "Clock", "Video size", "Open")))
m.press("b"); m.press("down"); m.press("a")
texts = drawn(m)
check(f"...Screen's: Settings › Screen, Video size first ({m.set_page})",
      m.set_page == "display" and "Settings  ›  Screen" in texts and "Video size" in texts and "Back" in texts
      and not any(t in texts for t in ("Background", "WiFi", "Clock")))
m.press("b")
texts = drawn(m)
check("...B: Settings' first page again, on Screen", m.set_page == "root" and "Settings" in texts
      and m.settings_rows()[m.set_sel][0] == "display" and "Open" in texts)

# ---- Settings > Appearance > Background: ◀ ▶ on its row as ever; A opens a page of them all, a little picture each
m.tab = m.tab_index("settings"); m.view = "list"; m.set_page, m.set_sel = m.settings_place("wallpaper")
texts = drawn(m)
check("Settings > Appearance > Background: ◀ ▶ change it, A shows them all",
      "Change" in texts and "See them all" in texts)
m.press("right")
check(f"...▶: the next ({m.setting('wallpaper')})", m.setting("wallpaper") == g.WALLPAPERS[1])
m.press("left"); m.press("left")
check(f"...◀ from the first: round to the last, a picture of yours ({m.setting('wallpaper')})",
      m.setting("wallpaper") == "Picture")
m.press("right")
m.press("a")
texts = drawn(m)
cols = m.wall_layout()[0]
check(f"...A: a page of them all by name, {cols} across, the one in use picked",
      m.set_page == "wallpaper" and all(w in texts for w in g.WALLPAPERS) and cols == 5
      and g.WALLPAPERS[m.set_sel] == m.setting("wallpaper") == "Midnight" and "Use this" in texts)
m.press("down"); m.press("down"); m.press("right")
check(f"...▼ ▼ ▶: two rows down and one along ({g.WALLPAPERS[m.set_sel]}), nothing changed yet",
      m.set_sel == 2 * cols + 1 and m.setting("wallpaper") == "Midnight")
m.press("a")
check(f"...A: that one's the background ({m.setting('wallpaper')}), kept, the page still up",
      m.setting("wallpaper") == g.WALLPAPERS[2 * cols + 1] and m.set_page == "wallpaper"
      and json.load(open(g.STATE_FILE))["settings"]["wallpaper"] == g.WALLPAPERS[2 * cols + 1])
m.set_sel = g.WALLPAPERS.index("Picture")
texts = drawn(m)
check("...on Picture: A picks one of yours", "Pick a picture" in texts and "One of your own" in texts)
m.press("b")
check("...B: back to Settings > Appearance, on its row", m.set_page == "appearance"
      and m.settings_rows()[m.set_sel][0] == "wallpaper")
small = FB.w, FB.h
FB.w, FB.h = 480, 320                               # (a small handheld's screen)
m.press("a"); m.set_sel = len(g.WALLPAPERS) - 1
texts = drawn(m)
check(f"...on a small screen: four across, the page going down to the one picked ({m.wall_layout()[:5]})",
      m.wall_layout()[0] == 4 and "Picture" in texts and "Midnight" not in texts)
m.set_sel = 0
texts = drawn(m)
check("...and back up", "Midnight" in texts and "Picture" not in texts and "▼" in texts)
FB.w, FB.h = 960, 540                               # (a TV's)
texts = drawn(m)
cols, cw, ch, pw, ph, top = m.wall_layout()
check(f"...on a TV: five across still, bigger pictures, every one on the page ({pw} x {ph})",
      cols == 5 and pw > 120 and ph > 64 and all(w in texts for w in g.WALLPAPERS)
      and top + 4 * ch <= 540 - m.FOOTER)
FB.w, FB.h = small
m.press("b")
m.set_setting("wallpaper", "Midnight")
m.go_home()

# ---- the grid's kept, but not across styles
m.set_setting("home_style", "Cards"); m.view = "home"; m.home_sel = 0; m.dirty = True; m.flush()
base = m.home_base
m.home_sel = 2; m.dirty = True; m.flush()
check("the grid's drawn once while the pick moves about its page", m.home_base is base)
m.home_sel = 9; m.dirty = True; m.flush()
check("...afresh for the next page", m.home_base is not base and m.home_base[0][0] == "Cards")
base = m.home_base
m.set_setting("home_style", "Glass"); m.dirty = True; m.flush()
check("...and afresh for another style", m.home_base is not base and m.home_base[0][0] == "Glass")
os.makedirs(S + "/shots", exist_ok=True)
for style, img in shots.items():
    img.save(S + f"/shots/{style.replace(' ', '')}.png")
m.leave()

# ---- the background on a big TV: a smooth sweep, no bands or blocks (its colours' steps dithered)
import numpy as np


def edges(a, k=12):
    """How sharply its colour turns anywhere down the middle, averaged k rows at a time (what the eye sees of it from
    the sofa): a band's edge turns sharply (a whole step at once, before the change: 1 or more); a smooth sweep
    hardly at all, however steep."""
    col = a[:, a.shape[1] // 2 - 40:a.shape[1] // 2 + 40].astype(float).mean(axis=1)
    sweep = col[:len(col) // k * k].reshape(-1, k, 3).mean(axis=1)
    return np.abs(np.diff(sweep, n=2, axis=0)).max()


SHIFT = np.array([3, 2, 3], np.uint8)                  # (an RGB565 screen: the bits each colour loses)
for name in ("Midnight", "Aurora", "Dusk", "Ocean", "Forest"):
    a = np.asarray(g.wallpaper(name, (1920, 1080)))
    turn = edges(a)
    check(f"{name} at 1920 x 1080: a smooth sweep, no band's edge or block anywhere ({turn:.2f}; it was 1.0 to 1.2)",
          turn < 0.4 and np.array_equal(a, np.asarray(g.wallpaper(name, (1920, 1080)))))
    b = np.asarray(g.wallpaper(name, (640, 480), depth=(5, 6, 5)))
    kept = b >> SHIFT                                  # (the steps a 16-bit screen keeps of it)
    exact = np.rint(kept * (255 / ((1 << (8 - SHIFT.astype(int))) - 1))).astype(np.uint8)
    turn = edges(kept.astype(float) * (1 << SHIFT), 24)
    check(f"...on a 16-bit screen (the GPi Case's): dithered to its own steps, kept as they are, no band's edge "
          f"({turn:.2f}; it was 4.3 to 6)", np.array_equal(b, exact) and turn < 2.0)

# ---- the backgrounds themselves: the dark ones as they were, and brighter ones: strong colours, pale ones
names = [w for w in g.WALLPAPERS if w != "Picture"]
check(f"Settings > Appearance > Background: {len(g.WALLPAPERS)} to pick from, each with a look of its own, Midnight "
      f"first (what it starts with), a picture of yours last",
      sorted(names) == sorted(g.WALLS) and len(set(g.WALLPAPERS)) == len(g.WALLPAPERS) >= 20
      and g.WALLPAPERS[0] == "Midnight" == g.SETTINGS_DEFAULT["wallpaper"] and g.WALLPAPERS[-1] == "Picture")
AT = [(40, 30), (320, 240), (600, 60), (100, 440), (560, 400)]
WAS = {"Midnight": [(18, 22, 30), (14, 18, 24), (18, 21, 29), (11, 14, 19), (12, 15, 20)],
       "Dusk": [(58, 38, 85), (57, 37, 70), (89, 53, 95), (20, 17, 36), (45, 30, 55)],
       "Ocean": [(21, 94, 126), (14, 63, 88), (11, 69, 100), (12, 43, 62), (7, 31, 49)],
       "Forest": [(24, 73, 52), (27, 64, 44), (40, 92, 61), (10, 26, 20), (21, 47, 32)],
       "Aurora": [(35, 81, 97), (37, 60, 96), (43, 71, 136), (15, 36, 44), (24, 39, 73)],
       "Black": [(0, 0, 0)] * 5}
off = {name: max(max(abs(a - b) for a, b in zip(g.wallpaper(name, (640, 480)).getpixel(xy), c))
                 for xy, c in zip(AT, was)) for name, was in WAS.items()}
check(f"the ones there were: as they were ({off})", max(off.values()) <= 3)


def lum(rgb):
    """How light a colour is to the eye, 0 to 1 (as contrast is worked out from)."""
    c = np.asarray(rgb, np.float64) / 255
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722


def stands_out(ink, part):
    """How far a colour stands out from nearly all of a part of a picture (the contrast between them, 1 to 21)."""
    a, b = lum(ink), lum(part)
    return float(np.percentile((np.maximum(a, b) + 0.05) / (np.minimum(a, b) + 0.05), 5))


WORDS = {"time": (20, 20, 240, 108), "weather": (400, 20, 620, 108), "names1": (40, 206, 600, 222),
         "names2": (40, 312, 600, 328), "names3": (40, 417, 600, 433), "foot": (28, 456, 612, 476)}
kinds, least = {}, {}
for name in names:
    a = np.asarray(g.wallpaper(name, (640, 480)))
    ink = g.wall_ink(name)
    kinds.setdefault(ink, []).append(name)
    light = float(lum(a).mean())
    for where, (x0, y0, x1, y1) in WORDS.items():      # (Glass's on the GPi Case's screen: where its words are)
        key = "label" if where.startswith("names") else "text"
        least[name, where] = stands_out(g.INK[ink][key], a[y0:y1, x0:x1])
    if (light > 0.45) != (ink == "dark") or (ink == "light" and light > 0.12):
        check(f"{name}: its ink ({ink}) goes with how light it is ({light:.2f})", False)
worst = min(least, key=least.get)
check(f"each one's ink goes with it: light on the dark ones ({len(kinds['light'])}), white on strong colours "
      f"({len(kinds['white'])}), dark on pale ones ({len(kinds['dark'])})",
      set(kinds) == {"light", "white", "dark"} and len(kinds["white"]) >= 4 and len(kinds["dark"]) >= 5
      and g.wall_ink("Picture") == g.wall_ink("Teletext") == "light")
check(f"...and the home screen's words stand out from every one, where they are (least: {worst[0]}'s {worst[1]}, "
      f"{least[worst]:.1f} to 1)", least[worst] >= 3.0)
for name in ("Rainbow", "Snow", "Peach"):              # (new ones with no shape down their middle)
    a = np.asarray(g.wallpaper(name, (1920, 1080)))
    check(f"{name} at 1920 x 1080: a smooth sweep too ({edges(a):.2f})", edges(a) < 0.4)
    b = np.asarray(g.wallpaper(name, (640, 480), depth=(5, 6, 5)))
    kept = b >> SHIFT
    check("...and on a 16-bit screen: dithered to its own steps",
          np.array_equal(b, np.rint(kept * (255 / ((1 << (8 - SHIFT.astype(int))) - 1))).astype(np.uint8)))
t0 = time.perf_counter()
for name in names:
    g.wallpaper(name, (640, 480), depth=(5, 6, 5))
took = (time.perf_counter() - t0) / len(names)
check(f"made once each, when it's picked: {took * 1000:.0f} ms a background on this machine, about", took < 1.0)
sizes = {name: g.wallpaper(name, (960, 540)).size for name in ("Arcade", "Sky", "Space", "Candy")}
check("the ones with shapes (a sun, clouds, stars, bubbles): made at any size",
      set(sizes.values()) == {(960, 540)} and g.wallpaper("Sky", (1140, 480)).size == (1140, 480)
      and g.wallpaper("Arcade", (2, 2)).size == (2, 2))
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
