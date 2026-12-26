"""Home > Intercom (pitato/walkie.py, screens/walkie.py): what's said on one Pietato, heard on your others.

First its parts on their own. A microphone's sound made fit for a room: as loud from a quiet microphone as from a loud
one, a hum taken out, its hiss turned down between words, never crackling. Another in the same room: with what it
plays going into the microphone, it would go round and round; it's taken out, whether it's loud here or faint, one of
them or two, their clocks a little apart, or one of them further behind than it was; and with nobody near, the sound's
left just as it is. Then what's said, on its way, through a pretend microphone and pretend speakers: two hear all of
it as it's said, a fraction of a second behind, and nothing at all comes out of them before its first word; one that
comes late hears it from the start, and catches up between words; so does one the WiFi held it up for; a TV gets a
moment of silence to wake up by; one in the microphone's own room goes on hearing it, and it isn't sent again; one
with a speaker that's busy says so, and plays it all once it's free; one from a Pietato from before this, that asks
for it, is heard once it's all said; a key opens it once, and only a key does; a microphone that won't open is said,
and whatever goes wrong with one, the talk's over.

Then two Pietatos: this one, and the den's (peer_pietato.py, a process of its own). Intercom's in Home, between
Lights and Pi-hole, on one with a microphone and one without. Typed here (A brings up the keyboard): made into
speech by the voice here (a pretend Piper), heard there with nothing before it, its words on the den's screen over
whatever page is up, and here, who heard it. With a microphone here: A held, you talk, and it's over as it's let go
of; pressed quickly, it goes on till it's pressed again; the bot doesn't listen meanwhile, and does again after. X
held: a voice message, heard there once it's let go of and not before; not sent when B's pressed, the page is left,
X was only brushed or nothing came from the microphone. What's been said is played again: the last of it with ◀ or
▶, or the one that's tapped; ▲▼ go up and down it then, and never change the volume, or who hears you: the one
that's picked out shows, however many there are, and A plays it, or stops it, or, held, you talk; till B, or
something said on another. Said on the den's: heard here, the screen woken; music here goes quieter, then on as it
was; where the sound card takes one thing at a time, music's stopped for it and goes on from where it was, a video
too, and a game's sound comes back after. Two at once: one after the other. With no voice on the one that typed it:
read by a voice on the one that hears it; with none there either, it's on its screen.

X on something that's been said sends it again: to one of them or to everyone, picked then, and none but that one
hears it; a voice as the very same sound, what was typed with its words.

By a button of its own (a handheld's: Settings > Buttons), wherever you are: held, everyone hears you, whoever's picked
on the page, from the first word on, till it's let go of; a card says who hears you, and who did. Only brushed, your
others never know. Music and a film wait meanwhile, live TV and a game are silent, and all of them go on after; what's
said back in the middle of it is heard then. For a voice message, too. Not while another talks, or with no microphone.
With the screen off, it comes on.

Then just one of them, with another on as well (the attic's): ▲▼, or a tap, picks who hears it, everyone or one of
them. Typed, live and a voice message each go to the one that's picked, which says it's just to it, and the other one
hears nothing of it and isn't asked. While that one isn't on, nobody hears anything, everyone least of all; it's found
again by its name, and never taken for another that has its address by now. ▲▼ are the volume while one of them talks.

One from before this, or with its volume at 0, or that isn't there: said why. Not from one that isn't one of yours.
And the web page's Intercom: who's on, what's been said, any of it played there, and a message typed there, for
everyone or for one of them."""
import io, json, os, shutil, subprocess, sys, threading, time, wave
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import numpy as np
import pietato_all as g
import pitato.walkie as W
from pitato.screens.walkie import found_on

S = SP + "/t_walkie"
shutil.rmtree(S, ignore_errors=True)
ROOM = S + "/room"
for d in (ROOM, S + "/bin"):
    os.makedirs(d)
ok_all = []
R = W.WALKIE_RATE


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=8.0, step=0.02):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return bool(cond())


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)) + 1e-9)


def speech(secs, seed, loud=0.1):
    """Something like it: syllables, each a voice's harmonics gliding under a mouth's shape of its own, or a hiss, with
    a gap now and then (samples from -1 to 1, about loud on average while it's talking)."""
    r, out, n = np.random.default_rng(seed), [], int(secs * R)
    f0 = r.uniform(95, 190)
    while sum(map(len, out)) < n:
        k = int(r.uniform(0.09, 0.26) * R)
        t = np.arange(k) / R
        if r.random() < 0.25:                          # (an s, or a t)
            x = np.diff(r.normal(0, 1, k + 1)) * 0.25
        else:
            f = f0 * r.uniform(0.8, 1.3) * (1 + r.uniform(-0.25, 0.25) * t / t[-1])
            turns, mouths = np.cumsum(f) / R, r.uniform((300, 900, 2300), (800, 2100, 3200))
            x = sum(np.sin(2 * np.pi * h * turns + r.uniform(0, 6.3))
                    * sum(np.exp(-((h * f.mean() - m) / 170.0) ** 2) for m in mouths) for h in range(1, 30))
        x = x / (np.sqrt(np.mean(x * x)) + 1e-9) * np.sin(np.pi * np.arange(k) / k) ** 0.4 * r.uniform(0.5, 1.2)
        out.append(x)
        if r.random() < 0.3:
            out.append(np.zeros(int(r.uniform(0.05, 0.35) * R)))
    return (np.concatenate(out)[:n] * loud).astype(np.float32)


def room(seed=5):
    """A room's own sound: what's heard in it of something played there (straight, then off its walls)."""
    r = np.random.default_rng(seed)
    n = int(0.2 * R)
    h = r.normal(0, 1, n) * np.exp(-np.arange(n) / (0.04 * R))
    h[0] = 3.0
    return (h / np.sqrt(np.sum(h ** 2))).astype(np.float32)


def through(maker, x):
    return np.concatenate([maker(x[i:i + W.WALKIE_FRAME]) for i in range(0, len(x) // W.WALKIE_FRAME * W.WALKIE_FRAME,
                                                                         W.WALKIE_FRAME)])


# ---- a microphone's sound, made fit for a room -----------------------------------------------------------------------
hiss = np.random.default_rng(1).normal(0, 1, 8 * R).astype(np.float32)
said = speech(8, 1)
got = {k: through(W.Voiced(), np.clip(said * k + hiss * 3e-4, -1, 1)) for k in (3.0, 0.3, 0.08)}
levels = {k: round(db(v[R:]), 1) for k, v in got.items()}
check(f"as loud from a quiet microphone as from a loud one ({levels} dB, from {db(said):.0f} dB turned up 3 times and "
      "down 12)", max(levels.values()) - min(levels.values()) < 4 and all(-26 < v < -12 for v in levels.values()))
check(f"...loud from its first second on ({[round(db(v[:R]), 1) for v in got.values()]} dB)",
      all(db(v[:R]) > -28 for v in got.values()))
check(f"...and never crackling ({max(float(np.abs(v).max()) for v in got.values()):.2f} at its loudest)",
      all(np.abs(v).max() <= 1.0 for v in got.values())
      and all(np.mean(np.abs(v) > 0.95) < 0.002 for v in got.values()))
t = np.arange(8 * R) / R
hum = (0.05 * np.sin(2 * np.pi * 50 * t) + 0.03 * np.sin(2 * np.pi * 60 * t)).astype(np.float32)
v = W.Voiced()
through(v, hum + hiss * 3e-4)
alone = db(through(v, hum + hiss * 3e-4)[R:])
check(f"the mains' hum taken out, and a room's hiss kept down while nobody talks ({alone:.0f} dB)", alone < -48)
gap = np.concatenate((said[:4 * R] * 0.3, np.zeros(2 * R, dtype=np.float32)))
y = through(W.Voiced(), gap + hiss[:6 * R] * 5e-4)
check(f"...between words too ({db(y[5 * R:]):.0f} dB, {db(y[R:4 * R]):.0f} while they're said)",
      db(y[5 * R:]) < db(y[R:4 * R]) - 30)


# ---- another in the same room ----------------------------------------------------------------------------------------
def played(n, steps):
    """Which frame of it a speaker plays when: one after the other; but silence for k frames before one (steps: that
    one -> k), or, for a k below 0, that many before it left out."""
    out = []
    for f in range(n):
        out += [-1] * max(0, steps.get(f, 0))
        if not any(at + k <= f < at for at, k in steps.items()):
            out.append(f)
    return out[:n]


def in_a_room(seed, *others, echo=True, known=None, steps=None, says=("near",), clock=0.0, secs=12.0, stop=9.0):
    """Somebody talking, live, till stop, in a room with others' speakers in it (each: how late, in seconds, and how
    loud here against the talking, in dB): what's sent comes out of them, and goes into the microphone again. steps:
    what they leave out to catch up, and when they run out (played); says: which of the ones that hear it say so.
    clock: how much faster theirs are, in parts in a million. echo: it's taken out (or not). (What's sent; what would
    be, with nobody near; the Echo; when it found them; how many times it began again.)"""
    frame, voice, r = W.WALKIE_FRAME, speech(secs, seed, 0.05), np.random.default_rng(seed)
    voice[int(stop * R):] = 0
    n = len(voice) // frame * frame
    v, alone, e, found, again = W.Voiced(), W.Voiced(), W.Echo(known=known), None, 0
    ways = [(late, room(seed + 9 * k) * 10 ** (loud / 20) * 0.05 / 0.3) for k, (late, loud) in enumerate(others)]
    ends = [np.zeros(len(h) - 1, dtype=np.float32) for _, h in ways]
    sent, clean = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    order, out, upto = played(n // frame, steps or {}), np.zeros(n + frame, dtype=np.float32), 0
    late0 = round(min((w[0] for w in ways), default=9.0) * R / frame)
    for j in range(n // frame):
        i = j * frame
        while upto < j and order[upto] < j:            # (what's come out of the speakers by now)
            if order[upto] >= 0:
                out[upto * frame:(upto + 1) * frame] = sent[order[upto] * frame:(order[upto] + 1) * frame]
            upto += 1
        x = voice[i:i + frame] + r.normal(0, 3e-4, frame).astype(np.float32)
        clean[i:i + frame] = alone(x)
        for k, (late, h) in enumerate(ways):
            at = i - late * R + clock * 1e-6 * i
            a = int(np.floor(at))
            heard = np.interp(at + np.arange(frame), np.arange(a, a + frame + 1), out[a:a + frame + 1]) if a >= 0 \
                else np.zeros(frame)
            piece = np.concatenate((ends[k], heard)).astype(np.float32)
            ends[k], x = piece[-len(ends[k]):], x + np.convolve(piece, h, "valid")
        if j == max(1, late0 - 5):
            for who in ("elsewhere", "near"):
                e.listen(max(1, late0 - 4), None if known is None else 4, who)
        for at, k in (steps or {}).items():
            if j == (order.index(at) if at in order else at) + late0 - 6:   # (as it's put in its sound card's buffer)
                for who in says:
                    e.moved(k, who, at)
        was = e.near
        y = v(e(x.astype(np.float32)), e.share) if echo else v(x.astype(np.float32))
        e.said(y)
        again += was and not e.near
        found = i / R if e.near and found is None else found
        sent[i:i + frame] = y
    if echo:                                           # (a frame later than it would be without)
        sent, clean = sent[frame:], clean[:-frame]
    return sent, clean, e, found, again


def understood(clean, y):
    """How well it can be made out: 1 is as well as clean (each pitch of it getting louder and quieter as clean's does,
    a third of a second at a time: Taal's STOI, near enough)."""
    n, win = 400, np.hanning(400)
    hz = np.fft.rfftfreq(n, 1 / R)
    bands = np.array([(hz >= 150 * 2 ** (k / 3 - 1 / 6)) & (hz < 150 * 2 ** (k / 3 + 1 / 6)) for k in range(15)],
                     dtype=float)
    a, b = (np.sqrt(bands @ (np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, n)[::200] * win)) ** 2).T)
            for x in (clean, y))
    loud = 20 * np.log10(a.sum(axis=0) + 1e-9)
    a, b, out = a[:, loud > loud.max() - 30], b[:, loud > loud.max() - 30], []
    for k in range(0, a.shape[1] - 30, 10):
        x, z = a[:, k:k + 30], b[:, k:k + 30]
        z = np.minimum(z * np.sqrt((x * x).sum(1, keepdims=True) / ((z * z).sum(1, keepdims=True) + 1e-12)), x * 6.6)
        x, z = x - x.mean(1, keepdims=True), z - z.mean(1, keepdims=True)
        out.append(np.mean((x * z).sum(1) / (np.linalg.norm(x, axis=1) * np.linalg.norm(z, axis=1) + 1e-12)))
    return float(np.mean(out))


def round_again(y, late):
    """How loud what was sent is in what's sent, that long after (dB)."""
    z = y[1:] - 0.95 * y[:-1]
    size = 1 << (2 * len(z)).bit_length()
    c, k = np.abs(np.fft.irfft(np.abs(np.fft.rfft(z, size)) ** 2, size)), int(late * R)
    return 20 * np.log10(c[k - 80:k + 720].max() / c[0] + 1e-9)


def rooms(*others, late=None, since=3.0, seeds=range(4), **kw):
    """That room, a few times: how well it's understood from since on, how loud it goes round again, and how loud it is
    once they've stopped talking (the worst of each); when it found them; and how many times it began again, in all."""
    rows = []
    for k in seeds:
        y, clean, e, found, again = in_a_room(k, *others, **kw)
        part = slice(int(since * R), 9 * R)
        rows.append((understood(clean[part], y[part]), round_again(y[part], late or others[0][0]),
                     db(y[int(9.6 * R):]), found, again))
    a, b, c, found, again = zip(*rows)
    return round(min(a), 2), round(max(b)), round(max(c)), found, sum(again)


got = [in_a_room(k) for k in range(4)]
check(f"nobody near: what's said is left just as it is ({[f'{np.abs(g[0] - g[1]).max():.4f}' for g in got]} apart)",
      all(np.abs(g[0] - g[1]).max() < 1e-3 and not g[2].near for g in got))
got = rooms((0.2, 0), echo=False)
check(f"another in the same room, as loud as you: left in, it'd go round and round ({got[1]} dB, understood {got[0]})",
      got[1] > -10 and got[0] < 0.7)
for what, others, more, round_at, least in (
        ("taken out", [(0.2, 0)], {}, -24, 0.7), ("one that's louder than you", [(0.2, 6)], {}, -24, 0.65),
        ("one that's fainter", [(0.2, -10)], {}, -24, 0.75), ("two of them", [(0.17, 0), (0.42, -2)], {}, -20, 0.72),
        ("a TV, a while behind", [(0.7, 0)], {}, -24, 0.68),
        ("its clock 100 parts in a million faster", [(0.2, 0)], {"clock": 100}, -14, 0.62)):
    got = rooms(*others, **more)
    check(f"...{what}: {got[1]} dB, understood {got[0]}, {got[2]} dB once you stop (found {got[3]} s into it)",
          got[1] < round_at and got[0] > least and got[2] < -50 and None not in got[3])
