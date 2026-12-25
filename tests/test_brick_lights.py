"""A TrimUI Brick Pro's switch (on its right side, by the power button) and its own lights: the Brick's own part of
Pietato (brick.py, out of its setup.sh), over Pietato's own code, with pretend hardware: a folder for the lights, one
for the switch's pin. Flipped, the lights go off; flipped again, they're on as they were (colour, effect, how bright),
with Settings > LED lights saying so. Every flip does something to be seen: after Settings has turned them on or off
itself, with the lights left as they are (lit by something else, or dark), and with the screen resting (it wakes, and
the lights with it; music's beats on them, with the screen dark, just go off). Started again, they're as they were
left. The pin that can't be read for a moment isn't a flip; no switch, or spruce running the Brick: nothing's read."""
import json
import os
import re
import shutil
import subprocess
import sys
import time

from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
S = SP + "/t_brick_lights"
shutil.rmtree(S, ignore_errors=True)
LIB, LED, PINS, HOME = S + "/lib", S + "/led_anim", S + "/gpio", S + "/home"
for d in (LIB, LED, PINS + "/gpio243", HOME + "/Documents"):
    os.makedirs(d)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def put(path, text):
    with open(path, "w") as f:
        f.write(text)


def get(path):
    with open(path) as f:
        return f.read().strip()


setup = open(ROOT + "/trimui-brick-pro/setup.sh").read()
own = re.search(r"cat > \"\$BRICK_LIB/brick\.py\" <<'BRICK'\n(.*?\n)BRICK\n", setup, re.S)
check("the Brick's setup.sh has its own part of Pietato", own is not None)
if own is None:
    sys.exit(1)
put(LIB + "/brick.py", own.group(1))

ZONES, SCALES = ("m", "rear", "l", "r", "f1", "f2"), ("max_scale", "max_scale_lr", "max_scale_f1f2", "max_scale_rear")


def lights_as(enable, effects, bright):
    """The lights' files as something else on the Brick left them."""
    put(LED + "/enable", enable + "\n")
    put(LED + "/effect_enable", effects + "\n")
    for n in SCALES:
        put(f"{LED}/{n}", bright + "\n")
    for z in ZONES:
        for n, v in (("effect_rgb_hex_", "00FF00"), ("effect_duration_", "1000"), ("effect_cycles_", "-1"),
                     ("effect_", "4")):
            put(f"{LED}/{n}{z}", v + "\n")


def lights_now():
    return {n: get(f"{LED}/{n}") for n in sorted(os.listdir(LED))}


PIN = PINS + "/gpio243/value"
lights_as("1", "0", "0")                               # (as the card's start-up leaves them: dark)
put(PIN, "1\n")
os.environ.update(PIETATO_BRICK_LIGHTS=LED, PIETATO_BRICK_SWITCH=PINS, PIETATO_BRICK_HOST=S + "/no-spruce",
                  PITATO_SHARE=ROOT, PIETATO_BRICK_CARD=S + "/no-card")

# ---- no switch to read, its pin not asked for yet; and spruce's Brick: each in a Pietato of its own -----------------
LOOK = f"""
import sys
sys.path[:0] = [{LIB!r}, {TESTS!r}, {ROOT!r}]
import pietato_all, brick
switch = getattr(brick, "switch", "none in it")
print("SWITCH", None if switch is None else type(switch).__name__,
      "| page", brick.LIGHT_PAGE in brick.config.SETTINGS_PAGES)
"""


def elsewhere(**env):
    r = subprocess.run([sys.executable, "-c", LOOK], capture_output=True, text=True, env=dict(os.environ, **env),
                       timeout=120)
    return next((line for line in r.stdout.splitlines() if line.startswith("SWITCH")), r.stderr[-300:])


os.makedirs(S + "/bare")
got = elsewhere(PIETATO_BRICK_SWITCH=S + "/bare")
check(f"no switch: its pin asked for ({os.listdir(S + '/bare')}), nothing read, the lights' page still there ({got})",
      got == "SWITCH None | page True" and get(S + "/bare/export") == "243")
