"""A 1.69 inch colour LCD on the Pi's pins (240 by 280, an ST7789 behind it): Waveshare's 1.69inch LCD Module, wired
the way Waveshare wires it, or the screen of PiSugar's Whisplay HAT. It shows what its row's set to (screens/lcd.py):
bars that move with the music, the time, the weather, your prices or the Bot's face; or, on a Pi with no other screen,
Pietato's own menus and your games (LcdFb, below).
The wiring. Both are on the Pi's SPI (its MOSI, clock and CE0: GPIO 10, 11 and 8). Waveshare's module: its D/C on
GPIO 25, its reset on GPIO 27 and its backlight on GPIO 18 (lit while that's high). The Whisplay HAT's own: its D/C on
GPIO 27, its reset on GPIO 4 and its backlight on GPIO 22 (lit while that's low); the HAT's coloured light is on GPIO
25, 24 and 23 (lit while they're low), held high here so it stays dark but for the beats (Blinker), and its button on
GPIO 17 (high while it's pressed: Button). The SPI is written to as it is
(/dev/spidev0.0), and the pins are the kernel's own GPIO lines (/dev/gpiochipN), as for the OLED HAT (oled.py), so
nothing needs installing. What goes to each screen is what its maker's own driver sends: the same start-up, then the
picture (16 bits a pixel, RGB565, the high byte first), only the part of it that's changed.
The glass is upright (240 across, 280 down): 280 of the chip's 320 rows, from its 20th. Its corners are round, so
what's drawn keeps a little way in from its edges. Turned (Settings > Screen > HATs > Rotate), the picture's drawn for
the glass as it sits (on its side: 280 across, 240 down) and turned here; the panel's told nothing different.
The bars are the OLED's (oled.py's Heard): the sound heard now, as party mode's player says it is, a bar as tall as
its piece is loud, in the accent colour. They're drawn on a thread of their own, a few times a second, and a picture
only as it changes."""
import fcntl
import mmap
import os
import select
import struct
import threading
import time

import numpy as np
from PIL import Image, ImageDraw

from .asyou import shm_path
from .dualeye import EyeSpi
from .eyeinfo import BG, DIM, DOWN, TEXT, TRACK, UP
from .face import draw_face, face_reach
from .fine import detail
from .oled import (BARS, DECAY, FLOOR, GPIO_V2_GET_LINE_IOCTL, GPIO_V2_LINE_FLAG_OUTPUT,
                   GPIO_V2_LINE_SET_VALUES_IOCTL, HELLO, IDLE_AFTER, IDLE_EVERY, LINE_REQUEST, QUIET_AFTER,
                   REQ_CONSUMER, REQ_FD, REQ_FLAGS, REQ_LINES, Heard, oled_font, pi_chip)
from .screen import Framebuffer
from .theme import FONT_UI, FONT_UI_BOLD
from .weather import draw_wx

LCD_W, LCD_H = 240, 280      # the glass, upright
LCD_SPI = "/dev/spidev0.0"   # the Pi's SPI, where the screen is (CE0)
LCD_HZ = 40000000            # the SPI's clock, as Waveshare's driver has it (the Pi makes that 31.25 MHz)
LCD_HZ_HAT = 62500000        # ...and the Whisplay HAT's: what a Pi Zero gives PiSugar's own driver (which asks 100)
LCD_MODE = 0
ROW0 = 20                    # the glass's first row, of the chip's 320
RESET = ((1, 0.01), (0, 0.02), (1, 0.15))   # its reset pin: each level, and the seconds it's held
WAKE_WAIT = 0.12             # seconds after "sleep out" before anything else is sent
MADCTL, COLOURS16, INVERT_ON, SLEEP_OUT, SCREEN_ON, SCREEN_OFF, SLEEP_IN = 0x36, 0x3A, 0x21, 0x11, 0x29, 0x28, 0x10
COLUMNS, ROWS, PICTURE = 0x2A, 0x2B, 0x2C    # where the picture goes (its columns, its rows), then the picture
REQ_ATTRS, REQ_ATTR0 = 296, 320              # a request's own values to start with: how many, and the first of them
ATTR_OUTPUT_VALUES = 2                       # (linux/gpio.h: GPIO_V2_LINE_ATTR_ID_OUTPUT_VALUES)

# each screen's start-up, as its maker's driver sends it: (command, what goes with it)
WAVESHARE_INIT = (
    (MADCTL, b"\x00"),                               # upright, as the module's own header has it
    (COLOURS16, b"\x05"),                            # 16 bits a pixel (RGB565)
    (0xB2, bytes([0x0B, 0x0B, 0x00, 0x33, 0x35])),   # porch
    (0xB7, b"\x11"),                                 # gate voltages
    (0xBB, b"\x35"),                                 # VCOM
    (0xC0, b"\x2C"),
    (0xC2, b"\x01"),
    (0xC3, b"\x0D"),
    (0xC4, b"\x20"),
    (0xC6, b"\x13"),                                 # how often it's redrawn
    (0xD0, b"\xA4\xA1"),
    (0xD6, b"\xA1"),
    (0xE0, bytes([0xF0, 0x06, 0x0B, 0x0A, 0x09, 0x26, 0x29, 0x33, 0x41, 0x18, 0x16, 0x15, 0x29, 0x2D])),   # gamma
    (0xE1, bytes([0xF0, 0x04, 0x08, 0x08, 0x07, 0x03, 0x28, 0x32, 0x40, 0x3B, 0x19, 0x18, 0x2A, 0x2E])),
    (0xE4, b"\x25\x00\x00"),                         # its gate lines: enough for the glass's rows
    (INVERT_ON, b""),                                # (these panels show their colours the right way with it on)
    (SLEEP_OUT, b""),
    (SCREEN_ON, b""),
)
WHISPLAY_INIT = (
    (SLEEP_OUT, b""),
    (MADCTL, b"\xC0"),                               # upright, as the HAT has its glass (the other way up)
    (COLOURS16, b"\x05"),
    (0xB2, bytes([0x0C, 0x0C, 0x00, 0x33, 0x33])),
    (0xB7, b"\x35"),
    (0xBB, b"\x32"),
    (0xC2, b"\x01"),
    (0xC3, b"\x15"),
    (0xC4, b"\x20"),
    (0xC6, b"\x0F"),
    (0xD0, b"\xA4\xA1"),
    (0xE0, bytes([0xD0, 0x08, 0x0E, 0x09, 0x09, 0x05, 0x31, 0x33, 0x48, 0x17, 0x14, 0x15, 0x31, 0x34])),
    (0xE1, bytes([0xD0, 0x08, 0x0E, 0x09, 0x09, 0x15, 0x31, 0x33, 0x48, 0x17, 0x14, 0x15, 0x31, 0x34])),
    (INVERT_ON, b""),
    (SCREEN_ON, b""),
)
# the two boards, by their names in Settings > Screen > HATs: each one's pins (as the Pi numbers them: its D/C, its
# reset, its backlight, and any others held high), the level its backlight's lit at, its start-up, and its SPI's
# clock (a HAT's own tracks carry a quicker one than a module's loose wires: a game's pictures come twice as often)
BOARDS = {
    "1.69 LCD": dict(pins=dict(dc=25, rst=27, bl=18), lit=1, init=WAVESHARE_INIT, hz=LCD_HZ),
    "Whisplay": dict(pins=dict(dc=27, rst=4, bl=22, red=25, green=24, blue=23), lit=0, init=WHISPLAY_INIT,
                     hz=LCD_HZ_HAT),
}
BOARD_NAMES = tuple(BOARDS)

