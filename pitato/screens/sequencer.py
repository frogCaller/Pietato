"""The Soundboard's Sequencer (sequencer.py: the tune, and its page): its buttons, its tune kept with the settings, its
cells told to the Soundboard's player as part of the loop (so each is heard at its very moment, in time with a loop
recorded there, with Bounce, and with your other Pietatos' Soundboards), its card (START), and the sound's bars, as
its player says them. One of the Soundboard's three pages (L and R go round them: screens/soundboard.py's
board_cycle): B on its page starts it and stops it. It goes on playing when you leave it for the Soundboard's buttons
(or Bounce), so they can be played over it, and START held there (which clears the loop) stops it too.

Its rows: a sound each, the lead last. X on one has the sounds there are, to pick from (a card: yours first, the ones
recorded last first; none heard till X there). Under the grid, Add a row does the same for a new one, and Record a
sound, where there's a microphone, records one and gives it a row of its own (from X's card: gives it to that row; or,
on a row with a recording of yours, records over that one). START's card has them too, and takes a row out.

With other Pietatos in it (screens/seqlong.py), what's here is the tune they share: b.seq is the sixteen steps that are
on the page, one's of theirs, and what's changed goes to all of them."""
import random
import time

from .. import bounce as BN
from .. import sequencer as SQ
from .. import soundbank as B
from ..library import VOLUME_STEP
from ..seqlink import LONG_PART
from ..theme import ACCENT
from .seqlong import steps_said

SEQ_HOW = ("A: a cell on or off. X: its note (a drum's: its sound). Y changes the tune a little. SELECT: the scale. L "
           "and R: the Soundboard and Bounce.")
SEQ_LONG_HOW = "{n} Pietatos, {steps} steps. ▶ past a page's last step goes on to the next one's."
SEQ_PICK = "Yours come first, the newest at the top."
SEQ_HOWS = {"all": "All together", "own": "Take turns"}   # They play, on its card (seqlink.py's LONG_HOWS)
SEQ_ALWAYS = -1e12               # the beat a cell's heard from: any (a loop's layer waits for its next time round)
DPAD = ("up", "down", "left", "right")


