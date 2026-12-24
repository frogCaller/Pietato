"""The intercom (Home > Intercom: screens/walkie.py has its page): what you say into one Pietato's microphone
comes out of your others' speakers as you say it; or you leave a voice message, played on them once it's all said; or
you type it, and the bot's voice reads it on them. On all of them, or on just the one you've picked.

What's said (Talk) is kept from its first word till they've all heard it. Each of the others is asked to listen (POST
/api/walkie: this one's port, and a key of its own), and comes for it here (Exchange), from the start however late it
is: so nothing's lost while it puts what it was playing on hold, or while it's still hearing somebody else. There
(Hearing), it's played as it comes, as close behind as it goes: what it's further behind by than it need be (a TV's
sound took a moment to wake up; the WiFi held some of it up) is made up for between words.

A microphone's sound is made fit for a room on its way (Voiced): the rumble under it out, as loud whichever microphone
it is, its hiss down between words. What's typed is made into speech here (voice.py's Piper), so the others needn't
have a voice of their own; with none here, the words go, and each of the others that has a voice reads them itself.

Two Pietatos in one room would go round and round: what comes out of the one goes into the other's microphone, and out
again. So what the others are playing is taken back out of the microphone of the one that's talking (Echo)."""
import collections
import fcntl
import os
import secrets
import select
import socket
import struct
import subprocess
import tempfile
import termios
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
WALKIE_LOW = 0.07            # seconds left to play, and no more's come: silence, till it does
WALKIE_KEEP = 0.09           # ...that are always left, live: with more than that, it's further behind than it need be
WALKIE_HUSH = 0.02           # how loud a frame of what's said can be, and be left out to catch up (its RMS)
WALKIE_WAKES = 0.4           # seconds of silence before it, for a TV (or Bluetooth headphones) to wake up by
WALKIE_OPENS = 5             # times a speaker that won't open is tried
WALKIE_FREE = 4.0            # ...seconds what has the sound card gets to let go of it
WALKIE_SOONER = 6            # frames sooner than it's said to be heard that it may be (its word for it took a while)
F_PIPE_SIZE = getattr(fcntl, "F_SETPIPE_SZ", 1031)


