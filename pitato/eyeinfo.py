"""What an eye of the DualEye module (dualeye.py) can show in place of itself, on its round screen (160 by 160, dark,
in the eyes' own colour): a clock with hands, the time and the date, the weather here, your prices one at a time, the
song that's playing (how far into it, its beat as a ring that rolls out, how fast), how the Pi's doing (how busy, its
memory, how warm, how long it's been on), the web page's address (a QR code to open it with a phone), a message (as
big as fits: a long one rolls up through it), a timer (a ring that runs down), or each in turn. dual_eye.py's info
screens, as Pietato has what's in them: what's to show (info) is media mode's, told to the eyes as it changes
(screens/dualeye.py); how the Pi's doing is read here. Each view gives a key with its picture: it's drawn again, and
sent, only when that changes."""
import math
import os
import time

import numpy as np
from PIL import Image, ImageDraw

from .oled import oled_font
from .qr import qr_matrix
from .theme import FONT, FONT_THIN, FONT_UI, FONT_UI_BOLD
from .weather import draw_wx

W = H = 160
BG = (9, 9, 10)
TEXT = (236, 233, 226)
DIM = (128, 125, 119)
TRACK = (38, 38, 42)
UP, DOWN = (70, 200, 120), (235, 80, 80)
PAPER, INK = (245, 244, 240), (10, 10, 10)   # a QR code's light and dark
VIEWS = ("Eye", "Clock", "Time", "Weather", "Prices", "Now playing", "System", "Web page", "Picture", "Message",
         "Timer", "Each in turn")   # (a picture: dualeye.py's own, eyepics.py)
TURN = ("Time", "Weather", "Prices", "Now playing", "System")   # each in turn: these (the ones with something to show)
TURN_SECS = 8.0              # ...each this long
PRICE_SECS = 5.0             # your prices: each this long
DONE_SECS = 10.0             # a timer that's run out: Done, for this long
STAT_EVERY = 1.0             # seconds between looks at how busy the Pi is
PROC_STAT, MEMINFO, UPTIME = "/proc/stat", "/proc/meminfo", "/proc/uptime"
THERMAL = "/sys/class/thermal/thermal_zone0/temp"


def accent_of(rgb):
    """The eyes' colour, as an info screen's (dual_eye.py's): a little paler, and never too dark to read."""
    c = np.array(rgb, np.float32) * 0.75 + 255 * 0.25
    if c.max() < 170:
        c = c * (170 / max(float(c.max()), 1.0))
    return tuple(int(v) for v in np.clip(c, 0, 255))


class Stats:
    """How the Pi's doing, read now and then (look): how busy (percent), its memory in use (percent), how warm (°C,
    or None), how long it's been on (seconds)."""

    def __init__(self, files=None):
        self.files = {"stat": PROC_STAT, "mem": MEMINFO, "up": UPTIME, "temp": THERMAL}
        self.files.update(files or {})
        self.prev, self.busy, self.at = None, 0.0, -1e9
        self.used, self.temp, self.uptime = 0.0, None, 0.0

    def read(self, key):
        try:
            with open(self.files[key]) as f:
                return f.read()
        except OSError:
            return ""

    def look(self, now):
        if now - self.at < STAT_EVERY:
            return
        self.at = now
        try:
            parts = [int(v) for v in self.read("stat").splitlines()[0].split()[1:]]
            idle, total = parts[3] + parts[4], sum(parts)
            if self.prev and total > self.prev[0]:
                self.busy = 100.0 * (1 - (idle - self.prev[1]) / (total - self.prev[0]))
            self.prev = (total, idle)
        except (ValueError, IndexError):
            pass
        self.used, self.temp, self.uptime = self.memory(), self.warm(), self.up()

    def memory(self):
        info = {}
        for line in self.read("mem").splitlines():
            k, _, v = line.partition(":")
            if v.split():
                info[k] = int(v.split()[0])
        try:
            return 100 * (1 - info["MemAvailable"] / info["MemTotal"])
        except (KeyError, ZeroDivisionError):
            return 0.0

    def warm(self):
        try:
            return int(self.read("temp").strip()) / 1000
        except ValueError:
            return None

    def up(self):
        try:
            return float(self.read("up").split()[0])
        except (ValueError, IndexError):
            return 0.0


