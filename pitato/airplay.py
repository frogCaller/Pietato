"""AirPlay: an iPhone's, an iPad's or a Mac's sound through this Pietato. Shairport Sync (Debian's own package: setup.sh
puts it in, its own service left off) does the talking to the phone: Pietato runs it for itself, as the user its
package made for it, and has the sound from it, and what it says of it (a pipe: the song, who it's by, its cover, how
loud, a pause). It's this one's sound from there on, played by party mode's player (AirPlayer: in step with the phone's
own clock, so a video on the phone keeps its lips in time; on whatever Settings > Sound says; its beats to your
lights). screens/airplay.py has the rest: Now playing, and what was playing here before.

Shairport Sync hands the sound over a second before it's to be heard (AIR_LEAD), as the phone's own clock has it, so
when it comes says when it's due (Fit). It begins, and begins again after a pause, with silence made up for the wait,
sent all at once: that's not the phone's, and left out. The phone's told to pause, play or skip as Apple's own remotes
tell it (DACP: a word to a port it opens while it plays), by Pietato itself."""
import base64
import collections
import grp
import http.client
import os
import pwd
import re
import select
import shutil
import socket
import stat
import subprocess
import threading
import time

import numpy as np

from .config import clean_name
from .ear import BARS_EVERY, BARS_KEPT, BARS_OLD, BARS_WIN, Looks
from .party import FRAME, PartyPlayer

AIR_NAME = "shairport-sync"      # the program, its package, and the user its package made for it to run as
AIR_DIR = "/run/pietato-airplay"  # its settings, and the pipe it says things through
AIR_PORT = 5448                  # where a phone reaches it (its usual one, 5000, is PiE-ink's)
AIR_UDP = (6101, 20)             # ...and the sound: from this port on, within so many
AIR_RATE = 44100                 # samples a second: a phone's sound, as it is
AIR_PACKET = 352                 # samples a phone sends at a time
AIR_LEAD = 1.0                   # seconds Shairport Sync hands the sound over before it's to be heard
AIR_KEEP = 1.6                   # seconds of it kept, for a player that's only just getting ready (and one that's
                                 # been silent a while: no more than this waits in it)
AIR_READ = 0.02                  # seconds between looks for more of it
AIR_FIT = 8                      # seconds of when it's come, to tell when it's due by
AIR_GAP = 0.25                   # seconds later than it should be: it's stopped for a moment...
AIR_GAP_LOOKS = 6                # ...once it's been that for so many looks: when it's due is worked out afresh
AIR_EARLY = 0.15                 # seconds sooner than it could be: it's begun again, and that's the wait's silence
AIR_SETTLE = 0.6                 # ...not in its first moments: what's due within AIR_LEAD then comes all at once
AIR_SILENT = 2                   # as loud as silence can be (Shairport Sync's has a little hiss in it, at first)
AIR_DEAF = 0.15                  # seconds after a pause what still comes is from before it
AIR_FADE_IN = 0.15               # seconds from now a pause can be heard at (what's in the sound card plays first)
AIR_DRY = 1.5                    # seconds with none of it: it's stopped
AIR_AGAIN = (3, 10, 30, 60)      # seconds till it's started again, when it stops by itself (longer each time)
AIR_LASTED = 60.0                # ...it ran this long: that was once, not again and again
AIR_ASK = 3.0                    # seconds the phone has to answer when it's told something
AIR_ITEM = 12 << 20              # bytes one thing it says can be (a cover), at most
AIR_COVER = 8 << 20
AIR_NAME_MOST = 50               # bytes a name can be, for Shairport Sync
AIR_SAYS = re.compile(rb"<type>([0-9a-fA-F]{8})</type><code>([0-9a-fA-F]{8})</code><length>(\d+)</length>")
AIR_DATA = re.compile(rb'<data encoding="base64">(.*?)</data>', re.S)
BUS_AT = "/run/dbus/system_bus_socket"
NET_GROUP = 3003                 # the group that may use the network, besides root, on a kernel with Android's rule for
                                 # it (a TrimUI Brick Pro's): its setup.sh puts these programs' users in it


