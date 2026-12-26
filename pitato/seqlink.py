"""The Sequencer, made longer by your other Pietatos (Apps > Sequencer > Add a Pietato: screens/seqlong.py). Each one
added has the next sixteen steps of the same tune: the same rows go on across them all, with the same sounds, key,
scale and tempo, and one Play. This is that tune as each of them has it (Long), and what they tell each other of it.

Everything in it is a key with a value: its rows, its key, whether it plays, who's in it and in what order, and each
one's sixteen steps. Whoever changes one tells the others, with how many times it's been changed and their word for
themselves. The one changed more times wins; of two changed as often, the one whose word comes last. So any of them
can change anything, at once, and they all end up with the same, whatever got lost on the way. (Who's in it only the
one whose Sequencer it is can change.) It goes with the beat's own messages (beatlink.py): at once as something changes,
again a moment later in case that was lost, and all of it every second.

Its rows have a word of their own each, and each one's steps are kept by those: a row put in or taken out on one of
them, as a cell's turned on on another, spoils neither. A row's sound is one of the starter pack's (each of them has
those), or a recording of one of them's: named by its file's sum, for the others to ask for and keep."""
import ipaddress
import json
import math
import re
import secrets

from . import bounce as BN
from . import sequencer as SQ

LONG_V = 1                       # what's said between them, and how: another has to have the same
LONG_MOST = 8                    # Pietatos in one (the player's loop can go round in twice as many bars)
LONG_SAYS = 1100                 # bytes of it in a message, at most (so each goes in one piece on any network)
LONG_WORD = re.compile(r"[0-9a-f]{32}")       # a tune's own word: only the ones asked in are told it
LONG_WHO = re.compile(r"[0-9A-Za-z_-]{1,64}")  # a Pietato's word for itself (its saves')
LONG_ROW = re.compile(r"[0-9a-z]{1,8}")
LONG_CELLS = re.compile(r"[0-9a-f]{4}")
LONG_NOTES = re.compile(rf"[0-{SQ.NOTES - 1}]{{{SQ.STEPS}}}")
LONG_SUM = re.compile(r"[0-9a-f]{40}")        # a recording's (savesync.py's file_sum)
LONG_BYTES = 40 << 20            # ...the biggest there can be (soundbank.py's)
LONG_HOWS = ("all", "own")       # what each one plays: all of it, or its own sixteen steps
LONG_KEPT = 16                   # Pietatos whose steps are kept for the next time, at most
LONG_PART = "p:"                 # ...the keys each one's steps are under: this, and its word


def cells_text(row):
    """A row's sixteen cells, as four letters."""
    return f"{sum(1 << (SQ.STEPS - 1 - k) for k, on in enumerate(row) if on):04x}"


def cells_of(text):
    """...and back again (what isn't cells: none on)."""
    n = int(text, 16) if isinstance(text, str) and LONG_CELLS.fullmatch(text) else 0
    return [bool(n >> (SQ.STEPS - 1 - k) & 1) for k in range(SQ.STEPS)]


def name_of(v):
    return " ".join("".join(c if c.isprintable() else " " for c in v).split())[:40]


def clean_own(v):
    """Whose recording a row's sound is, its file's size and its sum."""
    whose, size, summed = v
    if LONG_WHO.fullmatch(whose) and type(size) is int and 0 < size <= LONG_BYTES and LONG_SUM.fullmatch(summed):
        return [whose, size, summed]
    raise ValueError("not a recording")


def clean_host(v):
    """Where one's told things (its address), or "": the first one's (the others know it: it asked them)."""
    return str(ipaddress.IPv4Address(v)) if v else ""