class Views:
    """The info screens: view(name, how, now, beat) gives (its key, a picture of it as it is: H by W by 3)."""

    def __init__(self, stats=None):
        self.stats = stats or Stats()
        self.qr = (None, None)                         # (the address, its QR code: made once)
        self.said = (None, 0, [])                      # (a message, the size it fits at, its lines: laid out once)

    # -- what they're drawn with ------------------------------------------------------------------------------------
    @staticmethod
    def canvas():
        img = Image.new("RGB", (W, H), BG)
        return img, ImageDraw.Draw(img)

    @staticmethod
    def text(d, xy, s, size, fill, font=FONT_UI_BOLD):
        d.text(xy, s, font=oled_font(font, size), fill=fill, anchor="mm")

    @staticmethod
    def fit(d, s, width, size, font=FONT_UI_BOLD, least=11):
        """The biggest size (from size down) this fits across width in."""
        while size > least and d.textlength(s, font=oled_font(font, size)) > width:
            size -= 1
        return size

    @staticmethod
    def ring(d, r, width, frac, colour, start=-90, sweep=360):
        box = (80 - r, 80 - r, 80 + r, 80 + r)
        d.arc(box, start, start + sweep, fill=TRACK, width=width)
        if frac > 0.002:
            d.arc(box, start, start + sweep * min(frac, 1.0), fill=colour, width=width)

    @staticmethod
    def hand(d, deg, length, width, colour, tail=0):
        a = math.radians(deg - 90)
        x1, y1 = 80 + length * math.cos(a), 80 + length * math.sin(a)
        x0, y0 = 80 - tail * math.cos(a), 80 - tail * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=colour, width=width)
        r = width / 2
        d.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=colour)

    def wrap(self, d, text, size, width):
        f = oled_font(FONT_UI_BOLD, size)
        lines = []
        for para in text.split("\n"):
            line = ""
            for word in para.split():
                trial = (line + " " + word).strip()
                if d.textlength(trial, font=f) <= width or not line:
                    line = trial
                else:
                    lines.append(line)
                    line = word
            lines.append(line)
        return lines

    # -- which ------------------------------------------------------------------------------------------------------
    def turn_names(self, how, now):
        """Each in turn: the ones with something to show now (the weather, once there is some; prices, once there
        are any; what's playing, while something is)."""
        info = how.get("info") or {}
        out = []
        for name in TURN:
            if (name == "Weather" and not info.get("weather")) or (name == "Prices" and not info.get("prices")) \
                    or (name == "Now playing" and not info.get("playing")):
                continue
            out.append(name)
        return out

    def view(self, name, how, now, beat=None):
        """(name: one of VIEWS but Eye; how: what the eyes are told (their colour, and info: what's to show); now: the
        eyes' clock; beat: the music's, as the eyes have it.) Its key, and its picture."""
        if name == "Each in turn":
            names = self.turn_names(how, now)
            name = names[int(now // TURN_SECS) % len(names)]
        acc = accent_of(how.get("iris", (70, 125, 195)))
        info = how.get("info") or {}
        fn = {"Clock": self.show_clock, "Time": self.show_time, "Weather": self.show_weather,
              "Prices": self.show_prices, "Now playing": self.show_playing, "System": self.show_system,
              "Web page": self.show_page, "Message": self.show_message, "Timer": self.show_timer,
              "Words": self.show_words}.get(name, self.show_blank)
        key, paint = fn(info, now, acc, beat or {})
        return (name, acc, key), (lambda: np.asarray(paint()))

    def show_blank(self, info, now, acc, beat):
        return None, lambda: self.canvas()[0]

    def show_words(self, info, now, acc, beat):
        """A few words in the middle (a picture that isn't there yet, say)."""
        words = info.get("words") or ""

        def paint():
            img, d = self.canvas()
            if words:
                self.text(d, (80, 80), words, self.fit(d, words, 120, 16), DIM)
            return img
        return words, paint

    # -- the views --------------------------------------------------------------------------------------------------
    def show_clock(self, info, now, acc, beat):
        t = time.localtime(info.get("wall", time.time()))

        def paint():
            img, d = self.canvas()
            for i in range(60):
                a = math.radians(i * 6 - 90)
                major = i % 5 == 0
                r0 = 62 if major else 70
                d.line([(80 + r0 * math.cos(a), 80 + r0 * math.sin(a)),
                        (80 + 76 * math.cos(a), 80 + 76 * math.sin(a))], fill=TEXT if major else (78, 77, 82),
                       width=4 if major else 1)
            self.text(d, (80, 112), time.strftime("%a %d", t).upper(), 15, DIM)
            hours = t.tm_hour % 12 + t.tm_min / 60
            self.hand(d, hours * 30, 38, 7, TEXT)
            self.hand(d, (t.tm_min + t.tm_sec / 60) * 6, 56, 5, TEXT)
            self.hand(d, t.tm_sec * 6, 64, 2, acc, tail=16)
            d.ellipse((74, 74, 86, 86), fill=acc)
            d.ellipse((78, 78, 82, 82), fill=BG)
            return img
        return (t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec), paint

    def show_time(self, info, now, acc, beat):
        t = time.localtime(info.get("wall", time.time()))
        h24 = bool(info.get("clock24"))

        def paint():
            img, d = self.canvas()
            self.ring(d, 76, 3, t.tm_sec / 60, acc)
            hm = time.strftime("%H:%M", t) if h24 else time.strftime("%I:%M", t).lstrip("0")
            size = self.fit(d, hm, 118, 54, font=FONT_THIN)
            self.text(d, (80, 74), hm, size, TEXT, font=FONT_THIN)
            self.text(d, (80, 38), time.strftime("%A", t), 15, DIM)
            if not h24:
                self.text(d, (80, 106), time.strftime("%p", t), 15, acc)
            self.text(d, (80, 128), time.strftime("%b ", t) + str(t.tm_mday), 17, TEXT, font=FONT_UI)
            return img
        return (t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, h24), paint

    def show_weather(self, info, now, acc, beat):
        wx = info.get("weather")

        def paint():
            img, d = self.canvas()
            if not wx:
                self.text(d, (80, 70), "Weather", 18, DIM)
                self.text(d, (80, 96), "None yet", 15, DIM, font=FONT_UI)
                return img
            pic = draw_wx(wx["icon"], 46)
            img.paste(pic, (80 - pic.width // 2, 40 - pic.height // 2), pic)
            self.text(d, (80, 86), wx["temp"], 40, TEXT)
            words = wx.get("words") or ""
            self.text(d, (80, 115), words, self.fit(d, words, 112, 15, font=FONT_UI), TEXT, font=FONT_UI)
            if wx.get("hi") and wx.get("lo"):
                self.text(d, (80, 136), f"H {wx['hi']}  L {wx['lo']}", 14, DIM)
            return img
        return (tuple(sorted((wx or {}).items())),), paint

    def show_prices(self, info, now, acc, beat):
        got = info.get("prices") or []
        one = got[int(now // PRICE_SECS) % len(got)] if got else None

        def paint():
            img, d = self.canvas()
            if one is None:
                self.text(d, (80, 70), "Prices", 18, DIM)
                self.text(d, (80, 96), "None yet", 15, DIM, font=FONT_UI)
                return img
            name, price, moved = one
            self.text(d, (80, 40), name[:12], 15, DIM)
            self.text(d, (80, 76), price, self.fit(d, price, 124, 34), TEXT)
            if moved is not None:
                colour = UP if moved >= 0 else DOWN
                label = f"{abs(moved):.2f}%"
                self.text(d, (86, 106), label, 16, colour)
                lw = d.textlength(label, font=oled_font(FONT_UI_BOLD, 16))
                tx, ty = 86 - lw / 2 - 12, 106
                d.polygon([(tx - 5, ty + 4), (tx + 5, ty + 4), (tx, ty - 5)] if moved >= 0
                          else [(tx - 5, ty - 4), (tx + 5, ty - 4), (tx, ty + 5)], fill=colour)
            return img
        return one, paint

    def show_playing(self, info, now, acc, beat):
        p = info.get("playing")
        if not p:
            def paint():
                img, d = self.canvas()
                self.text(d, (80, 70), "Now playing", 16, DIM)
                self.text(d, (80, 96), "Nothing", 15, DIM, font=FONT_UI)
                return img
            return "nothing", paint
        pos = p.get("pos") or 0.0
        if not p.get("paused") and p.get("at") is not None:
            pos += max(0.0, now - p["at"])
        length = p.get("length") or 0
        if length:
            pos = min(pos, length)
        pulse = beat.get("pulse", 0.0)
        since = beat.get("since")
        ripple = since if since is not None and since < 0.4 else None
        bpm = beat.get("bpm")
        key = (p.get("title"), p.get("artist"), int(pos), bool(p.get("paused")), round(pulse, 2),
               None if ripple is None else round(ripple, 2), bpm)

        def mix(f):
            return tuple(int(BG[i] + (acc[i] - BG[i]) * f) for i in range(3))

        def paint():
            img, d = self.canvas()
            self.ring(d, 75, 4, pos / length if length else 0, acc)
            if ripple is not None:                     # (a ring rolls outward on each beat)
                rr = 30 + ripple * 115
                d.ellipse((80 - rr, 80 - rr, 80 + rr, 80 + rr), outline=mix(0.8 * (1 - ripple / 0.4)), width=3)
            r = 22 + 18 * pulse
            d.ellipse((80 - r, 80 - r, 80 + r, 80 + r), fill=mix(0.3 + 0.6 * pulse))
            if bpm:
                self.text(d, (80, 76), str(bpm), 26, TEXT)
                self.text(d, (80, 98), "BPM", 11, TEXT)
            else:
                self.text(d, (80, 80), "❚❚" if p.get("paused") else "♪", 26, TEXT, font=FONT)
            mins, sec = divmod(int(pos), 60)
            self.text(d, (80, 28), f"{mins}:{sec:02d}", 14, DIM)
            title = p.get("title") or "Something"
            self.text(d, (80, 128), title, self.fit(d, title, 108, 14), TEXT)
            artist = p.get("artist") or ""
            if artist:
                self.text(d, (80, 144), artist, self.fit(d, artist, 84, 12, font=FONT_UI), DIM, font=FONT_UI)
            return img
        return key, paint

    def show_system(self, info, now, acc, beat):
        s = self.stats
        s.look(now)
        busy, mem, warm, up = s.busy, s.used, s.temp, s.uptime
        f = bool(info.get("fahrenheit"))
        if warm is not None and f:
            warm = warm * 9 / 5 + 32
        key = (round(busy), round(mem), None if warm is None else round(warm), f, int(up // 60))

        def paint():
            img, d = self.canvas()
            self.ring(d, 72, 9, busy / 100, acc, start=135, sweep=270)
            self.ring(d, 58, 7, mem / 100, (205, 202, 195), start=135, sweep=270)
            self.text(d, (80, 64), "--" if warm is None else f"{warm:.0f}°", 34, TEXT)
            self.text(d, (80, 93), f"CPU {busy:.0f}%", 15, acc)
            self.text(d, (80, 111), f"RAM {mem:.0f}%", 15, (205, 202, 195))
            days, rest = divmod(int(up), 86400)
            on = f"up {days}d {rest // 3600}h" if days else f"up {rest // 3600}h {rest % 3600 // 60}m"
            self.text(d, (80, 144), on, 13, DIM)
            return img
        return key, paint

    def code(self, url):
        if self.qr[0] != url:
            try:
                self.qr = (url, qr_matrix(url) if url else None)
            except ValueError:
                self.qr = (url, None)
        return self.qr[1]

    def show_page(self, info, now, acc, beat):
        url = info.get("url") or ""
        where = url.split("://", 1)[-1].rstrip("/")

        def paint():
            img, d = self.canvas()
            m = self.code(url)
            if m:
                n = len(m)
                box = max(2, 84 // n)
                size, pad = n * box, box * 2
                x0, y0 = 80 - size // 2, 64 - size // 2
                d.rectangle((x0 - pad, y0 - pad, x0 + size + pad - 1, y0 + size + pad - 1), fill=PAPER)
                for r, row in enumerate(m):
                    for c, on in enumerate(row):
                        if on:
                            d.rectangle((x0 + c * box, y0 + r * box, x0 + c * box + box - 1, y0 + r * box + box - 1),
                                        fill=INK)
                self.text(d, (80, 130), where, self.fit(d, where, 112, 15), TEXT)
            else:
                self.text(d, (80, 70), "Web page", 18, DIM)
                self.text(d, (80, 96), where or "No network", self.fit(d, where or "No network", 124, 15), TEXT)
            return img
        return url, paint

    def show_message(self, info, now, acc, beat):
        msg = (info.get("message") or "").strip() or "Type one on the web page's Eyes"
        if self.said[0] != msg:
            _, d0 = self.canvas()
            size, lines = 40, []
            while size >= 16:
                lines = self.wrap(d0, msg, size, 112)
                if len(lines) * size * 1.2 <= 112 and all(d0.textlength(x, font=oled_font(FONT_UI_BOLD, size)) <= 116
                                                           for x in lines):
                    break
                size -= 2
            self.said = (msg, size, lines)
        _, size, lines = self.said
        line_h = int(size * 1.2)
        total = len(lines) * line_h
        offset = 0
        if total > 116:                                # (too long to fit: it rolls up through the screen)
            offset = int(((now - (info.get("message_at") or 0.0)) * 18) % (total + 130))

        def paint():
            img, d = self.canvas()
            y = (80 - total / 2) if total <= 116 else (150 - offset)
            for line in lines:
                self.text(d, (80, y + line_h / 2), line, size, TEXT)
                y += line_h
            return img
        return (msg, size, offset), paint

    def show_timer(self, info, now, acc, beat):
        tm = info.get("timer") or {}
        end, total = tm.get("end"), tm.get("total") or 0
        left = max(0.0, end - now) if end is not None else 0.0
        done = end is not None and 0 <= now - end < DONE_SECS
        running = end is not None and now < end
        key = (int(math.ceil(left)), total, done, running)

        def paint():
            img, d = self.canvas()
            if done:
                self.ring(d, 72, 8, 1.0, acc)
                self.text(d, (80, 78), "Done", 36, acc)
                return img
            self.ring(d, 72, 8, left / total if total and running else 0, acc)
            secs = int(math.ceil(left)) if running else int(total)
            mins, sec = divmod(secs, 60)
            txt = f"{mins // 60}:{mins % 60:02d}:{sec:02d}" if mins >= 60 else f"{mins}:{sec:02d}"
            self.text(d, (80, 76), txt, self.fit(d, txt, 104, 42), TEXT if running else DIM)
            self.text(d, (80, 110), "Timer", 14, DIM)
            return img
        return key, paint


def stats_files(folder):
    """(The tests' own: a folder with stat, meminfo, uptime and temp in it.)"""
    return {k: os.path.join(folder, n) for k, n in (("stat", "stat"), ("mem", "meminfo"), ("up", "uptime"),
                                                    ("temp", "temp"))}
