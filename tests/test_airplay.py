"""AirPlay (pitato/airplay.py, screens/airplay.py): a phone's sound through this Pietato. A pretend Shairport Sync here
does as the real one was seen to: it reads its settings, says what the phone does through its pipe (a song's words,
its cover, how loud, a pause, an end), and hands the sound over a second before it's to be heard, after the silence it
makes up for the wait, a little hiss in it. The phone's song says in every sample where in it it is, and a pretend
sound card (party_kit.py) logs when each is heard. First its parts on their own: when it's due, from when it comes;
its name and settings; what's said of it. Then what's heard: in time with the phone, from the start, after a pause and
a skip, with the phone's clock running fast, none of what the phone skipped; as loud as the phone and Pietato have it.
Then a whole Pietato: Now playing comes up over the home screen with the song, its cover and how far in it is; a pause
on the phone shows; A, ◀ and ▶ tell the phone (and what's said when it won't); a song started here pauses the phone,
and the phone takes the speaker back when it plays again; a game goes on without its sound till the phone's done; the
intercom and the Bot borrow the speaker; off in Settings, its new name, and one that's stopped by itself, started
again. A machine with no systemd to start what tells a phone it's there (Avahi), and a kernel that lets only root and
one group use the network (a TrimUI Brick Pro has both): what's done about it, and what Settings says when it can't
be put right."""
import base64
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
real_run = subprocess.run
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import numpy as np  # noqa: E402
import pietato_all as g  # noqa: E402
import pitato.airplay as A  # noqa: E402
from gk_static import use_home  # noqa: E402
from party_kit import heard, sound_card  # noqa: E402

S = SP + "/t_airplay"
shutil.rmtree(S, ignore_errors=True)
HOME, DO = S + "/home", S + "/do"
for d in ("Music", "Videos", "Pictures", "Documents", "Games/Saves"):
    os.makedirs(f"{HOME}/{d}")
os.makedirs(DO)
ok_all = []
RATE = A.AIR_RATE
LOG = S + "/card.log"


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=6.0, step=0.02):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return bool(cond())


