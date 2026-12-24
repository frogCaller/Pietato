"""Games > Rotten (pitato/rotten.py, rottenplay.py, rottenpage.py, rottenlook.py, rottenlink.py, screens/rotten.py):
your Pietatos play together, one or two of them rotten, and nobody knows who.

First the farmhouse: every job, hiding place, tunnel and the fuse box can be got to and stood at. Then the rules, one
at a time: how many are rotten, what a job's worth, hiding and running out of breath, mashing (near enough, not too
soon), looking in hiding places, tunnels, the lights and the fuse box, a mashed one found, the bell, what's said, the
votes, and the ways it ends. What each of them is told: a good one's Pietato never hears who's rotten, or who did it,
till it's over. The ones that play by themselves: every game ends, and either side can win it. One Pietato's own part:
walking (never through a wall), what its buttons do where it is, each of the jobs done and not done, and the others
seen moving smoothly however unevenly the news of them comes. Its page, at every size of screen, and drawn finely for
a 4K TV. What goes between them: two that join, one that's lost for a moment and comes back to its own potato, one
that isn't expected, and nonsense. Then media mode: in the Games list, who's playing and how it's set, a game on your
own, START's card, HOME. Last, two Pietatos for real, this one and another in a process of its own (peer_pietato.py):
asked, no thanks, in; its own colour; both in the same game, walking, talking and voting; leaving; and a Pietato as a
bot, which says its lines out loud there."""
import json, math, os, random, shutil, socket, subprocess, sys, threading, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.fine as fine
import pitato.rotten as R
import pitato.rottenlink as RL
import pitato.rottenpage as RG
import pitato.rottenplay as RP
import pitato.screens.rotten as RS
from PIL import Image
from types import SimpleNamespace

S = SP + "/t_rotten"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
for d in (HOME, S + "/static"):
    os.makedirs(d)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


# ---- the farmhouse --------------------------------------------------------------------------------------------------
H = R.farmhouse()
far = H.steps(*H.beside((29, 21)))
cut = [i for i, o in enumerate(H.open) if o and far[i] < 0]
places = list(H.jobs.values()) + H.hides + [at for net in H.holes for at in net] + [H.fuses]
check(f"the farmhouse: {sum(H.open)} tiles to walk on, every one of them reached from the dining table",
      not cut and sum(H.open) > 1000)
check(f"...{len(H.jobs)} jobs, {len(H.hides)} places to hide, {len(H.holes)} tunnels of {len(H.holes[0])} ends and the "
      f"fuse box: each can be got to, and stood at", all(H.walkable(*at) and far[int(at[1]) * R.WIDE + int(at[0])] >= 0
                                                          for at in places) and len(H.jobs) == len(R.JOBS))
check("...a job in each of its rooms, and more than one way out of most of them",
      {j[1] for j in R.JOBS} == {r[0] for r in R.ROOMS})
steps = [len({H.room_at(*at) for at in net}) for net in H.holes]
check(f"...a tunnel's ends are in different rooms {steps}", steps == [3, 3, 3])


# ---- the rules ------------------------------------------------------------------------------------------------------
def world(n=6, bad=(2,), rules=None, seed=1, bots=False):
    w = R.World([(f"P{k + 1}", R.COLOURS[k], bots) for k in range(n)], rules, random.Random(seed))
    if bad is not None:
        for p in w.players:
            p.rotten = p.n in bad
        w.total = sum(len(p.jobs) for p in w.players if not p.rotten)
    w.tick(R.ROLES + 0.01)
    return w


def on(w, secs, step=0.05):
    for _ in range(int(round(secs / step))):
        w.tick(step)


many = {n: sum(p.rotten for p in R.World([("x", "Blue", False)] * n, None, random.Random(n)).players) for n in range(4,
        13)}
check(f"how many are rotten: one, and two from seven of you ({many})", many == {4: 1, 5: 1, 6: 1,
        **dict.fromkeys(range(7, 13), 2)})
asked = [sum(p.rotten for p in R.World([("x", "Blue", False)] * n, {"rotten": 2}, random.Random(n)).players)
         for n in (4, 5, 8)]
check(f"...asked for two: as many, but never as many as the good ones ({asked})", asked == [1, 2, 2])
w = world()
check("who you are is said first, then the night begins", w.phase == "night"
      and R.World([("a", "Blue", False)] * 4).phase == "roles")
good, bad = w.by[1], w.by[2]
key = good.jobs[0]
sky, no = w.sky(), w.do(1, "job", key)
good.place(*H.jobs[key])
yes, after = w.do(1, "job", key), w.sky()
check(f"a job's done where it is, and brings the sunrise nearer ({sky:.3f} -> {after:.3f}); once", no and yes == ""
      and after > sky + 0.01
      and w.do(1, "job", key))
bad.place(*H.jobs[bad.jobs[0]])
sky = w.sky()
check("...a rotten one's looks like one, and doesn't", w.do(2, "job", bad.jobs[0]) == "" and w.sky() == sky)
k = 0
good.place(*H.hides[k])
bad.hungry = 0.0
bad.place(good.x, good.y)
hid = w.do(1, "hide", k)
check("hidden, it can't be seen or mashed; nobody else fits in there", hid == "" and not good.here() and w.do(2, "mash",
        1)
      and [x[0] for x in w.view(2)["who"]].count(1) == 0)
w.by[3].place(*H.hides[k])
check("...", w.do(3, "hide", k) == "Somebody's in there")
bad.place(29, 24)
on(w, R.BREATH + 0.5)
check(f"...but only for {R.BREATH:.0f} seconds: then it has to come out for air, and get its breath back before it "
      f"hides "
      f"again", good.hide is None and w.do(1, "hide", k) == "Get your breath back first"
      and any(e[1] == "breath" and e[2] == {1} for e in w.events))
on(w, R.BREATH_LEAST / R.BREATH_BACK + 0.5)
check("...a while later, it can", w.do(1, "hide", k) == "" and w.do(1, "out") == "" and good.hide is None)
bad.hungry, w.by[3].x = 0.0, 5.0
bad.place(good.x + 4, good.y + 1)
near = w.do(2, "mash", 1)
bad.place(good.x + 0.8, good.y)
check("a good one can't mash; a rotten one can, near enough", w.do(1, "mash", 2) and near and w.do(2, "mash", 1) == ""
      and not good.alive and len(w.mashes) == 1 and w.mashes[0][3] == 1)
w.by[4].place(bad.x + 0.5, bad.y)
check(f"...and not again for {w.hungry:.0f} seconds", w.do(2, "mash", 4) == "Not yet" and bad.hungry > 20)
key = next(j for j in good.jobs if j not in good.done)
good.x, good.y = H.jobs[key]
check("one that's been mashed is a ghost: it can still do its jobs", w.do(1, "job", key) == "" and w.do(1, "bell"))
w.by[4].place(*H.hides[5])
w.do(4, "hide", 5)
bad.hungry = 0.0
bad.place(*H.hides[5])
first = w.do(2, "search", 5)
on(w, R.SEARCH + 0.2)
check("a rotten one looks in a hiding place: it takes a moment, and whoever's in there is mashed", first == ""
      and not w.by[4].alive and not w.by[4].hide)
bad.hungry = 0.0
bad.place(*H.hides[6])
w.do(2, "search", 6)
bad.place(29, 24)
on(w, R.SEARCH + 0.2)
check("...walked away from, it isn't looked in", bad.busy is None and not any(e[1] == "empty" for e in w.events))
w = world(8, (2, 5))
w.by[1].place(*H.holes[0][0])
w.by[2].place(*H.holes[0][0])
rooms = {H.room_at(w.by[2].x, w.by[2].y)}
ways = [w.do(1, "down"), w.do(2, "down"), w.do(2, "along", 1)]
rooms.add(H.room_at(w.by[2].x, w.by[2].y))
unseen = [x[0] for x in w.view(1)["who"]].count(2) == 0
check(f"the tunnels: the rotten ones only, from one room to another ({sorted(rooms)}), unseen in there", ways[0]
      and not ways[1]
      and not ways[2] and len(rooms) == 2 and unseen and w.do(2, "up") == "" and w.by[2].here())
