"""Apps in the real main loop, in real time: opened with the d-pad from the home screen, the Fish Tank runs at about
SIM_FPS frames a second, each the whole screen (the tank always is); START's card stops the frames; leaving it stops
them too; SELECT's nothing there; and it keeps up. A button held down on the web page's remote is one press in Apps'
worlds."""
import os, sys, time, shutil, threading
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
from evdev import ecodes as e

S = SP + "/tsimloop"
shutil.rmtree(S, ignore_errors=True); os.makedirs(S + "/home/u")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.PADS_FILE = S + "/pads.json"
g.home_dir = lambda: S + "/home/u"
if hasattr(g, "STATIC"):
    g.STATIC = S + "/home/u/gpi-media/static"
g.subprocess.run = lambda cmd, *a, **k: type("R", (), {"stdout": "1", "returncode": 0})()
g.subprocess.Popen = lambda *a, **k: None
g.SCAN_EVERY = 0.05
g.wifi_quality = lambda: 62.0
g.cpu_temp = lambda: 48.0
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


class Ev:
    def __init__(self, t, c, v):
        self.type, self.code, self.value = t, c, v


class Info:
    bustype, vendor, product = 0x03, 1, 1


class Pad:
    def __init__(self, keys):
        self.driver, self.path, self.name, self.keys = "usbhid", "/dev/input/event71", "Test pad", keys
        self.info = Info()
        self.r, self.w = os.pipe()
        self.q = []

    def capabilities(self, verbose=False, absinfo=True):
        return {e.EV_KEY: list(self.keys)}

    def fileno(self):
        return self.r

    def send(self, *evs):
        self.q += [Ev(*x) for x in evs]
        os.write(self.w, b".")

    def read(self):
        try:
            os.read(self.r, 64)
        except OSError:
            pass
        out, self.q = self.q, []
        return iter(out)

    def close(self):
        pass


g.input_driver = lambda dev: dev.driver
pad = Pad([e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST, e.BTN_START, e.BTN_SELECT, e.BTN_MODE,
           e.BTN_TL, e.BTN_TR, e.BTN_DPAD_UP, e.BTN_DPAD_DOWN, e.BTN_DPAD_LEFT, e.BTN_DPAD_RIGHT])
g.list_devices = lambda: [pad.path]
g.InputDevice = lambda path: pad
real_stat = os.stat
g.os.stat = lambda p, *a, **k: type("St", (), {"st_ino": 9})() if p.startswith("/dev/input/") else real_stat(p, *a, **k)


class UI:
    def write(self, t, c, v):
        pass

    def syn(self):
        pass


class FB:
    w, h, same = 640, 480, True
    real_w, real_h = 640, 480
    log = []                     # (when, "whole" or the box)
    count = 0

    def __init__(self):
        self.frames = 0

    def show(self, img):
        FB.log.append((time.monotonic(), "whole"))
        FB.count += 1; self.frames = FB.count; self.last = img

    def show_part(self, img, box):
        FB.log.append((time.monotonic(), tuple(box)))
        FB.count += 1; self.frames = FB.count; self.last = img

    def blank_outside(self, box):
        pass

    def invalidate(self):
        pass

    def close(self):
        pass


g.Framebuffer = FB
m = g.Media()
done, errors = threading.Event(), []
ctl = g.Control()


def loop():
    try:
        g.run(UI(), m, ctl, stop=done.is_set)
    except Exception as ex:
        import traceback; traceback.print_exc(); errors.append(ex)


th = threading.Thread(target=loop, daemon=True)
th.start()
time.sleep(0.6)


def press(code, sec=0.2):
    pad.send((e.EV_KEY, code, 1)); time.sleep(0.06); pad.send((e.EV_KEY, code, 0)); time.sleep(sec)


def since(t0):
    return [b for t, b in FB.log if t >= t0]


def drawn(quiet=0.3, most=3.0):
    """Once nothing's been drawn for a moment: a card just opened is one drawing, and a late one on a slow machine."""
    end = time.monotonic() + most
    while time.monotonic() < end and FB.log and time.monotonic() - FB.log[-1][0] < quiet:
        time.sleep(0.02)


check("the home screen at start-up", m.active and m.view == "home")
apps = [a for a, _ in m.home_apps()]
for _ in range(apps.index("Apps")):             # (▶ goes through the apps in order, page to page)
    press(e.BTN_DPAD_RIGHT)
