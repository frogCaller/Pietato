"""A film's sound cut to begin with its picture (reel.py): just enough of MP4 for that.

A film's sound and its picture come in lists of their own, each in pieces of its own length, so where a piece of the
picture begins the sound's mostly part-way through one. A piece (a "fragment") says first when it begins and how long
and how big each sample in it is (its moof box), and then come the samples (mdat): for sound, each about a fiftieth of
a second. So the ones before the picture's first can be taken out, and the rest are as they were.

What a list's header piece says of all its pieces is a Head; None, from any of these, means it isn't a piece like that
(it's something else, or it's locked), and it's played as it is."""
import struct

SEALED = {b"senc", b"saiz", b"saio", b"uuid"}          # a locked piece's own: what they say of each sample's no use cut


class Head:
    """What a list's header piece says: scale, its clock's ticks a second; shift, the ticks its clock's shown late by
    (its edit list); secs and size, what a sample takes if a piece doesn't say (ticks; bytes)."""

    def __init__(self):
        self.scale, self.shift, self.secs, self.size = 0, 0, 0, 0


def boxes(data, at=0, end=None):
    """[(a box's kind, where it begins, where what's in it begins, where it ends)], one after another. (Nothing of one
    that isn't all here, but its kind and where it begins and would end: the last.)"""
    end = len(data) if end is None else end
    while at + 8 <= end:
        size, kind = struct.unpack_from(">I4s", data, at)
        inside = at + 8
        if size == 1:
            if at + 16 > end:
                return
            size, inside = struct.unpack_from(">Q", data, at + 8)[0], at + 16
        elif size == 0:
            size = end - at
        if size < inside - at:
            return
        yield bytes(kind), at, inside, at + size
        at += size


def find(data, *path, at=0, end=None):
    """The first box down a path of kinds: (where what's in it begins, where it ends), or None."""
    end = len(data) if end is None else end
    for kind in path:
        got = next(((a, z) for k, _, a, z in boxes(data, at, end) if k == kind and z <= end), None)
        if got is None:
            return None
        at, end = got
    return at, end


def head_of(data):
    """A list's header piece, read: a Head."""
    try:
        moov = find(data, b"moov")
        tracks = [(a, z) for k, _, a, z in boxes(data, *moov) if k == b"trak"]
        if len(tracks) != 1:                           # (sound and picture in one: there's nothing to bring together)
            return None
        track = {"at": tracks[0][0], "end": tracks[0][1]}
        head = Head()
        at, _ = find(data, b"mdia", b"mdhd", **track)
        head.scale = struct.unpack_from(">I", data, at + (20 if data[at] == 1 else 12))[0]
        at, _ = find(data, b"mvhd", at=moov[0], end=moov[1])
        whole = struct.unpack_from(">I", data, at + (20 if data[at] == 1 else 12))[0]
        edits = find(data, b"edts", b"elst", **track)
        if edits:
            at, long = edits[0], data[edits[0]] == 1
            entry, step = (">Qq", 20) if long else (">Ii", 12)
            for n in range(struct.unpack_from(">I", data, at + 4)[0]):
                secs, begins = struct.unpack_from(entry, data, at + 8 + n * step)
                if begins >= 0:
                    head.shift -= begins
                    break
                head.shift += secs * head.scale // max(whole, 1)     # (nothing at first, for this long)
        trex = find(data, b"mvex", b"trex", at=moov[0], end=moov[1])
        if trex:
            head.secs, head.size = struct.unpack_from(">II", data, trex[0] + 12)
        return head if head.scale else None
    except (struct.error, IndexError, TypeError):
        return None


class Run:
    """Some samples of a piece (a trun box): each one's ticks, bytes, and what else is said of it."""

    def __init__(self, data, at, end, secs, size):
        flags = struct.unpack_from(">I", data, at)[0]
        self.version, self.flags = flags >> 24, flags & 0xFFFFFF
        count, at = struct.unpack_from(">I", data, at + 4)[0], at + 8
        self.offset = self.first = None
        if self.flags & 0x1:
            self.offset, at = struct.unpack_from(">i", data, at)[0], at + 4
        if self.flags & 0x4:
            self.first, at = data[at:at + 4], at + 4
        fields = [bit for bit in (0x100, 0x200, 0x400, 0x800) if self.flags & bit]
        self.samples, step = [], 4 * len(fields)
        if at + count * step > end or (not fields and count > 1 << 20):
            raise ValueError("cut short")
        for n in range(count):
            row = data[at + n * step:at + (n + 1) * step]
            has = {bit: struct.unpack_from(">i" if bit == 0x800 and self.version else ">I", row, 4 * k)[0]
                   for k, bit in enumerate(fields)}
            self.samples.append((has.get(0x100, secs), has.get(0x200, size), has.get(0x800, 0), row))

    def box(self, offset):
        """It again, its samples (those that are left) at offset."""
        out = struct.pack(">II", self.version << 24 | self.flags, len(self.samples)) + struct.pack(">i", offset)
        out += (self.first or b"") + b"".join(row for _, _, _, row in self.samples)
        return boxed(b"trun", out)


