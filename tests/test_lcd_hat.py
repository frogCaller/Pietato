"""The Whisplay HAT's light and button (pitato/lcd.py's Blinker and Button, screens/lcd.py). Its light: each of its
colours on while its pin's low; nothing on Waveshare's module, which has none; on at a beat's moment, off a moment
later, a beat heard too late passed over, on a thread of its own, and dark as it's put out. Its button: asked of the
kernel as an input told of each rise and fall, steadied first, by Pietato; a press and a letting go each told once,
however the kernel's news comes; another program's: said. In media mode: both there while a Whisplay's lit (its bars,
or as the Pi's own screen), not on Waveshare's module; put out before its screen. Its Light row (Off, On beat), on
the Pi's Settings and the web page, for a Whisplay alone. On beat: a kick drum's beat flashes it in the accent
colour, as near as it gets (each named one its own; your own, the named one nearest it), not the rest of the music's,
nor with Light off; music on party mode's player for it, and a real song's kicks flash it as they're heard. The
button: pressed, what you say next goes to your bot (as Talk to it); held while you talk, all of it, pauses and all,
goes as one as it's let go (listen.py's let_go: the wake phrase said anyway left out; held on and on, it goes by
itself); pressed quickly, it listens till you stop; the bot talking, stopped first; listening off, no microphone, a
game on: said. Its screen put out while it's held: let go. With a Whisplay HAT, your bot listens by its button alone
(no wake phrase: Vosk's model loaded only while it's used), not a web page's microphone; switched to and from as the
HAT's picked and put away; said so (how to talk to it, Settings > Bot's note); trouble after a press said wherever
you are; a question of its own waits for the button."""
import errno, json, os, random, shutil, sys, threading, time, wave
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import ctypes
import numpy as np
from PIL import Image, ImageDraw
import pietato_all as g
import pitato.lcd as L
import pitato.listen as LI
import pitato.media as MM
import pitato.oled as O
import pitato.screens.bot as SB
import pitato.screens.lcd as SL
import pitato.screens.oled as SO
from pitato.config import LED_PARTS, SETTINGS_PAGES
from pitato.theme import ACCENTS

S = SP + "/t_lcd_hat"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/gpi"
for d in ("Music", "Videos", "Pictures", "Documents", "Games/Saves"):
    os.makedirs(f"{HOME}/{d}")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=5.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


# ---- its light, in the accent colour ---------------------------------------------------------------------------------
named = {name: SL.LIGHT_FOR.get(name) for name, _ in ACCENTS}
check(f"its light in each accent colour, as near as it gets: each named one its own, red, green and blue each on or "
      f"off ({named})", named == {"Blue": (0, 0, 1), "Teal": (0, 1, 1), "Green": (0, 1, 0), "Purple": (1, 0, 1),
                                  "Pink": (1, 0, 1), "Red": (1, 0, 0), "Gold": (1, 1, 0), "White": (1, 1, 1)}
      and set(SL.LIGHT_FOR) == {name for name, _ in ACCENTS})


# ---- the panel's light -----------------------------------------------------------------------------------------------
class FakeLines:
    def __init__(self, board, log):
        self.names, self.log = tuple(L.BOARDS[board]["pins"]), log

    def set(self, **levels):
        self.log.append(tuple(sorted(levels.items())))

    def close(self):
        pass


class FakeSpi:
    def write(self, data):
        pass

    def close(self):
        pass


log = []
p = L.Panel(FakeSpi(), FakeLines("Whisplay", log), "Whisplay", sleep=lambda s: None)
del log[:]
p.led(0, 0, 1)
p.led(1, 1, 0)
p.close()
leds = [dict(x) for x in log if "red" in dict(x)]
check(f"the Whisplay's light: each colour on while its pin's low, blue then yellow ({leds}); shut, the screen leaves "
      f"it be (its Blinker's)", p.has_led() and leds == [{"red": 1, "green": 1, "blue": 0},
                                                          {"red": 0, "green": 0, "blue": 1}])
log2 = []
w = L.Panel(FakeSpi(), FakeLines("1.69 LCD", log2), "1.69 LCD", sleep=lambda s: None)
del log2[:]
w.led(1, 1, 1)
check(f"...Waveshare's module has none: nothing's set ({log2})", not w.has_led() and not log2)


# ---- Blinker: a step at a time, then on a thread of its own ----------------------------------------------------------
class Lamp:
    def __init__(self, fail=False):
        self.lit, self.fail = [], fail

    def led(self, r, gr, b):
        if self.fail:
            raise OSError(errno.EBADF, "Bad file descriptor")
        self.lit.append((r, gr, b))


lamp = Lamp()
b = L.Blinker(lamp, run=False)
b.flash(10.0, (0, 0, 1))
waits = [b.step(9.9)]
early = list(lamp.lit)
waits.append(b.step(10.0))
on = list(lamp.lit)
waits.append(b.step(10.0 + L.LIGHT_FLASH))
check(f"a beat at 10 s: nothing before ({early}; looked at again in {waits[0]:.2f} s), on at 10 s ({on}), off "
      f"{L.LIGHT_FLASH} s later ({lamp.lit[-1:]}), then nothing to do ({waits[2]})", early == [] and on == [(0, 0, 1)]
      and lamp.lit == [(0, 0, 1), (0, 0, 0)] and abs(waits[0] - 0.1) < 1e-9 and abs(waits[1] - L.LIGHT_FLASH) < 1e-9
      and waits[2] is None)
