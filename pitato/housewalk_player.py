"""Housewalk, played by the AI player (pitato/gameai.py runs this while the game plays). From the game's own memory
(where you are, the way you face, what's up: text, the home menu; and who else is in the house, as
pitato/housewalk.py has it) and the house in its cartridge (its walls and furniture, its rooms, what each thing is),
it walks the house the shortest way, running when it's far: room to room, up to things to look at them and read
them, to the Pietato it's played on, and to whoever else is playing the house, to say hello. Text it reads through
and closes; now and then it looks over the home menu and closes it. It switches nothing in your house: no light,
lamp, TV or plug, and none of your other Pietatos (it walks up to them and looks: pressing A there is yours to do).

Where it goes next, of a few places it hasn't been lately (the nearer first), the decision model picks, when there's
one (this picks while it says nothing, and without one); the rest is done here, a button at a time, watching the
game as it goes: each step held till the next square, the way changed just before a turn, and a new way found when
it gets somewhere else. What it did goes in the AI player's log (Games/Saves/<game>.ai.log)."""
import random
import struct
import time
from collections import deque

from .housewalk import GAME_CODE, K_PIETATO, LINK, ME_AT, OTHER_MAX, OTHER_SIZE, OTHERS

HOUSE_AT = 0x40000                 # the house, in the cartridge (its editor puts it there)
HEADER = struct.Struct("<4s8B4H11I")   # its header (the game's HouseHeader)
OBJ_DEVICE, OBJ_TEXT = 1, 2        # a thing that's a device, or one with words to read
M_WALK, M_TEXT, M_WAIT, M_MENU = 0, 1, 2, 3   # what's up, as the game says
DIRS = ("down", "up", "left", "right")        # the game's ways, 0 to 3
DX, DY = (0, 0, -1, 1), (1, -1, 0, 0)
AGAIN = {"room": 90.0, "thing": 240.0, "other": 45.0, "menu": 150.0}   # seconds before going back to one
CHOICES = 5                        # places the model's offered
RUN_FROM = 5                       # steps left: it runs (B held) when there are more
STUCK = 1.2                        # seconds of holding a way without moving: something's in the way
NO_WAY = 60.0                      # seconds a place it couldn't get to isn't tried again
READ = (1.4, 2.4)                  # seconds it reads a page of text before going on
LOOK = (0.6, 1.4)                  # ...and looks at a thing it's walked up to


class House:
    """The house in a Housewalk cartridge: its size, which squares can be walked on, its things (each piece of
    furniture's squares, and what it is: words to read, or a device of a kind), and its rooms (names and squares)."""

    def __init__(self, rom):
        h = HEADER.unpack_from(rom, HOUSE_AT)
        if h[0] != b"HWHS" or h[1] != 1:
            raise ValueError("There's no house in this game")
        self.w, self.h = h[2], h[3]
        self.start = (h[4], h[5])
        n_objects = h[10]
        off = dict(zip(("tiles", "bgmap", "coll", "objmap", "roommap", "pal", "objects", "devices", "rooms",
                        "strings"), h[13:23]))
        n_rooms, n_devices = h[7], h[8]
        cells = self.w * self.h
        at = lambda name: HOUSE_AT + off[name]   # noqa: E731
        solid = rom[at("coll"):at("coll") + cells]
        objmap = rom[at("objmap"):at("objmap") + cells]
        roommap = rom[at("roommap"):at("roommap") + cells]

        def words(o):
            start = at("strings") + o
            end = rom.find(b"\0", start, start + 256)
            return rom[start:end if end >= 0 else start + 256].decode("latin-1")

        self.walk = {(x, y) for y in range(self.h) for x in range(self.w) if not solid[y * self.w + x]}
        self.room_at = {(x, y): roommap[y * self.w + x] for y in range(self.h) for x in range(self.w)}
        self.rooms = {}                                  # room number -> (its name, the squares in it to walk on)
        for r in range(1, n_rooms):
            name = words(struct.unpack_from("<H", rom, at("rooms") + r * 12 + 10)[0])
            squares = [c for c in self.walk if self.room_at[c] == r]
            if name and squares:
                self.rooms[r] = (name, squares)
        self.devices = []                                # (its kind, its name)
        for d in range(n_devices):
            kind, _, name = struct.unpack_from("<BBH", rom, at("devices") + d * 8)
            self.devices.append((kind, words(name)))
        objects = [struct.unpack_from("<BBH", rom, at("objects") + i * 4) for i in range(n_objects)]
        self.things = []                                 # {"kind", "dev", "words", "squares"}: each piece of furniture
        seen = set()
        for y in range(self.h):
            for x in range(self.w):
                oid = objmap[y * self.w + x]
                if not oid or (x, y) in seen or oid > len(objects):
                    continue
                squares, todo = [], [(x, y)]             # (the same thing twice, apart: two of them)
                seen.add((x, y))
                while todo:
                    cx, cy = todo.pop()
                    squares.append((cx, cy))
                    for d in range(4):
                        n = (cx + DX[d], cy + DY[d])
                        if (0 <= n[0] < self.w and 0 <= n[1] < self.h and n not in seen
                                and objmap[n[1] * self.w + n[0]] == oid):
                            seen.add(n)
                            todo.append(n)
                kind, dev, text = objects[oid - 1]
                self.things.append({"kind": kind, "dev": dev, "words": words(text), "squares": sorted(squares)})

    def room_of(self, square):
        return self.rooms.get(self.room_at.get(square, 0), ("", ()))[0]

    def beside(self, squares):
        """{a square to stand on: the way to face, there} for something on these squares (beside it, not on it)."""
        out = {}
        for x, y in squares:
            for d in range(4):
                stand = (x - DX[d], y - DY[d])           # (stood there, facing d, it's in front)
                if stand in self.walk and stand not in squares:
                    out.setdefault(stand, d)
        return out

    def way(self, start, ends, blocked=()):
        """The shortest walk from start to one of ends, round blocked squares (someone else on them): [(the way, the
        square it comes to)], [] if it's there already, None if there's no way."""
        if start in ends:
            return []
        back = {start: None}
        todo = deque([start])
        while todo:
            c = todo.popleft()
            for d in range(4):
                n = (c[0] + DX[d], c[1] + DY[d])
                if n in self.walk and n not in blocked and n not in back:
                    back[n] = (c, d)
                    if n in ends:
                        steps = []
                        while back[n] is not None:
                            prev, how = back[n]
                            steps.append((how, n))
                            n = prev
                        return steps[::-1]
                    todo.append(n)
        return None


