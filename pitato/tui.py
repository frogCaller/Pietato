#!/usr/bin/env python3
"""Pietato in a terminal: its apps as text menus, for anyone who'd rather stay in the terminal, and for a handheld
whose screen is a terminal's (setup.sh installs it as the pietato command; Settings > At start-up > Terminal UI makes
it this Pietato's own: it starts on the console, and the home screen is never come to). It runs on the Pi, in any
terminal there: its console (or fbterm, on a handheld whose kernel has none), or one opened over SSH. It asks media
mode what the web page asks, through the same door on this machine only (control.py), so it does nothing media mode
doesn't do already: a song or a station picked here plays on the Pi, and the Pi's in the terminal still. On its own:
Python's own curses, nothing to install, run as you.

Its first screen is this machine at a glance: how busy its CPU is, with something that turns under the numbers (a
donut, a cube, a fire, a face: g for the next), its memory and its disks; the weather and your
prices (media mode's: Weather's town, Finance's stocks and coins), the network and what's running. Two columns in a
terminal wide enough, three in a very wide one, a page at a time in a narrow one. Enter brings up the menu: Now
playing, Music (your ~/Music, by folder), Radio, the Bot (typed to), System and Settings so far. Each has the whole
screen, under its name and a line across; a mark beside the row you're on, another beside what's playing; what the
keys do on the last line. Now playing has the sound as bars, moving with the music as media mode hears it (v hides
them).

Keys: Enter opens the menu, and what you're on; the arrows move (right goes in too, left back out); Backspace and Esc
go back; Tab is Now playing, Space pauses, + and - are the volume, n and p the next one and the one before, / looks
for something in a list, q leaves. In the Pi's terminal a controller's buttons are those keys already (the d-pad the
arrows, A Enter, B Backspace, START Esc, X Tab, L and R a page up and down, SELECT q, Y Ctrl+C: asked first, as q is),
so it needs no keyboard; and where this is the Pietato's own, its HOME is the first screen (F1)."""
import collections
import datetime
import functools
import glob
import http.client
import itertools
import json
import locale
import math
import os
import pwd
import queue
import random
import re
import shutil
import socket
import sys
import threading
import time
import unicodedata
import urllib.parse

CONTROL = ("127.0.0.1", 5480)                  # media mode's door, on this machine only (config.py's CONTROL_PORT)
CONTROL_KEY = "/run/pitato/control-key"        # ...and its key, yours and root's to read (config.py's)
STATE_FILE = "/var/lib/pitato/state.json"      # the settings, kept (config.py's): At start-up's is read from it
TERMINAL_UI = "Terminal UI"                    # Settings > At start-up's word for this (config.py's)
AUDIO_EXTS = {".mp3", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".wav", ".wma"}   # (util.py's)
PLAY_MOST = 600                                # songs or stations one request takes (web.py's play)
STATE_EVERY = (1.0, 2.5)                       # seconds between looks at what's playing: something is, nothing is
AWAY_EVERY = 2.0                               # ...and at a media mode that isn't answering
SHOWN_EVERY = {"bot": 1.5, "system": 3.0}      # ...and at what the app on the screen shows, where that changes itself
TICK = 0.05                                    # seconds a key's waited for while an answer's on its way
NOTE_FOR = 3.5                                 # seconds something said stays on the bottom line
CODE_OLD = 300.0                               # this program's own file changed (an update), and media mode not
                                               # started again since: seconds till it starts again as it anyway
HOME_STEP = 1.0                                # the first screen: seconds between looks at this machine's numbers
GLANCE_EVERY = 30.0                            # ...and between asking media mode for its weather and prices
ART_FPS = 15                                   # ...its art: frames a second at most, and never more of the CPU than
ART_SHARE = 5                                  #    about a fifth of one core (a frame's time, this many times over)
HISTORY = 300                                  # ...looks kept for a graph (five minutes of them)
TWO_COLS, WIDE, THREE_COLS = 70, 90, 150       # ...cells across for two columns (with weather or prices to show),
                                               #    for two whatever there is, and for three
REAL_FS = {"ext2", "ext3", "ext4", "xfs", "btrfs", "vfat", "exfat", "ntfs", "ntfs3", "fuseblk", "f2fs", "zfs", "jfs"}
SKIP_MOUNTS = ("/snap", "/var/lib/docker", "/run", "/sys", "/proc", "/dev")   # ...disks that aren't yours to fill,
SKIP_IFACES = ("veth", "docker", "br-", "virbr", "vnet", "cni", "flannel", "kube")   # and networks that aren't real
MENU_W = 44                                    # cells across the menu's box...
MENU_EDGE = 10                                 # ...and of the screen left at each side of it, or it's right across
LEAST = (30, 12)                               # the smallest terminal it draws in (wide, tall)
BODY_MOST = 100                                # cells across that an app's list is drawn in, at most
BARS_FPS = 15                                  # Now playing's bars: frames a second (the looks media mode sends)
BARS_ROWS = (3, 12)                            # ...rows tall: no fewer (no bars, then), no more
BARS_OLD = 2.5                                 # ...seconds a look's good for with no word since (media mode says
                                               #    the same again every second: longer, and it's gone; they fall)
BARS_AGAIN = 2.0                               # ...and before media mode's asked for them again, once it's hung up
COUNT_FOR = 30.0                               # seconds a folder's count of the songs under it is good for
SAY_MOST = 400                                 # characters said to the Bot at once (web.py's)

APPS = [("now", "Now playing"), ("music", "Music"), ("radio", "Radio"), ("bot", "Bot"), ("system", "System"),
        ("settings", "Settings"), None, ("quit", "Quit")]   # the menu (None: a gap in it). The home screen isn't in
                                                            # it: the terminal UI never brings that up
# The marks it's drawn with: where you are, what's playing, a bar's two parts, the line beside a heading, what goes
# between a few things said on one line, the menu's box, Now playing's bars and the first screen's graphs (levels:
# a cell from empty to full, in eighths; cap: the peak over a bar), and the first screen's own (what comes in and
# goes out, a degree, nothing, a price up and down, from one to another, and the blocks a face is drawn in). FINE
# where the screen has them all; ASCII where it has nothing else; on the Pi's own console, each one its typeface
# has (marks_for).
FINE = {"ell": "…", "sel": "›", "play": "♪", "on": "━", "off": "─", "rule": "─", "sep": "  ·  ",
        "tl": "┌", "tr": "┐", "bl": "└", "br": "┘", "hz": "─", "vt": "│", "levels": " ▁▂▃▄▅▆▇█", "cap": "▔",
        "down": "↓ ", "up": "↑ ", "deg": "°", "dash": "—", "rise": "▲ ", "fall": "▼ ", "to": "–",
        "block": "█", "upper": "▀", "lower": "▄"}
ASCII = {"ell": "...", "sel": ">", "play": "*", "on": "#", "off": ".", "rule": "-", "sep": " | ",
         "tl": "+", "tr": "+", "bl": "+", "br": "+", "hz": "-", "vt": "|", "levels": " ..--==##", "cap": "-",
         "down": "rx ", "up": "tx ", "deg": "", "dash": "-", "rise": "+", "fall": "-", "to": "-",
         "block": "#", "upper": "#", "lower": "#"}
G = dict(FINE)                                 # the ones in use: main() says which (use_marks)
# ...and the marks in words from elsewhere (a song's name, what the Bot says), written with ones such a screen has
TYPESET = {"…": "...", "‘": "'", "’": "'", "‚": ",", "“": '"', "”": '"', "„": '"', "‐": "-", "‑": "-", "–": "-",
           "—": "-", "•": "*", "·": "-", "‹": "<", "›": ">", "←": "<-", "→": "->", "▶": ">", "♪": "*", "°": "",
           "\u00a0": " ", "\u202f": " "}


class Table(dict):
    """What str.translate goes by: the characters in it, and what's written for each. And on a screen that isn't in
    UTF-8 (encoding: what it's in), a ? for any other character it can't show."""
    encoding = ""

    def __missing__(self, k):
        if k < 128 or not self.encoding:
            raise LookupError(k)                       # (str.translate's word for: as it is)
        try:
            chr(k).encode(self.encoding)
            self[k] = k
        except (UnicodeError, LookupError):
            self[k] = "?"
        return self[k]


PLAIN = Table()                                # (none of it, on a screen that has them all: use_marks says)


NOT_YET = "Pietato hasn't started yet"         # said till media mode's up (the Pi's just started), not as a fault


class Away(Exception):
    """Media mode isn't answering, or said no: why, in words to show."""


CODE = os.path.abspath(__file__)                   # this program's own file


def code_mark(path=None):
    """What tells this program's file from another put in its place: an update's (setup.sh puts the new one where
    this one was). None: it isn't there to look at just now."""
    try:
        st = os.stat(path or CODE)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size, st.st_ino


# ---- text, by how wide it is on the screen ---------------------------------------------------------------------------
def plain(text):
    """text as this terminal can draw it (PLAIN): everywhere text is measured or cut, so it lines up as it's drawn.
    (Plain ASCII is drawn as it is on any of them, and most of what's drawn is that: it's told apart first, since
    the first screen draws itself again every second.)"""
    return text if text.isascii() or not (PLAIN or PLAIN.encoding) else text.translate(PLAIN)


@functools.lru_cache(maxsize=4096)
def wide(ch):
    """The cells a character takes: 2 (Chinese, Japanese and Korean ones, and the like), 0 (a mark on the one before
    it), else 1."""
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def width(text):
    text = plain(text)
    return len(text) if text.isascii() else sum(wide(ch) for ch in text)


def clean(text):
    """One line of it: a tab, a new line or anything else a terminal acts on, a space."""
    text = plain(str(text))
    if text.isascii() and text.isprintable():
        return text
    return "".join(" " if unicodedata.category(ch) in ("Cc", "Cs", "Zl", "Zp") else ch for ch in text)


def clip(text, w):
    """text in w cells at most: cut short, with dots, if it's wider."""
    if w <= 0:
        return ""
    text = plain(text)
    if width(text) <= w:
        return text
    dots = G["ell"] if w > len(G["ell"]) else ""
    out, n = [], 0
    for ch in text:
        k = wide(ch)
        if n + k > w - len(dots):
            break
        out.append(ch)
        n += k
    return "".join(out).rstrip() + dots


def wrap(text, w):
    """text as lines w cells wide at most, broken between words (a word wider than that: where it must be)."""
    lines = []
    for para in str(text).split("\n"):
        line = ""
        for word in clean(para).split():
            while width(word) > w:                     # (a word wider than a line: as much as fits, and on)
                room = w - width(line) - (1 if line else 0)
                if room < 4:
                    lines.append(line)
                    line, room = "", w
                cut, n = 0, 0
                while cut < len(word) and n + wide(word[cut]) <= room:
                    n += wide(word[cut])
                    cut += 1
                cut = max(cut, 1)
                lines.append((line + " " if line else "") + word[:cut])
                line, word = "", word[cut:]
            if not word:
                continue
            if line and width(line) + 1 + width(word) > w:
                lines.append(line)
                line = word
            else:
                line = (line + " " if line else "") + word
        lines.append(line)
    return lines


def clock(secs):
    secs = int(max(secs or 0, 0))
    h, m, s = secs // 3600, secs // 60 % 60, secs % 60
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def title_of(path):
    """A song's name, from its file's (util.py's)."""
    t = os.path.splitext(os.path.basename(path))[0]
    t = re.sub(r"[._]+", " ", t)
    return re.sub(r"\s+", " ", t).strip() or os.path.basename(path)


def natural(text):
    """Names in the order you'd read them: 2 before 10 (webui.py's). (Every other piece is a number: the ones cut out
    as numbers. A raised 2 or a ringed 1 isn't one, though Python calls it a digit.)"""
    return [int(t) if k % 2 else t.lower() for k, t in enumerate(re.split(r"(\d+)", text))]


def size_of(n):
    """A number of bytes, in a few characters: 412M, 3.7G."""
    n = float(n)
    for unit in ("B", "K", "M", "G", "T"):
        if abs(n) < 1024:
            return f"{n:.0f}{unit}" if unit == "B" or n >= 100 else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}P"


def lasted(secs):
    """A while, in a few characters: 2d 3h, 3h 4m, 5m."""
    secs = int(max(secs or 0, 0))
    d, h, m = secs // 86400, secs // 3600 % 24, secs // 60 % 60
    return f"{d}d {h}h" if d else f"{h}h {m}m" if h else f"{m}m"


# ---- drawn: pieces of a line, a heading with its line across, a bar ------------------------------------------------
def segs(c, y, x, w, parts):
    """Pieces of a line, one after another, in w cells from (x, y): [(words, style)]. How many cells they took."""
    col = 0
    for text, style in parts:
        if col >= w:
            break
        text = clip(clean(text), w - col)
        if text:
            c.put(y, x + col, text, style)
        col += width(text)
    return col


def rule(c, y, x, w, name, right=""):
    """A heading across w cells: its name, a line, and (dim, at the end of it) what's said beside it."""
    right = clip(clean(right or ""), max(0, w - width(name) - 4))
    line = w - width(name) - 1 - (width(right) + 1 if right else 0)
    parts = [(name, "title"), (" ", "plain"), (G["rule"] * max(0, line), "dim")]
    segs(c, y, x, w, parts + ([(" ", "plain"), (right, "dim")] if right else []))


