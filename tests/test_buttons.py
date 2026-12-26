"""Settings > Buttons (screens/buttons.py): a handheld's buttons that are nothing of Pietato's (handheld.py's EXTRAS,
which a TrimUI Brick Pro's own start fills in: test_brick_lights has those), each doing what you've picked for it. No
page, on the Pi or the web page, on a machine without any. The page: each with what it does, ◀▶ through them, A for
the whole list of them (what it's on now marked; A picks, B doesn't), how many are used on Settings' first page; the
web page's; kept, an app that's gone by another name since still opened, one that's gone altogether nothing. Then
pressed, with a pretend gamepad and the real main loop: held to talk (pressed, let go of, the pad gone), play or
pause and the next song from any page and staying on it, muted and back, the screen off (dark till something's
pressed, the battery saver off or not) with music's buttons still working and not lighting it, the house's lights and
the TV one way then the other, an app opened, the last game, the home screen; one of the machine's own; not what
would leave a game, in one; nothing during an update, or while Settings > Controller has it; a stick's click still a
computer's while one's controlled; and one set up as another button in Settings > Controller is that. Its right stick,
where it goes through the menus as the left one does (handheld.py's BOTH_STICKS, a TrimUI Brick Pro's own too): a row
at a time, held it goes on, a little way it's nothing, and it lights the screen; a game has it or not as before, and
so does a computer that's controlled; pushed as a game starts, it's let go of. On one that isn't so: nothing."""
import json, os, shutil, sys, threading, time
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
S = SP + "/t_buttons"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
for d in ("Music", "Videos", "Pictures", "Documents", "Games/Saves", "Games/nes"):
    os.makedirs(f"{HOME}/{d}")
for song in ("One.mp3", "Two.mp3", "Three.mp3"):
    open(f"{HOME}/Music/{song}", "wb").write(b"\0" * 64)
ROM = HOME + "/Games/nes/Cave Runner (Homebrew).nes"
open(ROM, "wb").write(b"\0" * 64)
try:
    import evdev  # noqa: F401  (the tests' own stand-in for it, if it isn't here)
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.handheld as H
import pitato.screens.buttons as B
import pitato.screens.rest as R
from evdev import ecodes as e, AbsInfo
from PIL import ImageDraw

