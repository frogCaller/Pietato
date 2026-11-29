"""The DualEye module (pitato/dualeye.py, screens/dualeye.py): Waveshare's 0.71inch DualEye LCD Module on a Pi's pins,
two round screens as a pair of eyes. First the pieces: its five pins asked of the kernel together (on the chip a Pi's
own pins are on, a Pi 5's too; or taken by another program), its SPI written in pieces as big as the kernel takes;
both screens reset and started as dual_eye.py starts them (each command with D/C low, what goes with it high), black,
then lit; a picture sent whole (where it goes, then the picture), and dark and off as they're shut; a picture as the
screens take it (RGB565, the high byte first), turned and mirrored; how often, by the Pi. Then the eyes: both drawn
and sent at first (one drawing for the two), nothing sent while they look the same, an eye that's only its pupil
drifting sent now and then, not every frame; a blink and a wink (by the eye as you look at it, and swapped); a mood
(asleep: shut; in love: hearts); turned, mirrored, dimmer; Which is which; the web page's picture of them; drawn on a
thread of their own, and dark as they're shut. Then media mode: Settings > Screen > Waveshare HATs (a page of its
own, only on a Pi with its pins free; B back to Screen, then Settings): DualEye picked with the Pi's SPI off (turned on
in config.txt, a restart asked for), then lit; the OLED, the e-ink and the LED backlight turned off for them, and they
for each of those (the OLED back as it was); None; their colour the accent colour to begin with (as it changes), or
the Bot's; as the Bot looks (its mood, where it looks) or as they're set; Library > Eyes' settings and buttons from the
web page, and the page itself (its Eyes tab: the eyes as they look, their settings, a mood tapped, a blink; and
Settings' own Waveshare HATs); dark as Pietato goes."""
import ctypes, errno, io, os, shutil, sys, threading, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import numpy as np
from PIL import Image
import pietato_all as g
import pitato.dualeye as D
import pitato.screens.oled as SO
import pitato.screens.dualeye as SD
from pitato.theme import accent_for

S = SP + "/t_dualeye"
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
        time.sleep(0.02)
    return cond()


# ---- its pins: what's asked of the kernel ---------------------------------------------------------------------------
# (linux/gpio.h, written out again, as test_oled.py has it)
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


class Values(ctypes.Structure):
    _fields_ = [("bits", ctypes.c_uint64), ("mask", ctypes.c_uint64)]


def ioc(way, nr, shape):
    return (way << 30) | (ctypes.sizeof(shape) << 16) | (0xB4 << 8) | nr


real_open, real_close, real_ioctl = os.open, os.close, D.fcntl.ioctl


class Kernel:
    """The kernel's GPIO chips: each chip a file (its label and lines), a request for lines answered with a file of
    its own, and what's set on it kept."""

    def __init__(self, chips, busy=()):
        self.chips, self.busy = {}, set(busy)
        self.asked, self.set, self.lines = [], [], {}
        self.open, self.closed = {}, []
        for k, (label, lines) in enumerate(chips):
            path = f"{S}/gpiochip{k}-{len(os.listdir(S))}"
            open(path, "wb").close()
            self.chips[path] = (label, lines)

    def paths(self):
        return list(self.chips)

    def os_open(self, path, flags, *a):
        fd = real_open(path, flags, *a)
        if path in self.chips:
            self.open[fd] = path
        return fd

    def os_close(self, fd):
        if fd in self.open or fd in self.lines:
            self.closed.append(self.open.pop(fd, None) or "lines")
            self.lines.pop(fd, None)
        return real_close(fd)

    def ioctl(self, fd, req, arg=0, *a):
        if fd in self.open and req == ioc(2, 0x01, ChipInfo):
            label, lines = self.chips[self.open[fd]]
            arg[:] = bytes(ChipInfo(name=b"gpiochip", label=label.encode(), lines=lines))
            return 0
        if fd in self.open and req == ioc(3, 0x07, Request):
            r = Request.from_buffer_copy(bytes(arg))
            pins = list(r.offsets[:r.num_lines])
            self.asked.append({"chip": self.chips[self.open[fd]][0], "pins": pins, "by": r.consumer.decode(),
                               "flags": r.config.flags})
            if self.busy & set(pins):
                raise OSError(errno.EBUSY, "Device or resource busy")
            r.fd = real_open(S + "/lines", os.O_RDWR | os.O_CREAT)
            self.lines[r.fd] = [0] * len(pins)
            arg[:] = bytes(r)
            return 0
        if fd in self.lines and req == ioc(3, 0x0F, Values):
            v = Values.from_buffer_copy(bytes(arg))
            for k in range(len(self.lines[fd])):
                if v.mask >> k & 1:
                    self.lines[fd][k] = v.bits >> k & 1
            self.set.append(tuple(self.lines[fd]))
            return 0
        return real_ioctl(fd, req, arg, *a)


class Patched:
    def __init__(self, kernel):
        self.k = kernel

    def __enter__(self):
        os.open, os.close, D.fcntl.ioctl = self.k.os_open, self.k.os_close, self.k.ioctl
        return self.k

    def __exit__(self, *a):
        os.open, os.close, D.fcntl.ioctl = real_open, real_close, real_ioctl


PI5 = [("gpio-brcmstb@107d508500", 32), ("gpio-brcmstb@107d517c00", 17), ("pinctrl-rp1", 54)]
with Patched(Kernel(PI5)) as k:
    lines = D.Lines(chips=k.paths())
    asked = list(k.asked)
    lines.set(rst0=1, rst1=1)
    lines.set(dc=1)
    lines.set(bl0=1, bl1=1, dc=0)
    lines.close()
