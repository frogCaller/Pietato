"""Apps > Sequencer, in media mode: the Sequencer, Bounce and the Soundboard's buttons, its three pages (soundboard.py
draws it, soundbank.py has its sounds and banks, soundplay.py plays them). Its player's a process of its own, as you,
started with the page and gone as you leave it. While the page is up, your Soundboard folder and the banks' file are
looked at every second, so a new sound is on its button without anything being started again (and at once when the web
page says it changed something); the sound goes where Settings > Sound says, as it changes; and whether there's a
microphone is known (one the intercom could use: one you plugged in, a machine's own, a web page's with Mic here on),
so Record a sound is on START's card only when there's one to record with. Your LEDs (Apps > LED backlight, an ESP32
board: screens/glow.py) are lit by its sounds as they are by music: a pulse in the button's colour as each is heard,
and that colour while it plays.

Its buttons: the d-pad's four, A, B, X and Y play what's on them; SELECT goes on to the next bank; START, tapped, has
its card (Record a sound, Record a loop, Delete a sound, the bank, the volume, the loop's tempo and length, snapping
to the beat, the click, the notes' scale, its reverb), where A, B or START goes on; HOME goes back to Apps from
anywhere on it (screens/sims.py's sim_home). Recording a sound: A keeps it, B drops it; kept (its silence trimmed, a
file in your Soundboard folder), the next button pressed is the one it goes on (L and R: in another bank; SELECT: hear
it first; START: leave it where it is, record it again, or delete it). One that has a recording of yours on it: this
one's in its place, by its name (board_over).

Its three pages: L and R go round them (board_cycle): the Sequencer (screens/sequencer.py: it opens on it, the first
time), Bounce (screens/bounce.py) and these buttons, each of those two on this page in place of the buttons, with this
player and this beat: the Sequencer's cells are in the loop its player's told, with the layers recorded here.

The loop: its card's Record a loop starts recording a layer, and START, then A, stops it (that row's first then);
what's pressed meanwhile is played back round and round where it was pressed (to the nearest sixteenth, unless
snapping's off), over the layers before it, a quiet click on each beat while it records. Its card's last row drops the
last layer (the one being recorded, if one is); START held clears the loop and stops every sound. Its player plays the
loop itself, each sound at its very frame (soundplay.py). The beat: a tempo, and which beat's heard when, shared with
your other Pietatos that have their Soundboard open (beatlink.py), so their loops keep time with this one's. Notes: A,
B, X or Y held, and the d-pad plays its sound up and down a scale (▲ a note higher, ▼ lower, ▶ the same again, ◀ back
to its own), the note on its tile; recording, they go in the loop."""
import json
import math
import os
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid

from .. import soundbank as B
from ..asyou import as_you, nice_now
from .. import beatlink
from ..beatlink import Clock
from ..config import home_dir, read_own_text, settings_file, write_setting
from ..glow import colour_of
from ..library import LIBRARY, VOLUME_STEP
from ..listen import mics
from ..screen import aplay_device, sound_place
from ..soundboard import PAGE_NAME
from ..theme import ACCENT, BODY, co_mix, LINE, MUTED, ROW, TEXT
from ..util import home_folder
from .bounce import BOUNCE_HOW
from .seqlong import LONG_PICK
from .sequencer import SEQ_HOW, SEQ_LONG_HOW, SEQ_PICK

PLAYER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soundplay.py")
BOARD_NICE = -8                  # its player's priority: ahead of the menus (a late sound is heard)
BOARD_LOOK = 1.0                 # seconds between looks at whether your folder or the banks' file has changed
BOARD_DEEP = 5.0                 # ...and at each of your sounds (one changed where it is)
BOARD_ROUTE = 2.0                # ...at where the sound goes, and whether there's a microphone
BOARD_AGAIN = (1.0, 5)           # a player that stops is started again after this long, this many times running
BOARD_QUIET = 2.0                # seconds the sound card's let go of for something else that starts playing
BOARD_BEHIND = 256 << 10         # bytes waiting for a player that isn't taking them, before it's stopped (and started again)
BOARD_HEARD = (0.004, 0.032)     # seconds from a button to its sound being heard: a little (its player's next
                                 # chunk), and the sound card's buffer (this, till its player's said how long it is)
BOARD_HUE = 0.5                  # seconds between its colour, said to your LEDs while a sound plays
BOARD_HUE_ON = 0.3               # ...and this long after a button at least (its player says it's playing a moment on)
PAD_SAY = {"up": "Up", "down": "Down", "left": "Left", "right": "Right", "x": "X", "y": "Y", "a": "A", "b": "B"}
PAD_LIGHT = {"up": "Blue", "left": "Teal", "right": "Green", "down": "Purple", "x": "Pink", "y": "Yellow", "a": "Red",
             "b": "White"}       # each button's colour on your LEDs (glow.py's COLOURS: on the page they're all
                                 # in the accent)
PAD_LIGHT_NONE = "Warm white"    # ...and a sound that's on no button of the bank that's up
BPM_RANGE = (40, 240)            # the loop's tempo: the slowest and fastest
BARS = (1, 2, 4)                 # how long a loop can be (bars of BAR beats)
BAR = 4
SNAP = 0.25                      # beats: what's pressed while recording goes to the nearest sixteenth
HOLD = 0.8                       # seconds START is held for its other job (the loop cleared, every sound stopped:
                                 # longer than a slow press of it, now that its card's where a loop's recorded)
NOTE_HOLD = 0.25                 # seconds A, B, X or Y is held before the d-pad plays its sound as notes (pressed
                                 # together sooner, as drums are, each plays its own)
LAYERS_MOST = 32                 # layers in a loop, at most
TAKE_MOST = 400                  # sounds in a layer, at most
SCALES = {"Major": (0, 2, 4, 5, 7, 9, 11), "Minor": (0, 2, 3, 5, 7, 8, 10), "Pentatonic": (0, 2, 4, 7, 9)}
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")   # (a sound's own note: C)
NOTE_PADS = ("a", "b", "x", "y")  # held, the d-pad plays its sound as notes
DPAD = ("up", "down", "left", "right")
BOARD_HOW = ("R: the Sequencer, then Bounce. SELECT: the next bank. START held clears the loop. A, B, X or Y "
             "held, the d-pad plays its sound as notes.")    # (START's card, under its title: three lines at most)
BOARD_PAGES = ("seq", "bounce", "pads")   # its three pages, as R goes round them (L: the other way): the Sequencer
                                          # first (it opens on it), then Bounce, then its buttons (the Soundboard)