CATCHES_UP = {210: -8, 240: -9}
got, not_told = (rooms((0.6, 0), steps=CATCHES_UP, says=who, late=0.26, since=5.6) for who in (("near",), ()))
check(f"...one that catches up with you: by its word for it, it's still taken out ({got[1]} dB, understood {got[0]}, "
      f"begun again {got[4]} times; without its word, {not_told[1]} dB, {not_told[0]}, {not_told[4]})",
      got[1] < -24 and got[0] > 0.7 and got[4] == 0 and got[2] < -50 and not_told[4] > 0)
got = rooms((0.6, 0), steps=CATCHES_UP, says=("elsewhere", "near"), late=0.26, since=5.6)
check(f"...and another, that's elsewhere, does too: the same ({got})", got[1] < -24 and got[0] > 0.7 and got[4] == 0)
got = rooms((0.2, 0), steps={210: 12}, late=0.44, since=5.0)
check(f"...one that the WiFi's held up: {got[1]} dB, understood {got[0]}, begun again {got[4]} times",
      got[1] < -24 and got[0] > 0.64 and got[4] == 0)


def at_first(k, **kw):
    """That room, and how well the first two seconds of it are understood."""
    y, clean, e, _, _ = in_a_room(k, (0.2, 0), secs=3.0, stop=3.0, **kw)
    part = slice(int(0.2 * R), int(2.2 * R))
    return understood(clean[part], y[part]), round_again(y[part], 0.2)


knows = in_a_room(9, (0.2, 0))[2].learnt()
new, known = ([at_first(k, known=w) for k in range(6)] for w in (None, knows))
new, known = np.mean(new, axis=0), np.mean(known, axis=0)
check(f"...the next time you talk, it's known from its first word on (going round again: {known[1]:.0f} dB in the "
      f"first two seconds, not {new[1]:.0f})", known[1] < new[1] - 3 and known[0] > new[0] - 0.02)
y, clean, e, _, _ = in_a_room(3, (0.2, -200), known=knows)
check(f"...and gone since: left as it is again ({understood(clean[2 * R:9 * R], y[2 * R:9 * R]):.3f})",
      not e.near and e.known == {} and understood(clean[2 * R:9 * R], y[2 * R:9 * R]) > 0.97)

# ---- on its way: a pretend microphone, and pretend speakers ----------------------------------------------------------
# aplay: takes the sound a period at a time, into a buffer, as a sound card would, and plays from when that's full. What
# it's given is kept in ROOM/WHO-N.raw (N: which of its playings), and in ROOM/WHO.log, when: its first sample heard
# (start), what's heard from then on instead if it ran dry (dry N, from that sample), its last (end).
# ROOM/WHO.busy: it won't open. ROOM/WHO.one: it plays one thing at a time (whoever has the file locked has it).
APLAY = f'''#!{sys.executable}
import fcntl, glob, os, sys, time
args = sys.argv[1:]
rate, who, room = int(args[args.index("-r") + 1]), os.environ.get("WALKIE_WHO", "here"), {ROOM!r}
buf, period = (int(rate * next((int(a.split("=")[1]) for a in args if a.startswith(f"--{{k}}-time=")), v) / 1e6)
               for k, v in (("buffer", 500000), ("period", 125000)))
if "-D" in args and args[args.index("-D") + 1].startswith("spk-"):
    who = args[args.index("-D") + 1][4:]
busy = os.path.exists(f"{{room}}/{{who}}.busy")
if os.path.exists(f"{{room}}/{{who}}.one") and not busy:
    card = open(f"{{room}}/{{who}}.one", "a")
    try:
        fcntl.lockf(card, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        busy = True
if busy:
    sys.stderr.write("aplay: main:831: audio open error: Device or resource busy\\n")
    sys.exit(1)
time.sleep(0.05)
n = len(glob.glob(f"{{room}}/{{who}}-*.raw"))
out, log = open(f"{{room}}/{{who}}-{{n}}.raw", "ab", buffering=0), open(f"{{room}}/{{who}}.log", "a", buffering=1)
given, start, base = 0, None, 0                        # (samples; when one of them was heard, and which)


def says(what, x):
    log.write(f"{{start if start is not None else time.monotonic():.5f}} {{what}} {{n}} {{x}}\\n")


while True:
    piece = b""
    while len(piece) < period * 2:
        data = os.read(0, period * 2 - len(piece))
        if not data:
            break
        piece += data
    if not piece:
        break
    while start is not None:                           # (room for it, once some more's been played)
        wait = (given - base + len(piece) // 2 - buf) / rate - (time.monotonic() - start)
        if wait <= 0:
            break
        time.sleep(wait)
    now = time.monotonic()
    if start is not None and (now - start) * rate > given - base + 1:   # (it ran dry)
        start, base = None, given
    out.write(piece)
    given += len(piece) // 2
    if start is None and given - base >= buf:
        start = now
        says("dry" if base else "start", base or rate)
if start is None and given > base:
    start = time.monotonic()
    says("dry" if base else "start", base or rate)
if start is not None:
    time.sleep(max(0.0, (given - base) / rate - (time.monotonic() - start)))
start = None
says("end", given)
'''
# arecord: what's said (ROOM/say.wav) as it's said, and hiss after it; with ROOM/near (lines of a speaker's name, how
# much later it's heard here, and how loud), what comes out of those, too. ROOM/micbusy: it won't open. ROOM/micdies:
# it stops, that many seconds into it.
ARECORD = f'''#!{sys.executable}
import os, sys, time, wave
import numpy as np
room = {ROOM!r}
if os.path.exists(room + "/micbusy"):
    sys.stderr.write("arecord: main:831: audio open error: No such file or directory\\n")
    sys.exit(1)
ch = int(sys.argv[sys.argv.index("-c") + 1])
with open(room + "/recorded", "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
near = [x.split() for x in open(room + "/near")] if os.path.exists(room + "/near") else []
dies = float(open(room + "/micdies").read()) if os.path.exists(room + "/micdies") else 999.0
with wave.open(room + "/say.wav") as w:
    say = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)
r, start, i, n = np.random.default_rng(1), time.monotonic(), 0, 640
with open(room + "/mic.start", "w") as f:
    f.write(repr(start))
way = np.random.default_rng(5).normal(0, 1, 3200) * np.exp(-np.arange(3200) / 640.0)   # (off the room's walls)
way[0] = 3.0
way /= np.sqrt(np.sum(way ** 2))


def heard(who, t, n):
    # what comes out of that speaker from t on, for n samples
    x = np.zeros(n)
    try:
        log = [ln.split() for ln in open(f"{{room}}/{{who}}.log").read().splitlines()]
    except OSError:
        return x
    for k in sorted(set(ln[2] for ln in log)):
        pcm = np.fromfile(f"{{room}}/{{who}}-{{k}}.raw", dtype="<i2")
        at = [(float(a), 0 if what == "start" else int(y)) for a, what, j, y in log if j == k and what != "end"]
        for (a, first), (_, last) in zip(at, at[1:] + [(0, len(pcm))]):
            off = int(round((a - t) * 16000))
            lo, hi = max(0, off), min(n, off + last - first)
            if hi > lo:
                x[lo:hi] += pcm[first + lo - off:first + hi - off]
    return x


while (i + n) / 16000 < dies:
    wait = start + (i + n) / 16000 - time.monotonic()  # (a piece of it's here once it's all been heard)
    if wait > 0:
        time.sleep(wait)
    x = r.normal(0, 6, n)
    x[:len(say[i:i + n])] += say[i:i + n]
    for who, later, loud in near:
        before = heard(who, start + (i - len(way) + 1) / 16000 - float(later), n + len(way) - 1)
        x += np.convolve(before, way, "valid") * float(loud)
    pcm = np.clip(x, -32768, 32767).astype("<i2")
    if ch > 1:                                         # (its microphone's on the second channel)
        pcm = np.stack([np.zeros(n, dtype="<i2")] * (ch - 1) + [pcm], axis=1)
    try:
        os.write(1, pcm.tobytes())
    except OSError:
        break
    i += n
'''
for name, text in (("aplay", APLAY), ("arecord", ARECORD)):
    with open(f"{S}/bin/{name}", "w") as f:
        f.write(text)
    os.chmod(f"{S}/bin/{name}", 0o755)
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]


def say_wav(x, path=ROOM + "/say.wav", rate=R):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def tidy():
    for f in os.listdir(ROOM):
        if f != "say.wav":
            os.remove(f"{ROOM}/{f}")


def log_of(who):
    try:
        with open(f"{ROOM}/{who}.log") as f:
            return [(float(a), b, int(c), d) for a, b, c, d in (ln.split() for ln in f.read().splitlines())]
    except OSError:
        return []


def raw_of(who, n=0):
    try:
        return np.fromfile(f"{ROOM}/{who}-{n}.raw", dtype="<i2").astype(np.float32) / 32768
    except OSError:
        return np.zeros(0, dtype=np.float32)


def found_in(whole, part):
    """Where part is in whole, and how like it that stretch is (1: the same sound)."""
    if len(part) == 0 or len(whole) < len(part):
        return -1, 0.0
    size = 1 << (len(whole) + len(part)).bit_length()
    c = np.fft.irfft(np.fft.rfft(whole, size) * np.conj(np.fft.rfft(part, size)), size)[:len(whole) - len(part) + 1]
    k = int(np.argmax(c))
    seg = whole[k:k + len(part)]
    return k, float(np.dot(seg, part) / (np.sqrt(np.dot(seg, seg) * np.dot(part, part)) + 1e-9))


def pcm_of(talk):
    """What was said (a Talk's sound, or the sound itself: a Talk's is let go of once it's been heard)."""
    return np.frombuffer(bytes(getattr(talk, "sound", talk)), dtype="<i2").astype(np.float32) / 32768


