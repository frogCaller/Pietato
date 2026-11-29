"""A Waveshare 0.71inch DualEye LCD Module on the Pi's pins: two round screens, 160 by 160 each (a GC9D01 behind
each), as a pair of eyes. They look about, blink, and look the way the Bot feels (or the way they're set to look:
screens/dualeye.py, and the web page's Library > Eyes).
The module's own wiring: the Pi's SPI (its MOSI and clock: GPIO 10 and 11), one screen on CE0 (GPIO 8) and the
other on CE1 (GPIO 7), both screens' D/C on GPIO 25, their resets on GPIO 27 and 22, and their backlights on GPIO 24
and 23. The SPI is written to as it is (/dev/spidev0.0 and 0.1), and the pins are the kernel's own GPIO lines
(/dev/gpiochipN), as for the OLED HAT (oled.py), so nothing needs installing. What goes to the screens is what
dual_eye.py sends: the same start-up, then each picture whole (16 bits a pixel, RGB565, the high byte first).
The eyes are drawn as dual_eye.py draws them: the white, an iris (its fibres from a seed, or a robot's glowing rings),
a pupil (round, a cat's or a heart), a shine, and lids that follow where they look and close as they blink. They
wander about (a glance, held a while), blink now and then (sometimes twice), and their pupils grow and shrink slowly.
A mood moves their lids (happy, sleepy, angry, sad, surprised, in love, asleep; cool and curious too, as the Bot's
face looks). Each eye is turned and mirrored on its own, however the module sits. They're drawn on a thread of their
own, as often as the Pi can manage (a Pi 5 more often than a Pi 4), and only as they change; how bright they are is
their pixels, dimmer (the backlights are on or off).
Either eye can show something else in place of itself (eyeinfo.py: the time, the weather, prices, what's playing...).
And they dance to the music Pietato plays: its beats, as party mode's player finds them (glow.py's Beats), and how
loud it is, as it's heard (screens/dualeye.py tells them): with each beat (Party) they look somewhere new, blinking
and winking; or (Pulse) they stay put and throb, their irises swelling and glowing; or (Colours) their irises take a
new colour; their irises flare, they bob, their pupils grow with the music, and their lids lift as it gets louder
(dual_eye.py's dances).
One of your pictures can be on an eye (a GIF plays), across both, or their irises (eyepics.py). And they can follow
you: told where you are (eyefollow.py: a camera's), they look at you, their pupils bigger the nearer you are; someone
turning up after a while surprises them, and with nobody there for a while they get sleepy, then fall asleep."""
import collections
import fcntl
import io
import math
import os
import random
import struct
import threading
import time

import numpy as np
from PIL import Image, ImageDraw

from .oled import (GPIO_V2_GET_LINE_IOCTL, GPIO_V2_LINE_FLAG_OUTPUT, GPIO_V2_LINE_SET_VALUES_IOCTL, LINE_REQUEST,
                   REQ_CONSUMER, REQ_FD, REQ_FLAGS, REQ_LINES, Spi, oled_font, pi_chip)
from .eyeinfo import Views
from .eyepics import Pictures
from .theme import FONT_UI_BOLD

W = H = 160                  # each screen
DUAL_SPI = ("/dev/spidev0.0", "/dev/spidev0.1")   # the two screens: CE0's and CE1's
DUAL_DC = 25                 # both screens' D/C (low: a command; high: what goes with it), as the Pi numbers its pins
DUAL_RST = (27, 22)          # ...each one's reset
DUAL_BL = (24, 23)           # ...and its backlight
DUAL_HZ = 40000000           # the SPI's clock, as dual_eye.py has it
DUAL_MODE = 0
SPI_BUFSIZ = "/sys/module/spidev/parameters/bufsiz"   # the most the kernel takes in one write
SPI_PIECE = 4096             # ...as it comes
RESET_LOW, RESET_HIGH = 0.02, 0.15   # seconds the resets are held low, then given before the start-up
WAKE_WAIT = 0.2              # seconds after "sleep out" before the screens are turned on
PI_MODEL = "/proc/device-tree/model"
FPS_FOR = (("Pi 5", 30), ("Compute Module 5", 30), ("Pi 4", 24), ("Compute Module 4", 24))   # frames a second at
                             # most, by the Pi (its model: a Pi 500's and a Pi 400's as theirs)
FPS_ELSE = 15                # ...on any other (a Pi 3, a Zero 2 W)
TEST_SECS = 6.0              # seconds Which is which stays up

# the screens' start-up, as dual_eye.py sends it: (command, what goes with it)
INIT = (
    [(0xFE, b""), (0xEF, b"")]                       # its inner registers, unlocked
    + [(c, b"\xFF") for c in range(0x80, 0x90)]
    + [
        (0x3A, b"\x05"),                             # 16 bits a pixel (RGB565)
        (0xEC, b"\x01"),
        (0x74, bytes([0x02, 0x0E, 0x00, 0x00, 0x00, 0x00, 0x00])),
        (0x98, b"\x3E"),
        (0x99, b"\x3E"),
        (0xB5, b"\x0D\x0D"),                         # blanking porch
        (0x60, bytes([0x38, 0x0F, 0x79, 0x67])),
        (0x61, bytes([0x38, 0x11, 0x79, 0x67])),
        (0x64, bytes([0x38, 0x17, 0x71, 0x5F, 0x79, 0x67])),
        (0x65, bytes([0x38, 0x13, 0x71, 0x5B, 0x79, 0x67])),
        (0x6A, b"\x00\x00"),
        (0x6C, bytes([0x22, 0x02, 0x22, 0x02, 0x22, 0x22, 0x50])),
        (0x6E, bytes([0x03, 0x03, 0x01, 0x01, 0x00, 0x00, 0x0F, 0x0F,
                      0x0D, 0x0D, 0x0B, 0x0B, 0x09, 0x09, 0x00, 0x00,
                      0x00, 0x00, 0x0A, 0x0A, 0x0C, 0x0C, 0x0E, 0x0E,
                      0x10, 0x10, 0x00, 0x00, 0x02, 0x02, 0x04, 0x04])),
        (0xBF, b"\x01"),                             # dual gate: 160 by 160
        (0xF9, b"\x40"),
        (0x9B, b"\x3B"),
        (0x93, bytes([0x33, 0x7F, 0x00])),
        (0x7E, b"\x30"),
        (0x70, bytes([0x0D, 0x02, 0x08, 0x0D, 0x02, 0x08])),
        (0x71, bytes([0x0D, 0x02, 0x08])),
        (0x91, b"\x0E\x09"),
        (0xC3, b"\x19"),                             # vreg1a
        (0xC4, b"\x19"),                             # vreg1b
        (0xC9, b"\x3C"),                             # vreg2a
        (0xF0, bytes([0x53, 0x15, 0x0A, 0x04, 0x00, 0x3E])),   # gamma
        (0xF2, bytes([0x53, 0x15, 0x0A, 0x04, 0x00, 0x3A])),
        (0xF1, bytes([0x56, 0xA8, 0x7F, 0x33, 0x34, 0x5F])),
        (0xF3, bytes([0x52, 0xA4, 0x7F, 0x33, 0x34, 0xDF])),
    ]
)
MADCTL, INVERT_OFF, SLEEP_OUT, SCREEN_ON, SCREEN_OFF, SLEEP_IN = 0x36, 0x20, 0x11, 0x29, 0x28, 0x10
COLUMNS, ROWS, PICTURE = 0x2A, 0x2B, 0x2C    # where the picture goes (its columns, its rows), then the picture
WINDOW = bytes([0x00, 0x00, 0x00, W - 1])    # ...all of it (the screen's square, 0 to 159 each way)
BLACK = bytes(W * H * 2)


