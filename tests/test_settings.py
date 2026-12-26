import io, os, sys, time, shutil, json, math, urllib.parse
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
from PIL import Image, ImageDraw

S = SP + "/t16"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Pictures")
im = Image.new("RGB", (1600, 1000), (30, 80, 120))
dd = ImageDraw.Draw(im)
for k in range(0, 1000, 8):
    dd.line((0, k, 1600, k), fill=(30 + k // 12, 80 + k // 20, 140 - k // 12))
dd.polygon([(0, 800), (400, 420), (800, 760), (1200, 380), (1600, 700), (1600, 1000), (0, 1000)], fill=(40, 60, 50))
im.save(HOME + "/Pictures/mountains.jpg")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for key in ("files", "dirs"):
        if key in t:
            t[key] = [x.replace("/home/*", HOME) for x in t[key]]
import gk_static; gk_static.use_home(g, HOME)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "1", "returncode": 0})()
calls = []


def fake_json(url):
    calls.append(url)
    u = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qs(u.query)
    if "geocoding-api" in url:
        name = q["name"][0].lower()
        if "nowhere" in name:
            return {}
        return {"results": [
            {"name": "Portland", "admin1": "Oregon", "country_code": "US", "latitude": 45.5152, "longitude": -122.6784},
            {"name": "Portland", "admin1": "Texas", "country_code": "US", "latitude": 27.88, "longitude": -97.32},
            {"name": "Portland Vale", "admin1": "Victoria", "country_code": "AU", "latitude": -38.34, "longitude": 141.6}]}
    if "ipapi.co" in url:
        return {"latitude": 39.7392, "longitude": -104.9903, "city": "Denver", "region": "Colorado", "country_code": "US"}
    if "api.open-meteo.com" in url:
        f = q.get("temperature_unit", ["c"])[0] == "fahrenheit"
        c2 = (lambda v: v) if not f else (lambda v: v * 9 / 5 + 32)
        base = time.strftime("%Y-%m-%dT%H")
        t0 = time.mktime(time.strptime(base, "%Y-%m-%dT%H"))
        times = [time.strftime("%Y-%m-%dT%H:%M", time.localtime(t0 + h * 3600)) for h in range(-2, 30)]
        codes = [0, 1, 2, 3, 61, 63, 80, 95, 2, 1, 0, 0] * 3
        return {"current": {"time": base + ":30", "temperature_2m": c2(21.7), "apparent_temperature": c2(20.9),
                            "relative_humidity_2m": 64, "weather_code": 2, "wind_speed_10m": 9.4,
                            "wind_direction_10m": 250, "is_day": 1, "precipitation": 0},
                "hourly": {"time": times, "temperature_2m": [c2(21 - abs(h - 3) * 0.8) for h in range(32)],
                           "weather_code": codes[:32], "precipitation_probability": [10] * 32,
                           "is_day": [1 if 6 <= (int(t[11:13])) < 19 else 0 for t in times]},
                "daily": {"time": [time.strftime("%Y-%m-%d", time.localtime(time.time() + 86400 * i)) for i in range(7)],
                          "weather_code": [2, 61, 95, 3, 0, 71, 45],
                          "temperature_2m_max": [c2(v) for v in (24, 19, 17, 20, 26, 3, 15)],
                          "temperature_2m_min": [c2(v) for v in (15, 13, 12, 13, 16, -4, 9)],
                          "sunrise": ["2026-10-11T06:52"] * 7, "sunset": ["2026-10-11T18:21"] * 7,
                          "precipitation_probability_max": [10, 70, 90, 20, 0, 40, 10]}}
    if "api.weather.gov/points" in url:
        return {"properties": {"forecast": "https://api.weather.gov/gridpoints/SGX/57,14/forecast"}}
    if "api.weather.gov/gridpoints" in url:
        return {"properties": {"periods": [
            {"name": "Tonight", "detailedForecast": "Partly cloudy, with a low around 59. West wind around 5 mph becoming light and variable."},
            {"name": "Monday", "detailedForecast": "A chance of showers after 11am. Mostly cloudy, with a high near 66. Chance of precipitation is 40%."},
            {"name": "Monday Night", "detailedForecast": "Showers likely. Cloudy, with a low around 57."},
            {"name": "Tuesday", "detailedForecast": "Thunderstorms possible. Mostly cloudy, with a high near 63."}]}}
    raise OSError("offline: " + url)