os.makedirs(S + "/spruce/mnt/SDCARD/spruce/scripts")
put(S + "/spruce/mnt/SDCARD/spruce/scripts/helperFunctions.sh", "")
got = elsewhere(PIETATO_BRICK_HOST=S + "/spruce")
check(f"spruce running the Brick: the switch is spruce's ({got})", got == "SWITCH None | page True")

# ---- a Brick with one ------------------------------------------------------------------------------------------------
sys.path[:0] = [LIB, TESTS]
import pietato_all as g  # noqa: E402
import gk_static  # noqa: E402

g.STATE_FILE, g.CACHE_DIR, g.PADS_FILE = S + "/state.json", S + "/cache", S + "/pads.json"
json.dump({"settings": {"name": "den", "accent": "Teal", "battery": "On"}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: HOME
gk_static.use_home(g, HOME)


class FB:
    w, h = real_w, real_h = 1024, 768

    def show(self, img): pass
    def show_part(self, img, box): pass
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def power(self, on): return True
    def close(self): pass


g.Framebuffer = FB
import brick  # noqa: E402

switch = getattr(brick, "switch", None)
check("the switch is read", switch is not None)
if switch is None:
    print("FAILED 1")
    os._exit(1)
m = g.Media()
m.enter()
m.flush()


def loop(sec=0.0, till=lambda: False):
    """Pietato's main loop, for a while (or till something's so)."""
    end = time.monotonic() + sec
    while True:
        m.tick()
        m.flush()
        if till() or time.monotonic() >= end:
            return
        time.sleep(0.01)


def flip(times=1):
    """The switch flipped, and Pietato's main loop woken for it: (what's said on the screen, seconds it took)."""
    m.msg = None
    try:
        while os.read(m.wake_r, 4096):
            pass
    except BlockingIOError:
        pass
    began, took = time.monotonic(), None
    for _ in range(times):
        put(PIN, "0\n" if get(PIN) == "1" else "1\n")
        due = time.monotonic() + 3
        n = len(switch.flips)
        while len(switch.flips) == n and time.monotonic() < due:
            time.sleep(0.005)
    try:
        woke = bool(os.read(m.wake_r, 4096))
    except BlockingIOError:
        woke = False
    if woke:
        took = time.monotonic() - began
    loop()
    return m.msg, took


def row():
    """Settings > LED lights' first row, as its page has it, and on Settings' first page."""
    return m.setting("brick_light"), m.settings_page_value(brick.LIGHT_PAGE)


for key, value in (("brick_light", "On"), ("brick_light_colour", "Red"), ("brick_light_effect", "Breathe"),
                   ("brick_light_bright", "50%")):
    m.set_setting(key, value)
lit = lights_now()
check(f"on, red, breathing, at 50% (enable {lit['enable']}, {lit['effect_rgb_hex_m']}, effect {lit['effect_m']}, "
      f"{lit['max_scale']} of 60)", (lit["enable"], lit["effect_rgb_hex_m"], lit["effect_m"], lit["max_scale"]) ==
      ("1", "FF0000", "2", "30"))
msg, took = flip()
check(f"flipped: off ({row()}, enable {lights_now()['enable']}), said ({msg!r}), the main loop woken for it "
      f"({took and round(took, 2)} s)", row() == ("Off", "Off") and lights_now()["enable"] == "0"
      and msg == "Lights off" and took is not None and took < 0.5)
msg, _ = flip()
check(f"flipped again: on, just as they were ({row()}, {msg!r})", row() == ("On", "Red") and lights_now() == lit
      and msg == "Lights on")
loop(0.4)
check("...and left at that: one flip, one change", row() == ("On", "Red") and not switch.flips)

# every flip does something, whatever Settings has done meanwhile, and whichever way the switch is
m.set_setting("brick_light", "Off")
way = get(PIN)
msg, _ = flip()
check(f"turned off in Settings, then flipped (it was at {way}): on ({row()[0]}, {msg!r})", row()[0] == "On"
      and lights_now()["enable"] == "1")
flip()
m.set_setting("brick_light", "On")
way = get(PIN)
msg, _ = flip()
check(f"off by the switch, on in Settings, then flipped (it was at {way}): off ({row()[0]}, {msg!r})",
      row()[0] == "Off" and lights_now()["enable"] == "0")
flip()
flip(2)
check(f"flipped twice before Pietato's main loop got to it: as they were ({row()[0]})", row()[0] == "On"
      and lights_now() == lit)

# Settings > LED lights open, on its last row: the rows go and come back under it
m.open_app([t["name"] for t in g.LIBRARY].index("Settings"))
m.set_page = brick.LIGHT_PAGE
m.set_sel = len(m.settings_rows()) - 1
rows = [len(m.settings_rows())]
for _ in range(2):
    flip()
    m.dirty = True
    loop()
    rows.append(len(m.settings_rows()))
check(f"with its page open, on the last row: drawn as they go off and come on (rows: {rows})", rows == [5, 1, 5])
m.go_home()

# left as they are: dark (as the card leaves them), and lit by something else
m.set_setting("brick_light", "As they are")
check(f"As they are: as they were before Pietato ({lights_now()['effect_enable']}, {lights_now()['max_scale']})",
      lights_now()["effect_enable"] == "0" and lights_now()["max_scale"] == "0")
msg, _ = flip()
check(f"as they are, and dark: flipped, they come on ({row()}, {msg!r})", row() == ("On", "Red")
      and lights_now()["enable"] == "1" and lights_now()["max_scale"] == "30")
m.set_setting("brick_light", "As they are")
lights_as("1", "1", "15")
was = lights_now()
msg, _ = flip()
check(f"as they are, and lit: flipped, they go off ({row()[0]}, {msg!r})", row()[0] == "Off"
      and lights_now()["enable"] == "0")
msg, _ = flip()
check(f"...and flipped again, they're as they were ({row()[0]}, {msg!r})", row()[0] == "As they are"
      and lights_now() == was)

# the screen resting, and the lights dark with it
m.set_setting("brick_light", "On")
m.rest_start()
check(f"the screen resting: the lights are dark (enable {lights_now()['enable']})", m.resting
      and lights_now()["enable"] == "0")
flip()
check(f"...flipped: the screen wakes, and the lights are on ({row()[0]}, enable {lights_now()['enable']})",
      not m.resting and row()[0] == "On" and lights_now()["enable"] == "1")
flip()
m.rest_start()
flip()
check(f"off, and resting: flipped, it wakes and they come on ({row()[0]})", not m.resting and row()[0] == "On"
      and lights_now()["enable"] == "1")
m.rest_start()
brick.lights.follow, brick.follow.idle = True, False   # (music playing, its beats on the lights: Effect: On beat)
flip()
check(f"resting, with music's beats on the lights: flipped, they go off and the screen stays dark ({row()[0]}, "
      f"resting: {m.resting})", m.resting and row()[0] == "Off" and lights_now()["enable"] == "0")
brick.follow.idle = True
m.rest_end()

# started again: as they were left, whichever way the switch has been put meanwhile
put(PIN, "0\n" if get(PIN) == "1" else "1\n")
time.sleep(0.3)
switch.flips.clear()
m2 = g.Media()
loop(0.3)
check(f"started again, the switch moved while it was off: still off ({m2.setting('brick_light')})",
      m2.setting("brick_light") == "Off" and lights_now()["enable"] == "0")
m = m2
m.enter()
flip()
check(f"...and flipped, on, as they were before all that ({row()})", row() == ("On", "Red"))

# its pin not to be read for a moment: no flip, till it's the other way
way = get(PIN)
os.rename(PIN, PIN + ".gone")
loop(0.3)
os.rename(PIN + ".gone", PIN)
loop(0.3)
check(f"the pin not to be read for a moment, then as it was: nothing ({row()[0]})", row()[0] == "On")
put(PIN, "?\n")
loop(0.3)
put(PIN, "0\n" if way == "1" else "1\n")
loop(1.0, lambda: row()[0] == "Off")
check(f"...then the other way: a flip ({row()[0]})", row()[0] == "Off")
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
os._exit(0 if all(ok_all) else 1)
