"""Games > Rotten, in media mode (pitato/rotten.py has the game, rottenpage.py its page, rottenlink.py what goes between
your Pietatos). Opened here, this one has the table: who's playing and how, a row each. Start's first, so A plays at
once, with bots. Each of your others that's on is a row too: asked (A), it shows the ask for ROTTEN_INVITE_SECS, and
whoever's there presses A to join, or B; or it's a bot (◀▶), and so can one with no screen be: its potato plays by
itself, and what it says in a meeting it says out loud, in its own voice, there. Then the game: this one has it for all
of them, and it's over for all of them when this one leaves its page.

In another's game: who's playing as that one has it, your own colour, and your own part. Leaving, your potato plays on
by itself; lost for a moment (WiFi), it's yours again as soon as this one's back.

POST /api/rotten (webui.py) carries the asking, the answer if it's no, and a bot's lines; the game itself goes over a
connection of its own."""
import collections
import math
import os
import subprocess
import threading
import time
import traceback
import urllib.error
import urllib.parse
import wave

import numpy as np

from .. import savesync, soundbank
from ..asyou import as_you
from ..config import home_dir
from ..library import LIBRARY, LISTEN_KINDS, VOLUME_STEP
from ..rotten import COLOURS, LEAST, MOST, TWO_FROM
from ..rottenlink import Guest, ROTTEN_V, Seat, Table
from ..screen import aplay_device
from ..voice import VOICE_MB
from .walkie import WALKIE_LETTERS, WALKIE_OLD, WALKIE_VOICE

ROTTEN_INVITE_SECS = 30.0        # seconds the ask stays up on another
ROTTEN_INVITE_LOST = 8.0         # ...and a few more, for its answer to get here
ROTTEN_WAIT = 4.0                # seconds another has to answer a message
ROTTEN_LOOK = 1.0                # seconds between looks at which of your others are on
ROTTEN_BOT_SETTLES = 1.2         # seconds a row stays on Bot before that one's told (◀▶ only going past it: it isn't)
ROTTEN_BOTS = 7                  # bots besides, till you say: with you that's eight, so two are rotten
ROTTEN_SAYS = 6                  # lines waiting to be said out loud here, at most
ROTTEN_STICK = (0.25, 0.95)      # a stick: pushed less than this far it's at rest (one never sits quite in the middle),
                                 # and this far or further it's right over (your potato walks as fast as with the d-pad)
ROTTEN_ROWS = {                  # the rows ◀▶ change: the setting each is, what it's called, its choices, the usual one
    "rotten": ("rotten_ones", "Rotten ones", ("Auto", "1", "2"), "Auto"),
    "night": ("rotten_night", "Night", ("Short", "Normal", "Long"), "Normal"),
    "talk": ("rotten_talk", "Meetings", ("Off", "Short", "Normal", "Long"), "Normal"),
    "skill": ("rotten_skill", "Bots", ("Easy", "Normal", "Hard"), "Normal"),
    "voices": ("rotten_voices", "Bots talk out loud", ("On", "Off"), "On"),
    "sounds": ("rotten_sounds", "Sounds", ("On", "Off"), "On")}
ROTTEN_SOUNDS = {                # what each is: a sound of the Soundboard's, how many semitones higher, how loud
    "start": ("Chime", 0, 0.45), "job": ("Marimba", 0, 0.45), "bell": ("Bell", 0, 0.8), "dark": ("Bowl", -12, 0.7),
    "light": ("Ding", 0, 0.3), "won": ("Ta-da", 0, 0.5), "lost": ("Sad horn", 0, 0.45)}


def rotten_post(url, body, timeout=ROTTEN_WAIT):
    """What another Pietato says to a message about the game (a dict), and why not when it doesn't."""
    try:
        got = savesync.post_json(url + "/api/rotten", body, timeout=timeout)
    except urllib.error.HTTPError as ex:
        ex.close()
        return None, "Needs updating" if ex.code in WALKIE_OLD else "Not answering"
    except (OSError, ValueError):
        return None, "Not answering"
    return (got, "") if isinstance(got, dict) else (None, "Not answering")


