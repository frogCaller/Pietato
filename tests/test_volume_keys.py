"""The volume, changed while a game plays. A game has the speaker to itself and makes its own sound, so it has to be
told how loud: its menu's Volume row told it, and nothing else did (a handheld's volume keys, the web page's Volume
and the Bot told to turn it up changed Pietato's volume and left the game as loud as it was). Now any change tells
the game too. A volume key of the machine's own (a TrimUI Brick Pro's) has the game say the volume over its own
picture for a moment, as Pietato's own notices aren't on the screen while a game is; in the game's menu, the Volume
row has it; a game playing by itself (attract mode's, which has no sound) is left alone; and with no game, it's said
here as it was. Then the Brick's own lines for its volume keys (its setup.sh's helper): they go through that, in a
game too, and a Pietato from before it gets what it got."""
import ast, os, shutil, sys
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
ROOT = os.environ.get("PITATO_ROOT", ROOT)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import pietato_all as g
S = SP + "/tvolkeys"
shutil.rmtree(S, ignore_errors=True); os.makedirs(S + "/home/u")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.home_dir = lambda: S + "/home/u"
g.wifi_quality = lambda: 62.0
g.cpu_temp = lambda: 48.0
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


class FB:
    w, h, same = 640, 480, True

    def show(self, img):
        self.last = img.copy()

    def show_part(self, img, box):
        self.last = img.copy()

    def close(self):
        pass


class Run:
    """A game's process, as media mode has it: what it's sent."""
    state, ended, attract, disc, cheevos = "on", False, False, (0, 1), None

    def __init__(self):
        self.sent, self.game = [], {"path": S + "/home/u/Games/a.gba", "title": "A game", "system": "gba"}

    def send(self, line):
        self.sent.append(line)
        return not self.ended


class Proc:
    """A player (mplayer), as media mode has it."""
    def poll(self):
        return None


m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
told = []
m.cmd = told.append                                    # (what the player's told)
has = hasattr(m, "volume_key") and hasattr(m, "game_volume")
check("media mode has a volume key's own way in (volume_key), and a word for a game that's playing (game_volume)", has)
if not has:
    print("FAILED 1")
    sys.exit(1)

# ---- no game: as it was -------------------------------------------------------------------------------------------
m.volume, m.msg = 80, None
m.volume_key(g.VOLUME_STEP)
check(f"a volume key with nothing playing: the volume up a step ({m.volume}), and said here ({m.msg!r})",
      m.volume == 85 and m.msg == "Volume 85")
m.proc, m.muted, m.msg = Proc(), False, None
del told[:]
m.set_volume(-g.VOLUME_STEP)
check(f"music or a video playing: its player's told, as ever ({told})", told == ["pausing_keep volume 80 1"])
m.proc = None

# ---- a game on the screen -----------------------------------------------------------------------------------------
run = Run()
m.game, m.view, m.msg = run, "game", None
m.set_volume(g.VOLUME_STEP)
check(f"a game playing, and the volume changed from elsewhere (the web page's Volume, the Bot): the game's told how "
      f"loud ({run.sent})", m.volume == 85 and run.sent == ["volume 85"])
del run.sent[:]
got = m.web_player("louder")
check(f"...the web page's own Volume, for one: {got}, and the game's told ({run.sent})",
      got == {"ok": True, "volume": 90} and run.sent == ["volume 90"])
del run.sent[:]
m.volume_key(g.VOLUME_STEP)
check(f"a volume key while the game's on the screen: the game's told, once, and to say it over its own picture "
      f"({run.sent}); no notice of Pietato's own, which wouldn't be seen ({m.msg!r})",
      m.volume == 95 and run.sent == ["volume 95 show"] and m.msg is None)
del run.sent[:]
for _ in range(3):
    m.volume_key(g.VOLUME_STEP)
check(f"...as loud as it goes, and no louder ({m.volume}: {run.sent[-1:]})",
      m.volume == 100 and run.sent[-1:] == ["volume 100 show"])
for _ in range(25):
    m.volume_key(-g.VOLUME_STEP)
check(f"...and down to nothing ({m.volume}: {run.sent[-1:]})", m.volume == 0 and run.sent[-1:] == ["volume 0 show"])
m.volume = 60

