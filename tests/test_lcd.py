"""A 1.69 inch colour LCD on a Pi's pins (pitato/lcd.py, screens/lcd.py): Waveshare's 1.69inch LCD Module, wired as
Waveshare wires it, or the screen of PiSugar's Whisplay HAT. First the pieces. Each board's pins asked of the kernel
together, on the chip a Pi's own pins are on (a Pi 5's too), each at the level that keeps it dark to begin with (the
Whisplay's backlight and its coloured light: high); taken by another program. Each screen reset, sent its maker's
start-up (each command with D/C low, what goes with it high), made black, then lit (the Whisplay's backlight: low); a
picture's changed part sent alone (where it goes, in the chip's own rows, then its pixels, the high byte first), and
nothing while it's the same; dark and off as it's shut. A picture as the glass takes it, turned each way. What it
shows, upright and on its side: the time (as big as fits), the weather (with and without the days to come), your
prices (a few at a time), the Bot's face (in its own colours), its bars; all of it clear of the glass's round
corners. Then what keeps it up: its bars from the sound as it's heard, falling back; a picture in their place, sent
once; turned; in the accent colour; on a thread of its own, dark as it's shut. Then media mode: Settings > Screen >
HATs has the two (only on a Pi with its pins free); the row going past one: nothing lit, nothing else turned off; left
on one with the Pi's SPI off (turned on in config.txt, a restart asked for; or on, with something else on the
screen's part of it: said), then lit a moment later, its bars to begin with; the other board: the first let go of,
its own pins had; what it shows, each picture as its row's set;
Rotate; the accent colour as it changes; a song on party mode's player while its bars are picked, its sound on them;
the OLED, the e-ink, the eyes and the LED backlight turned off for it, and it for each of those; its pins in use; the
web page's Settings, and the page itself (a HAT picked from its list, its own rows under it, each set there); dark as
Pietato goes."""
import ctypes, errno, os, shutil, sys, threading, time, wave
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import numpy as np
from PIL import Image
import pietato_all as g
import pitato.lcd as L
import pitato.oled as O
import pitato.screens.oled as SO
import pitato.screens.lcd as SL
from pitato.face import face_colours, face_shape
from pitato.theme import accent_for

S = SP + "/t_lcd"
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


# ---- its pins: what's asked of the kernel ----------------------------------------------------------------------------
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


OUTPUT_VALUES = 2                                      # (linux/gpio.h: GPIO_V2_LINE_ATTR_ID_OUTPUT_VALUES)
real_open, real_close, real_ioctl = os.open, os.close, L.fcntl.ioctl


class Kernel:
    """The kernel's GPIO chips: each chip a file (its label and lines), a request for lines answered with a file of
    its own (each line at the level the request says it starts at, or low), and what's set on it kept."""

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
            start = [0] * len(pins)
            for a in r.config.attrs[:r.config.num_attrs]:
                if a.attr.id == OUTPUT_VALUES:
                    start = [a.attr.values >> k & 1 if a.mask >> k & 1 else start[k] for k in range(len(pins))]
            self.asked.append({"chip": self.chips[self.open[fd]][0], "pins": pins, "by": r.consumer.decode(),
                               "flags": r.config.flags, "start": start})
            if self.busy & set(pins):
                raise OSError(errno.EBUSY, "Device or resource busy")
            r.fd = real_open(S + "/lines", os.O_RDWR | os.O_CREAT)
            self.lines[r.fd] = list(start)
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
        os.open, os.close, L.fcntl.ioctl = self.k.os_open, self.k.os_close, self.k.ioctl
        return self.k

    def __exit__(self, *a):
        os.open, os.close, L.fcntl.ioctl = real_open, real_close, real_ioctl


PI5 = [("gpio-brcmstb@107d508500", 32), ("gpio-brcmstb@107d517c00", 17), ("pinctrl-rp1", 54)]
with Patched(Kernel(PI5)) as k:
    lines = L.Lines("1.69 LCD", chips=k.paths())
    asked = list(k.asked)
    lines.set(rst=1)
    lines.set(dc=1, bl=1)
    lines.set(dc=0)
    lines.close()
check(f"Waveshare's module, its pins: on the chip a Pi's own pins are on (a Pi 5's: not the first), all three asked "
      f"for together as outputs, as Waveshare wires them (its D/C on 25, its reset on 27, its backlight on 18), each "
      f"low to begin with: in reset, and dark ({asked})",
      asked == [{"chip": "pinctrl-rp1", "pins": [25, 27, 18], "by": "pietato-lcd", "flags": 8, "start": [0, 0, 0]}])
check(f"...each set as it's said, the rest left as they were ({k.set}); the chip let go of once they're had, and they "
      f"too as they're shut", k.set == [(0, 1, 0), (1, 1, 1), (0, 1, 1)] and not k.open
      and k.closed.count("lines") == 1)
with Patched(Kernel([("pinctrl-bcm2835", 54)])) as k:
    lines = L.Lines("Whisplay", chips=k.paths())
    asked = list(k.asked)
    lines.set(rst=1)
    lines.set(bl=0)
    lines.close()
check(f"the Whisplay HAT's: its own six (its D/C on 27, its reset on 4, its backlight on 22, its coloured light on 25, "
      f"24 and 23), its backlight and its light high to begin with: both are lit by a low pin, so both stay dark "
      f"({asked})", asked == [{"chip": "pinctrl-bcm2835", "pins": [27, 4, 22, 25, 24, 23], "by": "pietato-lcd",
                               "flags": 8, "start": [0, 0, 1, 1, 1, 1]}])
check(f"...its light's pins never moved from there, as the screen's are set ({k.set})",
      k.set == [(0, 1, 1, 1, 1, 1), (0, 1, 0, 1, 1, 1)])
with Patched(Kernel([("pinctrl-bcm2711", 58)], busy=[18])) as k:
    try:
        L.Lines("1.69 LCD", chips=k.paths())
        why = None
    except OSError as ex:
        why = ex.errno
check(f"...taken by another program (a sound card's, say): said, and the chip's let go of ({why})",
      why == errno.EBUSY and not k.open and not k.lines)
check(f"the two boards are Settings > Screen > HATs' last two ({L.BOARD_NAMES}; {g.HATS})",
      L.BOARD_NAMES == ("1.69 LCD", "Whisplay") == tuple(g.HATS[-2:]) == SL.LCD_HATS
      and g.HATS[:4] == ["None", "DualEye", "2.23 OLED", "2.13 e-ink"])


# ---- the screen ------------------------------------------------------------------------------------------------------
class FakeLines:
    def __init__(self, log):
        self.log, self.closed = log, False

    def set(self, **levels):
        self.log.append(("pins", tuple(sorted(levels.items()))))

    def close(self):
        self.closed = True


class FakeSpi:
    def __init__(self, log):
        self.log, self.closed = log, False

    def write(self, data):
        self.log.append(("spi", bytes(data)))

    def close(self):
        self.closed = True


def sent(log):
    """What the screen was sent: [(command, what went with it)], and whether each command went with D/C low and the
    rest with it high."""
    out, dc, right = [], None, True
    for x in log:
        if x[0] == "pins":
            dc = dict(x[1]).get("dc", dc)
        elif dc == 0 and len(x[1]) == 1:
            out.append((x[1][0], b""))
        elif dc == 1 and out:
            out[-1] = (out[-1][0], out[-1][1] + x[1])
        else:
            right = False
    return out, right


# each maker's own start-up, written out again: Waveshare's (its LCD_1inch69's), and PiSugar's (its whisplay.py's)
WAVESHARE = [
    (0x36, "00"), (0x3A, "05"), (0xB2, "0B0B003335"), (0xB7, "11"), (0xBB, "35"), (0xC0, "2C"), (0xC2, "01"),
    (0xC3, "0D"), (0xC4, "20"), (0xC6, "13"), (0xD0, "A4A1"), (0xD6, "A1"),
    (0xE0, "F0060B0A0926293341181615292D"), (0xE1, "F00408080703283240" "3B19182A2E"), (0xE4, "250000"),
    (0x21, ""), (0x11, ""), (0x29, "")]
WHISPLAY = [
    (0x11, ""), (0x36, "C0"), (0x3A, "05"), (0xB2, "0C0C003333"), (0xB7, "35"), (0xBB, "32"), (0xC2, "01"),
    (0xC3, "15"), (0xC4, "20"), (0xC6, "0F"), (0xD0, "A4A1"),
    (0xE0, "D0080E0909053133481714153134"), (0xE1, "D0080E0909153133481714153134"), (0x21, ""), (0x29, "")]
WHOLE = [(0x2A, bytes([0, 0, 0, 239])), (0x2B, bytes([0, 20, 1, 43])), (0x2C, bytes(240 * 280 * 2))]
BLACK = np.zeros((280, 240), np.uint16)

