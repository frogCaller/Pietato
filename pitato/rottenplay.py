"""One Pietato's part in a game of Rotten (the Games tab: rotten.py has the game itself, rottenpage.py its page): where
its potato's walking, what its buttons do there, the jobs it does (each a little game of its own), what it says and how
it votes in a meeting (Part).

What's going on it's told ten times a second (World.view), by the game here or by the Pietato that started it. Where its
own potato walks it says itself, so that's as quick as its buttons whatever the WiFi's doing; the others are drawn a
moment behind (BEHIND), so they move smoothly."""
import collections
import math
import random

from .rotten import (BELL, BREATH_LEAST, FIX, HIDES, HIGH, JOBS, NAMES, REACH, SAYS_MOST, SIGHT,
                     SKIP, TABLE, WIDE, words)
from .rottenlook import CARD, DEEP, EDGE, GLOW, INK, RED, SICK, SOFT

WAYS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
SAY_EVERY, SAY_ANYWAY = 0.1, 1.0   # seconds between telling where it is: while it walks, and anyway
BEHIND = (0.12, 0.45)            # seconds behind what's told that the others are drawn: at least, and (as unevenly as
                                 # that gets here, over WiFi) at most
WAS = 25.0                       # seconds of where it's been, kept (to say in a meeting)


# ---- the jobs: a little game each ------------------------------------------------------------------------------------
class Job:
    """What they share."""
    how = ""

    def __init__(self, rng):
        self.rng, self.done = rng, False

    def press(self, name):
        pass

    def release(self, name):
        pass

    def tick(self, dt):
        pass

    def draw(self, page, d, box):
        pass

    def taps(self, box):
        """Where on it a tap's another button than A (on the web page's copy of the screen): [(box, button)]."""
        return []


class Arrows(Job):
    """Six arrows, pressed in turn: a wrong one, and it's back one."""
    how = "Press the arrows in turn"
    N = 6

    def __init__(self, rng):
        super().__init__(rng)
        self.ways = [rng.choice(list(WAYS)) for _ in range(self.N)]
        self.at, self.shake = 0, 0.0

    def press(self, name):
        if name not in WAYS or self.done:
            return
        if name == self.ways[self.at]:
            self.at += 1
            self.done = self.at >= self.N
        else:
            self.at, self.shake = max(0, self.at - 1), 0.25

    def tick(self, dt):
        self.shake = max(0.0, self.shake - dt)

    def taps(self, box):
        """(An arrow tapped is its way pressed: the next one, or not.)"""
        x0, y0, x1, y1 = box
        step = (x1 - x0) / self.N
        return [((x0 + step * k, y0, x0 + step * (k + 1), y1), way) for k, way in enumerate(self.ways)]

    def draw(self, page, d, box):
        x0, y0, x1, y1 = box
        step, cy = (x1 - x0) / self.N, (y0 + y1) / 2
        for k, way in enumerate(self.ways):
            cx = x0 + step * (k + 0.5)
            on, gone = k == self.at, k < self.at
            r = 21 if on else 18
            d.rounded_rectangle((cx - r, cy - r, cx + r, cy + r), radius=9, fill=GLOW if on else CARD,
                                outline=RED if on and self.shake else EDGE, width=2)
            page.arrow(d, cx, cy, way, 9, DEEP if on else SOFT if gone else INK)
            if gone:
                page.tick_mark(d, cx + 13, cy + 13)


class Fill(Job):
    """A held down fills it; let go of in the band, it's done. Too much or too little, and it runs out again."""
    how = "Hold A, and let go in the band"

    def __init__(self, rng):
        super().__init__(rng)
        self.low = rng.uniform(0.62, 0.8)
        self.high = self.low + 0.15
        self.level, self.on = 0.0, False

    def press(self, name):
        if name == "a" and not self.done:
            self.on = True

    def release(self, name):
        if name == "a" and self.on:
            self.on = False
            self.done = self.low <= self.level <= self.high

    def tick(self, dt):
        if self.done:
            return
        self.level = min(1.0, self.level + 0.42 * dt) if self.on else max(0.0, self.level - 0.6 * dt)
        if self.level >= 1.0:
            self.on = False

    def draw(self, page, d, box):
        x0, y0, x1, y1 = box
        cy = (y0 + y1) / 2
        page.gauge(d, (x0 + 20, cy - 13, x1 - 20, cy + 13), self.level, (96, 158, 206), self.low, self.high)


