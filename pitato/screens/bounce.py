"""The Soundboard's Bounce (bounce.py: the shape and its balls): its buttons, its notes to the Soundboard's player, its
sliders (at the right of its page: how it turns, how fast the balls go, and its sound's space, echo, tone and drone),
its card (START: paused, and its shape, sound, key, scale and snapping), and what the web page asks of it. One of the
Soundboard's three pages (L and R go round them: screens/soundboard.py's board_cycle); its player and its beat are the
Soundboard's, so a loop playing goes on under it, and its notes can keep time with the loop.

While its balls move it's drawn a way of its own (render_bounce, bounce_frame), on the screens that let it: the rest of
the page is kept, and only the shape's part of the screen is drawn, in the screen's own pixels (bounce.py's Easel), as
many times a second as this machine does in part of its time (BOUNCE_RATES), on a steady beat. And between two looks
round at everything else (media.py's tick), it's all that's seen to."""
import functools
import math
import time

from .. import bounce as BN
from .. import soundbank as B
from ..fine import detail, scale
from ..theme import ACCENT, BG, co_mix

BOUNCE_AHEAD = 0.12              # seconds the balls are looked ahead at, each look (more than between two of them): a
                                 # note's told its player before its ball gets there, and it's heard as it does
BOUNCE_LATE = 0.05               # ...just after it does (enough for the sound card to have it in time, too little to
                                 # notice)
BOUNCE_GRID = 0.5                # beats: its notes snapped to the tempo go to the next eighth
BOUNCE_GAIN = 0.8                # how loud its notes are, of a sound as it is: a ball that hits a wall straight on
BOUNCE_SOFT = 0.45               # ...one that only grazes it: this much of that
BOUNCE_PAN = 0.7                 # how far to the side a note's heard, hit at the side of the shape (1: all the way)
BOUNCE_STEP_MOST = 0.25          # seconds of the balls moved on at most at a look (media mode busy: they don't jump)
BOUNCE_HOW = ("A and B: balls. X: the sound. Y: the scale. SELECT: the key. ▲▼ pick a slider, ◀▶ move it. L and R: "
              "the Sequencer, the Soundboard.")
BOUNCE_SAID = 1.5                # seconds its new sound, scale or key is said for, as X, Y or SELECT changes it
ECHO_BEATS = 0.75                # its echo: a dotted eighth of the tempo after each note
BOUNCE_RATES = (60, 30, 20, 15, 10)   # frames a second, its balls moving: as many as this machine draws in some of its
BOUNCE_SHARE = (0.5, 0.7)        # ...time: a quicker rate if that would take no more of it than the first, a slower
                                 # one past the second (each goes into a usual screen's own 60: its frames are all up
BOUNCE_RATED = 1.0               # as long); looked at this many seconds apart
BOUNCE_ROUND = 0.05              # seconds between looks round at everything else, meanwhile
BOUNCE_LOOK = 0.04               # ...and between looks ahead at the notes to come
BOUNCE_SEEN = 0.5                # ...and between looks at the rest of its page, if nobody's said it's changed
BOUNCE_AGAIN = 3.0               # ...and between times it's put on the screen again, a piece at a time (should anything
BOUNCE_PIECE = 12000             # else have drawn there); the menus' pixels in a piece, at most


class Frames:
    """Its page while its balls move: what's kept from one frame to the next."""

    def __init__(self, fb, now):
        # the screen it's on, and its pictures, counted, as this left it (another's is on it, if that's changed)
        self.fb, self.count = fb, None
        # what the page shows but for its shape and balls: the bars round it (a picture: sims.py's), its own things,
        # and those with what's over it all (a notice, say): drawn again as any of them changes
        self.base = self.rest = self.top = None
        # ...pictures of it: without what's over it all, and with. And that: (where, a picture of it, a mask of just it)
        self.still = self.page = self.over = None
        # the shape's part of the page (bounce.py's place), its words' fonts, and just the square it's in: in the
        # menus' pixels, and in the screen's own (screen.py's own_box)
        self.box = self.fonts = self.square = self.own = None
        # ...what's drawn there (bounce.py's Easel), and in which colours: the page's and its own
        self.easel = self.colours = None
        # the rest of the screen, in pieces: [where in the menus' pixels, in its own, its pixels (None: not worked out
        # yet)]; which was last put there again, and when
        self.pieces, self.piece, self.again = [], 0, now
        # frames a second; how long one's taken lately, by itself, and with a look round at everything else; and when
        # that was last looked at
        self.rate, self.took, self.rated = BOUNCE_RATES[1], [None, None], now
        # when this frame was begun (its balls moved on), and which of those two it is
        self.began, self.kind = None, 0
        # when everything else was last seen to, and the rest of its page last looked at
        self.round = self.seen = 0.0


def meet(a, b):
    """Where two boxes (x0, y0, x1, y1) are both: a box, or None."""
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (x0, y0, x1, y1) if x0 < x1 and y0 < y1 else None


