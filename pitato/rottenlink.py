"""What goes between your Pietatos in a game of Rotten (the Games tab: rotten.py has the game, rottenplay.py each one's
part in it). The one that starts it has the game itself, for all of them (Table): who's in, how it's played, the
farmhouse as it goes on. Each of the others that joins comes to a port of its own there (Host) with the key it was asked
with (Guest), and stays: a message a line, JSON, each way over the one connection (Wire).

To each of them, ten times a second: the game as it may know it (World.view: a kilobyte or so; only the latest matters,
so while the last is still on its way no more is sent). From each: where its potato is as it walks, and what it does.
One that's lost for a moment comes back to its own potato, which plays on by itself meanwhile."""
import collections
import hmac
import json
import math
import random
import secrets
import socket
import threading
import time

from .rotten import COLOURS, farmhouse, LEAST, MOST, SPUDS, words, World
from .rottenplay import Part

ROTTEN_PORT = 5449               # where the others come to (any that's free, if that isn't)
ROTTEN_V = 1                     # what's said between them, and how: another has to have the same
LINE_MOST = 64 << 10             # bytes in a message, at most
OUT_MOST = 256 << 10             # bytes waiting for one that isn't taking them: it's let go of
HELLO = 5.0                      # seconds one that comes has to say who it is
SILENT = 8.0                     # seconds without a word: it's gone
PING = 2.0                       # seconds between words, at most, so it's known to be there
STEP = 0.05                      # seconds the game goes on at a time
BEHIND_MOST = 0.5                # seconds of the game made up for at once, at most (this Pietato held up)
VIEWS = 0.1                      # seconds between telling each of them how it is
OVER_VIEWS = 1.0                 # ...once it's over
BACK = 20.0                      # seconds one that's lost goes on trying to come back; and is waited for, between games


def number(v, lo, hi):
    """A number from another Pietato, if it's one from lo to hi; else None."""
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi
    return v if ok else None


class Wire:
    """The connection to another Pietato: what it says is read on a thread of its own and waits (news) for the main
    loop; what it's told goes at once, as much as it takes, and the rest as it takes that (push)."""

    def __init__(self, sock):
        self.sock, self.news, self.out, self.over = sock, collections.deque(maxlen=2000), b"", ""
        self.heard = self.told = time.monotonic()
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        sock.settimeout(None)

    def start(self, rest=b""):
        """rest: what's come of it already."""
        threading.Thread(target=self.read, args=(rest,), daemon=True, name="rotten-wire").start()
        return self

    def read(self, buf):
        why = "it's gone"
        try:
            while not self.over:
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    msg = json.loads(line)
                    if isinstance(msg, dict):
                        self.heard = time.monotonic()
                        self.news.append(msg)
                if len(buf) > LINE_MOST:
                    raise ValueError("too long")
                more = self.sock.recv(16384)
                if not more:
                    break
                buf += more
        except (OSError, ValueError, RecursionError) as ex:
            why = f"it's gone ({ex})"
        self.close(why)

    def send(self, msg):
        if self.over:
            return False
        self.out += json.dumps(msg, separators=(",", ":")).encode() + b"\n"
        self.told = time.monotonic()
        return self.push()

    def push(self):
        """What's waiting, sent: as much as it takes now."""
        try:
            while self.out and not self.over:
                n = self.sock.send(self.out[:1 << 16], socket.MSG_DONTWAIT)
                self.out = self.out[n:]
        except BlockingIOError:
            if len(self.out) > OUT_MOST:
                self.close("it isn't listening")
        except OSError as ex:
            self.close(f"it's gone ({ex})")
        return not self.over

    def look(self, now):
        """Each tick: what's waiting goes on; a word, if there's been none for a while. One that's been silent too long
        is let go of. False: it's over."""
        if not self.over and now - self.heard > SILENT:
            self.close("it went quiet")
        if not self.over and now - self.told > PING:
            self.send({"ping": 1})
        return self.push() if self.out else not self.over

    def close(self, why="closed"):
        if self.over:
            return
        self.over = why
        for shut in (lambda: self.sock.shutdown(socket.SHUT_RDWR), self.sock.close):
            try:
                shut()
            except OSError:
                pass

    def bye(self, msg):
        """A last word, then it's over: given a moment to get there."""
        self.sock.settimeout(1.0)

        def last():
            try:
                self.sock.sendall(self.out + json.dumps(msg).encode() + b"\n")
            except (OSError, ValueError):
                pass
            time.sleep(0.2)
            self.close("said goodbye")
        threading.Thread(target=last, daemon=True, name="rotten-bye").start()