g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
g.PLEX_FILE = S + "/plex.json"; g.FRIEND_LOG = S + "/friend.json"; g.GROUP_LOG = S + "/group.json"
g.ASSIST_FILE = S + "/assist.json"
json.dump({"settings": {"battery": "Off"}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for key in ("files", "dirs"):
        if key in t:
            t[key] = [x.replace("/home/*", HOME) for x in t[key]]
import gk_static; gk_static.use_home(g, HOME)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
g.SCAN_EVERY = 0.05
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


texts = []
real_text = ImageDraw.ImageDraw.text
ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: (texts.append(str(text)),
                                                            real_text(self, xy, text, *a, **k))[1]


class FB:
    w, h = real_w, real_h = 640, 480
    last, powered = None, []

    def show(self, img): FB.last = img.copy()
    def show_part(self, img, box): pass
    def power(self, on): FB.powered.append(on); return True
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


class Ev:
    def __init__(self, t, c, v):
        self.type, self.code, self.value = t, c, v


class FakeDev:
    """A gamepad: its name, its buttons, its axes; what it sends."""
    n = 0

    def __init__(self, name, keys, axes):
        FakeDev.n += 1
        self.path, self.name, self.keys, self.axes = f"/dev/input/event{FakeDev.n}", name, keys, axes
        self.info = type("Info", (), {"vendor": 0x45e, "product": 0x28e})()
        self.r, self.w = os.pipe()
        self.q, self.gone = [], False

    def capabilities(self, verbose=False, absinfo=True):
        return {e.EV_KEY: list(self.keys), e.EV_ABS: [(c, a) if absinfo else c for c, a in self.axes.items()]}

    def absinfo(self, code): return self.axes[code]
    def fileno(self): return self.r
    def close(self): pass

    def send(self, *evs):
        self.q += [Ev(*x) for x in evs] + [Ev(e.EV_SYN, 0, 0)]
        os.write(self.w, b".")

    def read(self):
        os.read(self.r, 64)
        if self.gone:
            raise OSError(19, "No such device")
        out, self.q = self.q, []
        return iter(out)


def ai(lo, hi):
    return AbsInfo(value=0, min=lo, max=hi, fuzz=0, flat=0, resolution=0)


PAD = "Pocket Player1"                                 # (a pretend handheld's own gamepad)
FACE = [e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST, e.BTN_TL, e.BTN_TR, e.BTN_SELECT, e.BTN_START, e.BTN_MODE]
OWN = {"side": e.KEY_HOMEPAGE, "fn1": e.KEY_F1, "l3": e.BTN_THUMBL, "r3": e.BTN_THUMBR}
AXES = {e.ABS_HAT0X: ai(-1, 1), e.ABS_HAT0Y: ai(-1, 1), e.ABS_X: ai(-32768, 32767), e.ABS_Y: ai(-32768, 32767),
        e.ABS_RX: ai(-32768, 32767), e.ABS_RY: ai(-32768, 32767)}
pad = FakeDev(PAD, FACE + list(OWN.values()), AXES)
plugged = [pad]
g.list_devices = lambda: [d.path for d in plugged]
g.InputDevice = lambda path: next(d for d in plugged if d.path == path)
real_stat = os.stat
g.os.stat = lambda p, *a, **k: (type("St", (), {"st_ino": FakeDev.n})() if str(p).startswith("/dev/input/")
                                else real_stat(p, *a, **k))
g.Framebuffer = FB
m = g.Media()
m.enter()
m.boot_media = False
toasts = []
was_toast = m.toast
m.toast = lambda text, secs=4: (toasts.append(text), was_toast(text, secs))[1]


def page():
    """What's written on the screen, drawn afresh."""
    texts.clear()
    m.msg = None
    m.dirty = True
    m.flush()
    return list(texts)


def to_settings():
    m.go_home()
    m.open_app(m.tab_index("settings"))


def web_section():
    return next((s for s in m.web_settings()["sections"] if s["id"] == "buttons"), None)


# ---- a machine with none -------------------------------------------------------------------------------------------
to_settings()
check(f"no such buttons here: no page for them, on the Pi or the web page ({H.EXTRAS})", m.extra_buttons() == []
      and "buttons" not in [r[0] for r in m.settings_rows()] and web_section() is None)

# ---- one with four ---------------------------------------------------------------------------------------------------
H.EXTRAS[PAD] = [("KEY_HOMEPAGE", "side", "Home (left side)", "talk"), ("KEY_F1", "fn1", "Left Fn", "none"),
                 ("BTN_THUMBL", "l3", "Left stick click", "none"), ("BTN_THUMBR", "r3", "Right stick click", "none")]
glowed = []
B.EXTRA_OWN.append(("glow", "Its lamp on or off", lambda media: glowed.append(media)))
check(f"each by evdev's code ({H.extra_codes(PAD)})", H.extra_codes(PAD) == {c: w for w, c in OWN.items()}
      and H.extra_codes("Xbox Wireless Controller") == {})
rows = m.settings_rows()
keys = [r[0] for r in rows]
check(f"its row in Settings, after Swap A and B: how many of them do something ({m.settings_page_value('buttons')})",
      keys[keys.index("buttons") - 1] == "pad_swap" and m.settings_page_value("buttons") == "1 of 4 used")
m.set_sel = keys.index("buttons")
m.press("a")
rows = m.settings_rows()
shown = page()
FB.last.save(S + "/page.png")
check(f"A: its page ({[r[1] for r in rows]})", m.set_page == "buttons" and [(r[0], r[1]) for r in rows] == [
    ("button_side", "Home (left side)"), ("button_fn1", "Left Fn"), ("button_l3", "Left stick click"),
    ("button_r3", "Right stick click")])
check("...each with what it does: Home held to talk from the start, the others nothing",
      "Hold to talk to everyone" in shown and shown.count("Nothing") == 3 and "Settings  ›  Buttons" in shown
      and "See them all" in shown)
m.press("down")
m.press("right")
m.press("right")
m.press("right")
check(f"▶ goes through what one can do ({m.setting('button_fn1')}), kept",
      m.setting("button_fn1") == "pause" and json.load(open(g.STATE_FILE))["settings"]["button_fn1"] == "pause")
m.press("left"); m.press("left"); m.press("left"); m.press("left")
check(f"...and ◀ back, round to the last ({m.setting('button_fn1')})", m.setting("button_fn1") == "open:"
      + g.LIBRARY[-1]["name"])
m.press("a")
shown = page()
FB.last.save(S + "/list.png")
every = [label for _, label, _ in m.extra_pick_rows()]
check(f"A: all of them, on what it's on now ({m.settings_rows()[m.set_sel][1]}, marked)", m.set_page == "button_does"
      and m.settings_rows()[m.set_sel][2] == m.setting("button_fn1") and "Using" in shown
      and "Settings  ›  Buttons  ›  Left Fn" in shown)
check(f"...{len(every)}: talking, music, the screen, the house, the machine's own (after the screen's), then each app, "
      f"the group chat among them ({every[:14]})", every[:14] == [
          "Nothing", "Hold to talk to everyone", "Hold to send a voice message", "Play or pause", "Next song",
          "Previous song", "Mute", "Screen off", "Its lamp on or off", "House lights on or off", "TV on or off",
          "Random song", "Last game played", "Home screen"] and every[14:] == ["Open " + n for n in g.app_names()]
      and "Open Group chat" in every and "Open Weather" in every)
m.press("b")
check("...B: as it was, back on its row", m.set_page == "buttons" and m.set_sel == 1
      and m.setting("button_fn1") == "open:" + g.LIBRARY[-1]["name"])
m.press("a")
while m.settings_rows()[m.set_sel][2] != "mute":
    m.press("up")
m.press("a")
check(f"...A on another: that one, back on its row ({m.setting('button_fn1')})", m.set_page == "buttons"
      and m.set_sel == 1 and m.setting("button_fn1") == "mute")
m.press("b")
check(f"B: Settings, on its row ({m.settings_page_value('buttons')})", m.set_page == "root"
      and m.settings_rows()[m.set_sel][0] == "buttons" and m.settings_page_value("buttons") == "2 of 4 used")
sec = web_section()
row = sec["rows"][1] if sec else {}
check(f"the web page's Settings has them ({sec and [(r['label'], r['value']) for r in sec['rows']]})",
      sec and len(sec["rows"]) == 4 and row["value"] == "mute" and row["names"]["lights"] == "House lights on or off"
      and row["choices"] == [r[2] for r in m.extra_pick_rows()])
out = m.web_settings_do({"key": "button_l3", "value": "open:Weather"})
bad = [m.web_settings_do({"key": key, "value": value}) for key, value in (
    ("button_l3", "reboot"), ("button_zz", "mute"), ("button_l3", ["mute"]))]
check(f"...picked there ({out}); nothing that isn't there ({bad})", out == {"ok": True}
      and m.setting("button_l3") == "open:Weather" and all("error" in b for b in bad))
for kept, does in (("open:Soundboard", "open:Sequencer"), ("open:Walkie-talkie", "open:Intercom"),
                   ("open:Fish Tank", "none"), ("nonsense", "none"), (7, "none"), (None, "talk")):
    m.state["settings"]["button_side"] = kept
    if kept is None:
        del m.state["settings"]["button_side"]
    if m.extra_does("side") != does:
        break
check(f"...kept from before an app had another name: that one; gone since, or broken: nothing ({kept!r}: "
      f"{m.extra_does('side')})", kept is None and m.extra_does("side") == "talk")
m.go_home()

# ---- pressed: a pretend gamepad, the real main loop -----------------------------------------------------------------
held, done = [], threading.Event()
errors = []
real_hold = m.walkie_hold
m.walkie_hold = lambda down, button, message=False: held.append((down, button, message))


class UI:
    def write(self, t, c, v): pass
    def syn(self): pass


def loop():
    try:
        g.run(UI(), m, None, stop=done.is_set)
    except Exception as ex:
        import traceback; traceback.print_exc(); errors.append(ex)


def until(cond, secs=4):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return bool(cond())


def on_loop(fn):
    """fn(), on the main loop's own thread; what it said."""
    out = []
    m.soon_jobs.append(lambda: out.append(fn()))
    m.wake()
    until(lambda: out)
    return out[0] if out else None


def key(code, down=None):
    for v in ([1, 0] if down is None else [int(down)]):
        pad.send((e.EV_KEY, code, v))
        time.sleep(0.08)
        on_loop(lambda: None)                          # (and it's been seen to, however slow this machine is)


def tap(word):
    key(OWN[word])


def set_to(word, does):
    on_loop(lambda: m.set_setting("button_" + word, does))
    toasts.clear()


threading.Thread(target=loop, daemon=True).start()
check("the main loop has its gamepad", until(lambda: m.pads is not None and list(m.pads.by_path) == [pad.path]))
P = m.pads.by_path[pad.path]
key(OWN["side"], True)
got = list(held)
key(OWN["side"], False)
check(f"Home, held: it's to talk; let go of: over ({held})", got == [(True, ("side", "Home"), False)]
      and held[1:] == [(False, ("side", ""), False)] and m.view == "home")
set_to("side", "message")
held.clear()
key(OWN["side"], True)
on_loop(lambda: m.set_setting("button_side", "none"))   # (set to something else, on the web page, while it's held)
key(OWN["side"], False)
check(f"...for a voice message; set to something else while it's held: still let go of ({held})",
      [(d, msg) for d, _, msg in held] == [(True, True), (False, False)])
held.clear()
tap("side")
check("Nothing: nothing", held == [] and m.view == "home" and not toasts)
set_to("side", "talk")
key(OWN["side"], True)
pad.gone = True
os.write(pad.w, b".")
until(lambda: not m.pads.by_path)
check(f"the gamepad gone while it's held: let go of ({held})", [d for d, _, _ in held] == [True, False])
pad.gone, pad.q = False, []
until(lambda: m.pads.by_path)

# music, from a page that isn't its own
plays, cmds = [], []


class Proc:
    stdin = None
    def poll(self): return None


def play(queue, i, start=None, show=True, note=None):
    plays.append((queue[i]["title"], show))
    m.queue, m.qi, m.cur, m.proc, m.kind, m.paused = queue, i, queue[i], Proc(), "audio", False


m.play, m.cmd = play, lambda c: cmds.append(c) if not c.startswith("pausing_keep_force") else None
set_to("fn1", "pause")
tap("fn1")
check(f"Play or pause, with nothing playing: said ({toasts})", toasts == ["Nothing's playing"])
songs = [g.item(f"{HOME}/Music/{n}.mp3", n, "audio", f"{HOME}/Music/{n}.mp3") for n in ("One", "Two", "Three")]
on_loop(lambda: (m.web_tab("Weather"), play(songs, 1)))
plays.clear(); toasts.clear()
tap("fn1")
was = m.paused
tap("fn1")
check(f"...a song on, and Weather up: paused, then on, and Weather still up ({cmds}, {toasts})", was and not m.paused
      and cmds == ["pause", "pause"] and toasts == ["Paused", "Playing"] and m.view == "list"
      and g.LIBRARY[m.tab]["name"] == "Weather")
set_to("fn1", "next")
tap("fn1")
set_to("fn1", "prev")
tap("fn1"); tap("fn1")
check(f"Next song, Previous song: each named, and the page as it was ({plays}, {toasts})",
      plays == [("Three", False), ("Two", False), ("One", False)] and m.view == "list" and toasts == ["Two", "One"])
set_to("fn1", "mute")
on_loop(lambda: m.set_volume(60 - m.volume, show=False))
tap("fn1")
low = m.volume
tap("fn1")
check(f"Mute: silent, then as loud as it was ({low}, {m.volume}, {toasts})", (low, m.volume) == (0, 60)
      and toasts == ["Muted", "Volume 60"])

# the screen off
set_to("fn1", "rest")
R.REST_AFTER = 0.3
FB.powered.clear()
tap("fn1")
time.sleep(1.0)
check(f"Screen off: off, and it stays off, though the battery saver is and a song's playing ({FB.powered})",
      m.resting and FB.powered == [False] and m.proc is not None and not m.saver_on())
set_to("side", "next")
plays.clear()
tap("side")
check(f"...the next song, meanwhile: it is, and the screen's still off ({plays})", len(plays) == 1 and m.resting)
tap("fn1")
check(f"...pressed again: on ({FB.powered})", not m.resting and FB.powered == [False, True])
tap("fn1")
key(e.BTN_EAST)
check(f"...off, and any other button: on, and that's all it does (Weather still up: {g.LIBRARY[m.tab]['name']})",
      until(lambda: not m.resting) and m.view == "list" and g.LIBRARY[m.tab]["name"] == "Weather")
tap("fn1")
on_loop(lambda: m.toast("A timer"))
time.sleep(0.3)
check("...a notice that comes meanwhile doesn't light it", m.resting)
on_loop(m.stir)

# the house, an app, a game, home
asked, lit = [], []
m.konami_tv, m.konami_lights = lambda want=None: asked.append(want), lambda on=None: lit.append(on)
set_to("fn1", "tv"); tap("fn1")
set_to("fn1", "lights"); tap("fn1")
check(f"TV on or off, House lights on or off: whichever they aren't ({asked}, {lit})", asked == [None]
      and lit == [None])
del m.konami_tv, m.konami_lights
set_to("fn1", "glow"); tap("fn1")
check("one of the machine's own: done", glowed == [m])
set_to("fn1", "open:Finance"); tap("fn1")
one = (m.view, g.LIBRARY[m.tab]["name"])
set_to("fn1", "open:Group chat"); tap("fn1")
check(f"an app, from another: opened ({one}); the group chat: the Bot's Group page", one == ("list", "Finance")
      and m.on_group_page())
on_loop(lambda: (setattr(m, "resting", False), m.rest_ask()))
tap("fn1")
check("...with the screen off: it's on, to be seen", not m.resting and m.on_group_page())
games = []
m.game_open = lambda it: games.append(it["src"])
on_loop(lambda: m.set_setting("games_recent", [ROM]))
set_to("fn1", "game"); tap("fn1")
set_to("fn1", "home"); tap("fn1")
check(f"Last game played ({[os.path.basename(p) for p in games]}); Home screen ({m.view})", games == [ROM]
      and m.view == "home")
set_to("fn1", "song")
plays.clear()
on_loop(lambda: setattr(m, "proc", None))
tap("fn1")
check(f"Random song: one of yours, where you are ({plays})", len(plays) == 1 and plays[0][1] is False
      and m.view == "home")

# in a game
sent = []


class Run:
    ended = attract = False
    game = {"system": "nes", "title": "Cave Runner"}
    def send(self, line): sent.append(line)


def in_game():
    m.proc = None
    m.real_tick, m.game_tick = m.game_tick, lambda now: None
    m.game, m.view = Run(), "game"


on_loop(in_game)
left = []
for does in ("open:Weather", "home", "song", "game"):
    set_to("fn1", does); tap("fn1")
    left.append((m.view, m.game is not None))
check(f"in a game: nothing that would leave it, and it says how ({set(sent)})", left == [("game", True)] * 4
      and set(sent) == {"notice Not in a game. HOME has the game's menu"} and len(sent) == 4 and games == [ROM])
sent.clear()
set_to("fn1", "mute"); tap("fn1")
check(f"...Mute: the game's sound ({sent}, {m.volume})", m.volume == 0 and sent != [])
tap("fn1")
menus = []
m.game_menu_open, m.render_game_menu = lambda: (menus.append(1), setattr(m, "view", "gamemenu")), lambda: None
set_to("fn1", "rest"); tap("fn1")
check("...Screen off: its menu first, so it waits; then off", menus == [1] and m.resting and m.game is not None)
tap("fn1")
check("...again: on, on its menu", not m.resting and m.view == "gamemenu")


def out_of_game():
    m.game, m.game_tick = None, m.real_tick
    del m.game_menu_open, m.render_game_menu
    m.go_home()


on_loop(out_of_game)

# not now
set_to("fn1", "open:Weather")
on_loop(lambda: setattr(m, "view", "update"))
real_update, m.update_tick = getattr(m, "update_tick", None), lambda *a: None
tap("fn1")
check("while it updates: nothing", m.view == "update")
if real_update is not None:
    del m.update_tick
on_loop(m.go_home)
clicked = []
m.pilot_sticks, m.pilot_press = lambda: True, lambda word, down, p: clicked.append((word, down))
set_to("l3", "open:Weather")
tap("l3")
check(f"a stick's click while a computer's controlled: the computer's ({clicked})",
      clicked == [("l3", True), ("l3", False)] and m.view == "home")
del m.pilot_sticks, m.pilot_press
tap("l3")
check("...and after: what's picked for it", m.view == "list" and g.LIBRARY[m.tab]["name"] == "Weather")
on_loop(m.go_home)

# ---- its right stick, through the menus ------------------------------------------------------------------------------
real_press, real_release = m.press, m.release
got = []
m.press = lambda name, repeat=False: (got.append(name), real_press(name, repeat))[1]
m.release = lambda name: (got.append("-" + name), real_release(name))[1]


def push(axis, value, secs=0.1):
    pad.send((e.EV_ABS, axis, value))
    time.sleep(secs)
    on_loop(lambda: None)


def pushed(axis, value):
    """That stick pushed that far and let go of: the row it's on, and what was pressed."""
    got.clear()
    push(axis, value)
    push(axis, 0)
    return m.set_sel, list(got)


P = m.pads.by_path[pad.path]                           # (it's been gone and come back)
on_loop(lambda: (to_settings(), setattr(m, "set_sel", 0)))
was = pushed(e.ABS_Y, 32767), pushed(e.ABS_RY, 32767)
check(f"a handheld it's nothing on: the left stick goes down a row, the right one nowhere {was}",
      was == ((1, ["down", "-down"]), (1, [])))
getattr(H, "BOTH_STICKS", set()).add(PAD)
on_loop(lambda: P.apply(m.pads.saved.get(P.ident)))
was = pushed(e.ABS_RY, 32767), pushed(e.ABS_Y, 32767), pushed(e.ABS_RY, -32767)
check(f"one it goes through the menus on: down a row, as the left one goes, and up {was}",
      was == ((2, ["down", "-down"]), (3, ["down", "-down"]), (2, ["up", "-up"])))
was = pushed(e.ABS_RX, 32767)[1] + pushed(e.ABS_RX, -32767)[1]
check(f"...and across ({was})", was == ["right", "-right", "left", "-left"])
got.clear()
push(e.ABS_RY, 32767, 1.0)
push(e.ABS_RY, 0)
far, n = m.set_sel, len(got)
time.sleep(0.3)
check(f"...held, on it goes, till it's let go of (to row {far}, {n - 1} steps)", far > 4 and got.count("down") > 3
      and got[-1] == "-down" and m.set_sel == far and len(got) == n)
check("...a little way: nothing", pushed(e.ABS_RY, 12000) == (far, []))
on_loop(lambda: m.rest_ask())
dark = m.resting
pushed(e.ABS_RY, 32767)
check(f"...the screen off: it lights it, and that's all (row {m.set_sel})", dark and not m.resting and m.set_sel == far)
Run.press = Run.release = lambda self, name, port=0: sent.append(name)
Run.stick = lambda self, axis, value, port=0: sent.append((axis, value))
got.clear()
push(e.ABS_RY, 32767)
on_loop(in_game)
sent.clear()
push(e.ABS_RY, 32000)
check(f"pushed as a game starts: let go of ({got})", got == ["down", "-down"] and "down" not in P.down)
was = pushed(e.ABS_RY, 32767)[1], pushed(e.ABS_Y, 32767)[1]
check(f"in a game with no such stick: the left one's its d-pad, the right one nothing {was}",
      was == ([], ["down", "-down"]))
sent.clear()
Run.game = {"system": "n64", "title": "Cave Runner 64"}
was = pushed(e.ABS_RY, 32767)[1]
check(f"...in one with it: the game's, as far as it's pushed ({sent}, {was})", was == []
      and [v for v in sent if v[0] == "ry"] == [("ry", 127), ("ry", 0)])
m.render_game_menu = lambda: None
on_loop(lambda: setattr(m, "view", "gamemenu"))
real_menu, m.press_game_menu = m.press_game_menu, lambda name, repeat: None
check("...and through that game's menu", pushed(e.ABS_RY, 32767)[1] == ["down", "-down"])
del m.press_game_menu
m.game_menu_open = lambda: None
on_loop(out_of_game)
wheel = []
m.pilot_sticks, m.pilot_stick = lambda: True, lambda axis, value: wheel.append((axis, value))
check(f"a computer's while one's controlled ({wheel})", pushed(e.ABS_RY, 32767)[1] == []
      and wheel == [("ry", 127), ("ry", 0)])
del m.pilot_sticks, m.pilot_stick
on_loop(lambda: m.pads.save(P.ident, {}, {e.ABS_RY: {-1: "l", 1: "r"}}))
check("set up as something else in Settings > Controller: that", pushed(e.ABS_RY, 32767)[1] == ["r", "-r"])
on_loop(lambda: m.pads.forget())
m.press, m.release = real_press, real_release
on_loop(m.go_home)
on_loop(lambda: m.pads.save(P.ident, {e.BTN_THUMBL: "select", e.BTN_SOUTH: "b", e.BTN_EAST: "a"}, {}))
P = m.pads.by_path[pad.path]
tap("l3")
check(f"set up as SELECT in Settings > Controller: SELECT it is ({sorted(P.extras.values())})", m.view == "home"
      and e.BTN_THUMBL not in P.extras and sorted(P.extras.values()) == ["fn1", "r3", "side"])
set_to("fn1", "open:Weather")
B.EXTRA_OWN[0] = ("glow", "Its lamp on or off", lambda media: 1 / 0)
set_to("r3", "glow"); tap("r3"); tap("fn1")
check(f"one that goes wrong: said, and the rest go on ({toasts})", toasts == ["That button's thing didn't work"]
      and g.LIBRARY[m.tab]["name"] == "Weather" and not errors)
done.set()
m.wake()
time.sleep(0.2)
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
os._exit(0 if all(ok_all) else 1)