def spi_piece(path=SPI_BUFSIZ):
    """The most the kernel's SPI takes in one write (spidev's bufsiz: 4096 bytes, as it comes)."""
    try:
        with open(path) as f:
            n = int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return SPI_PIECE
    return max(256, min(1 << 16, n))


def fps_for(model):
    """Frames a second at most, for this Pi (its model, as the device tree has it)."""
    return next((fps for name, fps in FPS_FOR if name in model), FPS_ELSE)


# ---- the module's wires ---------------------------------------------------------------------------------------------
LINES = ("dc", "rst0", "rst1", "bl0", "bl1")   # its pins, in the order they're asked for (bit 0 to bit 4)


class Lines:
    """The module's pins, as outputs (low to start with: the screens held in reset, their backlights off): its D/C,
    its two resets and its two backlights, asked of the kernel together. OSError: no such chip, or another program
    has them."""

    def __init__(self, chips=None, pins=None):
        pins = tuple(pins or (DUAL_DC,) + DUAL_RST + DUAL_BL)
        chip = pi_chip(chips, max(pins))
        req = bytearray(LINE_REQUEST)
        struct.pack_into(f"{len(pins)}I", req, 0, *pins)
        struct.pack_into("31s", req, REQ_CONSUMER, b"pietato-eyes")
        struct.pack_into("Q", req, REQ_FLAGS, GPIO_V2_LINE_FLAG_OUTPUT)
        struct.pack_into("I", req, REQ_LINES, len(pins))
        try:
            fcntl.ioctl(chip, GPIO_V2_GET_LINE_IOCTL, req)
        finally:
            os.close(chip)
        self.fd = struct.unpack_from("i", req, REQ_FD)[0]

    def set(self, **levels):
        """Some of them set (dc=1, rst0=0, ...), the rest left as they are."""
        bits = mask = 0
        for name, level in levels.items():
            k = LINES.index(name)
            mask |= 1 << k
            bits |= (1 << k) if level else 0
        fcntl.ioctl(self.fd, GPIO_V2_LINE_SET_VALUES_IOCTL, struct.pack("QQ", bits, mask))

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


class EyeSpi(Spi):
    """One screen's SPI (its chip select's /dev/spidev): written in pieces as big as the kernel takes at once (a
    picture's 51200 bytes)."""

    def __init__(self, path, hz=DUAL_HZ, mode=DUAL_MODE, piece=None):
        super().__init__(path, hz, mode)
        self.piece = piece or spi_piece()

    def write(self, data):
        view = memoryview(data)
        for i in range(0, len(view), self.piece):
            os.write(self.fd, view[i:i + self.piece])


class Panels:
    """Both screens: reset, sent their start-up, then shown pictures. They share the SPI's clock and data, and the
    D/C pin (moved only as it changes); each has its own chip select, reset and backlight. eye 0 is CE0's, 1 CE1's."""

    def __init__(self, spis, lines, sleep=time.sleep):
        self.spis, self.lines = list(spis), lines
        self.dc = None
        lines.set(rst0=0, rst1=0, bl0=0, bl1=0)          # (both reset at once)
        sleep(RESET_LOW)
        lines.set(rst0=1, rst1=1)
        sleep(RESET_HIGH)
        for eye in (0, 1):
            for cmd, data in INIT:
                self.command(eye, cmd, data)
            self.command(eye, MADCTL, b"\x00")           # (its pixels as they come: dual_eye.py's, without --bgr)
            self.command(eye, INVERT_OFF)
            self.command(eye, SLEEP_OUT)
        sleep(WAKE_WAIT)
        for eye in (0, 1):
            self.command(eye, SCREEN_ON)
            self.show(eye, BLACK)
        self.lit = None
        self.light(True)

    def command(self, eye, cmd, data=b""):
        self.level(0)
        self.spis[eye].write(bytes((cmd,)))
        if data:
            self.level(1)
            self.spis[eye].write(data)

    def level(self, dc):
        if dc != self.dc:
            self.lines.set(dc=dc)
            self.dc = dc

    def show(self, eye, data):
        """A picture on one of them: W by H pixels, 2 bytes each (RGB565, the high byte first)."""
        self.command(eye, COLUMNS, WINDOW)
        self.command(eye, ROWS, WINDOW)
        self.command(eye, PICTURE, data)

    def light(self, on):
        """Their backlights, on or off (as it changes)."""
        if bool(on) != self.lit:
            self.lit = bool(on)
            self.lines.set(bl0=int(self.lit), bl1=int(self.lit))

    def close(self):
        """Dark, and off: black, their backlights off, asleep; and their wires let go of."""
        try:
            self.light(False)
            for eye in (0, 1):
                self.show(eye, BLACK)
                self.command(eye, SCREEN_OFF)
                self.command(eye, SLEEP_IN)
        except OSError:
            pass
        for s in self.spis:
            s.close()
        self.lines.close()


