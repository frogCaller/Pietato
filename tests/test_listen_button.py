"""The bot listening by a Whisplay HAT's button alone (no wake phrase), its speech model loaded only while that's
used: on a Pi Zero, Vosk's model isn't kept in memory for nothing. hear.py --button with a pretend Vosk (its model slow
to load) and a pretend arecord (as quick as a real one, and dropping sound its pipe can't take, as a real one does):
recording from the moment it starts, all of what's said while its model loads kept (arecord's pipe made big enough),
what was said up to the time the button was let go made out ("end"), recording stopped till "start", "idle"; without
--button, as ever. Then Ears by a button alone (start's button), with a pretend hear.py: nothing loaded till the
button's pressed; pressed, hear.py started and listening at once; held, all of what's said (pauses and all) sent as
it's let go, made out to that time even while the model was still loading; pressed again: hear.py told to start again,
not loaded again; let go of a while after (LINGER), or at once while the bot speaks; pressed a moment: till you stop,
or nothing; held on and on: let go by itself; the wake phrase said anyway, left out; pressed again as it listens: the
same listen; hear.py's trouble said, and tried again at the next press; stuck (its model never loading): given up on,
and started afresh at the next press; stopped."""
import json, os, shutil, subprocess, sys, threading, time
from paths import SP, ROOT  # noqa: E402  (this test's folder of work; the Pietato folder)
S = SP + "/t_listen_button"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S + "/bin")
sys.path.insert(0, ROOT)
import pitato.listen as L
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=10):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return bool(cond())


# ---- hear.py --button, with a pretend Vosk and a pretend arecord ----
ARECORD = S + "/bin/arecord"
open(ARECORD, "w").write(r'''#!/usr/bin/env python3
"""A pretend arecord: 16-bit sound at 16 kHz (32000 bytes a second), an eighth of a second at a time, as quick as a
real one; what its pipe can't take dropped, as a real one's overrun is."""
import errno, fcntl, os, sys, time
log = os.environ["FAKE_ARECORD_LOG"]
fd = sys.stdout.fileno()
fcntl.fcntl(fd, fcntl.F_SETFL, fcntl.fcntl(fd, fcntl.F_GETFL) | os.O_NONBLOCK)
start, sent, dropped = time.monotonic(), 0, 0
with open(log, "a") as f:
    f.write(f"start {os.getpid()} {start:.3f}\n")
chunk = bytes(4000)
while True:
    due = start + (sent + dropped + 4000) / 32000
    time.sleep(max(0.0, due - time.monotonic()))
    try:
        os.write(fd, chunk)
        sent += 4000
    except BlockingIOError:
        dropped += 4000
        with open(log, "a") as f:
            f.write(f"dropped {os.getpid()} {dropped}\n")
    except BrokenPipeError:
        break
''')
os.chmod(ARECORD, 0o755)
RUN = S + "/hear_fake_vosk.py"
open(RUN, "w").write(r'''import json, os, sys, time
sys.path.insert(0, sys.argv.pop(1))
import hear
LOAD = float(os.environ.get("FAKE_VOSK_LOAD", "0"))


class Fn:
    """One of the library's functions: argtypes and restype as ctypes has them, and called."""
    def __init__(self, f):
        self.f, self.argtypes, self.restype = f, None, None
    def __call__(self, *a):
        return self.f(*a)


class Lib:
    """A pretend Vosk: its model slow to load; what it's given, counted (bytes since its recognizer was reset), and
    "heard" that many, at the end."""
    def __init__(self):
        self.n = {}
        for name in ("vosk_set_log_level", "vosk_model_free", "vosk_recognizer_free", "vosk_recognizer_set_words",
                     "vosk_recognizer_set_partial_words"):
            setattr(self, name, Fn(lambda *a: None))
        self.vosk_model_new = Fn(self.model_new)
        self.vosk_model_find_word = Fn(lambda m, w: 1)
        self.vosk_recognizer_new = Fn(lambda m, r: self.rec_new())
        self.vosk_recognizer_new_grm = Fn(lambda m, r, g: self.rec_new())
        self.vosk_recognizer_reset = Fn(lambda r: self.n.__setitem__(r, 0))
        self.vosk_recognizer_accept_waveform = Fn(self.accept)
        self.vosk_recognizer_result = Fn(lambda r: b'{"text": ""}')
        self.vosk_recognizer_partial_result = Fn(lambda r: b'{"partial": ""}')
        self.vosk_recognizer_final_result = Fn(lambda r: json.dumps({"text": f"heard {self.n[r]}"}).encode())
    def model_new(self, path):
        time.sleep(LOAD)
        return 1
    def rec_new(self):
        r = len(self.n) + 2
        self.n[r] = 0
        return r
    def accept(self, r, data, n):
        self.n[r] += n
        return 0


hear.vosk = lambda path: Lib()
sys.exit(hear.main(sys.argv))
''')
env = dict(os.environ, PATH=S + "/bin:" + os.environ["PATH"], FAKE_ARECORD_LOG=S + "/arecord.log")