lamp.lit.clear()
b.flash(20.0, (1, 0, 0))
b.step(20.0 + L.LIGHT_LATE + 0.01)
check(f"...one that's too late by the time it's looked at: passed over ({lamp.lit})", lamp.lit == [] and not b.due)
b.flash(30.05, (0, 1, 0))
b.flash(30.0, (1, 0, 0))
b.step(30.0)
b.step(30.05)
b.step(30.05 + L.LIGHT_FLASH)
check(f"...two, told of out of order: each at its moment, then dark ({lamp.lit})",
      lamp.lit == [(1, 0, 0), (0, 1, 0), (0, 0, 0)])
lamp.lit.clear()
b.close()
b.flash(40.0, (1, 1, 1))
b.step(40.0)
check(f"...put out: dark, and no more ({lamp.lit})", lamp.lit == [(0, 0, 0)] and not b.due)

lamp = Lamp()
b = L.Blinker(lamp)
t0 = time.monotonic()
b.flash(t0 + 0.05, (0, 1, 1))
lit = until(lambda: (0, 1, 1) in lamp.lit, 1.0)
when = time.monotonic() - t0
dark = until(lambda: lamp.lit[-1:] == [(0, 0, 0)], 1.0)
check(f"on a thread of its own: lit at its moment ({when:.2f} s), dark again a moment later", lit and dark
      and 0.04 <= when < 0.3 and b.thread.is_alive())
b.close()
check("...put out: its thread ends", not b.thread.is_alive())
b = L.Blinker(Lamp(fail=True))
b.flash(time.monotonic(), (1, 0, 0))
check("...its pins gone (an error setting them): its thread ends, quietly", until(lambda: not b.thread.is_alive(), 2))
b.close()


# ---- a colour that's a mix: each of red, green and blue switched on and off for its share of the flash ---------------
lv = {rgb: L.light_levels(rgb) for rgb in ((255, 128, 0), (0, 0, 0), (10, 250, 255))}
check(f"a colour as shares of a flash, as bright as it looks on a screen: half of green, a fifth or so; a little, "
      f"none; nearly all, nearly all ({lv})", lv[(255, 128, 0)] == (1.0, round((128 / 255) ** 2.2, 4), 0.0)
      and lv[(0, 0, 0)] == (0.0, 0.0, 0.0) and lv[(10, 250, 255)] == (0.0, round((250 / 255) ** 2.2, 4), 1.0)
      and L.light_mixed(lv[(255, 128, 0)]) and not L.light_mixed((1, 0, 1)) and not L.light_mixed((0, 0, 0)))


class Timed:
    """A light that keeps when each change to it was made, by the clock it's given."""

    def __init__(self, clock):
        self.clock, self.calls = clock, []

    def led(self, r, gr, b):
        self.calls.append((self.clock(), (r, gr, b)))


def on_times(calls, start, end):
    """How long each of red, green and blue was on, from start to end."""
    out, state, at = [0.0, 0.0, 0.0], (0, 0, 0), start
    for t, now_on in calls:
        t = min(max(t, start), end)
        out = [o + (t - at) * v for o, v in zip(out, state)]
        state, at = now_on, t
    return [o + (end - at) * v for o, v in zip(out, state)]


def flashed(levels, late=None, at=200.0):
    """A flash in this colour, a step at a time, each step as the Blinker asks (late: how much later each is, as a
    busy thread's would be): (what was set, and when; the waits it asked for; when it went dark)."""
    now = [at]
    lamp = Timed(lambda: now[0])
    b = L.Blinker(lamp, clock=lambda: now[0], run=False)
    b.flash(at, levels)
    waits = []
    while True:
        w = b.step(now[0])
        if w is None:
            break
        waits.append(w)
        now[0] += w + (late() if late else 0.0)
    return lamp.calls, waits, lamp.calls[-1][0]


calls, waits, end = flashed((1.0, 0.25, 0.0))
got = on_times(calls, 200.0, end)
flips = sum(1 for (_, a), (_, c) in zip(calls, calls[1:]) if a[1] != c[1])
ms = [round(x * 1000, 1) for x in got]
check(f"a mix (all of red, a quarter of green): each on for its share of the flash ({ms} ms of "
      f"{(end - 200.0) * 1000:.0f}), green switched on and off as it goes ({flips} times; looked at every "
      f"{max(waits) * 1000:.1f} ms at most), then dark", abs(end - 200.0 - L.LIGHT_FLASH) < 1e-6
      and abs(got[0] - L.LIGHT_FLASH) < 1e-6 and abs(got[1] - 0.25 * L.LIGHT_FLASH) < 0.002 and got[2] == 0
      and flips >= 10 and max(waits) <= L.LIGHT_MIX + 1e-9 and calls[-1][1] == (0, 0, 0))
calls, waits, end = flashed((0, 1, 0))
check(f"...one that isn't a mix (all of green): on, then off, nothing between ({calls}), looked at again only to go "
      f"dark ({waits})", [c for _, c in calls] == [(0, 1, 0), (0, 0, 0)] and len(waits) == 1
      and abs(waits[0] - L.LIGHT_FLASH) < 1e-9)
rng = random.Random(5)
stall = [0.012]


def late():
    """Its thread woken up to 3 ms late, and once (early in the flash) 12 ms late."""
    extra, stall[0] = rng.uniform(0, 0.003) + stall[0], 0.0
    return extra


rng.uniform(0, 1)
calls, waits, end = flashed((0.0, 0.5, 0.2), late=late, at=300.0)
got = on_times(calls, 300.0, end)
want = [0.0, 0.5 * (end - 300.0), 0.2 * (end - 300.0)]
check(f"...its thread woken late, now and then (once by 12 ms): each one's time on catches up with its share, as near "
      f"as a step ({[round(x * 1000, 1) for x in got]} ms; its share: {[round(x * 1000, 1) for x in want]})",
      got[0] == 0 and abs(got[1] - want[1]) < 0.004 and abs(got[2] - want[2]) < 0.004)