for board, start_up, on in (("1.69 LCD", WAVESHARE, 1), ("Whisplay", WHISPLAY, 0)):
    log, slept = [], []
    p = L.Panel(FakeSpi(log), FakeLines(log), board, sleep=slept.append)
    got, right = sent(log)
    want = [(c, bytes.fromhex(d)) for c, d in start_up]
    resets = [dict(x[1])["rst"] for x in log if x[0] == "pins" and "rst" in dict(x[1])]
    first = next(k for k, x in enumerate(log) if x[0] == "spi")
    check(f"{board}: reset first (its pin high, low, high: {resets}, held {slept[:3]}), then its maker's start-up, "
          f"command by command ({len(want)} of them: each with D/C low, what goes with it high), a wait after it's "
          f"woken ({slept[3:]})", resets == [1, 0, 1] and slept == [0.01, 0.02, 0.15, 0.12] and right
          and got[:len(want)] == want and all(x[0] == "pins" for x in log[:first]) and first == 4)
    check(f"...made black all over before it's lit (where: its 240 columns, and the chip's rows 20 to 299, the "
          f"glass's 280; then every pixel), and only then its backlight on (its pin {'high' if on else 'low'})",
          got[len(want):] == WHOLE and log[-1] == ("pins", (("bl", on),)) and p.lit is True
          and [x for x in log if x[0] == "pins" and "bl" in dict(x[1])] == [log[-1]])
    at = len(log)
    frame = BLACK.copy()
    frame[100:103, 50:60] = 0xF81F
    n = p.show(frame)
    got, right = sent(log[at:])
    check(f"...a picture with a block of it changed: that block alone sent ({n} pixels: its columns 50 to 59, its "
          f"rows 100 to 102 as the chip's 120 to 122, then its pixels, the high byte first)", n == 30 and right
          and got == [(0x2A, bytes([0, 50, 0, 59])), (0x2B, bytes([0, 120, 0, 122])), (0x2C, b"\xf8\x1f" * 30)])
    at = len(log)
    again = p.show(frame.copy())
    frame2 = frame.copy()
    frame2[0, 0], frame2[279, 239] = 0x07E0, 0x001F
    n = p.show(frame2)
    got, right = sent(log[at:])
    check(f"...the same again: nothing sent ({again}); two pixels changed, far apart: the smallest block with both "
          f"({n} pixels)", again == 0 and n == 240 * 280 and got[0] == (0x2A, bytes([0, 0, 0, 239]))
          and got[1] == (0x2B, bytes([0, 20, 1, 43])) and got[2][1][:2] == b"\x07\xe0"
          and got[2][1][-2:] == b"\x00\x1f" and got[2][1][2 * (100 * 240 + 50):][:2] == b"\xf8\x1f")
    at = len(log)
    p.light(True)
    p.light(False)
    p.light(False)
    lit = [x for x in log[at:] if x[0] == "pins"]
    p.light(True)
    at = len(log)
    p.close()
    got, right = sent(log[at + 1:])
    check(f"...its backlight moved only as it changes ({lit}); shut: its backlight off first, the screen off and "
          f"asleep, and its wires let go of", lit == [("pins", (("bl", 1 - on),))]
          and log[at] == ("pins", (("bl", 1 - on),)) and got == [(0x28, b""), (0x10, b"")] and right
          and p.spi.closed and p.lines.closed)
    check("...its coloured light's pins: never touched by the screen", not any(
        set(dict(x[1])) & {"red", "green", "blue"} for x in log if x[0] == "pins"))

# on the Pi itself: its SPI as a file, its pins the kernel's
SPI = S + "/spidev0.0"
open(SPI, "wb").close()
open(S + "/bufsiz", "w").write("4096\n")
with Patched(Kernel([("pinctrl-bcm2835", 54)])) as k:
    real_sleep, L.time.sleep = L.time.sleep, lambda s: None
    try:
        p = L.panel("Whisplay", SPI, chips=k.paths())
    finally:
        L.time.sleep = real_sleep
    at_start = list(k.set[-1])
    p.close()
    after = list(k.set[-1])
raw = open(SPI, "rb").read()
check(f"panel(): the Whisplay's screen on a Pi's SPI and pins, started ({len(raw)} bytes written: its start-up, then "
      f"the black picture), lit (its backlight's pin low: {at_start}), and dark again as it's shut ({after})",
      raw.startswith(b"\x11\x36\xc0\x3a\x05") and raw.endswith(b"\x28\x10") and len(raw) > 240 * 280 * 2
      and at_start[2] == 0 and after[2] == 1 and at_start[3:] == [1, 1, 1] and not k.lines)
with Patched(Kernel([("pinctrl-bcm2835", 54)], busy=[27])) as k:
    try:
        L.panel("1.69 LCD", SPI, chips=k.paths())
        why = None
    except OSError as ex:
        why = ex.errno
check(f"...its pins taken: said ({why}), and nothing's left open", why == errno.EBUSY and not k.open and not k.lines)

# ---- a picture, as the glass takes it --------------------------------------------------------------------------------
check(f"a colour as the screen takes it, 16 bits: red {L.rgb565((255, 0, 0)):#06x}, green "
      f"{L.rgb565((0, 255, 0)):#06x}, blue {L.rgb565((0, 0, 255)):#06x}, white {L.rgb565((255, 255, 255)):#06x}",
      (L.rgb565((255, 0, 0)), L.rgb565((0, 255, 0)), L.rgb565((0, 0, 255)), L.rgb565((255, 255, 255)),
       L.rgb565((8, 4, 8))) == (0xF800, 0x07E0, 0x001F, 0xFFFF, 0x0821))
check(f"the picture's size, as the glass is turned: upright {L.lcd_size(0)} and {L.lcd_size(180)}, on its side "
      f"{L.lcd_size(90)} and {L.lcd_size(270)}", L.lcd_size(0) == L.lcd_size(180) == (240, 280)
      and L.lcd_size(90) == L.lcd_size(270) == (280, 240))
where = {}
for turn in (0, 90, 180, 270):
    img = Image.new("RGB", L.lcd_size(turn), (0, 0, 0))
    img.putpixel((0, 0), (255, 0, 0))                  # (its top left: red; the pixel to its right: green)
    img.putpixel((1, 0), (0, 255, 0))
    f = L.frame_of(img, turn)
    red, green = np.argwhere(f == 0xF800), np.argwhere(f == 0x07E0)
    where[turn] = (f.shape, f.dtype == np.uint16, tuple(int(v) for v in red[0][::-1]),
                   tuple(int(v) for v in green[0][::-1]))
check(f"a picture as the glass has it (always 280 rows of 240), turned clockwise: its top left corner goes to the "
      f"glass's top left, top right, bottom right, bottom left ({ {t: w[2] for t, w in where.items()} }), the pixel "
      f"beside it round with it", all(w[0] == (280, 240) and w[1] for w in where.values())
      and [where[t][2] for t in (0, 90, 180, 270)] == [(0, 0), (239, 0), (239, 279), (0, 279)]
      and [where[t][3] for t in (0, 90, 180, 270)] == [(1, 0), (239, 1), (238, 279), (0, 278)])

# ---- what it shows ---------------------------------------------------------------------------------------------------
TINT = (80, 160, 255)
UPRIGHT, SIDE = (240, 280), (280, 240)
BG, TEXT = (9, 9, 10), (236, 233, 226)


def box(img, back=BG):
    """Where a picture isn't its background: (left, top, right, bottom), or None."""
    a = np.asarray(img.convert("RGB")).astype(int)
    return Image.fromarray(((np.abs(a - np.array(back)).sum(axis=2) > 24) * 255).astype(np.uint8)).getbbox()


def clear_corners(img, back=BG, r=22):
    """Nothing's drawn where the glass's round corners cut it (a corner of radius r, and a little in from each
    edge)."""
    W, H = img.size
    b = box(img, back)
    if b is None:
        return True
    a = np.abs(np.asarray(img.convert("RGB")).astype(int) - np.array(back)).sum(axis=2) > 24
    yy, xx = np.mgrid[0:H, 0:W]
    cut = np.zeros((H, W), bool)
    for cx, cy in ((r, r), (W - 1 - r, r), (r, H - 1 - r), (W - 1 - r, H - 1 - r)):
        corner = (abs(xx - cx) <= r) & (abs(yy - cy) <= r) & (np.sign(xx - cx) == np.sign(cx - W / 2)) \
            & (np.sign(yy - cy) == np.sign(cy - H / 2))
        cut |= corner & ((xx - cx) ** 2 + (yy - cy) ** 2 > r * r)
    return not (a & cut).any() and b[0] >= 8 and b[1] >= 8 and b[2] <= W - 8 and b[3] <= H - 8


def has(img, colour, least=20):
    """This many of its pixels, at least, are this colour (near enough)."""
    a = np.asarray(img.convert("RGB")).astype(int)
    return int((np.abs(a - np.array(colour)).sum(axis=2) < 40).sum()) >= least


shots = {}
ok_time = []
for size in (UPRIGHT, SIDE):
    short = L.lcd_time(size, "5:10", "PM", "Tuesday", "December 1", TINT)
    long_ = L.lcd_time(size, "12:59", "AM", "Wednesday", "September 30", TINT)
    plain = L.lcd_time(size, "23:59", "", "", "", TINT)
    shots[("time", size)] = short
    bs, bl, bp = box(short), box(long_), box(plain)
    ok_time.append((short.size == size, clear_corners(short) and clear_corners(long_) and clear_corners(plain),
                    has(short, TEXT, 800) and has(short, TINT, 60), not has(plain, TINT, 1),
                    bl[2] - bl[0] <= size[0] - 2 * L.EDGE, bp[3] - bp[1] < bs[3] - bs[1],
                    abs((bs[0] + bs[2]) / 2 - size[0] / 2) < 6))