class Board:
    """The Soundboard while it's been opened: its player, the banks as they are, and what's going on."""

    def __init__(self):
        self.shown = False             # opened since Pietato started (the first time: on the Sequencer)
        self.proc = None
        self.out = b""                 # what its player's to be told, not taken yet (its pipe full: seldom)
        self.banks, self.off = [], []
        self.at = 0                    # which bank's on the page
        self.ready, self.bad = {}, {}  # a sound -> its seconds; a sound -> why it can't be played
        self.playing = frozenset()     # the sounds heard now
        self.sound_ok, self.sound_why = None, ""   # the sound card: open (True), won't open (False), not known yet
        self.busy_said = -1e9
        self.device, self.volume, self.loaded = None, None, None   # what its player's been told
        self.quick, self.seen = None, None   # your folder and the banks' file as last looked at: by date, and whole
        self.look_at = self.deep_at = self.route_at = 0.0
        self.mic = None                # arecord's -D for the microphone there is, or None,
        self.mic_ways = 1              # ...and its channels
        self.rec = None                # recording: {"secs", "level", "drawn", "ending"}, and for the Sequencer "row":
                                       # the row it's for, or None: a new one
        self.ears = False              # the Bot was listening before it (and will again after)
        self.placing = None            # a sound just recorded, waiting for the button it goes on
        self.card = None               # START's card: "more", "kept" (a recording's), "mine" (yours, to delete one);
                                       # Bounce's ("bounce"), the Sequencer's ("seq"), your others for it ("pies"),
        self.seq_for = None            # its sounds to pick ("sounds"), for that row of it (None: a new one)
        self.rested = False            # the sound card's let go of (the Bot's talking)
        self.rest_till = 0.0
        self.start_at, self.stops = 0.0, 0
        self.gave_up = False
        self.buffer = None             # the sound card's buffer, as its player has it (seconds)
        self.hue = None                # your LEDs lit by its sounds: [their colour, when it was last said, since when]
        self.layers = []               # the loop: each layer one recording kept, [beats long, [(beat, sound, semitones,
                                       # not before this beat of the clock's)]]
        self.take = None               # ...the layer being recorded
        self.clock = None              # the beat (beatlink.py's Clock): a tempo, and when a beat's heard
        self.held = {}                 # buttons held down on its page: name -> when it went down
        self.held_done = set()         # ...those whose holding has done its job (START: the loop cleared)
        self.note_pad = None           # A, B, X or Y whose sound the d-pad's playing as notes, while it's held
        self.note = 0                  # ...the note it's on: steps of the scale from the sound's own
        self.loop_told = None          # what its player was last told of the loop
        self.link = None               # the beat shared with your others (beatlink.py), while its page is open
        self.link_at = 0.0             # ...when it's tried again, if it couldn't start
        self.peers, self.peers_at = [], 0.0   # your others' addresses, and when they're looked at again
        self.bounce = None             # Bounce (bounce.py's World: screens/bounce.py), while it's up
        self.bounce_lit = []           # ...when each of its walls was last hit
        self.bounce_at = 0.0           # ...when its balls were last moved on
        self.bounce_slots = {}         # ...its notes snapped to the tempo lately: (wall, eighth) -> its beat
        self.bounce_plan = {}          # ...its notes told ahead: (a ball, a wall) -> when it'll hit (the last few)
        self.bounce_levels = {}        # ...its sliders for its sound while it's up (bounce.py's LEVELS): 0 to 10
        self.bounce_sel = 0            # ...the slider ▲▼ have picked
        self.bounce_bpm = None         # ...the tempo its echo was told
        self.bounce_look = 0.0         # ...when its balls were last looked ahead at
        self.frames = None             # ...its page as it's drawn frame by frame (screens/bounce.py's Frames)
        self.pitch = {}                # a sound -> its own note, as its player could tell (None: it hasn't one)
        self.seq = None                # the Sequencer's tune (sequencer.py: [its grid, the lead's notes]), once had
        self.seq_up = False            # ...its page is up (screens/sequencer.py)
        self.seq_on = False            # ...it's playing: its cells are in the loop
        self.seq_at = (0, 0)           # ...the cell ◀▶▲▼ have moved to (row, step)
        self.seq_rows = None           # ...its rows' sounds, as last worked out (the setting, your sounds then, them)
        self.bars = None               # ...the sound's bars as its player last said them: (when, each 0 to 1)
        self.long = None               # ...with others of yours in it: how (screens/seqlong.py's Joined),
        self.long_next = None          # ...the same, the first of them asked and not in yet
        self.asks = {}                 # ...the ones asked in: a web page's address -> "Asking…", or why not
        self.sums = {}                 # ...your recordings' sums, as they were last worked out

    def bank(self):
        return self.banks[self.at] if 0 <= self.at < len(self.banks) else None