check(f"its pins: on the chip a Pi's own pins are on (a Pi 5's: not the first), all five asked for together as "
      f"outputs: D/C, the two resets, the two backlights ({asked})",
      asked == [{"chip": "pinctrl-rp1", "pins": [25, 27, 22, 24, 23], "by": "pietato-eyes", "flags": 8}])
check(f"...each set as it's said, the rest left as they were ({k.set}); the chip let go of once they're had, and they "
      f"too as they're shut", k.set == [(0, 1, 1, 0, 0), (1, 1, 1, 0, 0), (0, 1, 1, 1, 1)] and not k.open
      and k.closed.count("lines") == 1)
with Patched(Kernel([("pinctrl-bcm2711", 58)], busy=[24])) as k:
    try:
        D.Lines(chips=k.paths())
        why = None
    except OSError as ex:
        why = ex.errno
check(f"...taken by another program (an OLED HAT's, say): said, and the chip's let go of ({why})",
      why == errno.EBUSY and not k.open and not k.lines)

# ---- its SPI ---------------------------------------------------------------------------------------------------------
BUFSIZ = S + "/bufsiz"
open(BUFSIZ, "w").write("4096\n")
check(f"the most the kernel's SPI takes at once: as it says ({D.spi_piece(BUFSIZ)}), or 4096 when it doesn't say "
      f"({D.spi_piece(S + '/none')})", D.spi_piece(BUFSIZ) == 4096 and D.spi_piece(S + "/none") == 4096)


class Writes:
    """os.write, counted (the file written to as it is)."""

    def __init__(self):
        self.sizes, self.real = [], os.write

    def __enter__(self):
        def write(fd, data):
            self.sizes.append(len(data))
            return self.real(fd, data)
        D.os.write = write
        return self

    def __exit__(self, *a):
        D.os.write = self.real


OUT = S + "/spi"
open(OUT, "wb").close()
pic = bytes(range(256)) * 200
spi = D.EyeSpi(OUT, piece=4096)
with Writes() as w:
    spi.write(pic)
    spi.write(b"\x2c")
spi.close()
check(f"...a picture written in pieces as big as that ({w.sizes}): all of it, in order",
      w.sizes == [4096] * 12 + [2048, 1] and open(OUT, "rb").read() == pic + b"\x2c")


# ---- the two screens -------------------------------------------------------------------------------------------------
class FakeLines:
    def __init__(self, log):
        self.log, self.closed = log, False

    def set(self, **levels):
        self.log.append(("pins", tuple(sorted(levels.items()))))

    def close(self):
        self.closed = True


class FakeSpi:
    def __init__(self, log, eye):
        self.log, self.eye, self.closed = log, eye, False

    def write(self, data):
        self.log.append((self.eye, bytes(data)))

    def close(self):
        self.closed = True


def sent(log, eye):
    """What one screen was sent: [(command, what went with it)], each command's D/C low and the rest's high."""
    out, dc = [], None
    for x in log:
        if x[0] == "pins":
            dc = dict(x[1]).get("dc", dc)
        elif x[0] == eye:
            if dc == 0:
                out.append([x[1][0], b""])
            else:
                out[-1][1] += x[1]
    return [(c, bytes(v)) for c, v in out]


log, waits = [], []
fl = FakeLines(log)
screens = D.Panels([FakeSpi(log, 0), FakeSpi(log, 1)], fl, sleep=waits.append)
pins = [x[1] for x in log if x[0] == "pins"]
start = [(c, v) for c, v in D.INIT] + [(0x36, b"\x00"), (0x20, b""), (0x11, b""), (0x29, b""), (0x2A, D.WINDOW),
                                       (0x2B, D.WINDOW), (0x2C, D.BLACK)]
check(f"both screens reset at once: low, a moment, high, a moment longer ({pins[:2]}, {waits[:2]})",
      pins[0] == (("bl0", 0), ("bl1", 0), ("rst0", 0), ("rst1", 0)) and pins[1] == (("rst0", 1), ("rst1", 1))
      and waits[:2] == [D.RESET_LOW, D.RESET_HIGH])
check(f"...each sent dual_eye.py's start-up (its {len(D.INIT)} commands, each as it sends it), its pixels as they "
      f"come, no inversion, awake; then on, black, and their backlights lit ({[hex(c) for c, _ in sent(log, 0)[-7:]]})",
      sent(log, 0) == start and sent(log, 1) == start and waits[2:] == [D.WAKE_WAIT]
      and pins[-1] == (("bl0", 1), ("bl1", 1)) and D.INIT[0] == (0xFE, b"") and D.INIT[-1][0] == 0xF3
      and (0xBF, b"\x01") in D.INIT and (0x3A, b"\x05") in D.INIT)
dcs = [x for x in pins if dict(x).keys() == {"dc"}]
check(f"...D/C moved only as it changes ({len(dcs)} times, for {len(sent(log, 0)) * 2} commands)",
      len(dcs) < len(sent(log, 0)) * 4 and all(a != b for a, b in zip(dcs, dcs[1:])))
n = len(log)
red = D.rgb565(np.full((D.H, D.W, 3), (255, 0, 0), np.uint8))
screens.show(1, red)
check("a picture: where it goes (all of the screen), then the picture, to that screen alone",
      sent(log[n - 1:], 1)[-3:] == [(0x2A, D.WINDOW), (0x2B, D.WINDOW), (0x2C, red)]
      and not any(x[0] == 0 for x in log[n:]))
