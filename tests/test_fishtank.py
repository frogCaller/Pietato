"""Apps' Fish Tank, and your Pietatos' tanks joined up into one (pitato/fishtank.py, screens/fishtank.py, fishlook.py):
the grid (where each tank goes, the same on each of them; what's next to what; the way from one to another; the space
between screens), a fish swimming in its own tank and through the others', food sinking to the bottom and eaten (in
another's tank too), two Pietatos telling each other where their fish are (each drawn smoothly by the other), the
grid arranged on one and kept by both, and what's checked of what another says. Then media mode: its page (the
whole screen, always: no box, nothing beside it, no bars; its buttons said along the bottom for a few seconds as it
opens) and buttons, its options, how it's drawn (each fish's pictures once, a few at a time; quick; a fish in the
space between screens on neither; its water shaded for the screen's colours, so it's smooth on a GPi Case's 16-bit
screen and not in steps), telling your others (straight to each, on the beacons' port) and hearing them, one gone quiet,
sharing off; the web page's Fish Tank (the whole grid, a fish's picture, food dropped in, the tanks arranged); and the
page itself in a real browser: drawn, a tap feeds a tank, a tank dragged somewhere new, and the space between screens
set."""
import asyncio, io, json, math, os, random, shutil, socket, sys, threading, time, types
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS); sys.path.insert(0, ROOT)
import pietato_all as g

S = SP + "/t_fishtank"
shutil.rmtree(S, ignore_errors=True)
H = S + "/home"
for d in ("Music", "Videos", "Pictures", "Documents"):
    os.makedirs(f"{H}/{d}")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"; g.GROUP_LOG = S + "/group.json"
json.dump({"settings": {"name": "Den", "accent": "Teal"}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: H
import gk_static; gk_static.use_home(g, H)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
g.list_devices = lambda: []
F = sys.modules["pitato.fishtank"]
SF = sys.modules["pitato.screens.fishtank"]
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond)); print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, sec=5):
    t = time.monotonic()
    while not cond() and time.monotonic() - t < sec:
        time.sleep(0.05)
    return cond()


class Peer(SF.FishScreen):
    """Another Pietato's part of the big tank: its own Aquarium, hearing the rest as media mode does (fish_take)."""

    def __init__(self, name, oid, kind, accent, seed):
        self.aquarium = aq = F.Aquarium(random.Random(seed))
        aq.me, aq.kind, aq.accent = name, kind, accent
        self.oid, self.kept, self.fish_clocks = oid, {}, {}

    def set_setting(self, key, value):
        self.kept[key] = value

    def msg(self, watched=False):
        aq = self.aquarium
        return json.loads(json.dumps(dict(aq.wire(), fishtank=1, id=self.oid, name=aq.me, accent=aq.accent,
                                          w=watched)))


def inside(grid, x, y):
    """(x, y) is in one of the grid's tanks, where a fish can be."""
    c, r = grid.cell_of(x, y)
    if not grid.has(c, r):
        return False
    x0, x1, y0, y1 = grid.box(c, r)
    return x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6


# ---- the grid --------------------------------------------------------------------------------------------------
check(f"three tanks, none arranged: along the top, by name, the same however they're heard "
      f"({F.place(['Kitchen', 'Den', 'bedroom'], {})})",
      F.place(["Kitchen", "Den", "bedroom"], {}) == {"bedroom": (0, 0), "Den": (1, 0), "Kitchen": (2, 0)}
      == F.place(["bedroom", "Kitchen", "Den", "Den"], None))
check("...arranged: each where it was put, one new along the top after them",
      F.place(["Den", "Kitchen", "Bedroom"], {"Den": [0, 0], "Kitchen": [0, 1]})
      == {"Den": (0, 0), "Kitchen": (0, 1), "Bedroom": (1, 0)})
check("...from (0, 0), however it was put", F.place(["Den", "Kitchen"], {"Den": [-1, 2], "Kitchen": [0, 2]})
      == {"Den": (0, 0), "Kitchen": (1, 0)})
check("...two in one place: the second along the top instead",
      F.place(["Den", "Kitchen"], {"Den": [0, 0], "Kitchen": [0, 0]}) == {"Den": (0, 0), "Kitchen": (1, 0)})
junk = {"Den": [0.5, 0], "Kitchen": [True, 0], "Bedroom": [0, 0, 0], "Attic": "x", "Garage": [99, 0]}
check(f"...where it isn't a place: as if not arranged ({F.place(list(junk), junk)})",
      F.place(list(junk), junk) == F.place(list(junk), {}))
G = F.Grid({"Den": (0, 0), "Bedroom": (1, 0), "Kitchen": (0, 1)})
check(f"an L of three: {G.cols} x {G.rows}; a tank's sides open where another is beyond them ({G.box(0, 0)})",
      (G.cols, G.rows) == (2, 2) and G.box(0, 0) == (F.EDGE_X, 1, F.TOP, 1)
      and G.box(1, 0) == (1, 2 - F.EDGE_X, F.TOP, F.BOTTOM) and G.box(0, 1) == (F.EDGE_X, 1 - F.EDGE_X, 1, 1 + F.BOTTOM))
check("...the water's surface over the bottom one is the top one's; the bottom under the top one, the bottom one's",
      G.top_of(0, 1) == 0 and G.bottom_of(0, 0) == 1 and G.top_of(1, 0) == 0 and G.bottom_of(1, 0) == 0)
check(f"...the way from the right one to the bottom one: through the corner ({G.path((1, 0), (0, 1))})",
      G.path((1, 0), (0, 1)) == [(1, 0), (0, 0), (0, 1)] and G.path((0, 0), (0, 0)) == [(0, 0)])
check("...two with a gap between: no way", F.Grid({"A": (0, 0), "B": (2, 0)}).path((0, 0), (2, 0)) == [])
x, y = G.move(0.5, 0.5, 1.0, 0)
check(f"...a fish swims across into the next tank ({x:.2f}, {y:.2f})", 1 < x < 2 and y == 0.5)
x, y = G.move(0.5, 1.5, 1.0, 0)
check(f"...but not through the glass where there's none beyond ({x:.2f})", abs(x - (1 - F.EDGE_X)) < 1e-5)
x, y = G.move(1.5, 0.5, 0, 1.0)
check(f"...nor down through the bottom ({y:.2f})", abs(y - F.BOTTOM) < 1e-5)
x, y = G.move(0.5, 0.5, 0, 1.0)
check(f"...down into the one below ({y:.2f})", 1 < y < 1 + F.BOTTOM)
GG = F.Grid({"Den": (0, 0), "Kitchen": (1, 0), "Attic": (0, 1)}, (0.1, 0.2))
check(f"the space between screens (a tenth of one across, a fifth down): each tank further on by it "
      f"({GG.origin(1, 0)}, {GG.origin(0, 1)})", GG.origin(1, 0) == (1.1, 0) and GG.origin(0, 1) == (0, 1.2))
check("...a place in it: in the nearer tank", GG.cell_of(1.04, 0.5) == (0, 0) and GG.cell_of(1.06, 0.5) == (1, 0)
      and GG.cell_of(0.5, 1.09) == (0, 0) and GG.cell_of(0.5, 1.11) == (0, 1))
check(f"...a fish can swim half into it, where there's a tank beyond ({GG.box(0, 0)})",
      GG.box(0, 0) == (F.EDGE_X, 1.05, F.TOP, 1.1) and GG.box(1, 0)[:2] == (1.05, 2.1 - F.EDGE_X))
x, y = GG.move(0.9, 0.5, 0.3, 0)
check(f"...and swims through it into the next tank ({x:.2f})", abs(x - 1.2) < 1e-9 and GG.cell_of(x, y) == (1, 0))
x, y = GG.move(1.5, 0.5, 0, 1.0)
check(f"...but not down where there's no tank below ({y:.2f})", abs(y - F.BOTTOM) < 1e-5)
x, y = GG.move(0.5, 0.8, 0, 0.5)
check(f"...down through it into the one below ({y:.2f})", abs(y - 1.3) < 1e-9 and GG.cell_of(x, y) == (0, 1))

# ---- a fish on its own -------------------------------------------------------------------------------------------
den = Peer("Den", "den000000000", "Neon tetra", "Teal", 1)
aq = den.aquarium
spots, faces, turns = [], [], 0
for i in range(1200):                                  # (two minutes)
    aq.tick(0.1)
    f = aq.fish
    spots.append((f["x"], f["y"]))
    if faces and f["face"] != faces[-1]:
        turns += 1
    faces.append(f["face"])
check(f"a fish on its own: in its tank all the time ({sum(inside(aq.grid, *p) for p in spots)} of {len(spots)})",
      all(inside(aq.grid, *p) for p in spots) and aq.grid.cells == {"Den": (0, 0)})
xs, ys = [p[0] for p in spots], [p[1] for p in spots]
check(f"...swimming all over it ({min(xs):.2f}-{max(xs):.2f} across, {min(ys):.2f}-{max(ys):.2f} down)",
      max(xs) - min(xs) > 0.5 and max(ys) - min(ys) > 0.25)
check(f"...turning round now and then, not back and forth ({turns} turns in two minutes)", 2 <= turns <= 120 / F.TURN_AGAIN)
check(f"...its tail going ({aq.fish['wag']:.0f})", aq.fish["wag"] > 100)
check("food for a tank that isn't there: none", aq.feed("Attic") is False and not aq.food)
check("X: a pinch of food at the top of its tank", aq.feed() is True and len(aq.food) == F.FOOD_FLAKES
      and all(0 < fl["x"] < 1 and 0.04 <= fl["y"] <= 0.09 for fl in aq.food))
