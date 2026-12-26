"""Home > Intercom (pitato/walkie.py has how it gets there): something said on this Pietato, heard on your others.
With a microphone, hold A and talk: it's live, they hear it as you say it. Or hold X and leave a voice message: they
hear it once you let go. (Or press either, and press it again when you're done.) With or without a microphone, type
it: the bot's voice reads it on them, and its words are on their screens. The page has who's on, and how each is
getting on with it, on its left; and what's been said lately, on its right.

Who hears it is picked on the left (▲▼, or a tap): everyone, or just one of them. The others aren't asked, then, and
the one that is knows it's the only one. While the one picked isn't on, nobody hears anything: it doesn't go to
everyone instead.

What's been said is played again on the right: ◀ or ▶ goes there, and plays the last of it. ▲▼ go up and down it
then, A plays the one that's picked out (held, you talk, as ever), and B, or ◀, is back on the left. Or tap any of it.
X there sends it again, so it needn't be said twice: ▲▼ pick who to, on the left (everyone, or one of them), and A
sends it (B doesn't). A voice goes as a voice message; what was typed, as that.

A handheld's own button can be the intercom's wherever you are (Settings > Buttons: screens/buttons.py): held, on any
page, in a game or over a video, everyone hears you till it's let go of. What's on here is silent meanwhile, and goes on
after; a card says who hears you.

And the other side: something said on another of yours comes out here whatever this one's doing, with who it is on the
screen: what's playing goes quieter meanwhile. Where the sound card takes one thing at a time (HDMI's, Bluetooth
headphones), what has it is put by, and goes on after from where it was: music, a video, a game's sound. Two at once
are heard one after the other."""
import collections
import io
import re
import threading
import time
import urllib.error
import wave

import numpy as np

from .. import savesync
from ..library import SCREEN_KINDS, VOLUME_STEP
from ..listen import mic_device, WEB_MIC, WEB_MIC_DEVICE
from ..party import PartyProc
from ..screen import aplay_device, sound_cards, sound_on_hdmi, sound_route
from ..theme import ACCENT, BG, BODY, MUTED, ROW, TEXT
from ..voice import BOT_VOICES, VOICE_MB, voices_here
from ..walkie import Exchange, Hearing, Mic, Talk, WALKIE_RATE, WALKIE_WAKES

WALKIE_HOLD = 0.4            # A held this long: you talk while it's held; let go of sooner: till it's pressed again
WALKIE_BRUSH = 0.25          # a button that's just for it (a handheld's own), held this long before your others are
                             # asked to listen: only brushed, they never know (what's said from the first is kept)
WALKIE_AFTER = 3.0           # seconds the card for what's said by that button stays, after: who heard it
WALKIE_LETTERS = 200         # a typed message's, at most
WALKIE_LOOK = 2.0            # seconds between looks at the microphone, and at who's on, while its page is up
WALKIE_DRAW = 0.15           # ...between drawings of its button's ring, as loud as it is
WALKIE_QUEUE = 4             # things said on the others that wait to be heard here, at most
WALKIE_CARD = (4.0, 10.0)    # seconds what's been heard stays on the screen after: said, and typed (there to read)
WALKIE_QUIET = 2.0           # seconds the Sequencer stays off the sound card for it, each time it's said
WALKIE_LINES = 12            # what's been said lately, kept
WALKIE_SOUNDS = 6 << 20      # ...and the sound of it, to play again: bytes, in all (three minutes or so)
WALKIE_SHORT = 0.4           # a voice message shorter than this isn't one: X was only brushed
WALKIE_BARS = 24             # bars in a spoken one's picture
WALKIE_VOICE = BOT_VOICES[0][0]   # the voice fetched, for next time, when there's none here
WALKIE_OLD = (400, 401, 403, 404, 405)   # what a Pietato from before this says: it doesn't know it
WALKIE_YOU = ("", "you")     # who it's for (its address, its name), said on another for this one alone
# along the bottom of its page, where there's less room for them
WALKIE_WORDS = {"Talk live": "Talk", "Voice message": "Message", "Type a message": "Type", "Who hears it": "Who hears",
                "Play again": "Replay", "Send again": "Resend"}
WALKIE_FEWER = (("Hold A to talk to ", "Hold A: to "), ("Press A and type to ", "Press A: to "),
                (" is talking to you", " to you"), ("Send it to ", "To "))   # ...and under its button


def walkie_post(url, body, timeout=5.0):
    """What another Pietato says to being asked to listen (a dict), and why not when it doesn't."""
    try:
        got = savesync.post_json(url + "/api/walkie", body, timeout=timeout)
    except urllib.error.HTTPError as ex:
        ex.close()
        return None, "It needs updating" if ex.code in WALKIE_OLD else "Not answering"
    except (OSError, ValueError):
        return None, "Not answering"
    return (got, "") if isinstance(got, dict) else (None, "Not answering")