def panels(paths=DUAL_SPI, chips=None):
    """The module's two screens, on this Pi, started. OSError: no SPI, no pins, or another program has them."""
    spis = []
    try:
        for p in paths:
            spis.append(EyeSpi(p))
        lines = Lines(chips)
    except OSError:
        for s in spis:
            s.close()
        raise
    try:
        return Panels(spis, lines)
    except OSError:
        for s in spis:
            s.close()
        lines.close()
        raise


def rgb565(img):
    """A picture (H by W by 3, 0 to 255) as a screen takes it: 16 bits a pixel, its high byte first."""
    img = img.astype(np.uint16)
    v = ((img[..., 0] & 0xF8) << 8) | ((img[..., 1] & 0xFC) << 3) | (img[..., 2] >> 3)
    return v.astype(">u2").tobytes()


def orient(img, turn, mirror):
    """A picture as a screen that sits turned (0, 90, 180 or 270 degrees, clockwise) and mirrored shows it the right
    way up: mirrored first, then turned (dual_eye.py's)."""
    if mirror:
        img = img[:, ::-1]
    if turn:
        img = np.rot90(img, k=-(turn // 90))
    return img


# ---- the eyes, drawn -------------------------------------------------------------------------------------------------
IRIS_COLOURS = {"Blue": (70, 125, 195), "Green": (85, 150, 90), "Hazel": (150, 120, 60), "Brown": (120, 75, 40),
                "Amber": (215, 150, 40), "Grey": (130, 140, 150), "Violet": (135, 90, 190), "Red": (205, 40, 40),
                "Ice": (150, 210, 230)}      # (dual_eye.py's)
SCLERA = np.array([238, 234, 226], np.float32)
SCLERA_EDGE = np.array([205, 160, 155], np.float32)
PUPIL = np.array([6, 6, 8], np.float32)
HEART = np.array([225, 40, 85], np.float32)
LIDS = {"Dark": (np.array([10, 10, 12], np.float32), np.array([0, 0, 0], np.float32)),
        "Skin": (np.array([200, 145, 115], np.float32), np.array([55, 32, 28], np.float32))}
STYLES = ("Human", "Robot")
PUPILS = ("Round", "Cat", "Heart")
# each mood: (its lids drop, tilt, lower lids rise, lower lids' curve, its pupils' size, shut, a pupil of its own)
MOODS = {
    "Normal": (0, 0, 0, 18, 1.0, 0.0, None),
    "Happy": (4, 0, 40, -16, 1.0, 0.0, None),
    "Sleepy": (36, 0, 6, 18, 1.0, 0.0, None),
    "Angry": (18, 42, 10, 18, 0.8, 0.0, None),
    "Sad": (8, -38, 0, 18, 1.1, 0.0, None),
    "Surprised": (-14, 0, -6, 18, 0.35, 0.0, None),
    "Love": (4, 0, 34, -14, 1.0, 0.0, "Heart"),
    "Asleep": (0, 0, 0, 18, 1.0, 1.0, None),
    "Cool": (22, 0, 20, 6, 0.9, 0.0, None),          # (narrowed, top and bottom: the Bot's dark glasses)
    "Curious": (8, 0, 4, 18, 0.9, 0.0, None),        # (...and one of them wider: ONE_EYE's)
}
ONE_EYE = {"Curious": (-22, 0, -8, 0, 0.1)}         # the right eye's own, added to its mood's (the Bot's curious face:
                                                     # one eyebrow up)
NORMAL = MOODS["Normal"]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


class EyeArt:
    """How an eye's drawn (dual_eye.py's EyeRenderer): its white and its iris made once (for its colour and its
    style), then each frame drawn from where it looks, its pupil, how shut it is and its lids' shape."""
    R = 44            # the iris's radius (pixels)
    TRAVEL_X = 30     # ...how far it moves from the middle
    TRAVEL_Y = 25
    ANGLES, RINGS = 256, 64

    def __init__(self, iris_rgb, lids="Dark", seed=None, style="Human"):
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.xx = xx + 0.5
        self.yy = yy + 0.5
        self.nx = ((np.arange(W, dtype=np.float32) + 0.5) - W / 2) / (W / 2)
        self.lid, self.lash = LIDS.get(lids, LIDS["Dark"])
        self.iris_rgb = np.array(iris_rgb, np.float32)
        self.style = style
        self.iris_image = None        # a picture as its iris (IRIS by IRIS), or None: its own
        self.build()

    def build(self):
        r = np.hypot(self.xx - W / 2, self.yy - H / 2) / (W / 2)
        if self.style == "Robot":
            glow = np.exp(-((r - 0.93) / 0.03) ** 2)[..., None]
            self.sclera = np.array([14, 14, 17], np.float32) * (1.25 - 0.5 * r)[..., None] \
                + self.iris_rgb * 0.22 * glow
            self.iris_tex = self.robot_iris(self.iris_rgb)
        else:
            edge = (np.clip(r, 0, 1) ** 4)[..., None]
            shade = np.clip(1.0 - 0.45 * r ** 3, 0.35, 1.0)[..., None]
            self.sclera = (SCLERA * (1 - 0.35 * edge) + SCLERA_EDGE * 0.35 * edge) * shade
            self.iris_tex = self.human_iris(self.iris_rgb, np.random.default_rng(self.seed))

    def look(self, rgb, style):
        """Its colour and its style, as they are from now (made again only if they've changed)."""
        if tuple(self.iris_rgb) != tuple(float(c) for c in rgb) or style != self.style:
            self.iris_rgb, self.style = np.array(rgb, np.float32), style
            self.build()

    def lids(self, name):
        self.lid, self.lash = LIDS.get(name, LIDS["Dark"])

    def human_iris(self, base, rng):
        """Its iris, flat: [angle, ring], ring 0 at the pupil's edge, the last at its rim."""
        A, V = self.ANGLES, self.RINGS
        a = np.linspace(0, 2 * np.pi, A, endpoint=False)
        v = np.linspace(0, 1, V, dtype=np.float32)
        fibres = np.zeros(A)
        for _ in range(14):
            fibres += rng.uniform(0.3, 1.0) * np.sin(rng.integers(5, 70) * a + rng.uniform(0, 6.3))
        fibres = (fibres - fibres.min()) / (np.ptp(fibres) + 1e-6)
        coarse = rng.random((A, 9))                    # streaks that run outward
        pos = v * 8
        i0 = np.minimum(pos.astype(int), 7)
        t = pos - i0
        noise = coarse[:, i0] * (1 - t) + coarse[:, i0 + 1] * t
        noise = (noise + np.roll(noise, 1, 0) + np.roll(noise, -1, 0)) / 3
        wobble = np.zeros(A)
        for _ in range(4):
            wobble += np.sin(rng.integers(3, 12) * a + rng.uniform(0, 6.3))
        ring = (0.33 + 0.025 * wobble)[:, None]        # the collarette
        warm = np.array([235, 190, 110], np.float32)
        inner = base * 0.75 + warm * 0.25 + 20
        zone = smoothstep(ring - 0.03, ring + 0.03, v[None, :])[..., None]
        col = inner * (1 - zone) + base * zone
        lum = 0.5 + 0.7 * (0.5 * fibres[:, None] + 0.5 * noise)
        lum = lum + 0.3 * np.exp(-((v[None, :] - ring) / 0.045) ** 2)
        lum = lum * (1 - 0.8 * smoothstep(0.80, 1.0, v))[None, :]     # a dark rim
        lum = lum * (0.55 + 0.45 * smoothstep(0.0, 0.08, v))[None, :]  # ...and round the pupil
        return np.clip(col * lum[..., None], 0, 255).astype(np.float32)

    def robot_iris(self, base):
        """A robot's: rings that glow, in segments."""
        A, V = self.ANGLES, self.RINGS
        a = np.linspace(0, 1, A, endpoint=False)[:, None]
        v = np.linspace(0, 1, V, dtype=np.float32)[None, :]
        segs = ((a * 24) % 1.0 < 0.82).astype(np.float32)
        ticks = ((a * 96) % 1.0 < 0.5).astype(np.float32)
        lum = np.full((A, V), 0.12, np.float32)
        lum += 0.9 * np.exp(-((v - 0.06) / 0.05) ** 2)                 # a hot ring inside
        lum += 0.55 * segs * ((v > 0.34) & (v < 0.58))
        lum += 0.35 * ticks * ((v > 0.66) & (v < 0.80))
        lum += 1.0 * np.exp(-((v - 0.96) / 0.03) ** 2)                 # ...and its rim
        bright = np.clip(base * 1.25 + 25, 0, 255)
        return np.clip(bright * lum[..., None], 0, 255).astype(np.float32)

    def render(self, gx, gy, pupil, closed, shape=NORMAL[:4], inner=1, pupil_shape="Round", glow=0.0, swell=0.0):
        """The eye: gx, gy where it looks (-1 to 1, right and down), pupil how big (0 to 1), closed how shut (0 to
        1); shape its lids' (drop, tilt, lower lid's rise, its curve); inner 1 if its nose side is on the picture's
        right."""
        img = self.sclera.copy()
        R = self.R * (1 + swell)                       # (Pulse: bigger on a beat)
        cx = W / 2 + gx * self.TRAVEL_X
        cy = H / 2 + gy * self.TRAVEL_Y
        # its iris and pupil, only inside the iris's box
        x0, x1 = max(int(cx - R - 2), 0), min(int(cx + R + 3), W)
        y0, y1 = max(int(cy - R - 2), 0), min(int(cy + R + 3), H)
        dx = self.xx[y0:y1, x0:x1] - cx
        dy = self.yy[y0:y1, x0:x1] - cy
        ux = dx / (1 - 0.18 * gx * gx)                 # (the iris narrows at the sides)
        uy = dy / (1 - 0.18 * gy * gy)
        r = np.sqrt(ux * ux + uy * uy)
        p = R * (0.27 + 0.23 * pupil)
        p_tex = p if pupil_shape == "Round" else R * 0.12
        if self.iris_image is not None:                # (a picture in its place: no pupil over it)
            n = self.iris_image.shape[0] - 1
            ix = np.clip((ux / R * 0.5 + 0.5) * n, 0, n).astype(np.int32)
            iy = np.clip((uy / R * 0.5 + 0.5) * n, 0, n).astype(np.int32)
            col = self.iris_image[iy, ix].astype(np.float32)
        else:
            ai = (np.arctan2(uy, ux) * (self.ANGLES / (2 * np.pi))).astype(np.int32) % self.ANGLES
            vi = np.clip((r - p_tex) * ((self.RINGS - 1) / (R - p_tex)), 0, self.RINGS - 1).astype(np.int32)
            col = self.iris_tex[ai, vi]
        if glow:
            col = col * (1.0 + glow)                   # (the iris flares on a beat)
        if self.iris_image is not None:
            pass
        elif pupil_shape == "Cat":
            a, b = p * 0.30, min(p * 1.7, R * 0.92)
            de = np.sqrt((ux / a) ** 2 + (uy / b) ** 2)
            pa = np.clip((1 - de) * a + 0.5, 0, 1)[..., None]
            col = col * (1 - pa) + PUPIL * pa
        elif pupil_shape == "Heart":
            s = p * 1.05
            pa = 0
            for ox, oy in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
                X = (ux + ox) / s
                Y = -(uy + oy) / s + 0.15
                f = (X * X + Y * Y - 1) ** 3 - X * X * Y ** 3
                pa = pa + (f <= 0)
            pa = (pa / 4.0)[..., None]
            col = col * (1 - pa) + HEART * pa
        else:
            pa = np.clip(p - r + 0.5, 0, 1)[..., None]
            col = col * (1 - pa) + PUPIL * pa
        ia = np.clip((R - r) / 1.5 + 0.5, 0, 1)[..., None]
        box = img[y0:y1, x0:x1]
        box = box * (1 - ia) + col * ia
        for hx, hy, hr, strength in ((-0.34, -0.40, 6.5, 0.9), (0.30, 0.32, 2.5, 0.6)):   # (its shine)
            d = np.hypot(dx - hx * R, dy - hy * R)
            ha = (np.clip((hr - d) / 1.5 + 0.5, 0, 1) * strength)[..., None]
            box = box * (1 - ha) + 255.0 * ha
        img[y0:y1, x0:x1] = box
        # its lids: the upper one follows where it looks, both close as it blinks
        drop, tilt, lo_raise, lo_curve = shape
        up_open = 14 + 22 * gy + drop
        lo_open = 150 + 6 * gy - lo_raise
        meet = 108
        up = up_open + (meet - up_open) * closed
        lo = lo_open + (meet - lo_open) * closed
        curve = self.nx * self.nx
        opening = 1 - 0.75 * closed
        yu = (up + 34 * opening * curve + tilt * (1 - closed) * self.nx * inner)[None, :]
        yl = (lo - lo_curve * opening * curve)[None, :]
        yl = np.maximum(yl, yu)
        yy = self.yy
        shadow = (0.45 + 0.55 * np.clip((yy - yu) / 16, 0, 1)) * (0.80 + 0.20 * np.clip((yl - yy) / 8, 0, 1))
        img *= shadow[..., None]
        au = np.clip(yu - yy + 0.5, 0, 1)
        al = np.clip(yy - yl + 0.5, 0, 1)
        lid_a = np.maximum(au, al)[..., None]
        edge = np.clip(1 - np.minimum(np.abs(yy - yu), np.abs(yy - yl)) / 3, 0, 1)[..., None]
        lid_col = self.lid * (1 - edge) + self.lash * edge
        img = img * (1 - lid_a) + lid_col * lid_a
        return np.clip(img, 0, 255).astype(np.uint8)


def blink_curve(dt):
    """How shut a blink is, dt seconds after it started (None: it's over)."""
    if dt < 0.075:
        return ease(dt / 0.075)
    if dt < 0.11:
        return 1.0
    if dt < 0.25:
        return 1.0 - ease((dt - 0.11) / 0.14)
    return None


class Blink:
    """One eye's blink (or wink), started when it's asked for."""

    def __init__(self):
        self.t0 = None

    def start(self, t):
        if self.t0 is None:
            self.t0 = t

    def value(self, t):
        if self.t0 is None:
            return 0.0
        v = blink_curve(t - self.t0)
        if v is None:
            self.t0 = None
            return 0.0
        return v


class EyeMotion:
    """Where they look (a glance, held a while), their own blinks and their pupils' slow changes: dual_eye.py's, by
    the clock."""

    def __init__(self, now, rng=None):
        self.rng = rng or random.Random()
        self.start = self.target = (0.0, 0.0)
        self.move_t, self.move_dur = now, 0.1
        self.next_move = now + 1.0
        self.blink_t = None
        self.next_blink = now + self.rng.uniform(1.0, 3.0)
        self.phase = self.rng.uniform(0, 100)

    def gaze(self, t):
        s = ease((t - self.move_t) / self.move_dur)
        return (self.start[0] + (self.target[0] - self.start[0]) * s,
                self.start[1] + (self.target[1] - self.start[1]) * s)

    def resume(self, gaze, t):
        """Wandering again, from wherever they're looking now."""
        self.start = self.target = (gaze[0], gaze[1])
        self.move_t, self.move_dur = t, 0.1
        self.next_move = t + self.rng.uniform(0.4, 1.2)

    def update(self, t):
        """(where they look across, and down; how big their pupils are; how shut a blink of theirs has them)"""
        rnd = self.rng
        gx, gy = self.gaze(t)
        if t >= self.next_move:
            roll = rnd.random()
            if roll < 0.35:                            # a small correction
                tx, ty = gx + rnd.gauss(0, 0.06), gy + rnd.gauss(0, 0.06)
                hold = rnd.uniform(0.25, 0.8)
            elif roll < 0.55:                          # back to the middle
                tx, ty = rnd.gauss(0, 0.08), rnd.gauss(0, 0.08)
                hold = rnd.uniform(0.8, 2.5)
            else:                                      # somewhere new
                ang, rad = rnd.uniform(0, 2 * math.pi), rnd.uniform(0.35, 1.0)
                tx, ty = rad * math.cos(ang), rad * math.sin(ang)
                hold = rnd.uniform(0.5, 2.5)
            d = math.hypot(tx, ty)
            if d > 1:
                tx, ty = tx / d, ty / d
            dist = math.hypot(tx - gx, ty - gy)
            self.start, self.target = (gx, gy), (tx, ty)
            self.move_t, self.move_dur = t, 0.04 + 0.08 * dist
            self.next_move = t + self.move_dur + hold
            if dist > 0.7 and self.blink_t is None and rnd.random() < 0.3:
                self.next_blink = t
        closed = 0.0
        if self.blink_t is None and t >= self.next_blink:
            self.blink_t = t
        if self.blink_t is not None:
            v = blink_curve(t - self.blink_t)
            if v is None:
                self.blink_t = None
                double = rnd.random() < 0.12
                self.next_blink = t + (0.12 if double else rnd.uniform(1.5, 6.0))
            else:
                closed = v
        p = self.phase + t
        pupil = 0.5 + 0.28 * math.sin(0.53 * p) + 0.14 * math.sin(1.37 * p + 1.1) + 0.06 * math.sin(3.1 * p + 2.3)
        return gx, gy, min(max(pupil, 0.0), 1.0), closed


_RING = []


def ring():
    """A screen's round edge, as a mask (soft at its edge): the web page's picture of them."""
    if not _RING:
        big = Image.new("L", (W * 4, H * 4), 0)
        ImageDraw.Draw(big).ellipse((0, 0, W * 4 - 1, H * 4 - 1), fill=255)
        _RING.append(big.resize((W, H), Image.LANCZOS))
    return _RING[0]


def label_picture(text, rgb=(255, 214, 10)):
    """Which is which: a letter (L or R) big in the middle, white on black, and a bar along its top."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    d.rectangle((W // 2 - 46, 14, W // 2 + 46, 26), fill=rgb)
    d.text((W // 2, H // 2 + 8), text, font=oled_font(FONT_UI_BOLD, 84), fill=(255, 255, 255), anchor="mm")
    return np.asarray(img)


# ---- the eyes, on the module -----------------------------------------------------------------------------------------
WANT = {"mood": "Normal", "iris": IRIS_COLOURS["Blue"], "style": "Human", "lids": "Dark", "pupils": "Round",
        "blinks": True, "bright": 100, "turn": (0, 0), "mirror": (False, False), "swap": False, "gaze": None,
        "pupil": None, "show": ("Eye", "Eye"), "dance": "Off", "info": None, "picture": "",
        "pic_way": "On each eye", "pic_fit": "Fill", "pic_iris": False, "pic_at": 0.0, "follow": False,
        "cam_flip": False}   # how they're to look (want's): each eye's own, (left, right)
DANCES = ("Off", "Party", "Pulse", "Colours")
BEAT_COLOURS = ("Blue", "Green", "Amber", "Violet", "Red", "Ice")   # Colours: a new one of these each beat
FLARE, THROB = 0.11, 0.18    # seconds a beat's flare takes to fade (to a third): as they dance; Pulse's, longer
SWELL = 0.10                 # Pulse: their irises bigger on a beat, by this much at most (of their size)
SWELL_STEPS = 50             # ...in steps this small
HEARD_FOR = 1.0              # seconds after the music's last sound that it's still playing (between two songs: not)
BEAT_FOR = 2.0               # ...and after its last beat
LOUD_UP, LOUD_DOWN = 10.0, 2.5   # how quickly they follow the music getting louder, and quieter (each second)
BEAT_GAPS = (0.25, 1.5)      # seconds between two beats that say how fast it is (BPM): no closer, no further apart
SEEN_FOR = 1.5               # seconds someone's still where they were last seen (following them)
HELLO_AFTER = 6.0            # ...gone this long, and back: surprised
SLEEPY_AFTER, ASLEEP_AFTER = 90.0, 300.0   # ...nobody there this long: sleepy, then asleep (watching all the while)
PUPIL_STEPS = 24             # a pupil's size, in steps this small (of its whole range: under half a pixel), so an
                             # eye that's only its pupil drifting is drawn now and then, not every frame
MOVE_STEPS = 400             # ...where it looks, the same way
SHAPE_STEP = 0.1             # ...and its lids (pixels)


class Eyes:
    """The module's two eyes, drawn on a thread of their own, as want() last said: their mood, colour, style, lids,
    pupils, whether they blink by themselves, how bright (a percentage), and each eye's turn (degrees, clockwise)
    and mirror, (left, right) as you look at them (swap: the right eye is CE0's). gaze: where they look ((across,
    down), each -1 to 1) instead of about the room; pupil: how big their pupils are (0 to 1) instead of as they
    drift. blink() and test() are done at their next frame. Each eye is drawn and sent only as it changes; the web
    page's picture of them is what they show now (picture())."""

    def __init__(self, screens, fps=FPS_ELSE, clock=time.monotonic, run=True, rng=None):
        self.screens, self.clock = screens, clock
        self.period = 1.0 / max(1.0, fps)
        self.rng = rng or random.Random()
        now = clock()
        self.wanted = dict(WANT)
        self.art = EyeArt(WANT["iris"], seed=self.rng.randrange(1 << 30))
        self.motion = EyeMotion(now, self.rng)
        self.winks = [Blink(), Blink()]               # (the left eye's, the right's)
        self.asked = []                               # blinks asked for: "both", "left", "right"
        self.test_until = 0.0
        self.t_prev = now
        self.gaze = [0.0, 0.0]
        self.wandering = True
        self.pupil_now = 0.5
        self.shapes = [list(NORMAL[:6]), list(NORMAL[:6])]   # each eye's lids as they are now, on their way to its
        self.keys = [None, None]                      # what each screen shows now (none of it sent again)
        self.shown = [None, None]                     # ...as a picture, the right way up (the web page's)
        self.frames = self.drawn = self.sent = 0      # (frames looked at, eyes drawn, pictures sent: the web page
                                                      # asks for its picture of them as the last changes)
        self.views = Views()                          # (what an eye shows in place of itself: eyeinfo.py)
        self.beats = collections.deque(maxlen=32)     # the music's beats to come: (when they're heard, how hard)
        self.sounds = collections.deque(maxlen=64)    # ...how loud it is: (when, 0 to 1)
        self.last_beat = None                         # (when, how hard): the last one heard
        self.beat_n = 0                               # beats heard since the music started
        self.gaps = collections.deque(maxlen=8)       # ...the time between the last few
        self.heard_at = -1e9                          # when it was last heard
        self.loud = self.loudness = 0.0               # how loud it is now (0 to 1), as heard; ...as they show it
        self.dance_to = (0.0, 0.0)                    # where the dance has them look (None: about, as ever)
        self.beat_colour = None                       # Colours: their irises' colour since the last beat
        self.flash = (None, 0.0)                      # a mood for a moment (a timer that's run out), till then
        self.timer_seen = None                        # ...the timer that did it
        self.pics = Pictures()                        # (your pictures, made for them: eyepics.py)
        self.seen = None                              # where someone was last seen, following them: (across, down,
        self.seen_at = -1e9                           # how big), and when
        self.watched_at = None                        # when they started following (nobody there for a while: sleepy)
        self.met_at = None                            # ...when they last saw someone
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.closed = False
        self.thread = None
        if run:
            self.thread = threading.Thread(target=self.run, daemon=True, name="dualeye")
            self.thread.start()

    def want(self, **how):
        """How they're to look from now: the rest as they were."""
        self.wanted = dict(self.wanted, **how)

    def blink(self, which="both"):
        """A blink at the next frame: "both", "left" or "right" (a wink)."""
        with self.lock:
            if len(self.asked) < 8:
                self.asked.append(which)
        self.wake.set()

    def look_at(self, where):
        """(eyefollow.py's thread.) Someone's there, in the camera's picture: (across, down, how big), across and down
        from -1 to 1."""
        self.seen, self.seen_at = where, self.clock()

    def following(self, s, now):
        """Following someone: where they look ((across, down), or None: nobody there just now), and their mood while
        nobody is (sleepy, then asleep: None while somebody's been there lately)."""
        if not s.get("follow"):
            self.watched_at = None
            return None, None
        if self.watched_at is None:
            self.watched_at = now
        seen = self.seen if now - self.seen_at < SEEN_FOR else None
        if seen is None:
            alone = now - max(self.seen_at, self.watched_at)
            return None, "Asleep" if alone > ASLEEP_AFTER else "Sleepy" if alone > SLEEPY_AFTER else None
        x = seen[0] if s.get("cam_flip") else -seen[0]   # (the camera faces you as the eyes do: you, on its left,
        tx, ty = x * 1.3, seen[1] * 1.3                   #  are to the right in their pictures)
        r = math.hypot(tx, ty)
        if r > 1:
            tx, ty = tx / r, ty / r
        return (tx, ty), None

    def beat(self, t, hard=1.0):
        """(Party mode's player.) A beat in the music, heard at t (their clock), this hard (0 to 1)."""
        with self.lock:
            self.beats.append((t, float(hard)))

    def sound(self, t, level):
        """(...) The music, this loud (0 to 1, whatever the volume) as it's heard at t."""
        with self.lock:
            self.sounds.append((t, float(level)))

    def music(self, now, dt):
        """The music as they have it now: whether it's playing, how hard its last beat was (pulse: 0 to 1, falling
        away quickly), how long since it, how fast it is (BPM, once that's known), how loud, and how many beats have
        just been heard."""
        new = []
        with self.lock:
            while self.beats and self.beats[0][0] <= now:
                new.append(self.beats.popleft())
            while self.sounds and self.sounds[0][0] <= now:
                self.heard_at, self.loud = self.sounds.popleft()
        for t, hard in new:
            if self.last_beat is not None and BEAT_GAPS[0] <= t - self.last_beat[0] <= BEAT_GAPS[1]:
                self.gaps.append(t - self.last_beat[0])
            self.last_beat = (t, hard)
        since = now - self.last_beat[0] if self.last_beat is not None else None
        playing = now - self.heard_at < HEARD_FOR or (since is not None and since < BEAT_FOR)
        if not playing:
            self.beat_n, self.loud = 0, 0.0
            self.beat_colour = None
            self.gaps.clear()
        rate = LOUD_UP if self.loud > self.loudness else LOUD_DOWN
        self.loudness += (self.loud - self.loudness) * (1 - math.exp(-dt * rate))
        pulse = throb = 0.0
        if since is not None and 0 <= since < 1.0:
            pulse = math.exp(-since / FLARE) * (0.55 + 0.45 * self.last_beat[1])
            throb = math.exp(-since / THROB) * (0.55 + 0.45 * self.last_beat[1])
        bpm = round(60 / sorted(self.gaps)[len(self.gaps) // 2]) if len(self.gaps) >= 3 else None
        return {"playing": playing, "pulse": pulse, "throb": throb, "since": since, "bpm": bpm, "energy": self.loudness,
                "new": len(new) if playing else 0}

    def dance(self, how, n, now):
        """A beat (the nth since the music started), danced to: where they look next, and a blink or a wink now and
        then (dual_eye.py's)."""
        rnd = self.rng
        if how == "Colours":                           # (a new colour, not the one they have; looking about as ever)
            self.beat_colour = IRIS_COLOURS[rnd.choice([c for c in BEAT_COLOURS
                                                        if IRIS_COLOURS[c] != self.beat_colour])]
            self.dance_to = None
        elif how == "Party":                           # (anywhere: a blink each bar, a wink now and then)
            a, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(0.3, 0.9)
            self.dance_to = (r * math.cos(a), r * math.sin(a))
            if n % 4 == 0:
                self.winks[0].start(now)
                self.winks[1].start(now)
            elif n % 8 == 6:
                self.winks[(n // 16) % 2].start(now)
        else:                                          # (Pulse: they stay put, and throb)
            self.dance_to = (rnd.gauss(0, 0.08), rnd.gauss(0, 0.06))

    def test(self, secs=TEST_SECS):
        """Which is which, for a few seconds: L on the left eye, R on the right, each with a bar along its top (so it's
        plain which way up each is, and whether it's mirrored)."""
        self.test_until = self.clock() + secs
        self.keys = [None, None]
        self.wake.set()

    def testing(self):
        return self.clock() < self.test_until

    def picture(self):
        """The web page's picture of them (a PNG: the left eye, then the right, each round), or None before either's
        been drawn."""
        s = self.wanted
        left, right = (1, 0) if s["swap"] else (0, 1)
        pics = [self.shown[left], self.shown[right]]
        if pics[0] is None and pics[1] is None:
            return None
        gap = W // 8
        out = Image.new("RGBA", (2 * W + gap, H), (0, 0, 0, 0))
        for k, pic in enumerate(pics):
            if pic is not None:
                out.paste(Image.fromarray(pic), (k * (W + gap), 0), ring())
        buf = io.BytesIO()
        out.save(buf, "PNG")
        return buf.getvalue()

    def frame(self, now):
        """The eyes as they are now: each one drawn (and sent) if it's changed."""
        self.frames += 1
        s = self.wanted
        dt = min(max(now - self.t_prev, 0.0), 0.1)
        self.t_prev = now
        art = self.art
        art.lids(s["lids"])
        left, right = (1, 0) if s["swap"] else (0, 1)   # (which screen each is)
        with self.lock:
            asked, self.asked = self.asked, []
        for b in asked:                                # (a wink: the eye's own, as you look at it)
            for side in (("left", "right") if b == "both" else (b,)):
                self.winks[0 if side == "left" else 1].start(now)
        if self.testing():
            for side, eye, text in ((0, left, "L"), (1, right, "R")):
                key = ("test", text, s["turn"][side], s["mirror"][side], s["bright"])
                if key != self.keys[eye]:
                    self.send(eye, side, key, label_picture(text), s)
            return
        music = self.music(now, dt)
        dancing = music["playing"] and s.get("dance", "Off") in DANCES[1:]
        pulsing = dancing and s.get("dance") == "Pulse"
        iris = self.beat_colour if dancing and s.get("dance") == "Colours" and self.beat_colour else s["iris"]
        for _ in range(music["new"]):
            self.beat_n += 1
            if dancing:
                self.dance(s["dance"], self.beat_n, now)
        timer = ((s.get("info") or {}).get("timer") or {}).get("end")
        if timer is not None and now >= timer and timer != self.timer_seen:   # (a timer's run out: surprised, and a
            self.timer_seen = timer                                            #  blink)
            if now - timer < 5:
                self.flash = ("Surprised", now + 2.5)
                self.winks[0].start(now)
                self.winks[1].start(now)
        show = s.get("show") or ("Eye", "Eye")
        for side, eye in ((0, left), (1, right)):      # (an eye showing something else: that, as it changes)
            if show[side] == "Picture":
                key, pic = self.picture_of(s, side, now)
            elif show[side] != "Eye":
                key, paint = self.views.view(show[side], s, now, music)
                pic = None
            else:
                continue
            key = ("info", key, s["turn"][side], s["mirror"][side], s["bright"])
            if key != self.keys[eye]:
                self.send(eye, side, key, paint() if pic is None else pic, s)
        art.iris_image, iris_key = None, None          # (a picture as their irises: its frame now)
        if s.get("pic_iris") and s.get("picture"):
            got = self.pics.frames(s["picture"], "iris", "Fill")
            if isinstance(got, dict):
                n = Pictures.frame_at(got, now - s.get("pic_at", 0.0))
                art.iris_image, iris_key = got["frames"][n], (s["picture"], n)
        you, alone = self.following(s, now)
        if you is not None:
            if self.met_at is None or now - self.met_at > HELLO_AFTER:   # (someone there, after a while: hello)
                self.flash = ("Surprised", now + 1.2)
                self.winks[0].start(now)
                self.winks[1].start(now)
            self.met_at = now
        mgx, mgy, mpupil, mclosed = self.motion.update(now)
        target = you if you is not None else s.get("gaze")
        if target is None and dancing:
            target = self.dance_to
        if target is None:
            if not self.wandering:
                self.motion.resume(self.gaze, now)
                self.wandering = True
            else:
                self.gaze = [mgx, mgy]
        else:
            self.wandering = False
            k = 1 - math.exp(-dt * 14)
            self.gaze = [self.gaze[0] + (target[0] - self.gaze[0]) * k, self.gaze[1] + (target[1] - self.gaze[1]) * k]
        mood = alone or (s["mood"] if s["mood"] in MOODS else "Normal")
        if self.flash[0] is not None and now < self.flash[1]:
            mood = self.flash[0]
        k = 1 - math.exp(-dt * 8)
        for side in (0, 1):                            # (0: the left eye, 1: the right)
            want = list(MOODS[mood][:6])
            if side == 1 and mood in ONE_EYE:
                want[:5] = [a + b for a, b in zip(want[:5], ONE_EYE[mood])]
            now_shape = self.shapes[side]
            for i in range(6):
                now_shape[i] += (want[i] - now_shape[i]) * k
                if abs(want[i] - now_shape[i]) < (0.005 if i >= 4 else SHAPE_STEP / 2):
                    now_shape[i] = want[i]             # (there: it stops moving, and isn't drawn again for it)
        want_pupil = s["pupil"] if s.get("pupil") is not None else mpupil
        if you is not None and self.seen is not None:
            want_pupil = min(max(0.15 + self.seen[2] * 2.2, 0.0), 1.0)   # (nearer: bigger)
        if music["playing"]:
            want_pupil = 0.2 + 0.5 * music["energy"]   # (louder: wider)
        self.pupil_now += (want_pupil - self.pupil_now) * (1 - math.exp(-dt * 6))
        pshape = MOODS[mood][6] or (s["pupils"] if s["pupils"] in PUPILS else "Round")
        auto = mclosed if s["blinks"] else 0.0
        art.look(iris, s["style"])
        beat = music["throb"] if pulsing else music["pulse"]   # (Pulse: a beat seen more, for longer)
        bob = 0.12 * beat if dancing and not pulsing else 0.0
        glow = round((0.65 if pulsing else 0.45) * beat, 2) if music["playing"] else 0.0
        swell = round(SWELL * beat * SWELL_STEPS) / SWELL_STEPS if pulsing else 0.0
        gx, gy = (round(v * MOVE_STEPS) / MOVE_STEPS for v in (self.gaze[0], min(self.gaze[1] + bob, 1.0)))
        cache = {}
        for side, eye in ((0, left), (1, right)):
            if show[side] != "Eye":
                continue
            shape = self.shapes[side]
            pupil = min(max(self.pupil_now * shape[4] + (0.45 if pulsing else 0.3) * beat, 0.0), 1.0)
            pupil = round(pupil * PUPIL_STEPS) / PUPIL_STEPS
            closed = round(min(1.0, max(auto, self.winks[side].value(now), shape[5])), 3)
            drop = shape[0] + (6 - 14 * music["energy"] if music["playing"] else 0.0)   # (wide when it's loud)
            lids = tuple(round(v / SHAPE_STEP) * SHAPE_STEP for v in (drop,) + tuple(shape[1:4]))
            inner = 1 if side == 0 else -1
            look = (gx, gy, pupil, closed, lids, inner if abs(lids[1]) > 0.5 else 0, pshape, swell, iris_key, glow)
            key = ("eye", look, iris, s["style"], s["lids"], s["turn"][side], s["mirror"][side], s["bright"])
            if key == self.keys[eye]:
                continue
            if look not in cache:
                cache[look] = art.render(gx, gy, pupil, closed, lids, inner, pshape, glow, swell)
                self.drawn += 1
            self.send(eye, side, key, cache[look], s)

    def picture_of(self, s, side, now):
        """An eye's picture, as it's to show it (its key, and it): yours, made for the eye (on each eye, or its half of
        it across both), the frame of it there is now (a GIF's); or what to say for one there isn't."""
        path = s.get("picture") or ""
        across = s.get("pic_way") == "Across both"
        got = self.pics.frames(path, "across" if across else "each", s.get("pic_fit", "Fill")) if path else None
        if isinstance(got, dict):
            n = Pictures.frame_at(got, now - s.get("pic_at", 0.0))
            pic = got["frames"][n]
            if across:
                pic = pic[:, :W] if side == 0 else pic[:, W:]
            return ("picture", path, across, s.get("pic_fit"), side if across else 0, n), np.ascontiguousarray(pic)
        said = {None: "No picture yet", "loading": "", "error": "Can't open it"}[got]
        key, paint = self.views.view("Words", dict(s, info={"words": said}), now)
        return ("picture", path, said), paint()

    def send(self, eye, side, key, pic, s):
        """One eye's picture to its screen (eye: which; side: 0 the left eye, 1 the right): turned and mirrored as it
        sits, as bright as it's set, and kept as what it shows."""
        out = orient(pic, s["turn"][side], s["mirror"][side])
        bright = s["bright"]
        if bright < 100:
            out = (out.astype(np.uint16) * int(bright * 256 / 100) >> 8).astype(np.uint8)
        data = rgb565(out)
        if self.closed:
            return
        self.screens.show(eye, data)
        self.keys[eye] = key
        self.shown[eye] = pic
        self.sent += 1

    def close(self):
        """Dark, and off (once its last frame's done)."""
        self.closed = True
        self.wake.set()
        t = self.thread
        if t is not None and t is not threading.current_thread():
            t.join(timeout=2.0)
        self.screens.close()

    def run(self):
        while not self.closed:
            t0 = self.clock()
            self.wake.clear()
            try:
                self.frame(t0)
            except Exception as ex:                    # (the SPI gone wrong, say: tried again in a moment; never
                print(f"dualeye: {ex!r}", flush=True)   # its thread's end)
                self.keys = [None, None]
                self.wake.wait(2.0)
                continue
            wait = self.period - (self.clock() - t0)
            if wait > 0:
                self.wake.wait(wait)