fed = aq.fed
for i in range(900):
    aq.tick(0.1)
    if not aq.food:
        break
check(f"...eaten, every flake ({aq.fed - fed} in {i / 10:.0f} s)", not aq.food and aq.fed - fed == F.FOOD_FLAKES)
aq.feed()
fish, aq.fish = aq.fish, None
for _ in range(400):                                   # (no fish to eat it: just the food)
    aq.sink(0.1)
    aq.clock += 0.1
floor = F.FLOOR
check(f"...with no fish to eat it: down to the bottom, and lying there ({sorted({round(fl['y'], 3) for fl in aq.food})})",
      len(aq.food) == F.FOOD_FLAKES and all(abs(fl["y"] - floor) < 1e-9 and fl["down"] is not None for fl in aq.food))
for _ in range(int(F.FOOD_STAYS * 10) + 5):
    aq.sink(0.1)
    aq.clock += 0.1
check("...then gone", not aq.food)
aq.fish = fish
aq.feed()
for _ in range(200):                                   # (on the bottom by now, with the fish kept out of it)
    aq.sink(0.1)
    aq.clock += 0.1
low, fed = 0.0, aq.fed
for i in range(300):
    aq.tick(0.1)
    low = max(low, aq.fish["y"])
    if not aq.food:
        break
check(f"...food on the bottom: a hungry fish goes down to it, and eats it all ({aq.fed - fed} in {i / 10:.0f} s, "
      f"down to {low:.2f})", not aq.food and aq.fed - fed == F.FOOD_FLAKES and F.BOTTOM < low <= F.NIBBLE)
ys = []
for _ in range(100):
    aq.tick(0.1)
    ys.append(aq.fish["y"])
check(f"...and swims up from it again, not all at once (at most {max(abs(a - b) for a, b in zip(ys, ys[1:])):.3f} "
      f"in a tenth of a second)", max(abs(a - b) for a, b in zip(ys, ys[1:])) < 0.05 and min(ys) < F.BOTTOM)
aq.call()
cx, cy = (F.EDGE_X + 1 - F.EDGE_X) / 2, (F.TOP + F.BOTTOM) / 2
check(f"A: it's called to the middle of its tank ({aq.fish['goal']})", aq.fish["goal"] == (cx, cy))
near = 9.0
for _ in range(150):
    aq.tick(0.1)
    near = min(near, math.hypot(aq.fish["x"] - cx, aq.fish["y"] - cy))
check(f"...and comes ({near:.2f} from it, nearest)", near < 0.06)

check(f"its look, as the others draw it: its light ({aq.decor()})", aq.decor() == {"light": "Day"})

# ---- swum by you: the d-pad, or a stick ---------------------------------------------------------------------------
STEER = [getattr(F, n, None) for n in ("STEER_SPEED", "STEER_KEEPS", "STEER_TURN", "STEER_REACH")]
check(f"a fish can be swum by you (the d-pad or a stick: Aquarium.steering), quicker than it cruises by itself "
      f"({STEER[0]} cells a second, {F.FISH_CRUISE} by itself)", callable(getattr(aq, "steering", None))
      and None not in STEER and STEER[0] > F.FISH_CRUISE)
if not callable(getattr(aq, "steering", None)):         # (the tank as it was: nothing to swim it with)
    aq.steering = lambda x, y: None
    F.STEER_SPEED, F.STEER_KEEPS, F.STEER_TURN, F.STEER_REACH = 0.44, 1.5, 0.5, 0.07
    aq.steered, aq.steer = None, (0.0, 0.0)
aq.food.clear()


def swum(secs, x, y, dt=0.05):
    """Swum that way for secs: [(x, y, vx, vy, face)] as it went."""
    aq.steering(x, y)
    went = []
    for _ in range(int(round(secs / dt))):
        aq.tick(dt)
        f = aq.fish
        went.append((f["x"], f["y"], f["vx"], f["vy"], f["face"]))
    return went


aq.fish.update(x=0.3, y=0.45, vx=0.0, vy=0.0, face=1, turn=0.0, goal=None, rest=5.0)
went = swum(1.0, 1, 0)
top = max(v[2] for v in went)
check(f"held right for a second: it swims right, from 0.30 to {went[-1][0]:.2f}, as fast as {top:.2f} cells a second, "
      f"and no higher or lower ({went[-1][1]:.3f})", went[-1][0] > 0.6 and abs(top - F.STEER_SPEED) < 0.02
      and abs(went[-1][1] - 0.45) < 1e-6 and all(v[4] == 1 for v in went))
went = swum(3.0, 1, 0)
check(f"...held on into the glass: it stops at the side ({went[-1][0]:.3f}), not swimming on ({went[-1][2]:.3f} "
      f"across: your others never draw it going through)", abs(went[-1][0] - (1 - F.EDGE_X)) < 1e-3
      and went[-1][2] == 0.0 and all(inside(aq.grid, v[0], v[1]) for v in went))
went = swum(F.STEER_TURN + 0.3, -1, 0)
turned = next((i for i, v in enumerate(went) if v[4] == -1), None)
check(f"the other way: it turns round soon ({None if turned is None else round((turned + 1) * 0.05, 2)} s), and swims "
      f"left ({went[-1][2]:.2f})", turned is not None and (turned + 1) * 0.05 <= 0.4 and went[-1][2] < -0.3)
went = swum(0.2, 1, 0) + swum(0.2, -1, 0) + swum(0.2, 1, 0) + swum(0.2, -1, 0)
flips = sum(1 for a, b in zip(went, went[1:]) if a[4] != b[4])
check(f"...this way and that, quickly: it doesn't spin ({flips} turns in 0.8 s: one at a time, each all the way round)",
      flips <= 2)
swum(1.5, -1, 0)
went = swum(4.0, 0, 1)
low = went[-1][1]
check(f"down: to the bottom, where the food lies, and no further ({low:.3f}), slower than across "
      f"({max(v[3] for v in went):.2f})", F.BOTTOM < low <= F.NIBBLE + 1e-6 and went[-1][3] == 0.0
      and max(v[3] for v in went) < F.STEER_SPEED)
went = swum(4.0, 0, -1)
check(f"up: to the surface ({went[-1][1]:.3f})", abs(went[-1][1] - F.TOP) < 1e-3 and went[-1][3] == 0.0)
aq.fish.update(x=0.2, y=0.5, vx=0.0, vy=0.0, face=1, turn=0.0)
went = swum(1.0, 0.3, 0)
check(f"a stick pushed a little way: slowly ({went[-1][2]:.2f} cells a second)", 0.05 < went[-1][2] < 0.2)
aq.fish.update(x=0.3, y=0.3, vx=0.0, vy=0.0, face=1, turn=0.0)
aq.steering(1, 1)
check(f"two ways at once (right and down): between them, and no faster than one ({aq.steer})",
      abs(math.hypot(*aq.steer) - 1) < 1e-9 and aq.steer[0] > 0.5 and aq.steer[1] > 0.5)
went = swum(1.0, 1, 1)
check(f"...it swims that way ({went[-1][0]:.2f}, {went[-1][1]:.2f}), no faster ({math.hypot(*went[-1][2:4]):.2f})",
      went[-1][0] > 0.45 and went[-1][1] > 0.42 and math.hypot(*went[-1][2:4]) <= F.STEER_SPEED + 1e-6)
junk = []
for bad in ((float("nan"), 1), (float("inf"), 0), ("x", None), (None, None)):
    aq.steering(*bad)
    junk.append(aq.steer)
check(f"something that's no way at all ({junk}): none", all(j == (0.0, 0.0) for j in junk))
# food: what its mouth comes to, it eats; it doesn't leave you for it
aq.food.clear()
aq.fish.update(x=0.2, y=0.5, vx=0.0, vy=0.0, face=1, turn=0.0)
aq.food.append({"id": 7, "x": 0.6, "y": 0.5, "down": aq.clock})          # (lying still, for this)
fed = aq.fed
went = swum(1.5, -1, 0)
check(f"food to its right, and you swim it left: it goes left ({went[-1][0]:.2f}), not to the food by itself (eaten: "
      f"{aq.fed - fed})", went[-1][0] <= F.EDGE_X + 1e-3 and aq.fed == fed and len(aq.food) == 1)
aq.fish.update(x=0.2, y=0.5, vx=0.0, vy=0.0, face=1, turn=0.0)
aq.steering(1, 0)
at = None
for i in range(100):
    aq.tick(0.05)
    if aq.fed > fed:
        at = aq.fish["x"] + F.MOUTH
        break
check(f"...swum to it: eaten as its mouth comes to it (its mouth at {None if at is None else round(at, 3)}, the flake "
      f"at 0.6)", at is not None and not aq.food and aq.fed == fed + 1 and 0.6 - F.STEER_REACH - 0.03 < at < 0.6)
# let go: it stays where you left it a moment, then it's its own again
aq.fish.update(x=0.5, y=0.5, vx=0.0, vy=0.0, face=1, turn=0.0)
swum(0.5, 1, 0)
went = swum(F.STEER_KEEPS - 0.1, 0, 0)
check(f"let go: it stays about where you left it for a moment ({went[0][0]:.2f} to {went[-1][0]:.2f} across, "
      f"{min(v[1] for v in went):.3f} to {max(v[1] for v in went):.3f} down), yours still",
      aq.steered is not None and abs(went[-1][0] - went[0][0]) < 0.06
      and max(v[1] for v in went) - min(v[1] for v in went) < 0.05)
