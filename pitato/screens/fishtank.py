"""Apps' Fish Tank, between your Pietatos (pitato/fishtank.py has the tank itself): this one's fish lives on all the
time, and swims where you swim it while its page is open (the d-pad for as long as it's held, or a controller's left
stick); it tells your others where it is a few times a second (straight to each, on the beacons' port, while anyone's
watching: a screen with its Fish Tank open, or a web page's; now and then, when nobody is), and hears theirs; and it
answers the web page's Fish Tank: the whole grid as it is now, a fish's picture, food dropped in, the grid arranged."""
import collections
import io
import json
import math
import socket
import time
import urllib.parse

from ..cameras import CAM_BEACON
from ..config import clean_name
from ..library import LIBRARY
from ..theme import ACCENTS
from ..fishtank import (Aquarium, FISH_KINDS, FOOD_MOST, GAP_MOST, GRID_MOST, FishTank, name_seed, tail_frame,
                        tail_wag)

FISH_TICK = (0.0, 0.1)       # seconds between moves of this one's fish (media mode's main loop): with its Fish Tank on
                             # the screen, each time round (each picture: it swims smoothly), and otherwise
FISH_SAYS = (0.1, 2.0)       # seconds between telling your others where it is: while anyone's watching, or not
FISH_CLOCKS = 40             # what each of your others said lately, to work out its clock against this one's
FISH_GONE = 4.5              # another not heard from for this long: its tank's gone from the grid
FISH_WATCHED = 10.0          # the web page's Fish Tank asked this lately: someone's watching
FISH_HEARD = 64              # what's heard from your others, waiting for the main loop, at most
FISH_PICS = 64               # fish pictures kept for the web page
FISH_PIC_SIZES = (48, 160)   # ...px long, at least and at most
FISH_WAYS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}   # the d-pad: your fish swims that way
FISH_STICK = (0.25, 0.95)    # a stick: pushed less than this far it's at rest (one never sits quite in the middle),
                             # and this far or further it's right over (as fast as the d-pad swims the fish)