class Pump(Job):
    """A pressed over and over: it slips back if you stop."""
    how = "Press A, quickly"

    def __init__(self, rng):
        super().__init__(rng)
        self.level, self.beat = 0.0, 0

    def press(self, name):
        if name == "a" and not self.done:
            self.level, self.beat = min(1.0, self.level + 0.09), self.beat + 1
            self.done = self.level >= 1.0

    def tick(self, dt):
        if not self.done:
            self.level = max(0.0, self.level - 0.14 * dt)

    def draw(self, page, d, box):
        x0, y0, x1, y1 = box
        cy = (y0 + y1) / 2
        page.gauge(d, (x0 + 20, cy - 13, x1 - 74, cy + 13), self.level, GLOW)
        r = 17 if self.beat % 2 else 20
        page.pad(d, x1 - 40, cy, "A", r)


class Stop(Job):
    """A needle going to and fro: A, in the band, three times."""
    how = "Press A in the band, three times"

    def __init__(self, rng):
        super().__init__(rng)
        self.hits, self.t, self.miss = 0, rng.uniform(0, 1), 0.0
        self.band()

    def band(self):
        self.low = self.rng.uniform(0.12, 0.7)
        self.high = self.low + 0.19 - 0.025 * self.hits

    def at(self):
        f = self.t % 2.0
        return f if f <= 1.0 else 2.0 - f

    def press(self, name):
        if name != "a" or self.done:
            return
        if self.low - 0.015 <= self.at() <= self.high + 0.015:
            self.hits += 1
            self.done = self.hits >= 3
            if not self.done:
                self.band()
        else:
            self.hits, self.miss = max(0, self.hits - 1), 0.3

    def tick(self, dt):
        self.t += dt * (0.8 + 0.12 * self.hits)
        self.miss = max(0.0, self.miss - dt)

    def draw(self, page, d, box):
        x0, y0, x1, y1 = box
        cy = (y0 + y1) / 2 + 6
        a, b = x0 + 20, x1 - 20
        page.gauge(d, (a, cy - 13, b, cy + 13), 0, GLOW, self.low, self.high)
        x = a + (b - a) * self.at()
        d.rounded_rectangle((x - 3, cy - 20, x + 3, cy + 20), radius=3, fill=RED if self.miss else INK)
        for k in range(3):
            cx = (x0 + x1) / 2 + (k - 1) * 20
            d.ellipse((cx - 5, y0 + 1, cx + 5, y0 + 11), fill=GLOW if k < self.hits else None, outline=GLOW, width=2)


class Sort(Job):
    """Six things, one at a time: the good ones left, the bad ones right."""
    how = "Good ones ◀   ▶ bad ones"
    N = 6

    def __init__(self, rng):
        super().__init__(rng)
        self.left = [rng.random() < 0.6 for _ in range(self.N)]
        self.miss = 0.0

    def press(self, name):
        if name not in ("left", "right") or self.done:
            return
        if (name == "left") == self.left[0]:
            self.left.pop(0)
            self.done = not self.left
        else:
            self.miss = 0.3
            if len(self.left) < 8:                     # (that one again, later)
                self.left.append(self.left.pop(0))
                self.left.append(self.rng.random() < 0.6)

    def tick(self, dt):
        self.miss = max(0.0, self.miss - dt)

    def taps(self, box):
        mid = (box[0] + box[2]) / 2
        return [((box[0], box[1], mid, box[3]), "left"), ((mid, box[1], box[2], box[3]), "right")]

    def draw(self, page, d, box):
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for k, good in enumerate(self.left[:4]):
            x, r = cx + (0 if not k else 14 + k * 30), 19 if not k else 10
            page.egg(d, x, cy, r, good, k == 0)
        page.arrow(d, x0 + 34, cy, "left", 11, SICK)
        page.arrow(d, x1 - 34, cy, "right", 11, RED)
        d.text((cx - 60, cy), str(len(self.left)), font=page.font(16, True), fill=RED if self.miss else SOFT,
               anchor="mm")


