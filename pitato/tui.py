#!/usr/bin/env python3
"""Pietato in a terminal: its apps as text menus, for anyone who'd rather stay in the terminal (setup.sh installs it as
the pietato command; Settings > At start-up > Terminal UI starts it on the Pi's own console). It runs on the Pi, in any
terminal there: its console, or one opened over SSH. It asks media mode what the web page asks, through the same door
on this machine only (control.py), so it does nothing media mode doesn't do already: a song or a station picked here
plays on the Pi, and the Pi's in the terminal still. On its own: Python's own curses, nothing to install, run as you.

Its first screen is a dashboard: what's playing, your music, the stations, this Pi's numbers (how busy, how full, how
hot) and the Bot's last words, each a panel under its heading. Enter brings up the menu: Now playing, Music (your
~/Music, by folder), Radio, the Bot (typed to), System and Settings so far. Each has the whole screen, under its name
and a line across; a mark beside the row you're on, another beside what's playing; what the keys do on the last line.
Now playing has the sound as bars, moving with the music as media mode hears it (v hides them).

Keys: Enter opens the menu, and what you're on; the arrows move (right goes in too, left back out); Backspace and Esc
go back; Tab is Now playing, Space pauses, + and - are the volume, n and p the next one and the one before, / looks
for something in a list, q leaves. In the Pi's terminal a controller's buttons are those keys already (the d-pad the
arrows, A Enter, B Backspace, START Esc, X Tab, L and R a page up and down, SELECT q, Y Ctrl+C: asked first, as q is),
so it needs no keyboard."""
import http.client
import json
import locale
import os
import pwd
import queue
import random
import re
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
HOME_EVERY = 5.0                               # ...and at System's numbers and the Bot, for the first screen's panels
PANEL_LEAST = 3                                # lines a panel's list is cut to, at least, to make room for another
MENU_W = 44                                    # cells across the menu's box...
MENU_EDGE = 10                                 # ...and of the screen left at each side of it, or it's right across
TWO_COLS = 70                                  # the first screen's panels side by side, in a terminal this wide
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
        ("settings", "Settings"), None, ("home", "Home screen"), ("quit", "Quit")]   # the menu (None: a gap in it)
# The marks it's drawn with: where you are, what's playing, a bar's two parts, the line beside a heading, what goes
# between a few things said on one line, the menu's box, and Now playing's bars (levels: a cell from empty to full,
# in eighths; cap: the peak over a bar). FINE where the screen has them all; ASCII where it has nothing else; on the
# Pi's own console, each one its typeface has (marks_for).
FINE = {"ell": "…", "sel": "›", "play": "♪", "on": "━", "off": "─", "rule": "─", "sep": "  ·  ",
        "tl": "┌", "tr": "┐", "bl": "└", "br": "┘", "hz": "─", "vt": "│", "levels": " ▁▂▃▄▅▆▇█", "cap": "▔"}
ASCII = {"ell": "...", "sel": ">", "play": "*", "on": "#", "off": ".", "rule": "-", "sep": " | ",
         "tl": "+", "tr": "+", "bl": "+", "br": "+", "hz": "-", "vt": "|", "levels": " ..--==##", "cap": "-"}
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


# ---- text, by how wide it is on the screen ---------------------------------------------------------------------------
def plain(text):
    """text as this terminal can draw it (PLAIN): everywhere text is measured or cut, so it lines up as it's drawn."""
    return text.translate(PLAIN) if PLAIN or PLAIN.encoding else text


def wide(ch):
    """The cells a character takes: 2 (Chinese, Japanese and Korean ones, and the like), 0 (a mark on the one before
    it), else 1."""
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def width(text):
    return sum(wide(ch) for ch in plain(text))