# ---- having it here -------------------------------------------------------------------------------------------------
def air_here():
    """Shairport Sync is on this machine."""
    return shutil.which(AIR_NAME) is not None


def air_theirs(run=subprocess.run):
    """Shairport Sync's own service is on (you'd set it up yourself before Pietato): it has the speaker, and Pietato
    leaves it be."""
    if not os.path.isdir("/run/systemd/system"):
        return False
    try:
        return run(["systemctl", "is-active", "--quiet", AIR_NAME], timeout=10,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def bus_there():
    s = socket.socket(socket.AF_UNIX)
    try:
        s.connect(BUS_AT)
        return True
    except OSError:
        return False
    finally:
        s.close()


def avahi_why(run):
    """Why Avahi won't start, in its own words (started once more, not in the background: that's where it says them)."""
    r = run(["timeout", "5", "avahi-daemon"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE, timeout=10)
    words = [ln.strip() for ln in (r.stderr or b"").decode("utf-8", "replace").splitlines() if "fail" in ln.lower()]
    return f" ({words[-1][:120]})" if words else ""


def air_net(run=subprocess.run):
    """What says it's there on your network (Avahi, and the system's bus it's asked over), started where nothing else
    starts them (a TrimUI Brick Pro has no systemd). "": they're there, or it's systemd's to see to; or what's wrong."""
    if os.path.isdir("/run/systemd/system"):
        return ""
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL, "timeout": 15}
    try:
        if not bus_there():
            os.makedirs(os.path.dirname(BUS_AT), exist_ok=True)
            pid = os.path.join(os.path.dirname(BUS_AT), "pid")
            if os.path.exists(pid):                    # (one that ended with no goodbye: the next won't start by it)
                os.unlink(pid)
            run(["dbus-uuidgen", "--ensure"], **quiet)
            run(["dbus-daemon", "--system", "--fork"], **quiet)
            end = time.monotonic() + 5
            while not bus_there():
                if time.monotonic() > end:
                    return "The system's bus (D-Bus) won't start here"
                time.sleep(0.1)
        if any(run(["avahi-daemon"] + how, **quiet).returncode == 0 for how in (["--check"],
                                                                                ["--daemonize", "--syslog"])):
            return ""
        return "Avahi, which tells a phone that Pietato's there, won't start" + avahi_why(run)
    except (OSError, subprocess.SubprocessError) as ex:
        return f"What tells a phone that Pietato's there won't start ({ex})"


def air_name(name):
    """A Pietato's name, as a phone can list it (no longer than Shairport Sync takes, ending on a whole letter)."""
    text = clean_name(name, 60).replace("%", "") or "Pietato"   # (%h and the like are Shairport Sync's own words)
    return text.encode()[:AIR_NAME_MOST].decode("utf-8", "ignore").strip() or "Pietato"


def air_conf(name, pipe):
    """Shairport Sync's settings: the sound to Pietato as it is (how loud is said, not done), a second early."""
    def quoted(text):
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return (f"general = {{\n  name = {quoted(air_name(name))};\n  port = {AIR_PORT};\n"
            f"  udp_port_base = {AIR_UDP[0]};\n  udp_port_range = {AIR_UDP[1]};\n"
            f"  output_backend = \"stdout\";\n  interpolation = \"basic\";\n  ignore_volume_control = \"yes\";\n"
            f"  audio_backend_buffer_desired_length_in_seconds = {AIR_LEAD:.1f};\n}};\n"
            f"metadata = {{\n  enabled = \"yes\";\n  include_cover_art = \"yes\";\n  pipe_name = {quoted(pipe)};\n"
            "  pipe_timeout = 5000;\n};\n"
            "sessioncontrol = {\n  allow_session_interruption = \"yes\";\n  session_timeout = 30;\n};\n")


def net_let(name):
    """That user's in NET_GROUP: it can't use the network here without."""
    try:
        return name in grp.getgrgid(NET_GROUP).gr_mem
    except KeyError:
        return False


def air_as():
    """Who it runs as: the user its package made, or nobody; with no way up from there, and gone if Pietato goes:
    (what goes before its command, its user and group). ([], None): as this is, when this isn't root."""
    if os.geteuid() != 0:
        return [], None
    for name in (AIR_NAME, "nobody"):
        try:
            u = pwd.getpwnam(name)
        except KeyError:
            continue
        setpriv = shutil.which("setpriv")
        if setpriv is None:
            return [], None
        return [setpriv, f"--reuid={u.pw_uid}", f"--regid={u.pw_gid}",
                f"--groups={NET_GROUP}" if net_let(name) else "--clear-groups", "--no-new-privs", "--inh-caps=-all",
                "--pdeathsig=TERM", "--"], (u.pw_uid, u.pw_gid)
    return [], None


# ---- when it's to be heard -------------------------------------------------------------------------------------------
class Fit:
    """When the first sample of what's coming is to be heard, from when its samples come: each is handed over AIR_LEAD
    before that, or a little after it's meant to be (never sooner), so the soonest of them, lately, says. Lately: the
    phone's clock runs a hair faster or slower than this one's, and it's followed."""

    def __init__(self):
        self.least = collections.deque()               # [the second, the soonest it said then] of each lately
        self.late = 0                                  # looks at it, one after another, that were AIR_GAP late
        self.at = self.began = None

    def add(self, t, sample):
        """The one numbered sample has just come, at t: when the first is due; or None: it's come sooner than it could
        (it's not the next of it: it's begun again)."""
        says = t + AIR_LEAD - sample / AIR_RATE
        self.began = t if self.began is None else self.began
        if self.at is not None and says < self.at - AIR_EARLY and t - self.began > AIR_SETTLE:
            return None
        if self.at is not None and says > self.at + AIR_GAP:
            self.late += 1
            if self.late < AIR_GAP_LOOKS:
                return self.at
            self.least.clear()                         # (it had stopped a moment, and goes on: due that much later)
        self.late = 0
        sec = int(t)
        if self.least and self.least[-1][0] == sec:
            self.least[-1][1] = min(self.least[-1][1], says)
        else:
            self.least.append([sec, says])
            while len(self.least) > AIR_FIT:
                self.least.popleft()
        self.at = min(s for _, s in self.least)
        return self.at


class AirPlayer(PartyPlayer):
    """A phone's sound, as it comes (feed), through this one's speaker: each sample when the phone's clock says it's
    due. Party mode's player, handed its sound: no FFmpeg. As loud as Pietato's own volume and the phone's make it."""
    rate = AIR_RATE

    def __init__(self, device="", volume=80, gain=1.0, on_beat=None, on_sound=None, on_band=None):
        self.stretch = None                            # which of the phone's stretches of sound it's on (feed)
        self.own, self.gain = volume, gain
        self.lent = self.still = self.held = False
        super().__init__("", time.monotonic() + 3600.0, device=device, volume=volume * gain, on_beat=on_beat,
                         on_sound=on_sound, on_band=on_band)   # (silent till something comes)

    def decoder(self, pre, you):
        return None

    def set_volume(self, v):
        self.own = max(0, min(100, v))
        self.volume = self.own * self.gain

    def set_gain(self, gain):
        """How loud the phone has it (0 to 1)."""
        self.gain = gain
        self.volume = self.own * gain

    def rest(self, on):
        """The sound card lent to something else (the intercom, the Bot's voice), then back: it plays on wherever the
        phone's got to."""
        self.lent = on
        super().rest(self.lent or self.still)

    def dry(self, on):
        """Nothing's come for a while (paused): the sound card let go of till something does."""
        if on != self.still:
            self.still = on
            super().rest(self.lent or on)

    def feed(self, data, stretch, first, at):
        """Some of it (s16le stereo), the first of it numbered first in its stretch, whose own first is due at at. A
        new stretch (a song after a pause, or a skip): what's left of the one before is let go of."""
        with self.lock:
            if stretch != self.stretch:
                self.stretch = stretch
                self.pcm.clear()
                self.next, self.x, self.drift, self.trim, self.landing = first, 0.0, None, 1.0, False
                self.off_since = self.until = self.xfade = self.done_at = None
                self.stop_at = (at, 0) if self.held else None
                self.played, self.fade, self.snap = 0, 0, False
            self.anchor = (at, 0)
            self.pcm += data
            over = len(self.pcm) // FRAME - int(AIR_KEEP * self.rate)
            if over > 0:                               # (it's silent here a while: what's past is let go of)
                del self.pcm[:over * FRAME]
                self.next += over
        self.dry(False)

    def hush(self):
        """The phone's paused it, or skipped: silent, as soon as can be."""
        self.pause_at(self.clock() + AIR_FADE_IN)

    def hold(self, on):
        """Silent here though the phone plays on; or heard again, wherever it's got to."""
        self.held = on
        if on:
            self.hush()
            return
        with self.lock:
            self.stop_at = None


class AirBars:
    """What a phone plays, as Now playing's bars (ear.py's Looks): fed as it's played, each look kept for when it's
    heard. As they'd be at full volume, whatever the volume."""

    def __init__(self):
        self.shape = Looks(AIR_RATE)                   # (its look(): some sound, as bars)
        self.tail = np.zeros(0, dtype=np.float32)
        self.due = 0.0
        self.kept = collections.deque(maxlen=BARS_KEPT)
        self.lock = threading.Lock()

    def feed(self, pcm, t, gain):
        """(The player's thread.) Some of it, its first sample heard at t."""
        a = np.frombuffer(pcm, dtype="<i2").reshape(-1, 2).sum(axis=1, dtype=np.float32)
        self.tail = np.concatenate((self.tail, a / gain if gain >= 0.01 else a * 0.0))[-BARS_WIN:]
        end = t + len(a) / AIR_RATE
        if len(self.tail) < BARS_WIN or 0 <= self.due - end < 1.0:
            return
        self.due = end + BARS_EVERY
        look = self.shape.look(self.tail)
        with self.lock:
            self.kept.append((end, look))

    def levels(self, now):
        """The bars now, or None: there's nothing to show."""
        with self.lock:
            for when, look in reversed(self.kept):
                if when <= now + 1e-6:
                    return look if now - when <= BARS_OLD else None
        return None


# ---- talking to the phone --------------------------------------------------------------------------------------------
def air_tell(ip, port, remote, what, timeout=AIR_ASK):
    """The phone told something, as Apple's remotes do (pause, play, playpause, nextitem, previtem): True when it
    says it's done."""
    ways = [""]
    if ":" in ip and "%" not in ip and ip.lower().startswith("fe80"):   # (an address good only on its own network
        ways = [f"%{name}" for _, name in socket.if_nameindex() if name != "lo"]   # card: whichever it's on)
    for way in ways:
        conn = http.client.HTTPConnection(ip + way, port, timeout=timeout)
        try:
            conn.request("GET", f"/ctrl-int/1/{what}", headers={"Host": "starlight.local.", "Active-Remote": remote})
            return conn.getresponse().status in (200, 204)
        except (OSError, http.client.HTTPException, ValueError):
            continue
        finally:
            conn.close()
    return False


class Receiver:
    """Shairport Sync, run for this Pietato by name, for as long as AirPlay's on. Its threads keep what a phone plays
    here now (on: one's playing here, or was a moment ago; who, title, artist, album, cover, length, gain; stretch: a
    number, one more each time its sound begins), and hand its sound to the player there is (attach). changed(): called
    when any of that is new (the main loop's woken to look)."""

    def __init__(self, name, changed=None, clock=time.monotonic, popen=subprocess.Popen, folder=AIR_DIR):
        self.name, self.changed, self.clock, self.popen, self.folder = name, changed or (lambda: None), clock, popen, \
            folder
        self.lock = threading.Lock()
        self.closed = False
        self.proc = None
        self.problem = ""                              # why it isn't running, when it should be
        self.said = collections.deque(maxlen=8)        # the last it said was wrong
        self.player = None
        self.gain = 1.0
        self.stretch = 0
        self.forget()
        threading.Thread(target=self.run, daemon=True, name="airplay").start()

    def forget(self):
        """Nobody's playing here."""
        self.on = False
        self.waiting, self.fit = True, None            # (nothing of the next stretch yet)
        self.count, self.kept, self.part = 0, bytearray(), b""
        self.deaf, self.last = 0.0, -1e9               # (till when what comes is from before a pause; when any came)
        self.who = self.title = self.artist = self.album = ""
        self.cover, self.cover_n, self.words_n = b"", 0, 0   # (its cover; how many covers, songs there have been)
        self.length = self.from_t = None               # how long the song is; when its start was, or would have been,
        self.held_at = None                            #  heard; how far in it's paused
        self.progress = None
        self.ip, self.remote, self.dacp = "", "", 0

    # -- running it --------------------------------------------------------------------------------------------------
    def start(self):
        """Shairport Sync, started: (it, its pipe to read), or None (why's in problem)."""
        pre, who = air_as()
        pipe = os.path.join(self.folder, "said")
        conf = os.path.join(self.folder, "conf")
        try:
            os.makedirs(self.folder, mode=0o755, exist_ok=True)
            with open(conf + ".new", "w") as f:
                f.write(air_conf(self.name, pipe))
            os.replace(conf + ".new", conf)
            if os.path.lexists(pipe) and not stat.S_ISFIFO(os.lstat(pipe).st_mode):
                os.unlink(pipe)
            if not os.path.exists(pipe):
                os.mkfifo(pipe, 0o600)
            if who is not None:
                os.chown(pipe, *who)
            meta = os.open(pipe, os.O_RDWR | os.O_NONBLOCK)   # (to read; and held open to write, so it never ends)
        except OSError as ex:
            self.problem = str(ex)
            return None
        try:
            p = self.popen(pre + ["nice", "-n", "5", AIR_NAME, "-c", conf, "-u"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0, cwd="/")
        except OSError as ex:
            os.close(meta)
            self.problem = str(ex)
            return None
        self.problem = ""
        return p, meta

    def run(self):
        tries = 0
        while not self.closed:
            began, got = self.clock(), None
            try:
                why = air_net()
                if why:
                    self.problem = why
                else:
                    got = self.start()
                if got is not None:
                    self.proc, meta = got
                    for job, args in ((self.errors, (self.proc,)), (self.listen, (self.proc, meta))):
                        threading.Thread(target=job, args=args, daemon=True, name="airplay-said").start()
                    self.sound(self.proc)              # (till it stops)
            except Exception as ex:                    # (never the thread's end)
                print(f"airplay: {ex!r}", flush=True)
            if got is not None:
                self.stop_it(self.proc)
            self.gone()
            if self.closed:
                break
            tries = 0 if self.clock() - began > AIR_LASTED else tries + 1
            self.problem = self.problem or " | ".join(self.said) or "Shairport Sync stopped"
            print(f"airplay: stopped ({self.problem[:300]})", flush=True)
            end = self.clock() + AIR_AGAIN[min(tries, len(AIR_AGAIN)) - 1 if tries else 0]
            while self.clock() < end and not self.closed:
                time.sleep(0.2)

    @staticmethod
    def stop_it(p):
        try:
            p.terminate()
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        except OSError:
            pass

    def close(self):
        self.closed = True
        p = self.proc
        if p is not None and p.poll() is None:
            threading.Thread(target=self.stop_it, args=(p,), daemon=True, name="airplay-stop").start()

    def errors(self, p):
        for line in p.stderr or ():
            text = line.decode("utf-8", "replace").strip()
            if text:
                self.said.append(text[:200])

    def gone(self):
        """It's stopped, or its phone's gone: nobody's playing here."""
        with self.lock:
            player = self.player
            self.forget()
        if player is not None:
            player.hush()
        self.changed()

    # -- the sound ---------------------------------------------------------------------------------------------------
    def sound(self, p):
        fd = p.stdout.fileno()
        while not self.closed:
            data = os.read(fd, 1 << 16)
            if not data:
                break
            self.heard(data, self.clock())
            time.sleep(AIR_READ)                       # (a few of the phone's packets at a time, not each by itself)

    def heard(self, data, t):
        """Some of the sound, just come (t)."""
        new = False
        with self.lock:
            data = self.part + data
            whole = len(data) // FRAME * FRAME
            data, self.part = data[:whole], data[whole:]
            if t < self.deaf or not self.on:           # (from before the pause, or the last one's end)
                return
            if not self.waiting:
                at = self.fit.add(t, max(0, self.count + len(data) // FRAME - AIR_PACKET))
                if at is None:                         # (begun again, before it's been said that it stopped)
                    self.waiting = True
            if self.waiting:
                a = np.frombuffer(data, dtype="<i2")   # (the silence it begins with, or as good as: left out)
                loud = np.flatnonzero((a > AIR_SILENT) | (a < -AIR_SILENT))
                if not len(loud):
                    return
                data = data[int(loud[0]) // 2 * FRAME:]
                self.waiting, self.fit, self.count, self.kept = False, Fit(), 0, bytearray()
                self.stretch += 1
                new = True
                at = self.fit.add(t, max(0, len(data) // FRAME - AIR_PACKET))
            first, self.count, self.last = self.count, self.count + len(data) // FRAME, t
            self.kept += data
            most = int(AIR_KEEP * AIR_RATE) * FRAME
            if len(self.kept) > most:
                del self.kept[:len(self.kept) - most]
            if self.player is not None:
                self.player.feed(data, self.stretch, first, at)
            if new and self.held_at is not None:       # (played on: from where it was)
                self.from_t, self.held_at = at - self.held_at, None
        if new:
            self.changed()

    def attach(self, player):
        """This player has it from now (what's not been heard yet first), or none (None)."""
        with self.lock:
            self.player = player
            if player is not None:
                player.set_gain(self.gain)
                if not self.waiting and self.kept:
                    player.feed(bytes(self.kept), self.stretch, self.count - len(self.kept) // FRAME, self.fit.at)

    def coming(self, now=None):
        """Its sound's coming now (not paused, not dried up)."""
        now = self.clock() if now is None else now
        return self.on and not self.waiting and now - self.last < AIR_DRY

    # -- what's said of it ---------------------------------------------------------------------------------------------
    def listen(self, p, meta):
        """What it says, from its pipe, for as long as it runs."""
        buf, seen = bytearray(), 0
        try:
            while p.poll() is None and not self.closed:
                if not select.select([meta], [], [], 1.0)[0] or p.poll() is not None or self.closed:
                    continue                           # (nothing; or it's another's, started since: that one's to read)
                try:
                    buf += os.read(meta, 1 << 16)
                except BlockingIOError:
                    continue
                while True:
                    end = buf.find(b"</item>", max(0, seen - 8))
                    if end < 0:
                        seen = len(buf)
                        break
                    item, seen = bytes(buf[:end]), 0
                    del buf[:end + 7]
                    self.item(item)
                if len(buf) > AIR_ITEM:                # (nothing it says is this long)
                    buf.clear()
                    seen = 0
        finally:
            os.close(meta)

    def item(self, raw):
        m = AIR_SAYS.search(raw)
        if m is None:
            return
        kind, code = (bytes.fromhex(m[k].decode()).decode("latin-1") for k in (1, 2))
        d = AIR_DATA.search(raw)
        try:
            data = base64.b64decode(d[1]) if d else b""
        except ValueError:
            data = b""
        try:
            self.says(kind, code, data, self.clock())
        except Exception as ex:                        # (never the end of listening to it)
            print(f"airplay: {code}: {ex!r}", flush=True)

    def says(self, kind, code, data, t):
        """One thing it says: kind "ssnc" is Shairport Sync's own, "core" the phone's of the song."""
        def text(most=200):
            return clean_name(data.decode("utf-8", "replace"), most)
        if kind == "core":
            if code in ("minm", "asar", "asal"):
                with self.lock:
                    setattr(self, {"minm": "title", "asar": "artist", "asal": "album"}[code], text())
            return
        if kind != "ssnc":
            return
        if code == "pbeg":                             # (a phone's about to play here)
            self.on = True
            self.changed()
        elif code == "pend":
            self.gone()
        elif code == "pfls":
            self.flushed(t)
        elif code == "mdst":                           # (the next song's words: none of the last one's)
            with self.lock:
                self.title = self.artist = self.album = ""
        elif code == "mden":
            self.words_n += 1
            self.changed()
        elif code == "PICT":
            with self.lock:
                self.cover, self.cover_n = data if len(data) <= AIR_COVER else b"", self.cover_n + 1
            self.changed()
        elif code == "prgr":
            self.how_far(data.decode("ascii", "replace"), t)
        elif code == "pvol":
            self.how_loud(data.decode("ascii", "replace"))
        elif code == "snam":
            self.who = text(60)
        elif code == "clip":
            self.ip = data.decode("ascii", "replace").strip()[:80]
        elif code == "acre":
            self.remote = data.decode("ascii", "replace").strip()[:40]
        elif code == "dapo":
            port = data.decode("ascii", "replace").strip()
            self.dacp = int(port) if port.isdigit() and 0 < int(port) < 65536 else 0

    def flushed(self, t):
        """The phone's paused it, or gone somewhere else in it: what's here of it isn't to be heard."""
        with self.lock:
            player, was = self.player, not self.waiting
            self.waiting, self.deaf = True, t + AIR_DEAF
            self.kept, self.part = bytearray(), b""
            if was and self.from_t is not None:
                self.held_at = max(0.0, t - self.from_t)
        if was and player is not None:
            player.hush()
        if was:
            self.changed()

    def how_far(self, said, t):
        """How far in the song it is: "start/now/end", each a count of samples; now is what's being sent, heard a
        couple of seconds on (as late as it's sent before: AIR_LEAD, and what Shairport Sync has waiting)."""
        try:
            start, now, end = (int(x) for x in said.split("/"))
        except ValueError:
            return
        done, whole = ((x - start) % (1 << 32) / AIR_RATE for x in (now, end))
        if done > 86400 or whole > 86400:
            return
        with self.lock:
            self.length = whole if whole > 0 else None
            if self.waiting:                           # (it's about to begin there: heard as its sound is)
                self.held_at = done
                self.from_t = t - done
            else:
                self.held_at, self.from_t = None, t + 2.0 - done
        self.changed()

    def position(self, now=None):
        """Seconds into the song what's heard now is, or None: the phone's not said."""
        now = self.clock() if now is None else now
        with self.lock:
            if self.held_at is not None:
                at = self.held_at
            elif self.from_t is not None:
                at = now - self.from_t
            else:
                return None
            return max(0.0, min(at, self.length) if self.length else at)

    def how_loud(self, said):
        """The phone's volume: 0 at its loudest to -30 (decibels, as Apple's own speakers take it), or -144: silent."""
        try:
            v = float(said.split(",")[0])
        except ValueError:
            return
        gain = 0.0 if v <= -100 else 10 ** (max(-60.0, min(0.0, v)) / 20)
        with self.lock:
            self.gain, player = gain, self.player
        if player is not None:
            player.set_gain(gain)

    # -- telling the phone ---------------------------------------------------------------------------------------------
    def tell(self, what, done=None):
        """The phone told to pause, play, or skip (air_tell), on a thread of its own; done(whether it did as told)."""
        ip, port, remote = self.ip, self.dacp, self.remote

        def ask():
            ok = bool(ip and port and remote) and air_tell(ip, port, remote, what)
            if done is not None:
                done(ok)
        threading.Thread(target=ask, daemon=True, name="airplay-tell").start()
