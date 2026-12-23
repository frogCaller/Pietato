"""The walkie-talkie (Home > Walkie-talkie: screens/walkie.py has its page): what you say into one Pietato's microphone
comes out of your others' speakers as you say it; or you type it, and the bot's voice reads it on them.

What's said (Talk) is kept from its first word till they've all heard it. Each of the others is asked to listen (POST
/api/walkie: this one's port, and a key of its own), and comes for it here (Exchange), from the start however late it
is: so nothing's lost while it puts what it was playing on hold, or while it's still hearing somebody else. There
(Hearing), a chirp goes first (somebody's talking: and a TV that takes a moment to wake up its sound misses that, not
the first word), then what's said, half a second or so after it was.

A microphone's sound is made fit for a room on its way (Voiced): the rumble under it out, as loud whichever microphone
it is, its hiss down between words. What's typed is made into speech here (voice.py's Piper), so the others needn't
have a voice of their own; with none here, the words go, and each of the others that has a voice reads them itself.

Two Pietatos in one room would go round and round: what comes out of the one goes into the other's microphone, and out
again. So the one that's talking listens for the others (Echo): for their chirp, and for its own words, heard again a
moment after. Then they're told to wait: they play it once you've let go of the button."""
import fcntl
import os
import secrets
import select
import socket
import struct
import subprocess
import tempfile
import threading
import time

import numpy as np

WALKIE_PORT = 5447           # where the others come for what's said here (TCP; any that's free, when it's taken)
WALKIE_HOST = ""             # ...at every address of this one's (the tests' Pietatos share a machine: each at its own)
WALKIE_RATE = 16000          # samples a second of a microphone's sound: plenty for a voice (16 bits, one channel)
WALKIE_FRAME = 320           # ...at a time: 20 ms (sent two at a time)
WALKIE_MOST = 60.0           # seconds of one talk, at most
WALKIE_TAIL = 0.2            # ...and after the button's let go: the end of the last word
WALKIE_DEAF = (1.5, 6 / 32768)   # seconds, and how loud: nothing louder than that by then, and the microphone's silent
WALKIE_JOIN = 6.0            # seconds one has to come for it, and to be told what it is
WALKIE_STUCK = 8.0           # ...and to take what it's sent: else it's gone
WALKIE_PAUSE = 100.0         # seconds the next of it's waited for (a slow Pi's voice takes its time over a sentence)
WALKIE_LONGEST = 180.0       # ...and of sound that's taken from another, at most
WALKIE_KEPT = 120.0          # seconds it's kept once it's all said, for one that's still to hear it
WALKIE_PIECE = 4096          # bytes sent at a time, at most
WALKIE_OUT = (120000, 30000)   # aplay's buffer and its period, in microseconds: short, so it's heard soon
WALKIE_DRY = 0.06            # seconds what's next is waited for, when it hasn't come yet: then as much silence instead
WALKIE_OPENS = 5             # times a speaker that won't open is tried
WALKIE_FREE = 4.0            # ...seconds what has the sound card gets to let go of it
CHIRP_SECS, CHIRP_LOW, CHIRP_HIGH = 0.36, 1500.0, 6500.0   # the chirp before it: how long, from and to (Hz)
CHIRP_GAP = 0.3              # ...and a moment's quiet after: for a word that they're in earshot (Echo) to come
CHIRP_LOOKED = 1.5           # seconds the one that's talking listens for it, from when one of them says it hears
F_PIPE_SIZE = getattr(fcntl, "F_SETPIPE_SZ", 1031)


def walkie_frame(kind, data=b""):
    """A piece of what's sent: what kind (S: sound; W: wait till it's over; E: that's all), how long, and it."""
    return kind + struct.pack(">H", len(data)) + data


def walkie_chirp(rate):
    """The chirp before what's said, as a walkie-talkie has (samples from -1 to 1): a third of a second, rising. The
    one that's talking listens for it (Echo): so it's one that nothing else sounds like."""
    t = np.arange(int(CHIRP_SECS * rate)) / rate
    turns = CHIRP_LOW * t + (CHIRP_HIGH - CHIRP_LOW) / (2 * CHIRP_SECS) * t * t
    ends = np.minimum(1, np.minimum(t / 0.02, (CHIRP_SECS - t) / 0.05))
    return (np.sin(2 * np.pi * turns) * ends * 0.2).astype(np.float32)