def supported(rom):
    return len(rom) >= 0xB0 and rom[0xAC:0xB0] == GAME_CODE


class Walker:
    def __init__(self, rom, io, rng=None):
        self.io = io
        self.house = House(rom)
        self.rng = rng or random.Random()
        self.been = {}                 # a place's key -> when it was last been to
        self.no_way = {}               # ...one it couldn't get to -> till when it isn't tried
        self.last = deque(maxlen=5)    # the last few places it went, in words (for the model)
        self.been["menu"] = time.monotonic()

    # -- the game -----------------------------------------------------------------------------------------------------
    def look(self):
        """Where you are: {"x", "y" (your square, once still), "px", "py" (pixels), "facing", "moving", "mode",
        "room", "here" (the Pietato it's played on: its device, 255 none), "others": [(name, x, y)]}, or None (the
        game isn't going yet)."""
        got = self.io.peek((LINK, 0x40), (OTHERS, 4 + OTHER_MAX * OTHER_SIZE))
        if not got or not got[0] or got[0][:4] != GAME_CODE:
            return None
        blk, others = got[0], got[1] or b""
        if blk[4] < 4:
            raise RuntimeError("This Housewalk is older than the AI player: save its house again in the editor")
        px, py = struct.unpack_from("<HH", blk, ME_AT)
        seen = []
        n = others[0] if others and others[0] <= OTHER_MAX else 0
        for k in range(n):
            at = 4 + k * OTHER_SIZE
            ox, oy = struct.unpack_from("<HH", others, at)
            name = others[at + 8:at + 24].split(b"\0")[0].decode("latin-1").strip()
            if name:
                seen.append((name, (ox + 8) // 16, (oy + 8) // 16))
        return {"x": (px + 8) // 16, "y": (py + 8) // 16, "px": px, "py": py, "facing": blk[ME_AT + 4] & 3,
                "moving": blk[ME_AT + 5], "mode": blk[ME_AT + 6], "room": blk[ME_AT + 7], "here": blk[13],
                "others": seen}

    def now(self):
        """look(), waiting while the game isn't going."""
        while True:
            me = self.look()
            if me is not None:
                return me
            self.io.wait(0.5)

    def still(self):
        """look(), once you've stopped (a step's done, the way let go)."""
        for _ in range(60):
            me = self.now()
            if not me["moving"]:
                return me
            self.io.wait(0.03)
        return me

    # -- playing ------------------------------------------------------------------------------------------------------
    def play(self):
        h = self.house
        self.io.log(event=f"Housewalk: {len(h.rooms)} rooms ({', '.join(n for n, _ in h.rooms.values())}), "
                          f"{len(h.things)} things")
        self.io.status("Playing")
        while True:
            me = self.now()
            if me["mode"] == M_TEXT:
                self.io.wait(self.rng.uniform(*READ))   # (it's read, a page at a time)
                if self.now()["mode"] == M_TEXT:
                    self.io.tap("a")
                continue
            if me["mode"] == M_WAIT:
                self.io.wait(0.3)
                continue
            if me["mode"] == M_MENU:                    # (not one it opened: closed)
                self.io.tap("b")
                self.io.wait(0.4)
                continue
            if me["moving"]:
                self.io.wait(0.05)
                continue
            goal = self.pick(me)
            if goal is None:
                self.io.wait(1.0)
            elif goal["key"] == "menu":
                self.menu()
            else:
                self.go(goal)

    def places(self, me):
        """Where it could go now, the ones it hasn't been to lately first, then the nearer, a little at random:
        [{"key", "words", "stands": {square: the way to face}, "press", "steps"}]."""
        h, here, now = self.house, (me["x"], me["y"]), time.monotonic()
        out = []
        for r, (name, squares) in h.rooms.items():       # a room: its middle
            mx, my = sum(x for x, _ in squares) / len(squares), sum(y for _, y in squares) / len(squares)
            mid = min(squares, key=lambda c: (c[0] - mx) ** 2 + (c[1] - my) ** 2)
            out.append({"key": f"room:{r}", "words": f"go to the {name.lower()}", "stands": {mid: None},
                        "press": False})
        for t in h.things:
            x, y = t["squares"][0]
            where = h.room_of((x, y))
            in_room = f" in the {where.lower()}" if where else ""
            if t["kind"] == OBJ_TEXT:
                words, press = f'read "{first_words(t["words"])}"{in_room}', True
            elif t["kind"] == OBJ_DEVICE and t["dev"] < len(h.devices):
                kind, name = h.devices[t["dev"]]
                if where and where.lower() in name.lower():
                    in_room = ""                         # (its name says where: "Kitchen light")
                mine = kind == K_PIETATO and t["dev"] == me["here"]
                words = (f"go to {name}, the Pietato you're playing on{in_room}" if mine
                         else f"look at {name}, another of your Pietatos{in_room}" if kind == K_PIETATO
                         else f"look at the {lower_first(name)}{in_room}")
                press = mine                             # (a light, the TV, another Pietato: left as they are)
            else:
                continue
            out.append({"key": f"thing:{x},{y}", "words": words, "stands": h.beside(t["squares"]), "press": press})
        for name, x, y in me["others"]:                  # someone else in the house: hello
            out.append({"key": f"other:{name.lower()}", "words": f"say hello to {name}, playing on another Pietato",
                        "stands": h.beside([(x, y)]), "press": True, "at": (x, y)})
        if now - self.been.get("menu", 0) >= AGAIN["menu"]:
            out.append({"key": "menu", "words": "look over the home menu (how everything in the house is)",
                        "stands": {here: None}, "press": False})
        fine, blocked = [], {(x, y) for _, x, y in me["others"]}
        for p in out:
            p["stands"] = {sq: d for sq, d in p["stands"].items() if sq not in blocked}
            if self.no_way.get(p["key"], 0) > now or not p["stands"]:
                continue
            steps = h.way(here, p["stands"], blocked)
            if steps is None:
                continue
            p["steps"] = steps
            kind = p["key"].split(":")[0]
            p["fresh"] = now - self.been.get(p["key"], -1e9) >= AGAIN[kind]
            fine.append(p)
        if any(p["fresh"] for p in fine):
            fine = [p for p in fine if p["fresh"]]
        fine.sort(key=lambda p: (not p["key"].startswith("other:"), len(p["steps"]) + self.rng.uniform(0, 6)))
        return fine

    def pick(self, me):
        """Where to go next: the model's pick of the first few places, or the first."""
        fine = self.places(me)
        if not fine:
            return None
        top = fine[:CHOICES]
        room = self.house.room_of((me["x"], me["y"]))
        state = {"you": f"in the {room.lower()}" if room else "in the house",
                 "lately": list(self.last) or ["nowhere yet"]}
        says = ("You're playing Housewalk, a game of walking about a house (the player's own), looking at things "
                "and reading them, and saying hello to whoever else is playing it. Pick where to go next.")
        key = self.io.decide("where", says, state, {p["key"]: p["words"] for p in top}, top[0]["key"], picture=False)
        return next(p for p in top if p["key"] == key)

    def go(self, goal):
        """There, the shortest way, facing it; then A, if it's one to press (words to read, the Pietato it's played
        on, someone else), else a look."""
        self.io.status(goal["words"][0].upper() + goal["words"][1:])
        for _ in range(3):
            me = self.still()
            here = (me["x"], me["y"])
            steps = self.house.way(here, goal["stands"], {(x, y) for _, x, y in me["others"]})
            if steps is None:
                break
            if self.walk(steps):
                me = self.still()
                at = (me["x"], me["y"])
                if at in goal["stands"]:
                    self.arrive(goal, at)
                    return
        self.no_way[goal["key"]] = time.monotonic() + NO_WAY
        self.io.log(event=f"Couldn't get to it: {goal['words']}")

    def arrive(self, goal, at):
        self.been[goal["key"]] = time.monotonic()
        self.last.append(goal["words"])
        face = goal["stands"].get(at)
        if face is not None:
            self.face(face)
        if goal.get("at") is not None:                   # (someone else: still there?)
            me = self.now()
            if not any((x, y) == goal["at"] for _, x, y in me["others"]):
                return
        if goal["press"]:
            self.io.tap("a")
            self.io.wait(0.3)
        else:
            self.io.wait(self.rng.uniform(*LOOK))

    def face(self, d):
        for _ in range(3):
            if self.still()["facing"] == d:
                return
            self.io.tap(DIRS[d])                         # (a tap turns you, without a step)
            self.io.wait(0.1)

    def walk(self, steps):
        """These steps, each way held till its step's under way (B too, running, while there are more than RUN_FROM
        left), then the next one's: the game takes the way held when a step's done, so each turn's held in time,
        however slowly the game's looked at; and the last let go once it's under way (held, it'd take another).
        False if it got somewhere else, or nowhere for a while (then it's let go, and a new way's found)."""
        i, last, moved = 0, None, time.monotonic()
        on_way = {sq for _, sq in steps}
        try:
            while i < len(steps):
                d, sq_i = steps[i]
                final = i == len(steps) - 1
                me = self.now()
                to = heading(me) if me["moving"] else None
                if final and to == sq_i:
                    self.io.let_go()                     # (the last step's going: it stops there)
                else:
                    self.io.hold_only({DIRS[d]} | ({"b"} if len(steps) - i > RUN_FROM else set()))
                if me["mode"] != M_WALK:
                    return False
                pos = (me["px"], me["py"])
                if pos != last:
                    last, moved = pos, time.monotonic()
                elif time.monotonic() - moved > STUCK:
                    return False
                if to is None:
                    sq = (me["px"] // 16, me["py"] // 16)
                    if sq == sq_i:
                        i += 1
                        continue
                    if sq not in on_way and i > 0:
                        return False                     # (somewhere else)
                elif to == sq_i:
                    if not final:                        # (on its way: the next way's held now, for when it's
                        i += 1                           #  there: a step under way goes on whatever's held)
                        continue
                elif not (i > 0 and to == steps[i - 1][1]):  # (still finishing the last one: fine)
                    return False                         # (a step the wrong way: too late for a turn)
                self.io.wait(0.015)
            return True
        finally:
            self.io.let_go()

    def menu(self):
        """The home menu: opened, looked down a few rows, and closed (nothing in it pressed)."""
        self.io.status("Looking over the home menu")
        self.been["menu"] = time.monotonic()
        self.last.append("looked over the home menu")
        self.io.tap("start")
        self.io.wait(0.8)
        if self.now()["mode"] != M_MENU:
            return
        for _ in range(self.rng.randint(2, 5)):
            self.io.tap("down")
            self.io.wait(0.7)
        self.io.wait(0.6)
        self.io.tap("b")
        self.io.wait(0.4)


def heading(me):
    """The square a step that's going is to end on: the one you're leaving's next, the way you face."""
    px, py, d = me["px"], me["py"], me["facing"]
    if d == 3:
        return (px // 16 + 1, py // 16)
    if d == 2:
        return ((px + 15) // 16 - 1, py // 16)
    if d == 0:
        return (px // 16, py // 16 + 1)
    return (px // 16, (py + 15) // 16 - 1)


def first_words(words, most=5):
    """A thing's words, as a few: "A comfy couch, a bit worn." -> "A comfy couch"."""
    w = words.strip().split(".")[0].split(",")[0].split()
    return " ".join(w[:most]).rstrip(".!,") if w else "something"


def lower_first(name):
    """A device's name, as it goes in the middle of a sentence: "Kitchen light" -> "kitchen light", "TV" -> "TV"."""
    return name[:1].lower() + name[1:] if name[1:2].islower() else name
