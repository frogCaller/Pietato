"""A whole film that comes in pieces (HLS), played from here: one of Plex's own free ones (plexfree.py).

ahead.py plays a stream that's still coming, and begins it afresh each time. A film's all there from the start, and it's
played from one place and then from another: each time you go on or back in it (its player can't: FFmpeg 6.1, for one,
finds nothing at all when it's sent to a place in a film whose pieces are MP4's), and after each break. So for as long
as you're watching, it's threaded through here, on this machine (127.0.0.1):

  Its lists, the picture's and the sound's, are fetched once, and so is the header piece each begins with. The player's
  given lists that begin at your place, and has everything in them from here.
  Wound to another place, what's in hand of it already is there at once. The rest is on its way at once, the picture's
  pieces beside the sound's, and before the player's even begun again, while you're still pressing ▶.
  The sound's first piece is cut to begin when the picture does (mp4cut.py). The pieces of the two needn't begin
  together: at 23.976 pictures a second, they hardly ever do. And mplayer plays the two as they come: any that began
  apart stay apart.

A piece that can't be had is asked for again until it can: the picture stands still meanwhile, and goes on. A film this
can't make anything of, the player's told so, and it's played as another stream would be (screens/plexfree.py)."""
import bisect
import http.client
import http.server
import re
import secrets
import threading
import time

from . import mp4cut
from .ahead import (BEGIN_SLACK, FIRST_WAIT, LIST_WAIT, PIECE_LONGEST, PIECE_WAIT, TAKE, URI, Ahead, No, Server, Wire,
                    begin_together, ext_of, film_pieces, joined, names_here)
from .util import clock as told

REEL_SECS = 45.0             # seconds of the film beyond where the player is, fetched
REEL_MORE = 20.0             # ...and what's here already of this much after that is kept (you've gone back a little)
REEL_BYTES = 24 << 20        # ...and no more than this of it
REEL_LOOK = 8.0              # of a place that's only being got ready for: this much, first
REEL_BEHIND = 3              # pieces of each list kept behind the last the player asked for (it asks one ahead): going
                             # back a little is as quick
REEL_WIRES = 3               # pieces fetched at once, at most: one of the picture's, one of the sound's, and the next
                             # of one of them that's nearly here (or the first of the place you're off to)
REEL_READY = 25.0            # seconds a place may take to be got ready
REEL_WAIT = 90.0             # ...and the player's kept waiting for a piece that can't be had
REEL_AGAIN = (0.5, 1.0, 2.0, 4.0)    # ...before a piece that couldn't be had is asked for again (then every 4), and
                             # before any is, once that many in a row couldn't (the network's away)
REEL_NOES = 3                # times its server says no to a piece, before it's done without
REEL_RENEW = 60.0            # seconds between asking for a list again, because a piece wasn't where it said
REEL_NEARLY = 256 << 10      # bytes: a piece with no more than this of it to come is nearly here. (One nobody wants any
                             # more, with more to come than that, isn't waited for)
REEL_NEAR = 0.02             # seconds: a piece that ends or begins this near a moment ends or begins there
REEL_SAY = 30.0              # ...between saying in the log that its pieces come slower than they're played


class Unwanted(Exception):
    """(You've gone somewhere else in the film: this piece isn't waited for.)"""