# ---- a pretend Shairport Sync ---------------------------------------------------------------------------------------
# Told what the phone does by files in DO (a number each, taken in order): "begin NAME PORT", "play TITLE SECS [PPM]"
# (the song's own place kept between them; a title: a new song), "pause", "skip TITLE", "vol DB", "end", "die". It says
# in DO/log when each sample it hands over is to be heard, and which it is.
FAKE = f'''#!{sys.executable}
import base64, os, re, sys, time
import numpy as np
DO, RATE = {DO!r}, {RATE}
conf = open(sys.argv[sys.argv.index("-c") + 1]).read()
with open(DO + "/started", "a") as f:
    f.write(re.search(r'name = "(.*)";', conf)[1] + "\\n")
open(DO + "/conf", "w").write(conf)
pipe = os.open(re.search(r'pipe_name = "(.*)";', conf)[1], os.O_WRONLY)
log = open(DO + "/log", "a", buffering=1)


def say(kind, code, data=b""):
    data = data if isinstance(data, bytes) else data.encode()
    text = (f"<item><type>{{kind.encode().hex()}}</type><code>{{code.encode().hex()}}</code>"
            f"<length>{{len(data)}}</length>")
    if data:
        text += '\\n<data encoding="base64">\\n' + base64.b64encode(data).decode() + "</data>"
    text = (text + "</item>\\n").encode()
    while text:
        text = text[os.write(pipe, text):]


def words(title):
    say("ssnc", "mdst")
    if title != "-":
        say("core", "minm", title); say("core", "asar", "The Band"); say("core", "asal", "A Record")
    say("ssnc", "mden")
    cover = DO + "/" + title + ".png"
    say("ssnc", "PICT", open(cover, "rb").read() if os.path.exists(cover) else b"")
    say("ssnc", "prgr", f"{{rtp}}/{{rtp}}/{{rtp + 200 * RATE}}")


def out(a):
    data = a.astype("<i2").tobytes()
    while data:
        data = data[os.write(1, data):]


at, rtp, k = 0, 66150, 0                              # (where in the song it is; the phone's own count; the next order)
while True:
    order = f"{{DO}}/{{k:03d}}"
    if not os.path.exists(order):
        time.sleep(0.005)
        continue
    what, *arg = open(order).read().split()
    k += 1
    if what == "begin":
        say("ssnc", "acre", "777"); say("ssnc", "daid", "AB"); say("ssnc", "clip", "127.0.0.1")
        say("ssnc", "snam", " ".join(arg[:-1])); say("ssnc", "pbeg"); say("ssnc", "pfls", str(rtp))
        say("ssnc", "pvol", "0.00,0.00,0.00,0.00"); say("ssnc", "dapo", arg[-1])
        first = True
    elif what == "vol":
        say("ssnc", "pvol", arg[0] + ",0.00,0.00,0.00")
    elif what in ("skip", "words"):
        at = 0
        if what == "skip":
            say("ssnc", "pfls", str(rtp))
        words(arg[0])
    elif what == "pause":
        say("ssnc", "pfls", str(rtp))
    elif what == "end":
        say("ssnc", "pend")
    elif what == "die":
        sys.stderr.write("fatal error: it fell over\\n")
        sys.exit(1)
    elif what == "play":
        secs, ppm = float(arg[0]), 1 + float(arg[1] if len(arg) > 1 else 0) / 1e6
        due = time.monotonic() + 2.0                   # (the first of it's to be heard then)
        time.sleep(1.0 - 0.745)
        hiss = np.random.default_rng(3).integers(-1, 2, (int(0.745 * RATE), 2)) if first else \\
            np.zeros((int(0.745 * RATE), 2))
        out(hiss)                                      # (the wait, made up all at once: silence, or as good as)
        first, n, stop = False, 0, False
        log.write(f"play {{due:.6f}} {{at}} {{ppm}}\\n")
        while n < secs * RATE and not stop:
            wait = due - 1.0 + n / RATE / ppm - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            i = np.arange(at, at + 352)
            out(np.stack([i & 0x7FFF, i >> 15], axis=1))
            at, n, rtp = at + 352, n + 352, rtp + 352
            if os.path.exists(f"{{DO}}/{{k:03d}}"):
                nxt = open(f"{{DO}}/{{k:03d}}").read().split()
                stop = nxt[0] != "vol"
                if not stop:                           # (how loud: said as it plays on)
                    say("ssnc", "pvol", nxt[1] + ",0.00,0.00,0.00")
                    k += 1
'''
os.makedirs(S + "/bin")
with open(S + "/bin/shairport-sync", "w") as f:
    f.write(FAKE)
os.chmod(S + "/bin/shairport-sync", 0o755)
sound_card(S + "/bin")
os.environ["FAKE_APLAY_LOG"] = LOG
air_net, A.air_net = A.air_net, lambda: ""              # (no Avahi here to start)
A.AIR_DIR = S + "/air"
A.AIR_AGAIN = (0.3, 0.3, 0.3, 0.3)
orders = [0]


def tell(what):
    """The phone does this."""
    with open(f"{DO}/new", "w") as f:
        f.write(what)
    os.rename(f"{DO}/new", f"{DO}/{orders[0]:03d}")
    orders[0] += 1


def fresh():
    """A Shairport Sync that's just been started takes its orders from the first again."""
    for n in os.listdir(DO):
        if re.fullmatch(r"\d{3}", n):
            os.unlink(f"{DO}/{n}")
    orders[0] = 0


def plays():
    return [(float(a), int(b), float(c)) for _, a, b, c in (ln.split() for ln in open(DO + "/log"))]


def lags(k, after=0.3, before=None):
    """How far from when the phone meant it each bit was heard, for its k-th stretch: ms."""
    due, first, ppm = plays()[k]
    return [((t - due) - (w * 48000 / RATE - first / RATE) / ppm) * 1000 for t, w, _ in heard(LOG)
            if w is not None and t > due + after and (before is None or t < due + before)]


# ---- when it's due, and what it's told -------------------------------------------------------------------------------
f = A.Fit()
r = np.random.default_rng(1)
t0 = 100.0
for k in range(400):                                   # (each a little late, never early: 8 ms or so)
    n = k * 882
    f.add(t0 + n / RATE + abs(r.normal(0, 0.004)), n)