EDGE = 12                    # what's drawn keeps this far in from the glass's edges (its corners are round)
BAR_W, BAR_GAP = 7, 2        # a bar's width, and the dark between two
BARS_WIDE = BARS * (BAR_W + BAR_GAP) - BAR_GAP
BARS_TALL = 150              # a bar at its tallest
BAR_FOOT = 2                 # under each bar, a line this thick that's always there (dimmer)
GAIN = 1.5                   # a bar's height: how loud its piece is, by this (of BARS_TALL), as the OLED's
FPS_FOR = (("Pi 5", 25), ("Compute Module 5", 25), ("Pi 4", 25), ("Compute Module 4", 25))   # its bars: frames a
FPS_ELSE = 15                # second, by the Pi (any other: a Pi 3, a Zero 2 W)
PRICE_ROWS = {False: 5, True: 4}   # your prices: rows at a time, upright and on its side
PRICE_ROW = 46               # ...each this tall
FACE_BIG = 2                 # the face is drawn this many times as big, then made small (smooth edges)
FACE_ROOM = 0.9              # ...and as big as leaves this much of the screen to it
TURNS = (0, 90, 180, 270)
MENUS_TIMES = 2              # Pietato's own menus on it (LcdFb): drawn this many times the glass's size, made small
SHADES = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.uint16)   # (frame_fine's
SHADES5 = np.tile(SHADES // 2, (LCD_H // 4, LCD_H // 4))   # pattern: for a colour's 5 bits, and its 6)
SHADES6 = np.tile(SHADES // 4, (LCD_H // 4, LCD_H // 4))
GAME_LOOK = (0.004, 0.05)    # a game's pictures: seconds between looks for a new one, while they come, and otherwise
GAME_NEXT = 0.001            # ...and after one's been sent: that took a picture's time or more, so the next is there
GAME_SURE = 1 / 30           # ...and between looks at the picture itself, whatever its file's clock says
GAME_QUIET = 1.0             # ...which have stopped coming once there's been none this long
GAME_GONE = 3.0              # ...and with no game at all for this long, its file's let go of
GAME_NEVER = 30.0            # ...or this long, if the game it was made for never came (it's still starting, till then)
LIGHT_FLASH = 0.09           # the Whisplay HAT's light: seconds it's on for a beat
LIGHT_LATE = 0.5             # ...a beat this many seconds gone by the time it's looked at: passed over
LIGHT_MIX = 0.001            # ...a colour that's a mix (each of red, green and blue on for its share of the flash,
                             # switched on and off as it goes): looked at again this soon
LIGHT_LEAST = 0.01           # ...a share smaller than this: none (a flash is too short to show it), or all of it
LIGHT_GAMMA = 2.2            # a colour's red, green and blue (0 to 255, as a screen shows them) as shares of the flash:
                             # as bright as they look on a screen
BUTTON_PIN = 17              # the Whisplay HAT's button: high while it's pressed (a resistor of its own holds it low)
BUTTON_STEADY = 15000        # ...microseconds it's to stay as it is to count (its contacts bounce)
GPIO_V2_LINE_FLAG_INPUT = 1 << 2               # (linux/gpio.h)
GPIO_V2_LINE_FLAG_EDGES = (1 << 4) | (1 << 5)  # ...told of each rise and fall
ATTR_DEBOUNCE = 3                              # ...GPIO_V2_LINE_ATTR_ID_DEBOUNCE
LINE_EVENT, EVENT_KIND, EVENT_RISING = 48, 8, 1   # ...a gpio_v2_line_event's size, where its kind is, a rise's


def fps_for(model):
    """Its bars' frames a second, for this Pi (its model, as the device tree has it)."""
    return next((fps for name, fps in FPS_FOR if name in model), FPS_ELSE)


def lcd_size(turn=0):
    """The picture's size, drawn for the glass turned this far (degrees, clockwise): (across, down)."""
    return (LCD_H, LCD_W) if turn in (90, 270) else (LCD_W, LCD_H)


# ---- the screen's wires ---------------------------------------------------------------------------------------------
class Lines:
    """A board's pins, as outputs, asked of the kernel together: each low to start with but its backlight (off,
    whichever level that is) and any others it has (high: the Whisplay HAT's light, dark). OSError: no such chip, or
    another program has them."""

    def __init__(self, board, chips=None):
        pins = BOARDS[board]["pins"]
        self.names = tuple(pins)
        self.dark = 0 if BOARDS[board]["lit"] else 1   # (its backlight's level while it's off)
        chip = pi_chip(chips, max(pins.values()))
        high = sum(1 << k for k, name in enumerate(self.names)
                   if name not in ("dc", "rst", "bl") or (name == "bl" and self.dark))
        req = bytearray(LINE_REQUEST)
        struct.pack_into(f"{len(pins)}I", req, 0, *pins.values())
        struct.pack_into("31s", req, REQ_CONSUMER, b"pietato-lcd")
        struct.pack_into("Q", req, REQ_FLAGS, GPIO_V2_LINE_FLAG_OUTPUT)
        struct.pack_into("I", req, REQ_ATTRS, 1)                         # (one more thing said: their levels now)
        struct.pack_into("IIQQ", req, REQ_ATTR0, ATTR_OUTPUT_VALUES, 0, high, (1 << len(pins)) - 1)
        struct.pack_into("I", req, REQ_LINES, len(pins))
        try:
            fcntl.ioctl(chip, GPIO_V2_GET_LINE_IOCTL, req)
        finally:
            os.close(chip)
        self.fd = struct.unpack_from("i", req, REQ_FD)[0]

    def set(self, **levels):
        """Some of them set (dc=1, rst=0, ...), the rest left as they are."""
        bits = mask = 0
        for name, level in levels.items():
            k = self.names.index(name)
            mask |= 1 << k
            bits |= (1 << k) if level else 0
        fcntl.ioctl(self.fd, GPIO_V2_LINE_SET_VALUES_IOCTL, struct.pack("QQ", bits, mask))

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


class Panel:
    """The screen: reset, sent its maker's start-up, made black, then lit; and shown pictures (frames: LCD_H rows of
    LCD_W pixels, RGB565). Only the part of a picture that's changed is sent: the smallest block with all of it."""

    def __init__(self, spi, lines, board, sleep=time.sleep):
        self.spi, self.lines = spi, lines
        self.on_level = BOARDS[board]["lit"]
        self.dc = None
        self.shown = None                              # what's on it (None: not known)
        self.lit = None
        for level, secs in RESET:
            lines.set(rst=level)
            sleep(secs)
        for cmd, data in BOARDS[board]["init"]:
            self.command(cmd, data)
            if cmd == SLEEP_OUT:
                sleep(WAKE_WAIT)
        self.show(np.zeros((LCD_H, LCD_W), np.uint16))   # (black before it's lit: not what its memory woke with)
        self.light(True)

    def command(self, cmd, data=b""):
        self.level(0)
        self.spi.write(bytes((cmd,)))
        if data:
            self.level(1)
            self.spi.write(data)

    def level(self, dc):
        if dc != self.dc:
            self.lines.set(dc=dc)
            self.dc = dc

    def show(self, frame):
        """A picture on it: how many of its pixels were sent (none: it's what's there already)."""
        if self.shown is None:
            x0, y0, x1, y1 = 0, 0, LCD_W, LCD_H
        else:
            new = frame != self.shown
            rows = np.flatnonzero(new.any(axis=1))
            if not len(rows):
                return 0
            y0, y1 = int(rows[0]), int(rows[-1]) + 1
            cols = np.flatnonzero(new[y0:y1].any(axis=0))
            x0, x1 = int(cols[0]), int(cols[-1]) + 1
        self.command(COLUMNS, struct.pack(">HH", x0, x1 - 1))
        self.command(ROWS, struct.pack(">HH", ROW0 + y0, ROW0 + y1 - 1))
        self.command(PICTURE, frame[y0:y1, x0:x1].astype(">u2").tobytes())
        self.shown = frame.copy()
        return (x1 - x0) * (y1 - y0)

    def light(self, on):
        """Its backlight, on or off (as it changes)."""
        if bool(on) != self.lit:
            self.lit = bool(on)
            self.lines.set(bl=self.on_level if self.lit else 1 - self.on_level)

    def has_led(self):
        """It has a coloured light of its own (the Whisplay HAT)."""
        return "red" in self.lines.names

    def led(self, red, green, blue):
        """That light: each of its colours on or off (lit while its pin's low). Nothing, on a board without one."""
        if self.has_led():
            self.lines.set(red=0 if red else 1, green=0 if green else 1, blue=0 if blue else 1)

    def close(self):
        """Dark, and off: its backlight off, the screen off and asleep; and its wires let go of. (Its coloured light's
        Blinker's: dark as that's put out, first.)"""
        try:
            self.light(False)
            self.command(SCREEN_OFF)
            self.command(SLEEP_IN)
        except OSError:
            pass
        self.spi.close()
        self.lines.close()


def panel(board, path=LCD_SPI, chips=None):
    """A board's screen, on this Pi, started. OSError: no SPI, no pins, or another program has them."""
    spi = EyeSpi(path, BOARDS[board]["hz"], LCD_MODE)
    try:
        lines = Lines(board, chips)
    except OSError:
        spi.close()
        raise
    try:
        return Panel(spi, lines, board)
    except OSError:
        spi.close()
        lines.close()
        raise


# ---- the Whisplay HAT's light, and its button ------------------------------------------------------------------------
def light_levels(rgb):
    """A colour (red, green and blue, 0 to 255) as the light makes it: the share of a flash each is on, 0 to 1."""
    out = []
    for v in rgb:
        share = (max(0, min(255, int(v))) / 255) ** LIGHT_GAMMA
        out.append(0.0 if share < LIGHT_LEAST else 1.0 if share > 1 - LIGHT_LEAST else round(share, 4))
    return tuple(out)


def light_mixed(levels):
    """A colour the light makes by switching (some of red, green or blue, not all or none of it)."""
    return any(0 < v < 1 for v in levels)


class Blinker:
    """The HAT's light, flashed for each beat as it's heard (flash: when, by clock; its colour: the share of the flash
    each of red, green and blue is on, 0 to 1): on at that moment, off a moment later. The light has no in-between, so
    a colour that's a mix is made by switching each on and off as the flash goes, on while its time on is behind its
    share (however late its thread's woken, it catches up). On a thread of its own (run), or a step at a time (the
    tests)."""

    def __init__(self, panel, clock=time.monotonic, run=True):
        self.panel, self.clock = panel, clock
        self.cv = threading.Condition()
        self.due = []                                 # [(when, colour)], soonest first
        self.off_at = 0.0                             # when it goes dark again (0: it's dark)
        self.levels = None                            # the flash that's lit: its colour
        self.on = (0, 0, 0)                           # ...red, green and blue, each on or off now
        self.lit_for = [0.0, 0.0, 0.0]                # ...how long each has been on in it
        self.began = self.looked = 0.0                # ...when it began, and when it was last looked at
        self.closed = False
        self.thread = None
        if run:
            self.thread = threading.Thread(target=self.run, daemon=True, name="lcd-light")
            self.thread.start()

    def flash(self, when, colour):
        with self.cv:
            if not self.closed:
                self.due.append((when, tuple(min(1.0, max(0.0, float(v))) for v in colour)))
                self.due.sort(key=lambda d: d[0])
                self.cv.notify()

    def set(self, on):
        if on != self.on:
            self.panel.led(*on)
            self.on = on

    def step(self, now):
        """What's due by now, done: seconds till something's next due (None: nothing is)."""
        lit = None
        while self.due and self.due[0][0] <= now:
            when, colour = self.due.pop(0)
            if now - when <= LIGHT_LATE:
                lit = colour
        if lit is not None:
            self.levels, self.lit_for, self.began, self.looked = lit, [0.0, 0.0, 0.0], now, now
            self.off_at = now + LIGHT_FLASH
            self.mix(now)
        elif self.off_at and now >= self.off_at:
            self.levels, self.off_at = None, 0.0
            self.set((0, 0, 0))
        elif self.levels is not None:
            self.mix(now)
        soon = [t for t in ((self.due[0][0] if self.due else None), self.off_at or None) if t is not None]
        if self.levels is not None and light_mixed(self.levels):
            soon.append(now + LIGHT_MIX)
        return max(0.0, min(soon) - now) if soon else None

    def mix(self, now):
        """The lit flash's red, green and blue, each on or off till it's next looked at: on while its time on would
        be behind its share of the flash by then."""
        gone = max(0.0, now - self.looked)
        self.lit_for = [t + gone * o for t, o in zip(self.lit_for, self.on)]
        self.looked = now
        by = now - self.began + LIGHT_MIX
        self.set(tuple(1 if v >= 1 or (v > 0 and t < v * by) else 0 for v, t in zip(self.levels, self.lit_for)))

    def run(self):
        with self.cv:
            while not self.closed:
                try:
                    wait = self.step(self.clock())
                except OSError as ex:                 # (its pins gone: dark, and nothing more)
                    print(f"lcd: its light: {ex}", flush=True)
                    return
                self.cv.wait(wait)

    def close(self):
        """Dark, its thread ended (before its screen's let go of: they share their pins)."""
        with self.cv:
            self.closed = True
            self.due = []
            self.cv.notify()
        if self.thread is not None:
            self.thread.join(1)
        try:
            self.panel.led(0, 0, 0)
            self.on = (0, 0, 0)
        except OSError:
            pass


class Button:
    """The HAT's button, as the kernel tells of it (each press and each letting go, steady for BUTTON_STEADY first):
    on_press(True) as it's pressed, on_press(False) as it's let go, from a thread of its own. OSError: no such pin, or
    another program has it (PiSugar's service, say). fd: the tests' (a pipe the kernel's events are written to)."""

    def __init__(self, on_press, chips=None, pin=BUTTON_PIN, fd=None):
        self.on_press, self.down, self.closed = on_press, False, False
        if fd is None:
            chip = pi_chip(chips, pin)
            req = bytearray(LINE_REQUEST)
            struct.pack_into("I", req, 0, pin)
            struct.pack_into("31s", req, REQ_CONSUMER, b"pietato-button")
            struct.pack_into("Q", req, REQ_FLAGS, GPIO_V2_LINE_FLAG_INPUT | GPIO_V2_LINE_FLAG_EDGES)
            struct.pack_into("I", req, REQ_ATTRS, 1)                      # (one more thing said: how steady)
            struct.pack_into("IIQQ", req, REQ_ATTR0, ATTR_DEBOUNCE, 0, BUTTON_STEADY, 1)
            struct.pack_into("I", req, REQ_LINES, 1)
            try:
                fcntl.ioctl(chip, GPIO_V2_GET_LINE_IOCTL, req)
            finally:
                os.close(chip)
            fd = struct.unpack_from("i", req, REQ_FD)[0]
        self.fd = fd
        self.stop_r, self.stop_w = os.pipe()          # (its thread woken to end)
        self.thread = threading.Thread(target=self.run, daemon=True, name="lcd-button")
        self.thread.start()

    def run(self):
        buf = b""
        while not self.closed:
            try:
                ready = select.select([self.fd, self.stop_r], [], [])[0]
                if self.stop_r in ready or self.closed:
                    return
                got = os.read(self.fd, LINE_EVENT * 16)
            except OSError:
                return
            if not got:
                return
            buf += got
            while len(buf) >= LINE_EVENT:
                kind = struct.unpack_from("I", buf, EVENT_KIND)[0]
                buf = buf[LINE_EVENT:]
                down = kind == EVENT_RISING
                if down != self.down:
                    self.down = down
                    try:
                        self.on_press(down)
                    except Exception as ex:           # (never its thread's end)
                        print(f"lcd: its button: {ex!r}", flush=True)

    def close(self):
        self.closed = True
        try:
            os.write(self.stop_w, b"x")
        except OSError:
            pass
        self.thread.join(1)
        for fd in (self.fd, self.stop_r, self.stop_w):
            try:
                os.close(fd)
            except OSError:
                pass


def rgb565(rgb):
    """A colour (red, green, blue: 0 to 255 each) as the screen takes it: 16 bits."""
    r, g, b = (int(v) for v in rgb)
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def frame_of(img, turn=0):
    """A picture (drawn for the glass turned this far: lcd_size's) as the screen takes it: turned to the glass's own
    way up, LCD_H rows of LCD_W pixels, 16 bits each."""
    a = np.asarray(img.convert("RGB"), dtype=np.uint16)
    v = ((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)
    return turned(v, turn)


def turned(v, turn):
    """Pixels drawn for the glass turned this far (clockwise), as the glass has them."""
    return np.ascontiguousarray(np.rot90(v, k=-(turn // 90)) if turn else v)


def frame_fine(img, turn=0):
    """As frame_of, for a picture with more shades than the screen has (Pietato's menus: a dark background going
    slowly from one colour to another would show as bands). Each pixel's taken a little up or down, in a pattern too
    fine to see, so a shade the screen hasn't got is made of the two either side of it. The pattern's the same every
    time: a pixel that hasn't changed is the same again, and isn't sent."""
    a = np.asarray(img.convert("RGB"), dtype=np.uint16)
    h, w = a.shape[:2]
    five, six = SHADES5[:h, :w], SHADES6[:h, :w]
    v = ((np.minimum(a[..., 0] + five, 255) >> 3) << 11) | ((np.minimum(a[..., 1] + six, 255) >> 2) << 5) \
        | (np.minimum(a[..., 2] + five, 255) >> 3)
    return turned(v, turn)


def halved(raw, w, h):
    """A picture (h rows of w pixels, 16 bits each, the low byte first: a game's, as the emulator writes it) made
    half the size each way: every pixel the average of four. Two at a time, side by side and then one above the
    other, their red, green and blue averaged all at once where they are in the 16 bits (what two pixels share, and
    half of what they don't, each colour's lowest bit kept from the one below it): a third of the work of taking
    them apart, which matters on a Pi Zero, many times a second. The first average is rounded down and the second
    up, so the picture's no darker or lighter for it."""
    v = np.frombuffer(raw, dtype="<u2").reshape(h, w)
    a, b = v[:, 0::2], v[:, 1::2]
    v = (a & b) + (((a ^ b) & 0xF7DE) >> 1)
    a, b = v[0::2], v[1::2]
    return (a | b) - (((a ^ b) & 0xF7DE) >> 1)


def picture_of(raw, w, h):
    """A picture (as halved takes it) as one of PIL's."""
    v = np.frombuffer(raw, dtype="<u2").reshape(h, w)
    r, g, b = v >> 11, (v >> 5) & 63, v & 31
    rgb = np.empty((h, w, 3), dtype=np.uint8)
    rgb[..., 0], rgb[..., 1], rgb[..., 2] = (r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)
    return Image.fromarray(rgb, "RGB")


# ---- what it shows: the time, the weather, your prices, the Bot's face ----------------------------------------------
def canvas(size, back=BG):
    img = Image.new("RGB", size, back)
    return img, ImageDraw.Draw(img)


def fit(d, s, width, size, font=FONT_UI_BOLD, least=11):
    """The biggest size (from size down) this fits across width in."""
    while size > least and d.textlength(s, font=oled_font(font, size)) > width:
        size -= 1
    return size


def lcd_time(size, clock, ampm="", day="", date="", tint=TEXT):
    """The time, as big as fits (its AM or PM small beside it), the day above it in the accent colour and the date
    under it."""
    W, H = size
    img, d = canvas(size)
    small = oled_font(FONT_UI_BOLD, 20)
    aw = d.textlength(ampm, font=small) + 6 if ampm else 0
    big = oled_font(FONT_UI_BOLD, fit(d, clock, W - 2 * EDGE - 8 - aw, 96, least=36))
    tw = d.textlength(clock, font=big)
    x, mid = (W - tw - aw) / 2, H / 2
    box = d.textbbox((x, mid), clock, font=big, anchor="lm")
    d.text((x, mid), clock, font=big, fill=TEXT, anchor="lm")
    if ampm:
        d.text((x + tw + 6, box[3]), ampm, font=small, fill=DIM, anchor="ls")
    if day:
        d.text((W / 2, box[1] - 20), day, font=oled_font(FONT_UI_BOLD, 20), fill=tint, anchor="mm")
    if date:
        d.text((W / 2, box[3] + 22), date, font=oled_font(FONT_UI, 19), fill=DIM, anchor="mm")
    return img


def lcd_weather(size, temp, words, icon, hi="", lo="", coming=(), tint=TEXT):
    """The weather here: its picture, how warm, its words, today's high and low, and the next three days under a
    line (each: its name, its picture, its high and low). All of it in the middle of the screen, however much of it
    there is."""
    W, H = size
    img, d = canvas(size)
    wide = W > H
    coming = list(coming)[:3]
    tf = oled_font(FONT_UI_BOLD, 54)
    head = 72 if wide else 72 + 6 + 42                 # (on its side: its picture beside how warm it is)
    tall = head + 12 + 20 + (22 if hi and lo else 0) + (16 + 64 if coming else 0)
    y = max(EDGE, (H - tall) // 2)
    pic = draw_wx(icon, 72)
    if wide:
        tw = d.textlength(temp, font=tf)
        x = (W - (pic.width + 14 + tw)) / 2
        img.paste(pic, (round(x), y), pic)
        d.text((x + pic.width + 14, y + 34), temp, font=tf, fill=TEXT, anchor="lm")
    else:
        img.paste(pic, (W // 2 - pic.width // 2, y), pic)
        d.text((W / 2, y + 72 + 6 + 21), temp, font=tf, fill=TEXT, anchor="mm")
    y += head + 12 + 10
    d.text((W / 2, y), words, font=oled_font(FONT_UI, fit(d, words, W - 2 * EDGE - 8, 19, font=FONT_UI)), fill=TEXT,
           anchor="mm")
    if hi and lo:
        y += 22
        d.text((W / 2, y), f"H {hi}   L {lo}", font=oled_font(FONT_UI_BOLD, 15), fill=DIM, anchor="mm")
    if coming:
        y += 10 + 16
        d.line((EDGE + 14, y, W - EDGE - 14, y), fill=TRACK, width=1)
        step = (W - 2 * EDGE - 16) / len(coming)
        for k, (name, pic_name, high, low) in enumerate(coming):
            cx = EDGE + 8 + step * (k + 0.5)
            small = draw_wx(pic_name, 24)
            d.text((cx, y + 15), name, font=oled_font(FONT_UI_BOLD, 14), fill=tint, anchor="mm")
            img.paste(small, (round(cx) - 12, y + 24), small)
            d.text((cx, y + 57), f"{high} {low}".strip(), font=oled_font(FONT_UI_BOLD, 13), fill=DIM, anchor="mm")
    return img


def lcd_prices(size, rows, tint=TEXT):
    """Your prices, a few at a time: each one's ticker with how far it's moved today under it (an arrow up or down,
    green or red, and by how much in percent), and its price on the right."""
    W, H = size
    img, d = canvas(size)
    rows = list(rows)[:PRICE_ROWS[W > H]]
    top = (H - len(rows) * PRICE_ROW) / 2
    left, right = EDGE + 10, W - EDGE - 10
    for k, (symbol, price, change) in enumerate(rows):
        mid = top + k * PRICE_ROW + PRICE_ROW / 2
        if k:
            d.line((left, mid - PRICE_ROW / 2, right, mid - PRICE_ROW / 2), fill=TRACK, width=1)
        sf = oled_font(FONT_UI_BOLD, 19)
        d.text((left, mid - 9 if change is not None else mid), symbol, font=sf, fill=tint, anchor="lm")
        room = right - left - d.textlength(symbol, font=sf) - 12
        d.text((right, mid), price, font=oled_font(FONT_UI_BOLD, fit(d, price, room, 22, least=12)), fill=TEXT,
               anchor="rm")
        if change is not None:
            colour, y = (UP if change >= 0 else DOWN), mid + 11
            d.polygon([(left, y + 4), (left + 8, y + 4), (left + 4, y - 3)] if change >= 0
                      else [(left, y - 3), (left + 8, y - 3), (left + 4, y + 4)], fill=colour)
            d.text((left + 12, y), f"{abs(change):.2f}%", font=oled_font(FONT_UI_BOLD, 13), fill=colour, anchor="lm")
    return img


def face_fit(size, shape=None, lashes=False):
    """The Bot's face on this screen: how big it's drawn (its size in pixels), as big as has all of it on the screen
    wherever its eyes look, with room to spare."""
    W, H = size
    left, up, right, down = face_reach(shape, lashes)
    return int(min((W - 2 * EDGE) / (left + right), (H - 2 * EDGE) / (up + down)) * FACE_ROOM)


def lcd_face(size, look="idle", shape=None, lashes=False, t=0.05, colour=TEXT, back=BG):
    """The Bot's face (face.py's: two big eyes and a little mouth, the shape and the colours its Character gives
    them), as it looks at t (it blinks, it glances about), in the middle of the screen."""
    W, H = size
    s = FACE_BIG
    big = Image.new("RGB", (W * s, H * s), back)
    draw_face(ImageDraw.Draw(big), W * s / 2, H * s / 2, face_fit(size, shape, lashes) * s, look, t, colour, back,
              lashes=lashes, shape=shape)
    return big.resize((W, H), Image.LANCZOS)


def lcd_bars(size, px, tint, back=BG):
    """Its bars (each one's height, in pixels), in the middle of the screen, in the accent colour, a dimmer line
    under each: the picture's pixels, 16 bits each."""
    W, H = size
    a = np.full((H, W), rgb565(back), np.uint16)
    lit = rgb565(tint)
    foot = rgb565(tuple((int(c) + 2 * b) // 3 for c, b in zip(tint, back)))
    left, base = (W - BARS_WIDE) // 2, (H + BARS_TALL) // 2
    for k in range(BARS):
        x = left + k * (BAR_W + BAR_GAP)
        a[base:base + BAR_FOOT, x:x + BAR_W] = foot
        h = int(px[k])
        if h > 0:
            a[base - h:base, x:x + BAR_W] = lit
    return a


# ---- what's on it, kept up ------------------------------------------------------------------------------------------
class LcdShow:
    """What the screen shows, on a thread of its own: its bars, fps times a second, each bar up to how loud its piece
    of the sound heard now is and falling back slowly; or a picture. picture(now, quiet): the picture to show in
    place of its bars ((a picture drawn for the glass as it's turned, seconds till it's asked again: None for a
    quarter of a second), or None for its bars); quiet: there's been no music for a while and its bars are down. With
    nothing fed and its bars down, it's looked at only now and then (what's fed wakes it; so does poke: what it shows
    was just changed)."""

    def __init__(self, screen, picture=None, turn=0, tint=TEXT, fps=FPS_ELSE, clock=time.monotonic, run=True):
        self.screen, self.picture_of, self.clock = screen, picture, clock
        self.turn = turn if turn in TURNS else 0
        self.tint = tuple(tint)
        self.gap = 1.0 / max(1.0, float(fps))
        self.resting = False                           # (a picture's on the screen, in place of its bars)
        self.pinned = False                            # (...whatever plays: not for the quiet alone)
        self.again = IDLE_EVERY                        # (...and it's asked for again in this many seconds)
        self.drawn = None                              # (...the picture itself, as it was given)
        self.heard_of = Heard()
        self.h = np.zeros(BARS)                        # each bar now (0 to 1)
        self.px = np.zeros(BARS, dtype=np.int64)       # ...and as it's drawn (pixels)
        self.barred = None                             # (its bars as last sent: how tall, turned how, which colour)
        self.last = None
        self.fed = -1e9                                # when sound was last fed
        self.up = 0.0                                  # its bars up this far, the next frame (hello's)
        self.writing = threading.Lock()                # (the screen written to by one at a time: never once it's shut)
        self.wake = threading.Event()
        self.closed = False
        if run:
            threading.Thread(target=self.run, daemon=True, name="lcd").start()

    def heard(self, pcm, t, gain=1.0):
        """(The player's thread.) Sound, its first sample heard at t (this Pi's clock)."""
        self.heard_of.feed(pcm, t, gain)
        self.fed = self.clock()
        if not self.pinned:
            self.wake.set()

    def poke(self):
        """What it shows was just changed (Settings > Screen > HATs): looked at now."""
        self.wake.set()

    def turned(self, turn):
        """Turned this far, from now (Settings > Screen > HATs > Rotate): what it shows drawn again, that way up."""
        self.turn = turn if turn in TURNS else 0
        self.drawn = None
        self.wake.set()

    def tinted(self, tint):
        """The accent colour, as it's changed: its bars in it from now."""
        self.tint = tuple(tint)
        self.wake.set()

    def hello(self):
        """Its bars up a little, once, and down again: it's lit (as it's turned on with its bars picked)."""
        self.up, self.fed = HELLO, self.clock()
        self.wake.set()

    def frame(self, now):
        """The bars as they are now, drawn (if they've changed)."""
        new = self.heard_of.levels(now)
        if self.up:
            new, self.up = np.maximum(new, self.up), 0.0
        fall = 1.0 if self.last is None else DECAY ** (max(0.0, now - self.last) * 25.0)   # (as the OLED's fall: by
        self.last = now                                                                    # DECAY 25 times a second)
        self.h = np.maximum(new, self.h * fall)
        self.h[self.h < FLOOR] = 0.0
        self.px = np.minimum(BARS_TALL, (self.h * (BARS_TALL * GAIN)).astype(np.int64))
        turn, tint = self.turn, self.tint              # (as they are now: either may be changed from another thread)
        key = (self.px.tobytes(), turn, tint)
        if key != self.barred:
            with self.writing:
                if self.closed:
                    return
                self.screen.show(turned(lcd_bars(lcd_size(turn), self.px, tint), turn))
            self.barred = key

    def idle(self, now):
        return not self.px.any() and now - self.fed > IDLE_AFTER

    def rest(self, now):
        """A picture in place of its bars (picture's: as it's picked, or the quiet's), sent as it changes. None of
        one any more (music again, with its bars picked): its bars, from nothing."""
        quiet = not self.px.any() and now - self.fed > QUIET_AFTER
        got = self.picture_of(now, quiet) if self.picture_of is not None else None
        img, wait = got if got is not None else (None, None)
        self.again = IDLE_EVERY if wait is None else max(0.02, min(IDLE_EVERY, wait))
        self.pinned = img is not None and not quiet
        if img is None:
            if self.resting:                           # (its bars again: drawn afresh, whatever they were)
                self.resting, self.drawn, self.barred, self.last = False, None, None, None
                self.h[:] = 0.0
                self.px = np.zeros(BARS, dtype=np.int64)
            return
        turn = self.turn
        if img is not self.drawn:
            if img.size != lcd_size(turn):             # (drawn for the glass the other way round: it's just been
                self.again = 0.02                      # turned, and is drawn again in a moment)
                return
            with self.writing:
                if self.closed:
                    return
                self.screen.show(frame_of(img, turn))
            self.drawn = img
        self.h[:] = 0.0                                # (its bars: down, under a picture; up from nothing, after one)
        self.px = np.zeros(BARS, dtype=np.int64)
        self.last, self.barred = None, None
        self.resting = True

    def run(self):
        due = self.clock()
        while not self.closed:
            now = self.clock()
            self.wake.clear()                          # (woken from here on: seen at its next wait, not lost)
            try:
                self.rest(now)
                if not self.resting:
                    self.frame(now)
            except Exception as ex:                    # (the SPI gone wrong, say: tried again in a moment; never
                print(f"lcd: the screen: {ex!r}", flush=True)   # its thread's end)
                time.sleep(2.0)
            if self.resting or self.idle(now):
                self.wake.wait(self.again if self.resting else IDLE_EVERY)
                due = self.clock()
                continue
            due += self.gap                            # (a steady pace: only what's left of this frame is waited)
            wait = due - self.clock()
            if wait > 0:
                time.sleep(wait)
            else:
                due = self.clock()

    def bars(self):
        """Its bars as last drawn (each one's height in pixels): for the tests."""
        return self.px.copy()

    def close(self):
        self.closed = True
        self.wake.set()
        with self.writing:
            self.screen.close()


# ---- Pietato's own screen: its menus, and your games ----------------------------------------------------------------
class LcdFb:
    """The screen as media mode's own, where a Framebuffer would be (screen.py), on a Pi with no other: Settings >
    Screen > HATs > What it shows > Menus and games. The menus are drawn twice the glass's size as it's turned (560 by
    480 on its side, 480 by 560 upright: sizes they're laid out well at), and each picture of them is made half that,
    every pixel the average of four, so small words are as sharp as they can be. Only what's changed is sent
    (Panel.show).
    A game draws for itself (pitato/emulator.py, a process of its own): into a file in memory, the menus' size, 16
    bits a pixel, as it would into a screen's own memory (game_screen: the emulator's --fb). Its pictures are sent on
    from a thread here as they come, each made half the size the same way, for as long as media mode says the game
    has the screen (game_on: True; False while its menu's up; None with no game at all). The emulator keeps its own
    pace, and its sound with it: a picture that isn't sent before the next one comes is passed over. A new picture's
    known by the file's own clock (when it was last written), looked at every few milliseconds, and by the picture
    itself, looked at a little less often, in case that clock says nothing.
    A menu picture's made small as it's shown, and sent from a thread of its own (dithered, then only what's changed,
    over the SPI), so media mode's loop, which reads the buttons, never waits for the screen; one shown before the last
    was sent is passed over for the newest (menus_run: media mode's; without it, sent as it's shown)."""
    same = False                                      # (its pictures are made small: never the menus' own pixels)
    s = 1                                             # (...and the menus drawn no finer than they're laid out)

    def __init__(self, panel, turn=0, game_on=lambda: None, clock=time.monotonic, run=True, menus_run=False):
        self.panel, self.game_on, self.clock, self.run, self.menus_run = panel, game_on, clock, run, menus_run
        self.lock = threading.RLock()                 # (the screen, written to by one at a time: never once it's shut)
        self.closed = False
        self.last = None                              # the last menu picture, for the web page
        self.frames = Framebuffer.count
        self.game = None                              # a game's file: where it is, its pixels, how it's seen
        self.pump = None                              # ...and the thread that sends its pictures on
        self.gone = None                              # ...when there was first no game for it (None: there's one)
        self.sent = 0                                 # (a game's pictures sent on, ever: for the tests)
        self.failed = False                           # (a picture couldn't be sent: said, the once)
        self.due = threading.Condition()              # the next menu picture to send (its thread's told)
        self.next = None                              # ...(the picture, made small; how it's turned), or None
        self.sender = None                            # ...and the thread that sends them
        self.closing = False                          # (being shut: its thread sends what's left, and ends)
        self.turned(turn)

    def turned(self, turn):
        """Turned this far (degrees, clockwise: its Rotate row), from the next picture: the menus are another shape
        with it. (A game that's on stays as it started.) Not kept as "turn": that's a Framebuffer's own turning of
        its pictures, and this has none of that."""
        with self.lock:
            self.turned_by = turn if turn in TURNS else 0
            self.real_w, self.real_h = lcd_size(self.turned_by)   # the glass, as it's seen
            self.w, self.h = self.real_w * MENUS_TIMES, self.real_h * MENUS_TIMES   # what the menus are drawn at

    def small(self, pic):
        """A picture of the menus, the glass's size: a whole number of its pixels to each of the glass's (two;
        four, drawn finely for the web page), averaged; anything else, scaled."""
        if pic.mode != "RGB":
            pic = pic.convert("RGB")
        k = pic.width // self.real_w
        if k >= 1 and pic.size == (self.real_w * k, self.real_h * k):
            return pic.reduce(k) if k > 1 else pic
        return pic.resize((self.real_w, self.real_h), Image.BILINEAR)

    def show(self, img):
        self.last = img
        Framebuffer.count += 1
        self.frames = Framebuffer.count
        pic = img.pic if detail(img) > 1 else img     # (drawn finely: its own pixels)
        small = self.small(pic)
        if small is pic:                              # (a picture of its own: the menus' may be drawn on again)
            small = pic.copy()
        if not self.menus_run:
            self.send(small, self.turned_by)
            return
        with self.due:
            if self.closed:
                return
            self.next = (small, self.turned_by)
            if self.sender is None and not self.closing:
                self.sender = threading.Thread(target=self.send_run, daemon=True, name="lcd-menus")
                self.sender.start()
            self.due.notify()

    def send_run(self):
        """(Its own thread.) Each menu picture shown sent on, the newest (one shown before it was sent: passed over),
        till the screen's being shut, and then what's left."""
        while True:
            with self.due:
                while self.next is None and not self.closing:
                    self.due.wait()
                if self.next is None:
                    self.sender = None
                    return
                pic, self.next = self.next, None
            self.send(*pic)

    def send(self, small, turn):
        """A menu picture (made small, for the glass turned so) on the screen: dithered, and only what's changed."""
        with self.lock:
            if self.closed:
                return
            try:
                self.panel.show(frame_fine(small, turn))
                self.failed = False
            except OSError as ex:                     # (the SPI gone wrong: never the menus' end, which the web page
                self.panel.shown = None               # still has; the next picture's sent whole)
                if not self.failed:
                    self.failed = True
                    print(f"lcd: a picture couldn't be sent: {ex}", flush=True)

    def show_part(self, img, box):
        self.show(img)                                # (only what's changed is sent, whatever's drawn)

    def invalidate(self):
        """What's on it isn't taken as known: the next picture's sent whole."""
        with self.lock:
            self.panel.shown = None

    def power(self, on):
        """Its backlight on, or off (the screen resting). True: it did as it was asked."""
        with self.lock:
            if self.closed:
                return False
            try:
                self.panel.light(on)
            except OSError:
                return False
        return True

    # -- a game's pictures ---------------------------------------------------------------------------------------------
    def game_screen(self, you=None):
        """Where a game draws from now (the emulator's --fb: "path:WIDTHxHEIGHT:16", a plain file as big as the
        menus, all black), made anew for each game. you: who the game runs as (asyou.py's as_you: Popen's arguments),
        so the file's theirs to write in. OSError: it can't be made."""
        with self.lock:
            if self.closed:
                raise OSError("the screen's shut")
            self.game_drop()
            w, h = self.w, self.h
            path = shm_path(f"pitato-lcd-{os.getpid()}.fb")
            try:
                os.unlink(path)                       # (one left by a Pietato that stopped short, with its number)
            except OSError:
                pass
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            try:
                os.ftruncate(fd, w * h * 2)
                if you:
                    os.fchown(fd, you["user"], you["group"])
                pixels = mmap.mmap(fd, w * h * 2, access=mmap.ACCESS_READ)
            except (OSError, ValueError, KeyError):
                os.close(fd)
                os.unlink(path)
                raise
            self.game = dict(path=path, fd=fd, pixels=pixels, w=w, h=h, turn=self.turned_by, raw=bytes(w * h * 2),
                             stamp=os.fstat(fd).st_mtime_ns, on=False, drawn=False, again=False, looked=-1e9,
                             came=-1e9, had=False)
            self.gone = None
            if self.pump is None and self.run:
                self.pump = threading.Thread(target=self.pump_run, daemon=True, name="lcd-game")
                self.pump.start()
        return f"{path}:{w}x{h}:16"

    def game_drop(self):
        """(The screen its own.) The game's file, let go of."""
        g, self.game = self.game, None
        if g is None:
            return
        for end in (g["pixels"].close, lambda: os.close(g["fd"]), lambda: os.unlink(g["path"])):
            try:
                end()
            except (OSError, ValueError, BufferError):
                pass

    def pump_run(self):
        """(Its own thread.) A game's pictures sent on, while there's a game."""
        while True:
            wait = self.game_step()
            if wait is None:
                return
            time.sleep(wait)

    def game_step(self):
        """One look at the game's picture, sent on if it's due: seconds till the next look, or None when there's
        nothing more to look at (no game for a while: its file's let go of; or the screen's shut)."""
        with self.lock:
            g = self.game
            if self.closed or g is None:
                self.pump = None
                return None
            now = self.clock()
            on = self.game_on()
            g["had"] = g["had"] or on is not None     # (the game it was made for has come)
            self.gone = None if on is not None else now if self.gone is None else self.gone
            if self.gone is not None and now - self.gone >= (GAME_GONE if g["had"] else GAME_NEVER):
                self.game_drop()
                self.pump = None
                return None
            try:
                if on:
                    return self.game_look(g, now)
                g["on"] = False                       # (the menus have the screen: its picture again, after)
            except Exception as ex:                   # (the SPI gone wrong, say: tried again in a moment, the
                self.panel.shown = None               # picture sent whole; never its thread's end)
                g["on"] = False
                print(f"lcd: a game's picture: {ex!r}", flush=True)
                return 2.0
            return GAME_LOOK[1]

    def game_look(self, g, now):
        """(Its thread, the screen its own.) The game's picture, sent if it's a new one, or the menus were on the
        screen till now: seconds till it's looked at again. Nothing's sent till the game's drawn something (what was
        up as it started stays up: its name, and Starting)."""
        first, g["on"] = not g["on"], True
        stamp = os.fstat(g["fd"]).st_mtime_ns
        new = stamp != g["stamp"]
        sent = self.sent
        if new or g["again"] or first or now - g["looked"] >= GAME_SURE:
            # (again: once more after a new one, in case more of it was written in the same tick of that clock)
            g["stamp"], g["again"], g["looked"] = stamp, new, now
            raw = bytes(g["pixels"])
            if new or raw != g["raw"]:
                g["drawn"], g["came"] = True, now
            if g["drawn"] and (first or raw != g["raw"]):
                self.panel.show(turned(halved(raw, g["w"], g["h"]), g["turn"]))
                g["raw"] = raw                        # (sent: not before, so one that couldn't be is tried again)
                self.sent += 1
        if self.sent != sent:
            return GAME_NEXT
        return GAME_LOOK[0] if now - g["came"] < GAME_QUIET else GAME_LOOK[1]

    def grab(self, max_w=640):
        """A picture of what a game's drawn, as it's seen (black, with none): for its menu's background, and the web
        page."""
        with self.lock:
            g = self.game
            raw, size = (bytes(g["pixels"]), (g["w"], g["h"])) if g is not None else (None, (self.w, self.h))
        if raw is None:
            return Image.new("RGB", size)
        img = picture_of(raw, *size)
        if img.width > max_w:
            img = img.resize((max_w, max(1, round(img.height * max_w / img.width))), Image.BILINEAR)
        return img

    def close(self):
        """Dark, and let go of (its pins and its SPI; a game's file). A menu picture on its way: sent first (the last
        one, "Shutting down" say, is seen)."""
        with self.due:
            self.closing = True
            self.due.notify_all()
            sender = self.sender
        if sender is not None and sender is not threading.current_thread():
            sender.join(2)                            # (what it has: sent, and it ends)
        with self.due:
            pic, self.next = self.next, None
        if pic is not None:
            self.send(*pic)
        with self.lock:
            if self.closed:
                return
            self.closed = True
            self.game_drop()
            self.panel.close()
