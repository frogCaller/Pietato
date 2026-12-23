"""Apps (and Games): a world in a box, its numbers beside it, and START's options."""
import math
import time

from ..theme import ACCENT, BG, BODY, co_mix, LINE, look, MUTED, PILL, PILL_TEXT, ROW, TEXT
from ..library import LIBRARY
from ..sims import SIM_BOX, SIM_FLOOR, SIM_FULL, SIM_IN, SIM_PANEL
from ..fishtank import FishTank, fish_default
from .fishtank import FISH_WAYS
from ..backlight import Backlight
from ..clock import Clock
from ..notes import Notes
from ..fortune import Fortune
from ..snake import Snake, SNAKE_STOPPED
from ..soundboard import Soundboard
from ..bandstage import BandStage
from ..rottenpage import Rotten


SIMS = {s.key: s for s in (Clock, Notes, Fortune, FishTank, Backlight, Soundboard, BandStage, Snake, Rotten)}
CLOCK_KEYS = {"a": "look", "up": "colour", "down": "colour", "left": "font", "right": "font",
              "x": "background", "y": "date"}    # the Clock's buttons: the option each changes (its seconds: START's)


class SimScreen:
    """Apps (and Games): a world in a box, its numbers beside it, and START's options."""

    # -- Apps' little worlds to watch -------------------------------------------------------------------
    def on_sim_page(self):
        return self.active and self.view == "list" and self.tab_type() == "sim"

    @staticmethod
    def sim_rows(kind):
        """START's card: the sim's options, then Full screen (but for one that's always the whole screen), then what
        A does something on (the Clock's Set the time): rows with no choices (None)."""
        return (tuple(kind.options) + (() if getattr(kind, "whole", False) else (SIM_FULL,))
                + tuple((k, label, None, None) for k, label in getattr(kind, "actions", ())))

    def sim_value(self, kind, key):
        """One of a sim's options as you left it (kept with your settings), or its usual one. (None: a row A does
        something on has none.)"""
        for k, _, ways, default in self.sim_rows(kind):
            if k == key and ways is None:
                return None
            if k == key:
                v = self.setting("sim_full" if k == "full" else f"sim_{kind.key}_{k}")
                if kind is FishTank and k == "kind" and v not in ways:
                    default = fish_default(self.own_name())   # (a fish of its own, till you pick one)
                if (look() == "Light" and kind.pale_defaults.get(k) in ways   # (a light page: Notes' paper and
                        and all(self.setting(f"sim_{kind.key}_{j}") is None for j in kind.pale_defaults)):   # ink,
                    default = kind.pale_defaults[k]                           # till you pick either)
                return v if v in ways and not isinstance(v, bool) else default
        return None

    def sim_full(self):
        """Full screen: just the sim, on the whole screen (for every sim; the Fish Tank always is). Not the LED
        backlight's page on a Pietato with no LEDs of its own: what it says is beside its box and at its foot, and
        full screen has neither. Nor the Soundboard: its page is the whole of it already, and SELECT there stops the
        sounds."""
        return ((self.setting("sim_full") == "On" or self.sim_whole()) and not self.sim_plain()
                and not self.board_tab() and not self.band_tab())

    def sim_whole(self):
        """The sim on this page is always the whole screen (the Fish Tank): Full screen isn't a choice there."""
        kind = SIMS.get(LIBRARY[self.tab].get("sim")) if self.tab_type() == "sim" else None
        return bool(getattr(kind, "whole", False))

    def sim_plain(self):
        """This page is the LED backlight's on a Pietato with no LEDs of its own: your ESP32 boards' page."""
        return self.tab_type() == "sim" and LIBRARY[self.tab].get("sim") == "glow" and not self.glow_can()

    def sim_paced(self):
        """The sim on this page, if its picture changes only now and then (the Clock: each second), else None."""
        s = self.sims.get(LIBRARY[self.tab].get("sim")) if self.tab_type() == "sim" else None
        return s if getattr(s, "paced", False) else None

    def sim_bare(self):
        """The sim on this page is drawn on the page itself (the Clock): no box, nothing beside it."""
        kind = SIMS.get(LIBRARY[self.tab].get("sim")) if self.tab_type() == "sim" else None
        return bool(getattr(kind, "bare", False))

    def sim_beside(self):
        """The sim on this page has its numbers beside its box (not Snake: its board's in the middle)."""
        kind = SIMS.get(LIBRARY[self.tab].get("sim")) if self.tab_type() == "sim" else None
        return not self.sim_bare() and bool(getattr(kind, "beside", True))

    def sim_layout(self):
        """(the box, its numbers beside it, what changes from one frame to the next) on this screen: on a
        bigger one than the GPi Case's, the box is as much wider and taller, the numbers still at its right. A
        bare sim (the Clock): the page between its bars, all of it. One with nothing beside its box (Snake): the
        box in the middle of the page."""
        W, H = (self.fb.w, self.fb.h) if self.fb else (640, 480)
        dx, dy = W - 640, H - 480
        if self.sim_bare():
            box = (0, SIM_BOX[1], W, SIM_BOX[3] + dy)
            return box, box, box
        if not self.sim_beside():
            x0 = (W - (SIM_BOX[2] - SIM_BOX[0] + dx)) // 2
            box = (x0, SIM_BOX[1], x0 + SIM_BOX[2] - SIM_BOX[0] + dx, SIM_BOX[3] + dy)
            return box, box, box
        box = (SIM_BOX[0], SIM_BOX[1], SIM_BOX[2] + dx, SIM_BOX[3] + dy)
        panel = (SIM_PANEL[0] + dx, SIM_PANEL[1], SIM_PANEL[2] + dx, SIM_PANEL[3] + dy)
        return box, panel, (box[0], box[1], panel[2], panel[3])

    def sim_box(self):
        """The box on the screen, and how far in from its wall the sim keeps: beside its numbers, or
        the whole screen."""
        if self.sim_full():
            return ((0, 0, self.fb.w, self.fb.h) if self.fb else (0, 0, 640, 480)), 0
        return self.sim_layout()[0], 0 if self.sim_bare() else SIM_IN

    def sim_game(self):
        """The sim on this page: made the first time it's opened, with your options, and kept while
        you're elsewhere; its box the size it is now."""
        kind = SIMS[LIBRARY[self.tab]["sim"]]
        (x0, y0, x1, y1), inset = self.sim_box()
        w, h = x1 - x0 - 2 * inset, y1 - y0 - 2 * inset
        s = self.sims.get(kind.key)
        if s is None:
            s = self.sims[kind.key] = kind(w, h, values={k: self.sim_value(kind, k) for k, _, _, _ in kind.options})
            if kind is Snake:
                s.best = self.snake_best()
        elif (s.w, s.h) != (w, h):
            s.refit(w, h)
        if kind is Clock:
            s.hours24 = self.setting("clock") == "24-hour"     # (Settings > Clock)
            s.full = self.sim_full()                           # (full screen: its dial a little smaller)
        if kind is FishTank:
            s.aq = self.aquarium                               # (the fish live on, here and on your others)
            s.bits = self.screen_bits()                        # (its water: shaded for the screen's own colours)
        if kind is Backlight:
            self.glow_page(s)                                  # (the LEDs, as they're lit and set: screens/glow.py)
        if kind is Soundboard:
            self.board_page(s)                                 # (its bank and buttons, as they are: screens/soundboard.py)
        if kind is BandStage:
            self.band_page(s)                                  # (who's on what, the chord, your buttons: screens/band.py)
        if kind is Rotten:
            self.rotten_page(s)                                # (who's playing, or its part in it: screens/rotten.py)
        return s

    def sim_set_full(self, on):
        """SELECT: full screen (just the sim), or back. Kept for next time, for every sim."""
        self.set_setting("sim_full", "On" if on else "Off")
        if self.tab_type() == "sim":
            self.sim_game()                            # (the box grows or shrinks)
        if on and not self.sim_whole():                # (the Fish Tank: full screen whatever this is)
            self.toast("Full screen. SELECT again to leave it", 3)

    def screen_bits(self):
        """How many bits of red, green and blue one of the screen's pixels has: 5, 6 and 5 on a GPi Case's (too few
        for a soft change of colour without steps in it, unless it's shaded for them), 8 each otherwise."""
        fb = self.fb
        fields = getattr(fb, "fields", None)
        if getattr(fb, "bpp", 32) != 16 or not fields or len(fields) != 3:
            return (8, 8, 8)
        try:
            return tuple(max(1, min(8, int(length))) for _, length in fields)
        except (TypeError, ValueError):
            return (8, 8, 8)

    def sim_home(self):
        """HOME on the Sequencer's pages or the Band's, where B is a button of theirs: back to Apps, as START's card
        and B go elsewhere. From any of the Sequencer's pages (the Sequencer, Bounce, the Soundboard's buttons): the
        one it's left on is the one it opens on the next time. In a game of Rotten: its card first (START's). False: not
        on any of them."""
        if not (self.on_sim_page() and (self.board_tab() or self.band_tab() or self.rotten_tab())):
            return False
        if self.rotten_tab():
            if self.rotten_home():
                return True
        elif self.board_tab():
            self.board_open().card = None
        else:
            self.band_open().card = None
        self.sim_close()
        if not self.back_out("sim"):
            self.go_home()
        return True

    def sim_close(self):
        """START's card closes (and the Clock's Set the time, over it): the sim starts again if an option it needs
        that for has changed."""
        self.time_set = None
        if self.sim_opts is None:
            return
        self.sim_opts = None
        s = self.sims.get(LIBRARY[self.tab].get("sim")) if self.tab_type() == "sim" else None
        if s is not None and s.needs_restart():
            s.restart()
        self.dirty = True

    def press_sim(self, name, repeat):
        """A sim: A pauses, X pokes it, Y starts it again, SELECT is full screen, START has its options, B goes back
        to the list. The Clock: press_clock."""
        s = self.sim_game()
        if self.sim_opts is not None:
            return self.press_sim_opts(s, name, repeat)
        if s.key == "sound":                           # (the Soundboard: every button's its own, screens/soundboard.py)
            return self.press_board(s, name, repeat)
        if s.key == "band":                            # (the Band: the same, screens/band.py)
            return self.press_band(s, name, repeat)
        if s.key == "rotten":                          # (Rotten: the same, screens/rotten.py)
            return self.press_rotten(s, name, repeat)
        if s.key in ("notes", "fortune"):              # (Notes, the Fortune Cookie: their own buttons, screens/)
            got = (self.press_notes if s.key == "notes" else self.press_fortune)(s, name, repeat)
            if got is not False:
                return got
        if s.key == "glow":                            # (the LED backlight: its own buttons, screens/glow.py)
            got = self.press_glow(s, name, repeat)
            if got is not False:
                return got
        if name in ("b", "l", "r"):
            return "pass"
        if s.key == "snake" and name in ("up", "down", "left", "right", "a", "x", "y", "start"):
            if not repeat:
                self.press_snake(s, name)
            self.dirty = True
            return None
        if s.key == "clock" and name in CLOCK_KEYS:
            if not repeat:
                self.press_clock(s, name)
            return None
        if s.key == "fish" and name in FISH_WAYS:      # (the Fish Tank: the d-pad swims your fish, for as long as it's
            if not repeat:                             #  held: screens/fishtank.py's fish_steer; let go: release)
                self.fish_hold(name, True)
            return None
        if repeat:
            return None
        full = self.sim_full()
        if s.key == "fish" and name in ("a", "y"):     # (the Fish Tank: A calls your fish; Y's nothing there)
            if name == "a":
                self.aquarium.call()
                self.toast("Here, fish!", 2)
                self.dirty = True
            return None
        if name == "a":
            s.paused = not s.paused
            if full and s.paused:                      # (nothing else on the screen says so)
                self.toast("Paused", 2)
        elif name == "x" and s.poke_label:
            s.poke()
        elif name == "y":
            s.restart()
            s.paused = False
        elif name == "select" and not self.sim_whole():   # (the Fish Tank: the whole screen already, always)
            self.sim_set_full(not full)
        elif name == "start":
            self.sim_opts = 0
        else:
            return None
        self.dirty = True
        return None

    def press_clock(self, s, name):
        """The Clock: A switches between the dial and the figures, left and right go through its fonts, up and down
        its colours, X its backgrounds (on from the last to the first), Y turns the date on or off. Each kept, as
        START's card keeps it, and said (but the dial and the figures: that's plain to see)."""
        if name == "a":
            new = s.a_next()
            for k, v in new.items():
                self.set_setting(f"sim_clock_{k}", v)
            s.configure(new)
            self.dirty = True
            return
        key = CLOCK_KEYS[name]
        label, ways = next((label, list(ways)) for k, label, ways, _ in s.options if k == key)
        cur = s.values.get(key)
        new = ways[((ways.index(cur) if cur in ways else 0) + (-1 if name in ("up", "left") else 1)) % len(ways)]
        self.set_setting(f"sim_clock_{key}", new)
        s.configure({key: new})
        self.toast(f"{label}: {new}", 2)
        self.dirty = True

    def takes_repeats(self, name):
        """A press held down on the web page goes on and on here (beyond the usual arrows in lists): Chromium's
        pointer and its scrolling."""
        return self.chromium_shown() and name in ("up", "down", "left", "right", "l", "r")

    def press_sim_opts(self, s, name, repeat):
        """START's card: up and down pick a row, left and right change it, A or B closes it (A on a row that does
        something: that)."""
        if self.time_set is not None:                      # (the Clock's Set the time, over it: screens/timeset.py)
            return self.press_time(name, repeat)
        if s.key == "glow":                                # (the LED backlight's: screens/glow.py)
            return self.press_glow_opts(s, name, repeat)
        if s.key == "sound":                               # (the Soundboard's: screens/soundboard.py)
            return self.press_board_card(s, name, repeat)
        if s.key == "band":                                # (the Band's: screens/band.py)
            return self.press_band_card(s, name, repeat)
        rows = self.sim_rows(type(s))
        if name in ("l", "r"):
            return "pass"                                  # (switching apps closes it)
        if name in ("up", "down"):
            self.sim_opts = (self.sim_opts + (1 if name == "down" else -1)) % len(rows)
        elif name in ("left", "right") and not repeat:
            key, _, ways, _ = rows[self.sim_opts]
            if ways is None:                               # (a row A does something on: nothing to change)
                return None
            ways = list(ways)
            new = ways[(ways.index(self.sim_value(type(s), key)) + (1 if name == "right" else -1)) % len(ways)]
            if key == "full":
                self.set_setting("sim_full", new)
                self.sim_game()                            # (the box grows or shrinks)
            else:
                self.set_setting(f"sim_{s.key}_{key}", new)
                s.configure({key: new})
        elif name == "a" and not repeat and rows[self.sim_opts][2] is None:
            self.sim_act(s, rows[self.sim_opts][0])
        elif name in ("a", "b", "start") and not repeat:
            self.sim_close()
        else:
            return None
        self.dirty = True
        return None

    def sim_act(self, s, key):
        """A on a row of START's card that does something: the Clock's Set the time opens its card."""
        if key == "time":
            self.time_open()

    def sim_hints(self, s):
        if self.sim_opts is not None and s.key == "sound":
            return self.board_card_hints()
        if self.sim_opts is not None and s.key == "band":
            return self.band_card_hints()
        if self.sim_opts is not None and self.time_set is not None:
            return self.time_hints()
        if self.sim_opts is not None and s.key != "glow":
            rows = self.sim_rows(type(s))
            does = rows[self.sim_opts % len(rows)][2] is None      # (a row A does something on)
            return [("▲▼", "Choose"), ("A", "Open") if does else ("◀▶", "Change"), ("B", "Done")]
        if self.sim_opts is not None:
            return self.glow_card_hints()
        own = s.hints()
        if own is not None:
            return own
        hints = [("A", "Play" if s.paused else "Pause")]
        if s.poke_label:
            hints.append(("X", s.poke_label))
        return hints + [("Y", "New start"), ("START", "Options")]

    def sim_tile(self, text, font, fill, bg):
        """A picture of some words on a plain background, kept: a sim's words and numbers come back again
        and again, and drawing text is slow on a Pi Zero."""
        tiles = self.sim_tiles
        key = (text, font, fill, bg)
        tile = tiles.get(key)
        if tile is None:
            from ..fine import Image, ImageDraw
            f = self.fonts[font]
            probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            w, h = int(math.ceil(probe.textlength(text, font=f))) + 2, int(getattr(f, "size", 12) * 1.6)
            tile = Image.new("RGB", (max(w, 3), h), bg)
            ImageDraw.Draw(tile).text((1, h / 2), text, font=f, fill=fill, anchor="lm")
            if len(tiles) > 600:
                tiles.clear()
            tiles[key] = tile
        return tile

    def sim_text(self, img, xy, text, font, fill, bg, anchor="l"):
        """Words at xy (their middle, at the height), from the left, the right or the middle: kept
        pictures of them. Returns how wide they are."""
        tile = self.sim_tile(text, font, fill, bg)
        x, y = xy
        w = tile.width - 2
        x = x - w if anchor == "r" else x - w / 2 if anchor == "m" else x
        img.paste(tile, (int(round(x)) - 1, int(round(y)) - tile.height // 2))
        return w

    def sim_digits(self, img, xy, s):
        """A number, right-aligned at xy: each figure's picture is kept (the font has even widths)."""
        x, y = xy
        for ch in reversed(s):
            x -= self.sim_text(img, (x, y), ch, "mono_s", TEXT, BG, anchor="r")

    @staticmethod
    def sim_chart(d, history, colours, top, box):
        """A run so far: each count, over time."""
        if len(history) < 2:
            return
        x0, y0, x1, y1 = box
        top = max(1, top)
        t_max = max(10.0, history[-1][0])
        for k, colour in enumerate(colours):
            pts = [(x0 + 4 + t / t_max * (x1 - x0 - 8), y1 - 5 - min(c[k], top) / top * (y1 - y0 - 10))
                   for t, c in history]
            d.line(pts, fill=colour, width=2)
            x, y = pts[-1]
            d.ellipse((x - 2.5, y - 2.5, x + 2.5, y + 2.5), fill=colour)

    def sim_numbers(self, s, sig):
        """Beside a sim's box: its name, what it is, its numbers and (for some) a chart. The words that
        don't change are kept, drawn again when sig changes. (Not Snake's: nothing's beside its board.)"""
        from ..fine import Image, ImageDraw
        world, panel, _ = self.sim_layout()
        W, H = panel[2] - panel[0], panel[3] - panel[1]
        stats = s.stats()
        top = 10
        if self.sim_still[0] != sig:
            img = Image.new("RGB", (W, H), BG)
            d = ImageDraw.Draw(img)
            self.sim_text(img, (0, top + 2), LIBRARY[self.tab].get("title") or LIBRARY[self.tab]["name"], "head",
                          TEXT, BG)
            y = top + 28
            words = s.blurb
            for line in self.wrap(d, words, self.fonts["status"], W, lines=6) if words else ():
                self.sim_text(img, (0, y), line, "status", MUTED, BG)
                y += 17
            for k, (label, _) in enumerate(stats):
                self.sim_text(img, (0, 154 + k * 24), label, "label", MUTED, BG)
            self.sim_still = (sig, img)
        img = self.sim_still[1].copy()
        for k, (_, value) in enumerate(stats):
            y = 154 + k * 24
            if value.isdigit():
                self.sim_digits(img, (W, y), value)
            else:
                self.sim_text(img, (W, y), value, "small", TEXT, BG, anchor="r")
        chart = s.chart()
        if chart:
            d = ImageDraw.Draw(img)
            box = (0, 154 + len(stats) * 24, W - 1, 154 + len(stats) * 24 + 66)
            d.rounded_rectangle(box, radius=6, fill=SIM_FLOOR, outline=LINE)
            self.sim_chart(d, *chart, box)
        return img

    def sim_overlay(self, s):
        """The card over the box, if there's one, as (picture, where): START's options; why Snake's AI isn't
        playing (till it plays, or you do); Paused; a sim's note (Snake's start and its game over). Full screen:
        just START's options."""
        if self.sim_opts is not None and self.time_set is not None:   # (the Clock's Set the time: screens/timeset.py)
            key = self.time_card_key()
        elif self.sim_opts is not None and s.key == "glow":   # (the LED backlight's card: screens/glow.py)
            key = self.glow_card_key()
        elif self.sim_opts is not None and s.key == "sound":   # (the Soundboard's: screens/soundboard.py)
            key = self.board_card_key()
        elif self.sim_opts is not None and s.key == "band":    # (the Band's: screens/band.py)
            key = self.band_card_key()
        elif self.sim_opts is not None:
            key = ("opts", s.key, self.sim_opts, tuple(self.sim_value(type(s), k) for k, _, _, _ in self.sim_rows(type(s))),
                   self.sim_box(), ACCENT)
        elif self.sim_full():
            return None
        elif getattr(s, "ai_said", "") and not s.ai:   # (Snake: why its AI isn't playing, in full)
            key = ("said", s.ai_said)
        elif s.paused:
            key = ("paused",)
        elif s.note():
            key = ("note",) + tuple(s.note()) + (s.note_top(),)
        else:
            return None
        if key != self.sim_card[0]:
            self.sim_card = (key, self.time_card(s) if key[0] == "time" else
                             self.glow_opts_card(s) if key[:2] == ("opts", "glow") else
                             self.board_opts_card(s) if key[:2] == ("opts", "sound") else
                             self.band_opts_card(s) if key[:2] == ("opts", "band") else
                             self.sim_opts_card(s) if key[0] == "opts" else self.sim_note(s, key))
        return self.sim_card[1]

    def sim_note(self, s, key):
        """A card of a few lines: in the middle of the box (Paused; why Snake's AI isn't playing, its words as many
        lines as they take, five at most), or at its foot (a sim's note). Its words are kept pictures: they come
        back again and again."""
        from ..fine import Image, ImageDraw
        bx0, by0, bx1, by1 = self.sim_layout()[0]
        rows = []                                      # ([(text, font, colour)...], height)
        middle = key[0] in ("paused", "said")
        if key[0] == "paused":
            rows.append(([("Paused", "head", TEXT)], 30))
        elif key[0] == "said":
            stopped = key[1].startswith(SNAKE_STOPPED)
            rows.append(([("The AI stopped" if stopped else "The AI can't play", "head", TEXT)], 30))
            probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            for line in self.wrap(probe, key[1][len(SNAKE_STOPPED):] if stopped else key[1], self.fonts["small"],
                                  min(470, bx1 - bx0 - 90), lines=5):
                rows.append(([(line, "small", BODY)], 22))
        elif key[0] == "note":
            rows += [([(key[1], "head", TEXT)], 30), ([(key[2], "small", BODY)], 24)]
        tiles = [[self.sim_tile(t, f, colour, ROW) for t, f, colour in segs] for segs, _ in rows]
        widths = [sum(t.width - 2 for t in ts) for ts in tiles]
        px, py = (26, 12) if middle else (22, 10)
        W = int(max(widths) + 2 * px)
        H = int(sum(h for _, h in rows) + 2 * py)
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle((0, 0, W - 1, H - 1), radius=12, fill=ROW + (255,),
                                              outline=LINE + (255,))
        y = py
        for (segs, h), ts, rw in zip(rows, tiles, widths):
            x = (W - rw) / 2 if key[0] == "paused" else px
            for tile in ts:
                img.paste(tile, (int(round(x)) - 1, int(round(y + h / 2)) - tile.height // 2))
                x += tile.width - 2
            y += h
        x0 = (bx0 + bx1 - W) // 2
        y0 = (by0 + by1 - H) // 2 if middle else by0 + 14 if key[0] == "note" and key[3] else by1 - 14 - H
        return img, (x0, y0)

    def sim_opts_card(self, s):
        """START: the sim's options, and full screen."""
        from ..fine import Image, ImageDraw
        F = self.fonts
        rows = self.sim_rows(type(s))
        W = 404
        probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        lede = self.wrap(probe, s.blurb, F["small"], W - 44, lines=3)
        (bx0, by0, bx1, by1), _ = self.sim_box()
        if 56 + 20 * len(lede) + 6 + 40 * len(rows) + 10 > (self.fb.h if self.fb else 480) - by0 - 8:
            lede = []                                  # (more rows than the screen has room for under what it is:
        top = 56 + 20 * len(lede) + 6                  #  the rows, all of them, and not that)
        H = top + 40 * len(rows) + 10
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=12, fill=ROW + (255,), outline=LINE + (255,))
        d.text((22, 30), LIBRARY[self.tab].get("title") or LIBRARY[self.tab]["name"], font=F["head"], fill=TEXT,
               anchor="lm")
        y = 56
        for line in lede:
            d.text((22, y), line, font=F["small"], fill=MUTED, anchor="lm")
            y += 20
        y = top
        for i, (key, label, _, _) in enumerate(rows):
            on, mid = i == self.sim_opts, y + 18
            if on:
                d.rounded_rectangle((10, y, W - 11, y + 36), radius=8, fill=co_mix(ROW, TEXT, 0.07))
                d.rectangle((10, y + 9, 13, y + 27), fill=ACCENT)
            d.text((26, mid), label, font=F["small"], fill=TEXT if on else BODY, anchor="lm")
            if rows[i][2] is None:                     # (a row A does something on: said, while it's the one picked)
                if on:
                    d.text((W - 24, mid), "Press A", font=F["small_b"], fill=ACCENT, anchor="rm")
                y += 40
                continue
            value, font, x1 = str(self.sim_value(type(s), key)), F["small_b"] if on else F["small"], W - 24
            if value.endswith(":latest"):              # (a model's usual name: Ollama's own word for it)
                value = value[:-7]
            if on:
                d.text((x1, mid), "▶", font=F["small"], fill=ACCENT, anchor="rm")
                x1 -= 22
            d.text((x1, mid), value, font=font, fill=ACCENT if on else MUTED, anchor="rm")
            if on:
                d.text((x1 - d.textlength(value, font=font) - 10, mid), "◀", font=F["small"], fill=ACCENT,
                       anchor="rm")
            y += 40
        if self.sim_full():
            by1 -= self.FOOTER                         # (the buttons show along the bottom meanwhile)
        return img, ((bx0 + bx1 - W) // 2, max(by0, (by0 + by1 - H) // 2))

    def sim_corners(self, base):
        """The box's round corners and its edge, as they are on the picture without the sim: put back on
        each frame over a sim that fills the box right up to its corners."""
        from ..fine import Image, ImageDraw
        x0, y0, x1, y1 = self.sim_layout()[0]
        mask = Image.new("L", (x1 - x0 + 1, y1 - y0 + 1), 255)
        ImageDraw.Draw(mask).rounded_rectangle((1, 1, x1 - x0 - 1, y1 - y0 - 1), radius=9, fill=0)
        out = []
        for cx, cy in ((x0, y0), (x1 - 11, y0), (x0, y1 - 11), (x1 - 11, y1 - 11)):
            box = (cx, cy, cx + 12, cy + 12)
            out.append((base.crop(box), mask.crop((cx - x0, cy - y0, cx - x0 + 12, cy - y0 + 12)), (cx, cy)))
        return out

    def render_sim(self):
        """The box with the sim in it, and its numbers beside it. What doesn't move is drawn when it
        changes; each frame draws the sim on it and sends just the box (and the numbers, when they've
        changed) to the screen. Full screen: just the sim, the whole screen each frame."""
        from ..fine import Image
        fb = self.fb
        now = time.monotonic()
        s = self.sim_game()
        if self.sim_opts is None:                      # (it waits while its options are open)
            dt = 0.0 if self.sim_t is None else min(now - self.sim_t, 0.1)
            if s.key == "snake" and s.phase == "on" and not s.ai and (self.sim_t is None or now - self.sim_t > 0.5):
                s.paused = True                        # (back to a game: it waits for you)
            if s.key == "snake":
                if dt > 0:
                    self.brain_frame = self.brain_frame * 0.9 + dt * 0.1
                self.snake_ai_take(s)
            news = s.update(dt)
            if news == "over" and s.key == "snake":
                self.snake_over(s)
            if s.key == "snake":
                self.snake_ai_ask(s)
        self.sim_t = now
        full, card_open = self.sim_full(), self.sim_opts is not None
        hints = (tuple(self.sim_hints(s)), ACCENT)
        if (card_open or not full) and hints not in self.sim_feet:   # the buttons: each set kept
            img, d = self.canvas()
            msg, self.msg = self.msg, None            # (a notice is put on each frame instead)
            mark = self.tap_mark()
            try:
                self.footer(d, list(hints[0]))
            finally:
                self.msg = msg
            self.sim_feet[hints] = img.crop((0, fb.h - self.FOOTER, fb.w, fb.h))
            if getattr(self, "sim_feet_taps", None) is None:
                self.sim_feet_taps = {}
            self.sim_feet_taps[hints] = self.taps_cut(mark)
        if card_open or not full:                      # (each frame: where they are, for the web page's taps)
            self.tap_again(getattr(self, "sim_feet_taps", {}).get(hints))
        fresh, bare = False, s.bare
        if full:
            key = ("full", fb.w, fb.h, s.backdrop)
            if key != self.sim_base[0]:
                self.sim_base = (key, Image.new("RGB", (fb.w, fb.h), s.backdrop), None)
        else:
            if (self.status_sig, ACCENT, self.tab_off) != self.sim_head[0]:     # the clock, the tabs
                img, d = self.canvas()
                mark = self.tap_mark()
                self.header(img, d)
                self.sim_head = ((self.status_sig, ACCENT, self.tab_off), img.crop((0, 0, fb.w, self.HEADER + 1)))
                self.sim_head_taps = self.taps_cut(mark)
            self.tap_again(getattr(self, "sim_head_taps", None))
            key = (self.sim_head[0], hints, bare, s.backdrop)
            if key != self.sim_base[0]:
                img, d = self.canvas()
                img.paste(self.sim_head[1], (0, 0))
                img.paste(self.sim_feet[hints], (0, fb.h - self.FOOTER))
                if not bare:                           # (the Clock: on the page itself, on its background)
                    d.rounded_rectangle(self.sim_layout()[0], radius=10, fill=SIM_FLOOR, outline=LINE)
                elif s.backdrop != BG:                 # (between the tabs and the buttons)
                    d.rectangle((0, self.HEADER + 1, fb.w, fb.h - self.FOOTER - 1), fill=s.backdrop)
                self.sim_base = (key, img, [] if bare else self.sim_corners(img))
            sig = (s.key, self.tab, tuple(label for label, _ in s.stats()), ACCENT)   # (drawn at once)
            pkey = (sig, tuple(s.stats()), len(s.history), s.look())                  # (...or every 0.25 s)
            old = self.sim_panel[0]
            fresh = self.sim_beside() and (old is None or old[0] != sig or (s.look_now and pkey[-1] != old[-1])
                                           or (pkey != old and now - self.sim_panel[2] >= 0.25))
            if fresh:
                self.sim_panel = (pkey, self.sim_numbers(s, sig), now)
        (bx, by, _, _), inset = self.sim_box()
        if s.key == "sound" and self.bounce_quick():   # (its Bounce, the balls moving: the rest of the page kept, and
            self.render_bounce(s, (bx + inset, by + inset))    # just its shape drawn: screens/bounce.py)
            self.sim_taps(s)
            return
        img = self.sim_base[1].copy()
        if not full and self.sim_beside():
            img.paste(self.sim_panel[1], self.sim_layout()[1][:2])
        s.draw(img, bx + inset, by + inset)
        if not card_open:
            self.sim_taps(s)
        if not full:
            for tile, mask, at in self.sim_base[2]:
                img.paste(tile, at, mask)
        card = self.sim_overlay(s)
        if card:
            img.paste(card[0], card[1], card[0])
        if full and card_open:                         # (its buttons, while the card is open)
            img.paste(self.sim_feet[hints], (0, fb.h - self.FOOTER))
        self.sim_msg(img, low=full and not card_open)  # (a notice stays over the sim)
        last_key, last_count, last_t, whole_t = self.sim_shown
        key = (key, self.msg, self.bored_said(), card_open and hints, self.group_shown())
        if (full or key != last_key or getattr(fb, "frames", None) != last_count or now - last_t > 0.5
                or now - whole_t > 3 or not hasattr(fb, "show_part")):
            fb.show(img)                               # the whole picture: full screen, or something
            whole_t = now                              # else changed too
        else:
            box, _, dirty = self.sim_layout()
            fb.show_part(img, dirty if fresh else box)
        self.sim_shown = (key, getattr(fb, "frames", None), now, whole_t)

    def sim_taps(self, s):
        """A sim's own places to tap: the Soundboard's buttons, or something of its own (its Sequencer's cells)."""
        for box, name in getattr(s, "taps", ()):
            if isinstance(name, tuple):
                self.tappable(box, *name)
            else:
                self.tappable(box, "keys", name)

    def sim_msg(self, img, low=False):
        """A notice (toast) over the sim: as msg_pill draws it, from a kept picture of the words. Low: at
        the foot of the screen (full screen has no buttons along the bottom). While the Bot's bored: what it says.
        Where the notice is (x0, y0, x1, y1), where that's known: None for the others."""
        from ..fine import ImageDraw
        if self.bored_said():
            self.bored_bubble(ImageDraw.Draw(img), low=low)
            return None
        if not self.msg:
            if self.group_shown() and (not self.rotten_on() or self.walkie_pop()):   # (a line said in the group chat,
                self.group_bubble(ImageDraw.Draw(img), low=low)   # popped up: not over a game of Rotten; or on the
                                                       # intercom)
            return None
        W, H = self.fb.w, self.fb.h
        tile = self.sim_tile(self.msg, "small", PILL_TEXT, PILL)
        if tile.width > W - 70:                        # (a long one: shortened, as usual)
            self.msg_pill(ImageDraw.Draw(img))
            return None
        mw = tile.width - 2 + 32
        y0 = H - 48 if low else H - self.FOOTER - 46
        ImageDraw.Draw(img).rounded_rectangle(((W - mw) / 2, y0, (W + mw) / 2, y0 + 34), radius=17, fill=PILL)
        img.paste(tile, ((W - tile.width) // 2, y0 + 17 - tile.height // 2))
        return (W - mw) // 2 - 1, y0 - 1, (W + mw) // 2 + 2, y0 + 36