check(f"when its first is to be heard, from when its samples come ({(f.at - t0 - 1.0) * 1000:.2f} ms out)",
      abs(f.at - t0 - 1.0) < 0.001)
late = [f.add(t0 + n / RATE + 0.7, n) for n in range(400 * 882, 412 * 882, 882)]
check("it stops a moment, and goes on: due that much later, once that's sure",
      abs(late[0] - t0 - 1.0) < 0.001 and abs(late[-1] - t0 - 1.7) < 0.002)
check("...sooner than it could be: it's begun again", f.add(t0 + 413 * 882 / RATE + 0.3, 413 * 882) is None)
f = A.Fit()
f.add(50.0, 0)
check("...but not at its start, when what's due comes all at once", f.add(50.03, 12000) is not None
      and abs(f.at - (50.03 + 1.0 - 12000 / RATE)) < 1e-6)

check("a name's as a phone can list it", A.air_name("Kitchen") == "Kitchen" and A.air_name("%h  50%") == "h 50"
      and A.air_name("") == "Pietato" and len(A.air_name("é" * 40).encode()) <= 50 and A.air_name("é" * 40) == "é" * 25)
conf = A.air_conf('Sam\'s "den" \\', "/x/said")
check("its settings: the name, quoted; the sound to Pietato, a second early, not made quieter by it",
      'name = "Sam\'s \\"den\\" \\\\";' in conf and 'output_backend = "stdout"' in conf
      and "buffer_desired_length_in_seconds = 1.0;" in conf and 'ignore_volume_control = "yes"' in conf
      and "port = 5448;" in conf)
pre, who = A.air_as()
check(f"it runs as the user its package made, or nobody, with no way up ({' '.join(pre)})",
      os.geteuid() != 0 or ("--no-new-privs" in pre and "--clear-groups" in pre and who and who[0] != 0))


class Groups:
    """The machine's groups, where the network's for root and group 3003 alone, with these in it."""
    def __init__(self, *names):
        self.names = list(names)

    def getgrgid(self, gid):
        if gid != 3003 or not self.names:
            raise KeyError(gid)
        return type("Group", (), {"gr_mem": self.names})


real_grp = A.grp
A.grp = Groups("_apt", "root", "avahi", "shairport-sync", "nobody")
pre, who = A.air_as()
check("...a TrimUI Brick Pro's kernel lets one group use the network: with that group, once setup.sh's put it there",
      os.geteuid() != 0 or ("--groups=3003" in pre and "--clear-groups" not in pre and "--no-new-privs" in pre))
A.grp = Groups("_apt", "root")
pre, who = A.air_as()
check("...and no other group's", os.geteuid() != 0 or ("--clear-groups" in pre and "--groups=3003" not in pre))
A.grp = real_grp

# what tells a phone it's there, where there's no systemd to start it
SAYS = (b"avahi-daemon 0.8 starting up.\nsocket() failed: Permission denied\n"
        b"Failed to create server: No suitable network protocol available\navahi-daemon 0.8 exiting.\n")
real_isdir, bus_there = os.path.isdir, A.bus_there
A.os.path.isdir = lambda p: p != "/run/systemd/system" and real_isdir(p)
A.bus_there = lambda: True


def avahi(on=False, starts=True, here=True):
    """air_net, with Avahi on already, or starting, or not: (what it says, what it ran)."""
    ran = []

    def run(cmd, **k):
        ran.append(cmd[1:] if cmd[0] == "avahi-daemon" else cmd)
        if not here:
            raise FileNotFoundError(2, "No such file or directory", "avahi-daemon")
        well = on if "--check" in cmd else starts
        return subprocess.CompletedProcess(cmd, 0 if well else 255, b"", b"" if well else SAYS)
    return air_net(run), ran


check("Avahi, on already: left as it is", avahi(on=True) == ("", [["--check"]]))
check("...not on: started", avahi() == ("", [["--check"], ["--daemonize", "--syslog"]]))
why = avahi(starts=False)[0]
check(f"...it won't start: that's said, and why, in its own words ({why})", why.startswith("Avahi, which tells a phone")
      and why.endswith("(Failed to create server: No suitable network protocol available)"))