soon = w.do(2, "dark")
on(w, 21)
lit = w.sight(w.by[1])
dark = w.do(2, "dark")
check(f"the lights: cut by a rotten one, not at once ({soon!r}); the good ones hardly see ({lit} -> {w.sight(w.by[1])} "
      f"tiles), the "
      f"rotten ones as well as ever", soon == "Not yet" and dark == "" and w.sight(w.by[1]) == R.DARK_SIGHT < lit
      and w.sight(w.by[2]) == R.ROTTEN_SIGHT[True])
w.by[1].place(*H.beside((29, 21)))
rang = w.do(1, "bell")
w.by[1].place(*H.fuses)
check("...mended at the fuse box, and only there; not cut again for a while", rang == "See to the lights first"
      and w.do(3, "fix") == "It's not here" and w.do(1, "fix") == "" and w.dark == 0 and w.do(2, "dark") == "Not yet")
w.dark_wait = 0.0
w.do(2, "dark")
on(w, R.DARK_FOR + 0.2)
check(f"...or they come back by themselves, {R.DARK_FOR:.0f} seconds later", w.dark == 0)

# a meeting
w = world(8, (2, 5))
w.by[1].place(*H.beside((29, 21)))
early = w.do(1, "bell")
on(w, R.BELL_FROM + 0.1)
w.by[3].place(7, 6)
rung = w.do(1, "bell")
check(f"the bell on the dining table: not at first ({early!r}), then everyone's at the table", early == "It's too soon"
      and rung == ""
      and w.phase == "gather" and all(abs(p.x - R.BELL[0]) < 7 and abs(p.y - R.BELL[1]) < 4 for p in w.players))
quiet = w.do(1, "say", ("was", 0, "barn"))
on(w, R.GATHER + 0.1)
said = [w.do(1, "say", ("saw", 2, "barn")), w.do(3, "say", ["it", 5, ""]), w.do(3, "say", ("sing", 0, "")),
        w.do(3, "say", ("saw", 99, "")),
        w.do(3, "say", ("was", 0, "attic")), w.do(3, "say", 7)]
check(f"then they talk, and not before: what can be said, and nothing else {said}", quiet == "Not now" and w.phase
      == "talk"
      and said[:2] == ["", ""] and all(said[2:]) and [list(x) for x in w.meeting["says"]] == [[1, "saw", 2, "barn"],
              [3, "it", 5, ""]])
for _ in range(R.SAYS_MOST + 2):
    last = w.do(1, "say", ("not", 0, ""))
check("...a few things each", last == "You've said enough")
w.by[8].alive = False
votes = [w.do(n, "vote", v) for n, v in ((1, 2), (3, 2), (4, 2), (2, 1), (5, 1), (6, R.SKIP), (7, 8), (8, 2), (1, 5))]
check(f"a vote each: not twice, not a ghost's, not for a ghost {votes[6:]}", votes[:6] == [""] * 6 and all(votes[6:]))
w.do(7, "vote", R.SKIP)
on(w, 1.6)
check("all in, they're counted: the one with the most goes on the compost heap, and it's said what it was",
      w.phase == "count" and w.meeting["out"] == 2 and not w.by[2].alive and w.view(1)["meeting"]["was"] is True)
on(w, R.COUNT + 0.1)
check("...then the night goes on, and it's a while till anyone can be mashed", w.phase == "night" and w.meeting is None
      and w.by[5].hungry >= R.HUNGRY_AFTER - 0.3)
w.by[1].place(*H.beside((29, 21)))
again = w.do(1, "bell")
w.by[3].place(*H.beside((29, 21)))
w.do(3, "bell")
on(w, R.GATHER + 0.1)
for n, v in ((1, 5), (3, 5), (5, 1), (4, 1), (6, R.SKIP), (7, R.SKIP)):
    w.do(n, "vote", v)
on(w, 1.6)
check(f"the bell once each ({again!r}); as many votes for one as another: nobody goes", again == "You've rung it once"
      and w.phase == "count" and w.meeting["out"] == 0 and w.by[5].alive and w.by[1].alive)
on(w, R.COUNT + 0.1)
w.by[5].hungry = 0
w.by[4].place(48, 24)
w.by[5].place(48.5, 24)
w.do(5, "mash", 4)
lost = [w.view(1)["lost"], w.view(1)["mash"]]
w.by[6].place(48, 23)
found = w.do(6, "found")
m = w.meeting
check(f"a mashed one found: everyone meets; till then nobody's told who's gone ({lost[0]})", lost[0] == []
      and len(lost[1]) == 1
      and found == "" and m["by"] == 6 and m["whose"] == 4 and m["room"] == "kitchen" and set(w.view(1)["lost"])
      == {2, 4, 8}
      and not w.mashes)

# how it ends
w = world(6, (2,))
w.up = w.night - 0.01
on(w, 0.1)
sun = (w.phase, w.won, w.why)
w = world(5, (2,))
for n in (1, 3, 4):
    w.by[n].place(10, 7)
    w.by[2].hungry = 0
    w.by[2].place(10.5, 7)
    w.do(2, "mash", n)
few = (w.phase, w.won)
w = world(5, (2,))
on(w, R.BELL_FROM + 0.1)
w.by[1].place(*H.beside((29, 21)))
w.do(1, "bell")
on(w, R.GATHER + 0.1)
for n in (1, 3, 4, 5):
    w.do(n, "vote", 2)
w.do(2, "vote", 1)
on(w, R.COUNT + 1.8)
check(f"it ends with the sun up ({sun}), with as many rotten ones as good ({few}), or with every rotten one gone "
      f"({w.won}: {w.why})", sun[:2] == ("over", "good") and few == ("over", "rotten") and (w.phase, w.won)
      == ("over", "good"))
w = world(5, (2,), {"meetings": False})
w.up = 60
w.by[1].place(*H.beside((29, 21)))
check(f"hide and seek (no meetings): it's plain who's rotten, and there's no bell; the good ones are quicker "
      f"({R.SPEED} tiles a second, {w.bad_speed})", w.view(1)["bad"] == [2] and w.do(1, "bell") and w.do(1, "found")
      and w.bad_speed < R.SPEED < R.ROTTEN_SPEED[True])
# where they say they are
w = world(5, (2,))
on(w, 1)
p = w.by[1]
p.place(10, 7)
w.move(1, 10.4, 7.0, 1, True, p.put)
there = (p.x, p.moving)
w.move(1, 1.2, 1.2, 1, True, p.put)
wall = (p.x, p.y)
put = p.put
w.move(1, 40, 21, 1, True, p.put)
check("it's where it says it is; not in a wall, and not further than it could have walked: it's put back", there
      == (10.4, True)
      and wall == (10.4, 7.0) and (p.x, p.y) == (10.4, 7.0) and p.put == put + 1)
w.move(1, 10.8, 7, 1, True, put)
check("...and what it said before it was put somewhere isn't taken for where it is now", p.x == 10.4)

# ---- what each is told ----------------------------------------------------------------------------------------------
w = world(8, (2, 5))
w.by[2].hungry = 0
w.by[2].place(10, 7)
w.by[3].place(10.5, 7)
w.do(2, "mash", 3)
w.by[5].place(*H.holes[1][0])
w.do(5, "down")
w.by[2].place(*H.jobs[w.by[2].jobs[0]])
w.do(2, "job", w.by[2].jobs[0])
v1, v2, v3 = (json.loads(json.dumps(w.view(n))) for n in (1, 2, 3))
said = json.dumps([v1["events"], v1["bad"], v1["who"]])
check(f"a good one's Pietato isn't told who's rotten, who mashed whom, who's down a tunnel or whose job was real "
      f"({[e[1] for e in v1['events']]})", v1["bad"] == [] and not [e for e in v1["events"] if e[1] in ("mash",
              "tunnel", "job")]
      and v1["rotten"] == 2 and "rotten\": true" not in said)
