"""A whole film that comes in pieces, threaded through here to the player (pitato/reel.py), and its sound cut to begin
with its picture (pitato/mp4cut.py).

First the cutting, on pieces made up here byte by byte: when a piece begins and ends, by its own clock, however it says
so; the sound before a moment taken out of it, and what's left just as it was; what isn't a piece like that left alone.

Then a made-up film (its picture in pieces of 6.006 s, as at 23.976 pictures a second, and its sound in pieces of 6),
from a server on this machine that can be slow, drop you, or say no. Its lists and header pieces are fetched once,
however often you go somewhere else in it. The player's lists begin at your place, picture and sound at the same moment.
Gone on a little, what's in hand isn't fetched again; anywhere else, it's on its way before the player's begun again.
On or back lands on the nearest piece, and never the wrong way. One piece of each list's fetched at a time, and one
nobody wants any more is let go of. A piece that can't be had is asked for again till it can; one that's refused, by a
new link, and then done without. No more's held than there's room for. A film that's all in one file; one whose pieces
aren't MP4's; one that isn't a whole film's. Closed, it leaves nothing running.

And, where mplayer and FFmpeg are, the real thing: the sound and the picture together from the first moment, wherever
it's begun."""
import collections, http.client, http.server, os, re, shutil, socketserver, struct, subprocess, sys, threading, time
import urllib.error, urllib.request
from paths import SP, ROOT  # noqa: E402  (this test's folder of work; Pietato's)
sys.path.insert(0, ROOT)
from pitato import mp4cut, reel as REEL
from pitato.plex import PLEX_SYNC

S = SP + "/t_reel"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=5.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return bool(cond())


# ---- pieces of a film, made up ---------------------------------------------------------------------------------------
def box(kind, *inside):
    inside = b"".join(inside)
    return struct.pack(">I4s", len(inside) + 8, kind) + inside


def header(scale, edit=None, secs=0, size=0, tracks=1, long=False):
    """A list's header piece. edit: its edit list, [(ticks of nothing, or how long, in 1000ths; where it begins)]."""
    mdhd = struct.pack(">IQQIQ", 1 << 24, 0, 0, scale, 0) if long else struct.pack(">IIIII", 0, 0, 0, scale, 0)
    edts = box(b"edts", box(b"elst", struct.pack(">II", 0, len(edit)),
                            *[struct.pack(">Iii", a, b, 1 << 16) for a, b in edit])) if edit else b""
    trak = box(b"trak", box(b"tkhd", bytes(84)), edts, box(b"mdia", box(b"mdhd", mdhd, bytes(4))))
    return box(b"ftyp", b"iso6", bytes(8)) + box(
        b"moov", box(b"mvhd", struct.pack(">IIIII", 0, 0, 0, 1000, 0), bytes(80)), trak * tracks,
        box(b"mvex", box(b"trex", struct.pack(">IIIIII", 0, 1, 1, secs, size, 0))))