lamp = Timed(time.monotonic)
b = L.Blinker(lamp)
b.flash(time.monotonic() + 0.02, (1.0, 0.25, 0.0))
done_ = until(lambda: len(lamp.calls) > 2 and lamp.calls[-1][1] == (0, 0, 0), 2.0)
start, end = lamp.calls[0][0], lamp.calls[-1][0]
got = on_times(lamp.calls, start, end)
b.close()
check(f"...on its own thread: the same, as near as its timing gets ({[round(x * 1000, 1) for x in got]} ms of "
      f"{(end - start) * 1000:.0f})", done_ and abs(got[0] - (end - start)) < 0.002
      and abs(got[1] - 0.25 * (end - start)) < 0.01 and got[2] == 0 and 0.085 <= end - start < 0.2)


# ---- Button: what's asked of the kernel, and its news ----------------------------------------------------------------
# (linux/gpio.h, written out again, as test_lcd.py has it)
class ChipInfo(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char * 32), ("label", ctypes.c_char * 32), ("lines", ctypes.c_uint32)]


class Attr(ctypes.Structure):
    _fields_ = [("id", ctypes.c_uint32), ("padding", ctypes.c_uint32), ("values", ctypes.c_uint64)]


class ConfigAttr(ctypes.Structure):
    _fields_ = [("attr", Attr), ("mask", ctypes.c_uint64)]


class Config(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint64), ("num_attrs", ctypes.c_uint32), ("padding", ctypes.c_uint32 * 5),
                ("attrs", ConfigAttr * 10)]


class Request(ctypes.Structure):
    _fields_ = [("offsets", ctypes.c_uint32 * 64), ("consumer", ctypes.c_char * 32), ("config", Config),
                ("num_lines", ctypes.c_uint32), ("event_buffer_size", ctypes.c_uint32),
                ("padding", ctypes.c_uint32 * 5), ("fd", ctypes.c_int32)]


class Event(ctypes.Structure):
    _fields_ = [("timestamp_ns", ctypes.c_uint64), ("id", ctypes.c_uint32), ("offset", ctypes.c_uint32),
                ("seqno", ctypes.c_uint32), ("line_seqno", ctypes.c_uint32), ("padding", ctypes.c_uint32 * 6)]


def ioc(way, nr, shape):
    return (way << 30) | (ctypes.sizeof(shape) << 16) | (0xB4 << 8) | nr


real_open, real_close, real_ioctl = os.open, os.close, L.fcntl.ioctl
CHIP = S + "/gpiochip0"
open(CHIP, "wb").close()
asked, busy, pipes, chips_open = [], set(), [], set()


def k_open(path, flags, *a):
    fd = real_open(path, flags, *a)
    if path == CHIP:
        chips_open.add(fd)
    return fd


def k_ioctl(fd, req, arg=0, *a):
    if fd in chips_open and req == ioc(2, 0x01, ChipInfo):
        arg[:] = bytes(ChipInfo(name=b"gpiochip0", label=b"pinctrl-bcm2835", lines=54))
        return 0
    if fd in chips_open and req == ioc(3, 0x07, Request):
        r = Request.from_buffer_copy(bytes(arg))
        asked.append({"pins": list(r.offsets[:r.num_lines]), "by": r.consumer.decode(), "flags": r.config.flags,
                      "attrs": [(c.attr.id, c.attr.values, c.mask) for c in r.config.attrs[:r.config.num_attrs]]})
        if busy & set(asked[-1]["pins"]):
            raise OSError(errno.EBUSY, "Device or resource busy")
        rd, wr = os.pipe()                             # (its events: written here, read by the button's thread)
        pipes.append(wr)
        r.fd = rd
        arg[:] = bytes(r)
        return 0
    return real_ioctl(fd, req, arg, *a)


def k_close(fd):
    chips_open.discard(fd)
    return real_close(fd)


def button(on_press):
    os.open, os.close, L.fcntl.ioctl = k_open, k_close, k_ioctl
    try:
        return L.Button(on_press, chips=[CHIP])
    finally:
        os.open, os.close, L.fcntl.ioctl = real_open, real_close, real_ioctl


def event(rise):
    return bytes(Event(timestamp_ns=1, id=1 if rise else 2, offset=17))


presses = []
btn = button(presses.append)
a = asked[-1]
check(f"its button asked of the kernel: GPIO 17, by Pietato ({a['by']}), an input told of each rise and fall "
      f"({a['flags']:#x}), steady for {L.BUTTON_STEADY} µs first ({a['attrs']}); the chip let go of",
      a["pins"] == [17] and a["by"] == "pietato-button" and a["flags"] == (1 << 2) | (1 << 4) | (1 << 5)
      and a["attrs"] == [(3, L.BUTTON_STEADY, 1)] and len(event(True)) == L.LINE_EVENT and not chips_open)
wr = pipes[-1]
os.write(wr, event(True))
first = until(lambda: presses == [True])
os.write(wr, event(True) + event(False))
second = until(lambda: presses == [True, False])
whole = event(True)
os.write(wr, whole[:20])
time.sleep(0.05)
half = list(presses)
os.write(wr, whole[20:] + event(False)[:30])
os.write(wr, event(False)[30:])
third = until(lambda: presses == [True, False, True, False])
check(f"...its news: pressed, let go, each told once (a second rise in a row isn't another press), even when it "
      f"comes in pieces ({presses}; half of one: {half})", first and second and third and half == [True, False])
btn.close()
check("...put out: its thread ends", not btn.thread.is_alive())
busy.add(17)
try:
    button(presses.append)
    why = None
except OSError as ex:
    why = ex.errno
