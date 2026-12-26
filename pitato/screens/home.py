"""The home screen: its grid of apps, and opening one."""
import math
import random
import time

from ..config import SETTINGS_PAGES
from ..theme import ACCENT, BG, BODY, co_mix, LINE, MUTED, ROW, TEXT, WARN
from ..library import LIBRARY, LISTEN_KINDS, NOW_POP_SECS
from ..home import (CARD, CARD_LINE, draw_bright_icon, draw_glyph, draw_icon, draw_line_icon, HOME_ICONS, HOME_LABELS,
                    home_layout, mix, PALE_BOTTOM, PALE_CARD, PALE_CARD_LINE, PALE_GLYPH, PALE_TOP, tile_tint,
                    TILE_BOTTOM, TILE_TOP, wall_ink, wallpaper)
from ..weather import wx_icon_name, wx_words
from ..fine import made_fine, scale
from ..system import LOW_BATTERY, wifi_bars, wifi_quality
from ..handheld import battery, is_handheld
from .draw import FOOT_NOTE, WIFI_SIZE, wifi_marks

LABEL = (214, 219, 226)      # Glass: an app's name under its tile
DATE = (222, 226, 232)       # ...the date, and the weather in words
CARD_LIFT = 4                # Cards: the picked card this much bigger each way, ringed in the accent (nothing else)
CARD_SOLID = (206, 232)      # ...how solid a card is over the background: a white one (a pale background), a dark one
KEY_RING = (150, 158, 170)   # ...a button's ring, along the bottom
INK = {    # the home screen's words over its background (home.py's WALLS say which): light, as ever (a dark one, a
           # picture of yours); white, with a soft shadow, over a strong colour; dark over a pale one. text: the time,
           # the app picked; date: the date and the weather in words; label: an app's name; body, muted: the smaller
           # words; note: the line about the app picked; key: a button along the bottom, and the letter on it; ring:
           # Cards' buttons; shade: how much darker than the background the shadow under the words is (None: none)
    "light": {"text": TEXT, "date": DATE, "label": LABEL, "body": BODY, "muted": MUTED, "note": FOOT_NOTE,
              "key": None, "key_text": TEXT, "ring": KEY_RING, "shade": None},
    "white": {"text": (255, 255, 255), "date": (248, 249, 251), "label": (248, 249, 251), "body": (242, 244, 248),
              "muted": (232, 236, 242), "note": (244, 246, 249), "key": (30, 34, 44), "key_text": (255, 255, 255),
              "ring": (244, 246, 249), "shade": 0.4},
    "dark": {"text": (20, 24, 32), "date": (38, 44, 56), "label": (30, 36, 46), "body": (52, 60, 74),
             "muted": (84, 92, 106), "note": (52, 60, 74), "key": (38, 44, 56), "key_text": (244, 246, 248),
             "ring": (70, 78, 92), "shade": None},
}


