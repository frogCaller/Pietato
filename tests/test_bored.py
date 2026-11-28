"""The Bot, left alone (screens/attract.py; test_attract has its games): left on the home screen for two minutes with
nothing going on (not on a list, not with music playing), its face comes up on the whole screen, awake and looking
round the room, with nothing else on it; any button goes back to the home screen. On its battery that's all it does
(the screen rests after, and it's over). Plugged in, a minute of its face, then something to do, each once a round, in
any order: the Band (on its own: none of your others is asked), the Sequencer (your tune, playing, changed a little
every so often, and put back as it was after), a party (your songs on Now playing; your others asked to play along
only if they're left alone too: one that's being used says no), one of Linux's own (those installed); then a game;
then its face again. Each with a line of its own on the screen at once, then its model's words (asked by itself: never
kept in the conversation), out loud too. A or START: what it's showing is yours, as it is; any other button: back to
the home screen, what it was doing over. Something else on the screen: it's left as it is. No Attract mode, any
more: not in Settings, nor on the web page's."""
import os, shutil, sys, threading, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
from PIL import ImageDraw

S = SP + "/t_bored"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
for d in ("Music", "Videos", "Pictures", "Documents", "Games/Saves", "Games/nes"):
    os.makedirs(f"{HOME}/{d}")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


open(f"{HOME}/Games/nes/Contra (USA).nes", "wb").write(b"\0" * 64)
for k in range(3):
    open(f"{HOME}/Music/song{k}.mp3", "wb").write(b"\0" * 64)
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.FRIEND_LOG = S + "/friend.json"; g.FRIEND_PICS = S + "/bot-pictures"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)
for t in g.LIBRARY:
    if "dirs" in t:
        t["dirs"] = [x.replace("/home/*", HOME) for x in t["dirs"]]
real_run = g.subprocess.run
g.subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
                                         if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) in
                                         {"chvt", "fgconsole", "setterm", "amixer", "iw", "iwgetid", "nmcli",
                                          "vcgencmd", "hostname"} else real_run(cmd, *a, **k))
g.find_core = lambda key: f"/fake/{key}_libretro.so"
g.bios_missing = lambda core, game=None: ""
g.built_for_other_pi = lambda core: False
g.playable = lambda key: True
sent = []
g.GameRun.start = lambda self, core, **kw: setattr(self, "state", "on")
g.GameRun.quit = lambda self, timeout=0: setattr(self, "ended", True)
g.GameRun.send = lambda self, line: sent.append(line) or True
g.GameRun.pause = lambda self: True

# ---- its model: a pretend Ollama, what it was asked -----------------------------------------------------------------
asked = []


def ollama(server, model, system, prompt, images=None, timeout=0):
    asked.append(prompt.rsplit("\n\n", 1)[-1])
    return "What a sight, " + str(len(asked)) + "."


g.ollama_generate = ollama
import pitato.screens.attract as AM
import pitato.screens.band as BS
import pitato.screens.party as PS
import pitato.sequencer as SQ
AM.BORED_TALK = (0, 24)                              # (it talks, whatever the time the test runs at)
INSTALLED = ["cmatrix", "htop"]                      # (Linux's own that are here: the rest aren't)
AM.prog_path = lambda name: "/usr/bin/" + name if name in INSTALLED else None


class Quiet:                                          # (a clock or a relay for your others: nothing, here)
    def __init__(self, *a, **k):
        self.closed = False

    def close(self):
        self.closed = True


BS.ClockServer = Quiet
PS.ClockServer = PS.RelayServer = Quiet


class FB:
    w, h = 640, 480
    last = None
    frames = 0
    def show(self, img): FB.last = img.copy(); FB.frames += 1
    def show_part(self, img, box): FB.last = img.copy(); FB.frames += 1
    def invalidate(self): pass
    def close(self): pass


texts = []
real_text = ImageDraw.ImageDraw.text
ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: (texts.append(str(text)), real_text(self, xy, text, *a, **k))[1]

m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
m.set_setting("battery", "Off")                       # (plugged in)
BOT = m.friend_files()[0]
open(BOT, "w").write("server = 10.0.0.20\nmodel = some-model\n")   # (Settings > Bot: its computer, its model)
m.friend.load(m.friend_files())
log_before = len(m.friend.log)
said = []
m.bot_voice = lambda: "en_US-amy-low"
m.bot_speaks = lambda: True
m.say_aloud = lambda text=None: (said.append(text), (True, ""))[1]
m.band_start = lambda now: None                       # (the Band's player, and the Sequencer's: none, here)
m.board_start = lambda now: None