def rotten_pcm(name, semis, loud):
    """One of the Soundboard's sounds as aplay takes it (48 kHz, mono), so many semitones higher, and as loud as
    that."""
    with wave.open(os.path.join(soundbank.starter_dir(), name + ".wav"), "rb") as w:
        ways = w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)
    x = x[:len(x) // ways * ways].reshape(-1, ways).mean(axis=1)
    if semis:
        x = np.interp(np.arange(0, len(x) - 1, 2 ** (semis / 12.0)), np.arange(len(x)), x)
    return np.clip(x * loud, -32767, 32767).astype("<i2").tobytes()


class Spuds:
    """The game while its page is up: this one's table, or its place at another's."""

    def __init__(self):
        self.table = self.guest = None
        self.leader, self.leader_url = "", ""          # whose game it's in
        self.was = None                                # where this one was before it was asked in: (view, tab)
        self.looked = -1e9
        self.row = 0                                   # who's playing: the row picked
        self.part, self.phase = None, ""               # the part it was last looked at, and how far on that was
        self.greeted = {}                              # address -> when its row was turned to Bot (0: it's been told)


class RottenScreen:
    """Games > Rotten: its table, its place at another's, its buttons, its sounds."""
    spuds = None

    # -- where it is ---------------------------------------------------------------------------------------------------
    def rotten_tab(self):
        try:
            return self.tab_type() == "sim" and LIBRARY[self.tab].get("sim") == "rotten"
        except (AttributeError, IndexError, KeyError, TypeError):
            return False

    def rotten_shown(self):
        return bool(self.active and self.view == "list" and self.rotten_tab())

    def rotten_index(self):
        return next(k for k, t in enumerate(LIBRARY) if t.get("sim") == "rotten")

    def rotten_page_now(self):
        """Its page (rottenpage.py's), if it's been made."""
        return self.sims.get("rotten")

    def rotten_on(self):
        """In a game, or one's about to be: others are in, or it's in another's."""
        r = self.spuds
        return r is not None and (r.part is not None or r.guest is not None
                                  or any(s.how == "in" for s in r.table.seats.values()))

    def rotten_walks(self):
        """The night, with nothing over it: the d-pad's held to walk (and A, for a job)."""
        r, s = self.spuds, self.rotten_page_now()
        return (r is not None and self.rotten_shown() and s is not None and s.card is None and r.part is not None
                and r.part.phase() == "night")

    def rotten_stick(self):
        """A controller's left stick, where it has one besides its d-pad: how far it's pushed, (across, down) each -1
        to 1, a little way counting as none (ROTTEN_STICK). Of several controllers, the one pushed furthest. (0, 0):
        none pushed, or no such stick here (a GPi Case's d-pad is its only one)."""
        best, far = (0.0, 0.0), ROTTEN_STICK[0]
        pads = getattr(self, "pads", None)
        for pad in list(pads.by_path.values()) if pads else ():
            try:
                if not pad.dpad_apart():
                    continue
                at = dict(pad.sticks_now())
            except (AttributeError, OSError, TypeError, ValueError):   # (another of yours controlling this one: its
                continue                                               # buttons come, not its sticks; or one just gone)
            x, y = at.get("lx", 0) / 127, at.get("ly", 0) / 127
            n = math.hypot(x, y)
            if n > far:
                far = n
                push = min(1.0, (n - ROTTEN_STICK[0]) / (ROTTEN_STICK[1] - ROTTEN_STICK[0]))
                best = (x / n * push, y / n * push)
        return best

    # -- its table -----------------------------------------------------------------------------------------------------
    def rotten_open(self):
        r = self.spuds
        if r is None:
            r = self.spuds = Spuds()
            self.rotten_table(r)
        return r

    def rotten_table(self, r):
        """A table of this one's own: how it's played, as it was left."""
        r.guest, r.leader, r.leader_url = None, "", ""
        r.table = Table(self.own_name(), self.rotten_colour(), self.rotten_rules(), self.rotten_extra())
        r.looked, r.row = -1e9, 0

    def rotten_colour(self):
        """This one's overalls: as you picked them, or its accent colour's."""
        v = self.setting("rotten_colour")
        accent = self.accent_shared()
        return v if v in COLOURS else accent if accent in COLOURS else COLOURS[0]

    def rotten_choice(self, key):
        name, _, ways, usual = ROTTEN_ROWS[key]
        v = self.setting(name)
        return v if v in ways else usual

    def rotten_extra(self):
        v = self.setting("rotten_bots")
        return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < MOST else ROTTEN_BOTS

    def rotten_rules(self):
        ones, talk = self.rotten_choice("rotten"), self.rotten_choice("talk")
        return {"rotten": 0 if ones == "Auto" else int(ones), "night": self.rotten_choice("night"),
                "meetings": talk != "Off", "talk": talk if talk != "Off" else "Normal",
                "skill": self.rotten_choice("skill")}

    def rotten_look(self, r, now):
        """Which of your others are on: a seat at the table for each, as you had it the last time."""
        r.looked = now
        t = r.table
        known = {m["url"]: m for m in self.group_members()}
        bots = self.setting("rotten_are_bots")
        bots = bots if isinstance(bots, list) else []
        on = dict(self.saves_peers())
        for url, name in on.items():
            s, says = t.seats.get(url), known.get(url) or {}
            screen = "x" in (says.get("hw") or {"x": 1})   # (one that doesn't say what it's made of: it has one)
            if s is None:
                s = t.seats[url] = Seat(url, name, self.rotten_free(t, says.get("accent")), screen)
                if name in bots:
                    s.how = "bot"
                    r.greeted[url] = 0                 # (as it was: it needn't say so again)
                self.dirty = True
            s.name, s.screen = name, screen
        for url in [u for u, s in t.seats.items() if u not in on and s.how not in ("in", "asked") and not s.n]:
            del t.seats[url]
            self.dirty = True

    @staticmethod
    def rotten_free(t, want):
        """A colour for one more: the one it'd like, or one nobody has."""
        taken = {t.colour} | {s.colour for s in t.seats.values()}
        return want if want in COLOURS and want not in taken else next((c for c in COLOURS if c not in taken),
                                                                       COLOURS[-1])

    # -- each tick -----------------------------------------------------------------------------------------------------
    def rotten_tick(self, now):
        try:
            self.rotten_goes_on(now)
        except Exception as ex:                        # (never the main loop's end)
            traceback.print_exc()
            print(f"rotten: {ex!r}", flush=True)
            if self.spuds is not None:
                self.toast("Rotten stopped: something went wrong", 4)
                self.rotten_leave()

    def rotten_goes_on(self, now):
        self.rotten_aloud(now)
        r = self.spuds
        if not self.rotten_shown():
            if r is not None:
                self.rotten_over()
            return
        r = self.rotten_open()
        if r.guest is not None:
            r.guest.tick(now)
            if r.guest.over:
                self.rotten_alone(r.guest.over)
                return
            part = r.guest.part
        else:
            if now - r.looked >= ROTTEN_LOOK:
                self.rotten_look(r, now)
            self.rotten_asking(r, now)
            r.table.tick(now)
            while r.table.news:
                url, what = r.table.news.popleft()
                s = r.table.seats.get(url)
                if s is not None:
                    self.rotten_said(f"{s.name} is in" if what == "in" else f"{s.name} left")
            while r.table.lines:
                url, text = r.table.lines.popleft()
                if self.rotten_choice("voices") == "On":
                    self.rotten_bot_says(url, text)
            part = r.table.part
        page = self.rotten_page_now()
        if part is not r.part:
            r.part, r.phase = part, ""
            if page is not None:
                page.card, page.notice = None, ""
        if part is not None:
            part.stick = self.rotten_stick() if self.rotten_walks() else (0.0, 0.0)
            self.rotten_news(r, part)

    def rotten_said(self, text):
        """Something said on its page: over the farmhouse in a game, else as any page's notices are."""
        page, r = self.rotten_page_now(), self.spuds
        if page is not None and r is not None and r.part is not None and r.part.phase() == "night":
            page.say(text)
        else:
            self.toast(text, 3)

    def rotten_news(self, r, part):
        """What's happened in the game since the last look: its sounds, and a word about it."""
        phase = part.phase()
        if phase != r.phase:
            r.phase = phase
            sound = {"roles": "start", "gather": "bell"}.get(phase)
            if phase == "over":
                sound = "won" if (part.v["over"]["won"] == "rotten") == part.me["rotten"] else "lost"
            if sound:
                self.rotten_sound(sound)
        while part.news:
            _, what, more = part.news.popleft()
            if what == "mine":
                self.rotten_sound("job")
            elif what in ("dark", "light"):
                self.rotten_sound(what)
                self.rotten_said("The lights are back on" if what == "light" else "The lights are out"
                                 if part.me["rotten"]
                                 else "The lights are out. The fuse box is in the workshop")
            elif what == "mash" and more.get("whose") == part.n:
                self.rotten_said(f"{part.name(more.get('who'))} mashed you. " + (
                    "You're a ghost now" if part.me["rotten"] else "You're a ghost now: your jobs still count"))
            elif what == "breath":
                self.rotten_said("You had to come out for air")
            elif what == "empty":
                self.rotten_said("There's nobody in there")
            elif what == "no" and more.get("why"):
                self.rotten_said(more["why"])

    def rotten_over(self):
        """Its page left: the game's over for all of them, if it's this one's; in another's, this one's out of it."""
        r, self.spuds = self.spuds, None
        if r.guest is not None:
            r.guest.leave()
        else:
            for s in r.table.seats.values():
                if s.how == "asked":
                    self.rotten_tell(s.url, {"kind": "stop"})
            r.table.close()
        page = self.rotten_page_now()
        if page is not None:
            page.settle()

    def rotten_alone(self, why):
        """Out of another's game: it's over, or gone."""
        self.toast(why, 4)
        print(f"rotten: out of {self.spuds.leader}'s game: {why}", flush=True)
        self.rotten_leave()

    def rotten_leave(self):
        """Its page shut: back where this one was before it was asked in, or to Games."""
        was = self.spuds.was
        self.rotten_over()
        if was is not None and was[0] == "list" and was[1] != self.rotten_index():
            self.open_app(was[1])
        elif was is not None and was[0] == "now" and self.proc and self.kind in LISTEN_KINDS:
            self.tab, self.view = was[1], "now"        # (your music's still playing)
        elif was is not None or not self.back_out("sim"):
            self.go_home()
        self.dirty = True

    # -- asking your others --------------------------------------------------------------------------------------------
    def rotten_tell(self, url, msg, then=None):
        """A message to another of yours, on a thread of its own; then: what it said, for the main loop."""
        def go():
            got, why = rotten_post(url, msg)
            if then is not None:
                self.soon(lambda: then(got, why))
                self.wake()
        threading.Thread(target=go, daemon=True, name="rotten-tell").start()

    def rotten_ask(self, s):
        """Somebody asked to play, on one of your others: it shows the ask; its answer comes later."""
        t = self.spuds.table
        try:
            port = t.open()
        except OSError as ex:
            print(f"rotten: no port for the others ({ex})", flush=True)
            self.toast("Couldn't open the game to the others", 4)
            return
        s.how, s.note, s.asked_at = "asked", "", time.monotonic()

        def said(got, why):
            if self.spuds is None or self.spuds.table is not t or s.how != "asked":
                return
            if got is None or not got.get("ok"):
                s.how, s.note = "ask", why or str((got or {}).get("error") or "It can't")[:60]
                self.dirty = True
        self.rotten_tell(s.url, {"kind": "invite", "key": t.host.key_for(s.url), "port": port, "v": ROTTEN_V}, said)
        print(f"rotten: asking {s.name}", flush=True)
        self.dirty = True

    def rotten_asking(self, r, now):
        """Those that haven't answered in time; and one just made a bot, told so (it says it's in)."""
        for s in r.table.seats.values():
            if s.how == "asked" and now - s.asked_at > ROTTEN_INVITE_SECS + ROTTEN_INVITE_LOST:
                s.how, s.note = "ask", "Didn't answer"
                r.table.host.forget(s.url)
                self.dirty = True
            if s.how != "bot":
                r.greeted.pop(s.url, None)
            elif s.url not in r.greeted:
                r.greeted[s.url] = now
            elif r.greeted[s.url] and now - r.greeted[s.url] >= ROTTEN_BOT_SETTLES:
                r.greeted[s.url] = 0
                if self.rotten_choice("voices") == "On":
                    self.rotten_bot_says(s.url, "I'm in.", s.name)

    def rotten_bot_says(self, url, text, name=""):
        """One of your others plays by itself: what it says, said there. (name: it's just been made a bot, so whether it
        has a voice is said here.)"""
        def said(got, why):
            if why:
                self.toast(f"{name}: {why[:1].lower() + why[1:]}. It still plays", 4)
            elif got.get("voice") is False:
                self.toast(f"{name} has no voice yet. It's getting one ({VOICE_MB} MB)", 5)
        self.rotten_tell(url, {"kind": "say", "text": text}, said if name else None)

    # -- in another's --------------------------------------------------------------------------------------------------
    def rotten_join(self, inv):
        """A, on another's ask: into its game (where this one was is kept, to go back to)."""
        was = (self.view, self.tab)
        if self.sim_opts is not None:
            self.sim_close()
        if self.spuds is not None:
            self.rotten_over()
        if not self.rotten_shown():
            self.open_app(self.rotten_index())
        r = self.rotten_open()
        r.table.close()
        r.table.seats.clear()
        r.was, r.leader, r.leader_url = was, inv["host"], inv["url"]
        r.guest = Guest(urllib.parse.urlsplit(inv["url"]).hostname, inv["port"], inv["key"], self.rotten_colour())
        print(f"rotten: in {inv['host']}'s game", flush=True)
        self.dirty = True

    def rotten_busy(self):
        """Why this one can't be asked to play now, or None."""
        if self.rotten_on():
            return "It's in another game of Rotten"
        why = self.party_busy()
        if why:
            return why
        if self.party_on():
            return "It's in a party"
        if self.prog is not None or self.chromium_shown() or self.view not in ("home", "list", "now", "bored"):
            return "It's busy"
        return None

    def web_rotten(self, cmd):
        """(POST /api/rotten, from another of yours.) Asking this one to play (invite: shown, for A or B), or not any
        more (stop); to the one that asked, that it's no; or something this one's to say out loud (say), playing as a
        bot."""
        peers = self.saves_peers(str(cmd.get("from") or ""))
        if not peers:
            return {"ok": False, "error": "Not one of your Pietatos"}
        (url, host), kind = peers[0], cmd.get("kind")
        r, inv = self.spuds, getattr(self, "invite", None)
        if kind == "invite":
            return self.rotten_asked(cmd, url, host)
        if kind == "stop":
            if inv is not None and inv.get("rotten") and inv["url"] == url:
                self.invite = None
                if self.view == "invite":
                    self.view = inv["from"]
                self.toast(f"{host} isn't asking any more", 3)
                self.dirty = True
            return {"ok": True}
        if kind == "no":
            s = r.table.seats.get(url) if r is not None and r.table is not None else None
            if s is not None and s.how == "asked":
                s.how, s.note = "ask", "Didn't answer" if cmd.get("why") == "late" else "No thanks"
                r.table.host.forget(url)
                self.dirty = True
            return {"ok": True}
        if kind == "say" and isinstance(cmd.get("text"), str):
            text, says = " ".join(cmd["text"].split())[:WALKIE_LETTERS], self.rotten_says
            voice = self.walkie_voice() is not None
            if not voice and self.voice.supported():
                self.voice.get(WALKIE_VOICE)           # (for next time, as the intercom does)
            elif text and len(says) < ROTTEN_SAYS:
                says.append(text)
            return {"ok": True, "voice": voice}
        return {"ok": False, "error": "What's that?"}

    def rotten_asked(self, cmd, url, host):
        """Another of yours asks this one to play: the ask's put up (screens/together.py's), unless this one's busy."""
        key, port = cmd.get("key"), cmd.get("port")
        if not isinstance(key, str) or not 16 <= len(key) <= 64 or type(port) is not int or not 0 < port < 65536:
            return {"ok": False, "error": "What's that?"}
        if cmd.get("v") != ROTTEN_V:
            return {"ok": False, "error": "Needs updating"}
        if getattr(self, "invite", None) is not None:
            return {"ok": False, "error": "It's been asked already"}
        why = self.rotten_busy()
        if why:
            return {"ok": False, "error": why}
        if not self.web_ready() or self.no_screen():
            return {"ok": False, "error": "There's no screen to show it on"}
        if self.attract_on():
            self.attract_stop()
        self.invite = {"rotten": True, "host": host, "url": url, "key": key, "port": port, "link": False,
                       "from": self.view if self.view in ("home", "list", "now") else "home",
                       "until": time.monotonic() + ROTTEN_INVITE_SECS, "shown": None}
        self.view = "invite"
        self.stir()
        self.dirty = True
        print(f"rotten: {host} asks this one to play", flush=True)
        return {"ok": True, "asked": True}

    def rotten_answer(self, inv, yes, why="no"):
        """The answer to another's ask: yes, and it's in; no (why: "no", B; "late", no answer in time), and it's
        told."""
        if yes:
            self.rotten_join(inv)
        else:
            self.rotten_tell(inv["url"], {"kind": "no", "why": why})

    # -- said out loud here, playing as another's bot ------------------------------------------------------------------
    @property
    def rotten_says(self):
        says = getattr(self, "rotten_lines", None)
        if says is None:
            says = self.rotten_lines = collections.deque()
        return says

    def rotten_aloud(self, now):
        """The next of them, once the last's been said."""
        says = getattr(self, "rotten_lines", None)
        if not says or self.voice.speaking or self.walkie_going():
            return
        text, vid = says.popleft(), self.walkie_voice()
        if vid is None or self.game is not None or (self.proc and not self.bot_can_talk()):
            return                                     # (no voice here, or something else has the sound)
        if self.proc:
            self.hold_music(talk=True)
        self.board_quiet()
        self.voice.say(text, vid, aplay_device(self.setting("sound")), self.volume)

    # -- its sounds ----------------------------------------------------------------------------------------------------
    def rotten_sound(self, what):
        """One of its few sounds, as you hear them all: each on a thread of its own (aplay's gone once it's played)."""
        if self.rotten_choice("sounds") != "On" or self.volume <= 0 or self.voice.speaking or self.walkie_going():
            return
        (name, semis, loud), device = ROTTEN_SOUNDS[what], aplay_device(self.setting("sound"))
        loud *= self.volume / 100.0
        pre, you = as_you(home_dir())

        def play():
            cmd = pre + ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", "48000"]
            try:
                subprocess.run(cmd + (["-D", device] if device else []), input=rotten_pcm(name, semis, loud),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12, cwd="/", **(you or {}))
            except (OSError, ValueError, EOFError, wave.Error, subprocess.SubprocessError) as ex:
                print(f"rotten: no {name} ({ex})", flush=True)
        threading.Thread(target=play, daemon=True, name="rotten-sound").start()

    # -- its page: who's playing, a row each ---------------------------------------------------------------------------
    def rotten_rows(self, r):
        """[(what the row's for, its words, its value, what it is, a colour, whether it's dim)]"""
        t, now = r.table, time.monotonic()
        people = t.with_us()
        rows = [(("start",), "Start", f"{len(people)} playing" if len(people) >= LEAST else f"It takes {LEAST}",
                 "start", None,
                 len(people) < LEAST),
                (("you",), "You", t.colour, "option", t.colour, False)]
        seats = sorted(t.seats.values(), key=lambda s: s.name.lower())
        rows.append((("head",), "Your other Pietatos" if seats else self.pilot_empty()[0], "", "head", None, False))
        if len(self.rotten_askable(t)) > 1:
            rows.append((("all",), "Ask them all", "", "ask", None, False))
        for s in seats:
            left = max(0, int(ROTTEN_INVITE_SECS - (now - s.asked_at)))
            value = {"ask": s.note or "Ask", "asked": f"Asking… {left}", "in": "In", "bot": "Bot",
                     "off": "Not playing"}[s.how]
            rows.append((("seat", s.url), s.name, value, "pick" if s.how == "ask" else "asked", s.colour,
                         s.how in ("off", "ask")))
        rows += [(("head",), "The game", "", "head", None, False), (("bots",), "Extra bots", str(t.bots), "option",
                                                                    None, False)]
        for key in ROTTEN_ROWS:
            if key == "voices" and not any(s.how == "bot" for s in seats):
                continue
            value = self.rotten_choice(key)
            if key == "rotten" and value == "Auto":
                value = f"Auto ({2 if len(people) >= TWO_FROM else 1})"
            elif key == "talk" and value == "Off":
                value = "Off: hide and seek"
            rows.append(((key,), ROTTEN_ROWS[key][1], value, "option", None, False))
        return rows

    @staticmethod
    def rotten_askable(t):
        """The ones Ask them all asks: not one that's said no thanks (its own row still does)."""
        return [s for s in t.seats.values() if s.how == "ask" and s.note != "No thanks"]

    def rotten_guest_rows(self, r):
        """...in another's: who's in, and how it's to be played."""
        b = r.guest.lobby
        if b is None:
            return []
        rules = b.get("rules") or {}
        rows = [(("you",), "You", b.get("you") or r.guest.colour, "option", b.get("you") or r.guest.colour, False),
                (("head",), "Playing", "", "head", None, False)]
        rows += [(("in",), name, "Bot" if bot else "", "in", colour, False) for name, colour, bot in b.get("who") or []
                 if colour != b.get("you")]
        if b.get("bots"):
            rows.append((("in",), f"{b['bots']} more bots" if b["bots"] > 1 else "One more bot", "", "in", None, True))
        rows += [(("head",), "The game", "", "head", None, False),
                 (("in",), "Rotten ones", str(rules.get("rotten") or "Auto"), "in", None, False),
                 (("in",), "Night", str(rules.get("night") or ""), "in", None, False),
                 (("in",), "Meetings", str(rules.get("talk") or "") if rules.get("meetings") else "Off: hide and seek",
                  "in",
                  None, False)]
        return rows

    def rotten_page(self, s):
        """(sim_game's.) Its page, as things are now."""
        r = self.rotten_open()
        s.part = r.guest.part if r.guest is not None else r.table.part
        s.lead, s.host = r.guest is None, r.leader
        if s.part is not None and s.part.v is not None:
            s.card_rows = [("Go on playing", ""), ("Volume", str(self.volume)),
                           ("Sounds", self.rotten_choice("sounds")),
                           ("End the game" if s.lead else "Leave the game", "")]
            return
        if r.guest is not None:
            rows = self.rotten_guest_rows(r)
            crowd = (r.guest.lobby or {}).get("crowd") or []
            s.crowd = [(str(n), c) for n, c in crowd if c in COLOURS]
            s.words = (f"Going to {r.leader}…" if r.guest.lobby is None else f"Lost {r.leader}. Trying again…"
                       if r.guest.lost(time.monotonic()) else f"You're in. {r.leader} starts the game.")
            r.row = 0
        else:
            r.table.name, r.table.rules, r.table.bots = self.own_name(), self.rotten_rules(), self.rotten_extra()
            rows = self.rotten_rows(r)
            s.crowd = [(n, c) for n, c, _, _ in r.table.with_us()]
            s.words = ""
            r.row = max(0, min(r.row, len(rows) - 1))
        s.rows, s.row = [row[1:] for row in rows], r.row

    # -- its buttons ---------------------------------------------------------------------------------------------------
    def press_rotten(self, s, name, repeat):
        r, now = self.rotten_open(), time.monotonic()
        self.rotten_page(s)                            # (as things are now)
        part = s.part
        phase = part.phase() if part is not None else ""
        self.dirty = True
        if s.card is not None:
            return self.press_rotten_card(s, name, repeat)
        if not phase:
            return self.press_rotten_lobby(r, name, repeat)
        if repeat:
            return None
        if phase == "over":
            if name == "b" and s.lead:
                r.table.stop()
            elif name == "b":
                self.rotten_leave()
            elif name in ("a", "start") and s.lead:
                self.rotten_start(r)
            return None
        if name == "start" or (name == "b" and not (part.job is not None or part.map or part.menu is not None)):
            for way in list(part.held):                # (nothing's held under the card)
                part.release(way)
            s.card = 0
            return None
        part.press(name, now)
        return None

    def press_rotten_card(self, s, name, repeat):
        """START's card: on with it, the volume, its sounds, or out of the game."""
        n, way = len(s.card_rows), 1 if name == "right" else -1
        s.card %= n
        if name in ("up", "down"):
            s.card = (s.card + (1 if name == "down" else -1)) % n
        elif name in ("left", "right") and s.card == 1:
            self.set_volume(VOLUME_STEP * way)
        elif repeat:
            return None
        elif s.card == 2 and name in ("left", "right", "a"):
            self.rotten_turn("sounds", way)
        elif name == "a" and s.card == n - 1:
            s.card = None
            if s.lead:
                self.spuds.table.stop()                # (back to who's playing: the others are still in)
            else:
                self.rotten_leave()
        elif name in ("a", "b", "start"):
            s.card = None
        return None

    def press_rotten_lobby(self, r, name, repeat):
        """Who's playing: ▲▼ pick a row, ◀▶ change it, A does it (or starts the game), START starts it from anywhere."""
        if r.guest is not None:                        # (another's: just this one's colour)
            if name in ("left", "right") and r.guest.lobby is not None:
                now = r.guest.lobby.get("you") or r.guest.colour
                taken = {c for _, c in r.guest.lobby.get("crowd") or [] if c != now}
                c = self.rotten_next(now, taken, 1 if name == "right" else -1)
                self.set_setting("rotten_colour", c)
                r.guest.recolour(c)
            elif name == "b":
                self.rotten_leave()
            return None
        rows = self.rotten_rows(r)
        r.row = max(0, min(r.row, len(rows) - 1))
        what, way = rows[r.row][0], 1 if name == "right" else -1
        if name in ("up", "down"):
            step = 1 if name == "down" else -1
            r.row = (r.row + step) % len(rows)
            if rows[r.row][3] == "head":
                r.row = (r.row + step) % len(rows)
        elif name == "b":
            self.rotten_leave()
        elif repeat and what[0] != "bots":
            return None
        elif name == "start" or (name == "a" and what[0] == "start"):
            self.rotten_start(r)
        elif what[0] == "all" and name == "a":
            for s in self.rotten_askable(r.table):
                self.rotten_ask(s)
        elif what[0] == "seat":
            self.rotten_seat(r, r.table.seats.get(what[1]), name, way)
        elif name in ("left", "right", "a"):
            if what[0] == "you":
                taken = {c for _, c, u, _ in r.table.with_us() if u}
                r.table.colour = self.rotten_next(r.table.colour, taken, way if name != "a" else 1)
                self.set_setting("rotten_colour", r.table.colour)
            elif what[0] == "bots":
                self.set_setting("rotten_bots", max(0, min(MOST - 1, self.rotten_extra() + (way if name != "a"
                        else 1))))
            elif what[0] in ROTTEN_ROWS:
                self.rotten_turn(what[0], way if name != "a" else 1)
        return None

    @staticmethod
    def rotten_next(colour, taken, way):
        """The next colour nobody has."""
        k = COLOURS.index(colour) if colour in COLOURS else 0
        for j in range(1, len(COLOURS) + 1):
            c = COLOURS[(k + way * j) % len(COLOURS)]
            if c not in taken:
                return c
        return colour

    def rotten_turn(self, key, way):
        name, _, ways, _ = ROTTEN_ROWS[key]
        self.set_setting(name, ways[(ways.index(self.rotten_choice(key)) + way) % len(ways)])

    def rotten_seat(self, r, s, name, way):
        """One of your others' row: ◀▶ a player, a bot or not playing; A asks whoever's there to play."""
        if s is None:
            return
        if name == "a":
            if not s.screen:
                self.rotten_sit(r, s, "off" if s.how == "bot" else "bot")
            elif s.how not in ("asked", "in"):
                self.rotten_sit(r, s, "ask")
                self.rotten_ask(s)
        elif name in ("left", "right"):
            ways = ("ask", "bot", "off") if s.screen else ("off", "bot")
            here = "ask" if s.how in ("asked", "in") else s.how
            self.rotten_sit(r, s, ways[(ways.index(here) + way) % len(ways)])

    def rotten_sit(self, r, s, how):
        """One of your others is to be that, from now: out of the game first, if somebody was in it there."""
        if s.how == "asked":
            self.rotten_tell(s.url, {"kind": "stop"})
        if s.how in ("asked", "in"):
            r.table.out(s.url, f"{r.table.name} took you out of the game")
        s.how, s.note = how, ""
        bots = self.setting("rotten_are_bots")
        bots = [n for n in (bots if isinstance(bots, list) else []) if n != s.name] + ([s.name] if how == "bot" else [])
        self.set_setting("rotten_are_bots", bots[-40:])

    def rotten_start(self, r):
        """Start: whoever's in plays; one that hasn't answered yet isn't waited for."""
        t = r.table
        if not t.enough():
            self.toast(f"It takes {LEAST}: add bots, or ask your other Pietatos", 4)
            t.stop()
            return
        for s in t.seats.values():
            if s.how == "asked":
                self.rotten_tell(s.url, {"kind": "stop"})
                t.out(s.url, "")
                s.how = "ask"
        t.start(time.monotonic())
        page = self.rotten_page_now()
        if page is not None:
            page.card, page.notice = None, ""
        print(f"rotten: a game of {len(t.world.players)}, {sum(1 for p in t.world.players if not p.bot)} of them "
              f"somebody",
              flush=True)

    def rotten_release(self, name):
        """A button let go of, wherever that's noticed: its potato stops walking that way (or the job's done with
        it)."""
        r = self.spuds
        if r is not None and r.part is not None:
            r.part.release(name)

    def rotten_home(self):
        """HOME, in a game: START's card (again: out of it, as anywhere). False: it's not in one."""
        r, s = self.spuds, self.rotten_page_now()
        if r is None or s is None or r.part is None or r.part.phase() in ("", "over") or s.card is not None:
            return False
        s.card = 0
        self.dirty = True
        return True

    def rotten_tap(self, what, i):
        """A tap on its page, on the web page's copy of the screen: a row, one of them in a meeting, something to
        say."""
        r, s = self.spuds, self.rotten_page_now()
        if r is None or s is None or not self.rotten_shown():
            return []
        if what == "row" and r.guest is None and r.part is None:
            r.row = i
            return ["a"]
        if what == "card" and s.card is not None and i < len(s.card_rows):
            s.card = i
            return ["a"] if i != 1 else []
        if r.part is not None and r.part.phase() == "talk":
            if what == "pick" and r.part.menu is None:
                r.part.sel = i
                return ["a"]
            if what == "say" and r.part.menu is not None and i < len(r.part.menu):
                r.part.menu_at = i
                return ["a"]
        return []