check(f"...there's none: said ({avahi(here=False)[0]})", "No such file" in avahi(here=False)[0])
A.os.path.isdir, A.bus_there = real_isdir, bus_there


# ---- what's heard ----------------------------------------------------------------------------------------------------
if os.geteuid() == 0:                                  # (here it runs as this test does: its folder's private)
    A.air_as = lambda: ([], None)
from PIL import Image  # noqa: E402
Image.new("RGB", (300, 300), (200, 40, 40)).save(DO + "/Red.png")
Image.new("RGB", (300, 300), (30, 60, 200)).save(DO + "/Blue.png")
woken = []
rec = A.Receiver("Kitchen", changed=lambda: woken.append(1), folder=S + "/air")
check("Shairport Sync's started, by this Pietato's name", until(lambda: os.path.exists(DO + "/started"))
      and open(DO + "/started").read() == "Kitchen\n")
open(LOG, "w").close()
tell("begin Sam's iPhone 1")
tell("words Red")
check("a phone picks it: said at once", until(lambda: rec.on and rec.title == "Red", 3) and woken)
check(f"...whose it is, and the song: its words, its cover, how long it is ({rec.who}, {rec.title}, {rec.artist}, "
      f"{rec.album}, {len(rec.cover)}, {rec.length})",
      until(lambda: rec.length, 2) and (rec.who, rec.title, rec.artist, rec.album) ==
      ("Sam's iPhone", "Red", "The Band", "A Record") and rec.cover == open(DO + "/Red.png", "rb").read()
      and abs(rec.length - 200) < 0.01)
check("...nothing's coming yet", not rec.coming() and rec.stretch == 0)
player = A.AirPlayer(volume=100)
rec.attach(player)
tell("play 4")
check("its sound comes a second before it's to be heard, the made-up silence left out",
      until(lambda: rec.coming(), 3) and rec.stretch == 1 and plays()[0][0] - time.monotonic() > 0.6)
time.sleep(max(0.0, plays()[0][0] + 2.0 - time.monotonic()))
where = rec.position()
check(f"how far in it is, as it's heard ({where:.2f} s)", abs(where - 2.0) < 0.15)
time.sleep(1.2)
tell("pause")
check("a pause: known at once", until(lambda: not rec.coming(), 1))
time.sleep(1.2)
e = lags(0, before=3.0)
check(f"it's heard when the phone means it to be ({statistics.mean(e):+.1f} ms, {len(e)} looks)",
      len(e) > 200 and abs(statistics.median(e)) < 12)
after = [w for t, w, _ in heard(LOG) if w is not None and t > plays()[0][0] + 3.9]
check(f"...and silent as soon as it's paused, what was waiting not heard ({len(after)})", not after)
place = rec.position()
time.sleep(0.3)
check(f"...how far in it is stays ({place:.2f} s)", rec.position() == place and 2.8 < place < 3.9)
tell("play 2")
until(lambda: rec.coming(), 3)
check("it plays on: a new stretch of it", rec.stretch == 2)
time.sleep(max(0.0, plays()[1][0] + 1.2 - time.monotonic()))
tell("skip Blue")
tell("play 2.5 300")
until(lambda: rec.title == "Blue", 2)
until(lambda: rec.stretch == 3 and rec.coming(), 3)
time.sleep(max(0.0, plays()[2][0] + 2.2 - time.monotonic()))
e = lags(1, before=1.0)
check(f"...in time again ({statistics.mean(e):+.1f} ms, {len(e)} looks)", len(e) > 40
      and abs(statistics.median(e)) < 12)
e = lags(2, before=2.0)
check(f"a skip, and the phone's clock a little fast: in time ({statistics.mean(e):+.1f} ms, {len(e)} looks)",
      len(e) > 100 and abs(statistics.median(e)) < 12)
was, gap = [x for x in heard(LOG) if x[1] is not None and x[0] < plays()[2][0] - 0.05], plays()[2][0]
check(f"...what was to come of the last one never heard (its last {was[-1][1] * 48000 / RATE:.2f} s in, "
      f"{gap - was[-1][0]:.2f} s before the next)", gap - was[-1][0] > 0.5)
check(f"...its words and its cover the next one's, its place from the start ({rec.position():.1f} s)",
      rec.cover == open(DO + "/Blue.png", "rb").read() and 1.8 < rec.position() < 3.0)

