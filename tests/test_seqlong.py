"""The Sequencer made longer by your other Pietatos (pitato/seqlink.py, screens/seqlong.py, beatlink.py). What they
share, on its own: changed on any of them, at once, some of it lost on the way or coming twice or late, they all end up
with the same; nonsense, and what another can't change, left out; kept for the next time, its rows matched by their
sounds. The beat: when the Pietato that set it goes, one of those left has set it, and the other's in step with that.
The player: a TV that plays everything late, made up for. The page: its steps numbered on from the one before's, the
column lit only while the bar's on its own steps, a block for each Pietato. Then three Pietatos, each a process of its
own with its own address, a clock hundreds of seconds from the others' and a pretend sound card, one with a card whose
buffer's three times what it's asked for, one on WiFi that loses a third of what it says and brings the rest late: Add
a Pietato (only where there's another on), an older one and a busy one said so; one added opens by itself with the next
sixteen steps; the same loop on all of them, heard at the same moments; a cell, the key, the lead, the tempo, a row
changed on any, on all; ▶ past the last step to the next one's; each playing its own; a recording of one's, on the
others too, recorded over and deleted; HOME on one, one taken out, and HOME on the first; what they had before, back;
one that's gone, and the first one gone."""
import json, math, os, random, shutil, subprocess, sys, threading, time, wave
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
sys.path.insert(0, ROOT)
import numpy as np

S = SP + "/t_seqlong"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S)
ok_all = []
RATE = 48000
ONLY = sys.argv[1:]


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=8.0, step=0.03):
    """What cond() comes to say, once it says something, or at last."""
    end = time.monotonic() + secs
    while True:
        got = cond()
        if got or time.monotonic() >= end:
            return got
        time.sleep(step)


# a pretend aplay: plays what it's given at the sound card's rate, with a buffer as long as it's told, and logs each
# period (when it went in, where in the stream, how loud, its first sound) and when it started
APLAY = '''#!/usr/bin/env python3
import os, sys, time
import numpy as np
args = sys.argv[1:]
rate = int(args[args.index("-r") + 1]) if "-r" in args else 48000
buf = next((int(a.split("=")[1]) for a in args if a.startswith("--buffer-time=")), 100000)
per = next((int(a.split("=")[1]) for a in args if a.startswith("--period-time=")), 20000)
log = open(os.environ["FAKE_APLAY_LOG"], "a", buffering=1)
if os.environ.get("FAKE_APLAY_GIVES"):      # (another buffer than it's asked for; the kernel says so)
    buf, per = (int(v) for v in os.environ["FAKE_APLAY_GIVES"].split(","))
    d = os.environ["PITATO_ASOUND"] + "/card0/pcm0p/sub0"
    os.makedirs(d, exist_ok=True)
    for name, text in (("hw_params", f"rate: {rate} ({rate}/1)\\nbuffer_size: {buf * rate // 1000000}\\n"),
                       ("sw_params", f"stop_threshold: {buf * rate // 1000000}\\n"),
                       ("status", f"state: RUNNING\\nowner_pid   : {os.getpid()}\\n")):
        open(d + "/" + name, "w").write(text)
pf, bf = per * rate // 1000000, buf * rate // 1000000
start, offset, written = None, 0, 0
def whole(n):
    out = b""
    while len(out) < n:
        d = os.read(0, n - len(out))
        if not d:
            return None
        out += d
    return out
while True:
    data = whole(pf * 4)
    if data is None:
        break
    while True:
        now = time.monotonic()
        played = offset if start is None else offset + int((now - start) * rate)
        if start is not None and played >= written:
            sys.stderr.write("underrun!!! (at least 1.000 ms long)\\n"); sys.stderr.flush()
            start, offset, played = None, written, written
        if written - played + pf <= bf:
            break
        time.sleep(0.0004)
    x = np.frombuffer(data, dtype="<i2").reshape(-1, 2).astype(np.int64)
    loud = np.nonzero(np.abs(x).max(axis=1) > 200)[0]
    log.write(f"{written} {int(np.abs(x).max())} {int(loud[0]) if len(loud) else -1}\\n")
    written += pf
    if start is None and written - offset + pf > bf:
        start = time.monotonic()
        log.write(f"# start {start:.6f} at {offset}\\n")
'''


def heard(log, since=0.0):
    """When each sound was heard that came after silence, by this machine's clock: [when]."""
    start = offset = None
    out, quiet = [], True
    for ln in open(log).read().splitlines():
        words = ln.split()
        if ln.startswith("# start"):
            start, offset = float(words[2]), int(words[4])
        elif len(words) == 3 and start is not None:
            at, first = int(words[0]), int(words[2])
            when = start + (at + first - offset) / RATE
            if first >= 0 and quiet and when >= since:
                out.append(when)
            quiet = first < 0
    return out


def wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(np.asarray(x, dtype="<i2").tobytes())
    return path


def beep(path, f=1000.0, secs=0.03):
    t = np.arange(int(secs * RATE)) / RATE
    return wav(path, np.sin(2 * np.pi * f * t) * 20000 * np.minimum(1.0, (secs - t) * 400))


KICK, SNARE, HAT = ("Starter/Kick.wav", "Starter/Snare.wav", "Starter/Hi-hat.wav")