check("...a rotten one knows the other; one that's been mashed knows them both, and who did it",
      v2["bad"] == [2, 5] and v3["bad"] == [2, 5] and ["mash", {"who": 2, "whose": 3}] in [e[1:] for e in v3["events"]]
      and not v3["me"]["alive"])
sizes = [len(json.dumps(w.view(n))) for n in range(1, 9)]
check(f"...little enough to send ten times a second ({max(sizes)} bytes at most, with eight of them)",
      max(sizes) < 2000)
w.over("rotten", "x")
check("...and once it's over, everyone knows", w.view(1)["bad"] == [2, 5] and w.view(1)["over"]["won"] == "rotten")

# ---- the ones that play by themselves --------------------------------------------------------------------------------
won, secs, slow, talk = {}, [], 0.0, 0
for seed in range(36):
    n = 4 + seed % 9
    rules = {"skill": ("Easy", "Normal", "Hard")[seed % 3], "night": ("Short", "Normal", "Long")[seed // 3 % 3],
             "meetings": seed % 4 != 3}
    w = R.World([(R.SPUDS[k], R.COLOURS[k], True) for k in range(n)], rules, random.Random(seed))
    t0, ticks = time.perf_counter(), 0
    while w.phase != "over" and w.t < 1500:
        w.tick(0.1)
        ticks += 1
    slow = max(slow, (time.perf_counter() - t0) / ticks)
    won[w.won or "never"] = won.get(w.won or "never", 0) + 1
    talk += sum(e[1] == "say" for e in w.events)
    secs.append(w.t)
check(f"thirty-six games by themselves, four to twelve of them, every setting: each comes to an end ({min(secs):.0f} "
      f"to "
      f"{max(secs):.0f} seconds), and either side can win ({won}); they do talk", set(won) == {"good", "rotten"}
      and min(won.values()) >= 5
      and max(secs) < 900 and talk > 50)
check(f"...and it costs little ({slow * 1e6:.0f} us each tenth of a second, at most)", slow < 0.004)
w = world(6, (2,), seed=4)
w.plays_on(1)
on(w, 6)
moved = w.by[1].mind is not None and w.by[1].bot
at = w.by[1].put
w.comes_back(1)
check("one that's left plays on by itself; back, it's somebody's again, from where it's got to", moved
      and w.by[1].mind is None and not w.by[1].bot and w.by[1].put == at + 1)

# ---- one Pietato's own part ------------------------------------------------------------------------------------------
clock = [1000.0]


def part_of(w, n=1, seed=3):
    p = RP.Part(H, lambda msg: (w.move(n, *msg["at"]) if "at" in msg
                                else said_to.append((msg, w.do(n, msg["do"], msg.get("arg"))))),
                random.Random(seed))
    p.cast = {n: (name, c, b) for n, name, c, b in w.cast()}
    p.take(w.view(n), clock[0])
    return p


def go(w, p, secs, step=0.05, n=1):
    for k in range(int(round(secs / step))):
        clock[0] += step
        w.tick(step)
        if k % 2:
            p.take(w.view(n, p.since), clock[0])
        p.tick(step, clock[0])


said_to = []
w = world(6, (2,))
w.by[1].place(24, 24)
p = part_of(w)
p.press("right", clock[0])
go(w, p, 1.0)
p.release("right")
went = p.x - 24
go(w, p, 0.4)
check(f"the d-pad held: it walks ({went:.2f} tiles in a second), and the game has it there ({w.by[1].x:.2f})",
      abs(went - R.SPEED) < 0.4
      and abs(w.by[1].x - p.x) < 0.05 and not p.moving)
p.press("up", clock[0])
p.press("right", clock[0])
x, y = p.x, p.y
go(w, p, 0.5)
both = math.hypot(p.x - x, p.y - y)
p.release("up")
p.release("right")
p.stick = (0.5, 0.0)
x = p.x
go(w, p, 0.5)
half = p.x - x
p.stick = (0.0, 0.0)
check(f"...two ways at once is no faster ({both:.2f} in half a second), a stick pushed half way is half as fast "
      f"({half:.2f})",
      both <= R.SPEED * 0.5 + 0.05 and abs(half - R.SPEED * 0.25) < 0.25)
rng, through = random.Random(5), 0
for _ in range(40):
    p.held = [rng.choice(("left", "right", "up", "down"))]
    go(w, p, 0.35)
    through += not H.walkable(p.x, p.y)
check("...never into a wall, wherever it goes", through == 0 and H.walkable(w.by[1].x, w.by[1].y))
p.held = []
gone = {}
for name, make in RP.GAMES.items():
    job = make(random.Random(7))
    for k in range(900):
        if job.done:
            break
        if name == "arrows":
            job.press(job.ways[job.at])
        elif name == "sort":
            job.press("left" if job.left[0] else "right")
        elif name == "pump":
            if k % 4 == 0:
                job.press("a")
        elif name == "stop":
            if job.low + 0.02 < job.at() < job.high - 0.02:
                job.press("a")
        elif name == "fill":
            (job.release if job.level > job.low + 0.05 else job.press)("a")
        job.tick(0.05)
    gone[name] = round(k * 0.05, 1) if job.done else None
check(f"each kind of job can be done (seconds: {gone})", all(v is not None and v < 14 for v in gone.values())
      and len(gone) == 5
      and {j[4] for j in R.JOBS} == set(gone))
wrong = {}
for name, make in RP.GAMES.items():
    job = make(random.Random(7))
    for k in range(60):
        if name == "arrows":
            job.press(next(x for x in RP.WAYS if x != job.ways[job.at]))
        elif name == "sort":
            job.press("right" if job.left[0] else "left")
        elif name == "stop" and not job.low - 0.05 < job.at() < job.high + 0.05:
            job.press("a")
        elif name == "fill":
            job.press("a")                             # (never let go of)
        job.tick(0.05)
    wrong[name] = job.done
check(f"...and not by pressing the wrong things, or nothing ({wrong})", not any(wrong.values()))
key = next(k for k in w.by[1].jobs if k not in w.by[1].done and R.JOBS[[j[0] for j in R.JOBS].index(k)][4] != "x")
w.by[1].place(*H.jobs[key])
go(w, p, 0.2)
does = p.does(clock[0])
p.press("a", clock[0])
opened = p.job is not None and p.job_key == key
p.job.done = True
p.release("a")
go(w, p, 0.2)
check(f"at one of its jobs, A is that ({does['a'][0]!r}); done, the game knows", does["a"][:2] == (RP.JOB[key][2],
        "job") and opened
      and key in w.by[1].done and p.job is None and [0, "mine", {"key": key}] in p.news)
w.by[1].place(*H.jobs[next(k for k in w.by[1].jobs if k not in w.by[1].done)])
go(w, p, 0.2)
p.press("a", clock[0])
p.press("b", clock[0])
check("...B leaves it for later", p.job is None)
w.by[1].place(*H.hides[4])
go(w, p, 0.2)
near = p.does(clock[0])["a"][0]
p.press("a", clock[0])
go(w, p, 0.2)
inside = (w.by[1].hide, p.does(clock[0])["a"][0], [k for k in p.does(clock[0])])
x = p.x
p.press("left", clock[0])
go(w, p, 0.3)
p.release("left")
still = p.x == x
p.press("a", clock[0])
go(w, p, 0.2)
check(f"by a hiding place ({near!r}): in it with A, out with A, and it doesn't walk in there", "Hide in" in near
      and inside == (4, "Come out", ["a"]) and still and w.by[1].hide is None)
w = world(8, (1, 5))
q = part_of(w)
w.by[3].place(24, 24)
w.by[1].place(24.8, 24)
w.by[1].hungry = 0
go(w, q, 0.3)
offer = q.does(clock[0])
q.press("x", clock[0])
go(w, q, 0.2)
check(f"a rotten one's: X mashes whoever's nearest ({offer['x'][0]!r}), Y cuts the lights ({offer['y'][0]!r})",
      offer["x"][:3] == ("Mash P3", "mash", 3) and "y" in offer and not w.by[3].alive)
go(w, q, 0.2)
check(f"...then it's hungry a while ({q.does(clock[0])['x'][3]:.0f} seconds): X does nothing",
      q.does(clock[0])["x"][3] > 20
      and q.press("x", clock[0]) and len([m for m in said_to if m[0].get("do") == "mash"]) == 1)
w.by[1].place(*H.holes[0][1])
go(w, q, 0.2)
q.press("a", clock[0])
go(w, q, 0.2)
at0 = (q.x, q.y)
q.press("right", clock[0])
go(w, q, 0.2)
at1 = (q.x, q.y)
q.press("a", clock[0])
go(w, q, 0.2)
check("...and A by a tunnel goes down it, ◀▶ along it, A out again", at0 == H.holes[0][1] and at1 == H.holes[0][2]
      and w.by[1].hole is None)
# the others, as they're seen: however unevenly the news comes
w = world(6, (2,))
for x in w.players[2:]:
    x.place(5, 24)
o = w.by[3]
o.place(22, 24)
p = part_of(w)
rng, post, hops, far = random.Random(2), [], {}, {}
for late in (0.02, 0.2):                               # (60 pictures a second; the news every tenth, up to that late:
    p, seen, o.x = part_of(w), [], 10.0                #  a good WiFi, and one that dozes)
    for k in range(360):
        clock[0] += 1 / 60
        if k % 3 == 0:
            w.tick(0.05)
            o.x += 0.22                                # (always the same way, and as fast)
        if k % 6 == 0:
            post.append((max([t for t, _ in post] + [clock[0] + rng.uniform(0, late)]),
                         json.loads(json.dumps(w.view(1, 0)))))
        while post and post[0][0] <= clock[0]:
            p.take(post.pop(0)[1], clock[0])
        p.tick(1 / 60, clock[0])
        if k > 180:
            seen.append(p.places(clock[0])[3][0])
    hops[late] = [b - a for a, b in zip(seen, seen[1:])]
    far[late] = p.behind - p.lag
even = 0.22 * 20 / 60
check(f"the others move smoothly, whatever the WiFi does: each sixtieth of a second {min(hops[0.02]):.3f} to "
      f"{max(hops[0.02]):.3f} tiles (evenly: {even:.3f}), {far[0.02]:.2f} s behind; with it up to a fifth of a second "
      f"late, {min(hops[0.2]):.3f} to {max(hops[0.2]):.3f}, {far[0.2]:.2f} behind",
      min(hops[0.02]) > 0.6 * even and max(hops[0.02]) < 1.4 * even and min(hops[0.2]) > 0.4 * even
      and max(hops[0.2]) < 1.6 * even and far[0.02] < 0.16 and 0.2 < far[0.2] <= RP.BEHIND[1])
# a meeting
w = world(8, (2, 5))
p = part_of(w)
p.press("map", clock[0])
w.by[1].place(8, 22)
go(w, p, 6)
w.up = 60
w.by[1].place(*H.beside((29, 21)))
go(w, p, 0.2)
p.press("a", clock[0])
go(w, p, R.GATHER + 0.3)
check(f"the bell from its own buttons: a meeting ({p.phase()})", p.phase() == "talk" and w.meeting["by"] == 1)
p.press("y", clock[0])
first = p.menu[0]
p.press("a", clock[0])
p.press("down", clock[0])
who = p.there()[p.sel]
p.press("a", clock[0])
menu = [t for t, _ in p.menu]
p.press("down", clock[0])
p.press("a", clock[0])
p.press("a", clock[0])
p.press("a", clock[0])
go(w, p, 0.2)
check(f"Y says where it was, the room it was in most first ({first[0]!r}); A, something of the one that's picked "
      f"({menu[:3]}), or a vote", first[1]["arg"][2] == "coop" and list(w.meeting["says"][0]) == [1, "was", 0, "coop"]
      and list(w.meeting["says"][1]) == [1, "it", who, ""] and w.meeting["votes"] == {1: who} and p.voted())
p.press("a", clock[0])
check("...voted, there's no more voting", p.menu[0][1]["do"] == "say")
p.press("b", clock[0])
w.by[1].alive = False
go(w, p, 0.2)
p.press("y", clock[0])
check("...and a ghost only listens", p.menu is None)
took = []
for people in (1, 0):                                  # (one of them somebody, and it votes at once; or none of them)
    w = R.World([(f"P{k + 1}", R.COLOURS[k], k >= people) for k in range(8)], None, random.Random(8))
    w.tick(R.ROLES + 0.01)
    w.meet(w.by[8], None)
    on(w, R.GATHER + 0.1)
    t0 = w.t
    w.do(1, "vote", R.SKIP)
    while w.phase == "talk":
        w.tick(0.05)
    took.append(w.t - t0)
check(f"you've voted: the ones that play by themselves don't keep you waiting ({took[0]:.0f} s; with nobody but them "
      f"{took[1]:.0f})", took[0] < 6 and 8 < took[1] < 20)

# ---- its page, at every size -----------------------------------------------------------------------------------------
RG.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0]), "sleep": time.sleep})
drawn, off, blank = 0, [], []


