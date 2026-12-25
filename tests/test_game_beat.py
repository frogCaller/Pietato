"""Rhythm Survivor on Now playing (beatgame.py). The floor on its own: the screen's size whatever it is (drawn at a
part of it on a big one); zombies in waves on the strong beats, never two waves running, never more than GAME_MOST,
cleared as it goes; notes thrown on the other beats, each its own colour, in the air over the next beat and landing
on the one after; the zombies plain balls in soft colours (no eyes, no arms), glowing brighter on the beat, the
notes too; a zombie that gets to the dancer cleared all the same; nothing moving while paused; a station's beats
found in its bars; a note whose zombie's gone landing all the same; the d-pad walking the dancer on across a floor
with no end (it stays in the middle, the floor going the other way, its tiles round and round), zombies left far
behind gone, waves from ahead; A held down throwing note after note. Then in media mode: SELECT goes round the lofi
art, Rhythm Survivor and back (kept for next time); on a Pi Zero 2 W or a Pi 3 just the lofi art and back, and
Rhythm Survivor kept from before not shown there; the whole screen the floor, what's playing at its top, how far
through along its foot (not how many are cleared); its beats the ear's; GAME_FPS frames a second (Now playing's bars
not drawn meanwhile, its ear kept), but no more than two thirds of the time spent drawing them; none while it's
paused (the screen free to rest then); a station's too; none off Now playing. The zombies keep their distance from
the dancer (KEEP), slowing as they come, and come at a steady pace, not quicker on the beat. A there throws a note
at the nearest ball (the next nearest, if a note's on its way to that), there and then, and while it's held, note
after note; with none, up into the air; not while paused (X pauses there); A and X as ever off Rhythm Survivor. The
zombies come slower than they used to on average."""
import collections, io, math, os, shutil, sys, threading, types
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import numpy as np
import pietato_all as g
from pitato import beatgame as BG

S = SP + "/tgame"
shutil.rmtree(S, ignore_errors=True); os.makedirs(S + "/home/u/Music")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.home_dir = lambda: S + "/home/u"
g.wifi_quality = lambda: 62.0
g.cpu_temp = lambda: 48.0
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


SPB = 60 / 124                                         # (a song at 124 a minute)
ACC = (96, 170, 228)                                   # (an accent with no red in it: none of the old red eyes)


def bars_at(t):
    ph = (t % SPB) / SPB
    return [max(0.0, 0.9 * math.exp(-ph * 5) - k * 0.02) for k in range(32)]


def zombie(x, y, hue=4, r=13.0, sp=0.0, born=-5.0):
    return {"x": x, "y": y, "r": r, "hp": 1, "k": "walk", "hit": 0.0, "a": 0.0, "ph": 0.0, "born": born, "sp": sp,
            "marked": 0, "hue": hue}


# ---- the floor on its own -----------------------------------------------------------------------------------
game = BG.BeatGame("/m/song.mp3", seed=5)
fits = {}
for W, H in ((640, 480), (800, 480), (1280, 720), (1920, 1080), (480, 640), (720, 720)):
    img = game.frame(W, H, 1.0, (), False, ACC)
    w, h, k = BG.game_size(W, H)
    fits[(W, H)] = (img.size == (W, H) and img.mode == "RGB" and min(w, h) < 2 * BG.GAME_LINES and w * k >= W
                    and h * k >= H, (w, h, k))
check(f"the screen's size whatever it is, drawn at a part of it on a big one ({[v[1] for v in fits.values()]})",
      all(v[0] for v in fits.values()) and fits[(1920, 1080)][1][2] == 3 and fits[(640, 480)][1][2] == 1)

game = BG.BeatGame("/m/song.mp3", seed=7)
acted, most, thrown, landed, hues, volleys, nearest = [], 0, {}, [], set(), [], 1e9
air = {}
nb = 0
for f in range(40 * 15):
    t = f / 15
    while nb * SPB <= t:
        n_was = len(game.notes)
        game.beat(nb * SPB, 0.9 if nb % 2 == 0 else 0.4, t)
        if game.size is not None:
            acted.append(game.last)
        fresh = game.notes[n_was:]
        if fresh:
            volleys.append([b["hue"] for b in fresh])
        for b in fresh:
            thrown[id(b)] = nb * SPB
            air[id(b)] = b
        nb += 1
    game.frame(640, 480, t, bars_at(t), False, ACC, progress=min(1.0, t / 60))
    most = max(most, len(game.zombies))
    hues |= {z["hue"] for z in game.zombies}
    nearest = min([nearest] + [math.hypot(z["x"] - 320, z["y"] - 240) - z["r"] for z in game.zombies])
    now_in = {id(b) for b in game.notes}
    for key in [k for k in air if k not in now_in]:
        landed.append((thrown[key], t))
        del air[key]
