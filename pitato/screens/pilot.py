"""Home > Control another Pietato (pitato/pilot.py has how): this one's buttons working another of yours, as a
controller plugged into it would. Pick which one (A): from then on every button goes there instead (held ones too,
so its games play as they should), this screen says which one it's controlling and that it's in touch, and HOME held
on its own for two seconds lets go of it. And the other side: another of yours asking to control this one (its web
page asks the main loop, app.py, which has the buttons), said on the screen as it begins and ends.

The list has computers and TVs too: each with an ESP32 board plugged into it (esp32/pietato_mouse, pitato/mouse.py),
which is a mouse and keyboard to a computer, or a remote's keys to a TV (X on its row says which it's in). Picked the
same way, this one's sticks and buttons work it, and the web page's remote does too; the screen says what each does
there, HOME tapped pauses it, and HOME held lets go of it as it does of a Pietato."""
import time
import urllib.parse

from ..inputs import BUTTONS, MEDIA_TOGGLE
from ..mouse import (DPAD_WAYS, MOUSE_LOOK, MOUSE_SPEED, MOUSE_SPEEDS, MOUSE_URL, Mice, MouseOut, mouse_said,
                     mouse_speed)
from ..pilot import PILOT_LET_GO, PilotOut
from ..power import wifi_power_save
from ..system import wifi_dev
from ..theme import ACCENT, BG, BODY, DONE, LINE, MUTED, ROW, TEXT, WARN
from ..util import item
from .draw import KEY_GAP
from .games import peer_labels

PILOT_LOOK = 3.0      # seconds between looks at which of your other Pietatos are on, while you pick one
PILOT_DRAW = 0.1      # seconds between drawings of what's held, at most (drawing never holds up the next press)


