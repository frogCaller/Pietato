"""What's on the screen while this Pietato controls a computer or a TV through its board (Home > Control another
Pietato; mouse.py has how): what every button does there, each lit as it's pressed, what's just been done, and the
sticks as they're pushed; a keyboard that types there; pages of shortcuts; and a menu.

HOME tapped opens the menu (nothing's sent meanwhile), or closes what's open; tapped twice, it's a TV's instead of a
computer's, or the other way; held two seconds, it lets go (screens/pilot.py). A stick pressed in opens the keyboard,
or the shortcuts. A real keyboard types there too while the one on the screen is up, and so does the web page; every
part of a page can be tapped, on a touch screen or on the web page's copy of it.

A page is made of cells: a name, a place, what it shows, and how it's drawn. Only the cells that show something else
now are drawn again, so a stick's dot moves without the rest of the page being drawn each time."""
import time

from ..handheld import battery
from ..inputs import MEDIA_TOGGLE
from ..mouse import DPAD_WAYS, MOUSE_SPEED, MOUSE_SPEEDS, mouse_speed, MouseOut, stick_way
from ..mousedraw import ASH, CAP, CHALK, COAL, FAINT, LIT, LIT_INK, LIT_SOFT, Pen, RIM, SLATE, SOFT
from ..mousekeys import (CLICKS, does_said, in_steps, KEYS_KNOWN, keys_said, OWN_DOES, PACES, plain_letters,
                         read_shortcuts, shortcut_small, tv_first, TYPE_KEYS, TYPE_LETTERS, TYPE_SIGNS, TYPE_UNDER,
                         TYPE_UPPER, TYPE_WITH)
from ..pilot import PILOT_LET_GO

MOUSE_DRAW = 0.05            # seconds between drawings, at most
HOME_TWICE = 0.45            # HOME tapped again within this: twice
HOME_TAPPED = 1.0            # ...and let go of within this, or it wasn't a tap
HELD_FIRST, HELD_AGAIN = 0.38, 0.09   # a button that goes again and again on a page while it's held
SAID_FRESH, SAID_FOR = 2.0, 7.0       # what's just been done: bright this long, and there this long
WORDS_MOST = 500             # letters of what's been typed that are kept, for the screen and the web page
COLUMN_LEFT = ("l2", "l", "up", "down", "left", "right", "l3", "select")
COLUMN_RIGHT = ("r2", "r", "x", "y", "a", "b", "r3", "start")
TILES_DOWN = 4               # rows of shortcuts on a page (more on a tall, narrow one)
NARROW = 600                 # a page that's less wide than this (a 1.69 inch LCD's) is laid out for it
ROW_MOST = 56                # a row of the buttons' page, at most (a tall screen's: together, in its middle)
OLD_BOARD = 'The board still has the older sketch. The new one says "version 2" on line 1'
FLASH_IT = 'That needs the new sketch: it says "version 2" on its first line'
AGAIN_TYPE, AGAIN_SHORT = {"a", "b", "x", "l", "r"}, {"a"}   # (held, they go again: on the keyboard, the shortcuts)


class MouseUi:
    """Which page is up while a computer or a TV's controlled, and where you are on it."""

    def __init__(self, pages):
        self.page, self.serial = "main", 0             # main, type, short or menu; one more each time it changes
        self.again, self.way = None, None              # [what's held and goes again, when]; the left stick's way
        self.said = None                               # what's just been done: (big, small, when)
        self.note = None                               # something to say along the bottom: (words, until when)
        self.home_tap, self.home_twice = -9.0, False
        self.sel = 0                                   # the menu's row
        self.row, self.x = 1, 4.5                      # the keyboard: the key picked, by its row and how far along
        self.signs, self.shift, self.lock, self.shift_at, self.with_ = False, False, False, -9.0, []
        self.words = ""                                # ...and what's been typed on it
        self.pages, self.tab, self.at = pages, 0, {}   # the shortcuts: the page, and the one picked on each
        self.power, self.power_at = None, -99.0
        self.shot, self.look, self.drawn = None, None, -1.0   # what was drawn last: (its key, picture, cells, frame)