g.fetch_json = fake_json
g.urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))
shots = {}


class FB:
    w, h = 640, 480
    last = None
    def show(self, img): FB.last = img.copy()
    def close(self): pass


g.Framebuffer = FB


def snap(name):
    m.dirty = True; m.flush(); shots[name] = FB.last


def wait_for(c, t=8):
    e = time.time() + t
    while time.time() < e:
        if c(): return True
        time.sleep(0.05)
    return False


m = g.Media()
m.enter()
print("apps:", [a[0] for a in m.home_apps()])
snap("home_plain")

def open_app(name):
    m.home_sel = [a[0] for a in m.home_apps()].index(name); m.press("a")

# Settings: its first page, with Appearance and Screen on it, each a page of settings of its own
def keys():
    return [k for k, _, _ in m.settings_rows()]

open_app("Settings")
m.airplay_can = lambda: False
root = keys()
print("Settings:", [label for _, label, _ in m.settings_rows()])
assert m.set_page == "root" and root[:5] == ["wifi", "bluetooth", "appearance", "display", "clock"], root
moved = {"wallpaper", "home_style", "accent", "look", "app_full", "screen", "resolution", "turn", "oled", "eink",
         "hat_flip"}
assert not moved & set(root), root                       # (theirs are on the two pages, and only there)
assert root == [k for k, _, _ in g.SETTINGS if k not in ("airplay", "buttons")] and len(root) == len(set(root))
                                                         # (Buttons: a handheld's that has some to spare, test_buttons)
m.airplay_can = lambda: True                             # (AirPlay's there once Shairport Sync is: setup.sh puts it in)
assert keys() == [k for k, _, _ in g.SETTINGS if k != "buttons"]
assert "AirPlay" in [label for _, label, _ in m.settings_rows()]
m.airplay_can = lambda: False
assert dict((k, label) for k, label, _ in g.SETTINGS)["homeassistant"] == "Home Assistant"
m.set_sel = root.index("appearance")
snap("settings")
m.press("right"); m.press("left")                        # (◀▶ on a page's row: nothing of its own to change)
assert m.set_page == "root" and keys()[m.set_sel] == "appearance" and m.setting("wallpaper") == "Midnight"
m.press("a")                                             # A: its page, on the first of its settings
assert (m.set_page, m.set_sel) == ("appearance", 0), (m.set_page, m.set_sel)
assert [label for _, label, _ in m.settings_rows()] == ["Background", "Home screen style", "Accent color", "App pages",
                                                        "Full screen apps"], m.settings_rows()
snap("settings_appearance")
m.press("right"); print("background:", m.setting("wallpaper"))      # Dusk
assert m.setting("wallpaper") == "Dusk"
m.press("down"); m.press("down"); assert keys()[m.set_sel] == "accent"
m.press("right"); print("accent:", m.setting("accent"), g.ACCENT)
assert m.setting("accent") == [a for a, _ in g.ACCENTS][1]
# Accent color's last choice, Custom: your own colour, from three sliders under it (red, green, blue)
import pitato.theme as TH
m.press("left"); m.press("left")                         # (Blue, then round to the last: Custom)
labels = [label for _, label, _ in m.settings_rows()]
print("custom:", m.setting("accent"), m.setting("accent_rgb"), TH.ACCENT, labels)
assert m.setting("accent") == "Custom" and m.setting("accent_rgb") == "96,170,228" and TH.ACCENT == (96, 170, 228)
assert labels == ["Background", "Home screen style", "Accent color", "Red", "Green", "Blue", "App pages",
                  "Full screen apps"], labels             # (it starts as the one you had: Blue's red, green and blue)