def fragment(at, samples, how="each", long=True, shown=0, extra=b"", number=1, runs=1):
    """A moof and its mdat: samples of (ticks, bytes) from at on (ticks). how: where it says how long and how big they
    are: "each" (its own row), "all" (once, for all of them), "head" (not here: the header piece does)."""
    flags, tfhd = 0x20000, struct.pack(">I", 1)
    if how == "all":
        flags, tfhd = flags | 0x18, tfhd + struct.pack(">II", samples[0][0], len(samples[0][1]))
    tfdt = struct.pack(">IQ", 1 << 24, at) if long else struct.pack(">II", 0, at)
    per = -(-len(samples) // runs)
    lots = [samples[k:k + per] for k in range(0, len(samples), per)]

    def moof(size):
        out, gone = [], 0
        for lot in lots:
            row = [struct.pack(">IIi", t, len(b), shown) if how == "each" else b"" for t, b in lot]
            out.append(box(b"trun", struct.pack(">IIi", 0x1 | (0xB00 if how == "each" else 0) | 1 << 24, len(lot),
                                                size + 8 + gone), *row))
            gone += sum(len(b) for _, b in lot)
        return box(b"moof", box(b"mfhd", struct.pack(">II", 0, number)),
                   box(b"traf", box(b"tfhd", struct.pack(">I", flags), tfhd), box(b"tfdt", tfdt), extra, *out))
    return moof(len(moof(0))) + box(b"mdat", *[b for _, b in samples])


def inside(data, head):
    """What a player finds in a piece: [(when each sample's shown, in seconds; its bytes)]."""
    out = []
    for at, _, f in mp4cut.fragments(data, head):
        tick = f.at
        for r in f.runs:
            begins = at + r.offset
            for secs, size, shown, _ in r.samples:
                out.append((round((tick + shown + head.shift) / head.scale, 4), bytes(data[begins:begins + size])))
                tick, begins = tick + secs, begins + size
    return out


def sound(n, secs=1024, size=30):
    """n samples of sound, no two alike."""
    return [(secs, bytes([k % 251, k // 251]) * (size // 2)) for k in range(n)]


HEAD = mp4cut.head_of(header(48000))
plain = fragment(480000, sound(100))
check(f"a piece says when it begins, and ends ({mp4cut.span(plain, HEAD)})", mp4cut.begins(plain, HEAD) == 10.0
      and mp4cut.span(plain, HEAD) == (10.0, 10.0 + 100 * 1024 / 48000))
check("...when it begins, from its first few bytes alone; not from too few", mp4cut.begins(plain[:plain.index(b"mdat")],
      HEAD) == 10.0 and mp4cut.begins(plain[:200], HEAD) is None and mp4cut.begins(b"", HEAD) is None)
early = mp4cut.head_of(header(48000, [(500, -1), (90000, 1024)], long=True))
check(f"...by the clock it's played by: shown that much later, and its edit list ({mp4cut.begins(plain, early)})",
      mp4cut.begins(plain, early) == (480000 + 24000 - 1024) / 48000
      and mp4cut.begins(fragment(0, sound(3), shown=2002), mp4cut.head_of(header(24000))) == 2002 / 24000)
want = [x for x in inside(plain, HEAD) if x[0] >= 11.0 - 0.0107]
got = mp4cut.cut(plain, HEAD, 11.0)
check(f"cut at a moment: it begins with the sample nearest that ({inside(got, HEAD)[0][0]}), and the rest are as they "
      f"were ({len(inside(got, HEAD))} of 100)", inside(got, HEAD) == want and 50 < len(want) < 55)
ways = {
    "one length and size for all of them": (fragment(480000, sound(100), "all"), HEAD),
    "...said in the header piece": (fragment(480000, sound(100), "head"),
                                    mp4cut.head_of(header(48000, secs=1024, size=30))),
    "a short clock": (fragment(480000, sound(100), long=False), HEAD),
    "in several runs": (fragment(480000, sound(100), runs=4), HEAD),
    "several to a piece": (box(b"styp", b"msdh", bytes(4)) + box(b"sidx", bytes(32))
                           + b"".join(fragment(480000 + k * 25 * 1024, sound(100)[k * 25:k * 25 + 25], number=k)
                                      for k in range(4)), HEAD),
    "with more said of its samples": (fragment(480000, sound(100), extra=box(b"sbgp", b"roll", bytes(12))), HEAD)}
for what, (data, head) in ways.items():
    got = mp4cut.cut(data, head, 11.0)
    check(f"...{what}", got and inside(got, head) == want and b"sidx" not in got
          and [round(x, 4) for x in mp4cut.span(got, head)] == [want[0][0], round(mp4cut.span(plain, HEAD)[1], 4)])
check("...at its very beginning: all of it", inside(mp4cut.cut(plain, HEAD, 10.0), HEAD) == inside(plain, HEAD)
      and inside(mp4cut.cut(plain, HEAD, 3.0), HEAD) == inside(plain, HEAD))
not_so = {"after its end": (plain, HEAD, 13.0), "one that's cut short": (plain[:-10], HEAD, 11.0),
          "one that's locked": (fragment(480000, sound(100), extra=box(b"senc", bytes(8))), HEAD, 11.0),
          "not a piece at all": (b"\x47" + bytes(5000), HEAD, 11.0), "nothing": (b"", HEAD, 11.0)}
check(f"what can't be cut isn't ({', '.join(not_so)})", all(mp4cut.cut(*x) is None for x in not_so.values()))
check("...and a header piece that's something else, or of a film with its sound in with its picture, says nothing",
      [mp4cut.head_of(x) for x in (b"", b"#EXTM3U", header(48000, tracks=2), header(48000)[:60], header(0))]
      == [None] * 5)


# ---- a film, and where it comes from ---------------------------------------------------------------------------------
class Shop:
    """Where a film comes from. files: path -> its bytes; slow: path -> seconds before it answers; no: path -> [what it
    answers instead, each time it's asked: a number (it says no), or "drop" (part of it, and then nothing)]; pace: bytes
    a second a big one comes at; away: nobody's answering. asked: [(path, when, when it had been sent, which connection,
    the part asked for)]."""

    def __init__(self):
        self.files, self.slow, self.no, self.pace, self.asked, self.away = {}, {}, {}, None, [], False
        self.busy, self.most, self.lock = collections.Counter(), collections.Counter(), threading.Lock()
        shop = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_GET(self):
                path, part = self.path.split("?")[0].lstrip("/"), self.headers.get("Range")
                row = [path, time.monotonic(), None, self.client_address[1], part]
                shop.asked.append(row)
                if shop.away:
                    self.close_connection = True
                    return
                kind = path.rsplit("-", 1)[0]
                with shop.lock:
                    shop.busy[kind] += 1
                    shop.most[kind] = max(shop.most[kind], shop.busy[kind])
                try:
                    time.sleep(shop.slow.get(path, 0))
                    no = shop.no.get(path)
                    no = no.pop(0) if no else None
                    data = shop.files.get(path)
                    if isinstance(no, int) or data is None:
                        self.send_error(no or 404)
                        return
                    if part:
                        a, _, z = part.split("=")[1].partition("-")
                        data = data[int(a):int(z) + 1]
                    self.send_response(206 if part else 200)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    if no == "drop":
                        self.wfile.write(data[:len(data) // 2])
                        self.close_connection = True
                        return
                    step = 32 << 10
                    for k in range(0, len(data), step):
                        self.wfile.write(data[k:k + step])
                        if shop.pace:
                            time.sleep(step / shop.pace)
                    row[2] = time.monotonic()
                except OSError:
                    pass
                finally:
                    with shop.lock:
                        shop.busy[kind] -= 1

        class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads, request_queue_size = True, 32

            def handle_error(self, request, client_address):
                pass
        self.srv = Srv(("127.0.0.1", 0), H)
        self.at = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def forget(self):
        self.asked.clear(), self.most.clear(), self.slow.clear(), self.no.clear()
        self.pace = None

    def got(self, kind=""):
        """The paths asked for (of one kind), in order."""
        return [a[0] for a in list(self.asked) if a[0].startswith(kind)]


SHOP = Shop()
PIECES, PIC, SND = 100, 6.006, 281.25 * 1024 / 48000   # (a sound piece: 281 or 282 samples of 1024: 6 s)
ENDS = [round(k * SND * 48000 / 1024) for k in range(PIECES + 1)]


def a_list(name, secs, more="", links=None):
    return (f"#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:7\n#EXT-X-MEDIA-SEQUENCE:0\n#EXT-X-PLAYLIST-TYPE:VOD\n"
            f'#EXT-X-MAP:URI="{name}-head.mp4"\n' + "".join(
                f"#EXTINF:{s:.3f},\n{more}{links[k] if links else f'{name}-{k}.m4s'}\n" for k, s in enumerate(secs))
            + "#EXT-X-ENDLIST\n").encode()


def a_film(size=60000):
    """The film: 100 pieces of picture and of sound, the picture's of about size bytes each."""
    SHOP.files.clear()
    SHOP.files.update({
        "pic-head.mp4": header(24000), "snd-head.mp4": header(48000),
        "pic.m3u8": a_list("pic", [PIC] * PIECES),
        "snd.m3u8": a_list("snd", [(b - a) * 1024 / 48000 for a, b in zip(ENDS, ENDS[1:])])})
    for k in range(PIECES):
        SHOP.files[f"pic-{k}.m4s"] = fragment(k * 144144, [(1001, bytes([k]) * (size // 144))] * 144, shown=2002)
        SHOP.files[f"snd-{k}.m4s"] = fragment(ENDS[k] * 1024, [(1024, struct.pack(">I", n) * 60)
                                                               for n in range(ENDS[k], ENDS[k + 1])])


FIRST = (f'#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="sound",DEFAULT=YES,'
         f'URI="{SHOP.at}/snd.m3u8"\n#EXT-X-STREAM-INF:BANDWIDTH=900000,RESOLUTION=640x360,AUDIO="sound"\n'
         f"{SHOP.at}/pic.m3u8\n")
PICHEAD, SNDHEAD = mp4cut.head_of(header(24000)), mp4cut.head_of(header(48000))


def threaded(first=FIRST, link="/film.m3u8"):
    r = REEL.Reel(SHOP.at + link, first)
    assert r.start()
    return r


def read(link, secs=20):
    with urllib.request.urlopen(link, timeout=secs) as r:
        return r.read()


class Viewer:
    """A player that's been given an address: the lists it finds there, and what it reads of them."""

    def __init__(self, address):
        self.at, self.lists, self.links = address.rsplit("/", 1)[0] + "/", {}, {}
        names = ["l0.m3u8"]
        if address.endswith("film.m3u8"):
            self.first = read(address).decode()
            names = re.findall(r'URI="(\w+\.m3u8)"', self.first) + [
                x for x in self.first.splitlines() if x and not x.startswith("#")]
        for name in names:
            body = read(self.at + name).decode()
            self.lists[name] = body
            self.links[name] = [x for x in body.splitlines() if x and not x.startswith("#")]

    def piece(self, k, n):
        """Piece n of list k, as it's given it."""
        return read(self.at + self.links[f"l{k}.m3u8"][n])

    def begins(self):
        """(When its picture begins, when its sound does, by their own clocks)."""
        return (round(inside(self.piece(0, 0), PICHEAD)[0][0], 3), round(inside(self.piece(1, 0), SNDHEAD)[0][0], 3))


a_film()
r = threaded()
r.wind(299)
v = Viewer(r.play(299))
check(f"its lists, as the player's given them, have everything from here ({sorted(v.lists)})", sorted(v.lists)
      == ["l0.m3u8", "l1.m3u8"] and SHOP.at not in v.first + "".join(v.lists.values())
      and 'AUDIO="sound"' in v.first and all("#EXT-X-ENDLIST" in x for x in v.lists.values()))
check(f"...they begin with the piece that has your place in it (the picture's {v.links['l0.m3u8'][0]}, "
      f"{r.begun_at:.2f} s in)", v.links["l0.m3u8"][0] == "p0-49.m4s" and len(v.links["l0.m3u8"]) == PIECES - 49
      and "#EXT-X-MEDIA-SEQUENCE:49" in v.lists["l0.m3u8"] and round(r.begun_at, 2) == 294.29)
pic, snd = v.begins()
check(f"...and the sound begins with the picture ({pic} s, {snd} s), though no piece of it does", abs(pic - snd) < 0.011
      and pic == 294.377 and "#EXT-X-MEDIA-SEQUENCE:49" in v.lists["l1.m3u8"])
rest = [inside(v.piece(1, k), SNDHEAD) for k in range(3)]
check("...it all follows, nothing missing and nothing twice", [x[1] for lot in rest for x in lot] == [
    struct.pack(">I", n) * 60 for n in range(ENDS[52] - sum(map(len, rest)), ENDS[52])])
check("...a header piece, and the picture's pieces, are as they come", read(v.at + "h0-0.mp4") == header(24000)
      and v.piece(0, 0) == SHOP.files["pic-49.m4s"] and v.piece(0, 1) == SHOP.files["pic-50.m4s"])
check(f"where it is in the film, by its pieces' own clock ({294.377 + r.base(294.377):.2f}), or counted from where it "
      f"began ({1.5 + r.base(1.5):.2f})", abs(294.377 + r.base(294.377) - r.begun_at) < 0.001
      and abs(1.5 + r.base(1.5) - r.begun_at - 1.5) < 0.001)
ahead_to = int(REEL.REEL_SECS / PIC)
check(f"...and it's fetched on ahead, {REEL.REEL_SECS:.0f} s of it, both lists", until(
    lambda: {f"pic-{49 + ahead_to}.m4s", f"snd-{49 + ahead_to}.m4s"} <= set(SHOP.got())))
time.sleep(0.3)
last = max(int(x.split("-")[1].split(".")[0]) for x in SHOP.got("pic-") if "head" not in x)
check(f"...and no further (to piece {last})", last <= 52 + ahead_to)

# ---- on, and back ----------------------------------------------------------------------------------------------------
SHOP.forget()
r.wind(310, 300)
v = Viewer(r.play(310, 300))
pic, snd = v.begins()
check(f"gone on 10 s: there at once, from what's in hand ({SHOP.got()[:4]}); at the piece that begins nearest "
      f"({r.begun_at:.1f} s)", not {"pic-52.m4s", "snd-52.m4s", "snd-51.m4s", "pic-51.m4s"} & set(SHOP.got())
      and round(r.begun_at, 2) == 312.31 and abs(pic - snd) < 0.011)
check("...its lists and header pieces aren't fetched again", not [x for x in SHOP.got() if "head" in x or "m3u8" in x])
SHOP.forget()
v = Viewer(r.play(302, 312.4))
check(f"back 10 s: there at once, too ({r.begun_at:.1f} s; {SHOP.got()[:3]})", round(r.begun_at, 2) == 300.3
      and not SHOP.got("pic-50") and not SHOP.got("snd-50") and abs(v.begins()[0] - v.begins()[1]) < 0.011)
lands = {}
for past, to in ((300.4, 303.0), (300.4, 303.4), (305, 301), (300.4, 299.9), (306.3, 310.3), (400, 60), (60, 595)):
    r.play(to, past)
    lands[past, to] = round(r.begun_at, 1)
check(f"on lands further on, back further back: on the nearest piece that is ({list(lands.values())})",
      all((at > past) == (to > past) for (past, to), at in lands.items())
      and all(abs(at - to) <= 6.1 for (_, to), at in lands.items())
      and [lands[400, 60], lands[60, 595]] == [60.1, 594.6])
SHOP.forget()
SHOP.slow.update({"pic-20.m4s": 0.4, "snd-20.m4s": 0.4})
until(lambda: any(b.done for (k, n), b in list(r.bits.items()) if n > 96 and k == 0))
old = Viewer(r.play(500))
old.piece(0, 0), old.piece(1, 0)
until(lambda: len([1 for b in list(r.bits.values()) if b.done]) >= 14)
SHOP.forget()
SHOP.slow.update({"pic-20.m4s": 0.4, "snd-20.m4s": 0.4})
t0 = time.monotonic()
place = r.wind(120.2, 500)
until(lambda: len(SHOP.got()) >= 2, 1)
also = old.piece(0, 1) == SHOP.files["pic-84.m4s"]     # (the player that's still on goes on being given its pieces)
check(f"somewhere else in it: it's on its way as soon as that's known ({SHOP.got()[:2]}), while the player's still "
      f"where "
      f"it was", sorted(SHOP.got()[:2]) == ["pic-20.m4s", "snd-20.m4s"] and SHOP.asked[1][1] - t0 < 0.2 and also)
place.ready.wait(5)
address = r.play(120.2, 500)
pic, snd = Viewer(address).begins()
check(f"...and there, ready, by the time the player's begun again ({pic} s, {snd} s)", r.now is place and pic == 120.203
      and abs(pic - snd) < 0.011)
try:
    read(old.at + "p0-85.m4s", 5)
    said = "given"
except urllib.error.HTTPError as ex:
    said = ex.code
check(f"...the player that was on before has no more to come here ({said})", said == 404)
r.close()

# ---- a network that isn't what it might be ---------------------------------------------------------------------------
a_film(1_500_000)
SHOP.forget()
SHOP.pace = 6_000_000                                  # (a quarter of a second for a piece of the picture)
r = threaded()
r.play(300)
until(lambda: len(SHOP.got("pic-5")) >= 5)
order = [int(x[4:6]) for x in SHOP.got("pic-") if "head" not in x]
check(f"one big piece at a time, the soonest needed first ({order}; {SHOP.most['pic']} at once, at most: the next as "
      f"one's "
      f"nearly here)", order == sorted(order) and SHOP.most["pic"] <= 2 and [
          a[2] - b[1] < 0.15 for a, b in zip(*[[x for x in SHOP.asked if x[0].startswith("pic-5")][k:] for k in (0, 1)])
          if a[2]].count(False) == 0)
SHOP.pace = 2_000_000
until(lambda: any(b.coming and len(b.data) for (k, n), b in list(r.bits.items()) if k == 0), 3)
was = [n for (k, n), b in list(r.bits.items()) if k == 0 and b.coming]
SHOP.pace = 200_000
r.play(60)
SHOP.pace = 2_000_000
check("a piece nobody wants any more is let go of, not waited for", until(
    lambda: not any(k == 0 and n in was for k, n in list(r.bits)), 1.5))
until(lambda: r.now.ready.is_set())
r.close()
a_film()
SHOP.forget()
SHOP.no.update({"pic-49.m4s": ["drop", 500, "drop"], "snd-49.m4s": ["drop"], "pic.m3u8": [503],
                "pic-head.mp4": ["drop"]})
r = threaded()
v = Viewer(r.play(299))
check(f"what can't be had is asked for again, till it can ({SHOP.got('pic-49')})", v.piece(0, 0)
      == SHOP.files["pic-49.m4s"] and len(SHOP.got("pic-49")) == 4 and abs(v.begins()[0] - v.begins()[1]) < 0.011)
SHOP.slow["pic-60.m4s"] = 0.5
SHOP.no["pic-60.m4s"] = ["drop", "drop"]
until(lambda: any(b.done for (k, n), b in list(r.bits.items()) if n == 56 and k == 0))
SHOP.away, before = True, len(SHOP.asked)
got = []
waiting = threading.Thread(target=lambda: got.append(v.piece(0, 58 - 49)), daemon=True)
waiting.start()
time.sleep(4)
tries = len(SHOP.asked) - before
SHOP.away = False
waiting.join(8)
check(f"...nobody's answering at all: asked now and then, not all the time ({tries} times in 4 s), and the player's "
      f"kept "
      f"waiting till they are", tries <= 24 and got == [SHOP.files["pic-58.m4s"]])
t0 = time.monotonic()
got = v.piece(0, 60 - 49)
check(f"...the player reading it meanwhile gets it whole, once ({time.monotonic() - t0:.1f} s; asked for "
      f"{len(SHOP.got('pic-60'))} times)", got == SHOP.files["pic-60.m4s"] and len(SHOP.got("pic-60")) == 3)
lists = len(SHOP.got("pic.m"))
renamed = [f"new-{k}.m4s" for k in range(PIECES)]
for k in range(70, PIECES):
    SHOP.files[renamed[k]] = SHOP.files.pop(f"pic-{k}.m4s")
SHOP.files["pic.m3u8"] = a_list("pic", [PIC] * PIECES, links=renamed)
got = v.piece(0, 72 - 49)
check(f"a piece that isn't where its list said: the list again, once, for its link now ({SHOP.got('new-72')})", got
      == SHOP.files["new-72.m4s"] and len(SHOP.got("pic.m")) == lists + 1)
SHOP.files.pop("new-90.m4s")
try:
    read(v.at + "p0-90.m4s")
    said = "given"
except (urllib.error.HTTPError, urllib.error.URLError, OSError, http.client.HTTPException) as ex:
    said = type(ex).__name__
check(f"...one that's nowhere: done without, soon enough ({said}; asked for {len(SHOP.got('new-90'))} times)",
      said != "given" and len(SHOP.got("new-90")) == REEL.REEL_NOES)
r.close()

# ---- no more than there's room for -----------------------------------------------------------------------------------
a_film(1_500_000)
SHOP.forget()
kept, REEL.REEL_BYTES = REEL.REEL_BYTES, 5_000_000
r = threaded()
v = Viewer(r.play(299))
time.sleep(1.0)
held = sum(len(b.data) for b in list(r.bits.values()))
check(f"no more's held than there's room for ({held / 1e6:.1f} MB of {REEL.REEL_BYTES / 1e6:.0f})", 3_000_000 < held
      <= REEL.REEL_BYTES + 1_500_000)
t0 = time.monotonic()
for n in (0, 1, 2, 3, 6, 7):                           # (two of them passed over: the next isn't in hand, and
    v.piece(0, n), v.piece(1, n)                       # there's no room for it)
check(f"...but one that's being waited for is always fetched ({time.monotonic() - t0:.1f} s)",
      time.monotonic() - t0 < 5)
held = sum(len(b.data) for b in list(r.bits.values()))
check(f"...and what's been played makes way for what's to come ({held / 1e6:.1f} MB, pieces "
      f"{min(n for _, n in r.bits)} to {max(n for _, n in r.bits)})", held <= REEL.REEL_BYTES + 1_500_000
      and min(n for _, n in r.bits) >= 49 + 7 - REEL.REEL_BEHIND)
REEL.REEL_BYTES = kept
r.close()

# ---- films made otherwise --------------------------------------------------------------------------------------------
a_film()
one = {}
for name in ("pic", "snd"):
    whole, words = SHOP.files[f"{name}-head.mp4"], SHOP.files[f"{name}.m3u8"].decode()
    words = words.replace(f'URI="{name}-head.mp4"', f'URI="{name}-all.mp4",BYTERANGE="{len(whole)}@0"')
    for k in range(PIECES):
        data = SHOP.files.pop(f"{name}-{k}.m4s")
        words = words.replace(f"\n{name}-{k}.m4s\n", f"\n#EXT-X-BYTERANGE:{len(data)}"
                              + (f"@{len(whole)}" if k == 0 else "") + f"\n{name}-all.mp4\n")
        one[name, k] = data
        whole += data
    SHOP.files[f"{name}-all.mp4"], SHOP.files[f"{name}.m3u8"] = whole, words.encode()
SHOP.forget()
r = threaded()
v = Viewer(r.play(299))
check(f"a film that's all in one file: just the parts of it that are wanted ({SHOP.asked[-1][4]})", v.piece(0, 0)
      == one["pic", 49] and v.piece(1, 1) == one["snd", 50] and abs(v.begins()[0] - v.begins()[1]) < 0.011
      and "BYTERANGE" not in "".join(v.lists.values()) and all(a[4] for a in SHOP.asked if a[0].endswith("all.mp4")))
r.close()
SHOP.files.clear()
MUCH = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n" + "".join(f"#EXTINF:6.0,\npic-{k}.ts\n" for k in range(50))
SHOP.files.update({"pic.m3u8": (MUCH + "#EXT-X-ENDLIST\n").encode(), "snd.m3u8": (MUCH.replace("pic-", "snd-")
                   .replace(":6.0,", ":4.0,", 6) + "#EXT-X-ENDLIST\n").encode()})
SHOP.files.update({f"{x}-{k}.ts": b"\x47" + f"{x}{k}".encode() * 50 for k in range(50) for x in ("pic", "snd")})
r = threaded()
v = Viewer(r.play(100))
check(f"pieces that aren't MP4's: from the last place where one of the picture's and one of the sound's begin together "
      f"({v.links['l0.m3u8'][0]}, {v.links['l1.m3u8'][0]}: {r.begun_at:.0f} s)", (v.links["l0.m3u8"][0],
      v.links["l1.m3u8"][0]) == ("p0-16.ts", "p1-18.ts") and v.piece(1, 0) == SHOP.files["snd-18.ts"])
check("...where it is in the film, by the film's own clock or counted from there", (r.base(97.0), r.base(1.0))
      == (0, 96))
r.play(119, 100)
r.now.ready.wait(5)
check(f"...gone on to: from the nearest place where they do ({r.begun_at:.0f} s)", r.begun_at == 120)
r.close()
r = threaded(None, "/pic.m3u8")
v = Viewer(r.play(100))
check("one with its sound in with its picture: its one list", list(v.lists) == ["l0.m3u8"]
      and v.links["l0.m3u8"][0] == "p0-16.ts" and v.piece(0, 0) == SHOP.files["pic-16.ts"])
r.close()
SHOP.files["key.m3u8"] = (MUCH.replace("#EXTINF", '#EXT-X-KEY:METHOD=AES-128,URI="k1"\n#EXTINF', 1).replace(
    "#EXTINF:6.0,\npic-20.", '#EXT-X-KEY:METHOD=AES-128,URI="k2"\n#EXT-X-DISCONTINUITY\n#EXTINF:6.0,\npic-20.')
    + "#EXT-X-ENDLIST\n").encode()
r = threaded(None, "/key.m3u8")
v = Viewer(r.play(100))
top = v.lists["l0.m3u8"].splitlines()
check("one with a key: the key each piece goes by, said where it changes, its link whole", top[3:6] == [
      f'#EXT-X-KEY:METHOD=AES-128,URI="{SHOP.at}/k1"', "#EXTINF:6.0,", "p0-16.ts"]
      and v.lists["l0.m3u8"].count("#EXT-X-KEY") == 2
      and f'URI="{SHOP.at}/k2"\n#EXT-X-DISCONTINUITY\n#EXTINF:6.0,\np0-20.ts'
      in v.lists["l0.m3u8"])
r.close()
SHOP.files["live.m3u8"] = MUCH.encode()
for what, link in (("one that's still growing", "/live.m3u8"), ("one that's nowhere", "/none.m3u8")):
    r = threaded(None, link)
    t0 = time.monotonic()
    try:
        said = Viewer(r.play(100)).lists
    except urllib.error.HTTPError as ex:
        said = ex.code
    check(f"{what}: the player's told so ({said}, after {time.monotonic() - t0:.1f} s), and it's known", said == 504
          and r.broken and time.monotonic() - t0 < 8)
    r.close()

# ---- closed ----------------------------------------------------------------------------------------------------------
a_film()
SHOP.forget()
before = threading.active_count()
r = threaded()
v = Viewer(r.play(299))
SHOP.slow["pic-90.m4s"] = 0.5


def reading():
    try:
        v.piece(0, 90 - 49)
    except (OSError, http.client.HTTPException):       # (it's cut off, as it should be)
        pass


threading.Thread(target=reading, daemon=True).start()
time.sleep(0.1)
port, there = r.server.server_address[1], threading.active_count() - before
r.close(), r.close()
gone = until(lambda: threading.active_count() <= before, 5)
check(f"closed, with a piece being read: nothing's left of it ({threading.active_count() - before} of its {there} "
      f"threads, {len(r.bits)} pieces)", gone and not r.bits)
try:
    read(f"http://127.0.0.1:{port}/", 2)
    said = "there"
except OSError as ex:
    said = "gone" if not isinstance(ex, urllib.error.HTTPError) else ex.code
check(f"...nor at its address ({said})", said == "gone")

# ---- the real thing: mplayer, and a film from FFmpeg -----------------------------------------------------------------
if shutil.which("mplayer") is None or shutil.which("ffmpeg") is None:
    print("(no mplayer and FFmpeg here: the real thing isn't played)")
else:
    os.makedirs(S + "/film")

    def ffmpeg(*args):
        return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True,
                              text=True, cwd=S + "/film", timeout=240)
    pack = ["-f", "hls", "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4"]
    made = [ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24000/1001:duration=900", "-c:v", "libx264",
                   "-preset", "ultrafast", "-bf", "2", "-pix_fmt", "yuv420p", "-g", "72", "-keyint_min", "72",
                   "-sc_threshold", "0", *pack, "-hls_time", "3", "-hls_fmp4_init_filename", "pic-head.mp4",
                   "-hls_segment_filename", "pic-%d.m4s", "pic.m3u8"),
            ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=900", "-c:a", "aac", *pack,
                   "-hls_time", "3", "-hls_fmp4_init_filename", "snd-head.mp4", "-hls_segment_filename", "snd-%d.m4s",
                   "snd.m3u8")]
    if any(x.returncode for x in made):
        print(f"(FFmpeg here couldn't make it: {[x.stderr.strip()[-200:] for x in made if x.returncode]})")
    else:
        SHOP.forget(), SHOP.files.clear()
        for name in os.listdir(S + "/film"):
            with open(f"{S}/film/{name}", "rb") as f:
                SHOP.files[name] = f.read()
        says = re.compile(rb"A:\s*([-\d.]+) V:\s*([-\d.]+) A-V:\s*([-\d.]+)")

        def played(address, secs=2.5, sync=PLEX_SYNC):
            """[(when; where its sound is, where its picture is, how far apart those are)], as mplayer says."""
            p = subprocess.Popen(["mplayer", "-nolirc", "-noconsolecontrols", "-vo", "null", "-ao", "null",
                                  "-framedrop", *sync, "-cache", "4096", "-cache-min", "5", "ffmpeg://" + address],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            out, words, t0 = [], b"", time.monotonic()
            while time.monotonic() - t0 < 40 and (not out or out[-1][0] - out[0][0] < secs):
                got = os.read(p.stdout.fileno(), 65536)
                if not got:
                    break
                words += got
                cut = words.rfind(b"\r") + 1
                out += [(time.monotonic(), *map(float, x.groups())) for x in says.finditer(words[:cut])]
                words = words[cut:]
            p.kill(), p.wait()
            return out
        r = threaded()
        rows = {}
        for at in (0, 40, 451, 460, 800):
            seen = played(r.play(at))
            rows[at] = (seen[0][2], max(abs(x[3]) for x in seen), seen[-1][2] - seen[0][2], seen[-1][0] - seen[0][0],
                        r.now.late) if seen else None
        said = {at: f"at {x[0]}, {x[1]:.2f} apart at most" if x else x for at, x in rows.items()}
        check(f"the real thing: begun anywhere, the film's there from the piece with your place in it ({said})",
              all(rows.values()) and all(at - 3.2 <= x[0] <= at + 0.3 for at, x in rows.items()))
        check("...and its sound and its picture are together from the first moment", all(x[1] <= 0.06
                                                                                        for x in rows.values()))
        check(f"...as they'd not have been (a piece of its sound begins up to {max(x[4] for x in rows.values()):.2f} s "
              f"before one of its picture does)", max(x[4] for x in rows.values()) > 0.3)
        r.close()
        SHOP.slow["pic.m3u8"] = 2.0
        ran = {}
        for sync in (["-autosync", "30"], PLEX_SYNC):
            r = threaded()
            seen = played(r.play(300), 1.5, sync)
            r.close()
            soon = [x for x in seen if x[0] - seen[0][0] <= 0.6]
            ran[sync[1]] = round(soon[-1][2] - soon[0][2] - (soon[-1][0] - soon[0][0]), 1) if soon else None
        check(f"a film that's slow to start: its picture keeps to the clock from the first ({ran[PLEX_SYNC[1]]} s "
              f"ahead of it "
              f"half a second in; as the other videos are played, {ran['30']} s)", ran[PLEX_SYNC[1]] is not None
              and ran[PLEX_SYNC[1]] <= 0.35 and ran["30"] > ran[PLEX_SYNC[1]])

print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}", flush=True)
os._exit(0)