check(f"...another program's (PiSugar's service, say): OSError ({why}), and the chip let go of",
      why == errno.EBUSY and not chips_open)


# ---- listen.py: a button held while you talk -------------------------------------------------------------------------
LI.END_GRACE = 0.2
check("let go while it isn't listening for what you say: nothing to send", LI.Ears().let_go() is False)


class Hear:
    """hear.py, as Ears.listen has it: what it says, a line at a time, and what it's told."""

    def __init__(self):
        r, self.w = os.pipe()
        self.stdout = os.fdopen(r, "rb", buffering=0)
        self.stdin, self.told = self, []

    def write(self, data):
        self.told += data.decode().split()

    def flush(self):
        pass

    def say(self, **msg):
        os.write(self.w, (json.dumps(msg) + "\n").encode())


def held(tap=False):
    """Listening (as if hear.py were running), and the button pressed (tap: let go at once): (ears, hear.py, its
    thread), once it's listening for what you say."""
    hear, e = Hear(), LI.Ears()
    e.sent = []
    e.on_heard = e.sent.append
    e.gen, e.state, e.want = 1, "waiting", ("hey potato", "")
    e.wake_now(hold=True)
    if tap:
        e.let_go(False)
    th = threading.Thread(target=e.listen, args=(1, hear, LI.wake_words("hey potato")), daemon=True)
    th.start()
    until(lambda: "reset" in hear.told and e.state == "listening", 2)
    return e, hear, th


def done(e, hear, th):
    e.gen = 2
    os.close(hear.w)
    th.join(2)


e, hear, th = held()
hear.say(partial="what's the weather")
until(lambda: e.heard == "what's the weather", 2)
t0 = time.monotonic()
e.let_go()
got = until(lambda: e.sent, 2)
took = time.monotonic() - t0
check(f"held while you talk, then let go: what it made out goes to the bot in a moment ({took:.2f} s), no pause or "
      f"wake phrase waited for ({e.sent})", got and e.sent == ["What's the weather"]
      and LI.END_GRACE - 0.05 <= took < LI.END_GRACE + 0.5 and e.state == "waiting" and not e.ending)
done(e, hear, th)

e, hear, th = held()
hear.say(partial="what's the weather")
hear.say(final="what's the weather")
time.sleep(0.3)
early = list(e.sent)
hear.say(partial="in springfield")
until(lambda: e.heard == "what's the weather in springfield", 2)
heard = e.heard
e.let_go()
until(lambda: e.sent, 2)
time.sleep(0.3)
check(f"...a pause while it's held: what was said before it kept, not sent ({early}; {heard!r}), and all of it sent "
      f"as one as it's let go ({e.sent})", early == [] and heard == "what's the weather in springfield"
      and e.sent == ["What's the weather in springfield"])
done(e, hear, th)

e, hear, th = held()
hear.say(partial="what's the weather")
until(lambda: e.heard == "what's the weather", 2)
e.let_go()
hear.say(final="what's the weather like")
until(lambda: e.sent, 2)
time.sleep(LI.END_GRACE + 0.3)
check(f"...the end of what was said, heard just after it's let go: that goes, the once ({e.sent})",
      e.sent == ["What's the weather like"] and not e.ending)
done(e, hear, th)

e, hear, th = held()
hear.say(final="hey potato play some music")
until(lambda: e.heard, 2)
e.let_go()
until(lambda: e.sent, 2)
check(f"...the wake phrase said anyway: what came after it ({e.sent})", e.sent == ["Play some music"])
done(e, hear, th)

PATIENCE_WAS, LI.PATIENCE = LI.PATIENCE, 0.3
e, hear, th = held()
time.sleep(0.7)
still = e.state
e.let_go()
until(lambda: e.state == "waiting", 2)
check(f"...held, saying nothing for longer than it waits after the wake phrase: still listening ({still}); let go: "
      f"nothing sent ({e.sent}, {e.state})", still == "listening" and e.sent == [] and e.state == "waiting")
done(e, hear, th)
LI.PATIENCE = PATIENCE_WAS

HOLD_WAS, LI.HOLD_MOST = LI.HOLD_MOST, 0.8
e, hear, th = held()
hear.say(partial="turn it up")
got = until(lambda: e.sent, 3)
check(f"...held on and on: what it made out goes by itself, after a while ({e.sent})", got
      and e.sent == ["Turn it up"] and not e.holding)
done(e, hear, th)
LI.HOLD_MOST = HOLD_WAS

e, hear, th = held(tap=True)
hear.say(partial="what time is it")
hear.say(final="what time is it")
got = until(lambda: e.sent, 2)
check(f"pressed only a moment: it listens till you stop, as Talk to it does ({e.sent})", got
      and e.sent == ["What time is it"])
done(e, hear, th)

# ---- media mode ------------------------------------------------------------------------------------------------------
os.makedirs(S + "/bin", exist_ok=True)                 # (party mode's player plays through aplay: one that takes what
open(S + "/bin/aplay", "w").write('''#!/usr/bin/env python3
import sys, time
args = sys.argv[1:]
rate = int(args[args.index("-r") + 1]) if "-r" in args else 48000
inp, start, played = sys.stdin.buffer, None, 0
while True:
    data = inp.read(rate // 100 * 4)
    if not data:
        break
    start = start or time.monotonic()
    played += len(data) // 4
    wait = start + played / rate - time.monotonic()
    if wait > 0:
        time.sleep(wait)
''')                                                   # it's given as fast as it'd be heard, as test_lcd.py has it)
os.chmod(S + "/bin/aplay", 0o755)
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.GROUP_LOG = S + "/gpigroup.json"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
os.makedirs(S + "/asound")
LI.ASOUND = S + "/asound"                              # (no microphones here)
events = []