def look(page, name):
    global drawn
    img = fine.Image.new("RGB", (page.w, page.h))
    page.draw(img, 0, 0)
    pic = img.pic if isinstance(img, fine.Fine) else img
    if len(pic.resize((64, 48)).getcolors(10000)) < 12:
        blank.append(name)
    for (x0, y0, x1, y1), what in page.taps:
        if not (-1 <= x0 < x1 <= page.w + 1 and -1 <= y0 < y1 <= page.h + 1):
            off.append((name, (x0, y0, x1, y1), what))
    drawn += 1
    return img


for (W_, H_), sc in (((640, 480), 1), ((1024, 768), 1), ((960, 540), 2)):
    fine.set_scale(sc)
    page = RG.Rotten(W_, H_)
    page.rows = [("Start", "12 playing", "start", None, False)] + [("A Pietato with a very long name indeed", "In",
                                                                    "asked", "Teal", False)] * 14
    page.crowd = [(f"P{k}", c) for k, c in enumerate(R.COLOURS)]
    page.farm()
    for row in (0, 9, 14):
        page.row = row
        look(page, ("lobby", row, W_))
    page.lead, page.host, page.words = False, "Kitchen", "You're in. Kitchen starts the game."
    look(page, ("guest", W_))
    page.lead = True
    for n, bad_, rules in ((12, (1, 5), None), (5, (2,), {"meetings": False}), (9, (2, 5), None)):
        w = R.World([(f"Pietato {k + 1}", R.COLOURS[k], k > 0) for k in range(n)], rules, random.Random(n))
        for x in w.players:
            x.rotten = x.n in bad_
        for x in w.players[1:]:
            x.mind = R.Mind(w, x)
        page.part = p = part_of(w)
        look(page, ("roles", n, W_))
        w.tick(R.ROLES + 0.01)
        for k in range(5):
            go(w, p, 1.5)
            p.press(("left", "up", "right", "down")[k % 4], clock[0])
            look(page, ("night", n, W_))
            p.held = []
        for kind, make in RP.GAMES.items():
            p.job, p.job_key = make(random.Random(1)), w.by[1].jobs[0]
            look(page, ("job", kind, W_))
        p.job = None
        p.map = True
        look(page, ("map", W_))
        p.map = False
        page.say("Something that's happened")
        w.by[1].place(*H.hides[2])
        w.by[1].hide = None if w.by[1].rotten else 2
        w.dark = 20.0
        go(w, p, 0.2)
        look(page, ("hidden, dark", n, W_))
        w.by[1].hide, w.dark, w.up = None, 0.0, 30.0
        if w.rules["meetings"]:
            w.by[3].alive = False
            w.meet(w.by[2], [1, 5.0, 24.0, 3, w.t, 5])
            go(w, p, 0.2)
            look(page, ("gather", W_))
            go(w, p, R.GATHER + 20)
            look(page, ("talk", W_))
            p.press("a", clock[0])
            look(page, ("menu", W_))
            p.press("b", clock[0])
            while w.phase == "talk":
                go(w, p, 1)
            look(page, ("count", W_))
        w.by[1].alive = False
        page.card, page.card_rows = 1, [("Go on playing", ""), ("Volume", "80"), ("Leave the game", "")]
        look(page, ("ghost, card", W_))
        page.card = None
        w.over("good", "The sun's up")
        go(w, p, 0.2)
        look(page, ("over", W_))
        page.part = None