class Toy:                                            # (one of Linux's own, pretended: on till it's stopped)
    def __init__(self, name):
        self.name, self.code = name, None

    def poll(self):
        return self.code


started, stopped = [], []


def toy_start(name):
    m.prog, m.prog_name = Toy(name), name
    started.append(name)


def toy_stop():
    p, m.prog, m.prog_name = m.prog, None, None
    if p is not None:
        stopped.append(p.name)
        m.dirty = True


m.prog_start, m.prog_stop = toy_start, toy_stop


class Song:                                           # (your songs, pretended: playing till they're stopped)
    player = type("Player", (), {"stop_at": None})()

    def poll(self):
        return None


played, stops, parties = [], [], []


def play(queue, i, start=None, show=True, note=None):
    m.queue, m.qi, m.cur, m.kind, m.proc = queue, i, queue[i], "audio", Song()
    played.append(queue[i]["title"])
    if show:
        m.view = "now"
    m.dirty = True


def stop():
    if m.proc is not None:
        stops.append(m.cur["title"])
    m.proc, m.cur = None, None


m.play, m.stop = play, stop
OTHERS = [("http://10.0.0.21:8080", "kitchen")]
m.saves_peers = lambda addr=None: [] if addr is not None else list(OTHERS)


def party_start(bored=False):
    parties.append(bored)
    m.party = {"lead": True, "bored": bored, "members": {OTHERS[0][0]: OTHERS[0][1]}, "token": "p" * 22}


def party_end(say=False, play_on=True):
    p, m.party = m.party, None
    parties.append(("over", play_on, p is not None))


m.party_start, m.party_end = party_start, party_end
picks = []
want = ["band"]


def pick(things):
    """(Its choice, made here: the one this test wants next, by its kind or its name.)"""
    picks.append(list(things))
    return next((t for t in things if want[0] in t), things[0])


m.bored_pick = pick


def idle(secs=AM.BORED_AFTER + 1):
    m.stirred = time.monotonic() - secs


def settle(secs=3.0):
    """Its model's words (asked on a thread of their own) in, and put up on media mode's thread."""
    end = time.monotonic() + secs
    while time.monotonic() < end and any(t.name == "friend-comment" for t in threading.enumerate()):
        time.sleep(0.02)
    for _ in range(3):
        m.tick()


def drawn():
    texts.clear()
    m.dirty = True
    m.flush()
    return " ".join(texts)


def later(secs):
    m.attract["since"] -= secs


# ---- not yet --------------------------------------------------------------------------------------------------------
m.go_home()
idle(60)
m.tick()
check("a minute on the home screen: nothing yet", m.attract is None and m.view == "home")
mi = next(k for k, t in enumerate(g.LIBRARY) if t["name"] == "Music")
m.open_app(mi)
idle()
m.tick()
check("two minutes on a list (Music): nothing (only the home screen)", m.attract is None and m.view == "list")
m.go_home()
m.proc = Song()
idle()
m.tick()
check("two minutes on the home screen with music playing: nothing", m.attract is None)
m.proc = None

# ---- its face --------------------------------------------------------------------------------------------------------
was_ready = m.friend.ready
m.friend.ready = lambda: False                        # (not set up: it's awake all the same)
idle()
m.tick()
a = m.attract
page = drawn()
px = FB.last.convert("RGB")
back = px.getpixel((4, 4))
middle = [px.getpixel((x, y)) for x in range(200, 440, 8) for y in range(140, 340, 8)]
check(f"two minutes on the home screen, nothing going on: its face, on the whole screen ({a and a['kind']}, "
      f"{m.view}), and nothing else on it ({page!r})", a is not None and a["kind"] == "face" and m.view == "bored"
      and page == "" and any(p != back for p in middle) and px.getpixel((636, 476)) == back)
FB.last.save(SP + "/bored_face.png")
check(f"...awake ({m.face_look()}), and looking round the room ({m.face_way() is not None})",
      m.face_look() == "idle" and m.face_way() is not None and m.on_face_only())
m.friend.ready = was_ready
frames = FB.frames
m.face_next = 0.0
m.tick()
m.flush()
check(f"...a frame at a time, as it moves ({FB.frames - frames} drawn)", FB.frames > frames)
m.tick()
check("...not yet anything else (its minute's not up)", m.attract["kind"] == "face" and not picks)
m.press("down")
check(f"any button: back to the home screen ({m.view}), and the wait starts again", m.attract is None
      and m.view == "home" and time.monotonic() - m.stirred < 1)