def ends(left, style, right, w):
    """A line w cells wide with one thing at each end of it: a name, and (dim) what's beside it."""
    right = clip(clean(right or ""), max(0, w // 2))
    left = clip(clean(left), w - (width(right) + 2 if right else 0))
    return [(left, style), (" " * (w - width(left) - width(right)), "plain"), (right, "dim")]


def bar_parts(pct, w):
    """A bar w cells long, pct of it done: (the part done, the rest)."""
    w = max(0, w)
    n = int(round(max(0.0, min(100.0, pct)) / 100 * w))
    return G["on"] * n, G["off"] * (w - n)


def bar_line(label, lw, pct, w, suffix, hot=90.0):
    """A line of a panel: what it is, a bar of how much (red from hot on), and the number: its pieces."""
    on, off = bar_parts(pct, max(3, w - lw - 2 - width(suffix)))
    return [(f"{label:<{lw}} "[:lw + 1], "dim"), (on, "warn" if pct >= hot else "chart"), (off, "dim"),
            (" " + suffix, "plain")]


def spread(look, n):
    """A look at the sound (its bars, low notes first) as n bars: each the mean of the ones it takes in."""
    m = len(look)
    out = []
    for i in range(n):
        lo = int(i * m / n)
        part = look[lo:max(lo + 1, int(-(-(i + 1) * m // n)))]
        out.append(sum(part) / len(part))
    return out


# ---- media mode, asked -----------------------------------------------------------------------------------------------
class Pi:
    """Media mode's door on this machine (control.py): asked as the web page asks it, with its key."""

    def __init__(self, where=CONTROL, key_file=CONTROL_KEY, console=False):
        self.where, self.key_file, self.key = where, key_file, None
        self.console = console                         # this is on the Pi's own screen: media mode's told so with
                                                       # all it's asked (a controller's HOME is this one's, then)

    def read_key(self):
        try:
            with open(self.key_file) as f:
                self.key = f.read().strip()
        except OSError:
            self.key = ""
        return self.key

    def once(self, method, path, body, timeout):
        conn = http.client.HTTPConnection(*self.where, timeout=timeout)
        try:
            data = None if body is None else json.dumps(body).encode()
            headers = {"X-Pitato-Key": self.read_key() if self.key is None else self.key}
            if self.console:
                headers["X-Pitato-Terminal"] = "console"
            if data is not None:
                headers["Content-Type"] = "application/json"
            conn.request(method, path, body=data, headers=headers)
            r = conn.getresponse()
            return r.status, r.read()
        except (OSError, http.client.HTTPException):   # (its key's made as it starts: none yet, it hasn't)
            raise Away("Pietato isn't answering" if os.path.exists(self.key_file) else NOT_YET) from None
        finally:
            conn.close()

    def ask(self, method, path, body=None, timeout=20):
        """Its answer (a dict). Away, with why, if it isn't answering or says no. (Its key's new each time Pietato
        starts: read again if the one in hand is turned down.)"""
        status, raw = self.once(method, path, body, timeout)
        if status == 401:
            self.read_key()
            status, raw = self.once(method, path, body, timeout)
            if status == 401:
                raise Away("Pietato's key isn't yours to read. Run this as the one Pietato's set up for")
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise Away("Pietato said something else")
        if status != 200 or data.get("error"):
            raise Away(str(data.get("error") or "Pietato said no"))
        return data

    def get(self, path, **args):
        args = {k: v for k, v in args.items() if v is not None}
        return self.ask("GET", path + ("?" + urllib.parse.urlencode(args) if args else ""))

    def post(self, what, **body):
        return self.ask("POST", "/" + what, body)


class Bars:
    """Now playing's bars. The sound as media mode hears it (its door's /bars: a line a look, for as long as it's
    listened to) is read on a thread of its own, the last look kept. And the bars as they're drawn, a frame at a time
    (step): each up to what's heard at once, most of the way, and falling back smoothly; a peak on each that hangs
    a moment, then drops (as on Winamp)."""

    def __init__(self, pi, clock=time.monotonic):
        self.pi, self.clock = pi, clock
        self.look, self.look_at = None, -1e9           # the last look (each bar 0 to 1), and when it came
        self.wanted, self.turn = False, 0              # listened to now; which thread's turn it is to (the last's)
        self.conn, self.lock = None, threading.Lock()  # what's listened on, while something is
        self.none = False                              # media mode has none (one from before it had): not asked again
        self.said = False                              # ...which it's just said (the screen's laid out again)
        self.h, self.peak, self.peak_at, self.at = [], [], [], 0.0   # as drawn: how high, the peaks, when each was
                                                                     # set; and when they were last stepped

    def want(self, on):
        """Listened to from here on (media mode's asked, and its looks read as they come), or not any more (hung up
        on: media mode lets go of its ear)."""
        on = bool(on) and not self.none
        if on == self.wanted:
            return
        self.wanted, self.turn = on, self.turn + 1
        if on:
            threading.Thread(target=self.listen, args=(self.turn,), daemon=True, name="pietato-bars").start()
        else:
            self.hang_up()

    def hang_up(self):
        with self.lock:
            conn, self.conn = self.conn, None
        if conn is not None:
            try:
                if conn.sock is not None:              # (its thread, reading: woken)
                    conn.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()
        self.look = None

    def listen(self, turn):
        """(Its thread.) Media mode's looks, read till this isn't wanted any more; asked again in a while if it hangs
        up itself (it's stopped, or restarting)."""
        while self.turn == turn and not self.none:
            try:
                self.hear(turn)
            except (OSError, http.client.HTTPException, ValueError, TypeError, AttributeError):
                pass
            self.look = None
            end = time.monotonic() + BARS_AGAIN
            while self.turn == turn and not self.none and time.monotonic() < end:
                time.sleep(0.1)

    def hear(self, turn):
        conn = http.client.HTTPConnection(*self.pi.where, timeout=5)
        with self.lock:
            if self.turn != turn:
                return
            self.conn = conn
        r = None
        try:
            conn.request("GET", "/bars", headers={"X-Pitato-Key": self.pi.key or self.pi.read_key()})
            r = conn.getresponse()
            if r.status == 401:                        # (its key's new each time Pietato starts: read again)
                self.pi.read_key()
            elif r.status == 404:
                self.none = self.said = True
            while r.status == 200 and self.turn == turn:
                line = r.readline()
                if not line:
                    break
                got = json.loads(line).get("bars")
                self.look = tuple(max(0.0, min(1.0, v / 99.0)) for v in got) if got else None
                self.look_at = self.clock()
        finally:
            with self.lock:
                if self.conn is conn:
                    self.conn = None
            if r is not None:
                r.close()
            conn.close()

    def rest(self):
        """They're off the screen: flat, when they're next drawn (not where they were, falling)."""
        if self.h:
            self.h, self.peak, self.peak_at = [], [], []

    def moving(self, now):
        """There's a frame to draw: something's heard, or the bars haven't all come down yet."""
        return (self.look is not None and now - self.look_at <= BARS_OLD and any(self.look)) \
            or any(v > 0.004 for v in self.h) or any(v > 0.004 for v in self.peak)

    def step(self, n, now, playing=True):
        """The bars a frame on, n of them: (how high each is, its peak), 0 to 1. Whatever the time since the last
        one: they move as fast at a few frames a second as at a good many."""
        look = self.look if playing and now - self.look_at <= BARS_OLD else None
        raw = spread(look, n) if look else [0.0] * n
        target = [(raw[max(0, i - 1)] + 2 * raw[i] + raw[min(n - 1, i + 1)]) / 4 for i in range(n)]   # (less jitter)
        if len(self.h) != n:
            self.h, self.peak, self.peak_at, self.at = [0.0] * n, [0.0] * n, [now] * n, now
        frames = max(0.0, min(5.0, (now - self.at) * 25))
        self.at = now
        rise, fall = 1 - 0.45 ** frames, 0.88 ** frames
        h, peak, peak_at = self.h, self.peak, self.peak_at
        for i in range(n):
            h[i] = h[i] + (target[i] - h[i]) * rise if target[i] > h[i] else max(target[i], h[i] * fall)
            if h[i] >= peak[i]:
                peak[i], peak_at[i] = h[i], now
            elif now - peak_at[i] > 0.4:               # (held, then it drops)
                peak[i] = max(h[i], peak[i] - 0.025 * frames)
        return h, peak


class Jobs:
    """What's asked of media mode, off the screen's own thread: a slow answer never holds a key up. What's playing and
    its buttons have a worker of their own (quick), so a slow lookup (Radio Browser not answering, a big folder being
    counted) never holds those up either."""

    def __init__(self, workers=2):
        self.todo, self.quick, self.done = queue.Queue(), queue.Queue(), queue.Queue()
        self.asked, self.lock = set(), threading.Lock()
        for lane in [self.todo] * workers + [self.quick]:
            threading.Thread(target=self.work, args=(lane,), daemon=True, name="pietato-ask").start()

    def run(self, name, ask, then, quick=False):
        """ask() on a worker; then(answer, why not) on the screen's thread, when take() finds it there. One of a
        name at a time: False while the last one's still out."""
        with self.lock:
            if name in self.asked:
                return False
            self.asked.add(name)
        (self.quick if quick else self.todo).put((name, ask, then))
        return True

    def work(self, lane):
        while True:
            name, ask, then = lane.get()
            try:
                got, why = ask(), None
            except Away as ex:
                got, why = None, str(ex)
            except Exception as ex:                    # (never a worker's end)
                got, why = None, f"{type(ex).__name__}: {ex}"
            self.done.put((name, then, got, why))

    def take(self):
        """The answers that have come, each given to what asked for it. True if there were any."""
        some = False
        while True:
            try:
                name, then, got, why = self.done.get_nowait()
            except queue.Empty:
                return some
            with self.lock:
                self.asked.discard(name)
            then(got, why)
            some = True

    def out(self):
        """Something's still being asked, or its answer's not been taken."""
        with self.lock:
            return bool(self.asked)


# ---- the screen: curses' (Canvas), or a sheet of characters to look at (Grid: the tests') ----------------------------
class Grid:
    """A screen that's only kept: what's written where, and how (the tests read it)."""

    def __init__(self, cols=80, rows=24):
        self.cols, self.rows = cols, rows
        self.clear()

    def size(self):
        return self.cols, self.rows

    def clear(self):
        self.cells = [[" "] * self.cols for _ in range(self.rows)]
        self.styles = [["plain"] * self.cols for _ in range(self.rows)]

    def put(self, y, x, text, style="plain", w=None):
        """text at (x, y), in w cells if that's said (cut short, or padded: a bar of its style)."""
        if not 0 <= y < self.rows or not 0 <= x < self.cols:
            return
        room = self.cols - x if w is None else max(0, min(w, self.cols - x))
        text = clip(clean(text), room)
        if w is not None:
            text += " " * (room - width(text))
        for ch in text:
            k = wide(ch)
            if k == 0:
                if x > 0:
                    self.cells[y][x - 1] += ch
                continue
            if x + k > self.cols:
                break
            self.cells[y][x], self.styles[y][x] = ch, style
            if k == 2:
                self.cells[y][x + 1], self.styles[y][x + 1] = "", style
            x += k

    def raw(self, y, x, text, style="plain"):
        """text at (x, y) as it is, a cell a character (the art's own letters): nothing looked at, cut at the edge."""
        if 0 <= y < self.rows and 0 <= x < self.cols:
            text = text[:self.cols - x]
            self.cells[y][x:x + len(text)] = list(text)
            self.styles[y][x:x + len(text)] = [style] * len(text)

    def show(self):
        pass

    def line(self, y):
        return "".join(self.cells[y]).rstrip()

    def text(self):
        return "\n".join(self.line(y) for y in range(self.rows))

    def find(self, text):
        """Where text is: (x, y), or None."""
        for y in range(self.rows):
            row = "".join(self.cells[y])
            if text in row:
                return width(row[:row.index(text)]), y
        return None

    def style(self, text):
        """The style text is written in (its first character's), or None if it isn't there."""
        at = self.find(text)
        return self.styles[at[1]][at[0]] if at else None


def hue_of(rgb):
    """(its hue, 0 to 360; how strong, 0 to 1): which of a terminal's few colours an accent is nearest."""
    r, g, b = (v / 255 for v in rgb)
    hi, lo = max(r, g, b), min(r, g, b)
    if hi == lo:
        return 0.0, 0.0
    d = hi - lo
    h = ((g - b) / d % 6) if hi == r else ((b - r) / d + 2) if hi == g else ((r - g) / d + 4)
    return h * 60, d / hi


def colour_256(rgb):
    """The nearest of an xterm's 256 colours (its 6 by 6 by 6 cube, and its greys)."""
    steps = (0, 95, 135, 175, 215, 255)
    near = [min(range(6), key=lambda i: abs(steps[i] - v)) for v in rgb]
    cube = 16 + 36 * near[0] + 6 * near[1] + near[2]
    grey = min(range(24), key=lambda i: sum(abs(8 + 10 * i - v) for v in rgb))
    off_cube = sum(abs(steps[near[k]] - rgb[k]) for k in range(3))
    off_grey = sum(abs(8 + 10 * grey - v) for v in rgb)
    return 232 + grey if off_grey < off_cube else cube


def colour_8(rgb):
    """The nearest of a console's eight: red 1, green 2, yellow 3, blue 4, magenta 5, cyan 6, white 7."""
    hue, strong = hue_of(rgb)
    if strong < 0.2:
        return 7
    return min(((0, 1), (60, 3), (120, 2), (180, 6), (240, 4), (300, 5), (360, 1)), key=lambda p: abs(p[0] - hue))[1]


class Canvas:
    """The terminal, through curses: the same few things asked of it as of a Grid."""

    def __init__(self, scr, curses, park=False):
        self.scr, self.curses = scr, curses
        self.park = park                               # its cursor can't be put out of sight: kept in a corner
        self.attrs = {}
        self.colours = 0
        try:
            curses.start_color()
            curses.use_default_colors()
            self.colours = curses.COLORS
        except curses.error:
            pass
        self.accent((96, 170, 228))

    def accent(self, rgb):
        """The styles, with this accent (Settings > Accent color's: its own colour where the terminal has 256, the
        nearest of its eight where it hasn't): the name at the top and the marks are in it, and so is what's behind
        the letter a typed line's on (letters that show on it); headings white and bold, labels and what the keys do
        grey, warnings red."""
        cu, n = self.curses, self.colours
        A = {"plain": cu.A_NORMAL, "bold": cu.A_BOLD, "dim": cu.A_DIM, "title": cu.A_BOLD, "accent": cu.A_BOLD,
             "mark": cu.A_BOLD, "warn": cu.A_BOLD, "sel": cu.A_REVERSE, "chart": cu.A_NORMAL, "up": cu.A_NORMAL,
             "down": cu.A_BOLD}                        # (chart: the first screen's bars, graphs and art, white; up
        try:                                           #  and down: a price's way, green and red)
            if n >= 256:
                acc = colour_256(rgb)
                dark = sum(rgb) > 300                  # (a light accent: dark letters on it; a dark one: light)
                for k, (fg, bg) in {1: (acc, -1), 2: (16 if dark else 231, acc), 3: (167, -1), 4: (244, -1),
                                    5: (255, -1), 6: (78, -1)}.items():
                    cu.init_pair(k, fg, bg)
                A.update(accent=cu.color_pair(1) | cu.A_BOLD, mark=cu.color_pair(1), sel=cu.color_pair(2),
                         warn=cu.color_pair(3), dim=cu.color_pair(4), title=cu.color_pair(5) | cu.A_BOLD,
                         chart=cu.color_pair(5), up=cu.color_pair(6), down=cu.color_pair(3))
            elif n >= 8:
                acc = colour_8(rgb)
                cu.init_pair(1, acc, -1)
                cu.init_pair(2, cu.COLOR_BLACK, acc)
                cu.init_pair(3, cu.COLOR_RED, -1)
                cu.init_pair(4, cu.COLOR_WHITE, -1)
                cu.init_pair(5, cu.COLOR_GREEN, -1)
                A.update(accent=cu.color_pair(1) | cu.A_BOLD, mark=cu.color_pair(1) | cu.A_BOLD,
                         sel=cu.color_pair(2), warn=cu.color_pair(3) | cu.A_BOLD, chart=cu.color_pair(4),
                         title=cu.color_pair(4) | cu.A_BOLD, up=cu.color_pair(5), down=cu.color_pair(3))
        except cu.error:
            pass
        self.attrs = A

    def size(self):
        rows, cols = self.scr.getmaxyx()
        return cols, rows

    def clear(self):
        self.scr.erase()

    def put(self, y, x, text, style="plain", w=None):
        cols, rows = self.size()
        if not 0 <= y < rows or not 0 <= x < cols:
            return
        room = cols - x if w is None else max(0, min(w, cols - x))
        text = clip(clean(text), room)
        if w is not None:
            text += " " * (room - width(text))
        try:
            self.scr.addstr(y, x, text, self.attrs.get(style, 0))
        except self.curses.error:                      # (the last cell of the last line: written, and it says so)
            pass

    def raw(self, y, x, text, style="plain"):
        cols, rows = self.size()
        if 0 <= y < rows and 0 <= x < cols:
            try:
                self.scr.addstr(y, x, text[:cols - x], self.attrs.get(style, 0))
            except (self.curses.error, UnicodeError, ValueError):
                pass

    def show(self):
        if self.park:
            cols, rows = self.size()
            try:
                self.scr.move(rows - 1, cols - 1)
            except self.curses.error:
                pass
        self.scr.refresh()


# ---- what a key is ---------------------------------------------------------------------------------------------------
def key_names(curses):
    return {curses.KEY_UP: "up", curses.KEY_DOWN: "down", curses.KEY_LEFT: "left", curses.KEY_RIGHT: "right",
            curses.KEY_ENTER: "enter", curses.KEY_BACKSPACE: "back", curses.KEY_PPAGE: "pgup",
            curses.KEY_NPAGE: "pgdn", curses.KEY_HOME: "home", curses.KEY_END: "end", curses.KEY_RESIZE: "resize",
            curses.KEY_DC: "del", curses.KEY_BTAB: "tab", curses.KEY_F1: "f1"}


TYPED = {"\n": "enter", "\r": "enter", "\x7f": "back", "\b": "back", "\x1b": "esc", "\t": "tab", "\x03": "quit"}


def key_of(got, names):
    """What curses read, as a key's name ("up", "enter", "back"...) or the character typed; None: nothing to do."""
    if isinstance(got, int):
        return names.get(got)
    if got in TYPED:
        return TYPED[got]
    return got if got and unicodedata.category(got[0]) not in ("Cc", "Cs") else None


# ---- a line being typed ----------------------------------------------------------------------------------------------
class Line:
    """What's typed on a line: its text, and where in it the cursor is."""

    def __init__(self, text="", most=200, hidden=False):
        self.text, self.at, self.most, self.hidden = text, len(text), most, hidden

    def key(self, k):
        """A key typed into it: True if it took it."""
        if k == "back":
            if self.at:
                self.text = self.text[:self.at - 1] + self.text[self.at:]
                self.at -= 1
        elif k == "del":
            self.text = self.text[:self.at] + self.text[self.at + 1:]
        elif k == "left":
            self.at = max(0, self.at - 1)
        elif k == "right":
            self.at = min(len(self.text), self.at + 1)
        elif k == "home":
            self.at = 0
        elif k == "end":
            self.at = len(self.text)
        elif len(k) == 1:
            if len(self.text) < self.most:
                self.text = self.text[:self.at] + k + self.text[self.at:]
                self.at += 1
        else:
            return False
        return True

    def draw(self, c, y, x, w, lead="> "):
        """It, in w cells from (x, y), after lead: the part round the place the next letter goes, if it's longer.
        That place is drawn (a line under where it'll go, or the letter it's on, lit): no cursor of the terminal's
        own, blinking."""
        c.put(y, x, lead, "mark")
        x, w = x + width(lead), w - width(lead)
        shown = "*" * len(self.text) if self.hidden else self.text
        start = 0
        while width(shown[start:self.at]) > w - 1:      # (that place in sight, a cell to spare for it)
            start += 1
        c.put(y, x, shown[start:], "bold", w)
        on = shown[self.at:self.at + 1]
        c.put(y, x + width(shown[start:self.at]), on or "_", "sel" if on else "mark")


# ---- the apps: what each shows, and what its keys do -----------------------------------------------------------------
class Row:
    """A line of a list. kind: "item" (picked with Enter), "fact" (a name and what it is, not picked), "head" (a
    heading over some), "note" (words, dim), or "gap". faint: an item that's dim till you're on it (a folder, among
    songs)."""

    def __init__(self, text="", right="", kind="item", data=None, warn=False, note="", faint=False):
        self.text, self.right, self.kind, self.data, self.warn, self.note = text, right, kind, data, warn, note
        self.faint = faint

    def picks(self):
        return self.kind == "item"


class Level:
    """One list, and where you are in it: an app's levels go down from its first (a folder's, a section's)."""

    def __init__(self, title, rows=(), data=None, status=""):
        self.title, self.rows, self.data, self.status = title, list(rows), data, status
        self.sel, self.top, self.query = 0, 0, None
        self.up = 0                                    # rows it's scrolled back up, past the first that can be picked
        self.first()

    def first(self):
        self.sel = next((i for i, r in enumerate(self.shown()) if r.picks()), 0)
        self.up = 0

    def shown(self):
        """Its rows: those with what's looked for in them, if something is."""
        if not self.query:
            return self.rows
        q = self.query.lower()
        return [r for r in self.rows if r.picks() and q in r.text.lower()]

    def row(self):
        rows = self.shown()
        return rows[self.sel] if 0 <= self.sel < len(rows) and rows[self.sel].picks() else None

    def move(self, by):
        """The next row that can be picked, by rows that way (or as far as there are)."""
        rows = self.shown()
        picks = [i for i, r in enumerate(rows) if r.picks()]
        if not picks:
            return
        here = min(range(len(picks)), key=lambda k: abs(picks[k] - self.sel))
        self.sel = picks[max(0, min(len(picks) - 1, here + by))]

    def keep(self, rows, same=lambda r: r.text):
        """New rows, you on the row you were on (by its words), or as near as there is."""
        was = self.row()
        self.rows = list(rows)
        shown = self.shown()
        k = next((i for i, r in enumerate(shown) if was and r.picks() and same(r) == same(was)), None)
        if k is not None:
            self.sel = k
        else:
            self.sel = min(self.sel, max(len(shown) - 1, 0))
            self.move(0)


class Screen:
    """An app: its levels (lists, one inside another), drawn under its heading."""
    name = ""
    every = 0.0                                        # seconds between looks at what it shows, while it's shown
    values = False                                     # what's at the right of its rows is what each is set to
    typed = ("keep", "leave it")                       # what Enter and Esc do with a line typed in it, in a word

    def __init__(self, app):
        self.app = app
        self.levels = [Level(self.name)]
        self.typing = None                             # a Line being typed (a search, an answer), or None
        self.typing_for = None                         # ...and what's done with it: (what it's for, then(text))
        self.looked = -1e9

    # -- for an app to say --
    def shown(self):
        """It's come onto the screen."""
        self.look()

    def look(self):
        """What it shows, asked for again."""

    def open(self, row):
        """A row picked (Enter)."""

    def keys(self, k):
        """A key of its own: True if it took it."""
        return False

    def hints(self):
        return [("enter", "open"), ("esc", "back")]

    def heading(self):
        """What's said at the right of its name, at the top: where in it you are."""
        return f" {G['sel']} ".join(v.title for v in self.levels[1:] if v.title)

    def takes(self, k):
        """A key that's its own here, whatever it does everywhere else (+ and - on a number's line)."""
        return False

    def plays(self, row, src):
        """A row's the one that's playing (src: what is): marked."""
        return False

    # -- its levels --
    @property
    def level(self):
        return self.levels[-1]

    def push(self, level):
        self.levels.append(level)
        self.app.dirty = True
        return level

    def back(self):
        """Up a level: False at its first (out of the app, then)."""
        if self.typing is not None:
            if self.typing_for[0] == "find":           # (a search given up: all of the list again)
                self.level.query = None
                self.level.first()
            self.typing = self.typing_for = None
        elif self.level.query is not None:
            self.level.query = None
            self.level.first()
        elif len(self.levels) > 1:
            self.levels.pop()
        else:
            return False
        self.app.dirty = True
        return True

    def ask_line(self, what, then, text="", most=200, hidden=False):
        """A line typed at the foot of it: then(text) at Enter."""
        self.typing, self.typing_for = Line(text, most, hidden), (what, then)
        self.app.dirty = True

    def key(self, k):
        """A key, while it has the screen: True if it took it (False: back out of it, to the dashboard)."""
        lv = self.level
        if self.typing is not None:
            what, then = self.typing_for
            find = what == "find"                      # (looked for in the list, which follows it as it's typed: the
            if k == "enter":                           #  arrows still move in it, and Enter picks what they're on)
                text, self.typing, self.typing_for = self.typing.text, None, None
                if not find:
                    then(text)
                elif lv.row() is not None:
                    self.open(lv.row())
            elif k in ("esc", "quit") or (k == "back" and not self.typing.text):
                self.back()
            elif find and k in ("up", "down", "pgup", "pgdn"):
                lv.move({"up": -1, "down": 1, "pgup": -8, "pgdn": 8}[k])
            elif self.typing.key(k) and find:
                lv.query = self.typing.text
                lv.first()
            self.app.dirty = True
            return True
        if self.keys(k):
            self.app.dirty = True
            return True
        page = max(1, self.app.body_h - 3)
        if k in ("up", "down", "pgup", "pgdn", "home", "end"):
            by = {"up": -1, "down": 1, "pgup": -page, "pgdn": page, "home": -10 ** 9, "end": 10 ** 9}[k]
            if by > 0 and lv.up:                       # (scrolled back up: down again first, then on down the rows)
                lv.up, by = max(0, lv.up - by), max(0, by - lv.up)
            if by:
                was = lv.sel
                lv.move(by)
                lv.up = lv.up - by if by < 0 and lv.sel == was else 0   # (up, on the first that can be picked: what's
                                                                        #  over it comes into sight, a short screen)
        elif k in ("enter", "right"):
            row = lv.row()
            if row is not None:
                self.open(row)
        elif k == "/" and any(r.picks() for r in lv.rows):
            lv.query = ""
            self.ask_line("find", lambda text: None)
        elif k in ("left", "back", "esc"):
            return self.back()
        else:
            return False
        self.app.dirty = True
        return True

    # -- drawn --
    def draw(self, c, x, y, w, h):
        """Its list, in w by h cells from (x, y): a mark on the row you're on, its words bold; another on the one
        that's playing; what's beside a row (how many, how long, what it's set to) at the right."""
        lv = self.level
        rows = lv.shown()
        foot = 1 if (self.typing is not None or lv.query is not None) else 0
        row = lv.row()
        note = wrap(row.note, w - 4)[:3] if row is not None and row.note and self.typing is None else []
        room = h - foot - (len(note) + 1 if note else 0)
        if room < 1:
            note, room = [], max(1, h - foot)
        if lv.sel < lv.top:
            lv.top = lv.sel
        if lv.sel >= lv.top + room:
            lv.top = lv.sel - room + 1
        lv.top = max(0, min(lv.top, max(0, len(rows) - room)))
        if lv.top and lv.sel < room and not any(r.picks() for r in rows[:lv.top]):
            lv.top = 0                                 # (a heading over the first of them: in sight with it, if
        lv.up = max(0, min(lv.up, lv.top))             #  they both fit)
        top = lv.top - lv.up
        if not rows:
            words = lv.status + G["ell"] if lv.status else "nothing with that in it" if lv.query else self.empty()
            for k, line in enumerate(wrap(words, w - 4)[:room]):
                c.put(y + k, x + 4, line, "dim")
        src = (self.app.playing() or {}).get("src")
        named = max([width(r.text) for r in rows if r.kind == "fact"] or [0])
        for k, r in enumerate(rows[top:top + room]):
            at, here = y + k, top + k == lv.sel and r.picks()
            if r.kind == "gap":
                continue
            if r.kind in ("head", "note"):
                c.put(at, x + (2 if r.kind == "head" else 4), clip(r.text, w - 4),
                      "title" if r.kind == "head" else "warn" if r.warn else "dim")
                continue
            if r.kind == "fact":                       # (a name, and what it is)
                c.put(at, x + 4, clip(r.text, w - 6), "dim")
                c.put(at, x + 6 + named, clip(r.right, max(0, w - 8 - named)), "warn" if r.warn else "plain")
                continue
            mark = G["sel"] if here else G["play"] if src and self.plays(r, src) else ""
            c.put(at, x + 2, mark, "mark")
            right = clip(r.right, max(0, w - 8 - min(width(r.text), (w - 8) // 2)))   # (the room its name leaves,
            c.put(at, x + 4, clip(r.text, w - 6 - (width(right) + 2 if right else 0)),   # half the line at least)
                  "bold" if here else "warn" if r.warn else "dim" if r.faint else "plain")
            c.put(at, x + w - 2 - width(right), right, ("bold" if here else "plain") if self.values else "dim")
        for k, line in enumerate(note):
            c.put(y + h - foot - len(note) + k, x + 4, line, "dim")
        if self.typing is not None:
            what = self.typing_for[0]
            if what == "find":
                count = f"{len(rows)} of {sum(r.picks() for r in lv.rows)}"
                c.put(y + h - 1, x + w - 2 - width(count), count, "dim")
            self.typing.draw(c, y + h - 1, x + 2, w - 6 - (width(count) if what == "find" else 0),
                             "/ " if what == "find" else what + ": ")
        elif lv.query is not None:
            c.put(y + h - 1, x + 2, "/ " + lv.query, "dim")

    def empty(self):
        """What it says where there's nothing to list."""
        return "nothing here"


class NowScreen(Screen):
    """Now playing: what's on, the sound as bars (where there's room for them, and till v hides them), how far in it
    is, and its buttons (Pietato's own: A pauses, the d-pad's sides go back and on ten seconds, or to the station
    before and the next, L and R the song before and the next, up and down the volume)."""
    name = "Now playing"

    def __init__(self, app):
        super().__init__(app)
        self.box = None                                # where its bars are drawn (top, rows, x, w); None: nowhere

    def hints(self):
        p = self.app.playing()
        if not p:
            return [("esc", "back")]
        bars = [] if self.app.bars.none else [("v", "bars")]
        keys = [("enter", "play" if p["paused"] else "pause"), ("esc", "back")]
        keys += [("left/right", "station")] if p["kind"] == "radio" else [("left/right", "seek"), ("pgup/pgdn", "song")]
        return keys + [("up/down", "volume")] + bars + [("s", "stop")]

    def heading(self):
        p = self.app.playing()
        return {"radio": "radio", "audio": "music"}.get(p["kind"], "on the screen") if p else ""

    def keys(self, k):
        app, p = self.app, self.app.playing()
        if k in ("up", "down"):
            app.player("louder" if k == "up" else "quieter")
        elif k == "v" and not app.bars.none:
            app.bars_set(not app.bars_on)
        elif not p:
            return False
        elif k in ("enter", " "):
            app.player("pause")
        elif k in ("left", "right"):
            radio = p["kind"] == "radio"
            app.player(("prev" if radio else "back") if k == "left" else ("next" if radio else "forward"))
        elif k in ("pgup", "pgdn"):
            app.player("prev" if k == "pgup" else "next")
        elif k == "s":
            app.player("stop")
        else:
            return False
        return True

    def key(self, k):
        if self.keys(k):
            self.app.dirty = True
            return True
        return False                                   # (anything else: out of it, if that's what the key does)

    def draw(self, c, x, y, w, h):
        """What's playing at the top; under it the bars, as tall as there's room for; under them how far in it is,
        and whether it's playing. No bars (hidden, no room, nothing playing): the rest closed up."""
        app = self.app
        head, foot = app.now_head(w - 4, full=True), app.now_foot(w - 4)
        rows = min(BARS_ROWS[1], h - len(head) - len(foot) - 2)
        self.box = None
        if foot and app.bars_on and not app.bars.none and rows >= BARS_ROWS[0]:
            self.box = (y + len(head) + 1, rows, x + 2, w - 4)
            lines = head + [[]] * (rows + 2) + foot
        else:
            lines = head + ([[]] + foot if foot else [])
        for k, line in enumerate(lines[:h]):
            segs(c, y + k, x + 2, w - 4, line)
        self.draw_bars(c)

    def draw_bars(self, c):
        """Its bars a frame on, in their box: two cells wide each, a cell between; the top cell of each as full as it
        is (in eighths), and its peak over it."""
        if self.box is None:
            return
        app = self.app
        top, rows, x, w = self.box
        p = app.playing()
        now = app.clock()
        h, peak = app.bars.step(max(4, (w + 1) // 3), now, bool(p and not p.get("paused")))
        levels, cap = G["levels"], G["cap"]
        for i in range(rows):
            under = rows - 1 - i                       # (rows of bar under this one)
            cells = []
            for k, v in enumerate(h):
                f = v * rows - under
                ch = levels[8] if f >= 1 else levels[int(round(f * 8))] if f > 0 else " "
                if ch == " " and peak[k] > 0.02 and int(peak[k] * rows) == under:
                    ch = cap
                cells.append(ch * 2)
            c.put(top + i, x, " ".join(cells), "mark", w)
        app.bars_next = now + 1.0 / BARS_FPS


class MusicScreen(Screen):
    """Music: your ~/Music, by folder. A song picked plays its folder from there; Shuffle all, everything in it and
    under it, in any order; All songs, every one of them in one list."""
    name = "Music"

    def __init__(self, app):
        super().__init__(app)
        self.level.data = ""                           # (the folder each level shows, under ~/Music: "" is it)
        self.level.status = "looking"
        self.counts = {}                               # how many songs are under a folder: {folder: (when, how many)}

    def empty(self):
        return "No music yet. Copy some into ~/Music (the web page's Files does it too)."

    def hints(self):
        row = self.level.row()
        play = row is not None and row.data[0] in ("song", "shuffle")
        return [("enter", "play" if play else "open"), ("esc", "back"), ("/", "find")]

    def heading(self):
        """The folder it's in, as you'd type it."""
        rel = self.level.data
        path = os.path.join("~/Music", rel if isinstance(rel, str) else rel[1]).rstrip("/")
        return path if isinstance(rel, str) else path + G["sep"] + "all songs"

    def plays(self, row, src):
        return row.data[0] == "song" and row.data[1] == src

    def root(self):
        return os.path.join(self.app.home, "Music")

    def look(self, rel=None):
        """The folder it's in, listed again (rel: another of them; "" is ~/Music itself, asked for as this starts)."""
        self.looked = self.app.clock()
        rel = self.level.data if rel is None else rel
        if not isinstance(rel, str):                   # (All songs: looked for once, as it's opened)
            return
        self.app.jobs.run("music:" + rel, lambda: self.listed(rel), lambda got, why: self.show_folder(rel, got, why))

    def listed(self, rel):
        """A folder of ~/Music: (its folders [(name, how many things)], its songs [(path, seconds long or None)], how
        many songs there are under it)."""
        full = os.path.join(self.root(), rel)
        folders, songs = [], []
        try:
            with os.scandir(full) as it:
                for e in it:
                    if e.name.startswith("."):
                        continue
                    try:
                        if e.is_dir():
                            with os.scandir(e.path) as sub:
                                folders.append((e.name, sum(1 for x in sub if not x.name.startswith("."))))
                        elif os.path.splitext(e.name)[1].lower() in AUDIO_EXTS:
                            songs.append(e.path)
                    except OSError:
                        continue
        except OSError:
            raise Away("" if not rel else "That folder's gone") from None
        folders.sort(key=lambda f: natural(f[0]))
        songs.sort(key=lambda p: natural(os.path.basename(p)))
        long = self.lengths()
        songs = [(p, self.length(long, p)) for p in songs]
        when, count = self.counts.get(rel, (-1e9, 0))
        if time.monotonic() - when > COUNT_FOR:        # (every song under it: counted now and then, not each look)
            count = len(self.under(rel))
            self.counts[rel] = (time.monotonic(), count)
        return folders, songs, count

    def lengths(self):
        """How long your songs are, where media mode's found out: {its file: [as it was when measured, seconds]},
        from where it keeps that (its settings file)."""
        try:
            with open(self.app.state_file) as f:
                dur = json.load(f).get("dur")
        except (OSError, ValueError, AttributeError):
            return {}
        return dur if isinstance(dur, dict) else {}

    @staticmethod
    def length(long, path):
        """A song's length in seconds, or None: not known, or of the file as it was before it changed."""
        e = long.get(path)
        try:
            ok = isinstance(e, list) and len(e) == 2 and e[0] == os.path.getmtime(path) and e[1] > 0
        except (OSError, TypeError):
            ok = False
        return e[1] if ok else None

    def under(self, rel):
        """Every song in a folder of ~/Music and the folders in it, by name."""
        found = []
        for root, dirs, names in os.walk(os.path.join(self.root(), rel)):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            found += [os.path.join(root, n) for n in names
                      if not n.startswith(".") and os.path.splitext(n)[1].lower() in AUDIO_EXTS]
        return sorted(found, key=lambda p: os.path.basename(p).lower())

    def show_folder(self, rel, got, why):
        """A folder's answer, onto every list of it that's open: one opened again while it was still being counted
        isn't asked for twice, and isn't left waiting either."""
        for lv in self.levels:
            if lv.data == rel:
                self.fill(lv, got, why)

    def fill(self, lv, got, why):
        lv.status = ""
        if got is None:
            lv.keep([Row(why, kind="note")] if why else [])
            return
        folders, songs, count = got
        rows = []
        if count:
            rows.append(Row("Shuffle all", f"{count} song{'s' if count != 1 else ''}", data=("shuffle", lv.data)))
            if folders:
                rows.append(Row("All songs", data=("all", lv.data)))
            rows.append(Row(kind="gap"))
        rows += [Row(name + "/", str(n) if n else "empty", data=("folder", os.path.join(lv.data, name)), faint=True)
                 for name, n in folders]
        rows += [Row(title_of(p), clock(secs) if secs else "", data=("song", p)) for p, secs in songs]
        lv.keep(rows)

    def open(self, row):
        what, which = row.data
        if what == "folder":
            self.push(Level(os.path.basename(which), data=which, status="looking"))
            self.look()
        elif what == "all":
            self.push(Level("All songs", data=("all", which), status="looking"))
            self.app.jobs.run("music:all:" + which, lambda: self.under(which),
                              lambda got, why: self.show_all(which, got))
        elif what == "shuffle":
            self.app.jobs.run("music:shuffle", lambda: self.under(which), self.shuffle)
        else:
            songs = [r.data[1] for r in self.level.shown() if r.picks() and r.data[0] == "song"]
            self.app.play([{"src": p, "title": title_of(p)} for p in songs], songs.index(which), "Music")

    def show_all(self, which, got):
        for lv in self.levels:
            if lv.data == ("all", which):
                lv.status = ""
                lv.keep([Row(title_of(p), os.path.basename(os.path.dirname(p)), data=("song", p)) for p in got or []])

    def shuffle(self, got, why):
        songs = list(got or [])
        if not songs:
            return self.app.say(why or "No songs there", "warn")
        random.shuffle(songs)
        self.app.play([{"src": p, "title": title_of(p)} for p in songs], 0, "Music")


class RadioScreen(Screen):
    """Radio: your own stations (radio.txt) and Pietato's, then Radio Browser's by genre, or looked for by name."""
    name = "Radio"
    typed = ("find", "back")

    def hints(self):
        row = self.level.row()
        play = row is not None and row.data[0] == "station"
        return [("enter", "play" if play else "open"), ("esc", "back"), ("/", "find")]

    def heading(self):
        key = self.level.data
        if not isinstance(key, tuple):
            return "free stations"
        return key[2] if key[1] == "genre" else "search: " + key[2]

    def empty(self):
        return "no stations"

    def plays(self, row, src):
        return row.data[0] == "station" and row.data[1]["src"] == src

    def look(self, first=False):
        """Its first list, asked for again while that's the one it's on (first: whichever it's on, as this
        starts)."""
        self.looked = self.app.clock()
        if len(self.levels) == 1 or first:
            self.levels[0].status = "" if self.levels[0].rows else "looking"
            self.app.jobs.run("radio", lambda: self.app.pi.get("/catalog"), self.show_root)

    def show_root(self, got, why):
        lv = self.levels[0]
        lv.status = ""
        if got is None:
            return lv.keep([Row(why, kind="note")])
        radio = got.get("radio") or {}
        mine = [Row(t, sub, data=("station", {"src": src, "title": t, "sub": sub, "kind": "radio"}))
                for t, sub, src in radio.get("mine") or []]
        ours = [Row(t, sub, data=("station", {"src": src, "title": t, "sub": sub, "kind": "radio"}))
                for t, sub, src in radio.get("stations") or []]
        rows = ([Row("Your stations", kind="head")] + mine + [Row(kind="gap")] if mine else []) + ours
        rows += [Row("Find a station", "by name", data=("find", None)), Row(kind="gap"), Row("Genres", kind="head")]
        rows += [Row(g, data=("genre", g)) for g in radio.get("genres") or []]
        lv.keep(rows)

    def open(self, row):
        what, which = row.data
        if what == "genre":
            self.ask_stations(which, "genre", which)
        elif what == "find":
            self.ask_line("Station", self.find, most=60)
        else:
            rows = [r.data[1] for r in self.level.shown() if r.picks() and r.data[0] == "station"]
            self.app.play(rows, rows.index(which), "Radio")

    def find(self, text):
        text = " ".join(text.split())
        if not text:
            return
        self.ask_stations(f'"{text}"', "q", text)

    def ask_stations(self, title, by, which):
        """A genre's stations, or those with a name (by: "genre" or "q"), asked of Radio Browser through media mode:
        a list of them opened, and filled when the answer comes."""
        key = ("stations", by, which)
        self.push(Level(title, data=key, status="asking Radio Browser"))
        self.app.jobs.run(f"radio:{by}:{which}", lambda: self.app.pi.get("/radio", **{by: which}),
                          lambda got, why: self.show_stations(key, got, why))

    def show_stations(self, key, got, why):
        """...onto every list of them that's open (one opened again while Radio Browser hadn't answered yet isn't
        asked for twice, and isn't left waiting either)."""
        for lv in self.levels:
            if lv.data != key:
                continue
            lv.status = ""
            if got is None:
                lv.keep([Row(why, kind="note")])
                continue
            lv.keep([Row(s[0], s[1], data=("station", {"src": s[2], "title": s[0], "sub": s[1], "kind": "radio",
                                                        "uuid": s[3] if len(s) > 3 else ""}))
                     for s in got.get("stations") or []])
            if not lv.rows:
                lv.rows = [Row("no stations by that name" if key[1] == "q" else "no stations", kind="note")]


class BotScreen(Screen):
    """The Bot: what's been said, and a line to say something on (Enter says it)."""
    name = "Bot"
    every = SHOWN_EVERY["bot"]

    def __init__(self, app):
        super().__init__(app)
        self.got, self.why = None, ""
        self.line = Line(most=SAY_MOST)
        self.up = 0                                    # lines scrolled back up what's been said
        self.wrapped = (None, [])                      # ...its lines, as last drawn: (what of, them)

    def hints(self):
        return [("enter", "say"), ("esc", "back"), ("up/down", "scroll")]

    def heading(self):
        """What it's doing, while it's at something (media mode's words for it); or the model it talks through."""
        got = self.got or {}
        doing = str(got.get("doing") or ("thinking" + G["ell"] if got.get("busy") else ""))
        return doing[:1].lower() + doing[1:] if doing else str(got.get("model") or "")

    def said_lines(self, w, lead):
        """What's been said, as lines w cells wide: [(who, at the first line of what they said; the words; how
        they're drawn)], a gap after each. Kept till there's more, or the room for it changes."""
        log = (self.got or {}).get("log") or []
        name, you = clip(self.app.bot_name, 10), self.you()
        what = (len(log), log[-1].get("t") if log else None, w, lead, name, you)
        if self.wrapped[0] != what:
            lines = []
            for said in log:
                who = you if said.get("who") == "you" else name
                style = "warn" if said.get("kind") == "error" else "plain"
                for k, part in enumerate(wrap(said.get("text") or "", max(8, w - lead))):
                    lines.append((who if k == 0 else "", part, style))
                lines.append(("", "", "plain"))
            self.wrapped = (what, lines)
        return self.wrapped[1]

    def you(self):
        return clip(clean((self.got or {}).get("name") or "you"), 10)   # (what it calls you, if you've said)

    def look(self):
        self.looked = self.app.clock()
        self.app.jobs.run("bot", lambda: self.app.pi.get("/friend"), self.show)

    def show(self, got, why):
        if (got, why) != (self.got, self.why):
            self.app.dirty = True
        self.got, self.why = got, why or ""

    def can(self):
        return bool(self.got and self.got.get("ready"))

    def key(self, k):
        app = self.app
        if k in ("esc", "quit") or (k == "back" and not self.line.text):
            return False
        if k in ("up", "down", "pgup", "pgdn"):
            self.up = max(0, self.up + {"up": 1, "down": -1, "pgup": 8, "pgdn": -8}[k])
        elif k == "enter":
            text = " ".join(self.line.text.split())
            if text and self.can():                    # (it stays on the line till it's on its way)
                if app.jobs.run("bot:say", lambda: app.pi.post("friend", do="say", text=text), self.said):
                    self.line = Line(most=SAY_MOST)
                    self.up = 0
            elif text:
                app.say("Set up your bot first: Settings, then Bot", "warn")
        elif not self.line.key(k):
            return False
        app.dirty = True
        return True

    def said(self, got, why):
        if why:
            self.app.say(why, "warn")
        self.look()

    def draw(self, c, x, y, w, h):
        got = self.got
        if got is None:
            return c.put(y, x + 2, clip(self.why or "asking" + G["ell"], w - 4), "warn" if self.why else "dim")
        if not got.get("ready"):
            for k, line in enumerate(wrap("Set up your bot first: Settings, then Bot. It talks through Ollama on "
                                          "another computer on your network.", w - 4)[:h]):
                c.put(y + k, x + 2, line, "dim")
            return None
        you = self.you()
        lead = max(width(you), width(clip(self.app.bot_name, 10))) + 2
        lines = self.said_lines(w - 4, lead)
        room = h - 2
        self.up = max(0, min(self.up, max(0, len(lines) - room)))
        last = len(lines) - self.up
        for k, (who, part, style) in enumerate(lines[max(0, last - room):last]):
            c.put(y + k, x + 2, who, "dim" if who == you else "mark")
            c.put(y + k, x + 2 + lead, part, style)
        if not lines:
            c.put(y, x + 2, "say something to it", "dim")
        return self.line.draw(c, y + h - 1, x + 2, w - 4)


class SystemScreen(Screen):
    """System: this Pi's numbers, then its buttons (each asks first)."""
    name = "System"
    every = SHOWN_EVERY["system"]
    SURE = {"update": "Update Pietato? It restarts when it's done", "restart": "Restart Pietato?",
            "reboot": "Reboot the Pi?", "poweroff": "Shut the Pi down?", "desktop": "Start the desktop? Pietato stops",
            "es": "Start EmulationStation? Pietato stops"}

    def __init__(self, app):
        super().__init__(app)
        self.got = None                                # media mode's answer: its numbers too (the first screen's)

    def hints(self):
        return ([("enter", "do it")] if self.level.row() is not None else []) + [("esc", "back")]

    def heading(self):
        got = self.got or {}
        up = got.get("update")
        return f"updating: {up[1]}" if up else str((got.get("nums") or {}).get("board") or "")

    def look(self):
        self.looked = self.app.clock()
        self.app.jobs.run("system", lambda: self.app.pi.get("/system"), self.show)

    def show(self, got, why):
        lv = self.level
        if got != self.got:
            self.app.dirty = True
        self.got = got
        if got is None:
            return lv.keep([Row(why, kind="note", warn=True)])
        rows = [Row(what, much, kind="fact", warn=bad) for what, much, bad in got.get("rows") or []]
        rows.append(Row(kind="gap"))
        rows += [Row(name, note, data=do) for do, name, note in got.get("actions") or []]
        lv.keep(rows)

    def draw(self, c, x, y, w, h):
        bars = self.app.sys_bars(w - 6)                # (how busy, how full: as bars, over the rest)
        if bars and h >= len(bars) + 6:
            for k, line in enumerate(bars):
                segs(c, y + k, x + 4, w - 6, line)
            y, h = y + len(bars) + 1, h - len(bars) - 1
        super().draw(c, x, y, w, h)

    def open(self, row):
        if not row.data:
            return
        do = row.data
        self.app.sure(self.SURE.get(do, row.text + "?"),
                      lambda: self.app.jobs.run("system:do", lambda: self.app.pi.post("system", do=do), self.done))

    def done(self, got, why):
        self.app.say(why or (got or {}).get("said") or "Done", "warn" if why else "plain")
        self.look()


class SettingsScreen(Screen):
    """Settings: the web page's own (its sections, then each one's rows), each changed the way its kind is: one of a
    few picked from a list, words typed, a number stepped, a button pressed (some ask first). A few are the web page's
    or the home screen's alone still (WiFi, a town for the weather, signing in to Plex and Jellyfin)."""
    name = "Settings"
    values = True
    ELSEWHERE = "Set on the web page, or in the home screen's Settings"

    def __init__(self, app):
        super().__init__(app)
        self.sections = {}
        self.saves = 0                                 # changes sent so far
        self.stale = False                             # asked for again while an answer was on its way: again, after it

    def hints(self):
        if isinstance(self.level.data, dict) and self.level.data.get("kind") == "range":
            return [("left/right", "less, more"), ("enter", "keep"), ("esc", "leave it")]
        return [("enter", "change" if len(self.levels) > 1 else "open"), ("esc", "back")]

    def empty(self):
        return "nothing to set here"

    def look(self):
        self.looked = self.app.clock()
        if not self.levels[0].rows:
            self.levels[0].status = "asking"
        if not self.app.jobs.run("settings", lambda: self.app.pi.get("/settings"), self.show):
            self.stale = True                          # (the one on its way may be from before the last change)

    def show(self, got, why):
        if self.stale:
            self.stale = False
            self.look()
        top = self.levels[0]
        top.status = ""
        if got is None:
            return top.keep([Row(why, kind="note")])
        self.app.looks(got)
        top.keep([Row(s["title"], data=s["id"], note=s.get("about", "")) for s in got.get("sections") or []])
        self.sections = {s["id"]: s for s in got.get("sections") or []}
        if len(self.levels) > 1 and isinstance(self.levels[1].data, str):   # (the section that's open: as it is now)
            sec = self.sections.get(self.levels[1].data)
            if sec is None:
                del self.levels[1:]
            else:
                self.levels[1].keep(self.rows_of(sec), same=lambda r: r.data["key"] if r.data else r.text)
        self.app.dirty = True

    def value_of(self, r):
        kind, v = r.get("kind"), r.get("value")
        if kind == "choice":
            return str((r.get("names") or {}).get(v, v))
        if kind == "secret":
            return "Saved" if r.get("set") else "Not set"
        if kind in ("text", "info", "range", "count"):
            return str(v if v not in (None, "") else ("" if kind == "info" else "Not set"))
        return "" if kind in ("action", "buttons") else "on the web page"

    def rows_of(self, sec):
        rows = []
        for r in sec.get("rows") or []:
            kind = r.get("kind")
            label = str(r.get("label") or r.get("button") or r.get("key") or "")
            if kind == "action" and r.get("label") and r.get("button"):
                label = f"{r['label']}: {r['button']}"
            note = " ".join(str(x) for x in (r.get("status"), r.get("note")) if x)
            if kind not in ("choice", "text", "secret", "count", "range", "action", "buttons", "info"):
                note = (note + " " if note else "") + self.ELSEWHERE + " for now."
            rows.append(Row(label, self.value_of(r), data=r, note=note, warn=r.get("tone") == "bad" and kind == "info"))
        return rows

    def open(self, row):
        r = row.data
        if isinstance(r, str):                         # (a section)
            sec = self.sections.get(r) or {}
            return self.push(Level(sec.get("title", ""), self.rows_of(sec), data=r))
        if isinstance(r, tuple):                       # (one of a setting's choices, picked)
            key, value = r
            self.levels.pop()
            return self.secret(value) if key is None else self.save(key, value)
        kind, key = r.get("kind"), r.get("key")
        if kind == "choice":
            names = r.get("names") or {}
            lv = Level(r.get("label") or key, [Row(str(names.get(v, v)), "now" if v == r.get("value") else "",
                                                   data=(key, v)) for v in r.get("choices") or []], data=None)
            lv.sel = next((i for i, v in enumerate(r.get("choices") or []) if v == r.get("value")), 0)
            self.push(lv)
        elif kind == "buttons":
            self.push(Level(r.get("label") or key,
                            [Row(str(name), data=(key, v)) for v, name in r.get("buttons") or []]))
        elif kind == "text":
            self.ask_line(r.get("label") or key, lambda text: self.save(key, text.strip()), str(r.get("value") or ""),
                          int(r.get("max") or 200))
        elif kind == "secret":
            if r.get("set") and not r.get("keep"):     # (one that's kept: a new one, or none)
                return self.push(Level(r.get("label") or key, [Row("Put in a new one", data=(None, r)),
                                                               Row("Take it off", data=(key, ""))]))
            self.secret(r)
        elif kind == "count":
            self.ask_line(f"{r.get('label') or key} ({r.get('min')} to {r.get('max')})",
                          lambda text: self.count(r, text), str(r.get("value")), 6)
        elif kind == "range":
            lv = Level(r.get("label") or key, data=dict(r, now=int(r.get("value") or 0)))
            self.push(lv)
        elif kind == "action":
            if r.get("disabled"):
                return self.app.say(r.get("status") or "That can't be done yet", "warn")
            if r.get("confirm"):
                return self.app.sure(f"{r.get('button') or row.text}? {r['confirm']}", lambda: self.save(key, True))
            self.save(key, True)
        elif kind != "info":
            self.app.say(self.ELSEWHERE + " for now", "plain")

    def secret(self, r):
        """A password or a token, typed (not shown as it's typed)."""
        self.ask_line(r.get("label") or r["key"], lambda text: text and self.save(r["key"], text), "",
                      int(r.get("max") or 200), hidden=True)

    def count(self, r, text):
        try:
            n = int(text.strip())
        except ValueError:
            n = None
        if n is None or not r.get("min", n) <= n <= r.get("max", n):
            return self.app.say(f"From {r.get('min')} to {r.get('max')}", "warn")
        self.save(r["key"], n)

    def takes(self, k):
        r = self.level.data                            # (a number on a line: + and - step it, not the volume)
        return k in ("+", "=", "-") and isinstance(r, dict) and r.get("kind") == "range"

    def keys(self, k):
        r = self.level.data
        if not (isinstance(r, dict) and r.get("kind") == "range"):
            return False
        lo, hi = int(r.get("min", 0)), int(r.get("max", 100))
        step = {"left": -1, "right": 1, "down": -1, "up": 1, "-": -1, "+": 1, "=": 1, "pgdn": -10, "pgup": 10,
                "home": lo - hi, "end": hi - lo}.get(k)
        if step is not None:
            r["now"] = max(lo, min(hi, r["now"] + step))
        elif k == "enter":
            self.levels.pop()
            if r["now"] != r.get("value"):
                self.save(r["key"], r["now"])
        elif k in ("esc", "back"):
            self.levels.pop()
        else:
            return False
        return True

    def save(self, key, value):
        self.saves += 1                                # (each one sent: never lost to another that's still on its way)
        self.app.jobs.run(f"settings:set:{self.saves}", lambda: self.app.pi.post("settings", key=key, value=value),
                          self.saved)

    def saved(self, got, why):
        self.app.say(why or (got or {}).get("said") or "Saved", "warn" if why else "plain")
        self.look()

    def draw(self, c, x, y, w, h):
        r = self.level.data
        if not (isinstance(r, dict) and r.get("kind") == "range"):
            return super().draw(c, x, y, w, h)
        lo, hi = int(r.get("min", 0)), int(r.get("max", 100))   # (a number on a line: a bar of it, and it)
        much = f"  {r['now']}"
        on, off = bar_parts((r["now"] - lo) / max(1, hi - lo) * 100, max(8, w - 6 - len(str(hi))))
        segs(c, y, x + 2, w - 4, [(on, "plain"), (off, "dim"), (much, "bold")])
        c.put(y + 2, x + 2, clip(f"from {lo} to {hi}", w - 4), "dim")
        return None


# ---- what's kept from one time to the next (its own: whether Now playing's bars are shown) -------------------------
def prefs_read(path):
    try:
        with open(path) as f:
            got = json.load(f)
    except (OSError, ValueError, TypeError):
        return {}
    return got if isinstance(got, dict) else {}


def prefs_keep(path, prefs):
    """Kept, if it can be (a home that can't be written in: it's as it is till this is left, no more)."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w") as f:
            json.dump(prefs, f)
        os.replace(path + ".tmp", path)
    except (OSError, TypeError, ValueError):
        pass


# ---- this machine's numbers, and the art beside them: the first screen's -------------------------------------------
def read_text(path, default=""):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except OSError:
        return default


def to_num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def price_of(p):
    """A price, in as many figures as it wants: 91,250 / 681.24 / 0.1532 / 0.000021."""
    if p >= 10000:
        return f"{p:,.0f}"
    if p >= 1:
        return f"{p:,.2f}"
    return f"{p:.4f}" if p >= 0.01 else f"{p:.6f}"


def resample(vals, n):
    """vals as n of them at most: each the mean of the ones it stands for."""
    vals = list(vals)
    if n <= 0:
        return []
    if len(vals) <= n:
        return vals
    step, out = len(vals) / n, []
    for i in range(n):
        a = int(i * step)
        part = vals[a:max(a + 1, int((i + 1) * step))]
        out.append(sum(part) / len(part))
    return out


def chart(vals, w, h, vmin=0.0, vmax=None, floor=False):
    """A graph h rows tall and w cells wide, the newest of vals at its right: its rows, top first (floor: the least
    of them still shows, a sliver)."""
    if w <= 0 or h <= 0:
        return []
    vals = list(vals)[-w:]
    if vmax is None:
        vmax = max(vals) if vals else 1.0
    span, levels = (vmax - vmin) or 1.0, G["levels"]
    top, rows = len(levels) - 1, []
    for r in range(h):
        base, out = (h - 1 - r) * top, [" "] * (w - len(vals))
        for v in vals:
            e = (v - vmin) / span * h * top
            out.append(levels[int(max(0, min(top, round((max(e, 1) if floor else e) - base))))])
        rows.append("".join(out))
    return rows


def ipv4(name):
    """A network interface's address ("" if it has none)."""
    try:
        import fcntl
        import struct
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            got = fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", name[:15].encode()))   # SIOCGIFADDR
        return socket.inet_ntoa(got[20:24])
    except (OSError, ImportError, ValueError):
        return ""


def gpus_now():
    """An NVIDIA card or two, as nvidia-smi says they are: [{i, name, util, mu, mt, temp, pw, pl}]."""
    import subprocess
    p = subprocess.run(["nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,"
                        "temperature.gpu,power.draw,power.limit", "--format=csv,noheader,nounits"],
                       capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        said = (p.stderr or p.stdout).strip().splitlines()
        raise RuntimeError(said[0] if said else f"nvidia-smi exit {p.returncode}")
    out = []
    for line in p.stdout.strip().splitlines():
        f = [x.strip() for x in line.split(",")]
        if len(f) >= 8:
            out.append({"i": f[0], "name": f[1].replace("NVIDIA ", "").replace("GeForce ", ""), "util": to_num(f[2]),
                        "mu": to_num(f[3]), "mt": to_num(f[4]), "temp": to_num(f[5]), "pw": to_num(f[6]),
                        "pl": to_num(f[7])})
    return out


def power_now():
    """A Raspberry Pi's power, as vcgencmd says it is: (in words, True if something's wrong now)."""
    import subprocess
    said = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5,
                          stdin=subprocess.DEVNULL).stdout
    v = int(said.strip().split("=")[1], 16)
    now = [name for bit, name in ((0x1, "under-voltage"), (0x2, "freq capped"), (0x4, "throttled"),
                                  (0x8, "temp limit")) if v & bit]
    return (", ".join(now), True) if now else ("ok, issues since boot" if v & 0xF0000 else "ok", False)


class Feed(threading.Thread):
    """Something asked for every so often on a thread of its own (a program that takes a while to answer): the last
    answer's kept (data), and why there isn't one (error)."""

    def __init__(self, every, ask):
        super().__init__(daemon=True, name="pietato-feed")
        self.every, self.ask = every, ask
        self.data, self.error = None, None

    def run(self):
        while True:
            try:
                self.data, self.error = self.ask(), None
            except Exception as ex:                    # (whatever it is: asked again, the last answer kept)
                self.error = clean(str(ex) or type(ex).__name__)[:40]
            time.sleep(self.every)


class Machine:
    """This machine's numbers, for the first screen: how busy its CPU is (each core of it, and over the last few
    minutes), its load, speed and heat, its memory, its disks and how hard they're worked, its network, what's
    running on it, and a handheld's battery. Read from /proc and /sys each time it's looked at (sample): nothing's
    asked of media mode for these, which a program run as you can read for itself. root: a folder to read them under
    instead (the tests')."""

    def __init__(self, root="", statvfs=os.statvfs, addr=ipv4, clock=time.monotonic):
        self.root, self.statvfs, self.addr, self.clock = root, statvfs, addr, clock
        self.host, self.kernel = socket.gethostname(), os.uname().release
        self.os, self.model = self.os_name(), self.cpu_model()
        self.temp_path = self.find_temp()
        self.freq_paths = glob.glob(root + "/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")
        try:
            self.hz, self.page = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")
        except (ValueError, OSError):
            self.hz, self.page = 100, 4096
        self.total, self.cores, self.hist = 0.0, [], collections.deque(maxlen=HISTORY)
        self.load, self.freq, self.temp, self.up = (0.0, 0.0, 0.0), None, None, 0.0
        self.mem, self.disks, self.io = (0, 0, 0, 0), [], (0.0, 0.0)
        self.ifaces, self.rx, self.tx = [], 0.0, 0.0
        self.hist_rx, self.hist_tx = collections.deque(maxlen=HISTORY), collections.deque(maxlen=HISTORY)
        self.procs, self.battery = [], None
        self.users, self.cmds = {}, {}
        self.feeds = {}                                # what a program's asked for (Feed): "pi" its power, "gpu"
        self.looks = 0
        self.was = {"cpu": self.cpu_snap(), "net": self.net_snap(), "io": self.io_snap(), "procs": {},
                    "at": clock(), "procs_at": clock()}

    def start(self, which=shutil.which):
        """The programs asked now and then, where they're here: a Pi's power (vcgencmd), an NVIDIA card (nvidia-smi)."""
        if not self.root and not self.feeds:
            for name, program, every, ask in (("pi", "vcgencmd", 5, power_now), ("gpu", "nvidia-smi", 2, gpus_now)):
                if which(program):
                    self.feeds[name] = Feed(every, ask)
                    self.feeds[name].start()

    # -- what it is --
    def os_name(self):
        for line in read_text(self.root + "/etc/os-release").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
        return "Linux"

    def cpu_model(self):
        model = read_text(self.root + "/proc/device-tree/model").strip("\x00 \n")
        if model:
            return model
        for line in read_text(self.root + "/proc/cpuinfo").splitlines():
            k, _, v = line.partition(":")
            if k.strip() in ("model name", "Model", "Hardware", "cpu model"):
                return " ".join(v.split())
        return os.uname().machine

    def find_temp(self):
        prefer, found = ["k10temp", "zenpower", "coretemp", "cpu_thermal", "cpu-thermal", "soc_thermal"], {}
        for h in glob.glob(self.root + "/sys/class/hwmon/hwmon*"):
            name = read_text(h + "/name").strip()
            if name in prefer and os.path.exists(h + "/temp1_input"):
                found.setdefault(name, h + "/temp1_input")
        for name in prefer:
            if name in found:
                return found[name]
        zones = sorted(glob.glob(self.root + "/sys/class/thermal/thermal_zone*"))
        for z in zones:
            if any(k in read_text(z + "/type").strip().lower() for k in ("cpu", "x86_pkg", "soc")):
                return z + "/temp"
        return zones[0] + "/temp" if zones else None

    # -- read --
    def cpu_snap(self):
        out = {}
        for line in read_text(self.root + "/proc/stat").splitlines():
            if not line.startswith("cpu"):
                break
            p = line.split()
            try:
                v = [int(x) for x in p[1:9]]
            except ValueError:
                continue
            if len(v) >= 5:
                out[p[0]] = (sum(v), v[3] + v[4])
        return out

    def net_snap(self):
        out = {}
        for line in read_text(self.root + "/proc/net/dev").splitlines()[2:]:
            name, _, rest = line.partition(":")
            f = rest.split()
            if len(f) >= 9 and f[0].isdigit() and f[8].isdigit():
                out[name.strip()] = (int(f[0]), int(f[8]))
        return out

    def io_snap(self):
        try:
            whole = {d for d in os.listdir(self.root + "/sys/block")
                     if not d.startswith(("loop", "ram", "zram", "sr", "fd", "dm-", "md"))}
        except OSError:
            whole = set()
        rd = wr = 0
        for line in read_text(self.root + "/proc/diskstats").splitlines():
            p = line.split()
            if len(p) >= 10 and p[2] in whole and p[5].isdigit() and p[9].isdigit():
                rd, wr = rd + int(p[5]), wr + int(p[9])
        return rd * 512, wr * 512

    def read_mem(self):
        m = {}
        for line in read_text(self.root + "/proc/meminfo").splitlines():
            k, _, v = line.partition(":")
            try:
                m[k] = int(v.split()[0]) * 1024
            except (IndexError, ValueError):
                pass
        total, swap = m.get("MemTotal", 0), m.get("SwapTotal", 0)
        return total, total - m.get("MemAvailable", m.get("MemFree", 0)), swap, swap - m.get("SwapFree", 0)

    def read_disks(self):
        out, seen = [], set()
        for line in read_text(self.root + "/proc/mounts").splitlines():
            p = line.split()
            if len(p) < 3:
                continue
            dev, mnt, fs = p[0], p[1].replace("\\040", " "), p[2]
            if not (fs in REAL_FS or (fs == "overlay" and mnt == "/")) or dev in seen or mnt.startswith(SKIP_MOUNTS):
                continue
            try:
                s = self.statvfs(mnt)
            except OSError:
                continue
            size = s.f_blocks * s.f_frsize
            if size <= 0:
                continue
            used, free = (s.f_blocks - s.f_bfree) * s.f_frsize, s.f_bavail * s.f_frsize
            seen.add(dev)
            out.append((mnt, used, size, used / (used + free) * 100 if used + free else 0))
        return sorted(out, key=lambda d: (d[0] != "/", d[0]))

    def read_battery(self):
        """(percent, "charging" / "full" / "") of this machine's own battery; None: it hasn't one."""
        for d in sorted(glob.glob(self.root + "/sys/class/power_supply/*")):
            if read_text(d + "/type").strip() != "Battery" or read_text(d + "/scope").strip() == "Device":
                continue                               # (not a battery, or a controller's or a mouse's)
            cap = to_num(read_text(d + "/capacity").strip())
            if cap is not None:
                status = read_text(d + "/status").strip().lower()
                return int(cap), status if status in ("charging", "full") else ""
        return None

    def wireless(self):
        out = {}
        for line in read_text(self.root + "/proc/net/wireless").splitlines()[2:]:
            name, _, rest = line.partition(":")
            f = rest.split()
            v = to_num(f[2].rstrip(".")) if len(f) >= 3 else None
            if v is not None:
                out[name.strip()] = v
        return out

    def read_procs(self, since):
        """What's running: [(pid, its name, percent of a core, bytes of memory, whose, when it started)]."""
        cur, rows = {}, []
        try:
            pids = [p for p in os.listdir(self.root + "/proc") if p.isdigit()]
        except OSError:
            pids = []
        for pid in pids:
            try:
                with open(f"{self.root}/proc/{pid}/stat", "rb") as fh:
                    s = fh.read().decode("utf-8", "replace")
                uid = os.stat(f"{self.root}/proc/{pid}").st_uid
            except OSError:
                continue
            a, b = s.find("("), s.rfind(")")
            f = s[b + 2:].split()
            if len(f) < 22:
                continue
            try:
                ticks, start, rss = int(f[11]) + int(f[12]), f[19], int(f[21]) * self.page
            except ValueError:
                continue
            cur[(pid, start)] = ticks
            was = self.was["procs"].get((pid, start))
            cpu = 0.0 if was is None else max(0, ticks - was) / self.hz / since * 100
            rows.append((int(pid), s[a + 1:b], cpu, rss, uid, start))
        self.was["procs"] = cur
        return rows

    def sample(self, procs=True):
        """Looked at again: everything as it is now, and what's happened since the last look. procs: what's running
        too (every one of them is read: not while nobody's looking at them)."""
        now = self.clock()
        since = max(1e-3, now - self.was["at"])
        cur = self.cpu_snap()

        def busy(k):
            if k not in self.was["cpu"] or k not in cur:
                return 0.0
            t, idle = cur[k][0] - self.was["cpu"][k][0], cur[k][1] - self.was["cpu"][k][1]
            return 0.0 if t <= 0 else max(0.0, min(100.0, 100.0 * (t - idle) / t))
        self.total = busy("cpu")
        self.cores = [busy(k) for k in sorted((k for k in cur if k != "cpu" and k[3:].isdigit()),
                                              key=lambda k: int(k[3:]))]
        self.hist.append(self.total)
        net, wifi, rows, rx_all, tx_all = self.net_snap(), self.wireless(), [], 0.0, 0.0
        for name, (rx, tx) in net.items():
            if name == "lo" or name.startswith(SKIP_IFACES):
                continue
            state = read_text(f"{self.root}/sys/class/net/{name}/operstate").strip()
            ip = self.addr(name)
            if state == "down" or (state != "up" and not ip):
                continue
            was_rx, was_tx = self.was["net"].get(name, (rx, tx))
            r, t = max(0, rx - was_rx) / since, max(0, tx - was_tx) / since
            rx_all, tx_all = rx_all + r, tx_all + t
            rows.append((name, ip, r, t, wifi.get(name)))
        self.ifaces, self.rx, self.tx = sorted(rows, key=lambda r: (not r[1], r[0])), rx_all, tx_all
        self.hist_rx.append(rx_all)
        self.hist_tx.append(tx_all)
        io = self.io_snap()
        self.io = (max(0, io[0] - self.was["io"][0]) / since, max(0, io[1] - self.was["io"][1]) / since)
        self.mem = self.read_mem()
        try:
            self.load = tuple(float(x) for x in read_text(self.root + "/proc/loadavg").split()[:3])
        except ValueError:
            pass
        self.up = to_num(read_text(self.root + "/proc/uptime").split(" ")[0]) or 0.0
        vals = [v for v in (to_num(read_text(p).strip()) for p in self.freq_paths) if v]
        if vals:
            self.freq = sum(vals) / len(vals) / 1e6    # (kHz, as GHz)
        else:
            mhz = [to_num(ln.split(":")[1]) for ln in read_text(self.root + "/proc/cpuinfo").splitlines()
                   if ln.startswith("cpu MHz") and ":" in ln]
            mhz = [v for v in mhz if v]
            self.freq = sum(mhz) / len(mhz) / 1000 if mhz else None
        t = to_num(read_text(self.temp_path).strip()) if self.temp_path else None
        self.temp = None if t is None else t / 1000
        if self.looks % 5 == 0:
            self.disks = self.read_disks()
        if self.looks % 10 == 0:
            self.battery = self.read_battery()
        if procs:
            self.procs = self.read_procs(max(1e-3, now - self.was["procs_at"]))
            self.was["procs_at"] = now
        self.was.update(cpu=cur, net=net, io=io, at=now)
        self.looks += 1

    # -- named --
    def user(self, uid):
        if uid not in self.users:
            try:
                self.users[uid] = pwd.getpwuid(uid).pw_name
            except KeyError:
                self.users[uid] = str(uid)
        return self.users[uid]

    def cmd(self, pid, start, comm):
        """What a program was started as (its own name, in brackets, where that isn't said)."""
        key = (pid, start)
        if key not in self.cmds:
            if len(self.cmds) > 4096:
                self.cmds.clear()
            said = read_text(f"{self.root}/proc/{pid}/cmdline").replace("\0", " ").strip()
            if said:
                exe, _, rest = said.partition(" ")
                said = (os.path.basename(exe) if exe.startswith("/") else exe) + (" " + rest if rest else "")
            self.cmds[key] = "".join(ch if ch.isprintable() else " " for ch in said or f"[{comm}]")
        return self.cmds[key]


# What fills the room under the CPU's numbers: a thing that turns, faster the busier the CPU is.
class Donut:
    """The spinning ASCII ring. It spins faster as the CPU gets busier."""
    RAMP = ".,-~:;=!*#$@"
    animated = True

    def __init__(self):
        self.a, self.b, self.size = 1.0, 1.0, None

    def advance(self, dt, load):
        self.a += dt * (0.5 + 2.5 * load / 100)
        self.b += dt * (0.25 + 1.25 * load / 100)

    def prepare(self, w, h):
        self.size = (w, h)
        self.k2 = 5.0
        self.k1 = min(w, 1.8 * h) * self.k2 * 3 / (8 * 3)
        nt = max(16, min(90, int(self.k1 * 2.2 * 0.7)))
        npi = max(48, min(314, int(self.k1 * 6.5 * 0.7)))
        self.geo = []                                  # (each point's terms that don't change as it spins)
        for i in range(nt):
            th = i * 6.2832 / nt
            ct, st = math.cos(th), math.sin(th)
            ox = 2 + ct
            for j in range(npi):
                ph = j * 6.2832 / npi
                cp, sp = math.cos(ph), math.sin(ph)
                self.geo.append((ox * cp, ox * sp, st, cp * ct, ct * sp))

    def render(self, w, h):
        if (w, h) != self.size:
            self.prepare(w, h)
        ca, sa, cb, sb = math.cos(self.a), math.sin(self.a), math.cos(self.b), math.sin(self.b)
        sasb, casb, sacb, cacb = sa * sb, ca * sb, sa * cb, ca * cb
        la, lb = ca + sacb, cacb - sa
        k1, k2, xc, yc, ky = self.k1, self.k2, w / 2, h / 2, self.k1 * 0.5
        n = w * h
        zb, out, ramp = [0.0] * n, [" "] * n, self.RAMP
        for u, v, oy, p1, p2 in self.geo:
            ooz = 1.0 / (k2 + ca * v + sa * oy)
            xp = int(xc + k1 * ooz * (cb * u + sasb * v - casb * oy))
            if 0 <= xp < w:
                yp = int(yc - ky * ooz * (sb * u - sacb * v + cacb * oy))
                if 0 <= yp < h:
                    i = yp * w + xp
                    if ooz > zb[i]:                    # (the nearest point has the cell)
                        zb[i] = ooz
                        lum = sb * p1 - la * p2 + lb * oy
                        out[i] = ramp[min(11, int(lum * 8))] if lum > 0 else "."
        return ["".join(out[r * w:(r + 1) * w]) for r in range(h)]


class Cube:
    """A shaded cube, tumbling. It turns faster as the CPU gets busier."""
    RAMP = ".,-~:;=!*#$@"
    animated = True

    def __init__(self):
        self.a, self.b, self.size = 0.6, 0.3, None

    def advance(self, dt, load):
        k = 0.4 + 2.0 * load / 100
        self.a += dt * k
        self.b += dt * k * 0.63

    def prepare(self, w, h):
        self.size = (w, h)
        self.k2 = 4.5
        self.k1 = min(0.95 * w, 1.9 * h)               # (a corner turned right at you may just touch the edge)
        n = max(6, min(120, int(self.k1 * 1.1)))       # points along each edge
        self.pts = []
        for k in range(3):
            for s in (-1.0, 1.0):
                for i in range(n):
                    for j in range(n):
                        p = [-1 + 2 * (i + 0.5) / n, -1 + 2 * (j + 0.5) / n]
                        p.insert(k, s)
                        nrm = [0.0, 0.0]
                        nrm.insert(k, s)
                        self.pts.append(tuple(p + nrm))

    def render(self, w, h):
        if (w, h) != self.size:
            self.prepare(w, h)
        ca, sa, cb, sb = math.cos(self.a), math.sin(self.a), math.cos(self.b), math.sin(self.b)
        (r0, r1, r2), (s0, s1, s2), (t0, t1, t2) = (cb, sb * sa, sb * ca), (0.0, ca, -sa), (-sb, cb * sa, cb * ca)
        k1, k2, xc, yc, ky = self.k1, self.k2, w / 2, h / 2, self.k1 * 0.5
        top = len(self.RAMP) - 1
        zb, out, ramp = [0.0] * (w * h), [" "] * (w * h), self.RAMP
        for x, y, z, nx, ny, nz in self.pts:
            ooz = 1.0 / (k2 + t0 * x + t1 * y + t2 * z)
            xp = int(xc + k1 * ooz * (r0 * x + r1 * y + r2 * z))
            if 0 <= xp < w:
                yp = int(yc - ky * ooz * (s0 * x + s1 * y + s2 * z))
                if 0 <= yp < h:
                    i = yp * w + xp
                    if ooz > zb[i]:
                        zb[i] = ooz                    # (lit from above, on the side that faces you)
                        lum = 0.6 * (s0 * nx + s1 * ny + s2 * nz) - 0.8 * (t0 * nx + t1 * ny + t2 * nz)
                        out[i] = ramp[min(top, int(lum * (top + 1)))] if lum > 0 else ramp[0]
        return ["".join(out[i * w:(i + 1) * w]) for i in range(h)]


class Fire:
    """Flames, the way Doom's title screen did them. They burn higher as the CPU gets busier."""
    RAMP = " .:-=+*#%@"
    animated = True
    STEP, HOT = 1 / 20, 36.0

    def __init__(self):
        self.size, self.t, self.load = None, 0.0, 0.0

    def advance(self, dt, load):
        self.t = min(self.t + dt, 3 * self.STEP)
        self.load = load

    def render(self, w, h):
        if (w, h) != self.size:
            self.size = (w, h)
            self.heat = [[0.0] * w for _ in range(h)] + [[self.HOT] * w]   # (the bottom row, hidden, burns)
        reach = max(2.0, h * (0.5 + 0.5 * self.load / 100))    # rows the flames climb
        cool = 2 * self.HOT / reach                    # (twice the average cooling a row)
        rnd = random.random
        while self.t >= self.STEP:
            self.t -= self.STEP
            heat = self.heat
            for y in range(h):
                below, row = heat[y + 1], heat[y]
                for x in range(w):
                    src = min(w - 1, max(0, x + int(rnd() * 3) - 1))   # (it drifts a little either way)
                    row[x] = max(0.0, below[src] - rnd() * cool)
        ramp, top, k = self.RAMP, len(self.RAMP) - 1, (len(self.RAMP) - 0.01) / self.HOT
        return ["".join(ramp[min(top, int(v * k))] for v in row) for row in self.heat[:h]]


class Face:
    """A face: it looks about, blinks, and now and then is happy, cool or sad, with something to say under it. Drawn
    in blocks where the screen has them (the Pi's console has), in #s where it hasn't."""
    RAMP = " ▀▄█"
    BRIGHT = "▀▄█#"                                    # (the face itself: bold)
    animated = True
    FW, FH = 32, 14                                    # the face in dots (a dot: one cell wide, half a row tall)
    SAY = {"look": ["Looking around ...", "Hmm ...", "What's out there?", "Scanning ...", "Just watching ..."],
           "happy": ["Life is good!", "Happy to see you!", "This is fun!", "Yay!"],
           "cool": ["Cool.", "Feeling cool.", "Too cool for this.", "Deal with it."],
           "sad": ["Nobody wants to play with me ...", "I'm sad ...", "Feeling lonely ...", "Sigh ..."]}
    TEXT = {"look": "(o_o)", "left": "(o_o )", "right": "( o_o)", "happy": "(^_^)", "cool": "(-B_B)", "sad": "(T_T )",
            "blink": "(-_-)"}

    def __init__(self):
        self.t = 0.0
        self.mood, self.mood_until = "look", 4.0
        self.look, self.look_until = 0, 1.5            # -1 left, 0 ahead, 1 right
        self.blink_at = 3.0
        self.said = random.choice(self.SAY["look"])

    def advance(self, dt, load):
        self.t += dt
        t = self.t
        if t >= self.mood_until:                       # (looking about, mostly; a mood now and then)
            if self.mood == "look":
                self.mood, self.mood_until = random.choice(["happy", "cool", "sad"]), t + random.uniform(4, 6)
            else:
                self.mood, self.mood_until = "look", t + random.uniform(8, 14)
                self.look, self.look_until = 0, t + 1.0
            self.said = random.choice(self.SAY[self.mood])
        if self.mood == "look" and t >= self.look_until:
            self.look = random.choice([-1, 1] if self.look == 0 else [0, 0, -self.look])
            self.look_until = t + random.uniform(1.2, 3.0)
        if t >= self.blink_at + 0.15:
            self.blink_at = t + random.uniform(2.5, 6.0)

    def blinks(self):
        return self.mood in ("look", "happy") and self.blink_at <= self.t < self.blink_at + 0.15

    def face(self):
        """The face now: the dots of it that are lit, {(x, y)}."""
        px, W, H, mood = set(), self.FW, self.FH, self.mood
        look = self.look if mood == "look" else 0
        for y in range(H):                             # (its sides: the face looks about, they stay)
            d = round(3 * ((y - (H - 1) / 2) / ((H - 1) / 2)) ** 2)
            px |= {(1 + d, y), (2 + d, y), (W - 2 - d, y), (W - 3 - d, y)}
        cx, ey = W // 2 + 2 * look, 5
        for ex in (cx - 6, cx + 6):
            if self.blinks():
                px |= {(ex + dx, ey) for dx in range(-3, 4)}
            elif mood == "happy":
                px |= {(ex + dx, ey - 1 + abs(dx) * 2 // 3) for dx in range(-3, 4)}
            elif mood == "cool":                       # (dark glasses)
                px |= {(ex + dx, ey + dy) for dx in range(-3, 4) for dy in range(-1, 3)}
            elif mood == "sad":                        # (a tear running down)
                px |= {(ex + dx, ey) for dx in range(-3, 4)} | {(ex, ey + 1)}
                drop = ey + 2 + int(self.t * 6 + (ex > cx) * 2) % 6
                if drop < H - 1:
                    px.add((ex, drop))
            else:                                      # (round eyes, looking where it looks)
                px |= {(ex + dx, ey + dy) for dx in range(-3, 4) for dy in range(-3, 4)
                       if 2.3 <= math.hypot(dx, dy) <= 3.3}
                px |= {(ex + look + dx, ey + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if abs(dx) + abs(dy) < 2}
        if mood == "cool":
            px |= {(x, ey - 1) for x in range(cx - 3, cx + 3)} | {(x, ey - 1) for x in range(5, cx - 9)} | {(5, ey)}
            px |= {(cx + dx, 10) for dx in range(-3, 3)} | {(cx + 3, 9)}             # (a smirk)
        elif mood == "sad":
            px |= {(cx + dx, 9 + round(2 * (dx / 4) ** 2)) for dx in range(-4, 5)}   # (a frown)
        elif mood == "happy":
            px |= {(cx + dx, 11 - round(2 * (dx / 4) ** 2)) for dx in range(-4, 5)}  # (a smile)
        else:
            px |= {(cx + dx, 10) for dx in range(-2, 3)}
        return px

    def render(self, w, h):
        full, upper, lower = G["block"], G["upper"], G["lower"]
        half = upper != lower                          # (half blocks, here: two dots to a cell, one over the other)
        say = self.said
        if w >= self.FW and h >= (self.FH // 2 if half else self.FH) + 2:
            px = self.face()
            if half:
                art = ["".join(full if (x, y) in px and (x, y + 1) in px else upper if (x, y) in px else
                               lower if (x, y + 1) in px else " " for x in range(self.FW))
                       for y in range(0, self.FH, 2)]
            else:
                art = ["".join(full if (x, y) in px else " " for x in range(self.FW)) for y in range(self.FH)]
        else:                                          # (no room for the big one: the face in a few letters)
            key = "blink" if self.blinks() else self.mood if self.mood != "look" else \
                {-1: "left", 1: "right"}.get(self.look, "look")
            art = [self.TEXT[key]]
        said = wrap(say, max(8, w - 2))[:max(0, min(2, h - len(art) - 1))]
        lines = art + ([""] + said if said else [])
        rows = [" " * w] * max(0, (h - len(lines)) // 2) + [line.center(w)[:w] for line in lines]
        return (rows + [" " * w] * h)[:h]


ARTS = [("donut", Donut), ("cube", Cube), ("fire", Fire), ("face", Face)]   # (in the order g goes through them)


# ---- the whole of it -------------------------------------------------------------------------------------------------
class App:
    """The terminal UI. Its first screen is this machine at a glance (its CPU, memory, disks and network, what's
    running, the weather and your prices), each a panel under its heading. Enter brings the menu up over it, and an
    app picked there has the whole screen, under a heading of its own. What's playing and what the keys do are on the
    last two lines."""

    def __init__(self, pi, canvas, home, jobs=None, wall=time.time, clock=time.monotonic, state_file=STATE_FILE,
                 prefs=None, machine=None, code=code_mark):
        self.pi, self.c, self.home, self.state_file = pi, canvas, home, state_file
        self.jobs = jobs or Jobs()
        self.wall, self.clock = wall, clock
        self.code, self.born = code, code()            # this program's own file, as it was started from: an update
        self.newer, self.again = None, False           # puts another in its place ([its mark, when that was first
                                                       # seen, media mode back since]), and it starts again as it
        self.prefs_file, self.prefs = prefs, prefs_read(prefs) if prefs else {}
        self.machine, self.sampled = machine, None     # this machine's numbers (the first screen's: read here, made
                                                       # when it first shows), and the second they were last read in
        self.glance, self.glance_at = None, -1e9       # media mode's weather and prices, and when it was asked
        names = [n for n, _ in ARTS]                   # the art under the CPU's numbers: which (g: the next; kept),
        self.art_i = names.index(self.prefs["art"]) if self.prefs.get("art") in names else 0
        self.arts, self.art_at = {}, clock()           # ...each made as it's first shown; when it last moved
        self.art_req = self.art_rect = None            # ...the room the CPU's panel asks for it, and where that is
        self.art_next, self.art_due = 0.0, False       # ...when its next frame is due, and that it is
        self.art_looks = {}                            # ...how each of its letters is drawn (by what it's drawn with)
        self.sort, self.page, self.npages = "cpu", 0, 1   # what's running, by which; a narrow terminal's pages
        self.procs_on = True                           # (what's running is on the screen: read, while it is)
        self.bars = Bars(pi, clock)                    # Now playing's bars: the sound, and how they're drawn
        self.bars_on = self.prefs.get("bars") is not False   # ...shown (v hides them, and that's kept)
        self.bars_next, self.bars_due = 0.0, False     # ...when their next frame is due, and that it is
        self.screens = {"now": NowScreen(self), "music": MusicScreen(self), "radio": RadioScreen(self),
                        "bot": BotScreen(self), "system": SystemScreen(self), "settings": SettingsScreen(self)}
        self.view = "home"                             # what's on the screen: "home" (the dashboard), or an app
        self.menu = None                               # the menu, up over it: which of APPS it's on (None: not up)
        self.menu_at = 1                               # ...and where it was last: Music, to start with
        self.was = None                                # where Tab came to Now playing from
        self.state, self.state_at = None, -1e9         # media mode's answer (web_state), and when it came
        self.away = ""                                 # why it isn't answering, while it isn't
        self.asked_at = -1e9
        self.note = ("", 0.0, "plain")                 # something said on the last line: (words, till when, style)
        self.asking = None                             # a question on the last line: (words, what yes does)
        self.name, self.h24 = socket.gethostname(), False
        self.bot_name = "Bot"                          # (its Character's name, from Settings)
        self.dirty, self.done = True, False
        self.body_h = 10
        self.drawn_at = None                           # what the clock and what's playing said, as last drawn
        self.ask_looks()
        self.screens["music"].look("")                 # (your music and the stations, asked for as it starts: there
        self.screens["radio"].look(first=True)         #  already when they're opened, for keys pressed at once)
        self.shown()

    # -- media mode --
    def ask_looks(self):
        self.jobs.run("looks", lambda: self.pi.get("/settings"), lambda got, why: got and self.looks(got))

    def looks(self, got):
        """From Settings: this Pietato's name, its clock (12 or 24 hours), its accent, and what its Bot's called."""
        for sec in got.get("sections") or []:
            for r in sec.get("rows") or []:
                if r.get("key") == "name" and r.get("value"):
                    self.name = str(r["value"])
                elif r.get("key") == "f_botname" and r.get("value"):
                    self.bot_name = str(r["value"])
                elif r.get("key") == "clock":
                    self.h24 = r.get("value") == "24-hour"
                elif r.get("key") == "accent" and isinstance(r.get("colours"), dict):
                    hexed = str(r["colours"].get(r.get("value")) or "")
                    if re.fullmatch(r"#[0-9a-fA-F]{6}", hexed) and hasattr(self.c, "accent"):
                        self.c.accent(tuple(int(hexed[i:i + 2], 16) for i in (1, 3, 5)))
        self.dirty = True

    def playing(self):
        return (self.state or {}).get("playing")

    def pos(self):
        """How far in what's playing is: as it was told, and the seconds since (unless it's paused)."""
        p = self.playing()
        if not p:
            return 0.0
        pos = p.get("pos") or 0.0
        if not p.get("paused"):
            pos += max(0.0, self.clock() - self.state_at)
        return min(pos, p["length"]) if p.get("length") else pos

    def got_state(self, got, why):
        was = (self.away, self.state)
        if got is None:                                # (not answering: what's playing isn't known, so it isn't said)
            self.away, self.state = why or "Pietato isn't answering", None
        else:
            if self.away:                              # (back: whatever's on the screen, asked for again)
                self.away = ""
                self.ask_looks()
                self.shown()
            self.state, self.state_at = got, self.clock()
        if (self.away, self.state) != was:
            self.dirty = True
        self.code_look(back=bool(was[0]) and not self.away)

    def code_look(self, back=False):
        """After an update, this starts again as the new terminal UI: its own file isn't the one it was started from
        (looked at as often as media mode's asked what's playing), has been the same new one for two looks (not one
        still being written), and media mode's back from the update's restart of it (back) or hasn't been restarted
        for a good while. Never while media mode's away: the new one would start with nothing to ask."""
        mark = self.code()
        if mark is None or mark == self.born:
            self.newer = None
        elif self.newer is None or self.newer[0] != mark:
            self.newer = [mark, self.clock(), back]
        else:
            self.newer[2] = self.newer[2] or back
            if not self.away and (self.newer[2] or self.clock() - self.newer[1] >= CODE_OLD):
                self.again = self.done = True

    def player(self, do):
        """One of Now playing's buttons."""
        def then(got, why):
            if why and why != "Nothing is playing":
                self.say(why, "warn")
            elif got and "volume" in got:
                self.say(f"Volume {got['volume']}", "plain")
            self.ask_state()
        self.jobs.run("player:" + do, lambda: self.pi.post("player", do=do), then, quick=True)

    def play(self, items, i, where):
        """A song or a station picked, with the rest of its list after it (as many as one request takes, it among
        them): played on the Pi, which stays in the terminal if that's where it is."""
        if not items:
            return
        first = max(0, min(i - PLAY_MOST // 4, len(items) - PLAY_MOST))
        some = items[first:first + PLAY_MOST]

        def then(got, why):
            self.say(why or "Playing " + clean((got or {}).get("title") or some[i - first]["title"]),
                     "warn" if why else "plain")
            self.ask_state()
        self.jobs.run("play", lambda: self.pi.post("play", items=some, index=i - first, where=where, stay=True), then)

    def ask_state(self):
        self.asked_at = self.clock()
        self.jobs.run("state", lambda: self.pi.get("/state"), self.got_state, quick=True)

    # -- said, and asked --
    def say(self, words, style="plain"):
        self.note = (clean(words), self.clock() + NOTE_FOR, style)
        self.dirty = True

    def sure(self, words, yes):
        self.asking = (words, yes)
        self.dirty = True

    def bars_set(self, on):
        """Now playing's bars shown, or hidden (v): the next time it's started, too."""
        self.bars_on = self.prefs["bars"] = bool(on)
        if self.prefs_file:
            prefs_keep(self.prefs_file, self.prefs)
        self.say("Bars on" if on else "Bars off")

    # -- the apps, and the menu of them --
    def app(self):
        """The app that has the screen (None: the dashboard has)."""
        return self.screens.get(self.view)

    def shown(self):
        """What's on the screen has just come onto it: asked for."""
        s = self.app()
        if s is not None:
            s.shown()
        else:                                          # (the first screen: this machine's numbers read at once, the
            self.sampled, self.glance_at = None, -1e9  #  weather and prices asked for)
        self.dirty = True

    def go(self, by):
        """The menu, moved: past its gap, and round from one end to the other."""
        at = self.menu
        while True:
            at = (at + by) % len(APPS)
            if APPS[at] is not None:
                self.menu = at
                return

    def pick(self):
        """What the menu's on, opened: it has the screen (Quit asks first)."""
        what = APPS[self.menu][0]
        self.menu_at, self.menu = self.menu, None
        if what == "quit":
            self.leave()
        else:
            self.view, self.was = what, None
            self.shown()

    def first(self):
        """The first screen, from wherever (a controller's HOME, on a Pietato that's the terminal UI's own: F1)."""
        self.asking = self.menu = None
        if self.view != "home":
            self.view, self.was = "home", None
            self.shown()

    def leave(self):
        self.sure("Leave Pietato's terminal UI?", lambda: setattr(self, "done", True))

    def now(self):
        """Tab: Now playing, from wherever; and back there."""
        self.menu = None
        if self.view == "now":
            self.view, self.was = self.was or "home", None
        else:
            self.view, self.was = "now", self.view
        self.shown()

    def key(self, k):
        if k is None:
            return
        self.dirty = True
        if k == "resize":
            return
        if k == "f1":
            return self.first()
        if self.asking is not None:                    # (a question: Enter says yes, anything that goes back, no)
            words, yes = self.asking
            if k in ("enter", "y", "Y"):
                self.asking = None
                yes()
            elif k in ("esc", "back", "left", "n", "N", "q", "quit"):
                self.asking = None
            return
        s = self.app() if self.menu is None else None  # (the app that has the keys: none, while the menu's up)
        typing = s is not None and (s.typing is not None or isinstance(s, BotScreen))
        if not typing:                                 # (what works everywhere, but where letters are being typed)
            if len(k) == 1:                            # (a letter that's a key: its capital too, Caps Lock on)
                k = k.lower()
            own = s is not None and s.takes(k)         # (...or a key that's the app's own there)
            if k in ("q", "quit"):
                return self.leave()
            if k == "tab":
                return self.now()
            if k == " " and not isinstance(s, NowScreen):   # (in Now playing: its own key)
                return self.player("pause")
            if k in ("+", "=", "-") and not own:
                return self.player("quieter" if k == "-" else "louder")
            if k in ("n", "p"):
                return self.player("next" if k == "n" else "prev")
        elif k == "tab":
            return self.now()
        if self.menu is not None:                      # (the menu's up: the keys are its)
            if k in ("up", "down"):
                self.go(-1 if k == "up" else 1)
            elif k in ("home", "pgup", "end", "pgdn"):
                self.menu = 0 if k in ("home", "pgup") else len(APPS) - 1
            elif k in ("enter", "right"):
                self.pick()
            elif k in ("esc", "back", "left"):
                self.menu_at, self.menu = self.menu, None
        elif s is None:                                # (the first screen: Enter, or a controller's START, for the
            if k in ("left", "right") and self.npages > 1:   # menu; a narrow terminal's pages; its art; what's
                self.page = (self.page + (1 if k == "right" else -1)) % self.npages   # running, by which)
            elif k in ("enter", "right", "esc", "up", "down"):
                self.menu = self.menu_at
            elif k in ("g", "pgdn", "pgup"):
                self.art_step(-1 if k == "pgup" else 1)
            elif k == "s":
                self.sort = "mem" if self.sort == "cpu" else "cpu"
        elif not s.key(k) and k in ("left", "back", "esc", "quit"):
            self.view, self.was = self.was or "home", None   # (out of the app: the dashboard again; or, from Now
            self.shown()                                     #  playing, where Tab came to it from)

    # -- every so often --
    def tick(self):
        now = self.clock()
        if self.jobs.take():
            self.dirty = True
        every = AWAY_EVERY if self.away else STATE_EVERY[0 if self.playing() else 1]
        if now - self.asked_at >= every:
            self.ask_state()
        for s, each in self.looks_due():
            if now - s.looked >= each:
                s.look()
        if self.app() is None and not self.away:       # (the first screen: this machine looked at again, the weather
            self.home_tick(now)                        #  and prices asked for, its art a frame on)
        self.bars.want(self.bars_live())               # (Now playing's bars: listened to while they're on the screen
        if self.bars.said:                             #  and it plays. Media mode has none to give: laid out
            self.bars.said, self.dirty = False, True   #  without them)
        if self.bars_box() is None:
            self.bars.rest()                           # (off the screen: flat, when they're next on it)
        elif now >= self.bars_next and self.bars.moving(now):
            self.bars_due = True
        if self.note[0] and now >= self.note[1]:
            self.note = ("", 0.0, "plain")
            self.dirty = True
        at = (int(self.wall() // 60), int(self.pos()))   # (the clock's minute, and the second a song's at)
        if at != self.drawn_at:
            self.drawn_at = at
            self.dirty = True

    def mach(self):
        """This machine's numbers (made, and its slow programs started, when they're first wanted)."""
        if self.machine is None:
            self.machine = Machine()
            self.machine.start()
        return self.machine

    def home_tick(self, now):
        sec = int(self.wall() / HOME_STEP)             # (read as the clock's second turns: the two drawn at once)
        if sec != self.sampled:
            self.mach().sample(self.procs_on)
            self.sampled, self.dirty = sec, True
        if now - self.glance_at >= GLANCE_EVERY:
            self.glance_at = now
            self.jobs.run("glance", lambda: self.pi.get("/glance"), self.got_glance, quick=True)
        if self.art_rect is not None and self.art().animated and now >= self.art_next:
            self.art_due = True

    def got_glance(self, got, why):
        """Media mode's weather and prices (None: one from before it gave them, or it isn't answering: none shown)."""
        if got is not None and got != self.glance:
            self.glance, self.dirty = got, True

    def bars_box(self):
        """Where Now playing's bars are on the screen now, or None (it isn't on it, or they aren't)."""
        s = self.app()
        return s.box if isinstance(s, NowScreen) else None

    def bars_live(self):
        """Now playing's bars are on the screen, and there's something for them to follow: listened to."""
        p = self.playing()
        return bool(self.bars_box() is not None and not self.away and p and not p.get("paused")
                    and not self.bars.none)

    def frame(self):
        """What moves a frame on, and nothing else drawn again: Now playing's bars; the first screen's art (with the
        menu over it, if that's up). The art's never more than about a fifth of one of the CPU's cores: its next
        frame waits that long."""
        art = self.art_due
        self.bars_due = self.art_due = False
        if self.bars_box() is not None:
            self.app().draw_bars(self.c)
            self.c.show()
        if art and self.app() is None and self.art_rect is not None and not self.away:
            began = time.perf_counter()
            self.draw_art(self.c)
            if self.menu is not None:
                self.draw_menu(self.c, *self.c.size())
            self.c.show()
            self.art_next = self.clock() + max(1.0 / ART_FPS, (time.perf_counter() - began) * ART_SHARE)

    def looks_due(self):
        """What's on the screen that changes by itself, and how often each is asked for again: [(the app, seconds)].
        The app that has the screen, if it's one of those (the first screen sees to its own: home_tick)."""
        s = self.app()
        return [(s, s.every)] if s is not None and s.every and not self.away else []

    def wait(self):
        """Seconds till there's something to do by itself (a key's taken when it comes): an answer on its way, the
        next look at media mode or at what's on the screen, what's said going off the last line, a song's next
        second, the clock's next minute; Now playing's bars' next frame, while they move; on the first screen, the
        next second (this machine's looked at again) and its art's next frame. Nothing in between: sitting in an
        app, it takes next to none of the Pi's CPU (the first screen's art takes what it's allowed: ART_SHARE)."""
        if self.jobs.out():
            return TICK
        now = self.clock()
        every = AWAY_EVERY if self.away else STATE_EVERY[0 if self.playing() else 1]
        due = [self.asked_at + every - now, 60.0 - self.wall() % 60.0]
        if self.note[0]:
            due.append(self.note[1] - now)
        p = self.playing()
        if p and not p.get("paused"):
            due.append(1.0 - self.pos() % 1.0)
        due += [s.looked + each - now for s, each in self.looks_due()]
        if self.app() is None and not self.away:       # (the first screen: its next look at this machine, as the
            due += [HOME_STEP - self.wall() % HOME_STEP, self.glance_at + GLANCE_EVERY - now]   # second turns; and
            if self.art_rect is not None and self.art().animated:                               # its art's next
                due.append(self.art_next - now)                                                 # frame)
        if self.bars_live() != self.bars.wanted:       # (just on the screen, or just off it: listened to, or not, now)
            due.append(0.0)
        elif self.bars_box() is not None and self.bars.moving(now):
            due.append(self.bars_next - now)
        elif self.bars.wanted:                         # (listened to, and nothing heard yet: looked at again soon)
            due.append(0.25)
        return max(0.01, min(due))

    # -- what's playing, and this Pi's numbers: as lines of pieces, for a panel or a screen of their own --
    def now_head(self, w, full=False):
        """What's playing, w cells wide: its name, and what it's from. full: on a screen of its own (a long name over
        two lines; nothing playing: what to do about that)."""
        p = self.playing()
        if not p:
            more = wrap("Pick a song in Music, or a station in Radio.", w) if full else []
            return [[("nothing playing", "dim")]] + ([[]] + [[(part, "dim")] for part in more] if more else [])
        name = clean(p.get("song") or p.get("title") or "")
        parts = wrap(name, w)
        lines = [[(part, "bold")] for part in ([parts[0], " ".join(parts[1:])][:len(parts)] if full else [name])]
        under = p.get("title") if p.get("song") and p.get("song") != p.get("title") else p.get("sub")
        if not under and p.get("kind") == "audio" and str(p.get("src") or "").startswith("/"):
            under = os.path.dirname(p["src"])          # (a song of yours: the folder it's in)
            if under.startswith(self.home + "/"):
                under = "~" + under[len(self.home):]
        return lines + ([[(clean(under), "dim")]] if under else [])

    def now_foot(self, w):
        """...how far in it is (a bar, where it's known how long it is), and whether it's playing; nothing, with
        nothing playing."""
        p = self.playing()
        if not p:
            return []
        pos, length = self.pos(), p.get("length") or 0
        if length:
            times = f"  {clock(pos)} / {clock(length)}"
            on, off = bar_parts(pos / length * 100, max(6, w - width(times)))
            how = [(on, "plain"), (off, "dim"), (times, "plain")]
        elif p.get("kind") == "radio":
            how = [("live", "accent"), ("  " + clock(pos), "dim")]
        else:
            how = [(clock(pos), "plain")]
        vol = (self.state or {}).get("volume")
        return [how, [("paused", "warn") if p.get("paused") else ("playing", "plain")]
                + ([(f"   volume {vol}", "dim")] if vol is not None else [])]

    def nums(self):
        """This Pi's numbers, as media mode last said them ({} till it has)."""
        return ((self.screens["system"].got or {}).get("nums")) or {}

    def sys_bars(self, w):
        """How busy this Pi's CPU is, and how full its memory and its storage are: a bar each, w cells wide."""
        n, lines = self.nums(), []
        if not n:
            return lines
        busy, thin = n.get("busy"), w < 36             # (a narrow one: how full, not how much of how much)
        said = f"{busy:4.0f}%" if busy is not None else f"{G['ell']:>5}"
        lines.append(bar_line("cpu", 4, busy or 0, w, said if thin else " " * 15 + said))
        for name, pair in (("ram", n.get("mem")), ("disk", n.get("disk"))):
            if pair and pair[-1]:
                used, total = pair[0], pair[-1]
                pct = used / total * 100
                lines.append(bar_line(name, 4, pct, w, f"{pct:4.0f}%" if thin else
                                      f"{size_of(used):>6} / {size_of(total):<6}{pct:4.0f}%"))
        return lines

    # -- the first screen: this machine at a glance. Each panel: (its heading, what's said beside it, its lines); h:
    #    the rows it's to fill (the one in its column that takes up the room), or None --
    def art(self):
        name, kind = ARTS[self.art_i % len(ARTS)]
        if name not in self.arts:
            self.arts[name] = kind()
        return self.arts[name]

    def art_step(self, by=1):
        """The next art (g), or the one before: kept for the next time this is started."""
        self.art_i = (self.art_i + by) % len(ARTS)
        self.prefs["art"] = ARTS[self.art_i][0]
        if self.prefs_file:
            prefs_keep(self.prefs_file, self.prefs)
        self.say("art: " + ARTS[self.art_i][0])

    def hist_chart(self, vals, w, h, vmax, top, bottom=""):
        """A graph of the last while, h rows tall: what its top stands for beside its first row, its foot's its last."""
        return [[(f"{top if i == 0 else bottom if i == h - 1 else '':>5} ", "dim"), (row, "chart")]
                for i, row in enumerate(chart(vals, w - 6, h, vmax=vmax))]

    def p_cpu(self, w, h):
        m, full, aw = self.machine, w, 0
        if h is not None and w >= 60 and h >= 6:       # (wide and short: the art beside the numbers, as big as the
            aw = max(20, min(w // 2, int(h * 2.4)))    #  panel's tall, not under them)
            w = full - aw - 2
        lines = [bar_line("all", 4, m.total, w, f"{m.total:3.0f}%")]
        groups = [[("load ", "dim"), ("%.2f %.2f %.2f" % tuple(m.load), "plain")]]
        if m.freq:
            groups.append([("freq ", "dim"), (f"{m.freq:.2f} GHz", "plain")])
        if m.temp is not None:
            groups.append([("temp ", "dim"), (f"{m.temp:.0f}{G['deg']}C", "warn" if m.temp >= 80 else "chart")])
        power = getattr(m.feeds.get("pi"), "data", None)
        if power:
            groups.append([("power ", "dim"), (str(power[0]), "warn" if power[1] else "plain")])
        line, used = [], 0                             # (as many of those to a row as fit)
        for g in groups:
            size = sum(width(text) for text, _ in g)
            if line and used + 3 + size > w:
                lines.append(line)
                line, used = [], 0
            if line:
                line.append(("   ", "plain"))
                used += 3
            line += g
            used += size
        lines.append(line)
        n = 0 if full < 40 else len(m.cores)           # (a narrow column: room for the art, not for each core)
        if 1 < n <= 16:
            per = 4 if w >= 76 else 2 if w >= 38 else 1
            for i in range(0, n, per):
                row = []
                for j in range(i, min(n, i + per)):
                    on, off = bar_parts(m.cores[j], w // per - 10)
                    row += [(f"{j:>2} ", "dim"), (on, "warn" if m.cores[j] >= 90 else "chart"), (off, "dim"),
                            (f" {m.cores[j]:3.0f}%  ", "plain")]
                lines.append(row)
        elif n > 16:                                   # (a great many: a little graph of them all)
            spaced = 2 * n - 1 <= w - 6
            for k, row in enumerate(chart(m.cores, n, 2, vmax=100, floor=True)):
                lines.append([(f"{(f'{n:>3} ' if k == 0 else 'cpus'):>5} ", "dim"),
                              (" ".join(row) if spaced else row, "chart")])
        if aw:
            self.art_req = ("beside", aw, h)
            room = h - len(lines) - 1
            if room >= 2:                              # (room under the numbers: how busy it's been)
                lines += [[]] + self.hist_chart(m.hist, w, room, 100, "100%", "0%")
            return "CPU", m.model, lines
        room = 4 if h is None else h - len(lines) - 1
        if room >= 3:
            self.art_req = (len(lines) + 1, room)      # (rows left empty here: the art's drawn in them)
            lines += [[] for _ in range(room + 1)]
        elif room >= 1:
            lines += [[]] + self.hist_chart(m.hist, w, room, 100, "100%", "0%")
        return "CPU", m.model, lines

    def p_mem(self, w, h):
        total, used, swap, swapped = self.machine.mem
        pct = used / total * 100 if total else 0
        lines = [bar_line("ram", 4, pct, w, f"{size_of(used):>6} / {size_of(total):<6}{pct:4.0f}%")]
        if swap:
            pct = swapped / swap * 100
            lines.append(bar_line("swap", 4, pct, w, f"{size_of(swapped):>6} / {size_of(swap):<6}{pct:4.0f}%"))
        return "Memory", f"{size_of(total - used)} available", lines

    def p_disk(self, w, h):
        m, thin = self.machine, w < 46                 # (thin: a small screen's column)
        lw = min(9 if thin else 12, max([len(d[0]) for d in m.disks] + [4]))
        lines = []
        for mnt, used, size, pct in m.disks:
            label = mnt if len(mnt) <= lw else G["ell"] + mnt[-(lw - len(G["ell"])):]
            lines.append(bar_line(label, lw, pct, w, f"{size_of(size):>5}{pct:4.0f}%" if thin else
                                  f"{size_of(used):>6} / {size_of(size):<6}{pct:4.0f}%"))
        lines.append([("io  " if thin else f"{'io':<{lw}} ", "dim"), ("read ", "dim"),
                      (size_of(m.io[0]) + "/s", "plain"), ("  write " if thin else "   write ", "dim"),
                      (size_of(m.io[1]) + "/s", "plain")])
        return "Disks", "", lines

    def p_net(self, w, h):
        m, thin = self.machine, w < 46
        lw = max([len(i[0]) for i in m.ifaces] + [3])
        rw, sp = (7, " ") if thin else (8, "  ")
        lines = []
        for name, ip, rx, tx, dbm in m.ifaces:
            line = [(f"{name:<{lw}}{sp}", "dim"), (f"{ip or G['dash']:<15}", "plain"), (sp + G["down"], "dim"),
                    (f"{size_of(rx) + '/s':>{rw}}", "plain"), (sp + G["up"], "dim"),
                    (f"{size_of(tx) + '/s':>{rw}}", "plain")]
            if dbm is not None and sum(width(text) for text, _ in line) + 9 <= w:
                line.append((f"  {dbm:.0f} dBm", "dim"))
            lines.append(line)
        if not m.ifaces:
            lines.append([("no active interfaces", "dim")])
        room = None if h is None else h - len(lines) - 1
        for name, hist in (("in", m.hist_rx), ("out", m.hist_tx)):
            seen = list(hist)[-(w - 6):]
            most = max(seen or [0])
            if room is not None and room >= 5:         # (room for it: each a graph a few rows tall, its top said)
                lines += [[]] + self.hist_chart(hist, w, (room - 1) // 2, most or 1, size_of(most), name)
            else:
                rows = chart(seen, w - 6, 1, vmax=most or 1)
                lines += ([[]] if name == "in" else []) + [[(f"{name:>5} ", "dim"), (rows[0] if rows else "", "chart")]]
        return "Network", f"{G['down']}{size_of(m.rx)}/s   {G['up']}{size_of(m.tx)}/s", lines

    def p_gpu(self, w, h):
        feed = self.machine.feeds["gpu"]
        if not feed.data:
            return "GPU", "", [[(feed.error or "loading" + G["ell"], "dim")]]
        lines, watts = [], 0.0
        for g in feed.data:
            right = [f"{g['temp']:.0f}{G['deg']}C"] if g["temp"] is not None else []
            if g["pw"] is not None:
                watts += g["pw"]
                right.append(f"{g['pw']:.0f}/{g['pl']:.0f} W" if g["pl"] else f"{g['pw']:.0f} W")
            said = "   ".join(right)
            lines.append([(f"{g['i']}  ", "dim"), (g["name"], "plain"),
                          (" " * max(1, w - width(f"{g['i']}  {g['name']}") - width(said)), "plain"),
                          (said, "warn" if g["temp"] is not None and g["temp"] >= 85 else "dim")])
            util = g["util"] or 0
            mem = g["mu"] / g["mt"] * 100 if g["mu"] is not None and g["mt"] else 0
            much = f" {g['mu'] / 1024:.1f}/{g['mt'] / 1024:.0f}G" if g["mt"] and g["mu"] is not None else ""
            bw = max(4, (w - 8 - 5 - 7 - len(much)) // 2)
            (u_on, u_off), (m_on, m_off) = bar_parts(util, bw), bar_parts(mem, bw)
            lines.append([("   util ", "dim"), (u_on, "chart"), (u_off, "dim"), (f" {util:3.0f}%", "plain"),
                          ("   mem ", "dim"), (m_on, "warn" if mem >= 95 else "chart"), (m_off, "dim"),
                          (much, "plain")])
        return "GPU", f"{watts:.0f} W total" if watts else "", lines

    def hour_of(self, hhmm):
        """A time of day as media mode says it (06:32), as this Pietato's clock is set: 6:32 am, or as it is."""
        try:
            h, m = (int(x) for x in str(hhmm).split(":")[:2])
        except ValueError:
            return str(hhmm)
        return f"{h:02}:{m:02}" if self.h24 else f"{h % 12 or 12}:{m:02} {'am' if h < 12 else 'pm'}"

    def p_weather(self, w, h):
        g, deg = self.glance["weather"], G["deg"]

        def n0(v):
            return G["dash"] if not isinstance(v, (int, float)) else f"{v:.0f}"
        if not isinstance(g.get("temp"), (int, float)):   # (no town set, or none had yet: said)
            return "Weather", str(g.get("place") or ""), [[(str(g.get("error") or "loading" + G["ell"]), "dim")]]
        lines = [[(f"{n0(g['temp'])}{deg}{g.get('unit') or ''}", "bold"), ("  " + str(g.get("words") or ""), "plain")],
                 [("feels ", "dim"), (n0(g.get("feels")) + deg, "plain"), ("   humidity ", "dim"),
                  (n0(g.get("humidity")) + "%", "plain"), ("   wind ", "dim"),
                  (f"{n0(g.get('wind'))} {g.get('wunit') or ''} {g.get('wdir') or ''}".rstrip(), "plain")]]
        if g.get("sunrise") and g.get("sunset"):
            lines.append([("sunrise ", "dim"), (self.hour_of(g["sunrise"]), "plain"), ("   sunset ", "dim"),
                          (self.hour_of(g["sunset"]), "plain")])
        ahead = [v for v in g.get("hours") or [] if isinstance(v, (int, float))]
        if len(ahead) > 1:
            label, ends_ = f"next {len(ahead)}h ", f"  {min(ahead):.0f}{deg}{G['to']}{max(ahead):.0f}{deg}"
            sw = max(0, min(len(ahead), w - len(label) - width(ends_)))
            row = chart(resample(ahead, sw), sw, 1, vmin=min(ahead), vmax=max(ahead), floor=True)
            lines.append([(label, "dim"), (row[0] if row else "", "chart"), (ends_, "dim")])
        days = [d for d in g.get("days") or [] if isinstance(d, (list, tuple)) and len(d) >= 5][:5]
        if days:
            lines += [[], [(f"{'':<6}{'hi':>5}{'lo':>5}{'rain':>6}", "dim")]]
        for i, (day, words, hi, lo, rain) in enumerate(days):
            try:
                name = "Today" if i == 0 else datetime.date.fromisoformat(str(day)).strftime("%a")
            except ValueError:
                name = str(day)
            lines.append([(f"{name:<6}", "dim"), (f"{n0(hi) + deg:>5}", "plain"), (f"{n0(lo) + deg:>5}", "dim"),
                          (f"{(n0(rain) + '%' if isinstance(rain, (int, float)) else ''):>6}", "dim"),
                          ("   " + str(words or ""), "plain")])
        return "Weather", str(g.get("place") or "") + (" (stale)" if g.get("error") else ""), lines

    def p_markets(self, w, h):
        rows = [r for r in self.glance["markets"] if isinstance(r, dict) and r.get("label")]
        lw = min(10, max([len(str(r["label"])) for r in rows] + [3]))
        lines, newest = [], None
        for r in rows:
            name, price, by = str(r["label"])[:lw], r.get("price"), r.get("change")
            if not isinstance(price, (int, float)):
                lines.append([(f"{name:<{lw}}", "bold"), ("   " + ("unavailable" if r.get("tried") else
                                                                   "loading" + G["ell"]), "dim")])
                continue
            if isinstance(r.get("at"), (int, float)):
                newest = max(newest or 0, r["at"])
            way = "plain" if not isinstance(by, (int, float)) else "down" if by < 0 else "up"
            moved = "" if way == "plain" else (G["rise"] if by >= 0 else G["fall"]) + f"{abs(by):.2f}%"
            line = [(f"{name:<{lw}}", "bold"), (f"{price_of(price):>13}", "plain"), (f"{moved:>10}", way)]
            hist = [v for v in r.get("hist") or [] if isinstance(v, (int, float))]
            sw = w - lw - 13 - 10 - 3
            if sw >= 6 and len(hist) > 1:
                row = chart(resample(hist, sw), sw, 1, vmin=min(hist), vmax=max(hist), floor=True)
                line += [("   ", "plain"), (row[0], "dim" if way == "plain" else way)]
            lines.append(line)
        when = ""
        if newest:
            t = time.localtime(newest)
            when = "as of " + self.hour_of(f"{t.tm_hour}:{t.tm_min}")
        return "Markets", when, lines

    def p_procs(self, w, h):
        m, by, thin = self.machine, 2 if self.sort == "cpu" else 3, w < 46   # (thin: no room for whose each is)
        rows = sorted(m.procs, key=lambda r: (r[by], r[3]), reverse=True)
        total = m.mem[0] or 1
        lines = [[(f"{'PID':>7}" if thin else f"{'PID':>7}  {'USER':<9}", "dim"),
                  (f"{'CPU%':>6}", "plain" if by == 2 else "dim"), (f"{'MEM%':>6}", "plain" if by == 3 else "dim"),
                  (f"{'RSS':>7}  COMMAND", "dim")]]
        for pid, comm, cpu, rss, uid, start in rows[:10 if h is None else max(0, h - 1)]:
            lines.append([(f"{pid:>7}" if thin else f"{pid:>7}  {clip(m.user(uid), 9):<9}", "dim"),
                          (f"{cpu:>6.1f}{rss / total * 100:>6.1f}{size_of(rss):>7}  ", "plain"),
                          (m.cmd(pid, start, comm), "plain")])
        return "Processes", f"{len(rows)} running, by {self.sort}", lines

    def has(self, name):
        """A panel has something to show: an NVIDIA card's, where there's one; the weather and the prices, once
        media mode's said them (one from before it did, or one that's away: neither's shown)."""
        if name == "gpu":
            return "gpu" in self.machine.feeds
        if name in ("weather", "markets"):
            return isinstance(self.glance, dict) and bool(self.glance.get(name))
        return True

    def draw_home(self, c, y0, h, cols):
        """The first screen's panels, in columns: three in a very wide terminal, two in a wide one (or one that has
        the weather or prices to show: a GPi Case's gets the same two, narrower), and in a narrower one a page at a
        time (left and right). In each column one panel (starred) takes up the room the others leave."""
        self.mach()
        two = cols >= TWO_COLS and (self.has("weather") or self.has("markets"))
        self.npages = 1
        if cols >= THREE_COLS:
            layout = [["cpu*", "mem", "disk"], ["net*", "gpu"], ["weather", "markets", "procs*"]]
        elif cols >= WIDE or two:
            layout = [["cpu*", "mem", "disk", "gpu"], ["weather", "markets", "net", "procs*"]]
        else:
            pages = [p for p in (["cpu*", "mem", "disk"], ["weather", "markets", "net*"], ["gpu", "procs*"])
                     if any(self.has(n.rstrip("*")) for n in p)]
            self.npages = len(pages)
            self.page %= self.npages
            layout = [pages[self.page]]
        gap = 3
        widths = [(cols - gap * (len(layout) - 1)) // len(layout)] * len(layout)
        if cols < WIDE and len(layout) == 2:           # (the right-hand one as wide as the weather wants)
            widths[1] = min(cols - gap - 28, max(44, int(cols * 0.55)))
            widths[0] = cols - gap - widths[1]
        self.art_req = self.art_rect = None
        self.procs_on = False
        for k, column in enumerate(layout):
            x = sum(widths[:k]) + gap * k
            w = widths[k] if k < len(layout) - 1 else cols - x
            names = [n for n in column if self.has(n.rstrip("*"))]
            grows = next((n for n in names if n.endswith("*")), None)
            out = {n: getattr(self, "p_" + n)(w, None) for n in names if n != grows}
            if grows:
                used = sum(1 + len(v[2]) for v in out.values()) + len(names) - 1
                out[grows] = getattr(self, "p_" + grows[:-1])(w, max(1, h - used - 1))
            y = y0
            for n in names:
                if y >= y0 + h:
                    break
                title, note, lines = out[n]
                rule(c, y, x, w, title, note)
                y += 1
                if n == "cpu*" and self.art_req:
                    if self.art_req[0] == "beside":    # (at the right of the panel)
                        rect = (y, x + w - self.art_req[1], self.art_req[1], min(self.art_req[2], y0 + h - y))
                    else:                              # (in the rows left empty under its numbers)
                        at = y + self.art_req[0]
                        rect = (at, x, w, min(self.art_req[1], y0 + h - at))
                    self.art_rect = rect if rect[3] >= 3 else None
                if n == "procs*":
                    self.procs_on = True
                for line in lines:
                    if y >= y0 + h:
                        break
                    segs(c, y, x, w, line)
                    y += 1
                y += 1

    def draw_art(self, c):
        """The art a frame on, in its room: the faintest of the letters it's drawn with dim, the strongest bold."""
        if self.art_rect is None:
            return
        y, x, w, h = self.art_rect
        art, now = self.art(), self.clock()
        art.advance(min(0.5, max(0.0, now - self.art_at)), self.machine.total)
        self.art_at = now
        look = self.art_looks.get(art.RAMP)
        if look is None:
            n = len(art.RAMP)
            look = {ch: "dim" if k < n * 0.35 else "title" if k >= n * 0.8 else "chart"
                    for k, ch in enumerate(art.RAMP)}
            look.update({ch: "title" for ch in getattr(art, "BRIGHT", "")})
            look[" "] = "plain"
            self.art_looks[art.RAMP] = look
        for i, row in enumerate(art.render(w, h)[:h]):
            at = x
            for style, run in itertools.groupby(row[:w], look.get):
                text = "".join(run)
                c.raw(y + i, at, text, style or "plain")
                at += len(text)

    # -- drawn --
    def hints(self):
        """What the keys do, for the last line: the dashboard's, or the app's; and q only where it isn't a letter."""
        s = self.app()
        if s is None:
            return ([("enter", "menu")] + ([("left/right", "page")] if self.npages > 1 else [])
                    + [("tab", "now playing")] + ([("space", "pause")] if self.playing() else [])
                    + [("g", "art"), ("s", "sort"), ("q", "quit")])
        tab = [] if isinstance(s, NowScreen) else [("tab", "now playing")]
        if s.typing is not None:                       # (a line being typed)
            if s.typing_for[0] != "find":
                return [("enter", s.typed[0]), ("esc", s.typed[1])] + tab
            return [h for h in s.hints()[:1] if h[0] == "enter"] + [("esc", "back")] + tab
        return s.hints() + tab + ([] if isinstance(s, BotScreen) else [("q", "quit")])

    def draw(self):
        c = self.c
        self.dirty = self.bars_due = False
        cols, rows = c.size()
        c.clear()
        if cols < LEAST[0] or rows < LEAST[1]:
            c.put(0, 0, clip("Pietato needs a bigger terminal", cols), "plain")
            return c.show()
        self.body_h = body = rows - 4
        s = self.app()
        y = rows - 1
        p = self.playing()
        long = self.asking is not None and width(self.asking[0]) > cols - 24
        if s is None:
            self.draw_top(c, cols)
        else:                                          # (an app: its name, a line across, and where in it you are)
            rule(c, 0, 0, cols, self.bot_name if isinstance(s, BotScreen) else s.name, s.heading())
        self.art_rect = None if s is not None or self.away else self.art_rect
        if self.away:
            c.put(2, 2, clip(self.away, cols - 4), "dim" if self.away == NOT_YET else "warn")
            c.put(3, 2, clip("It's asked again every couple of seconds.", cols - 4), "dim")
        elif s is None:                                # (the first screen: down to the last line, or to the one
            self.draw_home(c, 2, body + (0 if p or long else 1), cols)   # over it that says what's playing)
            self.draw_art(c)
            self.art_next = self.clock() + 1.0 / ART_FPS
        else:                                          # (no wider than reads well: what's beside a name, not a
            s.draw(c, 0, 2, min(cols, BODY_MOST), body)   # monitor's width away from it)
        # the last two lines: what's playing; and a question, something said, or what the keys do
        if long:                                       # (a long question: on a line of its own, its keys under it)
            c.put(y - 1, 0, clip(self.asking[0], cols), "bold")
        elif p and not isinstance(s, NowScreen):
            mark = "paused: " if p.get("paused") else G["play"] + " "
            c.put(y - 1, 2 if s is not None else 0,
                  clip(f"{mark}{clean(p.get('song') or p.get('title') or '')}  {clock(self.pos())}", cols - 4), "plain")
        paged = f"page {self.page + 1}/{self.npages}" if s is None and self.npages > 1 and not self.away else ""
        if self.asking is not None:
            x = 0 if long else segs(c, y, 0, cols, [(self.asking[0], "bold")]) + 3
            self.keys_line(c, y, x, [("enter", "yes"), ("esc", "no")], cols)
        elif self.note[0]:
            c.put(y, 0, clip(self.note[0], cols - (len(paged) + 2 if paged else 0)),
                  "warn" if self.note[2] == "warn" else "plain")
        else:
            self.keys_line(c, y, 0, self.hints(), cols - (len(paged) + 2 if paged else 0))
        if paged:                                      # (a narrow terminal: which of its pages this is)
            c.put(y, cols - len(paged), paged, "dim")
        if self.menu is not None:
            self.draw_menu(c, cols, rows)
        c.show()

    def draw_top(self, c, cols):
        """The first screen's first line: whose this is (the accent's), what it runs and how long it's been up; at
        its right, a handheld's battery, the day and the time (in a narrow terminal: as much of those as leaves room
        for its name)."""
        m = self.machine
        t = time.localtime(self.wall())
        hour = time.strftime("%H:%M:%S", t) if self.h24 else time.strftime("%I:%M:%S %p", t).lstrip("0")
        day = [(f"{time.strftime('%a %b', t)} {t.tm_mday}   ", "bold")]
        bat = m.battery if m is not None else None     # (red once it's low, and not charging)
        power = [("battery ", "dim"), (f"{bat[0]}%", "warn" if bat[0] <= 15 and not bat[1] else "bold"),
                 (" " + bat[1] if bat[1] else "", "dim"), ("   ", "plain")] if bat else []
        for right in (power + day, power, day, []):
            right = right + [(hour, "bold")]
            took = sum(width(text) for text, _ in right)
            if width(self.name) + 2 + took <= cols:
                break
        room = cols - took - 2
        named = clip(self.name, room)
        said = [m.os, m.kernel, "up " + lasted(m.up)] if m is not None else []
        for some in (said, said[:1] + said[2:], said[:1], []):   # (all of the rest, if it fits whole: else without
            rest = "".join(G["sep"] + words for words in some)   #  its kernel, then without how long it's been up)
            if width(named) + width(rest) <= room:
                break
        segs(c, 0, 0, room, [(named, "accent"), (rest, "dim")])
        segs(c, 0, cols - took, took, right)

    def menu_note(self, what):
        """What's said beside one of the menu's apps."""
        p = self.playing()
        if what == "now" and p:
            return clip(("paused: " if p.get("paused") else G["play"] + " ") + clean(p.get("song") or p["title"]), 22)
        return ""

    def draw_menu(self, c, cols, rows):
        """The menu, in a box over what's there: the apps, a mark on the one it's on; what its keys do, in its
        last line."""
        items = [(a[1], self.menu_note(a[0])) if a else None for a in APPS]
        roomy = len(items) + 4 <= rows - 2             # (a short terminal: no gaps in it)
        shown = [(k, it) for k, it in enumerate(items) if it is not None or roomy]
        shown = ([(None, None)] + shown + [(None, None)]) if roomy else shown
        bw = MENU_W if cols - MENU_W >= 2 * MENU_EDGE else cols   # (a narrow terminal: right across it, no slivers
                                                                  #  of what's under it at its sides)
        y0, x0 = max(0, (rows - len(shown) - 2) // 2), max(0, (cols - bw) // 2)
        title, hint = " Launch ", " enter open   esc back "
        segs(c, y0, x0, bw, [(G["tl"] + G["hz"], "dim"), (title, "title"),
                             (G["hz"] * (bw - width(title) - 3) + G["tr"], "dim")])
        for i, (k, it) in enumerate(shown):
            y = y0 + 1 + i
            c.put(y, x0, G["vt"], "dim")
            c.put(y, x0 + 1, "", "plain", bw - 2)
            c.put(y, x0 + bw - 1, G["vt"], "dim")
            if it is not None:
                note = clip(it[1], max(0, bw - 10 - width(it[0])))   # (what's beside it: in the room its name leaves)
                c.put(y, x0 + 3, G["sel"] if k == self.menu else "", "mark")
                c.put(y, x0 + 5, clip(it[0], bw - 8), "bold" if k == self.menu else "plain")
                c.put(y, x0 + bw - 3 - width(note), note, "dim")
        segs(c, y0 + len(shown) + 1, x0, bw, [(G["bl"] + G["hz"], "dim"), (hint, "dim"),
                                              (G["hz"] * max(0, bw - width(hint) - 3) + G["br"], "dim")])

    def keys_line(self, c, y, x, hints, cols):
        """What the keys do, along a line (dim): closer together if that gets them all on, and those that still
        don't fit left off its end."""
        need = sum(width(key) + 1 + width(what) for key, what in hints)
        gap = 3 if x + need + 3 * (len(hints) - 1) <= cols - 1 else 2
        for key, what in hints:
            if x + width(key) + 1 + width(what) > cols - 1:
                break
            c.put(y, x, f"{key} {what}", "dim")
            x += width(key) + 1 + width(what) + gap


# ---- started ---------------------------------------------------------------------------------------------------------
def pietato_home(key_file=CONTROL_KEY):
    """Whose Pietato this is: the home folder of the one its key's kept for (media mode plays what's in there), or
    yours."""
    try:
        return pwd.getpwuid(os.stat(key_file).st_uid).pw_dir
    except (OSError, KeyError):
        return os.path.expanduser("~")


def starts_here(state_file=STATE_FILE):
    """Settings > At start-up is Terminal UI (read from where the settings are kept: before media mode's up, too)."""
    try:
        with open(state_file) as f:
            got = json.load(f).get("settings") or {}
    except (OSError, ValueError, AttributeError):
        return False
    return isinstance(got, dict) and got.get("start") == TERMINAL_UI


def under_fbterm(pid=None, proc="/proc"):
    """This is in fbterm (a handheld's terminal on its screen, where its kernel has no console of its own there):
    fbterm is somewhere up the line of programs that started it."""
    pid = os.getppid() if pid is None else pid
    for _ in range(12):
        try:
            with open(f"{proc}/{pid}/comm") as f:
                if f.read().strip() == "fbterm":
                    return True
            with open(f"{proc}/{pid}/stat") as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            return False
        if pid <= 1:
            return False
    return False


def has_terminfo(name, dirs=None):
    """This machine has notes on a terminal by that name (curses can be told it's one)."""
    dirs = dirs or [os.environ.get("TERMINFO", ""), os.path.expanduser("~/.terminfo"), "/etc/terminfo",
                    "/lib/terminfo", "/usr/share/terminfo", "/usr/lib/terminfo"]
    return any(d and (os.path.exists(os.path.join(d, name[0], name))
                      or os.path.exists(os.path.join(d, f"{ord(name[0]):x}", name))) for d in dirs)


def on_console(fd=0, fbterm=False):
    """This is on the machine's own screen: the first console's terminal, or fbterm (which is only ever there)."""
    if fbterm:
        return True
    try:
        return os.ttyname(fd) == "/dev/tty1"
    except (OSError, AttributeError):
        return False


def console_font(fd=0):
    """The characters the Linux console's typeface has (it can show no others: each comes out as a blob), or None
    where this isn't the Linux console, or it won't say. (Its font's map: GIO_UNIMAP.)"""
    try:
        import ctypes
        import fcntl

        class Pair(ctypes.Structure):
            _fields_ = [("unicode", ctypes.c_ushort), ("fontpos", ctypes.c_ushort)]

        class Map(ctypes.Structure):
            _fields_ = [("count", ctypes.c_ushort), ("entries", ctypes.POINTER(Pair))]

        pairs = (Pair * 8192)()
        table = Map(8192, ctypes.cast(pairs, ctypes.POINTER(Pair)))
        fcntl.ioctl(fd, 0x4B66, table)                 # GIO_UNIMAP
        return {pairs[i].unicode for i in range(table.count)} or None
    except (OSError, ImportError, ValueError, TypeError):
        return None


def marks_for(encoding, have=None, console=False):
    """The marks a screen can draw. All of them (FINE), in a terminal that's in UTF-8. On the Pi's own console
    (console; have: the characters its typeface has), each one it has, and a plainer one for each it hasn't. ASCII
    alone where it isn't UTF-8, or on a console that won't say what it has."""
    if "utf" not in (encoding or "").lower().replace("-", "") or (console and have is None):
        return dict(ASCII)
    if have is None:
        return dict(FINE)

    def can(text):
        return all(ord(ch) < 128 or ord(ch) in have for ch in text)
    marks = {k: v if can(v) else ASCII[k] for k, v in FINE.items()}
    if marks["on"] == ASCII["on"] and can("█"):        # (no heavy line: a bar of blocks, before one of #s)
        marks["on"] = "█"
    full, half = "█" if can("█") else "#", "▄" if can("▄") else None   # (the bars' cells: each eighth it has; for
    marks["levels"] = "".join(ch if can(ch) else full if k >= 6 else (half or ASCII["levels"][k]) if k >= 3 else " "
                              for k, ch in enumerate(FINE["levels"]))  # the rest, the nearest of a half and a whole)
    marks["cap"] = next((ch for ch in (FINE["cap"], "▀") if can(ch)), ASCII["cap"])
    return marks


def use_marks(marks, have=None, encoding=""):
    """Drawn with these marks from here on. And words from elsewhere (a song's name, what the Bot says) have theirs
    written with ones the screen has: three dots for an ellipsis, a straight quote for a curly one. Which it has:
    have, the characters a console's typeface has; with none said, all of them if the marks are FINE, ASCII alone if
    they aren't. encoding: what the screen's in, where that isn't UTF-8: any other character it can't show is a ?."""
    G.clear()
    G.update(marks)
    PLAIN.clear()
    PLAIN.encoding = "" if "utf" in (encoding or "utf").lower().replace("-", "") else encoding
    if have is not None:
        PLAIN.update(str.maketrans({k: v for k, v in TYPESET.items() if ord(k) not in have}))
    elif marks != FINE:
        PLAIN.update(str.maketrans(TYPESET))


def run(scr, curses, pi, home, state_file, prefs=None, machine=None):
    names = key_names(curses)
    curses.raw()                                       # (Ctrl+C a key like any other: a controller's Y, in the Pi's
    curses.noecho()                                    #  terminal, and it's asked first, as q is)
    scr.keypad(True)
    scr.idlok(False)                                   # (drawn over as it changes: no lines or letters put in or
    scr.idcok(False)                                   #  taken out by the terminal, which some do badly. curses may
                                                       #  still scroll a few of its lines, which they all do well)
    try:
        curses.curs_set(0)                             # (no cursor of the terminal's own, blinking: where a letter
        seen = False                                   #  goes next is drawn)
    except curses.error:                               # (a terminal that can't put its cursor out of sight: kept in
        seen = True                                    #  the corner, out of the way)
    app = App(pi, Canvas(scr, curses, seen), home, state_file=state_file, prefs=prefs, machine=machine)
    while not app.done:
        app.tick()
        if app.dirty:
            app.draw()
        elif app.bars_due or app.art_due:
            app.frame()
        wait = app.wait()
        scr.timeout(max(1, int(wait * 1000)))
        asked = time.monotonic()
        try:
            got = scr.get_wch()
        except curses.error:                           # (nothing typed this while; or, told so at once, the terminal's
            if time.monotonic() - asked < wait / 2 and not os.isatty(sys.stdin.fileno()):   # gone, an SSH that
                break                                  # dropped with no word of it: this goes too, not round and round)
            continue
        app.key(key_of(got, names))
    return app.again


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-h", "--help"):
        print("pietato: Pietato's apps as text menus, in this terminal.\n"
              "  pietato             start it\n"
              "  pietato --at-start  start it only if Settings > At start-up is Terminal UI")
        return 0
    state_file = os.environ.get("PIETATO_STATE") or STATE_FILE
    if argv == ["--at-start"]:
        if not starts_here(state_file):
            return 0
    elif argv:
        print("pietato: it takes --at-start, or nothing", file=sys.stderr)
        return 2
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("pietato: this needs a terminal", file=sys.stderr)
        return 1
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:                               # (a language this Pi hasn't got, asked for over SSH from a
        asked = "".join(os.environ.get(k, "") for k in ("LC_ALL", "LC_CTYPE", "LANG"))   # computer set up another
        if "utf" in asked.lower().replace("-", ""):    #  way: its letters at least, if it says they're UTF-8)
            try:
                locale.setlocale(locale.LC_CTYPE, "C.UTF-8")
            except locale.Error:
                pass
    try:
        charset = locale.nl_langinfo(locale.CODESET)    # (the terminal's own, as curses will have it: not Python's)
    except (AttributeError, locale.Error):
        charset = locale.getpreferredencoding(False)
    where = os.environ.get("PIETATO_CONTROL")
    host, _, port = (where or "").rpartition(":")
    key_file = os.environ.get("PIETATO_KEY") or CONTROL_KEY
    # fbterm (a handheld's terminal, where its kernel has none on the screen) says it's the Linux console, but it draws
    # what that can't: every mark, and 256 colours once curses is told it's fbterm
    fbterm = under_fbterm() if os.environ.get("PIETATO_FBTERM") is None else os.environ["PIETATO_FBTERM"] == "1"
    if fbterm and os.environ.get("TERM") == "linux" and has_terminfo("fbterm"):
        os.environ["TERM"] = "fbterm"
    pi = Pi((host, int(port)) if port.isdigit() and host else CONTROL, key_file,
            console=on_console(sys.stdin.fileno(), fbterm) or os.environ.get("PIETATO_CONSOLE") == "1")
    home = os.environ.get("PIETATO_HOME") or pietato_home(key_file)
    prefs = os.environ.get("PIETATO_PREFS") or os.path.join(   # (what's kept for the next time: yours, in your home)
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "pietato", "terminal.json")
    os.environ.setdefault("ESCDELAY", "50")            # (Esc on its own: taken at once, not after a second)
    import curses
    try:
        try:
            curses.setupterm(os.environ.get("TERM") or "unknown", sys.__stdout__.fileno())
        except curses.error:                           # (a terminal this Pi has no notes on: a newer one's, over SSH.
            os.environ["TERM"] = "xterm-256color"      #  They're nearly all an xterm at heart)
            curses.setupterm("xterm-256color", sys.__stdout__.fileno())
        if not curses.tigetstr("cup"):                 # (one that can't put a letter where it's told to: Emacs's own)
            raise curses.error("it can't put letters where they go")
        have = None if fbterm else console_font(sys.stdin.fileno())   # (the Pi's own console says what its typeface
        console = not fbterm and (have is not None or (os.environ.get("TERM") or "").startswith("linux"))   # has)
        use_marks(marks_for(charset, have, console), have, charset)
        scr = curses.initscr()
    except curses.error as ex:
        print(f"pietato: this terminal ({os.environ.get('TERM', '')}) can't be drawn in: {ex}", file=sys.stderr)
        return 1
    try:
        if hasattr(curses, "set_escdelay"):
            curses.set_escdelay(50)
        proc = os.environ.get("PIETATO_PROC")          # (this machine's numbers read under another folder: the tests')
        again = run(scr, curses, pi, home, state_file, prefs, Machine(root=proc) if proc else None)
    except KeyboardInterrupt:
        again = False
    finally:
        try:
            scr.keypad(False)
            curses.noraw()
            curses.echo()
            curses.endwin()
        except curses.error:
            pass
    if again:                                          # (an update's put a new terminal UI in this one's place: it
        try:                                           #  goes on as that one, in the same terminal, started plainly)
            sys.stdout.flush()
            python = sys.executable or "/usr/bin/python3"
            os.execv(python, [python, CODE])
        except OSError as ex:
            print(f"pietato: the new one couldn't be started ({ex}). Type pietato to start it", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