class FilmList:
    """One of the film's lists, the picture's (that with the film's sound in it, where that isn't apart) or the
    sound's: its pieces, and when each comes."""

    def __init__(self, number, link):
        self.number, self.link = number, link
        self.top = []                    # what it says of itself
        self.starts = []                 # when each piece begins (seconds), and where the last one ends
        self.of = []                     # each piece: (its link, the part of that it is, its header piece's number,
                                         # what's said before it)
        self.heads = []                  # its header pieces: (link, part)
        self.said = []                   # ...and what's in them
        self.renewed = -REEL_RENEW       # when it was last asked for again

    def read(self, base, text):
        """Read from its words (base: where they really came from). An OSError: it isn't a whole film's."""
        film = film_pieces(text)
        if film is None:
            raise OSError("not a whole film's list")
        heads, of, end = {}, [], 0.0
        for at, lines in film[1]:
            part = head = None
            before, end = [], at
            for line in lines[:-1]:
                if line.startswith("#EXT-X-BYTERANGE:"):
                    long, _, begins = line.split(":", 1)[1].partition("@")
                    part = int(begins), int(long)
                    continue
                if line.startswith("#EXT-X-MAP"):
                    link, its = URI.search(line), re.search(r'BYTERANGE="(\d+)(?:@(\d+))?"', line)
                    if link is None:
                        raise OSError("a header piece that's nowhere")
                    its = (int(its[2] or 0), int(its[1])) if its else None
                    head = heads.setdefault((joined(base, link[1]), its), len(heads))
                    continue
                if line.startswith("#EXTINF"):
                    end = at + float(line[8:].split(",")[0])
                before.append(URI.sub(lambda m: f'URI="{joined(base, m[1])}"', line))
            of.append((joined(base, lines[-1]), part, head, before))
        if self.of and len(of) != len(self.of):
            raise OSError("another film's list")
        self.top, self.starts = film[0], [at for at, _ in film[1]] + [end]
        self.of, self.heads = of, sorted(heads, key=heads.get)

    def at(self, when):
        """The piece that has a moment in it."""
        return min(max(bisect.bisect_right(self.starts, when) - 1, 0), len(self.of) - 1)

    def locked(self, n):
        """Whether piece n is (its bytes are no use, till the player's unlocked them)."""
        return any(x.startswith("#EXT-X-KEY") and "METHOD=NONE" not in x for x in self.of[n][3])

    def head(self, n):
        """The header piece that piece n goes by, or None."""
        k = self.of[n][2]
        return None if k is None else self.said[k]

    def listed(self, begin, late=0.0):
        """The list as the player's given it: from piece number begin on (and that one's first late seconds cut)."""
        first = next((int(x.split(":", 1)[1]) for x in self.top if re.fullmatch(r"#EXT-X-MEDIA-SEQUENCE:\d+", x)), 0)
        out = [x for x in self.top if not x.startswith(("#EXT-X-MEDIA-SEQUENCE", "#EXT-X-START"))]
        out.insert(1, f"#EXT-X-MEDIA-SEQUENCE:{first + begin}")
        was, key = None, []
        for n in range(begin, len(self.of)):
            link, _, head, before = self.of[n]
            by = [x for x in before if x.startswith("#EXT-X-KEY")]
            if by != key:
                out += by
                key = by
            if head != was:
                out.append(f'#EXT-X-MAP:URI="h{self.number}-{head}.mp4"')
                was = head
            for x in before:
                if n == begin and late and x.startswith("#EXTINF"):
                    x = f"#EXTINF:{max(self.starts[n + 1] - self.starts[n] - late, 0.01):.3f},"
                if x not in by:
                    out.append(x)
            out.append(f"p{self.number}-{n}.{ext_of(link, head is not None)}")
        return "\n".join(out + ["#EXT-X-ENDLIST"]) + "\n"


class Bit:
    """A piece: fetched, or being fetched, and handed to the player as far as it's come."""

    def __init__(self):
        self.cond = threading.Condition()
        self.data, self.size, self.kind = bytearray(), None, None      # size: how long it'll be, once that's said
        self.coming = self.done = self.gone = False    # it's on its way; it's all here; it's not to be had
        self.let_go = False                            # it's on its way, and nobody wants it any more
        self.readers = 0                               # how many are waiting for it, or reading it
        self.tries, self.noes, self.again = 0, 0, 0.0  # how often it couldn't be had, or was refused; when it's asked
                                                       # for again


class Place:
    """A place in the film the player's sent to (wanted: seconds). past: where it was, for one you've gone on or back
    to from there."""

    def __init__(self, number, wanted, past, lists):
        self.number, self.wanted, self.past = number, wanted, past
        self.begin = []                                # the piece each list begins with (none: that isn't known yet)
        self.at = [None] * lists                       # ...and the last of each that the player's asked for
        self.began, self.shown = 0.0, None             # when in the film that is, as its list has it; and as its
                                                       # pieces' own clock has it (None: they don't say)
        self.cut, self.late = None, 0.0                # the sound's first piece, cut to begin then; and by how much
        self.ready = threading.Event()                 # all that's known
        self.over = False                              # the player's gone from here
        self.played = 0.0                              # when it began to play from here