def walkie_env():
    """What aplay and arecord are started with: what they say is read here, so in English."""
    return dict(os.environ, LC_ALL="C")


def why_stopped(f):
    """Why aplay or arecord stopped, as it said (its stderr, kept in f): its own line of it ("aplay: ..."; a list of
    what it asked of the card can come after that), else the last of what's there, or ""."""
    try:
        f.seek(0)
        lines = [ln.strip() for ln in f.read().decode("utf-8", "replace").splitlines() if ln.strip()]
    except (OSError, ValueError):
        return ""
    own = [ln for ln in lines if ln.startswith(("aplay: ", "arecord: "))]
    return (own or lines or [""])[-1][-160:]


# ---- what's said here ------------------------------------------------------------------------------------------------
class Talk:
    """One thing said here, for the others: its sound so far, from its first word (16 bits, one channel, rate samples
    a second), what it says if it was typed, and how each of the others is getting on with it."""

    def __init__(self, rate=WALKIE_RATE, text="", wait=False, on_change=None):
        self.rate, self.text = rate, text
        self.read = False                              # only its words: there's no voice here to read them
        self.wait = wait                               # they play it once it's all been said (one's in earshot: Echo)
        self.cond = threading.Condition()
        self.sound = bytearray()
        self.over = False                              # (that's all of it)
        self.over_at = None
        self.why = ""                                  # why there's no more of it, when it went wrong
        self.others = {}                               # an address -> {"name", "state", "why"}: asked, queued (it's
                                                       # hearing another first), hearing, heard, no (and why)
        self.level = 0.0                               # how loud it is just now, 0 to 1 (its page's meter)
        self.heard_at = -1e9                           # when one of them last said it's hearing it
        self.on_change = on_change or (lambda: None)

    def secs(self):
        return len(self.sound) / 2 / self.rate

    def asks(self, key, port):
        """What each of the others is asked (POST /api/walkie), with its key, and the port to come to."""
        return {"kind": "start", "key": key, "port": port, "rate": self.rate, "text": self.text, "read": self.read}

    def add(self, pcm):
        with self.cond:
            if not self.over:
                self.sound += pcm
                self.cond.notify_all()

    def end(self, why=""):
        with self.cond:
            if self.over:
                return
            self.over, self.over_at, self.why, self.level = True, time.monotonic(), why, 0.0
            self.cond.notify_all()
        self.changed()

    def hold(self):
        """They're to wait till it's all been said, from now."""
        with self.cond:
            self.wait = True
            self.cond.notify_all()
        self.changed()

    def mark(self, url, state, why=""):
        """How one of the others is getting on with it."""
        o = self.others.get(url)
        if o is not None and (o["state"], o["why"]) != (state, why) and o["state"] not in ("heard", "no"):
            o["state"], o["why"] = state, why
            if state == "hearing":
                self.heard_at = time.monotonic()
            self.changed()

    def waiting_for(self):
        """The ones that said they'd hear it and haven't heard the end of it yet."""
        return [o for o in self.others.values() if o["state"] in ("asked", "queued", "hearing")]

    def done(self, now):
        """All said, and heard by whoever's going to (or kept long enough for them)."""
        return self.over and (not self.waiting_for() or now - self.over_at > WALKIE_KEPT)

    def forget(self):
        """They've all heard it: its sound's let go of (up to 2 MB of it: a lot, on a Pi Zero)."""
        with self.cond:
            self.sound = bytearray()

    def changed(self):
        try:
            self.on_change()
        except Exception as ex:                        # (its threads go on, whatever happens)
            print(f"walkie-talkie: {ex!r}", flush=True)

    def send_to(self, conn, url):
        """(A thread for each of the others.) All of it sent to the one that's come for it, as it's said; what it says
        back (hearing; done; no, and why), marked."""
        conn.settimeout(WALKIE_STUCK)
        at, waits, said = 0, False, b""
        while True:
            with self.cond:
                if at >= len(self.sound) and not self.over and waits == self.wait:
                    self.cond.wait(0.25)               # (a look now and then at what it says)
                piece, wait = bytes(self.sound[at:at + WALKIE_PIECE]), self.wait
                over = self.over and at + len(piece) >= len(self.sound)
            if wait and not waits:
                waits = True
                conn.sendall(walkie_frame(b"W"))
            if piece:
                conn.sendall(walkie_frame(b"S", piece))
                at += len(piece)
            said = self.hear_back(conn, url, said, 0.0)
            if said is None:                           # (it's gone)
                return
            if over:
                break
        conn.sendall(walkie_frame(b"E"))
        end = time.monotonic() + WALKIE_KEPT
        while said is not None and self.others[url]["state"] in ("asked", "queued", "hearing") \
                and time.monotonic() < end:
            said = self.hear_back(conn, url, said, 0.5)

    def hear_back(self, conn, url, said, wait):
        """What the one hearing it says of it, a line at a time: what's left of a line, or None once it's gone."""
        if not select.select([conn], [], [], wait)[0]:
            return said
        data = conn.recv(200)
        if not data:
            self.mark(url, "no", "It stopped listening")
            return None
        *lines, said = (said + data).split(b"\n")
        for line in lines:
            word, _, why = line.decode("utf-8", "replace").partition(" ")
            if word in ("hearing", "queued"):
                self.mark(url, word)
            elif word == "done":
                self.mark(url, "heard")
            elif word == "no":
                self.mark(url, "no", why[:120])
        return said[-200:]


