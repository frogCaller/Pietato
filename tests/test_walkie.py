"""Home > Walkie-talkie (pitato/walkie.py, screens/walkie.py): what's said on one Pietato, heard on your others.

First its parts on their own. A microphone's sound made fit for a room: as loud from a quiet microphone as from a loud
one, a hum taken out, its hiss turned down between words, never crackling. One of the others in earshot found: by its
chirp, heard here, somebody talking over it or not (and not in speech, music or a hum), and, when its chirp wasn't
heard, by what was said here coming back a moment after. Then what's said, on its way, through a pretend microphone and
pretend speakers: two hear all of it, from the first word to the last, as it's said, half a second or so behind; one
that comes late hears it from the start; one with a speaker that's busy says so, and plays it all once it's free; a key
opens it once, and only a key does; one in the microphone's own room waits till it's all said, not a word of it coming
out of there meanwhile; a microphone that won't open is said.

Then two Pietatos: this one, and the den's (peer_pietato.py, a process of its own). Walkie-talkie's in Home, between
Lights and Pi-hole, on one with a microphone and one without. Typed here (A brings up the keyboard): made into speech
by the voice here (a pretend Piper), heard there after the chirp, its words on the den's screen over whatever page is
up, and here, who heard it. With a microphone here: A held, you talk, and it's over as it's let go of; pressed quickly,
it goes on till it's pressed again; the bot doesn't listen meanwhile, and does again after. Said on the den's: heard
here, the screen woken; music here goes quieter, then on as it was; where the sound card takes one thing at a time,
music's stopped for it and goes on from where it was, a video too, and a game's sound comes back after. Two at once: one
after the other. With no voice on the one that typed it: read by a voice on the one that hears it. One from before this,
or with its volume at 0, or that isn't there: said why. Not from one that isn't one of yours. And the web page's
Walkie-talkie: who's on, what's been said, and a message typed there."""
import json, os, shutil, subprocess, sys, threading, time, wave
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import numpy as np
import pietato_all as g
import pitato.walkie as W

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


