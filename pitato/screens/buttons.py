"""Settings > Buttons: a handheld's buttons that are nothing of Pietato's (handheld.py's EXTRAS: a TrimUI Brick Pro's
Home button on its left side, its two Fn buttons, and its sticks pressed in), and what you've picked for each: a word
of EXTRA_DOES, or an app that it opens ("open:Weather"). There with ◀▶, or A for the whole list; on the web page's
Settings too. Only on a machine that has such buttons.

They do it wherever you are: on any page, in a game, over a video, or with the screen off (which stays off, but for
what's there to be seen). In a game, what would leave the game isn't done. One held to talk is the intercom's
(screens/walkie.py): everyone hears you till it's let go of."""
from .. import handheld
from ..library import app_names, LISTEN_KINDS, RENAMED, SCREEN_KINDS

EXTRA_PAGE = "buttons"           # its page, in Settings
EXTRA_LIST = "button_does"       # ...and the list of what one can do
EXTRA_KEY = "button_"            # each one's setting: this, and its word
EXTRA_DOES = [("none", "Nothing"), ("talk", "Hold to talk to everyone"), ("message", "Hold to send a voice message"),
              ("pause", "Play or pause"), ("next", "Next song"), ("prev", "Previous song"), ("mute", "Mute"),
              ("rest", "Screen off"), ("lights", "House lights on or off"), ("tv", "TV on or off"),
              ("song", "Random song"), ("game", "Last game played"), ("home", "Home screen")]
EXTRA_HOLDS = ("talk", "message")   # held, not just pressed
EXTRA_LEAVES = ("song", "game", "home")   # what isn't done in a game (nor is opening an app)
EXTRA_AFTER = "rest"             # a machine's own go after this one in the list
EXTRA_OWN = []                   # what a machine can do besides (a TrimUI Brick Pro's lights: its own start puts them
                                 # here): (a word, what it's called, what does it: given Media)