class SequencerScreen:
    """The Soundboard's Sequencer: a mode of its page."""

    # -- its tune ------------------------------------------------------------------------------------------------------
    def seq_tune(self):
        """Its tune: [its grid, the lead's notes] (sequencer.py), as it was kept; the first time, made from this
        Pietato's name."""
        b = self.board
        if b.seq is None:
            got = SQ.loads(self.setting("seq_tune"))
            if got is None:
                got = SQ.born(SQ.seed_of(self.own_name()))
            b.seq = [got[0], got[1]]
        return b.seq

    def seq_keep(self):
        """Its tune kept with the settings (as its page is left, not at each cell). Another's: that one keeps it."""
        b = getattr(self, "board", None)
        if b is None or b.seq is None:
            return
        j = self.seq_long()
        if j is not None:
            if j.mine:
                self.seq_long_keep(j)
            return
        text = SQ.dumps(*b.seq)
        if self.setting("seq_tune") != text:
            self.set_setting("seq_tune", text)

    def seq_sounds(self):
        """Each row's sound: the drums' (any sound of the Soundboard's), and last the lead's (one of the player's own,
        as Bounce has them). One that's gone since (a file of yours taken away), or isn't of its row's kind: the one
        its row starts with. (Asked for each frame: worked out again when the setting, your sounds or how many rows
        there are have changed.)"""
        b = self.board
        j = self.seq_long()
        if j is not None:
            return self.seq_long_sounds(j)
        lead = len(self.seq_tune()[0]) - 1
        text = str(self.setting("seq_sounds") or "")
        had = b.seq_rows
        if had is not None and had[0] == (text, lead) and had[1] is b.seen:
            return list(had[2])
        *kept, tone = text.split("|")
        yours = {name for name, _, _ in b.seen[0]} if b.seen is not None else None   # (None: not looked at yet)
        starters, out = self.board_pack(), []
        for r in range(lead):
            sid = kept[r] if r < len(kept) else ""
            first = SQ.DRUMS[r] if r < len(SQ.DRUMS) else SQ.MORE_SOUND
            if B.is_starter(sid):
                out.append(sid if sid in starters else first)
            else:
                there = B.sound_name(sid) is not None and (yours is None or sid in yours)
                out.append(sid if there or self.seq_theirs(sid) is not None else first)
        out.append(tone if tone.startswith("Tones/") and tone[6:] in BN.TONES else SQ.LEAD)
        b.seq_rows = ((text, lead), b.seen, out)
        return list(out)

    def seq_set_sound(self, row, sid):
        sounds, j = self.seq_sounds(), self.seq_long()
        if j is None:
            sounds[row] = sid
            self.set_setting("seq_sounds", "|".join(sounds))
        elif row in (-1, len(sounds) - 1):
            self.seq_long_put({"tone": sid})
        else:
            rows = [list(r) for r in j.tune.rows()]
            rows[row] = [rows[row][0], *self.seq_named(sid)]
            self.seq_long_put({"rows": rows})
        self.board_load()                              # (one that's on no button: its player has it too)
        self.seq_told()
        self.board_loop_tell()

    def seq_choices(self):
        """The sounds a row can have, and where each is from: [(sound, "Yours" or its bank's name)]. Yours first, the
        newest of them first; then the rest of what's on the Soundboard's buttons, bank by bank, and the Sequencer's
        own three, if they're on none."""
        theirs = [(bank["pads"].get(pad), bank["name"]) for bank in self.board.banks for pad in B.PADS]
        rest = [(sid, name) for sid, name in theirs if sid and B.is_starter(sid)]
        on = {sid for sid, _ in rest}
        return ([(sid, "Yours") for sid in self.board_mine()] + rest
                + [(sid, "Drums") for sid in SQ.DRUMS if sid not in on])

    # -- more rows, and one out ----------------------------------------------------------------------------------------
    def seq_feet(self):
        """Its buttons under the grid (SQ.FEET): Add a row, till there are as many as there can be; Record a sound,
        where there's a microphone; Add a Pietato, where there's another of yours on (not on one that was added: the one
        that did has it)."""
        others = not self.seq_guest() and (bool(self.board.peers) or self.seq_long() is not None)
        return ((("add",) if len(self.seq_tune()[0]) < SQ.ROWS_MOST else ()) + (("rec",) if self.seq_records() else ())
                + (("pie",) if others else ()))

    def seq_records(self):
        """A sound can be recorded for it now: there's a microphone, and its player's there."""
        b = self.board
        return b.mic is not None and b.proc is not None

    def seq_add_row(self, sid):
        """A row more, over the lead, with that sound: nothing on in it yet, and ◀▶▲▼ on its first cell. False:
        there's no room for one."""
        b = self.board
        grid, notes = self.seq_tune()
        at = len(grid) - 1
        if len(grid) >= SQ.ROWS_MOST:
            return False
        sounds, j = self.seq_sounds(), self.seq_long()
        sounds.insert(at, sid)
        b.seq = [SQ.with_row(grid), notes]
        b.seq_at = (at, 0)
        if j is not None:
            self.seq_rows_said(j, j.tune.rows() + [(j.tune.new_row(), *self.seq_named(sid))])
        self.seq_rows_kept(sounds)
        return True

    def seq_drop_row(self, r):
        """That row taken out, with what's on in it. (Not the lead, nor the last there is beside it.)"""
        b = self.board
        grid, notes = self.seq_tune()
        if not 0 <= r < len(grid) - 1 or len(grid) <= 2:
            return
        sounds, j = self.seq_sounds(), self.seq_long()
        name = self.seq_sound_name(sounds.pop(r))
        b.seq = [SQ.without_row(grid, r), notes]
        if j is not None:
            self.seq_rows_said(j, [row for k, row in enumerate(j.tune.rows()) if k != r])
        self.seq_rows_kept(sounds)
        self.toast(f"The {name} row's out", 2)

    def seq_rows_said(self, j, rows):
        """(With others in it.) Its rows are these now: the others told."""
        j.rows_were = [row[0] for row in rows]
        self.seq_long_put({"rows": [list(row) for row in rows]})

    def seq_rows_kept(self, sounds):
        """Its rows changed (sounds: each one's, now): kept, tune and sounds together, and its player told."""
        if self.seq_long() is None:
            self.set_setting("seq_sounds", "|".join(sounds))
        self.seq_keep()
        self.board_load()
        self.seq_told()
        self.seq_changed()
        self.seq_going()

    @staticmethod
    def seq_sound_name(sid):
        return sid.split("/", 1)[1] if sid.startswith("Tones/") else B.title(sid)

    def seq_key(self):
        """Its key and scale: Bounce's (one key for the Soundboard's tunes)."""
        return self.bounce_get("key"), self.bounce_get("scale")

    def seq_hits(self):
        """Its cells as the loop has them, while it's playing: [[beat, sound, semitones, from which beat (any), a
        bar's beats, how loud]] (soundplay.py's loop_from). With others in it: all of theirs, over as many bars (once
        this one's in time with them)."""
        b = getattr(self, "board", None)
        if b is None or not b.seq_on or b.seq is None:
            return []
        j = self.seq_long()
        if j is not None:
            hits, long = j.tune.hits(self.seq_long_sounds(j)) if j.ready else ([], SQ.BAR)
            return [[beat, sid, semis, SEQ_ALWAYS, long, gain] for beat, sid, semis, gain in hits]
        key, scale = self.seq_key()
        return [[beat, sid, semis, SEQ_ALWAYS, SQ.BAR, gain]
                for beat, sid, semis, gain in SQ.hits(b.seq[0], b.seq[1], self.seq_sounds(), key, scale)]

    def seq_extra(self):
        """Its rows' sounds that its player needs (the drums': the lead's is made by the player itself), while it's up
        or playing."""
        b = self.board
        if not (b.seq_up or b.seq_on):
            return []
        return self.seq_sounds()[:-1]

    # -- its page up, and left -----------------------------------------------------------------------------------------
    def seq_start(self, now):
        """L or R on to it (board_cycle): its grid on the page (its tune playing or not, as it was: B starts it)."""
        b = self.board
        if b.bounce is not None:
            self.bounce_leave()
        self.seq_tune()
        b.seq_up = True
        b.card = None
        self.sim_close()
        self.board_load()
        self.seq_told()
        self.board_loop_tell()
        self.seq_going()

    def seq_leave(self):
        """L or R on to another page: its page is left (the Soundboard's buttons again, or Bounce). Its tune plays
        on, if it was. (HOME leaves the Soundboard altogether, its page up for the next time: sims.py's sim_home.)"""
        b = self.board
        self.seq_keep()
        b.seq_up = False
        b.card = None
        self.sim_close()
        self.board_tell(do="bars", on=False)
        b.bars = None
        self.dirty = True

    def seq_told(self):
        """Its player told what the Sequencer wants of it: the sound's bars while its page is up, and the lead's
        sound made ready (it takes a moment, the first time)."""
        b = self.board
        if b.proc is None or not (b.seq_up or b.seq_on):
            return
        self.board_tell(do="tone", id=self.seq_sounds()[-1])
        if b.seq_up:
            self.board_tell(do="bars", on=True)

    def seq_going(self):
        """Its page as it is now, and drawn frame by frame from now (it may have been still)."""
        if self.board_shown():
            self.sim_game()
            self.sim_next = 0.0
        self.dirty = True

    def seq_changed(self):
        """A cell, a note or a sound changed: its player told the loop as it is now, and the others that are in it."""
        j = self.seq_long()
        if j is not None:
            part = LONG_PART + j.shown
            if j.tune.put_tune(j.shown, *self.board.seq):
                self.seq_long_say([part])
        self.board_loop_tell()
        self.dirty = True

    # -- its buttons ---------------------------------------------------------------------------------------------------
    def press_seq(self, name, repeat):
        """◀▶▲▼ move from cell to cell (held: on and on; round the edges, or on to the next Pietato's steps, with others
        in it), and on to its buttons: those on its line,
        over the grid, and those under it (◀▶ there: from one to the next); A a cell on or off, or a button's next, or
        what it does; B stops it, or starts it; X the sounds there are for a drum's row (press_seq_sounds), or a lead
        cell's next note; Y changes a little of the tune; SELECT the scale; L and R the Soundboard's page before and
        after; START its card."""
        b = self.board
        grid, notes = self.seq_tune()
        lead, feet = len(grid) - 1, self.seq_feet()
        r, c = self.seq_here()
        if name in DPAD:
            way = 1 if name in ("down", "right") else -1
            if name in ("up", "down"):                 # (its buttons, over the grid and under it, are lines of it too)
                lines = [SQ.KNOB_ROW, *range(len(grid))] + ([SQ.FOOT_ROW] if feet else [])
                r = lines[(lines.index(r) + way) % len(lines)]
            elif r == SQ.KNOB_ROW:                     # (one for each beat's four)
                c = (c + 4 * way) % SQ.STEPS
            elif r == SQ.FOOT_ROW:                     # (...and there, one for each share of the steps)
                c = SQ.foot_next(feet, c, way) if len(feet) > 1 else c
            else:
                if not 0 <= c + way < SQ.STEPS:
                    self.seq_long_on(way)
                c = (c + way) % SQ.STEPS
            b.seq_at = (r, c)
        elif repeat:
            return None
        elif name in ("l", "r", "l2", "r2"):
            self.board_cycle(-1 if name in ("l", "l2") else 1)
        elif r in (SQ.KNOB_ROW, SQ.FOOT_ROW) and name in ("a", "x"):   # (one of its buttons: A; X, nothing there)
            if name == "a" and r == SQ.KNOB_ROW:
                self.seq_knob(c // 4)
            elif name == "a":
                self.seq_foot(feet[SQ.foot_at(feet, c)])
        elif name == "a":
            grid[r][c] = not grid[r][c]
            if grid[r][c]:
                self.seq_hear(r, c)
            self.seq_changed()
        elif name == "b":
            self.seq_play(not b.seq_on)
        elif name == "x":
            if r == lead:                              # (a lead's cell: its next note, round and round; on, if off)
                if grid[r][c]:
                    notes[c] = (notes[c] + 1) % SQ.NOTES
                grid[r][c] = True
                self.seq_hear(r, c)
                self.seq_changed()
            else:
                self.seq_sounds_open(r)
        elif name == "y":
            self.seq_swap(SQ.mutated(grid, notes, getattr(self, "seq_rng", None) or random.Random()))
        elif name == "select":
            self.bounce_choose("scale", 1)
            self.seq_changed()
        elif name == "start":
            self.seq_keep()
            b.card = "seq"
            self.sim_opts = 0
        else:
            return None
        self.dirty = True
        return None

    def seq_here(self):
        """The cell ◀▶▲▼ are on, or which of its buttons (row, step): a row that's gone since, the last there is."""
        r, c = self.board.seq_at
        last = len(self.seq_tune()[0]) - 1
        return (last if r > last or (r == SQ.FOOT_ROW and not self.seq_feet()) else r), c

    def seq_tap(self, r, c):
        """A cell tapped, or one of its buttons, or a row's name (c: -1), on the web page's picture of this screen or a
        touch screen: moved to, and A does the rest (X, for a row's name: its sound; the lead's, its button's next)."""
        b = getattr(self, "board", None)
        if b is None or not b.seq_up or b.bounce is not None or b.rec is not None or b.placing is not None:
            return []
        lead = len(self.seq_tune()[0]) - 1
        if not (type(r) is int and type(c) is int and -1 <= c < SQ.STEPS and SQ.PART_ROW <= r <= lead):
            return []
        if r == SQ.PART_ROW:                           # (one of the Pietatos in it: its steps)
            j = self.seq_long()
            if j is not None and 0 <= c < j.tune.bars():
                self.seq_long_show(j.tune.members()[c][0])
            return []
        named = c == -1
        if named and r < 0:
            return []
        b.seq_at = (SQ.KNOB_ROW, SQ.STEPS - 4) if named and r == lead else (r, 0 if named else c)
        self.dirty = True
        return ["x" if named and r != lead else "a"]

    def seq_foot(self, key):
        """A on one of its buttons under the grid: the sounds to add a row with, one recorded for a new row, or your
        other Pietatos."""
        if key == "add":
            self.seq_sounds_open(None)
        elif key == "pie":
            self.seq_pies_open()
        else:
            self.seq_record(None)

    def seq_knob(self, k):
        """A on one of its buttons (SQ.KNOBS): the tempo, the key, the scale or the lead's sound, the next one
        (round and round); the lead's heard at the key's own note, the tune stopped."""
        b = self.board
        name = SQ.KNOBS[k]
        if name == "Tempo":
            bpm = round(self.board_clock().bpm)
            self.board_tempo(next((t for t in SQ.TEMPOS if t > bpm), SQ.TEMPOS[0]))
        elif name in ("Key", "Scale"):
            self.bounce_choose(name.lower(), 1)
            self.seq_changed()
        else:
            tones = [f"Tones/{t}" for t in BN.TONES]
            was = self.seq_sounds()[-1]
            sid = tones[(tones.index(was) + 1) % len(tones)] if was in tones else tones[0]
            self.seq_set_sound(-1, sid)
        if name in ("Key", "Lead") and not b.seq_on:
            self.board_sound(self.seq_sounds()[-1], semis=SQ.note_of(0, *self.seq_key()) - BN.TONE_ROOT,
                             gain=SQ.LEAD_GAIN)

    def seq_hear(self, r, c):
        """A cell just turned on, or its note changed: heard now as it is in the tune, while the tune's stopped
        (playing, it's heard as the bar comes round to it)."""
        b = self.board
        if b.seq_on:
            return
        semis, rows = 0, len(b.seq[0])
        if r == rows - 1:
            semis = SQ.note_of(b.seq[1][c], *self.seq_key()) - BN.TONE_ROOT
        self.board_sound(self.seq_sounds()[r], semis=semis, gain=SQ.gain_of(r, rows))

    def seq_play(self, on):
        """It's started, or stopped (its cells in the loop, or out of it), here and on the others that are in it: from
        the first one's steps, this bar."""
        b, j = self.board, self.seq_long()
        b.seq_on = bool(on)
        if j is not None:
            self.seq_long_put({"on": j.tune.anchor(self.board_beat(time.monotonic())) if on else None})
        self.seq_keep()
        if on:
            self.seq_told()
        self.board_loop_tell()
        self.seq_going()

    def seq_swap(self, tune):
        """Its tune replaced (changed a little, a new one, cleared)."""
        self.board.seq = [tune[0], tune[1]]
        self.seq_changed()

    # -- the sounds there are, for a row -------------------------------------------------------------------------------
    def seq_sounds_open(self, row):
        """The sounds to pick from (a card): for that row (on the one it has), or for a new one (None: on the first
        that no row has yet)."""
        b = self.board
        b.card, b.seq_for = "sounds", row
        sounds = self.seq_sounds()
        rows = self.seq_sound_rows()
        have = [k for k, (key, _, _) in enumerate(rows) if key == (sounds[row] if row is not None else None)]
        free = [k for k, (key, _, where) in enumerate(rows) if where is not None and key not in sounds]
        self.sim_opts, self.confirm = (have or free or [len(rows) - 1])[0], (None, 0.0)
        self.board_load()
        self.dirty = True

    def seq_sound_rows(self):
        """...its rows: where there's a microphone, Record a new sound, and before that, for a row with a recording of
        yours, to record over that one; then each sound, and where it's from."""
        b, out = self.board, []
        if self.seq_records():
            has = self.seq_sounds()[b.seq_for] if b.seq_for is not None else None
            if B.replaceable(has):
                out.append(("over", f"Record over {self.seq_sound_name(has)}", None))
            out.append(("rec", "Record a new sound", None))
        return out + [(sid, self.seq_sound_name(sid), bank) for sid, bank in self.seq_choices()]

    def seq_sound_hear(self, key):
        """One of them, heard: as loud as it'd be on that row."""
        b = self.board
        if key not in ("rec", "over"):
            rows = len(b.seq[0])
            self.board_sound(key, gain=SQ.MORE_GAIN if b.seq_for is None else SQ.gain_of(b.seq_for, rows))

    def press_seq_sounds(self, name, repeat):
        """The sounds' card: ▲▼ go through them, ◀▶ to the bank before, or the next (nothing's heard as they do); X
        hears one; Y deletes one of yours (pressed twice); A takes it (or records a new one); B or START, back as it
        was."""
        b = self.board
        rows = self.seq_sound_rows()
        sel = self.sim_opts % len(rows)
        if name in ("up", "down"):
            sel = (sel + (1 if name == "down" else -1)) % len(rows)
        elif name in ("left", "right"):                # (each bank's first)
            firsts = [k for k in range(len(rows)) if k == 0 or rows[k][2] != rows[k - 1][2]]
            later = [k for k in firsts if k > sel]
            before = [k for k in firsts if k < sel]
            sel = (later or firsts)[0] if name == "right" else (before or firsts)[-1]
        elif repeat:
            return None
        elif name == "a":
            row, key = b.seq_for, rows[sel][0]
            self.seq_card_shut()
            if key in ("rec", "over"):
                self.seq_record(row, self.seq_sounds()[row] if key == "over" else None)
            elif row is None:
                self.seq_add_row(key)
            else:
                self.seq_set_sound(row, key)
            return None
        elif name in ("b", "start"):
            self.seq_card_shut()
            return None
        elif name == "x":
            self.seq_sound_hear(rows[sel][0])
        elif name == "y" and rows[sel][2] == "Yours":
            after = rows[(sel + 1) % len(rows)][0]     # (then on the one after it)
            if self.board_erase(rows[sel][0], "Y"):
                keys = [key for key, _, _ in self.seq_sound_rows()]
                self.sim_opts = keys.index(after) if after in keys else min(sel, len(keys) - 1)
            self.dirty = True
            return None
        else:
            return None
        self.sim_opts, self.confirm = sel, (None, 0.0)
        self.dirty = True
        return None

    def seq_sounds_hints(self):
        rows = self.seq_sound_rows()
        key, _, where = rows[self.sim_opts % len(rows)]
        if key in ("rec", "over"):
            return [("▲▼", "Choose"), ("◀▶", "Bank"), ("A", "Record"), ("B", "Back")]
        if where == "Yours":
            return [("▲▼", "Choose"), ("A", "Use it"), ("X", "Hear it"), ("Y", "Delete"), ("B", "Back")]
        return [("▲▼", "Choose"), ("◀▶", "Bank"), ("A", "Use it"), ("X", "Hear it"), ("B", "Back")]

    def seq_card_shut(self):
        self.board.card = None
        self.sim_close()
        self.seq_going()

    # -- one recorded for it -------------------------------------------------------------------------------------------
    def seq_record(self, row, over=None):
        """Record a sound, for that row, or for a row of its own (None): as the Soundboard's (A keeps it, B drops it).
        over: in the place of that one of yours."""
        b = self.board
        self.board_rec_start()
        if b.rec is not None:
            b.rec.update(row=row, over=over)

    def seq_recorded(self, sid, row):
        """...it's kept (a file in your Soundboard folder, on a button of My sounds): on its row."""
        b = self.board
        name = self.seq_sound_name(sid)
        if row is not None and row < len(b.seq[0]) - 1:
            self.seq_set_sound(row, sid)
            self.toast(f"{name} is on this row", 3)
        elif self.seq_add_row(sid):
            self.toast(f"{name} has a row of its own", 3)
        else:
            self.toast(f"{name} is kept. X on a row picks it", 4)

    # -- its card ------------------------------------------------------------------------------------------------------
    def seq_rows(self):
        """Its card: (key, label, value or None: A does it)."""
        key, scale = self.seq_key()
        sounds, r, feet, j = self.seq_sounds(), self.seq_here()[0], self.seq_feet(), self.seq_long()
        rows = [(k, SQ.FEET[k], None) for k in ("rec", "add", "pie") if k in feet]
        if j is not None and not j.mine:
            rows.append(("leave", f"Leave {j.tune.name(j.tune.lead)}'s Sequencer", None))
        if 0 <= r < len(sounds) - 1 and len(sounds) > 2:   # (the row ◀▶▲▼ are on)
            rows.append(("drop", f"Take out the {self.seq_sound_name(sounds[r])} row", None))
        if j is not None:
            rows.append(("how", "They play", SEQ_HOWS[j.tune.get("how", "all")]))
        rows += [("tempo", "Tempo", f"{round(self.board_clock().bpm)} BPM"),
                 ("volume", "Volume", str(self.volume)), ("key", "Key", key), ("scale", "Scale", scale),
                 ("lead", "Lead", self.seq_sound_name(sounds[-1]))]
        late = self.board_late()
        if j is not None or late:                      # (what this one's played through is late: a TV)
            rows.append(("late", "Play earlier", f"{late} ms" if late else "Off"))
        if j is None:
            return rows + [("new", "A new tune", None), ("clear", "Clear all", None)]
        steps = steps_said(self.seq_place()[0])
        return rows + [("new", f"New steps {steps}", None), ("clear", f"Clear steps {steps}", None)]

    def press_seq_card(self, name, repeat):
        """Its card: ▲▼ a row, ◀▶ change it; A does a row that does something; START or B, on with it."""
        b, j = self.board, self.seq_long()
        rows = self.seq_rows()
        sel = self.sim_opts % len(rows)
        key = rows[sel][0]
        way = 1 if name == "right" else -1
        if name in ("up", "down"):
            self.sim_opts = (sel + (1 if name == "down" else -1)) % len(rows)
        elif name in ("left", "right") and key == "tempo":
            self.board_tempo(self.board_clock().bpm + way)
        elif name in ("left", "right") and key == "volume":
            self.set_volume(way * VOLUME_STEP)
        elif name in ("left", "right") and key == "late":
            self.board_set_late(self.board_late() + way * SQ.LATE_STEP)
        elif repeat:
            return None
        elif name in ("left", "right") and key == "how" and j is not None:
            self.seq_long_put({"how": "all" if j.tune.get("how") == "own" else "own"})
            self.seq_changed()
        elif name in ("left", "right") and key in ("key", "scale"):
            self.bounce_choose(key, way)
            self.seq_changed()
        elif name in ("left", "right") and key == "lead":
            tones = [f"Tones/{t}" for t in BN.TONES]
            self.seq_set_sound(-1, tones[(tones.index(self.seq_sounds()[-1]) + way) % len(tones)])
        elif name == "a" and key == "rec":
            self.seq_card_shut()
            self.seq_record(None)
        elif name == "a" and key == "add":
            self.seq_sounds_open(None)
        elif name == "a" and key == "pie":
            self.seq_pies_open()
        elif name == "a" and key == "leave":
            self.seq_card_shut()
            self.seq_long_quit()
        elif name == "a" and key == "drop":
            r = self.seq_here()[0]
            self.seq_card_shut()
            self.seq_drop_row(r)
        elif name == "a" and key == "new":
            rng = getattr(self, "seq_rng", None) or random.Random()
            self.seq_swap(SQ.born(rng.getrandbits(32), len(b.seq[0])))
            self.toast("A new tune" if j is None else "New steps", 2)
        elif name == "a" and key == "clear":
            self.seq_swap(([[False] * SQ.STEPS for _ in b.seq[0]], list(b.seq[1])))
            self.toast("Cleared", 2)
        elif name in ("a", "b", "start"):
            self.seq_card_shut()
        else:
            return None
        self.dirty = True
        return None

    def seq_card_hints(self):
        rows = self.seq_rows()
        key, _, value = rows[self.sim_opts % len(rows)]
        if value is None:
            does = {"rec": "Record", "add": "Pick its sound", "drop": "Take it out", "pie": "Pick one",
                    "leave": "Leave"}.get(key, "Do it")
            return [("▲▼", "Choose"), ("A", does), ("START", "Play on")]
        return [("▲▼", "Choose"), ("◀▶", "Change"), ("START", "Play on")]

    # -- its page, and the sound's bars --------------------------------------------------------------------------------
    @staticmethod
    def seq_levels(said):
        """What its player said of the sound, low notes first: each bar 0 to 1 (None: it's said nothing of the kind)."""
        v = said.get("v")
        if not isinstance(v, list):
            return None
        return [max(0.0, min(1.0, x / 99.0)) if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x
                else 0.0 for x in v[:SQ.BARS]]

    def seq_heard(self, proc, said):
        """(Its player's reader's own thread.) The sound's bars, 20 times a second: kept for its page's next frame,
        which is all there is to do while the page is being drawn frame by frame anyway. False: it isn't (no sound
        till now), so media mode's own thread hears of them, and draws it from now (seq_said)."""
        b = getattr(self, "board", None)
        if b is None or b.proc is not proc or not b.seq_up:
            return True                                # (nobody's looking: dropped)
        levels = self.seq_levels(said)
        was = b.bars
        now = time.monotonic()
        if levels is None or was is None or now - was[0] >= SQ.BARS_KEPT:
            return False
        b.bars = (now, levels)
        return True

    def seq_said(self, said):
        """(board_said's.) Its player's bars after silence, with its page still: drawn again from now."""
        b = self.board
        levels = self.seq_levels(said)
        if levels is None or not b.seq_up:
            return
        b.bars = (time.monotonic(), levels)
        if self.board_shown() and self.sim_opts is None:
            self.sim_next = 0.0
            self.dirty = True

    def seq_page(self, s):
        """(board_page's.) What the page draws of it, as it is now (None: it's not up)."""
        b = self.board
        if not b.seq_up:
            s.seq = None
            return
        grid, notes = self.seq_tune()
        key, scale = self.seq_key()
        c = self.board_clock()
        sounds, feet, at = self.seq_sounds(), self.seq_feet(), self.seq_here()
        root = BN.root_of(key)
        j, (part, parts) = self.seq_long(), self.seq_place()
        s.seq = {"grid": tuple(tuple(row) for row in grid),
                 "names": tuple(BN.note_name(SQ.note_of(n, key, scale)) for n in notes),
                 "high": tuple(SQ.note_of(n, key, scale) - root >= 12 for n in notes),   # (the octave above: a dot)
                 "rows": [self.seq_sound_name(sid) for sid in sounds], "key": key, "scale": scale,
                 "parts": (part, parts), "on": (j.tune.get("on") if j is not None else None) or 0.0,
                 "whose": j.tune.name(j.shown) if j is not None and j.shown != j.tune.me else "",
                 "bpm": round(c.bpm), "playing": b.seq_on, "clock": (c.bpm, c.b0, c.t0), "cursor": at,
                 "feet": feet, "colour": ACCENT, "bars": b.bars, "paused": b.card is not None or b.rec is not None}
        if b.rec is not None:                          # (a sound being recorded: A keeps it, B drops it)
            return
        does = [("A", "On/off")]
        if at[0] == SQ.KNOB_ROW:                       # (one of its buttons)
            does = [("A", "Change")]
        elif at[0] == SQ.FOOT_ROW:
            does = [("A", {"add": "Add a row", "rec": "Record", "pie": "Pick one"}[feet[SQ.foot_at(feet, at[1])]])]
        does.append(("B", "Stop" if b.seq_on else "Play"))
        if at[0] >= 0:
            does.append(("X", "Note" if at[0] == len(sounds) - 1 else "Sound"))
        out = "Back" if j is None else "End it" if j.mine else "Leave"
        s.own_hints = does + [("Y", "Mutate"), ("START", "More"), ("HOME", out)]