class PilotScreen:
    """Home > Control another Pietato; and another of yours controlling this one."""

    # -- this one controlling another -----------------------------------------------------------------------------
    def pilot_on(self):
        """This one's buttons are another's now."""
        return getattr(self, "pilot_out", None) is not None

    def pilot_page(self):
        """Home > Control another Pietato is on the screen."""
        return bool(self.active and self.view == "list" and self.tab_type() == "pilot")

    def pilot_rows(self):
        """Your other Pietatos that are on, to pick from (Settings > Share with other Pietatos on, here and there)."""
        return [item("pilot:" + url, name, "pilot", url, sub=urllib.parse.urlsplit(url).hostname or "")
                for url, name in self.saves_peers()] + self.mouse_rows()

    def mouse_rows(self):
        """The computers and TVs on your network with an ESP32 board in them, after your Pietatos: each by the name
        its board gives it (two of a name: the end of its address after it), and which of the two it's set up for."""
        mice = getattr(self, "mice", None)
        found = mice.listed(time.monotonic()) if mice is not None else []
        names = dict(peer_labels([(MOUSE_URL + b["addr"], b["name"]) for b in found]))
        return [dict(item("pilot:" + MOUSE_URL + b["addr"], names[MOUSE_URL + b["addr"]], "pilot",
                          MOUSE_URL + b["addr"],
                          sub=("TV remote" if b["tv"] else "Mouse and keyboard") + f"  ·  {b['addr']}"),
                     mouse={k: b[k] for k in ("addr", "tv", "both", "acts", "says", "speeds")}) for b in found]

    def mice_tick(self, now):
        """The boards asked whether they're there, every MOUSE_LOOK seconds while the list's up, and their answers
        taken: True when the list isn't what they say now (one's come or gone, or says something else of itself)."""
        mice = getattr(self, "mice", None)
        if mice is None:
            mice = self.mice = Mice()
        if now - mice.asked >= MOUSE_LOOK:
            mice.look(now)
        mice.take(now)
        shown = [r["mouse"] for r in self.items.get(self.tab) or [] if r.get("mouse")]
        return shown != [r["mouse"] for r in self.mouse_rows()]

    def pilot_empty(self):
        """(big, small): none to pick."""
        if self.setting("share") == "Off":
            return "Sharing is off", "Turn on Settings > Share with other Pietatos, here and on the other one"
        return "None of your other Pietatos is on", "It needs Settings > Share with other Pietatos on too"

    def pilot_hints(self):
        if self.pilot_on():
            if self.pilot_sticks():                    # (a computer: HOME tapped pauses it)
                return [("HOME", ("Tap to carry on" if self.pilot_out.paused else "Tap to pause") + ", hold to let go")]
            return [("HOME", "Hold it to let go")]
        board = self.pilot_board()
        if board is not None and board["both"]:        # (a computer's or a TV's: X makes it the other's)
            return [("A", "Control it"), ("X", "Use as a mouse" if board["tv"] else "Use as a TV remote"),
                    ("B", "Back")]
        return [("A", "Control it"), ("B", "Back")] if self.tab_items() else [("B", "Back")]

    def pilot_board(self):
        """The row picked is a computer's or a TV's board: what its row has of it (None: it's a Pietato's, or
        there's none)."""
        rows, sel = self.tab_items(), self.sels.get(self.tab, 0)
        return rows[sel].get("mouse") if sel < len(rows) else None

    def pilot_has(self):
        """The buttons this one's controllers have (an N64 game there wants to know whether there's an L2, say)."""
        pads = [p for p in (self.pads.by_path.values() if self.pads else []) if getattr(p, "kind", "") != "pilot"]
        return sorted({b for p in pads for b in BUTTONS if p.has_button(b)} or set(BUTTONS))

    def pilot_start(self, it, password=None):
        """A on one of them: this one's buttons are its, once it's said yes. With its web page's password, if it's
        been given one (kept from last time, or just typed)."""
        if self.pilot_on():
            return
        if it.get("mouse"):                            # (a computer, through its board)
            self.mouse_start(it)
            return
        url = it["src"]
        if password is None:
            password = self.state["pilot"].get(url)
        self.pilot_out = PilotOut(url, it["title"], self.pilot_has(), changed=self.pilot_changed, password=password)
        self.pilot_shown = None
        print(f"pilot: controlling {it['title']} ({url})", flush=True)
        self.dirty = True

    def mouse_start(self, it):
        """A on a computer or a TV: this one's sticks and buttons are its mouse and keyboard, or its remote, from now
        (pitato/mouse.py)."""
        board = it["mouse"]
        self.pilot_out = MouseOut(board["addr"], it["title"], board["acts"], self.pilot_has(),
                                  changed=self.pilot_changed, style=self.mouse_style(getattr(self, "input_pad", None)),
                                  tv=board["tv"], says=board["says"], speed=self.pointer_speed(),
                                  speeds=board["speeds"])
        self.pilot_shown = None
        print(f"mouse: controlling {it['title']} ({board['addr']})", flush=True)
        self.dirty = True

    def pointer_speed(self):
        """How fast a computer's pointer goes, as a percentage of its board's own speed (the web page's Pointer speed
        slider, kept)."""
        return mouse_speed(self.setting("pointer_speed")) or MOUSE_SPEED

    def web_mouse(self):
        """For the web page: the computer or TV this one's controlling through a board (None: none). Its name,
        whether it's a TV's, the pointer's speed and what the slider can make it, and whether its board takes a
        speed (an older sketch's doesn't: the page says so)."""
        out = getattr(self, "pilot_out", None)
        if out is None or not getattr(out, "mouse", False):
            return None
        return {"name": out.name, "tv": out.tv, "speed": self.pointer_speed(), "speeds": out.speeds,
                "least": MOUSE_SPEEDS[0], "most": MOUSE_SPEEDS[1], "step": MOUSE_SPEEDS[2], "usual": MOUSE_SPEED}

    def web_set_pointer_speed(self, value, cmd):
        """The web page's Pointer speed slider, moved: kept, and the computer in hand told at once."""
        speed = mouse_speed(value)
        if speed is None:
            return {"error": f"From {MOUSE_SPEEDS[0]}% to {MOUSE_SPEEDS[1]}%"}
        self.set_setting("pointer_speed", str(speed))
        out = getattr(self, "pilot_out", None)
        if getattr(out, "mouse", False):
            out.set_speed(speed)
        return {"ok": True}

    @staticmethod
    def mouse_style(pad):
        """A controller, as a computer's mouse: (its d-pad moves the pointer, its L and R turn the wheel). A stick of
        its own moves the pointer instead (its d-pad's then the arrow keys, say), and one on the right is the wheel."""
        apart = pad is not None and pad.dpad_apart()
        return not apart, not (apart and "ry" in pad.sticks.values())

    def pilot_sticks(self):
        """It's a computer this one's controlling: the sticks go to it as they are (the main loop asks)."""
        return getattr(getattr(self, "pilot_out", None), "mouse", False)

    def pilot_stick(self, axis, value):
        """(The main loop.) A stick moved, for the computer: its pointer, or its wheel."""
        out = getattr(self, "pilot_out", None)
        if out is not None and getattr(out, "mouse", False):
            out.stick(axis, value)

    def pilot_password(self, out):
        """Its web page has a password (Settings on its web page): typed here, once (kept, for next time). The one
        kept, or typed, wasn't it: said, and asked for again."""
        it = {"src": out.url, "title": out.name}
        if out.password:
            self.toast("That isn't its password", 3)
            if self.state["pilot"].pop(out.url, None) is not None:
                self.save_state()
        self.open_keyboard(f"{out.name}'s web page password", "", lambda text: self.pilot_start(it, password=text),
                           strip=False)

    def pilot_changed(self):
        """(Its thread.) How it's going has changed: drawn again, now."""
        self.dirty = True
        self.wake()

    def pilot_press(self, name, down, pad=None):
        """(The main loop: a controller or a keyboard here.) A button, down or up, for the other one. pad: the
        controller it's from, which a computer's board is told of (whether it has sticks: mouse_style)."""
        out = getattr(self, "pilot_out", None)
        if out is None:
            return
        if getattr(out, "mouse", False):
            out.press(name, down, *self.mouse_style(pad))
        else:
            out.press(name, down)                      # (lit on the screen at its next tick: pilot_tick)

    def pilot_let_go(self):
        """A controller here unplugged: what it held, let go of there too."""
        out = getattr(self, "pilot_out", None)
        if out is not None:
            out.let_go()
            self.dirty = True

    def pilot_stop(self, words=None):
        """This one's buttons its own again (the other one's told so), and said."""
        out = getattr(self, "pilot_out", None)
        if out is None:
            return
        self.pilot_out = None
        out.stop()
        print(f"pilot: let go of {out.name}", flush=True)
        self.stir()
        self.toast(words or f"Stopped controlling {out.name}", 3)
        if self.pilot_page():
            self.mice_stay(time.monotonic())
            self.pilot_look(time.monotonic())
        self.dirty = True

    def mice_stay(self, now, but=None):
        """The list's boards as they were before one of them (or another Pietato) was controlled: none was asked
        whether it's there meanwhile, so the list comes back with them on it, the one picked still picked, and
        not empty for a moment (but: one that didn't answer)."""
        mice = getattr(self, "mice", None)
        if mice is not None:
            mice.stay(now, but)

    def pilot_look(self, now):
        """Which of your other Pietatos are on: the list as it is now (the one picked kept picked)."""
        self.pilot_looked = now
        rows = self.pilot_rows()
        was = self.items.get(self.tab) or []
        if [(r["src"], r["title"], r["sub"], r.get("mouse")) for r in rows] \
                == [(r["src"], r["title"], r["sub"], r.get("mouse")) for r in was]:
            return
        sel = self.sels.get(self.tab, 0)
        picked = was[sel]["src"] if sel < len(was) else None
        self.items[self.tab] = rows
        self.sels[self.tab] = next((k for k, r in enumerate(rows) if r["src"] == picked),
                                   min(sel, max(len(rows) - 1, 0)))
        self.dirty = True

    def press_pilot(self, name, repeat):
        """While it's controlling another Pietato, only the web page's remote (or a touch) gets here: B lets go of
        it. Otherwise the list as any is ("pass"), but for X on a computer's or a TV's board: it's made the other's
        (its row says which, once it's answered)."""
        if not self.pilot_on():
            board = self.pilot_board()
            if name != "x" or board is None or not board["both"]:
                return "pass"
            if not repeat and getattr(self, "mice", None) is not None:
                self.mice.switch(board["addr"])
            return None
        if name == "b" and not repeat:
            self.pilot_stop()
        return None

    def pilot_tick(self, now):
        """Picking: the list kept up to date. Controlling: let go of it as HOME's been held long enough, as something
        else is on the screen here now, or as it won't (said)."""
        out = getattr(self, "pilot_out", None)
        if out is None:
            if self.pilot_page() and (self.mice_tick(now) or now - getattr(self, "pilot_looked", 0.0) >= PILOT_LOOK):
                self.pilot_look(now)
            return
        if not self.pilot_page():
            self.pilot_stop()
            return
        state = out.status(now)
        if state == "failed":
            self.pilot_out = None
            out.stop()
            if out.why == "password":                  # (its web page has a password: typed here)
                self.pilot_password(out)
            else:
                self.toast(out.why or f"{out.name} not responding", 4)
                self.mice_stay(now, getattr(out, "addr", None))
                self.pilot_look(now)
            self.dirty = True
            return
        if out.password and state == "on" and self.state["pilot"].get(out.url) != out.password:
            self.state["pilot"][out.url] = out.password   # (its password: it let this one in, so kept for next time)
            self.save_state()
        held = out.home_held(now)
        if held >= PILOT_LET_GO:
            self.pilot_stop()
            return
        if held or state != getattr(self, "pilot_shown", None):
            self.dirty = True                          # (HOME's ring filling up; or in touch, or not)
        elif (out.held_now() != getattr(self, "pilot_lit", None)
              and now - getattr(self, "pilot_drawn", 0.0) >= PILOT_DRAW):
            self.dirty = True                          # (what's held, lit: as often as PILOT_DRAW)

    def pilot_tick_limit(self):
        """While it's controlling another: often enough for HOME's ring as it's held, and what's held lit."""
        out = getattr(self, "pilot_out", None)
        return 0.05 if out is not None and out.home_at is not None else PILOT_DRAW

    def pilot_art(self, d, x, mid, it):
        """A row's dot: the other Pietato's colour (or a plain one, for one that doesn't say). A computer: a mouse."""
        if it.get("mouse"):
            d.rounded_rectangle((x, mid - 9, x + 12, mid + 9), radius=6, outline=MUTED, width=2)
            d.line((x + 6, mid - 6, x + 6, mid - 2), fill=MUTED, width=2)
        elif not self.peer_dot(d, x + 6, mid, it["src"], r=6):
            d.ellipse((x, mid - 6, x + 12, mid + 6), outline=MUTED, width=2)
        return x + 26

    def render_pilot(self):
        """Controlling another one: its name, with its colour's dot; in touch or not; what's held down, lit on a
        controller; and HOME's ring filling up as it's held."""
        out = self.pilot_out
        if getattr(out, "mouse", False):               # (a computer: what each button does there)
            return self.render_mouse()
        F = self.fonts
        img, d = self.canvas()
        W, H = self.fb.w, self.fb.h
        self.header(img, d)
        now = time.monotonic()
        state = out.status(now)
        self.pilot_shown, self.pilot_lit, self.pilot_drawn = state, out.held_now(), now
        d.text((20, self.LIST_TOP + 10), "Home  ›  Control another Pietato", font=F["small"], fill=MUTED, anchor="lm")
        top, bottom = self.LIST_TOP + 28, H - self.FOOTER - 6
        y = top + max(10, (bottom - top - 330) // 2)
        d.text((W / 2, y + 10), "Controlling", font=F["small"], fill=MUTED, anchor="mm")
        name = self.fit(d, out.name, F["big"], W - 80)
        tw = d.textlength(name, font=F["big"])
        dot = self.peer_colour(out.url) is not None
        d.text((W / 2 + (9 if dot else 0), y + 42), name, font=F["big"], fill=TEXT, anchor="mm")
        if dot:
            self.peer_dot(d, W / 2 - tw / 2 - 5, y + 42, out.url, r=6)
        words, colour = {"on": ("In touch", DONE), "quiet": ("Not responding: is it on, and on your WiFi?", WARN),
                         "asking": ("Getting in touch…" if not out.was_on else "Getting in touch again…", ACCENT)
                         }.get(state, ("", MUTED))
        words = self.fit(d, words, F["small"], W - 100)
        pw = d.textlength(words, font=F["small"]) + 38
        py = y + 80
        d.rounded_rectangle((W / 2 - pw / 2, py - 14, W / 2 + pw / 2, py + 14), radius=14, fill=ROW)
        d.ellipse((W / 2 - pw / 2 + 12, py - 4, W / 2 - pw / 2 + 20, py + 4), fill=colour)
        d.text((W / 2 - pw / 2 + 28, py), words, font=F["small"], fill=TEXT if state == "on" else colour,
               anchor="lm")
        self.pilot_pad(d, W / 2, py + 40, self.pilot_lit, set(out.has))
        held = out.home_held(now)
        hints = [("HOME", "Keep holding it to let go", True)] if held else self.pilot_hints()
        self.footer(d, hints, always=True)
        if held:                                       # (its ring, filling up beside it)
            x = 20 + self.key_w(d, "HOME") + 7 + d.textlength(hints[0][1], font=F["small"]) + 22
            self.pilot_ring(d, x, H - type(self).FOOTER // 2, min(held / PILOT_LET_GO, 1.0))
        self.fb.show(img)

    def mouse_legend(self, out):
        """What this one's sticks and buttons do on the computer or the TV, for the controller in hand: [([(a button
        as the hints draw it, the names that light it)], what it does)]. Only the buttons this one's controllers
        have, and that do something there. A TV's: what its board says each key is for, where it does."""
        pointer, wheel = out.style                     # (no stick of its own; none on the right)
        acts, says, has = out.acts, out.says, set(self.pilot_has())   # (the controllers plugged in now)
        if out.tv:                                     # (a TV's: a stick only where the board says what it's for)
            rows = [([(mark, {stick})], says[stick]) for mark, stick, there in
                    (("L-STICK", "ls", not pointer), ("R-STICK", "rs", not pointer and not wheel))
                    if there and says.get(stick)]
            pointer = wheel = False                    # (...and every button's a button)
        else:
            rows = [([("PAD", set(DPAD_WAYS))], "Pointer")] if pointer else [([("L-STICK", {"ls"})], "Pointer")]
            rows.append(([("L", {"l"}), ("R", {"r"})], "Scroll") if wheel else ([("R-STICK", {"rs"})], "Scroll"))
        if not pointer:                                # (its d-pad, free for what the board says: the arrow keys)
            if all(acts.get(way) == way for way in DPAD_WAYS):
                rows.append(([("PAD", set(DPAD_WAYS))], "Move" if out.tv else "Arrow keys"))
            else:
                rows += [([(mark, {way})], says.get(way) or mouse_said(acts[way])) for way, mark in
                         (("up", "▲"), ("down", "▼"), ("left", "◀"), ("right", "▶")) if acts.get(way)]
        for name, mark in (("a", "A"), ("b", "B"), ("x", "X"), ("y", "Y"), ("l", "L"), ("r", "R"), ("l2", "L2"),
                           ("r2", "R2"), ("select", "SELECT"), ("start", "START")):
            if name in has and acts.get(name) and not (wheel and name in ("l", "r")):
                rows.append(([(mark, {name})], says.get(name) or mouse_said(acts[name])))
        return rows

    def render_mouse(self):
        """Controlling a computer or a TV: its name; in touch, paused or not; what each button does there, lit as
        it's held (and tapped on the web page's copy of the screen, pressed there); and HOME's ring filling up as
        it's held."""
        out = self.pilot_out
        F = self.fonts
        img, d = self.canvas()
        W, H = self.fb.w, self.fb.h
        self.header(img, d)
        now = time.monotonic()
        state = out.status(now)
        lit = out.held_now()
        self.pilot_shown, self.pilot_lit, self.pilot_drawn = state, lit, now
        d.text((20, self.LIST_TOP + 10), "Home  ›  Control another Pietato", font=F["small"], fill=MUTED, anchor="lm")
        rows = self.mouse_legend(out)
        top, bottom = self.LIST_TOP + 28, H - self.FOOTER - 6
        cols = 2 if W >= 520 else 1
        step = 28
        per = max(1, min(-(-len(rows) // cols), (bottom - top - 118) // step))   # (as many rows as there's room for)
        y = top + max(4, (bottom - top - 118 - per * step) // 2)
        d.text((W / 2, y + 10), "Controlling", font=F["small"], fill=MUTED, anchor="mm")
        d.text((W / 2, y + 42), self.fit(d, out.name, F["big"], W - 80), font=F["big"], fill=TEXT, anchor="mm")
        words, colour = {"on": ("In touch", DONE), "paused": ("Paused", MUTED),
                         "quiet": ("Not responding: is its board plugged in, and on your WiFi?", WARN),
                         "asking": ("Getting in touch…", ACCENT)}.get(state, ("", MUTED))
        words = self.fit(d, words, F["small"], W - 100)
        pw = d.textlength(words, font=F["small"]) + 38
        py = y + 80
        d.rounded_rectangle((W / 2 - pw / 2, py - 14, W / 2 + pw / 2, py + 14), radius=14, fill=ROW)
        d.ellipse((W / 2 - pw / 2 + 12, py - 4, W / 2 - pw / 2 + 20, py + 4), fill=colour)
        d.text((W / 2 - pw / 2 + 28, py), words, font=F["small"], fill=TEXT if state == "on" else colour,
               anchor="lm")
        columns, between = [rows[c * per:(c + 1) * per] for c in range(cols)], 44
        columns = [c for c in columns if c]
        keys = [max(sum(self.key_w(d, mark) + KEY_GAP for mark, _ in marks) for marks, _ in c) + 8 for c in columns]
        room = (W - 40 - between * (len(columns) - 1)) / len(columns)   # (a column, at most: its words cut to fit)
        wide = [min(room, k + max(d.textlength(what, font=F["small"]) for _, what in c))
                for k, c in zip(keys, columns)]
        x = (W - sum(wide) - between * (len(columns) - 1)) / 2   # (side by side, in the middle of the screen)
        for c, mine in enumerate(columns):
            for r, (marks, what) in enumerate(mine):
                ky, kx = y + 118 + r * step + step / 2, x
                for mark, names in marks:
                    kx = self.key(d, kx, ky, mark, on=bool(names & lit)) + KEY_GAP
                d.text((x + keys[c], ky), self.fit(d, what, F["small"], wide[c] - keys[c]), font=F["small"],
                       fill=BODY if state in ("on", "asking") else MUTED, anchor="lm")
                if len(marks) == 1 and len(marks[0][1]) == 1 and marks[0][1] <= set(BUTTONS):
                    self.tappable((x - 6, ky - step / 2, x + wide[c] + 6, ky + step / 2), "keys",
                                  *marks[0][1])        # (a row with one button: tapped, it's pressed)
            x += wide[c] + between
        held = out.home_held(now)
        hints = [("HOME", "Keep holding it to let go", True)] if held else self.pilot_hints()
        self.footer(d, hints, always=True)
        if held:                                       # (its ring, filling up beside it)
            x = 20 + self.key_w(d, "HOME") + 7 + d.textlength(hints[0][1], font=F["small"]) + 22
            self.pilot_ring(d, x, H - type(self).FOOTER // 2, min(held / PILOT_LET_GO, 1.0))
        self.fb.show(img)

    def pilot_ring(self, d, x, cy, frac):
        """HOME held: a ring filling up, till it lets go of the other one."""
        r = 9
        d.ellipse((x - r, cy - r, x + r, cy + r), outline=LINE, width=3)
        if frac > 0:
            d.arc((x - r, cy - r, x + r, cy + r), -90, -90 + 360 * frac, fill=ACCENT, width=3)

    def pilot_pad(self, d, cx, top, held, has):
        """A controller, its buttons held down lit."""
        F = self.fonts

        def lit(name):
            return name in held

        def key(box, name, label="", radius=6, font="badge"):
            on = lit(name)
            d.rounded_rectangle(box, radius=radius, fill=ACCENT if on else ROW, outline=None if on else LINE,
                                width=1)
            if label:
                d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), label, font=F[font], fill=BG if on else BODY,
                       anchor="mm")

        w, h = 330, 150
        x0, y0 = cx - w / 2, top + 16
        for name, x, label in (("l", x0 + 22, "L"), ("r", x0 + w - 92, "R")):
            key((x, top, x + 70, top + 24), name, label, radius=10)
        if "l2" in has or "r2" in has:
            for name, x, label in (("l2", x0 + 98, "L2"), ("r2", x0 + w - 142, "R2")):
                key((x, top + 2, x + 44, top + 22), name, label, radius=9)
        d.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=44, fill=BG, outline=LINE, width=2)
        dx, dy, s = x0 + 70, y0 + h / 2, 21                  # the d-pad
        for name, (ax, ay) in (("up", (0, -1)), ("down", (0, 1)), ("left", (-1, 0)), ("right", (1, 0))):
            bx, by = dx + ax * s, dy + ay * s
            key((bx - s / 2, by - s / 2, bx + s / 2, by + s / 2), name, radius=4)
        d.rectangle((dx - s / 2, dy - s / 2, dx + s / 2, dy + s / 2), fill=ROW)
        fx, fy, r = x0 + w - 70, y0 + h / 2, 13              # A B X Y, as the GPi Case has them
        for name, (ax, ay) in (("x", (0, -1)), ("a", (1, 0)), ("b", (0, 1)), ("y", (-1, 0))):
            bx, by = fx + ax * 25, fy + ay * 25
            key((bx - r, by - r, bx + r, by + r), name, name.upper(), radius=r, font="key")
        mx = cx
        for name, x, label in (("select", mx - 52, "SELECT"), ("start", mx + 8, "START")):
            key((x, y0 + h - 46, x + 44, y0 + h - 30), name, "", radius=8)
            d.text((x + 22, y0 + h - 18), label, font=F["badge"], fill=ACCENT if lit(name) else MUTED, anchor="mm")
        key((mx - 13, y0 + 26, mx + 13, y0 + 52), MEDIA_TOGGLE, "", radius=13)
        d.text((mx, y0 + 64), "HOME", font=F["badge"], fill=ACCENT if lit(MEDIA_TOGGLE) else MUTED, anchor="mm")

    # -- another one controlling this one --------------------------------------------------------------------------
    def pilot_may(self, cmd):
        """POST /api/pilot (another of yours, through webui.py): whether it may (Settings > Share with other Pietatos
        on here, and it's one of yours): {"addr", "name"}, or why not."""
        if self.setting("share") == "Off":
            return {"ok": False, "error": "Its Settings > Share with other Pietatos is off"}
        addr = str(cmd.get("from") or "")
        peers = self.saves_peers(addr)
        if not peers:
            return {"ok": False, "error": "Not one of your Pietatos"}
        if cmd.get("kind") not in ("ask", "end"):
            return {"ok": False, "error": "What's that?"}
        return {"addr": addr, "name": peers[0][1]}

    def pilot_began(self, name, first):
        """Another of yours controlling this one now: said, the screen woken (and the WiFi kept quick while it is: no
        power saving, which would hold its buttons up)."""
        if first:
            dev = wifi_dev()
            self.pilot_wifi = dev if wifi_power_save(dev, False) else None   # (put back as it was, after)
        self.stir()
        if self.active and not self.proc_owns_screen():
            self.toast(f"{name} is controlling this Pietato", 4)
        print(f"pilot: {name} is controlling this one", flush=True)
        self.dirty = True

    def pilot_ended(self, name, why, last):
        """It's let go of this one (why: "bye"), or gone quiet ("gone"); or asked again ("again": not said)."""
        if last and getattr(self, "pilot_wifi", None):
            wifi_power_save(self.pilot_wifi, True)
            self.pilot_wifi = None
        if why in ("bye", "gone"):
            print(f"pilot: {name} " + ("let go of this one" if why == "bye" else "went quiet"), flush=True)
            if self.active and not self.proc_owns_screen():
                self.toast(f"{name} stopped controlling this Pietato" if why == "bye"
                           else f"Lost touch with {name}", 3)
        self.dirty = True