# how loud: the phone's and Pietato's own, both
tell("play 20")
until(lambda: rec.stretch == 4 and rec.coming(), 4)
time.sleep(max(0.0, plays()[3][0] + 0.5 - time.monotonic()))


def loud_now(secs=0.8):
    """How loud it's been for the last while (its song goes from quiet to loud, round and round, in less)."""
    time.sleep(secs + 0.3)
    now = time.monotonic()
    return max(v for t, _, v in heard(LOG) if now - secs < t <= now)


a = loud_now()
tell("vol -20.0")
until(lambda: rec.gain < 0.5, 1)
b = loud_now()
player.set_volume(50)
c = loud_now()
tell("vol -144.0")
until(lambda: rec.gain == 0, 1)
d = loud_now()
check(f"as loud as the phone has it (-20 dB: {b / a:.3f} of it), and Pietato (half: {c / a:.3f}); silent, silent "
      f"({d:.1f})", abs(b / a - 0.1) < 0.02 and abs(c / a - 0.05) < 0.012 and d == 0)
tell("vol 0.0")
until(lambda: rec.gain == 1, 1)

# the intercom borrows the speaker; then what the phone plays now, not what it missed
player.set_volume(100)
player.rest(True)
time.sleep(0.8)
n = len(heard(LOG))
time.sleep(0.4)
check("the speaker lent to something else: its aplay let go of", len(heard(LOG)) == n)
player.rest(False)
time.sleep(1.0)
due, first, ppm = plays()[3]
now = heard(LOG)[-1]
check(f"...and back: on where the phone's got to "
      f"({((now[0] - due) - (now[1] * 48000 / RATE - first / RATE)) * 1000:+.0f} "
      "ms)", now[1] is not None and abs((now[0] - due) - (now[1] * 48000 / RATE - first / RATE)) < 0.05)
tell("end")
check("the phone's gone: said", until(lambda: not rec.on, 2) and not rec.coming() and rec.title == "")
rec.attach(None)
player.close()
tell("die")
check("it stops by itself: started again", until(lambda: open(DO + "/started").read() == "Kitchen\nKitchen\n", 4))
fresh()
rec.close()
check("closed: its Shairport Sync goes", until(lambda: rec.proc.poll() is not None, 3))

# a garbled word from it isn't the end of listening to it
bad = A.Receiver.__new__(A.Receiver)
bad.clock, bad.changed, bad.lock, bad.player, bad.stretch, bad.gain = time.monotonic, lambda: None, threading.Lock(), \
    None, 0, 1.0
bad.forget()
for raw in (b"", b"<item>", b"<type>zz</type>", b"<item><type>73736e63</type><code>70726772</code><length>3</length>"
            b'<data encoding="base64">%%%</data>', b"<item><type>73736e63</type><code>70766f6c</code><length>1</length>"
            b'<data encoding="base64">' + base64.b64encode(b"loud") + b"</data>",
            b"<item><type>73736e63</type><code>6461706f</code><length>5</length>"
            b'<data encoding="base64">' + base64.b64encode(b"99999") + b"</data>",
            b"<item><type>636f7265</type><code>6d696e6d</code><length>5</length>"
            b'<data encoding="base64">' + base64.b64encode(b"\xff\xfeA\nB\0") + b"</data>"):
    bad.item(raw)
check(f"nonsense from it does no harm ({bad.title!r})", bad.gain == 1.0 and bad.dacp == 0 and "\n" not in bad.title
      and bad.title.endswith("A B"))


# ---- a whole Pietato -------------------------------------------------------------------------------------------------
told, obey = [], [True]


class Phone(BaseHTTPRequestHandler):
    """The phone's side of its remote control (DACP): what it's told, and whether it does it."""

    def log_message(self, *a):
        pass

    def do_GET(self):
        what = self.path.rsplit("/", 1)[-1]
        right = self.path.startswith("/ctrl-int/1/") and self.headers.get("Active-Remote") == "777"
        told.append(what if right else "?" + self.path)
        self.send_response(204 if obey[0] else 403)
        self.send_header("Content-Length", "0")
        self.end_headers()
        if right and obey[0] and what == "pause":
            tell("pause")
        elif right and obey[0] and what == "play":
            tell("play 30")