went = swum(8.0, 0, 0)
check(f"...then swims on by itself ({went[0][0]:.2f}, {went[0][1]:.2f} to {went[-1][0]:.2f}, {went[-1][1]:.2f}; as "
      f"fast as {max(math.hypot(v[2], v[3]) for v in went[20:]):.2f}: cruising)", aq.steered is None
      and math.hypot(went[-1][0] - went[0][0], went[-1][1] - went[0][1]) > 0.05
      and max(math.hypot(v[2], v[3]) for v in went[20:]) <= F.FISH_CRUISE + 0.01
      and all(inside(aq.grid, v[0], v[1]) for v in went))
aq.food.append({"id": 8, "x": 0.5, "y": F.FLOOR, "down": aq.clock})
fed = aq.fed
swum(0.3, 1, 0)
went = swum(14.0, 0, 0)
check(f"...and to food again, by itself, once it's its own (eaten: {aq.fed - fed})", aq.fed == fed + 1 and not aq.food)
aq.fish.update(x=0.15, y=0.2, vx=0.0, vy=0.0, face=-1, turn=0.0)
swum(0.3, -1, 0)
aq.steering(0, 0)
aq.call()
near = 9.0
for _ in range(120):
    aq.tick(0.05)
    near = min(near, math.hypot(aq.fish["x"] - cx, aq.fish["y"] - cy))
check(f"A, just as you let go: it comes at once, not after its moment ({near:.2f} from the middle in six seconds)",
      near < 0.08)
aq.steering(0, 0)

# ---- two of them: the Den's and the Kitchen's ---------------------------------------------------------------------
kit = Peer("Kitchen", "kitchen00000", "Clownfish", "Gold", 2)
clock = [0.0]
T0 = time.time()                                       # (their clocks: this test's, as it goes on)
F.time = SF.time = types.SimpleNamespace(time=lambda: T0 + clock[0], monotonic=lambda: clock[0], sleep=time.sleep)


def run(peers, secs, dt=0.1, say=0.25, each=None):
    """peers on for secs: each fish moved on every dt; each tells the others where it is every say."""
    t, next_say = 0.0, 0.0
    while t < secs - 1e-9:
        for p in peers:
            p.aquarium.tick(dt)
        t += dt
        clock[0] += dt
        if t >= next_say:
            next_say += say
            said = [(p, p.msg()) for p in peers]
            for p in peers:
                for q, msg in said:
                    if q is not p:
                        p.fish_take(msg, clock[0])
            for p in peers:
                p.aquarium.follow(clock[0])
        if each is not None:
            each()


run([den, kit], 1)
check(f"two of them, each told where the other's fish is: one grid, the same on both ({den.aquarium.grid.cells})",
      den.aquarium.grid.cells == kit.aquarium.grid.cells == {"Den": (0, 0), "Kitchen": (1, 0)})
been = set()
pos = []


def where():
    f = den.aquarium.fish
    been.add(den.aquarium.grid.cell_of(f["x"], f["y"]))
    pos.append((f["x"], f["y"]))


run([den, kit], 240, each=where)
check(f"...the Den's fish swims into the Kitchen's tank, and back (in {sorted(been)})", been == {(0, 0), (1, 0)})
den.aquarium.call()
run([den, kit], 12)
f = den.aquarium.fish
start = den.aquarium.grid.cell_of(f["x"], f["y"])
den.aquarium.steering(1, 0)                            # (the Den's, swum right: through its side, into the Kitchen's)
drawn = []


def kitchen_draws():
    kit.aquarium.follow(clock[0])
    s = kit.aquarium.shown.get("den000000000")
    if s is not None:
        drawn.append((s[0], s[1]))


run([den, kit], 8, dt=0.05, say=0.1, each=kitchen_draws)
f = den.aquarium.fish
far = max(x for x, _ in drawn) if drawn else 0.0
check(f"the Den's fish, swum right by you from its own tank {start}: on through the side into the Kitchen's, to its "
      f"far glass ({f['x']:.3f}), where it stops; the Kitchen draws it no further than that ({far:.3f})",
      start == (0, 0) and den.aquarium.grid.cell_of(f["x"], f["y"]) == (1, 0) and abs(f["x"] - (2 - F.EDGE_X)) < 1e-3
      and f["vx"] == 0.0 and far < 2 - F.EDGE_X + 0.03)
den.aquarium.steering(0, 0)
den.aquarium.call()
run([den, kit], 15)
steps = []


def follow_each():
    kit.aquarium.follow(clock[0])
    s = kit.aquarium.shown.get("den000000000")
    if s is not None:
        steps.append((s[0], s[1]))


run([den, kit], 30, dt=0.05, say=0.25, each=follow_each)
jumps = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(steps, steps[1:])]
check(f"...the Kitchen draws the Den's fish swimming on between what it's told: smoothly, no jumps (at most "
      f"{max(jumps):.4f} a frame, a twentieth of a second)", len(steps) > 500 and max(jumps) < 0.025)
check("...and never through the glass", all(inside(den.aquarium.grid, *p) for p in pos))
seen = {who: (x, y) for x, y, _, _, _, _, who, _, _, _ in kit.aquarium.everyone()}
said = den.msg()["fish"]
check(f"...the Kitchen sees the Den's fish where the Den says it is ({seen.get('Den')}, "
      f"{said['tank']} {said['u']:.2f} {said['v']:.2f})",
      seen.get("Den") is not None and abs(seen["Den"][0] - (said["u"] + (1 if said["tank"] == "Kitchen" else 0))) < 0.15
      and abs(seen["Den"][1] - said["v"]) < 0.15)
check("...as the kind of fish it is", {q[6]: q[5] for q in kit.aquarium.everyone()}.get("Den") == "Neon tetra")
den.aquarium.food.clear(); kit.aquarium.food.clear()
fed = den.aquarium.fed + kit.aquarium.fed
check("the Den drops food in the Kitchen's tank", den.aquarium.feed("Kitchen")
      and all(1 < fl["x"] < 2 for fl in den.aquarium.food))
run([den, kit], 0.5)
theirs = [p for p in kit.aquarium.flakes() if p[2] == "Den"]
check(f"...the Kitchen has it in its water too ({len(theirs)} flakes)", len(theirs) == F.FOOD_FLAKES)
for _ in range(120):
    run([den, kit], 1)
    if not den.aquarium.food:
        break
run([den, kit], 0.5)
eaten = den.aquarium.fed + kit.aquarium.fed - fed
check(f"...all of it eaten, by the fish in either tank ({eaten} bites: the Den's fish "
      f"{den.aquarium.fed}, the Kitchen's {kit.aquarium.fed})", not den.aquarium.food and F.FOOD_FLAKES <= eaten <= 12
      and not [p for p in kit.aquarium.flakes() if p[2] == "Den"])
den.aquarium.feed("Den")
fid = den.aquarium.food[0]["id"]
msg = kit.msg()
msg["ate"] = [["Den", fid]]
den.fish_take(msg, clock[0])
den.aquarium.sink(0.1)
check("...a flake the other's fish ate: gone from the one that dropped it", fid not in [fl["id"] for fl in den.aquarium.food])
den.aquarium.food.clear()

# the grid, arranged on one: kept by the other
now = time.time()
kit.aquarium.arrange({"Den": (0, 0), "Kitchen": (0, 1)}, now, (0.0, 0.25))
run([den, kit], 0.5)
check(f"arranged on the Kitchen's, one above the other: the Den's has it too ({den.aquarium.grid.cells}, "
      f"kept: {den.kept.get('fish_grid')})", den.aquarium.grid.cells == kit.aquarium.grid.cells
      == {"Den": (0, 0), "Kitchen": (0, 1)} and den.kept.get("fish_grid", {}).get("cells") == {"Den": [0, 0],
                                                                                                "Kitchen": [0, 1]})
check(f"...and the space between them, a quarter of a screen ({den.aquarium.gap}, {den.kept['fish_grid'].get('gap')})",
      den.aquarium.gap == (0.0, 0.25) and den.aquarium.grid.gy == 0.25 and den.kept["fish_grid"]["gap"] == [0.0, 0.25])
check("...an older arrangement doesn't undo it", not den.aquarium.arrange({"Den": (0, 0), "Kitchen": (1, 0)}, now - 5))
been.clear(); pos.clear()
run([den, kit], 240, each=where)
check(f"...the Den's fish swims down into the Kitchen's tank, and up again, through the space between them (in "
      f"{sorted(been)}; {sum(1 < y < 1.25 for _, y in pos)} times in it)", been == {(0, 0), (0, 1)}
      and all(inside(den.aquarium.grid, *p) for p in pos) and any(1 < y < 1.25 for _, y in pos))

# what's checked of what another says
cut = dict(kit.msg(), id="kitchen00000")
bad = [("no id", dict(cut, id=None)), ("this one's own name", dict(cut, id="other0000000", name="Den")),
       ("another's name", dict(cut, id="other0000000"))]
for what, msg in bad:
    before = dict(den.aquarium.others)
    den.fish_take(msg, clock[0])
    check(f"another's says, with {what}: not taken", den.aquarium.others.keys() == before.keys())
