"""The Bot, left alone: when Pietato's left on its home screen for BORED_AFTER with nothing going on, the Bot's face
comes up, on the whole screen (as Settings > Bot > Just its face has it: big, looking round the room). That's all it
does on its battery (the battery saver on), till the screen rests. Plugged in, after BORED_FACE it finds something to
do, something else every minute or two: one of Linux's own (cmatrix, hollywood, nyancat, cacafire, htop: those
installed), a party (your songs on Now playing, and your others that are left alone too play along: Party mode, as
screens/party.py has it, with none that's being used), the Band (on its own: it asks nobody in), or the Sequencer (your
tune, changed a little as it goes, and put back as it was after). When it's been through those, each once, it plays
one of your games (as an arcade cabinet's does), then its face again, and round again. So a game, whose AI player
keeps your bot's computer busy all the while, comes last, and seldom. Each time, it says something about it: its
model's words when it has one (Settings > Bot), else a line of its own; on the screen, and out loud in the day (with a
voice, and Talks out loud on). Linux's own: only ever a line of its own, said (it has the whole screen).

A game: the AI player plays it (the decision model you last picked for it, on your bot's computer), from where you were
in it; or, without one, the game's own demo plays, from its start. Its saves are kept apart (your own never change), its
sound's off, the Bot's face watches from a corner, and what it says goes over the top of the game.

START or A: what it's showing is yours (that game, from your own save; the rest as it is); any other button, or its
face: back to the home screen."""
import os
import random
import re
import shutil
import time

from .. import sequencer as SQ
from .. import band as BAND
from ..bot import friend_face, FRIEND_TIMEOUT
from ..config import CACHE_DIR
from ..games import FAST_PI_ONLY, find_core, find_games, GameRun, games_dir, plain_title, save_name, SAVES_FOLDER
from ..gameai import GameAI
from ..library import LIBRARY
from ..screen import aplay_device, screen_turn, sound_place
from ..theme import ACCENT, BG, LINE, MUTED, TEXT
from .progs import prog_path

BORED_AFTER = 120.0           # seconds on the home screen with nothing happening before the Bot's face comes up
BORED_FACE = 60.0             # seconds of just its face before it finds something to do (plugged in)
ATTRACT_GAME = 180.0          # seconds each game plays, then something else
ATTRACT_START = 20.0          # seconds a game has to start (one that doesn't: another, and not that one again)
ATTRACT_FACE = 1.5            # seconds between the Bot's face's looks (it blinks, it glances about)
ATTRACT_RECENT = 3            # the games played last aren't played again straight away
BADGE = (128, 112)            # the badge in the corner: the Bot's face, and what START does
SAVE_EXTS = (".srm", ".rtc", ".state.auto", ".disc")   # (yours, copied: where the AI player carries on from)
BORED_FOR = {"toy": 60.0, "party": 180.0, "band": 120.0, "sequencer": 90.0}   # seconds each thing goes on
BORED_THINGS = ("toy", "party", "band", "sequencer")   # what it does, games aside (a round: each once, in any order)
BORED_TOYS = ("cmatrix", "hollywood", "nyancat", "cacafire", "htop")   # Linux's own it puts on (Apps': those installed)
BORED_TOY_SOON = 5.0          # seconds: one of Linux's own that stops by itself sooner didn't really start (not again)
BORED_TUNE_EVERY = 8.0        # seconds between its changes to the Sequencer's tune (a little at a time: Y's)
BORED_QUIET = 4.0             # seconds its party's had no music (not just between songs): it's over
BORED_TALK = (8, 22)          # hours it says things out loud between (the rest of the time: just on the screen, so
                              # nobody's woken)
BORED_SAY = (8.0, 30.0)       # seconds what it said stays up: at least, at most (longer while it's still saying it)
BORED_NOTICE = 80             # characters of it that go over a game, at most