spawns = acted.count("spawn")
twice = any(a == b == "spawn" for a, b in zip(acted, acted[1:]))
check(f"zombies come in waves on the strong beats ({spawns} of {len(acted)} beats), never two waves running",
      len(acted) > 70 and 0.3 * len(acted) < spawns <= 0.5 * len(acted) + 1 and not twice)
check(f"never more than {BG.GAME_MOST} on the floor ({most}: fewer than there were, 50); cleared as it goes "
      f"({game.kills} in 40 s)", 0 < most <= BG.GAME_MOST <= 30 and game.kills > 40)
check(f"...none nearer the dancer than {BG.KEEP} px (the nearest's edge {nearest:.1f} px from it)",
      BG.KEEP - 2 <= nearest < BG.KEEP + 30)
late = [round(land - (at + 2 * SPB), 3) for at, land in landed if at > 5]
check(f"notes thrown on the other beats land {BG.NOTE_BEATS} beats on, so in the air over the next one "
      f"({len(late)} landed, {min(late, default=0)} to {max(late, default=0)} s after that beat)",
      len(late) > 40 and all(0 <= x < 1 / 15 + 0.002 for x in late))
mixed = [v for v in volleys if len(v) > 1]
check(f"each note its own colour ({len(mixed)} throws of two or more, their colours all different)",
      mixed and all(len(set(v)) == min(len(v), len(BG.NOTE_HUES)) for v in mixed)
      and all(0 <= h < len(BG.NOTE_HUES) for v in volleys for h in v))
check(f"the zombies in soft colours, many of them ({len(hues)} of {len(BG.PASTELS)})",
      len(hues) >= 5 and all(0 <= h < len(BG.PASTELS) for h in hues)
      and all(min(c) >= 160 for c in BG.PASTELS))

dancer = BG.BeatGame("/m/dance.mp3", seed=1)
dancer.fit(640, 480)
dancer.spb, dancer.beat_at, dancer.pose = SPB, 10.0, 1


def pose_at(t):
    """Where the dancer is in its dance (its pose, round the four, and how high it's hopped) at t."""
    frm, to, k, hop = dancer.moves(t)
    return frm + k * ((to - frm) % 4), hop


steps, hops, was = [], [], pose_at(9.95)
for f in range(1, int((SPB + 0.1) * 20) + 1):
    now_at = pose_at(9.95 + f / 20)
    steps.append(abs(now_at[0] - was[0]))
    hops.append(abs(now_at[1] - was[1]))
    was = now_at
check(f"the dancer at twenty frames a second, a beat: moving into its next pose over several of them, not one (at "
      f"most {max(steps):.2f} of the way a frame), hopping up and down again ({max(hops):.1f} px a frame at most), "
      f"there after a fifth of a second", max(steps) <= 0.35 and max(hops) <= 3.0
      and pose_at(10.0 + BG.SWING + 0.01)[0] == 1.0 and 0.18 <= BG.SWING <= 0.3)
dancer.face, dancer.t = -1, 0.0
turned = []
for f in range(1, 12):
    dancer.step(f / 20)
    turned.append(dancer.facing)
check(f"...turning round to face the other way over a few frames, not flipping ({[round(v, 2) for v in turned]})",
      all(abs(b - a) <= 0.35 for a, b in zip([1.0] + turned, turned)) and turned[-1] == -1.0 and turned[0] > 0.5)

one = BG.BeatGame("/m/one.mp3", seed=1)
one.frame(640, 480, 10.0, (), True, ACC)
one.beat_at = 10.0 - 0.45
empty = np.asarray(one.frame(640, 480, 10.0, (), True, ACC)).astype(int)
one.zombies = [zombie(480.0, 240.0)]
off = np.asarray(one.frame(640, 480, 10.0, (), True, ACC)).astype(int)
one.beat_at = 10.0 - 0.01
on = np.asarray(one.frame(640, 480, 10.0, (), True, ACC)).astype(int)
ys, xs = np.mgrid[0:480, 0:640]
d = np.hypot(xs - 480, ys - 240)
inside = off[d < 13 * 0.75]
edge = (d > 15) & (d < 20)
halo = (d > 13 * 1.2) & (d < 13 * 1.8)
red = [int(((a[..., 0] > 200) & (a[..., 1] < 80) & (a[..., 2] < 80)).sum()) for a in (off, on)]
check(f"a zombie: a plain ball in its colour (one colour across it: {inside.std(axis=0).round(1).tolist()}), "
      f"no red eyes ({red} px), no arms (nothing darker than the floor round it)",
      inside.std(axis=0).max() < 3 and np.abs(inside.mean(axis=0) - BG.PASTELS[4]).max() < 14 and red == [0, 0]
      and (off[edge].sum(axis=1) >= empty[edge].sum(axis=1) - 3).all())
