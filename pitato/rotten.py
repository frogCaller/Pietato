"""Rotten (the Games tab): a game for your Pietatos together. Everyone's a potato in an old farmhouse at night, and
one or two of them, nobody knows who, are rotten. The good ones have jobs to do all over the house, and can hide: they
win when the sun comes up, and every job brings that closer. The rotten ones mash them while nobody's looking; they
can go down mole tunnels from one room to another, and cut the lights. When one that's been mashed is found (or
somebody rings the bell on the dining table), everyone meets there, says what they saw, and votes on who goes on the
compost heap.

This is the game itself, as the Pietato that starts it plays it for all of them: the farmhouse (HOUSE), what each of
them can do and when (World), and how the ones that play by themselves think (Mind). Each of the others' own part of
it, its picture and its buttons, is rottenplay.py's and rottenlook.py's; what goes between them, rottenlink.py's.

Nothing here but Python's own: no pictures, no sound, no clock (World.tick is told how long it's been)."""
import collections
import math
import random

# ---- the farmhouse ---------------------------------------------------------------------------------------------------
WIDE, HIGH = 60, 42              # tiles across and down
ROOMS = (                        # a room: its key, its name, its floor's first and last tiles, and what that's made of
    ("barn", "Barn", (2, 3, 14, 12), "straw"), ("yard", "Yard", (19, 3, 37, 11), "grass"),
    ("glass", "Greenhouse", (42, 3, 56, 12), "soil"), ("coop", "Coop", (2, 18, 11, 26), "straw"),
    ("dining", "Dining room", (20, 16, 37, 25), "plank"), ("kitchen", "Kitchen", (43, 17, 56, 25), "tile"),
    ("shop", "Workshop", (2, 32, 13, 38), "stone"), ("laundry", "Laundry", (18, 31, 27, 38), "tile"),
    ("parlour", "Parlour", (31, 31, 41, 38), "plank"), ("pantry", "Pantry", (46, 31, 56, 38), "stone"))
WAYS = (                         # the ways between them
    (15, 7, 18, 8), (38, 6, 41, 7), (27, 12, 29, 15), (6, 13, 7, 17), (12, 21, 19, 22), (6, 27, 7, 31), (49, 13, 50,
            16),
    (38, 20, 42, 21), (28, 26, 29, 27), (8, 28, 51, 29), (22, 30, 23, 30), (35, 30, 36, 30), (14, 35, 17, 36),
    (28, 35, 30, 36), (42, 35, 45, 36), (50, 26, 51, 30))
NAMES = {key: name for key, name, _, _ in ROOMS}
TABLE = (25, 19, 32, 21)         # the long table in the dining room, the bell in the middle of it
BELL = (29.0, 20.5)
FUSES = (9, 32)                  # the fuse box, on the workshop's wall
JOBS = (                         # a job: its key, its room, the tile it's at, what it is, and how it's done
    ("hay", "barn", (3, 3), "Stack the hay", "arrows"), ("cart", "barn", (12, 11), "Oil the cart", "fill"),
    ("well", "yard", (28, 5), "Draw some water", "pump"), ("crow", "yard", (35, 8), "Mend the scarecrow", "arrows"),
    ("seeds", "glass", (47, 7), "Water the seedlings", "fill"), ("window", "glass", (55, 3), "Shut the window", "stop"),
    ("eggs", "coop", (3, 18), "Collect the eggs", "sort"), ("trough", "coop", (9, 25), "Fill the trough", "fill"),
    ("silver", "dining", (22, 16), "Polish the silver", "pump"), ("stove", "kitchen", (46, 17), "Stoke the stove",
                                                                  "stop"),
    ("plates", "kitchen", (55, 21), "Wash the plates", "pump"), ("jars", "pantry", (48, 31), "Sort the jars", "sort"),
    ("flour", "pantry", (55, 36), "Weigh the flour", "fill"), ("clock", "parlour", (33, 31), "Wind the clock",
                                                               "arrows"),
    ("radio", "parlour", (40, 37), "Tune the radio", "stop"), ("tools", "shop", (3, 37), "Sharpen the tools", "pump"),
    ("wash", "laundry", (20, 31), "Fold the washing", "sort"))
HIDES = (                        # somewhere to hide: the tile it's at, and what it is
    ((8, 3), "haystack"), ((14, 4), "barrel"), ((2, 11), "crate"), ((20, 10), "bush"), ((37, 4), "bush"),
    ((23, 4), "barrel"), ((42, 11), "pot"), ((51, 3), "pot"), ((11, 19), "crate"), ((2, 25), "haystack"),
    ((36, 16), "cupboard"), ((20, 24), "cupboard"), ((56, 17), "cupboard"), ((43, 24), "barrel"), ((52, 38), "barrel"),
    ((56, 32), "crate"), ((41, 32), "cupboard"), ((32, 38), "chest"), ((27, 37), "basket"), ((18, 37), "basket"),
    ((13, 33), "crate"), ((6, 32), "cupboard"))
HOLES = (((5, 9), (9, 23), (6, 36)), ((33, 5), (45, 10), (53, 23)), ((25, 33), (38, 33), (49, 36)))   # the tunnels
THINGS = (                       # what else is in the way (drawn; walked round): its first and last tiles, and what
    (TABLE, "table"), ((27, 5, 28, 6), "well"), ((9, 8, 11, 9), "wagon"), ((35, 8, 35, 8), "scarecrow"),
    ((45, 6, 49, 7), "bed"), ((45, 10, 45, 10), None), ((52, 7, 54, 8), "bed"), ((44, 17, 50, 17), "counter"),
    ((48, 21, 51, 22), "island"), ((55, 20, 56, 22), "sink"), ((34, 34, 37, 35), "sofa"), ((22, 34, 23, 35), "tub"),
    ((2, 36, 3, 38), "bench"), ((46, 34, 47, 34), "sacks"), ((52, 34, 54, 34), "shelf"), ((47, 31, 50, 31), "shelf"),
    ((21, 16, 24, 16), "sideboard"), ((32, 31, 33, 31), "clock"), ((39, 37, 40, 37), "radio"), ((3, 3, 5, 3), "hay"),
    ((12, 11, 13, 11), "wheel"), ((55, 3, 55, 3), "window"), ((3, 18, 6, 18), "nests"), ((8, 25, 10, 25), "trough"),
    ((54, 36, 55, 36), "scales"), ((19, 31, 21, 31), "line"), (FUSES + FUSES, "fuses"))