# what it says as it starts something, without a model: a line (and what's what, where it knows)
BORED_LINES = {
    "game": ("I'm bored. Time for some {title}!", "My turn on {title}.", "Let's see how far I get in {title}."),
    "party": ("Party time!", "Let's get this party started.", "Time for some music."),
    "band": ("Let's jam.", "Band practice!", "One, two, three, four!"),
    "sequencer": ("Let me make a beat.", "Beat time!", "Let's see what this tune can do."),
}
BORED_TOY_LINES = {"cmatrix": "Following the white rabbit.", "hollywood": "Time to look busy.",
                   "nyancat": "Nyan, nyan, nyan.", "cacafire": "Warming up by the fire.",
                   "htop": "Let's see what I'm running."}
# ...and what its model's asked to say
BORED_ASKS = {
    "game": "You're bored, so you just started playing {title}, one of their games, on the screen. Say something about "
            "it, in a sentence.",
    "party": "You're bored, so you just started a party: {title}, one of their songs, is playing{with_}. Say something "
             "about it, in a sentence.",
    "band": "You're bored, so you just started their band (drums, bass, guitar and keys, all played by you), playing "
            "{song}. Say something about it, in a sentence.",
    "sequencer": "You're bored, so you're playing with their beat on the Sequencer, changing it a little as it "
                 "goes. Say something about it, in a sentence.",
}