check(f"...glowing brighter on the beat ({on[halo].mean():.0f} round it, {off[halo].mean():.0f} between beats)",
      on[halo].mean() > off[halo].mean() + 8 and off[halo].mean() > empty[halo].mean() + 3)

one.zombies = []
one.notes = [{"x0": 320.0, "y0": 232.0, "x": 200.0, "y": 150.0, "s": 0.5, "time": 1.0, "at": 0.0, "tgt": None,
              "tx": 100.0, "ty": 100.0, "bend": 0.2, "lift": 20.0, "hue": 4, "vx": 0.0, "vy": 0.0,
              "tr": collections.deque(maxlen=7)}]
one.beat_at = 10.0 - 0.45
off = np.asarray(one.frame(640, 480, 10.0, (), True, ACC)).astype(int)
one.beat_at = 10.0 - 0.01
on = np.asarray(one.frame(640, 480, 10.0, (), True, ACC)).astype(int)
d = np.hypot(xs - 200, ys - 150)
left = (xs < 200 - 7) & (d > 9) & (d < 17)
head = off[154, 200]
check(f"a note in the air: in its colour ({head.tolist()}, of {BG.NOTE_HUES[4]}), glowing round it, brighter on "
      f"the beat ({on[left].mean():.0f} to {off[left].mean():.0f})",
      head[2] > head[0] + 40 and on[left].mean() > off[left].mean() + 6 and off[left].mean() > empty[left].mean() + 3)

still = BG.BeatGame("/m/still.mp3", seed=3)
still.frame(640, 480, 0.0, (), False, ACC)
still.zombies = [zombie(420.0, 240.0, sp=40.0)]
still.fire(0.0, 0.0)
still.zombies.append(zombie(100.0, 100.0, sp=40.0))
was = [(z["x"], z["y"]) for z in still.zombies] + [(b["x"], b["y"], b["s"]) for b in still.notes]
for k in range(1, 10):
    still.frame(640, 480, k / 15, bars_at(k / 15), True, ACC)
now = [(z["x"], z["y"]) for z in still.zombies] + [(b["x"], b["y"], b["s"]) for b in still.notes]
check("paused: nothing moves", was == now and len(still.notes) == 1)
still.frame(640, 480, 0.8, bars_at(0.8), False, ACC)
check("...and on again, on from where it was (no jump)", still.notes and 0 < still.notes[0]["s"] < 0.2)

near = BG.BeatGame("/m/near.mp3", seed=2)
near.frame(640, 480, 0.0, (), False, ACC)
near.zombies = [zombie(340.0, 240.0, sp=30.0)]
near.frame(640, 480, 0.05, (), False, ACC)
check(f"a zombie that gets to the dancer is cleared all the same ({near.kills} cleared, {len(near.zombies)} left)",
      near.kills == 1 and not near.zombies)
steady = BG.BeatGame("/m/steady.mp3", seed=8)
steady.frame(640, 480, 0.0, (), False, ACC)
steady.zombies = [zombie(60.0, 240.0, sp=46.0)]
moves, t = [], 0.0
for k in range(40):                                   # (twenty frames a second, a beat every half a second)
    t = round(t + 0.05, 2)
    if k % 10 == 0:
        steady.beat_at = t                            # (a beat now: the floor's pulse at its height)
    x0 = steady.zombies[0]["x"]
    steady.frame(640, 480, t, (), False, ACC)
    moves.append(steady.zombies[0]["x"] - x0)
check(f"a zombie comes at a steady pace, on the beat and between beats alike ({min(moves):.2f} to {max(moves):.2f} "
      f"px a frame), and slower than it used to on average ({sum(moves) / 2.0:.1f} px a second, of 46: 39 before)",
      max(moves) - min(moves) < 0.01 and abs(sum(moves) / 2.0 - 46.0 * BG.PACE) < 1.0
      and sum(moves) / 2.0 < 0.7 * 46.0)
