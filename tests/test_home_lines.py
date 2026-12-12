"""Settings > Appearance > Home screen style > Lines, the plainest of the home screen's looks (pitato/screens/home.py,
pitato/home.py's draw_line_icon): each app drawn in lines with nothing behind it, quiet but for the one picked, which
has a panel round it (tinted with the accent and edged in it, its icon and its bold name as bright as the time), as
far round what's seen of it on every side, to see at a glance; a page of apps at a time, as every look has: 8 on the
GPi Case's screen, 10 on a wider one and 12 on a square one, a dot for each page (on a TV's or a monitor's, all 15 at
once, no dots); ◀▶ and ▲▼ carry on to the next page, L and R turn it (unless they go through several of your others'
games), a tap on a dot and a finger swept across turn it too; the time, the date and the
weather as Glass has them (the temperature and the sky, the weather in words, today's high and low), the WiFi and a
handheld's battery small by the date in the room the weather leaves; what's playing or another of yours' game in the
weather's place; the buttons along the bottom quiet, with every app's line; over a strong colour or a pale background,
in the ink each needs; drawn finely on a TV, bigger on a 1.69 inch LCD."""
import io, json, os, shutil, subprocess, sys, time
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.screens.home as HS
import numpy as np
from PIL import ImageDraw

S = SP + "/t_home_lines"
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
wifi = [3]                                           # (how strong the WiFi is, 0 to 4: 0, none)
power = [None]                                       # (a handheld's battery: (how full, charging); None: no handheld)
g.wifi_quality = lambda: None if not wifi[0] else wifi[0] * 25
g.wifi_bars = lambda q: wifi[0]
g.is_handheld = lambda: power[0] is not None
g.battery = lambda: power[0]
marks = []                                           # (the WiFi mark asked for: how strong, struck through)
real_marks = HS.wifi_marks
HS.wifi_marks = lambda bars, struck, s: (marks.append((bars, struck)), real_marks(bars, struck, s))[1]
made = []                                            # (each icon made: which app's)
real_icon = HS.draw_line_icon
HS.draw_line_icon = lambda name, size=92: (made.append(name), real_icon(name, size))[1]
said, inked = [], {}                                 # what's said, with which font, where; and the colour it's in
real_text = ImageDraw.ImageDraw.text


def drawn(kept=False):
    """What the home screen says, drawn afresh (kept: its page of apps as it's kept, just what changes drawn)."""
    said.clear(); inked.clear(); marks.clear()
    if not kept:
        m.home_base = (None, None)
    ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: (said.append((str(text), k.get("font"), xy)),
                                                              inked.__setitem__(str(text), k.get("fill")),
                                                              real_text(self, xy, text, *a, **k))[2]
    try:
        m.dirty = True; m.flush()
    finally:
        ImageDraw.ImageDraw.text = real_text
    return [t for t, _, _ in said]


def near(a, b, tol=14):
    return max(abs(x - y) for x, y in zip(a[:3], b[:3])) <= tol


def home(sel=0, style="Lines", wall="Midnight"):
    """The home screen in that look, that app picked: (its picture, what it says)."""
    m.set_setting("home_style", style); m.set_setting("wallpaper", wall)
    m.view = "home"
    m.home_sel = apps.index(sel) if isinstance(sel, str) else sel
    texts = drawn()
    return m.fb.last.convert("RGB"), texts


def share(img, box, colour, tol=24):
    """How much of a part of the picture is about that colour (0 to 1)."""
    part = np.asarray(img.crop(tuple(int(v) for v in box)).convert("RGB")).astype(int)
    return float((np.abs(part - np.array(colour[:3])).max(axis=2) <= tol).mean())


def inked_share(shape):
    """How much of an icon's square is its lines (0 to 1)."""
    return float((np.asarray(shape) > 128).mean())


def labels():
    """The apps' names on the screen, as just drawn, in order (each once: the one picked is drawn over its place)."""
    return list(dict.fromkeys(t for t, f, xy in said if f in NAME_FONTS))