def started(args, load):
    """hear.py (its Vosk a pretend one, its model taking load seconds to load): (it, its lines, when each came, when it
    started)."""
    if os.path.exists(S + "/arecord.log"):
        os.remove(S + "/arecord.log")
    lines, came = [], []
    t0 = time.monotonic()
    proc = subprocess.Popen([sys.executable, "-I", RUN, os.path.dirname(L.HEAR), "fake.so", "model",
                             "plughw:CARD=Fake", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            env=dict(env, FAKE_VOSK_LOAD=str(load)))

    def read():
        for raw in proc.stdout:
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            came.append(time.monotonic())
            lines.append(msg)
    threading.Thread(target=read, daemon=True).start()
    return proc, lines, came, t0


def tell(proc, what):
    proc.stdin.write(what.encode() + b"\n")
    proc.stdin.flush()


def recorders():
    """The pretend arecords started: their process numbers, and when; and what each dropped."""
    starts, drops = [], {}
    if os.path.exists(S + "/arecord.log"):
        for ln in open(S + "/arecord.log"):
            w = ln.split()
            if w[0] == "start":
                starts.append((int(w[1]), float(w[2])))
            elif w[0] == "dropped":
                drops[int(w[1])] = int(w[2])
    return starts, drops


def alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:
        return open(f"/proc/{pid}/stat").read().split()[2] != "Z"
    except OSError:
        return False


proc, lines, came, t0 = started(["--button"], 3.0)
time.sleep(2.5)                                   # (talking, while its model loads)
let_go = time.monotonic()
tell(proc, f"end {let_go:.3f}")                   # (as Ears tells it, as the button's let go: before it's ready)
until(lambda: any(x.get("end") for x in lines), 15)
starts, drops = recorders()
first, began = starts[0] if starts else (0, 0.0)
ready_at = came[0] - t0 if came else 0.0
check(f"--button: recording from the start (after {began - t0:.2f} s), while its model loads (ready after "
      f"{ready_at:.1f} s)", lines[:1] == [{"ready": True, "unknown": []}] and ready_at >= 2.9 and starts
      and began - t0 < 1.0)
end = next((x for x in lines if x.get("end")), {})
n = int(str(end.get("final", "heard 0")).split()[-1])
least, most = (let_go - began) * 32000 - 4000, (let_go - t0) * 32000 + 8000
check(f"...let go at 2.5 s, as its model was still loading: all of what was said till then made out ({n} bytes, "
      f"{int(least)} to {int(most)}), none of it dropped (more than a pipe's own size: {drops})",
      end.get("end") is True and least <= n <= most and not drops)
check("...and recording stops (arecord gone)", until(lambda: not alive(first), 5))
del lines[:]
t1 = time.monotonic()
tell(proc, "start")
until(lambda: len(recorders()[0]) == 2, 5)
time.sleep(1.0)
t2 = time.monotonic()
tell(proc, f"end {t2:.3f}")
until(lambda: any(x.get("end") for x in lines), 10)
end = next((x for x in lines if x.get("end")), {})
n2 = int(str(end.get("final", "heard 0")).split()[-1])
starts = recorders()[0]
least, most = (t2 - starts[-1][1]) * 32000 - 4000, (t2 - t1) * 32000 + 8000
check(f"\"start\": recording again, from then (a new arecord), made out to the time it's let go ({n2} bytes, "
      f"{int(least)} to {int(most)})", len(starts) == 2 and least <= n2 <= most)
del lines[:]
tell(proc, "start")
until(lambda: len(recorders()[0]) == 3, 5)
third = recorders()[0][2][0]
tell(proc, "idle")
gone = until(lambda: not alive(third), 5)
time.sleep(0.3)
tell(proc, f"end {time.monotonic():.3f}")
until(lambda: lines, 5)
check(f"\"idle\": recording stops, nothing said; let go after that: nothing made out ({lines})", gone
      and lines == [{"final": "", "end": True}])
tell(proc, "quit")
check("\"quit\": it ends", proc.wait(5) == 0)

proc, lines, came, t0 = started([], 1.0)
until(lambda: lines, 10)
until(lambda: recorders()[0], 5)
tell(proc, f"end {time.monotonic():.3f}")
time.sleep(0.5)
starts = recorders()[0]
check(f"without --button: as ever (recording once its model's loaded: after {starts[0][1] - t0 if starts else 0:.2f} s;"
      f" \"end\" means nothing to it: {lines})", lines == [{"ready": True, "unknown": []}] and len(starts) == 1
      and starts[0][1] - t0 >= 0.95)
tell(proc, "quit")
proc.wait(5)

# ---- Ears by a button alone, with a pretend hear.py ----
FAKE = S + "/fake_hear.py"
open(FAKE, "w").write(r'''import json, os, select, sys, time
"""A pretend hear.py --button: ready after FAKE_HEAR_LOAD seconds; says what's dropped in FAKE_HEAR_DIR (a file, a line
of JSON); "end <t>": its end.txt, as what was said; everything it's told, kept in its log."""
d = os.environ["FAKE_HEAR_DIR"]
def log(what):
    with open(d + "/log", "a") as f:
        f.write(what + "\n")
log("args " + " ".join(sys.argv[1:]))
time.sleep(float(os.environ.get("FAKE_HEAR_LOAD", "0")))
def say(**m):
    sys.stdout.write(json.dumps(m) + "\n")
    sys.stdout.flush()
say(ready=True, unknown=[])
buf = b""
while True:
    r, _, _ = select.select([0], [], [], 0.05)
    for name in sorted(n for n in os.listdir(d) if n.endswith(".say")):
        sys.stdout.write(open(os.path.join(d, name)).read().strip() + "\n")
        sys.stdout.flush()
        os.remove(os.path.join(d, name))
    if not r:
        continue
    got = os.read(0, 4096)
    if not got:
        break
    buf += got
    while b"\n" in buf:
        line, buf = buf.split(b"\n", 1)
        what = line.decode().strip()
        log(what)
        if what == "quit":
            sys.exit(0)
        if what.startswith("end "):
            text = open(d + "/end.txt").read().strip() if os.path.exists(d + "/end.txt") else ""
            say(final=text, end=True)
''')
D = S + "/hear"
os.makedirs(D)
os.environ["FAKE_HEAR_DIR"] = D
os.environ["FAKE_HEAR_LOAD"] = "1.0"
L.HEAR = FAKE
L.have_vosk = lambda: True
L.vosk_lib = lambda: "libvosk.so"
L.model_dir = lambda: "model"
L.mic_device = lambda mic, fallback=True: "plughw:CARD=Fake,DEV=0"
L.as_user = lambda: {}
L.LINGER = 30.0
n_say = [0]


def hear_says(**msg):
    n_say[0] += 1
    open(f"{D}/{n_say[0]:04d}.say.part", "w").write(json.dumps(msg))
    os.rename(f"{D}/{n_say[0]:04d}.say.part", f"{D}/{n_say[0]:04d}.say")


def told():
    return [ln.strip() for ln in open(D + "/log")] if os.path.exists(D + "/log") else []


def ended_with(text):
    open(D + "/end.txt", "w").write(text)


e = L.Ears()
e.sent = []
e.on_heard = e.sent.append
e.start("hey potato", "", True, button=True)
time.sleep(1.0)
check(f"by a button alone: listening, and nothing loaded till it's pressed ({e.state}, {e.proc}, {told()})",
      e.on and e.button and e.state == "waiting" and e.proc is None and told() == [])
ended_with("what's the weather")
t_press = time.monotonic()
pressed = e.wake_now(hold=True)
state = e.state
time.sleep(0.3)
t_go = time.monotonic()
e.let_go(True)
until(lambda: e.sent, 10)
ends = [w for w in told() if w.startswith("end ")]
end_t = float(ends[0].split()[1]) if ends else 0.0
args = told()[:1]
ok = (pressed and state == "listening" and args == ["args libvosk.so model plughw:CARD=Fake,DEV=0 --button"]
      and -0.002 <= end_t - t_go - L.END_TAIL < 0.1 and e.sent == ["What's the weather"] and e.state == "waiting"
      and e.proc is not None and e.proc.poll() is None)
check(f"pressed: listening at once ({state}), hear.py started for it, by its button ({args}); held, and let go "
      f"while its model was still loading: what was said to that time ({end_t - t_go:.3f} s after it's let go "
      f"(its end, to the millisecond)), "
      f"sent ({e.sent})", ok)
first = e.proc
del e.sent[:]
ended_with("the lights")
e.wake_now(hold=True)
until(lambda: told().count("start") == 1, 3)
hear_says(final="turn on")
until(lambda: e.heard == "turn on", 3)
hear_says(partial="the lights")
until(lambda: e.heard == "turn on the lights", 3)
early = list(e.sent)
e.let_go(True)
until(lambda: e.sent, 5)
check(f"pressed again: hear.py told to start again, not loaded again ({told().count('start')}, the same: "
      f"{e.proc is first}); a pause while it's held: kept, not sent ({early}), then all of it as it's let go "
      f"({e.sent})", told().count("start") == 1 and e.proc is first and early == []
      and e.sent == ["Turn on the lights"])

L.LINGER = 1.0
gone = until(lambda: e.proc is None, 5)
check(f"not used for a while (LINGER): hear.py let go of, its memory back ({told()[-1:]}, {e.state})",
      gone and "quit" in told() and first.poll() is not None and e.state == "waiting")
L.LINGER = 30.0

del e.sent[:]
os.remove(D + "/log")
e.wake_now()
e.let_go(False)
until(lambda: told()[:1] and told()[0].startswith("args"), 5)
time.sleep(1.3)
hear_says(partial="play some")
hear_says(final="play some jazz")
until(lambda: e.sent, 5)
idle = until(lambda: told()[-1:] == ["idle"], 3)
check(f"pressed a moment: loaded afresh ({told()[:1]}), and it listens till you stop ({e.sent}), then stops "
      f"recording ({told()[-1:]})", told()[:1] and told()[0].startswith("args") and e.proc is not first
      and e.sent == ["Play some jazz"] and idle)

PATIENCE_WAS, L.PATIENCE = L.PATIENCE, 0.6
del e.sent[:]
e.wake_now()
e.let_go(False)
until(lambda: told().count("start") == 1, 3)
stopped = until(lambda: told()[-1:] == ["idle"] and e.state == "waiting", 4)
check(f"...and nothing said: it stops after a while ({told()[-1:]}), nothing sent ({e.sent}, {e.state})",
      stopped and e.sent == [])
L.PATIENCE = PATIENCE_WAS

HOLD_WAS, L.HOLD_MOST = L.HOLD_MOST, 0.8
ended_with("tell me a story")
e.wake_now(hold=True)
until(lambda: e.sent, 4)
check(f"held on and on: let go by itself ({e.sent})", e.sent == ["Tell me a story"] and not e.holding)
L.HOLD_MOST = HOLD_WAS

del e.sent[:]
ended_with("hey potato what time is it")
e.wake_now(hold=True)
time.sleep(0.2)
e.let_go(True)
until(lambda: e.sent, 4)
check(f"the wake phrase said anyway: what came after it ({e.sent})", e.sent == ["What time is it"])

del e.sent[:]
os.remove(D + "/log")
e.wake_now()
e.let_go(False)                                       # (pressed a moment: it listens till you stop)
until(lambda: "start" in told(), 3)
time.sleep(0.3)
e.wake_now(hold=True)                                 # (...pressed again as it listens, and held)
time.sleep(0.3)
ended_with("open the weather")
e.let_go(True)
until(lambda: e.sent, 5)
time.sleep(0.8)
check(f"pressed a moment, then again and held as it listens: the same listen, all of it sent as it's let go "
      f"({e.sent}), and no other after it ({told()}, {e.state})", e.sent == ["Open the weather"]
      and told().count("start") == 1 and e.state == "waiting")

busy = [False]
e.is_busy = lambda: busy[0]
still = e.proc is not None and e.proc.poll() is None
busy[0] = True
check(f"the bot speaking (it can't listen then): hear.py let go of at once, not after LINGER ({still})",
      still and until(lambda: e.proc is None, 3))
busy[0] = False

del e.sent[:]
os.remove(D + "/log")
e.wake_now(hold=True)
until(lambda: told()[:1], 5)
time.sleep(1.2)
hear_says(error="The microphone stopped")
until(lambda: e.state == "error", 5)
why = e.error
os.remove(D + "/log")
again = e.wake_now(hold=True)
until(lambda: told()[:1], 5)
check(f"hear.py's trouble: said ({why!r}); pressed again: tried again ({again}, {told()[:1]})",
      why == "The microphone stopped" and again and e.state == "listening" and told()[:1]
      and told()[0].startswith("args"))
e.let_go(True)
until(lambda: e.state == "waiting", 5)

e.proc.kill()
until(lambda: e.proc is None, 3)
os.environ["FAKE_HEAR_LOAD"] = "30"                   # (its model never loading, near enough)
WAIT_WAS, L.WAIT_MOST = L.WAIT_MOST, 1.0
del e.sent[:]
os.remove(D + "/log")
e.wake_now()
e.let_go(False)
until(lambda: e.proc is not None, 3)
stuck = e.proc
until(lambda: e.state == "error", 5)
why = e.error
gone = until(lambda: stuck.poll() is not None, 3)
os.environ["FAKE_HEAR_LOAD"] = "1.0"
L.WAIT_MOST = WAIT_WAS
os.remove(D + "/log")
again = e.wake_now()
e.let_go(False)
until(lambda: told()[:1], 5)
time.sleep(1.3)
hear_says(final="good morning")
until(lambda: e.sent, 5)
check(f"stuck (its model never loading): given up on ({why!r}; it's stopped: {gone}); pressed again, started afresh "
      f"({again}, {told()[:1]}), and it hears you ({e.sent})", why == "It got stuck: press the button again" and gone
      and again and e.proc is not stuck and e.sent == ["Good morning"])

proc_was = e.proc
e.stop()
check(f"stopped: hear.py stopped, and its thread ends ({e.state})", e.state == "off" and e.proc is None
      and (proc_was is None or proc_was.poll() is not None) and until(lambda: not e.thread.is_alive(), 3))

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