aim = BG.BeatGame("/m/aim.mp3", seed=9)
aim.frame(640, 480, 0.0, (), False, ACC)
far, near_r, nearest = zombie(80.0, 240.0, hue=1), zombie(420.0, 240.0, hue=2), zombie(260.0, 240.0, hue=3)
aim.zombies = [far, near_r, nearest]
first = aim.throw(0.0) and aim.notes[-1]
face1 = aim.face
second = aim.throw(0.0) and aim.notes[-1]
check(f"A: a note at the nearest ball there and then ({first and first['time']} s in the air), the dancer turned to "
      f"it ({face1}); A again: at the next nearest, the nearest having one on its way ({aim.face})",
      first and first["tgt"] is nearest and first["time"] == BG.THROW_TIME and face1 == -1
      and second and second["tgt"] is near_r and aim.face == 1 and first["hue"] != second["hue"])
t = 0.0
while t < BG.THROW_TIME + 0.2:
    t = round(t + 0.05, 2)
    aim.frame(640, 480, t, (), False, ACC)
check(f"...both land, and clear the balls they were thrown at ({aim.kills} cleared; the far one left)",
      aim.kills == 2 and aim.zombies == [far] and not aim.notes)
empty = BG.BeatGame("/m/empty.mp3", seed=10)
empty.frame(640, 480, 0.0, (), False, ACC)
up = empty.throw(0.0) and empty.notes[-1]
t = 0.0
while t < BG.THROW_TIME + 0.2:
    t = round(t + 0.05, 2)
    empty.frame(640, 480, t, (), False, ACC)
check(f"...with no balls on the floor: up into the air ({up and round(up['ty'])} px down, of 240), where it bursts",
      up and up["tgt"] is None and up["ty"] < 240 - 60 and not empty.notes and empty.bits and empty.kills == 0)
empty.notes = [dict(up) for _ in range(BG.NOTES_MOST)]
check(f"...and no more than {BG.NOTES_MOST} in the air at once", empty.throw(1.0) is False
      and len(empty.notes) == BG.NOTES_MOST)


def run(game, t, secs, fps=24):
    """The floor moved on, a frame at a time: (t after)."""
    for _ in range(round(secs * fps)):
        t = round(t + 1 / fps, 6)
        game.frame(640, 480, t, (), False, ACC)
    return t


walker = BG.BeatGame("/m/walk.mp3", seed=11)
walker.frame(640, 480, 0.0, (), False, ACC)
t = 0.0
still = zombie(560.0, 100.0)                           # (one that doesn't come at it: where the floor takes it)
walker.zombies = [still]
walker.hold("right", True)
t = run(walker, t, 1.0)
moved, ball = list(walker.cam), (still["x"], still["y"])
walker.hold("right", False)
t = run(walker, t, 0.5)
stopped = list(walker.cam)
walker.hold("up", True)
walker.hold("left", True)
t = run(walker, t, 0.5)
slant = math.hypot(walker.cam[0] - stopped[0], walker.cam[1] - stopped[1])
check(f"the d-pad held: the dancer walks that way, staying in the middle ({walker.where()}); the floor goes the other "
      f"way under it ({moved[0]:.0f} px in a second, {BG.WALK} a second), and what's on it ({ball[0]:.0f}, "
      f"{ball[1]:.0f}); let go, it stops ({stopped[0] - moved[0]:.1f} px after); on a slant no quicker ({slant:.0f} px "
      f"in half a second), facing the way it goes ({walker.face})", walker.where() == (320.0, 240.0)
      and abs(moved[0] - BG.WALK) < 1 and moved[1] == 0 and abs(ball[0] - (560 - BG.WALK)) < 1 and ball[1] == 100
      and stopped == moved and abs(slant - BG.WALK / 2) < 1 and walker.face == -1)
walker.hold("up", False)
walker.hold("left", False)
T = walker.T


def floor_at(game, cx, cy):
    game.cam = [cx, cy]
    return np.asarray(game.background(ACC))


home = floor_at(walker, 0.0, 0.0)
looped = floor_at(walker, 2 * T, 0.0)
far = floor_at(walker, 2 * T * 4000, -2 * T * 2500)
one = floor_at(walker, T, 0.0)
half = floor_at(walker, T / 2, T / 2)
lit = lambda a: a[200:280, 280:360].astype(float).mean()  # noqa: E731  (the middle: the accent there, still)
check(f"...its tiles going round and round: two tiles on, the floor as it was; hundreds of thousands of pixels on, "
      f"the same; one tile on, its lighter and darker tiles swapped; the middle lit the same all along "
      f"({lit(home):.2f}, {lit(half):.2f})", np.array_equal(home, looped) and np.array_equal(home, far)
      and not np.array_equal(home, one) and abs(lit(home) - lit(half)) < 0.5)