class Host:
    """The port the others come to, each with the key it was given."""

    def __init__(self, port=ROTTEN_PORT):
        self.keys, self.came = {}, collections.deque()   # (key -> whose; whose it is, its Wire, what it said first)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind(("", port))
        except OSError:                                # (something else has it: any other will do, as they're told it)
            self.sock.bind(("", 0))
        self.sock.listen(16)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.wait, daemon=True, name="rotten-host").start()

    def key_for(self, who):
        self.keys = {k: w for k, w in self.keys.items() if w != who}
        key = secrets.token_urlsafe(16)
        self.keys[key] = who
        return key

    def forget(self, who):
        self.keys = {k: w for k, w in self.keys.items() if w != who}

    def wait(self):
        while True:
            try:
                sock, _ = self.sock.accept()
            except OSError:                            # (it's shut)
                return
            threading.Thread(target=self.hello, args=(sock,), daemon=True, name="rotten-hello").start()

    def hello(self, sock):
        """One's come: who it is, by its key."""
        try:
            sock.settimeout(HELLO)
            buf, end = b"", time.monotonic() + HELLO
            while b"\n" not in buf:
                more = sock.recv(2048)
                if not more or len(buf) > 4096 or time.monotonic() > end:
                    raise ValueError("no word from it")
                buf += more
            line, rest = buf.split(b"\n", 1)
            msg = json.loads(line)
            key = str(msg.get("key") or "")
            who = next((w for k, w in list(self.keys.items()) if hmac.compare_digest(k.encode(), key.encode())), None)
            if who is None:
                sock.sendall(b'{"end": "That game is over"}\n')
                raise ValueError("no such key")
        except (OSError, ValueError, AttributeError, RecursionError):
            sock.close()
            return
        self.came.append((who, Wire(sock).start(rest), msg))

    def close(self):
        self.keys = {}
        try:
            self.sock.shutdown(socket.SHUT_RDWR)       # (accept wakes up, and goes)
        except OSError:
            pass
        self.sock.close()


class Seat:
    """Another of yours, at the table of the one that starts it."""

    def __init__(self, url, name, colour, screen=True):
        self.url, self.name, self.colour = url, name, colour
        self.screen = screen                           # (it has one: somebody can play on it)
        self.how = "ask" if screen else "off"          # ask (somebody's to be asked), asked, in, off, or bot (it
        self.note = ""                                 # plays by itself); and how it answered, the last time
        self.asked_at = 0.0
        self.wire, self.n, self.since, self.lost_at = None, 0, 0, 0.0