m = g.Media(); m.enter()
SUN = {"code": 2, "is_day": True, "temp": 68, "days": [{"hi": 72, "lo": 55}]}
STORM = {"code": 95, "is_day": True, "temp": 104, "days": [{"hi": 108, "lo": 99}]}
m.weather.data = dict(SUN)
apps = [a for a, _ in m.home_apps()]
F = m.fonts
N = len(apps)
NAME_FONTS = (F["home5_label"], F["home5_label_b"], F["home_label_l"], F["home1_label_bl"])
real_now = time.localtime
A_DAY = time.struct_time((2026, 3, 6, 9, 41, 0, 4, 65, 0))           # (Friday, March 6)
LONGEST = time.struct_time((2026, 9, 30, 22, 48, 0, 2, 273, 0))      # (Wednesday, September 30: no date's longer)


def now_is(t=None):
    """The time the home screen reads (None: the real one again)."""
    time.localtime = real_now if t is None else (lambda *a: real_now(*a) if a else t)


def top():
    """What's said along the top, as just drawn: [(what, its font, where)]."""
    return [(t, f, xy) for t, f, xy in said if xy[1] <= 100]


def panel_of(k, page=0):
    """App k's place on its page: (its panel when it's picked, its icon's square, its name's middle)."""
    cell, at, size, name_at = next((c, a, s, n) for j, c, a, s, n in m.lines_layout(N, page) if j == k)
    return m.lines_panel(cell, at, name_at, size), (at[0], at[1], at[0] + size, at[1] + size), name_at


# ---- the setting ---------------------------------------------------------------------------------------------------
rows = [r[0] for r in m.settings_page_rows("appearance")]
row = m.settings_page_rows("appearance")[rows.index("home_style")]
check(f"Settings > Appearance > Home screen style has Lines, after the others ({row[2]}), Bright to start with",
      row[2] == ["Bright", "Glass", "Cards", "Lines"] and m.home_style() == "Bright")
m.tab = m.tab_index("settings"); m.view = "list"; m.set_page, m.set_sel = m.settings_place("home_style")
m.press("right"); m.press("right"); m.press("right")
check(f"picked there (right, three times): the home screen's that way, and it's kept ({m.setting('home_style')})",
      m.home_style() == "Lines" and json.load(open(g.STATE_FILE))["settings"]["home_style"] == "Lines")
m.go_home()

# ---- its icons: each app's own, drawn in lines, nothing behind them -----------------------------------------------
shapes = {n: real_icon(n, 96) for n in apps}
ink = {n: inked_share(s) for n, s in shapes.items()}
check(f"each app's icon: its own ({len(set(s.tobytes() for s in shapes.values()))} of {N} different), drawn in lines "
      f"(from {min(ink.values()):.0%} to {max(ink.values()):.0%} of its square inked), nothing at its corners",
      len(set(s.tobytes() for s in shapes.values())) == N == 15
      and all(s.size == (96, 96) and s.mode == "L" for s in shapes.values())
      and all(0.05 < v < 0.3 for v in ink.values())
      and all(s.getpixel(xy) == 0 for s in shapes.values() for xy in ((0, 0), (95, 0), (0, 95), (95, 95))))
other = real_icon("Podcasts", 96)
check("...an app it has no icon for: a box with its first letter, not nothing",
      other.tobytes() not in {s.tobytes() for s in shapes.values()} and inked_share(other) > 0.05)

# ---- how many a page: by the screen, the same in every look -------------------------------------------------------
want = {(640, 480): (4, 2), (800, 480): (5, 2), (853, 480): (5, 3), (960, 540): (5, 3), (960, 600): (5, 3),
        (720, 720): (4, 3), (1140, 480): (5, 3), (1280, 540): (5, 3)}