fine.set_scale(1)
check(f"its page: {drawn} looks at it, on a GPi Case's screen, a bigger handheld's and a 4K TV's (drawn finely): who's "
      f"playing, who you "
      f"are, the night, each job, the map, hidden, the lights out, a meeting, the votes, a ghost, how it ended "
      f"{blank[:2]}",
      drawn > 90 and not blank)
check(f"...everything that can be tapped is on the screen {off[:3]}", not off)
page = RG.Rotten(640, 480)
page.farm()
w = R.World([(f"P{k + 1}", R.COLOURS[k], k > 0) for k in range(12)], None, random.Random(3))
page.part = p = part_of(w)
w.tick(R.ROLES + 0.01)
go(w, p, 1)
img = Image.new("RGB", (640, 480))
t0 = time.perf_counter()
for _ in range(60):
    clock[0] += 0.05
    page.update(0.05)
    page.draw(img, 0, 0)
each = (time.perf_counter() - t0) / 60
check(f"...a picture of the night in {each * 1000:.1f} ms here, with twelve of them (a Pi Zero 2 W has 50 for each)",
      each < 0.012)
RG.time = time
icon = [g.rotten_card(n) if hasattr(g, "rotten_card") else __import__("pitato.rottenlook",
                                                                      fromlist=["x"]).rotten_card(n) for n in (40, 132)]
check("...and a picture of its own in the Games list", [i.size for i in icon] == [(40, 40), (132, 132)]
      and icon[1].getpixel((1, 1))[3] == 0
      and icon[1].getpixel((66, 90))[3] == 255)
check("only the night's a moving picture: the pages between are drawn a few times a second", not page.paced
      and RG.Rotten(640, 480).paced and 0.1 <= page.frame_in(0) <= 0.3)

# ---- what goes between them ------------------------------------------------------------------------------------------


def until(cond, secs=6.0, *ticks):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        for t in ticks:
            t.tick(time.monotonic())
        if cond():
            return True
        time.sleep(0.005)
    return bool(cond())


t = RL.Table("Kitchen", "Blue", {"rotten": 1}, 2, random.Random(1), port=0)
port = t.open()
for url, name, colour in (("http://a", "Attic", "Blue"), ("http://b", "Den", "Red")):
    t.seats[url] = RL.Seat(url, name, colour)
    t.seats[url].how = "asked"
a = RL.Guest("127.0.0.1", port, t.host.key_for("http://a"), "Gold")
b = RL.Guest("127.0.0.1", port, t.host.key_for("http://b"), "Gold")
here = until(lambda: a.lobby and b.lobby and len(b.lobby["who"]) == 3 and len(a.lobby["who"]) == 3, 6, t, a, b)
colours = [c for _, c in a.lobby["crowd"]] if a.lobby else []
check(f"two come to the table with the keys they were given: they're in, and told who's playing ({colours}: no two "
      f"alike)", here
      and [s.how for s in t.seats.values()] == ["in", "in"] and len(set(colours)) == len(colours) == 5
      and a.lobby["host"] == "Kitchen")
a.recolour("Purple")
check("one picks another colour: everyone sees it", until(lambda: ["Attic", "Purple", False] in b.lobby["who"], 4, t, a,
                                                          b))
stranger = RL.Guest("127.0.0.1", port, "not a key at all", "Red")
gone = until(lambda: stranger.over, 5, t, a, b, stranger)
check(f"one without a key isn't let in ({stranger.over!r})", gone and len(t.seats) == 2)
rude = socket.create_connection(("127.0.0.1", port), 3)
rude.sendall(b"\x00\xff{{{ nonsense\n" * 50)
rude.close()
started = t.start(time.monotonic())
both = until(lambda: a.part and b.part and a.part.phase() == b.part.phase() == "roles", 6, t, a, b)
ns = (t.me, a.part.n if a.part else 0, b.part.n if b.part else 0)
check(f"it starts: each has its own potato {ns}, the same game", started and both and ns == (1, 2, 3) and a.part.cast
      == b.part.cast
      and a.part.cast[2][0] == "Attic" and a.part.v["rotten"] == 1)
w = t.world
for x in w.players:
    x.rotten = x.n == 5
w.left = 0.01
until(lambda: a.part.phase() == "night", 5, t, a, b)
w.by[2].place(22, 24)
w.by[3].place(24, 24)
until(lambda: abs(a.part.x - 22) < 0.1 and abs(b.part.x - 24) < 0.1, 3, t, a, b)
a.part.held = ["right"]
last = [time.monotonic()]


class Steps:                                           # (its page's own time: its part walks)
    @staticmethod
    def tick(now):
        dt, last[0] = min(0.1, now - last[0]), now
        for x in (a, b):
            if x.part is not None:
                x.part.tick(dt, now)


until(lambda: False, 0.8, t, a, b, Steps)
a.part.held = []
until(lambda: False, 0.4, t, a, b, Steps)
seen = b.part.places(time.monotonic()).get(2, (0,))[0]
check(f"one walks: the game has it there ({a.part.x:.2f}, {w.by[2].x:.2f}), and so does the other ({seen:.2f})",
      a.part.x > 24
      and abs(a.part.x - w.by[2].x) < 0.1 and abs(seen - a.part.x) < 0.2)
a.tell({"do": "mash", "arg": 3})
a.tell({"do": ["x"], "arg": {}})
a.tell({"at": [1, "x", None, 4, 5]})
a.tell({"at": "nowhere", "do": "say", "arg": [1, 2, 3, {}]})
a.tell({"whatever": 1})
for what in ("mash", "hide", "job", "vote", "search", "along", "say"):
    a.tell({"do": what, "arg": [[1], 2]})
until(lambda: any(e[1] == "no" for e in a.part.news), 3, t, a, b)
check(f"what it can't do, it's told ({[e[2]['why'] for e in a.part.news if e[1] == 'no'][:2]}); nonsense changes "
      f"nothing",
      any(e[1] == "no" for e in a.part.news) and w.by[3].alive and t.seats["http://a"].wire is not None and not a.over)
was = w.by[2].put
w.tell("light")
until(lambda: any(e[1] == "light" for e in a.part.news), 3, t, a, b)
t.seats["http://a"].wire.sock.shutdown(socket.SHUT_RDWR)
until(lambda: t.seats["http://a"].wire is None, 3, t, b)
alone = w.by[2].mind is not None and t.seats["http://a"].how == "in"
back = until(lambda: a.wire is not None and w.by[2].mind is None and t.seats["http://a"].wire is not None, 8, t, a, b)
until(lambda: False, 0.4, t, a, b, Steps)
check("cut off, its potato plays on by itself; back, it's its own again, from where it's got to", alone and back
      and a.part.phase() == "night" and abs(a.part.x - w.by[2].x) < 0.15 and a.part.n == 2 and w.by[2].put > was)
check(f"...and what happened before isn't news to it again ({[e[1] for e in a.part.news]})",
      not any(e[1] == "light" for e in a.part.news))
b.leave()
until(lambda: t.seats["http://b"].how == "ask", 4, t, a)
check(f"one leaves: its potato plays on, and its row says so ({t.seats['http://b'].note!r})", w.by[3].mind is not None
      and t.seats["http://b"].wire is None and t.seats["http://b"].note == "Left")
t.stop()
check("the one that started it goes back to who's playing: so do the others", until(lambda: a.part is None and a.lobby,
        4, t, a)
      and [x[0] for x in a.lobby["who"]] == ["Kitchen", "Attic"])