def bounce_picture(still, over, box, fonts, colour, how):
    """Its page as a picture, whole: the shape and its balls as they were (how: BounceScreen.bounce_now's), on the rest
    of it, and what's over it all. (For the web page: on one of its own threads, if it asks.)"""
    from ..fine import ImageDraw
    sides, angle, balls, lit, now = how
    img = still.copy()
    BN.draw(ImageDraw.Draw(img), box, {"corners": BN.corners_of(sides, angle), "balls": balls, "lit": lit,
                                       "colour": colour, "paused": False}, fonts, now)
    if over is not None:
        img.paste(over[1], over[0][:2], over[2])
    return img


class BounceScreen:
    """The Soundboard's Bounce: a mode of its page."""

    # -- its settings --------------------------------------------------------------------------------------------------
    def bounce_get(self, key):
        j = self.seq_long() if key in ("key", "scale") else None
        if j is not None:                              # (others in the Sequencer: the key they have, all of them)
            return j.tune.get(key)
        v = self.setting("bounce_" + key)
        choices = {"key": BN.KEYS, "scale": tuple(BN.SCALES), "shape": tuple(dict(BN.SHAPES)),
                   "snap": ("On", "Off")}.get(key)
        if choices is not None and v not in choices:
            v = {"key": "C", "scale": "Pentatonic", "shape": "Hexagon", "snap": "Off"}[key]
        return v

    def bounce_put(self, key, v):
        """...the key, the scale or its snapping set (with others in the Sequencer: the key and the scale on all of
        them)."""
        if key in ("key", "scale") and self.seq_long() is not None:
            self.seq_long_put({key: v})
        else:
            self.set_setting("bounce_" + key, v)

    def bounce_number(self, key, low, high, default):
        try:
            v = float(self.setting("bounce_" + key))
        except (TypeError, ValueError):
            return default
        return min(high, max(low, v)) if math.isfinite(v) else default

    def bounce_level(self, key):
        """One of its sliders (bounce.py's SLIDERS), so many steps: as it is while it's up, else as you left it. Spin
        and Speed: how fast it turns and the balls go, kept as they are; its sound's (space, echo...): 0 to 10."""
        b = getattr(self, "board", None)
        w = b.bounce if b is not None else None
        low, high, usual = BN.SLIDER[key]
        if key in ("spin", "speed"):
            step = BN.SPIN_STEP if key == "spin" else BN.SPEED_STEP
            v = getattr(w, key) if w is not None else self.bounce_number(key, low * step, high * step, usual * step)
            return max(low, min(high, int(round(v / step))))
        if w is not None and key in b.bounce_levels:
            return b.bounce_levels[key]
        v = self.setting("bounce_" + key)
        if key == "echo" and v in BN.ECHO_WAS:         # (from before it had a slider: on or off)
            return BN.ECHO_WAS[v]
        try:
            return max(low, min(high, int(v)))
        except (TypeError, ValueError):
            return usual

    def bounce_set_level(self, key, v):
        """A slider moved (◀▶ on its page, the web page's): how fast at once, its sound's effects told its player.
        While it's up, kept as it's left (not each step); else at once."""
        b = self.board_open()
        low, high, _ = BN.SLIDER[key]
        v = max(low, min(high, int(v)))
        w = b.bounce
        if key in ("spin", "speed"):
            step = BN.SPIN_STEP if key == "spin" else BN.SPEED_STEP
            if w is not None:
                setattr(w, key, round(v * step, 2))
            else:
                self.set_setting("bounce_" + key, f"{v * step:.2f}")
            return
        if w is not None:
            b.bounce_levels[key] = v
        else:
            self.set_setting("bounce_" + key, str(v))
        self.bounce_told()

    def bounce_sound_id(self):
        """The sound its balls play: one of its own (Tones/...) or one of the Soundboard's."""
        sid = self.setting("bounce_sound")
        if isinstance(sid, str) and sid.startswith("Tones/") and sid[6:] not in BN.TONES:
            return "Tones/Bell"                        # (one of its own it once had: gone)
        if B.is_starter(sid) and sid not in self.board_pack():
            return "Tones/Bell"                        # (...or one of the Soundboard's)
        return sid if isinstance(sid, str) and sid else "Tones/Bell"

    def bounce_sounds(self):
        """The sounds X and the card go through: its own, then the bank's that's up (in its buttons' order)."""
        b = self.board
        bank = b.bank()
        own = [f"Tones/{t}" for t in BN.TONES]
        theirs = [bank["pads"][p] for p in B.PADS if bank is not None and bank["pads"].get(p)]
        return own + [sid for sid in theirs if sid not in own]

    @staticmethod
    def bounce_sound_name(sid):
        return sid.split("/", 1)[1] if sid.startswith("Tones/") else B.title(sid)

    # -- in and out ----------------------------------------------------------------------------------------------------
    def bounce_start(self, now):
        """L or R on to it (board_cycle), or the web page's Start Bounce: the shape in the middle of the page, a few
        balls in it, its sliders beside it."""
        b = self.board
        if b.seq_up:
            self.seq_leave()                           # (the Sequencer's page: Bounce's now. Its tune plays on)
        b.bounce_levels = {k: self.bounce_level(k) for k in BN.LEVELS}
        b.bounce = BN.World(BN.shape_sides(self.bounce_get("shape")), self.bounce_level("spin") * BN.SPIN_STEP,
                            self.bounce_level("speed") * BN.SPEED_STEP)
        for _ in range(BN.BALLS_FIRST):
            b.bounce.add()
        b.bounce_lit = [0.0] * b.bounce.sides
        b.bounce_at, b.bounce_look, b.bounce_slots, b.bounce_plan = now, 0.0, {}, {}
        b.card = None
        self.sim_close()
        self.bounce_told()
        self.bounce_going()

    def bounce_leave(self):
        """L or R on to another page, or the web page's Leave Bounce: its page is left (the Soundboard's buttons
        again, or the Sequencer), and its sound's effects are gone. (HOME leaves the Soundboard altogether, its page up
        for the next time: sims.py's sim_home.)"""
        b = self.board
        self.bounce_keep()
        b.bounce = b.frames = None
        b.card = None
        self.sim_close()
        self.board_tell(do="fx", space=0, echo=0, tone=0.5)     # (its tone: 0.5, the sound as it is)
        self.board_tell(do="drone", level=0)
        self.dirty = True

    def bounce_keep(self):
        """Its sliders, kept for next time (as it's left, not each step)."""
        b = getattr(self, "board", None)
        w = b.bounce if b is not None else None
        if w is None:
            return
        for key, v in (("spin", f"{w.spin:.2f}"), ("speed", f"{w.speed:.2f}")) + tuple(
                (k, str(lv)) for k, lv in b.bounce_levels.items()):
            if self.setting("bounce_" + key) != v:
                self.set_setting("bounce_" + key, v)

    def bounce_told(self):
        """Its player told what Bounce wants of it: its effects (its reverb, its echo a dotted eighth of the tempo
        apart, its tone), its drone (on the key's own note), and the sound's own note (one of the Soundboard's: as
        near as the player can tell, asked once)."""
        b = self.board
        if b.bounce is None or b.proc is None:
            return
        bpm = self.board_clock().bpm
        b.bounce_bpm = round(bpm, 3)
        lv = self.bounce_level
        self.board_tell(do="fx", space=lv("space") / 10, echo=lv("echo") / 10, tone=lv("tone") / 10,
                        secs=round(ECHO_BEATS * 60.0 / bpm, 4))
        self.board_tell(do="drone", level=lv("drone") / 10, note=BN.root_of(self.bounce_get("key")))
        sid = self.bounce_sound_id()
        if sid.startswith("Tones/"):
            self.board_tell(do="tone", id=sid)         # (made ready now: it takes a moment, the first time)
        elif sid in b.ready and sid not in b.pitch:
            self.board_tell(do="pitch", id=sid)

    # -- its buttons ---------------------------------------------------------------------------------------------------
    def press_bounce(self, name, repeat):
        """A a ball more, B one fewer; ▲▼ pick a slider, ◀▶ move it (held: on and on); X its next sound, Y its next
        scale, SELECT its next key (each said as it changes: what's heard, a button away); L and R the Soundboard's
        page before and after; START its card (paused: its shape's there)."""
        b = self.board
        w = b.bounce
        if name in ("up", "down"):
            b.bounce_sel = (b.bounce_sel + (1 if name == "down" else -1)) % len(BN.SLIDERS)
        elif name in ("left", "right"):
            key = BN.SLIDERS[b.bounce_sel][0]
            self.bounce_set_level(key, self.bounce_level(key) + (1 if name == "right" else -1))
        elif repeat:
            return None
        elif name == "a":
            if not w.add():
                self.toast(f"That's as many balls as there can be ({BN.BALLS_MOST})", 2)
        elif name == "b":
            w.drop()
        elif name == "x":
            self.bounce_sound_step(1)
            self.toast(self.bounce_sound_name(self.bounce_sound_id()), BOUNCE_SAID)
        elif name == "y":
            self.bounce_choose("scale", 1)
            self.toast(self.bounce_get("scale"), BOUNCE_SAID)
        elif name in ("l", "r", "l2", "r2"):
            self.board_cycle(-1 if name in ("l", "l2") else 1)
            return None
        elif name == "select":
            self.bounce_choose("key", 1)
            self.toast(f"Key: {self.bounce_get('key')}", BOUNCE_SAID)
        elif name == "start":
            b.card = "bounce"
            self.sim_opts = 0
        else:
            return None
        self.dirty = True
        return None

    def bounce_shape(self, way):
        b = self.board
        names = [n for n, _ in BN.SHAPES]
        name = names[(names.index(self.bounce_get("shape")) + way) % len(names)]
        self.set_setting("bounce_shape", name)
        if b.bounce is not None:
            b.bounce.reshape(BN.shape_sides(name))
            b.bounce_lit = [0.0] * b.bounce.sides

    def bounce_choose(self, key, way):
        """The next key, scale or snapping (◀▶ on its card; its SELECT: the key, its Y: the scale; the Sequencer's
        SELECT: the scale)."""
        choices = {"key": BN.KEYS, "scale": tuple(BN.SCALES), "snap": ("On", "Off")}[key]
        was = self.bounce_get(key)
        self.bounce_put(key, choices[(choices.index(was) + way) % len(choices)])
        if key == "key":
            self.bounce_told()                         # (its drone: the new key's)

    def bounce_sound_step(self, way):
        sounds = self.bounce_sounds()
        sid = self.bounce_sound_id()
        i = sounds.index(sid) if sid in sounds else (-1 if way > 0 else 0)
        self.bounce_set_sound(sounds[(i + way) % len(sounds)])

    def bounce_set_sound(self, sid):
        self.set_setting("bounce_sound", sid)
        self.board_load()                              # (one that's on no button: its player has it too)
        self.bounce_told()

    def bounce_rows(self):
        """Its card: (key, label, value or None: A does it)."""
        return [("shape", "Shape", self.bounce_get("shape")),
                ("sound", "Sound", self.bounce_sound_name(self.bounce_sound_id())),
                ("key", "Key", self.bounce_get("key")), ("scale", "Scale", self.bounce_get("scale")),
                ("snap", "Snap to the tempo", self.bounce_get("snap"))]

    def press_bounce_card(self, name, repeat):
        """Its card: ▲▼ a row, ◀▶ change it; A, START or B, on with it."""
        rows = self.bounce_rows()
        sel = self.sim_opts % len(rows)
        key = rows[sel][0]
        if name in ("up", "down"):
            self.sim_opts = (sel + (1 if name == "down" else -1)) % len(rows)
        elif repeat:
            return None
        elif name in ("left", "right") and key == "shape":
            self.bounce_shape(1 if name == "right" else -1)
        elif name in ("left", "right") and key == "sound":
            self.bounce_sound_step(1 if name == "right" else -1)
        elif name in ("left", "right") and key in ("key", "scale", "snap"):
            self.bounce_choose(key, 1 if name == "right" else -1)
        elif name in ("a", "b", "start"):
            self.board.card = None
            self.sim_close()
            self.board.bounce_at = time.monotonic()    # (the balls go on from where they were)
            self.bounce_going()
        else:
            return None
        self.dirty = True
        return None

    def bounce_going(self):
        """It's playing again (or for the first time): its page as it is now, and drawn frame by frame from now (its
        page said it was paused, and wasn't to be drawn again for a while)."""
        if self.board_shown():
            self.sim_game()
            self.sim_next = 0.0
        self.dirty = True

    def bounce_card_hints(self):
        return [("▲▼", "Choose"), ("◀▶", "Change"), ("START", "Play on")]

    # -- the balls, as time goes by ------------------------------------------------------------------------------------
    def bounce_tick(self, now):
        """(board_tick's, its page up.) The balls moved on, a wall hit lit; and a look ahead: a ball that's going to
        hit a wall before the next look, its note told its player now, heard as it hits."""
        b = self.board
        w = b.bounce
        if w is None:
            return
        if b.card is not None or b.proc is None:       # (its card up: paused)
            b.bounce_at = now
            return
        if round(self.board_clock().bpm, 3) != b.bounce_bpm:
            self.bounce_told()                         # (a new tempo, here or from your others: its echo's)
        dt = min(BOUNCE_STEP_MOST, max(0.0, now - b.bounce_at))
        b.bounce_at = now
        for k, t, ball, hard, x in w.step(dt) if dt > 0 else ():
            when = now - (w.t - t)
            self.bounce_light(k, when)
            if not self.bounce_planned(ball, k, when):     # (not seen coming: a ball just added, the shape turned)
                self.bounce_note(k, when, ball, hard, x)
        if 0 <= now - b.bounce_look < BOUNCE_LOOK:     # (looked ahead a moment ago, further than till the next)
            return
        b.bounce_look = now
        for k, t, ball, hard, x in w.clone().step(BOUNCE_AHEAD):   # (what's coming: told now, to be heard on time)
            when = now + (t - w.t)
            if not self.bounce_planned(ball, k, when):
                self.bounce_note(k, when, ball, hard, x)
        for key in [key for key, ts in b.bounce_plan.items() if ts[-1] < now - 1.0]:
            del b.bounce_plan[key]

    def bounce_planned(self, ball, k, when):
        """That ball's note off that wall's been told already (looking ahead), for about then."""
        return any(abs(t - when) < 0.03 for t in self.board.bounce_plan.get((ball, k), ()))

    def bounce_light(self, k, when):
        b = self.board
        if k < len(b.bounce_lit):
            b.bounce_lit[k] = when

    def bounce_note(self, k, when, ball=None, hard=1.0, x=0.0):
        """A ball off wall k (when: time.monotonic(), to come or just gone): its note, heard BOUNCE_LATE after it
        (snapping: at the next eighth of the tempo; once, for each wall and eighth), louder the straighter it hit,
        and from the side it hit on."""
        b = self.board
        if ball is not None:
            plan = b.bounce_plan.setdefault((ball, k), [])
            plan.append(when)
            del plan[:-4]
        key, scale = self.bounce_get("key"), self.bounce_get("scale")
        sid = self.bounce_sound_id()
        own = BN.TONE_ROOT if sid.startswith("Tones/") else b.pitch.get(sid)
        semis = BN.note_semis(BN.wall_note(k, key, scale), own, key)
        while semis > 24:
            semis -= 12
        while semis < -24:
            semis += 12
        at = when + BOUNCE_LATE
        if self.bounce_get("snap") == "On":
            c = self.board_clock()
            beat = math.ceil(c.beat(at) / BOUNCE_GRID - 1e-6) * BOUNCE_GRID
            slot = (k, round(beat / BOUNCE_GRID))
            if slot in b.bounce_slots:
                return
            b.bounce_slots[slot] = beat
            if len(b.bounce_slots) > 64:
                b.bounce_slots = dict(list(b.bounce_slots.items())[-32:])
            at = c.at(beat)
        gain = BOUNCE_GAIN * (BOUNCE_SOFT + (1 - BOUNCE_SOFT) * max(0.0, min(1.0, hard)))
        self.board_tell(do="note", id=sid, semis=round(semis, 3), gain=round(gain, 3), at=round(at, 4),
                        pan=round(BOUNCE_PAN * max(-1.0, min(1.0, x)), 3))
        self.glow_flash(ACCENT, at)                    # (your LEDs, if there are: as it's heard, in the shape's colour)

    # -- its page ------------------------------------------------------------------------------------------------------
    def bounce_page(self, s):
        """(board_page's.) What the page draws of it, as it is now (None: it's not up)."""
        b = self.board
        w = b.bounce
        if w is None:
            s.bounce = None
            return
        key, scale = self.bounce_get("key"), self.bounce_get("scale")
        lit = (b.bounce_lit + [0.0] * w.sides)[:w.sides]
        s.bounce = {"corners": w.corners(), "balls": [(x, y) for _, x, y, _, _ in w.balls], "lit": lit,
                    "colour": ACCENT, "paused": b.card == "bounce",
                    "shape": self.bounce_get("shape"), "key": key, "scale": scale, "count": len(w.balls),
                    "sound": self.bounce_sound_name(self.bounce_sound_id()), "sel": b.bounce_sel,
                    "sliders": [(k, label, self.bounce_level(k), low, high) for k, label, low, high, _ in BN.SLIDERS]}
        s.own_hints = [("A B", "Balls"), ("SELECT", "Key"), ("START", "Pause"), ("HOME", "Back")]

    # -- its frames, while its balls move ------------------------------------------------------------------------------
    def bounce_moving(self):
        """Its balls are moving on the screen (its page up, no card over it, its player there, the screen not dark)."""
        b = getattr(self, "board", None)
        return bool(b is not None and b.bounce is not None and b.card is None and b.proc is not None
                    and self.sim_opts is None and not self.resting and self.board_shown())

    def bounce_quick(self):
        """Its page can be drawn its own way now: it's playing, on a screen that takes a part of its picture in its own
        pixels (a real one: not a picture for the web page alone, nor a small LCD's)."""
        b = getattr(self, "board", None)
        return (b is not None and b.bounce is not None and b.card is None and self.sim_opts is None
                and hasattr(self.fb, "show_own") and self.board_shown())

    def bounce_mine(self, q):
        """What's on the screen is what this left there (nothing's been drawn since, nor the screen set up again)."""
        fb = self.fb
        return q.fb is fb and q.count == fb.frames and fb.last_shown is not None and not fb.clear_next

    def bounce_ready(self):
        """Its next frame's just the shape and its balls: the rest of its page is on the screen as it was left."""
        q = self.board.frames if self.bounce_quick() else None
        return q is not None and self.bounce_mine(q)

    def bounce_only(self, now):
        """(media.py's tick: is this all there is to do?) True between two looks round at everything else, BOUNCE_ROUND
        apart, while its balls move: they're moved on, if its next frame's due. False: a look round, as ever."""
        b = getattr(self, "board", None)
        q = b.frames if b is not None else None
        if q is None:
            return False
        if not 0 <= now - q.round < BOUNCE_ROUND or self.soon_jobs or self.resting or not self.bounce_ready():
            q.round = now
            return False
        if now >= self.sim_next:
            self.bounce_tick(now)
            self.bounce_next(now, alone=True)
        return True

    def bounce_next(self, now, alone=False):
        """Its next frame's due, its balls moved on to now: drawn as the loop comes to it (media.py's flush), and the
        one after it on a steady beat. The rest of its page is looked at now and then too. alone: this is all there is
        to do this time (no look round at everything else)."""
        q = self.board.frames
        q.began, q.kind = now, 0 if alone else 1
        self.bounce_step = True
        if not 0 <= now - q.seen < BOUNCE_SEEN:
            q.seen = now
            self.dirty = True
        rate = q.rate if self.board.proc is not None else BOUNCE_RATES[-1]   # (its player's not there: nothing moves)
        nxt = self.sim_next + 1.0 / rate
        self.sim_next = nxt if nxt > now else now + 1.0 / rate     # (behind: the beat starts again)

    def bounce_paced(self, q, now):
        """A frame's on the screen: how many there are to be a second, by how long they take of late (from its balls
        moved on to it there; those with a look round at everything else longer, and as many of them at any rate)."""
        if q.began is None:
            return
        took, q.began, was = now - q.began, None, q.took[q.kind]
        q.took[q.kind] = took if was is None else 0.9 * was + 0.1 * took
        if 0 <= now - q.rated < BOUNCE_RATED:
            return
        q.rated = now
        alone = min(t for t in q.took if t is not None)    # (there are none by themselves, few enough of them a second)
        more = max(0.0, (q.took[1] or 0.0) - alone) / BOUNCE_ROUND
        i = BOUNCE_RATES.index(q.rate)
        if alone * q.rate + more > BOUNCE_SHARE[1]:
            q.rate = BOUNCE_RATES[min(i + 1, len(BOUNCE_RATES) - 1)]
        elif i and alone * BOUNCE_RATES[i - 1] + more <= BOUNCE_SHARE[0]:
            q.rate = BOUNCE_RATES[i - 1]

    def bounce_frame(self):
        """The shape and its balls as they are now, straight on the screen; the rest of it stays as it is (a piece of it
        put there again now and then). For the web page, a picture of the lot, if it asks."""
        b, fb = self.board, self.fb
        q, w = b.frames, b.bounce
        how = self.bounce_now()
        _, _, balls, lit, now = how
        shades = [255 * (BN.DIM + (1 - BN.DIM) * BN.glow_of(t, now)) for t in lit]
        fb.show_own(q.easel.draw(w.sides, w.angle, balls, shades), q.own,
                    functools.partial(bounce_picture, q.still, q.over, q.box, q.fonts, ACCENT, how))
        if q.pieces and not 0 <= now - q.again < BOUNCE_AGAIN / len(q.pieces):
            q.again, q.piece = now, (q.piece + 1) % len(q.pieces)
            piece = q.pieces[q.piece]
            if piece[2] is None:
                piece[2] = fb.own_pixels(q.page, piece[1])
            fb.show_own(piece[2], piece[1])
        q.count = fb.frames
        self.bounce_paced(q, time.monotonic())

    def bounce_now(self):
        """Its shape and balls as they are now: (how many sides, turned how far, where the balls are, when each wall was
        last hit, the time). Its own: they go on changing."""
        b = self.board
        w = b.bounce
        return (w.sides, w.angle, [(x, y) for _, x, y, _, _ in w.balls], (b.bounce_lit + [0.0] * w.sides)[:w.sides],
                time.monotonic())

    def render_bounce(self, s, at):
        """(sims.py's render_sim, its balls moving: something may have changed.) Its page, at `at`: the rest of it drawn
        again if it's changed, and put on the screen where it has; then its shape and balls."""
        b, fb = self.board, self.fb
        q = b.frames
        if q is None or q.fb is not fb:
            q = b.frames = Frames(fb, time.monotonic())
        v = s.bounce
        rest = (tuple(v["sliders"]), v["sel"], v["sound"], v["key"], v["scale"], v["count"], BG, ACCENT, scale())
        top = (rest, self.msg, self.bored_said(), self.group_shown())
        mine = self.bounce_mine(q)
        if not mine or top != q.top or self.sim_base[1] is not q.base:
            self.bounce_still(q, s, at, rest, mine)
            q.top, q.began = top, None                 # (not how long a frame takes: not counted as one)
        self.bounce_frame()

    def bounce_still(self, q, s, at, rest, mine):
        """The page but for its shape and balls: drawn, and put on the screen where it's changed (all of it, if what's
        there isn't this: mine False). Where the shape goes, that's the next frame's."""
        from ..fine import ImageChops, ImageDraw
        fb, was = self.fb, q.page
        if rest != q.rest or self.sim_base[1] is not q.base:
            q.base, q.rest = self.sim_base[1], rest
            q.still = q.base.copy()
            s.taps = []                                # (its places to tap: put down as its line's drawn)
            s.draw_bounce(q.still, *at)
            q.box, q.fonts = s.bounce_box(*at), s.bounce_fonts()
        q.page, q.over = q.still, None
        if not s.bounce["balls"] or self.msg or self.bored_said() or self.group_shown() is not None:
            q.page = q.still.copy()                    # (over it all: what's said with no balls there, or a notice)
            BN.draw_words(ImageDraw.Draw(q.page), q.box, s.bounce, q.fonts)
            where = self.sim_msg(q.page)
            q.over = self.bounce_over(q.still, q.page, where if s.bounce["balls"] else None)
        if mine and was.size == q.page.size and detail(was) == detail(q.page):
            new = ImageChops.difference(was, q.page)
            changed = lambda box: new.crop(box).getbbox()   # noqa: E731
        else:
            changed = lambda box: (0, 0, box[2] - box[0], box[3] - box[1])   # noqa: E731
            fb.show(bounce_picture(q.still, q.over, q.box, q.fonts, ACCENT, self.bounce_now()))
            q.easel = None                             # (the lot, as a picture: the once)
            self.bounce_places(q)
        for piece in q.pieces:
            part = changed(piece[0])
            if part is None:
                continue
            piece[2] = None
            if mine:                                   # (and a pixel round it: it's smoothed so far, where it's scaled)
                x, y = piece[0][:2]
                own = fb.own_box((max(0, x + part[0] - 1), max(0, y + part[1] - 1), min(fb.w, x + part[2] + 1),
                                  min(fb.h, y + part[3] + 1)))
                fb.show_own(fb.own_pixels(q.page, own), own)
        if q.easel is None or q.colours != (BG, ACCENT) or changed(q.square) is not None:
            self.bounce_easel(q)

    def bounce_over(self, still, page, box=None):
        """What's over it all: what page has that still hasn't (in box, if that's known). (where, a picture of it, a
        mask of just it), or None if there's nothing. Each line of it is its own from its first pixel to its last, its
        words and all."""
        import numpy as np
        from PIL import Image
        from ..fine import ImageChops, made_fine
        box = box or ImageChops.difference(still, page).getbbox()
        if box is None:
            return None
        a, b = (np.asarray((p.pic if detail(p) > 1 else p).convert("RGB")) for p in (still.crop(box), page.crop(box)))
        mask = Image.fromarray(BN.filled((a != b).any(axis=2)).astype(np.uint8) * 255)
        return box, page.crop(box), made_fine(mask, detail(page))

    def bounce_places(self, q):
        """Where the shape's part of the page is (a square round it; as wide as the page on a screen that's written to a
        line at a time, the GPi Case's: whole lines go there in one go), and the rest of it, in pieces: small ones, so
        that none, put on the screen again, holds up a frame."""
        fb = self.fb
        cx, cy, r, wall, _ = BN.place(q.box)
        half = r + wall + 2                            # (a triangle's corners reach a wall's thickness past r)
        y0, y1 = math.floor(cy - half), math.ceil(cy + half)
        x0, x1 = (0, fb.w) if fb.same and not fb.turn else (math.floor(cx - half), math.ceil(cx + half))
        q.square = (x0, y0, x1, y1)
        q.own = fb.own_box(q.square)
        q.pieces, q.piece = [], 0
        for a0, b0, a1, b1 in ((0, 0, fb.w, y0), (0, y0, x0, y1), (x1, y0, fb.w, y1), (0, y1, fb.w, fb.h)):
            n = math.ceil(max(0, a1 - a0) * max(0, b1 - b0) / BOUNCE_PIECE)
            cuts = [b0 + (b1 - b0) * k // n for k in range(n + 1)] if n else []
            q.pieces += [[(a0, c0, a1, c1), fb.own_box((a0, c0, a1, c1)), None] for c0, c1 in zip(cuts, cuts[1:])
                         if c1 > c0]

    def bounce_easel(self, q):
        """The shape's part of the screen, ready to be drawn on: what's there of the page, and of what's over it all."""
        import numpy as np
        from PIL import Image
        fb = self.fb
        x, y, w, h, kx, ky, _ = q.own
        if q.easel is None or q.colours != (BG, ACCENT):
            strip = Image.new("RGB", (256, 1))
            strip.putdata([co_mix(BG, ACCENT, i / 255) for i in range(256)])
            table = np.frombuffer(fb.pack(strip), "<u2" if fb.bpp == 16 else "<u4")
            cx, cy, r, wall, ball = BN.place(q.box)
            k, mid = min(kx, ky), 0.5 - 0.5 / detail(q.page)   # (just where, and as big as, a picture of it is drawn:
            q.easel = BN.Easel(table, ((cx + mid) * kx - x, (cy + mid) * ky - y), r * k, wall * k, (ball + 0.5) * k)
            q.colours = (BG, ACCENT)                   # it mustn't jump as it's paused)
        if q.square[2] - q.square[0] == fb.w:          # (as wide as the page: its sliders in it)
            paper = np.array(fb.own_pixels(q.page, q.own))
        else:
            paper = np.full((h, w), q.easel.table[0])
        over, part = None, None
        if q.over is not None:
            a0, b0, a1, b1 = q.over[0]
            part = meet(q.square, (a0 - 2, b0 - 2, a1 + 2, b1 + 2))    # (and what smoothing makes of its edges)
        if part is not None:
            own = fb.own_box(part)
            top = fb.own_pixels(q.page, own)
            at = (slice(own[1] - y, own[1] - y + own[3]), slice(own[0] - x, own[0] - x + own[2]))
            paper[at] = top
            over = np.zeros((h, w), bool)
            over[at] = BN.filled(top != fb.own_pixels(q.still, own))
        q.easel.lay(paper, over)

    # -- the web page --------------------------------------------------------------------------------------------------
    def bounce_web_state(self):
        """What the web page shows of it (asked from its own thread: only looked at)."""
        b = getattr(self, "board", None)
        w = b.bounce if b is not None else None
        bank = b.bank() if b is not None else None
        own = [{"id": f"Tones/{t}", "name": t} for t in BN.TONES]
        sounds = own + [{"id": sid, "name": B.title(sid)} for sid in
                        dict.fromkeys(bk["pads"][p] for bk in (b.banks if b is not None else []) for p in B.PADS
                                      if bk["pads"].get(p))]
        return {"on": w is not None, "paused": w is not None and b.card == "bounce",
                "balls": len(w.balls) if w is not None else 0, "most": BN.BALLS_MOST,
                "spin": w.spin if w is not None else self.bounce_level("spin") * BN.SPIN_STEP,
                "speed": w.speed if w is not None else self.bounce_level("speed") * BN.SPEED_STEP,
                "spins": [-BN.SPIN_MOST, BN.SPIN_MOST, BN.SPIN_STEP], "speeds": list(BN.SPEEDS) + [BN.SPEED_STEP],
                "shape": self.bounce_get("shape"), "shapes": [n for n, _ in BN.SHAPES],
                "key": self.bounce_get("key"), "keys": list(BN.KEYS),
                "scale": self.bounce_get("scale"), "scales": list(BN.SCALES),
                **{k: self.bounce_level(k) for k in BN.LEVELS}, "snap": self.bounce_get("snap"),
                "sound": self.bounce_sound_id(), "sounds": sounds, "open": bool(b is not None and b.proc is not None
                                                                              and self.board_shown()),
                "bank": bank["name"] if bank is not None else ""}

    def bounce_web(self, want):
        """The web page's Bounce: started or left, paused or not, balls added or taken away, how fast, the shape, key,
        scale, sound, its sound's space, echo, tone and drone (0 to 10), and snapping, any of them. Why not, or
        None."""
        b = self.board_open()
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)   # noqa: E731
        checks = {"shape": tuple(dict(BN.SHAPES)), "key": BN.KEYS, "scale": tuple(BN.SCALES), "snap": ("On", "Off")}
        for k, choices in checks.items():
            if k in want and want[k] not in choices:
                return "Bad request"
        for k in ("spin", "speed"):
            if k in want and not num(want[k]):
                return "Bad request"
        for k in BN.LEVELS:
            low, high, _ = BN.SLIDER[k]
            if k in want and not (type(want[k]) is int and low <= want[k] <= high):
                return "Bad request"
        if "balls" in want and not (type(want["balls"]) is int and 0 <= want["balls"] <= BN.BALLS_MOST):
            return f"Up to {BN.BALLS_MOST} balls"
        if "sound" in want and not (isinstance(want["sound"], str) and (want["sound"] in
                                    {f"Tones/{t}" for t in BN.TONES} or B.where(b.banks, want["sound"]) is not None)):
            return "There's no such sound on the Soundboard"
        now = time.monotonic()
        if want.get("on") is True and b.bounce is None:
            if not self.board_shown():
                return "Open the Soundboard on the Pi first"
            self.bounce_start(now)
        elif want.get("on") is False and b.bounce is not None:
            self.bounce_leave()
        for k in ("key", "scale", "snap"):
            if k in want and want[k] != self.bounce_get(k):
                self.bounce_put(k, want[k])
                if k == "key":
                    self.bounce_told()
        if "shape" in want and want["shape"] != self.bounce_get("shape"):
            names = [n for n, _ in BN.SHAPES]
            self.bounce_shape(names.index(want["shape"]) - names.index(self.bounce_get("shape")))
        if "sound" in want and want["sound"] != self.bounce_sound_id():
            self.bounce_set_sound(want["sound"])
        w = b.bounce
        for k, (low, high) in (("spin", (-BN.SPIN_MOST, BN.SPIN_MOST)), ("speed", BN.SPEEDS)):
            if k in want:
                v = round(min(high, max(low, float(want[k]))), 2)
                if w is not None:
                    setattr(w, k, v)
                self.set_setting("bounce_" + k, f"{v:.2f}")
        for k in BN.LEVELS:
            if k in want and want[k] != self.bounce_level(k):
                self.bounce_set_level(k, want[k])
        if w is not None and "balls" in want:
            while len(w.balls) < want["balls"] and w.add():
                pass
            while len(w.balls) > want["balls"] and w.drop():
                pass
        if w is not None and "paused" in want:
            if want["paused"] is True and b.card is None:
                b.card = "bounce"
                self.sim_opts = 0
            elif want["paused"] is False and b.card == "bounce":
                b.card = None
                self.sim_close()
                b.bounce_at = now
                self.bounce_going()
        self.dirty = True
        return None