# ---- what they share, on its own -------------------------------------------------------------------------------------
if not ONLY or "link" in ONLY:
    from pitato import seqlink as L
    from pitato import sequencer as SQ

    def new(me="den", word=None):
        return L.Long(me, "den", word)

    a = new()
    b, c = new("kit", a.word), new("att", a.word)
    grid, notes = SQ.born(5, 3)
    for k, v in (("who", [["den", "Den", ""], ["kit", "Kitchen", "10.0.0.7"], ["att", "Attic", "10.0.0.8"]]),
                 ("rows", [["r1", KICK, None], ["r2", "Dog bark.wav", ["kit", 4000, "ab" * 20]]]),
                 ("tone", "Tones/Pluck"),
                 ("key", "C"), ("scale", "Minor"), ("how", "all"), ("on", None)):
        a.put(k, v)
    a.put_tune("den", grid, notes)

    def said(x):
        return [m["s"] for m in json.loads(json.dumps(x.says()))]

    def same(*xs):
        return all({k: v for k, v in x.keys.items()} == {k: v for k, v in xs[0].keys.items()} for x in xs)

    for s in said(a):
        b.take(s); c.take(s)
    check(f"what one has, told to the others ({len(said(a))} message): the same on each: whose steps are whose, its "
          f"rows, its tune", same(a, b, c) and b.tune("den") == [grid, notes] and b.place("att") == 2
          and b.name("kit") == "Kitchen" and b.bars() == 3 and b.rows()[1][2] == ["kit", 4000, "ab" * 20])
    rng = random.Random(3)
    them = [a, b, c]
    for _ in range(300):                               # (each changes things as it likes; what it says gets there, or
        x = rng.choice(them)                           #  not, or twice, or later than what came after it)
        what = rng.randrange(6)
        if what < 3:
            who = rng.choice(("den", "kit", "att"))
            g, n = x.tune(who)
            r, k = rng.randrange(len(g)), rng.randrange(16)
            g[r][k] = not g[r][k]
            n[k] = rng.randrange(8)
            x.put_tune(who, g, n)
        elif what == 3:
            x.put("key", rng.choice(("C", "D", "E")))
        elif what == 4:
            x.put("on", rng.choice((None, 4.0, 8.0)))
        else:
            rows = [list(r) for r in x.rows()]
            if len(rows) < 6 and rng.random() < 0.6:
                rows.append([x.new_row(), SNARE, None])
            elif len(rows) > 1:
                rows.pop(rng.randrange(len(rows)))
            x.put("rows", rows)
        for y in them:
            if y is not x and rng.random() < 0.6:
                for s in said(x):
                    y.take(s)
    apart = not same(a, b, c)
    for _ in range(2):                                 # (then each says all of it, as each does every second)
        for x in them:
            for s in said(x):
                for y in them:
                    y.take(s)
    check(f"changed on all three at once, a lot of what's said lost on the way (they were {'' if apart else 'not '}"
          f"apart): once each has said all of it, they've the same ({len(a.rows())} rows, in {a.get('key')})",
          apart and same(a, b, c) and all(a.tune(w) == c.tune(w) == b.tune(w) for w in ("den", "kit", "att")))
    was = json.dumps(a.keys, sort_keys=True)
    nonsense = [None, 5, [], {"key": 1}, {"key": [9999, "kit"]}, {"key": [9999, "kit", "H"]},
                {"key": ["9", "kit", "D"]},
                {"key": [True, "kit", "D"]}, {"key": [9999, "k t", "D"]}, {"on": [9999, "kit", float("nan")]},
                {"on": [9999, "kit", True]}, {"tone": [9999, "kit", "Starter/Kick.wav"]}, {"rows": [9999, "kit", []]},
                {"rows": [9999, "kit", [["r1", "x" * 300, None]]]}, {"rows": [9999, "kit", [["r1", KICK, None]] * 2]},
                {"rows": [9999, "kit", [[f"r{k}", KICK, None] for k in range(8)]]},
                {"rows": [9999, "kit", [["r1", "a.wav", ["kit", -1, "ab" * 20]]]]},
                {"rows": [9999, "kit", [["r1", "a.wav", ["kit", 100, "../../etc"]]]]},
                {"p:kit": [9999, "kit", {"c": {"r1": "zzzz"}, "l": "0000", "n": "0" * 16, "x": 1}]},
                {"p:kit": [9999, "kit", {"c": {}, "l": "0000", "n": "9" * 16}]}, {"p:a b": [9999, "kit", {}]},
                {"odd": [9999, "kit", 1]}, {"key": [1 << 60, "kit", "D"]}]
    for s in nonsense:
        a.take(s)
    left = json.dumps(a.keys, sort_keys=True) if json.dumps(a.keys, sort_keys=True) != was else was
    odd = a.get("p:kit")["c"]
    a.take({"who": [9999, "kit", [["kit", "Kitchen", ""]]]})
    check(f"nonsense said to one: nothing changes ({len(nonsense)} kinds of it; a row's cells that aren't cells are "
          f"left out: {odd}); nor is it for one that was added to say who's in it ({a.bars()} still are)",
          (left == was or odd == {}) and a.bars() == 3 and a.get("key") in ("C", "D", "E"))

    a = new()
    a.put("who", [["den", "Den", ""], ["kit", "Kitchen", "10.0.0.7"]])
    a.put("rows", [["r1", KICK, None]])
    a.put("key", "C"); a.put("scale", "Major")
    a.put_tune("den", [[k == 0 for k in range(16)], [k == 4 for k in range(16)]], [0] * 16)
    a.put_tune("kit", [[k == 8 for k in range(16)], [False] * 16], [0] * 16)
    a.put("on", a.anchor(101.3))
    hits, long = a.hits([KICK, "Tones/Pluck"])
    at = [a.at(b_) for b_ in (100.0, 103.9, 104.0, 107.9, 108.0)]
    check(f"playing, from the bar the beat's in ({a.get('on')}): the first one's steps, then the other's ({at}), and "
          f"what each one's player has of it goes round in {long} beats ({[(p, s_) for p, s_, _, _ in hits]})",
          a.get("on") == 100.0 and at == [(0, 0), (0, 15), (1, 0), (1, 15), (0, 0)] and long == 8
          and sorted((p, s_) for p, s_, _, _ in hits) == sorted([((100 + 0) % 8, KICK), ((100 + 1) % 8, "Tones/Pluck"),
                                                                 ((100 + 4 + 2) % 8, KICK)]))
    a.put("how", "own")
    mine = a.hits([KICK, "Tones/Pluck"])[0]
    a.me = "kit"
    theirs = a.hits([KICK, "Tones/Pluck"])[0]
    a.me = "den"
    check(f"...each its own steps, taking turns: {len(mine)} and {len(theirs)} of those {len(hits)}",
          sorted(mine + theirs) == sorted(hits) and len(mine) == 2 and len(theirs) == 1)
    big = L.Long("den", "den")
    big.put("who", [[f"{k:032x}", "A long name for a Pietato, forty letters", f"192.168.100.10{k}"] for k in range(8)])
    big.put("rows", [[f"r{k}", "A recording with quite a long name of its own.wav", [f"{k:032x}", 4 << 20, "ab" * 20]]
                     for k in range(7)])
    for k in range(8):
        big.put_tune(f"{k:032x}", [[True] * 16] * 8, [7] * 16)
    sizes = [len(json.dumps(dict(m, k="pietato-beat"), separators=(",", ":"))) for m in big.says()]
    check(f"as big as one can be, eight Pietatos and eight rows of recordings: {len(sizes)} messages, each no bigger "
          f"than goes in one piece on any network ({max(sizes)} bytes)", max(sizes) <= 1400 and len(sizes) <= 6)

    text = L.kept_dumps(a, [KICK], {"old": a.get("p:den")})
    rows, how, parts = L.kept_loads(text)
    K = [("r1", KICK), ("r2", SNARE), ("r3", HAT)]
    got = [L.matched(K, x) for x in ([KICK, SNARE, HAT], [KICK, "Clap", HAT], [KICK, HAT], [KICK, SNARE, HAT, "Tom"],
                                     ["Tom", KICK, SNARE, HAT])]
    check(f"the others' steps kept for the next time, those of one that wasn't in it now too ({list(parts)}), and what "
          f"each plays ({how}); nonsense: nothing kept; its rows found again by their sounds, one that's changed since "
          f"by its place, a new one as new ({got[1:]})", rows == [("r1", KICK)] and how == "own"
          and parts["kit"] == a.get("p:kit") and list(parts) == ["old", "kit"]
          and L.kept_loads("nonsense") == L.kept_loads("[1]") == L.kept_loads(None) == ([], "all", {})
          and got == [["r1", "r2", "r3"], ["r1", "r2", "r3"], ["r1", "r3"], ["r1", "r2", "r3", None],
                      [None, "r1", "r2", "r3"]])