# ---- one of the others in earshot ------------------------------------------------------------------------------------
def in_earshot(seed, back, chirp=True, quiet=0.0, secs=8.0, late=0.95):
    """Talking, with another's speaker in the same room: its chirp at 0.4 s, then what's said, late after it was. back:
    how loud what comes out of it is here, against the talking (dB; None: it's in another room). ("chirp" or "echo",
    when: seconds after the chirp's end, or after its first word) or (None, None)."""
    voice = speech(secs, seed, 0.05)
    voice[:int(quiet * R)] = 0
    v, e, h = W.Voiced(), W.Echo(), room(seed)
    k = 0.0 if back is None else 10 ** (back / 20) * 0.05 / 0.13
    out, lag = np.zeros(len(voice) + 4 * R, dtype=np.float32), int(late * R)
    if chirp:
        c = W.walkie_chirp(R)
        out[int(0.4 * R) - lag:][:0] = 0
    tail, n = np.zeros(len(h) - 1, dtype=np.float32), W.WALKIE_FRAME
    noise = np.random.default_rng(seed).normal(0, 3e-4, len(voice)).astype(np.float32)
    first = np.zeros(len(voice), dtype=np.float32)
    if chirp:
        first[int(0.4 * R):int(0.4 * R) + len(c)] = c
    for j, i in enumerate(range(0, len(voice) // n * n, n), 1):
        played = first[i:i + n] + (out[i - lag:i - lag + n] if i >= lag else 0)
        x = voice[i:i + n] + noise[i:i + n] + k * np.convolve(np.concatenate((tail, played)), h, "valid")
        tail = np.concatenate((tail, played))[-len(tail):]
        y = v(x.astype(np.float32))
        out[i:i + n] = y
        e.hear(x.astype(np.float32))
        if j % 5 == 0 and 0.6 < i / R < 2.1 and e.chirped():
            return "chirp", i / R - 0.76
        if e.say(y):
            return "echo", (i - lag) / R
    return None, None


got = [in_earshot(s, 0, quiet=0.9) for s in range(8)]
check(f"one in the same room, found by its chirp before a word's come out of it ({[w for w, _ in got].count('chirp')} "
      f"of 8, {max((x for _, x in got if x is not None), default=9):.2f} s after it at the latest)",
      all(w == "chirp" and x < 0.3 for w, x in got))
got = [in_earshot(s, -12, quiet=0.9)[0] for s in range(8)]
check(f"...one that's faint ({got.count('chirp')} of 8)", got.count("chirp") >= 7)
got = [in_earshot(s, -3)[0] for s in range(8)]
check(f"...talked over ({got.count('chirp')} of 8)", got.count("chirp") >= 6)
got = [in_earshot(s, 0, chirp=False) for s in range(8)]
check(f"...its chirp not heard (a TV waking up its sound): by what was said coming back, "
      f"{[None if x is None else round(x, 1) for _, x in got]} s of it", [w for w, _ in got].count("echo") >= 6)
got = [in_earshot(100 + s, None, chirp=False, secs=12)[0] for s in range(12)]
check(f"...in other rooms: not found ({12 - got.count(None)} of 12 for nothing)", got.count(None) >= 11)


def chirped(x):
    e, hits = W.Echo(), 0
    for j, i in enumerate(range(0, len(x) - 319, 320), 1):
        e.hear(x[i:i + 320].astype(np.float32))
        hits += j % 5 == 0 and e.chirped()
    return hits


r = np.random.default_rng(4)
beat = sum(np.sin(2 * np.pi * f * t) * np.exp(-((t * 2) % 1) * 6) for f in (220, 277, 330, 440, 880)) * 0.05 \
    + r.normal(0, 1, len(t)) * np.exp(-((t * 4) % 1) * 20) * 0.05
got = {"speech": sum(chirped(speech(8, 50 + s)) for s in range(6)), "music": chirped(beat), "a hum": chirped(hum),
       "hiss": chirped(hiss * 0.01), "nothing": chirped(np.zeros(4 * R))}
check(f"nothing else is taken for the chirp ({got})", sum(got.values()) == 0)

# ---- on its way: a pretend microphone, and pretend speakers-----------------------------------------------------------
# aplay: takes the sound as a sound card would, with a buffer as long as --buffer-time says; what it plays is kept in
# ROOM/WHO-N.raw (N: which of its playings), and when each bit's heard in ROOM/WHO.log. ROOM/WHO.busy: it won't open.
# ROOM/WHO.one: it plays one thing at a time (whoever has the file locked has it).
APLAY = f'''#!{sys.executable}
import fcntl, glob, os, sys, time
args = sys.argv[1:]
rate, who, room = int(args[args.index("-r") + 1]), os.environ.get("WALKIE_WHO", "here"), {ROOM!r}
buf = next((int(a.split("=")[1]) for a in args if a.startswith("--buffer-time=")), 500000) / 1e6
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
n = len(glob.glob(f"{{room}}/{{who}}-*.raw"))
out, log = open(f"{{room}}/{{who}}-{{n}}.raw", "ab", buffering=0), open(f"{{room}}/{{who}}.log", "a", buffering=1)
log.write(f"{{time.monotonic():.4f}} start {{n}} {{rate}}\\n")
chunk, held, start, played = int(rate * 0.02) * 2, b"", None, 0
while True:
    while len(held) < buf * rate * 2:
        data = os.read(0, chunk)
        if not data:
            break
        held, start = held + data, start or time.monotonic()
    if not held:
        break
    piece, held = held[:chunk], held[chunk:]
    out.write(piece)
    played += len(piece) // 2
    wait = start + played / rate - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    elif wait < -0.03:                                 # (it ran dry: a gap, heard)
        log.write(f"{{time.monotonic():.4f}} dry {{n}} {{-wait:.3f}}\\n")
        start = time.monotonic() - played / rate
log.write(f"{{time.monotonic():.4f}} end {{n}} {{played}}\\n")
'''
# arecord: what's said (ROOM/say.wav) as it's said, and hiss after it; with ROOM/near (a speaker's name), what comes
# out of that one a moment before, too. ROOM/micbusy: it won't open.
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
near = open(room + "/near").read().split() if os.path.exists(room + "/near") else None
with wave.open(room + "/say.wav") as w:
    say = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)
r, start, i, n = np.random.default_rng(1), time.monotonic(), 0, 640
while True:
    x = np.zeros(n, dtype=np.float32) + r.normal(0, 6, n)
    x[:len(say[i:i + n])] += say[i:i + n]
    if near:                                           # (the speaker's sound as it was heard: from when it started)
        for line in open(f"{{room}}/{{near[0]}}.log").read().splitlines() \\
                if os.path.exists(f"{{room}}/{{near[0]}}.log") else ():
            at, what, k, more = line.split()
            if what == "start" and float(at) > start - 0.05:
                pcm = np.fromfile(f"{{room}}/{{near[0]}}-{{k}}.raw", dtype="<i2").astype(np.float32)
                a = int((start - float(at) - float(near[1])) * 16000) + i
                b0 = max(0, -a)
                piece = pcm[max(0, a):max(0, a + n)][:n - b0]
                x[b0:b0 + len(piece)] += piece * float(near[2])
    pcm = np.clip(x, -32768, 32767).astype("<i2")
    if ch > 1:                                         # (its microphone's on the second channel)
        pcm = np.stack([np.zeros(n, dtype="<i2")] * (ch - 1) + [pcm], axis=1)
    try:
        os.write(1, pcm.tobytes())
    except OSError:
        break
    i += n
    wait = start + i / 16000 - time.monotonic()
    if wait > 0:
        time.sleep(wait)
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


CHIRP = W.walkie_chirp(R)
say_wav(np.concatenate((np.zeros(int(0.3 * R)), speech(5, 7, 0.06))))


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
time.sleep(1.5)
hs["late"].begin("spk-late", 100)                      # (it was in the middle of something)
time.sleep(max(0.0, t0 + 3.5 - time.monotonic()))
mic.stop()
check("...and it's over as the button's let go of, with the end of the last word",
      until(lambda: talk.over, 3) and 3.3 < talk.secs() < 4.2 and talk.why == "")
until(lambda: talk.done(time.monotonic()), 12)
check(f"...they've all heard it, to its end ({[o['state'] for o in talk.others.values()]})",
      [o["state"] for o in talk.others.values()] == ["heard"] * 3)
whole = pcm_of(talk)
got = {n: found_in(raw_of(n), whole) for n in hs}
behind = {n: log_of(n)[0][0] + got[n][0] / R - t0 for n in hs}
check(f"every word of it, the first to the last, on each ({ {n: round(v[1], 3) for n, v in got.items()} })",
      all(v[1] > 0.995 for v in got.values()))
check(f"...the chirp first ({ {n: round(found_in(raw_of(n)[:R // 2], CHIRP)[1], 3) for n in hs} })",
      all(found_in(raw_of(n)[:R // 2], CHIRP)[1] > 0.95 for n in hs))
check(f"...{ {n: round(v, 2) for n, v in behind.items()} } s behind, the late one from the start all the same",
      all(behind[n] < 1.6 for n in ("den", "attic")) and behind["late"] > 1.5)
check(f"...with no gap in it ({[x for n in hs for x in log_of(n) if x[1] == 'dry']})",
      not [x for n in hs for x in log_of(n) if x[1] == "dry"])
loud = db(raw_of("late")[got["late"][0]:][:len(whole)]) - db(raw_of("den")[got["den"][0]:][:len(whole)])
check(f"...as loud as each one's volume is (100 to 80: {loud:.1f} dB)", 1.4 < loud < 2.5)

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
got = found_in(raw_of("den"), pcm_of(talk))
check(f"...then plays all of it ({got[1]:.3f} the same)", got[1] > 0.995 and talk.others["den"]["state"] == "heard")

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

# in the same room
tidy()
with open(ROOM + "/near", "w") as f:
    f.write("den 0.03 0.4")
talk = W.Talk()
hs = listen_to(talk, ("den",), port)
mic = W.Mic(talk, "hw:0")
time.sleep(0.05)
hs["den"].begin("spk-den", 100)
near = until(lambda: mic.near, 3)
time.sleep(2.0)
upto = len(raw_of("den"))
mic.stop()
until(lambda: talk.over, 3)
quiet = db(raw_of("den")[int(0.75 * R):upto]) if upto > R else 0
check(f"one in the same room as the microphone: told to wait ({mic.near!r}), nothing said there meanwhile "
      f"({quiet:.0f} dB)", near and mic.near == "its chirp" and talk.wait and quiet < -60)
until(lambda: talk.done(time.monotonic()), 12)
got = found_in(raw_of("den"), pcm_of(talk))
check(f"...then all of it ({got[1]:.3f} the same)", got[1] > 0.995 and got[0] >= upto - R // 2)
os.remove(ROOM + "/near")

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


def den_start(env=None):
    p = subprocess.Popen([sys.executable, TESTS + "/peer_pietato.py", DEN, LOG, "Den", "http://127.0.0.1:9", "Here"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                         stderr=open(S + "/den.err", "a"),
                         env=dict(os.environ, **{"PITATO_ADDR": "127.0.0.3", "PITATO_PIPER": DEN + "/lib",
                                                 "PITATO_ASOUND": NONE, "PITATO_OWN_MUSIC": "1", "WALKIE_WHO": "den",
                                                 **(env or {})}))
    ready = p.stdout.readline().split()
    return p, ready[1] if ready[:1] == ["READY"] else ""


den, DEN_URL = den_start()
check(f"the den's Pietato is up ({DEN_URL})", DEN_URL.startswith("http://127.0.0.3:"))


def den_say(cmd):
    den.stdin.write(cmd + "\n")
    den.stdin.flush()
    return den.stdout.readline()


def den_look():
    return json.loads(den_say("walkie look"))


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
k = kids.index("Walkie-talkie") if "Walkie-talkie" in kids else -1
check(f"Home has Walkie-talkie, between Lights and Pi-hole ({kids})", kids[k - 1:k + 2]
      == ["Lights", "Walkie-talkie", "Pi-hole"])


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
c = found_in(heard[:22050], W.walkie_chirp(22050))
check(f"...after the chirp ({c[1]:.3f})", c[1] > 0.95 and c[0] < got[0][0])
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
check("no voice on either: the chirp, and the words on its screen",
      until(lambda: (den_look()["pop"] or {}).get("text") == "Nobody can read this.", 6)
      and until(lambda: [x for x in log_of("den") if x[1] == "end"], 5)
      and found_in(raw_of("den"), CHIRP)[1] > 0.95 and len(raw_of("den")) < R)
for ext, text in ((".onnx", "x"), (".onnx.json", '{"audio": {"sample_rate": 22050}}')):
    with open(f"{HERE}/lib/voices/en_US-ryan-medium{ext}", "w") as f:
        f.write(text)

# ---- talked ----------------------------------------------------------------------------------------------------------
listened = []
m.listen_now = lambda quiet=False: listened.append(m.walkie_deaf())
g.ASOUND = MICS
until(lambda: m.walkie_now()[0] == "mic", 5)
check(f"a microphone plugged in: hold A and talk ({m.walkie_now()[:2]})", m.walkie_now()[:2]
      == ("mic", "Hold A and talk") and m.list_hints()[:2] == [("A", "Hold to talk"), ("Y", "Type")])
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
got = found_in(raw_of("den"), pcm_of(sound))
check(f"...all of it ({got[1]:.3f} the same), and let go of here then ({len(line['talk'].sound)} bytes kept)",
      got[1] > 0.995 and until(lambda: not line["talk"].sound, 3))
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
time.sleep(1.0)
was = m.walkie.lines[-1]
den_say("walkie done")
until(lambda: m.walkie.lines[-1] is not was and not m.walkie_going(), 8)
line = m.walkie.lines[-1]
check(f"...it's on the list here, once they're done, how long it was ({line['name']}, {line['secs']:.1f} s)",
      line is not was and line["name"] == "Den" and line["secs"] > 0.8 and max(line["bars"]) == 1.0)
den_say("walkie close")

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
      and m.list_hints() == [("L R", "Tabs"), ("B", "Back")] and m.view == "list")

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