class Exchange:
    """Where the others come for what's said here: a port, open from the first talk on. Each brings the key it was asked
    with: that says which talk it's come for, and which of them it is."""

    def __init__(self, port=None):
        self.want = WALKIE_PORT if port is None else port
        self.lock = threading.Lock()
        self.sock = None
        self.keys = {}                                 # a key -> (its talk, the address of the one it was given to)

    def port(self):
        """The port it's at, opened if it isn't yet (OSError: it can't be)."""
        with self.lock:
            if self.sock is None:
                for port in (self.want, 0):
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    try:
                        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                        s.bind((WALKIE_HOST, port))
                        s.listen(16)
                    except OSError:
                        s.close()
                        if not port:
                            raise
                        continue
                    break
                self.sock = s
                threading.Thread(target=self.serve, args=(s,), daemon=True, name="walkie-serve").start()
            return self.sock.getsockname()[1]

    def key_for(self, talk, url):
        """A key for one of the others to come for a talk with."""
        key = secrets.token_urlsafe(18)
        with self.lock:
            self.keys[key] = (talk, url)
        return key

    def forget(self, talk):
        """That one's been heard: no key opens it any more."""
        with self.lock:
            self.keys = {k: v for k, v in self.keys.items() if v[0] is not talk}
        talk.forget()

    def serve(self, sock):
        while self.sock is sock:
            try:
                conn, _ = sock.accept()
            except OSError:
                if self.sock is not sock:
                    break
                time.sleep(0.05)
                continue
            threading.Thread(target=self.meet, args=(conn,), daemon=True, name="walkie-talk").start()

    def meet(self, conn):
        """One's come: its key read (a line, soon, or it's let go of), and it's sent its talk."""
        got = None
        try:
            with conn:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                conn.settimeout(WALKIE_JOIN)
                line = b""
                while not line.endswith(b"\n") and len(line) < 100:
                    data = conn.recv(100 - len(line))
                    if not data:
                        return
                    line += data
                with self.lock:
                    got = self.keys.pop(line.decode("ascii", "replace").strip(), None)
                if got is not None:
                    got[0].send_to(conn, got[1])
        except (OSError, ValueError) as ex:
            if got is not None:
                got[0].mark(got[1], "no", "It stopped listening")
                print(f"walkie-talkie: {got[0].others[got[1]]['name']} stopped listening ({ex})", flush=True)

    def close(self):
        with self.lock:
            s, self.sock, self.keys = self.sock, None, {}
        if s is not None:
            try:
                s.shutdown(socket.SHUT_RDWR)           # (its accept, let go of)
            except OSError:
                pass
            s.close()


