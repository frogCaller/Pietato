"""Media mode's side of the terminal UI (tui.py: Pietato's menus as text, in a terminal on the Pi or over SSH). It asks
what the web page asks, through the same door (control.py), and three things more, which never go out on the web
page: System's numbers and buttons; a song or a station played while the Pi's in the terminal, without the home
screen coming up over it; and the sound as bars, for its Now playing, for as long as it listens."""
import json
import time

from ..ear import Ear, SOFTVOL_TOP, Tap
from ..handheld import has_emulationstation
from ..library import LISTEN_KINDS
from ..system import has_desktop, system_info, system_numbers

UPDATING = "Updating. Pietato restarts when it's done"
SYSTEM_NUMS = ("busy", "temp", "mem", "disk", "up", "ip", "ssid", "dbm", "host", "os", "board",
               "battery")                         # (system.py's numbers that the terminal UI draws from)
TERM_BARS_FPS = 15               # the terminal UI's bars: looks at the sound sent to it a second, while it listens
TERM_BARS_IDLE = 1.0             # ...seconds between words to it with nothing new to say (the last look still stands)
TERM_SHARE_FOR = 600.0           # ...and after it last played or listened, a station started still shares its sound


class TermScreen:
    term_at = -1e9               # when the terminal UI last played something, or listened for its bars

    def term_plays(self, queue, i):
        """The terminal UI picked something to play: a song or a station, with the Pi in the terminal, plays there (the
        home screen doesn't come up over the terminal for it): True. Anything else: False, and it's played the usual
        way (media mode's, on the screen)."""
        self.term_at = time.monotonic()                # (a station: its sound shared, for the terminal UI's bars)
        if self.active or queue[i]["kind"] not in LISTEN_KINDS:
            return False
        self.play(queue, i, show=False)
        return True

    def term_listens(self):
        """The terminal UI's played something or listened for its bars lately: a station started now shares its sound
        for them (music.py's sound_share_args), on a Pi with no bars of its own too."""
        return time.monotonic() - self.term_at < TERM_SHARE_FOR

    def term_bars(self, write, gone=lambda: False, fps=TERM_BARS_FPS):
        """(A thread of the control server's, for as long as the terminal UI listens: the door's /bars.) The sound as
        bars, for the terminal UI's Now playing: a line a look, {"bars": [each 0 to 99, low notes first]}, or
        {"bars": null} while there's nothing to show (nothing playing, paused, something that can't be followed).
        A song of yours is listened to again by an ear of its own (ear.py: FFmpeg, quietly, in step with where the
        song's heard), on any machine: a terminal's bars cost next to nothing to draw, a Pi Zero's too. A station's
        are MPlayer's own sound, where it shares it (its Tap, read here on its own). The terminal UI hangs up when
        it's left Now playing, or it's gone (gone() says so; write(bytes) fails then too): the end of this, and of
        its ear."""
        ear = tap = None
        said, last = -1e9, ()
        try:
            while not gone():
                now = time.monotonic()
                self.term_at = now
                look = None
                try:
                    cur, kind, proc = self.cur, self.kind, self.proc
                    src = str((cur or {}).get("src") or "")
                    shared = self.sound_tap if kind == "radio" and getattr(proc, "shares_sound", False) else None
                    if proc is not None and kind == "audio" and src.startswith("/"):   # (a file here: a song of yours)
                        if ear is None or ear.src != src:   # (another song: listened to from its start)
                            if ear is not None:
                                ear.close()
                            ear = Ear(src, self.heard_now)
                        look = None if self.paused else ear.levels(self.heard_now())
                    elif ear is not None:
                        ear.close()
                        ear = None
                    if proc is not None and shared is not None:
                        if tap is None or tap.path != shared.path:
                            tap = Tap(shared.path)
                        loud = 0.0 if self.muted else self.volume / 100 * SOFTVOL_TOP
                        look = None if self.paused else tap.levels(now, loud)
                except (RuntimeError, KeyError, AttributeError, TypeError, IndexError, ValueError):
                    look = None                        # (the main loop changed something under it: the next look)
                line = [int(round(v * 99)) for v in look] if look else None
                if line != last or now - said >= TERM_BARS_IDLE:
                    write(json.dumps({"bars": line}, separators=(",", ":")).encode() + b"\n")
                    said, last = now, line
                time.sleep(1.0 / fps)
        finally:
            if ear is not None:
                ear.close()

    def web_system(self):
        """System, for the terminal UI: this Pi's numbers in words [[what, how much, True if it's too much]], its
        buttons [[what it does, its name, a note]], how an update's getting on, [how, words] (None: none under way),
        and the numbers themselves, for its bars (nums: how busy the CPU is, in percent; its temperature; memory's
        (used, all of it) and storage's (used, free, all of it), in bytes; seconds it's been up; where it is on the
        network; what it is). (The control server's thread: it only reads.)"""
        n = system_numbers(self.background())
        rows = system_info(nums=n)
        acts = [[r["src"], r["title"], r.get("sub", "")] for r in rows if r["kind"] == "action"]
        up = self.updater
        if up.shown():
            acts.insert(0, ["update", "Update software", up.words()])
        return {"rows": [[r["title"], r["sub"], bool(r.get("warn"))] for r in rows if r["kind"] == "info"],
                "actions": acts, "update": list(up.progress()) if self.view == "update" else None,
                "nums": {k: n.get(k) for k in SYSTEM_NUMS}}

    def web_system_do(self, cmd):
        """One of System's buttons, pressed in the terminal UI (it asked "sure?" itself: no second press here)."""
        do = str(cmd.get("do") or "")
        if do == "update":
            if not self.updater.shown():
                return {"error": "This Pietato can't update itself"}
            err = self.updater.begin()
            if err:
                return {"error": err}
            self.show_update()
            return {"ok": True, "said": UPDATING}
        if do in ("restart", "reboot", "poweroff"):
            self.system_do(do)
            return {"ok": True, "said": {"restart": "Restarting Pietato", "reboot": "Rebooting",
                                         "poweroff": "Shutting down"}[do]}
        if do == "desktop" and has_desktop():
            self.desktop_start()
            return {"ok": True, "said": "Starting the desktop"}
        if do == "es" and has_emulationstation():
            self.es_start()
            return {"ok": True, "said": "Starting EmulationStation"}
        return {"error": "Unknown request"}