got = {}
for style in ("Lines", "Bright", "Glass", "Cards"):
    m.state["settings"]["home_style"] = style
    for (w, h) in want:
        m.fb.w, m.fb.h = w, h
        got.setdefault(style, {})[(w, h)] = m.page_grid()
del m.fb.w, m.fb.h                                    # (the GPi Case's again)
m.state["settings"]["home_style"] = "Lines"
sizes = {f"{w}x{h}": c * r for (w, h), (c, r) in got["Lines"].items()}
check(f"a page of apps: 8 on the GPi Case's screen, 10 on a wider one, 12 on a square one; on a TV's or a "
      f"monitor's (720p and up, 16:10, ultrawide), all 15 at once, five across in three rows ({sizes}); the same in "
      f"every look", all(page == want for page in got.values()) and len(got) == 4
      and all(8 <= c * r <= 12 or (w >= 850 and (c, r) == (5, 3)) for (w, h), (c, r) in want.items()))

# ---- the GPi Case's: two pages of them -----------------------------------------------------------------------------
made.clear(); m.icons.clear()
img, texts = home(0)
names = labels()
check(f"the GPi Case's: the first 8 apps on the screen, the rest on the next page ({names})",
      names == apps[:8] and m.home_pages(N) == 2 and m.home_columns(N) == 4 and m.home_rows_fit() == 2)