class Mend(Job):
    """At the fuse box: A held down till it's mended."""
    how = "Hold A"

    def __init__(self, rng):
        super().__init__(rng)
        self.level, self.on = 0.0, False

    def press(self, name):
        self.on = self.on or name == "a"

    def release(self, name):
        if name == "a":
            self.on = False

    def tick(self, dt):
        self.level = min(1.0, self.level + dt / FIX) if self.on else max(0.0, self.level - dt / FIX)
        self.done = self.done or self.level >= 1.0

    def draw(self, page, d, box):
        cy = (box[1] + box[3]) / 2
        page.gauge(d, (box[0] + 20, cy - 13, box[2] - 20, cy + 13), self.level, GLOW)


GAMES = {"arrows": Arrows, "fill": Fill, "pump": Pump, "stop": Stop, "sort": Sort}
JOB = {key: (room, at, says, game) for key, room, at, says, game in JOBS}


# ---- its part in it --------------------------------------------------------------------------------------------------
class Part:
    """One Pietato's potato."""

    def __init__(self, house, send, rng=None):
        """send: something said to the game ({"do": what, "arg": ...} or {"at": [where it is]})."""
        self.house, self.send, self.rng = house, send, rng or random.Random()
        self.cast = {}                                 # number -> (name, colour, whether it plays by itself)
        self.n = 0
        self.v, self.me = None, {}                     # what it was last told, and of itself
        self.x, self.y = BELL
        self.put, self.face, self.moving, self.stride = -1, 1, False, 0.0
        self.held, self.stick = [], (0.0, 0.0)
        self.past = collections.deque(maxlen=12)       # (when, by the game's clock; the others, as they were), lately
        self.lag = None                                # its own clock, less the game's: as what's told gets here
        self.late, self.behind = 0.0, None             # how much later than that some of it's been, lately; and its
                                                       # clock less the game's as the others are drawn, for that
        self.job, self.job_key = None, None            # the job it's at (one of GAMES'), and which
        self.map = False
        self.sel, self.menu, self.menu_at = 0, None, 0   # in a meeting: the one picked, and what to say of it
        self.been = collections.deque()                # (when, the room it was in)
        self.seen = {}                                 # another -> the room it was last seen in
        self.news = collections.deque(maxlen=60)       # what's happened, for its page (sounds, notices)
        self.since, self.light = 0, SIGHT
        self.said_at, self.said = 0.0, None
        self.told_at = 0.0

    # -- what it's told ------------------------------------------------------------------------------------------------
    def take(self, v, now):
        """The game, as it is."""
        old = self.v
        self.v, self.me = v, v["me"]
        self.n = self.me["n"]
        self.since = v["count"]
        late = now - v["t"]
        self.lag = late if self.lag is None or late < self.lag or late > self.lag + 2.0 else self.lag + 0.001
        self.late = max(self.late * 0.997, late - self.lag)
        if self.past and v["t"] < self.past[-1][0]:
            self.past.clear()                          # (another game)
        self.past.append((v["t"], {w[0]: w for w in v["who"]}))
        self.told_at = now
        if self.me["put"] != self.put:
            self.put = self.me["put"]
            self.x, self.y = self.me["x"], self.me["y"]
            self.moving = False
        if old is None or old["phase"] != v["phase"]:
            self.phase_new(v["phase"])
        if self.job is not None and (not self.can_work() or self.job_key in self.me["done"]):
            self.job = None
        for e in v["events"]:
            self.news.append(e)

    def phase_new(self, phase):
        self.job, self.map, self.menu = None, False, None
        self.held = []
        if phase == "talk":
            self.sel = 0

    def phase(self):
        return self.v["phase"] if self.v else ""

    def can_work(self):
        me = self.me
        return self.phase() == "night" and me["hide"] is None and not me["hole"]

    def name(self, n):
        return self.cast[n][0] if n in self.cast else "Somebody"

    def colour(self, n):
        return self.cast[n][1] if n in self.cast else "Grey"

    def places(self, now):
        """Where each of the others was, a moment ago: {number: (x, y, face, moving, a ghost)}."""
        out = {}
        if not self.past:
            return out
        at = now - (self.behind if self.behind is not None else self.lag + BEHIND[0])
        k = len(self.past) - 1
        while k > 0 and self.past[k - 1][0] > at:
            k -= 1
        t0, was = self.past[max(0, k - 1)]
        t1, then = self.past[k]
        f = 1.0 if t1 <= t0 else max(0.0, min(1.0, (at - t0) / (t1 - t0)))
        for n, w in then.items():
            x, y, old = w[1], w[2], was.get(n)
            if old is not None and abs(old[1] - x) + abs(old[2] - y) < 2.5:   # (further: it was put there)
                x, y = old[1] + (x - old[1]) * f, old[2] + (y - old[2]) * f
            out[n] = (x, y, w[3], bool(w[4] & 1), bool(w[4] & 2))
        return out

    # -- as time goes by -----------------------------------------------------------------------------------------------
    def tick(self, dt, now):
        if self.v is None:
            return
        me = self.me
        for k in ("hungry", "wait", "bell"):           # (counted down here meanwhile)
            me[k] = max(0.0, me[k] - dt)
        if me["busy"]:
            me["busy"] = max(0.0, me["busy"] - dt)
        self.light += (self.v["sight"] - self.light) * min(1.0, dt * 4)
        want = self.lag + min(BEHIND[1], BEHIND[0] + self.late * 1.1)
        if self.behind is None or abs(want - self.behind) > 1.0:
            self.behind = want
        self.behind += max(-0.1 * dt, min(0.3 * dt, want - self.behind))   # (a little at a time: nobody jumps)
        if self.job is not None:
            self.job.tick(dt)
            self.job_over()
        if self.phase() != "night":
            self.moving = False
            return
        if me["hide"] is not None:
            me["breath"] = max(0.0, me["breath"] - dt)
        self.walk(dt)
        room = self.house.room_at(self.x, self.y)
        if not self.been or self.been[-1][1] != room or now - self.been[-1][0] > 1.0:
            self.been.append((now, room))
            while self.been and now - self.been[0][0] > WAS:
                self.been.popleft()
        for n, (x, y, _, _, ghost) in self.places(now).items():
            if not ghost and self.house.sees(self.x, self.y, x, y, self.light):
                self.seen[n] = self.house.room_at(x, y)
        where = [round(self.x, 2), round(self.y, 2), self.face, 1 if self.moving else 0, self.put]
        if (where != self.said and now - self.said_at >= SAY_EVERY) or now - self.said_at >= SAY_ANYWAY:
            self.said, self.said_at = where, now
            self.send({"at": where})

    def way(self):
        """Where it's being steered: the d-pad's way, or a stick's."""
        if abs(self.stick[0]) + abs(self.stick[1]) > 0.05:
            return self.stick
        x = sum(WAYS[k][0] for k in self.held)
        y = sum(WAYS[k][1] for k in self.held)
        d = math.hypot(x, y)
        return (x / d, y / d) if d else (0.0, 0.0)

    def walk(self, dt):
        me = self.me
        still = self.job is not None or me["hide"] is not None or bool(me["hole"]) or self.map
        x, y = (0.0, 0.0) if still else self.way()
        self.moving = bool(x or y)
        if not self.moving:
            self.stride = 0.0
            return
        if abs(x) > 0.1:
            self.face = 1 if x > 0 else -1
        step = me["speed"] * dt * (1.0 if me["alive"] else 1.35)
        self.stride += step
        if me["alive"]:
            while step > 0:                            # (a little at a time: never through a wall)
                k = min(step, 0.2)
                self.x, self.y = self.house.walk(self.x, self.y, x * k, y * k)
                step -= k
        else:                                          # (a ghost goes through them)
            self.x = max(1.0, min(WIDE - 1.0, self.x + x * step))
            self.y = max(1.0, min(HIGH - 1.0, self.y + y * step))
        me["busy"] = 0

    # -- its buttons ---------------------------------------------------------------------------------------------------
    def near(self, at, reach=REACH):
        return (self.x - at[0]) ** 2 + (self.y - at[1]) ** 2 <= reach * reach

    def at_table(self):
        return (max(TABLE[0] - self.x, self.x - TABLE[2] - 1, 0) ** 2
                + max(TABLE[1] - self.y, self.y - TABLE[3] - 1, 0) ** 2) <= REACH * REACH

    def victim(self, now):
        """A rotten one's: the nearest good one it could mash."""
        bad = set(self.v["bad"]) | {self.n}
        best = None
        for n, (x, y, _, _, ghost) in self.places(now).items():
            d = (x - self.x) ** 2 + (y - self.y) ** 2
            if not ghost and n not in bad and d <= REACH * REACH and (best is None or d < best[0]) \
                    and self.house.sees(self.x, self.y, x, y, REACH + 0.1):
                best = (d, n)
        return best[1] if best else None

    def does(self, now):
        """What its buttons do where it is: {button: (words, what, more, seconds till it can)}."""
        if self.v is None or self.phase() != "night":
            return {}
        me, out, meets = self.me, {}, not self.plain()
        if me["hide"] is not None:
            return {"a": ("Come out", "out", None, 0)}
        if me["hole"]:
            return {"a": ("Climb out", "up", None, 0), "left": ("Along the tunnel", "along", -1, 0)}
        alive, bad = me["alive"], me["rotten"]
        a = None
        if alive and meets:
            m = min((m for m in self.v["mash"] if self.near((m[1], m[2]), REACH + 0.4)), default=None,
                    key=lambda m: (m[1] - self.x) ** 2 + (m[2] - self.y) ** 2)
            if m is not None:
                a = ("Ring the bell: someone's been mashed", "found", None, 0)
        if a is None and alive and self.v["dark"] and not bad and self.near(self.house.fuses):
            a = ("Mend the lights", "mend", None, 0)
        if a is None and alive and bad:
            for net in self.house.holes:
                if any(self.near(at, 1.0) for at in net):
                    a = ("Go down the tunnel", "down", None, 0)
        if a is None and (alive or not bad):
            for key in me["jobs"]:
                if key not in me["done"] and self.near(self.house.jobs[key]):
                    a = (("Look busy: " + JOB[key][2].lower()) if bad else JOB[key][2], "job", key, 0)
                    break
        if a is None and alive:
            k = min((k for k, at in enumerate(self.house.hides) if self.near(at)), default=None,
                    key=lambda k: (self.house.hides[k][0] - self.x) ** 2 + (self.house.hides[k][1] - self.y) ** 2)
            if k is not None and bad:
                a = (f"Look in the {HIDES[k][1]}", "search", k, me["hungry"])
            elif k is not None:
                a = (f"Hide in the {HIDES[k][1]}", "hide", k, 0 if me["breath"] >= BREATH_LEAST else 1)
        if a is None and alive and meets and not me["rung"] and self.at_table() and not self.v["dark"]:
            a = ("Ring the bell", "bell", None, me["bell"])
        if a is not None:
            out["a"] = a
        if alive and bad:
            n = self.victim(now)
            out["x"] = (f"Mash {self.name(n)}" if n else "Mash", "mash", n, me["hungry"])
            out["y"] = ("Cut the lights", "dark", None, me["wait"] if not self.v["dark"] else 99)
        return out

    def plain(self):
        """Hide and seek: no meetings, and it's plain who's rotten."""
        return bool(self.v and self.v.get("plain"))

    def press(self, name, now):
        """A button down. True: it was for this."""
        if self.v is None:
            return False
        phase = self.phase()
        if phase == "talk":
            return self.press_talk(name)
        if phase != "night":
            return False
        if self.job is not None:
            if name == "b":
                self.job = None
            else:
                self.job.press(name)
                self.job_over()
            return True
        if name == "select" or self.map:
            self.map = not self.map if name in ("select", "a", "b") else self.map
            return True
        if name in WAYS:
            if self.me["hole"]:
                if name in ("left", "right"):
                    self.send({"do": "along", "arg": -1 if name == "left" else 1})
                return True
            if name not in self.held:
                self.held.append(name)
            return True
        does = self.does(now).get(name)
        if does is None:
            return name in ("a", "x", "y")
        label, what, arg, wait = does
        if wait > 0 or (what == "mash" and arg is None):
            return True
        if what in ("job", "mend"):
            self.job = Mend(self.rng) if what == "mend" else GAMES[JOB[arg][3]](self.rng)
            self.job_key = arg or "mend"
            self.held = []
            if what == "mend":
                self.job.press("a")
        else:
            self.send({"do": what, "arg": arg})
        return True

    def release(self, name):
        if name in self.held:
            self.held.remove(name)
        if self.job is not None:
            self.job.release(name)
            self.job_over()

    def job_over(self):
        """The job it's at is done: the game's told."""
        if self.job is not None and self.job.done:
            self.send({"do": "fix"} if self.job_key == "mend" else {"do": "job", "arg": self.job_key})
            if self.job_key != "mend":
                self.me["done"] = sorted(set(self.me["done"]) | {self.job_key})
                self.news.append([0, "mine", {"key": self.job_key}])
            self.job = None

    # -- a meeting -----------------------------------------------------------------------------------------------------
    def there(self):
        """The ones that are still in it, this one last."""
        lost = set(self.v["lost"])
        return [n for n in self.cast if n not in lost and n != self.n] + ([self.n] if self.me["alive"] else [])

    def was(self):
        """The rooms it's been in, the one it was in most first."""
        count = collections.Counter(room for _, room in self.been)
        return [room for room, _ in count.most_common()] or ["dining"]

    def items(self):
        """What can be said of the one that's picked: [(words, what's sent)]."""
        n = self.there()[self.sel]
        who, room = self.name(n), self.seen.get(n) or self.v["meeting"]["room"] or "dining"
        out = [(f"Vote for {who}", {"do": "vote", "arg": n})] if not self.voted() else []
        if self.said_enough():
            return out
        for kind, about, at in (("it", n, ""), ("mash", n, ""), ("saw", n, room), ("with", n, ""), ("fine", n, "")):
            out.append((words(kind, who, at), {"do": "say", "arg": [kind, about, at]}))
        return out

    def rooms(self):
        """Where it could say it was: where it's been, then the rest."""
        been = self.was()
        return [(words("was", room=r), {"do": "say", "arg": ["was", 0, r]}) for r in been + [r for r in NAMES
                if r not in been]]

    def voted(self):
        return self.v["meeting"]["mine"] is not None

    def said_enough(self):
        return sum(1 for s in self.v["meeting"]["says"] if s[0] == self.n) >= SAYS_MOST

    def press_talk(self, name):
        if not self.me["alive"]:
            return name in ("a", "x", "y") or name in WAYS
        there = self.there()
        self.sel = min(self.sel, max(0, len(there) - 1))
        if self.menu is not None:
            if name in ("up", "down"):
                self.menu_at = (self.menu_at + (1 if name == "down" else -1)) % len(self.menu)
            elif name == "a":
                self.send(self.menu[self.menu_at][1])
                self.menu = None
            elif name in ("b", "y"):
                self.menu = None
            return True
        if name in WAYS and there:
            cols = 2
            step = {"left": -1, "right": 1, "up": -cols, "down": cols}[name]
            if 0 <= self.sel + step < len(there):
                self.sel += step
        elif name == "a" and there and (self.voted() or there[self.sel] == self.n) and self.said_enough():
            return True                                # (it's voted, and said all it can)
        elif name == "y" and self.said_enough():
            return True
        elif name == "a" and there:
            if there[self.sel] == self.n:
                self.menu, self.menu_at = [(words("not"), {"do": "say", "arg": ["not", 0, ""]}),
                                           (words("dunno"), {"do": "say", "arg": ["dunno", 0, ""]})] + self.rooms(), 0
            else:
                self.menu, self.menu_at = self.items(), 0
        elif name == "y":
            self.menu, self.menu_at = self.rooms(), 0
        elif name == "x" and not self.voted():
            self.send({"do": "vote", "arg": SKIP})
        else:
            return name in ("x", "b")
        return True
