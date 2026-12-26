"""Apps' list, and what its worlds to watch share, in media mode. The world tried here is one only the tests have
(toy_world.py), in a box with its numbers beside it: the page any world can have. Apps' icon on the home screen; the
list as it is: no Group chat (it's one of the Bot's pages now, and opens there, asked for by its name), and no Band,
Fish Tank, Game of Life, Mandelbrot Set, Rock Paper Scissors or The Cookie any more, nor Rotten in Games, in the list
or behind it (asked for by name, they're not there; and what a Pietato that still has a Fish Tank says of its fish is
nothing to this one). Then a world opened from the list: its frames (mostly just its box), the box's round corners, A
pauses it, X pokes it, Y starts it again, START's options (each changes, and is kept; nothing's drawn meanwhile; R and L
from there), a notice over it, full screen (kept, its card's buttons, off from the card, back at once the next time),
for every one of them, each waiting while you're elsewhere, B back, and saved options that are broken."""
import os, shutil, sys
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import json  # noqa: E402
import pietato_all as g
import toy_world
S = SP + "/tsims"
shutil.rmtree(S, ignore_errors=True); os.makedirs(S + "/home/u")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.home_dir = lambda: S + "/home/u"
g.wifi_quality = lambda: 62.0
g.cpu_temp = lambda: 48.0
toy = toy_world.put_in(g)            # (a world in a box, for the page worlds share)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


# ---- in media mode: every sim -----------------------------------------------------------------------------
class FB:
    w, h, same = 640, 480, True
    count = 0

    def __init__(self):
        self.parts, self.wholes, self.last = [], 0, None
        self.frames = 0

    def show(self, img):
        self.last = img.copy(); self.wholes += 1; FB.count += 1; self.frames = FB.count

    def show_part(self, img, box):
        self.last = img.copy(); self.parts.append(tuple(box)); FB.count += 1; self.frames = FB.count

    def close(self):
        pass


fake = [1000.0]
g.time.monotonic = lambda: fake[0]
m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
m.status_sig = m.status_signature()


def frames(secs, step=0.05):
    n = 0
    end = fake[0] + secs
    while fake[0] < end - 1e-9:
        fake[0] += step
        m.tick()
        if m.dirty:
            n += 1
        m.flush()
    return n


apps = [a for a, _ in m.home_apps()]
check(f"Apps' icon on the home screen, by the Bot ({len(apps)} icons)",
      apps[apps.index("Bot") + 1] == "Apps" and len(apps) == 15)
icon = g.draw_icon("Apps")
check("...a sun, an orbit and three bodies on it", icon.size == (84, 84)
      and len(set(icon.tobytes()[i:i + 4] for i in range(0, 84 * 84 * 4, 4))) > 200)
m.view = "home"
m.home_sel = apps.index("Apps")
m.dirty = True; m.flush()
m.press("a")
SIMI = m.tab
corner = (g.SIM_BOX[0], g.SIM_BOX[1])
SHOWN = [it["title"] for it in m.tab_items()]
check(f"A opens Apps: its list, all of them ({len(SHOWN) - 1}); no LED backlight (the web page's Library has it)",
      m.tab_type() == "group" and g.LIBRARY[m.tab]["name"] == "Apps"
      and SHOWN == g.LIBRARY[SIMI]["children"] and "LED backlight" not in SHOWN)
rows = [(it["title"], it.get("icon")) for it in m.tab_items() if it["title"] != toy]
check(f"...the Sequencer after the Clock (no Group chat: it's the Bot's), each with its badge: {rows[:6]}", rows == [
    ("Clock", "TIME"), ("Sequencer", "BEAT"), ("Konami code", "CHEAT"), ("cmatrix", "CODE"), ("hollywood", "HACK"),
    ("nyancat", "NYAN"), ("cacafire", "HEAT"), ("htop", "PROC")]
      and not [t for t in g.LIBRARY if t["name"] == "Group chat"])
gone = ("Band", "Fish Tank", "Fortune Cookie", "Game of Life", "Mandelbrot Set", "Notes", "Rock Paper Scissors",
        "Rotten", "The Cookie", "Web")