def clean(text):
    """One line of it: a tab, a new line or anything else a terminal acts on, a space."""
    return "".join(" " if unicodedata.category(ch) in ("Cc", "Cs", "Zl", "Zp") else ch for ch in plain(str(text)))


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
    return [(f"{label:<{lw}} ", "dim"), (on, "warn" if pct >= hot else "plain"), (off, "dim"), (" " + suffix, "plain")]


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

    def __init__(self, where=CONTROL, key_file=CONTROL_KEY):
        self.where, self.key_file, self.key = where, key_file, None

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
             "mark": cu.A_BOLD, "warn": cu.A_BOLD, "sel": cu.A_REVERSE}
        try:
            if n >= 256:
                acc = colour_256(rgb)
                dark = sum(rgb) > 300                  # (a light accent: dark letters on it; a dark one: light)
                for k, (fg, bg) in {1: (acc, -1), 2: (16 if dark else 231, acc), 3: (167, -1), 4: (244, -1),
                                    5: (255, -1)}.items():
                    cu.init_pair(k, fg, bg)
                A.update(accent=cu.color_pair(1) | cu.A_BOLD, mark=cu.color_pair(1), sel=cu.color_pair(2),
                         warn=cu.color_pair(3), dim=cu.color_pair(4), title=cu.color_pair(5) | cu.A_BOLD)
            elif n >= 8:
                acc = colour_8(rgb)
                cu.init_pair(1, acc, -1)
                cu.init_pair(2, cu.COLOR_BLACK, acc)
                cu.init_pair(3, cu.COLOR_RED, -1)
                A.update(accent=cu.color_pair(1) | cu.A_BOLD, mark=cu.color_pair(1) | cu.A_BOLD,
                         sel=cu.color_pair(2), warn=cu.color_pair(3) | cu.A_BOLD)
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
            curses.KEY_DC: "del", curses.KEY_BTAB: "tab"}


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
        """The folder it's in, listed again (rel: another of them; "" is ~/Music itself, the dashboard's)."""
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
        """Its first list, asked for again while that's the one it's on (first: whichever it's on, for the
        dashboard)."""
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