t.start(time.monotonic())
until(lambda: a.part and a.part.phase(), 4, t, a)
t.close()
over = until(lambda: a.over, 5, a)
check(f"...and when it leaves, it's over for all of them ({a.over!r})", over and a.over == "Kitchen ended the game")
quiet = RL.Guest("127.0.0.1", port, "nobody's there any more", "Red")
RL.BACK, keep = 1.5, RL.BACK
check(f"nobody there to go to: it says so, after a while ({quiet.over!r})", until(lambda: quiet.over, 8, quiet)
      and "couldn't be reached" in quiet.over)
RL.BACK = keep
a1, b1 = socket.socketpair()
wire = RL.Wire(a1).start()
for _ in range(400):
    if not wire.send({"x": "y" * 2000}):
        break
check(f"one that takes nothing for long is let go of ({wire.over}): nothing waits on it", wire.over
      == "it isn't listening")
b1.close()
a1, b1 = socket.socketpair()
wire = RL.Wire(a1).start()
wire.heard -= RL.SILENT + 1
check(f"...and one that says nothing for long ({'' if wire.look(time.monotonic()) else wire.over})", wire.over
      == "it went quiet")
b1.close()

# ---- in media mode ---------------------------------------------------------------------------------------------------
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/mcache"; g.PADS_FILE = S + "/pads.json"
g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"
import gk_static  # noqa: E402
gk_static.use_home(g, HOME)
json.dump({"settings": {}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: HOME
real_run = subprocess.run
subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
                                       if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) in
                                       {"chvt", "fgconsole", "setterm", "amixer", "iw", "iwgetid", "nmcli", "vcgencmd"}
                                       else real_run(cmd, *a, **k))
sounds = []
RS.subprocess = type("Sub", (), {"run": staticmethod(lambda cmd, **k: sounds.append((cmd, k.get("input") or b""))),
                                 "DEVNULL": subprocess.DEVNULL, "SubprocessError": subprocess.SubprocessError})


class FB:
    w, h = 640, 480
    real_w, real_h = 640, 480
    s = 1
    last = None
    frames = 0
    def show(self, img): FB.last = img.copy(); FB.frames += 1; self.frames = FB.frames
    def show_part(self, img, box): self.show(img)
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB
m = g.Media()
m.enter()
m.set_setting("name", "den")
toasts = []
was_toast = m.toast
m.toast = lambda text, secs=4: (toasts.append(text), was_toast(text, secs))[1]
control = g.Control()
server = g.serve_control(m, control, port=0, key="k" * 32)
open(S + "/control-key", "w").write("k" * 32)


def spin(secs=0.3, cond=None):
    """This one's main loop, a while: its ticks, its pictures, and what its web page was asked by another."""
    end = time.monotonic() + secs
    while True:
        for job in control.take():
            try:
                out = m.web_command(job["cmd"])
            except Exception as ex:
                out = {"error": repr(ex)}
            control.done(job, out)
        m.tick()
        if m.dirty:
            m.flush()
        if cond is not None and cond():
            return True
        if time.monotonic() >= end:
            return bool(cond()) if cond is not None else None
        time.sleep(0.005)


def rows():
    return {r[0]: r[1] for r in m.sims["rotten"].rows}


def pick(name):
    """▼ till that row's picked."""
    for _ in range(40):
        spin(0.02)
        page = m.sims["rotten"]
        if page.rows[m.spuds.row][0] == name:
            return True
        m.press("down")
    return False


games = g.LIBRARY.index(next(t for t in g.LIBRARY if t["name"] == "Games"))
m.open_app(games)
spin(0.1)
titles = [it["title"] for it in m.tab_items()]
check(f"Games has it, after Snake ({titles[:3]}), with its own picture", titles[:2] == ["Snake", "Rotten"]
      and m.game_pic(m.tab_items()[1], "panel") is not None
      and m.game_pic(m.tab_items()[1], "panel").tobytes() != m.game_pic(m.tab_items()[0], "panel").tobytes()
      and g.app_named("rotten") == "Rotten")
m.sels[m.tab] = 1
m.press("a")
spin(0.4)
r = rows()
check(f"opened: Start's picked, eight of you with seven bots, so two are rotten ({list(r.items())[:2]}, "
      f"{r.get('Rotten ones')!r}); none of your "
      f"others is on, and it says so", m.rotten_shown() and m.sims["rotten"].row == 0 and r["Start"] == "8 playing"
      and r["Rotten ones"] == "Auto (2)" and "None of your other Pietatos is on" in r and r["Extra bots"] == "7")
pick("Extra bots")
for _ in range(7):
    m.press("left")
spin(0.1)
few = rows()["Start"]
m.press("start")
spin(0.1)
check(f"no bots, and nobody else ({few!r}): it can't start, and says why ({toasts[-1:]})", few == "It takes 4"
      and "It takes 4" in toasts[-1] and m.spuds.part is None)
for _ in range(5):
    m.press("right")
pick("Night")
m.press("right")
pick("Meetings")
m.press("left"), m.press("left")
spin(0.1)
r = rows()
rules = m.rotten_rules()
check(f"its rows change with ◀▶ ({r['Extra bots']}, {r['Night']}, {r['Meetings']!r}), and are kept", rules
      == {"rotten": 0, "night": "Long",
      "meetings": False, "talk": "Normal", "skill": "Normal"} and r["Extra bots"] == "5" and r["Meetings"]
      == "Off: hide and seek"
      and m.setting("rotten_night") == "Long")
m.press("right"), m.press("right")
pick("Night"), m.press("left")
pick("You")
m.press("right")
spin(0.1)
check(f"your colour, one nobody has ({rows()['You']})", rows()["You"] not in ("Blue",) and m.setting("rotten_colour")
      == rows()["You"])
sounds.clear()
f0 = FB.frames
spin(1.0)
idle = FB.frames - f0
m.press("start")
spin(0.3)
w = m.spuds.table.world
check(f"START starts it from any row: who you are, first; a sound ({len(sounds)}: {sounds and sounds[0][0][0]}); that "
      f"page was drawn "
      f"{idle} times in a second", m.spuds.part.phase() == "roles" and len(w.players) == 6 and w.by[1].name == "den"
      and len(sounds) == 1 and sounds[0][0][0] == "aplay" and len(sounds[0][1]) > 50000 and idle <= 7)
spin(8, lambda: m.spuds.part.phase() == "night")
for x in w.players:                                    # (the rest of it, as this test has it)
    x.mind = None
    x.rotten = x.n == 2
w.by[1].place(24, 24)
spin(0.3)
page, part = m.sims["rotten"], m.spuds.part
holds = (m.web_holds(), m.holds_buttons())
f0, x0 = FB.frames, part.x
m.press("right")
spin(0.8)
m.release("right")
spin(0.1)
x1 = part.x
spin(0.3)
check(f"the night: the d-pad held walks it ({x1 - x0:.1f} tiles), let go it stands; held from the web page's remote "
      f"too; "
      f"{(FB.frames - f0) / 1.2:.0f} pictures a second", holds == (True, True) and 2.5 < x1 - x0 < 4.4 and part.x == x1
      and FB.frames - f0 >= 15)


class Stick:
    """A controller: its left stick (-127 to 127 each way), and whether its d-pad's apart from it."""
    def __init__(self, lx=0, ly=0, apart=True, gone=False):
        self.at, self.apart, self.gone = (lx, ly), apart, gone

    def dpad_apart(self):
        return self.apart

    def sticks_now(self):
        if self.gone:
            raise OSError("unplugged")
        return [("lx", self.at[0]), ("ly", self.at[1]), ("rx", 0), ("ry", 99)]


stick, no_sticks = Stick(), (m.rotten_stick(), getattr(m, "pads", None))
m.pads = SimpleNamespace(by_path={"a": Stick(127, 0, apart=False), "b": SimpleNamespace(kind="pilot"),
                                  "c": Stick(gone=True), "d": stick})