check(f"...none of what's been taken out ({', '.join(gone)}): not in the list, not among the apps, nothing of theirs "
      f"behind it ({sorted(g.SIMS)})",
      not [n for n in gone if n in SHOWN or any(t["name"] == n for t in g.LIBRARY)]
      and not {"band", "cookie", "fish", "fortune", "life", "mandel", "notes", "rotten", "rps"} & set(g.SIMS)
      and not [n for n in ("BandStage", "BandScreen", "BandBrain", "FishTank", "Aquarium", "FishScreen", "Life",
                           "Mandelbrot", "RockPaperScissors", "rps_sprite", "CookiePage", "CookieScreen",
                           "cookie_said", "Notes", "NotesScreen", "Fortune", "FortuneScreen", "WwwScreen",
                           "PageLoader", "Rotten", "RottenScreen", "rotten_card", "Spuds") if hasattr(g, n)]
      and not [f for f in ("band.py", "bandplay.py", "bandstage.py", "screens/band.py", "fishtank.py", "fishlook.py",
                           "screens/fishtank.py", "mandelbrot.py", "cookie.py", "cookiepage.py", "screens/cookie.py",
                           "notes.py", "screens/notes.py", "fortune.py", "screens/fortune.py", "www.py",
                           "screens/www.py", "rotten.py", "rottenlink.py", "rottenlook.py", "rottenpage.py",
                           "rottenplay.py", "screens/rotten.py")
               if os.path.exists(ROOT + "/pitato/" + f)]
      and "cookie" not in m.state and not [a for a in dir(m) if "cookie" in a or "rps" in a or "fish" in a
                                           or "rotten" in a or a.startswith("band_")
                                           or a in ("gig", "web_band", "press_band", "spuds")])
check("...asked for by name, the Bot knows of none of them (the Clock, it does)",
      not [n for n in ("the band", "band", "the fish tank", "fish", "aquarium", "game of life", "life",
                       "the mandelbrot set", "mandelbrot", "rock paper scissors", "cookie", "the cookie", "rotten")
           if g.app_named(n) is not None]
      and g.app_named("the clock") == "Clock")
sys.path.append(ROOT + "/pitato")
import webui  # noqa: E402
routes = {r.rule for r in webui.app.url_map.iter_rules()}
check("...and the Band's and Rotten's addresses on the web page are gone (one of yours that still has them gets no "
      "answer there)", not {"/api/band", "/api/rotten"} & (routes | set(webui.PEER_PATHS)) and "/api/party" in routes
      and all(webui.app.test_client().post(a, json={"kind": "invite"}).status_code in (403, 404, 405)
              for a in ("/api/band", "/api/rotten")))
FISH = {"fishtank": 1, "id": "aaaaaaaaaaaa", "name": "Kitchen", "accent": "Gold", "w": True, "food": [], "ate": [],
        "decor": {"light": "Day"}, "grid": {"cells": {"Kitchen": [1, 0]}, "t": 1.0, "gap": [0, 0]},
        "fish": {"tank": "Kitchen", "u": 0.5, "v": 0.5, "vx": 0.1, "vy": 0, "face": 1, "kind": "Betta", "ts": 1.0}}
before = dict(m.state["settings"])
m.camera.heard("10.0.0.21", json.dumps(FISH).encode())
check(f"...one of yours that still has a Fish Tank says where its fish is: nothing to this one, no Pietato and no "
      f"camera of it ({list(m.pie.heard)}, {m.camera.found_list()})", not m.pie.heard and not m.camera.found_list()
      and m.state["settings"] == before)

# ---- a world to watch, opened from the list -----------------------------------------------------------------------
name = toy
row = SHOWN.index(name)
while m.sels[SIMI] != row:
    m.press("down")
m.press("a")
s = m.sim_game()
key = s.key
check(f"{name}: opens from the list", m.tab_type() == "sim" and g.LIBRARY[m.tab]["name"] == name and key == "bubbles")
m.fb.parts.clear(); m.fb.wholes = 0
n = frames(1.5)
check(f"...{n / 1.5:.0f} frames a second, mostly just the box ({len(m.fb.parts)} in part, {m.fb.wholes} whole)",
      g.SIM_FPS - 2 <= n / 1.5 <= g.SIM_FPS + 2 and len(m.fb.parts) >= 0.6 * (len(m.fb.parts) + m.fb.wholes)
      and set(m.fb.parts) <= {g.SIM_BOX, g.SIM_DIRTY})