# ---- its menu up --------------------------------------------------------------------------------------------------
m.view, m.msg = "gamemenu", None
del run.sent[:]
m.volume_key(g.VOLUME_STEP)
check(f"the game's menu up: the game's told how loud, with nothing to say over its picture ({run.sent[-1:]}): the "
      f"menu's Volume row has it ({m.game_value('volume')})",
      run.sent[-1:] == ["volume 65"] and m.game_value("volume") == "65%" and m.msg is None)
del run.sent[:]
m.game_change("volume", 1)
check(f"...and that row's own ◀▶, as ever ({run.sent}, {m.game_value('volume')})",
      run.sent == ["volume 75"] and m.game_value("volume") == "75%")

# ---- a game playing by itself (attract mode's: no sound) ----------------------------------------------------------
m.view, m.msg = "game", None
run.attract = True
del run.sent[:]
m.volume_key(g.VOLUME_STEP)
check(f"a game playing by itself, which has no sound: not told ({run.sent}); said here ({m.msg!r})",
      run.sent == [] and m.volume == 80 and m.msg == "Volume 80")
run.attract = False

# ---- a game that's ended meanwhile --------------------------------------------------------------------------------
run.ended, m.msg = True, None
m.volume_key(g.VOLUME_STEP)
check(f"a game that's just ended: said here ({m.msg!r})", m.msg == "Volume 85")
m.game = None

# ---- a TrimUI Brick Pro's volume keys: its helper's own lines -----------------------------------------------------
setup = open(ROOT + "/trimui-brick-pro/setup.sh").read()
helper = setup[setup.index("<<'BRICK'\n") + 10:]
tree = ast.parse(helper[:helper.index("\nBRICK\n") + 1])
defs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
check("the Brick's helper has its volume keys' lines (pad_events), and they go through a way of their own "
      "(volume_key)", "pad_events" in defs and "volume_key" in defs)
if "pad_events" in defs and "volume_key" in defs:
    from evdev import ecodes as e
    passed, logged = [], []
    ns = {"e": e, "the_media": [m], "VOLUME_STEP": g.VOLUME_STEP, "pad_translate": lambda self, ev: passed.append(ev),
          "print": lambda *a, **k: logged.append(a)}
    exec(compile(ast.Module(body=[defs["volume_key"], defs["pad_events"]], type_ignores=[]), "brick.py", "exec"), ns)

    class Ev:
        def __init__(self, code, value=1, kind=None):
            self.type, self.code, self.value = e.EV_KEY if kind is None else kind, code, value

    run = Run()
    m.game, m.view, m.volume, m.msg = run, "game", 50, None
    out = [ns["pad_events"](None, Ev(e.KEY_VOLUMEUP)), ns["pad_events"](None, Ev(e.KEY_VOLUMEUP, 0)),
           ns["pad_events"](None, Ev(e.KEY_VOLUMEUP, 2)), ns["pad_events"](None, Ev(e.KEY_VOLUMEDOWN))]
    check(f"its volume keys in a game: up, held, and down change the volume and the game's told each time, to say it "
          f"too ({run.sent}); let go: nothing; no button of Pietato's comes of them ({out})",
          run.sent == ["volume 55 show", "volume 60 show", "volume 55 show"]
          and out == [[], [], [], []] and passed == [] and m.msg is None)
    m.game, m.msg = None, None
    ns["pad_events"](None, Ev(e.KEY_VOLUMEUP))
    check(f"...with no game: said here, as before ({m.msg!r})", m.volume == 60 and m.msg == "Volume 60")
    other = Ev(e.BTN_SOUTH)
    ns["pad_events"](None, other)
    check("...any other button: Pietato's, as it comes", passed == [other])

    class Old:
        """A Pietato from before volume_key."""
        volume, said = 30, None

        def set_volume(self, d):
            self.volume += d

        def toast(self, words, secs):
            self.said = (words, secs)

    old = Old()
    ns["the_media"][:] = [old]
    ns["pad_events"](None, Ev(e.KEY_VOLUMEDOWN))
    check(f"...on a Pietato from before this: its volume, and said, as it was ({old.volume}, {old.said})",
          old.volume == 25 and old.said == ("Volume 25", 1.5))

    class Broken(Old):
        def set_volume(self, d):
            raise RuntimeError("no")

    ns["the_media"][:] = [Broken()]
    out = ns["pad_events"](None, Ev(e.KEY_VOLUMEUP))
    check(f"...and whatever goes wrong there is said in its log, never the end of Pietato ({len(logged)} line)",
          out == [] and len(logged) == 1 and "volume keys" in str(logged[0]))
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