class Glass:
    """A screen that keeps what it's shown, with the Whisplay's light."""

    def __init__(self, board, spi):
        self.board, self.closed, self.lit = board, False, True

    def show(self, frame):
        assert not self.closed, "shown a picture after it was shut"

    def light(self, on):
        self.lit = bool(on)

    def led(self, r, gr, b):
        assert not self.closed, "its light set after it was shut"
        events.append(("light", r, gr, b))

    def close(self):
        events.append(("shut", self.board))
        self.closed = True


class FakeButton:
    made = []

    def __init__(self, on_press):
        self.on_press, self.closed = on_press, False
        FakeButton.made.append(self)

    def close(self):
        events.append("button put out")
        self.closed = True


made = []


def make_glass(board, spi):
    made.append(Glass(board, spi))
    return made[-1]


def no_fb(*a, **k):
    raise OSError(errno.ENOENT, "No such file or directory: '/dev/fb0'")


def web_rows():
    return {r["key"]: r for s in m.web_settings()["sections"] for r in s["rows"]}


def pi_rows():
    return [k for k, _, _ in m.settings_here(SETTINGS_PAGES["hats"])]


MODEL = S + "/model"
open(MODEL, "w").write("Raspberry Pi Zero 2 W Rev 1.0\x00")
SO.PI_MODEL, SO.is_pc, SO.is_handheld = MODEL, (lambda: False), (lambda: False)
SL.PI_MODEL = MODEL
MM.Framebuffer = no_fb                                 # (no screen on HDMI)
m = g.Media(); m.load_fonts()
m.set_setting("name", "gpi")
m.set_setting("battery", "Off")
m.case = None
toasts = []
real_toast = m.toast
m.toast = lambda text, *a, **k: (toasts.append(text), real_toast(text, *a, **k))[1]
m.lcd_panel = make_glass
m.lcd_run = False                                      # (its light: a step at a time, as the test says)
m.lcd_button_make = FakeButton
m.lcd_spi = S + "/spidev0.0"
open(m.lcd_spi, "wb").close()
m.glow_configs = [S + "/config.txt"]
open(S + "/config.txt", "w").write("dtparam=audio=on\ndtparam=spi=on\n")
m.enter()

m.settings_pick("hat", "1.69 LCD")
m.lcd_tick(m.lcd_due)
check(f"Waveshare's module lit: no light or button for it, and no Light row ({pi_rows()})", made
      and made[-1].board == "1.69 LCD" and m.lcd is not None and m.lcd_blink is None and m.lcd_press is None
      and not FakeButton.made and "lcd_led" not in web_rows() and "lcd_led" not in pi_rows())
m.settings_pick("hat", "Whisplay")
m.lcd_tick(m.lcd_due)
glass = made[-1]
row = web_rows().get("lcd_led") or {}
check(f"the Whisplay lit (its bars): its light and its button with it, and its Light row, under Rotate, on the Pi "
      f"({pi_rows()}) and the web page ({row.get('value')!r} of {row.get('choices')})", glass.board == "Whisplay"
      and m.lcd is not None and isinstance(m.lcd_blink, L.Blinker) and m.lcd_blink.panel is glass
      and FakeButton.made and m.lcd_press is FakeButton.made[-1] and m.lcd_press.on_press == m.lcd_button_heard
      and "lcd_led" in pi_rows() and pi_rows().index("lcd_led") == pi_rows().index("lcd_turn") + 1
      and row.get("value") == "Off" and row.get("choices") == ["Off", "On beat"] and row.get("label") == "Light")

# its light on the beat
m.set_setting("accent", "Blue")
m.music_beat(time.monotonic() + 0.1, 1.0)
check(f"Light off: a beat doesn't flash it ({m.lcd_blink.due})", not m.lcd_blink.due and not m.lcd_led_on())
m.lcd_pick("Time")
off_wanted = m.lcd_wanted()
said = m.web_settings_do({"key": "lcd_led", "value": "On beat"})
check(f"Light, On beat (on the web page: {said}): kept, and music's on party mode's player for its beats, whatever "
      f"it shows (the time: {off_wanted}, then {m.lcd_wanted()})", said == {"ok": True} and not off_wanted
      and m.setting("lcd_led") == "On beat" and m.lcd_led_on() and m.lcd_wanted())
m.set_setting("lcd_led", "On the beat")                # (as a Pietato from before kept it: the choice's name then)
check(f"...kept by its first name, On the beat: read as On beat ({m.setting('lcd_led')!r}), its light on the beat "
      f"still ({m.lcd_led_on()})", m.setting("lcd_led") == "On beat" and m.lcd_led_on())
m.set_setting("lcd_led", "On beat")
t = time.monotonic() + 0.1
m.music_beat(t, 1.0)
m.music_beat(t + 0.2, 1.0, "mid")
check(f"...a beat, the kick drum's: it flashes then, in the accent colour (Blue: blue) ({m.lcd_blink.due}); not the "
      f"rest of the music's", m.lcd_blink.due == [(t, (0, 0, 1))])
del m.lcd_blink.due[:]
m.set_setting("accent", "Gold")
m.music_beat(t, 1.0)
m.set_setting("accent", "Custom")
m.set_setting("accent_rgb", "40,200,60")
m.music_beat(t, 1.0)
m.set_setting("accent_rgb", "96,170,228")
m.music_beat(t, 1.0)
cols = [c for _, c in m.lcd_blink.due]
check(f"...the accent changed: Gold, yellow; your own green, green; your own as it comes (Blue's), blue ({cols})",
      cols == [(1, 1, 0), (0, 1, 0), (0, 0, 1)])