# ---- the whole of it -------------------------------------------------------------------------------------------------
class App:
    """The terminal UI. Its first screen is a dashboard: what's playing, your music, the stations, this Pi's numbers
    and the Bot's last words, each a panel under its heading. Enter brings the menu up over it, and an app picked
    there has the whole screen, under a heading of its own. What's playing and what the keys do are on the last two
    lines."""

    def __init__(self, pi, canvas, home, jobs=None, wall=time.time, clock=time.monotonic, state_file=STATE_FILE,
                 prefs=None):
        self.pi, self.c, self.home, self.state_file = pi, canvas, home, state_file
        self.jobs = jobs or Jobs()
        self.wall, self.clock = wall, clock
        self.prefs_file, self.prefs = prefs, prefs_read(prefs) if prefs else {}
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
        else:                                          # (the dashboard: this Pi's numbers and the Bot's words, which
            self.screens["system"].look()              #  it asks for again every so often; your music and the
            self.screens["bot"].look()                 #  stations, as they are when it comes onto the screen)
            self.screens["music"].look("")
            self.screens["radio"].look(first=True)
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
        """What the menu's on, opened: it has the screen (Home screen and Quit do their thing)."""
        what = APPS[self.menu][0]
        self.menu_at, self.menu = self.menu, None
        if what == "quit":
            self.leave()
        elif what == "home":
            self.jobs.run("mode", lambda: self.pi.post("mode", to="media"),
                          lambda got, why: self.say(why or "The home screen's on the Pi's screen. HOME and left "
                                                    "comes back here", "warn" if why else "plain"))
        else:
            self.view, self.was = what, None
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
        elif s is None:                                # (the dashboard: Enter, or a controller's START, for the menu)
            if k in ("enter", "right", "esc", "up", "down"):
                self.menu = self.menu_at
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
        """The bars a frame on: they alone are drawn again, the rest of the screen as it is."""
        self.bars_due = False
        if self.bars_box() is not None:
            self.app().draw_bars(self.c)
            self.c.show()

    def looks_due(self):
        """What's on the screen that changes by itself, and how often each is asked for again: [(the app, seconds)].
        The app that has the screen, if it's one of those; for the dashboard, this Pi's numbers and the Bot."""
        if self.away:
            return []
        s = self.app()
        if s is None:
            return [(self.screens["system"], HOME_EVERY), (self.screens["bot"], HOME_EVERY)]
        return [(s, s.every)] if s.every else []

    def wait(self):
        """Seconds till there's something to do by itself (a key's taken when it comes): an answer on its way, the
        next look at media mode or at what's on the screen, what's said going off the last line, a song's next
        second, the clock's next minute; Now playing's bars' next frame, while they move. Nothing in between:
        sitting there, it takes next to none of the Pi's CPU."""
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

    def sys_notes(self, w):
        """...and the rest in a few words, as many to a line as fit: how hot, how long it's been up, where it is on
        the network."""
        n, groups = self.nums(), []
        if n.get("temp") is not None:
            groups.append([("temp ", "dim"), (f"{n['temp']:.0f}°C", "warn" if n["temp"] >= 80 else "plain")])
        if n.get("up") is not None:
            groups.append([("up ", "dim"), (lasted(n["up"]), "plain")])
        if n.get("ip"):
            groups.append([("ip ", "dim"), (str(n["ip"]), "plain")])
        if n.get("ssid"):
            groups.append([("wifi ", "dim"), (str(n["ssid"]), "plain")]
                          + ([(f" {n['dbm']} dBm", "dim")] if n.get("dbm") is not None else []))
        lines, line, used = [], [], 0
        for g in groups:
            size = sum(width(text) for text, _ in g)
            if line and used + 3 + size > w:
                lines.append(line)
                line, used = [], 0
            line += ([("   ", "plain")] if line else []) + g
            used += size + (3 if used else 0)
        return lines + ([line] if line else [])

    # -- the dashboard's panels: each (its heading, what's said beside it, its lines, how it's cut short) --
    def p_now(self, w):
        p = self.playing()
        kind = {"radio": "radio", "audio": "music"}.get(p["kind"], "on the screen") if p else ""
        return "Now playing", kind, self.now_head(w) + self.now_foot(w), None

    def p_system(self, w):
        got = self.screens["system"].got
        if got is None:
            return "System", "", [[("asking" + G["ell"], "dim")]], None
        lines = self.sys_bars(w) + self.sys_notes(w)
        if not lines:                                  # (a media mode from before it said its numbers: its words)
            named = max([width(r[0]) for r in got.get("rows") or []] or [0])
            lines = [[(f"{clip(what, named):<{named}}  ", "dim"), (much, "warn" if bad else "plain")]
                     for what, much, bad in got.get("rows") or []]
        return "System", str(self.nums().get("board") or ""), lines, None

    def p_list(self, lv, w, kinds):
        """A list's rows of those kinds, as a panel's lines: each one's name, and what's beside it at the right; or
        what the list says while it's empty."""
        rows = [r for r in lv.rows if r.picks() and r.data[0] in kinds]
        if not rows:
            said = lv.status + G["ell"] if lv.status else next((r.text for r in lv.rows if r.kind == "note"), "")
            return [[(said, "dim")]] if said else []
        return [ends(r.text, "dim" if r.faint else "plain", r.right, w) for r in rows]

    def p_music(self, w):
        """Your music: what's in ~/Music, its folders first (the first of it, where there's a lot)."""
        lv = self.screens["music"].levels[0]
        songs = next((r.right for r in lv.rows if r.picks() and r.data[0] == "shuffle"), "")
        return "Music", songs, self.p_list(lv, w, ("folder", "song")) or [[("no music yet", "dim")]], "head"

    def p_radio(self, w):
        """The stations: yours, then Pietato's."""
        lv = self.screens["radio"].levels[0]
        return "Radio", "free stations", self.p_list(lv, w, ("station",)) or [[("no stations", "dim")]], "head"

    def p_bot(self, w):
        """The Bot's last words, and yours to it."""
        bot = self.screens["bot"]
        you = bot.you()
        lead = max(width(you), width(clip(self.bot_name, 10))) + 2
        lines = [[(f"{who:<{lead}}", "dim" if who == you else "mark"), (part, style)]
                 for who, part, style in bot.said_lines(w, lead) if who or part]   # (no gaps between, in a panel)
        return self.bot_name, bot.heading(), lines or [[("say something to it: enter, then Bot", "dim")]], "tail"

    # -- drawn --
    def hints(self):
        """What the keys do, for the last line: the dashboard's, or the app's; and q only where it isn't a letter."""
        s = self.app()
        if s is None:
            return ([("enter", "menu"), ("tab", "now playing")] + ([("space", "pause")] if self.playing() else [])
                    + [("q", "quit")])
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
        if s is None:
            self.draw_top(c, cols)
        else:                                          # (an app: its name, a line across, and where in it you are)
            rule(c, 0, 0, cols, self.bot_name if isinstance(s, BotScreen) else s.name, s.heading())
        if self.away:
            c.put(2, 2, clip(self.away, cols - 4), "dim" if self.away == NOT_YET else "warn")
            c.put(3, 2, clip("It's asked again every couple of seconds.", cols - 4), "dim")
        elif s is None:
            self.draw_home(c, 2, body, cols)
        else:                                          # (no wider than reads well: what's beside a name, not a
            s.draw(c, 0, 2, min(cols, BODY_MOST), body)   # monitor's width away from it)
        # the last two lines: what's playing; and a question, something said, or what the keys do
        y = rows - 1
        p = self.playing()
        long = self.asking is not None and width(self.asking[0]) > cols - 24
        if long:                                       # (a long question: on a line of its own, its keys under it)
            c.put(y - 1, 0, clip(self.asking[0], cols), "bold")
        elif p and s is not None and not isinstance(s, NowScreen):
            mark = "paused: " if p.get("paused") else G["play"] + " "
            c.put(y - 1, 2, clip(f"{mark}{clean(p.get('song') or p.get('title') or '')}  {clock(self.pos())}",
                                 cols - 4), "plain")
        if self.asking is not None:
            x = 0 if long else segs(c, y, 0, cols, [(self.asking[0], "bold")]) + 3
            self.keys_line(c, y, x, [("enter", "yes"), ("esc", "no")], cols)
        elif self.note[0]:
            c.put(y, 0, clip(self.note[0], cols), "warn" if self.note[2] == "warn" else "plain")
        else:
            self.keys_line(c, y, 0, self.hints(), cols)
        if self.menu is not None:
            self.draw_menu(c, cols, rows)
        c.show()

    def draw_top(self, c, cols):
        """The dashboard's first line: whose this is (the accent's), what it runs and how long it's been up; at its
        right, a handheld's battery, the day and the time (in a narrow terminal: as much of those as leaves room for
        its name)."""
        n = self.nums()
        t = time.localtime(self.wall())
        hour = time.strftime("%H:%M", t) if self.h24 else time.strftime("%I:%M %p", t).lstrip("0")
        day = [(f"{time.strftime('%a %b', t)} {t.tm_mday}   ", "bold")]
        bat = n.get("battery")                         # (red once it's low, and not charging)
        power = [("battery ", "dim"), (f"{bat[0]}%", "warn" if bat[0] <= 15 and not bat[1] else "bold"),
                 (" charging" if bat[1] else "", "dim"), ("   ", "plain")] if bat else []
        for right in (power + day, power, day, []):
            right = right + [(hour, "bold")]
            took = sum(width(text) for text, _ in right)
            if width(self.name) + 2 + took <= cols:
                break
        said = [str(n["os"])] if n.get("os") else []
        said += ["up " + lasted(n["up"])] if n.get("up") is not None else []
        room = cols - took - 2
        parts = [(clip(self.name, room), "accent")]
        for words in said:                             # (each of the rest that fits whole)
            if sum(width(text) for text, _ in parts) + width(G["sep"] + words) <= room:
                parts.append((G["sep"] + words, "dim"))
        segs(c, 0, 0, room, parts)
        segs(c, 0, cols - took, took, right)

    def draw_home(self, c, y0, h, cols):
        """The dashboard: its panels, each under its heading; in two columns where the terminal's wide enough (what
        plays in one, this Pi in the other). The Bot's is there once it's set up."""
        bot = ["bot"] if (self.screens["bot"].got or {}).get("ready") else []
        if cols >= TWO_COLS:
            left = (cols - 3) // 2
            self.column(c, 0, y0, left, h, ["now", "music"] + (["radio"] if bot else []))
            self.column(c, left + 3, y0, cols - left - 3, h, ["system"] + (bot or ["radio"]))
        else:
            self.column(c, 0, y0, cols, h, ["now", "system", "music", "radio"] + bot)

    def column(self, c, x, y0, w, h, names):
        """Panels down a column, w by h cells from (x, y0). Where they don't all fit, the lists among them are cut
        short, the longest first (a list: its first rows, and how many more there are; what's been said: the last
        of it, from where someone starts), and what still doesn't fit is left off the end."""
        panels = [getattr(self, "p_" + name)(w) for name in names]
        room = [len(p[2]) for p in panels]
        while sum(room) + 2 * len(room) - 1 > h:       # (each: its heading, its lines, and a gap before the next)
            k = max((k for k, p in enumerate(panels) if p[3] and room[k] > PANEL_LEAST), key=lambda k: room[k],
                    default=None)
            if k is None:
                break
            room[k] -= 1
        y = y0
        for (title, right, lines, cut), n in zip(panels, room):
            n = min(n, y0 + h - y - 1)                 # (the rows there are under its heading)
            if n < 1 or (cut and n < min(len(lines), 2)):
                break                                  # (no room for it, or for more than a line of a list)
            if cut == "tail" and n < len(lines):
                lines = lines[-n:]
                while not lines[0][0][0].strip() and any(line[0][0].strip() for line in lines[1:]):
                    lines = lines[1:]                  # (not from the middle of what someone said)
            elif cut and n < len(lines):
                lines = lines[:n - 1] + [[(f"+ {len(lines) - n + 1} more", "dim")]]
            rule(c, y, x, w, title, right)
            for line in lines[:n]:
                y += 1
                segs(c, y, x, w, line)
            y += 2

    def menu_note(self, what):
        """What's said beside one of the menu's apps."""
        p = self.playing()
        if what == "now" and p:
            return clip(("paused: " if p.get("paused") else G["play"] + " ") + clean(p.get("song") or p["title"]), 22)
        return "on the Pi's screen" if what == "home" else ""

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
        title, hint = " Pietato ", " enter open   esc back "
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


def run(scr, curses, pi, home, state_file, prefs=None):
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
    app = App(pi, Canvas(scr, curses, seen), home, state_file=state_file, prefs=prefs)
    while not app.done:
        app.tick()
        if app.dirty:
            app.draw()
        elif app.bars_due:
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
    pi = Pi((host, int(port)) if port.isdigit() and host else CONTROL, key_file)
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
        have = console_font(sys.stdin.fileno())        # (the Pi's own console says what its typeface has)
        console = have is not None or (os.environ.get("TERM") or "").startswith("linux")
        use_marks(marks_for(charset, have, console), have, charset)
        scr = curses.initscr()
    except curses.error as ex:
        print(f"pietato: this terminal ({os.environ.get('TERM', '')}) can't be drawn in: {ex}", file=sys.stderr)
        return 1
    try:
        if hasattr(curses, "set_escdelay"):
            curses.set_escdelay(50)
        run(scr, curses, pi, home, state_file, prefs)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            scr.keypad(False)
            curses.noraw()
            curses.echo()
            curses.endwin()
        except curses.error:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