def sound_bars(pcm, n=WALKIE_BARS):
    """How loud it was all through, as n bars (0 to 1), the loudest of them 1."""
    x = np.frombuffer(bytes(pcm[:len(pcm) // 2 * 2]), dtype="<i2").astype(np.float32)
    if len(x) < n * 8:
        return [0.0] * n
    step = len(x) // n
    loud = np.sqrt(np.mean(x[:step * n].reshape(n, step) ** 2, axis=1))
    return [round(float(v), 3) for v in loud / max(float(loud.max()), 200.0)]


def names_said(names):
    """Kitchen, Attic and Den."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def found_on(one, on):
    """The one that's picked ((address, name)), among your others that are on: [it], or [] while it isn't. By its name,
    wherever it is by now; never whoever has its address, or one of two that have its name: it's for that one alone."""
    def plain(name):                                   # (of two of a name, each has the end of its address after it)
        return re.sub(r" \([0-9a-f.:]+\)$", "", name)
    same = [p for p in on if plain(p[1]) == plain(one[1])]
    here = [p for p in same if p[0] == one[0]]
    return here or (same if len(same) == 1 and one[1] == plain(one[1]) else [])


class Walkie:
    """What's being said here (one thing at a time), what's being heard, and what has been lately."""

    def __init__(self):
        self.exchange = Exchange()
        self.to = None                                 # who hears it: the one picked ((address, name)); None: everyone
        self.talk = self.mic = None                    # being said here (its microphone, unless it's typed)
        self.began, self.held = 0.0, ""                # when A (or X) went down for it; and which, while it still is
        self.button = None                             # it's said by a button of its own: (a word for it, its name)
        self.ask_at = None                             # ...and when the others are asked to listen to it
        self.scrap = False                             # not to be sent after all (a voice message; a button brushed)
        self.typed = collections.deque()               # typed (their lines), and not made into speech yet
        self.making = False                            # ...one's being made
        self.kept = []                                 # said, and still to be heard to the end by some of them
        self.coming = collections.deque()              # said on the others: the first is being heard, the rest wait
        self.lines = collections.deque(maxlen=WALKIE_LINES)   # what's been said lately, the newest last
        self.pop = None                                # ...the last heard, up over whatever page it is
        self.freed = False                             # the sound card had to be freed, for what's heard now
        self.put_by = None                             # ...what had it: on again after it
        self.eased = False                             # what's playing, or the game, is quieter for it
        self.page = False                              # its page is up
        self.mic_here, self.on, self.looked = None, [], -1e9   # ...the microphone, and who's on, as last looked at
        self.near = {}                                 # what the last talk to each (None: to everyone) learnt of any
                                                       # that are in earshot (Mic)
        self.mark = None                               # the line picked out on the right: ▲▼, A and X are its (None:
        self.down, self.by = None, "a"                 # they're the left's); when A, or X, went down on it, and which;
        self.last = 0                                  # and the lowest line that shows (its number)
        self.send = None                               # a line to be sent again, while who to is picked: {"line", "to"}
        self.n, self.count, self.drawn_at = 0, 0, 0.0


class WalkieScreen:
    """Home > Intercom, and what's said on your others, heard here."""
    walkie = None

    def walkie_open(self):
        if self.walkie is None:
            self.walkie = Walkie()
        return self.walkie

    def walkie_page(self):
        """Home > Intercom is on the screen."""
        return bool(self.active and self.view == "list" and self.tab_type() == "walkie")

    def walkie_going(self):
        """Something's being said here, or heard: the bot, and your music, wait for it."""
        w = self.walkie
        return w is not None and (w.talk is not None or bool(w.coming))

    def walkie_down(self):
        """A's down on something that's been said (or X): let go of soon, it's played again (sent again); held, you
        talk."""
        return self.walkie is not None and self.walkie.down is not None

    def walkie_deaf(self):
        """The bot doesn't listen now: the microphone's the intercom's, while its page is up."""
        w = self.walkie
        return w is not None and (w.mic is not None or (w.page and w.mic_here is not None))

    def walkie_changed(self):
        """(From its threads.) How something's getting on has changed."""
        self.dirty = self.dirty or self.walkie_page()
        self.wake()

    # -- the microphone ------------------------------------------------------------------------------------------------
    def own_mic(self):
        """A microphone of the machine's own that's known to be one ({"device", "channels"}), or None: a sound card
        that records needn't have one."""
        return None

    def walkie_mic(self):
        """What it's said into: a web page's microphone, with Mic here on; the Soundboard's (the one picked for the
        Bot, else one you plugged in, else a webcam's); the machine's own, where it's known to have one, or the bot's
        set to listen with whatever there is (Listens: On). {"device", "channels"}, or None."""
        if self.bot_mic() == WEB_MIC:
            return {"device": WEB_MIC_DEVICE, "channels": 1}
        device = self.board_mic()
        if device is None and self.own_mic() is not None:
            return self.own_mic()
        if device is None and self.bot_listen_mode() == "on":
            device = mic_device(self.bot_mic()) or None
        return {"device": device, "channels": 1} if device is not None else None

    # -- who hears it --------------------------------------------------------------------------------------------------
    def walkie_who(self, to):
        """Who'd hear something said now: [(address, name)], and why nobody would. to: the one of them it's for
        ((address, name)), or None: everyone."""
        on = self.saves_peers()
        if not on:
            return [], self.pilot_empty()[0]
        on = on if to is None else found_on(to, on)
        return on, "" if on else f"{to[1]} isn't on now"

    def walkie_to(self):
        """Who's picked, on the left: who hears what's said here; or, sending something again, who that goes to."""
        w = self.walkie_open()
        return w.send["to"] if w.send is not None else w.to

    def walkie_rows(self):
        """Who it can be for: everyone (None), or one of them ((address, name)). The one that's picked is there while it
        isn't on, too. (Only one of them on, and not picked: just that one.)"""
        w, to = self.walkie_open(), self.walkie_to()
        if len(w.on) < 2 and (to is None or not w.on):
            return list(w.on)
        off = [to] if to is not None and not found_on(to, w.on) else []
        return [None] + sorted(w.on + off, key=lambda p: (p[1].lower(), p[0]))

    def walkie_picks(self):
        """▲▼ pick who it's for now: not on the right (what's been said lately), nor while you talk, or one of the
        others does, or there's nobody to pick between."""
        w = self.walkie_open()
        return w.mark is None and w.talk is None and not w.coming and len(self.walkie_rows()) > 1

    def walkie_pick(self, to):
        """What's said here from now on is for that one of them, or for everyone (None). Not in the middle of a talk.
        Sending something again: it's only who that goes to."""
        w = self.walkie_open()
        if w.send is not None:
            w.send["to"] = to
        elif w.talk is None:
            w.to = to
        self.dirty = True

    def walkie_tap_who(self, url):
        """Everyone ("") or one of them (its address), tapped."""
        for one in self.walkie_rows():
            if url == (one[0] if one else ""):
                self.walkie_pick(one)

    # -- said here -----------------------------------------------------------------------------------------------------
    def press_walkie(self, name, repeat):
        w = self.walkie_open()
        if w.send is not None:
            return self.press_walkie_send(name, repeat)
        if name in ("up", "down"):
            self.walkie_updown(-1 if name == "up" else 1, repeat)
            return None
        if name == "b" and w.mic is not None and w.talk.message:
            w.scrap = True                             # (a voice message you'd rather not send)
            self.walkie_stop()
            return None
        if name == "b" and (w.mark is not None or self.walkie_replay() is not None):
            self.walkie_out()                          # (back to the left; and enough of what's being played again)
            return None
        if name not in ("a", "x", "y", "left", "right"):
            return "pass"
        if repeat:
            return None
        if name == "left" and w.mark is not None:
            self.walkie_out()
        elif name in ("left", "right"):
            self.walkie_into(play=True)
        elif name == "a" and w.mark is not None or name == "x" and w.mic is None and self.walkie_marked():
            w.mark = self.walkie_marked()              # (tapped, and being played again: picked out now)
            if self.walkie_mic() is not None:          # (let go of: it's played again, or sent again. Held: you talk)
                w.down, w.by = time.monotonic(), name
            else:
                self.walkie_does(name)
        elif name != "y" and w.mic is not None:        # (it was pressed and let go of: done, this time)
            self.walkie_stop()
        elif name != "y" and self.walkie_mic() is not None:
            self.walkie_talk(name)
        elif name == "x":
            self.toast("A voice message needs a microphone. Press A to type one", 4)
        else:
            self.walkie_type()
        self.dirty = True
        return None

    def walkie_updown(self, way, repeat):
        """▲ (-1) or ▼ (1): up or down what's been said lately, once you're there; or else who hears it; or, while one
        of the others talks (or you do), how loud they are here."""
        w = self.walkie_open()
        if w.mark is not None or self.walkie_replay() is not None:   # (tapped: from that one)
            w.mark = w.mark or self.walkie_replay()
            self.walkie_move(way)
        elif self.walkie_picks():
            rows = self.walkie_rows()
            at = next((k for k, one in enumerate(rows) if one == w.to), 0) + way
            self.walkie_pick(rows[max(0, min(at, len(rows) - 1)) if repeat else at % len(rows)])
        elif self.walkie_going() or not w.lines:
            self.set_volume(VOLUME_STEP if way < 0 else -VOLUME_STEP)
            self.toast(f"Volume {self.volume}", 1.5)
        else:                                          # (nobody to pick between)
            self.walkie_into()

    def walkie_talk(self, name="a", began=None, button=None):
        """A down: the microphone's open, and whoever's picked hears it, till it's let go of. X: they hear it after
        that. began: when it went down, if that's a while ago. button: a button of its own instead (walkie_hold), for
        everyone, whoever's picked."""
        w, mic = self.walkie_open(), self.walkie_mic()
        to = None if button else w.to
        on, why = self.walkie_who(to)
        if w.talk is not None or mic is None:
            return
        self.walkie_hush()
        if w.coming or not on:                         # (one at a time, as on any)
            self.say_there(f"{w.coming[0].name} is talking" if w.coming else why, 3)
            return
        if self.voice.speaking:                        # (the bot, talking: it'd be heard too)
            self.voice.stop()
        self.ears.stop()
        if self.party is not None:                     # (your music, too. A party's is the others' as well: quieter)
            self.duck(True)
            w.eased = True
        else:
            self.hold_music(must=True)
        talk = Talk(message=name == "x", on_change=self.walkie_changed, to=to)
        if talk.message or button or self.walkie_call(talk, on):
            w.talk, w.began, w.held, w.scrap = talk, began or time.monotonic(), button[0] if button else name, False
            w.button, w.ask_at = button, time.monotonic() + WALKIE_BRUSH if button and not talk.message else None
            if button:                                 # (whatever page this is)
                self.walkie_still()
                w.mic_here = mic
                w.pop = {"msg": None, "until": None, "heard": None, "talk": talk}   # (its card: walkie_card)
            w.mic = Mic(talk, mic["device"], mic["channels"], self.walkie_near(talk.to))
            w.mark = w.down = w.send = None

    def walkie_hold(self, down, button, message=False):
        """A button that's just for this, one of a handheld's own (Settings > Buttons), pressed or let go of, wherever
        you are. button: (a word for it, its name). Held, everyone hears you, or (message) gets what you said as it's
        let go of; let go of, that's all, however soon."""
        w = self.walkie_open()
        if not down:
            if w.button is not None and w.button[0] == button[0]:
                w.scrap = w.scrap or w.ask_at is not None   # (only brushed)
                self.walkie_let_go(button[0])
            return
        if w.talk is not None:
            return
        self.stir()
        if self.walkie_mic() is None:
            self.say_there("The intercom needs a microphone to talk into", 4)
        else:
            self.walkie_talk("x" if message else "a", button=button)
        self.dirty = True

    def walkie_asks(self):
        """A button of its own has just gone down: the others are asked to listen in a moment (soon to be looked at)."""
        return self.walkie is not None and self.walkie.ask_at is not None

    def walkie_still(self):
        """What's on here, silent while you talk by a button of its own, or it'd be heard too: a game's sound is off, a
        video waits (live TV, and the ads in Plex's free films, go on silent), the Sequencer's quiet. walkie_back puts
        it back. (Music's held: hold_music.)"""
        w, run, p = self.walkie, self.game, self.proc
        w.freed = True                                 # (the Sequencer: off the sound card for as long as it takes)
        self.board_quiet(WALKIE_QUIET)
        if w.put_by is not None:
            return
        if self.air_game is not None:                  # (a phone's sound over a game: the game's is off already)
            self.air_game["player"].rest(True)
            w.put_by = {"player": self.air_game["player"]}
        elif run is not None:
            if not getattr(run, "attract", False):
                run.send("sound null")
                w.put_by = {"game": run}
        elif p is not None and self.kind in SCREEN_KINDS and not self.paused:
            waits = self.kind != "live" and not (self.kind == "plex" and self.free_busy())
            self.cmd("pause" if waits else "pausing_keep volume 0 1")
            self.paused = waits
            w.put_by = {"video": p, "waits": waits}

    def walkie_near(self, to):
        """What the last talk for that one (None: for everyone) learnt of any in earshot. The first time: another's, if
        it was one of those that heard that."""
        near, one = self.walkie.near, to[0] if to else None
        if one in near:
            return near[one]
        return next((k for k in near.values() if k is not None and (one is None or one in k["late"])), None)

    def walkie_let_go(self, name):
        """(A button let go of, whatever page is up.) A, or X, held while you talked: that's all. Only pressed: it goes
        on till it's pressed again. Only pressed on something that's been said: that's played again, or sent again."""
        w = self.walkie
        if w is not None and w.down is not None and name == w.by:
            w.down = None
            self.walkie_does(name)
        if w is not None and w.held and name == w.held:
            w.held = ""
            if w.mic is not None and (w.button is not None or time.monotonic() - w.began >= WALKIE_HOLD):
                self.walkie_stop()
            self.dirty = True

    def walkie_stop(self):
        w = self.walkie
        if w is not None and w.mic is not None:
            w.mic.stop()

    def walkie_call(self, talk, on):
        """Those of your others that it's for (on) asked to listen to it: each on a thread of its own. False: there's no
        port for them to come to."""
        w = self.walkie_open()
        try:
            port = w.exchange.port()
        except OSError as ex:
            print(f"intercom: no port for it ({ex})", flush=True)
            self.toast("Couldn't start the intercom", 4)
            return False
        talk.others = {url: {"name": name, "state": "asked", "why": ""} for url, name in on}

        def ask(url):
            got, why = walkie_post(url, talk.asks(w.exchange.key_for(talk, url), port))
            if got is None or not got.get("ok"):
                talk.mark(url, "no", why or str(got.get("error") or "It said no")[:80])
                print(f"intercom: not {talk.others[url]['name']} ({talk.others[url]['why']})", flush=True)
            elif got.get("quiet"):                     # (its words are on its screen, if they were typed)
                talk.mark(url, "no", "Its volume is at 0")
            elif got.get("queued") and talk.others[url]["state"] == "asked":
                talk.mark(url, "queued")
        for url in talk.others:
            threading.Thread(target=ask, args=(url,), daemon=True, name="walkie-ask").start()
        return True

    # -- typed ---------------------------------------------------------------------------------------------------------
    def walkie_type(self):
        """A box to type it in (the web page can type in it too)."""
        to = self.walkie_open().to
        on, why = self.walkie_who(to)
        if on:
            self.open_keyboard(f"Say on {to[1]}" if to else "Say on your other Pietatos", "",
                               lambda text: self.walkie_say(text, to), limit=WALKIE_LETTERS)
        else:
            self.toast(why, 3)

    def walkie_say(self, text, to=None):
        """Something typed: said on your others, or on the one it's for ((address, name)), in its turn (walkie_make).
        None; or why it can't be."""
        text = " ".join(str(text or "").split())[:WALKIE_LETTERS]
        w = self.walkie_open()
        why = self.walkie_who(to)[1]
        if len(w.typed) >= WALKIE_QUEUE:
            why = "Still saying the last ones"
        if why:
            self.toast(why, 3)
        elif text:
            w.typed.append(self.walkie_line("", "", text, to=to))
            self.dirty = True
        return why or None

    def walkie_voice(self):
        """The voice that reads what's typed: the bot's, or else another that's here; None: there's none."""
        here = voices_here() if self.voice.have_piper() else ()
        return next((v for v in [self.bot_voice()] + [v for v, _, _ in BOT_VOICES] + sorted(here) if v in here), None)

    def walkie_make(self, line):
        """What was typed (its line), made into speech by a voice here; as its first words are ready, those it's for are
        asked to listen. With no voice here, its words go to them, for their own voices to read; and one's fetched, for
        next time."""
        w, vid, text = self.walkie, self.walkie_voice(), line["text"]
        talk = Talk(text=text, on_change=self.walkie_changed, to=line["to"])
        ready = threading.Event()

        def give(pcm, rate):                           # (the voice's thread: a piece of it, or that's all)
            if pcm:
                talk.rate = rate
                talk.add(pcm)
            elif not talk.sound:                       # (it couldn't: its words, then)
                talk.read = True
            if not ready.is_set():
                ready.set()
                self.soon(lambda: self.walkie_made(line, talk))
            if not pcm:
                talk.end()
                if talk.sound:                         # (to play again)
                    sound = bytes(talk.sound)
                    self.soon(lambda: self.walkie_sound(line, sound, talk.rate))
        w.making = True
        if vid is None or not self.voice.make(text, vid, give)[0]:
            give(None, 0)
        if vid is None and self.voice.supported() and self.voice.get(WALKIE_VOICE):
            self.toast(f"No voice here yet: getting one for next time ({VOICE_MB} MB)", 5)

    def walkie_making(self):
        """The voice here is making something typed into speech, for your others."""
        w = self.walkie
        return w is not None and (w.making or any(not t.over for t in w.kept))

    def walkie_made(self, line, talk):
        """(The main loop.) What was typed, ready to be heard."""
        w = self.walkie
        w.making = False
        line["talk"] = talk
        if self.walkie_call(talk, self.walkie_who(talk.to)[0]):
            w.kept.append(talk)
        self.dirty = True

    # -- said on another, heard here -----------------------------------------------------------------------------------
    def web_walkie(self, cmd):
        """Another of yours is about to say something: it's fetched from there as it's said, and heard here."""
        addr = str(cmd.get("from") or "")
        peers = self.saves_peers(addr)
        if not peers:
            return {"ok": False, "error": "Not one of your Pietatos"}
        key, port, rate, text = cmd.get("key"), cmd.get("port"), cmd.get("rate"), cmd.get("text")
        if (cmd.get("kind") != "start" or not isinstance(key, str) or not 16 <= len(key) <= 64
                or type(port) is not int or not 0 < port < 65536 or type(rate) is not int
                or not 8000 <= rate <= 48000 or not isinstance(text, str) or len(text) > 2 * WALKIE_LETTERS):
            return {"ok": False, "error": "What's that?"}
        w = self.walkie_open()
        if len(w.coming) >= WALKIE_QUEUE:
            return {"ok": False, "error": "It has others to hear first"}
        message = cmd.get("message") is True
        h = Hearing(addr, port, key, rate, " ".join(text.split()), cmd.get("read") is True, self.walkie_read,
                    self.walkie_changed, live=not message)
        h.url, h.name = peers[0]
        h.line, h.message, h.only = None, message, cmd.get("only") is True
        self.walkie_hush()
        w.coming.append(h)
        h.start()
        waits = w.talk is not None or w.coming[0] is not h
        self.walkie_next()
        print(f"intercom: {h.name} " + ("has a voice message" if h.message else "is talking")
              + (", for this one alone" if h.only else "") + (" (it waits its turn)" if waits else ""), flush=True)
        return {"ok": True, "queued": waits, "quiet": self.volume <= 0}

    def walkie_read(self, text, give):
        """(Its thread.) Only the words came: read by a voice here, if there is one."""
        vid = self.walkie_voice()
        return vid is not None and self.voice.make(text, vid, give)[0]

    def walkie_next(self):
        """The next thing said on the others, heard: once this one's done talking, and with the one before it."""
        w = self.walkie
        h = w.coming[0] if w.coming and w.talk is None else None
        if h is None or h.playing or h.state == "done":
            return
        self.stir()                                    # (on the screen, and one that's resting wakes)
        if self.voice.speaking:                        # (the bot, talking: it stops)
            self.voice.stop()
        self.walkie_ease(True)
        h.begin(aplay_device(self.setting("sound")), self.volume, self.walkie_wakes())
        if h.again is not None:                        # (played again: it's on the page already)
            self.dirty = True
            return
        if h.text:
            h.line = self.walkie_line(h.name, h.url, h.text, to=WALKIE_YOU if h.only else None)
        self.walkie_show(h)

    def walkie_wakes(self):
        """Seconds what it's heard through takes to wake up: a TV's sound (HDMI's; or ALSA's own choice, with an HDMI
        card here for it to be), or Bluetooth's."""
        route = sound_route(self.setting("sound"))
        slow = route in ("bluetooth", "web") or sound_on_hdmi(route) if route else \
            any("HDMI" in name for _, name in sound_cards())
        return WALKIE_WAKES if slow else 0.0

    # -- played again --------------------------------------------------------------------------------------------------
    def walkie_replay(self):
        """The line that's being played again, or None."""
        w = self.walkie
        return w.coming[0].again if w is not None and w.coming else None

    def walkie_kept(self):
        """What's been said lately that can be played again, the newest last."""
        return [ln for ln in self.walkie_open().lines if ln["sound"]]

    def walkie_busy(self):
        """Why nothing can be played again now: you're talking, or one of the others is. ("": it can.)"""
        w = self.walkie_open()
        if w.talk is not None:
            return "You're talking"
        return f"{w.coming[0].name} is talking" if w.coming and w.coming[0].again is None else ""

    def walkie_again(self, line):
        """A line of what's been said lately, played again; or, if that's the one that is, enough of it."""
        w, on = self.walkie_open(), self.walkie_replay() is line
        why = self.walkie_busy() or ("" if line["sound"] else "There's nothing to play in that one")
        if why:
            self.toast(why, 2)
            return
        self.walkie_hush()
        if on:
            return
        h = Hearing("", 0, "", line["rate"], on_change=self.walkie_changed, again=line)
        h.url, h.name, h.line, h.message, h.only = line["url"], line["name"], line, False, False
        w.coming.append(h)
        self.walkie_next()

    # -- sent again ----------------------------------------------------------------------------------------------------
    def walkie_marked(self):
        """What A and X are for, of what's been said: the one that's picked out there, or being played again. None: they
        aren't."""
        return self.walkie_open().mark or self.walkie_replay()

    def walkie_does(self, name):
        """A on something that's been said: played again; X: sent again."""
        line = self.walkie_marked()
        if line is not None and name == "x":
            self.walkie_send(line)
        elif line is not None:
            self.walkie_again(line)

    def walkie_send(self, line):
        """Something that's been said, to be sent again: who to is picked first (press_walkie_send); with nobody to pick
        between, it goes at once."""
        w = self.walkie_open()
        why = "" if line["sound"] or line["text"] else "There's nothing to send in that one"
        if why or not w.on:
            self.toast(why or self.pilot_empty()[0], 3)
            return
        self.walkie_hush()
        if len(self.walkie_rows()) > 1:
            w.mark, w.send = line, {"line": line, "to": w.to}
        else:
            self.walkie_resend(line, w.to)
        self.dirty = True

    def press_walkie_send(self, name, repeat):
        """...who to: ▲▼ pick, A (or X) sends it, B (or ◀) doesn't: back to what's been said."""
        w = self.walkie
        if name in ("up", "down"):
            rows, way = self.walkie_rows(), -1 if name == "up" else 1
            at = next((k for k, one in enumerate(rows) if one == w.send["to"]), 0) + way
            self.walkie_pick(rows[max(0, min(at, len(rows) - 1)) if repeat else at % len(rows)])
            return None
        if name not in ("a", "b", "x", "y", "left", "right"):
            return "pass"
        if repeat:
            return None
        send, w.send = w.send, None
        if name in ("a", "x"):
            self.walkie_resend(send["line"], send["to"])
        self.dirty = True
        return None

    def walkie_resend(self, line, to):
        """Something that's been said (its line), said again: to your others, or to the one it's for ((address, name)).
        What was typed, with its words; a voice, as a voice message. None; or why it can't be."""
        w = self.walkie_open()
        if line["text"]:
            return self.walkie_say(line["text"], to)
        on, why = self.walkie_who(to)
        if on and not line["sound"]:
            why = "There's nothing to send in that one"
        if why:
            self.toast(why, 3)
            return why
        talk = Talk(line["rate"], message=True, on_change=self.walkie_changed, to=to)
        talk.add(line["sound"])
        talk.end()
        if self.walkie_call(talk, on):
            w.kept.append(talk)
            self.walkie_line("", "", "", talk=talk, sound=line["sound"], rate=line["rate"], to=to)
            self.toast(f"Sent to {to[1] if to else 'everyone' if len(on) > 1 else on[0][1]}", 2)
        self.dirty = True
        return None

    def walkie_hush(self):
        """What's being played again: enough of it."""
        w = self.walkie
        for h in [h for h in w.coming if h.again is not None]:
            w.coming.remove(h)
            h.close()
            self.dirty = True

    def walkie_into(self, play=False):
        """Over to the right, what's been said lately: the last of it picked out. play: and played again (the last that
        can be). One that is already (it was tapped), or that's picked out by now: that one."""
        w, on, why = self.walkie_open(), self.walkie_replay(), self.walkie_busy()
        kept = self.walkie_kept() if play else []
        if why or not w.lines:
            self.toast(why or "Nothing to play again yet", 2)
            return
        w.mark = on or w.mark or (kept or w.lines)[-1]
        if kept and on is None:
            self.walkie_again(w.mark)
        self.dirty = True

    def walkie_move(self, way):
        """▲▼ there: the one above it, or below. (One that was being played again: enough of it.)"""
        w = self.walkie
        lines = list(w.lines)
        at = next((k for k, ln in enumerate(lines) if ln is w.mark), 0)   # (gone, with the oldest: the first)
        to = lines[max(0, min(len(lines) - 1, at + way))]
        if to is not w.mark:
            self.walkie_hush()
            w.mark = to
        self.dirty = True

    def walkie_out(self):
        """Back to the left, who hears it; and enough of what's being played again."""
        w = self.walkie
        self.walkie_hush()
        w.mark = w.down = w.send = None
        self.dirty = True

    def web_walkie_sound(self, n):
        """(The web page's thread: it only reads.) A line's sound, for the page to play: a .wav, or None."""
        ln = next((ln for ln in self.walkie_kept() if ln["n"] == n), None)
        if ln is None:
            return None
        out = io.BytesIO()
        with wave.open(out, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(ln["rate"])
            f.writeframes(bytes(ln["sound"]))
        return out.getvalue()

    def walkie_show(self, h):
        """Who's talking, or what they typed, on the screen, whatever's on it: a card at the foot of a page, a notice
        over a game, the player's own words over a video. (And whether it's for this one alone.)"""
        w, you = self.walkie, h.only
        w.n += 1
        does = (("left you a voice message" if you else "left a voice message") if h.message else
                "is talking to you" if you else "is talking")
        w.pop = {"msg": {"id": f"walkie{w.n}", "kind": "walkie", "name": h.name, "text": h.text or does,
                         "to": "just to you" if you and h.text else "", "colour": self.peer_colour(h.url)},
                 "until": None, "heard": h}
        self.msg = None
        words = f"{h.name}{' to you' if you else ''}: {h.text}" if h.text else f"{h.name} {does}"
        if self.game is not None:
            self.game.send("notice " + words)
        elif self.proc_owns_screen():
            self.osd(words.replace('"', "'").replace("\\", "/")[:120], 6000 if h.text else 3000)
        self.dirty = True

    def walkie_pop(self):
        """The card for what's being heard (or just was), as the group chat's lines are popped up: not on the
        intercom's own page, which has it all."""
        w = self.walkie
        return w.pop if w is not None and w.pop is not None and w.pop["msg"] and not self.walkie_page() else None

    def walkie_ease(self, on):
        """What's playing here, quieter while somebody's heard over it; and as it was after."""
        w, run = self.walkie, self.game
        if on == w.eased:
            return
        w.eased = on
        if run is not None and not getattr(run, "attract", False):
            run.send(f"volume {max(1, self.volume // 4) if on else self.volume}")
        self.duck(on)

    def walkie_free(self):
        """What's being heard can't have the sound card: what's on here has it. That's put by till it's over."""
        w, run, p = self.walkie, self.game, self.proc
        w.freed = True
        if self.voice.speaking:
            self.voice.stop()
        waited = (w.put_by or {}).get("video") is not None   # (a video that waited while you talked)
        if w.put_by is not None and not waited:
            return
        if self.air_game is not None:                  # (a phone's sound over a game: the phone's, silent a moment)
            self.air_game["player"].rest(True)
            w.put_by = {"player": self.air_game["player"]}
        elif run is not None:
            if not getattr(run, "attract", False):
                run.send("sound null")
                w.put_by = {"game": run}
        elif isinstance(p, PartyProc) and (self.party is not None or self.kind == "airplay"):   # (it stays in step,
            p.player.rest(True)                                                                 #  silent here)
            w.put_by = {"player": p.player}
        elif p is not None and not self.hold_music(talk=True, must=True):
            w.put_by = {"queue": self.queue, "qi": self.qi, "paused": self.paused and not waited,
                        "live": self.kind == "live",
                        "pos": max(self.pos or 0, 0)}   # (a video: from there again. Plex's knows for itself)
            self.stop()
            self.dirty = True

    def walkie_back(self):
        """...and on again."""
        w = self.walkie
        was, w.put_by = w.put_by, None
        if was.get("game") is not None:
            if was["game"] is self.game:
                place = self.game_sound[0] if self.game_sound else None
                self.game.send("sound " + (aplay_device(None, place) or "-"))
        elif was.get("player") is not None:
            was["player"].rest(False)
        elif was.get("video") is not None:
            if was["video"] is self.proc and was["waits"] and self.paused:
                self.cmd("pause")
                self.paused = False
            elif was["video"] is self.proc and not was["waits"]:
                self.cmd(f"pausing_keep volume {self.volume} 1")
        elif self.proc is None and self.game is None and self.active and 0 <= was["qi"] < len(was["queue"]):
            self.start_paused = was["paused"]          # (unless something else has started since)
            try:
                kind = was["queue"][was["qi"]]["kind"]
                self.play(was["queue"], was["qi"], start=0 if was["live"] else was["pos"] if kind == "video" else None,
                          show=False)
            finally:
                self.start_paused = False

    # -- each tick -----------------------------------------------------------------------------------------------------
    def walkie_tick(self, now):
        page, w = self.walkie_page(), self.walkie
        if w is None:
            if not page:
                return
            w = self.walkie_open()
        if page != w.page:
            w.page, w.looked = page, -1e9
            w.mark = w.down = w.send = None
            if not page and w.button is None:          # (left: what's being said is over, and the bot listens again)
                w.scrap = w.talk is not None and w.talk.message
                self.walkie_stop()
                self.walkie_hush()
        if page and now - w.looked >= WALKIE_LOOK:
            w.looked = now
            seen, had = (self.walkie_mic(), self.saves_peers()), w.mic_here is not None
            if seen != (w.mic_here, w.on):
                w.mic_here, w.on = seen
                if w.to is not None:                   # (the one picked, as it's called now, and where it is)
                    w.to = (found_on(w.to, w.on) or [w.to])[0]
                if w.send is not None and w.send["to"] is not None:
                    w.send["to"] = (found_on(w.send["to"], w.on) or [w.send["to"]])[0]
                self.dirty = True
                if had != (w.mic_here is not None):
                    self.listen_now(quiet=True)        # (the microphone's this page's, or the bot's)
        elif not page and w.mic_here is not None and w.mic is None:
            w.mic_here = None
            self.listen_now(quiet=True)
        if w.down is not None and now - w.down >= WALKIE_HOLD:   # (held on something that's been said: you talk)
            began, w.down = w.down, None
            self.walkie_talk(w.by, began)
            self.dirty = True
        if w.ask_at is not None and now >= w.ask_at and not w.scrap and w.talk is not None:
            w.ask_at = None                            # (its own button, held: the others hear it, from its first word)
            if not self.walkie_call(w.talk, self.walkie_who(None)[0]):
                w.scrap = True
                self.walkie_stop()
        self.walkie_said(w, now)
        self.walkie_card(w, now)
        if w.typed and not w.making and not self.walkie_going() and not self.voice.speaking:
            self.walkie_make(w.typed.popleft())        # (the bot's done talking, too: it's its voice)
        h = w.coming[0] if w.coming else None
        if h is not None and h.state == "done":
            self.walkie_heard(w, now)
        elif h is not None and h.busy and not h.go.is_set():
            self.walkie_free()
            h.go.set()
        if h is not None:
            h.volume = self.volume
        if not self.walkie_going():
            w.freed = False
            if w.put_by is not None:
                self.walkie_back()
            self.walkie_ease(False)
        elif w.freed:                                  # (the Sequencer: off the sound card for as long as it takes)
            self.board_quiet(WALKIE_QUIET)
        if w.pop is not None and w.pop["until"] is not None and now >= w.pop["until"]:
            w.pop = None
            self.dirty = True
        if page and self.walkie_going() and now - w.drawn_at >= WALKIE_DRAW:
            self.walkie_step = True                    # (its button's ring: flush draws it)

    def walkie_said(self, w, now):
        """What's said here: over, once the microphone's shut (a voice message goes to the others then); and gone, once
        they've all heard it."""
        t = w.talk
        if t is not None and t.over:
            silent = w.mic.silent()
            if silent:
                self.say_there("Nothing came from the microphone. Is it switched off, or turned down?", 6)
            if not t.message and t.starts:             # (some of them heard it: any in earshot of this one, or none)
                w.near[t.to[0] if t.to else None] = w.mic.near
            button, brush = w.button, w.scrap and not t.message
            w.talk = w.mic = w.button = w.ask_at = None
            w.held = ""
            if t.why:
                self.say_there(t.why, 5)
                print(f"intercom: {t.why}", flush=True)
            elif brush:
                self.say_there("Hold it down while you talk", 3)
            if t.message:
                brushed = t.secs() < WALKIE_SHORT
                sent = not (w.scrap or brushed or silent) and self.walkie_call(t, self.walkie_who(t.to)[0])
                if w.scrap or brushed and not t.why:
                    self.say_there("Not sent" if w.scrap else "Hold it down while you say your message" if button else
                                   "Hold X while you say it, or press it again after", 3)
            else:
                sent = t.secs() >= 0.3 and not brush
            if sent or not t.message:
                w.kept.append(t)
            if sent:
                self.walkie_line("", "", "", talk=t, sound=t.sound, rate=t.rate, to=t.to)
            self.walkie_next()                         # (said meanwhile on another)
            self.dirty = True
        for t in [t for t in w.kept if t.done(now)]:
            w.kept.remove(t)
            w.exchange.forget(t)
            for url in t.others:                       # (one that never came for it, or for the end of it)
                t.mark(url, "no", "It didn't come for it")
            self.dirty = self.dirty or w.page

    def walkie_card(self, w, now):
        """What's said here by a button of its own: a card at the foot of whatever page it is says who hears it, and for
        a moment after, who did. Over a game or a video (no card's drawn there), it's said as it begins, and after when
        somebody didn't hear it."""
        pop = w.pop
        t = pop.get("talk") if pop is not None else None
        if t is None:
            return
        talking = w.talk is t
        if not talking and not t.others:               # (only brushed, or it went wrong: that's been said)
            w.pop, self.dirty = None, True
            return
        words = self.walkie_card_words(t) if talking else self.walkie_under(t)
        if not talking and pop["until"] is None:
            pop["until"] = now + WALKIE_AFTER
        if self.proc_owns_screen():
            missed = not talking and any(o["state"] == "no" for o in t.others.values())
            say = (words if t.message else "Talking to everyone. Let go when you're done") \
                if talking and w.ask_at is None and not pop.get("began") else words if missed else ""
            pop["began"] = pop.get("began") or bool(say)
            if say and say != pop.get("said"):
                pop["said"] = say
                self.say_there(say)
        if pop["msg"] is None or pop["msg"]["text"] != words:
            w.n += 1
            pop["msg"] = {"id": f"walkie{w.n}", "kind": "walkie", "name": "Intercom", "text": words,
                          "to": "to everyone", "colour": ACCENT}
            self.dirty = True

    def walkie_card_words(self, t):
        """(...while you talk.)"""
        w, states = self.walkie, [o["state"] for o in t.others.values()]
        hear = [o["name"] for o in t.others.values() if o["state"] == "hearing"]
        if w.mic is not None and w.mic.silent():
            return "The microphone's silent"
        if t.message:
            return "Say your message. It's sent when you let go"
        if hear:
            return f"{names_said(hear)} {'hears' if len(hear) == 1 else 'hear'} you. Let go when you're done"
        return "Calling…" if w.ask_at is not None or "asked" in states or "queued" in states else self.walkie_under(t)

    def walkie_heard(self, w, now):
        """One of the others', heard to its end (or not: why, in the log); the next, if there is one."""
        h = w.coming.popleft()
        if h.again is None and h.why:
            print(f"intercom: {h.name} wasn't heard to the end ({h.why})", flush=True)
        if h.again is None and h.sound:
            if h.line is None:
                self.walkie_line(h.name, h.url, "", sound=h.sound, rate=h.rate, message=h.message,
                                 to=WALKIE_YOU if h.only else None)
            else:
                self.walkie_sound(h.line, h.sound, h.rate)
        if w.pop is not None and w.pop["heard"] is h:
            w.pop["until"] = now + WALKIE_CARD[bool(h.text)]
            if not h.text and not h.message:
                w.pop["msg"] = dict(w.pop["msg"], id=w.pop["msg"]["id"] + "over",
                                    text=("was talking" if h.sound else "wanted to talk") + " to you" * h.only)
        self.walkie_next()
        self.dirty = True

    def walkie_line(self, name, url, text, talk=None, sound=b"", rate=WALKIE_RATE, message=False, to=None):
        """A line of what's been said lately. name: whose ("": this one's; talk: how the others got on with it). to: the
        only one it's for ((address, name): one of your others, or WALKIE_YOU), or None: everyone."""
        w = self.walkie
        w.count += 1
        line = {"n": w.count, "name": name, "url": url, "text": text, "talk": talk, "t": time.time(), "sound": None,
                "rate": rate, "secs": 0.0, "bars": None, "message": message or (talk is not None and talk.message),
                "to": to}
        w.lines.append(line)
        w.last = w.count                               # (it shows, as long as the one that's picked out does as well)
        if w.mark is not None and all(ln is not w.mark for ln in w.lines):
            w.mark = w.lines[0]                        # (it was the oldest: gone)
        if sound:
            self.walkie_sound(line, sound, rate)
        self.dirty = self.dirty or self.walkie_page()
        return line

    def walkie_sound(self, line, sound, rate):
        """A line's sound, kept to be played again: with the older ones', as much as there's room for."""
        line.update(sound=bytes(sound), rate=rate, secs=len(sound) / 2 / rate, bars=sound_bars(sound))
        room = WALKIE_SOUNDS
        for ln in reversed(self.walkie.lines):
            room -= len(ln["sound"] or b"")
            if room < 0 and ln is not line:
                ln["sound"] = None
        self.dirty = self.dirty or self.walkie_page()

    def web_walkie_look(self):
        """(The web page's thread: it only reads.) Its Intercom page: who's on, and how they're getting on with the
        last thing said; what's been said lately; and what's going on now."""
        def hue(url):
            colour = self.peer_colour(url)
            return "#%02x%02x%02x" % tuple(colour) if colour else None
        w, on = self.walkie_open(), self.saves_peers()
        return {"on": [{"id": url, "name": name, "how": how, "bad": bad, "colour": hue(url)}
                       for url, name, how, bad in self.walkie_states(on)],
                "none": None if on else self.pilot_empty(),
                "now": self.walkie_now()[1] if self.walkie_going() or w.typed or w.making else "",
                "lines": [{"n": ln["n"], "mine": not ln["name"], "name": ln["name"], "text": ln["text"],
                           "to": ln["to"][1] if ln["to"] else "", "secs": round(ln["secs"]),
                           "sound": bool(ln["sound"]), "message": ln["message"],
                           "at": self.clock_text(time.localtime(ln["t"])), "colour": hue(ln["url"]),
                           "under": self.walkie_under(ln["talk"]) if ln["talk"] is not None else ""}
                          for ln in list(w.lines)]}

    def walkie_close(self):
        """(Pietato's stopping.) Nothing more said, or heard."""
        w = self.walkie
        if w is not None:
            self.walkie_stop()
            for h in list(w.coming):
                h.close("It's off now")
            w.exchange.close()

    # -- the page ------------------------------------------------------------------------------------------------------
    def walkie_now(self):
        """(What its button is doing, in a word; the words under it; how loud; whose colour)."""
        w = self.walkie_open()
        t, h = w.talk, w.coming[0] if w.coming else None
        to = t.to if t is not None else self.walkie_to()
        mine = self.peer_colour(to[0]) or ACCENT if to else ACCENT   # (for one of them: in its colour)
        if t is not None:
            states = [o["state"] for o in t.others.values()]
            words = ("The microphone's silent" if w.mic is not None and w.mic.silent() else
                     "Say your message" if t.message else
                     "Talk now" if "hearing" in states else
                     "Calling…" if w.ask_at is not None or "asked" in states or "queued" in states else
                     "Nobody hears you")
            return "talk", words, t.level, mine
        if w.send is not None:
            return "send", f"Send it to {to[1] if to else 'everyone'}", 0.0, mine
        if h is not None:
            words = (f"{h.name or 'You'}, again" if h.again is not None else
                     f"{h.name}'s message" if h.message or h.text else
                     f"{h.name} is talking" + " to you" * h.only)
            return "hear", words, h.level, self.peer_colour(h.url) or ACCENT
        if w.mark is not None and not w.mark["sound"]:
            return "again", "Nothing to play in it", 0.0, MUTED
        if w.mark is not None:
            return "again", "Press A to play it", 0.0, self.peer_colour(w.mark["url"]) or ACCENT
        if w.typed or w.making:
            return "make", "Getting it ready…", 0.0, ACCENT
        if self.walkie_nobody():
            return "off", f"{to[1]} isn't on" if w.on else "", 0.0, MUTED
        if w.mic_here:
            return "mic", f"Hold A to talk to {to[1]}" if to else "Hold A to talk live", 0.0, mine
        return "type", f"Press A and type to {to[1]}" if to else "Press A and type", 0.0, mine

    def walkie_nobody(self):
        """Nobody would hear it: none of the others is on, or not the one that's picked."""
        w, to = self.walkie_open(), self.walkie_to()
        return not (w.on if to is None else found_on(to, w.on))

    def walkie_hints(self):
        w = self.walkie_open()
        if w.mic is not None:
            message = w.talk is not None and w.talk.message
            key = w.button[1] if w.button is not None else w.held or ("x" if message else "a")
            return [(key.upper(), ("Let go to send it" if message else
                     "Let go when you're done") if w.held else "Send it" if message else "Done")] \
                + ([("B", "Don't send it")] if message else [])
        if w.send is not None:
            return [("▲▼", "Who hears it"), ("A", "Send it"), ("B", "Cancel")]
        replay, line = self.walkie_replay(), self.walkie_marked()
        live, nobody = bool(w.coming) and replay is None, self.walkie_nobody()
        say = [("A", "Talk live"), ("X", "Voice message"), ("Y", "Type")] if w.mic_here else [("A", "Type a message")]
        send = [("X", "Send again")] if line is not None and w.on and (line["sound"] or line["text"]) else []
        if send:
            say = [h for h in say if h[0] != "X"] + send
        if live:                                       # (somebody's talking: what you type can wait for them)
            say = [("Y" if w.mic_here else "A", "Type")]
        if w.mark is not None:                         # (on the right: A's for what's picked out there)
            play = [("A", "Play" if replay is None else "Stop")] if w.mark["sound"] and not live else []
            say = [] if nobody else [("Y", "Type")]
            return play + send + [("▲▼", "Messages")] + say + [("L R", "Tabs"), ("B", "Back")]
        again = [("◀▶", "Play again")] if not live and any(ln["sound"] for ln in list(w.lines)) else []
        picks = self.walkie_picks()
        updown = [("▲▼", "Who hears it" if picks else "Messages" if w.lines and not live else "Volume")]
        out = [] if nobody else say
        out += updown + again if w.coming or picks else again + ([] if nobody else updown)
        return out + [("L R", "Tabs"), ("B", "Back" if replay is None else "Stop")]

    def walkie_foot(self):
        """...as many of them as fit along the bottom, in fewer words before one of those that matter most is left
        out."""
        w = self.walkie
        must = ("A", "X", "◀▶", "B") + ("Y",) * (w.mark is None) + ("▲▼",) * bool(self.walkie_picks() or w.coming
                                                                                 or w.mark is not None)
        return self.hints_room(self.walkie_hints(), keep=must, short=WALKIE_WORDS)

    def walkie_states(self, on=None):
        """Each of the others that's on (or those given): (url, name, how it's getting on with the last thing said
        here, whether that's that it hasn't heard it). Sending one again: with that one (who's heard it already)."""
        w = self.walkie_open()
        t = w.talk or next((ln["talk"] for ln in reversed(w.lines) if ln["talk"] is not None
                            and time.time() - ln["t"] < 60), None)
        if w.send is not None:
            t = w.send["line"]["talk"]
        out = []
        for url, name in w.on if on is None else on:
            o = t.others.get(url) if t is not None else None
            words = {"asked": "calling…", "queued": "in a moment", "hearing": "hears you", "heard": "heard it",
                     "no": o["why"]}.get(o["state"], "") if o else ""
            out.append((url, name, words, bool(o) and o["state"] == "no"))
        return out

    def render_walkie(self, ring=False):
        """The page: its button, and who's on and who it's for, on a card on the left; what's been said lately, on the
        right (with more of it than there's room for: where in it this is, along the edge). ring: only the button's
        ring has changed (as loud as it is)."""
        from ..fine import Image, ImageDraw
        w, F = self.walkie_open(), self.fonts
        img, d = self.canvas()
        W, H = self.fb.w, self.fb.h
        if not ring:
            self.header(img, d)
        top, bottom = self.LIST_TOP + 4, H - self.FOOTER - 10
        cx0, cx1 = 16, 16 + int(max(196, min(340, W * 0.36)))
        d.rounded_rectangle((cx0, top, cx1, bottom), radius=18, fill=ROW)
        what, words, level, colour = self.walkie_now()
        r, air, ring_w = (50, 36, 26) if H >= 560 else (42, 25, 22)   # (six names under it at 640x480)
        cx, cy = (cx0 + cx1) // 2, top + r + air
        box = (cx - r - ring_w, cy - r - ring_w, cx + r + ring_w, cy + r + ring_w)
        w.drawn_at = time.monotonic()
        self.walkie_button(d, cx, cy, r, what, level, colour)
        if ring:
            self.fb.show_part(img, box)
            return
        self.tappable(box, "keys", "x" if w.talk is not None and w.talk.message else "a")
        y = cy + r + ring_w + 8
        for long, few in WALKIE_FEWER:                 # (rather than half a name)
            if d.textlength(words, font=F["small_b"]) > cx1 - cx0 - 20:
                words = words.replace(long, few)
        d.text((cx, y), self.fit(d, words, F["small_b"], cx1 - cx0 - 20), font=F["small_b"], fill=TEXT, anchor="mm")
        y += 19
        also, key = (), "x"                            # the other way to say something, in as many words as fit
        if what == "mic":
            also = "Hold X for a voice message", "Hold X for a message", "Hold X: message"
        elif w.mark is not None and w.send is None and w.mic_here and not self.walkie_nobody():
            also, key = ["Hold A to talk live", "Hold A: talk"], "b"
            if w.to is not None:
                also.insert(0, f"Hold A to talk to {w.to[1]}")
        if also:
            also = next((t for t in also if d.textlength(t, font=F["small"]) <= cx1 - cx0 - 16), also[-1])
            d.text((cx, y), also, font=F["small"], fill=BODY, anchor="mm")
            self.tappable((cx0, y - 11, cx1, y + 11), "keys", key)
        self.walkie_names(d, cx0, y + 17, cx1, bottom - 6)
        x0, x1 = cx1 + 14, W - 16
        ph = bottom - top - (44 if self.msg else 0)
        panel = Image.new("RGB", (x1 - x0, ph), BG)
        first, shown = self.walkie_lines(ImageDraw.Draw(panel), x1 - x0, ph, (x0, top))
        img.paste(panel, (x0, top))
        self.scrollbar(d, first, shown, len(w.lines), top + 4, top + ph - 4)
        self.footer(d, self.walkie_foot())
        self.fb.show(img)

    def walkie_names(self, d, x0, y0, x1, y1):
        """Who's on, and by each, how it's getting on with the last thing said here (why it hasn't heard it: under it).
        With more than one of them: everyone, too, and who it's for picked out, in its colour. More of them than there's
        room for: from as far down as that one shows."""
        w, F, rows = self.walkie, self.fonts, self.walkie_rows()
        how = {url: (words, bad) for url, _, words, bad in self.walkie_states()}
        tall = [42 if one and how.get(one[0], ("", False))[1] else 26 for one in rows]
        picks, room, to = None in rows, y1 - y0, self.walkie_to()
        at, first = rows.index(to) if to in rows else 0, 0
        while first < at and sum(tall[first:at + 1]) > room:
            first += 1
        k, y = first, y0
        while k < len(rows) and y + tall[k] <= y1:
            one, h, mid = rows[k], tall[k], y + 13
            url, name = one or ("", "Everyone")
            words, bad = how.get(url, ("", False))
            off = one is not None and one not in w.on
            if picks and k == at:                      # (fainter while ▲▼ aren't its, but the right's)
                hue = MUTED if off else self.peer_colour(url) or ACCENT
                much = 0.3 if w.mark is None or w.send is not None else 0.12
                d.rounded_rectangle((x0 + 8, y, x1 - 8, y + h - 1), radius=9,
                                    fill=tuple(int(a * much + b * (1 - much)) for a, b in zip(hue, ROW)))
            if one is None:                            # (three of them, together)
                hues = [self.peer_colour(u) or BODY for u, _ in w.on[:3]] + [BODY] * 3
                for (dx, dy), hue in zip(((-4.5, 3), (4.5, 3), (0, -4.5)), hues):
                    d.ellipse((x0 + 21 + dx - 3.5, mid + dy - 3.5, x0 + 21 + dx + 3.5, mid + dy + 3.5), fill=hue)
            elif off or not self.peer_dot(d, x0 + 21, mid, url, r=5):
                d.ellipse((x0 + 16, mid - 5, x0 + 26, mid + 5), outline=MUTED, width=2)
            right = "not on" if off else "" if bad else words
            rw = d.textlength(right, font=F["label"]) + 8 if right else 0
            d.text((x0 + 34, mid), self.fit(d, name, F["small_b"], x1 - x0 - 50 - rw), font=F["small_b"],
                   fill=BODY if off else TEXT, anchor="lm")
            if right:
                d.text((x1 - 16, mid), right, font=F["label"], fill=BODY, anchor="rm")
            if bad:
                d.text((x0 + 34, mid + 16), self.fit(d, words, F["label"], x1 - x0 - 50), font=F["label"], fill=BODY,
                       anchor="lm")
            if picks:
                self.tappable((x0, y, x1, y + h), "walkieto", url)
            k, y = k + 1, y + h
        if k - first < len(rows):                      # (where in them this is, along the card's edge)
            t = max(20, room * (k - first) / len(rows))
            y = y0 + (room - t) * first / max(1, len(rows) - (k - first))
            d.rounded_rectangle((x1 - 5, y, x1 - 2, y + t), radius=1, fill=MUTED)

    def walkie_button(self, d, cx, cy, r, what, level, colour):
        """Its big button: a ring round it as loud as it is, and in it a microphone (you talk), a loudspeaker
        (somebody's heard), a keyboard (you type), a ▶ (what's picked out on the right is played again) or a paper plane
        (it's sent again)."""
        on = what in ("talk", "hear")
        soft = tuple(int(a * 0.28 + b * 0.72) for a, b in zip(colour, ROW))
        if on:
            k = r + 6 + int(r * 0.36 * max(0.0, min(1.0, level)) ** 0.6)
            d.ellipse((cx - k, cy - k, cx + k, cy + k), fill=soft)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=colour if on else soft)
        ink = BG if on else colour
        if what == "hear":
            d.polygon([(cx - 22, cy - 8), (cx - 12, cy - 8), (cx + 2, cy - 21), (cx + 2, cy + 21), (cx - 12, cy + 8),
                       (cx - 22, cy + 8)], fill=ink)
            for k in (11, 21):
                d.arc((cx + 2 - k, cy - k, cx + 2 + k, cy + k), -48, 48, fill=ink, width=4)
        elif what == "again":
            d.polygon([(cx - 12, cy - 20), (cx + 21, cy), (cx - 12, cy + 20)], fill=ink)
        elif what == "send":
            d.polygon([(cx - 24, cy - 21), (cx + 27, cy), (cx - 24, cy + 21), (cx - 15, cy)], fill=ink)
            d.line((cx - 15, cy, cx + 5, cy), fill=soft, width=4)
        elif what in ("type", "make"):
            d.rounded_rectangle((cx - 28, cy - 17, cx + 28, cy + 17), radius=7, outline=ink, width=4)
            for row, n in ((-7, 5), (1, 5)):
                for i in range(n):
                    x = cx - 18 + i * 9
                    d.rectangle((x - 1.5, cy + row - 1.5, x + 1.5, cy + row + 1.5), fill=ink)
            d.rectangle((cx - 12, cy + 7.5, cx + 12, cy + 10.5), fill=ink)
        else:
            d.rounded_rectangle((cx - 10, cy - 28, cx + 10, cy + 8), radius=10, fill=ink)
            d.arc((cx - 19, cy - 20, cx + 19, cy + 16), 10, 170, fill=ink, width=4)
            d.line((cx, cy + 16, cx, cy + 27), fill=ink, width=4)
            d.line((cx - 10, cy + 27, cx + 10, cy + 27), fill=ink, width=4)

    def walkie_lines(self, pd, pw, ph, at):
        """What's been said lately, the newest at the bottom: this one's on the right, with who heard it under it; the
        others' on the left, in their colours; and who it was for, when that was one of them. Typed: its words. Said:
        how long, and how loud all through. One that can be played again has a ▶ by its time (tapped, it is); the one
        that's being, or that's picked out, a line round it: scrolled as far as it takes for that one to show. at:
        where on the page it goes. Which of them is the first that shows, and how many do."""
        F, w, again = self.fonts, self.walkie, self.walkie_replay()
        if not w.lines:
            big, small = "Nothing said yet", "Type something, and the bot's voice says it on your others"
            if not w.on:
                big, small = self.pilot_empty()
            elif w.mic_here:
                small = "Talk live, leave a voice message, or type one for the bot's voice to read"
            y = ph / 2 - 30
            for font, fill, step, rows in ((F["big"], TEXT, 28, self.wrap(pd, big, F["big"], pw - 12, 3)),
                                           (F["small"], MUTED, 21, self.wrap(pd, small, F["small"], pw - 24, 4))):
                for row in rows:
                    pd.text((pw / 2, y), row, font=font, fill=fill, anchor="mm")
                    y += step
                y += 6
            return 0, 0
        lines, most, looks = list(w.lines), int(pw * 0.86), {}

        def look(k):
            """(One's words, as they fit; what's under it; how high it is with that, and how high without.)"""
            if k not in looks:
                ln = lines[k]
                rows = self.wrap(pd, ln["text"], F["chat"], most - 28, lines=5) if ln["text"] else []
                under = self.walkie_under(ln["talk"]) if ln["talk"] is not None else ""
                bh = 34 + (24 * len(rows) if rows else 28)
                looks[k] = rows, under, bh + (20 if under else 0), bh
            return looks[k]
        last, mark = len(lines) - 1, w.mark or again
        at_mark = next((k for k, ln in enumerate(lines) if ln is mark), None)
        if at_mark is not None:
            last = max(at_mark, next((k for k, ln in enumerate(lines) if ln["n"] == w.last), last))
            while last > at_mark and sum(look(k)[2] + 12 for k in range(at_mark, last + 1)) - 12 > ph:
                last -= 1
        w.last = lines[last]["n"]
        y, first = ph, last
        for k in range(last, -1, -1):
            ln, (rows, under, high, bh) = lines[k], look(k)
            y -= high
            if y < 0 and y + bh < 30:
                break
            if y >= 0:
                first = k
            mine = not ln["name"]
            when = self.clock_text(time.localtime(ln["t"]))
            label = ("You" if mine else ln["name"]) + (" to " + ln["to"][1] if ln["to"] else "")
            tw = pd.textlength(when, font=F["label"])
            lw = pd.textlength(label, font=F["small_b"]) + 12 + tw + (14 if ln["sound"] else 0)
            bw = int(min(most, 29 + max([pd.textlength(r, font=F["chat"]) for r in rows]
                                        + [lw, 0 if rows else WALKIE_BARS * 5 + 52])))
            x0 = pw - bw if mine else 0
            colour = ACCENT if mine else self.peer_colour(ln["url"]) or ACCENT
            fill = tuple(int(a * 0.32 + b * 0.68) for a, b in zip(ACCENT, ROW)) if mine else ROW
            on = ln is again
            pd.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=14, fill=fill,
                                 outline=colour if on or ln is mark else None, width=3)
            if ln["sound"]:
                self.tappable((at[0] + x0, at[1] + y, at[0] + x0 + bw, at[1] + y + bh), "walkie", ln["n"])
            pd.text((x0 + 14, y + 17), self.fit(pd, label, F["small_b"], bw - 28), font=F["small_b"],
                    fill=BODY if mine else colour, anchor="lm")
            if lw <= bw - 28:
                pd.text((x0 + bw - 14, y + 17), when, font=F["label"], fill=MUTED, anchor="rm")
                if ln["sound"]:
                    x = x0 + bw - 14 - tw - 13
                    pd.polygon([(x, y + 12.5), (x + 7, y + 17), (x, y + 21.5)], fill=colour if on else MUTED)
            for j, row in enumerate(rows):
                pd.text((x0 + 14, y + 39 + 24 * j), row, font=F["chat"], fill=TEXT, anchor="lm")
            if not rows:
                for j, v in enumerate(ln["bars"] or [0.0] * WALKIE_BARS):
                    half = 1 + 10 * v
                    x = x0 + 15 + j * 5
                    pd.rectangle((x, y + 43 - half, x + 2, y + 43 + half), fill=colour)
                secs = int(round(ln["secs"]))
                pd.text((x0 + 22 + WALKIE_BARS * 5, y + 43), f"{secs // 60}:{secs % 60:02d}", font=F["small"],
                        fill=TEXT, anchor="lm")
            if under:
                pd.text((pw - 4, y + bh + 11), self.fit(pd, under, F["label"], pw - 8), font=F["label"], fill=MUTED,
                        anchor="rm")
            y -= 12
        return first, last - first + 1

    @staticmethod
    def walkie_under(talk):
        """How your others got on with something said here, in a line."""
        if not talk.others:
            return f"{talk.to[1]} wasn't on" if talk.to else "None of your others was on"
        names = {}
        for o in talk.others.values():
            names.setdefault("no" if o["state"] == "no" else "heard" if o["state"] == "heard" else "yet",
                             []).append(o["name"])
        if names.get("yet"):
            return f"On its way to {names_said(names['yet'])}"
        if names.get("no"):
            why = next(o["why"] for o in talk.others.values() if o["state"] == "no")
            return f"Not heard by {names_said(names['no'])}" + (f": {why[:1].lower()}{why[1:]}" if why else "")
        return f"Heard by {names_said(names.get('heard', []))}" if names.get("heard") else ""