def num(v, lo, hi):
    """A number from another Pietato, if it's one between lo and hi; else None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        return None
    return float(v)


def clean_decor(d):
    """Another tank's look, kept to what's expected (or {} when it isn't): its light. (One that hasn't been updated
    says more, its plants, rocks and bubbles: left out.)"""
    if not isinstance(d, dict):
        return {}
    return {"light": d.get("light") if d.get("light") in ("Day", "Night") else "Day"}


def hex_colour(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


class FishScreen:
    """This Pietato's part of the big tank (fish_setup: media mode's start)."""

    def fish_setup(self):
        self.aquarium = aq = Aquarium()
        self.fish_next = self.fish_said = self.fish_last = 0.0
        self.fish_clocks = {}        # another's id -> (its clock against this one's, lately: when heard less when said)
        self.fish_web_at = -1e9      # when the web page's Fish Tank last asked (monotonic)
        self.fish_sock = None
        self.fish_heard_q = collections.deque(maxlen=FISH_HEARD)   # (from the beacons' listener: the main loop's)
        self.fish_pics = {}          # (kind, tail, size) -> a PNG, for the web page
        self.fish_snap = None        # the whole grid now, for the web page (made on the main loop)
        self.fish_held = set()       # the d-pad's ways held down on its page now: your fish swims that way
        grid = self.setting("fish_grid")
        if isinstance(grid, dict):
            cells = self.fish_cells(grid.get("cells"))
            t = num(grid.get("t"), 0, 1e11)
            if cells is not None and t is not None:
                aq.arrange(cells, t, self.fish_gap(grid.get("gap")))
        self.fish_prefs()
        seed = self.setting("fish_seed")              # (its light's beams: as before, or by its name)
        aq.seed = seed if isinstance(seed, int) and not isinstance(seed, bool) else name_seed(aq.me) & 0x3FFFFFFF

    def fish_prefs(self):
        """Its name, colour, fish and light, as they are now (START's card on its Fish Tank sets them)."""
        aq = self.aquarium
        aq.me, aq.accent = self.own_name(), self.accent_shared()
        aq.kind = self.sim_value(FishTank, "kind")
        aq.light = self.sim_value(FishTank, "light") or "Day"

    @staticmethod
    def fish_cells(cells):
        """A grid's cells, from the web page or another Pietato: {name: (c, r)}, or None when they aren't."""
        if not isinstance(cells, dict) or len(cells) > 64:
            return None
        out = {}
        for name, at in cells.items():
            if not (isinstance(name, str) and isinstance(at, (list, tuple)) and len(at) == 2):
                return None
            c, r = at
            if any(isinstance(v, bool) or not isinstance(v, int) or not -GRID_MOST < v < 2 * GRID_MOST for v in (c, r)):
                return None
            out[clean_name(name, 40)] = (c, r)
        return out

    @staticmethod
    def fish_gap(gap):
        """The gaps between tanks (across, down), from the web page or another Pietato: or (0, 0) when they aren't."""
        if isinstance(gap, (list, tuple)) and len(gap) == 2:
            vals = [num(v, 0, GAP_MOST) for v in gap]
            if None not in vals:
                return tuple(vals)
        return (0.0, 0.0)

    def on_fish_page(self):
        return self.on_sim_page() and LIBRARY[self.tab].get("sim") == "fish"

    def fish_watched(self, now):
        """Someone's watching the fish: this one's Fish Tank on its screen, a web page's, or another's says so."""
        return (self.on_fish_page() or now - self.fish_web_at < FISH_WATCHED
                or any(o.get("w") for o in self.aquarium.others.values()))

    # -- your fish, swum by you ---------------------------------------------------------------------------------------
    def fish_hold(self, name, down):
        """A way on the d-pad pressed on its page (down), or let go of (wherever that's noticed): your fish swims that
        way for as long as it's held."""
        if name in FISH_WAYS:
            (self.fish_held.add if down else self.fish_held.discard)(name)

    def fish_stick(self):
        """A controller's left stick, where it has one besides its d-pad: how far it's pushed, (across, down) each -1
        to 1, a little way counting as none (FISH_STICK). Of several controllers, the one pushed furthest. (0, 0): none
        pushed, or no such stick here (a GPi Case's d-pad is its only one: fish_held has that)."""
        best, far = (0.0, 0.0), FISH_STICK[0]
        pads = getattr(self, "pads", None)
        for pad in list(pads.by_path.values()) if pads else ():
            try:
                if not pad.dpad_apart():
                    continue
                at = dict(pad.sticks_now())
            except (AttributeError, OSError, TypeError, ValueError):   # (another of yours controlling this one: its
                continue                                               # buttons come, not its sticks; or one just gone)
            x, y = at.get("lx", 0) / 127, at.get("ly", 0) / 127
            n = math.hypot(x, y)
            if n > far:
                far = n
                push = min(1.0, (n - FISH_STICK[0]) / (FISH_STICK[1] - FISH_STICK[0]))
                best = (x / n * push, y / n * push)
        return best

    def fish_steer(self):
        """The way you're swimming your fish just now, (across, down) each -1 to 1: a stick as far as it's pushed, or
        the d-pad's ways held (two at once: between them, no faster). (0, 0): you aren't. Only on its page, with its
        options shut and the screen awake: anywhere else what was held is forgotten, so it never swims on unseen."""
        if not (self.on_fish_page() and getattr(self, "sim_opts", None) is None) or getattr(self, "resting", False):
            self.fish_held.clear()
            return 0.0, 0.0
        x, y = self.fish_stick()
        if x or y:
            return x, y
        x = sum(FISH_WAYS[n][0] for n in self.fish_held)
        y = sum(FISH_WAYS[n][1] for n in self.fish_held)
        n = math.hypot(x, y)
        return (x / n, y / n) if n else (0.0, 0.0)

    # -- the main loop -----------------------------------------------------------------------------------------------
    def fish_tick(self, now):
        """(Media mode's main loop.) What's been heard, put in; this one's fish moved on; your others told."""
        if now < self.fish_next:
            return
        dt = min(0.5, now - self.fish_last) if self.fish_last else FISH_TICK[1]
        self.fish_last = now
        self.fish_next = now + FISH_TICK[0 if self.on_fish_page() else 1]
        aq = self.aquarium
        sharing = self.setting("share") != "Off"
        while self.fish_heard_q:
            self.fish_take(*self.fish_heard_q.popleft())
        for oid, o in list(aq.others.items()):
            o["age"] = now - o["at"]
            if not sharing or o["age"] > FISH_GONE:
                del aq.others[oid]
        self.fish_prefs()
        try:
            aq.steering(*self.fish_steer())            # (the d-pad or a stick on its page: your fish swims that way)
            aq.tick(dt)
        except Exception as ex:                        # (never the main loop's end)
            print(f"fish tank: {ex!r}", flush=True)
            aq.fish = None
        if aq.ate_new:                                 # (another's food, eaten: it's told at once, so it's gone there)
            aq.ate_new = False
            self.fish_said = 0.0
        watched = self.fish_watched(now)
        if now - self.fish_web_at < FISH_WATCHED:      # (the web page's: the grid as it is now)
            aq.follow(now)
            self.fish_snap = aq.snapshot(time.time())
        if sharing and now - self.fish_said >= FISH_SAYS[0 if watched else 1]:
            self.fish_said = now
            self.fish_tell(watched)

    def fish_tell(self, watched):
        """Where this one's fish is (and its food, decorations, the grid as arranged), straight to each of yours."""
        aq = self.aquarium
        msg = dict(aq.wire(), fishtank=1, id=self.share_id, name=aq.me, accent=aq.accent,
                   w=bool(self.on_fish_page() or time.monotonic() - self.fish_web_at < FISH_WATCHED))
        data = json.dumps(msg, separators=(",", ":")).encode()
        if len(data) > 4000:                           # (the listener's size, at most: the food left out)
            msg["food"] = []
            data = json.dumps(msg, separators=(",", ":")).encode()
        ips = sorted({urllib.parse.urlsplit(u).hostname for u, _ in self.pie.peer_list()} - {None})
        if not ips:
            return
        try:
            if self.fish_sock is None:
                self.fish_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            for ip in ips:
                try:
                    self.fish_sock.sendto(data, (ip, CAM_BEACON))
                except OSError:
                    pass
        except OSError:
            self.fish_sock = None

    def fish_heard(self, ip, msg):
        """(The beacons' listener.) Another Pietato's fish, food and tank: for the main loop, if it's one of yours."""
        if self.setting("share") == "Off" or not isinstance(msg.get("id"), str) or msg["id"] == self.share_id:
            return
        if not any(urllib.parse.urlsplit(u).hostname == ip for u, _ in self.pie.peer_list()):
            return
        self.fish_heard_q.append((msg, time.monotonic()))
        self.wake()

    def fish_take(self, msg, at):
        """What another said, checked, and kept: its fish, its food, what its fish ate, its tank's look, the grid."""
        aq = self.aquarium
        oid, name = clean_name(msg.get("id"), 24), clean_name(msg.get("name"), 40)
        if not oid or not name or name == aq.me or any(o["name"] == name for k, o in aq.others.items() if k != oid):
            return                                     # (two of the same name: one in the grid, the first)
        got = {"name": name, "at": at, "age": 0.0, "w": msg.get("w") is True, "decor": clean_decor(msg.get("decor")),
               "accent": msg.get("accent") if isinstance(msg.get("accent"), str) and msg["accent"] in dict(ACCENTS)
               else "", "fish": None, "food": [], "ate": []}
        f = msg.get("fish")
        if isinstance(f, dict) and isinstance(f.get("tank"), str):
            vals = [num(f.get("u"), -0.5, 1.5), num(f.get("v"), -0.5, 1.5), num(f.get("vx"), -2, 2),
                    num(f.get("vy"), -2, 2)]
            if None not in vals and f.get("face") in (1, -1):
                got["fish"] = {"tank": clean_name(f["tank"], 40), "u": vals[0], "v": vals[1], "vx": vals[2],
                               "vy": vals[3], "face": f["face"],
                               "kind": f.get("kind") if f.get("kind") in FISH_KINDS else FISH_KINDS[0]}
                ts = num(f.get("ts"), 0, 1e11)
                if ts is not None:                     # (when it said it: its clock against this one's, the quickest
                    said = self.fish_clocks.setdefault(oid, collections.deque(maxlen=FISH_CLOCKS))   # word the
                    heard = time.time() - (time.monotonic() - at)                                     # nearest)
                    said.append(heard - ts)
                    got["sent"] = at - ((heard - ts) - min(said))
        for fl in (msg.get("food") or [])[:FOOD_MOST] if isinstance(msg.get("food"), list) else []:
            if isinstance(fl, list) and len(fl) == 4 and isinstance(fl[0], int) and isinstance(fl[1], str):
                u, v = num(fl[2], -0.5, 1.5), num(fl[3], -0.5, 1.5)
                if u is not None and v is not None:
                    got["food"].append((fl[0], clean_name(fl[1], 40), u, v))
        for a in (msg.get("ate") or [])[:40] if isinstance(msg.get("ate"), list) else []:
            if isinstance(a, list) and len(a) == 2 and isinstance(a[0], str) and isinstance(a[1], int):
                got["ate"].append((clean_name(a[0], 40), a[1]))
        grid = msg.get("grid")
        if isinstance(grid, dict):
            cells, t = self.fish_cells(grid.get("cells")), num(grid.get("t"), 0, time.time() + 300)
            gap = self.fish_gap(grid.get("gap"))
            if cells is not None and t is not None and aq.arrange(cells, t, gap):
                self.set_setting("fish_grid", {"t": t, "cells": {n: list(v) for n, v in cells.items()},
                                               "gap": list(gap)})
        aq.others[oid] = got

    # -- the web page (the control server's thread: it only reads what the main loop made) -----------------------------
    def web_fish(self):
        """GET /api/pi/fish: the whole grid now (each tank, every fish and flake), for the web page's Fish Tank."""
        self.fish_web_at = time.monotonic()
        snap = self.fish_snap
        if snap is None:                              # (the first ask: made here, once, the main loop's after this)
            for _ in range(3):
                try:
                    snap = self.aquarium.snapshot(time.time())
                    break
                except Exception:                      # (changed under it by the main loop: again)
                    time.sleep(0.02)
        out = dict(snap or {"t": time.time(), "tanks": [], "fish": [], "food": [], "cols": 1, "rows": 1})
        colours = {n: hex_colour(c) for n, c in ACCENTS}
        out["tanks"] = [dict(t, colour=colours.get(t.get("accent"), "#e4e8ee")) for t in out.get("tanks", [])]
        named = {t["name"]: t["colour"] for t in out["tanks"]}
        out["fish"] = [dict(f, colour=named.get(f["name"], "#e4e8ee")) for f in out.get("fish", [])]
        out["now"] = time.time()
        out["sharing"] = self.setting("share") != "Off"
        return out

    def web_fish_pic(self, kind, tail, size):
        """GET /api/pi/fishpic: a fish's picture (a PNG, facing right), for the web page to draw."""
        if kind not in FISH_KINDS:
            return None
        try:
            tail, size = int(tail), int(size)
        except (TypeError, ValueError):
            return None
        tail = tail_frame(max(0, tail))
        size = max(FISH_PIC_SIZES[0], min(FISH_PIC_SIZES[1], size))
        key = (kind, tail, size)
        png = self.fish_pics.get(key)
        if png is None:
            from ..fishlook import fish_picture
            buf = io.BytesIO()
            fish_picture(kind, size, tail_wag(tail)).save(buf, "PNG")
            png = buf.getvalue()
            if len(self.fish_pics) >= FISH_PICS:
                self.fish_pics.clear()
            self.fish_pics[key] = png
        return png

    def web_fish_feed(self, cmd):
        """POST fishfeed: a pinch of food in a tank (the web page's tap on it)."""
        name = cmd.get("tank")
        if not isinstance(name, str) or not self.aquarium.feed(clean_name(name, 40)):
            return {"error": "That tank isn't there now"}
        self.fish_said = 0.0                           # (the others told at once)
        return {"ok": True}

    def web_fish_grid(self, cmd):
        """POST fishgrid: the grid as you arranged it on the web page: kept here, and told to your others."""
        cells = self.fish_cells(cmd.get("cells"))
        if cells is None:
            return {"error": "That isn't a grid"}
        gap = self.fish_gap(cmd["gap"]) if "gap" in cmd else self.aquarium.gap   # (the page's: as it is, if not said)
        t = time.time()
        if not self.aquarium.arrange(cells, max(t, self.aquarium.stored_t + 0.001), gap):
            return {"error": "That isn't a grid"}
        self.set_setting("fish_grid", {"t": self.aquarium.stored_t, "cells": {n: list(v) for n, v in cells.items()},
                                       "gap": list(self.aquarium.gap)})
        self.aquarium.regrid()
        self.fish_said = 0.0
        self.fish_snap = None
        return {"ok": True}