odd = dict(cut, fish={"tank": "Kitchen", "u": float("nan"), "v": 0.5, "vx": 0, "vy": 0, "face": 1, "kind": "Shark"},
           decor={"plants": [[2, 0.3, 0.02, 1, "#zzzzzz", True], [0.5, 0.3, 0.02, 1, "#336633", 1]],
                  "rocks": "lots", "stone": 7, "light": "Disco"},
           food=[[1, "Den", 0.5, 0.5], ["x", "Den", 0.5, 0.5], [2, "Den", float("inf"), 0.5]] + [[3, "Den", 0.5, 0.5]] * 40,
           grid={"t": time.time() + 3600, "cells": {"Den": [0, 0], "Kitchen": [1, 0]}})
den.fish_take(json.loads(json.dumps(odd)), clock[0])
o = den.aquarium.others["kitchen00000"]
check(f"...a fish somewhere that isn't a place: no fish ({o['fish']})", o["fish"] is None)
check(f"...its look kept to what's expected ({o['decor']})", o["decor"] == {"light": "Day"})
old = dict(cut, decor={"plants": [[0.5, 0.3, 0.02, 1.0, "#336633", True]], "rocks": [[0.4, 0.05, 0.5]], "stone": 0.4,
                       "light": "Night"})
den.fish_take(json.loads(json.dumps(old)), clock[0])
check(f"...one not updated yet, with plants, rocks and bubbles: just its light "
      f"({den.aquarium.others['kitchen00000']['decor']})", den.aquarium.others["kitchen00000"]["decor"] == {"light": "Night"})
den.fish_take(json.loads(json.dumps(odd)), clock[0])
check(f"...food: the flakes that are flakes, of no more than {F.FOOD_MOST} ({len(o['food'])})",
      len(o["food"]) == F.FOOD_MOST - 2 and o["food"][0] == (1, "Den", 0.5, 0.5)
      and all(fl[0] == 3 for fl in o["food"][1:]))
check("...a grid arranged an hour from now: not taken", den.aquarium.grid.cells == {"Den": (0, 0), "Kitchen": (0, 1)}
      and den.aquarium.stored == {"Den": [0, 0], "Kitchen": [0, 1]})


F.time = SF.time = time                                # (the real clock again)


# ---- media mode ----------------------------------------------------------------------------------------------------
class FB:
    w, h = 640, 480; real_w, real_h = 640, 480; last = None
    def show(self, img): FB.last = img.copy()
    def show_part(self, img, box): FB.last = img.copy()
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB
fake = [time.monotonic()]
SF.time = types.SimpleNamespace(monotonic=lambda: fake[0], time=time.time, sleep=time.sleep)   # (the fish's clock)


def tick(secs, step=0.1):
    """Media mode's main loop, for secs: the fish moved on, what's heard put in, your others told."""
    end = fake[0] + secs
    while fake[0] < end - 1e-9:
        fake[0] += step
        m.fish_tick(fake[0])


m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
check(f"media mode: a fish of its own, by its name ({m.aquarium.kind}, {F.fish_default('Den')})",
      m.aquarium.me == "Den" and m.aquarium.kind == F.fish_default("Den") == "Neon tetra")
m.web_tab("Fish Tank")
s = m.sim_game()
check(f"Apps > Fish Tank: its page, the fish that lives on all the time ({type(s).__name__})",
      s.key == "fish" and s.aq is m.aquarium and m.on_fish_page())
check(f"...its buttons, the d-pad's first: {m.sim_hints(s)}", m.sim_hints(s) == [
    ("✚", "Swim"), ("A", "Call your fish"), ("X", "Feed"), ("START", "Options")])
tick(3)
first = (m.aquarium.fish["x"], m.aquarium.fish["y"])
tick(3)
check(f"...it swims ({first} to {m.aquarium.fish['x']:.2f}, {m.aquarium.fish['y']:.2f})",
      (m.aquarium.fish["x"], m.aquarium.fish["y"]) != first)
m.press("x")
check("X: food in", len(m.aquarium.food) == F.FOOD_FLAKES)
m.press("a")
check(f"A: called ({m.msg})", m.msg == "Here, fish!" and m.aquarium.fish["goal"] is not None)
seed, look = m.aquarium.seed, m.aquarium.decor()
m.press("y")
check("Y: nothing (it's all water: nothing to move)", m.aquarium.seed == seed and m.aquarium.decor() == look
      and m.setting("fish_seed") is None)

# the d-pad swims your fish for as long as it's held, and a stick as far as it's pushed
def held():
    return set(getattr(m, "fish_held", ()))


def steer():
    return getattr(m, "fish_steer", lambda: (0.0, 0.0))()


def swum_now():
    return getattr(m.aquarium, "steer", None)


def put(**how):
    m.aquarium.food.clear()
    m.aquarium.fish.update(dict(x=0.5, y=0.45, vx=0.0, vy=0.0, face=1, turn=0.0, goal=None, rest=30.0), **how)


check(f"its page follows the d-pad held down itself (no key repeat there: {m.holds_buttons()}), and one held down on "
      f"the web page's remote is held down here ({m.web_holds()})", m.holds_buttons() and m.web_holds())
put()
m.press("right")
tick(1.0, 0.05)
x1 = m.aquarium.fish["x"]
check(f"▶ held for a second: your fish swims right (0.50 to {x1:.2f}), {sorted(held())} held",
      held() == {"right"} and x1 > 0.8 and steer() == (1.0, 0.0))
m.press("up")
tick(0.6, 0.05)
check(f"...▲ with it: up and along the glass ({m.aquarium.fish['y']:.2f}), the two between them ({steer()})",
      held() == {"right", "up"} and m.aquarium.fish["y"] < 0.36 and abs(math.hypot(*steer()) - 1) < 1e-9)
m.release("right"); m.release("up")
tick(0.3, 0.05)
check(f"let go of: nothing held ({sorted(held())}, {steer()})", held() == set() and steer() == (0.0, 0.0)
      and swum_now() == (0.0, 0.0))
put()
m.press("left")
tick(0.3, 0.05)
m.press("start")
tick(0.3, 0.05)
x2 = m.aquarium.fish["x"]
tick(1.0, 0.05)
m.press("down")
check(f"◀ held, and START's card opened over it: the d-pad's the card's (row {m.sim_opts}), and your fish isn't swum "
      f"on ({x2:.2f} to {m.aquarium.fish['x']:.2f}; held {sorted(held())}); the remote's buttons repeat there, as in "
      f"any menu ({not m.web_holds()})", m.sim_opts == 1 and held() == set() and swum_now() == (0.0, 0.0)
      and abs(m.aquarium.fish["x"] - x2) < 0.05 and not m.web_holds())
m.press("b")
m.release("left")
check("...closed, and let go of late: nothing held", m.sim_opts is None and held() == set())
put()
m.press("right")
tick(0.3, 0.05)
m.web_tab("Clock")
tick(0.5, 0.05)
x3, fastest = m.aquarium.fish["x"], 0.0
for _ in range(20):                                    # (two seconds on: stopped where it was, then its own again)
    tick(0.1, 0.05)
    fastest = max(fastest, abs(m.aquarium.fish["vx"]))
check(f"▶ held, and another app opened (the Clock): your fish isn't swum on unseen (from {x3:.2f}, {fastest:.2f} "
      f"cells a second at the fastest in the next two seconds: no quicker than it cruises by itself; held "
      f"{sorted(held())}); the Clock's own page takes repeats as ever ({not m.holds_buttons()}), and the remote's "
      f"presses ({not m.web_holds()})", held() == set() and swum_now() == (0.0, 0.0)
      and fastest <= F.FISH_CRUISE + 0.01 and not m.holds_buttons() and not m.web_holds())
m.release("right")
m.web_tab("Fish Tank")
s = m.sim_game()
put()
m.press("left")
tick(0.2, 0.05)
m.resting = True
tick(0.3, 0.05)
check(f"◀ held, and the screen goes to rest: let go of ({sorted(held())})", held() == set()
      and swum_now() == (0.0, 0.0))
m.resting = False
m.release("left")


class Stick:
    """A controller, for the fish: its left stick (-127 to 127 each way), and whether its d-pad's apart from it."""
    def __init__(self, lx=0, ly=0, apart=True, gone=False):
        self.lx, self.ly, self.apart, self.gone = lx, ly, apart, gone

    def dpad_apart(self):
        return self.apart

    def sticks_now(self):
        if self.gone:
            raise OSError("unplugged")
        return [("lx", self.lx), ("ly", self.ly), ("rx", 0), ("ry", 99)]


stick, case, pilot = Stick(), Stick(127, 0, apart=False), types.SimpleNamespace(kind="pilot")
m.pads = types.SimpleNamespace(by_path={"a": case, "b": pilot, "c": Stick(gone=True), "d": stick})
ways = {}
for name, (lx, ly) in (("at rest (never quite in the middle)", (14, -11)), ("right over", (127, 0)),
                       ("half way right", (64, 0)), ("up and left, right over", (-127, -127))):
    stick.lx, stick.ly = lx, ly
    ways[name] = tuple(round(v, 2) for v in steer())
check(f"a controller's left stick swims it, as far as it's pushed: {ways} (a d-pad that is the stick's own axes, a GPi "
      f"Case's, is the d-pad; another of yours controlling this one sends buttons; one just unplugged: none of them)",
      ways["at rest (never quite in the middle)"] == (0.0, 0.0) and ways["right over"] == (1.0, 0.0)
      and 0.25 < ways["half way right"][0] < 0.55 and ways["half way right"][1] == 0.0
      and ways["up and left, right over"] == (-0.71, -0.71))