idle()
m.tick()
m.press("a")
check("...A, on its face, too", m.attract is None and m.view == "home")

# ---- on its battery: just its face -----------------------------------------------------------------------------------
m.set_setting("battery", "On")
idle()
m.tick()
later(AM.BORED_FACE + 1)
m.tick()
check(f"on its battery (the battery saver on): its face, and nothing after ({m.attract and m.attract['kind']})",
      m.attract is not None and m.attract["kind"] == "face" and not picks and m.prog is None and m.game is None)
m.stirred = time.monotonic() - 181
m.tick()
m.tick()
check(f"...till the screen rests: then it's over, the home screen behind ({m.resting}, {m.view})",
      m.resting and m.attract is None and m.view == "home")
m.set_setting("battery", "Off")
m.tick()

# ---- plugged in: a minute of its face, then the Band -----------------------------------------------------------------
idle()
m.tick()
later(AM.BORED_FACE + 1)
m.tick()
G = m.gig
kinds = sorted(k for k, _ in picks[0]) if picks else []
check(f"plugged in, its minute up: something to do, from what it can do here but play a game ({kinds})",
      kinds == ["band", "party", "sequencer", "toy"])
check(f"the Band: its page up, playing (a bar counted in), and none of your others asked ({G and G.invites})",
      m.attract["kind"] == "band" and m.band_shown() and G is not None and G.plan["on"] and G.lead
      and not G.invites and not G.members)
check(f"...a line of its own at once, along the foot of the page ({m.bored_said()!r})",
      m.bored_said() in AM.BORED_LINES["band"] and m.bored_said() in drawn())
settle()
check(f"...then its model's words, asked about the band ({asked[-1:]}, {m.bored_said()!r})",
      asked and asked[-1] == AM.BORED_ASKS["band"].format(song=m.band_song()["name"])
      and m.bored_said() == "What a sight, 1." and said[-1:] == ["What a sight, 1."])
check("...and none of it kept in your conversation", len(m.friend.log) == log_before)
FB.last.save(SP + "/bored_band.png")

# ---- the Sequencer: your tune, changed as it goes, put back after ----------------------------------------------------
yours = m.setting("seq_tune")
want[0] = "sequencer"
later(AM.BORED_FOR["band"] + 1)
m.tick()
b = m.board
tune = SQ.dumps(*m.seq_tune())
check(f"a while on: the Band over ({m.gig}), and the Sequencer: its page, your tune playing",
      m.gig is None and m.attract["kind"] == "sequencer" and m.board_shown() and b.seq_up and b.seq_on
      and m.attract["tune"] == tune and ("band", None) not in picks[-1])
settle()                                              # (its model's word on it in: it's asked about the next)
m.attract["tune_at"] = 0
m.tick()
check("...every so often, a little of it changed", SQ.dumps(*m.seq_tune()) != tune)
want[0] = "party"
later(AM.BORED_FOR["sequencer"] + 1)
m.tick()
check(f"...over: it stops, and your tune's as it was ({m.setting('seq_tune') == (yours or tune)})",
      not b.seq_on and SQ.dumps(*b.seq) == tune and m.setting("seq_tune") == tune)

# ---- a party ---------------------------------------------------------------------------------------------------------
check(f"a party: your songs on Now playing ({played}), Party mode with your others that are left alone ({parties})",
      m.attract["kind"] == "party" and m.view == "now" and len(played) == 1 and parties == [True]
      and m.bored_said() in AM.BORED_LINES["party"])
settle()
check(f"...its model asked about it, kitchen named ({asked[-1][:80]!r})", "kitchen" in asked[-1]
      and played[0] in asked[-1])
m.proc = None
m.tick()
check("...a moment between songs: it goes on", m.attract["kind"] == "party")
m.proc = Song()
want[0] = "toy"
later(AM.BORED_FOR["party"] + 1)
m.tick()
check(f"...over: the party's over, for your others too, and its music stops ({parties[-1]}, {stops})",
      parties[-1] == ("over", False, True) and stops and m.proc is None)

# ---- one of Linux's own; then a game; then its face again ------------------------------------------------------------
check(f"one of Linux's own, one that's installed ({started})", m.attract["kind"] == "toy" and started
      and started[-1] in INSTALLED and m.prog is not None and m.bored_said() == "")