screens.close()
check(f"shut: backlights off, black, off and asleep, each; its wires let go of "
      f"({[hex(c) for c, _ in sent(log, 0)[-5:]]})",
      sent(log, 0)[-5:] == [(0x2A, D.WINDOW), (0x2B, D.WINDOW), (0x2C, D.BLACK), (0x28, b""), (0x10, b"")]
      and (("bl0", 0), ("bl1", 0)) in [x[1] for x in log[n:] if x[0] == "pins"] and fl.closed)

# ---- a picture, as the screens take it -------------------------------------------------------------------------------
px = np.zeros((D.H, D.W, 3), np.uint8)
px[0, 0], px[0, 1], px[0, 2], px[0, 3] = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)
b = D.rgb565(px)
check(f"a picture: 16 bits a pixel, the high byte first ({b[:8].hex()}; {len(b)} bytes)",
      b[:8] == bytes.fromhex("f80007e0001fffff") and len(b) == D.W * D.H * 2)
mark = np.zeros((D.H, D.W, 3), np.uint8)
mark[0, 0] = 255                                       # (its top left corner)
turned, mirrored = D.orient(mark, 90, False), D.orient(mark, 0, True)
both = D.orient(mark, 90, True)
check("...turned clockwise for a screen that sits turned, mirrored first if it's mirrored (as dual_eye.py does)",
      turned[0, -1].all() and mirrored[0, -1].all() and both[-1, -1].all() and D.orient(mark, 180, False)[-1, -1].all())
PIS = ("Raspberry Pi 5 Model B Rev 1.0", "Raspberry Pi 4 Model B Rev 1.5", "Raspberry Pi 400 Rev 1.0",
       "Raspberry Pi Compute Module 4 Rev 1.0", "Raspberry Pi Zero 2 W Rev 1.0", "Raspberry Pi 3 Model B Plus Rev 1.3")
check(f"how often: a Pi 5 the most, a Pi 4 (and a 400) less, a Zero 2 W or a Pi 3 less again "
      f"({[D.fps_for(x) for x in PIS]})", [D.fps_for(x) for x in PIS] == [30, 24, 24, 24, 15, 15])