class Reel:
    """One film, for as long as it's being watched. start(), and then for each place in it: wind() as soon as that's
    known, which gets it ready; play(), for the address the player's to be given. close(): it's not being watched any
    more. link: its stream's own address; first: its first list, if that's one of lists (cut down to one version of it,
    its links whole)."""

    def __init__(self, link, first=None, agent=None, clock=time.monotonic):
        self.link, self.first, self.agent, self.clock = link, first, agent, clock
        self.lists = [FilmList(k, x) for k, x in enumerate(self.links())]
        self.home = names_here(link)                   # (one on this machine itself)
        self.token, self.jar = secrets.token_urlsafe(9), {}
        self.lock = threading.RLock()
        self.more = threading.Condition(self.lock)     # there may be something to fetch
        self.unread = list(self.lists)                 # the lists nobody's fetching yet, and
        self.reading = len(self.lists)                 # how many aren't read yet
        self.opened, self.ok = threading.Event(), False    # they've all been read (or one couldn't be); and were
        self.bits = {}                                 # (list's number, piece's number) -> Bit: those in hand, or to be
        self.count, self.now, self.next = 0, None, None    # its places: the one that's playing, and one got ready for
        self.closed, self.server = False, None
        self.misses, self.hush = 0, 0.0                # pieces in a row that couldn't be had; none's asked for till...
        self.slow_said = -REEL_SAY

    def links(self):
        """Its lists' own addresses: the picture's, and the sound's where that's apart."""
        lines = (self.first or "").splitlines()
        picture = next((x for x in lines if x and not x.startswith("#")), None)
        if picture is None:
            return [self.link]
        sound = next((URI.search(x) for x in lines if x.startswith("#EXT-X-MEDIA:") and "TYPE=AUDIO" in x), None)
        return [picture] + ([sound[1]] if sound else [])

    # -- starting and stopping -------------------------------------------------------------------------------------
    def start(self):
        """Its lists on their way. False: there's no address to be had for it here."""
        try:
            self.server = Server(("127.0.0.1", 0), handler(self))
        except OSError:
            return False
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
        for _ in range(REEL_WIRES):
            threading.Thread(target=self.work, daemon=True).start()
        return True

    def close(self):
        with self.lock:
            self.closed = True
            self.leave(self.now)
            self.leave(self.next)
            self.more.notify_all()
            bits, self.bits = list(self.bits.values()), {}
        self.opened.set()
        for b in bits:
            with b.cond:
                b.cond.notify_all()
        server, self.server = self.server, None
        if server is not None:
            threading.Thread(target=lambda: (server.shutdown(), server.server_close()), daemon=True).start()

    @property
    def broken(self):
        """Its lists couldn't be had, or this can make nothing of them."""
        return self.opened.is_set() and not self.ok

    # -- a place in it ---------------------------------------------------------------------------------------------
    def wind(self, at, past=None):
        """A place in the film (seconds) got ready: the player's about to be sent there. past: where it is now, for one
        you've gone on or back to."""
        with self.lock:
            if self.next is None or self.next.wanted != at:
                self.leave(self.next)
                self.count += 1
                self.next = Place(self.count, at, past, len(self.lists))
                if self.ok:
                    self.aim(self.next)
                threading.Thread(target=self.settle, args=(self.next,), daemon=True).start()
            return self.next

    def aim(self, place):
        """(The lock's held.) Which piece of each list a place begins with. Of the picture's, the one with your place in
        it: so nothing's missed. Gone on or back: the one that begins nearest (they're some seconds long), but one
        that's that way from where you were."""
        picture, wanted, past = self.lists[0], place.wanted, place.past
        n = picture.at(wanted + BEGIN_SLACK) if wanted > 0 else 0
        if past is not None and wanted > 0:
            starts, last = picture.starts, len(picture.of) - 1
            n = min((k for k in (n, n + 1) if k <= last), key=lambda k: abs(starts[k] - wanted))
            while wanted > past >= starts[n] and n < last:
                n += 1
            while wanted < past <= starts[n] and n > 0:
                n -= 1
        place.began = picture.starts[n]
        place.begin = [n] + [s.at(place.began + REEL_NEAR) for s in self.lists[1:]]
        self.tidy()

    def play(self, at, past=None):
        """The address to give the player, for the film from there on."""
        with self.lock:
            place = self.wind(at, past)
            self.leave(self.now)
            self.now, self.next, place.played = place, None, self.clock()
            self.tidy()
            return (f"http://127.0.0.1:{self.server.server_address[1]}/{self.token}/{place.number}/"
                    + ("film.m3u8" if len(self.lists) > 1 else "l0.m3u8"))

    def rest(self):
        """Its player's stopped (there's something else on, for now): only what's got ready for is kept."""
        with self.lock:
            self.leave(self.now)
            self.now = None
            self.tidy()

    def leave(self, place):
        """The player's gone from there."""
        if place is not None:
            place.over = True
            place.ready.set()

    @property
    def begun_at(self):
        """Where in the film the player began (seconds): the piece with the place it was sent to in it."""
        return self.now.began if self.now is not None else 0.0

    def base(self, pos):
        """What to add to where the player says it is, for where that is in the film: it goes by the pieces' own clock
        (the film's, if they don't say what they go by), or counts from where it began."""
        place = self.now
        if place is None:
            return 0.0
        shown = place.began if place.shown is None else place.shown
        return place.began - shown if abs(pos - shown) <= abs(pos) else place.began

    def settle(self, place):
        """(A thread.) A place got ready: the pieces to begin with, and the sound's cut."""
        t0 = self.clock()
        try:
            if self.opened.wait(REEL_READY + FIRST_WAIT) and self.ok and not place.over:
                with self.lock:
                    if not place.begin:
                        self.aim(place)
                if not self.together(place) and len(self.lists) > 1 and not place.over:
                    starts = [(None, [(at, None) for at in s.starts[:-1]]) for s in self.lists]
                    with self.lock:                    # (it can't be cut: from where the two do begin together)
                        place.begin = begin_together(starts, place.began)
                        place.began, place.shown = self.lists[0].starts[place.begin[0]], None
                        self.tidy()
        except Exception as ex:                        # (played as it is, then)
            print(f"reel: a place that couldn't be got ready ({ex!r})", flush=True)
        if self.ok and not place.over:                 # (what a film that's slow to go on comes from, if it's this)
            print(f"reel: ready to go on from {told(place.began)} after {self.clock() - t0:.1f} s", flush=True)
        place.ready.set()

    def together(self, place):
        """The sound's first piece, cut to begin when the picture's does. False: they don't say, or it can't be."""
        picture, sound = self.lists[0], self.lists[1] if len(self.lists) > 1 else None
        n = place.begin[0]
        if picture.locked(n) or (sound and sound.locked(place.begin[1])):
            return False
        head = mp4cut.head_of(picture.head(n) or b"")
        when = head and self.piece(place, picture, n, lambda data, done: mp4cut.begins(data, head))
        if when is None:
            return False
        place.shown = when
        if sound is None:
            return True
        n = place.begin[1]
        for _ in range(4):                             # (the piece that has that moment in it, by its own clock)
            head = mp4cut.head_of(sound.head(n) or b"")
            data = head and self.piece(place, sound, n, lambda data, done: bytes(data) if done else None)
            span = data and mp4cut.span(data, head)
            if not span:
                return False
            if when < span[0] - REEL_NEAR and n > 0:
                n -= 1
            elif when >= span[1] - REEL_NEAR and n + 1 < len(sound.of):
                n += 1
            else:
                break
        else:
            return False
        cut = mp4cut.cut(data, head, when)
        if cut is None:
            return False
        with self.lock:
            place.cut, place.late, place.begin[1] = cut, max(when - span[0], 0.0), n
        return True

    def piece(self, place, lst, n, look):
        """What look makes of a piece (its data so far, whether that's all of it), as soon as it makes something of it;
        None if it never does."""
        b = self.want(lst, n)
        until = self.clock() + REEL_READY
        try:
            with b.cond:
                while True:
                    got = look(b.data, b.done)
                    if got is not None or b.done or b.gone or place.over or self.closed or self.clock() > until:
                        return got
                    b.cond.wait(0.5)
        finally:
            self.done_with(b)

    # -- what to fetch ---------------------------------------------------------------------------------------------
    def want(self, lst, n):
        """A piece somebody's waiting for."""
        with self.lock:
            b = self.bits.setdefault((lst.number, n), Bit())
            b.readers += 1
            b.let_go = False
            self.more.notify_all()
            return b

    def done_with(self, b):
        with self.lock:
            b.readers -= 1

    def on(self, place, secs, back=0):
        """[(when it comes, its list, its number)]: the pieces for a place, from where the player is there (or back
        pieces before that), for secs on; the soonest needed first."""
        if place is None or not place.begin:
            return []
        at = [b if a is None else a for a, b in zip(place.at, place.begin)]
        here = min(s.starts[n] for s, n in zip(self.lists, at))
        out = []
        for s, n in zip(self.lists, at):
            n = max(n - back, 0)
            while n < len(s.of) and (s.starts[n] < here + secs):
                out.append((s.starts[n], -s.number, n))    # (the sound's before the picture's: it's soon here)
                n += 1
        return [(t, self.lists[-k], n) for t, k, n in sorted(out)]

    def tidy(self):
        """(The lock's held.) What's no use to any place let go of, and whoever fetches told there may be more to do."""
        keep = {(s.number, n) for place in (self.now, self.next)
                for _, s, n in self.on(place, REEL_SECS + REEL_MORE, REEL_BEHIND)}
        for key, b in list(self.bits.items()):
            b.let_go = key not in keep and not b.readers
            if b.let_go and not b.coming:
                del self.bits[key]
        self.more.notify_all()

    def pick(self):
        """(The lock's held.) The next piece to fetch: (its list, its number, it), or None. One of each list's at a
        time, in the order they're needed, so that each comes as soon as it can: and the next as that's nearly here."""
        now = self.clock()
        if now < self.hush:
            return None
        held = sum(max(len(b.data), b.size or 0) for b in self.bits.values())
        looks = [(True, self.on(self.next, REEL_LOOK)), (False, self.on(self.now, REEL_SECS)),
                 (False, self.on(self.next, REEL_SECS))]
        known = {(s.number, n) for _, look in looks for _, s, n in look}
        apart = [(0, self.lists[k], n) for (k, n), b in self.bits.items() if b.readers and (k, n) not in known]
        for must, look in [(True, apart)] + looks:
            busy = set()
            for _, lst, n in look:
                b = self.bits.get((lst.number, n))
                if b is not None and b.coming and (b.size is None or b.size - len(b.data) > REEL_NEARLY):
                    busy.add(lst.number)
                if lst.number in busy or b is not None and (b.coming or b.done or b.gone or now < b.again):
                    continue
                if held >= REEL_BYTES and not must and not (b is not None and b.readers):
                    continue                           # (no room: but for one that's being waited for, always)
                if b is None:
                    b = self.bits[lst.number, n] = Bit()
                b.coming, b.let_go = True, False
                return lst, n, b
        return None

    def work(self):
        """(A thread, one of REEL_WIRES.) The film's lists, and then its pieces, one after another."""
        wire = Wire(self.agent, self.jar, self.home)
        try:
            while True:
                with self.lock:
                    if self.closed:
                        return
                    lst = self.unread.pop(0) if self.unread else None
                    got = self.pick() if lst is None and self.ok else None
                    if lst is None and got is None:
                        self.more.wait(1.0)
                        continue
                if lst is not None:
                    self.open(lst, wire)
                else:
                    self.fetch(*got, wire)
        except Exception as ex:                        # (nothing here's meant to come to this)
            print(f"reel: a thread of it stopped ({ex!r})", flush=True)
        finally:
            wire.close()

    def open(self, lst, wire):
        """One of its lists fetched and read, and the header pieces it names. The last of them: it's opened."""
        ok = False
        for wait in (0.0, *REEL_AGAIN[:2]):
            time.sleep(wait)
            if self.closed:
                break
            try:
                lst.read(*Ahead.list_text(lst.link, wire, FIRST_WAIT))
                lst.said = [self.header(wire, *x) for x in lst.heads]
                ok = True
                break
            except (http.client.HTTPException, OSError, ValueError) as ex:
                print(f"reel: a list that couldn't be had ({type(ex).__name__})", flush=True)
                if self.opened.is_set():
                    break
        with self.lock:
            self.reading -= 1
            if not ok or not self.reading:
                self.ok = ok and not self.opened.is_set()
                self.opened.set()
            self.more.notify_all()

    @staticmethod
    def header(wire, link, part):
        """A header piece: what's in it."""
        base, resp = wire.get(link, LIST_WAIT, part)
        size, data = resp.getheader("Content-Length"), resp.read(1 << 20)
        if not resp.isclosed():
            wire.drop(base)
        if resp.status != (206 if part else 200) or len(data) != (part[1] if part else int(size or len(data))):
            raise OSError("a header piece that couldn't be had")
        return data

    def fetch(self, lst, n, b, wire):
        """A piece fetched: what's come of it is the player's as it comes."""
        link, part = lst.of[n][:2]
        base, began, ex = link, self.clock(), None
        try:
            base, resp = wire.get(link, PIECE_WAIT, part)
            size = resp.getheader("Content-Length")
            size = int(size) if size and size.isdigit() else None
            if resp.status != (206 if part else 200):
                raise (No if 200 <= resp.status < 500 else OSError)(f"it said {resp.status}")
            if (size or 0) > REEL_BYTES or part and size not in (None, part[1]):
                raise No("too big to hold")
            with b.cond:
                b.size, b.kind = size, resp.getheader("Content-Type")
            while True:
                chunk = resp.read(TAKE)
                if not chunk:
                    break
                with b.cond:
                    b.data += chunk
                    b.cond.notify_all()
                if self.closed or (b.let_go and (size is None or size - len(b.data) > REEL_NEARLY)):
                    raise Unwanted
                if len(b.data) > REEL_BYTES or self.clock() > began + PIECE_LONGEST:
                    raise OSError("too long in coming")
            if size is not None and len(b.data) != size:
                raise OSError("cut short")
            took, now = self.clock() - began, self.clock()
            if took > max(lst.starts[n + 1] - lst.starts[n], 1.0) and now > self.slow_said + REEL_SAY:
                self.slow_said = now                   # (a film that stops and starts comes from this)
                print(f"reel: its pieces come slower than they're played: {took:.1f} s for "
                      f"{lst.starts[n + 1] - lst.starts[n]:.1f} s of the {'sound' if lst.number else 'picture'} "
                      f"({len(b.data) * 8 / took / 1e6:.1f} Mbps)", flush=True)
        except Exception as was:                       # (whatever went wrong: it isn't to be had for now)
            ex = was
            try:
                wire.drop(base)
            except ValueError:                         # (that was no link at all)
                pass
        with self.lock:
            with b.cond:
                b.coming, b.done = False, ex is None
                if ex is None or isinstance(ex, No):   # (they're answering)
                    self.misses = 0
                if ex is not None:
                    b.data, b.size = bytearray(), None
                    if not isinstance(ex, Unwanted):
                        b.again = self.clock() + REEL_AGAIN[min(b.tries, len(REEL_AGAIN) - 1)]
                        b.tries, b.noes = b.tries + 1, b.noes + isinstance(ex, No)
                        b.gone = b.noes >= REEL_NOES
                        if not isinstance(ex, No):
                            self.misses += 1
                            self.hush = self.clock() + (REEL_AGAIN[min(self.misses - 2, len(REEL_AGAIN) - 1)]
                                                        if self.misses > 1 else 0.0)
                b.cond.notify_all()
            self.tidy()
        if isinstance(ex, No):
            self.renew(lst, wire)

    def renew(self, lst, wire):
        """A piece wasn't where its list said: the list asked for again (its links may have been good for a while only),
        now and then."""
        with self.lock:
            if self.clock() < lst.renewed + REEL_RENEW:
                return
            lst.renewed = self.clock()
        try:
            lst.read(*Ahead.list_text(lst.link, wire, LIST_WAIT))
        except (http.client.HTTPException, OSError, ValueError):
            pass

    # -- the player's asking ---------------------------------------------------------------------------------------
    def place(self, number):
        """The place a player that's asking was sent to. None: it's been told to go since."""
        place = self.now
        return place if place is not None and place.number == number and not place.over and not self.closed else None

    def given(self, place, name):
        """One of the lists, as the player's given it (its words), or a header piece. None: there's none to give."""
        self.opened.wait(3 * FIRST_WAIT)
        if not self.ok:
            return None
        if name == "film.m3u8":
            out = []
            for line in self.first.splitlines():
                if line.startswith("#EXT-X-MEDIA:"):
                    line = URI.sub('URI="l1.m3u8"', line)
                out.append(line if not line or line.startswith("#") else "l0.m3u8")
            return "\n".join(out) + "\n"
        kind, k, n = name[0], int(name[1]), re.sub(r"\D.*", "", name[3:])
        if k >= len(self.lists):
            return None
        if kind == "h":
            return self.lists[k].said[int(n)] if n and int(n) < len(self.lists[k].said) else None
        place.ready.wait(REEL_READY)
        return self.lists[k].listed(place.begin[k], place.late if k else 0.0) if place.begin else None

    def asked(self, place, k, n):
        """The piece the player's asking for (on its way by now); its bytes, for the one that's been cut; None: there's
        none such."""
        with self.lock:
            if k >= len(self.lists) or n >= len(self.lists[k].of) or not place.begin:
                return None
            place.at[k] = n
            b = place.cut if k and n == place.begin[1] and place.cut else self.want(self.lists[k], n)
            self.tidy()
            return b