phone = HTTPServer(("127.0.0.1", 0), Phone)
threading.Thread(target=phone.serve_forever, daemon=True).start()
use_home(g, HOME)
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"
json.dump({"settings": {"name": "Kitchen", "share": "Off"}, "volume": 100}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for key in ("files", "dirs"):
        if key in t:
            t[key] = [x.replace("/home/*", HOME) for x in t[key]]
subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
                                       if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) in
                                       {"chvt", "fgconsole", "setterm", "amixer", "iw", "iwgetid", "nmcli", "vcgencmd",
                                        "systemctl", "bluetoothctl", "busctl"} else real_run(cmd, *a, **k))


class FB:
    w, h = 640, 480; real_w, real_h = 640, 480; last = None; frames = 0
    def show(self, img): FB.last = img.copy(); FB.frames += 1
    def show_part(self, img, box): FB.last = img.copy(); FB.frames += 1
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


import pitato.screens.airplay as SA  # noqa: E402
SA.air_theirs = lambda: False
SA.AIR_BOOT, SA.AIR_AFTER, SA.AIR_LOOK, SA.AIR_LINGER, SA.AIR_LET = (0.0, 0.0), 0.2, 0.2, 1.5, 1.2
SA.AIR_DIR = S + "/air"
cards = [[("vc4hdmi", "HDMI")]]
SA.sound_cards = lambda: cards[0]
SA.Receiver = lambda name, changed=None: A.Receiver(name, changed=changed, folder=S + "/air")
g.Framebuffer = FB
m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
m.bars_fit = True                                      # (a Pi quick enough for Now playing's bars)
m.view = "home"