ways = {}
for name, at in (("at rest (never quite in the middle)", (14, -11)), ("right over", (127, 0)),
                 ("half way right", (64, 0)), ("up and left, right over", (-127, -127))):
    stick.at = at
    ways[name] = tuple(round(v, 2) for v in m.rotten_stick())
check(f"a controller's left stick, as far as it's pushed: {ways} (a d-pad that is the stick's own axes, a GPi Case's, "
      f"is the d-pad; another of yours controlling this one sends buttons; one just unplugged: none of them; and with "
      f"no controllers, nothing: {no_sticks[0]})",
      ways["at rest (never quite in the middle)"] == (0.0, 0.0) == no_sticks[0] and ways["right over"] == (1.0, 0.0)
      and 0.25 < ways["half way right"][0] < 0.55 and ways["half way right"][1] == 0.0
      and ways["up and left, right over"] == (-0.71, -0.71))
stick.at, x0 = (-127, 0), part.x
spin(0.6)
x1, stick.at = part.x, (0, 0)
spin(0.2)
x2 = part.x
spin(0.2)
check(f"...it walks your potato too ({x1 - x0:.1f} tiles in 0.6 s, pushed left), and let go of, it stands",
      -3.4 < x1 - x0 < -1.5 and part.x == x2)
m.pads = no_sticks[1]
m.press("select")
spin(0.1)
m.press("a")
m.press("select")
spin(0.1)
on_map = part.map
m.press("b")
spin(0.1)
closed, card = not part.map, page.card
m.press("start")
spin(0.1)
words = [t for t, _ in page.card_rows]
m.press("down"), m.press("right")
vol = m.volume
m.press("down"), m.press("a")
spin(0.1)
quiet = m.setting("rotten_sounds")
m.press("a")
m.press("b")
spin(0.1)
check(f"SELECT is the map, B shuts it; START's card ({words}): the volume, its sounds off and on", on_map and closed
      and card is None
      and quiet == "Off" and m.setting("rotten_sounds") == "On" and page.card is None and w.phase == "night"
      and m.volume == vol)
sounds.clear()
w.dark_wait = 0
w.by[2].hungry = 0
w.do(2, "dark")
spin(0.4)
said = page.notice
w.dark = 0.01
spin(0.4)
w.by[2].place(part.x + 0.5, part.y)
w.do(2, "mash", 1)
spin(0.4)
check(f"what happens is said over it ({said!r}; {page.notice!r}), the lights going and coming with a sound, being "
      f"mashed without one "
      f"(nobody in the room should know)", "fuse box" in said and page.notice.startswith("Russet mashed you")
      and len(sounds) == 2)
w.over("rotten", "There aren't enough good ones left")
spin(0.4)
lost = (part.phase(), len(sounds) - 2)
m.press("a")
spin(0.3)
again = m.spuds.table.world
check("over: a sound, and A plays again, with the same ones", lost == ("over", 1) and again is not w and again.phase
      == "roles"
      and [x.name for x in again.players] == [x.name for x in w.players])
spin(8, lambda: m.spuds.part.phase() == "night")
first = m.sim_home()
spin(0.1)
card = m.sims["rotten"].card
m.press("up")
m.press("a")
spin(0.2)
ended = m.spuds.part is None and m.rotten_shown()
m.press("b")
spin(0.1)
check("HOME in a game is START's card, End the game goes back to who's playing, and B from there to Games", first
      and card == 0
      and ended and m.spuds is None and g.LIBRARY[m.tab]["name"] == "Games")
m.open_app(m.rotten_index())
spin(0.2)
m.press("a")
spin(0.2)
started = m.spuds.part is not None
m.go_home()
spin(0.2)
check("left some other way (another page opened), the game's gone too", started and m.spuds is None
      and m.sims["rotten"].part is None)
m.open_app(m.rotten_index())
spin(0.2)
m.press("a")
spin(0.2)
m.spuds.table.world.tick = lambda dt: 1 / 0
spin(0.3)
check(f"something wrong in it: it's over, and says so ({toasts[-1]!r}); media mode goes on", m.spuds is None
      and "went wrong" in toasts[-1] and g.LIBRARY[m.tab]["name"] == "Games")
taps = m.sims["rotten"]
m.open_app(m.rotten_index())
spin(0.3)
box = next(b for b, what in taps.taps if what == ("rotten", "row", 1))
for name in m.web_tap((box[0] + box[2]) / 2, (box[1] + box[3]) / 2):
    m.press(name)
check("a tap on the web page's copy of it: that row, and A", m.spuds.row == 1)
m.go_home()
spin(0.2)

# ---- two Pietatos ----------------------------------------------------------------------------------------------------
sys.path.append(ROOT + "/pitato")
import webui  # noqa: E402
webui.HOME, webui.STATIC, webui.STATE_FILE = HOME, S + "/static", g.STATE_FILE
webui.CONTROL, webui.CONTROL_KEY = ("127.0.0.1", server.server_address[1]), S + "/control-key"
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from werkzeug.serving import make_server  # noqa: E402
web = make_server("127.0.0.1", 0, webui.app, threaded=True)
threading.Thread(target=web.serve_forever, daemon=True).start()
MINE = f"http://127.0.0.1:{web.server_port}"
TV, LOG = S + "/tv", S + "/tv.log"
os.makedirs(TV)
open(LOG, "w").close()
tv = subprocess.Popen([sys.executable, TESTS + "/peer_pietato.py", TV, LOG, "tv", MINE, "den"], stdin=subprocess.PIPE,
                      stdout=subprocess.PIPE, stderr=open(S + "/tv.err", "w"), text=True, bufsize=1,
                      env=dict(os.environ, PITATO_SAYS="1"))
line = tv.stdout.readline().split()
if line[:1] != ["READY"]:
    print("FAIL the TV's Pietato didn't start", line)
    sys.exit(1)
THEIRS, reply = line[1], []


def tv_do(text):
    """Said to the TV (waiting for its answer on a thread: this one's main loop goes on meanwhile)."""
    n = len(reply)
    threading.Thread(target=lambda: (tv.stdin.write(text + "\n"), tv.stdin.flush(),
                                     reply.append(tv.stdout.readline().strip())),
                     daemon=True).start()
    spin(10, lambda: len(reply) > n)
    return reply[-1] if len(reply) > n else ""


def there():
    return json.loads(tv_do("rotten") or "null") or {}


def tv_state():
    return json.loads(tv_do("state") or "{}")


def spoken():
    return [x["said"] for x in map(json.loads, open(LOG)) if "said" in x]


bad_kind = webui.app.test_client().post("/api/rotten", json={"kind": "dance"}).status_code
nobody = m.web_command({"cmd": "rotten", "kind": "invite", "key": "k" * 20, "port": 5449, "v": RL.ROTTEN_V,
                        "from": "10.0.0.9"})
check(f"the web page takes what your Pietatos say of the game, and only that ({bad_kind}); only from one of yours "
      f"({nobody.get('error')!r})",
      bad_kind == 400 and "/api/rotten" in webui.PEER_PATHS and not nobody["ok"] and getattr(m, "invite", None) is None)
m.pie.heard[THEIRS] = {"host": "tv", "seen": time.time() + 3600, "peer": True, "accent": "Red"}
m.open_app(m.rotten_index())
spin(1.3)
check(f"another of yours is on: it has a row, in its own colour ({rows().get('tv')!r}, "
      f"{m.spuds.table.seats[THEIRS].colour})",
      rows().get("tv") == "Ask" and m.spuds.table.seats[THEIRS].colour == "Red" and rows()["Start"] == "6 playing")
pick("tv")
m.press("a")
spin(0.8)
st, asking = tv_state(), rows()["tv"]
tv_do("press b")
spin(2, lambda: rows()["tv"] == "No thanks")
check(f"A asks it ({asking!r}): it's asked on its screen ({st['view']}, {(st['invite'] or {}).get('host')}); B there, "
      f"and this one says so "
      f"({rows()['tv']!r})", asking.startswith("Asking…") and st["view"] == "invite" and st["invite"]["rotten"]
      and st["invite"]["host"] == "den"
      and rows()["tv"] == "No thanks" and tv_state()["view"] == "home")