# ---- the beat, the one that set it gone ------------------------------------------------------------------------------
if not ONLY or "beat" in ONLY:
    import pitato.beatlink as BL
    PORT, ahead = 25481, {"pie-a": 0.0, "pie-b": 500.0, "pie-c": 9000.0}
    host = {"pie-a": "127.0.0.21", "pie-b": "127.0.0.22", "pie-c": "127.0.0.23"}
    clocks = {w: (lambda far: lambda: time.monotonic() + far)(far) for w, far in ahead.items()}
    links = {w: BL.Link(w, host[w], PORT, clock=clocks[w]) for w in host}
    beats = {w: BL.Clock.new(100, clocks[w]() - 30, w) for w in host}
    gone_was, BL.GONE = BL.GONE, 1.5

    def run(secs):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            for w, ln in links.items():
                beats[w] = ln.tick(beats[w], [h for v, h in host.items() if v != w])
            time.sleep(0.05)

    def spread(ws):
        now = [beats[w].beat(clocks[w]()) for w in ws]
        return max(now) - min(now)

    run(1.5)
    beats["pie-c"] = beats["pie-c"].retimed(120, clocks["pie-c"](), "pie-c")   # (the last of them sets the tempo...
    links["pie-c"].say_now()
    run(1.5)
    three = ({beats[w].who for w in host}, spread(host))
    links.pop("pie-c").close()                                                  #  ...and goes)
    run(0.5)
    still = {beats[w].who for w in links}
    run(3.0)
    now = ({beats[w].who for w in links}, {round(beats[w].bpm) for w in links}, spread(links))
    beats["pie-b"] = BL.Clock(beats["pie-b"].bpm, beats["pie-b"].b0 + 0.05, *(getattr(beats["pie-b"], k) for k in (
        "t0", "rev", "set", "who")))                   # (one of the two left slips a twentieth of a beat)
    run(1.5)
    check(f"three Pietatos in step ({three[1] * 1000:.1f} thousandths of a beat apart), and the one that set the tempo "
          f"goes ({three[0]}): at first it's still its beat ({still}); then one of the two left has set it, the same "
          f"beat ({now[0]}, {now[1]} a minute, {now[2] * 1000:.1f} apart), and one that slips is put right by it "
          f"({spread(links) * 1000:.1f})", three[0] == {"pie-c"} and three[1] < 0.004 and still == {"pie-c"}
          and now[0] == {"pie-a"} and now[1] == {120} and now[2] < 0.004 and spread(links) < 0.004)
    links["pie-a"].tell(["127.0.0.22"], {"long": "w", "me": "pie-a", "s": {}})
    stranger = BL.Link("pie-x", "127.0.0.24", PORT)
    stranger.tell(["127.0.0.22"], {"long": "w", "me": "pie-x", "s": {}})
    run(0.3)
    mail = [(addr, m["me"]) for addr, m in links["pie-b"].mail]
    links.pop("pie-b").close()
    run(3.0)
    alone = (beats["pie-a"].who, beats["pie-a"].rev)
    run(2.0)
    check(f"...what goes between them for a longer Sequencer comes to media mode, from yours and nobody else ({mail}); "
          f"alone: its beat stays as it is ({alone})", mail == [("127.0.0.21", "pie-a")]
          and alone == (beats["pie-a"].who, beats["pie-a"].rev))
    stranger.close()
    links["pie-a"].close()
    BL.GONE = gone_was

# ---- its player: what it's played through is late --------------------------------------------------------------------
if not ONLY or "late" in ONLY:
    os.makedirs(S + "/late/bin")
    open(S + "/late/bin/aplay", "w").write(APLAY)
    os.chmod(S + "/late/bin/aplay", 0o755)
    LOG = S + "/late/aplay.log"
    open(LOG, "w").close()
    p = subprocess.Popen([sys.executable, "-I", ROOT + "/pitato/soundplay.py", S + "/late/cache"], text=True,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=1,
                         env=dict(os.environ, FAKE_APLAY_LOG=LOG, PATH=S + "/late/bin:" + os.environ["PATH"]))
    threading.Thread(target=lambda: [None for _ in p.stdout], daemon=True).start()

    def tell(**what):
        p.stdin.write(json.dumps(what) + "\n")

    tell(do="load", sounds=[["beep", beep(S + "/late/beep.wav")]])
    tell(do="warm")
    time.sleep(2.0)
    t0 = time.monotonic()
    tell(do="loop", hits=[[0, "beep", 0, -1e12, 1, 1.0]], beats=4, bpm=120, b0=0.0, t0=t0, click=False)
    time.sleep(1.6)
    tell(do="late", ms=120)
    t1 = time.monotonic()
    time.sleep(1.6)
    tell(do="late", ms="soon")                         # (nonsense: as it was)
    tell(do="late", ms=0)
    t2 = time.monotonic()
    time.sleep(1.6)
    tell(do="quit")
    p.wait(5)

    def off(a_, b_):
        """How far from its beat each was heard, in ms (each half a second is one)."""
        return [round((((w - t0) / 0.5 + 0.5) % 1.0 - 0.5) * 500, 1) for w in heard(LOG) if a_ + 0.3 < w < b_]
    on_time, sooner, again = off(t0, t1), off(t1, t2), off(t2, t2 + 9)
    check(f"what it's played through is 120 ms late: the loop's sounds go out that much sooner ({on_time} ms from "
          f"their "
          f"beats before, {sooner} with it, {again} after)", len(on_time) >= 2 and len(sooner) >= 2 and len(again) >= 2
          and all(abs(v) < 3 for v in on_time + again) and all(abs(v + 120) < 3 for v in sooner))

