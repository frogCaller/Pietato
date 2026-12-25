"""AirPlay on this Pietato (pitato/airplay.py has the receiver and its player): a phone that picks it plays here as its
own music does. What was playing makes way (a video's place is kept); a game plays on, silent, till the phone's done.
Now playing has the song, its cover, and how far in it is; its buttons pause and skip on the phone itself. Something
else started here while a phone plays: the phone's told to pause."""
import glob
import os
import threading
import time

from ..airplay import AIR_DIR, AirBars, AirPlayer, Receiver, air_here, air_theirs
from ..party import PartyProc
from ..screen import aplay_device, bt_outputs, slow_pi, sound_cards, sound_place

AIR_LOOK = 5.0               # seconds between looks at whether it's to be on, and what this one's called
AIR_BOOT = (4.0, 25.0)       # seconds after Pietato's start till it's started: on most, and on a small Pi (it's a few
                             # seconds' hard work for one, and there's enough to do then)
AIR_AFTER = 3.0              # ...after it was last stopped (it lets go of its port)
AIR_PAUSED = 2.6             # seconds with none of its sound till it's shown as paused (a skip is a moment's silence)
AIR_LET = 4.0                # ...till the sound card's let go of
AIR_LINGER = 20.0            # seconds it stays on Now playing, paused, when the phone's gone (one that's paused a while
                             # goes, and comes back)
AIR_OVER = 900.0             # ...when it's paused, and stays
AIR_OBEY = {"pause": 2.5, "play": 6.0}   # seconds a phone has to do as it's told (what it plays comes 2 seconds on)