class House:
    """The farmhouse as tiles: what each is (open: it can be walked on; clear: it can be seen over), which room it's in,
    and the ways through it (steps: how far each tile is from one of them, walking)."""

    def __init__(self):
        self.open = [False] * (WIDE * HIGH)
        self.clear = [False] * (WIDE * HIGH)
        self.room = [""] * (WIDE * HIGH)
        self.floor = [""] * (WIDE * HIGH)
        for key, _, box, floor in ROOMS:
            self.fill(box, key, floor)
        for box in WAYS:
            outside = box[1] < 14 or box[0] < 12
            self.fill(box, "", "path" if outside else "plank")
        for box, _ in THINGS:
            for i in self.tiles(box):
                self.open[i] = False
        for (x, y), _ in HIDES:
            self.open[y * WIDE + x] = False
        for net in HOLES:
            for x, y in net:
                self.open[y * WIDE + x] = True
        self.kept = {}
        self.jobs = {key: self.beside(at) for key, _, at, _, _ in JOBS}      # where you stand for each
        self.hides = [self.beside(at) for at, _ in HIDES]
        self.holes = [[(x + 0.5, y + 0.5) for x, y in net] for net in HOLES]
        self.fuses = self.beside(FUSES)

    @staticmethod
    def tiles(box):
        x0, y0, x1, y1 = box
        return [y * WIDE + x for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]

    def fill(self, box, room, floor):
        for i in self.tiles(box):
            self.open[i] = self.clear[i] = True
            self.room[i], self.floor[i] = room, floor

    def beside(self, at):
        """The middle of the open tile next to one: below it, if there is one (that's how it's looked at)."""
        x, y = at
        for dx, dy in ((0, 1), (0, 2), (-1, 0), (1, 0), (0, -1), (-1, 1), (1, 1), (-1, -1), (1, -1)):
            if 0 <= x + dx < WIDE and 0 <= y + dy < HIGH and self.open[(y + dy) * WIDE + x + dx]:
                return x + dx + 0.5, y + dy + 0.5
        raise ValueError(f"nowhere to stand by {at}")

    def walkable(self, x, y):
        """There's room for a potato's feet there."""
        r = 0.3
        for px, py in ((x - r, y - r), (x + r, y - r), (x - r, y + r), (x + r, y + r)):
            if not (0 <= px < WIDE and 0 <= py < HIGH) or not self.open[int(py) * WIDE + int(px)]:
                return False
        return True

    def walk(self, x, y, dx, dy):
        """From there, that far: along what's in the way, where something is; round a corner that's only just
        clipped."""
        if dx and self.walkable(x + dx, y):
            x += dx
        elif dx and not dy:
            for side in (0.35, -0.35):
                if self.walkable(x + dx, y + side):
                    step = math.copysign(min(abs(dx), abs(side)), side)
                    y += step if self.walkable(x, y + step) else 0
                    break
        if dy and self.walkable(x, y + dy):
            y += dy
        elif dy and not dx:
            for side in (0.35, -0.35):
                if self.walkable(x + side, y + dy):
                    step = math.copysign(min(abs(dy), abs(side)), side)
                    x += step if self.walkable(x + step, y) else 0
                    break
        return x, y

    def sees(self, x0, y0, x1, y1, far):
        """One could be seen from the other: no further than far, and no wall between."""
        dx, dy = x1 - x0, y1 - y0
        d2 = dx * dx + dy * dy
        if d2 > far * far:
            return False
        n = int(math.sqrt(d2) * 2.5) + 1
        clear, sx, sy = self.clear, dx / n, dy / n
        for k in range(1, n):
            if not clear[int(y0 + sy * k) * WIDE + int(x0 + sx * k)]:
                return False
        return True

    def room_at(self, x, y):
        """The room somebody's in; or, on the way between two, the nearer."""
        i = int(y) * WIDE + int(x)
        if 0 <= i < len(self.room) and self.room[i]:
            return self.room[i]
        return min(ROOMS, key=lambda r: max(r[2][0] - x, x - r[2][2] - 1, 0) ** 2 + max(r[2][1] - y, y - r[2][3] - 1,
                0) ** 2)[0]

    def steps(self, x, y, most=None):
        """How many tiles each tile is from there, walking (-1: there's no way, or it's further than most): kept, for
        the places that don't move."""
        at = int(y) * WIDE + int(x)
        if most is None and at in self.kept:
            return self.kept[at]
        far = [-1] * (WIDE * HIGH)
        far[at] = 0
        todo, open_ = collections.deque((at,)), self.open
        while todo:
            i = todo.popleft()
            n = far[i] + 1
            if most is not None and n > most:
                break
            for j in (i - 1, i + 1, i - WIDE, i + WIDE):
                if open_[j] and far[j] < 0:
                    far[j] = n
                    todo.append(j)
        if most is None:
            self.kept[at] = far
        return far

    def next_step(self, far, x, y):
        """Where to walk to next, going down far: the middle of a tile next to this one (None: it's there, or there's no
        way)."""
        i = int(y) * WIDE + int(x)
        here = far[i]
        if here <= 0:
            return None
        best, to, open_ = here, None, self.open
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            j = i + dy * WIDE + dx
            if 0 <= far[j] < best and (not (dx and dy) or (open_[i + dx] and open_[i + dy * WIDE])):
                best, to = far[j], j
        return None if to is None else (to % WIDE + 0.5, to // WIDE + 0.5)


FARMHOUSE = []


def farmhouse():
    """The House: made the once."""
    if not FARMHOUSE:
        FARMHOUSE.append(House())
    return FARMHOUSE[0]


# ---- how it's played -------------------------------------------------------------------------------------------------
LEAST, MOST = 4, 12              # how many can play
TWO_FROM = 7                     # that many of them, and two are rotten (Auto)
SPEED = 4.4                      # tiles a second
ROTTEN_SPEED = {True: 4.5, False: 4.15}   # ...a rotten one: with meetings; and playing hide and seek, where it's plain
                                 # who they are, so they can be run from
SIGHT, DARK_SIGHT = 6.5, 2.4     # how far a good one sees; and with the lights out
ROTTEN_SIGHT = {True: 7.5, False: 6.0}   # ...and a rotten one, lights or no lights
REACH = 1.35                     # tiles something can be done from
LATE = 0.8                       # ...and how much further one can have got while its picture was on its way to another
HUNGRY = {"Easy": 36.0, "Normal": 30.0, "Hard": 25.0}   # seconds between one mashed and the next, for a rotten one
HUNGRY_TWO = 1.4                 # ...and with two of them about, each waits this much longer
HUNGRY_FIRST, HUNGRY_AFTER = 20.0, 15.0   # ...at first; and after a meeting, at least
PACE = {"Short": 0.75, "Normal": 1.0, "Long": 1.35}   # a shorter or longer night: how long all that takes, too
HUNTS = 12.0                     # seconds it takes to find another, about
NIGHT = {True: 1.85, False: 1.55}   # how long the night is, with meetings or without, against how long the rotten ones
                                 # need to win it: so it's as fair with four of you as with twelve
JOBS_COUNT = 0.55                # how much of the night all the jobs together are worth
JOB_SECS = 17.0                  # seconds one takes, about, with the way there: there are as many as last the night
JOBS_EACH = (4, 9)               # ...at least, and at most
BREATH = 20.0                    # seconds you can stay hidden
BREATH_BACK = 0.6                # ...and how much of that comes back in each second you're out
BREATH_LEAST = 5.0               # ...and what you need of it to hide again
SEARCH = 1.2                     # seconds it takes a rotten one to look in a hiding place
DARK_FOR, DARK_AGAIN = 40.0, 45.0   # seconds the lights stay out if nobody sees to them; and till they can be cut again
FIX = 2.5                        # seconds at the fuse box
BELL_FROM = 15.0                 # seconds into the night the bell on the table can be rung from
TALKS = {"Short": 45.0, "Normal": 60.0, "Long": 90.0}
ROLES, GATHER, COUNT = 5.0, 3.0, 6.0   # seconds: who you are, shown; a meeting's start; the votes, counted
SAYS_MOST = 6                    # things one can say in a meeting
COLOURS = ("Blue", "Green", "Gold", "Red", "Purple", "Teal", "Pink", "White", "Orange", "Lime", "Brown", "Grey")
SPUDS = ("Russet", "Charlotte", "Rooster", "Maris", "Desiree", "Fingerling", "Bintje", "Kennebec", "Estima", "Nadine",
         "Vivaldi", "Marfona")   # what the ones that play by themselves are called
SKIP = 0                         # a vote for nobody


class Player:
    """One of the potatoes."""

    def __init__(self, n, name, colour, bot=False):
        self.n, self.name, self.colour = n, name, colour   # n: from 1
        self.bot = bot
        self.rotten = False
        self.alive = True
        self.x, self.y = BELL
        self.face, self.moving = 1, False              # which way it's facing (1: right), and whether it's walking
        self.jobs, self.done = [], set()               # its jobs' keys, and the ones it's done
        self.hide = None                               # the hiding place it's in
        self.breath = BREATH
        self.hole = None                               # the tunnel's mouth it's at, inside: (which of them, which end)
        self.hungry = 0.0                              # seconds till it can mash another
        self.busy = None                               # what it's in the middle of: ("search", place, seconds left)
        self.rung = False                              # it's rung the bell on the table (once a game)
        self.put = 0                                   # times the game's put it somewhere itself (its own Pietato says
        self.said = 0.0                                # where it walks: from there on, then); and when it last did
        self.mind = None

    def place(self, x, y):
        """The game puts it there."""
        self.x, self.y, self.put = x, y, self.put + 1

    def here(self):
        """It can be seen (by one that's near enough)."""
        return self.alive and self.hide is None and self.hole is None


class World:
    """A game, from who's who to who's won."""

    def __init__(self, names, rules=None, rng=None, house=None):
        """names: [(name, colour, whether it plays by itself)]. rules: {"rotten": 0 (Auto), 1 or 2, "night", "talk",
        "meetings", "skill"}."""
        self.rng = rng or random.Random()
        self.house = house or farmhouse()
        r = dict({"rotten": 0, "night": "Normal", "talk": "Normal", "meetings": True, "skill": "Normal"},
                 **(rules or {}))
        self.rules = r
        self.players = [Player(k + 1, name, colour, bot) for k, (name, colour, bot) in enumerate(names)]
        self.by = {p.n: p for p in self.players}
        n = len(self.players)
        bad = r["rotten"] or (2 if n >= TWO_FROM else 1)
        bad = max(1, min(bad, (n - 1) // 2))           # (never as many as the good ones)
        for p in self.rng.sample(self.players, bad):
            p.rotten = True
        meets, pace = bool(r["meetings"]), PACE.get(r["night"], 1.0)
        self.hungry = HUNGRY.get(r["skill"], HUNGRY["Normal"]) * (HUNGRY_TWO if bad > 1 else 1.0) * pace
        self.night = NIGHT[meets] * (HUNGRY_FIRST + (n - 2 * bad) / bad * (self.hungry + HUNTS))
        self.bad_speed, self.bad_sight = ROTTEN_SPEED[meets], ROTTEN_SIGHT[meets]
        each = max(JOBS_EACH[0], min(JOBS_EACH[1], round(self.night * (1 - JOBS_COUNT) / JOB_SECS)))
        keys = [j[0] for j in JOBS]
        for p in self.players:
            p.jobs = self.rng.sample(keys, each)       # (a rotten one's: to look busy with)
            p.hungry = HUNGRY_FIRST
        self.total = sum(len(p.jobs) for p in self.players if not p.rotten)
        self.t = 0.0                                   # seconds since it began, in all
        self.up = 0.0                                  # ...and of the night
        self.phase, self.left = "roles", ROLES
        self.dark, self.dark_wait = 0.0, 20.0          # seconds the lights are still out; till they can be cut again
        self.fixing = {}                               # who's at the fuse box -> seconds left
        self.mashes = []                               # [number, x, y, whose, when, who did it]
        self.n = 0
        self.meeting = None
        self.won, self.why = "", ""
        self.events, self.count = collections.deque(maxlen=60), 0   # (number, what, for whom (None: all), more)
        self.table()
        for p in self.players:
            if p.bot:
                p.mind = Mind(self, p)

    # -- what's going on -----------------------------------------------------------------------------------------------
    def tell(self, what, to=None, **more):
        """Something's happened, for all of them to know of, or just those in to."""
        self.count += 1
        self.events.append((self.count, what, None if to is None else frozenset(to), more))

    def good(self):
        return [p for p in self.players if p.alive and not p.rotten]

    def bad(self):
        return [p for p in self.players if p.alive and p.rotten]

    def jobs_done(self):
        return sum(len(p.done) for p in self.players if not p.rotten)

    def sky(self):
        """How near the sunrise is: 0 to 1."""
        return min(1.0, self.up / self.night + JOBS_COUNT * self.jobs_done() / max(1, self.total))

    def sight(self, p):
        return self.bad_sight if p.rotten else DARK_SIGHT if self.dark > 0 else SIGHT

    def sees(self, p, x, y):
        return self.house.sees(p.x, p.y, x, y, self.sight(p))

    def watching(self, x, y, but=()):
        """The good ones (alive) that would see something happen there."""
        return [p for p in self.players if p.alive and p.n not in but and p.hole is None
                and self.house.sees(p.x, p.y, x, y, min(2.5, self.sight(p)) if p.hide is not None else self.sight(p))]

    def table(self):
        """Everyone round the dining table."""
        n = len(self.players)
        for k, p in enumerate(self.players):
            a = 2 * math.pi * (k + 0.5) / n
            p.place(*self.nearest(BELL[0] + math.cos(a) * 5.6, BELL[1] + math.sin(a) * 2.75))
            p.face, p.moving = (-1 if p.x > BELL[0] else 1), False
            p.hide = p.hole = p.busy = None

    def nearest(self, x, y):
        """Somewhere to stand, as near there as there is."""
        for ring in range(0, 12):
            for k in range(max(1, ring * 6)):
                a = 2 * math.pi * k / max(1, ring * 6)
                px, py = x + math.cos(a) * ring * 0.4, y + math.sin(a) * ring * 0.4
                if self.house.walkable(px, py):
                    return px, py
        return self.house.beside((int(BELL[0]), TABLE[3]))

    # -- as time goes by -----------------------------------------------------------------------------------------------
    def tick(self, dt):
        self.t += dt
        if self.phase == "over":
            return
        if self.phase == "night":
            self.up += dt
            was, self.dark = self.dark, max(0.0, self.dark - dt)
            if was > 0 >= self.dark:                   # (nobody saw to them: they come back by themselves)
                self.tell("light")
            if self.dark <= 0:
                self.dark_wait = max(0.0, self.dark_wait - dt)
                self.fixing = {}
            for p in self.players:
                if not p.alive:
                    continue
                p.hungry = max(0.0, p.hungry - dt)
                if p.hide is not None:
                    p.breath -= dt
                    if p.breath <= 0:
                        p.breath = 0.0
                        self.come_out(p, "breath")
                else:
                    p.breath = min(BREATH, p.breath + dt * BREATH_BACK)
                if p.busy is not None:
                    self.searching(p, dt)
            for p in self.players:
                if p.mind is not None and self.phase == "night":
                    p.mind.tick(dt)
            if self.phase == "night" and self.sky() >= 1.0:
                self.over("good", "The sun's up")
            return
        self.left -= dt
        if self.phase == "talk":
            somebody = [p.n for p in self.players if p.alive and not p.bot]
            waited = bool(somebody) and all(n in self.meeting["votes"] for n in somebody)
            for p in self.players:
                if p.mind is not None and p.alive:
                    p.mind.meeting_tick(dt, waited)    # (nobody's kept waiting for the ones that play by themselves)
            voters = [p.n for p in self.players if p.alive]
            if self.left > 1.5 and all(n in self.meeting["votes"] for n in voters):
                self.left = 1.5
        if self.left > 0:
            return
        if self.phase == "roles":
            self.phase = "night"
        elif self.phase == "gather":
            self.phase, self.left = "talk", TALKS.get(self.rules["talk"], 60.0)
            for p in self.players:
                if p.mind is not None and p.alive:
                    p.mind.meeting_starts()
        elif self.phase == "talk":
            self.counted()
        elif self.phase == "count":
            self.meeting_over()

    # -- what they can do ----------------------------------------------------------------------------------------------
    def near(self, p, at, reach=REACH):
        return (p.x - at[0]) ** 2 + (p.y - at[1]) ** 2 <= reach * reach

    def move(self, n, x, y, face=1, moving=False, put=None):
        """Where one is now, by its own word for it (put: as of the last time it was put somewhere: older, it's not so
        any more)."""
        p = self.by.get(n)
        if p is None or self.phase != "night" or p.hide is not None or p.hole is not None or put not in (None, p.put):
            return
        if p.alive and not self.house.walkable(x, y):
            return
        far = 2.0 + 7.0 * (self.t - p.said)            # (as far as it could have come since it last said)
        p.said = self.t
        if (x - p.x) ** 2 + (y - p.y) ** 2 > far * far:
            p.place(p.x, p.y)                          # (further: it's put back where it was)
            return
        p.x, p.y, p.face, p.moving = max(0.5, min(WIDE - 0.5, x)), max(0.5, min(HIGH - 0.5, y)), face, moving
        if moving:
            p.busy = None
            self.fixing.pop(n, None)

    def do(self, n, what, arg=None):
        """One of them does something. "": it's done; or why it can't be."""
        p = self.by.get(n)
        if p is None:
            return "You're not in this game"
        if what in ("say", "vote"):
            return self.say(p, arg) if what == "say" else self.vote(p, arg)
        if self.phase != "night":
            return "Not now"
        act = {"job": self.do_job, "hide": self.do_hide, "out": self.do_out, "mash": self.do_mash,
               "search": self.do_search,
               "down": self.do_down, "along": self.do_along, "up": self.do_up, "dark": self.do_dark, "fix": self.do_fix,
               "found": self.do_found, "bell": self.do_bell}.get(what)
        return act(p, arg) if act else "What's that?"

    def do_job(self, p, key):
        """A job's done (its own Pietato has it played: rottenplay.py). A rotten one's looks like one."""
        if key not in p.jobs or key in p.done:
            return "It's not one of yours"
        if not self.near(p, self.house.jobs[key], REACH + 0.5):
            return "It's not here"
        if p.hide is not None or p.hole is not None:
            return "Not from in there"
        p.done.add(key)
        if not p.rotten:
            self.tell("job", (p.n,), who=p.n, key=key)
        return ""

    def do_hide(self, p, k):
        if not p.alive:
            return "You're a ghost"
        if p.rotten:
            return "You don't need to hide"
        if not isinstance(k, int) or not 0 <= k < len(HIDES) or not self.near(p, self.house.hides[k]):
            return "It's not here"
        if any(o.hide == k for o in self.players if o.alive):
            return "Somebody's in there"
        if p.breath < BREATH_LEAST:
            return "Get your breath back first"
        for o in self.watching(p.x, p.y, (p.n,)):
            if o.mind is not None:
                o.mind.saw_hide(p, k)
        p.hide, p.moving, p.busy = k, False, None
        p.place(*self.house.hides[k])
        self.fixing.pop(p.n, None)
        return ""

    def do_out(self, p, _=None):
        if p.hide is None:
            return "You're not hiding"
        self.come_out(p, "")
        return ""

    def come_out(self, p, why):
        p.place(*self.house.hides[p.hide])
        p.hide = None
        if why:
            self.tell("breath", (p.n,), who=p.n)

    def can_mash(self, p, o):
        reach = REACH if p.bot else REACH + LATE       # (somebody's: they see the others where they were a moment ago)
        return (p.alive and p.rotten and p.hungry <= 0 and p.hide is None and p.hole is None and o is not None
                and o.alive
                and not o.rotten and o.hide is None and self.near(p, (o.x, o.y), reach)
                and self.house.sees(p.x, p.y, o.x, o.y, reach + 0.1))

    def do_mash(self, p, n):
        o = self.by.get(n)
        if not self.can_mash(p, o):
            return "Not yet" if p.rotten and p.hungry > 0 else "Nobody's near enough"
        self.mashed(p, o)
        return ""

    def mashed(self, p, o):
        """One's mashed: whoever saw it knows."""
        for w in self.watching(o.x, o.y, (p.n, o.n)):
            if w.mind is not None:
                w.mind.saw_mash(p, o)
        o.alive, o.moving, o.busy, o.hide = False, False, None, None
        self.n += 1
        self.mashes.append([self.n, o.x, o.y, o.n, self.t, p.n])
        p.hungry, p.busy = self.hungry, None
        x, y = (p.x + o.x) / 2, (p.y + o.y) / 2
        p.place(*((x, y) if self.house.walkable(x, y) else self.nearest(x, y)))
        self.fixing.pop(o.n, None)
        self.tell("mash", {p.n, o.n} | {q.n for q in self.players if not q.alive}, who=p.n, whose=o.n)
        self.check()

    def do_search(self, p, k):
        """A rotten one looks in a hiding place: it takes a moment, standing still."""
        if not p.alive or not p.rotten:
            return "Best not"
        if not isinstance(k, int) or not 0 <= k < len(HIDES) or not self.near(p, self.house.hides[k]):
            return "It's not here"
        if p.hungry > 0:
            return "Not yet"
        p.busy = ("search", k, SEARCH)
        self.tell("search", {p.n} | {q.n for q in self.players if q.hide == k}, k=k)
        return ""

    def searching(self, p, dt):
        _, k, left = p.busy
        left -= dt
        if not self.near(p, self.house.hides[k]):
            p.busy = None
            return
        if left > 0:
            p.busy = ("search", k, left)
            return
        p.busy = None
        for w in self.watching(p.x, p.y, (p.n,)):
            if w.mind is not None:
                w.mind.saw_odd(p, 2.5)                 # (a good one has no reason to)
        o = next((o for o in self.players if o.alive and o.hide == k), None)
        if o is not None:
            o.place(*self.house.hides[k])
            self.mashed(p, o)
        else:
            p.hungry = max(p.hungry, 3.0)
            self.tell("empty", (p.n,), who=p.n)

    def do_down(self, p, _=None):
        """A rotten one goes down a mole's tunnel."""
        if not p.alive or not p.rotten:
            return "Best not"
        for a, net in enumerate(self.house.holes):
            for b, at in enumerate(net):
                if self.near(p, at):
                    for w in self.watching(*at, (p.n,)):
                        if w.mind is not None:
                            w.mind.saw_tunnel(p)
                    p.hole, p.moving, p.busy = (a, b), False, None
                    p.place(*at)
                    self.tell("tunnel", (p.n,))
                    return ""
        return "There's no tunnel here"

    def do_along(self, p, way):
        if p.hole is None:
            return "You're not in one"
        a, b = p.hole
        b = (b + (1 if way != -1 else -1)) % len(self.house.holes[a])
        p.hole = (a, b)
        p.place(*self.house.holes[a][b])
        return ""

    def do_up(self, p, _=None):
        if p.hole is None:
            return "You're not in one"
        a, b = p.hole
        at, p.hole = self.house.holes[a][b], None
        p.place(*at)
        for w in self.watching(*at, (p.n,)):
            if w.mind is not None:
                w.mind.saw_tunnel(p)
        self.tell("tunnel", (p.n,))
        return ""

    def do_dark(self, p, _=None):
        """A rotten one cuts the lights: the good ones hardly see, till somebody sees to the fuse box."""
        if not p.alive or not p.rotten:
            return "Best not"
        if self.dark > 0:
            return "They're out already"
        if self.dark_wait > 0:
            return "Not yet"
        self.dark, self.dark_wait, self.fixing = DARK_FOR, DARK_AGAIN, {}
        self.tell("dark")
        return ""

    def do_fix(self, p, left=None):
        """At the fuse box: as long as it takes (its own Pietato counts it, or its Mind)."""
        if self.dark <= 0:
            return "The lights are on"
        if not p.alive or not self.near(p, self.house.fuses):
            return "It's not here"
        self.dark = 0.0
        self.tell("light", who=p.n)
        return ""

    def mash_near(self, p):
        """The nearest one that's been mashed, if it's within reach."""
        near = [m for m in self.mashes if self.near(p, (m[1], m[2]), REACH + 0.4)
                and self.house.sees(p.x, p.y, m[1], m[2], REACH + 0.5)]
        return min(near, key=lambda m: (m[1] - p.x) ** 2 + (m[2] - p.y) ** 2) if near else None

    def do_found(self, p, _=None):
        """One that's been mashed is found: everyone meets."""
        if not p.alive or p.hide is not None or p.hole is not None:
            return "Not now"
        if not self.rules["meetings"]:
            return "There are no meetings tonight"
        m = self.mash_near(p)
        if m is None:
            return "There's nobody here"
        self.meet(p, m)
        return ""

    def do_bell(self, p, _=None):
        if not self.rules["meetings"]:
            return "There are no meetings tonight"
        if not p.alive or p.hide is not None or p.hole is not None or not self.at_table(p):
            return "The bell's on the dining table"
        if p.rung:
            return "You've rung it once"
        if self.up < BELL_FROM:
            return "It's too soon"
        if self.dark > 0:
            return "See to the lights first"
        p.rung = True
        self.meet(p, None)
        return ""

    def at_table(self, p):
        return (max(TABLE[0] - p.x, p.x - TABLE[2] - 1, 0) ** 2 + max(TABLE[1] - p.y, p.y - TABLE[3] - 1, 0) ** 2
                <= REACH * REACH)

    # -- a meeting -----------------------------------------------------------------------------------------------------
    def meet(self, p, mash):
        """Everyone to the table: p found one that's been mashed (or rang the bell)."""
        whose = self.by[mash[3]] if mash else None
        room = self.house.room_at(mash[1], mash[2]) if mash else ""
        self.meeting = {"by": p.n, "whose": whose.n if whose else 0, "room": room, "says": [], "votes": {}, "out": None,
                        "tally": {}, "at": mash[4] if mash else self.t,
                        "lost": [m[3] for m in self.mashes]}   # (all that have been, since the last)
        for q in self.players:
            if q.mind is not None:
                q.mind.before_meeting(p, whose, room)
        self.mashes = []
        self.dark, self.fixing = 0.0, {}
        self.table()
        self.phase, self.left = "gather", GATHER
        self.tell("meet", who=p.n, whose=self.meeting["whose"], room=room)

    def say(self, p, what):
        """Something said in a meeting: (kind, who, room), as words() has it."""
        if self.phase != "talk":
            return "Not now"
        if not p.alive:
            return "Nobody can hear a ghost"
        if not isinstance(what, (list, tuple)) or len(what) != 3 or what[0] not in SAYINGS:
            return "What's that?"
        kind, who, room = what
        if (who and (not isinstance(who, int) or who not in self.by)) or (room and room not in NAMES):
            return "What's that?"
        says = self.meeting["says"]
        if sum(1 for s in says if s[0] == p.n) >= SAYS_MOST:
            return "You've said enough"
        says.append((p.n, kind, who or 0, room or ""))
        self.tell("say", who=p.n, kind=kind, about=who or 0, room=room or "")
        for q in self.players:
            if q.mind is not None and q.alive and q is not p:
                q.mind.heard(p, kind, who or 0, room or "")
        return ""

    def vote(self, p, n):
        if self.phase != "talk":
            return "Not now"
        if not p.alive:
            return "Ghosts can't vote"
        if p.n in self.meeting["votes"]:
            return "You've voted"
        if n != SKIP and (n not in self.by or not self.by[n].alive):
            return "Not that one"
        self.meeting["votes"][p.n] = n
        self.tell("vote", who=p.n)
        return ""

    def counted(self):
        """The votes: the one with the most goes, unless as many said another, or nobody."""
        m = self.meeting
        tally = collections.Counter(m["votes"].values())
        quiet = sum(1 for p in self.players if p.alive and p.n not in m["votes"])
        tally[SKIP] += quiet
        m["tally"] = dict(tally)
        top = max(tally.values()) if tally else 0
        most = [n for n, v in tally.items() if v == top]
        out = most[0] if len(most) == 1 and most[0] != SKIP else 0
        m["out"] = out
        self.phase, self.left = "count", COUNT
        if out:
            p = self.by[out]
            p.alive = False
            self.tell("out", who=out, rotten=p.rotten)
        else:
            self.tell("stay")

    def meeting_over(self):
        out = self.meeting["out"]
        for p in self.players:
            if p.mind is not None:
                p.mind.after_meeting(self.by.get(out))
        self.meeting = None
        self.phase = "night"
        self.dark_wait = max(self.dark_wait, 12.0)
        self.table()
        for p in self.players:
            p.hungry = max(p.hungry, HUNGRY_AFTER)
            p.breath = BREATH
        self.check()

    # -- how it ends ---------------------------------------------------------------------------------------------------
    def check(self):
        good, bad = len(self.good()), len(self.bad())
        if self.phase == "over":
            return
        if not bad:
            self.over("good", "Every rotten one is on the compost heap" if sum(p.rotten for p in self.players) > 1
                      else "The rotten one is on the compost heap")
        elif bad >= good:
            self.over("rotten", "There aren't enough good ones left")

    def over(self, won, why):
        self.phase, self.won, self.why = "over", won, why
        self.dark = 0.0
        self.tell("over", won=won)

    # -- what each of them is told -------------------------------------------------------------------------------------
    def cast(self):
        """Who's in it: [number, name, colour, whether it plays by itself]."""
        return [[p.n, p.name, p.colour, p.bot] for p in self.players]

    def view(self, n, since=0):
        """The game as one of them has it: what it may know, and what's happened since. (A plain dict, small enough to
        send ten times a second.)"""
        me = self.by[n]
        ghost, plain = not me.alive, not self.rules["meetings"] or self.phase == "over"
        out = {"t": round(self.t, 2), "phase": self.phase, "left": round(self.left, 1), "sky": round(self.sky(), 3),
               "plain": not self.rules["meetings"], "rotten": sum(p.rotten for p in self.players),
               "dark": self.dark > 0, "sight": SIGHT * 1.6 if ghost else self.sight(me),
               "who": [[p.n, round(p.x, 2), round(p.y, 2), p.face, (1 if p.moving else 0) + (0 if p.alive else 2)]
                       for p in self.players if p is not me and (p.here() or (ghost and not p.alive))],
               "mash": [[m[0], round(m[1], 2), round(m[2], 2), self.by[m[3]].colour] for m in self.mashes],
               "bad": [p.n for p in self.players if p.rotten and (plain or me.rotten or ghost)],
               "lost": [p.n for p in self.players if not p.alive and (ghost or self.phase != "night")],
               "me": {"n": n, "alive": me.alive, "rotten": me.rotten, "x": round(me.x, 2), "y": round(me.y, 2),
                      "put": me.put, "hide": me.hide, "breath": round(me.breath, 1), "hole": list(me.hole or ()),
                      "hungry": round(me.hungry, 1), "wait": round(self.dark_wait, 1), "jobs": me.jobs,
                      "bell": round(max(0.0, BELL_FROM - self.up), 1),
                      "done": sorted(me.done), "rung": me.rung,
                      "busy": round(me.busy[2], 1) if me.busy else 0,
                      "speed": self.bad_speed if me.rotten else SPEED},
               "jobs": [self.jobs_done(), self.total],
               "events": [[c, what, more] for c, what, to, more in self.events if c > since and (to is None
                       or n in to)],
               "count": self.count}
        if self.meeting is not None:
            m = self.meeting
            out["meeting"] = {"by": m["by"], "whose": m["whose"], "room": m["room"], "says": m["says"],
                              "lost": m["lost"],
                              "voted": sorted(m["votes"]), "mine": m["votes"].get(n)}
            if self.phase == "count":
                out["meeting"].update(out=m["out"], votes=[[a, b] for a, b in sorted(m["votes"].items())],
                                      was=bool(m["out"] and self.by[m["out"]].rotten))
        if self.phase == "over":
            out["over"] = {"won": self.won, "why": self.why, "alive": [p.n for p in self.players if p.alive],
                           "done": [[p.n, len(p.done)] for p in self.players if not p.rotten]}
        return out

    def comes_back(self, n):
        """...and here it is again: it's somebody's once more."""
        p = self.by.get(n)
        if p is not None and p.mind is not None:
            p.bot, p.mind = False, None
            p.place(*((p.x, p.y) if not p.alive or self.house.walkable(p.x, p.y) else self.nearest(p.x, p.y)))

    def plays_on(self, n):
        """One that's left (its Pietato's gone, or it's had enough): it plays on by itself."""
        p = self.by.get(n)
        if p is not None and p.mind is None:
            p.bot, p.mind = True, Mind(self, p)
            if self.phase == "talk" and p.alive:
                p.mind.meeting_starts()


# ---- what's said in a meeting ----------------------------------------------------------------------------------------
SAYINGS = {"was": "I was in the {room}.", "saw": "I saw {who} in the {room}.", "with": "I was with {who}.",
           "it": "I think it's {who}.", "fine": "{who} is all right.", "mash": "I saw {who} do it!",
           "not": "It wasn't me.", "dunno": "I didn't see anything."}


def in_room(room):
    """A room, as it's said: the coop, the dining room."""
    return "the " + NAMES.get(room, "house").lower()


def words(kind, who="", room=""):
    """What's said, in words (who: a name; "": the one that's reading it)."""
    if not who and kind == "fine":
        return "You're all right."
    return SAYINGS[kind].format(who=who or "you", room=NAMES.get(room, "house").lower())


# ---- the ones that play by themselves --------------------------------------------------------------------------------
THINK = 0.2                      # seconds between one's thoughts
SKILLS = {                       # how quick each is to act (seconds), how sure it has to be to vote for someone, and
    "Easy": (0.9, 1.5, 0.5),     # how careless a rotten one is (0 to 1)
    "Normal": (0.5, 1.15, 0.2), "Hard": (0.25, 0.9, 0.05)}
REMEMBERS = 25.0                 # seconds back it says where it was, and who it saw


class Mind:
    """How one of them plays by itself: what it's seen, what it makes of the others, and what it's up to. A good one
    does its jobs, keeps away from one it doesn't trust, hides from one it knows of, and tells the others; a rotten
    one looks busy, waits till it's alone with somebody, and says it was somewhere else."""

    def __init__(self, world, me):
        self.w, self.me, self.rng = world, me, world.rng
        self.quick, self.sure_by, self.careless = SKILLS.get(world.rules["skill"], SKILLS["Normal"])
        self.wait = self.rng.uniform(0.0, 1.5)         # seconds till it next thinks
        self.goal, self.far, self.stay = None, None, 0.0   # what it's up to, the way there, and seconds still to stand
        self.speed = (world.bad_speed if me.rotten else SPEED) * self.rng.uniform(0.9, 0.99)
        self.trail = collections.deque(maxlen=200)     # (when, its room, who it could see)
        self.seen = {}                                 # another -> (when, x, y, room), last seen
        self.doubt = {p.n: self.rng.uniform(0.0, 0.25) for p in world.players if p is not me}   # how rotten each looks
        self.knows = set()                             # ...the ones it saw do it
        self.found = None                              # one that's been mashed that it's going to ring for
        self.hid = {}                                  # a hiding place it saw somebody get into -> when
        self.until = 0.0                               # when it comes out again (of hiding, or a tunnel)
        self.says, self.votes_at, self.clock = [], 0.0, 0.0   # what it'll say in a meeting, and when; how long it's
                                                       # been
        self.accused, self.about = False, ""           # somebody's said it's this one; and the room it was found in
        self.scared = 0.0                              # seconds it's still keeping its head down
        self.stuck, self.was = 0.0, (me.x, me.y)

    # -- what it sees --------------------------------------------------------------------------------------------------
    def can_see(self, x, y):
        return self.w.sees(self.me, x, y)

    def look(self):
        """Who's in sight, and who's been mashed there."""
        w, me = self.w, self.me
        now, near = w.t, []
        for p in w.players:
            if p is not me and p.here() and self.can_see(p.x, p.y):
                near.append(p)
                self.seen[p.n] = (now, p.x, p.y, w.house.room_at(p.x, p.y))
        self.trail.append((now, w.house.room_at(me.x, me.y), frozenset(p.n for p in near)))
        return near

    def saw_mash(self, who, whose):
        """(It was looking.)"""
        if self.me.rotten:
            return
        self.knows.add(who.n)
        self.doubt[who.n] = 10.0
        self.scared = 6.0
        self.goal, self.wait = None, min(self.wait, self.quick)

    def saw_tunnel(self, who):
        if not self.me.rotten:
            self.knows.add(who.n)
            self.doubt[who.n] = 10.0
            self.goal, self.wait = None, min(self.wait, self.quick)

    def saw_odd(self, who, how):
        if not self.me.rotten and who.n in self.doubt:
            self.doubt[who.n] += how

    def saw_hide(self, who, k):
        if self.me.rotten:
            self.hid[k] = self.w.t

    # -- each moment of the night --------------------------------------------------------------------------------------
    def tick(self, dt):
        me = self.me
        self.wait -= dt
        self.scared = max(0.0, self.scared - dt)
        if self.wait <= 0:
            self.wait = THINK * self.rng.uniform(0.8, 1.2)
            near = self.look() if me.alive else []
            (self.think_ghost if not me.alive else self.think_bad if me.rotten else self.think_good)(near)
        if self.w.phase != "night" or me.hide is not None or me.hole is not None:
            me.moving = False
            return
        if self.far is not None:
            self.walk(dt)
        else:
            me.moving = False
            if self.stay > 0:
                self.stay -= dt
                if self.stay <= 0:
                    self.arrived_and_done()

    def go(self, goal, at, most=None):
        """Off to do something, there."""
        self.goal, self.stay = goal, 0.0
        self.far = self.w.house.steps(at[0], at[1], most)
        self.at = at
        self.stuck = 0.0

    def walk(self, dt):
        me, house = self.me, self.w.house
        to = house.next_step(self.far, me.x, me.y)
        if to is None:
            to = self.at if self.at else None
            if to is None or (to[0] - me.x) ** 2 + (to[1] - me.y) ** 2 < 0.02 or \
                    self.far[int(me.y) * WIDE + int(me.x)] < 0:
                self.far = None
                me.moving = False
                self.arrive()
                return
        dx, dy = to[0] - me.x, to[1] - me.y
        d = math.hypot(dx, dy)
        step = self.speed * dt
        if d > 1e-6:
            k = min(1.0, step / d)
            nx, ny = me.x + dx * k, me.y + dy * k
            if me.alive and not house.walkable(nx, ny):   # (round a corner: one way, then the other)
                nx, ny = house.walk(me.x, me.y, dx * k, dy * k)
                if abs(nx - me.x) + abs(ny - me.y) < step * 0.1:
                    cx, cy = int(me.x) + 0.5, int(me.y) + 0.5
                    nx, ny = house.walk(me.x, me.y, max(-step, min(step, cx - me.x)), max(-step, min(step, cy - me.y)))
            if abs(dx) > 0.05:
                me.face = 1 if dx > 0 else -1
            me.x, me.y, me.moving = nx, ny, True
        self.stuck += dt
        if self.stuck > 2.0:                           # (nowhere in two seconds: something else, then)
            if (me.x - self.was[0]) ** 2 + (me.y - self.was[1]) ** 2 < 0.25:
                self.goal = self.far = None
                me.x, me.y = self.w.nearest(int(me.x) + 0.5, int(me.y) + 0.5)
            self.stuck, self.was = 0.0, (me.x, me.y)

    def arrive(self):
        """It's got there: it does it, or stands there for as long as it takes."""
        w, me, kind = self.w, self.me, self.goal[0] if self.goal else None
        if kind == "job":
            self.stay = self.rng.uniform(3.5, 6.0)
        elif kind == "fix":
            self.stay = FIX * self.rng.uniform(1.0, 1.5)
        elif kind == "hide":
            if w.do(me.n, "hide", self.goal[1]):
                self.goal = None
            else:
                self.until = w.t + self.rng.uniform(6.0, BREATH - 3.0)
        elif kind == "found":
            self.goal = None
            w.do(me.n, "found")
        elif kind == "bell":
            self.goal = None
            w.do(me.n, "bell")
        elif kind == "down":
            self.goal = None
            if not w.do(me.n, "down"):
                self.until = w.t + self.rng.uniform(1.0, 2.5)
        elif kind == "search":
            if w.do(me.n, "search", self.goal[1]):
                self.goal = None
            else:
                self.stay = SEARCH + 0.3
        elif kind == "look":
            self.stay = self.rng.uniform(0.6, 2.5)
        else:
            self.goal = None

    def arrived_and_done(self):
        w, me = self.w, self.me
        goal, self.goal = self.goal, None
        if goal and goal[0] == "job":
            w.do(me.n, "job", goal[1])
        elif goal and goal[0] == "fix":
            w.do(me.n, "fix")

    # -- a good one ----------------------------------------------------------------------------------------------------
    def next_job(self):
        """The nearest of the jobs it's still to do, more or less."""
        me, house = self.me, self.w.house
        left = [k for k in me.jobs if k not in me.done]
        if not left:
            return None
        i = int(me.y) * WIDE + int(me.x)
        return min(left, key=lambda k: house.steps(*house.jobs[k])[i] * self.rng.uniform(0.7, 1.3))

    def think_ghost(self, _):
        if self.goal is None and not self.me.rotten:
            k = self.next_job()
            if k is not None:
                me = self.me
                if not self.w.house.walkable(me.x, me.y):
                    me.x, me.y = self.w.nearest(me.x, me.y)
                self.go(("job", k), self.w.house.jobs[k])

    def danger(self, near):
        """The one in sight that it's most afraid of: one it knows of, or one it's all but sure of."""
        w = self.w
        bad = [p for p in near if p.n in self.knows or self.doubt.get(p.n, 0) > 3.0
               or (not w.rules["meetings"] and p.rotten)]   # (no meetings: it's plain who they are)
        return min(bad, key=lambda p: (p.x - self.me.x) ** 2 + (p.y - self.me.y) ** 2) if bad else None

    def think_good(self, near):
        w, me, house, rng = self.w, self.me, self.w.house, self.rng
        kind = self.goal[0] if self.goal else None
        if me.hide is not None:
            bad = self.danger(near)
            if w.t > self.until and bad is None or me.breath < 0.6:
                w.do(me.n, "out")
                self.goal = None
            return
        meet = w.rules["meetings"]
        if meet and kind != "found":
            for m in w.mashes:
                if self.can_see(m[1], m[2]):
                    self.go(("found", m[0]), (m[1], m[2]))
                    return
        bad = self.danger(near)
        if bad is not None and kind not in ("found", "hide"):
            d = math.hypot(bad.x - me.x, bad.y - me.y)
            others = [p for p in near if p is not bad and p.n not in self.knows]
            if not others or not meet or d < 2.5:
                self.flee(bad)
                return
        if meet and self.knows and not me.rung and w.dark <= 0 and w.up > BELL_FROM and kind not in ("bell", "found") \
                and any(w.by[n].alive for n in self.knows):
            self.go(("bell",), house.beside((int(BELL[0]), TABLE[3])))
            return
        if w.dark > 0 and kind not in ("fix", "found", "hide", "flee") and self.fixer():
            self.go(("fix",), house.fuses)
            return
        if self.goal is not None:
            return
        wary = [p for p in near if self.doubt.get(p.n, 0) > 1.0]
        if wary and len(near) == 1 and rng.random() < 0.6:   # (alone with one it doesn't trust: somewhere else)
            self.wander(away=wary[0])
            return
        hidden = 0.015 if meet else 0.12
        if rng.random() < hidden and me.breath > BREATH * 0.8 and not near:
            self.hide_near()
            if self.goal:
                return
        k = self.next_job()
        if k is not None:
            self.go(("job", k), house.jobs[k])
        else:
            self.wander()

    def fixer(self):
        """It's one of the two nearest the fuse box: it sees to it."""
        w = self.w
        far = w.house.steps(*w.house.fuses)
        near = sorted((far[int(p.y) * WIDE + int(p.x)], p.n) for p in w.players if p.alive and p.hide is None
                      and not p.rotten)
        return self.me.n in [n for _, n in near[:2]]

    def hide_near(self, but=None):
        """Into the nearest hiding place that's free, if there's one near."""
        w, me = self.w, self.me
        i = int(me.y) * WIDE + int(me.x)
        best = None
        for k, at in enumerate(w.house.hides):
            if any(p.hide == k for p in w.players if p.alive):
                continue
            d = w.house.steps(*at)[i]
            if 0 <= d <= 14 and (but is None or not w.house.sees(but.x, but.y, at[0], at[1], w.sight(but))):
                if best is None or d < best[0]:
                    best = (d, k)
        if best is not None and me.breath >= BREATH_LEAST:
            self.go(("hide", best[1]), w.house.hides[best[1]])

    def flee(self, bad):
        """From one of them: to a hiding place it can't see from there, or the room that's furthest from it."""
        if self.goal and self.goal[0] in ("hide", "flee") and self.far is not None and self.rng.random() < 0.85:
            return
        self.goal = None
        if self.rng.random() < 0.7:
            self.hide_near(but=bad)
            if self.goal:
                return
        w, me = self.w, self.me
        them = w.house.steps(bad.x, bad.y, 40)
        i = int(me.y) * WIDE + int(me.x)
        best = None
        for key, _, box, _ in ROOMS:
            at = self.middle(box)
            mine = w.house.steps(*at)[i]
            theirs = them[int(at[1]) * WIDE + int(at[0])]
            lead = (theirs if theirs >= 0 else 41) - mine
            if best is None or lead > best[0]:
                best = (lead, at)
        self.go(("flee",), best[1])

    def middle(self, box):
        """Somewhere in a room."""
        w = self.w
        for _ in range(12):
            x, y = self.rng.uniform(box[0] + 1, box[2]), self.rng.uniform(box[1] + 1, box[3])
            x, y = int(x) + 0.5, int(y) + 0.5
            if w.house.walkable(x, y):
                return x, y
        return w.nearest((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)

    def wander(self, away=None):
        rooms = [r for r in ROOMS if away is None or not
                 (r[2][0] - 2 <= away.x <= r[2][2] + 3 and r[2][1] - 2 <= away.y <= r[2][3] + 3)]
        self.go(("look",), self.middle(self.rng.choice(rooms)[2]))

    # -- a rotten one --------------------------------------------------------------------------------------------------
    def alone_with(self, p):
        """Nobody else would see it done to that one."""
        w = self.w
        return not [o for o in w.watching(p.x, p.y, (self.me.n, p.n)) if not o.rotten]

    def think_bad(self, near):
        w, me, house, rng = self.w, self.me, self.w.house, self.rng
        kind = self.goal[0] if self.goal else None
        if me.hole is not None:
            if w.t > self.until:
                ends = len(house.holes[me.hole[0]])
                for _ in range(ends):
                    w.do(me.n, "along", 1)
                    if not [p for p in w.watching(me.x, me.y, (me.n,)) if not p.rotten]:
                        break
                w.do(me.n, "up")
                self.goal = None
            return
        if me.busy is not None:
            return
        good = [p for p in near if not p.rotten]
        if me.hungry <= 0:
            open_ = [p for p in good if self.alone_with(p) or rng.random() < self.careless * 0.1]
            if open_:
                p = min(open_, key=lambda p: (p.x - me.x) ** 2 + (p.y - me.y) ** 2)
                if w.can_mash(me, p):
                    w.do(me.n, "mash", p.n)
                    if w.phase == "night":
                        self.away()
                    return
                self.go(("mash", p.n), (p.x, p.y), 18)
                return
            if kind == "mash":
                self.goal = self.far = None
            fresh = [k for k, t in self.hid.items() if w.t - t < 25.0]
            if fresh and not good and kind != "search":
                k = fresh[-1]
                self.hid.pop(k, None)
                self.go(("search", k), house.hides[k])
                return
            if not w.rules["meetings"] and not good and kind is None and rng.random() < 0.3:
                i = int(me.y) * WIDE + int(me.x)       # (hide and seek: it looks in the ones it passes)
                near_ = [k for k, at in enumerate(house.hides) if 0 <= house.steps(*at)[i] <= 9]
                if near_:
                    k = rng.choice(near_)
                    self.go(("search", k), house.hides[k])
                    return
            if w.dark <= 0 and w.dark_wait <= 0 and rng.random() < 0.03:
                w.do(me.n, "dark")
        elif kind == "mash":
            self.goal = self.far = None
        if self.goal is not None:
            return
        if w.rules["meetings"] and rng.random() < 0.55:   # (it looks busy)
            key = rng.choice(me.jobs if rng.random() < 0.6 else [j[0] for j in JOBS])
            self.go(("job", key), house.jobs[key])
        else:
            lone = [s for n, s in self.seen.items() if w.by[n].alive and not w.by[n].rotten and w.t - s[0] < 30.0]
            if lone and rng.random() < 0.7:            # (after one it saw a while ago)
                s = rng.choice(lone)
                box = next(r[2] for r in ROOMS if r[0] == s[3])
                self.go(("look",), self.middle(box))
            else:
                self.wander()

    def away(self):
        """It's done it: off, down a tunnel if there's one near and nobody's looking, or to another room."""
        w, me = self.w, self.me
        if w.rules["meetings"] and self.rng.random() < 0.12:   # (or it "finds" it)
            self.go(("found", 0), (me.x, me.y))
            return
        i = int(me.y) * WIDE + int(me.x)
        holes = [(w.house.steps(*at)[i], at) for net in w.house.holes for at in net]
        d, at = min(holes)
        if 0 <= d <= 10 and self.rng.random() < 0.75 and not [o for o in w.watching(*at, (me.n,)) if not o.rotten]:
            self.go(("down",), at)
        else:
            self.wander(away=me)

    # -- a meeting -----------------------------------------------------------------------------------------------------
    def before_meeting(self, by, whose, room):
        """What it makes of it, with what it's seen: who was near there, not long before."""
        self.goal = self.far = None
        self.stay = 0.0
        w, me = self.w, self.me
        if whose is not None:
            self.about = room
            for n, (t, _, _, r) in self.seen.items():
                if r == room and w.t - t < 20.0 and n != by.n and n != whose.n:
                    self.doubt[n] = self.doubt.get(n, 0) + 0.9 * (1 - (w.t - t) / 25.0)
            if by.n != me.n and by.n in self.doubt:
                self.doubt[by.n] += self.rng.uniform(0.0, 0.35)
        recent = [seen for t, _, seen in self.trail if w.t - t < 15.0]
        if len(recent) > 20:                           # (with it all along: it can't have been that one)
            for n in frozenset.intersection(*recent):
                self.doubt[n] = self.doubt.get(n, 0) - 0.8

    def was_in(self, back=8.0):
        """The room it's been in, lately (most of the time, more or less)."""
        rooms = collections.Counter(r for t, r, _ in self.trail if self.w.t - t < REMEMBERS + back)
        return rooms.most_common(1)[0][0] if rooms else "dining"

    def meeting_starts(self):
        """What it's going to say, and when; and when it votes."""
        w, me, rng = self.w, self.me, self.rng
        m = w.meeting
        secs = TALKS.get(w.rules["talk"], 60.0)
        says, t = [], rng.uniform(1.5, 9.0)
        alive = [p for p in w.players if p.alive and p is not me]
        if me.rotten:
            others = [r for r in NAMES if r != m["room"]]
            been = [r for _, r, _ in self.trail if r != m["room"]]   # (somewhere it's really been, if it's careful)
            says.append((t, ("was", 0, been[-1] if been and rng.random() > self.careless + 0.35
                             else rng.choice(others))))
            if rng.random() < 0.55:
                good = [p for p in alive if not p.rotten]
                if good:
                    p = rng.choice(good)
                    says.append((t + rng.uniform(4, 12), rng.choice((("saw", p.n, m["room"] or rng.choice(others)),
                                                                     ("it", p.n, "")))))
        else:
            known = [n for n in self.knows if w.by[n].alive]
            if known:
                says.append((rng.uniform(0.8, 3.0), ("mash", known[0], "")))
            else:
                says.append((t, ("was", 0, self.was_in())))
                room = m["room"]
                there = [n for n, s in self.seen.items() if room and s[3] == room and w.t - s[0] < 25.0
                         and w.by[n].alive
                         and n != m["by"]]
                if there:
                    says.append((t + rng.uniform(2, 7), ("saw", max(there, key=lambda n: self.doubt.get(n, 0)), room)))
                elif rng.random() < 0.5 and self.trail:
                    with_ = [n for n in self.trail[-1][2] if w.by[n].alive]
                    says.append((t + rng.uniform(2, 7), ("with", with_[0], "") if with_ else ("dunno", 0, "")))
        self.says = sorted((min(x, secs - 8.0), s) for x, s in says)
        self.votes_at = min(secs - 4.0, rng.uniform(0.4, 0.75) * secs)
        if all(p.bot for p in w.players if p.alive):   # (nobody else has anything to say: it's over sooner)
            self.votes_at = min(self.votes_at, rng.uniform(11.0, 16.0))
        self.clock = 0.0
        self.accused = False

    def heard(self, who, kind, about, room):
        """Somebody says something: what it makes of that."""
        w, me = self.w, self.me
        if about == me.n and kind in ("it", "mash", "saw") and not self.accused:
            self.accused = True
            self.says.append((self.clock + self.rng.uniform(1.0, 3.0), ("not", 0, "")))
            self.says.sort(key=lambda s: s[0])
        if me.rotten:
            if about and kind in ("it", "mash") and about in self.doubt and not w.by[about].rotten:
                self.doubt[about] += 1.0               # (somebody else is doubted: that'll do nicely)
            return
        trust = 1.0 if who.n not in self.knows and self.doubt.get(who.n, 0) < 1.0 else 0.25
        if about in self.doubt:
            self.doubt[about] += {"mash": 2.2, "it": 0.45, "saw": 0.5 if room and room == self.about else 0.0,
                                  "fine": -0.3, "with": -0.2}.get(kind, 0.0) * trust
        if kind == "mash" and about == me.n:
            self.doubt[who.n] = self.doubt.get(who.n, 0) + 3.0   # (it knows it didn't)
        if kind == "was" and who.n in self.doubt:
            t, _, _, r = self.seen.get(who.n, (-1e9, 0, 0, ""))
            lately = [seen for t0, r0, seen in self.trail if r0 == room and w.t - t0 < 25.0]
            if w.t - t < 22.0 and r == room:           # (so it was: it saw it there)
                self.doubt[who.n] -= 0.35
            elif w.t - t < 14.0:                       # (it saw it somewhere else)
                self.doubt[who.n] += 0.7
            elif len(lately) > 25 and not any(who.n in seen for seen in lately):
                self.doubt[who.n] += 0.75              # (it was there itself, for a while, and never saw it)
        if kind == "with" and about == me.n:
            lately = [seen for t, _, seen in self.trail if w.t - t < 20.0]
            if lately and not any(who.n in seen for seen in lately):
                self.doubt[who.n] += 1.2               # (no, it wasn't)

    def meeting_tick(self, dt, waited=False):
        w, me = self.w, self.me
        self.clock += dt
        if waited and self.votes_at > self.clock + 3.0:   # (everyone's voted but the likes of it)
            self.votes_at = self.clock + self.rng.uniform(0.5, 3.0)
            self.says = [(min(t, self.votes_at), what) for t, what in self.says]
        while self.says and self.says[0][0] <= self.clock:
            _, what = self.says.pop(0)
            w.do(me.n, "say", what)
        if self.clock >= self.votes_at and me.n not in w.meeting["votes"]:
            w.do(me.n, "vote", self.choose())

    def choose(self):
        w, me = self.w, self.me
        alive = [p for p in w.players if p.alive and p is not me]
        if me.rotten:
            good = [p for p in alive if not p.rotten]
            p = max(good, key=lambda p: self.doubt.get(p.n, 0)) if good else None
            return p.n if p is not None and self.doubt.get(p.n, 0) > 0.8 else SKIP
        known = [p.n for p in alive if p.n in self.knows]
        if known:
            return known[0]
        if not alive:
            return SKIP
        top = sorted(alive, key=lambda p: -self.doubt.get(p.n, 0))
        need = self.sure_by - (0.35 if len(alive) <= 4 else 0.0)
        return top[0].n if self.doubt.get(top[0].n, 0) >= need else SKIP

    def after_meeting(self, out):
        """Who went, and what they turned out to be."""
        if out is not None and not out.rotten:
            for n in self.doubt:                       # (they were wrong)
                self.doubt[n] *= 0.7
        self.knows = {n for n in self.knows if self.w.by[n].alive}
        self.trail.clear()
        self.seen, self.hid, self.goal, self.far, self.stay = {}, {}, None, None, 0.0
        self.wait = self.rng.uniform(0.0, 1.0)