# ---- a microphone's sound, made fit for a room -----------------------------------------------------------------------
class Voiced:
    """A microphone's sound, a frame at a time (samples from -1 to 1), out again a frame later: the rumble under a voice
    taken out (a fan, the mains, a hand on the case), as loud whichever microphone it is and however far from it you
    are, its hiss turned down between words, and the loudest of it rounded off rather than left to crackle."""
    LOUD, MOST = 0.3, 100.0      # how loud the loudest of a voice is made (its RMS); turned up this many times at most
    HISS = 0.02                  # ...and not so far that the room is louder than this
    OVER, LEAST = 2.8, 0.0008    # it's a voice this many times louder than the room, and at least so loud
    UP = 1.19                    # turned up no quicker than this a frame (1.5 dB); down, at once
    SHUT = 0.12                  # what's between words, turned down to this much of it
    KNEE = 0.75                  # louder than this, it's rounded off

    def __init__(self, rate=WALKIE_RATE):
        n = 224                                        # (all of it, less what a windowed sinc lets by below 120 Hz)
        k = np.arange(-n, n + 1)
        low = np.sinc(2 * 120.0 / rate * k) * np.hanning(2 * n + 3)[1:-1]
        self.taps = (-low / low.sum()).astype(np.float32)
        self.taps[n] += 1.0
        self.before = np.zeros(2 * n, dtype=np.float32)
        self.next = None                               # the frame that goes out next (turned down in time for the one
        self.room = self.top = None                    # after). How loud the room is; and the loudest of the voice
        self.gain, self.open, self.was = 5.0, 0.0, 0.0
        self.level = 0.0

    def __call__(self, x):
        seen = np.concatenate((self.before, x.astype(np.float32)))
        self.before = seen[len(seen) - len(self.before):]
        new = np.convolve(seen, self.taps, "valid")
        y, self.next = np.zeros_like(new) if self.next is None else self.next, new
        loud = float(np.sqrt(np.mean(new * new))) + 1e-7
        self.room = loud if self.room is None else min(loud, self.room * 1.012)   # (quieter: at once; louder: slowly)
        voice = loud > max(self.room * self.OVER, self.LEAST)
        if voice:                                      # (its loudest: up as quick as it gets louder, near enough, so
            self.top = loud if self.top is None else \
                min(self.top * 2, loud) if loud > self.top else self.top * 0.991   # a knock isn't taken for it; and
            want = max(0.3, min(self.MOST, self.HISS / self.room, self.LOUD / self.top))   # down 4 dB a second)
            self.gain = min(want, self.gain * self.UP)
        self.open += (1.0 - self.open) * 0.6 if voice else -self.open * 0.06
        now = self.gain * (self.SHUT + (1 - self.SHUT) * self.open)
        y = y * np.linspace(self.was, now, len(y), dtype=np.float32)
        self.was = now
        over = np.abs(y) > self.KNEE
        if over.any():
            k = 1 - self.KNEE
            y[over] = np.sign(y[over]) * (self.KNEE + k * np.tanh((np.abs(y[over]) - self.KNEE) / k))
        self.level = float(np.sqrt(np.mean(y * y)))
        return y