calls = []
real_app = m.lines_app
m.lines_app = lambda *a, **k: (calls.append(a[2]), real_app(*a, **k))[1]
m.home_sel = 1
drawn(kept=True)
del m.lines_app
check(f"...another picked: the page as it's kept, just that app drawn over its place ({calls})", calls == ["TV"])
m.home_sel = 0
drawn()
img = m.fb.last.convert("RGB")
fonts = {t: f for t, f, _ in said}
wall = g.wallpaper("Midnight", (640, 480))
(px0, py0, px1, py1), box0, _ = panel_of(0)
_, box2, _ = panel_of(2)
mid = (py0 + py1) // 2
tint = HS.mix(m.home_tone((py0 + py1) / 2), g.ACCENT, m.LINES_PICK[0])
bare = wall.getpixel((px0 + 10, mid))
check(f"the app picked (Home): a panel round its icon and its name, tinted with the accent ({tint}, the background "
      f"there {bare}: {share(img, (px0, py0, px1, py1), tint, 6):.0%} of it that colour) and edged in it, the "
      f"background's own colour outside it", near(img.getpixel((px0 + 10, mid)), tint, 2)
      and max(abs(a - b) for a, b in zip(tint, bare)) >= 30 and share(img, (px0, py0, px1, py1), tint, 6) > 0.6
      and near(img.getpixel((px0 + 1, mid)), g.ACCENT, 8) and near(img.getpixel((px1 - 2, mid)), g.ACCENT, 8)
      and near(img.getpixel(((px0 + px1) // 2, py0 + 1)), g.ACCENT, 8)
      and img.getpixel((px0 - 3, mid)) == wall.getpixel((px0 - 3, mid))
      and px0 < box0[0] - 12 and box0[2] + 12 < px1 and py0 < box0[1] and box0[3] < py1)
quiet = m.home_quiet((box2[1] + box2[3]) / 2)
check(f"...its icon and its name as bright as the time ({share(img, box0, g.TEXT):.0%} of its square), the name "
      f"bold; the others quiet ({share(img, box2, quiet):.0%}), none of the accent in them",
      share(img, box0, g.TEXT) > 0.08 and share(img, box0, quiet) < 0.04 and fonts["Home"] is F["home5_label_b"]
      and inked["Home"] == g.TEXT and share(img, box2, quiet) > 0.08 and share(img, box2, g.ACCENT) == 0
      and fonts["Music"] is F["home5_label"] and near(inked["Music"], quiet, 8))
other_panel = panel_of(2)[0]
plain = sum(1 for xy in ((other_panel[0] + 10, mid), (other_panel[2] - 10, mid), (box2[0] + 2, box2[1] + 2),
                         (box2[2] - 2, box2[1] + 2), (other_panel[0] + 1, mid))
            if img.getpixel(tuple(int(v) for v in xy)) == wall.getpixel(tuple(int(v) for v in xy)))
check(f"...nothing behind an app that isn't picked (no tile, no card, no panel): the background's own colour round "
      f"its icon ({plain} of 5 places)", plain == 5 and share(img, box2, quiet) < 0.3)


def panel_room(k):
    """App k picked, as drawn: how far its panel's edge is from what's seen of it, (left, right) of its icon's square,
    (above, below) its icon's drawing and its name's letters (a tail under the line apart: the row most of them end
    on)."""
    m.home_sel = k
    drawn()
    pic = np.asarray(m.fb.last.convert("RGB")).astype(int)
    cols, rows = m.page_grid()
    (x0, y0, x1, y1), sq, _ = panel_of(k, k // (cols * rows))
    X0, Y0 = int(x0) - 4, int(y0) - 4
    part = pic[Y0:int(y1) + 5, X0:int(x1) + 5]
    ys, xs = np.where(np.abs(part - np.array(g.ACCENT[:3])).max(axis=2) < 30)
    ex0, ey0, ex1, ey1 = X0 + xs.min(), Y0 + ys.min(), X0 + xs.max() + 1, Y0 + ys.max() + 1
    ys, xs = np.where(np.abs(part - np.array(g.TEXT[:3])).max(axis=2) < 60)
    feet = np.bincount(ys)                             # (the name's letters: the lowest row most of them reach)
    foot = Y0 + max(y for y in range(len(feet)) if feet[y] >= feet[ys.max() - 6:].max() * 0.5) + 1
    return (sq[0] - ex0, ex1 - sq[2]), (Y0 + ys.min() - ey0, ey1 - foot)


rooms = {apps[k]: panel_room(k) for k in range(N)}
across = sorted({a - b for (a, b), _ in rooms.values()})
down = sorted(a - b for _, (a, b) in rooms.values())
check(f"...the panel round the app picked in the middle of it: as far either side of its icon (the differences: "
      f"{across}), as far above its icon's drawing as below its name, by and large (each app's: {down}; "
      f"Home {rooms['Home'][1]})", across == [0] and abs(down[N // 2]) <= 1 and max(map(abs, down)) <= 10)
m.home_sel = 0
drawn()
check("...the buttons along the bottom quiet: no line over them, each in a ring",
      img.getpixel((100, 480 - m.FOOTER + 4)) == wall.getpixel((100, 480 - m.FOOTER + 4))
      and "Open" in texts and "Terminal" in texts and inked["A"] == g.TEXT)
dots_y = 480 - m.FOOTER - m.PAGE_FOOT // 2
dot = [img.getpixel((320 - 9, dots_y)), img.getpixel((320 + 9, dots_y))]
check(f"...a dot for each page under them, this page's in the accent ({dot})",
      near(dot[0], g.ACCENT, 30) and near(dot[1], m.home_quiet(dots_y), 30))
missing = []
for k, name in enumerate(apps):                       # every app's line along the bottom, whichever page it's on
    m.home_sel = k
    if g.HOME_ICONS[name][1] not in drawn():
        missing.append(name)
check(f"...every app's line along the bottom as it's picked (missing: {missing})", not missing)
img, texts = home(8)
names = labels()
xs = {t: xy[0] for t, f, xy in said if f in NAME_FONTS}
dot = [img.getpixel((320 - 9, dots_y)), img.getpixel((320 + 9, dots_y))]
check(f"the second page: the other 7 ({names}), its last row of three in the middle, its dot the one lit",
      names == apps[8:] and abs((xs["Files"] + xs["Settings"]) / 2 - 320) < 1
      and abs((xs["Weather"] + xs["Apps"]) / 2 - 320) < 1 and xs["Files"] > xs["Weather"]
      and near(dot[1], g.ACCENT, 30) and not near(dot[0], g.ACCENT, 60))
home(3); home(0); home(12); home(1)
check(f"its icons: each made once, however often it's drawn and whichever is picked ({len(made)} made)",
      sorted(made) == sorted(apps))

# ---- along the top: the time, the date and the weather, as Glass has them -----------------------------------------
now_is(A_DAY)
glass_img, _ = home(0, style="Glass")
glass = top()
img, texts = home(0)
lines = top()
x1 = 640 - m.HOME_X
sky = (x1 - 52, 21, x1, 73)
check(f"along the top, what Glass has, each where Glass has it: the time, the date under it, the temperature big and "
      f"the weather in words with today's high and low ({[t for t, _, _ in lines]})", lines == glass
      and ("9:41", F["home_clock"], (m.HOME_X - 2, 66)) in lines
      and ("Friday, March 6", F["home_date"], (m.HOME_X, 95)) in lines
      and ("68°", F["wx_temp"], (x1 - 66, 66)) in lines
      and ("Partly cloudy  ·  72° / 55°", F["home_date"], (x1, 95)) in lines)
check("...and the sky, drawn by the temperature as Glass draws it",
      img.crop(sky).tobytes() == glass_img.crop(sky).tobytes() != wall.crop(sky).tobytes())
date_end = m.HOME_X + ImageDraw.Draw(img).textlength("Friday, March 6", font=F["home_date"])
lit = share(img, (date_end + m.LINES_GAP, m.LINES_MARKS - 9, date_end + m.LINES_GAP + 20, m.LINES_MARKS + 8),
            g.INK["light"]["date"], 40)
check(f"...the WiFi small by the date, as strong as it is ({marks}, {lit:.0%} of its place lit); no battery (this "
      f"isn't a handheld)", marks == [(3, False)] and lit > 0.1
      and m.home_head[1] == date_end + m.LINES_GAP + HS.WIFI_SIZE[0] and not any(t.endswith("%") for t in texts))

# ---- the WiFi and a handheld's battery, in the room the weather leaves ---------------------------------------------
wifi[0] = 0
img, texts = home(0)
check(f"no WiFi: its mark struck through ({marks})", marks == [(0, True)])
wifi[0], power[0] = 4, (82, False)
img, texts = home(0)
full = inked.get("82%")
where = next((xy for t, f, xy in said if t == "82%"), None)
power[0] = (9, False)
img, texts = home(0)
check(f"a handheld's battery: how full it is, by the WiFi ({marks}, {where}); nearly flat, in the colour for what's "
      f"wrong", full is not None and near(full, g.BODY, 6) and marks == [(4, False)] and where[1] == m.LINES_MARKS
      and where[0] > date_end + m.LINES_GAP + 20 and inked.get("9%") == m.lines_warn() and m.lines_warn() == g.WARN
      and "Partly cloudy  ·  72° / 55°" in texts)
now_is(LONGEST)
power[0] = (100, False)
m.weather.data = dict(STORM)
img, texts = home(0)
long_end = m.HOME_X + ImageDraw.Draw(img).textlength("Wednesday, September 30", font=F["home_date"])
storm_at = x1 - ImageDraw.Draw(img).textlength("Thunderstorm  ·  108° / 99°", font=F["home_date"])
end, drew = m.home_head[1], list(marks)
_, glass_texts = home(0, style="Glass")
check(f"the longest date and a long line of weather: the weather's said whole, as Glass says it; the WiFi and the "
      f"battery fit by the date, its percent left out (they end at {end:.0f}, the weather starts at {storm_at:.0f})",
      "Thunderstorm  ·  108° / 99°" in texts and "Thunderstorm  ·  108° / 99°" in glass_texts
      and "100%" not in texts and drew == [(4, False)]
      and end == long_end + 2 * m.LINES_GAP + 20 + 29 <= storm_at - 20)
m.weather.data = dict(SUN)
img, texts = home(0)
check("...a shorter line of weather: room for its percent too", "100%" in texts
      and "Partly cloudy  ·  72° / 55°" in texts)
now_is(A_DAY)
power[0] = None
img, texts = home(0)
place = m.state["settings"].pop("location")
none = drawn()
m.state["settings"]["location"] = place
check("no handheld: no battery; the weather with a place, none without",
      not any(t.endswith("%") for t in texts) and "68°" in texts and "68°" not in none and marks == [(4, False)])
now_is()

# ---- the buttons: on past a page's edge, and L R ------------------------------------------------------------------
def press(*buttons):
    out = []
    for b in buttons:
        m.press(b)
        out.append(apps[m.home_sel % N])
    return out


m.home_sel = 6
went = press("right", "right", "right", "left", "left")
check(f"▶ from a page's last app: the next page's first; ◀ back ({went})",
      went == ["Games", "Weather", "Finance", "Weather", "Games"])
m.home_sel = N - 1
went = press("right", "left")
check(f"...and round, from the last to the first ({went})", went == ["Home", "Settings"])
m.home_sel = apps.index("Games")
went = press("down", "down", "down", "up", "up", "up", "up")
check(f"▼ from a page's last row: the next page's first row, under it; ▲ back; no further at either end ({went})",
      went == ["Apps", "Settings", "Settings", "Bot", "Videos", "Music", "Music"])
m.home_sel = apps.index("Music")
went = press("r", "r", "l")
m.home_sel = apps.index("Games")
went += press("r")
check(f"R: the next page, the app in the same place picked (its last, where it has fewer); round to the first; L "
      f"back ({went})", went == ["Bot", "Music", "Bot", "Settings"])
game = {"host": "Kitchen", "title": "Super Mario World", "system": "snes", "with": "", "watchers": 0,
        "watch": True, "join": False, "url": "http://192.168.1.31:8080"}
m.lobby_now = lambda: (game, 2)
m.home_sel, m.lobby_pick = 0, 0
went = press("r")
check(f"...with two of your others playing games: L R go through them, as ever ({went}, {m.lobby_pick})",
      went == ["Home"] and m.lobby_pick == 1)
m.lobby_now = lambda: (game, 1)
went = press("r")
texts = drawn()
taps = [w for _, w in m.taps if w[0] == "keys"]
check(f"...with one: they turn the page ({went}); its game top right in the weather's place, a tap on it watches it",
      went == ["Weather"] and "Kitchen is playing" in texts and "Super Mario World" in texts
      and "68°" not in texts and ("keys", "x") in taps and "Watch" in texts)
del m.lobby_now

# ---- taps, and a finger swept across ---------------------------------------------------------------------------------
def touch(cmd, **kw):
    """As app.handle does: the buttons it stands for, pressed (then the screen drawn, as the main loop would)."""
    names, out = m.web_touch(dict(kw, cmd=cmd))
    for n in names:
        m.press(n)
    m.flush()
    return names


def spot(what):
    (x0, y0, x1, y1) = next(box for box, w in m.taps if w == what)
    return {"x": (x0 + x1) / 2 / m.fb.w, "y": (y0 + y1) / 2 / m.fb.h}


img, texts = home(1)
tiles = [w[3] for _, w in m.taps if w[:3] == ("sel", "attr", "home_sel")]
pages = [w[1] for _, w in m.taps if w[0] == "home_page"]
check(f"taps: each app on the page ({tiles}), and each page's dot ({pages})",
      tiles == list(range(8)) and pages == [0, 1] and m.taps_now() == m.taps)
names = touch("tap", **spot(("home_page", 1)))
check(f"a tap on the other page's dot: that page, the app in the same place picked, nothing opened "
      f"({apps[m.home_sel]}, {names})", names == [] and apps[m.home_sel] == "Finance" and m.view == "home")
names = touch("swipe", x=0.3, y=0.02)
back = apps[m.home_sel]
names += touch("swipe", x=-0.3, y=0.02)
check(f"a finger swept across: the page before comes in, or the next ({back}, then {apps[m.home_sel]}; no buttons: "
      f"{names})", back == "TV" and apps[m.home_sel] == "Finance" and names == [])
names = touch("tap", **spot(("sel", "attr", "home_sel", apps.index("Bot"))))
check(f"a tap on an app: picked and opened, in one ({names}, {m.where_text()})", names == ["a"] and m.view == "list"
      and m.where_text() == "Bot")
m.go_home()
check(f"...B: back on its page, it picked ({apps[m.home_sel]})", m.view == "home" and apps[m.home_sel] == "Bot")

# ---- what's playing: top right for a few seconds, and a dot by its app ----------------------------------------------
radio = {"key": "r1", "title": "Jazz Radio", "kind": "radio", "src": "http://192.168.1.20:8000/jazz", "sub": ""}
m.spawn = lambda args, target: (setattr(m, "proc", type("P", (), {"poll": lambda self: None, "stdin": io.StringIO(),
                                                                  "wait": lambda self, timeout=None: 0,
                                                                  "kill": lambda self: None})()),
                                setattr(m, "started", time.monotonic()))
m.play([radio], 0, show=False)
m.meta["song"] = "Take Five"
m.pop_now()
img, texts = home(0)
x, y = next(xy for t, f, xy in said if t == "Radio")
left = x - ImageDraw.Draw(img).textlength("Radio", font=F["home5_label"]) / 2
check(f"what's playing: top right in the weather's place, START said ({[t for t in texts if 'adio' in t]}), a dot by "
      f"its app's name, in the accent", "On the radio" in texts and "Jazz Radio" in texts and "Take Five" in texts
      and "Now playing" in texts and "68°" not in texts and near(inked["On the radio"], g.ACCENT, 6)
      and near(img.getpixel((int(left - 10), int(y))), g.ACCENT, 40))
m.np_until = 0.0
img, texts = home(0)
check("...and goes: the weather again, the dot staying while it plays", "On the radio" not in texts
      and "Now playing" not in texts and "68°" in texts and near(img.getpixel((int(left - 10), int(y))), g.ACCENT, 40))
m.stop()
img, texts = home(0)
check("...stopped: no dot", img.getpixel((int(left - 10), int(y))) == wall.getpixel((int(left - 10), int(y))))

# ---- the backgrounds: in the ink each needs ------------------------------------------------------------------------
img, texts = home("Photos", wall="Candy")
clock = next(t for t, f, _ in said if f is F["home_clock"])
(px0, py0, px1, py1), box, _ = panel_of(apps.index("Photos"))
mid = (py0 + py1) // 2
white = share(img, box, (255, 255, 255), 10)
check(f"over a strong colour (Candy): the time white, a soft shadow under it; the app picked on a lighter panel "
      f"edged in white, its icon white too ({white:.0%})", inked[clock] == (255, 255, 255) and texts.count(clock) == 2
      and white > 0.08 and inked["Photos"][0] > 240 and near(img.getpixel((px0 + 1, mid)), (255, 255, 255), 8)
      and sum(img.getpixel((px0 + 10, mid))) > sum(m.home_tone(mid)) + 60)
img, texts = home("Photos", wall="Peach")
clock = next(t for t, f, _ in said if f is F["home_clock"])
dark = share(img, box, g.INK["dark"]["text"], 24)
check(f"over a pale one (Peach): the time and the names dark, said once; the app picked on a panel edged in a darker "
      f"accent, its icon dark ({dark:.0%})", max(inked[clock]) < 110 and texts.count(clock) == 1
      and max(inked["Photos"]) < 110 and max(inked["Music"]) < 200 and dark > 0.08 and sum(m.home_accent()) < 400
      and near(img.getpixel((px0 + 1, mid)), m.home_accent(), 8)
      and sum(img.getpixel((px0 + 10, mid))) < sum(m.home_tone(mid)) - 40)
m.set_setting("wallpaper", "Midnight")

# ---- a TV: all 15 at once, drawn as finely as it is ---------------------------------------------------------------
m.fb.w, m.fb.h, m.fb.s = 960, 540, 2
m.fine_scale()
m.set_setting("home_style", "Lines"); m.view = "home"; m.home_sel = 0
texts = drawn()
pic = m.fb.last
places = m.lines_layout(N, 0)
dots = [w for box, w in m.taps if w[0] == "home_page"]
check(f"a TV (1080p, its menus 960 x 540): all {len(places)} apps on the one page, five across in three "
      f"rows ({m.page_grid()}), no dots for pages ({dots}), drawn twice as finely ({getattr(pic, 's', 1)} x: "
      f"{getattr(getattr(pic, 'pic', pic), 'size', None)})",
      len(places) == N == 15 and m.page_grid() == (5, 3) and m.home_pages(N) == 1 and not dots
      and getattr(pic, "s", 1) == 2 and pic.pic.size == (1920, 1080) and all(a in texts for a in apps)
      and all(0 < c[0] and c[2] < 960 for _, c, _, _, _ in places))
m.home_sel = 12
drawn()
went = press("down", "right", "right", "up", "l", "r")
foot = max(panel_of(k)[0][3] for k in range(N))
check(f"...▼ from the last row stays there, ▶ along it, ▲ back up a row, L and R stay on the page ({went}); every "
      f"panel clear of the buttons along the bottom ({foot} of {540 - m.FOOTER})",
      went == ["Files", "System", "Settings", "Finance", "Finance", "Finance"] and foot <= 540 - m.FOOTER)
del m.fb.w, m.fb.h, m.fb.s
m.fine_scale()

# ---- a 1.69 inch LCD: 4 at a time, or 6 on its side, all of it bigger ----------------------------------------------
m.lcd_screen = lambda: True
m.fb.w, m.fb.h = 480, 560
m.home_sel = 0
texts = drawn()
names = labels()
upright = (m.page_grid(), m.home_pages(N), m.lines_layout(N, 0)[0][3])
m.fb.w, m.fb.h = 560, 480
drawn()
side = (m.page_grid(), m.home_pages(N))
check(f"a 1.69 inch LCD: 4 apps at a time ({names}), 6 on its side ({side}), their icons and names bigger "
      f"({upright[2]} px), the weather there too, no terminal to go to", upright[:2] == ((2, 2), 4)
      and side == ((3, 2), 3) and names == apps[:4] and upright[2] > 100 and "68°" in texts
      and "Terminal" not in texts and "Open" in texts)
del m.lcd_screen, m.fb.w, m.fb.h

# ---- no screen at all (worked from the web page): its buttons still go from app to app, by the GPi Case's pages ------
screen, m.fb = m.fb, None
m.home_sel = 7
went = press("right", "down", "l", "up")
m.fb = screen
check(f"no screen: ▶ ▼ L ▲ still go through the apps, 8 a page ({went})",
      went == ["Weather", "Files", "Camera", "Home"])

# ---- the other looks: a page of apps at a time too ------------------------------------------------------------------
for style in ("Bright", "Glass", "Cards"):
    img, texts = home(0, style=style)
    went = press("r", "l")
    names = touch("swipe", x=-0.3, y=0.02)
    check(f"{style}: a page of apps at a time too, the same 8 on the GPi Case's screen; L R and a finger swept "
          f"across turn it ({m.page_grid()}, {went}, then {apps[m.home_sel]})", m.page_grid() == (4, 2)
          and all(a in texts for a in apps[:8]) and not any(a in texts for a in apps[8:])
          and went == ["Weather", "Home"] and names == [] and apps[m.home_sel] == "Weather")

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED", flush=True)
os._exit(0)