def walkie_frame(kind, data=b""):
    """A piece of what's sent: what kind (S: sound; E: that's all), how long, and it. (W: wait till it's all been said.
    A Pietato from before it was always live may send that.)"""
    return kind + struct.pack(">H", len(data)) + data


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
    a second), what it says if it was typed, and how each of the others is getting on with it. to: the one of them
    that it's for ((address, name)); None: it's for them all."""

    def __init__(self, rate=WALKIE_RATE, text="", message=False, on_change=None, to=None):
        self.rate, self.text, self.message = rate, text, message   # (a voice message: sent once it's all been said)
        self.to = to
        self.read = False                              # only its words: there's no voice here to read them
        self.cond = threading.Condition()
        self.sound = bytearray()
        self.over = False                              # (that's all of it)
        self.over_at = None
        self.why = ""                                  # why there's no more of it, when it went wrong
        self.others = {}                               # an address -> {"name", "state", "why"}: asked, queued (it's
                                                       # hearing another first), hearing, heard, no (and why)
        self.level = 0.0                               # how loud it is just now, 0 to 1 (its page's meter)
        self.starts, self.moves = {}, collections.deque()   # an address -> when its first word is heard there; and by
                                                       # how much one's got further behind since: (its address, from
                                                       # which frame of it on, frames)
        self.on_change = on_change or (lambda: None)

    def secs(self):
        return len(self.sound) / 2 / self.rate

    def asks(self, key, port):
        """What each of the others is asked (POST /api/walkie), with its key, and the port to come to. only: it's the
        only one that is."""
        return {"kind": "start", "key": key, "port": port, "rate": self.rate, "text": self.text, "read": self.read,
                "message": self.message, "only": self.to is not None}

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

    def mark(self, url, state, why=""):
        """How one of the others is getting on with it."""
        o = self.others.get(url)
        if o is not None and (o["state"], o["why"]) != (state, why) and o["state"] not in ("heard", "no"):
            o["state"], o["why"] = state, why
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
            print(f"intercom: {ex!r}", flush=True)

    def send_to(self, conn, url):
        """(A thread for each of the others.) All of it sent to the one that's come for it, as it's said; what it says
        back (hearing, and when; moved; done; no, and why), marked."""
        conn.settimeout(WALKIE_STUCK)
        at, said = 0, b""
        while True:
            with self.cond:
                if at >= len(self.sound) and not self.over:
                    self.cond.wait(0.25)               # (a look now and then at what it says)
                piece = bytes(self.sound[at:at + WALKIE_PIECE])
                over = self.over and at + len(piece) >= len(self.sound)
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
                if word == "hearing":                  # (how soon its first word's heard there, in milliseconds. One
                    soon = int(why) if why.lstrip("-").isdigit() and len(why) < 7 else 300    # from before this has
                    self.starts[url] = time.monotonic() + soon / 1000                         # a chirp first)
                self.mark(url, word)
            elif word == "moved":
                nums = why.split()
                if len(nums) == 2 and all(n.lstrip("-").isdigit() and len(n) < 7 for n in nums):
                    self.moves.append((url, int(nums[0]), int(nums[1])))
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
                print(f"intercom: {got[0].others[got[1]]['name']} stopped listening ({ex})", flush=True)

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
    are, its hiss turned down between words, and the loudest of it rounded off rather than left to crackle. echo: how
    much of the frame is another Pietato's (Echo): that's never what it's turned up for."""
    LOUD, MOST = 0.3, 100.0      # how loud the loudest of a voice is made (its RMS); turned up this many times at most
    HISS = 0.02                  # ...and not so far that the room is louder than this
    OVER, LEAST = 2.8, 0.0008    # it's a voice this many times louder than the room, and at least so loud
    NONE = 1e-5                  # no louder than this, there's no sound in it at all: that's not how loud the room is
    UP = 1.19                    # turned up no quicker than this a frame (1.5 dB); down, at once
    SHUT = 0.12                  # what's between words, turned down to this much of it
    KNEE = 0.75                  # louder than this, it's rounded off
    PART, ONLY = 0.25, 0.7       # how much of it's echo, for it to be partly that; and for it to be nothing else
    GONE = 0.02                  # ...what's between words then, turned down to this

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

    def __call__(self, x, echo=0.0):
        seen = np.concatenate((self.before, x.astype(np.float32)))
        self.before = seen[len(seen) - len(self.before):]
        new = np.convolve(seen, self.taps, "valid")
        y, self.next = np.zeros_like(new) if self.next is None else self.next, new
        loud, part = float(np.sqrt(np.mean(new * new))) + 1e-7, echo > self.PART
        if loud > self.NONE and (self.room is None or not part):   # (quieter: at once; louder: slowly)
            self.room = loud if self.room is None else min(loud, self.room * 1.012)
        voice = self.room is not None and echo <= self.ONLY and loud > max(self.room * self.OVER, self.LEAST)
        if voice:                                      # (its loudest: up as quick as it gets louder, near enough, so
            top = loud if self.top is None else \
                min(self.top * 2, loud) if loud > self.top else self.top * 0.991   # a knock isn't taken for it; and
            if self.top is None or top > self.top or not part:                     # down 4 dB a second)
                self.top = top
            want = max(0.3, min(self.MOST, self.HISS / self.room, self.LOUD / self.top))
            self.gain = min(want, self.gain * (1.0 if part else self.UP))
        self.open += (1.0 - self.open) * 0.6 if voice else -self.open * (0.35 if part else 0.06)
        shut = self.GONE if part else self.SHUT
        now = self.gain * (shut + (1 - shut) * self.open)
        y = y * np.linspace(self.was, now, len(y), dtype=np.float32)
        self.was = now
        over = np.abs(y) > self.KNEE
        if over.any():
            k = 1 - self.KNEE
            y[over] = np.sign(y[over]) * (self.KNEE + k * np.tanh((np.abs(y[over]) - self.KNEE) / k))
        self.level = float(np.sqrt(np.mean(y * y)))
        return y