walker.cam = [0.0, 0.0]
walker.zombies = [zombie(-150.0, 240.0)]
kills = walker.kills
walker.hold("right", True)
t = run(walker, t, 2.0)
walker.hold("right", False)
check(f"...one left far behind as it walks on: gone, not cleared ({len(walker.zombies)} there, "
      f"{walker.kills - kills} cleared)", not walker.zombies and walker.kills == kills)
walker.hold("right", True)
t = run(walker, t, 0.1)
froms = []
for _ in range(12):
    walker.zombies = []
    walker.wave(0.7, t)
    froms += [z["x"] > 320 for z in walker.zombies]
walker.hold("right", False)
t = run(walker, t, 0.1)
check(f"...the zombies coming mostly from ahead, where it's going ({sum(froms)} of {len(froms)} on its right)",
      sum(froms) >= 0.65 * len(froms))
walker.zombies, walker.notes = [], []
thrown = walker.hue
walker.fire_hold(True, t)
first = walker.hue - thrown
t = run(walker, t, 1.0)
held = walker.hue - thrown
walker.fire_hold(False, t)
t = run(walker, t, 1.0)
check(f"A held down: a note there and then ({first}), then note after note, {1 / BG.FIRE_EVERY:.0f} a second "
      f"({held} in a second, with nothing to throw at: up into the air); let go, no more ({walker.hue - thrown})",
      first == 1 and abs(held - (1 + 1 / BG.FIRE_EVERY)) <= 1 and walker.hue - thrown == held and not walker.firing)
walker.notes = []
chaser = zombie(600.0, 240.0, sp=60.0)
walker.zombies = [chaser]
t = run(walker, t, 20.0)
gap = math.hypot(chaser["x"] - 320.0, chaser["y"] - 240.0) - chaser["r"]
check(f"the balls come at the dancer, and keep their distance from it ({gap:.1f} px off, KEEP {BG.KEEP})",
      chaser in walker.zombies and BG.KEEP - 1 < gap < BG.KEEP + 2 and abs(chaser["y"] - 240.0) < 1)
walker.throw(t)
check("...its notes thrown from the middle, where it is", walker.notes[-1]["x0"] == 320.0
      and walker.notes[-1]["tgt"] is chaser)
walker.notes.clear()
chaser["marked"] = 0
walker.zombies += [zombie(500.0, 100.0, hue=1), zombie(400.0, 400.0, hue=2, r=21.0)]
walker.zombies[-1]["hp"] = 3
kills = walker.kills
ready = walker.bomb_charge(t)
boomed = walker.bomb(t)
again = walker.bomb(t + 0.5)
check(f"B: a bomb, when it's ready ({ready}): every ball bursts at once, three hits or one ({walker.kills - kills} "
      f"cleared), the floor flashes; B again at once: not ready ({again})", ready == 1.0 and boomed is True
      and not walker.zombies and walker.kills == kills + 3 and walker.flash == 1.0 and again is False)
lit = walker.frame(640, 480, t + 0.04, (), False, ACC)
t = run(walker, t + 0.04, 1.0)
plain = walker.frame(640, 480, t + 0.04, (), False, ACC)
bright = lambda pic: np.asarray(pic.crop((400, 20, 600, 60))).astype(float).mean()
check(f"...the flash fading in under half a second ({bright(lit):.0f} to {bright(plain):.0f})",
      bright(lit) > bright(plain) + 30 and walker.flash == 0.0)
need = BG.BOMB_BEATS * walker.spb
half = walker.bomb_charge(walker.bomb_at + need / 2)
check(f"...ready again {BG.BOMB_BEATS} beats on ({need:.1f} s here), its ring round the dancer's feet filling up "
      f"(half way: {half:.2f})", abs(half - 0.5) < 0.01 and walker.bomb_charge(walker.bomb_at + need) == 1.0
      and walker.bomb(walker.bomb_at + need - 0.1) is False)


def ring_at(game, t):
    """The bomb's ring's left side, under the dancer: how much of the accent's blue it has."""
    pic = np.asarray(game.frame(640, 480, t, (), False, ACC)).astype(int)
    x, y = round(game.where()[0] - 30 * game.u), round(game.where()[1] + 14 * game.u)
    return pic[y - 2:y + 3, x - 2:x + 3, 2].max()