put()
stick.lx, stick.ly = 127, 0
tick(1.0, 0.05)
x4 = m.aquarium.fish["x"]
m.press("left")
tick(0.5, 0.05)
check(f"...pushed right for a second: your fish swims right (0.50 to {x4:.2f}); ◀ held as well: the stick's way still "
      f"({steer()})", x4 > 0.8 and steer() == (1.0, 0.0))
stick.lx = 9
tick(0.1, 0.05)
check(f"...and let go of, with ◀ still held: the d-pad's ({steer()})", steer() == (-1.0, 0.0))
m.release("left")
m.pads = None
check(f"no controllers at all: nothing ({steer()})", steer() == (0.0, 0.0))
put(rest=0.0)
# its buttons, said along the bottom: on one line that fits, the d-pad's sign a real one
gap = getattr(F, "HINTS_GAP", "     ")
line = lambda t: getattr(t, "hints_tag", lambda fs: t.tag(gap.join(f"{k} {d}" for k, d in t.hints()),   # noqa: E731
                                                              (200, 222, 236), fs))(1)
wide, narrow = line(s), line(F.FishTank(480, 560, random.Random(5)))
check(f"its buttons said along the bottom: one line that fits across the screen ({wide.width} px of 640, as far "
      f"apart as ever; {narrow.width} of 480 on a narrow one, closer together)",
      wide.width <= 640 - 12 and narrow.width <= 480 - 12
      and wide.size == s.tag(gap.join(f"{k} {d}" for k, d in s.hints()), (200, 222, 236), 1).size)
sign = s.tag("✚", (200, 222, 236), 1)
ink = [[sign.getpixel((x, y))[:3] == (200, 222, 236) for x in range(sign.width)] for y in range(sign.height)]
ys = [y for y, row in enumerate(ink) if any(row)]
xs = [x for x in range(sign.width) if any(row[x] for row in ink)]
box = (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)
mx, my = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
corners = [ink[y][x] for x in (box[0], box[2]) for y in (box[1], box[3])] if xs else [True]
check(f"...the d-pad's sign is drawn as a cross (its ink {box}: right across its middle and right down it, none in its "
      f"corners), not the empty box of a letter its typeface hasn't got", bool(xs) and box[2] - box[0] >= 6
      and all(ink[my][x] for x in range(box[0] + 1, box[2])) and all(ink[y][mx] for y in range(box[1] + 1, box[3]))
      and not any(corners))
m.dirty = True; m.flush()
shot = FB.last.convert("RGB")
shot.save(S + "/fish_page.png")


def water_in(pic, box):
    """How much of that part of a picture is the tank's water (blue), 0 to 1."""
    part = pic.crop(box)
    return sum(1 for r, gg, b in part.getdata() if b > r + 30 and b > 60) / (part.width * part.height)


whole = getattr(m, "sim_whole", lambda: False)()
check(f"the tank's the whole screen, with Full screen off as it starts (sim_full {m.setting('sim_full')}): its box "
      f"{m.sim_box()[0]}, the tank {s.w}x{s.h}", m.setting("sim_full") == "Off" and whole and m.sim_full()
      and m.sim_box() == ((0, 0, 640, 480), 0) and (s.w, s.h) == (640, 480))
parts = {"the tabs": (0, 0, 640, g.Media.HEADER),
         "its box": (g.SIM_BOX[0] + 4, g.SIM_BOX[1] + 4, g.SIM_BOX[2] - 4, 300),
         "the numbers beside it": (g.SIM_PANEL[0], g.SIM_PANEL[1], g.SIM_PANEL[2], g.SIM_PANEL[3]),
         "the buttons' ends": (0, 480 - g.Media.FOOTER, 110, 480), "...and": (530, 480 - g.Media.FOOTER, 640, 480)}
blue = {name: round(water_in(shot, box), 2) for name, box in parts.items()}
check(f"...drawn: water everywhere, where the tabs, the numbers and the buttons were too ({blue})",
      all(v > 0.9 for v in blue.values()))
m.msg = None
m.press("select")
check(f"SELECT: nothing (it's the whole screen already; Full screen's left {m.setting('sim_full')} for the other apps)",
      m.setting("sim_full") == "Off" and m.sim_full() and m.msg is None)
m.web_tab("Clock")
check(f"another app (the Clock): on its page as ever, between the bars ({m.sim_box()[0]})",
      not m.sim_full() and not getattr(m, "sim_whole", lambda: True)() and m.sim_box()[0] != (0, 0, 640, 480)
      and g.SIM_FULL in m.sim_rows(g.Clock))
m.web_tab("Fish Tank")
check("...and back: the whole screen again", m.sim_full() and m.sim_game() is s and (s.w, s.h) == (640, 480))

# how it's drawn: the water once, and each fish's pictures once (a few new ones a frame, at most), so a frame's quick
import pitato.fishlook as FL
from PIL import Image
made, real_picture = [], FL.fish_picture


def counted(kind, length, wag):
    made.append((kind, length, round(wag, 4)))
    return real_picture(kind, length, wag)


FL.fish_picture = counted
tank = F.FishTank(640, 480, random.Random(4))
a1 = tank.aq
a1.me, a1.kind = "Den", "Goldfish"
for i, kind in enumerate(F.FISH_KINDS[1:]):
    a1.others[f"p{i}"] = {"name": f"P{i}", "accent": "", "decor": {"light": "Day"}, "food": [], "ate": [],
                          "at": 0, "age": 0, "fish": {"tank": "Den", "u": 0.2 + 0.18 * i, "v": 0.25 + 0.15 * i,
                                                      "vx": 0.12, "vy": 0.0, "face": 1, "kind": kind}}
a1.tick(0.1)
pic, each, took = Image.new("RGB", (640, 480)), [], []
for i in range(60):
    before = len(made)
    a1.follow(1000 + i * 0.05)
    t0 = time.perf_counter()
    tank.draw(pic, 0, 0)
    took.append(time.perf_counter() - t0)
    each.append(len(made) - before)
    a1.tick(0.05)
FL.fish_picture = real_picture
pic.save(S + "/fish_drawn.png")
kinds = {k for k, _, _ in made}
check(f"each fish's pictures: a few new ones a frame at most ({each[:12]}...)", each[0] <= len(F.FISH_KINDS)
      and max(each[1:]) <= F.FISH_MAKE and kinds == set(F.FISH_KINDS))
tails = len({F.tail_frame(k) for k in range(F.FISH_WAGS)})   # (its tail swings across and back: the same pictures)
check(f"...each drawn once, and kept: by now, each of every kind's ({len(made)} for {len(kinds)} kinds, {tails} each)",
      len(made) == len(set(made)) == len(kinds) * tails)
took = sorted(took[-20:])
check(f"...so a frame's quick, once they're made ({took[10] * 1000:.2f} ms)", took[10] < 0.015)

# its water: shaded for the screen's colours. A GPi Case's screen has 5, 6 and 5 bits of red, green and blue, and the
# water cut down to those was plain steps (stripes with jagged edges); shaded, a patch of it's the colour in between
import numpy as np


def water_for(bits):
    try:
        pic = FL.back(640, 480, 7, "Day", 0.0, 1.0, True, "lrtb", bits)
    except TypeError:                                  # (before it was shaded: one water for every screen)
        pic = FL.back(640, 480, 7, "Day", 0.0, 1.0, True, "lrtb")
    return np.asarray(pic.convert("RGB")).astype(np.float64)[:, 8:-8]   # (but for its glass's lines, at the sides)