class Played:
    """What one of the others plays of what's said, a frame at a time: what was sent of it; but it leaves some out to
    catch up, and plays silence when it's run out (its own word for both: moved)."""
    KEPT = 200                   # frames, lately

    def __init__(self, sent):
        self.sent = sent                               # (what was sent lately: KEPT frames of samples, round and round)
        self.order = np.full(self.KEPT, -1)            # which of them each one was (-1: silence)
        self.pitches = np.zeros((self.KEPT, sent.shape[1] + 1), dtype=np.complex64)   # each by pitch, with the one
        self.made = np.full(self.KEPT, -1)             # before it; and which of them that's been worked out for
        self.n = self.next = self.hush = 0             # how many it's played; which is next; after how much silence
        self.moves = []

    def copy(self):
        p = Played(self.sent)
        p.order[:], p.pitches[:], p.made[:], p.moves = self.order, self.pitches, self.made, list(self.moves)
        p.n, p.next, p.hush = self.n, self.next, self.hush
        return p

    def moved(self, k, at):
        """From frame at on, it's k frames further behind; or less so, the ones just before it left out."""
        late = np.arange(max(0, self.n - self.KEPT // 2), self.n)
        late = late[self.order[late % self.KEPT] >= at + min(0, k)]
        if len(late):                                  # (it was taken to have played on: from there again, then)
            self.made[np.arange(late[0], self.n) % self.KEPT] = -1
            self.n, self.next, self.hush = int(late[0]), int(self.order[late[0] % self.KEPT]), 0
        self.moves.append((k, at))

    def upto(self, n, sent):
        """The first n of them: or as many as there are by now, with that many sent."""
        while self.n < n:
            for k, at in list(self.moves):
                if not self.hush and self.next >= at + min(0, k):
                    self.moves.remove((k, at))
                    self.next, self.hush = self.next if k > 0 else max(self.next, at), max(0, k)
            if self.hush:
                frame, self.hush = -1, self.hush - 1
            elif self.next < sent:
                frame, self.next = self.next, self.next + 1
            else:
                break
            self.order[self.n % self.KEPT] = frame
            self.n += 1

    def back_from(self, n, parts):
        """So many of them, by pitch, back from the nth."""
        at = n - np.arange(parts)
        there = (at >= 0) & (at < self.n)
        for k in at[there & (self.made[at % self.KEPT] != at)]:
            both = np.zeros((2, self.sent.shape[1]), dtype=np.float32)
            for x, j in zip(both, (k - 1, k)):
                if j >= 0 and self.order[j % self.KEPT] >= 0:
                    x[:] = self.sent[self.order[j % self.KEPT] % self.KEPT]
            self.pitches[k % self.KEPT], self.made[k % self.KEPT] = np.fft.rfft(both.ravel()), k
        X = self.pitches[at % self.KEPT]
        X[~there] = 0
        return X


class Echo:
    """Another Pietato in the same room, taken back out of this microphone. What's said here comes out of its speaker a
    moment later, goes into this microphone, and would be sent again, round and round. But what was sent is known, so
    how it comes back (how late, how loud, through which speaker and what room) can be learnt from it while you go on
    talking over it, and what should be coming back is taken away: a frequency-domain Kalman filter, in parts of a frame
    each (Enzner and Vary's; Kuech, Mabande and Enzner's in parts). What's left of it is turned down, a pitch at a time,
    by how loud it should be.

    Whether there's anybody near at all is told by what's been learnt, against how unsure it is of it: nothing, with
    nobody in earshot, and then the sound's left just as it is. The two sound cards' clocks are never quite the same:
    how much the way moves for that is measured, and followed. Where one of them has caught up, or has got further
    behind, it's what that one played (Played) that comes back. And if what's been learnt stops being so (it's been
    moved, or turned up), it's learnt again.

    A frame of the microphone goes in, and one comes out a frame later; said is told what was sent of it."""
    PARTS, MOST = 30, 44         # the frames it may come back in, after the soonest it could: at first; and at most, as
                                 # more of them turn out to be listening
    STAYS = 0.996                # how sure it stays of what it's learnt, from a frame to the next
    UNSURE = 0.18                # how loud an echo it's ready for, against the voice (its power), in each part; and
    ELSEWHERE = 0.1              # how much of that, where the last talk says it isn't
    SHAPE = (0.7, 0.8, 0.9, 1.0, 1.0, 1.0, 0.5, 0.3, 0.2, 0.15, 0.1, 0.07, 0.05, 0.03, 0.02)   # ...where the last talk
    BEFORE = 4                   # says it is: this many parts before it (the WiFi can hold up their word for when
                                 # they began), it, and the room after it
    NEAR, OUT = 0.22, 6.0        # what's been learnt of one part, against how unsure it is of it, and against most of
                                 # the others: more than both, and there's somebody near
    SOON = 10                    # frames that could have come back, by which how loud the two are is known
    WORSE = 1.1                  # what's left is louder than what there was: what's been learnt isn't so any more
    LEAST = 0.06                 # what's left of it is turned down to this much of it, at most
    BAND = slice(10, 160)        # the pitches that count (250 to 4,000 Hz)

    def __init__(self, rate=WALKIE_RATE, known=None):
        n = WALKIE_FRAME
        hz = np.arange(n + 1) * rate / (2 * n)
        self.turn = 2j * np.pi * hz
        self.win = np.sqrt(np.hanning(2 * n + 1)[:-1]).astype(np.float32)
        edges = np.searchsorted(hz, [0, 250, 500, 750, 1000, 1414, 2000, 2828, 4000, 5657])
        self.edges, self.of = edges, np.repeat(np.arange(len(edges)), np.diff(np.append(edges, n + 1)))
        self.left = np.full(len(edges), 0.2, dtype=np.float32)   # what's left of an echo, of what there was, by pitch
        self.sent, self.n = np.zeros((Played.KEPT, n), dtype=np.float32), 0   # what was sent, and frames of it so far
        self.all, self.theirs = Played(self.sent), {}  # what they've all played of it; and one that's caught up, or got
        self.whose, self.hear = None, []               # further behind. Whose is coming back here; and who hears it
        self.fits, self.fitted = {}, 0                 # ...it's one of these: how well what each has played explains it
        self.heard, self.after = np.zeros(2 * n, dtype=np.float32), np.zeros(2 * n, dtype=np.float32)
        self.over = np.zeros(n, dtype=np.float32)
        self.gains = np.ones(n + 1, dtype=np.float32)
        self.loud_in = self.loud_out = 1e-9            # the loudest frame of each yet
        self.first = None                              # the soonest it could come back, in frames (None: nobody's
        self.way = self.unsure = None                  # hearing it yet); the way it does, a part and a pitch at a time
        self.near, self.where = False, []              # somebody's near; and in which parts
        self.known = known or {}                       # what the last talk learnt: how loud, and the clocks' difference
        self.expects = []                              # ...and when they should be heard, by that
        self.clock = self.known.get("clock", 0.0)      # (parts in a million)
        self.share, self.shares = 0.0, [1e-9, 1e-9]
        self.tail, self.voice = 0.0, None
        self.forget()

    def forget(self):
        """From the start."""
        self.near, self.where, self.was, self.was_at = False, [], None, 0
        self.count, self.looked, self.next, self.worse = 0, 0, 0, [1e-9, 1e-9]
        self.fits = {}
        if self.way is not None:
            self.guess()

    def guess(self):
        """Nothing learnt: how unsure each part of the way is, by how loud the voice is here, and what's sent of it (and
        by the last talk, where they were near then: hardly anything but that, till it's plain it isn't so)."""
        self.way[:] = 0
        self.unsure[:] = self.anywhere()
        for at in self.expects if self.known else ():
            self.likely(at - self.first, self.known["loud"] * 1.5)

    def anywhere(self):
        """How loud an echo it's ready for in any part."""
        ratio = self.known["ratio"] if self.known and self.count < self.SOON else self.loud_in / self.loud_out
        return self.UNSURE * ratio * (self.ELSEWHERE if self.known else 1.0)

    def listen(self, first, expect=None, who=None):
        """Another of them is about to be heard: what's said comes back first frames after it was, at the soonest.
        expect: how many frames after that it did the last time."""
        first = max(1, first)
        self.theirs.pop(who, None)
        self.hear = [w for w in self.hear if w != who] + [who]
        if self.first is None:
            self.first, parts = first, self.PARTS
            self.way = np.zeros((parts, len(self.turn)), dtype=np.complex64)
            self.unsure = np.zeros(self.way.shape, dtype=np.float32)
            self.forget()
        else:                                          # (room for that one too)
            low, high = min(self.first, first), max(self.first + len(self.way), first + self.PARTS)
            parts = min(high - low, self.MOST)
            way = np.zeros((parts, len(self.turn)), dtype=np.complex64)
            unsure = np.full(way.shape, self.anywhere(), dtype=np.float32)
            at = self.first - low
            some = min(parts - at, len(self.way))
            if some > 0:
                way[at:at + some], unsure[at:at + some] = self.way[:some], self.unsure[:some]
            self.where = [p + at for p in self.where if p + at < parts]
            self.first, self.way, self.unsure, self.was = low, way, unsure, None
            if self.near and not self.where:           # (the one that's near is out of it now: found again)
                self.forget()
        if expect is not None and not self.near:
            self.expects.append(first + expect)
            self.guess()

    def likely(self, part, loud):
        """Where it should come back, and how loud: how unsure each part is, by that."""
        for at, v in enumerate(self.SHAPE, part - self.BEFORE):
            if 0 <= at < len(self.way):
                self.unsure[at] = np.maximum(self.unsure[at], v * loud)

    def moved(self, k, who=None, at=0):
        """One of them is k frames further behind (or less so), from frame at of what's said on: its own word for it."""
        if who not in self.theirs:
            self.theirs[who] = self.all.copy()
        self.theirs[who].moved(k, at)
        ones = self.ones()
        if self.whose not in ones:
            self.whose = ones[0]
        if self.near and len(ones) > 1:
            self.fits, self.fitted = {w: 0.0 for w in ones}, 0

    def ones(self):
        """Whose playing it could be that's coming back: any that have moved, and the ones that haven't (None: they're
        all alike)."""
        return [None] * any(w not in self.theirs for w in self.hear) + [w for w in self.hear if w in self.theirs]

    def came(self, who):
        """What was sent, as it may be coming back now out of that one's speaker."""
        p, n = self.theirs.get(who, self.all), self.n - self.first
        p.upto(n + 1, self.n)
        X = p.back_from(n, len(self.way))
        return X, np.fft.irfft(np.einsum("ij,ij->j", self.way, X))[WALKIE_FRAME:].astype(np.float32)

    def best(self, x):
        """They aren't all as far behind as each other any more: the one that's near is the one whose playing leaves the
        least of it."""
        got = {who: self.came(who) for who in self.fits}
        for who, (_, back) in got.items():
            self.fits[who] = 0.8 * self.fits[who] + float(np.sum((x - back) ** 2))
        self.whose = min(self.fits, key=self.fits.get)
        X, back = got[self.whose]
        self.fitted += float(np.dot(back, back)) > 0.01 * float(np.dot(x, x))
        if self.fitted >= 25:                          # (that's plain by now)
            self.fits = {}
        return X, back

    def said(self, y):
        """What's been sent of it: a frame."""
        self.sent[self.n % len(self.sent)] = y
        self.n += 1
        self.loud_out = max(self.loud_out, float(np.dot(y, y)))

    def __call__(self, x):
        n = len(x)
        self.loud_in = max(self.loud_in, float(np.dot(x, x)))
        nothing = np.zeros(n + 1, dtype=np.float32)
        if self.way is None or self.n < self.first:
            return self.quieter(x, x, nothing, nothing)
        X, back = self.best(x) if self.fits else self.came(self.whose)
        X2 = X.real ** 2 + X.imag ** 2
        rest = x - back                                # (what's left: the voice, once it's all been learnt)
        E = np.fft.rfft(np.concatenate((np.zeros(n, dtype=np.float32), rest)))
        e2 = (E.real ** 2 + E.imag ** 2).astype(np.float32)
        if self.near:
            self.follow(x, rest)
        mine = self.unsure * X2
        every = mine.sum(axis=0)
        self.voice = e2 if self.voice is None else 0.8 * self.voice + 0.2 * e2
        voice = self.voice if self.near else np.maximum(self.voice, e2 - every / 2)   # (louder than any echo it's
        voice = np.maximum(np.convolve(voice, (0.25, 0.5, 0.25), "same"), 1e-7)       # ready for: that's the voice)
        most = 1 / (every + 2 * voice + 1e-9)
        self.way += np.conj(X) * (self.unsure * (most * E))
        w = np.fft.irfft(self.way[self.next])          # (one of the parts, each in turn: kept to a frame)
        w[n:] = 0
        self.way[self.next] = np.fft.rfft(w)
        self.next = (self.next + 1) % len(self.way)
        way2 = self.way.real ** 2 + self.way.imag ** 2
        self.unsure *= self.STAYS - (0.5 * self.STAYS) * (mine * most)
        self.unsure += (1 - self.STAYS) * way2 + 1e-9
        if float(X2[:, self.BAND].sum()) > 1.0:
            self.count += 1
            if self.count == self.SOON and not self.near:
                self.guess()
        if self.n % 5 == 0 and self.count > self.SOON:
            self.look()
        loud = np.einsum("ij,ij->j", way2, X2)
        return self.quieter(x, rest if self.near or self.known else x, loud / 2, every / 2)

    def look(self):
        """Is there somebody near, and where?"""
        w = (self.way[:, self.BAND].real ** 2 + self.way[:, self.BAND].imag ** 2).sum(axis=1)
        sure, most = w / self.unsure[:, self.BAND].sum(axis=1), float(np.median(w))
        if not self.near and sure.max() > self.NEAR and w.max() > self.OUT * most:
            self.near, self.was, self.worse = True, None, [1e-9, 1e-9]
            self.count = self.looked = self.SOON + 1
        elif self.known and not self.near and self.count > 60 and sure.max() < self.NEAR:
            self.known = {}                            # (they were, the last time; not now, or not there)
            return self.forget()
        elif not self.near and self.count > 100 and len(self.ones()) > 1:
            ones = self.ones()                         # (or it's another of them that is: each in turn)
            self.whose = ones[(ones.index(self.whose) + 1) % len(ones)]
            return self.forget()
        if self.near:
            where = [int(w.argmax())]
            for p in (int(p) for p in np.argsort(-w)[1:8]):
                if w[p] > 0.2 * w[where[0]] and min(abs(p - q) for q in where) > 3:
                    where.append(p)
            if where != self.where:
                self.where, self.was = where, None

    def follow(self, x, rest):
        """Somebody's near: is what's been learnt still so? And their clock followed."""
        self.worse = [0.95 * self.worse[0] + float(np.dot(rest, rest)), 0.95 * self.worse[1] + float(np.dot(x, x))]
        if self.count > 40 and self.worse[0] > self.WORSE * self.worse[1] and not self.fits:
            return self.forget()
        if self.count >= self.looked + 25:
            self.looked = self.count
            self.drift()
        if self.clock:
            turn = np.exp(self.turn * self.clock * 1e-6 * WALKIE_FRAME / WALKIE_RATE).astype(np.complex64)
            self.way *= turn
            if self.was is not None:
                self.was = self.was * turn

    def drift(self):
        """How much the way's moved since the last look, that the clocks' difference so far doesn't account for."""
        parts = sorted({q for p in self.where for q in range(max(0, p - 1), min(len(self.way), p + 3))})
        now, secs = self.way[parts].copy(), (self.n - self.was_at) * WALKIE_FRAME / WALKIE_RATE
        if self.was is not None and self.was.shape == now.shape and secs > 0:
            c, t = (now * np.conj(self.was)).sum(axis=0)[12:160], np.linspace(-150e-6, 150e-6, 61)
            like = np.real(np.exp(-self.turn[None, 12:160] * t[:, None]) @ c)
            k = int(like.argmax())
            if 0 < k < 60:
                a, b, c = like[k - 1:k + 2]
                more = (a - c) / (2 * (a - 2 * b + c) - 1e-12)
                self.clock = float(np.clip(self.clock + 0.5e6 * (t[k] + more * 5e-6) / secs, -300, 300))
        self.was, self.was_at = now, self.n

    def quieter(self, x, rest, loud, unsure):
        """What's left of the echo turned down, by how loud it should be (loud), how unsure that is, and how much was
        left of it whenever there was nothing else to hear. share: how much of the frame's echo."""
        n = len(x)
        self.heard, self.after = np.concatenate((self.heard[n:], x)), np.concatenate((self.after[n:], rest))
        R = np.fft.rfft(self.after * self.win)
        if self.near or loud[self.BAND].any():
            H, r2 = np.fft.rfft(self.heard * self.win), (R.real ** 2 + R.imag ** 2).astype(np.float32)
            h2 = (H.real ** 2 + H.imag ** 2).astype(np.float32)
            a, b, c = (np.add.reduceat(v, self.edges) for v in (loud, h2, r2))
            some = (a > 0.6 * b) & (a > 1e-4)
            self.left = np.where(some, self.left + 0.08 * (np.clip(c / (a + 1e-9), 0.02, 1.5) - self.left), self.left)
            self.shares = [0.5 * self.shares[0] + float(loud[self.BAND].sum()),
                           0.5 * self.shares[1] + float(h2[self.BAND].sum())]
            self.share = min(1.0, self.shares[0] / (self.shares[1] + 1e-9))
            this = self.left[self.of] * loud + 0.5 * np.minimum(unsure, loud)
            self.tail = np.maximum(this, 0.6 * self.tail)
            g = np.clip(1 - 1.5 * self.tail / (np.convolve(r2, (0.25, 0.5, 0.25), "same") + 1e-9), self.LEAST, 1)
        else:
            g, self.share = np.ones(n + 1, dtype=np.float32), 0.0
        if not (self.near or self.known):
            g, self.share = np.ones(n + 1, dtype=np.float32), 0.0
        self.gains = np.where(g < self.gains, g, 0.4 * self.gains + 0.6 * g)
        y = np.fft.irfft(R * self.gains) * self.win
        out, self.over = self.over + y[:n], y[n:]
        return out.astype(np.float32)

    def learnt(self):
        """For the next talk: when it came back (frames after it was sent, at first; and how far behind it is by now),
        how loud, and against the voice; and the clocks. None: nobody's near."""
        if not self.near or not self.where:
            return None
        p, some, played = self.where[0], np.hanning(43), self.theirs.get(self.whose, self.all)
        loud = (self.way[max(0, p - 1):p + 2].real ** 2 + self.way[max(0, p - 1):p + 2].imag ** 2).sum(axis=0)
        loud = np.convolve(np.pad(loud, 21, "edge"), some / some.sum(), "valid").astype(np.float32)
        return {"where": [self.first + p for p in self.where], "loud": loud, "ratio": self.loud_in / self.loud_out,
                "clock": self.clock, "behind": self.first + p - (played.next - played.n)}


class Mic(threading.Thread):
    """The microphone, into a talk, till stop(): arecord, a moment at a time, what the others are playing in earshot
    taken out of it (Echo), and made fit for a room (Voiced). near: what that learnt, for the next talk (known: what the
    last one did). loudest: the loudest it's heard yet."""

    def __init__(self, talk, device, channels=1, known=None):
        super().__init__(daemon=True, name="walkie-mic")
        self.talk, self.device, self.channels = talk, device, channels
        self.stop_at = None
        self.known, self.near, self.starts = known, None, {}
        self.loudest = 0.0
        self.start()

    def silent(self):
        """Nothing's coming from it: it's switched off, say, or turned all the way down."""
        return self.talk.secs() >= WALKIE_DEAF[0] and self.loudest < WALKIE_DEAF[1]

    def stop(self):
        if self.stop_at is None:
            self.stop_at = time.monotonic() + WALKIE_TAIL

    def run(self):
        try:
            why = self.hear()
        except Exception as ex:                        # (whatever happens, the others aren't left waiting for more)
            print(f"intercom: {ex!r}", flush=True)
            why = "The microphone stopped"
        self.talk.end(why)

    def hear(self):
        """All of it. What went wrong, if something did."""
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
            return ""
        return why and ("The microphone stopped" if some else f"The microphone didn't answer ({why})")

    def listened(self, echo):
        """The others' word for how they're getting on with it: when each began to play it, and how much further behind
        it's got since (or less so)."""
        for url, when in list(self.talk.starts.items()):
            if self.starts.get(url, (None,))[0] != when:   # (a frame's here two or three after it's heard)
                first = echo.n + 2 + round((when - time.monotonic()) * WALKIE_RATE / WALKIE_FRAME)
                self.starts[url] = when, first
                late = (self.known or {}).get("late", {}).get(url)
                soon = WALKIE_SOONER - min(0, late or 0)
                echo.listen(first - soon, None if late is None else late + soon, url)
        while self.talk.moves:
            url, at, k = self.talk.moves.popleft()
            if url in self.starts:
                echo.moved(k, url, at)

    def learnt(self, echo):
        """What there is to know for the next talk: how much later than they said each of them was heard here, how loud,
        and the clocks. None: nobody's near. (Too short a talk to tell: what the last one learnt.)"""
        got = echo.learnt()
        if got is None:
            return self.known if echo.known else None
        behind = got["behind"] * WALKIE_FRAME / WALKIE_RATE
        print(f"intercom: another Pietato's in earshot, {behind:.2f} s behind: taken out of the microphone (their "
              f"clocks: {got['clock']:.0f} parts in a million apart)", flush=True)
        late = {}
        for url, (_, first) in self.starts.items():
            some = [p - first for p in got["where"] if -2 * WALKIE_SOONER <= p - first < Echo.PARTS]
            if some:
                late[url] = some[0]
        return {"late": late, "loud": got["loud"], "ratio": got["ratio"], "clock": got["clock"]}

    def listen(self, quick):
        cmd = ["arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(WALKIE_RATE), "-c", str(self.channels)]
        if quick:
            cmd += ["--period-time=40000", "--buffer-time=240000"]
        if self.device:
            cmd += ["-D", self.device]
        size, some, began = WALKIE_FRAME * 2 * self.channels, False, time.monotonic()
        voiced, echo, buf = Voiced(), Echo(known=self.known), b""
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
                        self.listened(echo)
                        y = voiced(echo(x), echo.share)
                        echo.said(y)
                        out.append((y * 32767).astype("<i2").tobytes())
                        self.talk.level = min(1.0, voiced.level * 4)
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
            self.near = self.learnt(echo)
            return why_stopped(err) or "nothing came from it", some


# ---- what's said on another, heard here ------------------------------------------------------------------------------
class Speaker:
    """aplay, given what to play as it comes, and how much of that has still to come out of it."""

    def __init__(self, p, rate, ahead):
        self.p, self.rate, self.ahead, self.fd = p, rate, ahead, p.stdin.fileno()
        self.given = 0                                 # samples
        self.began, self.ends = None, 0.0              # when the first of them was heard; and when the last will be

    def left(self):
        """Seconds of it that are still to be heard. None: it hasn't begun (its sound card isn't open yet, or it hasn't
        been given enough to begin with)."""
        try:
            held = struct.unpack("i", fcntl.ioctl(self.fd, termios.FIONREAD, b"\0" * 4))[0] // 2
        except OSError:
            held = 0
        now = time.monotonic()
        if self.began is None:
            if held >= self.given or self.given < self.ahead * self.rate:
                return None
            self.began, self.ends = now, now + self.given / self.rate
        elif held > self.rate // 25:                   # (some still in the pipe: what aplay keeps ready is all there)
            self.ends = now + held / self.rate + self.ahead
        return self.ends - now

    def gave(self, n):
        self.given += n
        if self.began is not None:
            self.ends = max(self.ends, time.monotonic()) + n / self.rate


class Hearing:
    """Something said on another of yours, heard here: fetched from it as it's said (start), and played (begin), each on
    a thread of its own. busy: the speaker's something else's, so it waits for that to be put on hold (go set: it's
    tried again). read: only its words are coming, for a voice here to read (reader, if there is one: it's given them,
    and give, to hand its sound to; None: just the words, on the screen). live: it's being said now, so it's kept as
    close behind as it goes. again: a line of what's been said here, or heard, played once more: its sound's here
    already."""

    def __init__(self, host, port, key, rate=WALKIE_RATE, text="", read=False, reader=None, on_change=None, again=None,
                 live=True):
        self.where, self.key = (host, port), key
        self.rate, self.text = rate, text
        self.reader = reader if read and text else None
        self.device, self.volume, self.wakes = "", 100, 0.0
        self.on_change = on_change or (lambda: None)
        self.cond = threading.Condition()
        self.again, self.live = again, live and not text and again is None
        self.sound = bytearray(again["sound"] if again else b"")
        self.over = again is not None                  # (all of it's come)
        self.wait = False                              # ...played once it has (a Pietato from before: its word for it)
        self.state = "coming"                          # coming, playing, waiting (for it to be all said), done
        self.why = ""                                  # why it wasn't heard (or not to its end)
        self.busy, self.go = False, threading.Event()
        self.at = 0                                    # bytes of it played
        self.least, self.looks, self.more = 9.0, 0, 0.0   # the least there's been left to play lately; and how much
        self.quiet, self.shift = False, 0              # of it could go. How many frames further behind it's got since
        self.last = None                               # that was last said. The last frame played; None: it was silence
        self.level = 0.0
        self.closed = False
        self.conn = None
        self.playing = False

    def start(self):
        threading.Thread(target=self.fetch, daemon=True, name="walkie-fetch").start()
        return self

    def begin(self, device="", volume=100, wakes=0.0):
        """Its turn to be heard. wakes: the seconds what it's heard through takes to wake up."""
        self.device, self.volume, self.wakes, self.playing = device, volume, wakes, True
        threading.Thread(target=self.play, daemon=True, name="walkie-play").start()

    def secs(self):
        return len(self.sound) / 2 / self.rate

    def changed(self):
        try:
            self.on_change()
        except Exception as ex:
            print(f"intercom: {ex!r}", flush=True)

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
            if not self.closed and (self.sound or self.wait):
                self.play_it()
            elif self.text and not self.closed:        # (just words)
                self.why = self.why or "It has no voice, so it's on its screen"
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
                print(f"intercom: the speaker isn't free ({said or 'aplay stopped'})", flush=True)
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
        """What's said, to aplay, to the end of it: (True, ""); or (False, why) when it wouldn't have it: the next try
        goes on from there."""
        with tempfile.TemporaryFile() as err:
            try:
                out = Speaker(self.open(quick, err), self.rate, WALKIE_OUT[0] / 1e6 if quick else 0.5)
            except OSError as ex:
                return False, f"aplay: {ex.strerror or ex}"
            frame, mark, told = self.rate // 50, self.at, False
            hush = int(self.wakes * 50) + (3 if self.over else 0)
            try:
                for _ in range(hush):
                    if not self.write(out, np.zeros(frame, dtype=np.float32)):
                        return False, why_stopped(err)
                while not self.closed:
                    left = out.left()
                    if left is not None and not told:  # (when its first word's heard: the one that's talking listens
                        told = True                    # for it, in case it's in earshot)
                        first = out.began + (hush - mark // 2 / frame) / 50 - time.monotonic()
                        self.tell(f"hearing {round(first * 1000)}")
                    piece, state = self.next_piece(frame, left)
                    if piece is None:                  # (that's all)
                        break
                    if len(piece) and not self.write(out, piece):
                        if out.began is None:          # (it never opened: none of it's been heard)
                            self.at = mark
                        return False, why_stopped(err)
                    self.set(state)
                if not self.closed:
                    self.level = 0.0
                    self.write(out, np.zeros(frame * 3, dtype=np.float32))
                    out.p.stdin.close()
                    try:
                        out.p.wait(3)                  # (the last of it played)
                    except subprocess.TimeoutExpired:
                        pass
                    if out.p.poll() and out.began is None:
                        self.at = mark
                        return False, why_stopped(err)
                return True, ""
            finally:
                if out.p.poll() is None:
                    out.p.kill()
                    out.p.wait()
                try:
                    out.p.stdin.close()
                except OSError:
                    pass

    def next_piece(self, size, left):
        """What's next to play, in samples (and how it's going): a frame of what's said, or of silence, when no more's
        come and there's hardly any left to play; none for now. None: that's all. Live, it's kept as close behind as it
        goes: whatever's left to play at the least of times could go, in frames that are quiet."""
        with self.cond:
            if self.wait and not self.over:
                self.at = 0                            # (what's been heard of it: all of it again, then)
                self.cond.wait(0.02)
                return np.zeros(size, dtype=np.float32), "waiting"
            have = (len(self.sound) - self.at) // 2
            if left is not None and self.live and not self.over:
                self.least, self.looks = min(self.least, left + have / self.rate), self.looks + 1
                if self.looks >= 60:
                    self.more, self.least, self.looks = self.least - WALKIE_KEEP, 9.0, 0
            if have < size and not self.over:
                if left is None or left > WALKIE_LOW:
                    self.cond.wait(0.02 if left is None else min(0.03, left - WALKIE_LOW + 0.001))
                    return np.zeros(0, dtype=np.float32), self.state
                self.shift += 1
                self.more = 0.0
                was, self.last = self.last, None       # (it dies away, rather than stop dead in the middle of a word)
                return np.zeros(size, dtype=np.float32) if was is None or len(was) < size else \
                    was[::-1] * np.linspace(1, 0, size, dtype=np.float32), self.state
            if not have:
                return None, "done"
            piece = np.frombuffer(bytes(self.sound[self.at:self.at + 2 * min(size, have)]), dtype="<i2")
            piece = piece.astype(np.float32) / 32768.0
            was, self.quiet = self.quiet, float(np.mean(piece * piece)) < WALKIE_HUSH ** 2
            self.at += 2 * len(piece)
            if was and self.quiet and self.more >= size / self.rate and not self.over:
                self.more -= size / self.rate
                self.shift -= 1
                return np.zeros(0, dtype=np.float32), "playing"
            shift, self.shift = self.shift, 0
        if shift:
            self.tell(f"moved {self.at // 2 // size - 1} {shift}")
        if self.last is None or shift:                 # (...and it comes in again gently)
            piece = piece * np.minimum(1, np.arange(len(piece), dtype=np.float32) / (size / 4))
        self.last = piece
        return piece, "playing"

    def write(self, out, x):
        """Samples to aplay, as loud as this one is, as it takes them. False: it's gone (or stuck), or it's to stop."""
        self.level = min(1.0, float(np.sqrt(np.mean(x * x))) * 4) if len(x) else 0.0
        data = (np.clip(x * (max(0, min(100, self.volume)) / 100.0), -1, 1) * 32767).astype("<i2").tobytes()
        fd, stuck = out.fd, time.monotonic() + WALKIE_STUCK
        while data:
            if self.closed:
                return False
            if not select.select([], [fd], [], 0.1 if out.began else 0.01)[1]:
                out.left()                             # (when it begins: seen as it does)
                if out.p.poll() is not None or time.monotonic() > stuck:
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
        out.gave(len(x))
        return True