empty_ring = ring_at(walker, walker.bomb_at + 0.05)
full_ring = ring_at(walker, walker.bomb_at + need + 0.05)
check(f"...drawn: faint just after one ({empty_ring}), whole in the accent when it's ready ({full_ring})",
      full_ring > empty_ring + 60)

lost = BG.BeatGame("/m/lost.mp3", seed=4)
lost.frame(640, 480, 0.0, (), False, ACC)
z = zombie(420.0, 240.0, hue=1)
lost.zombies = [z]
lost.fire(0.0, 0.0)
thrown_n, colour = len(lost.notes), BG.NOTE_HUES[lost.notes[0]["hue"]] if lost.notes else None
lost.zombies.remove(z)
for k in range(1, 30):
    lost.frame(640, 480, k / 15, (), False, ACC)
    if not lost.notes:
        break
check(f"a note whose zombie's gone lands all the same, in a little burst of its colour ({thrown_n} thrown)",
      thrown_n == 1 and not lost.notes and z["marked"] == 0 and any(p[6] == colour for p in lost.bits))

station = BG.BeatGame("http://radio.example/live", seed=6)
station.frame(640, 480, 0.0, (), False, ACC)
for f in range(8 * 15):
    t = f / 15
    ph = (t % 0.5) / 0.5
    levels = [0.85 * math.exp(-ph * 6)] * 4 + [0.3] * 28
    station.hear(levels, t)
    station.frame(640, 480, t, levels, False, ACC)
check(f"a station: its beats found in its bars, its bass rising (16 in 8 s: {station.beats})",
      14 <= station.beats <= 17)


# ---- in media mode ------------------------------------------------------------------------------------------
class FB:
    w, h, same = 640, 480, True

    def __init__(self):
        self.last, self.shows = None, 0

    def show(self, img):
        self.last = img.copy(); self.shows += 1

    def show_part(self, img, box):
        self.show(img)

    def close(self):
        pass


class Ear:
    """A song's ear, as Now playing has it (ear.py): its beats by their place in the song, its bars there."""
    def __init__(self, src, beats):
        self.src, self.lock, self.closed = src, threading.Lock(), False
        self.beats = collections.deque(beats)

    def levels(self, place):
        return tuple(bars_at(place or 0.0))

    def level(self, place):
        return 0.0

    def close(self):
        self.closed = True


fake = [1000.0]
g.time.monotonic = lambda: fake[0]
m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
m.status_sig = m.status_signature()
music = next(i for i, t in enumerate(g.LIBRARY) if t["name"] == "Music")
items = [{"title": f"Song {k}", "src": f"{S}/home/u/Music/song{k}.mp3", "sub": "", "kind": "audio"} for k in range(3)]
m.to_player = lambda line: None
m.queue, m.qi, m.cur, m.kind = items, 0, items[0], "audio"
m.proc = types.SimpleNamespace(poll=lambda: None, stdin=io.StringIO())
m.meta = {"title": "Harbour Lights", "artist": "Someone", "length": 200}
m.pos = 50
m.tab, m.view, m.now_from = music, "now", "list"
m.heard_now = lambda: 9.9 + (fake[0] - 1000.0)       # (the song heard as the clock goes)
ear = Ear(items[0]["src"], [(10.0 + 0.5 * k, 0.9 if k % 2 == 0 else 0.4) for k in range(60)])
m.ear = ear
m.bars_fit = True
m.dirty = True
m.flush()
plain = m.fb.last

m.press("select")
said1 = m.msg
m.press("select")
said2 = m.msg
check(f"SELECT: the lofi art ({said1!r}), then Rhythm Survivor ({said2!r}), kept for next time",
      m.setting("now_art") == "Game" and m.now_game() and not m.now_art()
      and "SELECT for Rhythm Survivor" in (said1 or "") and "Rhythm Survivor" in (said2 or "")
      and g.Media().setting("now_art") == "Game")
places, glows = [], []
real_render = m.render_game


def render_game():
    places.append(m.heard_now())
    real_render()


m.render_game = render_game
m.pulse_frame = lambda: glows.append(1)
m.msg = None
m.dirty = True
m.flush()
m.fb.shows = 0
waits, tooks = [], []
import pitato.screens.player as PL  # noqa: E402
PL.GAME_SAY, real_out, log = 1.0, sys.stdout, io.StringIO()
sys.stdout = log
while fake[0] < 1002.0 - 1e-9:                         # (two seconds, the loop waiting as it's told)
    tooks.append(m.game_took)
    m.tick()
    m.flush()
    waits.append(m.tick_limit())
    fake[0] += max(0.004, waits[-1])