class MouseScreen:
    """Controlling a computer or a TV: its pages, and what the buttons do on them."""

    # -- beginning ---------------------------------------------------------------------------------------------------
    def mouse_start(self, it):
        """A on a computer or a TV: this one's sticks and buttons are its mouse and keyboard, or its remote, from now
        (pitato/mouse.py)."""
        board = it["mouse"]
        pages, does, wrong = read_shortcuts()
        self.mouse_ui = MouseUi(pages)
        self.pilot_out = MouseOut(board["addr"], it["title"], board, changed=self.pilot_changed, does=does,
                                  style=self.mouse_style(getattr(self, "input_pad", None)),
                                  speed=self.pointer_speed(), me=self.own_name())
        if wrong or board["v"] < 2:
            self.mouse_note(wrong or OLD_BOARD, 8)
        self.pilot_shown = None
        print(f"mouse: controlling {it['title']} ({board['addr']})", flush=True)
        self.dirty = True

    def mouse_stopped(self):
        """It's let go of: what its pages had is too."""
        if self.mouse_typing():
            self.keyreader.stop()
        self.mouse_ui = None

    def pilot_sticks(self):
        """It's a computer or a TV this one's controlling: the sticks go to it as they are (the main loop asks)."""
        return getattr(getattr(self, "pilot_out", None), "mouse", False)

    @staticmethod
    def mouse_style(pad):
        """A controller, as a computer's mouse: (its d-pad moves the pointer, its L and R turn the wheel). A stick of
        its own moves the pointer instead (its d-pad's then the arrow keys), and one on the right is the wheel."""
        apart = pad is not None and pad.dpad_apart()
        return not apart, not (apart and "ry" in pad.sticks.values())

    # -- the pointer's speed -----------------------------------------------------------------------------------------
    def pointer_speed(self):
        """How fast a computer's pointer goes, as a percentage of its usual speed (the web page's slider, or the
        menu's; kept)."""
        return mouse_speed(self.setting("pointer_speed")) or MOUSE_SPEED

    def web_mouse(self):
        """For the web page: the computer or TV this one's controlling through a board (None: none). Its name,
        whether it's a TV's, the pointer's speed and what the slider can make it, and whether its board takes a
        speed (an old sketch's doesn't: the page says so)."""
        out = getattr(self, "pilot_out", None)
        if out is None or not getattr(out, "mouse", False):
            return None
        return {"name": out.name, "tv": out.tv, "speed": self.pointer_speed(), "speeds": out.speeds,
                "least": MOUSE_SPEEDS[0], "most": MOUSE_SPEEDS[1], "step": MOUSE_SPEEDS[2], "usual": MOUSE_SPEED}

    def web_set_pointer_speed(self, value, cmd):
        """The web page's Pointer speed slider, moved (or the menu's): kept, and the computer in hand told at once."""
        speed = mouse_speed(value)
        if speed is None:
            return {"error": f"From {MOUSE_SPEEDS[0]}% to {MOUSE_SPEEDS[1]}%"}
        self.set_setting("pointer_speed", str(speed))
        out = getattr(self, "pilot_out", None)
        if getattr(out, "mouse", False):
            out.set_speed(speed)
        return {"ok": True}

    # -- the buttons -------------------------------------------------------------------------------------------------
    def mouse_press(self, name, down, pad=None):
        """(The main loop.) A button, down or up: on the page that's up. pad: the controller it's from."""
        out, ui, now = self.pilot_out, self.mouse_ui, time.monotonic()
        if name == MEDIA_TOGGLE:
            self.mouse_home(down, now)
            return
        if not down:
            if ui.again and ui.again[0] == name:
                ui.again = None
            out.press(name, False)
            return
        ui.home_tap = -9.0                             # (HOME after this is HOME once, however soon)
        style = self.mouse_style(pad)
        if ui.page == "main":
            self.mouse_do(name, style, now)
        elif name == "l2" and ui.page != "menu":       # (the left stick's still the pointer, and this clicks)
            out.press(name, True, *style, does="left_click")
        else:
            self.mouse_page_press(name)
            again = {"type": AGAIN_TYPE, "short": AGAIN_SHORT}.get(ui.page, set())
            ui.again = [name, now + HELD_FIRST] if name in DPAD_WAYS or name in again else None
        self.dirty = True

    def mouse_page_press(self, name):
        """A button on the page that's up (not the buttons' own)."""
        page = self.mouse_ui.page
        {"type": self.mouse_type_press, "short": self.mouse_short_press, "menu": self.mouse_menu_press}[page](name)

    def mouse_stick(self, axis, value):
        """(The main loop.) A stick moved: its pointer's, or its wheel's; the menu's, while that's up."""
        out, ui = self.pilot_out, self.mouse_ui
        out.stick(axis, value)
        if ui.page == "menu" and axis in ("lx", "ly"):
            way = stick_way(out.sticks["lx"] / 127, out.sticks["ly"] / 127, ui.way)
            if way != ui.way:
                ui.way = way
                ui.again = ["stick", time.monotonic() + HELD_FIRST] if way else None
                if way:
                    self.mouse_menu_press(way)
                self.dirty = True

    def mouse_do(self, name, style, now):
        """A button pressed on the page that says what each does: it does it."""
        out, ui = self.pilot_out, self.mouse_ui
        act = out.does(name)
        if out.types() and act in OWN_DOES:
            self.mouse_own(act)
            return
        out.press(name, True, *style)
        big, small = self.mouse_label(name)
        if big and not (name in DPAD_WAYS and out.style[0] and not out.tv):
            ui.said = (big, small, now)

    def mouse_own(self, what):
        """Something of this Pietato's own: the keyboard, the shortcuts, the menu, or a TV's in place of a
        computer's."""
        ui = self.mouse_ui
        if what == "mode":
            self.mouse_mode()
        elif what in ("keyboard", "shortcuts") and not self.pilot_out.types():
            self.mouse_note(FLASH_IT, 4)
        else:
            page = {"keyboard": "type", "shortcuts": "short"}.get(what, "menu")
            self.mouse_open(page if page != ui.page else "main")

    def mouse_open(self, page):
        """Another of its pages. What's held is let go of there: it does nothing on this one till it's pressed again.
        While the menu's up nothing's sent."""
        out, ui = self.pilot_out, self.mouse_ui
        was, ui.page = ui.page, page
        ui.serial, ui.again = ui.serial + 1, None
        ui.way = stick_way(out.sticks["lx"] / 127, out.sticks["ly"] / 127)   # (pushed already: let go of first)
        out.rest()
        out.pause(page == "menu")
        if page == "menu":
            ui.sel = 0
        if page == "type":
            ui.words, ui.signs, ui.shift, ui.lock, ui.with_ = "", False, False, False, []
            self.keyreader.on_key = self.mouse_real_key   # (a real keyboard, if there is one: it types there too)
            self.keyreader.start()
        elif was == "type":
            self.keyreader.stop()
        self.dirty = True

    def mouse_mode(self):
        """A TV's instead of a computer's, or the other way."""
        out, ui = self.pilot_out, self.mouse_ui
        if not out.set_tv(not out.tv):
            self.mouse_note(FLASH_IT, 4)
            return
        ui.said, ui.tab, ui.at = None, 0, {}
        self.dirty = True

    def mouse_home(self, down, now):
        """HOME: tapped, the menu (or back to the buttons, from any page); twice, a TV's or a computer's. Held long, it
        lets go of it (pilot_tick)."""
        out, ui = self.pilot_out, self.mouse_ui
        self.dirty = True
        if down:
            out.press(MEDIA_TOGGLE, True)
            ui.home_twice = now - ui.home_tap <= HOME_TWICE
            return
        held, was = out.home_held(now), out.home_at
        out.press(MEDIA_TOGGLE, False)
        if was is None or held >= HOME_TAPPED:
            return
        if ui.home_twice:
            ui.home_tap, ui.home_twice = -9.0, False
            if ui.page != "main":
                self.mouse_open("main")
            self.mouse_mode()
            return
        ui.home_tap = now
        self.mouse_open("menu" if ui.page == "main" else "main")

    def mouse_note(self, words, secs=3.0):
        """Something to say along the bottom, for a while."""
        self.mouse_ui.note = (words, time.monotonic() + secs)
        self.dirty = True

    # -- the menu ----------------------------------------------------------------------------------------------------
    def mouse_menu(self):
        """Its rows: [(what it is, its name, what it's at, how far along that is (0 to 1), whether ◀ ▶ change it,
        whether it can't be had)]."""
        out = self.pilot_out
        old = not out.types()
        rows = [("keyboard", "Keyboard", "New sketch needed" if old else "", None, False, old),
                ("shortcuts", "Shortcuts", "New sketch needed" if old else "", None, False, old)]
        if out.both:
            rows.append(("mode", "Mode", "TV" if out.tv else "PC", None, True, False))
        if out.speeds and not out.tv:
            speed = self.pointer_speed()
            rows.append(("speed", "Pointer speed", f"{speed}%",
                         (speed - MOUSE_SPEEDS[0]) / (MOUSE_SPEEDS[1] - MOUSE_SPEEDS[0]), True, False))
        return rows + [("stop", "Stop controlling", "", None, False, False)]

    def mouse_menu_press(self, name):
        ui, rows = self.mouse_ui, self.mouse_menu()
        ui.sel = min(ui.sel, len(rows) - 1)
        what = rows[ui.sel][0]
        if name in ("up", "down"):
            ui.sel = (ui.sel + (1 if name == "down" else -1)) % len(rows)
        elif name in ("left", "right") and what == "speed":
            speed = self.pointer_speed() + MOUSE_SPEEDS[2] * (1 if name == "right" else -1)
            self.web_set_pointer_speed(max(MOUSE_SPEEDS[0], min(MOUSE_SPEEDS[1], speed)), {})
        elif what == "mode" and name in ("left", "right", "a"):
            self.mouse_mode()
        elif name == "a":
            if what == "stop":
                self.pilot_stop()
            elif what != "speed":
                self.mouse_own(what)
        elif name == "b":
            self.mouse_open("main")

    # -- the keyboard ------------------------------------------------------------------------------------------------
    def mouse_typing(self):
        """Its keyboard's up: a real one types there too, and the web page has a box for it."""
        ui = getattr(self, "mouse_ui", None)
        return ui is not None and ui.page == "type" and self.pilot_sticks()

    def mouse_keys(self):
        return list(TYPE_SIGNS if self.mouse_ui.signs else TYPE_LETTERS) + list(TYPE_UNDER)

    def mouse_spots(self, row):
        """Each key of a row, and where its middle is."""
        at, out = 0.0, []
        for key in self.mouse_keys()[row]:
            out.append((key, at + key[2] / 2))
            at += key[2]
        return out

    def mouse_here(self):
        """The key that's picked, and where its middle is."""
        ui = self.mouse_ui
        return min(self.mouse_spots(ui.row), key=lambda spot: abs(spot[1] - ui.x))

    def mouse_type_press(self, name):
        ui = self.mouse_ui
        if name in ("up", "down"):
            ui.row = (ui.row + (1 if name == "down" else -1)) % 6
        elif name in ("left", "right"):
            spots = self.mouse_spots(ui.row)
            ui.x = spots[(spots.index(self.mouse_here()) + (1 if name == "right" else -1)) % len(spots)][1]
        elif name == "select":
            self.mouse_open("main")
        else:
            key = {"a": self.mouse_here()[0][0], "b": "backspace", "x": " ", "y": "SHIFT", "l": "left", "r": "right",
                   "r2": "SIGNS", "start": "enter"}.get(name)
            if key:
                self.mouse_type(key)

    def mouse_type(self, key):
        """A key of it chosen: letters, or a key by its name."""
        out, ui = self.pilot_out, self.mouse_ui
        if key == "SHIFT":                             # (the next letter; twice quickly, all of them till it's pressed
            now = time.monotonic()                     # again)
            if ui.lock:
                ui.lock = ui.shift = False
            elif ui.shift:
                ui.lock, ui.shift = now - ui.shift_at < 0.6, False
            else:
                ui.shift, ui.shift_at = True, now
            return
        if key == "SIGNS":
            ui.signs = not ui.signs
            return
        if key in TYPE_WITH:
            ui.with_ = [k for k in ui.with_ if k != key] if key in ui.with_ else ui.with_ + [key]
            return
        upper = ui.shift or ui.lock
        if ui.with_:                                   # (Ctrl, Alt or Win with it: keys together, not a letter)
            name = TYPE_KEYS.get(key, key)
            if name in KEYS_KNOWN:
                self.mouse_send("+".join(ui.with_ + (["shift"] if upper else []) + [name]))
            ui.with_ = []
        elif key in KEYS_KNOWN and len(key) > 1:
            self.mouse_send(("shift+" if upper else "") + key)
            if key == "backspace":
                ui.words = ui.words[:-1]
            elif key in ("enter", "esc", "tab"):
                ui.words = ""
        else:
            text = "".join(TYPE_UPPER.get(c, c.upper()) for c in key) if upper and not ui.signs else key
            out.once("x", text)
            ui.words = (ui.words + text)[-WORDS_MOST:]
        ui.shift = False

    def mouse_words(self, text):
        """What's been typed made this, there: what's no longer there taken off its end, and the rest typed."""
        out, ui = self.pilot_out, self.mouse_ui
        if out.kind == "esp32":
            text = plain_letters(text)
        same = next((i for i, (a, b) in enumerate(zip(ui.words, text)) if a != b), min(len(ui.words), len(text)))
        for _ in range(len(ui.words) - same):
            out.once("k", "backspace")
        if text[same:]:
            out.once("x", text[same:])
        ui.words = text

    def mouse_real_key(self, kind, ch=""):
        """A key on a real keyboard (from the KeyReader's own thread): typed there, on media mode's."""
        def typed():
            if not self.mouse_typing():
                return
            if kind == "char":
                self.pilot_out.once("x", ch)
                self.mouse_ui.words = (self.mouse_ui.words + ch)[-WORDS_MOST:]
            elif kind == "cancel":
                self.mouse_open("main")
            else:
                self.mouse_type("backspace" if kind == "back" else "enter")
            self.dirty = True
        self.soon(typed)
        self.wake()

    def mouse_web_kb(self):
        """The keyboard, as a box for the web page to type in (web.py's web_kb); None while it isn't up."""
        if not self.mouse_typing():
            return None
        return {"title": f"Type on {self.pilot_out.name}", "text": self.mouse_ui.words, "limit": WORDS_MOST,
                "computer": True}

    def mouse_web_type(self, text, enter):
        """Typed on the web page: what's in its box now (and Enter)."""
        if not isinstance(text, str):
            return {"error": "Bad request"}
        self.mouse_words("".join(c for c in text if c.isprintable())[:WORDS_MOST])
        if enter:
            self.mouse_send("enter")
            self.mouse_ui.words = ""
        self.dirty = True
        return {"ok": True}

    # -- the shortcuts -----------------------------------------------------------------------------------------------
    def mouse_tabs(self):
        return tv_first(self.mouse_ui.pages, self.pilot_out.tv)

    def mouse_across(self):
        """How many shortcuts there are to a row."""
        pen = getattr(self, "mouse_pen", None)
        return 2 if pen and pen[1].w < NARROW else 3

    def mouse_short_press(self, name):
        ui, tabs, across = self.mouse_ui, self.mouse_tabs(), self.mouse_across()
        ui.tab %= len(tabs)
        items = tabs[ui.tab][1]
        count, at = len(items), min(ui.at.get(ui.tab, 0), len(items) - 1)
        if name in ("left", "right"):
            at = (at + (1 if name == "right" else -1)) % count
        elif name == "down":
            at = at + across if at + across < count else count - 1 if at // across < (count - 1) // across \
                else at % across
        elif name == "up":
            at = at - across if at >= across else min(count - 1, (count - 1) // across * across + at)
        elif name == "a":
            self.mouse_send(items[at][1], items[at][0])
        elif name in ("l", "r"):
            ui.tab = (ui.tab + (1 if name == "r" else -1)) % len(tabs)
            return
        elif name in ("b", "select"):
            self.mouse_open("main")
            return
        ui.at[ui.tab] = at

    def mouse_send(self, action, name=None):
        """Keys pressed together there, or steps, one after the other. name: a shortcut's, said as it goes."""
        if self.pilot_out.do(action) and name:
            self.mouse_note("Sent " + name, 1.2)

    # -- tapped, on a touch screen or on the web page's copy of the screen ---------------------------------------------
    def mouse_tap(self, what, *args):
        """A place on one of its pages, tapped."""
        if not self.pilot_sticks():
            return
        ui = self.mouse_ui
        if what == "press" and ui.page == "main":      # (a button's row: it does what that says, whatever's in hand)
            self.mouse_do(args[0], self.pilot_out.style, time.monotonic())
            self.pilot_out.press(args[0], False)
        elif what == "stop":
            self.pilot_stop()
        elif what == "row" and ui.page == "menu":
            ui.sel = args[0]
            self.mouse_menu_press(args[1] if len(args) > 1 else "a")
        elif what == "key" and ui.page == "type":
            row, i = args
            spots = self.mouse_spots(row)
            if i < len(spots):
                ui.row, ui.x = row, spots[i][1]
                self.mouse_type(spots[i][0][0])
        elif what == "tab" and ui.page == "short":
            ui.tab = args[0]
        elif what == "tile" and ui.page == "short":
            ui.at[ui.tab] = args[0]
            self.mouse_short_press("a")
        elif what in ("menu", "mode"):
            self.mouse_own(what)
        elif what == "main":
            self.mouse_open("main")
        self.dirty = True

    def mouse_scrolled(self, n):
        """The mouse's wheel turned over the web page's copy of the screen: the computer's, on the page that says what
        the buttons do; on any other, up or down it."""
        page = self.mouse_ui.page
        if page == "main" and not self.pilot_out.tv:
            return ["r" if n > 0 else "l"] * min(3, abs(n))
        return ["down" if n > 0 else "up"] * min(3, abs(n)) if page != "type" else []

    def mouse_swiped(self, dx, dy):
        """A finger moved across the screen, or the web page's copy of it (the menus' pixels): the page goes with it.
        Sideways, the shortcuts' next page; and on the page that says what the buttons do, ◀ or ▶."""
        page = self.mouse_ui.page
        if abs(dx) <= abs(dy):
            return self.mouse_scrolled(round(-dy / 60) or (1 if dy < 0 else -1))
        if page == "short":
            return ["r" if dx < 0 else "l"]
        return ["right" if dx < 0 else "left"] if page == "main" else []

    # -- its clock ---------------------------------------------------------------------------------------------------
    def mouse_tick(self, now):
        """What a held button does again; what the board's said since; and drawn again if any of it shows."""
        out, ui = self.pilot_out, self.mouse_ui
        if ui.again and now >= ui.again[1]:
            ui.again[1] = now + HELD_AGAIN
            self.mouse_page_press(ui.way if ui.again[0] == "stick" else ui.again[0])
            if self.pilot_out is not out:              # (that let go of it)
                return
            self.dirty = True
        if out.boots:                                  # (BOOT, on the board)
            out.boots = 0
            self.mouse_mode()
        if out.missed:
            out.missed = False
            self.mouse_note("That didn't get through", 3)
        tapped, out.tapped = out.tapped, None          # (a TV's stick, pushed: its key)
        if tapped and ui.page == "main":
            ui.said = (*self.mouse_words_for(tapped[0], True), tapped[1])
        if now - ui.power_at > 20:
            ui.power, ui.power_at = battery(), now
        look = (out.status(now), out.held_now(), tuple(int(v * 40) for v in out.pushes(now)), out.bars(now), out.name,
                out.tv, out.v, out.style, out.usb, out.caps, out.both, out.speeds, out.speed, ui.power,
                bool(ui.note and now < ui.note[1]), ui.said and (now - ui.said[2] < SAID_FRESH,
                                                                 now - ui.said[2] < SAID_FOR, ui.said),
                int(out.home_held(now) * 20))
        if look != ui.look and now - ui.drawn >= MOUSE_DRAW:
            ui.look = look
            self.dirty = True

    def mouse_tick_limit(self):
        """How long the main loop may wait: not long while something's held."""
        out, ui = self.pilot_out, self.mouse_ui
        return 0.03 if ui.again or out.home_at is not None else MOUSE_DRAW if out.held_now() else 0.2

    # -- what the buttons do, in words -------------------------------------------------------------------------------
    def mouse_has(self):
        """The buttons this one's controllers have, a stick pressed in too (l3, r3); with none plugged in, all of
        them (the web page's copy of the screen, tapped)."""
        pads = [p for p in (self.pads.by_path.values() if self.pads else []) if getattr(p, "kind", "") != "pilot"]
        has = set(self.pilot_has())
        return has | ({"l3", "r3"} if not pads or any(p.has_thumbs() for p in pads) else set())

    def mouse_label(self, name):
        """What a button does there, in words, and the keys that is ("" where that says no more)."""
        out = self.pilot_out
        pointer, wheel = out.style
        if not out.tv and pointer and name in DPAD_WAYS:
            return "Pointer", ""
        if not out.tv and wheel and name in ("l", "r"):
            return "Scroll up" if name == "l" else "Scroll down", ""
        act = out.does(name)
        if not act or (out.v < 2 and act in OWN_DOES):
            return "", ""
        return self.mouse_words_for(act, out.tv, out.says.get(name))

    @staticmethod
    def mouse_words_for(act, tv, says=None):
        """A thing a button does, in words (says: its board's own), and the keys that is, where that says more."""
        big = says or does_said(act, tv)
        small = "" if act in CLICKS or act in PACES or act in OWN_DOES or in_steps(act) else keys_said(act)
        return big, "" if small == big else small

    # -- drawn -------------------------------------------------------------------------------------------------------
    def render_mouse(self):
        """The page that's up: all of it when it's another one (or something else has been on the screen since), else
        just the cells that show something else now."""
        from ..fine import Image, ImageDraw, scale
        out, ui, fb, now = self.pilot_out, self.mouse_ui, self.fb, time.monotonic()
        ui.drawn = now
        size = (fb.w, fb.h)
        if getattr(self, "mouse_pen", None) is None or self.mouse_pen[0] != size:
            self.mouse_pen = (size, Pen(*size))
        pen = self.mouse_pen[1]
        cells = {"main": self.mouse_main_cells, "type": self.mouse_type_cells, "short": self.mouse_short_cells,
                 "menu": self.mouse_menu_cells}[ui.page](pen, out, ui, now)
        for cell in cells:
            for rect, *what in cell[4]:
                x, y, w, h = pen.place(rect)
                self.tappable((x, y, x + w, y + h), *what)
        over = (self.msg, self.bored_said(), self.group_shown())   # (a notice, over the page)
        key = (ui.serial, size, scale(), over) + ((out.tv, out.name, len(cells)) if ui.page == "menu" else ())
        shows = {name: (state, pen.place(rect), back) for name, rect, state, _, _, back in cells}
        shot = ui.shot
        if (shot is None or shot[0] != key or shot[3] != getattr(fb, "frames", None) or any(over)
                or not hasattr(fb, "show_part")):
            img, _ = self.canvas(COAL)
            pen.on(img)
            if ui.page == "menu":                      # (the page behind it, faded)
                for name, rect, state, how, _, _ in self.mouse_main_cells(pen, out, ui, now):
                    if name != "bottom":
                        how(pen, *pen.place(rect), state)
                img = Image.blend(img, self.canvas(COAL)[0], 0.72)
                pen.on(img)
            for _, rect, state, how, _, _ in cells:
                how(pen, *pen.place(rect), state)
            if any(over):
                self.msg_pill(ImageDraw.Draw(img))
            fb.show(img)
            ui.shot = (key, img, shows, getattr(fb, "frames", None))
            return
        img, boxes = shot[1].copy(), []                # (a copy: the web page may be reading that one now)
        pen.on(img)
        for name, (_, box, back) in shot[2].items():   # (what's gone, or somewhere else now, cleared first)
            if name not in shows or shows[name][1] != box:
                pen.fill(*box, back)
                boxes.append(box)
        for name, rect, state, how, _, back in cells:
            if shot[2].get(name) != shows[name]:
                box = shows[name][1]
                pen.fill(*box, back)
                how(pen, *box, state)
                boxes.append(box)
        if not boxes:
            return
        edges = [(x, y, x + w, y + h) for x, y, w, h in boxes]
        if len(edges) > 4:                             # (a lot of it: in one go)
            edges = [(min(b[0] for b in edges), min(b[1] for b in edges), max(b[2] for b in edges),
                      max(b[3] for b in edges))]
        for edge in edges:
            fb.show_part(img, edge)
        ui.shot = (key, img, shows, getattr(fb, "frames", None))

    def mouse_top(self, p, out, ui, now):
        """The line along the top: what's being controlled, how well it's getting through, and this one's battery."""
        state = (out.name, out.status(now) == "on", out.bars(now), ui.power)
        return ("top", (0, 0, p.w, 46), state, draw_top, (), COAL)

    def mouse_bottom(self, p, out, ui, now, hints):
        """The line along the bottom: what the buttons do on this page; or something to say; or HOME, held."""
        held = out.home_held(now)
        note = ui.note[0] if ui.note and now < ui.note[1] else ""
        if not note and ui.page == "main" and out.status(now) == "on":
            if out.usb == "asleep" and not out.tv:
                note = "The computer's asleep. Press A to wake it."
            elif out.usb != "ok":
                note = ("The board isn't getting through to the TV. Is the TV on?" if out.tv else
                        "The board isn't getting through to a computer. Is it plugged in?")
        frac = min(1.0, held / PILOT_LET_GO) if held > 0.25 else 0.0
        state = ("" if frac else note, () if frac or note else tuple((k, w) for k, w, _ in hints), round(frac, 2))
        taps = [] if frac or note else [((x, p.h - 40, w, 40),) + tuple(what) for (x, w), (_, _, what) in
                                        zip(hints_at(p, [(k, w) for k, w, _ in hints]), hints)]
        return ("bottom", (0, p.h - 40, p.w, 40), state, draw_bottom, taps, COAL)

    def mouse_main_cells(self, p, out, ui, now):
        good, held, has = out.status(now) == "on", out.held_now(), self.mouse_has()
        pointer, wheel = out.style
        hints = [("HOME", "Menu", ("mouse", "menu"))]
        if out.both:
            hints.append(("HOME ×2", "PC mode" if out.tv else "TV mode", ("mouse", "mode")))
        hints.append(("Hold HOME", "Let go", ("mouse", "stop")))
        cells = [self.mouse_top(p, out, ui, now), self.mouse_bottom(p, out, ui, now, hints)]
        words = {b: self.mouse_label(b)[0] for b in COLUMN_LEFT + COLUMN_RIGHT if b in has}
        moves = pointer and not out.tv
        whole = moves or all(out.does(way) == way and not out.says.get(way) for way in DPAD_WAYS)   # (its d-pad: one)
        columns = [[(b, 1) for b in names if words.get(b) and not (whole and b in DPAD_WAYS)]
                   for names in (COLUMN_LEFT, COLUMN_RIGHT)]
        if whole:                                      # (as tall as four of the others)
            columns[0].insert(sum(b in ("l2", "l") for b, _ in columns[0]), ("pad", 4))
        # eight rows down each side, or the fewer there are in their middle; between them (over them, on a narrow
        # screen) which it is, what's just been done, and the sticks
        narrow = p.w < NARROW
        over = 144 if narrow else 58
        step = min((p.h - 44 - over) / 8, ROW_MOST)
        first = over + (p.h - 44 - over - 8 * step) / 2
        rows = max(sum(n for _, n in column) for column in columns)
        side, mid = (p.w - 40) / 2 if narrow else 186, p.w / 2
        for right, column in enumerate(columns):
            y = first + step * (8 - rows) / 2
            for b, n in column:
                rect = (p.w - 14 - side if right else 14, y, side, step * n)
                y += step * n
                if b == "pad":
                    top, arm = rect[1] + rect[3] / 2 - 56, 37.4
                    taps = [((14 + ax * arm, top + ay * arm, arm, arm), "mouse", "press", way) for way, (ax, ay) in
                            (("up", (1, 0)), ("down", (1, 2)), ("left", (0, 1)), ("right", (2, 1)))]
                    cells.append(("pad", rect, (tuple(way in held for way in ("up", "down", "left", "right")), good,
                                                ("Pointer",) if moves else ("Arrow", "keys")), draw_pad, taps, COAL))
                    continue
                name = {"l": "L1", "r": "R1"}[b] if b in ("l", "r") and "l2" in has else b.upper()
                shows = (b if b in DPAD_WAYS or b == "select" else name, words[b], b in held, bool(right), good)
                cells.append((b, rect, shows, draw_button, [(rect, "mouse", "press", b)], COAL))
        drop = 0 if narrow else first - 58 + (step - 47.25) / 2
        if out.both:
            rect = (mid - 74, 54 if narrow else 62 + drop, 148, 36)
            cells.append(("mode", rect, out.tv, draw_mode, [(rect, "mouse", "mode")], COAL))
        said = ui.said if ui.said and now - ui.said[2] < SAID_FOR else None
        rect = (14, 97, p.w - 28, 46) if narrow else (mid - 108, 118 + drop, 216, 100)
        if good:
            cells.append(("said", rect, (said[0], said[1], now - said[2] < SAID_FRESH) if said else ("", "", False),
                          draw_said, (), COAL))
        else:
            lines = ("Getting in touch…",) if out.status(now) == "asking" else \
                ("Not responding", "Is its board plugged in, and on your WiFi?") if narrow else \
                ("Not responding", "Is its board plugged in,", "and on your WiFi?")
            cells.append(("help", rect, lines, draw_help, (), COAL))
        if narrow:                                     # (no room for the sticks)
            return cells
        pushes, reach = out.pushes(now), p.u(49 - 14)
        names = ((out.says.get("ls") or "Arrows", out.says.get("rs") or "Volume") if out.tv
                 else ("Pointer", "Scroll"))
        there = (not pointer, not pointer and not wheel) if out.tv else (True, True)   # (a TV's: sticks alone)
        shown = [i for i in (0, 1) if there[i]]
        for n, i in enumerate(shown):
            x = mid - 104 + 110 * n if len(shown) == 2 else mid - 49
            cells.append((f"dial{i}", (x, 262 + drop + (step - 47.25) * 4, 98, 150),
                          (int(pushes[2 * i] * reach), int(pushes[2 * i + 1] * reach), names[i], good), draw_dial, (),
                          COAL))
        return cells

    def mouse_type_cells(self, p, out, ui, now):
        has = self.mouse_has()
        hints = [("A", "Type", ("keys", "a")), ("B", "Delete", ("keys", "b")), ("X", "Space", ("keys", "x")),
                 ("Y", "Shift", ("keys", "y")), ("START", "Enter", ("keys", "start"))]
        hints += [("L2", "Click", ("keys", "l2"))] if "l2" in has else []
        hints.append(("SEL", "Close", ("keys", "select")))
        cells = [self.mouse_top(p, out, ui, now), self.mouse_bottom(p, out, ui, now, hints),
                 ("words", (14, 54, p.w - 28, 46), (ui.words, out.caps), draw_words, (), COAL)]
        unit, tall, top = (p.w - 24) / 10, (p.h - 40 - 112 - 4) / 6, 110
        here, upper = self.mouse_here()[0], ui.shift or ui.lock
        for r, row in enumerate(self.mouse_keys()):
            at = 0.0
            for i, key in enumerate(row):
                k, name, wide = key
                if upper and not ui.signs and len(name) == 1 and k == name:
                    name = TYPE_UPPER.get(name, name.upper())
                if k == "SHIFT" and ui.lock:
                    name = "SHIFT"
                on = (k == "SHIFT" and upper) or (k == "SIGNS" and ui.signs) or k in ui.with_
                rect = (12 + at * unit, top + r * tall, wide * unit, tall)
                cells.append((f"key{r}.{i}", rect, (name, r == ui.row and key is here, on, r >= 4 and k != " "),
                              draw_key, [(rect, "mouse", "key", r, i)], COAL))
                at += wide
        return cells

    def mouse_short_cells(self, p, out, ui, now):
        l, r = ("L1", "R1") if "l2" in self.mouse_has() else ("L", "R")
        hints = [("A", "Send", ("keys", "a")), (l, "", ("keys", "l")), (r, "Page", ("keys", "r")),
                 ("B", "Back", ("keys", "b"))]
        tabs = self.mouse_tabs()
        ui.tab %= len(tabs)
        items = tabs[ui.tab][1]
        at = min(ui.at.get(ui.tab, 0), len(items) - 1)
        names = tuple(name for name, _ in tabs)
        cells = [self.mouse_top(p, out, ui, now), self.mouse_bottom(p, out, ui, now, hints),
                 ("tabs", (0, 48, p.w, 40), (names, ui.tab), draw_tabs,
                  [((x, 48, w, 40), "mouse", "tab", i) for i, x, w in tabs_at(p, names, ui.tab)], COAL)]
        across, top, room = self.mouse_across(), 94, p.h - 40 - 94 - 4
        down = TILES_DOWN if across > 2 else max(TILES_DOWN, int(room // 80))
        rows, wide, tall = -(-len(items) // across), (p.w - 24) / across, room / down
        first = min(max(0, at // across - down + 1), max(0, rows - down))
        if rows > down:                                # (more than fit: how far down it is, at the edge)
            cells.append(("bar", (p.w - 9, top + 4, 4, room - 8), (first / rows, down / rows), draw_bar, (), COAL))
        for i, (name, action) in enumerate(items[first * across:(first + down) * across]):
            row, col = divmod(i, across)
            rect, i = (12 + col * wide, top + row * tall, wide, tall), first * across + i
            cells.append((f"tile{i - first * across}", rect, (name, shortcut_small(action), i == at), draw_tile,
                          [(rect, "mouse", "tile", i)], COAL))
        return cells

    def mouse_menu_cells(self, p, out, ui, now):
        rows = self.mouse_menu()
        ui.sel = min(ui.sel, len(rows) - 1)
        tall, w = 42, 372
        h = len(rows) * tall + 24
        x, y = (p.w - w) / 2, (p.h - h) / 2 - 4
        hints = [("A", "Choose", ("keys", "a"))]
        if rows[ui.sel][4]:
            hints.append(("◀▶", "Change", ("keys", "right")))
        hints += [("HOME", "Close", ("mouse", "main")), ("Hold HOME", "Let go", ("mouse", "stop"))]
        cells = [("panel", (x, y, w, h), "panel", draw_panel, [((0, 0, p.w, p.h - 40), "mouse", "main"),
                                                               ((x, y, w, h), "mouse", "nothing")], COAL),
                 self.mouse_bottom(p, out, ui, now, hints)]
        for i, (what, name, value, level, turns, faint) in enumerate(rows):
            rect = (x + 10, y + 12 + i * tall, w - 20, tall)
            taps = [(rect, "mouse", "row", i)]
            if what == "speed":                        # (tapped: slower on its left half, faster on its right)
                half = rect[2] / 2
                taps = [((rect[0], rect[1], half, tall), "mouse", "row", i, "left"),
                        ((rect[0] + half, rect[1], half, tall), "mouse", "row", i, "right")]
            cells.append((f"row{i}", rect, (name, value, level, turns, faint, i == ui.sel), draw_row, taps, SLATE))
        return cells


# ---- how each cell's drawn: p a Pen, x y w h its place in the menus' pixels, st what it shows ------------------------
def draw_top(p, x, y, w, h, st):
    title, on, bars, power = st
    mid = y + h // 2
    p.fill(x, y + h - 1, w, 1, RIM)
    right = x + w - p.u(16)
    if power:
        percent, charging = power
        low = percent <= 15 and not charging
        right -= p.text(right, mid, f"{percent}%", "small", LIT if low else SOFT, "r")
        bw, bh, edge, t = p.u(24), p.u(12), LIT if low else ASH, max(1, p.u(3))
        right -= p.u(8) + bw + p.u(2)
        p.box(right, mid - bh // 2, bw, bh, p.u(3), COAL, edge, max(1, p.u(1.3)))
        p.fill(right + bw, mid - p.u(3), p.u(2), p.u(6), edge)
        p.fill(right + t, mid - bh // 2 + t, max(1, (bw - 2 * t) * percent // 100), bh - 2 * t, edge)
        if charging:
            right -= p.u(4) + p.text(right - p.u(4), mid, "⚡", "small", CHALK, "r")
        right -= p.u(14)
    if on:
        bw, gap = p.u(4), p.u(2)
        right -= 4 * bw + 3 * gap
        for i in range(4):
            bh = p.u(5 + 3.4 * i)
            p.fill(right + i * (bw + gap), mid + p.u(7) - bh, bw, bh, CHALK if i < bars else RIM)
        right -= p.u(16)
    p.text(x + p.u(16), mid, title, "head", CHALK if on else ASH, "l", right - x - p.u(24))


def hints_gap(p, hints):
    """What a page's buttons do, as many as fit along the bottom, and how far apart (the menus' pixels)."""
    hints = list(hints)
    room = p.u(p.w) - 2 * p.u(14)
    while True:                                        # (closer together when there are many)
        need = sum(p.cap_wide(k) + (p.u(6) + p.wide(what, "small") if what else 0) for k, what in hints)
        gap = min(p.u(15), (room - need) // max(1, len(hints) - 1))
        if gap >= p.u(6) or len(hints) < 2:
            return hints, gap
        hints.pop(-2)                                  # (the last is how to leave: that one stays)


def hints_at(p, hints):
    """Where each is along the bottom: [(its left, how wide)], in the page's own sizes. One that isn't there: a place
    of no size."""
    shown, gap = hints_gap(p, hints)
    at, out = p.u(14), []
    for k, what in hints:
        if (k, what) not in shown:
            out.append((0, 0))
            continue
        w = p.cap_wide(k) + (p.u(6) + p.wide(what, "small") if what else 0) + gap
        out.append(((at - gap / 2) / p.s, w / p.s))
        at += w
    return out


def draw_bottom(p, x, y, w, h, st):
    note, hints, held = st
    p.fill(x, y, w, 1, RIM)
    mid, at, end = y + h // 2 + 1, x + p.u(14), x + w - p.u(14)
    if held:                                           # (HOME, held: a bar filling up till it lets go)
        at += p.cap(at, mid, "HOME", on=True, small=True) + p.u(8)
        at += p.text(at, mid, "Keep holding it to let go", "small", CHALK) + p.u(16)
        bw, bh = max(0, min(p.u(160), end - at)), p.u(6)
        p.box(at, mid - bh // 2, bw, bh, bh // 2, RIM)
        p.box(at, mid - bh // 2, max(bh, int(bw * held)), bh, bh // 2, LIT)
        return
    if note:
        p.text(at, mid, note, "small", CHALK, "l", end - at)
        return
    shown, gap = hints_gap(p, hints)
    for k, what in shown:
        at += p.cap(at, mid, k, small=True)
        if what:
            at += p.u(6) + p.text(at + p.u(6), mid, what, "small", SOFT)
        at += gap


def draw_button(p, x, y, w, h, st):
    name, what, on, right, good = st
    mid, gap = y + h // 2, p.u(10)
    ink = LIT_INK if on else SOFT if good else FAINT
    if right:
        used = p.cap(x + w, mid, name, on, "r")
        p.text(x + w - used - gap, mid, what, "text", ink, "r", w - used - gap)
    else:
        used = p.cap(x, mid, name, on)
        p.text(x + used + gap, mid, what, "text", ink, "l", w - used - gap)


def draw_pad(p, x, y, w, h, st):
    """The d-pad, as one."""
    held, good, words = st
    size, arm, r = p.u(112), p.u(37), p.u(8)
    top, mid = y + (h - size) // 2, y + h // 2
    a = (size - arm) // 2
    p.box(x + a, top, arm, size, r, CAP)
    p.box(x, top + a, size, arm, r, CAP)
    places = ((x + a, top), (x + a, top + size - arm), (x, top + a), (x + size - arm, top + a))
    for on, mark, (ax, ay) in zip(held, "▲▼◀▶", places):
        if on:
            p.box(ax, ay, arm, arm, r, LIT)
        p.arrow(ax + arm // 2, ay + arm // 2, p.u(11), mark, LIT_INK if on else SOFT)
    ink = LIT_INK if any(held) else SOFT if good else FAINT
    for i, word in enumerate(words):
        p.text(x + size + p.u(12), mid + p.u(-10 + 21 * i if len(words) > 1 else 0), word, "text", ink)


def draw_mode(p, x, y, w, h, tv):
    p.box(x, y, w, h, h // 2, SLATE, RIM)
    half, t = w // 2, p.u(3)
    p.box(x + (half if tv else 0) + t, y + t, half - 2 * t, h - 2 * t, h // 2 - t, CHALK)
    for i, name in enumerate(("PC", "TV")):
        p.text(x + half * i + half // 2, y + h // 2, name, "bold", COAL if bool(i) == bool(tv) else ASH, "c")


def draw_said(p, x, y, w, h, st):
    big, small, fresh = st
    font, one, two = ("head", 13, 35) if h < p.u(60) else ("big", 40, 74)   # (a narrow screen's: less room for it)
    p.text(x + w // 2, y + p.u(one), big, font, CHALK if fresh else FAINT, "c", w)
    p.text(x + w // 2, y + p.u(two), small, "small", ASH if fresh else FAINT, "c", w)


def draw_help(p, x, y, w, h, lines):
    for i, line in enumerate(lines):
        p.text(x + w // 2, y + p.u((13 if h < p.u(60) else 28) + 23 * i), line, "bold" if i == 0 else "small",
               CHALK if i == 0 else ASH, "c", w)


def draw_dial(p, x, y, w, h, st):
    """A stick: where it's pushed, and what it does."""
    dx, dy, what, good = st
    cx, cy, line = x + w // 2, y + w // 2, max(1, p.u(1))
    p.box(x, y, w, w, w // 2, SLATE, RIM, max(1, p.u(2)))
    reach = w // 2 - p.u(12)
    p.fill(cx - reach, cy, 2 * reach, line, CAP)
    p.fill(cx, cy - reach, line, 2 * reach, CAP)
    p.disc(cx + dx, cy + dy, p.u(9), LIT if dx or dy else CHALK)
    p.text(x + w // 2, y + w + p.u(20), what, "small", ASH if good else FAINT, "c", w)


def draw_words(p, x, y, w, h, st):
    """What's been typed: the end of it, where it's long."""
    words, caps = st
    p.box(x, y, w, h, p.u(9), SLATE, RIM)
    mid, room, at = y + h // 2, w - p.u(34), x + p.u(14)
    if caps:
        room -= p.text(x + w - p.u(14), mid, "Caps Lock is on", "small", LIT, "r") + p.u(12)
    if words:
        while p.wide(words, "head") > room:
            words = words[max(1, (len(words) - 80) // 2):]
        end = at + p.wide(words.replace(" ", "\u00a0"), "head")
        p.text(at, mid, words, "head", CHALK)
    else:
        end = at
        p.text(at + p.u(10), mid, "What you type shows up here too", "small", FAINT, "l", room)
    p.fill(end + p.u(3), mid - p.u(11), max(2, p.u(2)), p.u(22), LIT)


def draw_key(p, x, y, w, h, st):
    name, picked, on, own = st
    g = p.u(2.5)
    p.box(x + g, y + g, w - 2 * g, h - 2 * g, p.u(8), LIT if picked else CHALK if on else SLATE if own else CAP)
    ink = LIT_INK if picked else COAL if on else SOFT if own else CHALK
    font = "small" if len(name) > 1 or name in "▲▼◀▶" else "text" if name == "⌫" else "key"
    p.text(x + w // 2, y + h // 2, name, font, ink, "c", w - 2 * g)


def tabs_at(p, names, at):
    """The shortcuts' pages along the top that there's room for, the one that's up among them: [(which, its left, how
    wide)], in the page's own sizes."""
    gap, pad = 20, 16
    wide = [p.wide(name, "bold") / p.s for name in names]
    start = 0
    while start < at and sum(wide[start:at + 1]) + gap * (at - start) + (gap if start else 0) > p.w - 2 * pad - gap:
        start += 1
    x, out = pad + (20 if start else 0), []
    for i in range(start, len(names)):
        if x + wide[i] > p.w - pad - (0 if i == len(names) - 1 else 14):
            break
        out.append((i, x - gap / 2, wide[i] + gap))
        x += wide[i] + gap
    return out


def draw_tabs(p, x, y, w, h, st):
    names, at = st
    mid, shown = y + h // 2 - p.u(2), tabs_at(p, names, at)
    if shown and shown[0][0]:
        p.text(x + p.u(16), mid, "‹", "head", FAINT)
    if shown and shown[-1][0] < len(names) - 1:
        p.text(x + w - p.u(16), mid, "›", "head", FAINT, "r")
    for i, left, wide in shown:
        left, wide = p.u(left + 10), p.u(wide - 20)
        p.text(left, mid, names[i], "bold" if i == at else "text", CHALK if i == at else ASH)
        if i == at:
            p.box(left, y + h - p.u(6), wide, p.u(3), p.u(1), LIT)


def draw_tile(p, x, y, w, h, st):
    name, small, on = st
    g = p.u(4)
    p.box(x + g, y + g, w - 2 * g, h - 2 * g, p.u(10), LIT if on else CAP)
    room = w - 2 * g - p.u(22)
    p.text(x + g + p.u(13), y + h // 2 - p.u(11), name, "bold", LIT_INK if on else CHALK, "l", room)
    p.text(x + g + p.u(13), y + h // 2 + p.u(13), small, "small", LIT_SOFT if on else ASH, "l", room)


def draw_bar(p, x, y, w, h, st):
    start, part = st
    p.box(x, y, w, h, w // 2, SLATE)
    p.box(x, y + int(h * start), w, max(w, int(h * part)), w // 2, FAINT)


def draw_panel(p, x, y, w, h, st):
    p.box(x, y, w, h, p.u(14), SLATE, RIM, max(1, p.u(1.5)))


def draw_row(p, x, y, w, h, st):
    """A line of the menu: its name, what it's at, and how far along that is."""
    name, value, level, turns, faint, on = st
    if on:
        p.box(x, y + p.u(2), w, h - p.u(4), p.u(9), CAP)
        p.box(x + p.u(1), y + h // 2 - p.u(9), p.u(4), p.u(18), p.u(2), LIT)
    mid, right = y + h // 2, x + w - p.u(14)
    if on and turns:
        right -= p.text(right, mid, "▶", "small", ASH, "r") + p.u(6)
    if value:
        right -= p.text(right, mid, value, "small" if faint else "text", FAINT if faint else CHALK if on else ASH, "r")
    if level is not None:
        bw, bh = p.u(90), p.u(6)
        right -= bw + p.u(12)
        p.box(right, mid - bh // 2, bw, bh, bh // 2, RIM)
        p.box(right, mid - bh // 2, max(bh, int(bw * level + 0.5)), bh, bh // 2, CHALK if on else SOFT)
    if on and turns:
        right -= p.u(6)
        right -= p.text(right, mid, "◀", "small", ASH, "r")
    p.text(x + p.u(16), mid, name, "bold" if on else "text", FAINT if faint else CHALK if on else SOFT, "l",
           right - x - p.u(20))