class SoundboardScreen:
    """Apps > Sequencer: its player, its sounds as they change, its pages, START's card, recording."""

    # -- where it is ------------------------------------------------------------------------------------------------------
    def board_tab(self):
        """This page is the Soundboard's."""
        try:
            return self.tab_type() == "sim" and LIBRARY[self.tab].get("sim") == "sound"
        except (AttributeError, IndexError, KeyError, TypeError):
            return False

    def board_shown(self):
        return bool(self.active and self.view == "list" and self.board_tab())

    def board_pack(self):
        """The sounds that come with Pietato, as the banks name them."""
        pack = getattr(self, "sound_pack", None)
        if pack is None:
            pack = self.sound_pack = frozenset(B.starter_sounds())
        return pack

    def board_folder(self):
        """Your Soundboard folder (made the first time, yours)."""
        return home_folder(B.FOLDER)

    def board_first(self):
        """Apps > Sequencer opened (load_tab): the first time since Pietato started, on its Sequencer's page
        (BOARD_PAGES' first: what you see first); after that, on the page it was left on (sims.py's sim_home)."""
        b = self.board_open()
        if not b.shown:
            b.shown = True
            if b.bounce is None and not b.seq_up:
                self.seq_tune()
                b.seq_up = True
                self.seq_told()                        # (its player, if it's going already: the Sequencer's bars)

    def board_open(self):
        """The Soundboard, as it is: made the first time its page is opened, its banks read."""
        b = getattr(self, "board", None)
        if b is None:
            b = self.board = Board()
        if not b.banks:
            self.board_look(time.monotonic(), force=True)
            want = self.setting("board_bank")
            b.at = next((i for i, bank in enumerate(b.banks) if bank["name"] == want), 0)
        return b

    # -- its player: a process of its own, as you -----------------------------------------------------------------------
    def board_start(self, now):
        b = self.board
        home = home_dir()
        pre, you = as_you(home)

        def ahead():
            try:
                os.nice(BOARD_NICE)
            except OSError:
                pass
        cmd = pre + [sys.executable, "-I", PLAYER, os.path.join(home, ".cache", "pitato", "soundboard")]
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd="/", bufsize=0,
                                    **(you or {"preexec_fn": ahead}))
            os.set_blocking(proc.stdin.fileno(), False)    # (media mode never waits on it: board_send)
        except OSError as ex:
            print(f"soundboard: its player wouldn't start ({ex})", flush=True)
            b.start_at, b.stops = now + BOARD_AGAIN[0], b.stops + 1
            return
        if you:
            nice_now(proc, BOARD_NICE)
        b.proc, b.out = proc, b""
        b.device = b.volume = b.loaded = None
        b.ready, b.bad, b.playing = {}, {}, frozenset()
        b.sound_ok, b.sound_why, b.rested = None, "", False
        b.buffer = b.hue = None
        proc.started = now
        threading.Thread(target=self.board_reader, args=(proc,), daemon=True, name="soundboard").start()
        self.board_route(now)
        if self.board_tell(do="volume", v=self.volume):
            b.volume = self.volume
        self.board_look(now, force=True)               # (its sounds as they are now, and its player told)
        b.loop_told = None
        if b.clock is not None:                        # (opened again: the beat of your others' wins, if they're
            b.clock = b.clock.fresh(now, self.board_setter())   # playing already)
        self.board_loop_tell()                         # (the loop, if there is one: it goes on)
        if self.board_space():
            self.board_tell(do="space", v=self.board_space() / 10)
        if self.board_late():
            self.board_tell(do="late", ms=self.board_late())
        self.bounce_told()                             # (Bounce, if it's up: its effects, its sound's own note)
        self.seq_told()                                # (the Sequencer: its lead's sound, its bars)
        if not self.voice.speaking:
            self.board_tell(do="warm")

    def board_tell(self, **what):
        """A line to its player. False: it isn't there (any more)."""
        b = getattr(self, "board", None)
        if b is None or b.proc is None:
            return False
        b.out += (json.dumps(what) + "\n").encode()
        return self.board_send()

    def board_send(self):
        """What its player's to be told, sent: at once, as a rule; if its pipe's full, as much as it takes now and the
        rest at the next tick (media mode never waits on it). One that takes nothing for long is stopped, and started
        again like one that stopped by itself. False: it isn't there (any more)."""
        b = self.board
        try:
            while b.out:
                n = os.write(b.proc.stdin.fileno(), b.out[:1 << 16])
                b.out = b.out[n:]
        except BlockingIOError:
            if len(b.out) > BOARD_BEHIND:
                print("soundboard: its player isn't listening: stopped", flush=True)
                b.out = b""
                try:
                    b.proc.kill()
                except OSError:
                    pass
                return False
        except (OSError, ValueError):
            b.out = b""
            return False
        return True

    def board_reader(self, proc):
        """(A thread of its own.) What its player says, passed to media mode's own thread a line at a time."""
        try:
            for line in proc.stdout:
                try:
                    said = json.loads(line)
                except ValueError:
                    continue
                if isinstance(said, dict):
                    if said.get("is") == "bars" and self.seq_heard(proc, said):
                        continue                       # (the Sequencer's bars, 20 times a second: kept for its page's
                    self.soon(lambda said=said: self.board_said(proc, said))   # next frame, and that's all)
                    self.wake()
        except (OSError, ValueError):
            pass
        self.soon(lambda: self.board_gone(proc))
        self.wake()

    def board_gone(self, proc):
        """Its player has stopped by itself: started again in a moment (a few times running, then left be)."""
        b = getattr(self, "board", None)
        if b is None or b.proc is not proc:
            return
        try:
            proc.wait(0.5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        now = time.monotonic()
        print(f"soundboard: its player stopped (exit code {proc.returncode})", flush=True)
        b.proc = None
        b.stops = b.stops + 1 if now - getattr(proc, "started", now) < 30 else 1
        b.start_at = now + BOARD_AGAIN[0]
        b.ready, b.playing, b.sound_ok = {}, frozenset(), None
        if b.rec is not None:
            self.board_rec_over()
        if b.stops >= BOARD_AGAIN[1] and not b.gave_up:
            b.gave_up = True
            self.toast("The sounds can't play just now", 4)
        self.dirty = True

    def board_stop(self):
        """Leaving its page: its player quits (a recording under way is dropped), and the bank you were on is kept
        for next time."""
        b = getattr(self, "board", None)
        if b is None:
            return
        self.bounce_keep()
        self.seq_keep()
        b.bars = b.frames = None
        proc, b.proc = b.proc, None
        if b.rec is not None:
            self.board_rec_over()
        b.placing = b.card = None
        b.pitch = {}
        b.held, b.held_done, b.note_pad = {}, set(), None
        if b.link is not None:
            b.link.close()
            b.link = None
        if b.take is not None:                         # (recording a layer: it's kept)
            self.board_commit()
        b.loop_told = None
        b.ready, b.bad, b.playing = {}, {}, frozenset()
        b.sound_ok, b.stops, b.gave_up, b.start_at = None, 0, False, 0.0
        bank = b.bank()
        if bank is not None and len(b.banks) > 1 and self.setting("board_bank") != bank["name"]:
            self.set_setting("board_bank", bank["name"])
        if proc is None:
            return
        b.out = b""
        try:
            os.write(proc.stdin.fileno(), b'{"do": "quit"}\n')
        except (OSError, ValueError):
            pass
        try:
            proc.stdin.close()                         # (its end of the pipe closed: it goes, told or not)
        except (OSError, ValueError):
            pass

        def reap():
            try:
                proc.wait(1.5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    proc.kill()
                    proc.wait(3)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            try:
                proc.stdout.close()
            except (OSError, ValueError):
                pass
        threading.Thread(target=reap, daemon=True, name="soundboard-end").start()

    def board_said(self, proc, said):
        """(Media mode's own thread.) What its player said."""
        b = getattr(self, "board", None)
        if b is None or b.proc is not proc:
            return
        what, sid = said.get("is"), said.get("id")
        if what == "ready" and isinstance(sid, str):
            b.ready[sid] = said.get("secs") or 0
            b.bad.pop(sid, None)
            b.stops = 0
            if b.bounce is not None and sid == self.bounce_sound_id() and sid not in b.pitch:
                self.board_tell(do="pitch", id=sid)    # (Bounce's sound: its own note, to play it in tune)
        elif what == "pitch" and isinstance(sid, str):
            m = said.get("midi")
            good = isinstance(m, (int, float)) and not isinstance(m, bool) and math.isfinite(m) and 20 <= m <= 110
            b.pitch[sid] = float(m) if good else None
            return
        elif what == "bad" and isinstance(sid, str):
            b.bad[sid] = str(said.get("why") or "")[:80]
            b.ready.pop(sid, None)
        elif what == "playing":
            b.playing = frozenset(s for s in said.get("ids") or () if isinstance(s, str))
        elif what == "sound":
            ok = said.get("ok") is True
            if ok != b.sound_ok:
                print("soundboard: " + (f"playing through a {said.get('buffer')} ms buffer" if ok else
                                        f"the sound won't open ({said.get('why')})"), flush=True)
            b.sound_ok, b.sound_why = ok, "" if ok else str(said.get("why") or "")
            ms = said.get("buffer")
            good = ok and isinstance(ms, (int, float)) and not isinstance(ms, bool) and 0 < ms < 1000
            b.buffer = ms / 1000.0 if good else None
        elif what == "level" and b.rec is not None:
            now = time.monotonic()
            b.rec["secs"], b.rec["level"] = said.get("secs") or 0, said.get("peak") or 0
            if now - b.rec["drawn"] < 0.1:
                return                                 # (its meter: ten times a second is plenty)
            b.rec["drawn"] = now
        elif what == "recorded":
            self.board_recorded(said)
        elif what == "bars":
            self.seq_said(said)                        # (the Sequencer's: drawn at its own pace)
            return
        else:
            return
        self.dirty = True

    # -- its sounds and banks, as they are now ----------------------------------------------------------------------------
    def board_look(self, now, force=False):
        """Your Soundboard folder and the banks' file, looked at: when either has changed (a file added, taken
        away or renamed; the web page's Soundboard), the banks are worked out again and its player's told. A new sound
        of yours goes on My sounds' first free button, and the file's written to say so."""
        b = self.board
        b.look_at = now + BOARD_LOOK
        path = settings_file(B.FILE)
        try:
            folder = self.board_folder()
            when = os.stat(folder).st_mtime_ns
        except OSError:
            return
        try:
            st = os.stat(path)
            filed = (st.st_mtime_ns, st.st_size)
        except OSError:
            filed = None
        quick = (when, filed)
        if not force and quick == b.quick and now < b.deep_at:
            return
        b.quick, b.deep_at = quick, now + BOARD_DEEP
        try:
            files = B.scan(folder)
        except OSError:
            return                                     # (it can't be read just now: as it was)
        text = None
        if filed is not None:
            try:
                text = read_own_text(path)
            except (OSError, ValueError):
                if b.banks:
                    return
        seen = (tuple(files), text)
        if seen == b.seen and not force:
            return
        had = {name for name, _, _ in b.seen[0]} if b.seen is not None and b.loaded is not None else None
        b.seen = seen
        was = b.bank()["name"] if b.bank() is not None else None
        banks, off, placed = B.arrange(text, [name for name, _, _ in files], B.starter_sounds())
        b.banks, b.off = banks, off
        if placed:
            self.board_keep()
        b.at = next((i for i, bank in enumerate(banks) if bank["name"] == was), min(b.at, len(banks) - 1))
        fresh = next((B.where(banks, sid) for sid in placed if B.is_starter(sid)), None)
        if fresh is not None and self.sim_opts is None:    # (a bank that came with an update: said, the once)
            self.toast(f"New sounds: the {banks[fresh[0]]['name']} bank. SELECT goes through the banks", 5)
        new = [name for name, _, _ in files if name not in had] if had is not None else []
        if new and b.rec is None and b.placing is None and self.sim_opts is None:
            at = B.where(banks, new[-1])               # (a file just put in the folder: where it is, shown and said)
            if at is not None:
                b.at = at[0]
                self.toast(f"{B.title(new[-1])} is on {PAD_SAY[at[1]]} in {banks[at[0]]['name']}", 3)
        if b.card == "mine" and not files:             # (none of yours left to delete)
            self.board_card_shut()
        self.seq_long_files()                          # (a recording of yours that others in the Sequencer play)
        self.board_load()
        self.board_loop_tell()                         # (the Sequencer's rows: one whose sound's gone has the one it
        self.dirty = True                              #  starts with again)

    def board_keep(self):
        """The banks as they are, written to their file (yours)."""
        b = self.board
        try:
            text = B.dumps(b.banks, b.off)
            path = write_setting(B.FILE, text)
            st = os.stat(path)
        except OSError as ex:
            print(f"soundboard: couldn't keep its banks ({ex})", flush=True)
            return False
        if b.quick is not None:                        # (its own writing: not a change to look into)
            b.quick = (b.quick[0], (st.st_mtime_ns, st.st_size))
        if b.seen is not None:
            b.seen = (b.seen[0], text)
        return True

    def board_mine(self):
        """Every sound of yours, on a button or not: [its file's name], the newest first."""
        b = self.board
        return [name for name, _, _ in sorted(b.seen[0], key=lambda f: -f[1])] if b.seen is not None else []

    def board_load(self):
        """Its player told which sounds there are: this bank's first, then the banks either side, and so on out."""
        b = self.board
        n = len(b.banks)
        if not n:
            return
        order = [b.at % n]
        for k in range(1, n):
            for i in ((b.at + k) % n, (b.at - k) % n):
                if i not in order:
                    order.append(i)
        folder = os.path.join(home_dir(), B.FOLDER)
        sounds = []
        for i in order:
            for pad in B.PADS:
                sid = b.banks[i]["pads"].get(pad)
                path = B.path_of(sid, folder) if sid else None
                if path:
                    sounds.append([sid, path])
        extra = [self.bounce_sound_id()] if b.bounce is not None else []
        if b.card in ("sounds", "mine"):               # (a list with every one of yours up: X there hears any of them)
            extra += self.board_mine()
        for sid in extra + self.seq_extra():           # (Bounce's sound, and the Sequencer's drums: one that's on no
            if not sid.startswith("Tones/") and sid not in {s for s, _ in sounds}:   # button is wanted first)
                path = B.path_of(sid, folder) or self.seq_theirs(sid)
                if path:
                    sounds.insert(0, [sid, path])
        names = {sid for sid, _ in sounds}
        b.ready = {s: v for s, v in b.ready.items() if s in names}
        b.bad = {s: v for s, v in b.bad.items() if s in names}
        sig = (tuple(map(tuple, sounds)), b.seen[0] if b.seen else None)
        if b.proc is not None and sig != b.loaded and self.board_tell(do="load", sounds=sounds):
            b.loaded = sig

    def board_route(self, now):
        """Where the sound goes (Settings > Sound, Bluetooth headphones as they come and go), its volume, and whether
        there's a microphone to record with: its player told what's changed."""
        b = self.board
        b.route_at = now + BOARD_ROUTE
        device = aplay_device(None, sound_place(self.setting("sound"))[0])
        if device != b.device and self.board_tell(do="device", device=device):
            b.device = device
            self.board_tell(do="late", ms=self.board_late())   # (each way out: as late as it was set for)
        got = self.walkie_mic()                        # (as the intercom has it: the machine's own too, where it's
        mic, b.mic_ways = (got["device"], got["channels"]) if got is not None else (None, 1)   # known to have one)
        if mic != b.mic:
            b.mic = mic
            self.dirty = True

    def board_mic(self):
        """arecord's -D for the microphone a sound's recorded with: the one picked for the Bot (Settings > Bot) if
        it's plugged in, else one you plugged in, else a webcam's. None: there's none (and no Record a sound)."""
        try:
            found = mics()
            picked = self.bot_mic_set()
            own = self.auto_mics(found)
        except Exception as ex:
            print(f"soundboard: couldn't look for a microphone ({ex!r})", flush=True)
            return None
        hit = (next((c for c in found if picked and c["id"] == picked), None) or (own[0] if own else None)
               or next((c for c in found if c["camera"] and c["usb"]), None))
        return hit["device"] if hit else None

    def board_tick(self, now):
        """Each tick: its player started with its page and stopped as it's left; its sounds, the sound's way out and
        the microphone looked at now and then; the sound card let go of while the Bot talks."""
        b = getattr(self, "board", None)
        shown = self.board_shown()
        if not shown:
            if b is not None and (b.proc is not None or b.rec is not None or b.placing is not None):
                self.board_stop()
            if b is not None and (b.long is not None or b.long_next is not None):
                self.seq_long_away(now)                # (others in the Sequencer: it's out of it, or over)
            return
        b = self.board_open()
        if b.proc is None:
            if now < b.start_at or b.stops >= BOARD_AGAIN[1]:
                return
            self.board_start(now)
            if b.proc is None:
                return
        if b.out:
            self.board_send()
        down = b.held.get("start")                     # (START held: its other job)
        if down is not None and now - down >= HOLD and "start" not in b.held_done:
            b.held_done.add("start")
            if self.sim_opts is not None and b.card is not None:
                self.board_card_shut()                 # (the card it opened as it went down: gone again)
            self.board_clear()
        self.bounce_tick(now)                          # (Bounce, if it's up: its balls moved on, their notes played)
        if b.note_pad is None and b.placing is None and self.board_note_pad(now) is not None:
            b.note_pad = self.board_note_pad(now)      # (A, B, X or Y held a moment: its note on its tile, the d-pad's
            self.dirty = True                          #  notes its)
        self.board_link(now)
        self.seq_long_tick(now)                        # (others in the Sequencer: what's changed on any of them)
        if now >= b.look_at:
            self.board_look(now)
        if now >= b.route_at:
            self.board_route(now)
        if b.volume != self.volume and self.board_tell(do="volume", v=self.volume):
            b.volume = self.volume
        quiet = bool(self.voice.speaking) or now < b.rest_till
        if quiet != b.rested:                          # (the Bot's talking: it has the sound card, as a player would)
            b.rested = quiet
            self.board_tell(do="rest" if quiet else "warm")
        if b.hue is not None:                          # (your LEDs: its sound's colour, while it plays)
            if not b.playing and now - b.hue[2] >= BOARD_HUE_ON:
                b.hue = None
            elif now - b.hue[1] >= BOARD_HUE:
                b.hue[1] = now
                self.glow_hue(b.hue[0])

    def board_quiet(self, secs=BOARD_QUIET):
        """Something else starts playing (the Bot's voice, a song): the sound card's let go of for it, at once."""
        b = getattr(self, "board", None)
        if b is None or b.proc is None:
            return
        b.rest_till = time.monotonic() + secs
        if not b.rested:
            b.rested = True
            self.board_tell(do="rest")

    def board_web(self, cmd):
        """The web page's Soundboard changed something: looked at now, not at the next look ("renamed": a sound of
        yours, and its new name; or None: it's deleted). Or the loop's tempo, its length, snapping or the click
        ("loop": {"bpm", "bars", "snap", "click"}, any of them), and how the loop is."""
        if isinstance(cmd.get("loop"), dict) or isinstance(cmd.get("bounce"), dict):   # (its Bounce: screens/bounce.py)
            if isinstance(cmd.get("loop"), dict):
                why = self.board_web_set(cmd["loop"])
            else:
                why = self.bounce_web(cmd["bounce"])
            if why:
                return {"error": why}
            return {"ok": True, "loop": self.board_web_loop(), "bounce": self.bounce_web_state()}
        both = cmd.get("renamed")
        if isinstance(both, list) and len(both) == 2 and isinstance(both[0], str) and (
                both[1] is None or B.sound_name(str(both[1])) is not None):
            self.board_renamed(*both)
        b = getattr(self, "board", None)
        if b is not None:
            b.look_at = b.deep_at = 0.0
            b.quick = None
            if self.board_shown():
                self.wake()
        return {"ok": True, "open": bool(b is not None and b.proc is not None)}

    def board_web_set(self, loop):
        """(board_web's.) The loop's settings from the web page, all of them or none: why not, or None."""
        bpm, bars = loop.get("bpm"), loop.get("bars")
        if bpm is not None and (type(bpm) is not int or not BPM_RANGE[0] <= bpm <= BPM_RANGE[1]):
            return f"A tempo's {BPM_RANGE[0]} to {BPM_RANGE[1]} BPM"
        if bars is not None and (type(bars) is not int or bars not in BARS):
            return "A loop's " + ", ".join(str(n) for n in BARS[:-1]) + f" or {BARS[-1]} bars"
        if any(loop.get(k) not in (None, "On", "Off") for k in ("snap", "click")):
            return "Bad request"
        b = getattr(self, "board", None)
        if bpm is not None:
            if b is None:
                self.set_setting("board_bpm", str(bpm))
            elif round(self.board_clock().bpm) != bpm:
                self.board_tempo(bpm)                  # (here and on your others, from the beat it's at)
        for key, value in (("bars", None if bars is None else str(bars)), ("snap", loop.get("snap")),
                           ("click", loop.get("click"))):
            if value is not None:
                self.set_setting("board_" + key, value)
        if b is not None:
            self.board_loop_tell()
            self.dirty = True
        return None

    def board_web_loop(self):
        """How the loop is, for the web page (asked from its own thread: only looked at, never changed): its tempo,
        length, snapping and click, its layers, a layer being recorded, whether it's playing (the Soundboard open), your
        others in time with it (their names); and the tempos and lengths there can be."""
        b = getattr(self, "board", None)
        clock = b.clock if b is not None else None
        out = {"bpm": round(clock.bpm if clock is not None else self.board_bpm()), "bars": self.board_bars(),
               "snap": "Off" if self.setting("board_snap") == "Off" else "On",
               "click": "Off" if self.setting("board_click") == "Off" else "On",
               "layers": len(b.layers) if b is not None else 0, "rec": b is not None and b.take is not None,
               "open": b is not None and b.proc is not None and self.board_shown(), "with": [],
               "bpms": list(BPM_RANGE), "lengths": list(BARS)}
        link = b.link if b is not None else None
        if link is not None and out["open"]:
            near = set(link.with_whom(time.monotonic()))
            out["with"] = [name for u, name in self.saves_peers() if urllib.parse.urlsplit(u).hostname in near]
        return out

    # -- its page -------------------------------------------------------------------------------------------------------
    def board_page(self, s):
        """(sim_game's.) Its page as things are now: the bank, what's on each button and whether it's ready, the ones
        playing, and its buttons along the bottom."""
        b = self.board_open()
        bank = b.bank()
        pads = bank["pads"] if bank is not None else {}
        s.bank = (b.at, len(b.banks), bank["name"] if bank is not None else "")
        s.pads = {pad: (B.title(sid), "bad" if sid in b.bad else "ready" if sid in b.ready else "loading")
                  for pad, sid in pads.items() if sid}
        s.lit = frozenset(pad for pad, sid in pads.items() if sid and sid in b.playing)
        s.trouble = "" if b.sound_ok is not False else "No sound: " + self.board_trouble()
        s.rec = (b.rec["secs"], b.rec["level"]) if b.rec is not None else None
        s.placing, s.over = None, frozenset()
        if b.placing is not None:                      # (and the ones it would take the place of)
            s.placing = (B.title(b.placing), next((pad for pad, sid in pads.items() if sid == b.placing), None))
            s.over = frozenset(pad for pad, sid in pads.items() if sid != b.placing and B.replaceable(sid))
        many = len(b.banks) > 1
        if b.rec is not None:
            s.own_hints = [("A", "Keep it"), ("B", "Cancel")]
        elif b.placing is not None:                    # (a sound waiting for its button: L and R, another bank)
            s.own_hints = ([("L R", "Bank")] if many else []) + [("SELECT", "Hear it"), ("START", "More")]
        else:
            s.own_hints = ([("L", "Bounce"), ("R", "Sequencer")] + ([("SELECT", "Bank")] if many else [])
                           + [("START", "More"), ("HOME", "Back")])
        now = time.monotonic()
        if b.take is not None or b.layers or b.seq_on:   # (the loop: recording or playing, where it is, how fast;
            c = self.board_clock()                       # the Sequencer playing under these buttons, as one: a bar)
            bars = self.board_bars() if b.take is not None or b.layers else 1
            at = self.board_beat(now) % (BAR * bars)
            s.loop = {"rec": b.take is not None, "layers": len(b.layers), "bar": int(at // BAR) + 1,
                      "beat": int(at % BAR) + 1, "bpm": round(c.bpm), "bars": bars}
            if b.seq_on:
                s.loop["seq"] = True
            s.clock = (c.bpm, c.b0, c.t0)
        else:
            s.loop = s.clock = None
        s.held_note = (b.note_pad, self.board_note_name(b.note)) if b.note_pad is not None else None
        s.fps = self.sim_fps()
        self.bounce_page(s)                            # (Bounce, if it's up: its shape and balls, its buttons)
        self.seq_page(s)                               # (...or the Sequencer: its grid, its buttons)

    def board_trouble(self):
        why = (self.board.sound_why or "").lower()
        return "something else has it" if "busy" in why else "it won't open"

    def board_step(self, way):
        """SELECT: the next bank, round and round (its card's Bank, and L and R with a sound waiting for its button:
        the one before, too)."""
        b = self.board
        if len(b.banks) < 2:
            return
        b.at = (b.at + way) % len(b.banks)
        self.board_load()
        self.dirty = True

    def board_mode(self):
        """Which of its three pages is up: "pads" (its buttons), "seq" (the Sequencer) or "bounce"."""
        b = self.board
        return "bounce" if b.bounce is not None else "seq" if b.seq_up else "pads"

    def board_cycle(self, way):
        """L or R, on any of its three pages: the one after (R) or before (L), round and round: the Sequencer, Bounce,
        its buttons (from its buttons, then: R the Sequencer, L Bounce). A layer being recorded is kept first
        (it's from its buttons that one's stopped). The Sequencer's tune plays on under the others, as it does left
        with HOME."""
        b = self.board
        now = time.monotonic()
        to = BOARD_PAGES[(BOARD_PAGES.index(self.board_mode()) + way) % len(BOARD_PAGES)]
        if b.take is not None:
            self.board_commit()
            self.board_loop_tell()
        b.note_pad = None
        if to == "seq":
            self.seq_start(now)                        # (Bounce, if it's up: left)
        elif to == "bounce":
            self.bounce_start(now)                     # (the Sequencer's page, if it's up: left)
        else:
            if b.bounce is not None:
                self.bounce_leave()
            if b.seq_up:
                self.seq_leave()
        self.dirty = True

    def board_play(self, pad):
        b = self.board
        bank = b.bank()
        sid = bank["pads"].get(pad) if bank is not None else None
        if not sid:
            return
        if sid in b.bad:
            why = b.bad[sid] or "it can't be read"
            self.toast(f"{B.title(sid)} can't be played ({why})", 3)
            return
        if sid not in b.ready:
            return                                     # (not read yet, its name still dim: not played late)
        now = time.monotonic()
        if self.board_sound(sid, pad):
            self.board_take_hit(sid, 0, now)
        if b.sound_ok is False and now - b.busy_said > 5:
            b.busy_said = now
            self.toast("No sound: " + self.board_trouble(), 3)

    def board_sound(self, sid, pad=None, semis=0, gain=1.0):
        """A sound played (its player's told), and your LEDs lit by it (screens/glow.py's glow_flash): a pulse as it's
        heard (a moment on: what's mixed waits its turn, then the sound card's buffer), in its button's colour, kept
        while it plays (board_tick). semis: as a note, that many semitones from its own. gain: how loud, of the sound
        as it is (the Sequencer's cells, heard as they are in its tune)."""
        b = self.board
        what = {"do": "play", "id": sid}
        if semis:
            what["semis"] = semis
        if gain != 1.0:
            what["gain"] = gain
        if not self.board_tell(**what):
            return False
        if pad is None:
            bank = b.bank()
            pad = next((p for p, s in (bank["pads"] if bank is not None else {}).items() if s == sid), None)
        rgb = colour_of(PAD_LIGHT.get(pad, PAD_LIGHT_NONE))
        now = time.monotonic()
        late = BOARD_HEARD[0] + (b.buffer if b.buffer is not None else BOARD_HEARD[1])
        if self.glow_flash(rgb, now + late):
            b.hue = [rgb, now, now]
        return True

    def press_board(self, s, name, repeat):
        """Its buttons (not START's card: press_board_card). Every one is its own: none goes back, or on to the next
        app."""
        b = self.board_open()
        if b.bounce is not None and b.rec is None and b.placing is None:
            return self.press_bounce(name, repeat)     # (Bounce: its buttons, screens/bounce.py)
        if b.seq_up and b.rec is None and b.placing is None:
            return self.press_seq(name, repeat)        # (the Sequencer: its buttons, screens/sequencer.py)
        if repeat:
            return None                                # (held down: once is once)
        if b.rec is not None:                          # recording: A keeps it, B drops it
            if name in ("a", "b") and not b.rec["ending"]:
                self.board_rec_stop(name == "a")
            return None
        now = time.monotonic()
        b.held[name] = now
        b.held_done.discard(name)
        if name in B.PADS:
            if b.placing is not None:
                self.board_place(name)
            elif name in DPAD and self.board_note_pad(now) is not None:
                self.board_note(self.board_note_pad(now), name, now)   # (A, B, X or Y held: its sound as a note)
            else:
                self.board_play(name)
                if name in NOTE_PADS:                  # (its notes start from its own; held a moment, its note's
                    if b.note_pad is not None:         #  shown at a look of board_tick's, a quarter second at most:
                        self.dirty = True              #  no frame of its own for it, drums played quickly)
                    b.note_pad, b.note = None, 0
        elif name in ("l", "r", "l2", "r2"):
            way = -1 if name in ("l", "l2") else 1
            if b.placing is not None:
                self.board_step(way)                   # (a sound waiting for its button: in another bank)
            else:
                b.held.pop(name, None)
                self.board_cycle(way)                  # (the Sequencer, or Bounce)
        elif name == "select":
            if b.placing is not None:
                b.held.pop(name, None)
                self.board_sound(b.placing)
            else:
                self.board_step(1)
        elif name == "start":                          # (its card; held, the card goes and the loop's cleared)
            b.card = "kept" if b.placing is not None else "more"
            self.sim_opts = 0
            self.sim_next = min(self.sim_next, now + HOLD)
            self.dirty = True
        return None

    def release_board(self, name):
        """A button let go of on its page (or with START's card up): no longer held; A, B, X or Y, no more notes."""
        b = getattr(self, "board", None)
        if b is None:
            return
        b.held.pop(name, None)
        b.held_done.discard(name)
        if name == b.note_pad:
            b.note_pad = None
            self.dirty = True

    # -- the loop -----------------------------------------------------------------------------------------------------
    def board_bars(self):
        try:
            n = int(self.setting("board_bars"))
        except (TypeError, ValueError):
            return BARS[1]
        return n if n in BARS else BARS[1]

    def board_scale(self):
        return SCALES.get(self.setting("board_scale")) or SCALES["Major"]

    def board_clock(self):
        """The beat: shared with your other Pietatos that have the Soundboard open, as it's heard here."""
        b = self.board
        if b.clock is None:
            b.clock = Clock.new(self.board_bpm(), time.monotonic(), self.board_setter())
        return b.clock

    def board_bpm(self):
        """The tempo as it's set (START's card, the web page)."""
        try:
            bpm = float(self.setting("board_bpm"))
        except (TypeError, ValueError):
            bpm = 100.0
        return min(BPM_RANGE[1], max(BPM_RANGE[0], bpm)) if bpm == bpm else 100.0

    def board_me(self):
        """This Pietato's word for itself (the same as its saves')."""
        try:
            return self.saves_id()
        except Exception:
            return ""

    def board_setter(self):
        """...and for the beats it sets: another each time Pietato's started. (A beat it set before that, still going on
        your others, is theirs now: they'd take its new one for it, by the same word.)"""
        run = getattr(self, "beat_run", None)
        if run is None:
            run = self.beat_run = uuid.uuid4().hex[:6]
        return f"{self.board_me()}-{run}"

    def board_link(self, now):
        """The beat shared with your other Pietatos that have the Soundboard open (Settings > Share with other
        Pietatos): theirs taken if it wins, this one's said to them."""
        b = self.board
        if self.setting("share") == "Off":
            b.peers = []
            if b.link is not None:
                b.link.close()
                b.link = None
            return
        if b.link is None:
            if now < b.link_at:
                return
            try:
                b.link = beatlink.Link(self.board_setter(), beatlink.BEAT_HOST, beatlink.BEAT_PORT,
                                       on_mail=self.wake)
            except OSError as ex:                      # (something else has its port: on its own, for now)
                print(f"soundboard: no shared beat ({ex})", flush=True)
                b.link_at = now + 30.0
                return
        if now >= b.peers_at:
            b.peers_at = now + 1.0
            try:
                b.peers = [h for h in (urllib.parse.urlsplit(u).hostname for u, _ in self.saves_peers()) if h]
            except Exception as ex:
                print(f"soundboard: couldn't list your others ({ex!r})", flush=True)
                b.peers = []
        was = self.board_clock()
        got = b.link.tick(was, b.peers + sorted(b.long.tell_at()) if b.long is not None else b.peers)
        if got is not was:
            b.clock = got
            self.board_loop_tell()
            self.dirty = True

    def board_beat(self, now):
        """The beat heard at that moment (counting from when the clock began: 3.5, half way through the fourth)."""
        return self.board_clock().beat(now)

    def board_loop_button(self):
        """Its card's first row (Record a loop, Add to the loop, Stop recording): a layer starts recording, or the one
        recording stops (kept, if anything was played in it)."""
        b = self.board
        if b.take is None:
            if len(b.layers) >= LAYERS_MOST:
                self.toast("That's as many layers as a loop can have", 3)
                return
            b.take = [BAR * self.board_bars(), []]
        else:
            self.board_commit()
        self.board_loop_tell()
        self.dirty = True

    def board_commit(self):
        """The layer being recorded, kept (if anything was played in it)."""
        b = self.board
        take, b.take = b.take, None
        if take is not None and take[1]:
            b.layers.append(take)
            return True
        return False

    def board_undo(self):
        """Its card's last row: the last layer dropped; one's being recorded: that one, with what was played in it."""
        b = self.board
        if b.take is not None:
            b.take = None
            self.toast("That layer's gone", 2)
        elif b.layers:
            b.layers.pop()
            self.toast("The last layer's gone" if b.layers else "The loop's gone", 2)
        else:
            self.toast("Nothing to take back", 2)
        self.board_loop_tell()
        self.dirty = True

    def board_clear(self):
        """START held: the loop cleared, and every sound stopped (the Sequencer too: its tune's kept)."""
        b = self.board
        had = bool(b.layers or b.take)
        if b.seq_on:
            self.seq_play(False)
        b.layers, b.take = [], None
        self.board_loop_tell()
        self.board_tell(do="stop")
        self.toast("Loop cleared" if had else "Stopped", 2)
        self.dirty = True

    def board_take_hit(self, sid, semis, now):
        """A sound played while a layer's recording: in it, where it was played (to the nearest sixteenth, snapping),
        and heard from the next time round (this time it was heard as it was played)."""
        b = self.board
        if b.take is None:
            return
        beats, hits = b.take
        beat = self.board_beat(now)
        p = beat % beats
        q = round(p / SNAP) * SNAP if self.setting("board_snap") != "Off" else p
        at = beat - p + q
        if q >= beats:
            q -= beats
        if len(hits) >= TAKE_MOST or any(abs(h[0] - q) < 1e-6 and h[1] == sid and h[2] == semis for h in hits):
            return
        hits.append((q, sid, semis, at + 0.001))
        self.board_loop_tell()

    def board_loop_tell(self):
        """Its player told the loop as it is now (its layers, the one recording, the beat, the click while recording),
        or that there's none. Only when that's changed."""
        b = getattr(self, "board", None)
        if b is None or b.proc is None:
            return
        layers = b.layers + ([b.take] if b.take is not None else [])
        hits = [[round(p, 5), sid, semis, round(after, 4), beats]
                for beats, hs in layers for p, sid, semis, after in hs] + self.seq_hits()
        click = b.take is not None and self.setting("board_click") != "Off"
        what = {}
        if hits or click:
            c = self.board_clock()
            what = {"hits": hits, "beats": BAR * self.board_bars(), "bpm": c.bpm, "b0": c.b0, "t0": c.t0,
                    "click": click}
        key = json.dumps(what, sort_keys=True)
        if key != b.loop_told and self.board_tell(do="loop", **what):
            b.loop_told = key

    def board_tempo(self, bpm):
        """A new tempo (START's card, the web page): from the beat it's at, here and on your others."""
        b = self.board_open()
        bpm = min(BPM_RANGE[1], max(BPM_RANGE[0], int(round(bpm))))
        self.set_setting("board_bpm", str(bpm))
        b.clock = self.board_clock().retimed(bpm, time.monotonic(), self.board_setter())
        if b.link is not None:
            b.link.say_now()                           # (your others: at once)
        self.board_loop_tell()
        self.dirty = True

    # -- notes --------------------------------------------------------------------------------------------------------
    def board_semis(self, step):
        """Semitones from a sound's own note, so many steps up (or down) its scale."""
        scale = self.board_scale()
        octave, i = divmod(step, len(scale))
        return 12 * octave + scale[i]

    def board_note_name(self, step):
        semis = self.board_semis(step)
        name = NOTE_NAMES[semis % 12]
        return ("Low " if semis < 0 else "High " if semis >= 12 else "") + name

    def board_note_pad(self, now):
        """Which button's sound the d-pad plays as notes: of A, B, X and Y, the one held that went down last, if it's
        been held a moment (NOTE_HOLD) and has a sound. None: the d-pad plays its own."""
        b = self.board
        held = [(at, p) for p, at in b.held.items() if p in NOTE_PADS]
        if not held:
            return None
        at, pad = max(held)
        bank = b.bank()
        sid = bank["pads"].get(pad) if bank is not None else None
        return pad if now - at >= NOTE_HOLD and sid and sid in b.ready else None

    def board_note(self, pad, way, now):
        """The d-pad, with A, B, X or Y held (pad): that button's sound, a note higher (▲) or lower (▼) up its scale,
        the same again (▶), or at its own (◀). An octave either way at most."""
        b = self.board
        bank = b.bank()
        sid = bank["pads"].get(pad) if bank is not None else None
        if not sid or sid not in b.ready:
            return
        b.note_pad = pad
        most = len(self.board_scale())
        if way == "up":
            b.note = min(most, b.note + 1)
        elif way == "down":
            b.note = max(-most, b.note - 1)
        elif way == "left":
            b.note = 0
        semis = self.board_semis(b.note)
        if self.board_sound(sid, pad, semis):
            self.board_take_hit(sid, semis, now)
        self.dirty = True

    # -- START's card ------------------------------------------------------------------------------------------------------
    def board_rows(self):
        """Its card's rows: (key, label, its value or None: A does it)."""
        b = self.board
        if b.card == "bounce":
            return self.bounce_rows()
        if b.card == "seq":
            return self.seq_rows()
        if b.card == "sounds":
            return self.seq_sound_rows()
        if b.card == "pies":
            return self.seq_pie_rows() or [("", "None of them is on now", "")]
        if b.card == "mine":
            at = {sid: bank["name"] for bank in b.banks for sid in bank["pads"].values() if sid}
            return [(sid, B.title(sid), at.get(sid, "On no button")) for sid in self.board_mine()]
        if b.card == "kept":
            at = B.where(b.banks, b.placing) if b.placing else None
            stay = f"Leave it on {PAD_SAY[at[1]]} in {b.banks[at[0]]['name']}" if at else "Leave it off the buttons"
            return [("stay", stay, None), ("again", "Record it again", None), ("delete", "Delete it", None)]
        bank = b.bank()
        bars = self.board_bars()
        loop = "Stop recording" if b.take is not None else "Add to the loop" if b.layers else "Record a loop"
        rows = [("loop", loop, None), ("bank", "Bank", bank["name"] if bank is not None else "")]
        if b.mic is not None and b.proc is not None:   # (first; but a layer being recorded: START, then A, stops it)
            rows.insert(0 if b.take is None else 1, ("rec", "Record a sound", None))
        if b.seen is not None and b.seen[0]:           # (...and once there's one of yours)
            rows.insert(len(rows) - 1, ("erase", "Delete a sound", None))
        rows += [("volume", "Volume", str(self.volume)),
                 ("tempo", "Tempo", f"{round(self.board_clock().bpm)} BPM"),
                 ("bars", "Loop", f"{bars} bar" + ("s" if bars > 1 else "")),
                 ("snap", "Snap to the beat", "Off" if self.setting("board_snap") == "Off" else "On"),
                 ("click", "Click while recording", "Off" if self.setting("board_click") == "Off" else "On"),
                 ("scale", "Notes", self.setting("board_scale") if self.setting("board_scale") in SCALES else "Major"),
                 ("space", "Reverb", str(self.board_space()) if self.board_space() else "Off")]
        if b.take is not None or b.layers:             # (last: START, ▲, then A)
            rows.append(("drop", "Drop this layer" if b.take is not None else "Drop the last layer", None))
        return rows

    def board_card_shut(self):
        self.board.card = None
        self.sim_close()

    def press_board_card(self, s, name, repeat):
        """START's card: ▲▼ pick a row, ◀▶ change it, A does one that does something (Record a sound, Record a loop,
        Delete a sound, Drop the last layer); A, B or START goes on with the Soundboard (HOME goes back to Apps). A
        recording's card: A does the row, B or START shuts it."""
        b = self.board_open()
        b.held.pop("start", None)                      # (anything pressed on the card: START wasn't being held)
        if b.card == "bounce":
            return self.press_bounce_card(name, repeat)
        if b.card == "seq":
            return self.press_seq_card(name, repeat)
        if b.card == "sounds":
            return self.press_seq_sounds(name, repeat)
        if b.card == "pies":
            return self.press_seq_pies(name, repeat)
        if b.card == "mine":
            return self.press_board_mine(name, repeat)
        rows = self.board_rows()
        sel = self.sim_opts % len(rows)
        key = rows[sel][0]
        if name in ("up", "down"):
            self.sim_opts = (sel + (1 if name == "down" else -1)) % len(rows)
        elif name in ("left", "right") and key == "volume":
            self.set_volume(VOLUME_STEP if name == "right" else -VOLUME_STEP)
        elif name in ("left", "right") and key == "tempo":
            self.board_tempo(self.board_clock().bpm + (1 if name == "right" else -1))
        elif name in ("left", "right") and key == "space" and b.card != "kept":
            self.board_set_space(self.board_space() + (1 if name == "right" else -1))
        elif repeat:
            return None
        elif name in ("left", "right") and key in ("bars", "snap", "click", "scale") and b.card != "kept":
            self.board_choose(key, 1 if name == "right" else -1)
        elif b.card == "kept":
            if name == "a":
                self.board_kept_do(key)
            elif name in ("b", "start"):
                self.board_card_shut()
            elif name == "select" and b.placing:
                self.board_sound(b.placing)
            else:
                return None
        elif name in ("left", "right") and key == "bank":
            self.board_step(1 if name == "right" else -1)
        elif name == "a" and key == "loop":
            self.board_card_shut()
            self.board_loop_button()
        elif name == "a" and key == "drop":
            self.board_card_shut()
            self.board_undo()
        elif name == "a" and key == "rec":
            self.board_card_shut()
            self.board_rec_start()
        elif name == "a" and key == "erase":
            b.card, self.sim_opts, self.confirm = "mine", 0, (None, 0.0)
            self.board_load()
        elif name in ("a", "b", "start"):              # (B too: HOME's the way back to Apps, not B)
            self.board_card_shut()
        elif name == "select":
            self.board_tell(do="stop")
        else:
            return None
        self.dirty = True
        return None

    def board_space(self):
        """START's card's Reverb: how much of a room its own sounds are played in, 0 (none) to 10."""
        try:
            return max(0, min(10, int(self.setting("board_space"))))
        except (TypeError, ValueError):
            return 0

    def board_set_space(self, v):
        v = max(0, min(10, v))
        if v != self.board_space():
            self.set_setting("board_space", str(v))
        self.board_tell(do="space", v=v / 10)

    def board_choose(self, key, way):
        """START's card, ◀▶ on the loop's length, snapping, the click, the notes' scale: the next one."""
        choices = {"bars": [str(n) for n in BARS], "snap": ["On", "Off"], "click": ["On", "Off"],
                   "scale": list(SCALES)}[key]
        was = self.setting("board_" + key)
        i = choices.index(was) if was in choices else 0
        self.set_setting("board_" + key, choices[(i + way) % len(choices)])
        self.board_loop_tell()                         # (the click: only while recording)

    def board_card_hints(self):
        b = self.board_open()
        rows = self.board_rows()
        key, _, value = rows[self.sim_opts % len(rows)]
        if b.card == "kept":
            return [("▲▼", "Choose"), ("A", "OK"), ("SELECT", "Hear it"), ("B", "Not now")]
        if b.card == "bounce":
            return self.bounce_card_hints()
        if b.card == "seq":
            return self.seq_card_hints()
        if b.card == "sounds":
            return self.seq_sounds_hints()
        if b.card == "pies":
            return self.seq_pie_hints()
        if b.card == "mine":
            return [("▲▼", "Choose"), ("A", "Delete"), ("X", "Hear it"), ("B", "Back")]
        if value is None:
            does = "Stop" if key == "loop" and b.take is not None else {"drop": "Drop it", "erase": "Which one"}.get(
                key, "Record")
            return [("▲▼", "Choose"), ("A", does), ("START", "Done"), ("HOME", "Back to Apps")]
        return [("▲▼", "Choose"), ("◀▶", "Change"), ("A", "Done"), ("HOME", "Back to Apps")]

    def board_card_key(self):
        """What its card shows (drawn again when it changes)."""
        b = self.board_open()
        rows = self.board_rows()
        return ("opts", "sound", b.card, self.sim_opts % len(rows), tuple(rows), b.placing, self.sim_box(), ACCENT)

    def board_opts_card(self, s):
        """START on its page: Record a sound when there's a microphone, Record a loop, the bank, the volume and the
        rest. Or a recording's: where it stays, again, or gone. Or Bounce's, or the Sequencer's, or its sounds."""
        from ..fine import Image, ImageDraw
        b = self.board_open()
        rows = self.board_rows()
        if b.card == "kept":
            probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            title = self.fit(probe, B.title(b.placing or ""), self.fonts["head"], 360)
            secs = b.ready.get(b.placing)
            return self.rows_card(title, [f"{secs:.1f} seconds long." if secs else "Your new sound."], rows, False)
        if b.card == "bounce":
            return self.rows_card("Bounce", BOUNCE_HOW, rows)
        if b.card == "seq":
            n = self.seq_place()[1]
            return self.rows_card("Sequencer", SEQ_HOW if n < 2 else SEQ_LONG_HOW.format(n=n, steps=16 * n), rows)
        if b.card == "pies":
            return self.rows_card("Add a Pietato", LONG_PICK, rows, plain=True)
        if b.card == "sounds":
            name = "A new row" if b.seq_for is None else f"The {self.seq_sound_name(self.seq_sounds()[b.seq_for])} row"
            return self.rows_card(name, SEQ_PICK, rows, plain=True)
        if b.card == "mine":
            return self.rows_card("Delete a sound", "Yours, the newest at the top.", rows, plain=True)
        return self.rows_card(PAGE_NAME, BOARD_HOW, rows)

    def rows_card(self, title, lede, rows, plain=False):
        """A card of rows over a sim's page (the Soundboard's): its title, a line or two (lede: words to
        wrap, or lines as they are), then each row (key, label, its value or None: A does it), the one picked lit.
        plain: a value's only said (◀▶ don't change it)."""
        from ..fine import Image, ImageDraw
        F = self.fonts
        sel = self.sim_opts % len(rows)
        W, rh = 404, 38
        probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        if isinstance(lede, str):
            lede = self.wrap(probe, lede, F["small"], W - 44, lines=3)
        top = 56 + 20 * len(lede) + 6
        (bx0, by0, bx1, by1), _ = self.sim_box()
        fit = max(3, (by1 - by0 - top - 10) // rh)     # (more rows than fit: those round the one picked)
        first = min(max(0, sel - fit // 2), max(0, len(rows) - fit))
        shown = list(enumerate(rows))[first:first + fit]
        H = top + rh * len(shown) + 10
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=12, fill=ROW + (255,), outline=LINE + (255,))
        d.text((22, 30), self.fit(d, title, F["head"], W - 44), font=F["head"], fill=TEXT, anchor="lm")
        y = 56
        for line in lede:
            d.text((22, y), line, font=F["small"], fill=MUTED, anchor="lm")
            y += 20
        y = top
        for i, (key, label, value) in shown:
            on, mid = i == sel, y + rh / 2 - 1
            if on:
                d.rounded_rectangle((10, y, W - 11, y + rh - 4), radius=8, fill=co_mix(ROW, TEXT, 0.07))
                d.rectangle((10, y + 9, 13, y + rh - 13), fill=ACCENT)
            x1, font = W - 24, F["small_b"] if on else F["small"]
            room = W - 60 if value is None else 200 if plain else 150
            d.text((26, mid), self.fit(d, label, F["small"], room), font=F["small"], fill=TEXT if on else BODY,
                   anchor="lm")
            if value is not None and plain:
                d.text((x1, mid), self.fit(d, value, F["small"], 140), font=F["small"], fill=MUTED, anchor="rm")
            elif value is not None:
                value = self.fit(d, value, font, 180)
                if on:
                    d.text((x1, mid), "▶", font=F["small"], fill=ACCENT, anchor="rm")
                    x1 -= 22
                d.text((x1, mid), value, font=font, fill=ACCENT if on else MUTED, anchor="rm")
                if on:
                    d.text((x1 - d.textlength(value, font=font) - 10, mid), "◀", font=F["small"], fill=ACCENT,
                           anchor="rm")
            elif on:
                d.text((x1, mid), "Press A", font=font, fill=ACCENT, anchor="rm")
            y += rh
        cx = W // 2                                    # (rows above or below the ones shown: a mark that says so)
        if first > 0:
            d.polygon([(cx - 6, top - 1), (cx + 6, top - 1), (cx, top - 7)], fill=MUTED)
        if first + fit < len(rows):
            d.polygon([(cx - 6, H - 9), (cx + 6, H - 9), (cx, H - 3)], fill=MUTED)
        return img, ((bx0 + bx1 - W) // 2, max(by0, (by0 + by1 - H) // 2))

    # -- a new sound, recorded -------------------------------------------------------------------------------------------
    def board_rec_start(self):
        """Record a sound: the Bot stops listening meanwhile (the microphone's one program's at a time), what's
        playing stops, and its player records."""
        b = self.board
        if b.proc is None or b.mic is None or b.rec is not None:
            return
        b.ears = bool(self.ears.on)
        if b.ears:
            self.ears.stop()
        b.placing = None
        # (a machine's own microphone is on the card that's playing too: at what that plays at, on a TrimUI Brick Pro)
        own = {"ways": 2, "rate": 44100} if b.mic_ways == 2 else {}
        if not self.board_tell(do="rec", mic=b.mic, folder=os.path.join(home_dir(), B.FOLDER), **own):
            self.board_rec_over()
            return
        b.rec = {"secs": 0.0, "level": 0.0, "drawn": 0.0, "ending": False}
        self.dirty = True

    def board_rec_stop(self, keep):
        b = self.board
        if b.rec is None:
            return
        b.rec["ending"] = True
        if not self.board_tell(do="rec_stop", keep=bool(keep)):
            self.board_rec_over()
        self.dirty = True

    def board_rec_over(self):
        """Recording's done with, one way or another: the Bot listens again, if it was."""
        b = self.board
        b.rec = None
        if b.ears:
            b.ears = False
            try:
                self.listen_now(quiet=True)
            except Exception as ex:
                print(f"soundboard: the Bot couldn't listen again ({ex!r})", flush=True)
        self.dirty = True

    def board_recorded(self, said):
        """Its player's done recording: kept (the file's name), and the next button pressed is where it goes (one for
        the Sequencer: it's on a row there); or not (nothing was heard, the microphone didn't answer, B)."""
        b = self.board
        seq = b.seq_up and b.rec is not None and "row" in b.rec
        row, over = (b.rec["row"], b.rec["over"]) if seq else (None, None)
        self.board_rec_over()
        name, why = said.get("name"), said.get("why")
        if not isinstance(name, str) or B.sound_name(name) is None:
            if why == "quiet":
                self.toast("Nothing was heard", 3)
            elif why == "mic":
                print(f"soundboard: no recording ({said.get('said')})", flush=True)
                self.toast("The microphone didn't answer", 3)
            elif why == "file":
                why = said.get("said") or "the folder can't be written to"
                self.toast(f"It couldn't be kept ({why})", 4)
            return
        b.placing = name                               # (the page says what to do now)
        self.board_look(time.monotonic(), force=True)  # (it's a file in your folder now: on a button, like any new one)
        if seq:
            b.placing = None
            if over is None or not self.board_over(name, over):
                self.seq_recorded(name, row)
            self.seq_going()
            return
        at = B.where(b.banks, name)
        if at is None and name not in b.off:
            b.placing = None                           # (gone already: nothing to put anywhere)
        elif at is not None and at[0] != b.at:
            b.at = at[0]
            self.board_load()

    def board_over(self, new, old):
        """A sound just recorded, in the place of one of yours: the old one's file is this one now, by the old one's
        name, so whatever has it (its button, the Sequencer's rows, the loop) has the new one. False: it can't be (the
        folder can't be written to, say): they're both as they were."""
        b = self.board
        folder = os.path.join(home_dir(), B.FOLDER)
        try:
            os.replace(os.path.join(folder, new), os.path.join(folder, old))
        except OSError as ex:
            print(f"soundboard: couldn't put {new} in the place of {old} ({ex})", flush=True)
            return False
        B.forget(b.banks, b.off, new)
        self.board_keep()
        self.board_look(time.monotonic(), force=True)  # (its player reads it again)
        self.toast(f"{B.title(old)} is replaced", 3)
        return True

    def board_place(self, pad):
        """A button pressed for the sound just recorded: it goes on it (what was there, where this one was; one of
        yours there: this one's in its place)."""
        b = self.board
        sid, b.placing = b.placing, None
        was = b.banks[b.at]["pads"].get(pad)
        if was != sid and B.replaceable(was) and self.board_over(sid, was):
            self.dirty = True
            return
        if B.where(b.banks, sid) != (b.at, pad):
            B.put(b.banks, b.off, sid, b.at, pad)
            self.board_keep()
            self.board_load()
        self.toast(f"{B.title(sid)} is on {PAD_SAY[pad]} in {b.banks[b.at]['name']}", 3)
        self.dirty = True

    def board_renamed(self, was, now):
        """A sound of yours has another name now, or (None) it's gone: the Sequencer's rows and Bounce that had it
        have it by that; or what they start with, from now on (a recording made later may have its name, and isn't
        theirs)."""
        self.seq_long_renamed(was, now)
        text = str(self.setting("seq_sounds") or "")
        new = "|".join((now or "") if sid == was else sid for sid in text.split("|"))
        if new != text:
            self.set_setting("seq_sounds", new)
        if self.setting("bounce_sound") == was:
            self.set_setting("bounce_sound", now or "Tones/Bell")

    def board_delete(self, sid):
        """One of yours deleted: its file; it's off its button, and nothing else has it. False: it can't be (said)."""
        b = self.board
        try:
            if B.sound_name(sid) and not B.is_starter(sid):
                os.remove(os.path.join(home_dir(), B.FOLDER, sid))
        except FileNotFoundError:
            pass                                       # (it's gone already)
        except OSError as ex:
            self.toast(f"It couldn't be deleted ({ex.strerror or ex})", 3)
            return False
        B.forget(b.banks, b.off, sid)
        self.board_renamed(sid, None)
        self.board_look(time.monotonic(), force=True)
        return True

    def board_erase(self, sid, button):
        """A press of that button that deletes one of yours: the first asks, a second within a few seconds does it."""
        what = "sound:" + sid
        if self.confirm[0] != what or time.monotonic() > self.confirm[1]:
            self.confirm = (what, time.monotonic() + 4)
            self.toast(f"Press {button} again to delete {B.title(sid)}", 4)
            return False
        self.confirm = (None, 0.0)
        if not self.board_delete(sid):
            return False
        self.toast(f"{B.title(sid)} is deleted", 2)
        return True

    def press_board_mine(self, name, repeat):
        """Delete a sound's card: ▲▼ go through yours; X hears one, A deletes it (pressed twice); B or START, back."""
        rows = self.board_rows()
        sel = self.sim_opts % len(rows)
        if name in ("up", "down"):
            self.sim_opts = (sel + (1 if name == "down" else -1)) % len(rows)
        elif repeat:
            return None
        elif name == "a":
            if self.board_erase(rows[sel][0], "A") and len(rows) > 1:   # (then on the one after it; the last: shut)
                self.sim_opts = min(sel, len(rows) - 2)
            self.dirty = True
            return None
        elif name == "x":
            self.board_sound(rows[sel][0])
        elif name in ("b", "start"):
            self.board_card_shut()
        else:
            return None
        self.confirm = (None, 0.0)
        self.dirty = True
        return None

    def board_kept_do(self, key):
        """A recording's card: left where it is, recorded again, or deleted."""
        b = self.board
        sid = b.placing
        self.board_card_shut()
        if key == "stay" or not sid:
            b.placing = None
            return
        self.board_tell(do="stop")
        if not self.board_delete(sid):
            return
        b.placing = None
        if key == "again":
            self.board_rec_start()
        else:
            self.toast("Deleted", 2)