class HomeScreen:
    """The home screen: its grid of apps, and opening one."""

    # -- the home screen ------------------------------------------------------
    def home_apps(self):
        """(name, tab) for each icon. (Y goes to the terminal, so it has no icon.)"""
        return [(LIBRARY[i]["name"], i) for i in self.visible_tabs()]

    def playing_now(self):
        return bool(self.proc and self.kind in LISTEN_KINDS and self.cur)

    def pop_now(self):
        """What's playing pops up on the home screen for a few seconds (a song starts, the radio's song changes,
        you come back from the terminal); then the weather's back."""
        self.np_until = time.monotonic() + NOW_POP_SECS
        self.dirty = True

    def now_popped(self):
        return self.playing_now() and time.monotonic() < self.np_until

    def press_home(self, name, repeat):
        turn = name in ("l", "r") and (self.lobby_now() or (None, 0))[1] < 2   # (L and R turn the page of apps,
        if turn and repeat:                            # unless they go through several of your others' games)
            return None
        if not turn and not repeat and self.press_lobby(name):   # (X, SELECT, L, R: your others' games, to watch or
            return None                                          # join)
        apps = self.home_apps()
        n = len(apps)
        sel = self.home_sel
        if turn or name in ("left", "right", "up", "down"):
            sel = self.page_step(name, sel % n, n)
        elif name == "a" and not repeat:
            return self.open_app(apps[sel][1])
        elif name == "start" and not repeat and self.playing_now():
            self.view, self.now_from = "now", "home"
        elif name == "y" and not repeat:               # (here only: B is back everywhere else)
            if self.terminal_can():                    # (not from a 1.69 inch LCD: it can't show the terminal)
                return "exit"
        self.home_sel = sel
        self.dirty = True
        return None

    def open_app(self, i):
        self.tab = i
        self.view = "list"
        self.load_tab(i)
        self.dirty = True
        return None

    def go_home(self):
        """B from an app: back to the icons, with that app picked."""
        ttype = self.tab_type()
        if ttype == "camera":
            self.camera.stop()
        elif ttype == "finance":
            self.fin_stop()
            self.fin_close()
        elif ttype == "remote":
            self.hass.stop()
            self.remote_more = None
        elif ttype == "lights":
            self.lights_close()
        elif ttype == "pihole":
            self.pihole_close()
        self.confirm = (None, 0.0)
        self.picking = None
        self.friend_more = None
        self.bot_settings = self.bot_day = False
        self.sim_close()
        if self.set_page in SETTINGS_PAGES:            # (one of Settings' pages of settings: its row, next time)
            self.set_sel = self.settings_top(self.set_page)
        self.set_page = "root"
        self.wx_menu = None
        self.ha_menu = None
        self.cam_menu = None
        self.games_q = None                            # (finding a game: not any more)
        self.games_dir = None                          # (the Games tab's folder: shut)
        if ttype == "radio" and self.radio_stack:
            self.radio_stack = []
            self.status[self.tab] = None
        for k in list(self.chan_stack):                # home: the Cartoons folders close
            self.chan_stack[k] = []
        apps = self.home_apps()
        self.home_sel = next((k for k, a in enumerate(apps) if a[1] == self.strip_tab()), self.home_sel)
        self.view = "home"
        self.dirty = True

    # -- its four looks (Settings > Appearance > Home screen style) --------------------------
    #   Bright: bold, the time and the weather big, bright tiles with white glyphs, an accent ring round the app
    #           picked
    #   Glass: thin type, tiles of tinted glass with grey glyphs, the app picked lit and glowing
    #   Cards: dark cards, each with a coloured glyph and its name, an accent line by the time, the weather
    #          between thin lines
    #   Lines: the plainest. Each app drawn in lines, nothing behind it, quiet but for the one picked (a panel in the
    #          accent round it, its name bold); the time and the weather as Glass has them, the WiFi and a handheld's
    #          battery small by the date
    # Each shows a page of apps at a time (page_grid()): 8 on the GPi Case's screen, up to 12 on a bigger one, as big
    # as fit, with a dot under them for each page; on a TV or a monitor, all of them at once (three rows of them).
    # Over a pale background (Settings > Appearance > Background: Sky, Peach...), the words go dark, Glass's tiles are
    # light glass with dark glyphs, and Cards' cards are white.
    HOME_X = 36                                      # Glass's margins, left and right
    HOME_TOP = 14                                    # the time's top (no status bar here)
    HOME_GEOMETRY = {    # as each look's drawn at its own size: a tile; the first row's top; its name's middle under
        "Bright": (72, 116, 14),                 # the tile (home_geometry(): how big they are on this screen)
        "Glass": (74, 116, 15),
        "Cards": (92, 112, -16),                 # (a card 92 high; its name inside it, at the foot)
        "Lines": (96, 116, 22),                  # (its icons and names: lines_layout()'s)
    }
    PAGE_ACROSS, PAGE_DOWN, PAGE_MOST = (4, 6), (2, 3), 12   # a page of apps: 4 to 6 across and 2 or 3 down, as many
    PAGE_PLACE = (150, 140)                          # as fit places about this big, 12 at most (the GPi Case's 640 by
                                                     # 480: 4 by 2; an 800 by 480: 5 by 2; a square 720 by 720: 4 by
                                                     # 3; a TV's or a monitor's: all of them, ALL_ROWS)
    PAGE_FOOT = 24                                   # ...room under them for the pages' dots, over the buttons
    ALL_WIDE, ALL_ROWS = 850, 3                      # a TV's or a monitor's screen (its menus this wide or wider: 853
                                                     # at 720p and 1440p, 960 at 1080p and 4K): all its apps at once,
                                                     # in this many rows, up to 6 across (15: 5 by 3); more than that,
                                                     # pages of 18
    LONE_FOOT = 6                                    # ...one page of them: no dots, so just this room under them
    PAGE_DOTS = 18                                   # ...the dots: this far apart
    TILE_MOST, TILE_UNDER, TILE_BESIDE = 104, 52, 58   # Bright's and Glass's tiles: this big at most; and smaller
                                                     # than their row (for its name) and than their place across
    CARD_X, CARD_GAP, CARD_R, GLYPH = 22, 14, 20, 52   # Cards: its margins, the gap between cards (at least), their
                                                      # corners' roundness, a glyph's size
    CARD_SHAPE, CARD_TALLEST = 1.17, 132             # ...a card about this many times as wide as high (as ever), no
                                                     # taller than this
    CARD_APART = 0.22                                # ...and the cards no further apart than this much of their height
    CARD_GAP_SHARE = 0.125                           # ...the gap between cards, at least this much of a card's width
    CARD_WIDEST = 1.75                               # ...and a card never wider than this against its height
    SMALL_COLS, SMALL_ROWS = (2, 3), 2               # a 1.69 inch LCD as this Pietato's screen (home_small()): its apps
                                                      # two across upright, three on its side, two rows at a time (four,
                                                      # or six), as big as fit
    SMALL_TOP = 118                                  # ...the first row's top, under the time and the weather
    SMALL_DY = 26                                    # ...Bright's and Glass's names this far under their tiles
    SMALL_BELOW = 54                                 # ...a tile's foot to the next row's top: its name, and a gap
    SMALL_GAP = (0.3, 0.6)                           # ...the gap between two tiles across, of a tile (Bright's and
                                                      # Glass's: upright, and further apart on its side)
    SMALL_FOOT = 28                                  # ...room over the buttons along the bottom (for the pages' dots,
                                                      # clear of a picked card's ring)

    def home_small(self):
        """The menus are on a 1.69 inch LCD (a Whisplay HAT's): four apps at a time, or six on its side, bigger."""
        return self.lcd_screen()

    def home_style(self):
        style = self.setting("home_style")
        return style if style in self.HOME_GEOMETRY else "Bright"

    def home_size(self):
        """The menus' size (no screen, worked from the web page: the GPi Case's)."""
        return (self.fb.w, self.fb.h) if self.fb else (640, 480)

    def home_top(self, style=None):
        """The first row's top, under the time and the weather: lower on a taller screen than the GPi Case's (a
        monitor's 540 lines), the room shared out."""
        if self.home_small():
            return self.SMALL_TOP
        return self.HOME_GEOMETRY[style or self.home_style()][1] + max(0, self.home_size()[1] - 480) // 3

    def home_foot(self):
        """Room under the apps for the pages' dots, over the buttons along the bottom (all of them on one page: no
        dots, a little room)."""
        if self.home_small():
            return self.SMALL_FOOT
        cols, rows = self.page_grid()
        return self.LONE_FOOT if len(self.home_apps()) <= cols * rows else self.PAGE_FOOT

    def page_grid(self):
        """(apps across, rows) on a page, whichever the look: as many as fit at a size that's easy to see, from 8 on
        the GPi Case's screen to 12 on a bigger one; on a TV's or a monitor's, all of them at once (ALL_ROWS rows,
        as few across as hold them), there being room. A 1.69 inch LCD's: 4, or 6 on its side."""
        W, H = self.home_size()
        if self.home_small():
            return self.SMALL_COLS[W > H], self.SMALL_ROWS
        (c0, c1), (r0, r1) = self.PAGE_ACROSS, self.PAGE_DOWN
        cols = max(c0, min(c1, int(W - 40) // self.PAGE_PLACE[0]))
        rows = max(r0, min(r1, int(H - self.FOOTER - self.PAGE_FOOT - self.home_top("Glass")) // self.PAGE_PLACE[1]))
        while cols * rows > self.PAGE_MOST and rows > r0:
            rows -= 1
        n = len(self.home_apps())
        if W >= self.ALL_WIDE and n > cols * rows:     # (a TV or a monitor: them all, as many rows as there's room
            rows = max(rows, self.ALL_ROWS)            #  for, as few across as that takes)
            cols = min(c1, -(-n // rows))
        return cols, rows

    def home_pages(self, n):
        """How many pages n apps take."""
        cols, rows = self.page_grid()
        return -(-n // (cols * rows))

    def page_turned(self, sel, n, d):
        """The app picked after the page is turned (d: 1 on, -1 back; round, from the last to the first): the one in
        the same place on that page, or its last."""
        cols, rows = self.page_grid()
        per = cols * rows
        page = (sel // per + d) % -(-n // per)
        return min(page * per + sel % per, n - 1)

    def page_step(self, name, sel, n):
        """Where a button takes the pick. ◀▶: the app before, or the next, on to the next page from a page's last
        (and round). ▲▼: the nearest in the row above or below; from a page's top row or its last, the page before
        or the next. L R: a page back, or on."""
        if name in ("left", "right"):
            return (sel + (1 if name == "right" else -1)) % n
        if name in ("l", "r"):
            return self.page_turned(sel, n, 1 if name == "r" else -1)
        cols, rows = self.page_grid()
        per = cols * rows
        page, at = divmod(sel, per)
        d = 1 if name == "down" else -1
        slots = home_layout(min(per, n - page * per), cols)
        r, c = slots[at]
        row = [j for j, (rr, _) in enumerate(slots) if rr == r + d]
        if not row:                                    # (off its top or its foot: the page before, or the next)
            page += d
            if not 0 <= page < -(-n // per):
                return sel
            slots = home_layout(min(per, n - page * per), cols)
            edge = 0 if d > 0 else max(rr for rr, _ in slots)
            row = [j for j, (rr, _) in enumerate(slots) if rr == edge]
        return page * per + min(row, key=lambda j: abs(slots[j][1] - c))

    def home_turn(self, d):
        """A page of apps on (d: 1), or back: a finger swept across the screen, or its copy on the web page."""
        n = len(self.home_apps())
        self.home_sel = self.page_turned(self.home_sel % n, n, d)
        self.dirty = True

    def home_page_to(self, page):
        """That page of apps (one of its dots, tapped)."""
        n = len(self.home_apps())
        cols, rows = self.page_grid()
        per = cols * rows
        if 0 <= page < -(-n // per):
            self.home_sel = min(page * per + self.home_sel % n % per, n - 1)
            self.dirty = True

    def home_geometry(self):
        """(a tile, the first row's top, a row, its name's middle under it), for a page of apps (page_grid()).
        Bright's and Glass's tiles as big as fit their places, each with its name in the middle of its row; Cards'
        cards as big as fit and shaped as ever, their rows as far apart as there's room for, together in the middle.
        On a 1.69 inch LCD: small_geometry()."""
        if self.home_small():
            return self.small_geometry()
        style = self.home_style()
        base, _, dy = self.HOME_GEOMETRY[style]
        W, H = self.home_size()
        top = self.home_top()
        cols, rows = self.page_grid()
        room = H - self.FOOTER - self.home_foot() - top
        if style == "Cards":
            gap, across = self.CARD_GAP + 2, W - 2 * self.CARD_X
            tile = int(min((room - (rows - 1) * gap) / rows, (across - (cols - 1) * gap) / cols / self.CARD_SHAPE,
                           self.CARD_TALLEST))
            share = self.CARD_GAP_SHARE                # (as far apart down as across: card_grid()'s gap)
            gap = min(max(gap, share * across / (cols + (cols - 1) * share), (room - rows * tile) / (rows + 1)),
                      self.CARD_APART * tile)
            return tile, round(top + (room - rows * tile - (rows - 1) * gap) / 2), tile + gap, round(dy * tile / base)
        row = room / rows
        tile = int(min(row - self.TILE_UNDER, (W - 40) / cols - self.TILE_BESIDE, self.TILE_MOST))
        dy = max(dy, round(dy * tile / base))          # (a smaller tile than its look's own, three rows of them on a
        return tile, round(top + (row - tile - dy - 11) / 2), row, dy   # TV: its name no nearer it, the type as big)

    def small_geometry(self):
        """A 1.69 inch LCD's (its menus 480 by 560 upright, 560 by 480 on its side): two rows of apps as big as fit
        between the time and the pages' dots. Bright's and Glass's tiles with their names under them; Cards' cards
        as tall as fit (each card's glyph and name as much bigger), as wide as card_grid() makes them."""
        foot = self.fb.h - self.FOOTER - self.SMALL_FOOT
        if self.home_style() == "Cards":
            high, _, dy = self.HOME_GEOMETRY["Cards"]
            gap = self.CARD_GAP + 4
            tile = (foot - self.SMALL_TOP - gap) // 2
            return tile, self.SMALL_TOP, tile + gap, round(dy * tile / high)
        tile = (foot - self.SMALL_TOP - self.SMALL_BELOW - self.SMALL_DY - 12) // 2
        return tile, self.SMALL_TOP, tile + self.SMALL_BELOW, self.SMALL_DY

    def home_k(self):
        """How many times its look's own size a tile (or a card) is on this screen: bigger, with a page of apps at a
        time and not all of them at once."""
        return self.home_geometry()[0] / self.HOME_GEOMETRY[self.home_style()][0]

    def home_columns(self, n=None):
        """Apps across (a page's: page_grid())."""
        return self.page_grid()[0]

    def home_icon(self, name, lit=False, pale=None):
        style, s = self.home_style(), scale()
        pale = self.home_pale() if pale is None else pale   # (Cards' picked one: for the other card, the other way)
        face = self.games_face() if name == "Games" else None
        size = self.card_glyph() if style == "Cards" else self.home_geometry()[0]
        key = (style, name, lit, s, face, pale and style != "Bright", size)
        if key not in self.icons:                      # (as finely as the screen's drawn: fine.py)
            self.icons[key] = made_fine(draw_glyph(name, size * s, face=face, pale=pale) if style == "Cards" else
                                        draw_bright_icon(name, size * s, face=face) if style == "Bright" else
                                        draw_icon(name, size * s, lit=lit, fine=s, face=face, pale=pale))
        return self.icons[key]

    def card_glyph(self):
        """Cards: a glyph's size (bigger on a 1.69 inch LCD, as its cards are)."""
        return round(self.GLYPH * self.home_k())

    def card_r(self):
        """Cards: how round a card's corners are (rounder on a 1.69 inch LCD, as its cards are bigger)."""
        return round(self.CARD_R * self.home_k())

    def games_face(self):
        """The console the Games icon shows now: one you have games for (None: you have none, and it's the
        controller, as ever)."""
        return getattr(self, "games_face_key", None)

    def games_face_next(self):
        """You've come to the home screen (not just had it drawn again): the Games icon moves on to the next console
        you have games for, in the Games list's order (the first time, any of them)."""
        have = self.games_systems()
        was = self.games_face()
        self.games_face_key = (have[(have.index(was) + 1) % len(have)] if was in have
                               else random.choice(have) if have else None)

    def home_wall(self):
        """The home screen's background, made again only when it changes."""
        s = scale()
        fields = getattr(self.fb, "fields", None)          # (a 16-bit screen: its few steps, dithered to)
        depth = tuple(ln for _, ln in fields) if getattr(self.fb, "bpp", 32) == 16 and fields else 8
        key = (self.setting("wallpaper"), self.setting("picture"), self.fb.w, self.fb.h, s, depth)
        if self.wall[0] != key:
            from PIL import Image
            pic = wallpaper(key[0], (self.fb.w * s, self.fb.h * s), key[1], depth)
            tones = pic.resize((1, self.TONES), Image.BOX)   # (its colour, about, from its top to its foot)
            self.wall_tones = [tones.getpixel((0, k)) for k in range(self.TONES)]
            self.wall = (key, made_fine(pic))
        return self.wall[1]

    TONES = 12                                       # how many of them, down it

    def home_tone(self, y):
        """The background's colour, about, this far down the screen."""
        tones = self.wall_tones or [(11, 14, 19)]
        return tones[max(0, min(len(tones) - 1, int(y * len(tones) / max(self.fb.h, 1))))]

    def home_ink(self):
        """The home screen's words over its background: light, as ever; white over a strong colour; dark over a
        pale one (INK)."""
        name = self.setting("wallpaper")
        return INK[wall_ink(name) if name != "Picture" or not self.setting("picture") else "light"]

    def home_pale(self):
        """A pale background: Glass's tiles are light glass over it, Cards' cards white."""
        return self.home_ink() is INK["dark"]

    def home_say(self, d, xy, text, font, fill, anchor="la", ink=None):
        """Words on the home screen's background. Over a strong colour: a soft shadow under them, the background's
        colour there made darker, so they read."""
        ink = ink or self.home_ink()
        if ink["shade"]:
            d.text((xy[0], xy[1] + 1), text, font=font, fill=mix(self.home_tone(xy[1]), (0, 0, 0), ink["shade"]),
                   anchor=anchor)
        d.text(xy, text, font=font, fill=fill, anchor=anchor)

    def home_line(self, ink=None, y=None):
        """A thin line on the background (along the bottom, unless y says): a little of its ink in its colour
        there. (A dark background's: as ever.)"""
        ink = ink or self.home_ink()
        tone = self.home_tone(self.fb.h - 1 if y is None else y)
        return LINE if max(tone) < 48 and ink is INK["light"] else mix(tone, ink["text"], 0.2)

    def home_accent(self, ink=None):
        """The accent colour, for what's drawn on the background: itself over a dark one, white over a strong
        colour, darker over a pale one (it's a light colour)."""
        ink = ink or self.home_ink()
        if ink is INK["light"]:
            return ACCENT
        return (255, 255, 255) if ink is INK["white"] else mix(ACCENT, (0, 0, 0), 0.45)

    def home_foot_ink(self, ink=None):
        """The colours for the buttons along the bottom (draw.py's footer), on the background."""
        ink = ink or self.home_ink()
        shadow = mix(self.home_tone(self.fb.h - 1), (0, 0, 0), ink["shade"]) if ink["shade"] else None
        return dict(ink, line=self.home_line(ink), shadow=shadow)

    def home_canvas(self):
        """A fresh copy of the home screen's background."""
        from ..fine import ImageDraw
        img = self.home_wall().copy()
        return img, ImageDraw.Draw(img)

    def home_pitch(self, cols):
        """How far apart the columns are."""
        W, style = self.fb.w, self.home_style()
        if style == "Cards":
            _, wide, gap = self.card_grid(cols)
            return wide + gap
        if self.home_small():                          # (a 1.69 inch LCD: its tiles together in the middle)
            return self.home_geometry()[0] * (1 + self.SMALL_GAP[W > self.fb.h])
        if style == "Bright":
            return (W - 20) / cols
        return (W - 2 * self.HOME_X - self.home_geometry()[0]) / max(cols - 1, 1)   # (the first tile on the left
                                                                                      # margin, the last on the
                                                                                      # right: the time's, and the
                                                                                      # weather's)

    def card_grid(self, cols):
        """Cards across the screen: (the first one's left, a card's width, the gap between them). As wide as fits,
        the gap at least CARD_GAP, the rows' own gap and CARD_GAP_SHARE of a card (the GPi Case's: 108 wide, 14
        apart; a TV's further apart, as its rows are); never wider than CARD_WIDEST of their height (then as far
        apart as the rows are), the room left either side of them all."""
        tile, _, row, _ = self.home_geometry()
        room, gap = self.fb.w - 2 * self.CARD_X, max(self.CARD_GAP, row - tile)
        wide = (room - (cols - 1) * gap) / cols
        if self.CARD_GAP_SHARE * wide > gap:
            wide = room / (cols + (cols - 1) * self.CARD_GAP_SHARE)
            gap = self.CARD_GAP_SHARE * wide
        if wide > self.CARD_WIDEST * tile:             # (no wider than that: as far apart as the rows are, an
            wide, gap = self.CARD_WIDEST * tile, max(self.CARD_GAP, row - tile)   # ultrawide's three rows of them)
        return (self.fb.w - cols * wide - (cols - 1) * gap) / 2, wide, gap

    def card_box(self, k, slots, cols, first):
        """Where app k's tile is: (x0, y0, x1, y1). (first: its page's first row. A last page with rows to spare:
        its rows in the middle of the room.)"""
        style = self.home_style()
        tile, top, row, _ = self.home_geometry()
        r, c = slots[k]
        top += max(0, first + self.page_grid()[1] - slots[-1][0] - 1) * row / 2
        pitch = self.home_pitch(cols)
        if self.home_small():                          # (a 1.69 inch LCD: the tiles together in the middle)
            cx = (self.fb.w - (cols - 1) * pitch) / 2 + c * pitch
        elif style == "Bright":
            cx = 10 + (c + 0.5) * pitch
        else:
            cx = self.HOME_X + tile / 2 + c * pitch
        if style == "Cards":                          # (cards: as wide as fits, card_grid())
            left, wide, _ = self.card_grid(cols)
            x0 = left + c * pitch
            return x0, top + (r - first) * row, x0 + wide, top + (r - first) * row + tile
        x0, y0 = cx - tile / 2, top + (r - first) * row
        return x0, y0, x0 + tile, y0 + tile

    def home_rows_fit(self):
        """Rows of apps on the screen (a page's: page_grid())."""
        return self.page_grid()[1]

    def home_glow(self, name, kind):
        """Glass: a soft light round a tile (the picked one: in its colour) or a shadow under it, made once. (A
        lighter shadow over a pale background.) As big as the tiles are (a 1.69 inch LCD's: bigger)."""
        from ..fine import Image, ImageDraw
        from PIL import ImageFilter
        face = self.games_face() if name == "Games" else None
        pale = self.home_pale()
        tile, k = self.home_geometry()[0], self.home_k()
        key = ("glow", name if kind == "glow" else None, kind, tile, scale(), face, pale)
        if key not in self.icons:
            pad = round((26 if pale else 14) * k)      # (a pale background shows where it stops: further out)
            im = Image.new("RGBA", (tile + 2 * pad, tile + 2 * pad), (0, 0, 0, 0))
            colour = tile_tint(name, face) + (150,) if kind == "glow" else (0, 0, 0, 56 if pale else 120)
            ImageDraw.Draw(im).rounded_rectangle((pad, pad, pad + tile, pad + tile), radius=int(tile * 0.23),
                                                 fill=colour)
            self.icons[key] = (im.filter(ImageFilter.GaussianBlur((7 if kind == "glow" else 5) * k)), pad)
        return self.icons[key]

    def home_card(self, d, img, name, box, picked, pitch):
        """One app: its tile, and its name under it, the picked one marked as its look has it."""
        F, style, ink = self.fonts, self.home_style(), self.home_ink()
        x0, y0, x1, y1 = box
        dy = self.home_geometry()[3]
        room = pitch - 8
        k, small = self.home_k(), self.home_small()    # (a 1.69 inch LCD's: four apps at a time, all of it bigger)
        if style == "Cards":                         # its glyph on the card, its name at the card's foot
            pale = self.home_pale()
            flip = pale                              # (a white card's glyph, on a pale background)
            if picked:                               # (a card as the others are, over the background, a little
                from ..fine import Image, ImageDraw  # bigger, and ringed)
                g, ring = round(CARD_LIFT * k), self.home_accent(ink) if pale else ACCENT
                big = (int(x0 - g - 1), int(y0 - g - 1), int(x1 + g + 2), int(y1 + g + 2))
                card = self.wall[1].crop(big).convert("RGBA")
                layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
                ImageDraw.Draw(layer).rounded_rectangle(
                    (x0 - g - big[0], y0 - g - big[1], x1 + g - big[0], y1 + g - big[1]), radius=self.card_r() + 2,
                    fill=(PALE_CARD + (CARD_SOLID[0],)) if pale else CARD + (CARD_SOLID[1],))
                card.alpha_composite(layer)
                img.paste(card.convert("RGB"), big[:2])
                d.rounded_rectangle((x0 - g, y0 - g, x1 + g, y1 + g), radius=self.card_r() + 2,
                                    width=max(3, round(3 * k)), outline=ring)
            glyph, size = self.home_icon(name, pale=flip), self.card_glyph()
            lift = (y1 - y0 - round(self.HOME_GEOMETRY["Cards"][0] * k)) // 2   # (a taller card: its glyph lower,
            img.paste(glyph, (int((x0 + x1 - size) / 2), int(y0 + 11 * k + lift)), glyph)   # its name higher)
            font = F["home4_label_l"] if small else F["home4_label"]
            label = self.fit(d, HOME_LABELS.get(name, name), font, x1 - x0 - 6)
            d.text(((x0 + x1) / 2, y1 + dy), label, font=font,
                   fill=(INK["dark"]["text"] if picked else ink["label"]) if flip else TEXT if picked else LABEL,
                   anchor="mm")
            return
        if picked:                                     # (its name, as drawn on the grid unpicked: gone)
            cx, ly = (x0 + x1) / 2, y1 + dy
            up, down = (19, 20) if small else (14, 15)   # (a bigger name on a 1.69 inch LCD)
            strip = tuple(int(v) for v in (cx - pitch / 2, ly - up, cx + pitch / 2, ly + down))
            patch = self.wall[1].crop(strip)
            if style == "Glass":                       # (the tiles' shadows across it, as on the grid: none cut
                shade, pad = self.home_glow(None, "shadow")   # short where the name was, on a bright background)
                for bx, by in self.home_tiles:
                    at = (bx - pad - strip[0], by - pad + 3 - strip[1])
                    if -shade.size[0] < at[0] < patch.size[0] and -shade.size[1] < at[1] < patch.size[1]:
                        patch.paste(shade, at, shade)
            img.paste(patch, strip[:2])
        if style == "Bright":
            tile = self.home_icon(name)
            tx, ty = int(x0), int(y0)                  # (where the tile goes, to the pixel)
            if picked:                                 # (its ring as far out from it on every side: the tile's last
                out, (tw, th) = round(6 * k), tile.size   # pixels, not one past them, as the ring's own are drawn)
                d.rounded_rectangle((tx - out, ty - out, tx + tw - 1 + out, ty + th - 1 + out), radius=round(24 * k),
                                    outline=self.home_accent(ink), width=max(3, round(3 * k)))
            img.paste(tile, (tx, ty), tile)
            bold, plain = (F["home1_label_bl"], F["home_label_l"]) if small else (F["home1_label_b"], F["home_label"])
            font = bold if picked and d.textlength(name, font=bold) <= room else plain
            label = self.fit(d, name, font, room)
            if ink is INK["light"]:                    # (a dark background: a shadow under its name, as ever)
                d.text(((x0 + x1) / 2 + 1, y1 + dy + 1), label, font=font, fill=(0, 0, 0), anchor="mm")
            self.home_say(d, ((x0 + x1) / 2, y1 + dy), label, font, ink["text"] if picked else ink["label"], "mm", ink)
            return
        if picked and style == "Glass":
            glow, pad = self.home_glow(name, "glow")
            img.paste(glow, (int(x0) - pad, int(y0) - pad), glow)
        tile = self.home_icon(name, picked)
        img.paste(tile, (int(x0), int(y0)), tile)
        font, fill = F["home_label_l" if small else "home_label"], (ink["text"] if picked else ink["label"])
        label = name if d.textlength(name, font=font) <= room else HOME_LABELS.get(name, name)
        self.home_say(d, ((x0 + x1) / 2, y1 + dy), self.fit(d, label, font, room), font, fill, "mm", ink)

    def home_grid(self, apps, cols, first, rows_fit):
        """The background with every tile on it, unpicked: kept until something about it changes."""
        from ..fine import ImageDraw
        style = self.home_style()
        key = (style, self.wall[0], tuple(a for a, _ in apps), cols, first, rows_fit, self.fb.w, self.fb.h,
               self.games_face(), self.home_small())
        if self.home_base[0] != key:
            base = self.wall[1].copy()
            bd = ImageDraw.Draw(base)
            slots = home_layout(len(apps), cols)
            if style == "Glass":
                shade, pad = self.home_glow(None, "shadow")
            shown = [(name, self.card_box(k, slots, cols, first)) for k, (name, _) in enumerate(apps)
                     if first <= slots[k][0] < first + rows_fit]
            self.home_tiles = [(int(box[0]), int(box[1])) for _, box in shown]   # (where each one's drawn)
            if style == "Cards":                     # the cards, a little see-through (white ones, over a pale
                from ..fine import Image             # background)
                layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
                ld = ImageDraw.Draw(layer)
                pale = self.home_pale()
                for _, box in shown:
                    ld.rounded_rectangle(box, radius=self.card_r(), fill=(PALE_CARD + (CARD_SOLID[0],)) if pale
                                         else CARD + (CARD_SOLID[1],),
                                         outline=(PALE_CARD_LINE if pale else CARD_LINE) + (255,))
                base = base.convert("RGBA")
                base.alpha_composite(layer)
                base = base.convert("RGB")
                bd = ImageDraw.Draw(base)
            for name, box in shown:
                if style == "Glass":
                    base.paste(shade, (int(box[0]) - pad, int(box[1]) - pad + 3), shade)
                self.home_card(bd, base, name, box, False, self.home_pitch(cols))
            self.home_base = (key, base)
        img = self.home_base[1].copy()
        return img, ImageDraw.Draw(img)

    def home_wx_icon(self, img, sky, size, at):
        """The sky's icon, on the background. Over a pale one, a soft shadow behind it: its cloud is as pale."""
        icon = self.wx_icon(sky, size, pale=False)
        if self.home_pale():
            from ..fine import Image
            from PIL import ImageFilter
            key = ("wx_shade", sky, size, scale())
            if key not in self.icons:
                pad = 6
                shade = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
                shade.paste(Image.new("RGBA", (size, size), (40, 50, 70, 120)), (pad, pad), icon)
                self.icons[key] = (shade.filter(ImageFilter.GaussianBlur(2.5)), pad)
            shade, pad = self.icons[key]
            img.paste(shade, (int(at[0]) - pad, int(at[1]) - pad + 1), shade)
        img.paste(icon, (int(at[0]), int(at[1])), icon)

    def home_widget(self, img, d):
        """The top right of the home screen when nothing is playing: the temperature and the sky, and under them
        the weather in words and today's high and low."""
        F, W, style, ink = self.fonts, self.fb.w, self.home_style(), self.home_ink()
        said = self.wx_said()
        if not said:
            return
        temp, sky, words, hilo = said
        say = self.home_say
        clock_x, date_x = self.home_head             # (where the time and the date end: kept clear of)
        if style == "Cards":                         # between thin lines: the sky, now, today's high and low
            words = self.fit(d, words, F["home4_small"], 150)
            for part in ("all", "no high and low", "no words"):   # (a narrow screen: what fits beside the time)
                if part == "no words":
                    words = ""
                x_hilo = W - 22 - d.textlength(hilo, font=F["home4_date"])
                line2 = x_hilo - 16 if part == "all" else W - 6   # (no high and low: now at the right margin)
                x_tc = line2 - 16 - max(d.textlength(temp, font=F["home4_temp"]),
                                        d.textlength(words, font=F["home4_small"]))
                x_icon = x_tc - 10 - 52
                line1 = x_icon - 16
                if line1 >= max(clock_x, date_x) + 16:
                    break
            line = CARD_LINE if ink is INK["light"] else self.home_line(ink, 60)
            d.line((line1, 30, line1, 92), fill=line, width=1)
            self.home_wx_icon(img, sky, 52, (x_icon, 34))
            say(d, (x_tc, 26), temp, F["home4_temp"], ink["text"], "la", ink)
            if words:
                say(d, (x_tc, 80), words, F["home4_small"], ink["body"], "lm", ink)
            if part == "all":
                d.line((line2, 30, line2, 92), fill=line, width=1)
                say(d, (x_hilo, 80), hilo, F["home4_date"], co_mix(self.home_accent(ink), ink["text"], 0.35), "lm",
                    ink)
        elif style == "Bright":
            self.home_wx_icon(img, sky, 64, (W - 24 - 64, 16))
            say(d, (W - 24 - 64 - 10, 68), temp, F["home1_clock"], ink["text"], "rs", ink)
            room = min(300, W - 24 - date_x - 20)      # (beside the date: a narrow screen's, less)
            line = self.wx_line(d, words, hilo, F["home1_date"], room)
            say(d, (W - 24, 96), line, F["home1_date"], ink["body"], "rs", ink)
        else:
            x1 = W - self.HOME_X
            self.home_wx_icon(img, sky, 52, (x1 - 52, 21))
            say(d, (x1 - 52 - 14, 66), temp, F["wx_temp"], ink["text"], "rs", ink)
            room = min(300, x1 - date_x - 20)          # (beside the date: a narrow screen's, less)
            say(d, (x1, 95), self.wx_line(d, words, hilo, F["home_date"], room), F["home_date"],
                ink["date"], "rs", ink)

    def wx_said(self):
        """The weather for the home screen's top right: (now, the sky's icon, the weather in words, today's high and
        low). None with none to show: none fetched yet, or no place set (Weather > Location)."""
        wx = self.weather.data
        if not wx or not self.setting("location"):
            return None
        today = (wx.get("days") or [{}])[0]
        return (self.deg(wx.get("temp")), wx_icon_name(wx.get("code"), wx.get("is_day", True)),
                wx_words(wx.get("code"))[0], f"{self.deg(today.get('hi'))} / {self.deg(today.get('lo'))}")

    def wx_line(self, d, words, hilo, font, room):
        """The weather's line beside the date (Bright's, Glass's), in room: its words cut short to fit (left out
        rather than cut to a letter or two), today's high and low always there."""
        tail = f"  ·  {hilo}"
        cut = self.fit(d, words, font, room - d.textlength(tail, font=font))
        if cut != words and len(cut.rstrip("…").strip()) < 4:
            return hilo
        return cut + tail

    def hour_min(self, hhmm):
        try:
            t = time.strptime(hhmm, "%H:%M")
        except ValueError:
            return hhmm
        return time.strftime("%H:%M" if self.setting("clock") == "24-hour" else "%-I:%M %p", t)

    home_head = (0, 0)       # where the time ends, across, and the date under it (home_clock(): the weather keeps
                             # clear of them, on a narrow screen)

    def home_clock(self, d):
        """The time, big, and the date under it."""
        F, style, ink = self.fonts, self.home_style(), self.home_ink()
        t = time.localtime()
        hm = self.clock_text(t, ampm=False)
        twelve = self.setting("clock") != "24-hour"
        date = time.strftime("%A, %B ", t) + str(t.tm_mday)
        say = self.home_say
        ampm = time.strftime("%p", t) if twelve else ""
        if style == "Cards":                         # an accent line beside it, a little calendar by the date
            top = self.HOME_TOP
            d.rounded_rectangle((16, top + 8, 20, top + 84), radius=2, fill=self.home_accent(ink))
            say(d, (31, top + 50), hm, F["home4_clock"], ink["text"], "ls", ink)
            x = 31 + d.textlength(hm, font=F["home4_clock"])
            if twelve:
                say(d, (x + 9, top + 34), ampm, F["home4_date"], ink["text"], "ls", ink)
                x += 9 + d.textlength(ampm, font=F["home4_date"])
            cy = top + 72
            d.rounded_rectangle((33, cy - 6, 47, cy + 8), radius=3, outline=ink["body"], width=2)
            d.line((33, cy - 1, 47, cy - 1), fill=ink["body"], width=2)
            for k in (37, 43):
                d.line((k, cy - 9, k, cy - 4), fill=ink["body"], width=2)
            say(d, (57, cy + 1), date, F["home4_date"], ink["body"], "lm", ink)
            self.home_head = (x, 57 + d.textlength(date, font=F["home4_date"]))
        elif style == "Bright":
            say(d, (23, 68), hm, F["home1_clock"], ink["text"], "ls", ink)
            x = 23 + d.textlength(hm, font=F["home1_clock"])
            if twelve:
                say(d, (x + 9, 50), ampm, F["home1_ampm"], ink["body"], "ls", ink)
                x += 9 + d.textlength(ampm, font=F["home1_ampm"])
            say(d, (25, 96), date, F["home1_date"], ink["body"], "ls", ink)
            self.home_head = (x, 25 + d.textlength(date, font=F["home1_date"]))
        else:
            x = self.HOME_X - 2                        # (the figures' own margin)
            say(d, (x, 66), hm, F["home_clock"], ink["text"], "ls", ink)
            x += d.textlength(hm, font=F["home_clock"])
            if twelve:
                say(d, (x + 9, 47), ampm, F["home_ampm"], ink["text"], "ls", ink)
                x += 9 + d.textlength(ampm, font=F["home_ampm"])
            say(d, (self.HOME_X, 95), date, F["home_date"], ink["date"], "ls", ink)
            self.home_head = (x, self.HOME_X + d.textlength(date, font=F["home_date"]))

    def home_playing(self, img, d):
        """What's playing, top right, for a few seconds."""
        it = self.cur
        radio = self.kind == "radio"
        title = it["title"] if radio else (self.meta.get("title") or it["title"])
        sub = (self.meta.get("song") or it.get("sub") or "") if radio else (it.get("sub") or "")
        head = "PAUSED" if self.paused else "ON THE RADIO" if radio else "NOW PLAYING"
        self.home_panel(img, d, head, title, sub, "Radio" if radio else "Music")

    def home_lobby(self, img, d, e, n):
        """Another of yours playing a game, top right (while nothing's popped up there): whose, which, and with whom;
        a tap on it watches it (or joins it, for one that can't be watched)."""
        head, title, sub = self.lobby_words(e, n)
        box = self.home_panel(img, d, head.upper(), title, sub, "Games")
        if e["watch"] or e["join"]:
            self.tappable(box, "keys", "x" if e["watch"] else "select")

    def home_panel(self, img, d, head, title, sub, tile):
        """A card top right (what's playing, another's game): a few words over its title, and a line under it, in a
        tile's colour (Music's, Radio's, Games'). Its box. (Over a pale background: a light one, its words dark.)"""
        from ..fine import Image, ImageDraw
        F, W, style, ink, pale = self.fonts, self.fb.w, self.home_style(), self.home_ink(), self.home_pale()
        if style in ("Bright", "Cards"):           # a card
            x0, x1, y0 = W - 296, W - 20, 18 if style == "Bright" else self.HOME_TOP + 8
            if pale:
                d.rounded_rectangle((x0, y0, x1, y0 + 78), radius=14 if style == "Bright" else 12, fill=PALE_CARD,
                                    outline=PALE_CARD_LINE)
            elif style == "Bright":
                d.rounded_rectangle((x0, y0, x1, y0 + 78), radius=14, fill=ROW)
            else:
                d.rounded_rectangle((x0, y0, x1, y0 + 78), radius=12, fill=CARD, outline=CARD_LINE)
            d.text((x0 + 18, y0 + 17), self.fit(d, head, F["key"], x1 - x0 - 36), font=F["key"],
                   fill=self.home_accent(ink) if pale else ACCENT, anchor="lm")
            d.text((x0 + 18, y0 + 42), self.fit(d, title, F["row_b"], x1 - x0 - 36), font=F["row_b"],
                   fill=ink["text"] if pale else TEXT, anchor="lm")
            if sub:
                d.text((x0 + 18, y0 + 63), self.fit(d, sub, F["small"], x1 - x0 - 36), font=F["small"],
                       fill=ink["body"] if pale else BODY, anchor="lm")
            return x0, y0, x1, y0 + 78
        x0, y0, x1, y1 = W - self.HOME_X - 280, 20, W - self.HOME_X, 98   # a panel like the tiles, in Music's or
        tint = tile_tint(tile)                                             # Radio's colour (or Games')
        key = ("panel", tint, x1 - x0, y1 - y0, pale)
        if key not in self.icons:
            w, h = int(x1 - x0), int(y1 - y0)
            grad = Image.linear_gradient("L").resize((w, h))
            foot, top, edge = mix(TILE_BOTTOM, tint, 0.2), mix(TILE_TOP, tint, 0.32), mix((66, 72, 84), tint, 0.5)
            if pale:                                   # (light glass, as the tiles are over it)
                foot, top = mix(PALE_BOTTOM, tint, 0.3), mix(PALE_TOP, tint, 0.12)
                edge = mix((255, 255, 255), tint, 0.45)
            panel = Image.composite(Image.new("RGBA", (w, h), foot + (255,)), Image.new("RGBA", (w, h), top + (255,)),
                                    grad)
            shape = Image.new("L", (w, h), 0)
            ImageDraw.Draw(shape).rounded_rectangle((0, 0, w - 1, h - 1), radius=16, fill=255)
            ImageDraw.Draw(panel).rounded_rectangle((0, 0, w - 1, h - 1), radius=16, outline=edge + (255,), width=1)
            panel.putalpha(shape)
            shade = None
            if pale:                                   # (a soft shadow under it, as the light tiles have)
                from PIL import ImageFilter
                shade = Image.new("RGBA", (w + 28, h + 28), (0, 0, 0, 0))
                ImageDraw.Draw(shade).rounded_rectangle((14, 14, 14 + w, 14 + h), radius=16, fill=(0, 0, 0, 56))
                shade = shade.filter(ImageFilter.GaussianBlur(5))
            self.icons[key] = (panel, shade)
        panel, shade = self.icons[key]
        if shade is not None:
            img.paste(shade, (int(x0) - 14, int(y0) - 14 + 3), shade)
        img.paste(panel, (int(x0), int(y0)), panel)
        room = x1 - x0 - 36
        d.text((x0 + 18, y0 + 19), self.fit(d, head, F["home_pop_head"], room), font=F["home_pop_head"],
               fill=mix(tint, PALE_GLYPH, 0.4) if pale else mix(tint, (255, 255, 255), 0.45), anchor="lm")
        d.text((x0 + 18, y0 + 42), self.fit(d, title, F["home_pop_title"], room), font=F["home_pop_title"],
               fill=ink["text"] if pale else TEXT, anchor="lm")
        if sub:
            d.text((x0 + 18, y0 + 62), self.fit(d, sub, F["home_pop_sub"], room), font=F["home_pop_sub"],
                   fill=ink["body"] if pale else DATE, anchor="lm")
        return x0, y0, x1, y1

    def home_footer4(self, d, hints, note):
        """Cards's buttons along the bottom: rings round the letters, thin lines between them, and the app's line on
        the right with three little slants before it."""
        F, W, H, ink = self.fonts, self.fb.w, self.fb.h, self.home_ink()
        light = ink is INK["light"]
        y, x = H - self.FOOTER // 2, 20
        say, small = self.home_say, F["home4_small"]
        for n, (k, label) in enumerate(hints):
            if n:
                d.line((x - 9, y - 9, x - 9, y + 9), fill=LINE if light else self.home_line(ink), width=1)
            x0, w = x, self.key_w(d, k)
            if len(k) == 1:
                d.ellipse((x, y - 11, x + w, y + 11), outline=ink["ring"], width=2)
            else:
                d.rounded_rectangle((x, y - 11, x + w, y + 11), radius=11, outline=ink["ring"], width=2)
            say(d, (x + w / 2, y), k, F["key"], ink["text"], "mm", ink)
            x += w + 7
            say(d, (x, y), label, small, ink["body"], "lm", ink)
            x += d.textlength(label, font=small) + 18
            self.tap_hint(x0 - 9, x - 9, H - self.FOOTER, H, k)
        if note and x + d.textlength(note, font=small) < W - 20:
            say(d, (W - 20, y), note, small, ink["muted"] if light else ink["body"], "rm", ink)
            if x + 34 + d.textlength(note, font=small) < W - 20:   # (a long line goes without them)
                mx = W - 20 - d.textlength(note, font=small) - 14
                for j in range(3):
                    sx = mx - (2 - j) * 9
                    d.polygon([(sx - 7, y + 4), (sx - 3, y - 4), (sx + 2, y - 4), (sx - 2, y + 4)],
                              fill=self.home_accent(ink))
        self.msg_pill(d)

    def home_dots(self, d, page, pages):
        """A dot for each page of apps, under them: this page's in the accent. A tap on one: that page."""
        if pages < 2:
            return
        W, H, ink = self.fb.w, self.fb.h, self.home_ink()
        small = self.home_small()
        u = 1.5 if small else 1                        # (a 1.69 inch LCD's: bigger, to see on that little glass,
        y, apart = H - self.FOOTER - (10 if small else self.PAGE_FOOT // 2), self.PAGE_DOTS * u   # and lower)
        for p in range(pages):
            cx = W / 2 + (p - (pages - 1) / 2) * apart
            r = (4.5 if p == page else 3.5) * u
            d.ellipse((cx - r, y - r, cx + r, y + r),
                      fill=self.home_accent(ink) if p == page else self.home_quiet(y, ink))
            self.tappable((cx - apart / 2, y - 14, cx + apart / 2, y + 14), "home_page", p)

    def render_home(self):
        if self.home_style() == "Lines":               # (drawn its own way)
            return self.render_home_lines()
        style = self.home_style()
        apps = self.home_apps()
        n = len(apps)
        cols, rows_fit = self.page_grid()
        sel = self.home_sel % n
        page = sel // (cols * rows_fit)
        first = page * rows_fit                        # (the page's first row)
        self.home_wall()
        img, d = self.home_grid(apps, cols, first, rows_fit)

        self.home_clock(d)
        lobby = None if self.now_popped() else self.lobby_now()
        if self.now_popped():                          # what's playing, top right, for a few seconds
            self.home_playing(img, d)
        elif lobby is not None:                        # (another of yours playing a game: to watch, or join)
            self.home_lobby(img, d, *lobby)
        else:                                          # (the weather, once there's a place for it)
            self.home_widget(img, d)

        # the picked app, marked; a dot on what's playing
        slots = home_layout(n, cols)
        self.home_card(d, img, apps[sel][0], self.card_box(sel, slots, cols, first), True, self.home_pitch(cols))
        pitch, below = self.home_pitch(cols), max(self.home_geometry()[3], 0) + 12   # (each app: its tile and its name)
        for k in range(n):
            if first <= slots[k][0] < first + rows_fit:
                x0, y0, x1, y1 = self.card_box(k, slots, cols, first)
                cx = (x0 + x1) / 2
                self.tappable((min(x0, cx - pitch / 2 + 2), y0 - 8, max(x1, cx + pitch / 2 - 2), y1 + below),
                              "sel", "attr", "home_sel", k)
        playing = {"audio": "Music", "radio": "Radio"}.get(self.kind) if self.playing_now() else None
        for k, (name, _) in enumerate(apps):
            if name == playing and first <= slots[k][0] < first + rows_fit:
                x0, y0, x1, y1 = self.card_box(k, slots, cols, first)
                if style == "Bright":
                    d.ellipse((x1 - 13, y0 - 3, x1 + 5, y0 + 15), fill=BG)
                    d.ellipse((x1 - 10, y0, x1 + 2, y0 + 12), fill=ACCENT)
                elif style == "Cards":
                    d.ellipse((x1 - 22, y0 + 10, x1 - 10, y0 + 22), fill=ACCENT)
                else:
                    d.ellipse((x1 - 10, y0 - 4, x1 + 4, y0 + 10), fill=ACCENT, outline=BG, width=2)
        self.home_dots(d, page, self.home_pages(n))

        hints = [("A", "Open")]
        if self.now_popped():                          # (START opens it any time; said while it's up)
            hints.append(("START", "Now playing"))
        hints += self.lobby_hints()                    # (X: watch another's game; SELECT: join it)
        if not self.lcd_screen():                      # (a 1.69 inch LCD as its screen: no terminal to go to)
            hints.append(("Y", "Terminal"))
        name_sel, tab_sel = apps[sel]
        about = HOME_ICONS.get(name_sel, (None, ""))[1]
        if not about and tab_sel is not None:
            about = LIBRARY[tab_sel].get("about", "")
        if style == "Cards":
            self.home_footer4(d, hints, about)
        else:                                          # (straight on the background, in its ink)
            self.footer(d, hints, right=about, plain=True, ink=self.home_foot_ink())
        self.fb.show(img)

    # -- Lines: each app drawn in lines, nothing behind it ------------------------------------------------------------
    LINES_X, LINES_EDGE = 20, 28                     # the apps' margins left and right; the buttons', along the bottom
    LINES_WIDEST = 200                               # an app's place no wider than this (an ultrawide's: together, in
                                                     # the middle)
    LINES_ICON = (96, 150)                           # an icon, at most: on any screen; on a 1.69 inch LCD
    LINES_QUIET = {"light": 0.5, "white": 0.7, "dark": 0.62}   # what isn't picked: this much of the words' colour in
                                                     # the background's (by its ink: INK)
    LINES_PICK = (0.24, 18, 3)                       # the panel round the app picked: this much of the accent in the
                                                     # background's colour; how round its corners are; its edge, in the
                                                     # accent, this wide
    LINES_INSET = 0.15                               # ...a line icon's drawing: about this much of its square in from
                                                     # its edges (the panel's as far above it as below the name)
    LINES_MARKS = 89                                 # the WiFi and the battery, by the date: their middle (the date's)
    LINES_GAP = 14                                   # ...this far after the date, and from each other

    def lines_layout(self, n, page):
        """Lines: where each app on a page goes: [(which app, its place (x0, y0, x1, y1), its icon's top left, the
        icon's size, its name's middle)]. A short last row is in the middle, and so is a page with rows to spare."""
        cols, rows = self.page_grid()
        per = cols * rows
        first = page * per
        here = max(0, min(per, n - first))
        W, H, small = self.fb.w, self.fb.h, self.home_small()
        top = self.home_top()
        cw = min((W - 2 * self.LINES_X) / cols, self.LINES_WIDEST)
        ch = (H - self.FOOTER - self.home_foot() - top) / rows
        name_h, gap = (30, 12) if small else (22, 10)   # (its name's height, and how far under its icon)
        size = int(min(self.LINES_ICON[small], cw - (56 if small else 44), ch - name_h - gap - (30 if small else 26)))
        size -= size % 2
        slots = home_layout(here, cols)
        left = (W - cols * cw) / 2
        top += (rows - -(-here // cols)) * ch / 2
        out = []
        for j, (r, c) in enumerate(slots):
            x0, y0 = left + c * cw, top + r * ch
            ix, iy = round(x0 + (cw - size) / 2), round(y0 + (ch - (size + gap + name_h)) / 2)
            out.append((first + j, (x0, y0, x0 + cw, y0 + ch), (ix, iy), size,
                        (x0 + cw / 2, iy + size + gap + name_h / 2)))
        return out

    def lines_panel(self, cell, at, name_at, size):
        """Lines: the panel round an app when it's picked (its icon, size across, and its name in it): its box. Its
        edges as far from what's seen of them on each side: across, the icon's middle in the panel's; down, as far
        above the icon's drawing (LINES_INSET into its square) as below its name's letters (a tail under the line
        apart). The box's last pixels are drawn too (as PIL draws a box)."""
        small = self.home_small()
        under = 22 if small else 18                    # (its name's middle to the panel's foot, as ever, before it's
        x0, y0, y1 = int(cell[0]) + 5, at[1] - 9, math.ceil(name_at[1]) + under   # moved to the middle)
        x1 = 2 * at[0] + size - 1 - x0                 # (the icon's middle: half way across its pixels)
        font = self.fonts["home1_label_bl" if small else "home5_label_b"]
        seen_top, seen_foot = at[1] + self.LINES_INSET * size, name_at[1] + font.getbbox("H", anchor="mm")[3]
        shift = round(((seen_top - y0) - (y1 + 1 - seen_foot)) / 2)
        return x0, y0 + shift, x1, y1 + shift

    def home_quiet(self, y, ink=None):
        """The colour of what's quiet on the background (Lines' apps that aren't picked; the other pages' dots), this
        far down the screen: the background's there, part of the way to its words'."""
        ink = ink or self.home_ink()
        kind = next((k for k, v in INK.items() if v is ink), "light")
        return mix(self.home_tone(y), ink["text"], self.LINES_QUIET[kind])

    def lines_warn(self, ink=None):
        """Lines: the colour for what's wrong (no WiFi, a battery nearly flat), to read on the background."""
        ink = ink or self.home_ink()
        return WARN if ink is INK["light"] else (255, 226, 214) if ink is INK["white"] else (176, 44, 44)

    def lines_icon(self, name, size):
        """Lines: an app's icon, to draw through in a colour (home.py's draw_line_icon), kept."""
        s = scale()
        key = ("lines", name, size, s)
        if key not in self.icons:                      # (as finely as the screen's drawn: fine.py)
            self.icons[key] = made_fine(draw_line_icon(name, size * s), s)
        return self.icons[key]

    def lines_app(self, d, img, name, cell, at, size, name_at, picked, playing=False):
        """Lines: one app, its icon and its name under it. Quiet; or picked: a panel round it, tinted with the accent
        and edged in it, its icon and its name as bright as the time (the name bold), to see at a glance."""
        F, ink, small = self.fonts, self.home_ink(), self.home_small()
        shape = self.lines_icon(name, size)
        if picked:
            share, r, edge = self.LINES_PICK
            box = self.lines_panel(cell, at, name_at, size)
            accent = self.home_accent(ink)
            d.rounded_rectangle(box, radius=r, fill=mix(self.home_tone((box[1] + box[3]) / 2), accent, share),
                                outline=accent, width=edge)
        elif ink["shade"]:                             # (over a strong colour: a soft shadow under it, as its words')
            img.paste(mix(self.home_tone(at[1] + size), (0, 0, 0), ink["shade"]), (at[0], at[1] + 1), shape)
        img.paste(ink["text"] if picked else self.home_quiet(at[1] + size / 2, ink), at, shape)
        font = F[("home1_label_bl" if picked else "home_label_l") if small
                 else ("home5_label_b" if picked else "home5_label")]
        said = self.fit(d, name, font, cell[2] - cell[0] - 34)
        if picked:                                     # (on its panel: no shadow)
            d.text(name_at, said, font=font, fill=ink["text"], anchor="mm")
        else:
            self.home_say(d, name_at, said, font, self.home_quiet(name_at[1], ink), "mm", ink)
        if playing:                                    # (what's playing: a dot before its name, in the accent)
            r = 5 if small else 3.5
            cx = name_at[0] - d.textlength(said, font=font) / 2 - r - (9 if small else 7)
            d.ellipse((cx - r, name_at[1] - r, cx + r, name_at[1] + r),
                      fill=ink["text"] if picked else self.home_accent(ink))

    def lines_marks(self, d, x, y, most):
        """Lines: small, after the date (which ends at x): the WiFi (struck through when there's none; said, when
        it's this Pietato's own hotspot) and a handheld's battery (how full, and its percent; in the accent while it
        charges), as many of them as end by `most` (the weather's line, said whole, comes first). Where they end."""
        F, ink, say = self.fonts, self.home_ink(), self.home_say
        font, dim, warn = F["home4_small"], self.home_quiet(y, ink), self.lines_warn(ink)
        if x + self.LINES_GAP + WIFI_SIZE[0] > most:
            return x
        bars, up = wifi_bars(wifi_quality()), self.hotspot_st["up"]
        struck = bars == 0 and not up
        lit, unlit = wifi_marks(bars, struck, getattr(d, "s", 1))
        at = (int(x + self.LINES_GAP), int(y - WIFI_SIZE[1] / 2 - 1))
        d.bitmap(at, unlit, fill=mix(self.home_tone(y), ink["text"], 0.22))
        d.bitmap(at, lit, fill=warn if struck else ink["date"])
        x += self.LINES_GAP + WIFI_SIZE[0]
        if bars == 0 and up and x + 7 + d.textlength("Hotspot", font=font) <= most:
            say(d, (x + 7, y), "Hotspot", font, ink["body"], "lm", ink)
            x += 7 + d.textlength("Hotspot", font=font)
        b = battery() if is_handheld() else None
        if b and x + self.LINES_GAP + 29 <= most:
            percent, charging = b
            low = percent <= LOW_BATTERY and not charging
            edge = warn if low else dim
            x += self.LINES_GAP
            d.rounded_rectangle((x, y - 7, x + 25, y + 7), radius=3, outline=edge, width=2)
            d.rounded_rectangle((x + 26, y - 3, x + 29, y + 3), radius=1, fill=edge)
            full = 19 * max(0, min(100, percent)) / 100
            if full >= 1:
                d.rectangle((x + 3, y - 4, x + 3 + full, y + 4),
                            fill=warn if low else self.home_accent(ink) if charging else ink["date"])
            text = f"{percent}%"
            if x + 36 + d.textlength(text, font=font) <= most:
                say(d, (x + 36, y), text, font, warn if low else ink["body"], "lm", ink)
                x += 36 + d.textlength(text, font=font)
            else:                                      # (no room for its percent: just how full it looks)
                x += 29
        return x

    def lines_note(self, d, head, title, sub):
        """Lines: a few words top right, in the weather's place (what's playing, another of yours playing a game): a
        line in the accent, its title under it, and under that what goes with it (as many of its parts as fit,
        whole), straight on the background, clear of the time and the date. Their box."""
        F, W, ink, say = self.fonts, self.fb.w, self.home_ink(), self.home_say
        small, bold, plain = F["home5_head"], F["home_pop_title"], F["home4_small"]
        x1 = W - self.HOME_X
        clock_x, date_x = self.home_head
        room, under = max(120, min(360, x1 - clock_x - 28)), max(120, min(360, x1 - date_x - 28))
        head, title = self.fit(d, head, small, room), self.fit(d, title, bold, room)
        parts = [p for p in (sub or "").split("  ·  ") if p]
        if len(parts) == 1:                            # (a song's name: cut short to fit)
            parts = [self.fit(d, parts[0], plain, under)]
        while parts and d.textlength("  ·  ".join(parts), font=plain) > under:
            parts.pop()                                # (a game's: its console, who with, who's watching)
        sub = "  ·  ".join(parts)
        say(d, (x1, 34), head, small, self.home_accent(ink), "rm", ink)
        say(d, (x1, 59), title, bold, ink["text"], "rm", ink)
        if sub:
            say(d, (x1, self.LINES_MARKS), sub, plain, ink["body"], "rm", ink)
        wide = max(d.textlength(head, font=small), d.textlength(title, font=bold), d.textlength(sub, font=plain))
        return x1 - wide - 8, 20, W - 8, 104

    def lines_foot(self, d, hints, note):
        """Lines: its buttons along the bottom, as quiet as the rest: a ring round each one's letter, what it does
        beside it, and the picked app's line on the right, straight on the background (no line over them)."""
        F, W, H, ink, say = self.fonts, self.fb.w, self.fb.h, self.home_ink(), self.home_say
        y, x, font = H - self.FOOTER // 2, self.LINES_EDGE, F["home_foot"]
        quiet = self.home_quiet(y, ink)
        for k, label in hints:
            x0, w = x, self.key_w(d, k)
            if len(k) == 1:
                d.ellipse((x, y - 11, x + w, y + 11), outline=quiet, width=2)
            else:
                d.rounded_rectangle((x, y - 11, x + w, y + 11), radius=11, outline=quiet, width=2)
            say(d, (x + w / 2, y), k, F["key"], ink["text"], "mm", ink)
            x += w + 8
            say(d, (x, y), label, font, ink["body"], "lm", ink)
            x += d.textlength(label, font=font) + 22
            self.tap_hint(x0 - 9, x - 11, H - self.FOOTER, H, k)
        if note and x + d.textlength(note, font=font) <= W - self.LINES_EDGE:
            say(d, (W - self.LINES_EDGE, y), note, font, quiet, "rm", ink)
        self.msg_pill(d)

    def render_home_lines(self):
        """The home screen, in lines: the page of apps the one picked is on (kept, with none of them picked, until
        something about it changes), the one picked drawn over its place; the time and the weather as Glass has
        them, the WiFi and the battery by the date; the pages' dots, and the buttons along the bottom with the app's
        line."""
        from ..fine import ImageDraw
        W, H = self.fb.w, self.fb.h
        apps = self.home_apps()
        n = len(apps)
        sel = self.home_sel % n
        cols, rows = self.page_grid()
        page = sel // (cols * rows)
        self.home_wall()
        places = self.lines_layout(n, page)
        key = ("Lines", self.wall[0], tuple(a for a, _ in apps), cols, rows, page, W, H, self.home_small())
        if self.home_base[0] != key:
            base = self.wall[1].copy()
            bd = ImageDraw.Draw(base)
            for k, cell, at, size, name_at in places:
                self.lines_app(bd, base, apps[k][0], cell, at, size, name_at, False)
            self.home_base = (key, base)
        img = self.home_base[1].copy()
        d = ImageDraw.Draw(img)

        self.home_clock(d)                             # (the time and the date, then the WiFi and the battery by it,
        lobby = None if self.now_popped() else self.lobby_now()   # in the room the weather's line leaves them)
        wx = None if self.now_popped() or lobby is not None else self.wx_said()
        most = W
        if wx:
            line = f"{wx[2]}  ·  {wx[3]}"
            most = W - self.HOME_X - 20 - min(300, d.textlength(line, font=self.fonts["home_date"]))
        self.home_head = (self.home_head[0], self.lines_marks(d, self.home_head[1], self.LINES_MARKS, most))
        if self.now_popped():                          # what's playing, top right, for a few seconds
            it, radio = self.cur, self.kind == "radio"
            title = it["title"] if radio else (self.meta.get("title") or it["title"])
            sub = (self.meta.get("song") or it.get("sub") or "") if radio else (it.get("sub") or "")
            self.lines_note(d, "Paused" if self.paused else "On the radio" if radio else "Now playing", title, sub)
        elif lobby is not None:                        # (another of yours playing a game: to watch, or join)
            box = self.lines_note(d, *self.lobby_words(*lobby))
            if lobby[0]["watch"] or lobby[0]["join"]:
                self.tappable(box, "keys", "x" if lobby[0]["watch"] else "select")
        else:                                          # (the weather, once there's a place for it)
            self.home_widget(img, d)

        playing = {"audio": "Music", "radio": "Radio"}.get(self.kind) if self.playing_now() else None
        for k, cell, at, size, name_at in places:
            self.tappable(cell, "sel", "attr", "home_sel", k)
            if k == sel or apps[k][0] == playing:      # (as it's drawn on the page, quiet: gone; then as it is now)
                x0, y0, x1, y1 = self.lines_panel(cell, at, name_at, size)
                box = (x0 - 2, y0 - 2, x1 + 2, y1 + 2)
                img.paste(self.wall[1].crop(box), box[:2])
                self.lines_app(d, img, apps[k][0], cell, at, size, name_at, k == sel, apps[k][0] == playing)
        self.home_dots(d, page, self.home_pages(n))

        hints = [("A", "Open")]
        if self.now_popped():                          # (START opens it any time; said while it's up)
            hints.append(("START", "Now playing"))
        hints += self.lobby_hints()                    # (X: watch another's game; SELECT: join it)
        if not self.lcd_screen():                      # (a 1.69 inch LCD as its screen: no terminal to go to)
            hints.append(("Y", "Terminal"))
        name_sel, tab_sel = apps[sel]
        about = HOME_ICONS.get(name_sel, (None, ""))[1]
        if not about and tab_sel is not None:
            about = LIBRARY[tab_sel].get("about", "")
        self.lines_foot(d, hints, about)
        self.fb.show(img)