def boxed(kind, inside):
    return struct.pack(">I4s", len(inside) + 8, kind) + inside


class Fragment:
    """A moof box, read: when its first sample comes (at: its clock's ticks), and its runs of samples. (What else it
    says of its samples, by their number, is left out when it's cut: nothing of sound's needs it.)"""

    def __init__(self, data, at, end, head):
        self.others = b""                              # (its number in the film)
        trafs = []
        for kind, a, inside, z in boxes(data, at, end):
            if kind == b"traf":
                trafs.append((inside, z))
            else:
                self.others += data[a:z]
        if len(trafs) != 1:
            raise ValueError("more than one track")
        secs, size, self.at, self.runs = head.secs, head.size, None, []
        for kind, a, inside, z in boxes(data, *trafs[0]):
            if kind in SEALED:
                raise ValueError("locked")
            if kind == b"tfhd":
                self.tfhd = data[a:z]
                flags = struct.unpack_from(">I", data, inside)[0] & 0xFFFFFF
                if flags & 0x1:                        # (its samples counted from where the whole file begins)
                    raise ValueError("not a piece of its own")
                k = inside + 8 + (4 if flags & 0x2 else 0)
                if flags & 0x8:
                    secs, k = struct.unpack_from(">I", data, k)[0], k + 4
                if flags & 0x10:
                    size = struct.unpack_from(">I", data, k)[0]
            elif kind == b"tfdt":
                self.long = data[inside] == 1
                self.at = struct.unpack_from(">Q" if self.long else ">I", data, inside + 4)[0]
            elif kind == b"trun":
                self.runs.append(Run(data, inside, z, secs, size))
        if self.at is None or not any(r.samples for r in self.runs) or any(r.offset is None for r in self.runs):
            raise ValueError("nothing said of its samples")

    def box(self, at, runs, grew=0):
        """It again, from at on (ticks), with these of its runs: [(a run, how far on its samples begin now)]."""
        time = boxed(b"tfdt", struct.pack(">IQ", 1 << 24, at) if self.long else struct.pack(">II", 0, at))
        return boxed(b"moof", self.others + boxed(b"traf", self.tfhd + time + b"".join(
            r.box(r.offset + skipped + grew) for r, skipped in runs)))


def fragments(data, head):
    """[(where a fragment's moof begins, where that ends, it)] of a piece, as far as there is of it."""
    for kind, at, inside, end in boxes(data):
        if kind == b"moof" and end <= len(data):
            yield at, end, Fragment(data, inside, end, head)


def begins(data, head):
    """When the first sample of a piece is shown (seconds), told from its beginning alone: None, there isn't enough of
    it yet, or it isn't one of these."""
    try:
        for _, _, f in fragments(data, head):
            first = next(s for r in f.runs for s in r.samples)
            return (f.at + first[2] + head.shift) / head.scale
    except (struct.error, IndexError, ValueError, StopIteration):
        pass
    return None


def span(data, head):
    """(When a piece begins, when it ends: seconds), all of it here."""
    try:
        got = [(f.at, f.at + sum(s[0] for r in f.runs for s in r.samples)) for _, _, f in fragments(data, head)]
        return ((got[0][0] + head.shift) / head.scale, (got[-1][1] + head.shift) / head.scale) if got else None
    except (struct.error, IndexError, ValueError):
        return None


def cut(data, head, when):
    """A piece of sound, all of it here, without what's heard before when (seconds). None: it can't be cut."""
    try:
        when = when * head.scale - head.shift
        out, begun, kept = [], False, 0
        for kind, at, inside, end in boxes(data):
            if end > len(data):
                return None
            if kind == b"sidx":                        # (where everything in it was, before)
                continue
            if kind != b"moof" or begun:
                if kind != b"mdat" or begun:
                    out.append(data[at:end])
                continue
            f = Fragment(data, inside, end, head)
            tick, runs = f.at, []
            for r in f.runs:
                skipped = gone = 0
                while gone < len(r.samples) and not runs and tick + r.samples[gone][0] / 2 <= when:
                    tick, skipped, gone = tick + r.samples[gone][0], skipped + r.samples[gone][1], gone + 1
                r.samples = r.samples[gone:]
                if r.samples:
                    runs.append((r, skipped))
                    kept += len(r.samples)
            if not runs:                               # (all of this one's before then: and so's what's in it)
                continue
            begun = True
            grew = len(f.box(tick, runs)) - (end - at)
            out.append(f.box(tick, runs, grew))
        return b"".join(out) if kept else None
    except (struct.error, IndexError, ValueError):
        return None