# ---- its page --------------------------------------------------------------------------------------------------------
if not ONLY or "page" in ONLY:
    from pitato import soundboard as SB
    from pitato import sequencer as SQ
    from PIL import Image, ImageDraw
    import pitato.screens.sims as SIMS
    import pitato.theme as T
    kind = SIMS.SIMS["sound"]
    grid = tuple(tuple(k % 4 == r % 4 for k in range(16)) for r in range(4))
    view = {"grid": grid, "names": ("C",) * 16, "high": (False,) * 16, "rows": ["Kick", "Snare", "Hi-hat", "Pluck"],
            "key": "C", "scale": "Major", "bpm": 120, "playing": True, "clock": (120.0, 0.0, 0.0), "cursor": (0, 0),
            "feet": ("add", "rec", "pie"), "colour": (90, 170, 250), "bars": None, "paused": False, "parts": (1, 3),
            "whose": "", "on": 0.0}
    real_text, real_now = ImageDraw.ImageDraw.text, time.monotonic

    def drawn(w=640, h=360, at=0.0, **how):
        """The page, drawn at a moment: (the words on it, with where they are; its picture; its layout; the sim)."""
        s = kind(w, h, values={})
        s.seq = dict(view, **how)
        words = []
        ImageDraw.ImageDraw.text = lambda self, xy, text, *a_, **k_: (words.append((str(text), round(xy[0]), round(
            xy[1]))), real_text(self, xy, text, *a_, **k_))[1]
        SB.time.monotonic = lambda: at
        try:
            img = Image.new("RGB", (w, h))
            s.draw(img, 0, 0)
        finally:
            ImageDraw.ImageDraw.text, SB.time.monotonic = real_text, real_now
        return words, np.asarray(img).astype(int), s.seq_layout(), s

    def heads(pic, lay):
        return [c_ for c_, x in enumerate(lay["xs"]) if pic[lay["nums"] - 8, x + lay["cw"] // 2][0] > T.BG[0] + 8]

    def lit_block(pic, s):
        """Which Pietato's block is lit."""
        lay, big = s.seq_layout(), s.w >= 960
        boxes = SQ.part_boxes(lay, s.seq, SQ.foot_boxes(lay, s.seq, s.seq_fonts(), big), big)
        return len(boxes), [k for k, (x0, y0, x1, y1) in enumerate(boxes)
                            if abs(pic[(y0 + y1) // 2, (x0 + x1) // 2] - np.array(view["colour"])).max() < 12], boxes

    out = []
    for w, h in ((640, 360), (1280, 600)):
        words, pic, lay, s = drawn(w, h, at=2.0 + 2 * 0.125)   # (120 a minute: beat 4.5, the second one's third step)
        n, on, boxes = lit_block(pic, s)
        words2, pic2, lay2, s2 = drawn(w, h, at=4.0)           # (beat 8: the third one's)
        out.append(([t for t, _, y in words if y == lay["nums"]][:16], heads(pic, lay), n, on, heads(pic2, lay2),
                    lit_block(pic2, s2)[1], boxes[-1][2] - lay["xs"][-1] - lay["cw"],
                    min(boxes[0][0] - f_[2] for f_ in SQ.foot_boxes(lay, s.seq, s.seq_fonts(), w >= 960))))
    check(f"the second of three's page, small and big: its steps numbered 17 to 32 ({out[0][0][0]}, {out[0][0][-1]}); "
          f"the bar on its third step: that column lit, and its block, of {out[0][2]} ({out[0][3]}); on the third "
          f"one's: no column here, the third block ({out[0][4]}, {out[0][5]}); the blocks end where the grid does, "
          f"clear "
          f"of its buttons", all(o[0] == [str(k) for k in range(17, 33)] and o[1] == [2] and o[2] == 3 and o[3] == [1]
                                 and o[4] == [] and o[5] == [2] and abs(o[6]) <= 1 and o[7] >= 8 for o in out))
    words, pic, lay, s = drawn(parts=(0, 1), playing=False)
    alone = ([t for t, _, y in words if y == lay["nums"]], lit_block(pic, s)[0])
    whose = [[t for t, *_ in drawn(1280, 600, parts=(2, 3), whose=name, playing=False)[0] if t[:3] == name[:3]]
             for name in ("Kitchen", "The Pietato in the living room by the big window, upstairs" * 3)]
    many = drawn(parts=(7, 8), whose="Kitchen", feet=("add", "rec", "pie"))
    n8 = lit_block(many[1], many[3])
    check(f"on its own: 1 to 16, and no blocks ({alone[1]}); another's steps on the page: whose, before the blocks "
          f"({whose[0]}; a long name cut short: {whose[1]}); eight Pietatos on a small screen: eight blocks beside its "
          f"three buttons ({n8[0]}, {n8[2][0][2] - n8[2][0][0]} px each), 113 to 128",
          alone == ([str(k) for k in range(1, 17)], 0) and whose[0] == ["Kitchen"] and len(whose[1]) == 1
          and whose[1][0].endswith("…") and n8[0] == 8 and n8[2][0][2] - n8[2][0][0] >= 8
          and [t for t, _, y in many[0] if y == many[2]["nums"]][-1] == "128")
    feet3, feet2 = ("add", "rec", "pie"), ("add", "rec")
    go = []
    for feet in (feet2, feet3):
        c_, seen = 3, []
        for _ in range(4):
            seen.append((SQ.foot_at(feet, c_), c_))
            c_ = SQ.foot_next(feet, c_, 1)
        go.append(seen)
    spots = [what for box, what in many[3].taps if what[0] == "seq" and what[1] in (SQ.FOOT_ROW, SQ.PART_ROW)]
    check(f"◀▶ along two of its buttons, and three ({go}); a tap on each, and on each block ({spots})",
          go == [[(0, 3), (1, 11), (0, 3), (1, 11)], [(0, 3), (1, 9), (2, 14), (0, 3)]]
          and [SQ.foot_at(feet3, c_) for _, r_, c_ in spots if r_ == SQ.FOOT_ROW] == [0, 1, 2]
          and [c_ for _, r_, c_ in spots if r_ == SQ.PART_ROW] == list(range(8)))


# ---- three Pietatos --------------------------------------------------------------------------------------------------
class Pie:
    """A Pietato of its own (peer_pietato.py): its own address, clock and sound card."""

    def __init__(self, name, addr, ahead, settings=None, again=False, **env):
        self.name, self.addr, self.dir = name, addr, f"{S}/{name}"
        self.args = (name, addr, ahead, settings)
        if not again:
            os.makedirs(self.dir + "/bin")
            os.makedirs(self.dir + "/home/.pietato")
            os.makedirs(self.dir + "/home/Soundboard")
            open(self.dir + "/bin/aplay", "w").write(APLAY)
            os.chmod(self.dir + "/bin/aplay", 0o755)
            json.dump({"settings": dict({"name": name}, **(settings or {}))},
                      open(self.dir + "/home/.pietato/state.json", "w"))
        # (its player's clock's as far ahead as its own, as they're one machine's)
        open(self.dir + "/player.py", "w").write(
            "import os, runpy, sys, time\nreal = time.monotonic\n"
            f"time.monotonic = lambda: real() + {float(ahead)}\n"
            f"sys.argv = [{ROOT + '/pitato/soundplay.py'!r}] + sys.argv[1:]\n"
            f"runpy.run_path({ROOT + '/pitato/soundplay.py'!r}, run_name='__main__')\n")
        self.sound, self.log = self.dir + "/aplay.log", self.dir + "/log"
        open(self.sound, "a").close()
        open(self.log, "a").close()
        self.p = subprocess.Popen(
            [sys.executable, TESTS + "/peer_pietato.py", self.dir + "/home", self.log, name, "http://127.0.0.99:1",
             "nobody"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(self.dir + "/err", "a"), text=True,
            bufsize=1, env=dict(os.environ, PATH=self.dir + "/bin:" + os.environ["PATH"], FAKE_APLAY_LOG=self.sound,
                                PITATO_ADDR=addr, PITATO_BEAT_PORT="25482", PITATO_OWN_MUSIC="1", PITATO_SEQ_LOST="9",
                                PITATO_BOARD_PLAYER=self.dir + "/player.py", PITATO_CLOCK_AHEAD=str(ahead),
                                PITATO_ASOUND=self.dir + "/asound", **env))
        line = self.p.stdout.readline().split()
        if line[:1] != ["READY"]:
            print(f"FAIL {name} didn't start", open(self.dir + "/err").read()[-3000:])
            sys.exit(1)
        self.url = line[1]

    def do(self, text):
        self.p.stdin.write(text + "\n")
        return self.p.stdout.readline().strip()

    def seq(self):
        return json.loads(self.do("seq") or "{}")

    def state(self):
        return json.loads(self.do("state") or "{}")

    def settings(self):
        return json.load(open(self.dir + "/home/.pietato/state.json"))["settings"]

    def press(self, *names):
        for n in names:
            self.do("press " + n)
            self.do("release " + n)

    def until(self, cond, secs=8.0):
        """Its Sequencer, once that's so of it (or as it is at last)."""
        got = [{}]

        def look():
            got[0] = self.seq()
            return cond(got[0])
        until(look, secs)
        return got[0]

    def go(self, r, c):
        """The d-pad, to that row (-2: its buttons under the grid; -1: those over it) and step (of its own: not on
        past the last)."""
        for _ in range(20):
            if self.seq()["at"][0] == r:
                break
            self.press("down")
        for _ in range(20):
            at = self.seq()["at"][1]
            if at == c or r < 0 and at // 4 == c // 4:
                break
            self.press("right" if at < c else "left")
        return self.seq()["at"]

    def on_row(self, k):
        """▲▼ on the card that's up, to its k-th row."""
        for _ in range(60):
            s = self.seq()
            if s["sel"] % len(s["rows"]) == k:
                return
            self.press("down" if s["sel"] % len(s["rows"]) < k else "up")

    def card(self, key):
        """START's card, that row picked."""
        if self.seq()["card"] is None:
            self.press("start")
        self.on_row([r[0] for r in self.seq()["rows"]].index(key))

    def pies(self):
        """Add a Pietato's list, open: {name: what's said of it}."""
        s = self.seq()
        if s["card"] != "pies":
            self.card("pie")
            self.press("a")
        return {r[1]: r[2] for r in self.seq()["rows"]}

    def pick(self, name):
        """...on that one."""
        self.pies()
        self.on_row([r[1] for r in self.seq()["rows"]].index(name))

    def toasts(self):
        return [x["toast"] for x in map(json.loads, open(self.log)) if "toast" in x]

    def errors(self):
        return open(self.dir + "/err").read()

    def quit(self):
        try:
            self.p.stdin.write("quit\n")
            self.p.wait(10)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.p.kill()


def know(one, *others):
    for k, (url, name) in enumerate(others):
        one.do(f"peer {url} {name}" + (" too" if k else ""))


if not ONLY or "app" in ONLY:
    import http.server
    from pitato import sequencer as SQ
    TICK = "................/................/x...x...x...x.../................:0000000000000000"
    den = Pie("Den", "127.0.0.31", 0.0, {"seq_tune": TICK})
    kit = Pie("Kitchen", "127.0.0.32", 731.5, {"accent": "Green"}, FAKE_APLAY_GIVES="96000,24000")   # (a slower card)
    att = Pie("Attic", "127.0.0.33", 90210.25, PITATO_BEAT_WIFI="0.33,0.025", PITATO_SCREEN="none")   # (on bad WiFi,
    #                                                                                                    no screen)

    class Old(http.server.BaseHTTPRequestHandler):
        """An older Pietato's web page: it's never heard of this."""
        def do_POST(self):
            self.send_response(404)
            self.end_headers()

        def log_message(self, *a):
            pass
    old = http.server.ThreadingHTTPServer(("127.0.0.34", 0), Old)
    threading.Thread(target=old.serve_forever, daemon=True).start()
    OLD = f"http://127.0.0.34:{old.server_port}"

    den.do("seq open")
    ready = den.until(lambda s: len(s.get("ready_sounds") or ()) >= 16, 30)
    den.do("peer http://127.0.0.99:1 nobody")
    den.do("set share Off")
    alone = den.until(lambda s: s["feet"] == ["add"])
    den.press("start")
    row = [r[0] for r in den.seq()["rows"]]
    den.press("b")
    check(f"on its own, no other of yours on: nothing to add under the grid ({alone['feet']}), nor on START's card "
          f"({row[:2]})", alone["feet"] == ["add"] and "pie" not in row and alone["parts"] == [0, 1])
    den.do("set share On")
    know(den, (kit.url, "Kitchen"), (att.url, "Attic"), (OLD, "Porch"))
    know(kit, (den.url, "Den"), (att.url, "Attic"))
    know(att, (den.url, "Den"), (kit.url, "Kitchen"))
    s = den.until(lambda s: s["feet"] == ["add", "pie"])
    den.go(-2, 0)
    den.press("right")
    on = den.seq()
    den.press("a")
    s = den.seq()
    check(f"others of yours on: Add a Pietato under the grid ({on['feet']}; ▶ to it: {on['hints'][0]}), and A there "
          f"lists them by name ({[r[1:] for r in s['rows']]})", on["feet"] == ["add", "pie"]
          and on["hints"][0] == ["A", "Pick one"] and s["card"] == "pies"
          and [r[1:] for r in s["rows"]] == [["Attic", None], ["Kitchen", None], ["Porch", None]])
    den.pick("Porch")
    den.press("a")
    s = den.until(lambda s: s["rows"][2][2] not in (None, "Asking…"))
    kit.do("game /g/Tetris.gb|Tetris|gb")
    den.pick("Kitchen")
    den.press("a")
    s2 = den.until(lambda s: s["rows"][1][2] not in (None, "Asking…"))
    busy = kit.state()["game"]
    check(f"an older one: {s['rows'][2][2]!r}; one that's playing a game: {s2['rows'][1][2]!r}, and it plays on "
          f"({busy}); this one's on its own still ({s2['here']}, {s2['parts']})", s["rows"][2][2] == "Needs updating"
          and s2["rows"][1][2] == "It's playing a game" and busy == "/g/Tetris.gb" and not s2["here"]
          and s2["parts"] == [0, 1])
    kit.do("endgame")
    kit.do("play /m/A song.mp3")
    until(lambda: kit.state()["playing"])
    was_playing = kit.state()["playing"]

    # one added
    den.press("b", "b")                                # (the list shut; B: the tune's playing)
    den.pick("Kitchen")
    den.press("a")
    k_in = kit.until(lambda s: s["here"] and s["ready"], 12)
    d_in = den.until(lambda s: s["here"])
    mine = SQ.loads(TICK)
    check(f"A on one: its Sequencer opens there by itself (it was playing a song, {was_playing}: now "
          f"{kit.state()['playing']}), with the next sixteen steps ({k_in['place']} of its parts, and here "
          f"{d_in['place']}): a copy of the ones before them; the list says which it has ({d_in['rows'][1][1:]}), and "
          f"it says whose it's in ({kit.toasts()[-1:]})", k_in["shown"] and k_in["mode"] == "seq" and was_playing
          and kit.state()["playing"] is None and k_in["place"] == [1, 2] and d_in["place"] == [0, 2]
          and k_in["tune"] == [mine[0], mine[1]] and d_in["rows"][1][1:] == ["Kitchen", "17–32"]
          and kit.toasts()[-1:] == ["In Den's Sequencer now"])
    den.press("b")

    def loops(*pies):
        return [p_.seq()["loop"] for p_ in pies]

    def alike(*pies):
        """The same loop on each: its hits, how many beats it goes round in, the tempo."""
        got = [(sorted(map(json.dumps, x.get("hits") or [])), x.get("bpm")) for x in loops(*pies)]
        return all(x == got[0] for x in got) and got[0][0]

    until(lambda: alike(den, kit))
    ld, lk = loops(den, kit)
    beats_ = sorted(h[0] for h in ld["hits"])
    ks = kit.seq()
    check(f"...and it plays on, longer: the same loop on both ({len(ld['hits'])} sounds, {ld['hits'][0][4]} beats "
          f"round, "
          f"at {beats_}); on the one that was added: {ks['hints'][-1]}, no Add a Pietato ({ks['feet']}); on this one: "
          f"{den.seq()['hints'][-1]}", alike(den, kit) and ld["hits"][0][4] == 8 and beats_ == [float(k)
                  for k in range(8)]
          and ks["on"] and ks["hints"][-1] == ["HOME", "Leave"] and ks["feet"] == ["add"]
          and den.seq()["hints"][-1] == ["HOME", "End it"])

    # heard together
    def apart(one, other, since):
        """How far apart the same sounds are heard on two of them, in ms: the middle one, the furthest."""
        a_, b_ = heard(one.sound, since), heard(other.sound, since)
        if len(a_) < 4 or len(b_) < 4:
            return math.inf, math.inf
        d = sorted(abs(min((x - y for x in b_), key=abs)) * 1000 for y in a_[1:-1])
        return round(d[len(d) // 2], 2), round(d[-1], 2)
    t_ = time.monotonic()
    time.sleep(6)
    gap = apart(den, kit, t_ + 0.5)
    check(f"...heard on both at the same moments, their clocks {kit.args[2]} seconds apart ({gap[0]} ms apart, "
          f"{gap[1]} at most)", gap[0] < 3 and gap[1] < 12)

    # changed on either
    kit.go(2, 2)
    kit.press("a")
    d1 = den.until(lambda s: len(s["loop"]["hits"]) == 9)
    own = den.seq()["tune"][0][2]
    den.go(2, 15)
    den.press("right")
    d2 = den.seq()
    den.press("right", "right", "right", "a")           # (step 20 of the whole: the other's fourth)
    k2 = kit.until(lambda s: s["tune"][0][2][3])
    check(f"a cell turned on there: heard here too ({len(d1['loop']['hits'])} sounds), this one's own steps as they "
          f"were; ▶ past step 16 here: on to the other's ({d2['place']}, at {d2['at']}), that cell on; one turned on "
          f"from here is on its page ({[k for k, v in enumerate(k2['tune'][0][2]) if v]})",
          len(d1["loop"]["hits"]) == 9 and own == mine[0][2] and d2["place"] == [1, 2] and d2["at"] == [2, 0]
          and d2["tune"][0][2][2] and k2["tune"][0][2][3] and k2["place"] == [1, 2])
    den.press("left", "left", "left", "left")
    back = den.seq()
    den.press("select")                                 # (the scale)
    kit.go(-1, 4)
    kit.press("a", "right", "right", "a", "right", "a")   # (the key, the lead, the tempo)
    s = den.until(lambda s: s["key"][0] == "C#" and s["sounds"][-1] != "Tones/Pluck" and s["loop"]["bpm"] == 110)
    ks = kit.until(lambda x: x["key"][1] == s["key"][1])
    until(lambda: alike(den, kit))
    check(f"◀ from its first step: back to its own ({back['place']}); the scale changed here, the key, the lead and "
          f"the "
          f"tempo there: the same on both ({s['key']}, {s['sounds'][-1]}, {s['loop']['bpm']:.0f} BPM)",
          back["place"] == [0, 2] and back["at"] == [2, 15] and s["key"] == ks["key"] and s["key"][0] == "C#"
          and s["key"][1] != "Pentatonic" and s["sounds"] == ks["sounds"] and s["sounds"][-1] != "Tones/Pluck"
          and s["loop"]["bpm"] == 110 and alike(den, kit))

    # a row more on one, one out on the other
    den.go(3, 5)                                        # (on the lead's row, its sixth step)
    kit.go(-2, 0)
    kit.press("a", "a")                                # (Add a row, the sound it's on)
    d1 = den.until(lambda s: len(s["sounds"]) == 5)
    kit.press("a")
    k1 = kit.seq()
    den.go(0, 5)
    den.card("drop")
    den.press("a")
    k2 = kit.until(lambda s: len(s["sounds"]) == 4)
    until(lambda: alike(den, kit))
    check(f"Add a row there: here too ({len(d1['sounds'])} rows), ◀▶▲▼ on the lead as they were ({d1['at']}); the "
          f"kick's "
          f"taken out here: there too ({len(k2['sounds'])}), on the new row still ({k1['at']}, now {k2['at']}), with "
          f"its "
          f"cell on", len(d1["sounds"]) == 5 and d1["at"] == [4, 5] and k1["at"][0] == 3 and k2["at"][0] == 2
          and KICK not in k2["sounds"] and k2["tune"][0][2][k2["at"][1]] and alike(den, kit))

    # a third
    beat0 = den.seq()
    den.pick("Attic")
    den.press("a")
    a_in = att.until(lambda s: s["here"] and s["ready"], 12)
    until(lambda: alike(den, kit, att))
    d3, k3 = den.seq(), kit.until(lambda s: s["place"][1] == 3)
    check(f"another added: steps 33 to 48, a copy of the ones before them ({a_in['place']}, "
          f"{a_in['tune'] == k3['tune']}), and the same on all three ({d3['place']}, {k3['place']}; "
          f"{d3['loop']['hits'][0][4]} beats round)", a_in["place"] == [2, 3] and k3["place"] == [1, 3]
          and a_in["tune"] == k3["tune"] and d3["loop"]["hits"][0][4] == 12 and alike(den, kit, att))
    den.press("b")
    den.card("clear")
    den.press("a", "b")
    den.go(1, 0)
    den.press("a")
    kit.card("clear")
    kit.press("a", "b")
    att.card("clear")
    att.press("a", "b")
    d4 = den.until(lambda s: len(s["loop"]["hits"]) == 1)
    kit.press("b")
    off_ = [p_.until(lambda s: not s["on"]) for p_ in (den, kit, att)]
    att.press("b")
    until(lambda: alike(den, kit, att))
    on_ = [p_.until(lambda s: s["on"]) for p_ in (den, kit, att)]
    check(f"each one's steps cleared on its own card, just one cell on now, on all three ({len(d4['loop']['hits'])}); "
          f"B "
          f"on any stops them all, and starts them all ({[x['on'] for x in off_]}, {[x['on'] for x in on_]})",
          len(d4["loop"]["hits"]) == 1 and not any(x["on"] or x["loop"] for x in off_) and all(x["on"] for x in on_)
          and alike(den, kit, att))
    t_ = time.monotonic()
    time.sleep(15)                                     # (once in six and a half seconds)
    every = [heard(p_.sound, t_ + 0.5) for p_ in (den, kit, att)]
    gaps = [round((y - x) * 1000) for x, y in zip(every[0], every[0][1:])]
    apart = [[round((x - y) * 1000, 1) for x, y in zip(every[0], other)] for other in every[1:]]
    dark = att.seq()["resting"]
    check(f"...heard once each time round, three bars at 110 a minute ({gaps} ms), at the same moments on all three "
          f"({apart[0]} ms apart; the one on bad WiFi, as near as that lets it be: {apart[1]}), the one with no screen "
          f"resting meanwhile ({dark})", all(abs(g_ - 12 * 60000 / 110) < 5 for g_ in gaps) and gaps and dark
          and all(len(a_) >= 2 for a_ in apart) and all(abs(v) < 4 for v in apart[0])
          and all(abs(v) < 14 for v in apart[1]))    # (what it says is up to 25 ms late: half that off, at most)

    # each its own
    kit.go(1, 4)
    kit.press("a")
    kit.card("how")
    kit.press("right", "b")
    turn = [p_.until(lambda s: len(s["loop"].get("hits") or ()) == n) for p_, n in ((den, 1), (kit, 1), (att, 0))]
    den.card("how")
    den.press("left", "b")
    until(lambda: alike(den, kit, att))
    check(f"They play: Take turns, on one: each plays its own steps "
          f"({[len(x['loop'].get('hits') or ()) for x in turn]} "
          f"sounds), and All together again on another: all of them ({len(den.seq()['loop']['hits'])})",
          [len(x["loop"].get("hits") or ()) for x in turn] == [1, 1, 0] and len(den.seq()["loop"]["hits"]) == 2
          and alike(den, kit, att))

    # a recording of one's
    beep(kit.dir + "/home/Soundboard/Dog bark.wav", 600.0, 0.05)
    kit.until(lambda s: "Dog bark.wav" in s["ready_sounds"])
    kit.go(1, 4)
    kit.press("x")
    ks = kit.seq()
    kit.on_row([r[1] for r in ks["rows"]].index("Dog bark"))
    kit.press("a")
    got = [p_.until(lambda s: any(x.startswith("Theirs/") for x in s["ready_sounds"])) for p_ in (den, att)]
    row = [x["sounds"][1] for x in got]
    den.press("start")
    den.press("b")
    own_folder = os.listdir(den.dir + "/home/Soundboard")
    names = [s_.split("/")[-1] for s_ in row]
    check(f"a sound of its own on a row there: the others have it too, and play it ({names}), and it isn't put among "
          f"theirs ({own_folder}); there it's its own file ({kit.seq()['sounds'][1]})", names == ["Dog bark.wav"] * 2
          and row[0] in got[0]["ready_sounds"] and row[1] in got[1]["ready_sounds"] and own_folder == []
          and kit.seq()["sounds"][1] == "Dog bark.wav" and any(h[1] == row[0] for h in got[0]["loop"]["hits"]))
    beep(kit.dir + "/home/Soundboard/Dog bark.wav", 900.0, 0.08)
    over = den.until(lambda s: s["sounds"][1] != row[0] and s["sounds"][1] in s["ready_sounds"], 15)
    os.remove(kit.dir + "/home/Soundboard/Dog bark.wav")
    gone = den.until(lambda s: not s["sounds"][1].startswith("Theirs/"), 15)
    check(f"...its file another now, by the same name: that one, on the others ({over['sounds'][1] != row[0]}); and "
          f"gone: the row has a sound of its own again ({gone['sounds'][1]}), on all of them",
          over["sounds"][1] != row[0] and over["sounds"][1].endswith("/Dog bark.wav") and gone["sounds"][1] == SNARE
          and kit.until(lambda s: s["sounds"][1] == SNARE)["sounds"][1] == SNARE)

    # one leaves
    before = kit.seq()
    kit_own = kit.settings().get("seq_tune")
    kit.do("simhome")
    d5 = den.until(lambda s: s["place"][1] == 2)
    a5 = att.until(lambda s: s["place"] == [1, 2])
    k5 = kit.until(lambda s: not s["here"])
    kit.do("seq open")
    k6 = kit.until(lambda s: s["shown"])
    until(lambda: alike(den, att))
    check(f"HOME there: it's out, and the tune's its steps shorter ({d5['place']}, the third's now the second: "
          f"{a5['place']}; {den.toasts()[-1:]}); its own tune's back there, as it was ({k6['parts']}), stopped",
          d5["place"] == [0, 2] and a5["place"] == [1, 2] and not k5["shown"] and den.toasts()[-1:] == ["Kitchen left"]
          and SQ.dumps(*k6["tune"]) == k6["own"] == kit_own and not k6["on"] and k6["parts"] == [0, 1]
          and k6["sounds"][0] == KICK and alike(den, att))
    kit.press("l")                                      # (on its Soundboard's buttons, this time)
    den.pick("Kitchen")
    den.press("a")
    k7 = kit.until(lambda s: s["here"], 12)
    den.press("b")
    check(f"added again: with the steps it had ({k7['place']}: {[sum(r) for r in k7['tune'][0]]} on in its rows, as "
          f"{[sum(r) for r in before['tune'][0]]} before)", k7["place"] == [2, 3] and k7["tune"] == before["tune"]
          and k7["mode"] == "seq")

    # one taken out
    den.pick("Attic")
    den.press("y")
    asks = (den.toasts()[-1], den.seq()["place"])
    den.press("y")
    a6 = att.until(lambda s: not s["here"])
    d6 = den.until(lambda s: s["place"] == [0, 2])
    den.pick("Kitchen")
    den.press("y", "y")
    k8 = kit.until(lambda s: not s["here"])
    d7 = den.until(lambda s: not s["here"])
    den.press("b")
    check(f"Y in the list, twice ({asks[0]!r}): it's out ({asks[1]}, then {d6['place']}), and back where it was "
          f"({a6['view']}, {att.toasts()[-1]!r}); the last one out: this one's on its own again ({d7['parts']}), "
          f"playing "
          f"on, and that one's back on its Soundboard's buttons ({k8['mode']})", asks[1] == [0, 3]
          and asks[0] == "Press Y again to take Attic out" and d6["place"] == [0, 2] and a6["view"] == "home"
          and att.toasts()[-1] == "Out of Den's Sequencer" and d7["parts"] == [0, 1] and d7["on"] and k8["shown"]
          and k8["mode"] == "pads" and d7["loop"]["hits"][0][4] == 4)

    # over, and the next time
    for name in ("Kitchen", "Attic"):
        den.pick(name)
        den.press("a")
        den.until(lambda s: {r[1]: r[2] for r in s["rows"] or ()}.get(name) not in (None, "Asking…"))
        den.press("b")
    att.until(lambda s: s["here"])
    kit.until(lambda s: s["here"])
    at_kit = kit.seq()["tune"]
    den.go(1, 0)
    den.do("simhome")
    gone = [p_.until(lambda s: not s["here"]) for p_ in (kit, att)]
    st = den.settings()
    check(f"HOME on the first: it's over for all of them (each back where it was: {gone[0]['mode']}, "
          f"{gone[1]['view']}); its Sequencer keeps its own steps, and the others' for the next time "
          f"({len(json.loads(st['seq_parts'])['parts'])})", gone[0]["mode"] == "pads" and gone[1]["view"] == "home"
          and SQ.loads(st["seq_tune"])[0][1][0] and len(json.loads(st["seq_parts"])["parts"]) == 2
          and not den.seq()["here"] and kit.settings().get("seq_parts", "") == "")
    den.quit()
    den = Pie(*den.args[:3], again=True)                # (Pietato started again there)
    know(den, (kit.url, "Kitchen"), (att.url, "Attic"))
    den.do("seq open")
    s = den.until(lambda s: "pie" in (s["feet"] or ()) and len(s["ready_sounds"]) >= 16, 30)
    know(kit, (den.url, "Den"), (att.url, "Attic"))
    know(att, (den.url, "Den"), (kit.url, "Kitchen"))
    den.pick("Kitchen")
    den.press("a")
    k9 = kit.until(lambda s: s["here"] and s["ready"], 12)
    check(f"the next time, Pietato started again since: its own steps ({s['parts']}), and that one added has its own "
          f"again ({k9['place']}, {k9['tune'] == at_kit})", s["parts"] == [0, 1] and k9["place"] == [1, 2]
          and k9["tune"] == at_kit)

    # the first one started again, one of the others still in what it had before
    word = k9["word"]
    den.p.kill()
    den.p.wait()
    den = Pie(*den.args[:3], again=True)
    know(den, (kit.url, "Kitchen"), (att.url, "Attic"))
    know(kit, (den.url, "Den"), (att.url, "Attic"))
    know(att, (den.url, "Den"), (kit.url, "Kitchen"))
    den.do("seq open")
    den.until(lambda s: "pie" in (s["feet"] or ()) and len(s["ready_sounds"]) >= 16, 30)
    still = kit.seq()
    den.pick("Kitchen")
    den.press("a")
    k9 = kit.until(lambda s: s["here"] and s["ready"] and s["word"] != word, 12)
    check(f"the first one started again while another was in it: still in the old one there ({still['here']}), added "
          f"again: in the new one, with its steps ({k9['place']})", still["here"] and still["word"] == word
          and k9["word"] not in (None, word) and k9["place"] == [1, 2] and k9["tune"] == at_kit)

    # sharing off; one gone; the first gone
    den.press("b")
    den.do("set share Off")
    k10 = kit.until(lambda s: not s["here"], 15)
    off_ = den.seq()
    den.do("set share On")
    know(den, (kit.url, "Kitchen"), (att.url, "Attic"))
    den.until(lambda s: "pie" in s["feet"])
    for name in ("Kitchen", "Attic"):
        den.pick(name)
        den.press("a")
        den.until(lambda s: {r[1]: r[2] for r in s["rows"] or ()}.get(name) not in (None, "Asking…"))
        den.press("b")
    ins = [p_.until(lambda s: s["here"] and s["ready"], 12) for p_ in (kit, att)]
    den.press("b")
    until(lambda: alike(den, kit, att))
    kit.p.kill()
    kit.p.wait()
    until(lambda: den.toasts()[-1:] == ["Kitchen isn't answering"], 12)
    lost = (den.toasts()[-1:], den.seq(), den.pies().get("Kitchen"))
    den.press("b")
    check(f"sharing turned off here: over ({off_['here']}, {k10['here']}); again, and one's switched off: said "
          f"({lost[0]}, and in the list: {lost[2]!r}), and its steps play on ({lost[1]['place']})",
          not off_["here"] and not k10["here"] and all(x["here"] for x in ins)
          and lost[0] == ["Kitchen isn't answering"] and lost[2] == "Not answering" and lost[1]["place"] == [0, 3]
          and alike(den, att))
    kit = Pie(*kit.args[:3], again=True, PITATO_WEB_PORT=kit.url.rsplit(":", 1)[1])
    know(kit, (den.url, "Den"), (att.url, "Attic"))
    den.pick("Kitchen")
    den.press("a")
    k11 = kit.until(lambda s: s["here"] and s["ready"], 15)
    den.press("b")
    check(f"...on again, and A on it: in its old place, with its steps ({k11['place']}, {k11['members']})",
          k11["place"] == [1, 3]
          and k11["tune"] == at_kit)
    kit.do("seq open")
    kit.card("late")
    kit.press("right", "right", "b")
    late = kit.settings().get("board_late")
    den.p.kill()
    den.p.wait()
    t_ = time.monotonic()
    ends = [p_.until(lambda s: not s["here"], 20) for p_ in (kit, att)]
    check(f"Play earlier, for what one's played through: kept for that ({late}); the first one gone: a while on, it's "
          f"over for the others ({time.monotonic() - t_:.0f} s; {att.toasts()[-1:]}, {ends[1]['view']})",
          list(json.loads(late).values()) == [10] and not any(x["here"] for x in ends)
          and att.toasts()[-1:] == ["Den isn't answering"] and ends[1]["view"] == "home" and time.monotonic() - t_ > 4)

    # its door
    import http.client

    def ask(body, frm="127.0.0.32"):
        """Said to the Attic's web page, from that address."""
        conn = http.client.HTTPConnection("127.0.0.33", int(att.url.rsplit(":", 1)[1]), timeout=10,
                                          source_address=(frm, 0))
        conn.request("POST", "/api/sequencer", json.dumps(body), {"Content-Type": "application/json"})
        r = conn.getresponse()
        return r.status, json.loads(r.read())
    bad = [ask(b_)[0] for b_ in ({"kind": "dance"}, {}, [])]
    not_yours = ask({"kind": "add", "word": "a" * 32, "me": "zz", "v": 1}, "127.0.0.35")
    odd = [ask(b_)[1].get("error") for b_ in ({"kind": "add", "word": "a", "me": "zz", "v": 1},
                                             {"kind": "add", "word": "a" * 32, "me": "z z", "v": 1},
                                             {"kind": "add", "word": "a" * 32, "me": "zz", "v": 99},
                                             {"kind": "sound", "word": "a" * 32, "sum": "ab" * 20},
                                             {"kind": "out", "word": "a" * 32})]
    check(f"its web page takes what your Pietatos say of it, and only that ({bad}); only from one of yours "
          f"({not_yours[1].get('error')!r}); and nonsense is said to be ({odd})", bad == [400] * 3
          and not_yours[1] == {"ok": False, "error": "Not one of your Pietatos"}
          and odd == ["What's that?", "What's that?", "Needs updating", "It isn't in that one", "It isn't in that one"]
          and att.seq()["view"] == "home")
    for p_ in (kit, att):
        p_.quit()
    old.shutdown()
    wrong = {p_.name: p_.errors() for p_ in (den, kit, att) if "Traceback" in p_.errors()}
    check(f"nothing went wrong on any of them ({ {k: v[-900:] for k, v in wrong.items()} })", not wrong)

print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
sys.exit(0 if ok_all and all(ok_all) else 1)