m.press("a")
spin(0.8)
tv_do("expire")
spin(2, lambda: rows()["tv"] == "Didn't answer")
late = rows()["tv"]
m.press("a")
spin(0.8)
m.press("left")
spin(0.8)
check(f"not answered in time: {late!r}; asked, and then not wanted after all ({rows()['tv']!r}): the ask goes from its "
      f"screen",
      late == "Didn't answer" and rows()["tv"] == "Not playing" and tv_state()["view"] == "home")
m.press("a")
spin(0.8)
tv_do("press a")
spin(3, lambda: rows()["tv"] == "In")
spin(0.5)
t = there()
check(f"A there: it's in ({toasts[-1]!r}), and has who's playing on its own screen ({t.get('words')!r})", rows()["tv"]
      == "In"
      and toasts[-1] == "tv is in" and t["lead"] is False and t["leader"] == "den" and ["den", "", "in",
              m.spuds.table.colour, False] in t["rows"]
      and t["rows"][0][1] == "Blue" or t["rows"][0][1] == "Green")
c0 = t["rows"][0][1]
tv_do("press right")
spin(0.5)
c1 = there()["rows"][0][1]
check(f"it picks its colour there ({c0} -> {c1}), and this one has it", c0 != c1 == m.spuds.table.seats[THEIRS].colour)
m.press("start")
spin(0.5)
w, t = m.spuds.table.world, there()
n = t["n"]
check(f"started here: the same game there, its own potato ({t['cast'].get(str(n))})", t["phase"] == "roles"
      == m.spuds.part.phase() and n == 2
      and t["cast"][str(n)][0] == "tv" and len(t["cast"]) == 7)
for x in w.players:
    x.rotten = x.n == 3
    if x.n > 2:
        x.mind = None
w.left = 0.01
spin(1, lambda: m.spuds.part.phase() == "night")
w.by[2].place(22, 24)
spin(0.5)
t0 = there()
tv_do("press right")
spin(0.6)
tv_do("release right")
spin(0.5)
t1 = there()
check(f"the d-pad there walks it: {t0['at'][0]:.1f} -> {t1['at'][0]:.1f}, and here it's at {w.by[2].x:.1f}",
      t1["at"][0] > t0["at"][0] + 1.5
      and abs(t1["at"][0] - w.by[2].x) < 0.1 and t1["view"]["bad"] == [])
busy = m.web_command({"cmd": "together", "kind": "ask", "title": "x", "system": "nes", "size": 1, "name": "x",
                      "sha": "", "from": "127.0.0.1"})
why = m.rotten_busy()
check(f"in a game, this one isn't asked to anything else ({why!r})", why == "It's in another game of Rotten"
      and not busy.get("ok"))
w.up = 60
w.by[1].place(*H.beside((29, 21)))
spin(0.3)
m.press("a")
spin(5, lambda: w.phase == "talk")
spin(0.3)
tv_do("press y"), tv_do("press a")
spin(0.3)
tv_do("press x")
m.press("a"), m.press("a")
spin(0.4)
t = there()
check(f"a meeting, on both: what's said there is heard here ({[list(x) for x in w.meeting['says']]}), and a vote each "
      f"({w.meeting['votes']})",
      t["phase"] == "talk" and list(w.meeting["says"][0][:2]) == [2, "was"] and w.meeting["votes"].get(2) == 0
      and 1 in w.meeting["votes"]
      and t["view"]["meeting"]["voted"] == [1, 2])
tv_do("simhome")
for _ in range(3):
    tv_do("press down")
tv_do("press a")
spin(1.0)
check(f"Leave the game there: it's back where it was ({tv_state()['view']}), its potato plays on here ({w.by[2].bot}), "
      f"and this one says so "
      f"({toasts[-1]!r})", there() == {} and tv_state()["view"] == "home" and w.by[2].bot and "tv left" in toasts)
m.spuds.table.stop()
spin(0.2)
pick("tv")
m.press("right")
spin(2.2)
said = spoken()
check(f"◀▶ makes it a bot ({rows()['tv']!r}): it says it's in, out loud, there ({said})", rows()["tv"] == "Bot"
      and said == ["I'm in."]
      and m.setting("rotten_are_bots") == ["tv"] and rows().get("Bots talk out loud") == "On")
m.press("start")
spin(0.3)
w = m.spuds.table.world
bot = next(x for x in w.players if x.name == "tv")
w.left = 0.01
spin(1, lambda: w.phase == "night")
for x in w.players:
    x.rotten = x.n == 5
    if x.n != bot.n:
        x.mind = None
w.up = 60
w.by[1].place(*H.beside((29, 21)))
spin(0.3)
m.press("a")
spin(5, lambda: w.phase == "talk")
bot.mind.says = [(0.0, ("saw", 1, "barn"))]
spin(4, lambda: len(spoken()) > 1)
check(f"...it plays by itself, and what it says in a meeting it says out loud there ({spoken()[1:]})", bot.bot
      and bot.mind is not None
      and "I saw den in the barn." in spoken())
m.go_home()
spin(0.3)
m.open_app(m.rotten_index())
spin(1.3)
check(f"the next time, it's a bot still ({rows().get('tv')!r}), and needn't say so again", rows().get("tv") == "Bot"
      and spoken().count("I'm in.") == 1)
m.go_home()
spin(0.2)
m.open_app(m.rotten_index())
spin(0.2)
m.spuds.was, m.proc, m.kind = ("now", m.tab_index("files"), 0), type("P", (), {"poll": lambda s: None})(), "audio"
m.rotten_leave()
back = (m.view, m.tab)
m.proc = m.kind = None
m.go_home()
spin(0.1)
check(f"asked in from Now playing: back to it after, with your music still on {back}",
      back == ("now", m.tab_index("files")) and m.spuds is None)
m.rest_start()
was = m.resting
ask = {"cmd": "rotten", "kind": "invite", "key": "k" * 20, "port": 5449, "v": RL.ROTTEN_V, "from": "127.0.0.1"}
old = m.web_command(dict(ask, v=RL.ROTTEN_V + 1))
got = m.web_command(ask)
m.rests = lambda: True                                 # (its battery saver's on)
m.stirred = -1e9
spin(0.3)
awake, shown = not m.resting, m.view == "invite" and m.invite["host"] == "tv"
twice = m.web_command(ask)
m.press("b")
spin(0.2)
check(f"asked while its screen's resting: it wakes, and stays awake while it's asking; one thing at a time "
      f"({twice.get('error')!r}), and not by one with another version of it ({old.get('error')!r})", was and got["ok"]
      and awake and shown and not twice["ok"] and old.get("error") == "Needs updating" and m.view == "home")
del m.rests
no = {}
for name, busy in (("game", type("Game", (), {"attract": False, "ended": False})()), ("party", {"lead": True}),
                   ("prog", object()), ("view", "photo")):
    was = getattr(m, name)
    setattr(m, name, busy)
    no[name] = m.web_command(ask).get("error")
    setattr(m, name, was)
check(f"asked while it's in a game, in a party, or has something else on its screen: no, and why ({no})",
      no == {"game": "It's playing a game", "party": "It's in a party", "prog": "It's busy", "view": "It's busy"}
      and m.invite is None and m.view == "home")
got, m.walkie_voice, m.voice.get = [], lambda: None, lambda vid: got.append(vid) or True
m.voice.supported = lambda: True
mute = m.web_command({"cmd": "rotten", "kind": "say", "text": "Hello", "from": "127.0.0.1"})
check(f"asked to say something with no voice here: it says it has none, and gets one for next time ({mute}, {got})",
      mute == {"ok": True, "voice": False} and len(got) == 1 and not m.rotten_says)
tv_do("quit")
errs = [x for x in open(S + "/tv.err") if "Traceback" in x or "Error" in x]
check(f"nothing went wrong there meanwhile {errs[:2]}", not errs)
tv.terminate()
web.shutdown()
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
sys.stdout.flush()
os._exit(0 if all(ok_all) else 1)
