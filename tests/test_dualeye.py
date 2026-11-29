"""The DualEye module (pitato/dualeye.py, screens/dualeye.py): Waveshare's 0.71inch DualEye LCD Module on a Pi's pins,
two round screens as a pair of eyes. First the pieces: its five pins asked of the kernel together (on the chip a Pi's
own pins are on, a Pi 5's too; or taken by another program), its SPI written in pieces as big as the kernel takes;
both screens reset and started as dual_eye.py starts them (each command with D/C low, what goes with it high), black,
then lit; a picture sent whole (where it goes, then the picture), and dark and off as they're shut; a picture as the
screens take it (RGB565, the high byte first), turned and mirrored; how often, by the Pi. Then the eyes: both drawn
and sent at first (one drawing for the two), nothing sent while they look the same, an eye that's only its pupil
drifting sent now and then, not every frame; a blink and a wink (by the eye as you look at it, and swapped); a mood
(asleep: shut; in love: hearts); turned, mirrored, dimmer; Which is which; the web page's picture of them; drawn on a
thread of their own, and dark as they're shut. What an eye shows in place of itself: a QR code made here (the
standard's own example of its Reed-Solomon codewords; codes a phone's reader reads, small and large); the time, a
clock, the weather, prices one at a time, what's playing (its beat a ring), how the Pi's doing, the web page's
address, a message (big when it's short, rolling up when it's long), a timer (Done once it's run out), each in turn
(only what there is); drawn only as they change. Dancing: the music's beats, as they're heard, give their irises a
new colour each (Colours), have them look anywhere with a blink each bar (Party), or stay put, their irises swelling
and glowing for longer than as they dance (Pulse); how fast it is; their pupils and irises with it; still once it's
stopped; a timer that's run out surprises them. A picture of yours: a GIF on an eye (blank while it's read, then each
frame as long as it says, round and round, sent only as its frame changes), one across both (swapped too), fitted or
filling the screen, a phone's photo the right way up, one that isn't a picture or none (said on the eye), as their
irises (no pupil over it). Following you: they look where you are (the camera's right their left; mirrored, the other
way), surprised to see you after a while, their pupils bigger as you come nearer, sleepy and then asleep with nobody
there, awake again; not, once it's off. What's moving in a camera's picture; OpenCV's face finder's biggest face; a
camera watched on a thread of its own. Then media mode: Settings > Screen > Waveshare HATs (a page of its own, only
on a Pi with its pins free; B back to Screen, then Settings): DualEye picked with the Pi's SPI off (turned on in
config.txt, a restart asked for), then lit; the OLED, the e-ink and the LED backlight turned off for them, and they
for each of those (the OLED back as it was); None; their colour the accent colour to begin with (as it changes), or
the Bot's; as the Bot looks (its mood, where it looks) or as they're set; Library > Eyes' settings and buttons from
the web page (what each eye shows; a message and a timer, each on an eye of its own; what they're told, as an eye
shows it; the music's beats and how loud it is, whatever the volume; a Pietato that had Sway (there's none now):
Party; a song played while they dance, on party mode's player, its beats heard by them; on the plain player while
they don't), and your picture picked (on an eye of its own; as their irises, across both, fitted; not one that isn't
yours; Remove; one that's been taken away); Look only with a camera plugged in (Follow me: the camera watched, not
while a game's on; taken out, not followed); the Bot bored: the eyes go through it all, dancing to a beat of their
own with no music on (or stay as they are); the page itself (its Eyes tab: the eyes as they look, their settings, a
mood tapped, a blink, a message shown and a timer started, a picture picked from Pick one and Removed; and Settings'
own Waveshare HATs); dark as Pietato goes."""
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

# ---- a QR code -------------------------------------------------------------------------------------------------------
import hashlib
import pitato.qr as Q
import pitato.eyeinfo as I

msg = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]   # (the standard's example: 1-M)
rs = Q.rs_codewords(msg, Q.rs_divisor(10))
check(f"a QR code's Reed-Solomon codewords: as the standard's own example has them ({rs})",
      rs == [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])
check(f"...how much each version holds, at M ({[Q.data_codewords(v) for v in range(1, 11)]})",
      [Q.data_codewords(v) for v in range(1, 11)] == [16, 28, 44, 64, 86, 108, 124, 154, 182, 216])


def bits(m):
    return hashlib.sha1("".join("1" if x else "0" for r in m for x in r).encode()).hexdigest()


GOLD = {"http://10.0.0.5:5432": (25, "dd6a378434659b5c1da961172f0010b0a96de90e"),   # (each read back by a phone's
        "x" * 120: (45, "3049c55d24b38c9720f2f45d236bc8356bcf1677"),                 #  reader, OpenCV's, as it was
        "w" * 213: (57, "256a7cc13163ad3712cb0534fe17807e36fcfe93")}                # made: the address, a version
made_qr = {t: Q.qr_matrix(t) for t in GOLD}                                           # 7 and a version 10)
check(f"QR codes: the web page's address, a version 7 and a version 10, module for module as a reader reads them "
      f"({[(len(made_qr[t]), bits(made_qr[t])[:8]) for t in GOLD]})",
      all((len(made_qr[t]), bits(made_qr[t])) == GOLD[t] for t in GOLD))
m25 = made_qr["http://10.0.0.5:5432"]
finder = [[max(abs(c - 3), abs(r - 3)) not in (2, 4) for c in range(7)] for r in range(7)]
check("...its finder patterns in three corners, its timing pattern between them",
      [row[:7] for row in m25[:7]] == finder and [row[-7:] for row in m25[:7]] == finder
      and [row[:7] for row in m25[-7:]] == finder
      and [m25[6][c] for c in range(8, 17)] == [c % 2 == 0 for c in range(8, 17)])
try:
    Q.qr_matrix("y" * 214)
    too_long = None
except ValueError as ex:
    too_long = str(ex)
check(f"...too long for one here: said ({too_long!r})", too_long == "Too long for a QR code here")

# ---- the info screens -----------------------------------------------------------------------------------------------
os.makedirs(S + "/proc")
for name, text in (("stat", "cpu  100 0 100 800 0 0 0 0 0 0\n"),
                   ("meminfo", "MemTotal: 1000 kB\nMemAvailable: 750 kB\n"),
                   ("uptime", "93784.5 1.0\n"), ("temp", "48500\n")):
    open(f"{S}/proc/{name}", "w").write(text)
views = I.Views(I.Stats(I.stats_files(S + "/proc")))
T0 = 5000.0
INFO = {"clock24": False, "fahrenheit": False,
        "weather": {"temp": "62°", "words": "Partly cloudy", "icon": "partly_day", "hi": "68°", "lo": "51°"},
        "prices": [("AAPL", "$235.86", 1.24), ("BTC", "$97,140", -2.31)],
        "playing": {"title": "Loud in the middle", "artist": "Sam", "pos": 63.0, "at": T0, "length": 180,
                    "paused": False},
        "url": "http://10.0.0.5:5432", "message": "Hello from the web page", "message_at": T0,
        "timer": {"end": T0 + 272, "total": 300}, "wall": time.mktime((2026, 11, 28, 21, 51, 7, 0, 0, -1))}