check(f"the time, upright and on its side: as big as fits across (a long one too), its AM or PM beside it, the day "
      f"above it in the accent colour and the date under it (neither: just the time, smaller top to bottom), in the "
      f"middle, clear of the glass's round corners ({ok_time})", all(all(x) for x in ok_time))
COMING = (("Thu", "rain", "64°", "50°"), ("Fri", "sun", "70°", "52°"), ("Sat", "overcast", "66°", "49°"))
ok_wx = []
for size in (UPRIGHT, SIDE):
    full = L.lcd_weather(size, "62°", "Partly cloudy", "partly_day", "68°", "51°", COMING, TINT)
    bare = L.lcd_weather(size, "-12°", "Thunderstorm with heavy hail", "storm", "", "", (), TINT)
    shots[("weather", size)] = full
    bf, bb = box(full), box(bare)
    ok_wx.append((full.size == size, clear_corners(full) and clear_corners(bare), has(full, TINT, 30),
                  not has(bare, TINT, 1), bf[3] - bf[1] > bb[3] - bb[1] + 60,
                  abs((bb[1] + bb[3]) / 2 - size[1] / 2) < 14, abs((bf[1] + bf[3]) / 2 - size[1] / 2) < 14))
check(f"the weather: its picture, how warm, its words, today's high and low and the next three days (their names in "
      f"the accent colour); or just the first three, with no forecast: all of it in the middle either way, clear of "
      f"the corners ({ok_wx})", all(all(x) for x in ok_wx))
PRICES = [("AAPL", "$235.86", 1.24), ("MSFT", "$420.50", 0.5), ("NVDA", "$140.11", -1.0), ("BTC", "$97,140", -2.31),
          ("DOGE", "$0.1234", None), ("ETH", "$3,612.55", 0.1)]
ok_pr = []
for size in (UPRIGHT, SIDE):
    most = L.PRICE_ROWS[size[0] > size[1]]
    lot = L.lcd_prices(size, PRICES, TINT)
    two = L.lcd_prices(size, PRICES[:2], TINT)
    shots[("prices", size)] = lot
    b6, b2 = box(lot), box(two)
    ok_pr.append((most, clear_corners(lot) and clear_corners(two), has(lot, (70, 200, 120), 20),
                  has(lot, (235, 80, 80), 20), has(two, (70, 200, 120), 20) and not has(two, (235, 80, 80), 1),
                  (most - 1) * L.PRICE_ROW < b6[3] - b6[1] <= most * L.PRICE_ROW,
                  abs((b2[1] + b2[3]) / 2 - size[1] / 2) < 8))
check(f"your prices: {L.PRICE_ROWS[False]} at a time upright, {L.PRICE_ROWS[True]} on its side (the rest left for the "
      f"next lot), each one's ticker with how far it's moved under it (up: green; down: red; not known: left out), "
      f"its price on the right; fewer: in the middle ({ok_pr})", all(all(x[1:]) for x in ok_pr)
      and [x[0] for x in ok_pr] == [5, 4])
COLOUR, BACK = face_colours("Sky", "Navy")
ok_face = []
for size in (UPRIGHT, SIDE):
    face = L.lcd_face(size, "idle", face_shape(), False, 0.05, COLOUR, BACK)
    lashes = L.lcd_face(size, "happy", face_shape(), True, 0.05, COLOUR, BACK)
    shots[("face", size)] = face
    b = box(face, BACK)
    ok_face.append((face.size == size, face.getpixel((2, 2)) == BACK, has(face, COLOUR, 2000),
                    clear_corners(face, BACK) and clear_corners(lashes, BACK),
                    abs((b[0] + b[2]) / 2 - size[0] / 2) < 6, b[2] - b[0] > size[0] * 0.45,
                    L.face_fit(size, face_shape(), True) <= L.face_fit(size, face_shape(), False)))
check(f"the Bot's face: in its own colour on its own background (all of the screen), big, in the middle, all of it "
      f"on the glass with its eyelashes too ({ok_face})", all(all(x) for x in ok_face))
ok_bars = []
for size in (UPRIGHT, SIDE):
    W, H = size
    px = np.zeros(L.BARS, int)
    px[0], px[7], px[24] = 150, 40, 1
    a = L.lcd_bars(size, px, TINT)
    left, base = (W - L.BARS_WIDE) // 2, (H + L.BARS_TALL) // 2
    lit, back = L.rgb565(TINT), L.rgb565(BG)
    foot = int(a[base, left])
    cols = [left + k * 9 for k in range(L.BARS)]
    shots[("bars", size)] = Image.fromarray(np.dstack([(a >> 11) << 3, (a >> 5 & 63) << 2, (a & 31) << 3])
                                            .astype(np.uint8))
    ok_bars.append((a.shape == (H, W) and a.dtype == np.uint16, L.BARS_WIDE == 25 * 9 - 2 and left >= L.EDGE - 4,
                    (a[base - 150:base, cols[0]:cols[0] + 7] == lit).all() and a[base - 151, cols[0]] == back,
                    (a[base - 40:base, cols[7]:cols[7] + 7] == lit).all() and a[base - 41, cols[7]] == back,
                    a[base - 1, cols[24]] == lit and a[base - 2, cols[24]] == back,
                    a[base - 1, cols[1]] == back and a[base - 1, cols[0] + 7] == back,
                    foot not in (lit, back) and all((a[base:base + 2, c:c + 7] == foot).all() for c in cols)
                    and (a[base + 2] == back).all(), base - 150 >= L.EDGE and base + 2 <= H - L.EDGE))
check(f"its bars: {L.BARS} of them, 7 wide with 2 between, in the middle of the screen, each up from the same line as "
      f"far as it's loud, in the accent colour; a dimmer line under every one, there when it's quiet too "
      f"({ok_bars})", all(all(x) for x in ok_bars))
sheet = Image.new("RGB", (4 * 290 + 10, 280 + 240 + 30), (40, 40, 44))
for k, kind in enumerate(("time", "weather", "prices", "face")):
    sheet.paste(shots[(kind, UPRIGHT)], (10 + k * 290, 10))
    sheet.paste(shots[(kind, SIDE)], (10 + k * 290, 300))
sheet.save(S + "/pictures.png")
shots[("bars", UPRIGHT)].save(S + "/bars.png")
check(f"its bars' frames a second, by the Pi: a Pi 5 {L.fps_for('Raspberry Pi 5 Model B Rev 1.0')}, a Pi 4 "
      f"{L.fps_for('Raspberry Pi 4 Model B Rev 1.5')}, a Zero 2 W {L.fps_for('Raspberry Pi Zero 2 W Rev 1.0')}",
      (L.fps_for("Raspberry Pi 5 Model B Rev 1.0"), L.fps_for("Raspberry Pi 4 Model B Rev 1.5"),
       L.fps_for("Raspberry Pi Zero 2 W Rev 1.0"), L.fps_for("")) == (25, 25, 15, 15))


# ---- what keeps it up ------------------------------------------------------------------------------------------------
class Screen:
    """A screen that keeps what it's shown."""

    def __init__(self, board="1.69 LCD", spi=None):
        self.board, self.spi, self.frames, self.closed = board, spi, [], False

    def show(self, frame):
        assert not self.closed, "shown a picture after it was shut"
        assert frame.shape == (280, 240) and frame.dtype == np.uint16
        self.frames.append(frame.copy())

    def last(self):
        return self.frames[-1] if self.frames else None

    def led(self, red, green, blue):                   # (a Whisplay HAT's coloured light: test_lcd_hat.py's)
        assert not self.closed, "its light set after it was shut"

    def close(self):
        self.closed = True


RATE = O.RATE


def pcm_of(sig, vol=1.0):
    """Samples (-1 to 1) as the player writes them: 16 bits, both sides the same, as loud as the volume makes them."""
    return (np.stack([sig, sig], -1) * vol * 32767).astype("<i2")


def same(frame, img, turn=0):
    return frame is not None and np.array_equal(frame, L.frame_of(img, turn))


clock = [100.0]
scr = Screen()
show = L.LcdShow(scr, turn=0, tint=TINT, fps=25, clock=lambda: clock[0], run=False)
show.rest(clock[0])
show.frame(clock[0])
quiet = scr.last()
check("its bars, with no music: just the line under each (drawn once)", len(scr.frames) == 1
      and np.array_equal(quiet, L.lcd_bars(UPRIGHT, np.zeros(25, int), TINT)) and not show.bars().any())