check(f"the d-pad to its icon ({apps[m.home_sel]})", apps[m.home_sel] == "Apps")
press(e.BTN_SOUTH, 0.3)
check("A opens it: the list of sims", m.tab_type() == "group" and g.LIBRARY[m.tab]["name"] == "Apps")
SIMI = m.tab
apps_rows = [x["title"] for x in m.tab_items()]
for _ in range(apps_rows.index("Fish Tank")):   # (past the Clock)
    press(e.BTN_DPAD_DOWN, 0.2)
press(e.BTN_SOUTH, 0.3)
check("A again: the Fish Tank", m.tab_type() == "sim" and g.LIBRARY[m.tab]["sim"] == "fish")
G = m.sims["fish"]
time.sleep(0.5)                                # (its first frames, with its pictures to make: not like the rest)
t0 = time.monotonic()
time.sleep(1.2)
got = since(t0)
fps = len(got) / 1.2
check(f"{fps:.1f} frames a second ({len(got)} in 1.2 s)", g.SIM_FPS - 3 <= fps <= g.SIM_FPS + 2)
check(f"...each the whole screen: the tank is ({got.count('whole')} of {len(got)}), with Full screen "
      f"{m.setting('sim_full')}", got and all(b == "whole" for b in got) and m.sim_full()
      and (G.w, G.h) == (640, 480) and m.setting("sim_full") == "Off")
check(f"...its fish swims: {G.clock:.1f} s of it by now", G.clock > 0.8)
press(e.BTN_START, 0.3)
drawn()
t0 = time.monotonic()
time.sleep(1.0)
check(f"START's card: no frames meanwhile ({len(since(t0))})", m.sim_opts == 0 and len(since(t0)) == 0)
press(e.BTN_DPAD_DOWN); press(e.BTN_DPAD_RIGHT)
check(f"...Light: {m.setting('sim_fish_light')}", m.setting("sim_fish_light") == "Night"
      and G.values["light"] == "Night")
press(e.BTN_EAST, 0.3)
check("B closes it, and on it goes", m.sim_opts is None and len(since(time.monotonic() - 0.25)) >= 2)
clock = G.clock
press(e.BTN_TR, 0.3)
check("R: the next app, Files", g.LIBRARY[m.tab]["name"] == "Files")
press(e.BTN_TR, 0.3)
t0 = time.monotonic()
time.sleep(1.0)
check(f"R again: System; the world waits, no more frames ({len(since(t0))})",
      m.tab_type() == "system" and len(since(t0)) <= 2 and G.clock - clock < 0.5)
press(e.BTN_TL, 0.3)
press(e.BTN_TL, 0.4)
check("L, L: back to Apps' list", m.tab == SIMI)
press(e.BTN_SOUTH, 0.5)
check("...A: and on it goes", m.tab_type() == "sim" and G.clock > clock)
press(e.BTN_SELECT, 0.4)
check("SELECT: nothing (the whole screen already: Full screen's the other apps' to turn on)",
      m.sim_full() and (G.w, G.h) == (640, 480) and m.setting("sim_full") == "Off")
t0 = time.monotonic()
time.sleep(2.0)
got = since(t0)
fps = len(got) / 2.0
check(f"...it keeps up: {fps:.1f} frames a second, each the whole screen", g.SIM_FPS - 3 <= fps <= g.SIM_FPS + 2
      and all(b == "whole" for b in got))
calls = []
real_call = m.aquarium.call
m.aquarium.call = lambda: (calls.append(1), real_call())[1]
ctl.ask({"cmd": "press", "button": "a"})
for _ in range(3):
    ctl.ask({"cmd": "press", "button": "a", "repeat": True})
check(f"the web page's remote: A calls your fish; held down there, it's still the one press ({len(calls)})",
      len(calls) == 1)
press(e.BTN_MODE, 0.4)
check("Home on its own: still the app, not the console", m.active and m.view == "list")
pad.send((e.EV_KEY, e.BTN_MODE, 1)); time.sleep(0.06)
press(e.BTN_DPAD_LEFT, 0.1)
pad.send((e.EV_KEY, e.BTN_MODE, 0)); time.sleep(0.4)
t0 = time.monotonic()
time.sleep(0.6)
check(f"Home and ◀: the console, nothing drawn ({len(since(t0))})", not m.active and len(since(t0)) == 0)
done.set(); th.join(3)
check("no errors", not errors and not th.is_alive())
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