class AttractScreen:
    """The Bot, left alone: its face, then something to do while Pietato's left idle."""

    def attract_on(self):
        return getattr(self, "attract", None) is not None

    def bored_face_up(self):
        """Its face is up, on the whole screen."""
        return self.attract_on() and self.view == "bored"

    def attract_ai(self):
        """The AI player to play with: (the computer it's on, the decision model last picked for games, as it's
        listed), or None."""
        label = self.setting("game_ai_model")
        if not isinstance(label, str) or not label or label == "Off":
            return None
        server, _ = self.snake_ai_where(label)        # (your bot's computer, or this Pietato's own)
        return (server, label) if server else None

    def attract_ready(self, now):
        """Time for the Bot's face: media mode up on the home screen and left alone long enough, with nothing playing,
        nobody's ask up, and a screen to put it on."""
        return (self.active and self.fb is not None and not self.resting and not self.no_screen()
                and self.view == "home" and self.proc is None and self.game is None and self.prog is None
                and not self.chromium_up() and not self.learn and getattr(self, "invite", None) is None
                and not self.party_on() and getattr(self, "gig", None) is None
                and now - self.stirred >= BORED_AFTER and not self.worth_watching(now))

    def attract_games(self, bad=()):
        """The games it can play by itself here: your own, drawn in 2D (a 3D one's too much for a game nobody's
        playing), with their emulator here."""
        return [g for g in find_games() if g["system"] not in FAST_PI_ONLY and g["path"] not in bad
                and find_core(g["system"]) and not self.game_cant(g)]

    # -- what there is to do --------------------------------------------------------------------------------------
    def bored_things(self):
        """What it can do here, now, games aside, each (its kind, None): one of Linux's own (when one's installed), a
        party (when there are songs of yours), the Band, the Sequencer."""
        names = {t["name"] for t in LIBRARY}
        out = []
        if [t for t in self.bored_toys() if t not in self.attract["bad"]]:
            out.append(("toy", None))
        if self.bored_songs():
            out.append(("party", None))
        if "Band" in names:
            out.append(("band", None))
        if "Sequencer" in names:
            out.append(("sequencer", None))
        return out

    def bored_left(self):
        """What's left for it to do this time round: everything but games first, each once; when it's been through
        all of that, a game (its AI player keeps your bot's computer busy the whole game: last, then, and once a
        round). [] when it's been through the lot."""
        a = self.attract
        game = [("game", None)] if self.attract_games(a["bad"]) else []
        return [t for t in self.bored_things() if t not in a["round"]] or [t for t in game if t not in a["round"]]

    def bored_toys(self):
        """Linux's own it puts on (Apps' cmatrix and the rest): those installed here."""
        names = {t["name"] for t in LIBRARY if t["type"] == "prog"}
        return [n for n in BORED_TOYS if n in names and prog_path(n)]

    def bored_songs(self):
        """Your songs (Music's, in ~/Music), looked for once while it's left alone."""
        a = self.attract
        if a.get("songs") is None:
            mi = next((k for k, t in enumerate(LIBRARY) if t["type"] == "files" and t.get("kind") == "audio"), None)
            songs = []
            if mi is not None:
                try:
                    if mi not in self.items:
                        self.load_tab(mi)
                    songs = [it for it in self.tab_items(mi) if it.get("kind") == "audio"]
                except Exception as ex:                # (no songs to have a party with, then)
                    print(f"bored: your songs: {ex!r}", flush=True)
            a["songs"] = songs
        return a["songs"]

    # -- starting, and going on to the next thing ---------------------------------------------------------------------
    def attract_start(self, now):
        """Left alone: its face, on the whole screen (the home screen, as it was, to go back to)."""
        self.attract = {"kind": None, "which": None, "since": now, "stirs": self.stirs,
                        "home_sel": getattr(self, "home_sel", 0), "bad": set(), "recent": [], "round": [],
                        "last": None, "gen": 0, "say": None, "spoke": False}
        self.bored_face(now)

    def bored_face(self, now):
        """Its face, on the whole screen (till it goes on to something, or the screen rests)."""
        a = self.attract
        a.update(kind="face", which=None, since=now, say=None, gen=a["gen"] + 1)
        self.view = "bored"
        self.face_roam = None                          # (from the middle of the screen)
        self.face_next = 0.0
        self.dirty = True
        print("bored: its face", flush=True)
        return True

    def bored_next(self, now):
        """The next thing to do, started, with a word about it: one it hasn't done yet this time round (bored_left; not
        what it did last, when there's something else). When it's been through them all, or on its battery: its face
        again."""
        a = self.attract
        self.bored_end_one()
        if self.rests():                               # (on its battery: just its face, till the screen rests)
            return self.bored_face(now)
        tried = set()
        while True:
            left = [t for t in self.bored_left() if t not in tried]
            if not left:
                a["round"] = []                        # (been through it all: its face, then round again)
                return self.bored_face(now)
            thing = self.bored_pick([t for t in left if t != a["last"]] or left)
            kind, which = thing
            a.update(kind=kind, which=which, since=now, say=None, gen=a["gen"] + 1)
            a["round"].append(thing)                   # (done, or it can't be: not again this time round)
            tried.add(thing)
            if self.bored_begin(kind, now):
                a["last"] = thing
                self.dirty = True
                print(f"bored: {kind}" + (f" ({a['which']})" if a["which"] else ""), flush=True)
                return True

    @staticmethod
    def bored_pick(things):
        """One of them, at random."""
        return things[random.randrange(len(things))]

    def attract_next(self, now):
        """Something else (what it's doing ends first)."""
        if self.attract is not None:
            self.bored_next(now)

    def bored_begin(self, kind, now):
        """One thing to do, put on the screen: True when it's on."""
        a = self.attract
        if kind == "game":
            return self.bored_game(now)
        if kind == "toy":                              # (one of Linux's own, on the whole screen: Apps, and it)
            toys = [t for t in self.bored_toys() if t not in a["bad"]]
            if not toys:
                return False
            name = a["which"] = self.bored_pick(toys)
            if self.web_tab(name) is None or self.prog is None:
                a["bad"].add(name)                     # (one that won't start: not again, and with nobody here,
                self.msg = None                        #  nothing said of it)
                return False
            a["prog"] = self.prog
            self.bored_remark(BORED_TOY_LINES.get(name) or f"Here's {name}.", None)
            return True
        if kind == "party":
            return self.bored_party()
        if kind == "band":
            return self.bored_band()
        if kind == "sequencer":
            return self.bored_sequencer(now)
        return False

    def bored_party(self):
        """A party: your songs, one after another (in no order), on Now playing; and your others that are left alone
        too (none that's being used) asked to play along (Party mode)."""
        a = self.attract
        songs = list(self.bored_songs())
        if not songs:
            return False
        random.shuffle(songs)
        self.play(songs, 0)
        if self.proc is None or self.view != "now":
            return False
        self.queue_random = True
        a["queue"] = self.queue
        if self.saves_peers():
            self.party_start(bored=True)
        p = self.party or {}
        a["party"] = p if p.get("lead") else None
        names = list((p.get("members") or {}).values()) if p.get("lead") else []
        title = (self.cur or {}).get("title") or "a song"
        with_ = f", on {self.band_and(names)} too" if names else ""
        self.bored_remark(self.bored_line("party"), BORED_ASKS["party"].format(title=title, with_=with_))
        return True

    def bored_band(self):
        """The Band, on its own (it asks none of your others in), started: a bar counted in, and it plays."""
        if self.web_tab("Band") is None or not self.band_shown():
            return False
        g = self.band_open()
        if not g.plan["on"]:
            self.band_toggle()
        self.bored_remark(self.bored_line("band"), BORED_ASKS["band"].format(song=BAND.song(g.plan["song"])["name"]))
        return True

    def bored_sequencer(self, now):
        """The Sequencer: your tune, playing, changed a little every so often (bored_tick); kept to put back after."""
        a = self.attract
        if self.web_tab("Sequencer") is None or not self.board_shown():
            return False
        b = self.board_open()
        if not b.seq_up:
            self.seq_start(now)
        a["tune"] = SQ.dumps(*self.seq_tune())
        a["tune_at"] = now + BORED_TUNE_EVERY
        self.seq_play(True)
        self.bored_remark(self.bored_line("sequencer"), BORED_ASKS["sequencer"])
        return True

    def bored_game(self, now):
        """One of your games, playing by itself. False: none would start."""
        a = self.attract
        games = self.attract_games(a["bad"])
        if not games:
            return False
        fresh = [g for g in games if g["path"] not in a["recent"]] or games
        g = random.choice(fresh)
        folder = os.path.join(CACHE_DIR, "attract")
        saves = os.path.join(folder, SAVES_FOLDER)
        shutil.rmtree(saves, ignore_errors=True)
        os.makedirs(saves, exist_ok=True)
        ai = self.attract_ai()
        name = save_name(g["path"])
        mine = os.path.join(games_dir(), SAVES_FOLDER, name)
        resume = bool(ai) and os.path.isfile(mine + ".state.auto")   # (the AI carries on from where you were;
        if resume:                                                     #  the game's own demo plays from its start)
            for ext in SAVE_EXTS:
                if os.path.isfile(mine + ext):
                    shutil.copy2(mine + ext, os.path.join(saves, name + ext))
        run = GameRun(g, on_change=self.game_changed)
        run.attract = True
        place = sound_place(self.setting("sound"))
        try:
            turn = screen_turn()
            run.start(find_core(g["system"]), sound=aplay_device(None, place[0]), volume=0,
                      picture=self.game_picture(g["system"]), resume=resume, cheevos=False, saves=saves,
                      **({"turn": turn} if turn else {}))
        except OSError as ex:
            print(f"bored: couldn't start {g['path']}: {ex}", flush=True)
            a["bad"].add(g["path"])
            return False
        a["recent"] = (a["recent"] + [g["path"]])[-ATTRACT_RECENT:]
        a.update(run=run, game=g, face_at=now + 2.0, badge=os.path.join(folder, "badge.png"))
        self.game, self.game_menu, self.game_sound = run, None, place
        self.game_since = now
        self.game_players = {}
        self.view = "game"
        if ai:
            self.game_ai = GameAI(run, ai[0], self.snake_ai_where(ai[1])[1], os.path.join(saves, name + ".ai.log"),
                                  on_change=self.game_ai_changed, coach=self.friend.model,
                                  notes_path=mine + ".ai-notes.txt",   # (what it learns: kept, for next time)
                                  coach_server=self.friend.server, label=ai[1])
            self.game_ai.start()
        print(f"bored: {g['title']}" + (f", the AI playing ({ai[1]})" if ai else ", its own demo"), flush=True)
        title = plain_title(g["title"]) or g["title"]
        self.bored_remark(self.bored_line("game").format(title=title), BORED_ASKS["game"].format(title=title))
        return True

    # -- each tick ------------------------------------------------------------------------------------------------
    def attract_tick(self, now):
        a = getattr(self, "attract", None)
        if a is None:
            if self.attract_ready(now):
                self.attract_start(now)
            return
        if self.stirs != a["stirs"] or not self.active or self.resting:
            self.attract_stop()                        # (someone's here, or the screen's resting)
            return
        kind = a["kind"]
        if kind == "party":                            # (no music for a while, not just from one song to the next)
            a["quiet"] = (a.get("quiet") or now) if self.proc is None else None
        ended = (kind == "toy" and self.prog is None) or (kind == "party" and a["quiet"] is not None
                                                          and now - a["quiet"] >= BORED_QUIET)
        if ended and kind == "toy" and now - a["since"] < BORED_TOY_SOON:
            a["bad"].add(a["which"])                   # (...at once: it didn't really start. Not again)
        gone = (self.game is not a.get("run")) if kind == "game" else not (ended or self.bored_shown())
        if gone:                                       # (something else took the screen, a song from the web page,
            self.bored_let_go()                        #  say: it's left as it is)
            return
        if kind == "face":
            if now - a["since"] >= BORED_FACE and not self.rests():
                self.attract_next(now)
            return
        if kind == "game":
            run = a["run"]
            if self.rests():                           # (unplugged: the game's over, its face instead)
                self.attract_next(now)
                return
            if run.ended or (run.state == "starting" and now - a["since"] > ATTRACT_START):
                a["bad"].add(a["game"]["path"])        # (one that won't play: not again)
                self.attract_next(now)
                return
            if now - a["since"] >= ATTRACT_GAME:
                self.attract_next(now)
                return
            if run.state == "on" and now >= a["face_at"]:
                a["face_at"] = now + ATTRACT_FACE
                self.attract_badge(run)
            return
        say = a.get("say")
        if say and now >= say["until"] and not (a["spoke"] and self.voice.speaking):
            a["say"] = None                            # (what it said has had its turn)
            self.dirty = True
        if kind == "sequencer" and now >= a["tune_at"]:
            a["tune_at"] = now + BORED_TUNE_EVERY      # (its tune, a little different: Y's)
            grid, notes = self.seq_tune()
            self.seq_swap(SQ.mutated(grid, notes, random.Random()))
        if self.rests() or ((ended or now - a["since"] >= BORED_FOR[kind])
                            and not (a["spoke"] and self.voice.speaking)):   # (it finishes what it's saying first)
            self.attract_next(now)

    def bored_shown(self):
        """What it put on the screen is still on it."""
        a = self.attract
        kind = a["kind"]
        if kind == "face":
            return self.view == "bored"
        if kind == "toy":
            return self.prog is not None and self.prog is a.get("prog")
        if kind == "party":
            return self.view == "now"
        if kind == "band":
            return self.band_shown()
        if kind == "sequencer":
            return self.board_shown() and self.board.seq_up
        return False

    # -- what it says -----------------------------------------------------------------------------------------------
    @staticmethod
    def bored_line(kind):
        lines = BORED_LINES[kind]
        return lines[random.randrange(len(lines))]

    def bored_remark(self, line, ask, look=None):
        """What it says as it starts something: its line on the screen at once; then its model's words, when it has a
        model (said out loud), else the line (said out loud). No ask (Linux's own): its line, and its model's left
        alone."""
        a = self.attract
        a["gen"] += 1
        asked = ask is not None and self.bored_ask(ask, look, self.bored_done(a["kind"], a["gen"]))
        self.bored_show(line, talk=not asked)

    def bored_ask(self, ask, look, done):
        """Its model asked for a word of its own: False when it isn't set up, or the last one asked hasn't answered yet
        (its computer asleep, say: they aren't let pile up)."""
        if time.monotonic() < getattr(self, "bored_waiting", 0.0):
            return False
        if not self.friend.comment(ask, look=look, done=done):
            return False
        self.bored_waiting = time.monotonic() + FRIEND_TIMEOUT
        return True

    def bored_done(self, kind, gen):
        """What's called with its model's words (on its own thread): they're put up on media mode's."""
        def done(text):
            self.soon(lambda: self.bored_heard(kind, gen, text))
            self.wake()
        return done

    def bored_heard(self, kind, gen, text):
        """Its model's words, for what it's doing still (not something it's gone on from): up, and said."""
        self.bored_waiting = 0.0                       # (it answered: it can be asked again)
        a = self.attract
        if a is None or a["kind"] != kind or a["gen"] != gen or not text:
            return
        self.bored_show(" ".join(text.split()), talk=True)

    def bored_show(self, text, talk=False):
        """What it says: over the game (a game's sound is its: just there), or along the foot of the page; and out loud
        too (talk), in the day."""
        a = self.attract
        now = time.monotonic()
        secs = max(BORED_SAY[0], min(BORED_SAY[1], 4 + len(text) / 12))
        if a["kind"] == "game":
            run = a.get("run")
            first = text if len(text) <= BORED_NOTICE else re.split(r"(?<=[.!?])\s+", text)[0]
            if len(first) > BORED_NOTICE:              # (as much of it as goes over a game)
                first = first[:BORED_NOTICE - 1].rsplit(" ", 1)[0] + "…"
            if run is not None:
                run.send("notice " + first)
            return
        if a["kind"] == "toy":                         # (Linux's own has the whole screen: just said)
            if talk:
                self.bored_talk(text)
            return
        if talk:
            self.bored_talk(text)
        a["say"] = {"text": text, "until": now + secs}
        self.dirty = True

    def bored_talk(self, text):
        """Said out loud: with a voice and Talks out loud on, in the day (BORED_TALK). True when it's saying it."""
        hour = time.localtime().tm_hour
        if not (self.bot_voice() and self.bot_speaks() and BORED_TALK[0] <= hour < BORED_TALK[1]):
            return False
        ok, _ = self.say_aloud(text)
        if ok:
            self.attract["spoke"] = True
        return ok

    def bored_said(self):
        """What it said that's up along the foot of the page now ("" for nothing)."""
        a = getattr(self, "attract", None)
        say = a and a.get("say")
        return say["text"] if say and a["kind"] not in ("game", "toy", "face") else ""

    def bored_bubble(self, d, low=False):
        """What it said, along the foot of the page with its face (over a notice's place: low, at the foot of the
        screen, when there are no buttons along it). True when it's drawn."""
        text = self.bored_said()
        if not text:
            return False
        F, W, H = self.fonts, self.fb.w, self.fb.h
        face = friend_face(text)[0]
        fw = d.textlength(face, font=F["small"])
        lines = self.wrap(d, text, F["small"], W - 24 - 28 - fw - 12, 4)
        y1 = H - 10 if low or self.full_app() else H - self.FOOTER - 10
        y0 = y1 - (20 + 21 * len(lines))
        d.rounded_rectangle((12, y0, W - 12, y1), radius=14, fill=BG, outline=LINE)
        d.text((26, y0 + 10), face, font=F["small"], fill=ACCENT, anchor="la")
        x, y = 26 + fw + 12, y0 + 10
        for line in lines:
            d.text((x, y), line, font=F["small"], fill=TEXT, anchor="la")
            y += 21
        return True

    def render_bored_face(self):
        """Its face, on the whole screen: big, on its background, looking round the room, with nothing else (as
        Settings > Bot > Just its face has it). Any button, or a tap anywhere on the web page's copy, goes back."""
        _, page = self.bot_palette()
        img, d = self.canvas(page)
        W, H = self.fb.w, self.fb.h
        face_at, box = self.face_only_draw(d, page)
        self.tappable((0, 0, W, H), "keys", "b")
        self.fb.show(img)
        self.face_shot = (img, box, getattr(self.fb, "frames", None), face_at, page)   # (next: just its face)

    # -- ending -----------------------------------------------------------------------------------------------------
    def bored_end_one(self):
        """What it's doing, over: the game ends (its saves were never yours: nothing's kept or told), Linux's own
        stops, the party's over (for your others too) and its music stops, the Band stops, the Sequencer stops with
        your tune put back as it was."""
        a = self.attract
        kind = a["kind"] if a else None
        if kind == "game":
            run = a.get("run")
            a["run"] = None
            if run is not None and self.game is run:
                self.game_end()
        elif kind == "toy":
            mine, a["prog"] = a.get("prog"), None
            if mine is not None and self.prog is mine:
                self.prog_stop()
        elif kind == "party":
            if a.get("party") is not None and self.party is a["party"]:
                self.party_end(play_on=False)
            if self.proc is not None and self.queue is a.get("queue"):
                self.stop()
        elif kind == "band":
            if getattr(self, "gig", None) is not None:
                self.band_over()
            if self.band_shown():
                self.go_home()
        elif kind == "sequencer":
            self.bored_tune_back()
            if self.board_shown():
                self.go_home()
        if a is not None:
            a["say"] = None

    def bored_tune_back(self):
        """The Sequencer stopped, and your tune as it was before it played with it."""
        a, b = self.attract, getattr(self, "board", None)
        if b is None or a.get("tune") is None:
            return
        if b.seq_on:
            self.seq_play(False)
        got = SQ.loads(a["tune"])
        if got is not None:
            b.seq = [got[0], got[1]]
            self.set_setting("seq_tune", a["tune"])
        a["tune"] = None

    def bored_let_go(self):
        """Something else took the screen (a song from the web page, say): that's left as it is, but what it started
        that goes on behind it doesn't (its party, for your others; its tune's put back)."""
        a = self.attract
        if a["kind"] == "party" and a.get("party") is not None and self.party is a["party"]:
            self.party_end()
        elif a["kind"] == "sequencer":
            self.bored_tune_back()
        self.attract = None

    def attract_stop(self):
        """Back to the home screen: what it's doing ends, and the wait for it to be left alone starts again."""
        a = self.attract
        if a is None:
            return
        self.bored_end_one()
        self.attract = None
        if a["spoke"] and self.voice.speaking:
            self.voice.stop()
        if self.view != "home":
            self.go_home()
        self.home_sel = a["home_sel"]
        self.face_roam = None
        self.stirred = time.monotonic()
        if self.fb is not None and hasattr(self.fb, "invalidate"):
            self.fb.invalidate()
        self.dirty = True

    def attract_press(self, name, repeat):
        """A button while it's left alone: START or A, what it's showing is yours (a game, from your own save; the
        rest, as it is); any other, or on its face: back to the home screen."""
        a = self.attract
        if repeat or a is None:
            return None
        if name not in ("start", "a") or a["kind"] == "face":
            self.attract_stop()
            return None
        if a["kind"] == "game":
            g = a["game"]
            self.attract_stop()
            self.game_open({"src": g["path"], "title": g["title"], "system": g["system"]})
            return None
        if a["kind"] == "party" and a.get("party") is not None and self.party is a["party"]:
            self.party["bored"] = False                # (yours now: your others are asked in as ever)
        self.attract = None                            # (as it is: the party, the band, the tune...)
        self.stirred = time.monotonic()
        self.dirty = True
        return None

    def attract_badge(self, run):
        """The Bot's face in the corner, as it looks now (it blinks, it glances about), and what START does."""
        a = self.attract
        try:
            from PIL import Image, ImageDraw           # (a plain picture: the emulator sizes it for the screen)
            w, h = BADGE
            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            own = tuple(self.bot_palette()[1])[:3]
            d.rounded_rectangle((0, 0, w - 1, h - 1), radius=14, fill=own + (255,), outline=MUTED, width=2)
            self.draw_bot_face(d, (w // 2, 42, 52), look="idle", back=own)
            font = self.fonts["small"]
            for text, y, colour in (("Playing by itself", 74, TEXT), ("START to play", 92, MUTED)):
                tw = d.textlength(text, font=font)
                d.text(((w - tw) / 2, y), text, font=font, fill=colour)
            tmp = a["badge"] + ".tmp.png"
            img.save(tmp)
            os.replace(tmp, a["badge"])
        except Exception as ex:                        # (never the game's end: it plays on without it)
            print(f"bored: its badge: {ex!r}", flush=True)
            return
        run.send("badge " + a["badge"])