def words_of(x):
    """The stretches of it that are too loud to be left out to catch up: [(from, to)], in samples."""
    size, out, since = W.WALKIE_FRAME, [], None
    loud = np.sqrt(np.mean(x[:len(x) // size * size].reshape(-1, size) ** 2, axis=1)) > W.WALKIE_HUSH * 1.1
    for k, on in enumerate(list(loud) + [False]):
        if on and since is None:
            since = k
        elif not on and since is not None:
            if k - since >= 6:
                out.append((since * size, k * size))
            since = None
    return out


def heard_at(who, k, n=0):
    """When a sample of what a speaker played was heard."""
    at = [(0 if what == "start" else int(x), t) for t, what, j, x in log_of(who) if j == n and what != "end"]
    base, t = [a for a in at if a[0] <= k][-1]
    return t + (k - base) / R


def how_heard(who, said, began, late=0.04):
    """Each word of it, on that speaker: [(how long after it was said, how like it)]; and how loud it was before the
    first. began: when the first of it was said (late: how much later than that it was sent)."""
    raw, out, upto, first = raw_of(who), [], 0, None
    for a, b in words_of(said):
        k, like = found_in(raw[upto:], said[a:b])
        if k < 0:
            out.append((9.0, 0.0))
            continue
        upto += k
        first = upto if first is None else first
        out.append((heard_at(who, upto) - (began + a / R - late), like))
        upto += (b - a) // 2
    return out, db(raw[:max(1, (first or 0) - R // 50)])


def mic_began():
    with open(ROOM + "/mic.start") as f:
        return float(f.read())


SAYING = np.concatenate((np.zeros(int(0.3 * R)), speech(5, 7, 0.06)))
say_wav(SAYING)


def listen_to(talk, names, port, **kw):
    out = {}
    for n in names:
        talk.others[n] = {"name": n, "state": "asked", "why": ""}
        a = talk.asks(ex.key_for(talk, n), port)
        out[n] = W.Hearing("127.0.0.1", a["port"], a["key"], a["rate"], a["text"], a["read"], **kw).start()
    return out


ex = W.Exchange(0)
port = ex.port()
t0 = time.monotonic()
talk = W.Talk()
hs = listen_to(talk, ("den", "attic", "late"), port)
mic = W.Mic(talk, "hw:0")
for n in ("den", "attic"):
    hs[n].begin("spk-" + n, 80)
check("as it's said, your others hear it", until(lambda: [talk.others[n]["state"] for n in ("den", "attic")]
                                                 == ["hearing"] * 2, 4))
time.sleep(1.0)
hs["late"].begin("spk-late", 100)                      # (it was in the middle of something)
time.sleep(max(0.0, t0 + 5.0 - time.monotonic()))
mic.stop()
check("...and it's over as the button's let go of, with the end of the last word",
      until(lambda: talk.over, 3) and 4.7 < talk.secs() < 5.7 and talk.why == "")
until(lambda: talk.done(time.monotonic()), 12)
check(f"...they've all heard it, to its end ({[o['state'] for o in talk.others.values()]})",
      [o["state"] for o in talk.others.values()] == ["heard"] * 3)
whole = pcm_of(talk)
got = {n: how_heard(n, whole, mic_began()) for n in hs}
check(f"nothing comes out of them before its first word ({ {n: round(float(v[1])) for n, v in got.items()} } dB)",
      all(v[1] < -45 for v in got.values()))
likes = {n: [round(w[1], 3) for w in v[0]] for n, v in got.items()}
check(f"every word of it, whole, on each ({likes})",   # (but for one that some of came late: this machine's busy)
      all(len(v) >= 4 and sum(x > 0.99 for x in v) >= len(v) - 1 and min(v) > 0.4 for v in likes.values()))
behind = {n: [round(w[0], 2) for w in v[0]] for n, v in got.items()}
check(f"...a fraction of a second behind ({behind['den']}, {behind['attic']})",
      all(np.median(behind[n]) < 0.35 for n in ("den", "attic")))
check(f"...the late one from the start all the same, closer behind by its end ({behind['late']})",
      behind["late"][0] > 0.8 and behind["late"][-1] < behind["late"][0] - 0.2)
check(f"...with no gap in it ({[x for n in hs for x in log_of(n) if x[1] == 'dry']})",
      not [x for n in hs for x in log_of(n) if x[1] == "dry"])
a, b = words_of(whole)[0]
loud = [db(raw_of(n)[found_in(raw_of(n), whole[a:b])[0]:][:b - a]) for n in ("late", "den")]
check(f"...as loud as each one's volume is (100 to 80: {loud[0] - loud[1]:.1f} dB)", 1.4 < loud[0] - loud[1] < 2.5)

# a key opens it once, and nothing else does
import socket  # noqa: E402


def come_with(line):
    with socket.create_connection(("127.0.0.1", port), 3) as c:
        c.settimeout(3)
        c.sendall(line)
        try:
            return c.recv(100)
        except OSError:
            return b"?"


key = ex.key_for(talk, "den")
talk.others["den"] = {"name": "den", "state": "asked", "why": ""}
check("a key opens it", come_with(key.encode() + b"\n")[:1] == b"S")
check("...once; and nothing else does", come_with(key.encode() + b"\n") == b"" and come_with(b"k" * 24 + b"\n") == b""
      and come_with(b"\n") == b"" and come_with(b"GET / HTTP/1.1\r\n\r\n") == b"")
key = ex.key_for(talk, "attic")
ex.forget(talk)
check("...nor a key once it's been heard by all of them", come_with(key.encode() + b"\n") == b"")

# one whose speaker's busy
tidy()
open(ROOM + "/den.busy", "w").close()
talk = W.Talk()
said = []
hs = listen_to(talk, ("den",), port, on_change=lambda: said.append(hs["den"].busy if "den" in hs else None))
mic = W.Mic(talk, "hw:0")
hs["den"].begin("spk-den", 100)
check("a speaker that something else has: it says so, and waits", until(lambda: hs["den"].busy, 3) and True in said)
time.sleep(0.4)
os.remove(ROOM + "/den.busy")
hs["den"].go.set()
time.sleep(1.2)
mic.stop()
until(lambda: talk.done(time.monotonic()), 10)
got, _ = how_heard("den", pcm_of(talk), mic_began())
check(f"...then plays every word of it ({[(round(a, 2), round(b, 3)) for a, b in got]})",
      len(got) and min(b for _, b in got) > 0.99 and talk.others["den"]["state"] == "heard")

# one that never gets the speaker
tidy()
open(ROOM + "/den.busy", "w").close()
was, W.WALKIE_FREE = W.WALKIE_FREE, 0.05
talk = W.Talk(text="Hello")
hs = listen_to(talk, ("den",), port)
talk.add(b"\1\0" * 8000)
talk.end()
hs["den"].begin("spk-den", 100)
until(lambda: talk.others["den"]["state"] == "no", 8)
check(f"...one that never gets it says why ({talk.others['den']})",
      talk.others["den"]["state"] == "no" and "busy" in talk.others["den"]["why"])
W.WALKIE_FREE = was

# held up on its way: further behind, then caught up between words
def feed(talk, x, hold=()):
    """What's said, a moment at a time as a microphone gives it (hold: from when, and for how long, it's held up): when
    the first of it was."""
    began = time.monotonic()

    def go():
        at = 0
        while at < len(x):
            now = time.monotonic() - began
            if hold and hold[0] <= now < sum(hold):
                now = hold[0]
            n = min(len(x), int(now * R) // 640 * 640)
            if n > at:
                talk.add((x[at:n] * 32767).astype("<i2").tobytes())
                at = n
            time.sleep(0.005)
        talk.end()
    threading.Thread(target=go, daemon=True).start()
    return began


r = np.random.default_rng(3)
sentence = np.concatenate([p for k in range(9) for p in (speech(0.6, 20 + k, 0.2), np.zeros(int(0.32 * R)))])
sentence = (sentence + r.normal(0, 1e-3, len(sentence))).astype(np.float32)
tidy()
talk = W.Talk()
hs = listen_to(talk, ("den",), port)
hs["den"].begin("spk-den", 100)
began = feed(talk, sentence, (2.0, 0.5))
until(lambda: talk.done(time.monotonic()), 20)
got, _ = how_heard("den", pcm_of(talk), began, 0.0)
late = [round(a, 2) for a, _ in got]
moves = [(at, k) for _, at, k in talk.moves]
check(f"held up for half a second on its way: it's that much further behind, then catches up between words ({late})",
      max(late) > late[0] + 0.3 and late[-1] < late[0] + 0.12 and np.mean([b > 0.99 for _, b in got]) > 0.8)
check(f"...what it's further behind by, and less so, told as it goes ({moves})",
      abs(sum(k for _, k in moves) * 0.02 - (late[-1] - late[0])) < 0.05 and max(k for _, k in moves) > 5
      and min(k for _, k in moves) < 0)

# a hole in the middle of a word: it dies away and comes in again, rather than click
h = W.Hearing("", 0, "")
tone = (np.sin(np.arange(960) * 0.13) * 9000).astype("<i2").tobytes()
h.sound += tone[:640]
got = [h.next_piece(320, 1.0)[0], h.next_piece(320, 0.01)[0], h.next_piece(320, 0.01)[0]]
h.sound += tone[640:]
got += [h.next_piece(320, 1.0)[0], h.next_piece(320, 1.0)[0]]
steps = np.abs(np.diff(np.concatenate(got)))[320:]     # (from the end of its first frame on)
check(f"a hole in the middle of a word doesn't click ({steps.max():.3f} from one sample to the next, at most)",
      len(np.concatenate(got)) == 1600 and steps.max() < 0.05 and np.abs(got[1]).max() > 0.2
      and not got[2].any() and np.allclose(got[4], np.frombuffer(tone[1280:], "<i2") / 32768, atol=1e-4))

# a TV (or Bluetooth headphones): a moment to wake up by, and nothing heard in it
tidy()
talk = W.Talk()
hs = listen_to(talk, ("den",), port)
hs["den"].begin("spk-den", 100, W.WALKIE_WAKES)
began = feed(talk, sentence[:4 * R])
until(lambda: talk.done(time.monotonic()), 20)
got, before = how_heard("den", pcm_of(talk), began, 0.0)
raw = raw_of("den")
hush, then = db(raw[:int(0.38 * R)]), db(raw[int(0.4 * R):R])
check(f"a TV gets a moment to wake up by: {W.WALKIE_WAKES} s of silence, not a sound in it ({hush:.0f} dB, then "
      f"{then:.0f})", hush < -150 and then > -40)
when = heard_at("den", int(W.WALKIE_WAKES * R))
check(f"...it says when its first word's heard, for the one that's talking to listen out for "
      f"({talk.starts['den'] - when:+.2f} s out)", abs(talk.starts["den"] - when) < 0.09)

# in the same room as the microphone
def in_this_room(known=None, secs=8.5):
    tidy()
    with open(ROOM + "/near", "w") as f:
        f.write("den 0.03 0.25\n")
    talk = W.Talk()
    hs = listen_to(talk, ("den", "attic"), port)
    mic = W.Mic(talk, "hw:0", known=known)
    for n in hs:
        hs[n].begin("spk-" + n, 100)
    time.sleep(secs)
    mic.stop()
    until(lambda: talk.done(time.monotonic()), 12)
    said = pcm_of(talk)
    after = said[int((len(SAYING) / R + 0.8) * R):]
    return mic, said, how_heard("den", said, mic_began())[0], db(after) if len(after) else None


was, W.Mic.listened = W.Mic.listened, lambda self, echo: None
_, _, _, left_in = in_this_room()
W.Mic.listened = was
mic, said, got, quiet = in_this_room()
check(f"one in the same room as the microphone hears it as it's said, too ({[round(float(a), 2) for a, _ in got]})",
      len(got) >= 3 and np.median([a for a, _ in got]) < 0.35 and np.mean([b > 0.99 for _, b in got]) > 0.5)
check(f"...and what comes out of it isn't sent again: quiet, once you stop ({quiet:.0f} dB; {left_in:.0f}, if it "
      "weren't taken out)", quiet < -45 and left_in > -35)
check(f"...it's remembered for the next time: which of them, and how much later than it says ({mic.near['late']})"
      if mic.near else "...it's remembered for the next time", mic.near and -7 < mic.near["late"].get("den", 99) < 8)
if mic.near:
    mic, said, got, quiet = in_this_room(mic.near, 6.5)
    check(f"...and is found the next time ({mic.near and mic.near['late']}, {quiet:.0f} dB)", mic.near and quiet < -45)
    knew = mic.near
    mic, said, _, _ = in_this_room(knew, 0.4)
    check(f"...and after a word or two, too short to tell ({len(said) / R:.1f} s), it's remembered still",
          mic.near is not None and "den" in mic.near["late"])
os.remove(ROOM + "/near")


# ones from before it was always live: one that talks, and one that hears it
def come(kinds, then):
    """What's sent on a port of its own, to whoever comes for it: its frames; then, a second later, the rest."""
    srv = socket.create_server(("127.0.0.1", 0))

    def go():
        conn, _ = srv.accept()
        with conn:
            conn.recv(100)
            for f in kinds:
                conn.sendall(f)
            time.sleep(1.0)
            old["then"] = time.monotonic()
            for f in then:
                conn.sendall(f)
            old["said"] = conn.recv(100)
            conn.settimeout(6)
            while b"done" not in old["said"]:
                more = conn.recv(100)
                if not more:
                    break
                old["said"] += more
    threading.Thread(target=go, daemon=True).start()
    return srv.getsockname()[1]


tidy()
old = {}
pcm = (sentence[:2 * R] * 32767).astype("<i2").tobytes()
frames = [W.walkie_frame(b"S", pcm[i:i + 1280]) for i in range(0, len(pcm), 1280)]
h = W.Hearing("127.0.0.1", come(frames[:4] + [W.walkie_frame(b"W")] + frames[4:20],
                                frames[20:] + [W.walkie_frame(b"E")]), "k" * 24).start()
h.begin("spk-den", 100)
until(lambda: h.state == "done", 12)
k, like = found_in(raw_of("den"), np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768)
check(f"one from before this that asks for it: heard once it's all been said, from the start ({like:.3f}, "
      f"{heard_at('den', max(0, k)) - old.get('then', 0):.2f} s after that)", like > 0.99
      and -0.1 < heard_at("den", max(0, k)) - old["then"] < 0.6 and b"done" in old["said"])
talk = W.Talk()
talk.others["den"] = {"name": "den", "state": "asked", "why": ""}
talk.add(b"\1\0" * 800)
with socket.create_connection(("127.0.0.1", port), 3) as c:
    c.sendall(ex.key_for(talk, "den").encode() + b"\n")
    c.recv(100)
    c.sendall(b"hearing\n")
    ok = until(lambda: "den" in talk.starts, 3)
    check("...one that doesn't say when it's heard: a guess", ok and 0 < talk.starts["den"] - time.monotonic() < 0.35)
    c.sendall(b"moved 5\nmoved 5 x\nmoved 99999999 1\nmoved 5 2\nhearing 12x\nwhat\n")
    until(lambda: talk.moves, 3)
    check(f"...and what isn't a word for it is left alone ({list(talk.moves)})", list(talk.moves) == [("den", 5, 2)])
    talk.end()
    c.sendall(b"done\n")
    until(lambda: talk.done(time.monotonic()), 3)
check("...it's heard all the same", talk.others["den"]["state"] == "heard")

# a microphone that won't open; a machine's own, on one of two channels
open(ROOM + "/micbusy", "w").close()
talk = W.Talk()
mic = W.Mic(talk, "hw:9")
until(lambda: talk.over, 6)
check(f"a microphone that won't open: said ({talk.why!r})",
      talk.why.startswith("The microphone didn't answer") and "No such file" in talk.why)
os.remove(ROOM + "/micbusy")
open(ROOM + "/say.keep", "wb").write(open(ROOM + "/say.wav", "rb").read())
say_wav(np.zeros(100))
quiet = W.Talk()
mic = W.Mic(quiet, "hw:0")
time.sleep(0.8)
early = mic.silent()
time.sleep(1.2)
check(f"one that gives hiss, however little, isn't taken for silent ({mic.loudest * 32768:.0f} of 32768)",
      not mic.silent() and not early)
mic.loudest = 0.0001                                   # (all zeros, or as good as: switched off, say)
check("...one that gives nothing is", mic.silent())
mic.stop()
until(lambda: quiet.over, 3)
os.replace(ROOM + "/say.keep", ROOM + "/say.wav")
talk = W.Talk()
mic = W.Mic(talk, "hw:0", 2)
time.sleep(1.2)
mic.stop()
until(lambda: talk.over, 3)
check(f"one that's on one of two channels ({db(pcm_of(talk)):.0f} dB)", db(pcm_of(talk)) > -30)

# whatever goes wrong with it, the talk's over: the others aren't left waiting for more
with open(ROOM + "/micdies", "w") as f:
    f.write("0.8")
talk = W.Talk()
mic = W.Mic(talk, "hw:0")
until(lambda: talk.over, 6)
check(f"a microphone that stops while you talk: that's said ({talk.why!r})",
      talk.why == "The microphone stopped" and talk.secs() > 0.5)
os.remove(ROOM + "/micdies")


def wrong(self, x):
    raise ValueError("something nobody thought of")


was, W.Echo.__call__ = W.Echo.__call__, wrong
talk = W.Talk()
mic = W.Mic(talk, "hw:0")
over = until(lambda: talk.over, 4)
W.Echo.__call__ = was
check(f"...whatever it was ({talk.why!r})", over and talk.why == "The microphone stopped")
ex.close()

# ---- two Pietatos ----------------------------------------------------------------------------------------------------
HERE, DEN, LOG = S + "/here", S + "/den", S + "/den.log"
for h in (HERE, DEN):
    for d in ("Music", "Videos", "Pictures", "Documents"):
        os.makedirs(f"{h}/{d}")
# a pretend Piper: for each line, a WAV of speech of its own (the same for the same words), as long as it is
PIPER = f'''#!{sys.executable}
import os, sys, time, wave, zlib
import numpy as np
out = sys.argv[sys.argv.index("-d") + 1]
n = 0
for line in sys.stdin:
    words = line.strip()
    r = np.random.default_rng(zlib.crc32(words.encode()))
    x = r.normal(0, 4000, int(22050 * 0.045 * len(words))) * (0.3 + 0.7 * np.sin(np.arange(int(22050 * 0.045
                                                                    * len(words))) / 1500.0) ** 2)
    n += 1
    path = os.path.join(out, f"{{n}}.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
        w.writeframes(np.clip(x, -32000, 32000).astype("<i2").tobytes())
    time.sleep(float(os.environ.get("PIPER_SLOW", "0.05")))
    print(path, flush=True)
'''


def read_aloud(words):
    """What the pretend Piper makes of them."""
    import zlib
    r, k = np.random.default_rng(zlib.crc32(words.encode())), int(22050 * 0.045 * len(words))
    return (r.normal(0, 4000, k) * (0.3 + 0.7 * np.sin(np.arange(k) / 1500.0) ** 2) / 32768).astype(np.float32)


for h, voice in ((HERE, "en_US-ryan-medium"), (DEN, "")):
    os.makedirs(f"{h}/lib/piper")
    os.makedirs(f"{h}/lib/voices")
    with open(f"{h}/lib/piper/piper", "w") as f:
        f.write(PIPER)
    os.chmod(f"{h}/lib/piper/piper", 0o755)
    if voice:
        for ext, text in ((".onnx", "x"), (".onnx.json", '{"audio": {"sample_rate": 22050}}')):
            with open(f"{h}/lib/voices/{voice}{ext}", "w") as f:
                f.write(text)
NONE = S + "/no-cards"                                 # (no sound cards, so no microphone; and a USB microphone)
MICS = S + "/usb-mic"
os.makedirs(NONE)
os.makedirs(MICS + "/card1/pcm0c")
with open(MICS + "/cards", "w") as f:
    f.write(" 1 [Mic            ]: USB-Audio - USB PnP Sound Device\n"
            "                      C-Media USB PnP Sound Device at usb-1, full speed\n")
with open(MICS + "/card1/usbid", "w") as f:
    f.write("0d8c:0014\n")


def den_start(env=None, home=DEN, name="Den", addr="127.0.0.3"):
    who = name.lower()
    p = subprocess.Popen([sys.executable, TESTS + "/peer_pietato.py", home, f"{S}/{who}.log", name,
                          "http://127.0.0.1:9", "Here"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                         stderr=open(f"{S}/{who}.err", "a"),
                         env=dict(os.environ, **{"PITATO_ADDR": addr, "PITATO_PIPER": home + "/lib",
                                                 "PITATO_ASOUND": NONE, "PITATO_OWN_MUSIC": "1", "WALKIE_WHO": who,
                                                 **(env or {})}))
    ready = p.stdout.readline().split()
    return p, ready[1] if ready[:1] == ["READY"] else ""


den, DEN_URL = den_start()
check(f"the den's Pietato is up ({DEN_URL})", DEN_URL.startswith("http://127.0.0.3:"))


def den_say(cmd, p=None):
    p = p or den
    p.stdin.write(cmd + "\n")
    p.stdin.flush()
    return p.stdout.readline()


def den_look(p=None):
    return json.loads(den_say("walkie look", p))


def den_log(since=0):
    try:
        with open(LOG) as f:
            return [json.loads(x) for x in f.read().splitlines()[since:] if x.strip()]
    except OSError:
        return []


os.environ["HOME"], os.environ["WALKIE_WHO"] = HERE, "here"
g.STATE_FILE = S + "/here.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.PADS_FILE = S + "/pads.json"; g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"
g.PIPER_DIR, g.VOICES_DIR = HERE + "/lib/piper", HERE + "/lib/voices"
g.ASOUND = NONE
g.home_dir = lambda: HERE
import gk_static; gk_static.use_home(g, HERE)  # noqa: E401
real_run = g.subprocess.run
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
g.list_devices = lambda: []
g.MEDIA_VT = 99


class FB:
    w, h = 640, 480
    real_w, real_h = 640, 480
    last, frames, parts = None, 0, 0

    def show(self, img):
        FB.last = img.copy()
        FB.frames += 1
        self.frames = FB.frames

    def show_part(self, img, box):
        FB.parts += 1
        self.show(img)

    def blank_outside(self, box):
        pass

    def invalidate(self):
        pass

    def close(self):
        pass


class Player:
    """What stands in for mplayer: what it's told, kept. locked: it has the sound card, till it's told to quit."""
    all = []

    def __init__(self, args, target):
        self.args, self.target, self.told, self.returncode, self.card = args, target, [], None, None
        self.stdin, self.stdout, self.stderr, self.said = self, iter(()), iter(()), []
        if os.path.exists(ROOM + "/here.one"):
            import fcntl
            self.card = open(ROOM + "/here.one", "a")
            fcntl.lockf(self.card, fcntl.LOCK_EX | fcntl.LOCK_NB)
        Player.all.append(self)

    def write(self, text):
        self.told += text.splitlines()
        if "quit" in text.split():
            self.kill()

    def flush(self):
        pass

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        self.returncode = 0
        if self.card is not None:
            self.card.close()
            self.card = None


def spawn(self, args, target):
    self.started = time.monotonic()
    self.paused = self.start_paused
    self.proc = Player(list(args), target)
    self.sound_used = g.sound_place(self.setting("sound"))


g.PlayerScreen.spawn = spawn
g.Framebuffer = FB
m = g.Media()
m.pie.heard[DEN_URL] = {"host": "Den", "seen": time.time() + 3600, "peer": True, "accent": "Green"}
toasts = []
was_toast = m.toast
m.toast = lambda text, secs=4: (toasts.append(text), was_toast(text, secs))[1]
control = g.Control()
server = g.serve_control(m, control, port=0, key="k" * 32)
with open(S + "/control-key", "w") as f:
    f.write("k" * 32)
sys.path.append(ROOT + "/pitato")
import webui  # noqa: E402
webui.HOME, webui.STATIC, webui.STATE_FILE = HERE, S + "/herestatic", g.STATE_FILE
os.makedirs(webui.STATIC + "/fonts")
webui.CONTROL, webui.CONTROL_KEY = ("127.0.0.1", server.server_address[1]), S + "/control-key"
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from werkzeug.serving import make_server  # noqa: E402
web = make_server("127.0.0.1", 0, webui.app, threaded=True)
threading.Thread(target=web.serve_forever, daemon=True).start()
HERE_URL = f"http://127.0.0.1:{web.server_port}"
den_say(f"peer {HERE_URL} Here")
done, errors = threading.Event(), []


def loop():
    try:
        g.run(type("UI", (), {"write": lambda *a: None, "syn": lambda *a: None})(), m, control, stop=done.is_set)
    except Exception as ex:
        import traceback
        traceback.print_exc()
        errors.append(ex)


threading.Thread(target=loop, daemon=True).start()


def on_loop(fn):
    """fn, on this one's main loop (as a button would be): what it gives back."""
    did, got = threading.Event(), []

    def job():
        try:
            got.append(fn())
        finally:
            did.set()
    m.soon_jobs.append(job)
    m.wake()
    did.wait(8)
    return got[0] if got else None


def press(name):
    on_loop(lambda: m.press(name))


def let_go(name):
    on_loop(lambda: m.release(name))


def tap(name):
    on_loop(lambda: (m.press(name), m.release(name)))


def typed(text):
    """The keyboard that's up, its box filled in and sent (as the web page's typing does)."""
    on_loop(lambda: m.web_type(text, True))


names = [t["name"] for t in g.LIBRARY]
kids = next(t for t in g.LIBRARY if t["name"] == "Home")["children"]
k = kids.index("Intercom") if "Intercom" in kids else -1
check(f"Home has Intercom, between Lights and Pi-hole ({kids})", kids[k - 1:k + 2]
      == ["Lights", "Intercom", "Pi-hole"])


def open_page():
    if not m.active:
        m.enter()
    m.tab, m.view = m.tab_index("walkie"), "list"
    m.dirty = True


on_loop(open_page)
check(f"its page, with no microphone: you type ({m.list_hints()[:1]})",
      until(lambda: m.walkie.on == [(DEN_URL, "Den")], 4) and m.list_hints()[0] == ("A", "Type a message")
      and m.walkie_now()[:2] == ("type", "Press A and type"))

# ---- typed -----------------------------------------------------------------------------------------------------------
tidy()
tap("a")
check(f"A: a box to type in ({m.kb and m.kb['title']!r})", m.view == "keys" and m.kb["title"]
      == "Say on your other Pietatos")
WORDS = "Dinner's ready! Can everybody come down to the kitchen?"
typed(WORDS)
seen = []
check("typed: the den's shows who, and the words, over the page that's up there",
      until(lambda: (lambda d: d["pop"] and (seen.append(d) or True))(den_look()), 8)
      and (seen[-1]["pop"]["name"], seen[-1]["pop"]["text"]) == ("Here", WORDS))


def under():
    """What's said under the last line said here."""
    talk = m.walkie.lines[-1]["talk"] if m.walkie.lines else None
    return m.walkie_under(talk) if talk is not None else ""


until(lambda: under() == "Heard by Den", 12)
check(f"...and here, it's in the list, heard ({[ln['text'] for ln in m.walkie.lines]}: {under()})",
      under() == "Heard by Den" and m.walkie.lines[-1]["text"] == WORDS and m.view == "list")
heard = raw_of("den")
parts = [read_aloud(p) for p in g.speech_sentences(g.speech_text(WORDS))]
rate = log_of("den")[0][3] if log_of("den") else None
got = [found_in(heard, p) for p in parts]
check(f"...read out loud by the voice here, all of it, in order, at its own rate ({[round(v, 3) for _, v in got]}, "
      f"{rate})", rate == "22050" and all(v > 0.99 for _, v in got)
      and [a for a, _ in got] == sorted(a for a, _ in got))
check(f"...and nothing before it ({got[0][0] / 22050:.2f} s of silence)", 0 <= got[0][0] < 2205
      and not heard[:got[0][0]].any())
d = den_look()
check(f"...on the den's own list too ({[(x['name'], x['text'], x['mine']) for x in d['lines']]})",
      [(x["name"], x["text"], x["mine"]) for x in d["lines"]] == [("Here", WORDS, False)])
check("...and the card's gone from its screen after a while (there to read meanwhile)", d["pop"] is not None
      and until(lambda: den_look()["pop"] is None, 14))

# two typed, one after the other
tidy()
on_loop(lambda: (m.walkie_say("The first of them."), m.walkie_say("And the second one, after it.")))
until(lambda: [m.walkie_under(ln["talk"]) if ln["talk"] else "" for ln in m.walkie.lines][-2:]
      == ["Heard by Den"] * 2, 15)
check(f"two typed, one after the other: both heard, in order ({[(x[1], x[2]) for x in log_of('den')]})",
      found_in(raw_of("den", 0), read_aloud("The first of them."))[1] > 0.99
      and found_in(raw_of("den", 1), read_aloud("And the second one, after it."))[1] > 0.99)
until(lambda: not m.walkie_going() and all(ln["sound"] for ln in list(m.walkie.lines)[-2:]), 6)
tap("left")
until(lambda: m.walkie_replay() is m.walkie.lines[-1], 3)
tap("up")
press("a")
check("...the first of them again: A, as it's pressed (there's no holding it to talk, with no microphone)",
      m.walkie_replay() is m.walkie.lines[-2])
let_go("a")
check("...and letting go of it changes nothing", m.walkie_replay() is m.walkie.lines[-2])
tap("b")

# no voice here: read by one there
for ext in (".onnx", ".onnx.json"):
    os.rename(f"{HERE}/lib/voices/en_US-ryan-medium{ext}", f"{DEN}/lib/voices/en_US-ryan-medium{ext}")
got_voice = []
m.voice.get = lambda vid: (got_voice.append(vid), True)[1]
tidy()
toasts.clear()
on_loop(lambda: m.walkie_say("Read it over there."))
check("no voice here: its words go, and the den's own voice reads them",
      until(lambda: found_in(raw_of("den"), read_aloud("Read it over there."))[1] > 0.99, 10))
check(f"...and one's fetched here, for next time ({got_voice}, {toasts})", got_voice == ["en_US-amy-low"]
      and any("No voice here yet" in t for t in toasts))
for ext in (".onnx", ".onnx.json"):
    os.remove(f"{DEN}/lib/voices/en_US-ryan-medium{ext}")
until(lambda: not den_look()["going"], 6)
tidy()
on_loop(lambda: m.walkie_say("Nobody can read this."))
check("no voice on either: the words are on its screen",
      until(lambda: (den_look()["pop"] or {}).get("text") == "Nobody can read this.", 6))
until(lambda: under().startswith("Not"), 6)
check(f"...without a sound, and it says so here ({under()!r})", under()
      == "Not heard by Den: it has no voice, so it's on its screen" and not log_of("den"))
for ext, text in ((".onnx", "x"), (".onnx.json", '{"audio": {"sample_rate": 22050}}')):
    with open(f"{HERE}/lib/voices/en_US-ryan-medium{ext}", "w") as f:
        f.write(text)

# ---- talked ----------------------------------------------------------------------------------------------------------
listened = []
m.listen_now = lambda quiet=False: listened.append(m.walkie_deaf())
g.ASOUND = MICS
until(lambda: m.walkie_now()[0] == "mic", 5)
check(f"a microphone plugged in: hold A to talk, or X ({m.walkie_now()[:2]}, {m.list_hints()[:3]})", m.walkie_now()[:2]
      == ("mic", "Hold A to talk live") and m.list_hints()[:3] == [("A", "Talk live"), ("X", "Voice message"),
                                                                   ("Y", "Type")])
check(f"...the bot doesn't listen while the page's up ({listened})", listened == [True])
tidy()
press("a")
check("A held: the den hears you", until(lambda: m.walkie_now()[:2] == ("talk", "Talk now"), 5)
      and until(lambda: den_look()["pop"] and den_look()["pop"]["text"] == "is talking", 3))
parts0 = FB.parts
time.sleep(1.5)
sound = m.walkie.talk.sound
check(f"...the button's ring as loud as you are ({FB.parts - parts0} looks, just of it, in 1.5 s)",
      5 <= FB.parts - parts0 <= 14 and m.walkie.talk.level > 0)
check(f"...the web page's remote holds A down here too ({m.web_holds()})", m.web_holds())
let_go("a")
until(lambda: m.walkie.talk is None, 4)
line = m.walkie.lines[-1]
check(f"...let go of: that's all ({line['secs']:.1f} s of it), and heard to its end",
      until(lambda: m.walkie_under(line["talk"]) == "Heard by Den", 8) and 1.4 < line["secs"] < 3.5)
got, before = how_heard("den", pcm_of(sound), mic_began())
until(lambda: not line["talk"].sound, 3)
check(f"...every word of it, as it was said ({[(round(a, 2), round(b, 3)) for a, b in got]}), and not a sound before "
      f"it ({before:.0f} dB)", len(got) and np.mean([b > 0.99 for _, b in got]) >= 0.5
      and np.median([a for a, _ in got]) < 0.6 and before < -45)
check(f"...and what's sent of it is let go of then ({len(line['talk'].sound)} bytes kept, besides the list's)",
      not line["talk"].sound)
with open(ROOM + "/recorded") as f:
    rec = f.read()
check(f"...from the microphone that's plugged in ({rec.strip()})", "plughw:CARD=Mic,DEV=0" in rec)
until(lambda: den_look()["lines"][-1]["secs"] >= 1, 5)
d = den_look()["lines"][-1]
check(f"...it's on the den's list, how long it was ({d})", d["secs"] >= 1 and (d["name"], d["text"]) == ("Here", ""))
tidy()
tap("a")
time.sleep(0.8)
going = m.walkie.talk is not None
check(f"A pressed quickly: you talk till it's pressed again ({m.list_hints()})", going
      and m.list_hints() == [("A", "Done")])
tap("a")
check("...pressed again: that's all", until(lambda: m.walkie.talk is None, 4) and m.view == "list")
until(lambda: not m.walkie.kept, 8)
tidy()
press("a")
time.sleep(0.8)
listened.clear()
press("b")
check("the page left while you talk: over, and the bot listens again",
      until(lambda: m.walkie.talk is None and m.walkie.mic is None, 4) and m.view != "keys"
      and until(lambda: listened == [False], 4))
let_go("a")
until(lambda: not m.walkie.kept, 8)
on_loop(open_page)
until(lambda: m.walkie.mic_here, 4)

# ---- a voice message, and playing it again ---------------------------------------------------------------------------
def lines_there():
    return den_look()["lines"]


tidy()
n = len(m.walkie.lines)
press("x")
check(f"X held: a voice message ({m.walkie_now()[:2]}, {m.list_hints()})",
      until(lambda: m.walkie_now()[:2] == ("talk", "Say your message"), 4)
      and m.list_hints() == [("X", "Let go to send it"), ("B", "Don't send it")] and m.web_holds())
time.sleep(1.8)
check("...none of it's heard yet", not log_of("den") and not den_look()["hearing"] and len(m.walkie.lines) == n)
sound = m.walkie.talk.sound
let_go("x")
until(lambda: log_of("den"), 5)
check(f"...let go of: it's sent ({(den_look()['pop'] or {}).get('text')})", until(
    lambda: (den_look()["pop"] or {}).get("text") == "left a voice message", 4))
until(lambda: under() == "Heard by Den", 10)
message = m.walkie.lines[-1]
got = found_in(raw_of("den"), pcm_of(sound))
check(f"...and heard, all of it just as it was said ({got[1]:.3f} the same; {under()})", got[1] > 0.995
      and under() == "Heard by Den" and len(m.walkie.lines) == n + 1 and message["message"] and message["secs"] > 1.4)
until(lambda: lines_there()[-1]["message"], 4)
check(f"...it's a voice message on the den's list too ({lines_there()[-1]})",
      {k: lines_there()[-1][k] for k in ("message", "sound", "mine", "name")}
      == {"message": True, "sound": True, "mine": False, "name": "Here"})


def not_sent(what, do, says, secs=0.9):
    """A voice message that isn't sent after all: nobody hears it, and it's not on the list."""
    tidy()
    toasts.clear()
    n = len(m.walkie.lines)
    press("x")
    until(lambda: m.walkie.mic, 3)
    time.sleep(secs)
    do()
    until(lambda: m.walkie.talk is None, 5)
    let_go("x")
    time.sleep(0.5)
    check(f"{what} ({toasts})", any(says in t for t in toasts) and not log_of("den") and len(m.walkie.lines) == n
          and not m.walkie.kept)


not_sent("B: a voice message that isn't sent", lambda: press("b"), "Not sent")
check("...the page is still there", m.walkie_page())
not_sent("X only brushed, and pressed again: too short to be one", lambda: (let_go("x"), tap("x")), "Hold X", 0.0)
not_sent("the page left before it's sent", lambda: on_loop(lambda: setattr(m, "view", "home")), "Not sent")
on_loop(open_page)
until(lambda: m.walkie.mic_here, 4)
say_wav(np.zeros(100))
with open(S + "/bin/arecord") as f:
    real_arecord = f.read()
with open(S + "/bin/arecord", "w") as f:
    f.write(real_arecord.replace("r.normal(0, 6, n)", "np.zeros(n)"))
not_sent("nothing from the microphone: not sent, and that's said", lambda: let_go("x"), "Nothing came from", 2.0)
with open(S + "/bin/arecord", "w") as f:
    f.write(real_arecord)
say_wav(SAYING)

# what's been said, played again here
on_loop(lambda: m.walkie_line("Attic", "http://10.0.0.9:5432", "",
                              sound=(np.sin(np.arange(3 * R) * 0.2) * 6000).astype("<i2").tobytes()))
attic = m.walkie.lines[-1]
tidy()
volume = m.volume
tap("left")
check(f"◀: the last thing that was said, again ({m.walkie_now()[:2]}, {m.list_hints()})",
      until(lambda: m.walkie_replay() is attic, 3) and m.walkie_now()[:2] == ("hear", "Attic, again")
      and m.list_hints()[:3] == [("A", "Stop"), ("X", "Send again"), ("▲▼", "Messages")]
      and m.list_hints()[-1] == ("B", "Back"))
check("...here, and only here", until(
    lambda: found_in(raw_of("here")[:R], pcm_of(attic["sound"])[:R // 2])[1] > 0.99, 4) and not log_of("den"))
tap("up")
check(f"▲, while it plays: the one above it's picked out, and that's enough of this one ({m.walkie_now()[:2]}); the "
      f"volume's as it was ({volume}, {m.volume})", m.walkie.mark is message and m.walkie_replay() is None
      and m.volume == volume and m.walkie_now()[:2] == ("again", "Press A to play it"))
time.sleep(0.6)
check("...not played till A's pressed, however long it's picked out", not m.walkie_going()
      and m.list_hints()[0] == ("A", "Play"))
tidy()
tap("a")
check(f"A: it's played ({m.walkie_now()[1]}), and it's not you talking", until(
    lambda: m.walkie_replay() is message, 3) and m.walkie_now()[1] == "You, again" and m.walkie.talk is None)
check("...all of it", until(lambda: not m.walkie_going(), 8)
      and found_in(raw_of("here"), pcm_of(message["sound"]))[1] > 0.995 and not log_of("den"))
tap("right")
check("...▶ there plays that one, too, not the last", until(lambda: m.walkie_replay() is message, 3)
      and m.walkie.mark is message)
tap("down")
check(f"▼: the one below ({m.volume})", m.walkie.mark is attic and m.volume == volume and not m.walkie_going())
tap("a")
check("...A: played", until(lambda: m.walkie_replay() is attic, 3))
tap("a")
check("...A again: enough of it, and it's still picked out", until(lambda: not m.walkie_going(), 3)
      and m.walkie.mark is attic)
tap("a")
tap("b")
check("B: enough of it, and back to who hears you, the page still there", until(lambda: not m.walkie_going(), 3)
      and m.walkie.mark is None and m.walkie_page() and m.walkie_now()[:2] == ("mic", "Hold A to talk live"))
tap("right")
check("▶: the last of it, too", until(lambda: m.walkie_replay() is attic, 3) and m.walkie.mark is attic)
tap("left")
check("...◀ is back as well, and enough of it", until(lambda: not m.walkie_going(), 3) and m.walkie.mark is None)
tap("right")
until(lambda: m.walkie_replay() is attic, 3)
tidy()
n = len(m.walkie.lines)
press("a")
check("A held on one of them: you talk, live", until(lambda: m.walkie_now()[:2] == ("talk", "Talk now"), 5)
      and m.walkie_replay() is None and m.walkie.mark is None)
time.sleep(0.5)
let_go("a")
check("...till it's let go of", until(lambda: m.walkie.talk is None and len(m.walkie.lines) == n + 1, 5)
      and until(lambda: under() == "Heard by Den" and not m.walkie.kept, 10) and bool(log_of("den")))
m.walkie.lines.pop()
tidy()
on_loop(lambda: m.web_tap(*next(((x0 + x1) // 2, (y0 + y1) // 2) for (x0, y0, x1, y1), what in m.taps_now()
                                if what == ("walkie", attic["n"]))))
check("tapped: that one", until(lambda: m.walkie_replay() is attic, 3))
tap("up")
check(f"...▲: the one above that ({m.volume})", m.walkie.mark is message and m.walkie_replay() is None
      and m.volume == volume)
tap("b")
on_loop(lambda: m.walkie_again(attic))
until(lambda: m.walkie_replay() is attic, 3)
tidy()
press("a")
check("A, while it plays: you talk, and it stops", until(lambda: m.walkie_now()[:2] == ("talk", "Talk now"), 5)
      and m.walkie_replay() is None)
toasts.clear()
tap("left")
check(f"...and it isn't played over you ({toasts})", toasts == ["You're talking"] and m.walkie_replay() is None)
time.sleep(0.6)
let_go("a")
until(lambda: m.walkie.talk is None and not m.walkie.kept, 8)
check("...what you said is there to play again too", m.walkie.lines[-1]["sound"] and m.walkie_kept()[-2] is attic)

# ---- said there, heard here ------------------------------------------------------------------------------------------
den.stdin.close()
den.wait(10)
shutil.copytree(HERE + "/lib/voices", DEN + "/lib/voices", dirs_exist_ok=True)
den, DEN_URL2 = den_start({"PITATO_ASOUND": MICS})
m.pie.heard.pop(DEN_URL)
DEN_URL = DEN_URL2
m.pie.heard[DEN_URL] = {"host": "Den", "seen": time.time() + 3600, "peer": True, "accent": "Green"}
den_say(f"peer {HERE_URL} Here")


def home():
    m.view, m.home_sel = "home", 0
    m.dirty = True


on_loop(home)
tidy()
songs = [dict(g.item(f"/m/{n}.mp3", n, "audio", f"/m/{n}.mp3")) for n in ("One", "Two")]


def play_song(at=60.0):
    m.play(songs, 0, start=at, show=False)
    m.pos = at + 5


on_loop(play_song)
song = Player.all[-1]
den_say("walkie say Is anybody there?")
check("typed on the den's, music on here: who it is and what they said, over the home screen",
      until(lambda: (m.walkie_pop() or {}).get("msg", {}).get("text") == "Is anybody there?", 8)
      and m.group_shown() == m.walkie_pop()["msg"]["id"] and m.walkie_pop()["msg"]["name"] == "Den")
green = np.array(dict(g.ACCENTS)["Green"])


def greens():
    """How much of the foot of the screen is the den's green."""
    return int(np.sum(np.all(np.asarray(FB.last.convert("RGB"))[300:432, 12:160] == green, axis=-1)))


check("...on a card, its name in its colour", until(lambda: greens() > 20, 3))
check("...heard here, by the den's voice", until(lambda: found_in(raw_of("here"), read_aloud("Is anybody there?"))[1]
                                                 > 0.99, 8))
until(lambda: not m.walkie_going() and not m.ducked, 5)
loud = [c.split()[2] for c in song.told if " volume " in c]
check(f"...the music quieter meanwhile, then as loud as it was, playing on ({loud})", loud
      == [str(m.volume // 4), str(m.volume)] and m.proc is song and not m.paused)

# where the sound card takes one thing at a time
open(ROOM + "/here.one", "w").close()
until(lambda: not m.walkie_going(), 5)
tidy_one = [f for f in os.listdir(ROOM) if f.startswith("here-") or f == "here.log"]
for f in tidy_one:
    os.remove(f"{ROOM}/{f}")
on_loop(play_song)
song = Player.all[-1]
den_say("walkie say Turn that down please.")
check("a sound card that takes one thing at a time: the music's stopped for it",
      until(lambda: song.returncode is not None, 8))
check("...and it's heard", until(lambda: found_in(raw_of("here"), read_aloud("Turn that down please."))[1] > 0.99, 8))
until(lambda: Player.all[-1] is not song and m.proc is Player.all[-1], 8)
check(f"...then the song goes on from where it was ({Player.all[-1].args[-2:]})", m.proc is not song
      and Player.all[-1].target == "/m/One.mp3" and Player.all[-1].args[-2:] == ["-ss", "62"])
on_loop(lambda: (m.cmd("pause"), setattr(m, "paused", True)))
song = Player.all[-1]
den_say("walkie say And now?")
check("...one that was paused is paused again after",
      until(lambda: Player.all[-1] is not song and m.proc is Player.all[-1], 10) and m.paused)
until(lambda: not m.walkie_going(), 6)
film = [dict(g.item("/v/film.mp4", "Film", "video", "/v/film.mp4"))]


def play_film():
    m.play(film, 0, start=600)
    m.pos = 605.0


on_loop(play_film)
video = Player.all[-1]
for f in [f for f in os.listdir(ROOM) if f.startswith("here-")]:
    os.remove(f"{ROOM}/{f}")
den_say("walkie say Your turn to walk the dog.")
until(lambda: any("osd_show_text" in c for c in video.told), 8)
osd = [c for c in video.told if "osd_show_text" in c]
check(f"a video: its own words say who, and what ({osd})", any("Den: Your turn to walk the dog." in c for c in osd))
check("...it's stopped for it, and it's heard, its card on the page meanwhile",
      until(lambda: video.returncode is not None, 6) and m.walkie_pop() is not None
      and until(lambda: found_in(raw_of("here"), read_aloud("Your turn to walk the dog."))[1] > 0.99, 8))
until(lambda: Player.all[-1] is not video and m.proc is Player.all[-1], 8)
check(f"...then goes on from where it was ({Player.all[-1].args[-2:]})", m.proc is not video
      and Player.all[-1].target == "/v/film.mp4" and Player.all[-1].args[-2:] == ["-ss", "602"])
on_loop(m.stop)


class Run:
    """What stands in for a game: what it's told, kept."""
    attract, ended = False, False

    def __init__(self):
        self.told, self.game = [], {"path": "/g/x.nes", "title": "X", "system": "nes"}
        self.state = "on"

    def send(self, line):
        self.told.append(line)
        return True


run = Run()
was_tick = m.game_tick
m.game_tick = lambda now: None
open(ROOM + "/here.busy", "w").close()                 # (the game has the sound card, till it's told to let go of it)


def as_a_game():
    m.view, m.game, m.game_sound = "game", run, ("", "")


on_loop(as_a_game)
for f in [f for f in os.listdir(ROOM) if f.startswith("here-")]:
    os.remove(f"{ROOM}/{f}")
den_say("walkie say Bedtime!")
until(lambda: "sound null" in run.told, 8)
check(f"a game: it says who, and what; its sound's let go of ({run.told})", "sound null" in run.told
      and run.told[0] == f"volume {m.volume // 4}" and "notice Den: Bedtime!" in run.told)
os.remove(ROOM + "/here.busy")
check("...it's heard, over the game", until(lambda: found_in(raw_of("here"), read_aloud("Bedtime!"))[1] > 0.99, 8))
until(lambda: "sound -" in run.told, 6)
time.sleep(0.2)
check(f"...and the game has its sound again, as loud as it was ({run.told[-2:]})",
      run.told[-2:] == ["sound -", f"volume {m.volume}"])


def no_game():
    m.game, m.view, m.game_sound = None, "home", None


on_loop(no_game)
m.game_tick = was_tick
os.remove(ROOM + "/here.one")

# two at once: said on the den's while you talk here
on_loop(open_page)
until(lambda: m.walkie.mic_here, 4)
tidy()
press("a")
until(lambda: m.walkie_now()[1] == "Talk now", 5)
ex = W.Exchange(0)                                     # (another of yours, at the den's address: to be heard here)
theirs = W.Talk()
theirs.others["here"] = {"name": "here", "state": "asked", "why": ""}
theirs.add((np.sin(np.arange(R) * 0.2) * 6000).astype("<i2").tobytes())
theirs.end()
client = webui.app.test_client()
got = client.post("/api/walkie", json=theirs.asks(ex.key_for(theirs, "here"), ex.port()),
                  base_url="http://192.168.1.30:5432", environ_base={"REMOTE_ADDR": "127.0.0.3"}).get_json()
time.sleep(1.0)
check(f"said on another while you talk: it waits its turn ({got})", got.get("ok") and got.get("queued") is True
      and len(m.walkie.coming) == 1 and not m.walkie.coming[0].playing and raw_of("here").size == 0)
let_go("a")
until(lambda: theirs.others["here"]["state"] == "heard", 10)
check(f"...heard once you're done ({theirs.others['here']})", theirs.others["here"]["state"] == "heard"
      and found_in(raw_of("here"), pcm_of(theirs))[1] > 0.95)
ex.close()
until(lambda: not m.walkie_going(), 6)

# talked on the den's: A here, meanwhile
tidy()
den_say("walkie open")
until(lambda: den_look()["mic"], 5)
den_say("walkie talk")
check("somebody talking on the den's: it's their name on the page here",
      until(lambda: m.walkie_now()[:2] == ("hear", "Den is talking"), 6))
toasts.clear()
tap("a")
check(f"...and A waits for them ({toasts})", toasts == ["Den is talking"] and m.walkie.talk is None)
volume = m.volume
tap("down")
check(f"...▲▼ are how loud they are here, meanwhile ({volume}, then {m.volume}; {m.list_hints()})",
      m.volume == volume - g.VOLUME_STEP and ("▲▼", "Volume") in m.list_hints() and m.walkie.mark is None)
tap("up")
time.sleep(1.0)
was = m.walkie.lines[-1]
den_say("walkie done")
until(lambda: m.walkie.lines[-1] is not was and not m.walkie_going(), 8)
line = m.walkie.lines[-1]
check(f"...it's on the list here, once they're done, how long it was ({line['name']}, {line['secs']:.1f} s)",
      line is not was and line["name"] == "Den" and line["secs"] > 0.8 and max(line["bars"]) == 1.0)

# a voice message from there; while something's being played again here, too
tidy()
tap("left")
until(lambda: m.walkie_replay() is line, 3)
den_say("walkie message")
time.sleep(1.2)
check("a voice message being said on the den's: nothing of it here yet", all(h.again for h in m.walkie.coming))
until(lambda: not m.walkie_going(), 8)
tap("a")
again = m.walkie_replay()
den_say("walkie message")
check(f"...sent: it's heard here, and what was being played again stops for it ({m.walkie_now()[1]})", again is not None
      and until(lambda: m.walkie_now()[1] == "Den's message", 6) and m.walkie_replay() is None)
volume = m.volume
toasts.clear()
tap("a")
check(f"...A waits for it ({toasts})", toasts == ["Den is talking"] and m.walkie.down is None)
tap("up")
at = [ln is m.walkie.mark for ln in m.walkie.lines].index(True) - len(m.walkie.lines)
check(f"...and ▲ is still the one above, not how loud it is ({at}, {m.volume}; {m.walkie_foot()})", at == -2
      and m.volume == volume and ("▲▼", "Messages") in m.walkie_foot() and m.walkie_now()[1] == "Den's message")
tap("down")
until(lambda: not m.walkie_going(), 8)
check(f"...and it's on the list, to play again ({m.walkie.lines[-1]['secs']:.1f} s)", m.walkie.lines[-1]["message"]
      and m.walkie.lines[-1]["sound"] and m.walkie.lines[-1]["name"] == "Den")
check("...and the one that was picked out still is", m.walkie.mark is again)
tap("b")
den_say("walkie close")

# ---- by a button of its own, wherever you are ------------------------------------------------------------------------
HOME_BUTTON = ("side", "Home")
until(lambda: not m.walkie_going(), 8)
on_loop(m.go_home)
until(lambda: not m.walkie.page, 3)
told = [m.say_there]
says = []
m.say_there = lambda text, secs=3: (says.append(text), told[0](text, secs))[1]


def hold(down=True, message=False):
    on_loop(lambda: m.walkie_hold(down, HOME_BUTTON, message))


def card():
    return ((m.walkie_pop() or {}).get("msg") or {}).get("text")


def fresh():
    until(lambda: not m.walkie_going() and not m.walkie.kept and m.walkie.pop is None and den_look()["pop"] is None, 12)
    tidy()
    del says[:], toasts[:], listened[:]


fresh()
m.walkie.to = ("http://127.0.0.9:1", "Elsewhere")      # (picked on its page, and not on: this is for everyone)
lines_before, n = list(m.walkie.lines), m.walkie.count
hold()
first = card()
check(f"a button of its own, held on the home screen: the den hears you, and a card says so ({first}, then {card()})",
      first == "Calling…" and until(lambda: card() == "Den hears you. Let go when you're done", 6) and m.view == "home"
      and m.group_shown() is not None and until(lambda: (den_look()["pop"] or {}).get("text") == "is talking", 3))
time.sleep(1.4)
sound = m.walkie.talk.sound
hold(False)
until(lambda: m.walkie.talk is None, 4)
line = m.walkie.lines[-1]
got, before = how_heard("den", pcm_of(sound), mic_began())
check(f"...let go of: that's all ({line['secs']:.1f} s), and it was heard from its first word, for everyone "
      f"({[(round(a, 2), round(b, 3)) for a, b in got]}, {before:.0f} dB before it)", m.walkie.count == n + 1
      and line["to"] is None and 1.2 < line["secs"] < 3.5 and len(got) and np.mean([b > 0.99 for _, b in got]) >= 0.5
      and before < -45)
check(f"...who heard it, on the card, for a moment ({card()})", until(lambda: card() == "Heard by Den", 6)
      and until(lambda: m.walkie.pop is None, 5))
check(f"...and the bot listens again ({listened})", listened and listened[-1] is False)
m.walkie.to = None

fresh()
hold()
time.sleep(0.05)
hold(False)
until(lambda: m.walkie.talk is None, 4)
time.sleep(0.6)
check(f"only brushed: your others never know, and it says how ({says})", says == ["Hold it down while you talk"]
      and not log_of("den") and den_look()["pop"] is None and not den_look()["hearing"]
      and m.walkie.count == n + 1 and card() is None and not m.walkie.kept)

fresh()
on_loop(play_song)
song = Player.all[-1]
hold()
until(lambda: card() and "hears" in card(), 6)
quiet = m.paused
hold(False)
until(lambda: not m.paused, 8)
check(f"music on here: paused while you talk, and on again ({[c for c in song.told if c == 'pause']})", quiet
      and m.proc is song and song.told.count("pause") == 2 and song.returncode is None)
on_loop(m.stop)

fresh()
on_loop(play_film)
video = Player.all[-1]
hold()
until(lambda: "Talking to everyone. Let go when you're done" in says, 6)
quiet = m.paused, video.told.count("pause")
time.sleep(0.5)
hold(False)
until(lambda: not m.paused, 6)
osd = [c for c in video.told if "osd_show_text" in c]
check(f"a film: it waits while you talk, says so itself, and goes on ({quiet}, {osd})", quiet == (True, 1)
      and m.proc is video and video.told.count("pause") == 2 and any("Talking to everyone" in c for c in osd)
      and video.returncode is None)
until(lambda: not m.walkie.kept, 8)
on_loop(lambda: setattr(m, "kind", "live"))
del video.told[:]
fresh()
hold()
until(lambda: "Talking to everyone. Let go when you're done" in says, 6)
hold(False)
until(lambda: not m.walkie_going() and any(c.split()[-2:] == [str(m.volume), "1"] for c in video.told), 6)
loud = [c for c in video.told if " volume " in c]
check(f"live TV goes on, silent meanwhile ({loud})", "pause" not in video.told and not m.paused
      and loud == ["pausing_keep volume 0 1", f"pausing_keep volume {m.volume} 1"])
on_loop(m.stop)

# one that answers while you talk over a film, where the sound card takes one thing at a time
fresh()
open(ROOM + "/here.one", "w").close()
on_loop(play_film)
video = Player.all[-1]
hold()
until(lambda: "Talking to everyone. Let go when you're done" in says, 6)
den_say("walkie say Coming!")
until(lambda: m.walkie.coming, 8)
hold(False)
check("somebody says something meanwhile: it's heard once you're done, over the film that waited",
      until(lambda: found_in(raw_of("here"), read_aloud("Coming!"))[1] > 0.99, 10))
until(lambda: Player.all[-1] is not video and m.proc is Player.all[-1], 8)
check(f"...and the film's on again after, playing ({Player.all[-1].args[-2:]})", Player.all[-1] is not video
      and m.proc is Player.all[-1] and not m.paused and Player.all[-1].target == "/v/film.mp4")
on_loop(m.stop)
os.remove(ROOM + "/here.one")

fresh()
run, m.game_tick = Run(), lambda now: None
on_loop(as_a_game)
hold()
until(lambda: any(c.startswith("notice") for c in run.told), 6)
time.sleep(0.4)
hold(False)
until(lambda: "sound -" in run.told, 6)
check(f"in a game: its sound's off while you talk, it says you're on, and its sound's on again ({run.told})",
      run.told == ["sound null", "notice Talking to everyone. Let go when you're done", "sound -"] and m.game is run)
until(lambda: not m.walkie.kept, 8)
on_loop(no_game)
m.game_tick = was_tick

fresh()
hold(message=True)
until(lambda: card() == "Say your message. It's sent when you let go", 4)
time.sleep(1.4)
quiet = not log_of("den") and not den_look()["hearing"]
sound = m.walkie.talk.sound
hold(False)
check(f"held for a voice message: it's sent as it's let go of, not before ({says})", quiet and until(
    lambda: (den_look()["pop"] or {}).get("text") == "left a voice message", 5)
      and until(lambda: card() == "Heard by Den", 8) and found_in(raw_of("den"), pcm_of(sound))[1] > 0.99
      and m.walkie.lines[-1]["message"])
fresh()
hold(message=True)
hold(False)
until(lambda: m.walkie.talk is None, 4)
time.sleep(0.3)
check(f"...only brushed: not sent ({says})", says == ["Hold it down while you say your message"] and not log_of("den"))

fresh()
den_say("walkie open")
until(lambda: den_look()["mic"], 5)
den_say("walkie talk")
until(lambda: m.walkie.coming, 6)
hold()
hold(False)
check(f"one of the others is talking: it waits for them ({says})", says == ["Den is talking"] and m.walkie.talk is None)
den_say("walkie done")
den_say("walkie close")
fresh()
on_loop(open_page)
until(lambda: m.walkie.page and m.walkie.mic_here, 4)
hold()
hints = m.list_hints()
until(lambda: m.walkie_now()[1] == "Talk now", 6)
on_loop(m.go_home)
time.sleep(0.6)
still = m.walkie.talk is not None and m.walkie.mic is not None
hold(False)
check(f"on its own page too, and it goes on as you leave that ({hints})", still and until(lambda: m.walkie.talk is None,
        4)
      and hints == [("HOME", "Let go when you're done")])
fresh()
on_loop(m.rest_ask)
dark = m.resting
hold()
check("the screen off: it comes on, and you're heard", dark and not m.resting and until(
    lambda: card() == "Den hears you. Let go when you're done", 6))
hold(False)
fresh()
g.ASOUND = NONE
hold()
hold(False)
check(f"no microphone: it says so ({says})", says == ["The intercom needs a microphone to talk into"]
      and m.walkie.talk is None)
g.ASOUND = MICS
fresh()
m.say_there = told[0]
m.walkie.lines = type(m.walkie.lines)(lines_before, maxlen=m.walkie.lines.maxlen)

# ---- just one of them ------------------------------------------------------------------------------------------------
on_loop(open_page)
until(lambda: m.walkie.mic_here and not m.walkie_going(), 6)
volume = m.volume
hints = m.list_hints()
tap("up")
check(f"one other on, nobody to pick between: ▲▼ go to the messages, the last of them, and nothing's played ({hints})",
      m.walkie.mark is m.walkie.lines[-1] and m.volume == volume and not m.walkie_going()
      and ("▲▼", "Messages") in hints)
tap("b")
lines, m.walkie.lines = m.walkie.lines, type(m.walkie.lines)(maxlen=m.walkie.lines.maxlen)
hints = m.list_hints()
toasts.clear()
tap("down")
check(f"...with nothing said yet: how loud it is here ({volume}, then {m.volume}; {hints}, {toasts})",
      m.volume == volume - g.VOLUME_STEP and ("▲▼", "Volume") in hints and m.walkie.mark is None)
tap("up")
toasts.clear()
tap("left")
check(f"...and nothing to play again ({toasts})", toasts == ["Nothing to play again yet"] and m.walkie.mark is None)
m.walkie.lines = lines
ATTIC = S + "/attic"
for d in ("Music", "Videos", "Pictures", "Documents"):
    os.makedirs(f"{ATTIC}/{d}")
shutil.copytree(HERE + "/lib", ATTIC + "/lib")
attic, ATTIC_URL = den_start(home=ATTIC, name="Attic", addr="127.0.0.4")
den_say(f"peer {HERE_URL} Here", attic)
PINK = np.array(dict(g.ACCENTS)["Pink"])


def attic_on(url=None):
    m.pie.heard[url or ATTIC_URL] = {"host": "Attic", "seen": time.time() + 3600, "peer": True, "accent": "Pink"}


def attic_heard():
    """What's got to the attic's, if anything: said out loud there, on its screen, or on its list."""
    d = den_look(attic)
    return [x[1] for x in log_of("attic")] + ([d["pop"]["text"]] if d["pop"] else []) + \
        [x["text"] or "talked" for x in d["lines"]]


attic_on()
until(lambda: len(m.walkie.on) == 2, 4)
A_, D_ = (ATTIC_URL, "Attic"), (DEN_URL, "Den")
picked = []
for name in ("down", "down", "down", "up"):
    tap(name)
    picked.append(m.walkie.to)
check(f"another one on: ▲▼ pick who hears it, round and round ({[p and p[1] for p in picked]}; {m.list_hints()[3]})",
      m.walkie_rows() == [None, A_, D_] and picked == [A_, D_, None, D_] and m.volume == volume
      and m.list_hints()[3] == ("▲▼", "Who hears it"))
check(f"...the page says so, in its colour ({m.walkie_now()[:2]})", m.walkie_now()[:2]
      == ("mic", "Hold A to talk to Den")
      and tuple(m.walkie_now()[3]) == tuple(green))
foot = m.walkie_foot()
check(f"...with room for it along the bottom ({foot})", [h[0] for h in foot] == ["A", "X", "Y", "▲▼", "◀▶", "B"]
      and foot[3][1] == "Who hears")

# typed, live, a voice message: the den's alone hears it
tidy()
tap("y")
title = m.kb and m.kb["title"]
typed("Just between us.")
until(lambda: den_look()["pop"], 8)
d = den_look()
until(lambda: under() == "Heard by Den", 12)
check(f"typed: said on the den's ({title!r}, {under()})", title == "Say on Den" and under() == "Heard by Den"
      and found_in(raw_of("den"), read_aloud("Just between us."))[1] > 0.99)
check(f"...which says it's just to it ({d['pop']['name']}, {d['pop']['to']}: {d['pop']['text']})",
      (d["pop"]["name"], d["pop"]["to"], d["pop"]["text"]) == ("Here", "just to you", "Just between us.")
      and d["lines"][-1]["to"] == "you" and m.walkie.lines[-1]["to"] == D_)
check(f"...and nothing of it gets to the attic's ({attic_heard()})", not attic_heard())
tidy()
press("a")
until(lambda: m.walkie_now()[:2] == ("talk", "Talk now"), 5)
until(lambda: (den_look()["pop"] or {}).get("text") == "is talking to you", 3)
d, talk = den_look()["pop"], m.walkie.talk
on_loop(lambda: m.tap_do(("walkieto", ATTIC_URL)))
check(f"live: the den's hears it, and it's the only one that's asked ({d['text']}, "
      f"{[o['name'] for o in talk.others.values()]})", d["text"] == "is talking to you" and list(talk.others)
      == [DEN_URL])
check("...and who hears it isn't changed in the middle of it", m.walkie.to == D_)
time.sleep(1.0)
let_go("a")
until(lambda: under() == "Heard by Den" and not m.walkie.kept, 10)
until(lambda: not den_look()["lines"][-1]["text"], 3)
d = den_look()
check(f"...to its end ({d['lines'][-1]}, {d['pop'] and d['pop']['text']})", d["lines"][-1]["secs"] >= 1
      and (d["lines"][-1]["text"], d["lines"][-1]["to"]) == ("", "you") and d["pop"]["text"] == "was talking to you")
check(f"...the attic's: nothing of it ({attic_heard()})", not attic_heard())
tidy()
press("x")
time.sleep(1.2)
let_go("x")
until(lambda: (den_look()["pop"] or {}).get("text") == "left you a voice message", 5)
d = den_look()["pop"]
until(lambda: under() == "Heard by Den" and not m.walkie.kept, 10)
check(f"a voice message: the den's has it ({d and d['text']}), the attic's hasn't ({attic_heard()})",
      d and d["text"] == "left you a voice message" and under() == "Heard by Den" and not attic_heard())

# up and down what's been said, with others to pick between: not the volume, and not who hears it
tap("left")
until(lambda: m.walkie_replay() is not None, 3)
marks = [m.walkie.mark]
for name in ("up", "up", "down"):
    tap(name)
    marks.append(m.walkie.mark)
at = [next(k for k, ln in enumerate(m.walkie.lines) if ln is x) - len(m.walkie.lines) for x in marks]
foot = m.walkie_foot()
check(f"in the messages, ▲▼ go up and down them ({at}; the volume {volume}, then {m.volume}; {foot})",
      at == [-1, -2, -3, -2] and m.volume == volume and m.walkie.to == D_
      and [h[0] for h in foot][:3] == ["A", "X", "▲▼"] and foot[1][1] in ("Send again", "Resend") and foot[-1][0]
      == "B")
check(f"...who hears it is still said ({m.walkie_now()[:2]})", m.walkie_now()[:2] == ("again", "Press A to play it"))
tap("b")
tap("up")
check(f"...B, and they pick who hears it again ({m.walkie.to and m.walkie.to[1]})", m.walkie.to == A_)
tap("down")
until(lambda: not m.walkie_going(), 3)


def tap_name(url):
    """Everyone ("") or one of them, tapped on the page."""
    until(lambda: any(what == ("walkieto", url) for _, what in m.taps_now()), 3)
    on_loop(lambda: m.web_tap(*next(((x0 + x1) // 2, (y0 + y1) // 2) for (x0, y0, x1, y1), what in m.taps_now()
                                    if what == ("walkieto", url))))


tap_name("")
one = m.walkie.to
tap_name(ATTIC_URL)
until(lambda: m.walkie_now()[1] == "Hold A to talk to Attic", 3)
until(lambda: np.any(np.all(np.asarray(FB.last.convert("RGB"))[100:200, 60:210] == PINK, axis=-1)), 3)
check(f"tapped: everyone, then the attic's, its button in its colour ({one}, {m.walkie.to and m.walkie.to[1]})",
      one is None and m.walkie.to == A_
      and np.any(np.all(np.asarray(FB.last.convert("RGB"))[100:200, 60:210] == PINK, axis=-1)))

# something said before, sent again: X on it in the messages, who to, A
tidy()
before = list(m.walkie.lines)
said = next(ln for ln in reversed(before) if ln["message"] and not ln["name"])


def on_line(line):
    """In the messages, that one picked out."""
    on_loop(lambda: (m.walkie_out(), setattr(m.walkie, "mark", line)))


on_line(said)
hints = m.list_hints()
n = len(m.walkie.lines)
tap("x")
asks = (m.walkie_now()[:2], m.list_hints(), m.walkie.send and m.walkie.send["to"])
how = {name: words for _, name, words, _ in m.walkie_states()}
picks = []
for name in ("down", "down", "up"):
    tap(name)
    picks.append((m.walkie.send["to"], m.walkie_now()[1]))
tap("b")
check(f"the messages, X on one ({hints[1]}): sent again, who to asked first, on the left ({asks}; who's heard it "
      f"already: {how}); ▲▼ pick ({picks}); B: not sent, and back on it, and who hears you's as it was",
      hints[:2] == [("A", "Play"), ("X", "Send again")] and asks == (("send", "Send it to Attic"), [
          ("▲▼", "Who hears it"), ("A", "Send it"), ("B", "Cancel")], A_) and how == {"Attic": "", "Den": "heard it"}
      and picks == [(D_, "Send it to Den"), (None, "Send it to everyone"), (D_, "Send it to Den")]
      and m.walkie.send is None and m.walkie.mark is said and m.walkie.to == A_ and len(m.walkie.lines) == n
      and not m.walkie.kept)
toasts.clear()
tap("x")
tap("a")
until(lambda: (den_look(attic)["pop"] or {}).get("text") == "left you a voice message", 5)
d = den_look(attic)["pop"]
until(lambda: under() == "Heard by Attic" and not m.walkie.kept, 10)
got = found_in(raw_of("attic"), pcm_of(said["sound"]))
new = m.walkie.lines[-1]
check(f"...A: the attic's hears it, the very same ({got[1]:.3f}), as a voice message for it alone ({d and d['text']}), "
      f"and the den's nothing; it's in the messages ({under()}, {toasts}), the one that was picked out still is",
      got[1] > 0.995 and d["text"] == "left you a voice message" and not log_of("den") and new is not said
      and (new["to"], new["message"], new["name"], new["sound"] == said["sound"]) == (A_, True, "", True)
      and under() == "Heard by Attic" and toasts == ["Sent to Attic"] and m.walkie.mark is said and m.walkie.to == A_)
tidy()
tap("x")
tap("up")
tap("x")
until(lambda: under() == "Heard by Attic and Den" and not m.walkie.kept, 12)
check(f"...to everyone (X sends it, too): both hear it ({under()})", under() == "Heard by Attic and Den"
      and m.walkie.lines[-1]["to"] is None and found_in(raw_of("den"), pcm_of(said["sound"]))[1] > 0.995
      and found_in(raw_of("attic"), pcm_of(said["sound"]))[1] > 0.995 and m.walkie.to == A_)
tidy()
on_line(next(ln for ln in before if ln["text"] == "Just between us."))
tap("x")
tap("a")
until(lambda: (den_look(attic)["pop"] or {}).get("text") == "Just between us.", 8)
until(lambda: under() == "Heard by Attic" and not m.walkie.kept, 12)
check(f"...one that was typed: read there, and its words on the screen ({m.walkie.lines[-1]['text']!r}, {under()})",
      (den_look(attic)["pop"] or {}).get("text") == "Just between us." and m.walkie.lines[-1]["to"] == A_
      and found_in(raw_of("attic"), read_aloud("Just between us."))[1] > 0.99 and not log_of("den"))
tidy()
theirs = on_loop(lambda: m.walkie_line("Den", DEN_URL, "", sound=said["sound"][:2 * R]))
on_line(theirs)
tap("x")
tap("a")
until(lambda: under() == "Heard by Attic" and not m.walkie.kept, 10)
check(f"...one from another of yours: passed on ({under()})", under() == "Heard by Attic" and not log_of("den")
      and found_in(raw_of("attic"), pcm_of(theirs["sound"]))[1] > 0.99)
tidy()
toasts.clear()
on_line(said)
n = len(m.walkie.lines)
press("x")
held = until(lambda: m.walkie_now()[:2] == ("talk", "Say your message"), 4) and m.walkie.talk.to == A_
press("b")
let_go("x")
until(lambda: m.walkie.talk is None, 5)
check(f"...X held there: a voice message, as ever ({held}, {toasts})", held and toasts == ["Not sent"]
      and len(m.walkie.lines) == n and m.walkie.send is None)
on_line(said)
real_mic, m.walkie_mic = m.walkie_mic, lambda: None
toasts.clear()
press("x")
no_mic = m.walkie.send is not None
let_go("x")
tap("b")
bare = on_loop(lambda: m.walkie_line("Den", DEN_URL, ""))
on_line(bare)
none_there = ("X", "Send again") in m.list_hints()
tap("x")
nothing = list(toasts)
on_line(said)
tap("x")
m.pie.heard.pop(ATTIC_URL)
until(lambda: m.walkie.on == [D_], 4)
gone = (m.walkie.send["to"], m.walkie_rows())
toasts.clear()
n = len(m.walkie.lines)
tap("a")
check(f"...with no microphone, just the same ({no_mic}); one with nothing in it: said ({nothing}, {none_there}); the "
      f"one "
      f"that's picked not on any more: nobody gets it ({gone}, {toasts})", no_mic and not none_there
      and nothing == ["There's nothing to send in that one"] and gone == (A_, [None, A_, D_])
      and toasts == ["Attic isn't on now"] and len(m.walkie.lines) == n and not log_of("den") and not m.walkie.kept)
to, m.walkie.to = m.walkie.to, None
tidy()
on_line(said)
toasts.clear()
tap("x")
until(lambda: under() == "Heard by Den" and not m.walkie.kept, 10)
check(f"...one other on, nobody to pick between: it goes at once ({under()}, {toasts})", under() == "Heard by Den"
      and toasts == ["Sent to Den"] and m.walkie.send is None
      and found_in(raw_of("den"), pcm_of(said["sound"]))[1] > 0.995)
m.walkie.to, m.walkie_mic = to, real_mic
attic_on()
until(lambda: len(m.walkie.on) == 2 and m.walkie.mic_here, 6)
on_line(said)
on_loop(lambda: m.tap_do(("keys", "x")) and None)
tap("x")
tap_name("")
to_all = (m.walkie.send["to"], m.walkie.to)
on_loop(lambda: m.tap_do(("walkie", said["n"])))
check(f"...tapped: a name picks who it goes to, no more than that ({to_all}); a message, that's played instead",
      to_all == (None, A_) and m.walkie.send is None and until(lambda: m.walkie_replay() is said, 3))
on_loop(m.walkie_out)
on_loop(lambda: (m.walkie.lines.clear(), m.walkie.lines.extend(before)))
until(lambda: not m.walkie_going() and not m.walkie.kept, 6)



class Noted:
    """What draws, and the words it's drawn, kept."""
    def __init__(self, d):
        self.d, self.words = d, []

    def __getattr__(self, name):
        return getattr(self.d, name)

    def text(self, xy, words, *a, **kw):
        self.words.append(words)
        return self.d.text(xy, words, *a, **kw)


def drawn(how):
    """The words of a part of the page, drawn on its own (how: what draws it, given what to draw with)."""
    from pitato.fine import Image, ImageDraw
    d = Noted(ImageDraw.Draw(Image.new("RGB", (640, 480))))
    on_loop(lambda: how(d))
    return d.words


lines, m.walkie.lines = m.walkie.lines, type(m.walkie.lines)(maxlen=3)
line = m.walkie_line("", "", "Hi", to=D_)
words = drawn(lambda d: m.walkie_lines(d, 366, 343, (0, 0)))
check(f"what's said to one of them: who to, and when, beside it ({words})", words
      == ["You to Den", m.clock_text(time.localtime(line["t"])), "Hi"])
m.walkie.lines = type(lines)(maxlen=lines.maxlen)
for k in range(1, 13):
    m.walkie_line("Attic", ATTIC_URL, f"Number {k}", sound=b"\1\0" * 4000)
drawing = m.walkie_lines


def shows():
    """What's on the page of it: the words, from the top; and what walkie_lines says of it."""
    out = []
    words = [w for w in drawn(lambda d: out.append(drawing(d, 366, 343, (0, 0)))) if w.startswith("Number")]
    return words[::-1], out[0]


def numbers(a, b):
    return [f"Number {k}" for k in range(a, b + 1)]


at_rest = shows()
check(f"more messages than there's room for: the newest ({at_rest})", at_rest[0][-5:] == numbers(8, 12)
      and at_rest[1][0] + at_rest[1][1] == 12)
tap("left")
until(lambda: m.walkie_replay() is not None, 3)
seen = []
for name in ["up"] * 13 + ["down"] * 13:
    tap(name)
    seen.append((m.walkie.mark["text"], shows()))
check(f"...up through them all, and down again: the one that's picked out is always there, whole "
      f"({[(x[0][7:], x[1][0][0][7:], x[1][0][-1][7:]) for x in seen]})",
      [x[0] for x in seen] == numbers(1, 11)[::-1] + ["Number 1"] * 2 + numbers(2, 12) + ["Number 12"] * 2
      and all(name in words and first < int(name[7:]) <= first + high for name, (words, (first, high)) in seen))
check(f"...and going down, the page stays put till it has to move ({seen[12][1][1]}, {seen[14][1][1]})",
      seen[12][1][1][0] == 0 and seen[14][1][1] == seen[12][1][1])
for _ in range(3):
    tap("up")
mark = m.walkie.mark
on_loop(lambda: m.walkie_line("Den", DEN_URL, "Number 13"))
words = shows()[0]
check(f"...something said meanwhile: it's still the one that's picked out ({mark['text']}), and both show ({words})",
      m.walkie.mark is mark and mark["text"] in words and words[-1] == "Number 13")
for _ in range(4):
    tap("up")
on_loop(lambda: m.walkie_line("Den", DEN_URL, "Number 14"))
words = shows()[0]
check(f"...further up than that: the one that's picked out does ({m.walkie.mark['text']}: {words})",
      m.walkie.mark["text"] == words[0] == "Number 5")
for k in range(12):
    on_loop(lambda: m.walkie_line("Den", DEN_URL, "And more"))
check("...till it's gone, with the oldest: the oldest there is, then", m.walkie.mark is m.walkie.lines[0])
toasts.clear()
tap("a")
check(f"...one there's no sound of: said ({toasts}, {m.walkie_now()[1]})",
      toasts == ["There's nothing to play in that one"] and m.walkie_now()[1] == "Nothing to play in it"
      and m.list_hints()[:2] == [("X", "Send again"), ("▲▼", "Messages")])   # (its words can be)
on_loop(lambda: setattr(m, "view", "home"))
on_loop(open_page)
check("the page left, and opened again: it's back to who hears it", until(lambda: m.walkie.mark is None, 3))
m.walkie.lines = lines


def many(d):
    """Nine of them, the last one picked, where there's room for six."""
    w = m.walkie
    on, to = w.on, w.to
    w.on = [(f"http://10.0.0.{k}:5432", f"Number {k}") for k in range(1, 10)]
    w.to = w.on[-1]
    m.walkie_names(d, 16, 256, 246, 417)
    w.on, w.to = on, to


words = drawn(many)
check(f"more of them than there's room for: from as far down as the one that's picked ({words})",
      words == [f"Number {k}" for k in range(4, 10)])

# it isn't on: nobody hears anything
tidy()
m.pie.heard.pop(ATTIC_URL)
until(lambda: m.walkie.on == [D_], 4)
check(f"the one that's picked isn't on: that's said, and it's still picked ({m.walkie_now()[:2]}, {m.list_hints()[0]})",
      m.walkie_now()[:2] == ("off", "Attic isn't on") and m.list_hints()[0] == ("▲▼", "Who hears it")
      and m.walkie_rows() == [None, A_, D_])
n = len(m.walkie.lines)
toasts.clear()
for name in ("a", "x", "y"):
    tap(name)
check(f"...talk, leave a message or type: nothing's sent ({toasts})", toasts == ["Attic isn't on now"] * 3
      and m.view == "list" and m.walkie.talk is None and len(m.walkie.lines) == n)
attic_on()
until(lambda: len(m.walkie.on) == 2, 4)
press("x")
until(lambda: m.walkie.mic, 3)
time.sleep(1.0)
m.pie.heard.pop(ATTIC_URL)
let_go("x")
until(lambda: m.walkie.talk is None, 5)
time.sleep(0.6)
check(f"...gone while a message for it was being said: that's said ({under()!r}), and the den's doesn't get it instead "
      f"({log_of('den')})", under() == "Attic wasn't on" and not log_of("den") and not den_look()["hearing"])
attic_on("http://127.0.0.4:9")
check("...there again at another address: it's still the one that's picked",
      until(lambda: m.walkie.to == ("http://127.0.0.4:9", "Attic"), 4)
      and m.walkie_now()[1] == "Hold A to talk to Attic")
m.pie.heard.pop("http://127.0.0.4:9")
K_, two = ("http://10.0.0.2:5432", "Kitchen"), [("http://10.0.0.3:5432", "pi (.3)"), ("http://10.0.0.4:5432",
        "pi (.4)")]
got = [found_on(K_, [K_, two[0]]), found_on(K_, [(K_[0], "Pantry"), two[0]]), found_on(K_, [("http://10.0.0.9:5432",
                                                                                          "Kitchen"), two[0]]),
       found_on(two[0], two), found_on(two[0], two[1:]), found_on(two[0], [("http://10.0.0.4:5432", "pi")]),
       found_on(("http://10.0.0.3:5432", "pi"), two), found_on(("http://10.0.0.7:5432", "pi"), two), found_on(K_, [])]
check(f"...never another one that has its address now, or one of two that have its name ({got})",
      got == [[K_], [], [("http://10.0.0.9:5432", "Kitchen")], two[:1], [], [], two[:1], [], []])

# everyone again
attic_on()
until(lambda: m.walkie.to == A_, 4)
tap("up")
tidy()
on_loop(lambda: m.walkie_say("Both of you, now."))
until(lambda: under() == "Heard by Attic and Den", 15)
was = [den_look()["lines"][-1], den_look(attic)["lines"][-1]]
check(f"everyone again: both hear it ({under()}), and it's not to one of them alone ({[x['to'] for x in was]})",
      m.walkie.to is None and under() == "Heard by Attic and Den" and den_look()["pop"]["to"] == ""
      and [(x["text"], x["to"]) for x in was] == [("Both of you, now.", "")] * 2)

# in earshot: what's learnt of it is for who heard it
near = m.walkie.near
m.walkie.near = {None: {"late": {DEN_URL: 3}}, "http://10.0.0.7:5432": None}
got = [m.walkie_near(to) for to in (None, D_, A_, ("http://10.0.0.7:5432", "Porch"))]
m.walkie.near = {DEN_URL: {"late": {DEN_URL: 5}}}
got.append(m.walkie_near(None))
check(f"what a talk learnt of one in earshot: for another talk that it hears ({got})",
      got == [{"late": {DEN_URL: 3}}, {"late": {DEN_URL: 3}}, None, None, {"late": {DEN_URL: 5}}])
m.walkie.near = near

# on the web page: who's on, to pick from, and typed there for one of them
client, head = webui.app.test_client(), {"X-Pitato-Page": "1"}
got = client.get("/api/pi/walkie", base_url="http://127.0.0.1:5432", headers=head).get_json()
check(f"the web page's: who can be picked ({[(p['id'], p['name']) for p in got['on']]}), and who it was for "
      f"({[(x['mine'], x['to']) for x in got['lines'][-6:]]})", [(p["id"], p["name"]) for p in got["on"]] == [A_, D_]
      and [x["to"] for x in got["lines"] if x["mine"]][-5:] == ["Den", "Den", "Den", "Attic", ""])


def typed_there(**body):
    return client.post("/api/pi/walkiesay", json=body, base_url="http://127.0.0.1:5432", headers=head).get_json()


until(lambda: not m.walkie_going() and not den_look()["going"] and not den_look(attic)["going"], 8)
tidy()
sent = typed_there(text="From my phone, to you.", to=ATTIC_URL, name="Attic")
check(f"...typed there for the attic's: it hears it, and the den's doesn't ({sent})", sent == {"ok": True}
      and until(lambda: found_in(raw_of("attic"), read_aloud("From my phone, to you."))[1] > 0.99, 8)
      and until(lambda: under() == "Heard by Attic", 8) and not log_of("den")
      and den_look(attic)["lines"][-1]["to"] == "you" and m.walkie.to is None)
tidy()
again = m.walkie.lines[-1]
kept = list(m.walkie.lines)
sent = [typed_there(again=again["n"], to=DEN_URL, name="Den"), typed_there(again=99999), typed_there(again="x")]
check(f"...and what's been said, sent again from there, to the den's ({sent})", sent == [{"ok": True}] + [
    {"error": "That one's gone"}] * 2 and until(lambda: under() == "Heard by Den", 10)
      and found_in(raw_of("den"), read_aloud("From my phone, to you."))[1] > 0.99 and not log_of("attic"))
until(lambda: not m.walkie.kept, 8)
on_loop(lambda: (m.walkie.lines.clear(), m.walkie.lines.extend(kept)))
tidy()
m.pie.heard.pop(ATTIC_URL)
n = len(m.walkie.lines)
got = [typed_there(text="Hello?", to=ATTIC_URL, name="Attic"), typed_there(text="Hello?", to=DEN_URL),
       typed_there(text="Hello?", to=5, name="Den"), typed_there(text="Hello?", to=DEN_URL, name="Porch")]
time.sleep(0.4)
check(f"...for one that isn't on, or no telling which: nothing's sent ({got})", got == [
    {"error": "Attic isn't on now"}, {"error": "Who's that?"}, {"error": "Who's that?"},
        {"error": "Porch isn't on now"}]
      and len(m.walkie.lines) == n and not log_of("den"))
until(lambda: not m.walkie.kept, 8)
den_say("quit", attic)
attic.stdin.close()
attic.wait(10)
until(lambda: m.walkie.on == [D_], 4)
check(f"one other on again, and not picked: nobody to pick between ({m.walkie_rows()})", m.walkie_rows() == [D_]
      and ("▲▼", "Messages") in m.list_hints())

# ---- the ones that can't ---------------------------------------------------------------------------------------------
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer  # noqa: E402


class Before(BaseHTTPRequestHandler):
    """A Pietato from before this: it doesn't know what's asked."""
    def log_message(self, *a):
        pass

    def do_POST(self):
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()


old = ThreadingHTTPServer(("127.0.0.1", 0), Before)
threading.Thread(target=old.serve_forever, daemon=True).start()
OLD_URL = f"http://127.0.0.1:{old.server_port}"
m.pie.heard[OLD_URL] = {"host": "Attic", "seen": time.time() + 3600, "peer": True}
den_say("set volume 0")
tidy()
on_loop(lambda: m.walkie_say("Can you hear me?"))


def hows():
    """How the others got on with the last thing said here: [(name, state, why)]."""
    talk = m.walkie.lines[-1]["talk"]
    return sorted((o["name"], o["state"], o["why"]) for o in talk.others.values()) if talk is not None else []


until(lambda: [h[1] for h in hows()] == ["no", "no"], 8)
check(f"one from before this, and one with its volume at 0: said why ({hows()})",
      hows() == [("Attic", "no", "It needs updating"), ("Den", "no", "Its volume is at 0")])
check(f"...under it, on the page ({under()!r})", under() == "Not heard by Attic and Den: it needs updating")
check("...the words are on the den's screen all the same", until(
    lambda: (den_look()["pop"] or {}).get("text") == "Can you hear me?", 5))
den_say("set volume 60")
m.pie.heard.pop(OLD_URL)
old.shutdown()
m.pie.heard["http://127.0.0.1:9"] = {"host": "Attic", "seen": time.time() + 3600, "peer": True}
until(lambda: not den_look()["going"], 6)
on_loop(lambda: m.walkie_say("Or now?"))
until(lambda: [h[1] for h in hows()] == ["no", "heard"], 10)
check(f"one that isn't there: said, and the other hears it all the same ({hows()})",
      hows() == [("Attic", "no", "Not answering"), ("Den", "heard", "")])
m.pie.heard.pop("http://127.0.0.1:9")

# who may, and what's asked
good = {"kind": "start", "key": "k" * 24, "port": 5447, "rate": 16000, "text": "", "read": False}
far = client.post("/api/walkie", json=good, base_url="http://192.168.1.30:5432",
                  environ_base={"REMOTE_ADDR": "8.8.8.8"})
check(f"from your network only ({far.status_code})", far.status_code == 403)
not_mine = client.post("/api/walkie", json=good, base_url="http://192.168.1.30:5432",
                       environ_base={"REMOTE_ADDR": "192.168.1.77"}).get_json()
check(f"...and from one of your Pietatos only ({not_mine})", not_mine == {"ok": False,
                                                                       "error": "Not one of your Pietatos"})
from_page = client.post("/api/pi/walkie", json=dict(good, **{"from": "127.0.0.3"}),
                        base_url="http://192.168.1.30:5432", environ_base={"REMOTE_ADDR": "192.168.1.77"}).status_code
check(f"...nor from the web page, saying it's one ({from_page})", from_page == 404)
odd = [dict(good, key="short"), dict(good, port=0), dict(good, port=True), dict(good, rate=4000), dict(good, rate="x"),
       dict(good, text=None), dict(good, text="x" * 500), dict(good, kind="stop"), [good], None]
got = [client.post("/api/walkie", json=o, base_url="http://192.168.1.30:5432",
                   environ_base={"REMOTE_ADDR": "127.0.0.3"}).get_json() for o in odd]
check(f"...what isn't one: turned down ({got[-1]})", all(x.get("ok") is False for x in got) and not m.walkie.coming)
stuck = client.post("/api/walkie", json=dict(good, port=9), base_url="http://192.168.1.30:5432",
                    environ_base={"REMOTE_ADDR": "127.0.0.3"}).get_json()
check(f"one that's said to be there and isn't: let go of ({stuck})", stuck.get("ok") is True
      and until(lambda: not m.walkie.coming, 15))

# ---- the web page's --------------------------------------------------------------------------------------------------
head = {"X-Pitato-Page": "1"}
got = client.get("/api/pi/walkie", base_url="http://127.0.0.1:5432", headers=head).get_json()
check(f"the web page's: who's on, in its colour ({got['on']})", [(p["name"], p["colour"]) for p in got["on"]]
      == [("Den", "#%02x%02x%02x" % tuple(green))] and got["none"] is None)
last = [(x["name"], x["text"], x["under"]) for x in got["lines"][-3:]]
check(f"...and what's been said, this one's and theirs ({last})", got["lines"][-1]["mine"]
      and got["lines"][-1]["text"] == "Or now?"
      and got["lines"][-1]["under"] == "Not heard by Attic: not answering"
      and any(x["name"] == "Den" and x["secs"] >= 1 and not x["text"] for x in got["lines"]))
bare = client.get("/api/pi/walkie", base_url="http://127.0.0.1:5432").status_code
check(f"...for the page alone ({bare})", bare == 403)
mine = next(x for x in reversed(got["lines"]) if x["name"] == "Den" and x["message"])


def sound_of(n, **kw):
    return client.get(f"/api/pi/walkiesound?id={n}", base_url="http://127.0.0.1:5432", **kw)


wav, was = sound_of(mine["n"], headers=head), next(ln for ln in m.walkie.lines if ln["n"] == mine["n"])
with wave.open(io.BytesIO(wav.data)) as f:
    same = f.getframerate() == R and f.getnchannels() == 1 and f.readframes(f.getnframes()) == was["sound"]
check(f"...a voice message, to be played there ({wav.status_code} {wav.content_type}, {len(wav.data)} bytes)",
      wav.status_code == 200 and wav.content_type == "audio/wav" and same and mine["sound"])
no = [sound_of(n).status_code for n in ("99999", "", "x", "-1", "1" * 30)]
check(f"...one that isn't there: no ({no})", no == [404] * 5)
tidy()
sent = client.post("/api/pi/walkiesay", json={"text": "  Typed on\nmy phone.  "}, base_url="http://127.0.0.1:5432",
                   headers=head).get_json()
check(f"typed there: said on the den's ({sent})", sent == {"ok": True}
      and until(lambda: found_in(raw_of("den"), read_aloud("Typed on my phone."))[1] > 0.99, 8))
until(lambda: not m.walkie.kept, 6)
m.pie.heard.clear()
sent = client.post("/api/pi/walkiesay", json={"text": "Hello?"}, base_url="http://127.0.0.1:5432", headers=head)
check(f"...none of your others on: it says so ({sent.get_json()})",
      sent.get_json() == {"error": "None of your other Pietatos is on"})
until(lambda: m.walkie.on == [], 4)
toasts.clear()
on_loop(open_page)
tap("a")
check(f"...on the page too ({toasts}, {m.list_hints()})", toasts == ["None of your other Pietatos is on"]
      and m.list_hints() == [("◀▶", "Play again"), ("L R", "Tabs"), ("B", "Back")] and m.view == "list")

on_loop(lambda: m.walkie_close())
done.set()
m.wake()
try:
    den.stdin.close()
    den.wait(10)
except (OSError, subprocess.TimeoutExpired):
    den.kill()
check(f"nothing went wrong on the main loop ({errors})", not errors)
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
sys.stdout.flush()
os._exit(0 if all(ok_all) else 1)