HOW = {"iris": (70, 125, 195), "info": INFO}


def shown(name, now=T0, beat=None, how=HOW):
    key, paint = views.view(name, how, now, beat)
    return key, paint()


def lit(p):
    return int((p.astype(int).sum(-1) > 120).sum())


pics = {}
for name in I.VIEWS[1:]:
    if name != "Picture":                              # (one of your pictures: dualeye.py's own, below)
        pics[name] = shown(name)
check(f"each thing an eye can show, drawn: something on each ({[(n, lit(p)) for n, (k, p) in pics.items()]})",
      all(p.shape == (D.H, D.W, 3) and lit(p) > 300 for _, p in pics.values()))
k1, _ = shown("Time")
k2, _ = shown("Time", T0 + 0.3)
INFO["wall"] += 1
k3, _ = shown("Time")
INFO["wall"] -= 1
check("the time: drawn again only as it changes (each second)", k1 == k2 and k3 != k1)
prices = [shown("Prices", T0 + k * I.PRICE_SECS)[0] for k in range(3)]
check(f"prices: one at a time, each for a while, round again ({[p[2][0] for p in prices]})",
      [p[2][0] for p in prices] == ["AAPL", "BTC", "AAPL"])
turns = [shown("Each in turn", k * I.TURN_SECS)[0][0] for k in range(5)]
none = dict(INFO, weather=None, prices=[], playing=None)
bare = [views.view("Each in turn", {"iris": (70, 125, 195), "info": none}, k * I.TURN_SECS)[0][0] for k in range(3)]
check(f"each in turn: the time, the weather, prices, what's playing and the Pi, each for a while ({turns}); only "
      f"what there is ({bare})", turns == ["Time", "Weather", "Prices", "Now playing", "System"]
      and bare == ["Time", "System", "Time"])