class Table:
    """The game, where it's started: who's in it, how it's played, and all of them told how it goes."""

    def __init__(self, name, colour, rules=None, bots=0, rng=None, port=ROTTEN_PORT):
        self.name, self.colour = name, colour
        self.rules, self.bots = dict(rules or {}), bots
        self.rng, self.port = rng or random.Random(), port
        self.host = None                               # (opened when the first is asked)
        self.seats = {}                                # address -> Seat
        self.world, self.part, self.me = None, None, 0
        self.last, self.owed, self.told_at, self.heard = None, 0.0, 0.0, 0
        self.lines = collections.deque(maxlen=20)      # said by one that's another Pietato's bot, for it to say aloud:
        self.news = collections.deque(maxlen=20)       # (address, words); and who's come, or gone: (address, what)
        self.shown = None                              # the lobby, as the others were last told it

    # -- who's in ------------------------------------------------------------------------------------------------------
    def open(self):
        """The port the others come to."""
        if self.host is None:
            self.host = Host(self.port)
        return self.host.port

    def with_us(self):
        """(name, colour, whose address: "" for this one's own, None for a bot of its own, whether it plays by itself)
        of each that'd be in it, were it to start now: no two in the same colour."""
        people = [(self.name, self.colour, "", False)]
        people += [(s.name, s.colour, s.url, s.how == "bot") for s in self.seats.values() if s.how in ("in", "bot")]
        people = people[:MOST]
        taken, out = set(), []
        for name, colour, url, bot in people:
            if colour in taken or colour not in COLOURS:
                want = {c for _, c, _, _ in people}
                colour = next((c for c in COLOURS if c not in taken and c not in want),
                              next(c for c in COLOURS if c not in taken))
            taken.add(colour)
            out.append((name, colour, url, bot))
        names = [n for n in SPUDS if n not in {x[0] for x in out}]
        for k in range(min(self.bots, MOST - len(out))):
            colour = next(c for c in COLOURS if c not in taken)
            taken.add(colour)
            out.append((names[k % len(names)], colour, None, True))
        return out

    def lobby(self, url):
        """Who's playing and how, for one of the others."""
        people = self.with_us()
        return {"host": self.name, "who": [[n, c, bot] for n, c, u, bot in people if u is not None],
                "you": next((c for _, c, u, _ in people if u == url), ""), "rules": self.rules,
                "bots": sum(1 for x in people if x[2] is None), "crowd": [[n, c] for n, c, _, _ in people]}

    def out(self, url, why):
        """One of them's out of it: told why, if it's still there."""
        s = self.seats[url]
        wire, s.wire = s.wire, None
        if self.host is not None:
            self.host.forget(url)
        if wire is not None:
            wire.bye({"end": why})
        if self.world is not None and s.n:
            self.world.plays_on(s.n)
        s.n = 0

    # -- the game ------------------------------------------------------------------------------------------------------
    def enough(self):
        return len(self.with_us()) >= LEAST

    def start(self, now):
        """A game, with whoever's in."""
        people = self.with_us()
        if len(people) < LEAST:
            return False
        self.world = World([(name, colour, bot) for name, colour, _, bot in people], self.rules, self.rng)
        for s in self.seats.values():
            s.n = s.since = 0
        for k, (_, _, url, _) in enumerate(people):
            if url:
                self.seats[url].n = k + 1
        self.me, self.last, self.owed, self.heard = 1, now, 0.0, 0
        self.part = Part(self.world.house, self.own, self.rng)
        self.part.cast = {n: (name, colour, bot) for n, name, colour, bot in self.world.cast()}
        self.part.take(self.world.view(self.me), now)
        for s in self.seats.values():
            if s.wire is not None and s.n:
                self.deal(s)
            elif s.n and s.how == "in":                # (lost just now: it plays by itself till it's back)
                self.world.plays_on(s.n)
        self.told_at = now
        return True

    def deal(self, s):
        """One of them told who's who, and how it is: a game's begun, or it's come back to it."""
        s.since = self.world.count                     # (what's happened already isn't news to it)
        s.wire.send({"cast": self.world.cast(), "n": s.n})
        self.view_to(s)

    def stop(self):
        """Back to who's playing."""
        self.world = self.part = None
        self.shown = None
        for s in self.seats.values():
            s.n = 0

    def own(self, msg):
        """This one's own part in it says something."""
        why = self.hears(self.me, msg)
        if why and self.part is not None:
            self.part.news.append([0, "no", {"why": why}])

    def hears(self, n, msg):
        """One of them says where it is, or does something. Why it can't, if it can't."""
        at, what = msg.get("at"), msg.get("do")
        if isinstance(at, list) and len(at) == 5:
            x, y, face, moving, put = (number(v, -100, 1e9) for v in at)
            if None not in (x, y, face, moving, put):
                self.world.move(n, x, y, 1 if face > 0 else -1, bool(moving), int(put))
        elif isinstance(what, str):
            arg = msg.get("arg")
            if not isinstance(arg, (int, str, list, type(None))) or isinstance(arg, bool):
                return "What's that?"
            try:
                return self.world.do(n, what, arg)
            except (TypeError, ValueError, LookupError, AttributeError) as ex:   # (nonsense: it changes nothing)
                print(f"rotten: {what} {arg!r}: {ex!r}", flush=True)
                return "What's that?"
        return ""

    def view_to(self, s):
        v = self.world.view(s.n, s.since)
        s.since = v["count"]
        s.wire.send({"view": v})

    def tick(self, now):
        """Each time round: who's come or gone, what they say, the game on, and all of them told."""
        dt = 0.0 if self.last is None else max(0.0, min(BEHIND_MOST, now - self.last))
        self.last = now
        while self.host is not None and self.host.came:
            self.arrives(*self.host.came.popleft(), now)
        for s in list(self.seats.values()):
            if s.wire is not None:
                self.hear(s, now)
            elif s.how == "in" and self.world is None and now - s.lost_at > BACK:
                s.how, s.note = "ask", "Left"          # (it never came back)
        w = self.world
        if w is None:
            self.tell_lobby()
            return
        self.owed += dt
        while self.owed >= STEP:
            w.tick(STEP)
            self.owed -= STEP
        self.listen()
        if now - self.told_at >= (VIEWS if w.phase != "over" else OVER_VIEWS) or (w.phase == "over"
                and self.part.phase() != "over"):
            self.told_at = now
            self.part.take(w.view(self.me, self.part.since), now)
            for s in self.seats.values():
                if s.wire is not None and s.n and not s.wire.out:
                    self.view_to(s)

    def arrives(self, url, wire, msg, now):
        """One that was asked has come (or come back)."""
        s = self.seats.get(url)
        if s is None or s.how not in ("asked", "in") or msg.get("v") != ROTTEN_V:
            wire.bye({"end": "It needs updating" if s is not None and msg.get("v") != ROTTEN_V
                      else "That game is over"})
            return
        if s.wire is not None:
            s.wire.close("it came again")
        s.wire, new = wire, s.how == "asked"
        s.how, s.note = "in", ""
        if msg.get("colour") in COLOURS and new:
            s.colour = msg["colour"]
        if new:
            self.news.append((url, "in"))
        if self.world is not None and s.n:
            self.world.comes_back(s.n)
            self.deal(s)
        self.shown = None                              # (it's told who's playing, with the others)

    def hear(self, s, now):
        """What one of them has said since the last look; and whether it's still there."""
        wire = s.wire
        while wire.news:
            msg = wire.news.popleft()
            if msg.get("bye"):
                wire.close("it left")
                s.wire, s.how, s.note = None, "ask", "Left"
                if self.world is not None and s.n:
                    self.world.plays_on(s.n)
                s.n = 0
                self.news.append((s.url, "left"))
                return
            if msg.get("colour") in COLOURS and self.world is None:
                s.colour = msg["colour"]
            elif self.world is not None and s.n:
                why = self.hears(s.n, msg)
                if why:
                    wire.send({"no": why})
        if not wire.look(now):
            print(f"rotten: lost {s.name}: {wire.over}", flush=True)
            s.wire, s.lost_at = None, now
            if self.world is not None and s.n:         # (it plays on by itself, till it's back)
                self.world.plays_on(s.n)

    def tell_lobby(self):
        """Who's playing, and how: told to the others as it changes."""
        shown = (self.with_us(), dict(self.rules))
        if shown != self.shown:
            self.shown = shown
            for s in self.seats.values():
                if s.wire is not None:
                    s.wire.send({"lobby": self.lobby(s.url)})

    def listen(self):
        """What's said in a meeting by one that's another Pietato's bot: for it to say out loud."""
        for c, what, _, more in self.world.events:
            if c <= self.heard:
                continue
            self.heard = c
            if what == "say":
                s = next((s for s in self.seats.values() if s.n == more["who"] and s.how == "bot"), None)
                if s is not None:
                    about = self.world.by.get(more["about"])
                    self.lines.append((s.url, words(more["kind"], about.name if about else "", more["room"])))

    def close(self, why=""):
        """It's over, for all of them."""
        for s in self.seats.values():
            if s.wire is not None:
                s.wire.bye({"end": why or f"{self.name} ended the game"})
                s.wire = None
        if self.host is not None:
            self.host.close()
            self.host = None
        self.world = self.part = None