def clean_value(key, v):
    """What another says a key's value is, if it's one it can have. ValueError, TypeError: it isn't."""
    if key == "who":
        out = [[w, name_of(n), clean_host(h)] for w, n, h in v if LONG_WHO.fullmatch(w)]
        if not 1 <= len(out) <= LONG_MOST or len({m[0] for m in out}) != len(v):
            raise ValueError("not who's in it")
        return out
    if key == "rows":
        out = []
        for rid, sid, own in v:
            if not (LONG_ROW.fullmatch(rid) and isinstance(sid, str) and 0 < len(sid.encode()) <= 240
                    and sid.isprintable()):
                raise ValueError("not a row")
            out.append([rid, sid, None if own is None else clean_own(own)])
        if not 1 <= len(out) < SQ.ROWS_MOST or len({r[0] for r in out}) != len(out):
            raise ValueError("not its rows")
        return out
    if key == "tone":
        if v[:6] == "Tones/" and v[6:] in BN.TONES:
            return v
    elif key == "key":
        if v in BN.KEYS:
            return v
    elif key == "scale":
        if v in BN.SCALES:
            return v
    elif key == "how":
        if v in LONG_HOWS:
            return v
    elif key == "on":
        if v is None:
            return None
        if not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v) and abs(v) < 1e9:
            return float(v)
    elif key.startswith(LONG_PART) and LONG_WHO.fullmatch(key[len(LONG_PART):]):
        cells = {rid: c for rid, c in v["c"].items() if LONG_ROW.fullmatch(rid) and LONG_CELLS.fullmatch(c)}
        if len(cells) <= 4 * SQ.ROWS_MOST and LONG_CELLS.fullmatch(v["l"]) and LONG_NOTES.fullmatch(v["n"]):
            return {"c": cells, "l": v["l"], "n": v["n"]}
    raise ValueError(f"not a value of {key[:20]!r}")


class Long:
    """A tune across several Pietatos, as this one has it. me: this one's word for itself; lead: the one whose
    Sequencer it is; word: the tune's own."""

    def __init__(self, me, lead, word=None):
        self.me, self.lead = me, lead
        self.word = word or secrets.token_hex(16)
        self.keys = {}                                 # key -> (times changed, by whom, its value)

    # -- its values ----------------------------------------------------------------------------------------------------
    def get(self, key, usual=None):
        got = self.keys.get(key)
        return usual if got is None else got[2]

    def put(self, key, value):
        """Changed here. False: it was that already."""
        had = self.keys.get(key)
        if had is not None and had[2] == value:
            return False
        self.keys[key] = (had[0] + 1 if had else 1, self.me, value)
        return True

    def take(self, said):
        """What another said of it: whichever of it's newer than what's here. {the keys that changed}."""
        changed = set()
        for key, got in said.items() if isinstance(said, dict) else ():
            try:
                rev, who, value = got
                if type(rev) is not int or not 0 < rev < 1 << 40 or not LONG_WHO.fullmatch(who):
                    continue
                had = self.keys.get(key)
                if had is not None and (rev, who) <= had[:2]:
                    continue
                if key == "who" and who != self.lead:
                    continue
                value = clean_value(key, value)
            except (AttributeError, KeyError, TypeError, ValueError):
                continue                               # (not one there is, or a newer Pietato's: as if it wasn't said)
            self.keys[key] = (rev, who, value)
            if had is None or had[2] != value:
                changed.add(key)
        return changed

    def says(self, keys=None):
        """All of it, or those keys, as it's told to the others: in as many messages as it takes."""
        out, size = [], 0
        for key in sorted(self.keys if keys is None else set(keys) & set(self.keys), key=lambda k: (k != "who", k)):
            n = len(json.dumps({key: self.keys[key]}, separators=(",", ":")))
            if not out or size + n > LONG_SAYS:
                out.append({"long": self.word, "me": self.me, "s": {}})
                size = 0
            out[-1]["s"][key] = list(self.keys[key])
            size += n
        return out

    # -- who's in it ---------------------------------------------------------------------------------------------------
    def members(self):
        """[(word, name, address)] of each one in it, in the order of their steps."""
        return [tuple(m) for m in self.get("who", [])]

    def bars(self):
        return max(1, len(self.get("who", [])))

    def place(self, who):
        """Which of them it is (0: the first sixteen steps are its), or None: it isn't in it."""
        return next((k for k, m in enumerate(self.members()) if m[0] == who), None)

    def name(self, who):
        return next((name for w, name, _ in self.members() if w == who), "")

    # -- its steps -----------------------------------------------------------------------------------------------------
    def rows(self):
        """[(its word, its sound, whose recording that is: or None)] for each row but the lead's."""
        return [tuple(r) for r in self.get("rows", [])]

    def new_row(self, had=()):
        """A word for a new row that no other has, or had (nor any of those in had)."""
        had = {rid for rid, _, _ in self.rows()} | set(had)
        for key in list(self.keys):
            if key.startswith(LONG_PART):
                had |= set(self.get(key)["c"])
        while True:
            rid = secrets.token_hex(3)
            if rid not in had:
                return rid

    def tune(self, who):
        """One's sixteen steps, as the Sequencer has a tune: [its grid (the rows there are now), the lead's notes]."""
        p = self.get(LONG_PART + who) or {"c": {}, "l": "0000", "n": "0" * SQ.STEPS}
        return [[cells_of(p["c"].get(rid)) for rid, _, _ in self.rows()] + [cells_of(p["l"])], [int(c) for c in p["n"]]]

    def put_tune(self, who, grid, notes):
        """...as they are now. False: they were that already."""
        cells = {rid: cells_text(row) for (rid, _, _), row in zip(self.rows(), grid) if any(row)}
        return self.put(LONG_PART + who, {"c": cells, "l": cells_text(grid[-1]), "n": "".join(str(n) for n in notes)})

    # -- where it is, and what's heard ---------------------------------------------------------------------------------
    def at(self, beat):
        """Where it is at a beat of the clock's they share: (whose steps: 0 is the first's; which of the sixteen), or
        None: it's stopped."""
        on = self.get("on")
        if on is None:
            return None
        step = int(math.floor((beat - on) / SQ.STEP + 1e-9)) % (SQ.STEPS * self.bars())
        return divmod(step, SQ.STEPS)

    def anchor(self, beat, k=0):
        """The beat its first step is at, for this bar to be the k-th's (bars are the clock's own, so what's played
        with it, a loop recorded there or Bounce, keeps to them too)."""
        return float(SQ.BAR * math.floor(beat / SQ.BAR) - SQ.BAR * k)

    def hits(self, sounds):
        """What this one plays of it, as its player's loop takes it: ([(beat, sound, semitones, how loud)], beats it
        goes round in). sounds: each row's here, the lead's last."""
        on = self.get("on")
        if on is None:
            return [], SQ.BAR
        long, out = SQ.BAR * self.bars(), []
        for k, (who, _, _) in enumerate(self.members()):
            if self.get("how") == "own" and who != self.me:
                continue
            grid, notes = self.tune(who)
            for beat, sid, semis, gain in SQ.hits(grid, notes, sounds, self.get("key", "C"),
                                                  self.get("scale", "Pentatonic")):
                out.append(((on + SQ.BAR * k + beat) % long, sid, semis, gain))
        return out, long