class Echo:
    """Whether one of the others is in earshot of this microphone, two ways. Its chirp, heard here: at once, before a
    word's come out of it. And, for one whose chirp wasn't heard (a TV that takes a moment to wake up its sound), what
    was said here a moment ago, heard here again: a second or two of it, each stretch held against what was said in the
    seconds before, and what's found added up: an echo comes back as late each time, and chance doesn't."""
    CHIRP = 9.6                  # how far the chirp has to stand out from everything else that's heard
    LONG, LEAST, MOST = 0.4, 0.12, 2.6   # seconds of a stretch, and after it was said, from and to
    KEEP = 0.9                   # of what's been found so far, at each stretch after
    LIKE, FEW = 0.3, 6           # how like what was said it has to be (1: the same sound), after this many at least

    def __init__(self, rate=WALKIE_RATE):
        chirp = walkie_chirp(rate)
        self.raw = np.zeros(len(chirp) + int(0.15 * rate), dtype=np.float32)   # the last that's been heard
        self.size = 1 << (len(self.raw) + len(chirp)).bit_length()
        hz = np.arange(self.size // 2 + 1) * rate / self.size
        self.chirp = np.conj(np.fft.rfft(chirp, self.size)) * ((hz > 2000) & (hz < CHIRP_HIGH * 0.98))
        self.small = rate // 4                         # (the rest at a quarter of the rate: quick on a Pi Zero)
        self.w, least, most = (int(t * self.small) for t in (self.LONG, self.LEAST, self.MOST))
        self.late = most - least + 1                   # how many moments it could come back after
        self.said = np.zeros(self.w + most, dtype=np.float32)   # what's been said lately, the last of it at its end
        self.new, self.last = [], 0.0
        self.found, self.all, self.n = np.zeros(self.late), 0.0, 0

    def hear(self, x):
        """What the microphone's just heard."""
        self.raw = np.concatenate((self.raw[len(x):], x))

    def chirped(self):
        """The chirp's in what it heard last."""
        both = np.fft.rfft(self.raw, self.size) * self.chirp
        both /= np.abs(both) + 1e-9                    # (each pitch as much as the next: so a voice's don't hide it)
        at = np.abs(np.fft.irfft(both, self.size))[:len(self.raw)]
        return float(at.max()) > self.CHIRP * float(np.sqrt(np.mean(at * at)) + 1e-12)

    def say(self, y):
        """What's just been sent. True: it's an echo of what was sent before (looked for at each stretch)."""
        y = y[:len(y) // 4 * 4].reshape(-1, 4).mean(axis=1)
        flat = y - 0.9 * np.concatenate(([self.last], y[:-1]))   # (its low notes don't drown the rest)
        self.last = float(y[-1])
        self.new.append(flat)
        if sum(map(len, self.new)) < self.w:
            return False
        new = np.concatenate(self.new)[-self.w:]
        self.new = []
        self.said = np.concatenate((self.said[self.w:], new)).astype(np.float32)
        past = self.said[:self.w + self.late - 1].astype(np.float64)
        size = 1 << (len(past) + self.w).bit_length()
        like = np.fft.irfft(np.fft.rfft(past, size) * np.conj(np.fft.rfft(new, size)), size)[:self.late]
        sums = np.concatenate(([0.0], np.cumsum(past * past)))
        self.found = self.found * self.KEEP + like
        self.all = self.all * self.KEEP + np.sqrt(np.dot(new, new) * (sums[self.w:] - sums[:-self.w])) + 1e-3
        self.n += 1
        most = float((np.abs(self.found) / np.maximum(self.all, 0.02 * self.w)).max())
        return self.n >= self.FEW and most > self.LIKE


class Mic(threading.Thread):
    """The microphone, into a talk, till stop(): arecord, a moment at a time, each made fit for a room (Voiced), and
    listened to for one of the others (Echo) while they hear it as it's said (near: how it was heard here). loudest: the
    loudest it's heard yet."""

    def __init__(self, talk, device, channels=1):
        super().__init__(daemon=True, name="walkie-mic")
        self.talk, self.device, self.channels = talk, device, channels
        self.stop_at = None
        self.near, self.loudest = "", 0.0
        self.start()

    def silent(self):
        """Nothing's coming from it: it's switched off, say, or turned all the way down."""
        return self.talk.secs() >= WALKIE_DEAF[0] and self.loudest < WALKIE_DEAF[1]

    def stop(self):
        if self.stop_at is None:
            self.stop_at = time.monotonic() + WALKIE_TAIL

    def run(self):
        quick, some = True, False
        for n in range(8):
            why, some = self.listen(quick)
            if some or self.stop_at is not None:
                break
            if "busy" in why.lower():                  # (what had it is still letting go of it: the Bot's ears, say)
                time.sleep(0.2)
            elif quick:
                quick = False                          # (one that won't be read a moment at a time: as arecord has it)
            else:
                break
        if self.stop_at is not None or self.talk.secs() >= WALKIE_MOST:
            why = ""
        self.talk.end(why and ("The microphone stopped" if some else f"The microphone didn't answer ({why})"))

    def listen(self, quick):
        cmd = ["arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(WALKIE_RATE), "-c", str(self.channels)]
        if quick:
            cmd += ["--period-time=40000", "--buffer-time=240000"]
        if self.device:
            cmd += ["-D", self.device]
        size, some, began = WALKIE_FRAME * 2 * self.channels, False, time.monotonic()
        voiced, echo, looks, buf = Voiced(), Echo(), 0, b""
        with tempfile.TemporaryFile() as err:
            try:
                p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err, bufsize=0,
                                     env=walkie_env())
            except OSError as ex:
                return f"arecord: {ex.strerror or ex}", False
            fd = p.stdout.fileno()
            try:
                while True:
                    now = time.monotonic()
                    if (self.stop_at is not None and now >= self.stop_at) or self.talk.secs() >= WALKIE_MOST:
                        break
                    if not select.select([fd], [], [], 0.1)[0]:
                        if not some and now - began > WALKIE_STUCK:
                            break
                        continue
                    data = os.read(fd, 65536)
                    if not data:                       # (it's stopped: taken out, or it wouldn't open)
                        break
                    buf, some, out = buf + data, True, []
                    while len(buf) >= size:
                        x = np.frombuffer(buf[:size], dtype="<i2").astype(np.float32) / 32768.0
                        buf = buf[size:]
                        if self.channels > 1:          # (which of them the microphone's on: all of them together)
                            x = np.clip(x.reshape(-1, self.channels).sum(axis=1), -1, 1)
                        self.loudest = max(self.loudest, float(np.abs(x).max()))
                        y = voiced(x)
                        out.append((y * 32767).astype("<i2").tobytes())
                        self.talk.level = min(1.0, voiced.level * 4)
                        if self.talk.wait:             # (they're waiting for the end of it already)
                            continue
                        looks += 1
                        echo.hear(x)
                        near = "its chirp" if looks % 5 == 0 and time.monotonic() - self.talk.heard_at < CHIRP_LOOKED \
                            and echo.chirped() else "an echo" if echo.say(y) else ""
                        if near:
                            self.near = near
                            print(f"walkie-talkie: one of the others is in earshot ({near}): they'll play it once "
                                  "you've let go", flush=True)
                            self.talk.hold()
                    self.talk.add(b"".join(out))
            finally:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(1)
                    except subprocess.TimeoutExpired:
                        p.kill()
                        p.wait()
                p.stdout.close()
            return why_stopped(err) or "nothing came from it", some


# ---- what's said on another, heard here ------------------------------------------------------------------------------
class Hearing:
    """Something said on another of yours, heard here: fetched from it as it's said (start), and played (begin), each on
    a thread of its own. busy: the speaker's something else's, so it waits for that to be put on hold (go set: it's
    tried again). read: only its words are coming, for a voice here to read (reader, if there is one: it's given them,
    and give, to hand its sound to; None: a chirp, and the words on the screen)."""

    def __init__(self, host, port, key, rate=WALKIE_RATE, text="", read=False, reader=None, on_change=None):
        self.where, self.key = (host, port), key
        self.rate, self.text = rate, text
        self.reader = reader if read and text else None
        self.device, self.volume = "", 100
        self.on_change = on_change or (lambda: None)
        self.cond = threading.Condition()
        self.sound = bytearray()
        self.over = False                              # (all of it's come)
        self.wait = False                              # ...played once it has
        self.state = "coming"                          # coming, playing, waiting (for it to be all said), done
        self.why = ""                                  # why it wasn't heard (or not to its end)
        self.busy, self.go = False, threading.Event()
        self.at = 0                                    # bytes of it played
        self.level = 0.0
        self.closed = False
        self.conn = None
        self.playing = False

    def start(self):
        threading.Thread(target=self.fetch, daemon=True, name="walkie-fetch").start()
        return self

    def begin(self, device="", volume=100):
        """Its turn to be heard."""
        self.device, self.volume, self.playing = device, volume, True
        threading.Thread(target=self.play, daemon=True, name="walkie-play").start()

    def secs(self):
        return len(self.sound) / 2 / self.rate

    def changed(self):
        try:
            self.on_change()
        except Exception as ex:
            print(f"walkie-talkie: {ex!r}", flush=True)

    def set(self, state):
        if state != self.state and self.state != "done":
            self.state = state
            self.changed()

    def tell(self, line):
        """The one that's talking told how it's going here."""
        try:
            if self.conn is not None:
                self.conn.sendall(line.encode() + b"\n")
        except OSError:
            pass

    def close(self, why=""):
        """Not heard any further."""
        self.closed, self.why = True, self.why or why
        self.go.set()
        with self.cond:
            self.cond.notify_all()
        if not self.playing:
            self.done()

    def give(self, pcm, rate=0):
        """A voice here, reading it: some of its sound, or None (that's all; or it couldn't)."""
        with self.cond:
            if pcm:
                self.rate = rate if not self.sound else self.rate
                self.sound += pcm
            else:
                self.over = True
            self.cond.notify_all()

    # -- fetched -------------------------------------------------------------------------------------------------------
    def fetch(self):
        try:
            self.conn = conn = socket.create_connection(self.where, WALKIE_JOIN)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.settimeout(WALKIE_STUCK)
            conn.sendall(self.key.encode() + b"\n")
            if self.reader is not None and self.reader(self.text, self.give):
                return
            conn.settimeout(WALKIE_PAUSE)
            f = conn.makefile("rb")
            while not self.closed:
                kind = f.read(3)
                if len(kind) < 3:
                    raise OSError("the other one's gone")
                data = f.read(struct.unpack(">H", kind[1:])[0])
                with self.cond:
                    if kind[:1] == b"S":
                        self.sound += data
                    elif kind[:1] == b"W":
                        self.wait = True
                    elif kind[:1] == b"E":
                        self.over = True
                    self.cond.notify_all()
                if self.over:
                    return
                if self.secs() > WALKIE_LONGEST:
                    raise OSError("it went on and on")
        except (OSError, ValueError) as ex:
            with self.cond:
                if not self.over:                      # (what's come of it is still played)
                    self.why, self.over = str(ex) or type(ex).__name__, True
                self.cond.notify_all()
        finally:
            if self.state == "done":                   # (closed meanwhile)
                self.shut()

    def shut(self):
        conn, self.conn = self.conn, None
        if conn is not None:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()

    # -- played --------------------------------------------------------------------------------------------------------
    def play(self):
        try:
            with self.cond:                            # (its first sound, or that there's none)
                self.cond.wait_for(lambda: self.sound or self.over or self.closed or self.wait,
                                   WALKIE_KEPT if self.reader is not None else WALKIE_JOIN * 2)
            if not self.closed and (self.sound or not self.why):
                self.play_it()
        except Exception as ex:
            self.why = repr(ex)
        self.done()

    def done(self):
        """It's been heard, or it won't be: the one that said it is told, and let go of."""
        self.level = 0.0
        self.tell(f"no {self.why}" if self.why else "done")
        self.closed, self.playing, self.state = True, False, "done"
        self.shut()
        self.changed()

    def play_it(self):
        quick = True
        for n in range(WALKIE_OPENS):
            ok, said = self.feed(quick)
            if ok or self.closed:
                return
            low = said.lower()
            if n == 0:
                print(f"walkie-talkie: the speaker isn't free ({said or 'aplay stopped'})", flush=True)
            if "busy" in low or "in use" in low:       # (what's playing here has it: put on hold, then)
                self.busy = True
                self.go.clear()
                self.changed()
                self.go.wait(WALKIE_FREE)
                self.busy = False
            elif any(w in low for w in ("params", "period", "configuration", "available")):
                quick = False                          # (one that won't be run as asked: as aplay would)
            time.sleep(0.1 + 0.2 * n)
        self.why = said or "its speaker didn't answer"

    def open(self, quick, err):
        cmd = ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", str(self.rate)]
        if quick:
            cmd += [f"--buffer-time={WALKIE_OUT[0]}", f"--period-time={WALKIE_OUT[1]}"]
        if self.device:
            cmd += ["-D", self.device]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err, bufsize=0,
                             env=walkie_env())
        try:
            fcntl.fcntl(p.stdin.fileno(), F_PIPE_SIZE, 8192)   # (no more waiting in it than that)
        except OSError:
            pass
        os.set_blocking(p.stdin.fileno(), False)
        return p

    def feed(self, quick):
        """The chirp and what's said, to aplay, to the end of it: (True, ""); or (False, why) when it wouldn't have
        it: the next try goes on from there."""
        with tempfile.TemporaryFile() as err:
            try:
                out = self.open(quick, err)
            except OSError as ex:
                return False, f"aplay: {ex.strerror or ex}"
            told = False
            try:
                frame = self.rate // 50
                first = np.zeros(int((0.05 if self.text else CHIRP_GAP) * self.rate), dtype=np.float32)
                if not self.at:
                    first = np.concatenate((walkie_chirp(self.rate), first))
                for i in range(0, len(first), frame):  # (longer than the pipe holds: once it's taken it, it's open)
                    if i >= self.rate * 0.24 and not told:
                        told = True                    # (as it's heard: the one that's talking listens for it then)
                        self.tell("hearing")
                    if not self.write(out, first[i:i + frame]):
                        return False, why_stopped(err)
                while not self.closed:
                    piece, state = self.next_piece(frame * 2)
                    if piece is None:                  # (that's all)
                        break
                    if not self.write(out, piece):
                        return False, why_stopped(err)
                    self.set(state)
                if not self.closed:
                    self.level = 0.0
                    self.write(out, np.zeros(frame * 3, dtype=np.float32))
                    out.stdin.close()
                    try:
                        out.wait(3)                    # (the last of it played)
                    except subprocess.TimeoutExpired:
                        pass
                return True, ""
            finally:
                if out.poll() is None:
                    out.kill()
                    out.wait()
                try:
                    out.stdin.close()
                except OSError:
                    pass

    def next_piece(self, size):
        """What's next to play (and how it's going): what's said, or silence while there's none yet (it's being said,
        or they're to wait till it's over). None: that's all."""
        with self.cond:
            if len(self.sound) - self.at < size and not self.over and not self.wait:
                self.cond.wait(WALKIE_DRY)
            held = self.wait and not self.over
            if held:
                self.at = 0                            # (what's been heard of it: all of it again, then)
            have = 0 if held else (len(self.sound) - self.at) // 2 * 2
            if have:
                piece = bytes(self.sound[self.at:self.at + min(size, have)])
                self.at += len(piece)
                return np.frombuffer(piece, dtype="<i2").astype(np.float32) / 32768.0, "playing"
            if self.over:
                return None, "done"
        return np.zeros(int(self.rate * WALKIE_DRY), dtype=np.float32), "waiting" if held else self.state

    def write(self, out, x):
        """Samples to aplay, as loud as this one is, as it takes them. False: it's gone (or stuck), or it's to stop."""
        self.level = min(1.0, float(np.sqrt(np.mean(x * x))) * 4) if len(x) else 0.0
        data = (np.clip(x * (max(0, min(100, self.volume)) / 100.0), -1, 1) * 32767).astype("<i2").tobytes()
        fd, stuck = out.stdin.fileno(), time.monotonic() + WALKIE_STUCK
        while data:
            if self.closed:
                return False
            if not select.select([], [fd], [], 0.1)[1]:
                if out.poll() is not None or time.monotonic() > stuck:
                    return False
                continue
            try:
                n = os.write(fd, data[:4096])
            except BlockingIOError:
                time.sleep(0.005)
                continue
            except OSError:
                return False
            data, stuck = data[n:], time.monotonic() + WALKIE_STUCK
        return True