want[0] = "game"
later(AM.BORED_FOR["toy"] + 1)
m.tick()
check(f"...then, the rest done: a game, last ({m.attract['kind']}, {stopped})", m.attract["kind"] == "game"
      and m.game is not None and stopped and picks[-1] == [("game", None)])
m.attract["since"] -= AM.ATTRACT_GAME + 1
m.tick()
check(f"...and its face again, round again from there ({m.view})", m.attract["kind"] == "face" and m.view == "bored"
      and m.game is None and m.attract["round"] == [])
m.press("b")

# ---- A or START: yours; any other button: back home, what it was doing over ------------------------------------------
want[0] = "band"
idle()
m.tick()
later(AM.BORED_FACE + 1)
m.tick()
G = m.gig
m.press("start")
m.tick()
check("the Band, and START: it's yours, as it is (still playing)", m.attract is None and m.band_shown()
      and m.gig is G and G.plan["on"])
m.go_home()
m.tick()
want[0] = "sequencer"
idle()
m.tick()
later(AM.BORED_FACE + 1)
m.tick()
m.attract["tune_at"] = 0
m.tick()
m.press("x")
check(f"the Sequencer, and X: back to the home screen ({m.view}), the tune stopped and yours again",
      m.attract is None and m.view == "home" and not m.board.seq_on and m.setting("seq_tune") == tune)
want[0] = "party"
idle()
m.tick()
later(AM.BORED_FACE + 1)
m.tick()
m.view = "list"                                      # (something else on the screen: the web page put it there)
m.tab = m.tab_index("photos") or 0
m.tick()
check(f"a party, and something else put on the screen: that's left as it is, the music too, but the party's over "
      f"for your others ({parties[-1]})", m.attract is None and m.view == "list" and m.proc is not None
      and parties[-1] == ("over", True, True))
m.proc = None
m.go_home()

# ---- a party the Bot started: only for those left alone --------------------------------------------------------------
m.saves_peers = lambda addr=None: [("http://10.0.0.30:8080", "den")]
idle(10)
ask = {"kind": "start", "token": "d" * 22, "port": 5446, "new": True, "bored": True, "from": "10.0.0.30"}
r = m.web_party(dict(ask))
check(f"asked into a party a Bot started, a button pressed here a moment ago: no ({r})",
      r == {"ok": False, "error": "It's being used"} and m.party is None)
real_party = PS.PartyScreen.party_start
del m.party_start, m.party_end
m.party_led = lambda p, cmd: None
m.party_ping = lambda: None
idle()
r = m.web_party(dict(ask))
check(f"...left alone on the home screen: in ({r})", r == {"ok": True} and m.party and m.party["leader"]
      == "http://10.0.0.30:8080")
m.party = None
posted = []
PS.party_post = lambda url, body, timeout=3.0: (posted.append(body), {"ok": True})[1]
m.saves_peers = lambda addr=None: list(OTHERS)
play([{"title": "song0", "kind": "audio", "src": HOME + "/Music/song0.mp3", "key": "a"}], 0)
m.party_start(bored=True)
p = m.party
check(f"its own party, the Bot's: your others asked with that said ({[b.get('bored') for b in posted]}), and kept "
      f"({p and p.get('bored')})", posted and all(b.get("bored") is True for b in posted if b["kind"] == "start")
      and p is not None and p["bored"] is True)
posted.clear()
OTHERS.append(("http://10.0.0.22:8080", "tv"))
m.party_look(time.monotonic())
time.sleep(0.3)
check(f"...and so is each it asks in later ({[b for b in posted if b.get('kind') == 'start']})",
      [b.get("bored") for b in posted if b.get("kind") == "start"] == [True])
m.party_end()
sys.path.append(ROOT + "/pitato")
import webui
check("...and the web page passes that on", "bored" in webui.PARTY_KEYS)

# ---- no Attract mode, any more ---------------------------------------------------------------------------------------
m.view, m.tab = "list", m.tab_index("settings")
m.load_tab(m.tab)
m.set_page = "friend"
keys = [r[0] for r in m.settings_rows()]
web = [r["key"] for s in m.web_settings()["sections"] for r in s["rows"]]
check(f"no Attract mode in Settings > Bot ({keys}), nor on the web page", "attract" not in keys and "attract" not in web
      and "error" in m.web_settings_do({"cmd": "settings", "key": "attract", "value": "On"}))
m.go_home()
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