class AirplayScreen:
    """AirPlay: a phone's sound here."""
    air = None               # the receiver, while it's on
    air_due = 0.0            # when it's next looked at
    air_from = None          # not started before this
    air_can = None           # there's a Shairport Sync here, and nothing else running it (None: not looked yet)
    air_let = 0              # the stretch of its sound that's been let go of here (something else was started)
    air_seen = None          # the words, and the cover, Now playing has of it
    air_quiet = None         # since when there's none of its sound
    air_gone = None          # since when the phone's gone
    air_asked = None         # what the phone's been told, and when: ("pause" or "play", when)
    air_held = False         # it's silent here, for a phone that didn't pause as it was told
    air_again = False        # it's being put on again (not stopped: the phone isn't told)
    air_game = None          # played over a game: {"run", "player", "quiet"}
    air_bars = None          # Now playing's bars, fed as it's played (made when they're first looked at)
    air_ill = False          # it's on, and isn't running

    # -- having it on --------------------------------------------------------------------------------------------------
    def airplay_can(self):
        """AirPlay can be had here: Shairport Sync's on this machine (setup.sh puts it in), not run by a service of
        its own you'd set up yourself, and there's something to hear it on."""
        return bool(self.air_can) and bool(sound_cards() or bt_outputs())

    def airplay_look(self):
        """(A thread: once.) Whether it's to be had here."""
        self.air_can = air_here() and not air_theirs()

    def airplay_keep(self, now):
        """On, by this Pietato's name, or off, as it's set."""
        if self.air_from is None:
            self.air_from = now + AIR_BOOT[slow_pi()]
            threading.Thread(target=self.airplay_look, daemon=True, name="airplay-look").start()
        want = self.setting("airplay") != "Off" and self.view != "update" and self.airplay_can()
        r = self.air
        if r is not None and (not want or (r.name != self.own_name() and not r.on)):
            self.airplay_off(now)
        if want and self.air is None and now >= self.air_from:
            self.air = Receiver(self.own_name(), changed=self.wake)

    def airplay_off(self, now):
        r = self.air
        if self.kind == "airplay":
            self.airplay_over()
        self.airplay_game_over()
        self.air, self.air_from = None, now + AIR_AFTER
        r.close()

    def airplay_picked(self):
        """Settings > AirPlay, or this one's name, changed: looked at now."""
        self.air_due = 0.0

    # -- each tick -----------------------------------------------------------------------------------------------------
    def airplay_tick(self, now):
        if now >= self.air_due:
            self.air_due = now + AIR_LOOK
            self.airplay_keep(now)
        r = self.air
        if r is None:
            return
        if bool(r.problem) != self.air_ill:            # (Settings says so)
            self.air_ill, self.dirty = bool(r.problem), True
        if self.kind == "airplay":
            self.airplay_on_tick(r, now)
        elif self.air_game is not None:
            self.airplay_game_tick(r, now)
        elif r.coming(now) and r.stretch != self.air_let and self.view != "update" and not self.halting:
            run = self.game
            if run is not None and not getattr(run, "attract", False):
                self.airplay_over_game(r, run)
            else:
                self.airplay_begin(r)

    def airplay_on_tick(self, r, now):
        """Now playing's: its words, how far in it is, whether it's paused; and its end."""
        p = self.proc
        if p is None or p.poll() is not None:
            self.airplay_over()
            return
        coming = r.coming(now)
        self.air_quiet = None if coming else self.air_quiet or now
        self.air_gone = None if r.on else self.air_gone or now
        quiet = now - self.air_quiet if self.air_quiet else 0.0
        if self.air_gone and now - self.air_gone > AIR_LINGER or quiet > AIR_OVER:
            self.airplay_over()
            return
        if quiet > AIR_LET:
            p.player.dry(True)
        if r.on and self.airplay_sig(r) != self.air_seen:
            self.airplay_words(r)
        if self.air_asked is not None:                 # (as it was told, or not in the time it had)
            what, at = self.air_asked
            if coming == (what == "play"):
                self.air_asked = None
            elif now - at > AIR_OBEY[what]:
                self.air_asked = None
                self.airplay_not_told(what)
        else:
            paused = self.air_held if coming else True if quiet > AIR_PAUSED else self.paused
            if paused != self.paused:
                self.paused = paused
                self.dirty = True
        if r.on and not self.paused:
            at = r.position(now) or 0.0
            if int(at) != int(self.pos or 0) and self.view == "now":
                self.dirty = True
            self.pos = at
        if r.on:
            self.meta["length"] = r.length

    @staticmethod
    def airplay_sig(r):
        return r.words_n, r.cover_n, r.title, r.artist, r.album, r.who

    def airplay_who(self):
        return (self.air.who if self.air is not None else "") or "your phone"

    def airplay_words(self, r):
        """What it's playing, as Now playing (and the home screen, an OLED...) has it. The cover's a file, as any
        song's is: in memory, the last two of them."""
        was, self.air_seen = self.air_seen, self.airplay_sig(r)
        n, cover = r.cover_n, (self.cur or {}).get("cover")
        if r.cover_n and (was is None or was[1] != r.cover_n or not cover):
            cover = None
            with r.lock:
                data = r.cover
            if data:
                cover = os.path.join(AIR_DIR, f"cover-{n}")
                try:
                    os.makedirs(AIR_DIR, mode=0o755, exist_ok=True)
                    with open(cover, "wb") as f:
                        f.write(data)
                    for old in glob.glob(os.path.join(AIR_DIR, "cover-*")):
                        if old not in (cover, os.path.join(AIR_DIR, f"cover-{n - 1}")):
                            os.unlink(old)
                except OSError as ex:
                    print(f"airplay: no cover ({ex})", flush=True)
                    cover = None
        title = r.title or r.who or "AirPlay"
        new = title != (self.cur or {}).get("title")
        self.cur = {"key": "airplay", "kind": "airplay", "title": title, "sub": r.artist or
                    ("AirPlay" if not r.title else ""), "src": f"airplay://{r.words_n}.{n}", "cover": cover}
        self.queue, self.qi = [self.cur], 0
        self.meta = {k: v for k, v in (("title", title), ("artist", r.artist), ("album", r.album),
                                       ("length", r.length)) if v}
        if new:
            self.pop_now()
        self.dirty = True

    # -- its sound here ------------------------------------------------------------------------------------------------
    def airplay_player(self, r):
        """A player for it, on what Settings > Sound says: (it, where that is)."""
        place = sound_place(self.setting("sound"))
        glow = self.glow_beats_wanted()                # (as party mode's: screens/party.py)
        beat = self.music_beat if glow or self.dual_beats_wanted() or self.lcd_led_on() else None
        return AirPlayer(device=aplay_device(None, place[0]), volume=self.volume, gain=r.gain, on_beat=beat,
                         on_band=self.glow_band if glow else None, on_sound=self.airplay_sound), place

    def airplay_begin(self, r):
        """A phone's just begun to play here."""
        show = self.active and (self.view == "home" or self.resting or self.attract_on() or self.proc_owns_screen())
        if self.attract_on():
            self.attract_stop()                        # (left alone, the Bot doing something: that's over)
        self.stir()
        self.airplay_play(r)
        if show:
            self.close_viewer()
            self.view, self.now_from = "now", "home"
        elif self.active and self.view != "now":
            self.toast(f"{self.airplay_who()} is playing here", 4)
        self.dirty = True

    def airplay_play(self, r):
        """Its sound's this one's music from here on."""
        if self.party_on():
            if self.party_leading():
                self.party_end(play_on=False)
            else:
                self.party_leave()
        self.stop()
        self.hush_stop()
        player, place = self.airplay_player(r)
        proc = PartyProc(player, control=self.airplay_control)
        now = time.monotonic()
        self.kind, self.pos, self.paused = "airplay", r.position(now) or 0.0, False
        self.air_seen = self.air_quiet = self.air_gone = self.air_asked = self.air_bars = None
        self.air_held = False
        self.cur = None
        self.airplay_words(r)
        self.proc, self.started = proc, now
        self.sound_used, self.sound_look = place, now + 2.0
        self.muted = self.settling = False
        if not self.walkie_making():
            self.voice.stop(unload=True)               # (the player has the sound)
        self.board_quiet()
        threading.Thread(target=self.reader, args=(proc,), daemon=True).start()
        r.attach(player)

    def airplay_again(self):
        """Put on again, on a player of its own (one that finds its beats, now there's a light to show them)."""
        r = self.air
        if r is None or not r.on:
            return
        self.air_again = True
        try:
            self.airplay_play(r)
        finally:
            self.air_again = False
        self.dirty = True

    def airplay_over(self):
        """The phone's done here: the sound card's let go of, and Now playing's what it was opened from."""
        r, p, self.proc = self.air, self.proc, None
        if r is not None:
            r.attach(None)
        if p is not None:
            p.kill()
        self.kind = self.cur = self.sound_used = None
        self.queue, self.qi, self.paused, self.meta = [], 0, False, {}
        if self.view == "now":
            self.view = "home" if self.now_from == "home" else "list"
        elif self.view == "help" and self.help_from == "now":
            self.view = "list"
        self.dirty = True

    def airplay_stopped(self):
        """(stop: something else is starting here, or Stop on the web page.) The phone's told to pause: it isn't left
        playing to nobody. One that won't isn't heard till it plays something afresh."""
        r = self.air
        if r is None:
            return
        r.attach(None)
        if self.air_again:
            return
        self.air_let = r.stretch
        if r.coming():
            r.tell("pause")

    def airplay_sound(self, pcm, t, gain):
        """(Its player's thread.) What it plays, as it's heard: for an OLED's bars and the rest (music_sound), and Now
        playing's own (screens/music.py)."""
        self.music_sound(pcm, t, gain)
        bars = self.air_bars
        if bars is not None:
            bars.feed(pcm, t, gain)

    # -- its buttons ---------------------------------------------------------------------------------------------------
    def airplay_control(self, what, arg):
        """(PartyProc.) Pause, on Now playing or the web page, or said to the Bot: the phone's told to, or to play on.
        (Whoever asks shows it paused, or not, themselves.)"""
        r = self.air
        if what != "pause" or r is None:
            return
        if self.air_held:                              # (silent here, for one that wouldn't pause: heard again)
            self.air_held = False
            if self.proc is not None:
                self.proc.player.hold(False)
            return
        ask = "play" if self.paused else "pause"
        self.air_asked = (ask, time.monotonic())
        r.tell(ask, done=lambda ok: None if ok else self.soon(lambda: self.airplay_refused(ask)) or self.wake())

    def airplay_refused(self, what):
        """The phone can't be told, or wouldn't have it: known at once, with no wait to see."""
        if self.kind == "airplay" and self.air_asked is not None and self.air_asked[0] == what:
            self.air_asked = None
            self.airplay_not_told(what)

    def airplay_not_told(self, what):
        """It didn't do as it was told. To pause: silent here, all the same. To play: that's the phone's to do."""
        who = self.airplay_who()
        if what == "pause":
            self.air_held = self.paused = True
            if self.proc is not None:
                self.proc.player.hold(True)
            self.toast(f"Quiet here. It's still playing on {who}", 4)
        else:
            self.paused = True
            self.toast(f"Press play on {who}", 4)
        self.dirty = True

    def airplay_skip(self, d):
        """The next song on the phone, or the one before."""
        r = self.air
        if r is None:
            return
        who = self.airplay_who()

        def said(ok):
            if not ok:
                self.soon(lambda: self.toast(f"Skip it on {who}: it doesn't take that from here", 4))
                self.wake()
        r.tell("nextitem" if d > 0 else "previtem", done=said)

    # -- over a game ---------------------------------------------------------------------------------------------------
    def airplay_over_game(self, r, run):
        """A phone plays here while a game's on: the game goes on, silent, till the phone's done."""
        run.send("sound null")
        player, place = self.airplay_player(r)
        self.air_game = {"run": run, "player": player, "quiet": None}
        r.attach(player)
        run.send(f"notice {self.airplay_who()} is playing here: the game's sound is back after")

    def airplay_game_tick(self, r, now):
        g = self.air_game
        coming = r.coming(now)
        g["quiet"] = None if coming else g["quiet"] or now
        if self.game is not g["run"] or getattr(g["run"], "ended", False):
            self.airplay_game_over(back=False)         # (the game's over: this one's music, now)
            if coming:
                self.airplay_begin(r)
        elif g["quiet"] and now - g["quiet"] > AIR_LET:
            self.airplay_game_over()
        elif g["player"].own != self.volume:
            g["player"].set_volume(self.volume)

    def airplay_game_over(self, back=True):
        """...it's done: the game's sound back (back)."""
        g, self.air_game = self.air_game, None
        if g is None:
            return
        if self.air is not None:
            self.air.attach(None)
        g["player"].close()
        if back and g["run"] is self.game:
            place = self.game_sound[0] if self.game_sound else None
            self.game.send("sound " + (aplay_device(None, place) or "-"))

    # -- what's said of it --------------------------------------------------------------------------------------------
    def airplay_from(self):
        """Under what's playing, on Now playing: whose it is (when that isn't all there is to say of it)."""
        who = self.air.who if self.air is not None else ""
        return "" if (self.cur or {}).get("title") in (who, "AirPlay") else f"From {who}" if who else "AirPlay"

    def airplay_levels(self):
        """Now playing's bars, for a phone's sound (screens/music.py)."""
        if self.air_bars is None:
            self.air_bars = AirBars()                  # (fed from here on: airplay_sound)
        return self.air_bars.levels(time.monotonic())

    def airplay_value(self):
        """Its row in Settings: On or Off, or that it's on and isn't running (airplay_note says why)."""
        value, r = self.setting("airplay"), self.air
        return "On, not running" if value != "Off" and r is not None and r.problem else value

    def airplay_note(self):
        """Its row on the web page's Settings: what to do on the phone; or why it isn't there."""
        r = self.air
        if self.setting("airplay") == "Off":
            return "An iPhone, an iPad or a Mac on your network plays its sound through this Pietato."
        if r is not None and r.problem:
            return f"It isn't running: {r.problem[:240]}"
        return (f"On an iPhone, iPad or Mac on your network, pick “{self.own_name()}” where it picks a speaker "
                "(AirPlay, in Control Center): its sound plays here.")