class ButtonsScreen:
    """What a handheld's own buttons do, and their page in Settings."""
    extra_loud = 0                                     # how loud it was before it was muted by one
    extra_picks = ""                                   # the one (its setting) whose list is up

    # -- what there is -------------------------------------------------------------------------------------------------
    def extra_buttons(self):
        """The buttons: [(their word, what they're called, what they do till you've picked something)]."""
        seen, out = set(), []
        for buttons in handheld.EXTRAS.values():
            for _, word, name, usual in buttons:
                if word not in seen:
                    seen.add(word)
                    out.append((word, name, usual))
        return out

    def extra_all(self):
        """Everything one can do: [(its word, what it's called)], the apps last."""
        out = []
        for word, name in EXTRA_DOES:
            out.append((word, name))
            if word == EXTRA_AFTER:
                out += [(own, label) for own, label, _ in EXTRA_OWN]
        return out + [("open:" + name, "Open " + name) for name in app_names()]

    def extra_does(self, word):
        """What a button's picked to do."""
        do, words = self.setting(EXTRA_KEY + word), [w for w, _ in self.extra_all()]
        if isinstance(do, str) and do.startswith("open:") and do[5:] in RENAMED:
            do = "open:" + RENAMED[do[5:]]
        if do in words:
            return do
        usual = next((u for w, _, u in self.extra_buttons() if w == word), "none")
        return usual if do is None and usual in words else "none"   # (picked, and gone since: nothing)

    def extra_label(self, key):
        """What a button's picked to do, in words (key: its setting)."""
        return dict(self.extra_all()).get(self.extra_does(key[len(EXTRA_KEY):]), "Nothing")

    # -- pressed -------------------------------------------------------------------------------------------------------
    def extra_button(self, word, down):
        """One of them pressed (down), or let go of."""
        if not down:
            do = self.extra_held.pop(word, None)
            if do in EXTRA_HOLDS:
                self.walkie_hold(False, (word, ""))
            return
        if not self.active or self.view == "update" or self.learn:
            return
        do = self.extra_does(word)
        self.extra_held[word] = do
        if do == "none":
            return
        if self.attract_on():                          # (left alone, the Bot doing something: you're back)
            self.attract_stop()
        try:
            if do in EXTRA_HOLDS:
                name = next(n for w, n, _ in self.extra_buttons() if w == word)
                self.walkie_hold(True, (word, name.split(" (")[0]), message=do == "message")
            else:
                self.extra_do(do)
        except Exception as ex:                        # (never the main loop's end)
            print(f"buttons: {do}: {ex!r}", flush=True)
            self.say_there("That button's thing didn't work")

    def extra_let_go(self):
        """(The controller's gone.) What was held of them, let go of."""
        for word in list(self.extra_held):
            self.extra_button(word, False)

    def extra_do(self, do):
        gaming = self.game is not None and not getattr(self.game, "attract", False)
        if gaming and (do in EXTRA_LEAVES or do.startswith("open:")):
            self.say_there("Not in a game. HOME has the game's menu")
            return
        seen = gaming or self.proc is not None and self.kind in SCREEN_KINDS
        if self.resting and (do == "rest" or seen and do in ("pause", "next", "prev")):   # (off already, or there's
            self.stir()                                # a game or a video waiting under it: on again)
            return
        if not self.resting:
            self.stir()
        own = next((fn for word, _, fn in EXTRA_OWN if word == do), None)
        if own is not None:
            own(self)
        elif do == "pause":
            self.extra_pause(gaming)
        elif do in ("next", "prev"):
            self.extra_skip(1 if do == "next" else -1, gaming)
        elif do == "mute":
            self.extra_mute()
        elif do == "rest":
            self.rest_ask()
        elif do == "lights":
            self.konami_lights()
        elif do == "tv":
            self.konami_tv()
        elif do == "song":
            self.konami_song()
        else:                                          # (something that's to be seen)
            self.stir()
            if not self.web_ready():
                return
            if do == "home":
                self.go_home()
            elif do == "game":
                self.konami_game()
            elif self.web_tab(do[len("open:"):]) is None:
                self.toast(f"There's no {do[len('open:'):]} here", 3)
        self.dirty = True

    def extra_pause(self, gaming):
        """What's playing paused, or played on; a game, too (its menu: back to it from there)."""
        if gaming:
            self.game_home()
        elif not self.proc:
            self.say_there("Nothing's playing", 2)
        else:
            self.web_player("pause")
            if self.kind in LISTEN_KINDS and self.view != "now":
                self.say_there("Paused" if self.paused else "Playing", 1.5)

    def extra_skip(self, d, gaming):
        """The next song (or station, or video), or the one before: you stay on the page you're on."""
        if gaming or not self.proc:
            self.say_there("Nothing's playing", 2)
        elif self.kind in SCREEN_KINDS or self.kind == "airplay" or self.view == "now":
            self.web_player("next" if d > 0 else "prev")
        else:
            i = self.next_index(d)
            if i is None:
                self.say_there("That's the last one" if d > 0 else "That's the first one", 2)
                return
            self.play(self.queue, i, show=False)
            title = (self.cur or {}).get("title") if self.proc else ""
            if title and self.view != "home":          # (the home screen says so by itself)
                self.say_there(title)

    def extra_mute(self):
        """Silent, or as loud as it was before."""
        if self.volume > 0:
            self.extra_loud, by = self.volume, -self.volume
        else:
            by = self.extra_loud or 50
        if not self.set_volume(by, show=True):         # (a game says so itself)
            self.say_there("Muted" if by < 0 else f"Volume {self.volume}", 2)

    # -- their page ----------------------------------------------------------------------------------------------------
    def extra_rows(self):
        """Settings > Buttons' rows: each button, and all it can do."""
        does = [w for w, _ in self.extra_all()]
        return [(EXTRA_KEY + word, name, does) for word, name, _ in self.extra_buttons()]

    def extra_value(self):
        """Its row on Settings' first page: how many of them do something."""
        n = [self.extra_does(w) for w, _, _ in self.extra_buttons()]
        return f"{sum(do != 'none' for do in n)} of {len(n)} used"

    def extra_pick_open(self, key):
        """A on one of them: the list of what it can do, on what it does now."""
        self.extra_picks, self.set_page = key, EXTRA_LIST
        self.set_sel = [w for w, _ in self.extra_all()].index(self.extra_does(key[len(EXTRA_KEY):]))

    def extra_pick_rows(self):
        return [("does", label, word) for word, label in self.extra_all()]

    def press_extra_pick(self, name, repeat, do):
        """The list: A picks one, B doesn't. Back to the buttons, on that one's row."""
        if name in ("a", "b") and not repeat:
            if name == "a":
                self.settings_pick(self.extra_picks, do)
            keys = [k for k, _, _ in self.extra_rows()]
            self.set_page = EXTRA_PAGE
            self.set_sel = keys.index(self.extra_picks) if self.extra_picks in keys else 0
        self.dirty = True

    def web_extra_rows(self):
        """(The web page's Settings.) Each of them, with all it can do to pick from."""
        names = dict(self.extra_all())
        return [{"key": key, "label": label, "kind": "choice", "value": self.extra_does(key[len(EXTRA_KEY):]),
                 "choices": does, "names": names, "list": True} for key, label, does in self.extra_rows()]