REEL_NAME = re.compile(r"film\.m3u8|l\d\.m3u8|h\d-\d+\.mp4|p(\d)-(\d+)\.\w+")


def handler(reel):
    class Asked(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True                 # (what's said of a thing and the thing itself: together)

        def log_message(self, *a):
            pass

        def do_GET(self):
            parts = self.path.split("?")[0].strip("/").split("/")
            ours = len(parts) == 3 and secrets.compare_digest(parts[0], reel.token)
            name = REEL_NAME.fullmatch(parts[2]) if ours else None
            place = reel.place(int(parts[1])) if name and parts[1].isdigit() else None
            if place is None:
                return self.send_error(404)
            if name[1] is None:
                body = reel.given(place, name[0])
                if body is None:
                    return self.send_error(504)
                a_list = isinstance(body, str)
                return self.whole(body.encode() if a_list else body,
                                  "application/vnd.apple.mpegurl" if a_list else "video/mp4")
            k, n = int(name[1]), int(name[2])
            b = reel.asked(place, k, n)
            if b is None:
                return self.send_error(404)
            if isinstance(b, bytes):
                return self.whole(b, "audio/mp4")
            try:
                self.give(place, b)
            finally:
                reel.done_with(b)

        def whole(self, body, kind):
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def give(self, place, b):
            """A piece, as it comes. (It isn't waited for to say how long it is: the player asks for the one after this
            too, as it begins on this one.)"""
            with b.cond:
                size, gone = len(b.data) if b.done else b.size, b.gone
            if gone:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", b.kind or "video/mp4")
            if size is None:
                self.send_header("Transfer-Encoding", "chunked")
            else:
                self.send_header("Content-Length", str(size))
            self.end_headers()
            sent, over = 0, False
            while not over:
                until = time.monotonic() + REEL_WAIT
                with b.cond:
                    while (len(b.data) <= sent and not (b.done or b.gone or place.over or reel.closed)
                           and time.monotonic() < until):
                        b.cond.wait(0.5)
                    chunk = bytes(b.data[sent:sent + (256 << 10)])
                    over = b.done and sent + len(chunk) >= len(b.data)
                if not chunk and not over:             # (it never came: said by ending here)
                    self.close_connection = True
                    return
                if chunk:
                    self.wfile.write(chunk if size is not None else b"%x\r\n%b\r\n" % (len(chunk), chunk))
                    sent += len(chunk)
            if size is None:
                self.wfile.write(b"0\r\n\r\n")
            elif sent != size:
                self.close_connection = True
    return Asked