# ---- kept for the next time ------------------------------------------------------------------------------------------
def kept_dumps(tune, sounds, others):
    """The others' steps, as the one whose Sequencer it is keeps them with its settings (its own steps, rows, key and
    scale are its Sequencer's own): each of them has its own back when it's added again. sounds: its rows', as they're
    named there. others: the steps kept before this time, of ones that weren't in it now."""
    parts = dict(others)
    for key, (_, _, value) in tune.keys.items():
        if key.startswith(LONG_PART) and key != LONG_PART + tune.me:
            parts.pop(key[len(LONG_PART):], None)      # (the latest last)
            parts[key[len(LONG_PART):]] = value
    parts = dict(list(parts.items())[-LONG_KEPT:])
    if not parts:
        return ""
    return json.dumps({"rows": [[r[0], sid] for r, sid in zip(tune.rows(), sounds)], "how": tune.get("how", "all"),
                       "parts": parts}, separators=(",", ":"))


def kept_loads(text):
    """...read back: (its rows then, as [(word, sound)]; what each one plays; {who: its steps}). Nothing of it that
    isn't as it should be."""
    rows, how, parts = [], "all", {}
    try:
        got = json.loads(text)
        rows = [(rid, sid) for rid, sid in got["rows"] if LONG_ROW.fullmatch(rid) and isinstance(sid, str)]
        how = clean_value("how", got.get("how"))
        for who, value in got["parts"].items():
            parts[who] = clean_value(LONG_PART + who, value)
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    return rows, how, parts


def matched(kept, sounds):
    """The rows' words for the sounds there are now (kept: the rows as they were kept): each the one it had, by its
    sound; one whose sound's been changed since, the next that's left, in their order; None: a row that's new."""
    left, out = list(kept), [None] * len(sounds)
    for k, sid in enumerate(sounds):
        hit = next((r for r in left if r[1] == sid), None)
        if hit is not None:
            left.remove(hit)
            out[k] = hit[0]
    if len(sounds) <= len(kept):                       # (as many as there were, or fewer: not a new one among them)
        for k, rid in enumerate(out):
            if rid is None and left:
                out[k] = left.pop(0)[0]
    return out