class Guest:
    """One that's joined another's game."""

    def __init__(self, addr, port, key, colour, rng=None):
        self.addr, self.port, self.key, self.colour, self.rng = addr, port, key, colour, rng
        self.wire, self.fresh, self.joining = None, None, False
        self.lobby, self.part, self.over = None, None, ""   # (who's playing; its part, in a game; why it's over)
        self.tried_at = self.here_at = time.monotonic()
        self.been = False                              # it's been in, at least once
        self.join()

    def join(self):
        """To the one that started it, on a thread of its own."""
        self.joining, self.tried_at = True, time.monotonic()

        def go():
            sock = None
            try:
                sock = socket.create_connection((self.addr, self.port), timeout=4.0)
                sock.sendall(json.dumps({"key": self.key, "v": ROTTEN_V, "colour": self.colour}).encode() + b"\n")
                self.fresh = Wire(sock).start()
            except OSError as ex:
                print(f"rotten: couldn't get to it ({ex})", flush=True)
                if sock is not None:
                    sock.close()
            self.joining = False
        threading.Thread(target=go, daemon=True, name="rotten-join").start()

    def tell(self, msg):
        if self.wire is not None:
            self.wire.send(msg)

    def lost(self, now):
        """It can't be heard just now (it's trying to come back)."""
        return self.wire is None and now - self.here_at > 1.0

    def tick(self, now):
        if self.over:
            return
        fresh, self.fresh = self.fresh, None
        if fresh is not None:
            self.wire = fresh
        if self.wire is None:
            if now - self.here_at > BACK:
                self.over = "The game couldn't be reached" if not self.been else "Lost the game"
            elif not self.joining and now - self.tried_at > 1.0:
                self.join()
            return
        wire = self.wire
        try:
            while wire.news and not self.over:
                self.hear(wire.news.popleft(), now)
        except (TypeError, ValueError, LookupError, AttributeError) as ex:
            print(f"rotten: what it says makes no sense here: {ex!r}", flush=True)
            self.leave()
            self.over = "The game went wrong"
        if self.over:
            return
        if wire.look(now):
            self.here_at = now
        else:                                          # (gone: back to it, then)
            print(f"rotten: lost the game: {wire.over}", flush=True)
            self.wire, self.tried_at = None, now

    def hear(self, msg, now):
        if isinstance(msg.get("lobby"), dict):
            self.been = True
            self.lobby, self.part = msg["lobby"], None
        elif isinstance(msg.get("cast"), list):
            self.been = True
            self.part = Part(farmhouse(), self.tell, self.rng)
            self.part.cast = {c[0]: (str(c[1]), str(c[2]), bool(c[3])) for c in msg["cast"]}
        elif isinstance(msg.get("view"), dict) and self.part is not None:
            self.part.take(msg["view"], now)
        elif "no" in msg and self.part is not None:
            self.part.news.append([0, "no", {"why": str(msg["no"])[:80]}])
        elif "end" in msg:
            self.over = str(msg["end"])[:80] or "The game's over"
            self.wire.close("it's over")

    def recolour(self, colour):
        self.colour = colour
        self.tell({"colour": colour})

    def leave(self):
        """Out of it, by its own choice."""
        wire, self.over = self.wire, self.over or "You left"
        if wire is not None and not wire.over:
            wire.bye({"bye": 1})