m.set_setting("accent", "Blue")
del m.lcd_blink.due[:]

# a song: its kicks flash it as they're heard
RATE = O.RATE


def kicks(secs, every=0.5, first=0.5):
    """A kick drum each `every` seconds, over a tune's hum and some hiss (as test_glow.py has it): the samples, and
    when each is."""
    tt = np.arange(int(RATE * secs)) / RATE
    sig = np.zeros_like(tt)
    for at in np.arange(first, secs, every):
        on = (tt >= at) & (tt < at + 0.25)
        x = tt[on] - at
        sig[on] += 0.6 * np.sin(2 * np.pi * (60 + 40 * np.exp(-x * 30)) * x) * np.exp(-x * 12)
    sig += 0.05 * np.sin(2 * np.pi * 440 * tt) + 0.02 * np.random.default_rng(1).standard_normal(len(tt))
    return sig, np.arange(first, secs, every)


sig, beats = kicks(4.5)
SONG = HOME + "/Music/Kicks.wav"
with wave.open(SONG, "wb") as wv:
    wv.setnchannels(2); wv.setsampwidth(2); wv.setframerate(RATE)
    wv.writeframes((np.stack([sig, sig], -1) * 32767).astype("<i2").tobytes())
m.volume = 100
m.play([g.item(SONG, "Kicks", "audio", SONG)], 0)
on_party = type(m.proc).__name__
start = m.proc.player.anchor[0] if on_party == "PartyProc" else time.monotonic()
until(lambda: time.monotonic() > start + 4.1, 9)       # (it starts a moment after it's played: from its start)
m.stop()
flashes = list(m.lcd_blink.due)
kicked = [w for w, _ in flashes if w > start + 0.3]  # (the song's own start, out of silence, is a beat too)
errs = [min(abs(w - (start + at)) for at in beats) for w in kicked]
due = [at for at in beats if start + at < time.monotonic() - 0.5]
missed = [at for at in due if not any(abs(w - (start + at)) < 0.04 for w in kicked)]
check(f"a song with a kick drum each half second, on party mode's player ({on_party}): each kick flashes it as it's "
      f"heard ({len(kicked)} of {len(due)}; missed {missed}; the furthest out {max(errs or [9]) * 1000:.0f} ms), in "
      f"blue ({ {c for _, c in flashes} })",
      on_party == "PartyProc" and len(due) >= 6 and not missed and max(errs or [9]) < 0.04
      and {c for _, c in flashes} == {(0, 0, 1)})
del m.lcd_blink.due[:]

# its own colour: Light colour, Custom, and its sliders (the Pi's Settings, and the web page)
SETTINGS = next(k for k, t in enumerate(g.LIBRARY) if t.get("type") == "settings")
m.view, m.tab, m.set_page = "list", SETTINGS, "hats"


def keys():
    return [k for k, _, _ in m.settings_rows()]


LED = [k for k, _ in LED_PARTS]


def px(img, rgb):
    """How many of a picture's pixels are just this colour."""
    a = np.asarray(img.convert("RGB")).reshape(-1, 3)
    return int((a == np.array(rgb)).all(axis=1).sum())


def page_dot():
    """The Settings page drawn, Light colour picked out: how much of it is the light's colour (its dot)."""
    m.set_sel = keys().index("lcd_led_colour")
    m.dirty = True
    m.flush()
    return px(m.fb.last, m.lcd_led_swatch())


wr = web_rows()
row = wr.get("lcd_led_colour") or {}
dot = page_dot()
check(f"Light on the beat: its Light colour row under it, here ({keys()}) and on the web page ({row.get('value')!r} of "
      f"{row.get('choices')}): the accent's, no sliders; beside it, a dot of the colour the light shows (the accent's "
      f"as near as it gets: {m.lcd_led_swatch()}, {row.get('swatch')}; {dot} pixels of it here)",
      keys()[keys().index("lcd_led") + 1] == "lcd_led_colour" and not set(LED) & set(keys())
      and row.get("value") == "Accent" and row.get("choices") == ["Accent", "Custom"]
      and row.get("label") == "Light colour" and not set(LED) & set(wr) and m.lcd_led_swatch() == (0, 0, 255)
      and row.get("swatch") == "#0000ff" and dot >= 150)
m.set_sel = keys().index("lcd_led_colour")
m.press("right")
first = list(m.lcd_blink.due)
wr = web_rows()
at = keys().index("lcd_led_colour")
dot = page_dot()
check(f"...Custom (▶): your own colour, the accent's to start with ({m.setting('lcd_led_rgb')}), with red, green and "
      f"blue sliders under it here ({keys()[at + 1:at + 4]}) and on the web page "
      f"({[(wr.get(k) or {}).get('value') for k in LED]}: each of the dot's, "
      f"{[(wr.get(k) or {}).get('mix') for k in LED]}); "
      f"the dot that colour ({wr['lcd_led_colour'].get('swatch')}; {dot} pixels here); the light flashed once in it, "
      f"to see ({first})", m.setting("lcd_led_colour") == "Custom" and m.setting("lcd_led_rgb") == "96,170,228"
      and keys()[at + 1:at + 4] == LED and [(wr.get(k) or {}).get("value") for k in LED] == [96, 170, 228]
      and all((wr.get(k) or {}).get("kind") == "range" and (wr[k]["min"], wr[k]["max"]) == (0, 255) for k in LED)
      and [(wr.get(k) or {}).get("mix") for k in LED] == [0, 1, 2]
      and all(wr[k].get("mix_of") == "lcd_led_colour" for k in LED) and wr["lcd_led_colour"].get("swatch") == "#60aae4"
      and dot >= 150 and len(first) == 1 and first[0][1] == L.light_levels((96, 170, 228)))