m.press("down"); assert keys()[m.set_sel] == "accent_r"
m.press("right"); m.press("right"); m.press("right", repeat=True)   # (◀▶ move it; held, on and on)
assert m.setting("accent_rgb") == "111,170,228" and TH.ACCENT == (111, 170, 228), m.setting("accent_rgb")
for _ in range(30):
    m.press("left", repeat=True)
assert m.setting("accent_rgb") == "0,170,228", m.setting("accent_rgb")   # (and no further than 0)
m.press("down"); m.press("down")
for _ in range(10):
    m.press("right", repeat=True)
assert m.setting("accent_rgb") == "0,170,255" and TH.ACCENT == (0, 170, 255), m.setting("accent_rgb")   # (nor 255)
m.press("a")                                             # (A on a slider: nothing)
assert m.setting("accent_rgb") == "0,170,255"
snap("settings_custom")
TH.set_custom((255, 240, 120))                           # (a light one, on a light page: darker, to read)
light = TH.accent_for("Custom", "Light")
seen = 0.299 * light[0] + 0.587 * light[1] + 0.114 * light[2]
assert seen <= TH.LIGHT_INK + 0.5 and light[0] > light[1] > light[2] and TH.accent_for("Custom", "Dark") == (255, 240,
                                                                                                             120), light
assert TH.accent_for("Custom", "Light") != TH.accent_for("Blue", "Light")
TH.set_custom((0, 170, 255))
assert m.accent_shared() == "Blue", m.accent_shared()    # (your others: the named one nearest it)
m.set_setting("accent_rgb", "150,120,225")
assert m.accent_shared() == "Purple" and TH.ACCENT == (150, 120, 225)
m.set_sel = keys().index("accent")
m.press("left")                                          # (back to a named one: no sliders, Custom's colour kept)
assert m.setting("accent") == "White" and "accent_r" not in keys() and m.setting("accent_rgb") == "150,120,225"
assert m.accent_shared() == "White"
m.press("right")
assert m.setting("accent") == "Custom" and TH.ACCENT == (150, 120, 225)   # (Custom again: as it was left)
m.settings_pick("accent", [a for a, _ in g.ACCENTS][1])
assert m.setting("accent") == [a for a, _ in g.ACCENTS][1] and "accent_r" not in keys()
m.press("up"); m.press("up"); m.press("up")              # (round the top: the last of them)
assert keys()[m.set_sel] == "app_full"
m.press("b")                                             # B: Settings' first page again, on Appearance
assert m.set_page == "root" and keys()[m.set_sel] == "appearance" and m.view == "list", (m.set_page, m.set_sel)
m.press("down"); assert keys()[m.set_sel] == "display"
m.press("a")
shown = [label for _, label, _ in m.settings_rows()]
print("Screen:", shown)
assert (m.set_page, m.set_sel) == ("display", 0) and shown[0] == "Video size", (m.set_page, shown)
assert set(keys()) <= {"screen", "resolution", "turn"}, keys()   # (no Pi here: no OLED, and no e-ink)
assert keys() == [k for k, _, _ in g.SETTINGS_PAGES["display"] if k in keys()]                      # (in their order)
m.press("right"); print("video size:", m.setting("screen"))
assert m.setting("screen") == g.SCREEN_MODES[1]
snap("settings_screen")
m.press("left"); assert m.setting("screen") == g.SCREEN_MODES[0]
m.press("l"); other = g.LIBRARY[m.tab]["name"]; m.press("r")   # (L and R: the tabs, as everywhere; back on the page)
assert other != "Settings" and g.LIBRARY[m.tab]["name"] == "Settings" and m.set_page == "display", (other, m.set_page)
m.press("b")
assert m.set_page == "root" and keys()[m.set_sel] == "display", (m.set_page, m.set_sel)
m.press("down"); assert keys()[m.set_sel] == "clock"
m.press("right"); print("clock:", m.setting("clock"))
assert m.setting("clock") == "24-hour"
snap("settings_changed")
m.press("b"); print("B ->", m.view); snap("home_dusk_24h")
assert m.view == "home", m.view
# ...left for the home screen from one of the pages (another tab's B): Settings opens on its first page, on that row
open_app("Settings")
m.set_sel = keys().index("appearance"); m.press("a"); m.press("down"); m.press("down")
m.press("l"); m.press("b")
assert m.view == "home" and m.set_page == "root", (m.view, m.set_page)
open_app("Settings")
assert m.set_page == "root" and keys()[m.set_sel] == "appearance", (m.set_page, m.set_sel)
m.press("b")