def ticks(cond, secs=6.0):
    """Media mode's main loop, till cond() (or for that long)."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        m.tick()
        m.flush()
        if cond():
            return True
        time.sleep(0.02)
    return bool(cond())


def rows():
    return [k for k, _, _ in m.settings_root_rows()]


def web_row():
    return next((r for s in m.web_settings()["sections"] for r in s["rows"] if r["key"] == "airplay"), None)


m.air_can = False
check("no Shairport Sync here: no AirPlay in Settings", "airplay" not in rows() and web_row() is None)
m.air_can = True
cards[0] = []
check("...nor with nothing to hear it on", "airplay" not in rows())
cards[0] = [("vc4hdmi", "HDMI")]
os.unlink(DO + "/started")
check("in Settings, on its own and on the web page: on, with what to do on the phone",
      "airplay" in rows() and web_row()["value"] == "On" and "“Kitchen”" in web_row()["note"])
check("it's on: Shairport Sync's started", ticks(lambda: os.path.exists(DO + "/started"), 5)
      and open(DO + "/started").read() == "Kitchen\n")
tell(f"begin Sam's iPhone {phone.server_port}")
tell("words Red")
tell("play 60")
check("a phone plays here: Now playing's up, over the home screen",
      ticks(lambda: m.view == "now" and m.kind == "airplay", 6) and m.now_from == "home")
check(f"...with the song, whose phone it is ({m.now_words(m.cur)})",
      m.now_words(m.cur) == ("Red", "The Band", "A Record", "From Sam's iPhone") and not m.paused)
check(f"...its place in it, and its length ({m.pos:.1f} of {m.meta.get('length')})",
      ticks(lambda: 0.9 < m.pos < 4, 6) and abs(m.meta["length"] - 200) < 0.01)
ticks(lambda: (m.cover_for(m.cur) or (None,))[0] is not None, 4)
pic, colour = m.cover_for(m.cur)
check(f"...its cover ({pic and pic.getpixel((50, 50))})", pic is not None and pic.getpixel((50, 50))[0] > 150)
m.dirty = True
m.flush()
lay = m.now_layout()
at = FB.last.convert("RGB").getpixel((lay["ax"] + lay["side"] // 2, lay["ay"] + lay["side"] // 2))
check(f"...drawn there ({at})", at[0] > 150 and at[2] < 90)
check("...and its bars move", ticks(lambda: m.now_heard() is not None and max(m.now_heard()) > 0, 4))
st = m.web_state()["playing"]
check(f"the web page's told of it ({st and (st['title'], st['kind'])})", st and st["title"] == "Red"
      and st["kind"] == "airplay" and st["length"] == 200)
check("it can't be sent to another Pietato, nor have a party", not m.media_sendable() and m.party_label() is None
      and m.party_busy() == "A phone's playing on it")

tell("pause")
check("paused on the phone: shown so", ticks(lambda: m.paused, 6) and m.kind == "airplay" and m.view == "now")
ticks(lambda: False, 1.6)
check("...and the sound card's let go of", m.proc.player.aplay.poll() is not None)
tell("play 60")
check("...played on: shown, and heard", ticks(lambda: not m.paused, 5) and ticks(
    lambda: m.proc.player.aplay is not None and m.proc.player.aplay.poll() is None, 3))
ticks(lambda: m.air.coming(), 2)
m.press("a")
check("A: the phone's told to pause", m.paused and ticks(lambda: told == ["pause"], 3))
ticks(lambda: False, 1.0)
check("...it does, and it's shown paused all along", m.paused and not m.air.coming())
m.press("a")
check("A again: told to play on", ticks(lambda: told == ["pause", "play"], 3) and not m.paused)
check("...it's heard again", ticks(lambda: m.air.coming(), 4) and not m.paused)
m.press("right")
m.press("l")
check(f"▶ and L: the next song on the phone, and the one before ({told[2:]})",
      ticks(lambda: sorted(told[2:]) == ["nextitem", "previtem"], 3))
del told[:]
m.web_player("pause")
check("paused from the web page, the same", ticks(lambda: told == ["pause"] and not m.air.coming(), 3) and m.paused)
m.web_player("pause")
ticks(lambda: m.air.coming(), 5)
obey[0] = False
del told[:]
ticks(lambda: False, 1.2)
m.press("a")
check("a phone that won't be told: silent here all the same, and said so",
      ticks(lambda: m.air_held and "still playing on Sam's iPhone" in (m.msg or ""), 4) and m.paused)
ticks(lambda: False, 0.8)
now = time.monotonic()
quiet = [v for t, w, v in heard(LOG) if t > now - 0.3]
check(f"...silent ({len(quiet)} looks)", quiet and max(quiet) == 0 and m.air.coming() and m.paused)
m.press("a")
ticks(lambda: False, 0.6)
now = time.monotonic()
check("...A: heard again, without a word to the phone", told == ["pause"] and not m.paused
      and max(v for t, w, v in heard(LOG) if t > now - 0.3) > 0)
m.press("right")
check("...it won't skip either: said", ticks(lambda: "Skip it on Sam's iPhone" in (m.msg or ""), 3))
obey[0] = True

# something else here: the phone pauses, and has the speaker back when it plays again
import wave  # noqa: E402
with wave.open(HOME + "/Music/song.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(8000); w.writeframes(bytes(4 * 8000 * 30))
spawned = []


class Mplayer:
    """A pretend mplayer (the song here's)."""

    def __init__(self, args, target):
        self.args, self.stdin, self.stdout, self.stderr, self.returncode = [*args,
                                                                            target], self, iter(()), iter(()), None

    def write(self, text):
        if "quit" in text:
            self.returncode = 0

    def flush(self):
        pass

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = 0
        return 0

    kill = terminate = wait


def spawn(args, target):
    m.started = time.monotonic()
    m.proc = Mplayer(args, target)
    m.sound_used = ("", "")
    spawned.append(target)


m.spawn = spawn
del told[:]
song = {"key": "song", "kind": "audio", "title": "song", "sub": "", "src": HOME + "/Music/song.wav"}
m.play([song], 0)
check("a song of yours is played here: the phone's told to pause", ticks(lambda: told == ["pause"], 3)
      and m.kind == "audio" and len(spawned) == 1)
ticks(lambda: False, 1.0)
check("...and it's the song that plays", m.kind == "audio" and m.proc.poll() is None)
tell("play 60")
check("the phone plays again: it has the speaker", ticks(lambda: m.kind == "airplay", 5) and m.view == "now")

# the intercom, and the Bot, borrow the speaker
w = m.walkie_open()
m.walkie_free()
check("the intercom has the speaker for a moment", m.proc.player.lent and m.kind == "airplay")
m.walkie_back()
check("...and it's back", not m.proc.player.lent)
m.friend.conf["pause_music"] = "on"
check("the Bot talks: the same", m.bot_can_talk() and m.hold_music(talk=True) and m.proc.player.lent)
ticks(lambda: m.music_held is None, 6)
check("...back after", m.music_held is None and not m.proc.player.lent and m.kind == "airplay")
m.friend.conf["pause_music"] = "off"

# it ends: back where it came from
tell("end")
check("the phone's gone: Now playing's up a moment longer, paused", ticks(lambda: m.air_gone is not None, 3)
      and m.kind == "airplay" and m.view == "now")
check("...then what was up before", ticks(lambda: m.kind is None, 5) and m.proc is None and m.view != "now")


# over a game: the game's sound makes way
class Run:
    ended, state, game, attract = False, "on", {"title": "A game", "system": "gb", "path": "/x"}, False

    def __init__(self):
        self.sent = []

    def send(self, text):
        self.sent.append(text)

    def poll(self):
        return None


m.game_tick = lambda now: None
m.game_end = lambda *a, **k: None
run = m.game = Run()
m.game_sound = ("vc4hdmi", "")
m.view = "game"
tell(f"begin Sam's iPhone {phone.server_port}")
tell("words Blue")
tell("play 60")
check(f"a phone plays while a game's on: the game goes on, silent ({run.sent})",
      ticks(lambda: m.air_game is not None, 6) and run.sent[0] == "sound null" and "Sam's iPhone" in run.sent[1]
      and m.game is run and m.view == "game" and m.proc is None)
time.sleep(0.6)
now = time.monotonic()
check("...the phone's heard", ticks(lambda: any(v > 0 for t, w, v in heard(LOG) if t > now), 3))
m.volume = 40
ticks(lambda: False, 0.1)
check("...as loud as the volume is", m.air_game["player"].own == 40)
m.walkie_free()
check("...the intercom's turn: the phone's sound waits", m.air_game["player"].lent)
m.walkie_back()
m.volume = 100
tell("pause")
check(f"...paused: the game has its sound back ({run.sent[-1]})", ticks(lambda: m.air_game is None, 5)
      and run.sent[-1].startswith("sound ") and run.sent[-1] != "sound null")
tell("play 60")
ticks(lambda: m.air_game is not None, 5)
m.game, m.view = None, "list"
check("...the game's over: the phone's music is this one's now", ticks(lambda: m.kind == "airplay", 3)
      and m.air_game is None)
tell("end")
ticks(lambda: m.kind is None, 5)

# its name, and off
m.set_setting("name", "Den")
check("called something else: so it's listed as that", ticks(lambda: open(DO + "/started").read() == "Kitchen\nDen\n",
                                                             6))
fresh()
m.settings_pick("airplay", "Off")
r = m.air
check("off in Settings: it's gone", ticks(lambda: m.air is None, 3) and until(lambda: r.proc.poll() is not None, 3))
check("...said on the web page", web_row()["value"] == "Off")
m.settings_pick("airplay", "On")
check("...and on again", ticks(lambda: open(DO + "/started").read() == "Kitchen\nDen\nDen\n", 5))
m.airplay_off(time.monotonic())

# on, and it can't run: Settings says so, here and on the web page
A.air_net = lambda: "Avahi, which tells a phone that Pietato's there, won't start (Failed to create server: x)"
check("AirPlay that can't run", ticks(lambda: m.air is not None and m.air.problem and m.air_ill, 6))
check(f"...is said in Settings ({m.airplay_value()}), and why on the web page ({web_row()['note']})",
      m.airplay_value() == "On, not running" and "It isn't running: Avahi" in web_row()["note"]
      and web_row()["note"].endswith("(Failed to create server: x)"))
fresh()
A.air_net = lambda: ""
check("...till it does", ticks(lambda: m.air is not None and not m.air.problem and not m.air_ill, 6)
      and m.airplay_value() == "On")
m.airplay_off(time.monotonic())
phone.shutdown()

print("ALL OK" if all(ok_all) else "SOMETHING FAILED", len(ok_all))
sys.exit(0 if all(ok_all) else 1)