def patches(a):
    """A picture as its 8x8 patches' colours: what it looks like from where you sit."""
    h, w = a.shape[0] // 8 * 8, a.shape[1] // 8 * 8
    return a[:h, :w].reshape(h // 8, 8, w // 8, 8, 3).mean(axis=(1, 3))


STEPS = np.array([8, 4, 8])                            # (how far apart a 5, 6, 5 screen's colours are)
gpi, real = water_for((5, 6, 5)), water_for((8, 8, 8))
exact = float((gpi % STEPS == 0).all(axis=-1).mean())
check(f"the water for a GPi Case's screen: every colour in it one that screen has ({exact:.0%} of its pixels)",
      exact == 1.0)
cut = real // STEPS * STEPS                            # (the real colours cut down to that screen's, as it would)
off, was = float(np.abs(patches(gpi) - patches(real)).mean()), float(np.abs(patches(cut) - patches(real)).mean())
check(f"...and smooth: a patch of it is the real colour to within {off:.2f} of 255 on average (cut down, {was:.2f}: "
      f"steps)", off < 0.6 < 2.0 < was)
kinds = len({tuple(c) for c in gpi[100:108, 100:108].reshape(-1, 3).astype(int).tolist()})
check(f"...made of that screen's colours woven together (an 8x8 patch of it: {kinds} of them)", kinds >= 2)
shade = getattr(FL, "shaded", None)
fine = FL.water(320, 240, 0.0, 1.0, "Night", True, "lrtb").astype(np.float64)
check("a screen with all its colours (8 bits each): the real ones to within a level, everywhere",
      shade is not None and float(np.abs(shade(fine).astype(np.float64) - fine).max()) < 1.0
      and float((water_for((8, 8, 8)) % 1).max()) == 0.0)
FB.bpp, FB.fields = 16, [(11, 5), (5, 6), (0, 5)]      # (a GPi Case's screen: media mode tells the tank)
m.sim_game()
m.dirty = True; m.flush()
drawn = np.asarray(FB.last.convert("RGB")).astype(int)[70:400, 8:-8]
exact = float((drawn % STEPS == 0).all(axis=-1).mean())
check(f"media mode on a GPi Case's screen: the tank told its colours ({getattr(s, 'bits', None)}), its water drawn in "
      f"them ({exact:.0%} of what's drawn, the fish aside)", getattr(s, "bits", None) == (5, 6, 5) and exact > 0.93
      and getattr(m, "screen_bits", lambda: None)() == (5, 6, 5))
del FB.bpp, FB.fields
m.sim_game()
check(f"...on any other screen: all its colours ({getattr(s, 'bits', None)})", getattr(s, "bits", None) == (8, 8, 8))


def view(me, x):
    """me's tank drawn, with the Den and the Kitchen side by side, a third of a screen between them: a fish at x (or
    none)."""
    t = F.FishTank(640, 480, random.Random(5))
    q = t.aq
    q.me, q.kind = me, "Goldfish"
    q.arrange({"Den": (0, 0), "Kitchen": (1, 0)}, 1.0, (0.3, 0.0))
    q.others["o"] = {"name": "Kitchen" if me == "Den" else "Den", "accent": "", "decor": {"light": "Day"},
                     "food": [], "ate": [], "at": 0, "age": 0, "fish": None}
    q.regrid()
    q.fish = None if x is None else {"x": x, "y": 0.5, "vx": 0.0, "vy": 0.0, "face": 1, "turn": 0.0, "wag": 0.0,
                                     "goal": None, "via": None, "rest": 9.0}
    out = Image.new("RGB", (640, 480))
    t.draw(out, 0, 0)
    return out.tobytes()


den_bare, kit_bare = view("Den", None), view("Kitchen", None)
check("a fish in the space between screens: on neither", view("Den", 1.15) == den_bare and view("Kitchen", 1.15) == kit_bare)
check("...just into it: still partly on the screen it's leaving",
      view("Den", 1.02) != den_bare and view("Kitchen", 1.02) == kit_bare)
check("...nearly through: partly on the next", view("Den", 1.28) == den_bare and view("Kitchen", 1.28) != kit_bare)

# the tanks next door: their names at the edges for a few seconds once it's opened (or once they change), then gone
from PIL import ImageChops, ImageStat
side = F.FishTank(640, 480, random.Random(5))
sq = side.aq
sq.me, sq.kind = "Den", "Goldfish"
sq.arrange({"Den": (0, 0), "Kitchen": (1, 0)}, 1.0, (0.3, 0.0))
sq.others["o"] = {"name": "Kitchen", "accent": "", "decor": {"light": "Day"}, "food": [], "ate": [], "at": 0, "age": 0,
                  "fish": None}
sq.regrid()
sq.fish = None


def side_name(on=0.0, word="Kitchen →", where="right", away=0.0):
    """How much of a name at the edge is drawn, after on more seconds on the screen (a frame every second and a half,
    at least), or away seconds off it: its pixels' difference from the water there, all added up."""
    side.looked -= away
    while on > 0:
        side.looked -= min(on, 1.5)
        side.update(0.05)
        on -= 1.5
    side.update(0.05)
    out = Image.new("RGB", (640, 480))
    side.draw(out, 0, 0)
    tag = side.tag(word, (200, 222, 236), 1)
    x0 = 640 - tag.width - 6 if where == "right" else (640 - tag.width) // 2
    y0 = int(480 * 0.42) if where == "right" else 480 - tag.height - 6
    box = (x0, y0, x0 + tag.width, y0 + tag.height)
    water = side.back(1).convert("RGB").crop(box)
    return sum(ImageStat.Stat(ImageChops.difference(out.crop(box), water)).sum)


full = side_name()
check(f"the tank next door: its name at the edge it's through, at first ({full:.0f})", full > 1000)
check("...a few seconds on, still", abs(side_name(1.5) - full) < 1 and abs(side_name(1.5) - full) < 1)
fading = side_name(F.SIDES_SECS - 3.0 - F.SIDES_FADE / 2)
check(f"...then fading away ({fading / full:.0%} of it)", 0.2 * full < fading < 0.8 * full)
gone = side_name(1.0)
check(f"...then gone: just the water there ({gone:.0f})", gone == 0)
check("...and it stays gone", side_name(1.5) == 0 and side_name(1.5) == 0)
check(f"...on the screen a while longer: still gone ({side_name(F.SIDES_SECS * 2):.0f})", side_name(0.5) == 0)
check("...opened again (a while on another page): there again", abs(side_name(away=F.SIDES_AWAY + 5) - full) < 1)
side_name(F.SIDES_SECS + 1)
check("...gone again", side_name() == 0)
sq.arrange({"Den": (0, 0), "Kitchen": (0, 1)}, 2.0, (0.0, 0.3))
sq.regrid()
below = side_name(0.1, "↓ Kitchen", "below")
check(f"...gone, and the tanks moved round (the Kitchen's below now): its name at the bottom, for a while again "
      f"({below:.0f})", below > 1000)
check("...then gone again", side_name(F.SIDES_SECS + 1, "↓ Kitchen", "below") == 0)

# its buttons: said along the bottom for a few seconds as it opens (the tank's the whole screen, and nothing else on it
# says them), then gone
GAP = getattr(F, "HINTS_GAP", "     ")


def new_tank(below=False, w=640, h=480):
    t = F.FishTank(w, h, random.Random(5))
    t.aq.me, t.aq.kind, t.aq.fish = "Den", "Goldfish", None
    if below:
        t.aq.arrange({"Den": (0, 0), "Kitchen": (0, 1)}, 1.0, (0.0, 0.3))
        t.aq.others["o"] = {"name": "Kitchen", "accent": "", "decor": {"light": "Day"}, "food": [], "ate": [], "at": 0,
                            "age": 0, "fish": None}
        t.aq.regrid()
    return t


def said(t, on=0.0, away=0.0, word=None, up=0):
    """How much of its buttons' words (or of word) is drawn along the bottom, up higher than the very bottom, after
    on more seconds on the screen, or away seconds off it: its pixels' difference from the water there, added up."""
    word = GAP.join(f"{k} {v}" for k, v in t.hints()) if word is None else word
    t.looked -= away
    while on > 0:
        t.looked -= min(on, 1.5)
        t.update(0.05)
        on -= 1.5
    t.update(0.05)
    out = Image.new("RGB", (t.w, t.h))
    t.draw(out, 0, 0)
    tag = t.tag(word, (200, 222, 236), 1)
    x0, y0 = (t.w - tag.width) // 2, t.h - tag.height - 6 - up
    box = (x0, y0, x0 + tag.width, y0 + tag.height)
    return sum(ImageStat.Stat(ImageChops.difference(out.crop(box), t.back(1).convert("RGB").crop(box))).sum)


hint = new_tank()
words = GAP.join(f"{k} {v}" for k, v in hint.hints())
there = said(hint)
check(f"its buttons, said along the bottom as it opens ({words!r}: {there:.0f})",
      there > 3000 and words.split(GAP) == ["✚ Swim", "A Call your fish", "X Feed", "START Options"])
check("...a few seconds on, still", abs(said(hint, 1.5) - there) < 1 and abs(said(hint, 1.5) - there) < 1)
fading = said(hint, F.SIDES_SECS - 3.0 - F.SIDES_FADE / 2)
check(f"...then fading away ({fading / max(there, 1):.0%} of it)", 0.2 * there < fading < 0.8 * there)
check(f"...then gone: just the water there ({said(hint, 1.0):.0f}), and it stays gone",
      said(hint) == 0 and said(hint, 1.5) == 0 and said(hint, F.SIDES_SECS * 2) == 0)
check("...opened again (a while on another page, or its options): said again",
      abs(said(hint, away=F.SIDES_AWAY + 5) - there) < 1)
low = new_tank(below=True)
tag_h = low.tag(words, (200, 222, 236), 1).height
check(f"a tank below, as it opens: its name above the buttons' words, not under them "
      f"({said(low, word='↓ Kitchen', up=tag_h + 6):.0f}), the words in their place ({said(low):.0f})",
      said(low, word="↓ Kitchen", up=tag_h + 6) > 1000 and said(low) > 3000)
check("...both gone a few seconds on, the name where it always is if the tanks move round after",
      said(low, F.SIDES_SECS + 1) == 0 and said(low, word="↓ Kitchen", up=tag_h + 6) == 0)
boxed = new_tank(w=436, h=342)
boxed.whole = False                                    # (a world in a box: its page says its buttons along the bottom)
check("a tank in a box on a page (as a world can be): no words in it", said(boxed) == 0)
m.press("start")
rows = [k for k, _, _, _ in m.sim_rows(type(s))]
check(f"START: its options: the fish and the light (no Full screen: it always is) ({rows})",
      rows == ["kind", "light"])
m.press("right")
tick(0.1)
check(f"...another fish, kept ({m.aquarium.kind}, {m.setting('sim_fish_kind')})",
      m.aquarium.kind == F.FISH_KINDS[0] == m.setting("sim_fish_kind"))
m.press("down"); m.press("right")
tick(0.1)
check(f"...the light: Night ({m.aquarium.light})", m.aquarium.light == "Night" and m.aquarium.decor()["light"] == "Night")
m.press("left")
m.press("b")
tick(0.1)

# telling your others, and hearing them
ear = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
ear.bind(("127.0.0.1", 0)); ear.settimeout(0.5)
SF.CAM_BEACON = ear.getsockname()[1]                   # (the beacons' port: one of this test's own)


def heard_all(wait=0.5):
    """What this one's told your others since last asked (straight to each: here, on the beacons' port)."""
    out = []
    ear.settimeout(wait)
    try:
        while True:
            out.append(json.loads(ear.recv(8192).decode()))
            ear.settimeout(0.05)
    except (socket.timeout, OSError):
        pass
    return out


m.fish_said = 0.0
tick(0.1)
check("none of yours on: nobody told", heard_all() == [])
port = 9
m.pie.hear("127.0.0.1", {"pietato": 1, "id": "kitchen00000", "port": port, "host": "Kitchen", "accent": "Gold"})
m.fish_said = 0.0
tick(0.1)
got = heard_all()
told = got[-1] if got else {}
check(f"the Kitchen's Pietato on: told, straight to it ({len(json.dumps(told))} bytes: "
      f"{sorted(told)})", len(got) == 1 and told.get("fishtank") == 1 and told.get("id") == m.share_id
      and told.get("name") == "Den" and told["fish"]["tank"] == "Den" and told["fish"]["kind"] == m.aquarium.kind
      and told["w"] is True and told["decor"] == {"light": "Day"}
      and len(json.dumps(told)) < 4000)
tick(1, 0.04)                                    # (25 turns a second: told every third, a tenth of a second or more
n = len(heard_all())                             #  since the last. A turn every tenth exactly was told every one or
check(f"...while its Fish Tank is on the screen: several times a second ({n} in a second)", 7 <= n <= 9)   # every other,
                                                 #  by how the clock's figures rounded: by how long the machine was up)
m.go_home()
m.fish_web_at = -1e9
tick(4)
n = len(heard_all())
check(f"...when nobody's watching: now and then ({n} in four seconds)", 1 <= n <= 3)
kit = Peer("Kitchen", "kitchen00000", "Clownfish", "Gold", 2)
kit.aquarium.tick(0.1)
m.camera.heard("10.0.0.99", json.dumps(kit.msg()).encode())
tick(0.1)
check("another's fish from somewhere that isn't one of yours: not heard", not m.aquarium.others)
m.camera.heard("127.0.0.1", json.dumps(kit.msg(watched=True)).encode())
tick(0.1)
check(f"...from the Kitchen's: heard, and its tank joins this one ({m.aquarium.grid.cells})",
      m.aquarium.grid.cells == {"Den": (0, 0), "Kitchen": (1, 0)})
check("...the Kitchen's being watched: so is this one now", m.fish_watched(fake[0]))
m.aquarium.fish.update(x=1.5, y=0.5, goal=None, via=None)      # (in the Kitchen's tank, for now)
tick(4.9)
check(f"the Kitchen not heard for a while: its tank's gone ({m.aquarium.grid.cells})",
      m.aquarium.grid.cells == {"Den": (0, 0)} and not m.aquarium.others)
check(f"...and the Den's fish, in it then, is home ({m.aquarium.fish['x']:.2f}, {m.aquarium.fish['y']:.2f})",
      inside(m.aquarium.grid, m.aquarium.fish["x"], m.aquarium.fish["y"]))
heard_all()
m.set_setting("share", "Off")
m.camera.heard("127.0.0.1", json.dumps(kit.msg()).encode())
m.fish_said = 0.0
tick(0.1)
check("sharing off: nothing heard, nobody told", not m.aquarium.others and heard_all() == [])
m.set_setting("share", "On")

# the web page's (the control server's thread asks; what the main loop made)
m.camera.heard("127.0.0.1", json.dumps(kit.msg()).encode())
tick(0.1)
web = m.web_fish()
check(f"the web page's Fish Tank: every tank, with its colour ({[(t['name'], t['c'], t['r'], t['colour']) for t in web['tanks']]})",
      [(t["name"], t["c"], t["r"], t["me"]) for t in web["tanks"]] == [("Den", 0, 0, True), ("Kitchen", 1, 0, False)]
      and web["tanks"][0]["colour"] == SF.hex_colour(dict(SF.ACCENTS)["Teal"])
      and web["tanks"][1]["colour"] == SF.hex_colour(dict(SF.ACCENTS)["Gold"]))
check(f"...every fish ({[(f['name'], f['kind']) for f in web['fish']]})",
      sorted((f["name"], f["kind"]) for f in web["fish"]) == [("Den", m.aquarium.kind), ("Kitchen", "Clownfish")]
      and web["cols"] == 2 and web["rows"] == 1 and web["sharing"] is True)
check("...and someone's watching now: the others told so", m.fish_watched(fake[0]))
pic = m.web_fish_pic("Clownfish", "3", "96")
im = Image.open(io.BytesIO(pic)) if pic else None
check(f"...a fish's picture: a PNG, facing right ({im and im.size})", im is not None and im.mode == "RGBA"
      and im.width >= 96 and m.web_fish_pic("Clownfish", "3", "96") is pic)
check("...not one of the fish: none", m.web_fish_pic("Shark", "0", "96") is None and m.web_fish_pic("Betta", "x", "96") is None)
r = m.web_command({"cmd": "fishfeed", "tank": "Kitchen"})
check(f"...food dropped in the Kitchen's tank ({r})", r == {"ok": True} and len(m.aquarium.food) >= F.FOOD_FLAKES
      and all(1 < fl["x"] < 2 for fl in m.aquarium.food[-F.FOOD_FLAKES:]))
r = m.web_command({"cmd": "fishfeed", "tank": "Attic"})
check(f"...in one that isn't there: said ({r})", "isn't there" in r.get("error", ""))
r = m.web_command({"cmd": "fishgrid", "cells": {"Den": [1, 0], "Kitchen": [0, 0]}})
check(f"...the tanks arranged: side by side, the Kitchen first ({r}, {m.aquarium.grid.cells})",
      r == {"ok": True} and m.aquarium.grid.cells == {"Den": (1, 0), "Kitchen": (0, 0)}
      and m.setting("fish_grid")["cells"] == {"Den": [1, 0], "Kitchen": [0, 0]})
tick(0.1)
told = heard_all()
check("...and the Kitchen's told at once", told and told[-1]["grid"]["cells"] == {"Den": [1, 0], "Kitchen": [0, 0]})
for bad in ({"Den": [0, 0.5]}, {"Den": [True, 0]}, ["Den"], {"Den": [0, 99]}):
    r = m.web_command({"cmd": "fishgrid", "cells": bad})
    if "isn't a grid" not in r.get("error", ""):
        check(f"...{bad}: not a grid ({r})", False)
check("...what isn't a grid: said, the grid as it was", m.aquarium.grid.cells == {"Den": (1, 0), "Kitchen": (0, 0)})
m2 = g.Media()
check(f"...kept for next time ({m2.aquarium.stored})", m2.aquarium.stored == {"Den": [1, 0], "Kitchen": [0, 0]}
      and m2.aquarium.seed == m.aquarium.seed)


SF.time = time                                         # (the real clock again, for the real main loop)


# ---- the web page, in a real browser ------------------------------------------------------------------------------
class UI:
    def write(self, *a): pass
    def syn(self): pass


m3 = g.Media(); m3.enter()
control = g.Control()
server = g.serve_control(m3, control, port=0, key="k" * 32)
done = threading.Event()
errors = []


def loop():
    try:
        g.run(UI(), m3, control, stop=done.is_set)
    except Exception as ex:
        import traceback; traceback.print_exc(); errors.append(ex)


threading.Thread(target=loop, daemon=True).start()
time.sleep(0.4)
m3.pie.hear("127.0.0.1", {"pietato": 1, "id": "kitchen00000", "port": port, "host": "Kitchen", "accent": "Gold"})
m3.pie.hear("127.0.0.1", {"pietato": 1, "id": "bedroom00000", "port": port + 1, "host": "Bedroom", "accent": "Pink"})
others = [Peer("Kitchen", "kitchen00000", "Clownfish", "Gold", 3), Peer("Bedroom", "bedroom00000", "Betta", "Pink", 5)]


def peers():
    """The Kitchen's and the Bedroom's Pietatos: their fish, told to this one (by its beacons' listener) and each
    other, and this one's heard (on the beacons' port, as its main loop tells it)."""
    while not done.is_set():
        now = time.monotonic()
        for o in others:
            o.aquarium.tick(0.1)
        for msg in heard_all(0.02):
            for o in others:
                o.fish_take(msg, now)
        for o in others:
            for p in others:
                if p is not o:
                    o.fish_take(p.msg(), now)
            m3.camera.heard("127.0.0.1", json.dumps(o.msg(watched=True)).encode())
        time.sleep(0.1)


threading.Thread(target=peers, daemon=True).start()
check("this one and two more: one grid of three", until(lambda: len(m3.aquarium.grid.cells) == 3))
import logging; logging.getLogger("werkzeug").setLevel(logging.ERROR)
sys.path.append(ROOT + "/pitato")
import webui
webui.HOME = H; webui.STATIC = S + "/static"; os.makedirs(webui.STATIC + "/fonts")
for f in os.listdir(ROOT + "/static/fonts"):
    shutil.copy(ROOT + "/static/fonts/" + f, webui.STATIC + "/fonts/")
webui.FONTS_DIR = webui.STATIC + "/fonts"
open(S + "/control-key", "w").write("k" * 32)
webui.STATE_FILE = g.STATE_FILE; webui.NET_ROOT = g.NET_ROOT
webui.CONTROL = ("127.0.0.1", server.server_address[1]); webui.CONTROL_KEY = S + "/control-key"
client = webui.app.test_client()
r = client.get("/api/pi/fish")
check(f"the page's Fish Tank: only the page asks for it ({r.status_code})", r.status_code == 403)
r = client.get("/api/pi/fish", headers={"X-Pitato-Page": "1"})
check(f"...the page: the grid ({r.status_code}, {[t['name'] for t in (r.get_json() or {}).get('tanks', [])]})",
      r.status_code == 200 and len(r.get_json()["tanks"]) == 3)
r = client.get("/api/pi/fishpic?name=Betta&id=2&size=96")
check(f"...a fish's picture loads without asking that way, and is kept ({r.status_code}, {r.mimetype}, "
      f"{r.headers.get('Cache-Control')})", r.status_code == 200 and r.mimetype == "image/png"
      and "max-age" in r.headers.get("Cache-Control", ""))
r = client.post("/api/pi/fishgrid", json={"cells": {"Den": [0, 0], "Bedroom": [1, 0], "Kitchen": [0, 1]}},
                headers={"X-Pitato-Page": "1"})
check(f"...arranged from the page: an L ({r.get_json()})", r.status_code == 200
      and until(lambda: m3.aquarium.grid.cells == {"Den": (0, 0), "Bedroom": (1, 0), "Kitchen": (0, 1)}))
check("...the others have it too", until(lambda: all(o.aquarium.grid.cells == m3.aquarium.grid.cells for o in others)))
PORT = 5469
threading.Thread(target=lambda: webui.app.run(host="127.0.0.1", port=PORT, threaded=True), daemon=True).start()
time.sleep(1)
from playwright.async_api import async_playwright


async def page():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 860})
        oops = []
        pg.on("pageerror", lambda e: oops.append(str(e)))
        await pg.goto(f"http://127.0.0.1:{PORT}/#library")
        await pg.wait_for_selector(".ltab", timeout=10000)
        await pg.click(".ltab:has-text('Fish Tank')")
        await pg.wait_for_selector(".ft-stage canvas", timeout=5000)
        await pg.wait_for_function("FT.data && FT.data.tanks.length === 3", timeout=5000)
        await asyncio.sleep(1.5)
        await pg.screenshot(path=S + "/fish_web.png")
        info = await pg.evaluate("""(() => {
          const c = FT.cv, x = c.getContext("2d"), w = c.width, h = c.height;
          const water = (c0, r0) => {     // (of 25 points in a cell, above its sand: how many are water)
            let n = 0;
            for (let i = 0; i < 5; i++) for (let j = 0; j < 5; j++) {
              const p = x.getImageData(Math.floor((c0 + 0.1 + 0.2 * i) * w / 2), Math.floor((r0 + 0.15 + 0.15 * j) * h / 2), 1, 1).data;
              if (p[3] === 255 && p[2] > p[0] + 30) n++;
            }
            return n;
          };
          const none = x.getImageData(Math.floor(0.75 * w), Math.floor(0.75 * h), 1, 1).data[3];
          return {w, h, hint: FT.hint.textContent, sub: FT.sub.textContent, den: water(0, 0), bed: water(1, 0),
                  kit: water(0, 1), none, pics: Object.values(FT.pics).filter((i) => i.complete && i.naturalWidth).length};
        })()""")
        check(f"the page: the grid drawn, {info['w']} x {info['h']} ({info['sub']}; {info['hint']})",
              info["sub"] == "3 tanks, joined up" and info["hint"] == "Tap a tank to feed it."
              and abs(info["w"] / info["h"] - 4 / 3) < 0.02)
        check(f"...water in each tank ({info['den']}, {info['bed']}, {info['kit']} of 25 points), nothing where there's "
              f"none ({info['none']})", min(info["den"], info["bed"], info["kit"]) >= 20 and info["none"] == 0)
        check(f"...the fish, from the Pi's pictures of them ({info['pics']})", info["pics"] >= 2)
        food = len(m3.aquarium.food)
        cv = await pg.eval_on_selector(".ft-stage canvas", "c => { const b = c.getBoundingClientRect(); "
                                                           "return [b.left, b.top, b.width, b.height]; }")
        await pg.mouse.click(cv[0] + cv[2] * 0.75, cv[1] + cv[3] * 0.2)
        fed = await asyncio.to_thread(until, lambda: len(m3.aquarium.food) >= food + F.FOOD_FLAKES)
        await asyncio.sleep(0.3)
        check(f"...a tap on the Bedroom's tank: food in it ({await pg.text_content('#toast')})", fed
              and await pg.text_content("#toast") == "Food in Bedroom's tank")
        await pg.click(".ft-bar button")
        await asyncio.sleep(0.3)
        lay = await pg.evaluate("ftLayout()")
        check(f"Arrange: the tanks as tiles, a place free all round ({lay}; {await pg.text_content('.ft-hint')})",
              await pg.text_content(".ft-bar button") == "Done" and (lay["cols"], lay["rows"], lay["off"]) == (4, 4, 1))
        await pg.screenshot(path=S + "/fish_web_arrange.png")

        async def spot(c, r):
            """The middle of place (c, r) of Arrange's, on the page."""
            box = await pg.eval_on_selector(".ft-stage canvas", "c => { const b = c.getBoundingClientRect(); "
                                                                "return [b.left, b.top, b.width, b.height]; }")
            lay = await pg.evaluate("ftLayout()")
            return box[0] + box[2] / lay["cols"] * (c + 0.5), box[1] + box[3] / lay["rows"] * (r + 0.5)

        sx, sy = await spot(2, 1)                                # (the Bedroom: (1, 0), one place in)
        tx, ty = await spot(1, 3)                                # (under the Kitchen)
        await pg.mouse.move(sx, sy)
        await pg.mouse.down()
        for k in range(1, 11):
            await pg.mouse.move(sx + (tx - sx) * k / 10, sy + (ty - sy) * k / 10)
            await asyncio.sleep(0.02)
        await pg.mouse.up()
        col = {"Den": (0, 0), "Kitchen": (0, 1), "Bedroom": (0, 2)}
        check(f"...the Bedroom's dragged under the Kitchen's: one column ({m3.aquarium.grid.cells})",
              await asyncio.to_thread(until, lambda: m3.aquarium.grid.cells == col))
        check("...kept, and the others have it too", m3.setting("fish_grid")["cells"] == {k: list(v) for k, v in col.items()}
              and await asyncio.to_thread(until, lambda: all(o.aquarium.grid.cells == col for o in others)))
        await asyncio.sleep(0.3)
        sx, sy = await spot(1, 1)                                # (the Den onto the Kitchen: they swap)
        tx, ty = await spot(1, 2)
        await pg.mouse.move(sx, sy)
        await pg.mouse.down()
        await pg.mouse.move(tx, ty, steps=8)
        await pg.mouse.up()
        swap = {"Kitchen": (0, 0), "Den": (0, 1), "Bedroom": (0, 2)}
        check(f"...one dropped on another: they swap ({m3.aquarium.grid.cells})",
              await asyncio.to_thread(until, lambda: m3.aquarium.grid.cells == swap))
        await pg.click(".ft-bar button")
        await pg.wait_for_function("FT.data && FT.data.rows === 3 && FT.data.cols === 1", timeout=5000)
        await asyncio.sleep(1.0)
        await pg.screenshot(path=S + "/fish_web_column.png")
        tall = await pg.evaluate("[FT.cv.width, FT.cv.height]")
        check(f"Done: the column drawn ({tall})", abs(tall[1] / tall[0] - 3 * 3 / 4) < 0.05)
        await pg.click(".ft-bar button")
        await asyncio.sleep(0.3)
        shown = await pg.evaluate("!FT.gaps.hidden")
        await pg.evaluate("""(v) => { const r = document.querySelector(".ft-gap input[data-i='1']");
                                      r.value = v; r.dispatchEvent(new Event("input")); }""", "20")
        got = await asyncio.to_thread(until, lambda: m3.aquarium.gap == (0.0, 0.2))
        check(f"Arrange's Space between screens: down, a fifth of a screen ({shown}; {m3.aquarium.gap})", shown
              and got and m3.setting("fish_grid")["gap"] == [0.0, 0.2])
        check("...the others have it too", await asyncio.to_thread(
            until, lambda: all(o.aquarium.gap == (0.0, 0.2) for o in others)))
        await asyncio.sleep(0.4)
        await pg.screenshot(path=S + "/fish_web_gaps_arrange.png")
        await pg.click(".ft-bar button")
        await pg.wait_for_function("FT.data && FT.data.gap && FT.data.gap[1] === 0.2", timeout=5000)
        await asyncio.sleep(1.0)
        await pg.screenshot(path=S + "/fish_web_gaps.png")
        tall = await pg.evaluate("[FT.cv.width, FT.cv.height]")
        empty = await pg.evaluate("""(() => { const c = FT.cv, x = c.getContext("2d");
          return x.getImageData(Math.floor(c.width / 2), Math.floor(c.height * 1.1 / 3.4), 1, 1).data[3]; })()""")
        check(f"...drawn with it between them, nothing there ({tall}, {empty})",
              abs(tall[1] / tall[0] - 3.4 * 3 / 4) < 0.05 and empty == 0)
        ph = await b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                              has_touch=True)
        await ph.goto(f"http://127.0.0.1:{PORT}/#library")
        await ph.wait_for_selector(".ltab", timeout=10000)
        await ph.click(".ltab:has-text('Fish Tank')")
        await ph.wait_for_function("FT.data && FT.data.tanks.length === 3", timeout=5000)
        await asyncio.sleep(1.0)
        await ph.screenshot(path=S + "/fish_web_phone.png")
        check("...a phone: no sideways scrolling", await ph.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        check(f"...nothing went wrong on the page ({oops})", not oops)
        await b.close()


asyncio.run(page())
done.set()
check("the loop ran without trouble", not errors)
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