# location: Weather's settings (START), a town typed with the d-pad keyboard
assert "location" not in [k for k, _, _ in g.SETTINGS] and "units" not in [k for k, _, _ in g.SETTINGS]
open_app("Weather")
m.press("start"); m.press("a")
print("page:", m.wx_menu, [r[1] for r in m.wx_rows()])
m.press("down"); m.press("a")
print("view:", m.view, m.kb["title"])
for word in ("port", " ", "land"):
    for ch in word:
        if ch == " ":
            m.press("y"); continue
        r = next(i for i, row in enumerate(g.KEY_ROWS) if ch in row)
        m.kb["r"], m.kb["c"] = r, g.KEY_ROWS[r].index(ch)
        m.press("a")
snap("keyboard")
print("typed:", repr(m.kb["text"]))
m.press("start")
assert wait_for(lambda: m.loc_results)
print("results:", [r[1] for r in m.wx_rows()][2:])
snap("location_results")
m.press("a")                                       # first result is picked already
print("location:", m.setting("location"))
assert wait_for(lambda: m.weather.data and not m.weather.busy)
print("weather:", m.weather.data["temp"], m.weather.data["units"], "| nws:", len(m.weather.nws))

# Find me
m.press("a"); m.press("a")                         # (Weather's settings: Location, then Find me)
assert wait_for(lambda: m.setting("location")["name"] == "Denver" and m.wx_menu == "menu")
m.press("b"); m.press("b")                         # (the settings closed, then home)
assert m.view == "home", m.view
print("found:", g.place_text(m.setting("location")))
# back to Portland
m.set_setting("location", {"name": "Portland", "admin": "Oregon", "country": "US", "lat": 45.5152, "lon": -122.6784})
m.weather_changed(); assert wait_for(lambda: m.weather.data and not m.weather.busy)

# background: A on its row opens a page of them all, a little picture each; A there uses one
open_app("Settings")
m.set_page, m.set_sel = m.settings_place("wallpaper")
assert (m.set_page, m.set_sel) == ("appearance", 0), (m.set_page, m.set_sel)   # (Settings > Appearance: its first)
m.press("a")
assert m.set_page == "wallpaper" and g.WALLPAPERS[m.set_sel] == m.setting("wallpaper") == "Dusk", (m.set_page, m.set_sel)
snap("settings_backgrounds")
m.press("down"); m.press("a")                      # (the one under it: Candy, a bright one)
print("background, from the page:", m.setting("wallpaper"))
assert m.setting("wallpaper") == "Candy" == g.WALLPAPERS[m.set_sel] and m.set_page == "wallpaper", m.setting("wallpaper")
for _ in range(len(g.WALLPAPERS)):                 # (round them all with ▶, and back where it was)
    m.press("right")
assert g.WALLPAPERS[m.set_sel] == "Candy" and m.setting("wallpaper") == "Candy"   # (looking doesn't change it)
m.press("up"); m.press("up"); assert g.WALLPAPERS[m.set_sel] == "Dusk"             # (the top row: no further up)
for _ in range(5):
    m.press("down")