del m.lcd_blink.due[:]
m.set_sel = keys().index("lcd_led_r")
m.press("right")
m.press("right")
m.press("left")
shown = list(m.lcd_blink.due)
m.dirty = True
m.flush()                                              # (its sliders drawn, as Accent color's are)
on_slider = px(m.fb.last, (101, 170, 228))
dots = []
for picked in (True, False):
    strip = Image.new("RGB", (m.fb.w, 60), (0, 0, 0))
    m.accent_slider(ImageDraw.Draw(strip), "lcd_led_g", "Green", 0, 60, 30, picked)
    dots.append(px(strip, (101, 170, 228)))
check(f"...its red slider moved with ◀▶ ({m.setting('lcd_led_rgb')}), the light flashed in it at each step "
      f"({len(shown)}), and the dot's that colour now, beside Light colour and beside the slider you're on "
      f"({on_slider} pixels; that one's: {dots[0]}; the others have none: {dots[1]})",
      m.setting("lcd_led_rgb") == "101,170,228" and len(shown) == 3 and shown[-1][1] == L.light_levels((101, 170, 228))
      and dots[0] >= 150 and on_slider >= 2 * dots[0] - 20 and dots[1] == 0)
del m.lcd_blink.due[:]
said = [m.web_settings_do({"key": "lcd_led_g", "value": 40}), m.web_settings_do({"key": "lcd_led_b", "value": 300}),
        m.web_settings_do({"key": "lcd_led_b", "value": True})]
check(f"...its green slider set on the web page ({said[0]}: {m.setting('lcd_led_rgb')}), and flashed in; 300, or not "
      f"a number: not taken ({said[1:]})", said[0] == {"ok": True} and m.setting("lcd_led_rgb") == "101,40,228"
      and said[1] == said[2] == {"error": "From 0 to 255"} and len(m.lcd_blink.due) == 1)
del m.lcd_blink.due[:]
t = time.monotonic() + 0.1
m.music_beat(t, 1.0)
check(f"...a beat flashes it in your own colour ({m.lcd_blink.due})",
      m.lcd_blink.due == [(t, L.light_levels((101, 40, 228)))])
del m.lcd_blink.due[:]
m.settings_pick("lcd_led_colour", "Accent")
m.music_beat(t, 1.0)
gone = web_rows()
check(f"...back to Accent: the accent's again ({m.lcd_blink.due}), its sliders gone, and the web page's not taken "
      f"there ({m.web_settings_do({'key': 'lcd_led_r', 'value': 10})})", [c for _, c in m.lcd_blink.due]
      == [(0, 0, 1), (0, 0, 1)] and not set(LED) & set(keys()) and not set(LED) & set(gone)
      and m.web_settings_do({"key": "lcd_led_r", "value": 10}) == {"error": "Pick Custom for Light colour first"})
m.settings_pick("lcd_led", "Off")
off_keys = keys()
m.settings_pick("lcd_led", "On beat")
check(f"...Light off: no Light colour row ({off_keys})", "lcd_led_colour" not in off_keys and "lcd_led" in off_keys)
m.view = "home"
del m.lcd_blink.due[:]

# its button: talking to your bot
ears = m.ears
spoke = []
m.voice.stop = lambda unload=False: (spoke.append("stopped"), setattr(m.voice, "speaking", False))


def press(down):
    """The button, as its thread tells of it, then the main loop's next turn."""
    m.lcd_press.on_press(down)
    while m.soon_jobs:
        m.soon_jobs.popleft()()


def listening(state="waiting"):
    ears.want, ears.state, ears.poked, ears.ending, ears.error = ("hey potato", ""), state, False, 0.0, ""


def bot(text):
    open(HOME + "/bot.txt", "w").write("server = 127.0.0.1:11559\nmodel = gemma3:4b\n" + text)


ears.stop()
bot("listen = off\n")
del toasts[:]
press(True)
press(False)
check(f"Listens off: the button says where to turn it on ({toasts})", toasts == ["Turn on Settings > Bot > Listens"]
      and not ears.poked)
bot("")
del toasts[:]
press(True)
press(False)
check(f"...Listens as it comes, with no microphone (the HAT's needs its driver): said ({toasts})",
      toasts == ["No microphone to hear you with"] and not ears.poked)
listening()
del toasts[:]
press(True)
poked, holding, ending = ears.poked, ears.holding, ears.ending
time.sleep(SL.BUTTON_HOLD + 0.05)
press(False)
check(f"listening: pressed, what you say next goes to your bot, no wake phrase, all of it while it's held "
      f"({poked}, {holding}); let go: sent in a moment ({ears.ending - time.monotonic():.2f} s)", poked and holding
      and not ending and 0 < ears.ending - time.monotonic() <= LI.END_GRACE and not ears.holding and not toasts)
listening()
press(True)
press(False)
check(f"...pressed and let go at once: it listens till you stop, as Talk to it does ({ears.poked}, {ears.holding}, "
      f"{ears.ending})", ears.poked and not ears.holding and ears.ending == 0.0)
listening()
m.voice.speaking = True
press(True)
press(False)
check(f"...the bot talking: it's stopped first, then it listens ({spoke}, {ears.poked})", spoke == ["stopped"]
      and ears.poked and not m.voice.speaking)
listening()
m.friend.busy = True
del toasts[:]
press(True)
press(False)
m.friend.busy = False
check(f"...the bot still thinking: said ({toasts})", toasts == ["Still thinking about the last one"]
      and not ears.poked)
listening()
m.ears_busy = lambda: True                             # (a game on, say: it would hear that)
del toasts[:]
press(True)
press(False)
del m.ears_busy
check(f"...something it can't hear you over (a game): said ({toasts})", toasts == ["Your bot can't listen just now"]
      and not ears.poked)