show.frame(clock[0] + 0.04)
check("...and nothing sent again while they're the same", len(scr.frames) == 1)
tone = pcm_of(np.full(RATE // 2, 0.4)).tobytes()       # (half a second, steady: each bar's piece as loud as the next)
show.heard(tone, clock[0] + 0.1, 1.0)
clock[0] += 0.2
show.frame(clock[0])
up = show.bars()
check(f"sound, fed as it's played: each bar as tall as its piece of what's heard now is loud ({int(up[0])} of "
      f"{L.BARS_TALL}: 0.4 of full, by {L.GAIN}), drawn", len(scr.frames) == 2 and (up == up[0]).all()
      and 85 <= up[0] <= 92 and np.array_equal(scr.last(), L.lcd_bars(UPRIGHT, up, TINT)))
quarter = pcm_of(np.full(RATE // 2, 0.4), 0.25).tobytes()   # (the volume a quarter: made up for)
show2 = L.LcdShow(Screen(), tint=TINT, clock=lambda: clock[0], run=False)
show2.heard(quarter, clock[0] - 0.1, 0.25)
show2.frame(clock[0])
check(f"...as loud as the song is, whatever the volume ({int(show2.bars()[0])})", abs(show2.bars()[0] - up[0]) <= 1)
clock[0] += 1.0                                        # (what was fed is over)
show.frame(clock[0])
fell = show.bars()
clock[0] += 3.0
show.frame(clock[0])
check(f"...over: they fall back, not all at once ({int(fell[0])}), to nothing ({int(show.bars()[0])}), and it's left "
      f"alone till there's more", 0 < fell[0] < up[0] and not show.bars().any() and show.idle(clock[0] + 2)
      and np.array_equal(scr.last(), quiet))
n = len(scr.frames)
show.hello()
show.frame(clock[0])
check(f"hello: up a little, once ({int(show.bars()[0])}), so you can tell it's lit", len(scr.frames) == n + 1
      and show.bars()[0] == int(L.BARS_TALL * L.GAIN * O.HELLO))
clock[0] += 5.0
show.frame(clock[0])

# a picture in their place
given = []
pics = {"a": L.lcd_time(UPRIGHT, "7:49", "PM", "Wednesday", "November 25", TINT),
        "b": L.lcd_time(UPRIGHT, "7:50", "PM", "Wednesday", "November 25", TINT)}
now_pic = [None, None]


def picture(now, quiet):
    given.append((now, quiet))
    return None if now_pic[0] is None else (pics[now_pic[0]], now_pic[1])


show.picture_of = picture
n = len(scr.frames)
now_pic[:] = ["a", None]
show.rest(clock[0])
check(f"a picture in place of its bars: asked for (whether it's been quiet a while: {given[-1][1]}), turned to the "
      f"glass and sent; asked again in a quarter of a second ({show.again})", len(scr.frames) == n + 1
      and same(scr.last(), pics["a"]) and show.resting and show.pinned is False and given[-1][1] is True
      and show.again == O.IDLE_EVERY)
show.rest(clock[0] + 0.25)
show.rest(clock[0] + 0.5)
check("...the same picture again: not sent again", len(scr.frames) == n + 1)
now_pic[:] = ["b", 0.05]
show.rest(clock[0] + 60)
check(f"...another: sent; and asked again as soon as it says ({show.again})", len(scr.frames) == n + 2
      and same(scr.last(), pics["b"]) and show.again == 0.05)
clock[0] += 60
show.heard(tone, clock[0], 1.0)
clock[0] += 0.1
show.rest(clock[0])
check(f"music, while a picture's up for the quiet alone: asked again, not quiet now ({given[-1][1]})",
      given[-1][1] is False and show.pinned is True)
now_pic[:] = [None, None]
show.rest(clock[0])
show.frame(clock[0])
check(f"...none any more: its bars again, from nothing, as the music is ({int(show.bars()[0])})",
      not show.resting and show.bars()[0] >= 85 and np.array_equal(scr.last(), L.lcd_bars(UPRIGHT, show.bars(), TINT)))

# turned, and its colour
n = len(scr.frames)
show.turned(90)
show.frame(clock[0])
check("turned on its side: its bars drawn for the glass that way round (280 across), and turned to it",
      len(scr.frames) == n + 1 and np.array_equal(scr.last(), L.turned(L.lcd_bars(SIDE, show.bars(), TINT), 90))
      and not np.array_equal(scr.last(), L.lcd_bars(UPRIGHT, show.bars(), TINT)))
show.tinted((255, 60, 60))
show.frame(clock[0])
check("the accent colour changed: its bars in it", len(scr.frames) == n + 2
      and int((scr.last() == L.rgb565((255, 60, 60))).sum()) > 1000 and not (scr.last() == L.rgb565(TINT)).any())
side_pic = L.lcd_time(SIDE, "7:49", "PM", "Wednesday", "November 25", TINT)
pics["c"] = side_pic
now_pic[:] = ["c", None]
clock[0] += 30
show.rest(clock[0])
check("...a picture, on its side: turned to the glass", same(scr.last(), side_pic, 90))
n = len(scr.frames)
now_pic[:] = ["a", None]                               # (an upright one, while it's turned on its side: one drawn a
show.rest(clock[0] + 1)                                # moment before it was turned)
check(f"...one drawn for the glass the other way round (just before it was turned): not sent, and asked for again "
      f"at once ({show.again})", len(scr.frames) == n and show.again == 0.02 and same(scr.last(), side_pic, 90))
show.turned(45)
check(f"a turn that isn't one: upright ({show.turn})", show.turn == 0)
show.close()
check("shut: the screen's shut with it", scr.closed and show.closed)
show.frame(clock[0] + 1)
show.rest(clock[0] + 1)
check("...and nothing's sent to it after (a frame that was on its way)", True)

# on a thread of its own
scr = Screen()
now_pic[:] = ["a", None]
show = L.LcdShow(scr, picture=picture, tint=TINT, fps=25)
came = until(lambda: scr.frames and same(scr.last(), pics["a"]), 3)
now_pic[:] = ["b", None]
show.poke()
changed = until(lambda: same(scr.last(), pics["b"]), 3)
n = len(scr.frames)
time.sleep(0.6)
steady = len(scr.frames)
now_pic[:] = [None, None]
show.poke()
show.heard(pcm_of(np.full(RATE, 0.4)).tobytes(), time.monotonic() + 0.05, 1.0)
rose = until(lambda: show.bars().any(), 3)
show.close()
thread = next((t for t in threading.enumerate() if t.name == "lcd"), None)
gone = until(lambda: not any(t.name == "lcd" and t.is_alive() for t in threading.enumerate()), 3)
check(f"on a thread of its own: a picture shown ({came}), another as soon as it's poked ({changed}), nothing sent "
      f"while it's the same ({steady - n}), its bars as music's fed ({rose}); shut: its thread ends ({gone})",
      came and changed and steady == n and rose and scr.closed and gone)

# ---- media mode: a sound player of its own first (party mode's player plays through aplay: one that takes what it's
# given as fast as it'd be heard, as test_oled.py has it)
os.makedirs(S + "/bin", exist_ok=True)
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
''')
os.chmod(S + "/bin/aplay", 0o755)
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]

# ---- media mode ------------------------------------------------------------------------------------------------------
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.GROUP_LOG = S + "/gpigroup.json"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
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
    spawned.append((target, list(args)))


g.PlayerScreen.spawn = spawn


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
ALL_HATS = ["None", "DualEye", "2.23 OLED", "2.13 e-ink", "1.69 LCD", "Whisplay"]
SHOWS = ["Music bars", "Time", "Weather", "Prices", "Face", "Each in turn", "Menus and games"]


def rows():
    return [k for k, _, _ in m.settings_rows()]


def web_rows():
    return {r["key"]: r for s in m.web_settings()["sections"] for r in s["rows"]}


def hats_keys():
    return [r["key"] for s in m.web_settings()["sections"] if s["id"] == "hats" for r in s["rows"]]


def on_row(key):
    m.set_sel = rows().index(key)


MODEL = S + "/model"
open(MODEL, "w").write("Raspberry Pi Zero 2 W Rev 1.0\x00")
check(f"this machine (no Pi): no HATs in Settings > Screen, here or on the web page ({m.lcd_can()}; {rows()})",
      not m.lcd_can() and "hats" not in rows() and "hat" not in web_rows() and "lcd" not in web_rows()
      and "error" in m.web_settings_do({"key": "hat", "value": "Whisplay"})
      and (g.SETTINGS_DEFAULT["lcd"], g.SETTINGS_DEFAULT["lcd_board"], g.SETTINGS_DEFAULT["lcd_turn"])
      == ("Off", "1.69 LCD", "Off") and g.LCD_CHOICES == ["Off"] + SHOWS)
SO.PI_MODEL, SO.is_pc, SO.is_handheld = MODEL, (lambda: False), (lambda: False)
SL.PI_MODEL = MODEL
m.case = "2w"
in_case = m.lcd_can(), "hats" in rows()
m.case = None
m.set_page = "hats"
check(f"a Pi on a TV or monitor (not one in a GPi Case: {in_case}): Settings > Screen > HATs, the two 1.69 inch LCDs "
      f"the last of the HATs to pick; no rows of theirs till one's the HAT ({m.settings_rows()})",
      in_case == (False, False) and m.lcd_can() and m.settings_rows() == [("hat", "HAT", ALL_HATS)]
      and m.hat_value() == "None" and m.lcd is None and not m.lcd_wanted()
      and web_rows()["hat"]["choices"] == ALL_HATS and hats_keys() == ["hat"])

made = []


def make_screen(board, spi):
    made.append(Screen(board, spi))
    return made[-1]


m.lcd_panel = make_screen
m.lcd_run = False                                      # (each frame drawn here, as the test says)
m.lcd_spi = S + "/no-spidev0.0"
m.glow_configs = [S + "/config.txt"]
open(S + "/config.txt", "w").write("dtparam=audio=on\n")
made_oled, made_ink = [], []


class OledWires:
    def __init__(self):
        self.closed = False

    def reset(self): pass
    def command(self, data): pass
    def data(self, data): pass

    def close(self):
        self.closed = True


m.oled_wires = lambda spi: made_oled.append(OledWires()) or made_oled[-1]
m.oled_spi = S + "/spidev-oled"
open(m.oled_spi, "wb").close()
m.oled_port = 0

# the row going past: nothing lit, nothing turned off
m.settings_pick("hat", "2.23 OLED")
oled = m.oled
m.hat_pick("1.69 LCD")
t0 = time.monotonic()
waits = m.lcd_due - t0
check(f"1.69 LCD picked, with the OLED on: not lit yet (the row may be on its way past it: {waits:.1f} s to go), no "
      f"pins asked for, and the OLED's left as it is; the row says 1.69 LCD, with its own rows under it "
      f"({m.hat_value()!r}; {rows()})", m.lcd is None and not made and m.lcd_waits() and 0.5 < waits <= SL.LCD_SETTLE
      and m.oled is oled and m.setting("oled") == "Music bars" and m.hat_now() == "1.69 LCD"
      and m.hat_value() == "1.69 LCD" and rows() == ["hat", "lcd", "lcd_turn"]
      and m.settings_rows()[1] == ("lcd", "What it shows", SHOWS)
      and m.settings_rows()[2] == ("lcd_turn", "Rotate", ["Off", "90°", "180°", "270°"])
      and m.setting("lcd") == "Music bars" and m.lcd_value() == "Music bars")
m.lcd_tick(m.lcd_due - 0.2)
check("...a moment before it's due: still not", m.lcd is None and not made and m.lcd_waits())
m.set_sel = 0
m.press("right")
check(f"▶ on to Whisplay before then: that one waits now ({m.hat_value()!r}), neither lit, the OLED still on; its "
      f"rows, with its light's (test_lcd_hat.py's) ({rows()})", m.hat_now() == "Whisplay"
      and m.setting("lcd_board") == "Whisplay" and m.lcd is None and not made and m.lcd_waits() and m.oled is oled
      and rows() == ["hat", "lcd", "lcd_turn", "lcd_led"])
del toasts[:]
m.press("right")
m.lcd_tick(time.monotonic() + 5)
check(f"▶ on to None (round again): nothing was ever lit, and nothing's said; the OLED goes off as None has it "
      f"({m.hat_value()!r}; {toasts})", m.hat_value() == "None" and m.lcd is None and not made and not m.lcd_waits()
      and m.setting("lcd") == "Off" and m.oled is None and m.setting("oled") == "Off" and not toasts
      and rows() == ["hat"])
m.settings_pick("hat", "2.23 OLED")
oled = m.oled
m.hat_pick("Whisplay")
m.settings_pick("hat", "2.23 OLED")
check(f"...and back to the OLED from one that's waiting: the same OLED carries on, and nothing's said of the LCD "
      f"({toasts})", m.oled is oled and not oled.screen.wires.closed and m.setting("lcd") == "Off"
      and not m.lcd_waits() and not toasts and m.hat_value() == "2.23 OLED")

# left on one: lit, a moment later
m.hat_pick("1.69 LCD")
m.lcd_tick(m.lcd_due)
conf = open(S + "/config.txt").read()
check(f"1.69 LCD, and left there, with the Pi's SPI off: the OLED goes off for it now; SPI's turned on in config.txt "
      f"(for the next start), and a restart asked for ({m.hat_value()!r}; {toasts[-1:]})", m.lcd is None and not made
      and m.oled is None and m.setting("oled") == "Off" and oled.screen.wires.closed
      and m.hat_now() == "1.69 LCD" and m.hat_value() == "Restart the Pi" and m.lcd_value() == "Restart the Pi"
      and "dtparam=spi=on" in conf and "dtparam=audio=on" in conf
      and toasts[-1] == "Restart the Pi to turn its SPI on for the LCD" and not m.lcd_waits())
wr = web_rows()
check(f"...on the web page too: its rows say so ({wr['hat'].get('status')!r}, {wr['lcd'].get('status')!r})",
      wr["hat"].get("status") == "Restart the Pi to turn its SPI on" and wr["hat"]["value"] == "1.69 LCD"
      and wr["lcd"].get("status") == "Restart the Pi to turn its SPI on" and wr["lcd"].get("tone") == ""
      and hats_keys() == ["hat", "lcd", "lcd_turn"])
m.settings_pick("hat", "None")
open(S + "/no-spidev0.1", "wb").close()                # (SPI's on: its other chip select is there...)
conf_was = open(S + "/config.txt").read()
open(S + "/config.txt", "w").write("dtparam=audio=on\n")
del toasts[:]
m.hat_pick("1.69 LCD")
m.lcd_tick(m.lcd_due)
check(f"SPI on, but the screen's own part of it isn't there (the kernel's driver for such a screen has it, as "
      f"config.txt sets one up): said, with no restart asked for and config.txt left alone ({m.lcd_value()!r}; "
      f"{toasts[-1:]})", m.lcd is None and not made and m.lcd_value() == "Its SPI is in use"
      and m.hat_value() == "Its SPI is in use" and toasts[-1:] == ["The LCD can't be lit: its SPI is in use"]
      and open(S + "/config.txt").read() == "dtparam=audio=on\n"
      and web_rows()["lcd"].get("tone") == "bad")
os.remove(S + "/no-spidev0.1")
open(S + "/config.txt", "w").write(conf_was)
m.settings_pick("hat", "None")
m.lcd_spi = S + "/spidev0.0"
del toasts[:]
m.hat_pick("1.69 LCD")
m.lcd_tick(m.lcd_due)
lcd = m.lcd
check(f"with SPI on (after the restart): lit, Waveshare's module on the Pi's SPI ({made[-1].board if made else None}, "
      f"{made[-1].spi if made else None}), its bars to begin with, as often as a Zero 2 W manages; nothing went off "
      f"for it, so nothing's said ({toasts})", lcd is not None and len(made) == 1
      and (made[0].board, made[0].spi) == ("1.69 LCD", m.lcd_spi) and m.lcd_bars() and m.lcd_wanted()
      and abs(lcd.gap - 1 / 15) < 1e-9 and lcd.turn == 0 and not toasts and not m.lcd_note
      and m.hat_value() == "1.69 LCD" and lcd.tint == tuple(accent_for(m.setting("accent"), "Dark")))
lcd.rest(time.monotonic())
lcd.frame(time.monotonic())
check(f"...its bars up once, to say it's lit ({int(lcd.bars()[0])}), and the music to be moved over for them in a "
      f"moment", lcd.bars()[0] > 0 and m.lcd_catch_at > time.monotonic())
m.dirty = True
m.flush()
FB.last.convert("RGB").save(S + "/settings_lcd.png")
first = made[0]
m.set_sel = 0
m.press("right")
check(f"▶ Whisplay: the module's let go of at once (not the same pins), and the HAT's own aren't had till the row's "
      f"stayed ({m.hat_value()!r})", first.closed and m.lcd is None and m.lcd_waits() and len(made) == 1
      and m.setting("lcd_board") == "Whisplay")
m.lcd_tick(m.lcd_due)
lcd = m.lcd
check(f"...then lit: the Whisplay HAT's screen, showing what the LCD showed last ({made[-1].board}, "
      f"{m.setting('lcd')!r})", lcd is not None and len(made) == 2 and made[1].board == "Whisplay"
      and m.setting("lcd") == "Music bars" and not made[1].closed)
scr = made[1]

# what it shows
WALL = time.mktime((2026, 11, 25, 19, 49, 30, 0, 0, -1))   # (7:49 in the evening, on a Wednesday)
m.lcd_wall = lambda: WALL
m.set_setting("clock", "12-hour")
m.weather.data = {"temp": 61.6, "code": 2, "is_day": True, "days": [
    {"date": "2026-11-25", "code": 2, "hi": 68.4, "lo": 50.6},
    {"date": "2026-11-26", "code": 61, "hi": 63.5, "lo": 49.9},
    {"date": "2026-11-27", "code": 0, "hi": 70.0, "lo": 52.2},
    {"date": "2026-11-28", "code": 3, "hi": 66.1, "lo": 48.8}]}
m.weather.t = WALL - 600
WX = ("62°", "Partly cloudy", "partly_day", "68°", "51°", COMING)
m.stocks.stocks = [{"symbol": s, "name": s} for s in ("AAPL", "MSFT", "NVDA")]
m.stocks.quotes = {"AAPL": {"t": WALL - 120, "d": {"price": 235.86, "currency": "USD", "change_1d": 1.2391}},
                   "MSFT": {"t": WALL - 120, "d": {"price": 420.5, "currency": "USD", "change_1d": 0.5}},
                   "NVDA": {"t": WALL - 120, "d": {"price": 140.11, "currency": "USD", "change_1d": -1.0}}}
m.crypto.coins = [{"id": "bitcoin", "symbol": "BTC", "name": "Bitcoin"},
                  {"id": "dogecoin", "symbol": "DOGE", "name": "Dogecoin"},
                  {"id": "ethereum", "symbol": "ETH", "name": "Ethereum"}]
m.crypto.quotes = {"bitcoin": {"t": WALL - 60, "d": {"price": 97140.2, "change_24h": -2.3104}},
                   "dogecoin": {"t": WALL - 60, "d": {"price": 0.123412, "change_24h": None}},
                   "ethereum": {"t": WALL - 60, "d": {"price": 3612.55, "change_24h": 0.1}}}
MINE = m.oled_prices(WALL)
m.face_look = lambda: "idle"
ACCENT = tuple(accent_for(m.setting("accent"), "Dark"))
fetched = []
m.weather.refresh = lambda *a, **k: fetched.append("weather")
m.oled_prices_due = lambda: fetched.append("prices")


def shown(now=None):
    """What it shows now, drawn (the LCD's own thread's work, done here)."""
    now = time.monotonic() if now is None else now
    lcd.rest(now)
    if not lcd.resting:
        lcd.frame(now)
    return scr.last()


on_row("lcd")
m.press("right")
TIME = L.lcd_time(UPRIGHT, "7:49", "PM", "Wednesday", "November 25", ACCENT)
check(f"What it shows, ▶: Time ({m.setting('lcd')!r}): the time and the day, in the accent colour, whatever plays; "
      f"its bars not wanted now", m.setting("lcd") == "Time" and same(shown(), TIME) and not m.lcd_wanted()
      and not m.lcd_catch_at and len(made) == 2)
n = len(scr.frames)
shown()
m.lcd_wall = lambda: WALL + 60
check("...the same minute: not sent again; the next: the new time", len(scr.frames) == n and same(
    shown(), L.lcd_time(UPRIGHT, "7:50", "PM", "Wednesday", "November 25", ACCENT)))
m.set_setting("clock", "24-hour")
check("...a 24-hour clock: no AM or PM", same(shown(), L.lcd_time(UPRIGHT, "19:50", "", "Wednesday", "November 25",
                                                                 ACCENT)))
m.set_setting("clock", "12-hour")
m.lcd_wall = lambda: WALL
m.press("right")
check(f"▶ Weather: the Weather app's, with today's high and low and the next three days ({m.eink_weather(WALL)})",
      m.setting("lcd") == "Weather" and m.eink_weather(WALL) == WX and same(shown(), L.lcd_weather(UPRIGHT, *WX,
                                                                                               tint=ACCENT)))
m.weather.t = WALL - SO.QUIET_WX_OLD - 60
check("...too old: the time instead", same(shown(), TIME))
m.weather.t = WALL - 600
m.press("right")
m.lcd_wall = lambda: WALL - WALL % (2 * SL.PAGE_SECS) + 1
check(f"▶ Prices: the Finance app's ({len(MINE)} of them), five at a time",
      m.setting("lcd") == "Prices" and len(MINE) == 6 and same(shown(), L.lcd_prices(UPRIGHT, MINE[:5], ACCENT)))
m.lcd_wall = lambda: WALL - WALL % (2 * SL.PAGE_SECS) + SL.PAGE_SECS + 1
check("...the rest a few seconds later, then round again", same(shown(), L.lcd_prices(UPRIGHT, MINE[5:], ACCENT)))
m.lcd_wall = lambda: WALL
stocks_was, coins_was = m.stocks.stocks, m.crypto.coins
m.stocks.stocks, m.crypto.coins = [], []
check("...none: the time instead", same(shown(), TIME))
m.stocks.stocks, m.crypto.coins = stocks_was, coins_was
m.press("right")
m.friend.conf["colour"], m.friend.conf["background"] = "Sky", "Navy"   # (its Character's: bot.txt's)
shape, lashes = m.oled_face()
t_face = 1000.05                                       # (its eyes open, looking ahead)
face = shown(t_face)
check(f"▶ Face: the Bot's, in its own colours ({m.lcd_face_colours()}), as it looks now; asked for again as it next "
      f"blinks or glances ({lcd.again:.2f} s)", m.setting("lcd") == "Face"
      and m.lcd_face_colours() == face_colours("Sky", "Navy")
      and same(face, L.lcd_face(UPRIGHT, "idle", shape, lashes, t_face, *face_colours("Sky", "Navy")))
      and 0.02 <= lcd.again <= O.IDLE_EVERY)
n = len(scr.frames)
frames = [shown(t_face + k * 0.05) for k in range(1, 400)]
check(f"...it blinks and glances about: drawn again only as it changes ({len(scr.frames) - n} of 399 looks)",
      2 < len(scr.frames) - n < 200)
m.press("right")
kinds = []
for secs, want in ((1, TIME), (16, L.lcd_weather(UPRIGHT, *WX, tint=ACCENT)), (31, L.lcd_prices(UPRIGHT, MINE[:5],
                                                                                              ACCENT)),
                   (39, L.lcd_prices(UPRIGHT, MINE[5:], ACCENT))):
    span = 15 + 15 + 2 * SL.PAGE_SECS + 15
    m.lcd_wall = lambda secs=secs: WALL - WALL % span + secs
    t = time.localtime(m.lcd_wall())
    if want is TIME:
        want = L.lcd_time(UPRIGHT, m.clock_text(t, ampm=False), time.strftime("%p", t), time.strftime("%A", t),
                          time.strftime("%B ", t) + str(t.tm_mday), ACCENT)
    kinds.append(same(shown(), want))
m.lcd_wall = lambda: WALL - WALL % span + 47
shown(1000.05)
kinds.append(m.lcd_key[0] == "face")
check(f"▶ Each in turn: the time, the weather, your prices (each lot of them), the Bot's face, each for its while "
      f"({kinds})", m.setting("lcd") == "Each in turn" and all(kinds))
m.lcd_wall = lambda: WALL
del fetched[:]
m.lcd_seen = 0.0
m.lcd_tick(time.monotonic())
m.lcd_tick(time.monotonic() + 0.5)
check(f"...the weather and your prices fetched again as they're due, while it shows them (looked at every couple of "
      f"seconds: {fetched})", fetched == ["weather", "prices"])
m.lcd_pick("Time")
del fetched[:]
m.lcd_seen = 0.0
m.lcd_tick(time.monotonic())
check(f"...not while it shows neither ({fetched})", not fetched)

# Rotate
on_row("lcd_turn")
m.press("right")
check(f"Rotate, ▶: 90° ({m.setting('lcd_turn')!r}): the time drawn for the glass on its side, and turned to it, on "
      f"the same screen", m.setting("lcd_turn") == "90°" and lcd.turn == 90 and len(made) == 2
      and same(shown(), L.lcd_time(SIDE, "7:49", "PM", "Wednesday", "November 25", ACCENT), 90))
m.press("right")
m.press("right")
check(f"...▶▶: 270°, the other way round ({m.setting('lcd_turn')!r})", m.setting("lcd_turn") == "270°"
      and same(shown(), L.lcd_time(SIDE, "7:49", "PM", "Wednesday", "November 25", ACCENT), 270))
m.press("right")
check("...▶: Off, upright again", m.setting("lcd_turn") == "Off" and lcd.turn == 0 and same(shown(), TIME))

# the accent colour
m.set_setting("accent", "Red")
RED = tuple(accent_for("Red", "Dark"))
m.lcd_seen = 0.0
m.lcd_tick(time.monotonic())
check(f"the accent colour changed (Settings > Appearance): what it shows is in it from then ({lcd.tint})",
      lcd.tint == RED != ACCENT and same(shown(), L.lcd_time(UPRIGHT, "7:49", "PM", "Wednesday", "November 25", RED)))
m.set_setting("accent", "Blue")
m.lcd_seen = 0.0
m.lcd_tick(time.monotonic())

# its bars: the music's sound
m.lcd_pick("Music bars")
QUIET_WAS, L.QUIET_AFTER = L.QUIET_AFTER, 1e9          # (its bars first: the time with no music is next)
shown()
tone = pcm_of(np.full(RATE // 2, 0.4)).tobytes()
m.music_sound(tone, time.monotonic(), 1.0)
up = None
for _ in range(30):
    lcd.frame(time.monotonic())
    if lcd.bars().any():
        up = lcd.bars().copy()
        break
    time.sleep(0.01)
check(f"its bars picked: what party mode's player plays is heard by them, as it is by the OLED's "
      f"({None if up is None else int(up.max())})", m.lcd_wanted() and up is not None and up.max() >= 80
      and np.array_equal(scr.last(), L.lcd_bars(UPRIGHT, lcd.bars(), ACCENT)))
m.party = {"lead": False, "offset": 5.0}
m.lcd_heard(tone, time.monotonic() + 5.0 + 0.2, 1.0)   # (heard 0.2 s from now, as the leader's clock has it)
t_end = lcd.heard_of.t_end
m.party = None
check(f"...in another's party: its sound's times are the leader's clock, made this one's "
      f"({t_end - time.monotonic():.2f} s from now)", 0.6 < t_end - time.monotonic() < 0.75)
L.QUIET_AFTER = QUIET_WAS
lcd.fed = lcd.clock() - L.QUIET_AFTER - 1
lcd.h[:] = 0.0
lcd.px[:] = 0
check("...no music for a while: the time, so it isn't left empty", same(shown(), TIME) and not lcd.pinned)
m.lcd_pick("Time")
m.music_sound(tone, time.monotonic(), 1.0)
check("a picture picked: the music isn't its bars' (none to move)", not m.lcd_wanted()
      and lcd.heard_of.t_end == t_end)

# a song: on party mode's player while its bars are picked
tt = np.arange(RATE * 3) / RATE
song = np.where((tt >= 1.0) & (tt < 2.0), 0.5 * np.sin(2 * np.pi * 440 * tt), 0.0)
SONG = HOME + "/Music/Loud in the middle.wav"
with wave.open(SONG, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes(pcm_of(song).tobytes())
item = g.item(SONG, "Loud in the middle", "audio", SONG)
m.play([item], 0)
plain = type(m.proc).__name__
m.stop()
m.lcd_pick("Music bars")
m.lcd_catch_at, lcd.up = 0.0, 0.0                      # (its hello, and the music moved over: not this part's)
lcd.heard_of = O.Heard()                               # (...nor what was fed it above)
L.QUIET_AFTER = 1e9
m.play([item], 0)
on = type(m.proc).__name__
start, seen = m.proc.player.anchor[0], []
while time.monotonic() < start + 2.6:
    lcd.rest(time.monotonic())
    lcd.frame(time.monotonic())
    seen.append((time.monotonic() - start, int(lcd.bars().max())))
    time.sleep(0.02)
before = [h for t, h in seen if 0.2 < t < 0.85]
during = [h for t, h in seen if 1.2 < t < 1.95]
m.stop()
L.QUIET_AFTER = QUIET_WAS
check(f"a song, with a picture picked: the plain player's ({plain}); with its bars: on party mode's player, on its "
      f"own ({on}), and its bars are its sound as it's heard: down through its quiet start ({max(before or [-1])}), "
      f"up through its loud second ({min(during or [-1])} to {max(during or [-1])} of {L.BARS_TALL})",
      plain == "Proc" and on == "PartyProc" and m.party is None and before and max(before) == 0
      and during and min(during) >= 60)
m.lcd_pick("Time")
m.pos = 0.5
m.play([item], 0)
m.lcd_pick("Music bars")
due = m.lcd_catch_at - time.monotonic()
m.lcd_tick(m.lcd_catch_at - 0.1)
still = type(m.proc).__name__
m.lcd_tick(m.lcd_catch_at)
check(f"its bars picked while a song plays on the plain player: left alone for a moment ({due:.1f} s: the row may be "
      f"on its way past them), then moved to party mode's player, from where it was ({still}, then "
      f"{type(m.proc).__name__})", SO.OLED_SETTLE - 0.5 < due <= SO.OLED_SETTLE and still == "Proc"
      and type(m.proc).__name__ == "PartyProc" and not m.lcd_catch_at)
m.stop()
m.lcd_pick("Time")

# the other HATs, and the LED backlight
del toasts[:]
m.settings_pick("hat", "2.23 OLED")
check(f"the OLED picked: the LCD goes off for it (the same pins), and that's said ({toasts[-1:]})",
      m.lcd is None and scr.closed and m.setting("lcd") == "Off" and m.oled is not None
      and toasts[-1:] == ["The LCD is off: the OLED uses its pins"] and m.hat_value() == "2.23 OLED")
m.hat_pick("Whisplay")
m.lcd_tick(m.lcd_due)
lcd, scr = m.lcd, made[-1]
check(f"...the Whisplay again, and left there: the OLED goes off for it, and that's said; it shows what it showed "
      f"last ({toasts[-1:]}; {m.setting('lcd')!r})", lcd is not None and m.oled is None and m.setting("oled") == "Off"
      and toasts[-1:] == ["The OLED is off: the LCD uses its pins"] and m.setting("lcd") == "Time" and len(made) == 3)
m.eink_wires = lambda spi: (_ for _ in ()).throw(OSError(errno.ENODEV, "no"))   # (the e-ink: picked, not lit here)
m.eink_spi = S + "/spidev0.0"
m.settings_pick("hat", "2.13 e-ink")
off_for_ink = m.lcd is None and scr.closed and m.setting("lcd") == "Off" and m.setting("eink") == "Everything"
m.hat_pick("Whisplay")
m.lcd_tick(m.lcd_due)
lcd, scr = m.lcd, made[-1]
check(f"the e-ink picked: the LCD's set to Off for it ({off_for_ink}); the LCD again: the e-ink's set to Off",
      off_for_ink and lcd is not None and m.setting("eink") == "Off" and m.hat_value() == "Whisplay")


class Eyes:
    """The DualEye module's two screens, as test_dualeye.py has them: here, just had and let go of."""

    def __init__(self):
        self.closed, self.shown = False, []

    def show(self, eye, data):
        self.shown.append(eye)

    def light(self, on): pass

    def close(self):
        self.closed = True


m.dual_panels = lambda paths: Eyes()
m.dual_run = False
m.dual_spi = (S + "/spidev0.0", S + "/spidev0.0")
del toasts[:]
m.settings_pick("hat", "DualEye")
off_for_eyes = m.lcd is None and scr.closed and m.dual is not None, toasts[-1:]
m.hat_pick("Whisplay")
m.lcd_tick(m.lcd_due)
lcd, scr = m.lcd, made[-1]
check(f"the eyes picked: the LCD goes off for them ({off_for_eyes}); the LCD again: the eyes go off ({toasts[-1:]})",
      off_for_eyes == (True, ["The LCD is off: the eyes use its pins"]) and lcd is not None and m.dual is None
      and m.setting("dualeye") == "Off" and toasts[-1:] == ["The eyes are off: the LCD uses their pins"])
m.glow_start = lambda: None                            # (the LEDs themselves: test_glow.py's)
m.glow_stop = lambda: None
m.glow_apply = lambda: None
del toasts[:]
m.glow_pick("glow_on", "On")
off_for_leds = m.lcd is None and scr.closed and m.setting("lcd") == "Off", toasts[-1:]
m.hat_pick("Whisplay")
m.lcd_tick(m.lcd_due)
lcd, scr = m.lcd, made[-1]
check(f"an LED backlight on this Pi's own pin turned on: the LCD goes off for it ({off_for_leds}); the LCD again: the "
      f"LEDs go off ({toasts[-1:]})", off_for_leds == (True, ["The LCD is off: the LEDs use its pin"])
      and lcd is not None and m.glow_setting("glow_on") == "Off"
      and toasts[-1:] == ["The LED backlight is off: the LCD uses its pin"])
m.set_setting("glow_on", "On")                         # (both set, somehow: the LEDs keep the pin)
m.lcd_stop()
m.lcd_start()
check(f"both set, somehow: the other keeps the pins, and its row says so ({m.lcd_value()!r})", m.lcd is None
      and m.lcd_note == "The LED backlight has its pin" and m.hat_value() == "The LED backlight has its pin")
m.set_setting("glow_on", "Off")

# its pins in use
m.lcd_stop()
m.lcd_panel = lambda board, spi: (_ for _ in ()).throw(OSError(errno.EBUSY, "Device or resource busy"))
del toasts[:]
m.lcd_light()
check(f"its pins in use (a sound card's on them, say): not lit, and its rows say why, here and on the web page "
      f"({m.lcd_value()!r}; {toasts[-1:]})", m.lcd is None and m.lcd_value() == "Its pins are in use"
      and m.hat_value() == "Its pins are in use" and toasts[-1:] == ["The LCD can't be lit: its pins are in use"]
      and web_rows()["lcd"].get("status") == "Its pins are in use" and web_rows()["lcd"].get("tone") == "bad"
      and web_rows()["hat"].get("status") == "Its pins are in use")
m.lcd_panel = make_screen
m.settings_pick("hat", "None")
check("...None: nothing more said of it", m.hat_value() == "None" and not m.lcd_note and rows() == ["hat"])

# the web page's Settings
n_made = len(made)
said = m.web_settings_do({"key": "hat", "value": "1.69 LCD"})
waiting = m.lcd is None and m.lcd_waits()
m.lcd_tick(m.lcd_due)
lcd, scr = m.lcd, made[-1]
wr = web_rows()
check(f"picked on the web page: lit a moment later too ({said}; {waiting}), and its own rows there under the HAT's: "
      f"what it shows, and Rotate ({hats_keys()})", said == {"ok": True} and waiting and lcd is not None
      and scr.board == "1.69 LCD" and hats_keys() == ["hat", "lcd", "lcd_turn"] and wr["hat"]["value"] == "1.69 LCD"
      and (wr["lcd"]["label"], wr["lcd"]["value"], wr["lcd"]["choices"]) == ("What it shows", "Time", SHOWS)
      and (wr["lcd_turn"]["label"], wr["lcd_turn"]["value"], wr["lcd_turn"]["choices"])
      == ("Rotate", "Off", ["Off", "90°", "180°", "270°"]) and "status" not in wr["lcd"])
did = [m.web_settings_do({"key": k, "value": v}) for k, v in (("lcd", "Face"), ("lcd_turn", "180°"))]
check(f"...each picked there: kept, and the screen told at once ({did})", all(x == {"ok": True} for x in did)
      and m.setting("lcd") == "Face" and m.setting("lcd_turn") == "180°" and lcd.turn == 180
      and len(made) == n_made + 1)
bad = [m.web_settings_do({"key": k, "value": v}) for k, v in (("lcd", "Off"), ("lcd", "Fireworks"),
                                                              ("lcd_turn", "45°"), ("hat", "2.4 LCD"))]
check(f"...anything else: not taken ({[x.get('error') for x in bad]})", all("error" in x for x in bad)
      and m.setting("lcd") == "Face" and m.setting("lcd_turn") == "180°" and m.hat_value() == "1.69 LCD")
m.web_settings_do({"key": "lcd_turn", "value": "Off"})

# as Pietato starts, and as it goes
m.lcd_stop()
check("stopped: dark, its screen shut", m.lcd is None and scr.closed)
m.lcd_start()
lcd, scr = m.lcd, made[-1]
check(f"as Pietato starts: lit at once, as it was set ({scr.board}, {m.setting('lcd')!r}), not after a moment",
      lcd is not None and not m.lcd_waits() and scr.board == "1.69 LCD" and m.setting("lcd") == "Face"
      and "media.lcd_start()" in open(ROOT + "/pitato/app.py").read())
body = open(ROOT + "/pitato/media.py").read()
m.lcd_stop()
check("dark as Pietato goes (media mode's shutdown stops it), and kept up from its main loop", m.lcd is None
      and scr.closed and "self.lcd_stop()" in body.split("def shutdown", 1)[1].split("    def ", 1)[0]
      and "self.lcd_tick(now)" in body.split("def tick(self)", 1)[1].split("    def ", 1)[0])

# the web page itself
import asyncio, logging
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from werkzeug.serving import make_server


class UI:
    def write(self, *a): pass
    def syn(self): pass


m.settings_pick("hat", "None")
m.web_settings_do({"key": "hat", "value": "None"})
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
        await pg.goto(f"http://127.0.0.1:{web.server_port}/#settings")
        await pg.wait_for_selector(".set-row[data-key='hat'] select", timeout=10000)
        hats = await pg.evaluate("""(() => {
          const row = document.querySelector(".set-row[data-key='hat']");
          const sec = row.closest('.set-sec');
          const sel = row.querySelector('select');
          return {choices: [...sel.options].map((o) => o.textContent), on: sel.value,
                  title: sec ? sec.textContent.slice(0, 40) : '',
                  rows: [...sec.querySelectorAll('.set-row')].map((r) => r.dataset.key)};
        })()""")
        check(f"Settings on the web page: HATs, its HAT row a list to pick from, the two LCDs the last of it, None "
              f"picked; no rows of an LCD's yet ({hats})", hats["choices"] == ALL_HATS and hats["on"] == "None"
              and "HATs" in hats["title"] and hats["rows"] == ["hat"])
        n = len(made)
        await pg.select_option(".set-row[data-key='hat'] select", "Whisplay")
        lit = await asyncio.to_thread(until, lambda: m.lcd is not None and len(made) == n + 1, 8)
        await pg.wait_for_selector(".set-row[data-key='lcd_turn'] .seg button", timeout=10000)
        mine = await pg.evaluate("""(() => {
          const sec = document.querySelector(".set-row[data-key='hat']").closest('.set-sec');
          const shows = sec.querySelector(".set-row[data-key='lcd'] select");
          const turn = sec.querySelector(".set-row[data-key='lcd_turn']");
          return {rows: [...sec.querySelectorAll('.set-row')].map((r) => r.dataset.key),
                  shows: [...shows.options].map((o) => o.textContent), showing: shows.value,
                  turns: [...turn.querySelectorAll('.seg button')].map((b) => b.textContent),
                  turned: [...turn.querySelectorAll('.seg button[aria-pressed=true]')].map((b) => b.textContent)};
        })()""")
        check(f"...Whisplay picked there: lit a moment later, by media mode's own loop ({lit}: "
              f"{made[-1].board if made else None}), and its rows come up under the HAT's: What it shows (a list), "
              f"Rotate (its four, as buttons) and its light's ({mine})", lit and made[-1].board == "Whisplay"
              and mine["rows"] == ["hat", "lcd", "lcd_turn", "lcd_led"] and mine["shows"] == SHOWS
              and mine["showing"] == "Face"
              and mine["turns"] == ["Off", "90°", "180°", "270°"] and mine["turned"] == ["Off"])
        await pg.locator(".set-row[data-key='lcd_turn'] .seg button", has_text="90°").click()
        turned = await asyncio.to_thread(until, lambda: m.setting("lcd_turn") == "90°" and m.lcd.turn == 90, 5)
        await pg.select_option(".set-row[data-key='lcd'] select", "Weather")
        picked = await asyncio.to_thread(until, lambda: m.setting("lcd") == "Weather", 5)
        check(f"...Rotate's 90° pressed, and Weather picked from What it shows: each kept, the screen told ({turned}, "
              f"{picked})", turned and picked and len(made) == n + 1)
        await pg.locator(".set-row[data-key='lcd_led'] .seg button", has_text="On the beat").click()
        beat = await asyncio.to_thread(until, lambda: m.setting("lcd_led") == "On the beat" and m.lcd_led_on(), 5)
        await pg.wait_for_selector(".set-row[data-key='lcd_led'] .seg button[aria-pressed=true]:has-text('beat')",
                                   timeout=5000)      # (the page shows it so: Off's a choice to press again)
        swatch = ".set-row[data-key='lcd_led_colour'] .set-swatch"
        colour = "(e) => getComputedStyle(e).backgroundColor"
        await pg.wait_for_selector(swatch, timeout=5000)
        as_accent = await pg.eval_on_selector(swatch, colour)
        await pg.locator(".set-row[data-key='lcd_led_colour'] .seg button", has_text="Custom").click()
        custom = await asyncio.to_thread(until, lambda: m.setting("lcd_led_colour") == "Custom", 5)
        await pg.wait_for_selector(".set-row[data-key='lcd_led_r'] input[type=range]", timeout=5000)
        own = tuple(m.lcd_led_rgb())
        as_own = await pg.eval_on_selector(swatch, colour)
        await pg.eval_on_selector(".set-row[data-key='lcd_led_r'] input[type=range]", """(e) => {
          e.value = '200'; e.dispatchEvent(new Event('input')); }""")
        moving = await pg.eval_on_selector(swatch, colour)
        kept_yet = m.setting("lcd_led_rgb")
        await pg.eval_on_selector(".set-row[data-key='lcd_led_r'] input[type=range]",
                                  "(e) => e.dispatchEvent(new Event('change'))")
        red = await asyncio.to_thread(until, lambda: (m.setting("lcd_led_rgb") or "").startswith("200,"), 5)
        await pg.locator(".set-row[data-key='lcd_led_colour'] .seg button", has_text="Accent").click()
        back = await asyncio.to_thread(until, lambda: m.setting("lcd_led_colour") == "Accent", 5)
        await pg.locator(".set-row[data-key='lcd_led'] .seg button", has_text="Off").click()
        off = await asyncio.to_thread(until, lambda: m.setting("lcd_led") == "Off" and not m.lcd_led_on(), 5)
        check(f"...its Light row's On the beat pressed there; then its Light colour row's Custom, its red slider moved "
              f"to 200 ({m.setting('lcd_led_rgb')}), and Accent again; then Off: each kept ({beat}, {custom}, {red}, "
              f"{back}, {off})", beat and custom and red and back and off)
        check(f"...a dot by Light colour, the light's colour: the accent's as the light shows it ({as_accent}), your "
              f"own ({as_own}), and as the slider moves, before it's let go ({moving}; still {kept_yet} on the Pi)",
              as_accent == "rgb(%d, %d, %d)" % tuple(m.lcd_led_swatch()) and as_own == "rgb(%d, %d, %d)" % own
              and moving == "rgb(200, %d, %d)" % own[1:] and not kept_yet.startswith("200,"))
        await pg.locator(".set-row[data-key='hat']").scroll_into_view_if_needed()
        await pg.screenshot(path=S + "/lcd_web.png")
        await pg.set_viewport_size({"width": 390, "height": 844})
        await asyncio.sleep(0.4)
        wide = await pg.evaluate("document.documentElement.scrollWidth")
        check(f"...on a phone: nothing wider than it ({wide})", wide <= 390)
        await pg.locator(".set-row[data-key='hat']").scroll_into_view_if_needed()
        await pg.screenshot(path=S + "/lcd_web_phone.png")
        check(f"...no errors on the page ({oops})", not oops)
        await b.close()


asyncio.run(browse())
done.set()
main.join(5)
web.shutdown()
lit = m.lcd
m.lcd_stop()
check("...and dark again as it's stopped", m.lcd is None and lit is not None and lit.screen.closed)
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