views.stats.at = -1e9
views.stats.look(T0)
open(S + "/proc/stat", "w").write("cpu  150 0 150 850 0 0 0 0 0 0\n")
views.stats.at = -1e9
key, _ = shown("System", T0 + 2)
check(f"how the Pi's doing: how busy (from two looks), its memory, how warm, how long it's been on ({key[2]})",
      key[2] == (67, 25, 48, False, 93784 // 60))
quiet, _ = shown("Now playing", beat={"pulse": 0.0, "since": None, "bpm": None})
beat_key, on_beat = shown("Now playing", beat={"pulse": 0.9, "since": 0.1, "bpm": 120})
check(f"what's playing: where it is in it ({beat_key[2][2]} s), its beat a ring rolling out, how fast it is",
      beat_key[2][2] == 63 and beat_key[2][-1] == 120 and beat_key != quiet
      and lit(on_beat) > lit(pics["Clock"][1]) // 4)
_, qr_pic = shown("Web page")
paper = int((qr_pic.astype(int).sum(-1) > 700).sum())
check(f"the web page: its QR code, light behind it ({paper} pixels), and its address under it", paper > 3000)
short_key, _ = shown("Message")
long = dict(INFO, message="A message far too long to fit on so small a screen all at once, so it rolls up " * 2)
k_a, _ = shown("Message", T0, how={"iris": (70, 125, 195), "info": long})
k_b, _ = shown("Message", T0 + 1, how={"iris": (70, 125, 195), "info": long})
check(f"a message: big when it's short ({short_key[2][1]}), smaller and rolling up when it's long ({k_a[2][1]}, "
      f"{k_a[2][2]} then {k_b[2][2]})", short_key[2][1] >= 20 and k_a[2][1] < short_key[2][1] and k_b[2][2] > k_a[2][2])
t_run, _ = shown("Timer", T0 + 30)
t_done, done_pic = shown("Timer", T0 + 273)
t_after, _ = shown("Timer", T0 + 272 + I.DONE_SECS + 1)
check(f"a timer: its time left, running down ({t_run[2]}); Done once it's run out ({t_done[2]}); then as it was set",
      t_run[2] == (242, 300, False, True) and t_done[2][2] is True and t_after[2] == (0, 300, False, False))

# ---- an eye showing something else; and dancing ----------------------------------------------------------------------
clock, sc = Clock(), Screens()
eyes = D.Eyes(sc, fps=30, clock=clock, run=False, rng=random.Random(9))
eyes.views = views
eyes.want(show=("Eye", "Time"), info=dict(INFO))
eyes.frame(clock.t)
right = sc.last(1)
_, want_time = shown("Time")
check("an eye set to show the time: that, in its place; the other an eye as ever",
      np.abs(right.astype(int) - (want_time & 0xF8)).max() <= 8 and lid(sc.last(0)) > 2000)
n = len(sc.sent)
for k in range(5):
    clock.t += 1 / 30
    eyes.frame(clock.t)
check("...not sent again while it's the same (only the eye, as it moves)", all(e == 0 for e, _ in sc.sent[n:]))
eyes.want(show=("Eye", "Eye"), info=None, dance="Colours", blinks=False)
t0 = clock.t
for k in range(8):                                     # (a beat each half second: 120 a minute)
    eyes.beat(t0 + 0.5 * (k + 1), 0.8)
irises, about, bpm, pupils = [], [], None, []
while clock.t < t0 + 4.4:
    clock.t += 1 / 30
    eyes.sound(clock.t, 0.9)                           # (loud)
    eyes.frame(clock.t)
    if any(abs(clock.t - (t0 + 0.5 * (k + 1) + 0.25)) < 1 / 60 for k in range(8)):
        irises.append(eyes.keys[0][2])                 # (between two beats: the colour they have)
        about.append(eyes.wandering)
    pupils.append(eyes.pupil_now)
bpm = eyes.music(clock.t, 0.0)["bpm"]
names = {v: n for n, v in D.IRIS_COLOURS.items()}
check(f"Colours: with each beat their irises take a new colour, a bright one ({[names.get(c) for c in irises]}), "
      f"while they look about as ever; how fast it is ({bpm} BPM)", len(irises) >= 7
      and all(names.get(c) in D.BEAT_COLOURS for c in irises) and all(a != b for a, b in zip(irises, irises[1:]))
      and all(about) and bpm == 120 and eyes.beat_n == 8 and "Sway" not in D.DANCES)
check(f"...loud music: their pupils wide ({pupils[-1]:.2f})", pupils[-1] > 0.6)
for k in range(30):
    clock.t += 1 / 30
    eyes.sound(clock.t, 0.1)                           # (quiet)
    eyes.frame(clock.t)
check(f"...quiet: narrower ({eyes.pupil_now:.2f})", eyes.pupil_now < 0.35)
eyes.beat(clock.t + 0.01, 1.0)
clock.t += 0.03
eyes.frame(clock.t)
glow = eyes.keys[0][1][-1]
check(f"...a beat: their irises flare ({glow})", glow > 0.3)
clock.t += D.BEAT_FOR + 0.5
eyes.frame(clock.t)
check(f"the music over: no dance, no beat counted ({eyes.beat_n}), their own colour again", eyes.beat_n == 0
      and not eyes.music(clock.t, 0.0)["playing"] and eyes.keys[0][2] == eyes.wanted["iris"])
eyes.want(dance="Party")
t0 = clock.t
starts, party_lit = [], 0
for k in range(8):
    eyes.beat(t0 + 0.5 * (k + 1), 0.8)
while clock.t < t0 + 4.3:
    clock.t += 1 / 30
    eyes.sound(clock.t, 0.6)
    eyes.frame(clock.t)
    starts.append((eyes.beat_n, eyes.winks[0].t0 is not None, eyes.winks[1].t0 is not None))
    party_lit += eyes.keys[0][1][-1] > 0.25         # (a beat's flare, as they dance)
blinked = sorted({n for n, a, b in starts if a and b})
check(f"Party: a blink with every fourth beat ({blinked}), looking anywhere", 4 in blinked and 8 in blinked
      and 1 not in blinked and 2 not in blinked)
eyes.want(dance="Pulse")
clock.t += D.BEAT_FOR + 0.5
eyes.frame(clock.t)
t0 = clock.t
for k in range(4):
    eyes.beat(t0 + 0.5 * (k + 1), 0.8)
far, swells, pulse_lit = 0.0, [], 0
while clock.t < t0 + 2.3:
    clock.t += 1 / 30
    eyes.sound(clock.t, 0.6)
    eyes.frame(clock.t)
    if eyes.beat_n:                                    # (from its first beat: where the party left them, till then)
        far = max(far, abs(eyes.dance_to[0]))
    swells.append(eyes.keys[0][1][-3])
    pulse_lit += eyes.keys[0][1][-1] > 0.25
check(f"Pulse: they stay put, more or less ({far:.2f}); on each beat their irises swell (by {max(swells):.2f}, then "
      f"back) and glow, for longer than as they dance ({pulse_lit / 4:.1f} frames a beat, {party_lit / 8:.1f} at a "
      f"party)", far < 0.35 and eyes.beat_n == 4 and 0.08 <= max(swells) <= D.SWELL and min(swells) == 0.0
      and pulse_lit / 4 >= 2 * party_lit / 8 and pulse_lit / 4 >= 3)
art = D.EyeArt(D.IRIS_COLOURS["Blue"])
blue = lambda p: int(((p[..., 2].astype(int) - p[..., 0].astype(int)) > 40).sum())
flat, big = blue(art.render(0.0, 0.0, 0.5, 0.0)), blue(art.render(0.0, 0.0, 0.5, 0.0, swell=D.SWELL))
check(f"...swollen, drawn bigger ({flat} pixels of iris, then {big})", big > flat * 1.12)
eyes.want(dance="Off")
clock.t += D.BEAT_FOR + 0.5
eyes.frame(clock.t)
was_to = eyes.dance_to
for k in range(2):
    eyes.beat(clock.t + 0.5 * (k + 1), 0.8)
for k in range(40):
    clock.t += 1 / 30
    eyes.frame(clock.t)
check("Off: beats don't move them", eyes.dance_to == was_to and eyes.wandering)
eyes.want(info={"timer": {"end": clock.t + 0.2, "total": 60}})
clock.t += 0.25
eyes.frame(clock.t)
check(f"a timer that's run out: surprised for a moment, and a blink ({eyes.flash[0]})",
      eyes.flash[0] == "Surprised" and eyes.flash[1] > clock.t and eyes.winks[0].t0 is not None)

# ---- a picture of yours on them; following you -----------------------------------------------------------------------
import pitato.eyepics as EP
import pitato.eyefollow as EF
PICS = HOME + "/Pictures"
shots = [Image.new("RGB", (64, 48), c) for c in ((250, 20, 20), (20, 250, 20), (20, 20, 250))]
shots[0].save(PICS + "/Blink.gif", save_all=True, append_images=shots[1:], duration=[100, 200, 300], loop=0)
halves = Image.new("RGB", (320, 160), (250, 20, 20))
halves.paste((20, 20, 250), (160, 0, 320, 160))
halves.save(PICS + "/Halves.png")
Image.new("RGB", (320, 80), (240, 200, 40)).save(PICS + "/Strip.png")
Image.new("RGB", (60, 60), (20, 230, 60)).save(PICS + "/Green.png")
open(PICS + "/Broken.png", "wb").write(b"not a picture at all")
phone = Image.new("RGB", (200, 100), (250, 20, 20))
phone.paste((20, 20, 250), (0, 50, 200, 100))         # (red at its top, blue at its bottom, as it was kept)
exif = Image.Exif()
exif[0x0112] = 6                                       # (a phone's photo, taken on its side: a quarter turn to see it)
phone.save(PICS + "/Phone.jpg", exif=exif.tobytes(), quality=95)


def hue(p):
    r, gr, b = (int(v) for v in p)
    if r > 180 and gr > 150 and b < 90:
        return "yellow"
    best = max((r, "red"), (gr, "green"), (b, "blue"))
    return best[1] if best[0] > 180 and sorted((r, gr, b))[1] < 90 else "other"


def made(path, how, fit="Fill"):
    return until(lambda: isinstance(eyes.pics.frames(path, how, fit), dict))


clock, sc = Clock(), Screens()
eyes = D.Eyes(sc, fps=30, clock=clock, run=False, rng=random.Random(3))
eyes.want(show=("Picture", "Eye"), picture=PICS + "/Blink.gif", pic_at=clock.t, blinks=False)
eyes.frame(clock.t)
reading = sc.last(0).copy()
ready = made(PICS + "/Blink.gif", "each")
seen, sends = [], []
for t in (0.02, 0.05, 0.15, 0.35, 0.65):               # (its frames: a tenth, two tenths, three tenths of a second)
    clock.t = 1000.0 + t
    n = len(sc.sent)
    eyes.frame(clock.t)
    seen.append(hue(sc.last(0)[80, 80]))
    sends.append(sum(1 for e, _ in sc.sent[n:] if e == 0))
check(f"a GIF of yours on the left eye (Picture): blank while it's read, then each frame for as long as it says, "
      f"round and round ({seen}), sent only as its frame changes ({sends}); the right eye an eye",
      ready and len(np.unique(reading.reshape(-1, 3), axis=0)) == 1 and seen == ["red", "red", "green", "blue", "red"]
      and sends == [1, 0, 1, 1, 1] and lid(sc.last(1)) > 2000)
eyes.want(show=("Picture", "Picture"), picture=PICS + "/Halves.png", pic_way="Across both")
made(PICS + "/Halves.png", "across")
clock.t += 0.05
eyes.frame(clock.t)
across = hue(sc.last(0)[80, 80]), hue(sc.last(1)[80, 80])
eyes.want(swap=True)
clock.t += 0.05
eyes.frame(clock.t)
swapped = hue(sc.last(0)[80, 80]), hue(sc.last(1)[80, 80])
eyes.want(swap=False)
check(f"...across both: its left half on the left eye, its right half on the right ({across}); swapped, still the "
      f"left eye's ({swapped})", across == ("red", "blue") and swapped == ("blue", "red"))
eyes.want(show=("Picture", "Eye"), picture=PICS + "/Strip.png", pic_way="On each eye", pic_fit="Fit")
made(PICS + "/Strip.png", "each", "Fit")
clock.t += 0.05
eyes.frame(clock.t)
p = sc.last(0)
wide = int(sum(hue(p[80, x]) == "yellow" for x in range(160)))
eyes.want(pic_fit="Fill")
made(PICS + "/Strip.png", "each", "Fill")
clock.t += 0.05
eyes.frame(clock.t)
q = sc.last(0)
check(f"...Fit: all of it inside the round screen, its corners too ({wide} across of 160); Fill: the screen filled",
      150 <= wide <= 158 and hue(p[80, 80]) == "yellow" and int(p[40, 80].max()) < 40 and hue(q[10, 80]) == "yellow"
      and hue(q[80, 2]) == "yellow")
eyes.want(picture=PICS + "/Phone.jpg")
made(PICS + "/Phone.jpg", "each")
clock.t += 0.05
eyes.frame(clock.t)
check(f"...a phone's photo, taken on its side: the right way up ({hue(sc.last(0)[80, 40])}, "
      f"{hue(sc.last(0)[80, 120])})", (hue(sc.last(0)[80, 40]), hue(sc.last(0)[80, 120])) == ("blue", "red"))
eyes.want(picture=PICS + "/Broken.png")
clock.t += 0.05
eyes.frame(clock.t)
until(lambda: eyes.pics.frames(PICS + "/Broken.png", "each", "Fill") == "error")
clock.t += 0.05
eyes.frame(clock.t)
broken = eyes.keys[0][1], int(sc.last(0).max())
eyes.want(picture="")
clock.t += 0.05
eyes.frame(clock.t)
check(f"...one that isn't a picture, or none picked: said on the eye ({broken[0]}; {eyes.keys[0][1]})",
      broken[0] == ("picture", PICS + "/Broken.png", "Can't open it") and broken[1] > 60
      and eyes.keys[0][1] == ("picture", "", "No picture yet"))
eyes.want(show=("Eye", "Eye"), picture=PICS + "/Green.png", gaze=(0.0, 0.0), pupil=0.5)
for k in range(20):
    clock.t += 1 / 30
    eyes.frame(clock.t)
plain = hue(sc.last(0)[80, 80]), int(sc.last(0)[80, 80].max())
eyes.want(pic_iris=True)
made(PICS + "/Green.png", "iris")
clock.t += 1 / 30
eyes.frame(clock.t)
irises = hue(sc.last(0)[80, 80]), hue(sc.last(1)[80, 80]), hue(sc.last(0)[80, 12])
check(f"...as their irises: both of them, with no pupil over it ({plain} before; {irises})", plain[1] < 60
      and irises == ("green", "green", "other") and eyes.keys[0][1][-2] == (PICS + "/Green.png", 0))
eyes.want(pic_iris=False, picture="", gaze=None, pupil=None)
check(f"...a picture's made the size it's shown, the last few kept ({EP.KEPT}), a GIF's frames no more than so many "
      f"({EP.MOST_FRAMES}, {EP.MOST_BYTES >> 20} MB)", len(eyes.pics.made) <= EP.KEPT and EP.MOST_FRAMES == 150)

# following you: told where you are (a camera's), they look at you
clock, sc = Clock(), Screens()
eyes = D.Eyes(sc, fps=30, clock=clock, run=False, rng=random.Random(4))
eyes.want(follow=True, blinks=False)
eyes.frame(clock.t)
for k in range(30):
    clock.t += 1 / 30
    eyes.look_at((0.5, -0.4, 0.1))                     # (on the camera's right, a little up, a way off)
    eyes.frame(clock.t)
    if k == 0:
        hello = eyes.flash, eyes.winks[0].t0, eyes.winks[1].t0, clock.t
there = [round(v, 2) for v in eyes.gaze]
check(f"Follow me: someone on the camera's right, a little up: they look at them (to the eyes' left, as they face "
      f"you: {there}); surprised to see them, and a blink ({hello[0][0]})",
      abs(there[0] + 0.65) < 0.03 and abs(there[1] + 0.52) < 0.03 and hello[0][0] == "Surprised"
      and hello[0][1] > hello[3] and hello[1] == hello[2] == hello[3])
far = eyes.pupil_now
for k in range(30):
    clock.t += 1 / 30
    eyes.look_at((0.5, -0.4, 0.35))                    # (nearer: bigger in the picture)
    eyes.frame(clock.t)
check(f"...nearer: their pupils bigger ({far:.2f}, then {eyes.pupil_now:.2f})", 0.3 < far < 0.45
      and eyes.pupil_now > 0.85)
eyes.want(cam_flip=True)
for k in range(30):
    clock.t += 1 / 30
    eyes.look_at((0.5, -0.4, 0.2))
    eyes.frame(clock.t)
check(f"...Camera mirrored (a camera that mirrors its picture): the other way ({eyes.gaze[0]:.2f})",
      abs(eyes.gaze[0] - 0.65) < 0.03)
eyes.want(cam_flip=False)
for k in range(90):                                    # (gone three seconds, then back)
    clock.t += 1 / 30
    eyes.frame(clock.t)
gone, about = eyes.following(eyes.wanted, clock.t), eyes.wandering
clock.t += 1 / 30
eyes.look_at((0.0, 0.0, 0.2))
eyes.frame(clock.t)
soon = eyes.flash[1] > clock.t
for k in range(240):                                   # (gone eight seconds, then back)
    clock.t += 1 / 30
    eyes.frame(clock.t)
clock.t += 1 / 30
eyes.look_at((0.0, 0.0, 0.2))
eyes.frame(clock.t)
check(f"...nobody there: they look about again ({gone}); back soon, nothing said ({soon}); back after a while, "
      f"surprised again ({eyes.flash[0]})", gone == (None, None) and about and not soon
      and eyes.flash[0] == "Surprised" and eyes.flash[1] > clock.t)
for k in range(100):                                   # (nobody there for a minute and a half: a second a frame)
    clock.t += 1.0
    eyes.frame(clock.t)
sleepy = eyes.following(eyes.wanted, clock.t)[1], [round(v, 1) for v in eyes.shapes[0]]
for k in range(210):                                   # (...five minutes)
    clock.t += 1.0
    eyes.frame(clock.t)
asleep = eyes.following(eyes.wanted, clock.t)[1], lid(sc.last(0))
check(f"...nobody there a minute and a half: sleepy ({sleepy[0]}); five minutes: asleep, shut ({asleep})",
      sleepy[0] == "Sleepy" and sleepy[1] == [round(v, 1) for v in D.MOODS["Sleepy"][:6]]
      and asleep[0] == "Asleep" and asleep[1] > 20000)
eyes.look_at((0.0, 0.0, 0.2))
clock.t += 1 / 30
eyes.frame(clock.t)
woke = eyes.following(eyes.wanted, clock.t)
check(f"...someone there again: awake, and surprised ({woke}; {eyes.flash[0]})", woke[1] is None and woke[0]
      and eyes.flash[0] == "Surprised")
eyes.want(follow=False)
clock.t += 1 / 30
eyes.look_at((0.9, 0.9, 0.2))
eyes.frame(clock.t)
check("...Follow me off: told where someone is, they don't look (they look about)",
      eyes.following(eyes.wanted, clock.t) == (None, None) and eyes.watched_at is None)

# where you are, in a camera's picture
a = np.zeros((60, 80), np.uint8)
b = a.copy()
b[10:20, 60:70] = 200
x, y, part = EF.moving(a, b)
c = a.copy()
c[0, 0] = 255
check(f"what's moving: where the picture's changed ({x:.3f}, {y:.3f}, {part:.4f}); nothing, a speck, or a little "
      f"lighter all over: nothing", abs(x - 0.625) < 1e-6 and abs(y + 0.5) < 1e-6 and abs(part - 100 / 4800) < 1e-6
      and EF.moving(a, a) is None and EF.moving(a, c) is None and EF.moving(a, a + 20) is None
      and EF.moving(None, a) is None)


def snap(x, y=100, bright=220):                         # (a camera's picture: something light at x)
    im = Image.new("RGB", (320, 240), (30, 30, 30))
    im.paste((bright, bright, bright), (x, y, x + 40, y + 40))
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    return buf.getvalue()


check(f"...its picture made small and grey to look at ({EF.small_grey(snap(40)).shape})",
      EF.small_grey(snap(40)).shape == (60, 80) and EF.small_grey(snap(40)).dtype == np.uint8)
queue = [(snap(40), 1), (snap(40), 1), (snap(120), 2), (snap(200), 3), None, (b"", 4)]
told = []
f = EF.Follow(lambda: queue.pop(0) if queue else None, told.append, finder=(None, None), run=False)
for k in range(6):
    f.look()
check(f"...a camera's pictures, looked at as they come (not one again): where something's moved, told "
      f"({[(round(t[0], 2), round(t[1], 2)) for t in told]})", f.how == "moving" and f.looks == 3 and len(told) == 2
      and told[0][0] < told[1][0] and all(abs(t[1]) < 0.1 for t in told))


class FakeCv2:
    IMREAD_GRAYSCALE = 0

    @staticmethod
    def imdecode(buf, how):
        return np.zeros((480, 640), np.uint8)

    @staticmethod
    def resize(img, size):
        return np.zeros((size[1], size[0]), np.uint8)

    @staticmethod
    def equalizeHist(img):
        return img


class FakeFaces:
    def __init__(self):
        self.asked = []

    def detectMultiScale(self, img, **how):
        self.asked.append(img.shape)
        return np.array([(40, 60, 40, 40), (200, 80, 80, 80)])


told, faces = [], FakeFaces()
f = EF.Follow(lambda: (b"jpeg", 7), told.append, finder=(FakeCv2, faces), run=False)
f.look()
check(f"...with OpenCV's face finder: the biggest face, in a picture made 400 across ({told}; {faces.asked})",
      f.how == "face" and len(told) == 1 and np.allclose(told[0], (0.2, -0.2, 0.2)) and faces.asked == [(300, 400)]
      and len(EF.face_finder()) == 2)
counter = iter(range(1, 10000))
pictures = [(b"not a picture", 0)]
f = EF.Follow(lambda: pictures.pop(0) if pictures else (snap(40 + 80 * (next(counter) % 2)), next(counter)),
              told.append, finder=(None, None), run=True)
looked = until(lambda: f.looks >= 4, 4)
f.stop()
f.thread.join(2)
check(f"...on a thread of its own: past a picture that isn't one, looking a few times a second, till it's stopped "
      f"({f.looks} looks)", looked and not f.thread.is_alive())

# ---- media mode ------------------------------------------------------------------------------------------------------
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.GROUP_LOG = S + "/gpigroup.json"
g.home_dir = lambda: HOME
SD.home_dir = lambda: HOME                             # (the eyes' screen isn't one of pietato_all's)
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
check(f"Library > Eyes: lit, its rows (on, mood, colour, style, lids, pupils, blinking, a blink now, what each eye "
      f"shows, a message, a timer, dancing, brightness, each eye's turn and mirror, the two swapped, which is which) "
      f"({keys})",
      lib["can"] and lib["on"] and keys == ["dualeye", "dual_mood", "dual_colour", "dual_style", "dual_lids",
                                             "dual_pupils", "dual_blink", "dual_wink", "dual_left", "dual_right",
                                             "dual_message", "dual_timer", "dual_dance", "dual_picture", "dual_pic_way",
                                             "dual_pic_fit", "dual_pic_iris", "dual_bored", "dual_bright",
                                             "dual_turn_l", "dual_turn_r", "dual_mirror_l", "dual_mirror_r",
                                             "dual_swap", "dual_test"]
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

# what each eye shows; a message, a timer
said = [m.web_settings_do({"key": "dual_left", "value": "Clock"}),
        m.web_settings_do({"key": "dual_right", "value": "Eye"})]
check(f"what each eye shows, picked there ({said}): kept, and told to them ({eyes.wanted['show']})",
      all(x == {"ok": True} for x in said) and eyes.wanted["show"] == ("Clock", "Eye")
      and m.dual_setting("dual_left") == "Clock")
m.web_settings_do({"key": "dual_left", "value": "Eye"})
r = m.web_settings_do({"key": "dual_message", "value": "Back at six"})
check(f"a message typed there ({r}): kept, shown on the right eye (neither showed one), and told to them",
      r == {"ok": True, "said": "Shown on the eyes"} and m.setting("dual_message") == "Back at six"
      and m.dual_setting("dual_right") == "Message" and eyes.wanted["info"]["message"] == "Back at six"
      and eyes.wanted["show"] == ("Eye", "Message"))
before = time.time()
r = m.web_settings_do({"key": "dual_timer", "value": "5"})
after = time.time()
row = next(x for x in m.web_dual()["rows"] if x["key"] == "dual_timer")
ends = {f"Ends at {m.clock_text(time.localtime(t + 300))}." for t in (before, after)}
check(f"a timer, 5 minutes ({r}): on the left eye (the right has the message), running, told to them; its row says "
      f"when it ends (not how long it has left: the row's not drawn again every second) ({row['note']!r})",
      r == {"ok": True, "said": "5 minute timer"}
      and m.dual_timer["total"] == 300 and m.dual_setting("dual_left") == "Timer"
      and eyes.wanted["info"]["timer"] == m.dual_timer and row["note"] in ends
      and [b[1] for b in row["buttons"]] == ["1 min", "5 min", "10 min", "25 min", "Stop"])
r = m.web_settings_do({"key": "dual_timer", "value": "0"})
check(f"...Stop ({r}): none", r == {"ok": True, "said": "Timer stopped"} and m.dual_timer is None)
bad = [m.web_settings_do({"key": k, "value": v}) for k, v in (
    ("dual_timer", "soon"), ("dual_timer", "999"), ("dual_message", "x" * 201), ("dual_left", "Fireworks"),
    ("dual_dance", "Tango"))]
check(f"...anything else: not taken ({[x.get('error') for x in bad]})", all("error" in x for x in bad))
m.web_settings_do({"key": "dual_left", "value": "Eye"})
m.web_settings_do({"key": "dual_right", "value": "Eye"})
m.weather.data, m.weather.t = {"temp": 61.6, "code": 2, "is_day": True, "days": [
    {"date": time.strftime("%Y-%m-%d"), "code": 2, "hi": 68.4, "lo": 50.6}]}, time.time() - 60
m.web_addresses = lambda: ("http://gpi.local:5432", "http://10.0.0.5:5432", False)
m.dual_url_at = -1e9


class Playing:
    def poll(self):
        return None


m.proc, m.cur = Playing(), g.item("/x/song.mp3", "Song", "audio", "/x/song.mp3")
m.kind, m.pos, m.paused = "audio", 12.0, False
m.meta = {"title": "Loud in the middle", "artist": "Sam", "length": 180}
info = m.dual_info(("Weather", "Each in turn"))
plain = m.dual_info(("Eye", "Eye"))
m.proc, m.cur = None, None
check(f"what they're told, as an eye shows it: the weather here, with today's high and low; what's playing; prices; "
      f"and only that ({info.get('weather')}; {info.get('playing', {}).get('title')})",
      info["weather"] == {"temp": "62°", "words": "Partly cloudy", "icon": "partly_day", "hi": "68°", "lo": "51°"}
      and info["playing"]["title"] == "Loud in the middle" and info["playing"]["artist"] == "Sam"
      and info["playing"]["pos"] == 12.0 and info["playing"]["length"] == 180 and "prices" in info
      and not {"weather", "playing", "prices", "url"} & set(plain))
check(f"...the web page's address, by number, for its QR code ({m.dual_info(('Web page', 'Eye'))['url']})",
      m.dual_info(("Web page", "Eye"))["url"] == "http://10.0.0.5:5432")

# the music
m.web_settings_do({"key": "dual_dance", "value": "Off"})
off = m.dual_beats_wanted()
m.web_settings_do({"key": "dual_right", "value": "Now playing"})
for_playing = m.dual_beats_wanted()
m.web_settings_do({"key": "dual_right", "value": "Eye"})
m.web_settings_do({"key": "dual_dance", "value": "Party"})
check(f"the music, on party mode's player (it says when each beat's heard): while they dance "
      f"({m.dual_beats_wanted()}), "
      f"or an eye shows what's playing ({for_playing}); not otherwise ({off})", m.dual_beats_wanted() and for_playing
      and not off and g.SETTINGS_DEFAULT.get("dual_dance") is None and SD.DUAL_DEFAULT["dual_dance"] == "Party")
m.set_setting("dual_dance", "Sway")                    # (as it was once: side to side)
was_sway = m.dual_setting("dual_dance")
m.web_settings_do({"key": "dual_dance", "value": "Party"})
check(f"...a Pietato that had Sway (there's no Sway now): Party ({was_sway})", was_sway == "Party"
      and m.dual_setting("dual_dance") == "Party")
tone = np.sin(2 * np.pi * 220 * np.arange(4800) / 48000) * 0.5
pcm = (np.stack([tone, tone], -1) * 32767).astype("<i2").tobytes()
quiet_pcm = (np.stack([tone, tone], -1) * 0.3 * 32767).astype("<i2").tobytes()
eyes.sounds.clear()
t = time.monotonic()
m.music_sound(pcm, t, 1.0)
m.music_sound(quiet_pcm, t + 0.1, 0.3)                 # (the same music at a volume of 30)
levels = [round(x[1], 2) for x in eyes.sounds]
check(f"how loud it is, for them: whatever the volume ({levels})", len(levels) == 2 and levels[0] == levels[1]
      and 0.8 < levels[0] <= 1.0)
eyes.beats.clear()
m.music_beat(t + 0.2, 0.7)
m.music_beat(t + 0.3, 0.9, "mid")                      # (a snare: your boards', not theirs)
check(f"...its beats, for them (a kick drum's) ({list(eyes.beats)})", list(eyes.beats) == [(t + 0.2, 0.7)])
eyes.beats.clear()
eyes.sounds.clear()

# a picture of yours; following you; the Bot, bored
r = m.web_settings_do({"key": "dual_picture", "value": PICS + "/Blink.gif"})
row = next(x for x in m.web_dual()["rows"] if x["key"] == "dual_picture")
check(f"a picture of yours picked for them ({r}): kept, on the right eye (neither showed one), told to them; its row "
      f"says which ({row['value']})", r == {"ok": True, "said": "On the eyes"}
      and m.setting("dual_picture") == PICS + "/Blink.gif" and m.dual_setting("dual_right") == "Picture"
      and eyes.wanted["picture"] == PICS + "/Blink.gif" and eyes.wanted["show"] == ("Eye", "Picture")
      and row["kind"] == "pics" and row["value"] == "Blink.gif" and eyes.wanted["pic_way"] == "On each eye"
      and eyes.wanted["pic_fit"] == "Fill" and not eyes.wanted["pic_iris"])
open(S + "/Elsewhere.png", "wb").write(open(PICS + "/Green.png", "rb").read())
open(PICS + "/notes.txt", "w").write("not a picture")
bad = [m.web_settings_do({"key": "dual_picture", "value": v}) for v in (
    S + "/Elsewhere.png", PICS + "/notes.txt", PICS + "/Gone.png", "Green.png", {"folder": "pictures"})]
check(f"...one that isn't one of your pictures: not taken ({[x.get('error') for x in bad]})",
      all("error" in x for x in bad) and m.setting("dual_picture") == PICS + "/Blink.gif")
m.web_settings_do({"key": "dual_right", "value": "Eye"})
said = [m.web_settings_do({"key": k, "value": v}) for k, v in (("dual_pic_iris", "On"), ("dual_pic_way", "Across both"),
                                                               ("dual_pic_fit", "Fit"))]
r = m.web_settings_do({"key": "dual_picture", "value": PICS + "/Green.png"})
w = eyes.wanted
check(f"...as their irises, across both, fitted: picked, kept, told to them; a picture picked then doesn't take an eye "
      f"({w['show']})", all(x == {"ok": True} for x in said) and r["ok"] and w["pic_iris"]
      and w["show"] == ("Eye", "Eye")
      and w["pic_way"] == "Across both" and w["pic_fit"] == "Fit" and w["picture"] == PICS + "/Green.png")
r = m.web_settings_do({"key": "dual_picture", "value": ""})
check(f"...Remove ({r}): none", r == {"ok": True, "said": "Picture removed"}
      and m.setting("dual_picture") == "" and eyes.wanted["picture"] == "")
m.web_settings_do({"key": "dual_picture", "value": PICS + "/Halves.png"})
for k, v in (("dual_pic_iris", "Off"), ("dual_pic_way", "On each eye"), ("dual_pic_fit", "Fill")):
    m.web_settings_do({"key": k, "value": v})
os.rename(PICS + "/Halves.png", PICS + "/Halves.was")
m.dual_seen = 0.0
m.dual_tick(time.monotonic())
gone = eyes.wanted["picture"]
os.rename(PICS + "/Halves.was", PICS + "/Halves.png")
m.dual_seen = 0.0
m.dual_tick(time.monotonic())
check(f"...a picture that's been taken away: none ({gone!r}), till it's back", gone == ""
      and eyes.wanted["picture"] == PICS + "/Halves.png")

EF.face_finder = lambda: (None, None)                  # (what's moving, whether or not OpenCV's here)
keys = [x["key"] for x in m.web_dual()["rows"]]
no_cam = "dual_look" not in keys and "dual_cam_flip" not in keys
refused = m.web_settings_do({"key": "dual_look", "value": "Follow me"})


class Feed:
    def __init__(self):
        self.n = 0

    def frame(self, timeout=3):
        self.n += 1
        return snap(40 + 120 * (self.n % 2)), self.n   # (someone moving about)


feed = Feed()
cams = [{"id": "0a1b2c3d", "dev": "/dev/video0", "card": "USB Camera"}]
m.camera.own.look = lambda now=False: list(cams)
m.camera.own.pick = lambda path: (feed, None, None, "/") if path == "/usb/0a1b2c3d/" else None
rows_now = {x["key"]: x for x in m.web_dual()["rows"]}
check(f"Look, about the room or following you: not there without a camera plugged in ({no_cam}; "
      f"{refused.get('error')}); with one, there (Camera mirrored once it's Follow me)", no_cam and "error" in refused
      and rows_now["dual_look"]["choices"] == ["About the room", "Follow me"]
      and rows_now["dual_look"]["value"] == "About the room" and "dual_cam_flip" not in rows_now
      and list(rows_now).index("dual_look") == list(rows_now).index("dual_pic_iris") + 1)
r = m.web_settings_do({"key": "dual_look", "value": "Follow me"})
follow = m.dual_follow
for k in range(3):
    follow.look()
check(f"Follow me ({r}): the camera watched, where someone is told to them ({eyes.seen}); Camera mirrored there "
      f"now", r == {"ok": True} and follow is not None and not follow.thread and eyes.wanted["follow"]
      and feed.n == 3 and eyes.seen is not None and "dual_cam_flip" in {x["key"] for x in m.web_dual()["rows"]}
      and m.web_settings_do({"key": "dual_cam_flip", "value": "On"}) == {"ok": True} and eyes.wanted["cam_flip"])
m.game = object()
m.dual_seen = 0.0
m.dual_tick(time.monotonic())
paused = m.dual_follow, eyes.wanted["follow"], follow.stopped.is_set()
m.game = None
m.dual_seen = 0.0
m.dual_tick(time.monotonic())
check(f"...not while a game's on ({paused}); again once it's over", paused == (None, False, True)
      and m.dual_follow is not None and m.dual_follow is not follow and eyes.wanted["follow"])
follow = m.dual_follow
cams.clear()
m.dual_seen = 0.0
m.dual_tick(time.monotonic())
check("...the camera taken out: not following, and Look's gone from Library > Eyes", m.dual_follow is None
      and follow.stopped.is_set() and not eyes.wanted["follow"]
      and "dual_look" not in {x["key"] for x in m.web_dual()["rows"]})
cams.append({"id": "0a1b2c3d", "dev": "/dev/video0", "card": "USB Camera"})
m.web_settings_do({"key": "dual_cam_flip", "value": "Off"})
m.web_settings_do({"key": "dual_look", "value": "About the room"})
check("...About the room: not following", m.dual_follow is None and not eyes.wanted["follow"])
del m.camera.own.look, m.camera.own.pick

m.web_settings_do({"key": "dual_style", "value": "Human"})
m.attract = object()                                   # (the Bot, left alone: screens/attract.py's)
m.weather.t = time.time() - 60
TURN = (8000 * len(SD.BORED_ACTS)) * SD.BORED_SECS     # (the first of what they go through, from here)


def bored(act, secs=1.0):
    return m.dual_want(TURN + SD.BORED_ACTS.index(act) * SD.BORED_SECS + secs)


parade = [bored("moods", t)["mood"] for t in range(10)]
colours = {bored("colours", t)["iris"] for t in range(10)}
around = {bored("around", t / 2)["gaze"] for t in range(8)}
acts = {a: bored(a) for a in SD.BORED_ACTS}
check(f"the Bot bored (left alone): the eyes go through it all, ten seconds each: their moods ({parade}), a robot's, "
      f"their colours ({len(colours)}), a cat's pupils then a heart's, the time and the weather, a dance, your "
      f"picture across both, a look all round", set(parade) == set(SD.PARADE) and acts["robot"]["style"] == "Robot"
      and len(colours) == len(D.IRIS_COLOURS) and acts["pupils"]["pupils"] == "Cat"
      and bored("pupils", 6.0)["pupils"] == "Heart" and acts["info"]["show"] == ("Time", "Weather")
      and acts["info"]["info"]["weather"]["temp"] == "62°" and acts["dance"]["dance"] == "Party"
      and acts["dance"]["show"] == ("Eye", "Eye") and acts["picture"]["show"] == ("Picture", "Picture")
      and acts["picture"]["pic_way"] == "Across both" and len(around) == 8 and None not in around
      and acts["moods"]["style"] == "Human" and SD.BORED_SECS == 10.0)
m.set_setting("dual_picture", "")
TURN7 = (8000 * (len(SD.BORED_ACTS) - 1)) * SD.BORED_SECS
no_pic = [m.dual_bored_act(TURN7 + k * SD.BORED_SECS + 1) for k in range(len(SD.BORED_ACTS) - 1)]
m.set_setting("dual_picture", PICS + "/Halves.png")
check(f"...with no picture picked, all but that ({no_pic})", no_pic == [a for a in SD.BORED_ACTS if a != "picture"])
base = TURN + SD.BORED_ACTS.index("dance") * SD.BORED_SECS
eyes.beats.clear()
eyes.sounds.clear()
n0 = eyes.beat_n
for k in range(40):
    now = base + 0.5 + k * 0.1
    m.dual_seen = 0.0
    m.dual_tick(now)
    eyes.frame(now)
check(f"...its dance, with no music on: a beat of its own, twice a second ({eyes.beat_n - n0} in four seconds)",
      7 <= eyes.beat_n - n0 <= 9 and eyes.wanted["dance"] == "Party" and eyes.music(base + 4.4, 0.0)["playing"])
eyes.beats.clear()
eyes.sounds.clear()
m.web_settings_do({"key": "dual_bored", "value": "Stay as they are"})
stay = bored("robot")["style"], m.dual_bored_act(base + 1)
m.web_settings_do({"key": "dual_bored", "value": "Go through it all"})
m.attract = None
check(f"...When the Bot's bored: Stay as they are: as they're set ({stay}); not bored: as they're set",
      stay == ("Human", None) and bored("robot")["style"] == "Human" and m.dual_bored_act(base + 1) is None)
m.set_setting("dual_picture", "")
m.dual_seen = 0.0
m.dual_tick(time.monotonic())
eyes.frame(time.monotonic())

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

# a song, danced to: through party mode's player, its beats found as it's heard
m.dual_run = True
m.dual_note = ""
m.dual_start()
live = m.dual
open(S + "/bin-aplay", "w").write('''#!/usr/bin/env python3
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
''')
os.makedirs(S + "/bin")
os.rename(S + "/bin-aplay", S + "/bin/aplay")
os.chmod(S + "/bin/aplay", 0o755)
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]
spawned = []


class Proc:
    def __init__(self):
        self.stdin = open(os.devnull, "w")
        self.stdout, self.stderr = iter(()), iter(())
        self.returncode, self.args = None, []

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = 0
        return 0

    def kill(self):
        self.returncode = -9


def spawn(self, args, target):
    self.started = time.monotonic()
    self.proc = Proc()
    spawned.append(target)


g.PlayerScreen.spawn = spawn
RATE = 48000
tt = np.arange(RATE * 5) / RATE
song = np.zeros_like(tt)
for b in np.arange(0.5, 5, 0.5):                       # (a kick drum each half second, as test_glow.py's: 120 a minute)
    on = (tt >= b) & (tt < b + 0.25)
    x = tt[on] - b
    song[on] += 0.6 * np.sin(2 * np.pi * (60 + 40 * np.exp(-x * 30)) * x) * np.exp(-x * 12)
song += 0.05 * np.sin(2 * np.pi * 440 * tt) + 0.02 * np.random.default_rng(1).standard_normal(len(tt))
import wave
SONG = HOME + "/Music/Kicks.wav"
with wave.open(SONG, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes((np.stack([song, song], -1) * 32767).astype("<i2").tobytes())
kicks = g.item(SONG, "Kicks", "audio", SONG)
m.volume = 80
m.play([kicks], 0)
on = type(m.proc).__name__
beats_found = getattr(getattr(m.proc, "player", None), "beats", None) is not None
heard = until(lambda: live.beat_n >= 4, 6)
gaps = sorted(live.gaps)
check(f"a song played while they dance: on party mode's player ({on}), its beats found, and heard by them "
      f"({live.beat_n} so far, half a second apart: {gaps[len(gaps) // 2] if gaps else None}), as it's heard",
      on == "PartyProc" and beats_found and heard and gaps and abs(gaps[len(gaps) // 2] - 0.5) < 0.06
      and not spawned)
m.stop()
m.web_settings_do({"key": "dual_dance", "value": "Off"})
m.play([kicks], 0)
check(f"...Dance to music Off (and no eye on what's playing): on the plain player, as ever ({type(m.proc).__name__})",
      type(m.proc).__name__ == "Proc" and spawned == [SONG])
m.stop()
m.web_settings_do({"key": "dual_dance", "value": "Party"})

# the web page itself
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
        await pg.fill(".set-row[data-key='dual_message'] input", "Hi from the page")
        await pg.click(".set-row[data-key='dual_message'] button:has-text('Show')")
        typed = await asyncio.to_thread(until, lambda: m.setting("dual_message") == "Hi from the page"
                                        and live.wanted["info"]["message"] == "Hi from the page", 5)
        await pg.click(".set-row[data-key='dual_timer'] button:has-text('1 min')")
        timed = await asyncio.to_thread(until, lambda: (m.dual_timer or {}).get("total") == 60, 5)
        shows = (m.dual_setting("dual_left"), m.dual_setting("dual_right"))
        check(f"...a message typed and Show pressed, a timer's button: each on an eye ({shows})", typed and timed
              and sorted(shows) == ["Message", "Timer"])
        await asyncio.sleep(1.0)
        await pg.screenshot(path=S + "/dualeye_web_info.png")
        pick = ".set-row[data-key='dual_picture']"
        await pg.click(pick + " button:has-text('Pick one')")
        await pg.wait_for_selector(pick + " .set-pics .fr-thumb", timeout=8000)
        titles = await pg.eval_on_selector_all(pick + " .fr-thumb", "ts => ts.map((t) => t.title)")
        await pg.screenshot(path=S + "/dualeye_web_pick.png")
        await pg.click(pick + " .fr-thumb[title='Halves.png']")
        picked = await asyncio.to_thread(until, lambda: m.setting("dual_picture") == PICS + "/Halves.png", 5)
        await pg.wait_for_function("(() => { const r = document.querySelector(\"" + pick + "\");"
                                   " return r && r.querySelector('.set-here').textContent === 'Halves.png'"
                                   " && !r.querySelector('.set-pics'); })()", timeout=5000)
        shows = (m.dual_setting("dual_left"), m.dual_setting("dual_right"))
        check(f"...Picture's Pick one: your pictures ({titles}); one tapped: on the eyes, its name in the row, the "
              f"pictures put away ({shows})", picked
              and {"Blink.gif", "Halves.png", "Green.png", "Phone.jpg"} <= set(titles)
              and "notes.txt" not in titles and "Picture" in shows)
        await pg.click(pick + " button:has-text('Remove')")
        removed = await asyncio.to_thread(until, lambda: m.setting("dual_picture") == "", 5)
        check("...Remove: none", removed)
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