listening("starting")
del toasts[:]
press(True)
press(False)
check(f"...not listening yet (its model loading): said ({toasts})", toasts == ["It isn't listening yet"]
      and not ears.poked)
ears.want, ears.state = None, "off"

# by its button alone, with a Whisplay HAT: no wake phrase, and Vosk's model loaded only while it's used
HAT_MIC = "plughw:CARD=whisplaysound"
starts = []
ears.start = lambda wake, mic="", fallback=True, button=False: starts.append((mic, button))
have_was, SB.have_vosk = SB.have_vosk, lambda: True
m.bot_ear = lambda: HAT_MIC
m.listen_now()
hat = m.lcd_button_listens()
m.bot_ear = lambda: LI.WEB_MIC
m.listen_now()
check(f"the Whisplay HAT: your bot listens by its button alone, Vosk's model loaded only while it's used ({hat}, "
      f"{starts[:1]}); a web page's microphone: as ever ({starts[1:]})", hat
      and starts == [(HAT_MIC, True), (LI.WEB_MIC, False)])
m.bot_ear = lambda: HAT_MIC
ears.want, ears.state, ears.button = ("hey potato", HAT_MIC), "waiting", False
del starts[:]
m.listen_tick(time.monotonic() + 3600)
picked = list(starts)
ears.button = True
del starts[:]
m.hat_now = lambda: L.BOARD_NAMES[0]                  # (a 1.69 inch LCD: no button)
m.listen_tick(time.monotonic() + 7200)
del m.hat_now
m.mics_next = 0.0
check(f"...listening for its wake phrase as the HAT's picked: by its button, at the next look ({picked[:1]}); the "
      f"HAT put away: its wake phrase again ({starts[:1]})", picked[:1] == [(HAT_MIC, True)]
      and starts[:1] == [(HAT_MIC, False)])
ears.button = True
how, note = m.talk_how(), m.listen_note()
ears.button = False
check(f"...said so: how to talk to it ({how!r}, not {m.talk_how()!r}), and Settings > Bot's note ({note})",
      how == "Hold the Whisplay HAT's button and talk to your bot" and m.talk_how() == 'Say "hey potato" to talk to '
      'your bot' and note == ("It listens while you hold the HAT's button", True))
m.view = "home"
said = []
for button in (True, False):
    ears.button, ears.state, ears.error = button, "listening", ""
    m.ears_tick()
    del toasts[:]
    ears.state, ears.error = "error", "The microphone stopped"
    m.ears_tick()
    said.append(list(toasts))
check(f"...trouble once its button's pressed: said wherever you are ({said[0]}); listening for its wake phrase, only "
      f"where you'd look for it, as ever ({said[1]})", said == [["The microphone stopped"], []])
ears.want, ears.state, ears.error, ears.poked = ("hey potato", HAT_MIC), "waiting", "", False
pressed = []
for button in (True, False):
    ears.button, ears.poked = button, False
    m.assist_ask("Shut down the Pi?", lambda: "")
    pressed.append(ears.poked)
m.assist_pending = None
check(f"...a question of its own (\"say yes to go ahead\"): you press its button to answer, it doesn't listen by "
      f"itself ({pressed[0]}); listening for its wake phrase, it does, as ever ({pressed[1]})",
      pressed == [False, True])
del ears.start, m.bot_ear
SB.have_vosk = have_was
ears.want, ears.state, ears.button, ears.poked, ears.error = None, "off", False, False, ""

# put out: its button and its light before its screen
m.web_settings_do({"key": "lcd_led", "value": "On beat"})
blink, press_was = m.lcd_blink, m.lcd_press
listening()
press(True)                                            # (held, as it's put out)
del events[:]
m.lcd_pick("Off")
check(f"the LCD off: its button put out, its light dark, then its screen ({events}); held as it was: let go, what "
      f"was said on its way ({ears.ending > 0}, {ears.holding})", events == [
      "button put out", ("light", 0, 0, 0), ("shut", "Whisplay")] and blink.closed and press_was.closed
      and m.lcd_blink is None and m.lcd_press is None and not m.lcd_led_on() and ears.ending > 0
      and not ears.holding and not m.lcd_pressed)
ears.want, ears.state, ears.poked, ears.ending = None, "off", False, 0.0

# as the Pi's own screen
m.settings_pick("hat", "Whisplay")
m.settings_pick("lcd", "Menus and games")
m.lcd_tick(m.lcd_due)
check(f"Menus and games, the Whisplay as the Pi's own screen: its light and its button there too "
      f"({type(m.fb).__name__})", m.lcd_screen() and isinstance(m.lcd_blink, L.Blinker)
      and m.lcd_blink.panel is m.fb.panel is made[-1] and m.lcd_press is FakeButton.made[-1]
      and not m.lcd_press.closed and m.lcd_led_on())
t = time.monotonic() + 0.1
m.music_beat(t, 1.0)
got = list(m.lcd_blink.due)
m.settings_pick("lcd_led", "Off")
m.music_beat(t, 1.0)
check(f"...a beat flashes it there too ({got}); Light off on the Pi's Settings: not now ({m.lcd_blink.due[1:]})",
      got == [(t, (0, 0, 1))] and m.lcd_blink.due == got and m.setting("lcd_led") == "Off")
blink, press_was = m.lcd_blink, m.lcd_press
del events[:]
m.shutdown()
check(f"...and as Pietato goes: its button and its light put out before its screen ({events})", events == [
      "button put out", ("light", 0, 0, 0), ("shut", "Whisplay")] and blink.closed and press_was.closed)
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}", flush=True)