lim = m.tick_limit()
check(f"...the loop wakes up for the next one ({lim:.3f} s)", 0 <= lim <= 0.05)
shot = m.fb.last
check("...the box's round corner and edge stay as they are", shot.getpixel(corner) == g.BG
      and shot.getpixel((corner[0] + 1, corner[1] + 1)) == g.BG)
hints = [label for _, label, *_ in m.sim_hints(s)]
check(f"...its buttons: {hints}", hints[-1] == "Options" and s.poke_label in hints)
was = s.clock
m.press("a")
frames(1)
check(f"A: paused, and that's said over it ({s.clock - was:.2f} s on in a second, {m.sim_card[0]})", s.paused
      and s.clock == was and m.sim_card[0] == ("paused",) and [h[1] for h in m.sim_hints(s)][0] == "Play")
m.press("a")
frames(0.5)
check("...A again: on it goes", not s.paused and s.clock > was)
n = len(s.bubbles)
m.press("x")
check(f"X: a poke ({n} bubbles, then {len(s.bubbles)})", len(s.bubbles) == n + 4)
m.press("y")
check(f"Y: a new start ({len(s.bubbles)} bubbles, {s.clock:.1f} s)", len(s.bubbles) == n and s.clock == 0.0)
frames(1)
m.press("start")
rows = [k for k, _, _, _ in m.sim_rows(type(s))]
check(f"...START: its options {rows}", m.sim_opts == 0 and rows[-1] == "full" and len(rows) == len(s.options) + 1)
m.dirty = True; m.flush()
m.fb.last.save(f"{SP}/sims_opts_{key}.png")
clock = s.clock
n = frames(1)
check(f"...it waits meanwhile: no frames ({n}), and its time stands still", n == 0 and s.clock == clock)
for i, (k, label, ways, default) in enumerate(s.options):
    before = s.values[k]
    m.press("right")
    now = s.values[k]
    saved = m.setting(f"sim_{key}_{k}")
    if not (now == saved and now != before and now in ways):
        check(f"...{label}: {before} -> {now} (kept: {saved})", False)
    m.press("down")
check("...each option changes, and is kept", True)
check("...down past them: Full screen, the last row", m.sim_opts == len(s.options) and rows[m.sim_opts] == "full")
m.press("down")
check("...down again goes round to the top", m.sim_opts == 0)
m.press("b")
check("...B closes it: a new start for the options that need one", m.sim_opts is None and not s.needs_restart())
m2 = g.Media()
check("...kept for next time", all(m2.sim_value(type(s), k) == s.values[k] for k, _, _, _ in s.options))
m.press("start"); m.press("r")
check("...R from the options: the next app (Files), the card closed",
      g.LIBRARY[m.tab]["name"] == "Files" and m.sim_opts is None)
m.press("l")
check("...L back: Apps' list, it picked", m.tab == SIMI and m.sels.get(SIMI, 0) == row)
m.press("a")
check("...A: back in it, the same one", m.tab_type() == "sim" and m.sim_game() is s)

# a notice over it
frames(0.3)
m.toast("Your timer's done", 4)
m.fb.parts.clear(); m.fb.wholes = 0
frames(0.3)
tile = m.sim_tile("Your timer's done", "small", g.PILL_TEXT, g.PILL)
px = m.fb.last.getpixel((int((640 - (tile.width - 2 + 32)) / 2) + 8, 480 - m.FOOTER - 46 + 17))
check(f"a notice shows over the box ({m.fb.wholes} whole, {px})", m.fb.wholes >= 1 and px == g.PILL)

# full screen: just the world
frames(4.5)
m.fb.parts.clear(); m.fb.wholes = 0
r = m.press("select")
check(f"SELECT: full screen, kept, and how to leave it said ('{m.msg}')", r is None and m.setting("sim_full") == "On"
      and m.sim_full() and "SELECT" in (m.msg or ""))