assert m.set_sel // 5 == (len(g.WALLPAPERS) - 1) // 5                              # (the last row: no further down)
# ...a picture of yours: the last of them, picked in Photos
m.set_sel = g.WALLPAPERS.index("Picture")
snap("settings_backgrounds_picture")
m.press("a"); print("picking:", m.picking, g.LIBRARY[m.tab]["name"], m.list_hints())
assert m.picking == "wallpaper" and g.LIBRARY[m.tab]["name"] == "Photos" and m.setting("wallpaper") == "Candy"
m.press("a"); print("after pick:", g.LIBRARY[m.tab]["name"], m.setting("wallpaper"), os.path.basename(m.setting("picture")))
assert (g.LIBRARY[m.tab]["name"], m.setting("wallpaper"), os.path.basename(m.setting("picture")), m.picking) \
    == ("Settings", "Picture", "mountains.jpg", None)
assert m.set_page == "wallpaper" and g.WALLPAPERS[m.set_sel] == "Picture"          # (back on the page, yours on it)
snap("settings_picture")
m.press("b")
assert m.set_page == "appearance" and m.settings_rows()[m.set_sel][0] == "wallpaper"   # (B: back on its row there)
m.press("right"); assert m.setting("wallpaper") == "Midnight"                      # (▶ on the row, as ever: the next)
m.press("left"); assert m.setting("wallpaper") == "Picture"
m.press("b"); assert m.set_page == "root" and keys()[m.set_sel] == "appearance"    # (B: Settings' first page)
m.press("b"); assert m.view == "home", m.view
snap("home_picture")

# Weather app
m.set_setting("clock", "12-hour")
m.set_setting("wallpaper", "Aurora")
snap("home_aurora")
open_app("Weather")
snap("weather_now")
m.press("right"); snap("weather_week")
m.press("right"); snap("weather_words")
m.press("right"); print("pages wrap to:", m.wx_pages()[m.wx_page])
# Celsius
m.press("start"); m.press("down"); m.press("right"); m.press("start")   # (Weather's settings: Temperature)
assert wait_for(lambda: m.weather.data and m.weather.data["units"] == "C" and not m.weather.busy)
print("units:", m.setting("units"), m.weather.data["temp"])
snap("weather_c")
# no location
m.set_setting("location", None); m.weather.reset(); snap("weather_none")
m.press("a"); assert wait_for(lambda: m.setting("location") and m.setting("location")["name"] == "Denver")
print("Find me from Weather:", g.place_text(m.setting("location")))
# saved and loaded again
m.save_state()
m2 = g.Media(); print("reloaded:", m2.setting("units"), m2.setting("wallpaper"), m2.setting("accent"),
                      g.place_text(m2.setting("location")), "| boot to home:", m2.boot_media)

# all wallpapers
sheet = Image.new("RGB", (5 * 170 + 10, -(-len(g.WALLPAPERS) // 5) * 130 + 10), (80, 80, 80))
for k, name in enumerate(g.WALLPAPERS):
    w = g.wallpaper(name, (640, 480), HOME + "/Pictures/mountains.jpg").resize((160, 120))
    assert w.size == (160, 120) and w.mode == "RGB", name
    sheet.paste(w, (10 + (k % 5) * 170, 10 + (k // 5) * 130))
sheet.save(SP + "/out/wallpapers.png")

W, H = 640, 480
order = ["home_plain", "settings", "settings_appearance", "settings_screen", "settings_changed", "home_dusk_24h",
         "keyboard", "location_results",
         "settings_backgrounds", "settings_backgrounds_picture", "settings_picture", "home_picture", "home_aurora",
         "weather_now", "weather_week", "weather_words", "weather_c", "weather_none"]
cols = 2
rows = (len(order) + 1) // 2
out = Image.new("RGB", (W * cols + 10, (H + 10) * rows - 10), (80, 80, 80))
for k, name in enumerate(order):
    out.paste(shots[name], ((k % 2) * (W + 10), (k // 2) * (H + 10)))
out.save(SP + "/out/settings_weather.png")
print("done")

print("ALL OK")   # (got here: every assert above held)