sys.stdout, PL.GAME_SAY = real_out, BG.GAME_SAY
said = [line for line in log.getvalue().splitlines() if line.startswith("rhythm survivor:")]
check(f"...how it's keeping up, in the log now and then ({said[:1]})",
      said and "frames a second, each drawn and shown in" in said[0])
shot = m.fb.last
shot.save(SP + "/game_beat.png")
check(f"...{m.fb.shows / 2:.1f} frames a second ({BG.GAME_FPS}), the loop waiting no longer than the next "
      f"({max(waits):.3f} s); Now playing's bars not drawn meanwhile ({len(glows)}), its ear kept",
      BG.GAME_FPS - 1 <= m.fb.shows / 2 <= BG.GAME_FPS + 1
      and all(w <= max(1 / BG.GAME_FPS, 1.5 * t) + 0.001 for w, t in zip(waits, tooks))
      and not glows and m.ear is ear and not ear.closed)
a = np.asarray(shot).astype(int)
bg = (a[440:470, 300:600] == np.array(g.BG)).all(axis=2).mean()
check(f"...the whole screen the floor: no status bar, no buttons ({bg:.3f} of the foot the page's colour)",
      bg < 0.01 and tuple(a[4, 320]) != g.BG)
check("...what's playing at its top", (a[12:32, 18:200].max(axis=2) > 200).sum() > 40)
x = int(640 * m.pos / 200)
foot = m.game_kept["foot"][1]
foot = getattr(foot, "pic", foot)
check(f"...how far through it is along its foot ({m.pos / 200:.0%}); nothing at its corner (not how many are cleared)",
      np.abs(a[478, x - 6] - np.array(g.on_dark("ACCENT"))).max() < 30
      and np.abs(a[478, x + 30] - np.array(g.on_dark("LINE"))).max() < 30
      and np.asarray(foot)[:, foot.width // 2:, 3].max() == 0
      and np.asarray(foot)[:, :foot.width // 2, 3].max() > 0)
passed = sum(1 for p, _ in ear.beats if 9.9 < p <= places[-1])
check(f"...its beats the ear's (the {passed} it's passed: {m.beat_game.beats}), zombies coming "
      f"({len(m.beat_game.zombies)})", passed == m.beat_game.beats == 4 and m.beat_game.zombies)
fake[0] = m.game_next
m.game_took = 0.1
m.tick()
check(f"...a frame that took a tenth of a second to draw: the next no sooner than 0.15 s on ({m.tick_limit():.2f} s)",
      0.14 < m.tick_limit() <= 0.16)
m.flush()
check("the screen doesn't rest while it plays", m.worth_watching(fake[0]))
had = len(m.beat_game.notes)
m.press("a")
thrown = m.beat_game.notes[-1] if len(m.beat_game.notes) > had else None
check(f"A there: the dancer throws a note at the nearest ball, drawn at once ({len(m.beat_game.notes) - had} "
      f"thrown, {m.view}), and the song plays on", thrown is not None and thrown["time"] == BG.THROW_TIME
      and m.view == "now" and m.game_next == 0.0 and m.now_game() and not m.paused)
throws = []
m.beat_game.throw = (lambda real: lambda now: (throws.append(now), real(now))[1])(m.beat_game.throw)
for _ in range(24):
    fake[0] += 1 / 24
    m.tick()
    m.flush()
held = len(throws)
m.release("a")
for _ in range(12):
    fake[0] += 1 / 24
    m.tick()
    m.flush()
check(f"...A held down: note after note ({held} more in a second); let go, no more ({len(throws) - held})",
      9 <= held <= 11 and len(throws) == held and not m.beat_game.firing)
said = []
m.cmd = (lambda real: lambda c: (said.append(c), real(c))[1])(m.cmd)   # (what the player's told, kept)


def frames(n):
    for _ in range(n):
        fake[0] += 1 / 24
        m.tick()
        m.flush()


start = m.beat_game.cam[0]
m.press("right")
frames(12)
m.release("right")
walked = m.beat_game.cam[0]
frames(6)
check(f"the d-pad there, held: the dancer walks, the floor going by under it ({walked - start:.0f} px in half a "
      f"second), it staying in the middle; let go, it stops ({m.beat_game.cam[0] - walked:.0f} px after); the song "
      f"isn't moved through ({said})", 60 < walked - start < 110 and m.beat_game.cam[0] == walked
      and m.beat_game.where() == (320.0, 240.0) and not m.beat_game.held and not any("seek" in c for c in said)
      and m.view == "now" and not m.paused)
check("...and the web page's d-pad, held down, is held down here too (as in a game)", m.web_holds())
frames(48)
had = len(m.beat_game.zombies)
m.press("b")
check(f"B there: a bomb, every ball gone ({had} burst), drawn at once, and Now playing stays (B isn't back here)",
      had > 0 and not m.beat_game.zombies and m.beat_game.flash == 1.0 and m.game_next == 0.0 and m.view == "now"
      and m.now_game())
m.volume, qi = 50, m.qi
m.press("r")
up = m.volume
m.press("l")
check(f"R and L there: the volume up and down ({up}, then {m.volume}), not another song",
      up == 50 + g.VOLUME_STEP and m.volume == 50 and m.qi == qi and m.view == "now")
m.press("x")
m.dirty = True
m.flush()
m.fb.shows = 0
for _ in range(20):
    fake[0] += 0.05
    m.tick()
    m.flush()
check(f"X: paused, no more frames ({m.fb.shows}), the loop back to its usual wait ({m.tick_limit():.2f} s), "
      "the screen free to rest", m.paused and m.fb.shows <= 1 and m.tick_limit() >= 0.2
      and not m.worth_watching(fake[0]) and m.view == "now")
had = len(m.beat_game.notes)
m.press("a")
check("...A while it's paused: nothing thrown (nothing moves)", len(m.beat_game.notes) == had and m.view == "now"
      and m.paused)
m.press("x")
check("...X again: on with the song", not m.paused and m.now_game())
m.press("select")
check("SELECT again: Now playing as it was", m.setting("now_art") == "Off" and not m.now_game() and not m.now_art())
m.press("a")
paused = m.paused
m.press("a")
m.press("x")
check(f"...A there: pauses, as ever ({paused}), and X: help, not a note ({m.view})", paused and not m.paused
      and m.view == "help")
m.press("b")
m.view = "now"
said.clear()
m.press("right")
m.release("right")
m.press("b")
check(f"...and the d-pad: through the song, as ever ({said}); B: back to the list; the web page's d-pad pressed "
      "once there", any(c.startswith("seek 10") for c in said) and m.view == "list" and not m.web_holds())
m.view = "now"

m.bars_fit = False
m.press("select")
said1 = m.msg
m.press("select")
check(f"on a Pi Zero 2 W or a Pi 3: SELECT the lofi art ({said1!r}) and back, no Rhythm Survivor",
      m.setting("now_art") == "Off" and "SELECT to leave it" in (said1 or "") and "Game" not in (said1 or ""))
m.set_setting("now_art", "Game")
m.msg = None
m.dirty = True
m.flush()
there = m.fb.last
check("...Rhythm Survivor kept from before not shown there: Now playing as it is",
      not m.now_game() and there.getpixel((320, 470)) == g.BG and np.array_equal(np.asarray(there)[440:],
                                                                                  np.asarray(plain)[440:]))
m.press("select")
check("...SELECT from it: Now playing", m.setting("now_art") == "Off")

m.bars_fit = True
m.set_setting("now_art", "Game")
m.kind, m.cur = "radio", {"title": "Night FM", "src": "http://radio.example/stream", "sub": "Jazz", "kind": "radio"}
m.meta = {"song": "Some Tune"}
m.ear = None
m.proc = types.SimpleNamespace(poll=lambda: None, stdin=io.StringIO(), shares_sound=True)


class Tap:
    def levels(self, now, gain):
        ph = (now % 0.5) / 0.5
        return tuple([0.85 * math.exp(-ph * 6)] * 4 + [0.3] * 28)


m.sound_tap = Tap()
m.beat_game = None
for _ in range(80):
    fake[0] += 0.05
    m.tick()
    m.flush()
check(f"a station too: its beats from its bars ({m.beat_game.beats} in 4 s), no line along the foot (it's live)",
      7 <= m.beat_game.beats <= 9 and m.beat_game.song == "http://radio.example/stream"
      and np.abs(np.asarray(m.fb.last)[478, 320].astype(int) - np.array(g.on_dark("LINE"))).max() > 10)
m.view = "list"                       # (off Now playing, Rhythm Survivor kept: the web page's Library, say)
m.dirty = True
m.flush()
m.fb.shows = 0
for _ in range(10):
    fake[0] += 0.05
    m.tick()
    m.flush()
check(f"off Now playing: no frames ({m.fb.shows}), the usual wait", m.fb.shows == 0 and m.tick_limit() == 0.25
      and m.setting("now_art") == "Game")
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