frames(0.5)
check(f"...the box is the whole screen now ({s.w} x {s.h})", (s.w, s.h) == (640, 480))
m.msg = None
m.fb.parts.clear(); m.fb.wholes = 0
n = frames(1)
shot = m.fb.last
check(f"...just the world: no clock, no numbers, no buttons; {n} frames a second, each the whole screen",
      m.fb.wholes >= 18 and m.fb.wholes == n and not m.fb.parts
      and shot.getpixel((630, 10)) != g.BG and shot.getpixel((320, 470)) != g.BG)
shot.save(f"{SP}/sims_full_{key}.png")
m.press("start")
m.dirty = True; m.flush()
shot = m.fb.last
check("...START there: the options card, with its buttons along the bottom", m.sim_opts == 0
      and shot.getpixel((320, 480 - 2)) == g.BG)
shot.save(f"{SP}/sims_full_options_{key}.png")
for _ in s.options:
    m.press("down")
m.press("right")
check("...Full screen: Off, from the card: back beside its numbers", not m.sim_full() and (s.w, s.h) == (436, 342))
m.press("b")
m.fb.parts.clear(); m.fb.wholes = 0
frames(1)
check(f"...and frames send just the box again ({len(m.fb.parts)} in part, {m.fb.wholes} whole)",
      len(m.fb.parts) >= 0.6 * (len(m.fb.parts) + m.fb.wholes))
m.press("select")
check("SELECT again: full screen", m.sim_full())
check("...kept for next time", g.Media().sim_full())
m.press("b")
check("B from full screen: Apps' list, still kept", m.tab == SIMI and m.sels[SIMI] == row and m.sim_full())
m.press("b")
check("...B again: home", m.view == "home" and m.sim_full())
m.press("a"); m.press("a")
m.dirty = True; m.flush()
check("...and it opens full screen again", m.sim_game() is s and m.sim_full() and (s.w, s.h) == (640, 480)
      and m.fb.last.getpixel((2, 2)) != g.BG)
m.press("select")
frames(0.2)
check("SELECT: back beside its numbers", not m.sim_full() and m.setting("sim_full") == "Off"
      and (s.w, s.h) == (436, 342))
m.state["settings"]["sim_full"] = "Maybe"
check("a broken saved value: not full screen", not m.sim_full())
m.state["settings"]["sim_full"] = "Off"
m.press("b")
check("B: back to the list, it picked", m.tab == SIMI and m.sels[SIMI] == row)
while m.sels[SIMI] != len(SHOWN) - 1:
    m.press("down")
m.press("down")
check("down from the last goes round to the first", m.sels[SIMI] == 0)

# full screen is for every world; each waits while you're elsewhere
m.sels[SIMI] = row
m.press("a")
frames(0.5)
m.press("select")
m.press("b")
m.sels[SIMI] = SHOWN.index("Clock")
m.press("a")
check("full screen once is full screen for every world", m.sim_full() and m.sim_game().key == "clock")
m.press("select")
clock = s.clock
frames(1.0)                                            # (a second with the Clock)
m.press("b")
m.sels[SIMI] = row
m.press("a")
frames(0.05)
check(f"each waits while you're elsewhere (its clock at {clock:.2f} s, now {s.clock:.2f})",
      s.clock - clock <= 0.11 and m.sim_game() is s and s.clock > 0)
frames(0.5)
check(f"...and goes on from there ({s.clock:.2f} s)", 0.3 <= s.clock - clock <= 0.61)
holders = sorted(k for k, kind in g.SIMS.items() if getattr(kind, "holds", False))
check(f"a world follows held buttons itself only where it says so ({holders}; the rest, the usual repeat)",
      holders == ["snake"] and m.sim_game().key == "bubbles" and not m.holds_buttons() and not m.takes_repeats("a")
      and not m.takes_repeats("left"))
m.press("b")
m.press("b")
check("B from the list: home", m.view == "home")

# saved options that are broken
m3 = g.Media(); m3.load_fonts(); m3.fb = FB(); m3.active = True
m3.state["settings"].update(sim_bubbles_light="Dusk", sim_bubbles_size=7)
m3.tab = next(i for i, t in enumerate(g.LIBRARY) if t.get("sim") == "bubbles")
f3 = m3.sim_game()
check(f"broken saved options: the usual ones instead ({f3.values})", f3.values == {"size": "Small", "light": "Day"})
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