# ---- the eyes --------------------------------------------------------------------------------------------------------
class Screens:
    """Both screens, kept: each picture sent (as a picture again), and whether they're shut."""

    def __init__(self):
        self.sent, self.closed = [], False

    def show(self, eye, data):
        v = np.frombuffer(data, ">u2").reshape(D.H, D.W)
        rgb = np.stack([(v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3], -1).astype(np.uint8)
        self.sent.append((eye, rgb))

    def last(self, eye):
        return next((p for e, p in reversed(self.sent) if e == eye), None)

    def close(self):
        self.closed = True


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


import random
clock, sc = Clock(), Screens()
eyes = D.Eyes(sc, fps=30, clock=clock, run=False, rng=random.Random(5))
eyes.frame(clock.t)
check(f"the eyes: both drawn and sent at first, one drawing for the two ({eyes.drawn}; {[e for e, _ in sc.sent]})",
      [e for e, _ in sc.sent] == [0, 1] and eyes.drawn == 1 and np.array_equal(sc.sent[0][1], sc.sent[1][1]))
eyes.frame(clock.t)
check("...the same moment again: nothing sent", len(sc.sent) == 2)
lid = lambda p: int((p.astype(int).sum(-1) < 60).sum())   # (how much of it is lid: dark)
for k in range(90):                                    # three seconds, 30 frames a second
    clock.t += 1 / 30
    eyes.frame(clock.t)
check(f"...three seconds of looking about and blinking: drawn as they change, not at every frame "
      f"({len(sc.sent) // 2} pictures of 90 frames)", 4 < len(sc.sent) // 2 < 90)
eyes.want(blinks=False)
eyes.motion.next_move = 1e9                            # (held still: only their pupils drift)
eyes.frame(clock.t)
was = len(sc.sent)
for k in range(60):
    clock.t += 1 / 30
    eyes.frame(clock.t)
still = (len(sc.sent) - was) // 2
check(f"...held still, only their pupils drifting: sent now and then ({still} of 60 frames), not every frame",
      still < 40)
eyes.frame(clock.t)
open_lid = lid(sc.last(0))
eyes.blink("left")
n = len(sc.sent)
eyes.frame(clock.t)                                   # (it starts at the next frame...)
clock.t += 0.09                                       # (...and is shut at this point)
eyes.frame(clock.t)
check(f"a wink (left): the left eye shut, the right as it was ({lid(sc.last(0))} of it lid, from {open_lid}; the "
      f"right {lid(sc.last(1))})", lid(sc.last(0)) > open_lid + 5000 and abs(lid(sc.last(1)) - open_lid) < 1500)
clock.t += 0.3
eyes.frame(clock.t)
check("...and open again", abs(lid(sc.last(0)) - open_lid) < 1500)
eyes.want(swap=True)
clock.t += 0.05
eyes.frame(clock.t)
n = len(sc.sent)
eyes.blink("left")
eyes.frame(clock.t)
clock.t += 0.09
eyes.frame(clock.t)
check("...the two swapped (the left eye on CE1): a wink of the left eye is that screen's",
      sc.sent[n:] and lid(sc.last(1)) > open_lid + 5000 and abs(lid(sc.last(0)) - open_lid) < 1500)
eyes.want(swap=False)
clock.t += 0.5
eyes.want(mood="Asleep")
for k in range(30):
    clock.t += 1 / 30
    eyes.frame(clock.t)
check(f"asleep: both shut ({lid(sc.last(0))}, {lid(sc.last(1))} of {D.W * D.H} pixels lid)",
      lid(sc.last(0)) > D.W * D.H * 0.95 and lid(sc.last(1)) > D.W * D.H * 0.95)
eyes.want(mood="Love", gaze=(0.0, 0.0))
for k in range(30):
    clock.t += 1 / 30
    eyes.frame(clock.t)
p = sc.last(0).astype(int)
heart = int(((p[..., 0] > 180) & (p[..., 1] < 90) & (p[..., 2] < 130)).sum())
check(f"in love: hearts for pupils ({heart} pixels of a heart's red)", heart > 200)
eyes.want(mood="Normal")
for k in range(30):
    clock.t += 1 / 30
    eyes.frame(clock.t)
plain = sc.last(0)
eyes.want(turn=(90, 0), mirror=(False, True))
eyes.frame(clock.t)
check("turned (the left eye 90°) and mirrored (the right): each sent as it sits",
      np.array_equal(sc.last(0), np.rot90(plain, -1)) and np.array_equal(sc.last(1), plain[:, ::-1]))
eyes.want(turn=(0, 0), mirror=(False, False), bright=50)
eyes.frame(clock.t)
check(f"dimmer (50%): its pixels half as bright ({int(plain.max())} -> {int(sc.last(0).max())})",
      abs(int(sc.last(0).max()) - int(plain.max()) // 2) <= 8)
eyes.want(bright=100, turn=(180, 0))
eyes.test()
eyes.frame(clock.t)
want_l = D.orient(D.label_picture("L"), 180, False)
check("Which is which: L on the left eye (turned as it sits), R on the right",
      np.abs(sc.last(0).astype(int) - (want_l & 0xF8)).max() <= 8
      and np.abs(sc.last(1).astype(int) - (D.label_picture("R") & 0xF8)).max() <= 8)
clock.t += D.TEST_SECS + 0.1
eyes.frame(clock.t)
check("...for a few seconds, then the eyes again", lid(sc.last(1)) < D.W * D.H * 0.9
      and not np.array_equal(sc.last(1), D.label_picture("R") & 0xF8))
eyes.want(turn=(0, 0))
eyes.frame(clock.t)
png = Image.open(io.BytesIO(eyes.picture()))
corner, middle = png.getpixel((2, 2)), png.getpixel((80, 80))
check(f"the web page's picture of them: the two side by side, each round ({png.size}, {png.mode}; a corner {corner})",
      png.size == (2 * D.W + D.W // 8, D.H) and png.mode == "RGBA" and corner[3] == 0 and middle[3] == 255)
s2 = Screens()
e2 = D.Eyes(s2, fps=30, run=False)
check("...none before they're drawn", e2.picture() is None)
e2 = D.Eyes(s2, fps=30)
drew = until(lambda: len(s2.sent) >= 2, 3)
e2.close()
n = len(s2.sent)
time.sleep(0.15)
check(f"on a thread of their own: drawn ({drew}); shut, dark (the screens shut), nothing more sent",
      drew and s2.closed and len(s2.sent) == n and not e2.thread.is_alive())

# ---- media mode ------------------------------------------------------------------------------------------------------
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.GROUP_LOG = S + "/gpigroup.json"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()


class FB:
    w, h = 640, 480
    last = None
    def show(self, img): FB.last = img.copy()
    def show_part(self, img, box): FB.last = img.copy()
    def invalidate(self): pass
    def close(self): pass


m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
m.set_setting("name", "gpi")
SETTINGS = next(k for k, t in enumerate(g.LIBRARY) if t.get("type") == "settings")
m.view, m.tab, m.set_page = "list", SETTINGS, "display"
toasts = []
real_toast = m.toast
m.toast = lambda text, *a, **k: (toasts.append(text), real_toast(text, *a, **k))[1]


def rows():
    return [k for k, _, _ in m.settings_rows()]


def web_rows():
    return {r["key"]: r for s in m.web_settings()["sections"] for r in s["rows"]}


def sections():
    return {s["id"]: [r["key"] for r in s["rows"]] for s in m.web_settings()["sections"]}


MODEL = S + "/model"
open(MODEL, "w").write("Raspberry Pi 4 Model B Rev 1.5\x00")
check(f"this machine (no Pi): no Waveshare HATs in Settings > Screen, here or on the web page, nor an Eyes tab in its "
      f"Library ({m.dual_can()}; {rows()})", not m.dual_can() and "hats" not in rows() and "hats" not in sections()
      and "hat" not in web_rows() and m.web_catalog()["dual"] is False and m.web_dual()["rows"] == []
      and "error" in m.web_settings_do({"key": "dual_mood", "value": "Happy"})
      and "error" in m.web_settings_do({"key": "hat", "value": "DualEye"}))
SO.PI_MODEL, SO.is_pc, SO.is_handheld = MODEL, (lambda: False), (lambda: False)
SD.PI_MODEL = MODEL
m.case = None
r = rows()
check(f"a Pi on a TV or monitor: Settings > Screen ends with Waveshare HATs, a page of its own (the OLED's, the "
      f"e-ink's and the eyes' rows are in it, not on Screen) ({m.settings_rows()[-1]})",
      r[-1] == "hats" and m.settings_rows()[-1] == ("hats", "Waveshare HATs", None)
      and not {"oled", "eink", "dualeye", "hat_flip"} & set(r) and m.settings_page_value("hats") == "None"
      and "hats" not in [k for k, _, _ in m.settings_root_rows()])
m.set_sel = r.index("hats")
m.press("a")
check(f"...A: its page, a row for which HAT is on the Pi's pins, None to begin with ({m.settings_rows()})",
      m.set_page == "hats" and m.set_sel == 0 and m.settings_rows() == [("hat", "HAT", ["None", "DualEye", "2.23 OLED",
                                                                                         "2.13 e-ink"])]
      and m.hat_value() == "None" and g.SETTINGS_DEFAULT["dualeye"] == "Off")
m.dirty = True
m.flush()
FB.last.convert("RGB").save(S + "/settings_hats_none.png")
check(f"...on the web page: Settings has Waveshare HATs, a part of its own, after Screen ({list(sections())}), and its "
      f"Library an Eyes tab", list(sections()).index("hats") == list(sections()).index("screen") + 1
      and sections()["hats"] == ["hat"] and web_rows()["hat"]["choices"] == ["None", "DualEye", "2.23 OLED",
                                                                              "2.13 e-ink"]
      and web_rows()["hat"]["value"] == "None" and m.web_catalog()["dual"] is True)
m.case = "2w"
in_case = m.dual_can(), "hats" in rows(), "hats" in sections(), m.web_catalog()["dual"]
m.case = None
SO.is_handheld = lambda: True
on_handheld = m.dual_can(), "hats" in rows()
SO.is_handheld, SO.is_pc = (lambda: False), (lambda: True)
on_pc = m.dual_can(), "hats" in rows()
SO.is_pc = lambda: False
check(f"...not in a GPi Case (its screen has the pins: {in_case}), on a handheld ({on_handheld}) or a PC ({on_pc})",
      in_case == (False, False, False, False) and on_handheld == (False, False) and on_pc == (False, False))
m.set_page, m.set_sel = "hats", 0
made = []


def make_screens(paths):
    made.append((paths, Screens()))
    return made[-1][1]


m.dual_panels = make_screens
m.dual_run = False                                     # (each frame drawn here, as the test says)
m.dual_spi = (S + "/spidev0.0", S + "/spidev0.1")
m.glow_configs = [S + "/config.txt"]
open(S + "/config.txt", "w").write("dtparam=audio=on\n")
m.press("right")
conf = open(S + "/config.txt").read()
check(f"▶ DualEye, with the Pi's SPI off: turned on in config.txt (for the next start), and a restart asked for "
      f"({m.hat_value()!r}; {toasts[-1:]})", m.setting("dualeye") == "On" and m.dual is None
      and m.hat_now() == "DualEye" and m.hat_value() == "Restart the Pi" and "dtparam=spi=on" in conf
      and "dtparam=audio=on" in conf and toasts[-1] == "Restart the Pi to turn its SPI on for the eyes" and not made
      and m.settings_rows() == [("hat", "HAT", ["None", "DualEye", "2.23 OLED", "2.13 e-ink"])])
lib = {x["key"]: x for x in m.web_dual()["rows"]}
check(f"...on the web page too: its row says so, and Library > Eyes has a button for the restart "
      f"({web_rows()['hat'].get('status')!r})", web_rows()["hat"].get("status") == "Restart the Pi to turn its "
      "SPI on" and web_rows()["hat"]["value"] == "DualEye" and "dual_reboot" in lib
      and lib["dual_reboot"]["kind"] == "action" and m.web_dual()["status"] == "Restart the Pi")
for p in m.dual_spi:
    open(p, "wb").close()
m.press("left")
check("◀ None: dark, and nothing more said of it", m.setting("dualeye") == "Off" and m.dual is None
      and m.hat_value() == "None")
m.press("right")
eyes = m.dual
check(f"▶ DualEye, with SPI on (after the restart): lit, on both chip selects, as often as a Pi 4 manages; where to "
      f"set how they look, said ({made[-1][0] if made else None}; {eyes.period if eyes else None}; {toasts[-1:]})",
      eyes is not None and len(made) == 1 and made[0][0] == m.dual_spi and abs(eyes.period - 1 / 24) < 1e-9
      and m.hat_value() == "DualEye" and not m.dual_note
      and toasts[-1] == "How the eyes look: the web page's Library > Eyes")
m.dirty = True
m.flush()
FB.last.convert("RGB").save(S + "/settings_hats_eyes.png")
m.press("b")
back1 = m.set_page, [k for k, _, _ in m.settings_rows()][m.set_sel]
m.press("b")
back2 = m.set_page, [k for k, _, _ in m.settings_rows()][m.set_sel]
check(f"B: back to Screen, on Waveshare HATs' row ({back1}); B again: Settings, on Screen's ({back2})",
      back1 == ("display", "hats") and back2 == ("root", "display"))
m.set_page, m.set_sel = "hats", 0
check(f"...left from its page (another tab), Settings comes back on Screen's row ({m.settings_top('hats')})",
      [k for k, _, _ in m.settings_root_rows()][m.settings_top("hats")] == "display")

# their colour: the accent colour, to begin with
accent = accent_for(m.setting("accent"), "Dark")
first = eyes.wanted["iris"]
m.set_setting("accent", "Pink")
m.dual_seen = 0.0
m.dual_tick(time.monotonic())
check(f"their colour: the accent colour, to begin with ({first}), and as it changes ({eyes.wanted['iris']})",
      first == tuple(accent) and eyes.wanted["iris"] == tuple(accent_for("Pink", "Dark"))
      and m.dual_setting("dual_colour") == "Accent")
m.set_setting("accent", "Blue")

# as the Bot looks
looks = {}
for look in ("happy", "sad", "thinking", "listening", "alert", "sleepy", "cool", "curious"):
    m.face_look = lambda look=look: look
    m.dual_seen = 0.0
    m.dual_tick(time.monotonic())
    w = eyes.wanted
    looks[look] = (w["mood"], w["gaze"], w["pupil"])
del m.face_look
check(f"as the Bot looks (Mood: The Bot's, as it comes): happy, sad, surprised, sleepy, cool and curious as its "
      f"face is; thinking, they look up and away; listening, at you, wide ({looks})",
      looks["happy"][0] == "Happy" and looks["sad"][0] == "Sad" and looks["alert"][0] == "Surprised"
      and looks["sleepy"][0] == "Sleepy" and looks["cool"][0] == "Cool" and looks["curious"][0] == "Curious"
      and looks["thinking"] == ("Normal", (-0.55, -0.6), None) and looks["listening"] == ("Normal", (0.0, 0.0), 0.8)
      and looks["happy"][1] is None)
m.friend.conf["colour"] = "Coral"
m.web_settings_do({"key": "dual_colour", "value": "The Bot's"})
check(f"...its colour (Colour: The Bot's), as its Character has it ({eyes.wanted['iris']})",
      eyes.wanted["iris"] == (255, 128, 112))
check(f"...told to them only as it changes ({m.dual_wanted == eyes.wanted})", m.dual_wanted == eyes.wanted)

# Library > Eyes, from the web page
lib = m.web_dual()
keys = [x["key"] for x in lib["rows"]]
check(f"Library > Eyes: lit, its rows (on, mood, colour, style, lids, pupils, blinking, a blink now, brightness, each "
      f"eye's turn and mirror, the two swapped, which is which) ({keys})",
      lib["can"] and lib["on"] and keys == ["dualeye", "dual_mood", "dual_colour", "dual_style", "dual_lids",
                                             "dual_pupils", "dual_blink", "dual_wink", "dual_bright", "dual_turn_l",
                                             "dual_turn_r", "dual_mirror_l", "dual_mirror_r", "dual_swap", "dual_test"]
      and lib["rows"][0]["note"].startswith("Waveshare's 0.71inch DualEye") and "GPIO 25" in lib["rows"][0]["note"])
colours = next(x for x in lib["rows"] if x["key"] == "dual_colour")
check(f"...its colours a swatch each: the accent colour first, the Bot's own next "
      f"({list(colours['colours'].items())[:2]})", colours["choices"][:2] == ["Accent", "The Bot's"]
      and colours["colours"]["Accent"] == "#%02x%02x%02x" % tuple(accent)
      and colours["colours"]["The Bot's"] == "#ff8070" and colours["colours"]["Blue"] == "#467dc3"
      and colours["value"] == "The Bot's")
said = [m.web_settings_do({"key": k, "value": v}) for k, v in (
    ("dual_mood", "Angry"), ("dual_colour", "Green"), ("dual_style", "Robot"), ("dual_lids", "Skin"),
    ("dual_pupils", "Cat"), ("dual_blink", "Off"), ("dual_bright", "75%"), ("dual_turn_l", "90°"),
    ("dual_turn_r", "270°"), ("dual_mirror_l", "On"), ("dual_mirror_r", "Off"), ("dual_swap", "On"))]
w = eyes.wanted
check(f"...each picked there: kept, and the eyes told at once ({w})", all(x == {"ok": True} for x in said)
      and (w["mood"], w["iris"], w["style"], w["lids"], w["pupils"], w["blinks"], w["bright"], w["turn"], w["mirror"],
           w["swap"]) == ("Angry", (85, 150, 90), "Robot", "Skin", "Cat", False, 75, (90, 270), (True, False), True)
      and m.setting("dual_turn_r") == "270°" and w["gaze"] is None)
bad = [m.web_settings_do({"key": k, "value": v}) for k, v in (
    ("dual_mood", "Grumpy"), ("dual_bright", "5%"), ("dual_turn_l", "45°"), ("dual_wink", "middle"),
    ("dual_colour", "#123456"))]
check(f"...anything else: not taken ({[x.get('error') for x in bad]})", all("error" in x for x in bad)
      and eyes.wanted["mood"] == "Angry")
eyes.frame(time.monotonic())
check("...a wink, from its buttons", m.web_settings_do({"key": "dual_wink", "value": "right"}) == {"ok": True}
      and eyes.asked == ["right"])
tested = m.web_settings_do({"key": "dual_test", "value": True})
check(f"...Which is which, from its button ({tested})", tested.get("ok") and eyes.testing())
eyes.test_until = 0.0
for k in range(3):
    eyes.frame(time.monotonic())
lib = m.web_dual()
png = m.web_dual_pic()
check(f"...the page's picture of them, and how many have been sent (it asks again as that changes: {lib['shown']})",
      png and png[:8] == b"\x89PNG\r\n\x1a\n" and lib["shown"] == eyes.sent > 0 and lib["status"] == "")

# the rest of what goes on those pins
for key, value in (("dual_mood", "The Bot's"), ("dual_colour", "Accent"), ("dual_style", "Human"),
                   ("dual_lids", "Dark"), ("dual_pupils", "Round"), ("dual_blink", "On"), ("dual_bright", "100%"),
                   ("dual_turn_l", "0°"), ("dual_turn_r", "0°"), ("dual_mirror_l", "Off"), ("dual_swap", "Off")):
    m.web_settings_do({"key": key, "value": value})
made_oled = []


class FakeWires:
    def __init__(self):
        self.log = []
    def reset(self): self.log.append(("reset",))
    def command(self, data): self.log.append(("c", bytes(data)))
    def data(self, data): self.log.append(("d", bytes(data)))
    def close(self): self.log.append(("closed",))


m.oled_wires = lambda spi: made_oled.append(FakeWires()) or made_oled[-1]
m.oled_spi = S + "/spidev0.0"
del toasts[:]
m.set_page, m.set_sel = "hats", 0
m.press("right")
r = m.settings_rows()
check(f"▶ 2.23 OLED: the eyes go off (their pins), and that's said; the OLED's own rows under it, its bars to begin "
      f"with ({toasts[-1:]}; {[k for k, _, _ in r]})", m.dual is None and eyes.screens.closed
      and m.setting("dualeye") == "Off" and m.oled is not None and m.setting("oled") == "Music bars"
      and toasts[-1:] == ["The eyes are off: the OLED uses their pins"] and m.hat_value() == "2.23 OLED"
      and r[1] == ("oled", "What it shows", ["Music bars", "Time", "Weather", "Prices", "Face", "Each in turn"])
      and r[2][0] == "hat_flip" and sections()["hats"] == ["hat", "oled", "hat_flip"])
m.set_sel = 1
m.press("right")
m.dirty = True
m.flush()
FB.last.convert("RGB").save(S + "/settings_hats_oled.png")
m.set_sel = 0
m.press("left")
check(f"◀ DualEye again: the OLED goes off for them ({toasts[-1:]})", m.dual is not None and m.oled is None
      and m.setting("oled") == "Off" and toasts[-1:] == ["The OLED is off: the eyes use its pins"]
      and [k for k, _, _ in m.settings_rows()] == ["hat"])
m.press("right")
check(f"...▶ 2.23 OLED: back as it was, the time ({m.setting('oled')})", m.setting("oled") == "Time"
      and m.oled is not None and m.dual is None)
m.eink_wires = lambda spi: (_ for _ in ()).throw(OSError(errno.ENODEV, "no"))   # (the e-ink: picked, not lit here)
m.press("right")
check(f"▶ 2.13 e-ink: the OLED goes off, its own row under it, everything to begin with ({m.setting('eink')}; "
      f"{[k for k, _, _ in m.settings_rows()]})", m.oled is None and m.setting("oled") == "Off"
      and m.setting("eink") == "Everything" and [k for k, _, _ in m.settings_rows()][:2] == ["hat", "eink"]
      and m.settings_rows()[1][2] == ["Everything", "Time", "Weather", "Prices", "Face", "Each in turn"])
m.settings_pick("hat", "DualEye")
check("...DualEye: the e-ink's set to Off for them", m.dual is not None and m.setting("eink") == "Off")
m.settings_pick("hat", "2.13 e-ink")
check("...the e-ink again: the eyes go off", m.dual is None and m.setting("dualeye") == "Off"
      and m.setting("eink") == "Everything")
m.press("right")
check(f"▶ None (round again): whichever's on, off ({m.hat_value()})", m.hat_value() == "None"
      and m.setting("eink") == "Off" and m.dual is None and m.oled is None and m.setting("oled") == "Off")
m.settings_pick("hat", "DualEye")
m.glow_start = lambda: None                            # (the LEDs themselves: test_glow.py's)
m.glow_stop = lambda: None
m.glow_pick("glow_on", "On")
check(f"the LED backlight turned on: the eyes go off ({toasts[-1:]})", m.dual is None
      and m.setting("dualeye") == "Off" and toasts[-1:] == ["The eyes are off: the LEDs use their pin"])
m.settings_pick("hat", "DualEye")
check(f"...and the eyes again: the LEDs off ({toasts[-1:]})", m.dual is not None
      and m.glow_setting("glow_on") == "Off" and toasts[-1:] == ["The LED backlight is off: the eyes use its pin"])
m.set_setting("glow_on", "On")                         # (both set, somehow: the LEDs keep the pin)
m.dual_stop()
m.dual_start()
check(f"...both set, somehow: the LEDs keep the pin, and that's said ({m.hat_value()!r})", m.dual is None
      and m.hat_value() == "The LED backlight has its pin")
m.set_setting("glow_on", "Off")
m.dual_start()
check("...the LEDs off: lit", m.dual is not None and m.hat_value() == "DualEye")

# taken by another program
m.dual_stop()
m.dual_panels = lambda paths: (_ for _ in ()).throw(OSError(errno.EBUSY, "Device or resource busy"))
m.dual_start()
check(f"their pins taken by another program: dark, and said ({m.hat_value()!r})", m.dual is None
      and m.hat_value() == "Its pins are in use" and web_rows()["hat"]["tone"] == "bad"
      and m.web_dual()["warn"])
m.dual_panels = make_screens

# the web page itself
m.dual_run = True
m.dual_note = ""
m.dual_start()
live = m.dual
import asyncio, logging
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from werkzeug.serving import make_server


class UI:
    def write(self, *a): pass
    def syn(self): pass


g.list_devices = lambda: []
control = g.Control()
server = g.serve_control(m, control, port=0, key="k" * 32)
done = threading.Event()
main = threading.Thread(target=lambda: g.run(UI(), m, control, stop=done.is_set), daemon=True)
main.start()
sys.path.append(ROOT + "/pitato")
import webui
webui.HOME = HOME; webui.STATIC = S + "/static"; os.makedirs(webui.STATIC + "/fonts")
for f in os.listdir(ROOT + "/static/fonts"):
    shutil.copy(ROOT + "/static/fonts/" + f, webui.STATIC + "/fonts/")
webui.FONTS_DIR = webui.STATIC + "/fonts"
open(S + "/control-key", "w").write("k" * 32)
webui.STATE_FILE = g.STATE_FILE; webui.NET_ROOT = g.NET_ROOT
webui.CONTROL = ("127.0.0.1", server.server_address[1]); webui.CONTROL_KEY = S + "/control-key"
web = make_server("127.0.0.1", 0, webui.app, threaded=True)
threading.Thread(target=web.serve_forever, daemon=True).start()
from playwright.async_api import async_playwright


async def browse():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1180, "height": 900})
        oops = []
        pg.on("pageerror", lambda e: oops.append(str(e)))
        await pg.goto(f"http://127.0.0.1:{web.server_port}/#library")
        await pg.wait_for_selector(".ltab", timeout=10000)
        tabs = await pg.eval_on_selector_all(".ltab", "bs => bs.map((b) => b.textContent)")
        check(f"the page: Library has an Eyes tab, before the Soundboard ({tabs})",
              "Eyes" in tabs and tabs.index("Eyes") == tabs.index("Soundboard") - 1)
        await pg.click(".ltab:has-text('Eyes')")
        await pg.wait_for_function("(() => { const i = document.querySelector('.dl-eyes img');"
                                   " return i && !i.hidden && i.naturalWidth === 340; })()", timeout=8000)
        got = await pg.evaluate("""(() => ({
          rows: [...document.querySelectorAll('.gl-set .set-row')].map((r) => r.dataset.key),
          swatches: [...document.querySelectorAll('.gl-set .swatch')].map((x) => x.getAttribute('aria-label')),
          blinks: [...document.querySelectorAll('.set-row[data-key=dual_wink] button')].map((x) => x.textContent)
        }))()""")
        check(f"...the eyes as they look now, and their settings ({got['rows']})",
              got["rows"] == [x["key"] for x in m.web_dual()["rows"]] and got["swatches"][:2] == ["Accent", "The Bot's"]
              and got["blinks"] == ["Both", "Left", "Right"])
        await pg.screenshot(path=S + "/dualeye_web.png")
        n = live.sent
        await pg.select_option(".set-row[data-key='dual_mood'] select", "Surprised")
        took = await asyncio.to_thread(until, lambda: live.wanted["mood"] == "Surprised"
                                       and m.setting("dual_mood") == "Surprised", 5)
        check("...a mood picked: kept, and the eyes look it", took)
        await pg.click(".set-row[data-key='dual_wink'] button:has-text('Both')")
        blinked = await asyncio.to_thread(until, lambda: live.sent > n + 4, 5)
        check("...Both tapped: they blink", blinked)
        await pg.click(".set-row[data-key='dual_style'] .seg button:has-text('Robot')")
        took = await asyncio.to_thread(until, lambda: live.wanted["style"] == "Robot", 5)
        check("...Robot tapped: a robot's eyes", took)
        await asyncio.sleep(0.6)
        await pg.screenshot(path=S + "/dualeye_web_robot.png")
        await pg.set_viewport_size({"width": 390, "height": 844})
        await asyncio.sleep(0.4)
        wide = await pg.evaluate("document.documentElement.scrollWidth")
        check(f"...on a phone: nothing wider than it ({wide})", wide <= 390)
        await pg.screenshot(path=S + "/dualeye_web_phone.png", full_page=True)
        await pg.set_viewport_size({"width": 1180, "height": 900})
        await pg.goto(f"http://127.0.0.1:{web.server_port}/#settings")
        await pg.wait_for_selector(".set-row[data-key='hat'] .seg button", timeout=10000)
        hats = await pg.evaluate("""(() => {
          const row = document.querySelector(".set-row[data-key='hat']");
          const sec = row.closest('.set-sec');
          return {buttons: [...row.querySelectorAll('.seg button')].map((b) => b.textContent),
                  on: [...row.querySelectorAll('.seg button[aria-pressed=true]')].map((b) => b.textContent),
                  title: sec ? sec.textContent.slice(0, 40) : ''};
        })()""")
        check(f"Settings on the web page: Waveshare HATs, its HAT row, DualEye picked ({hats})",
              hats["buttons"] == ["None", "DualEye", "2.23 OLED", "2.13 e-ink"] and hats["on"] == ["DualEye"]
              and "Waveshare HATs" in hats["title"])
        await pg.locator(".set-row[data-key='hat']").scroll_into_view_if_needed()
        await pg.screenshot(path=S + "/hats_web.png")
        check(f"...no errors on the page ({oops})", not oops)
        await b.close()


asyncio.run(browse())
done.set()
main.join(5)
web.shutdown()
m.shutdown = getattr(m, "shutdown")
lit = m.dual
m.dual_stop()
check("dark as Pietato goes (media mode's shutdown stops them)", m.dual is None and lit.screens.closed
      and "self.dual_stop()" in open(ROOT + "/pitato/media.py").read().split("def shutdown", 1)[1].split("def ", 1)[0])
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
