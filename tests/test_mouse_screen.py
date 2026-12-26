"""What's on the screen while a Pietato controls a computer or a TV through its board (Home > Control another Pietato;
pitato/screens/mouse.py, and screens/pilot.py for the list), and what its buttons, a touch, a keyboard and the web page
do there. At the other end is the board's own sketch, running (mouse_board.py's Live): what the computer's told is what
it would be told.

The list: the board, by its name and which of the two it is; X makes it the other's, Y gives it a name; one another
Pietato has says who; where it was is kept, and asked by itself, though nothing said to everyone gets there.

A on it: the page that says what each button does there, for the controller in hand (a case with no stick: its d-pad's
the pointer; one with two sticks: those are, and L3 and R3 open the keyboard and the shortcuts). What's pressed is
lit, what was just done is said, and just what's changed is drawn. HOME tapped: the menu, with nothing sent meanwhile;
twice: a TV's; held: let go of.

The keyboard: every kind of key, from the d-pad, a touch, a real keyboard and the web page's box (what's changed in it
is typed as it would be by hand). The shortcuts: their pages, sent; static/shortcuts.txt's own. What the board says:
its BOOT button, the computer asleep, Caps Lock, not answering, taken by another. A board with an older sketch: the
same page, without what that can't do.

Then every page at every size of screen: nothing off its edge, nothing over anything else, and each place that's
tapped where it's drawn. And the web page in a browser: the box, and the Pointer speed slider under its remote."""
import asyncio, json, logging, os, shutil, signal, socket, sys, threading, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.mouse as M
import pitato.mousekeys as K
import pitato.screens.mouse as SM
import mouse_board as B
from evdev import ecodes as e, AbsInfo

S = SP + "/t_mouse_screen"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=5.0, step=0.02):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return bool(cond())


PROG = B.build("home", home="Den", home_pass="password1") if B.CAN else None
if PROG is None:
    print("(no g++ here to build the board's sketch with: nothing to control, so none of this is looked at)")
    print("ALL OK")
    sys.exit(0)
OLD_PC = (b'{"t":"here","name":"Attic","mode":"pc","speed":1,"map":{"A":"left_click","B":"right_click",'
          b'"X":"middle_click","Y":"enter","UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","L1":"alt+left",'
          b'"R1":"alt+right","L2":"slow","R2":"fast","SELECT":"esc","START":"win"}}')
OLD_TV = (b'{"t":"here","name":"Attic","mode":"tv","speed":1,"map":{"A":"enter","B":"esc","UP":"up","DOWN":"down",'
          b'"LEFT":"left","RIGHT":"right","L1":"f9","R1":"f10"},"says":{"A":"Select","B":"Back","L1":"Volume down",'
          b'"R1":"Volume up","LS":"Move","RS":"Volume"}}')
OLDEST = (b'{"t":"here","name":"Attic","map":{"A":"left_click","B":"right_click","L1":"alt+left","L2":"slow"}}')
AT, OLD_AT = "127.0.0.3", "127.0.0.2"


def free_port(*addrs):
    """A UDP port that's free on each of these addresses of this machine's own."""
    for _ in range(50):
        socks = [socket.socket(socket.AF_INET, socket.SOCK_DGRAM) for _ in addrs]
        try:
            socks[0].bind((addrs[0], 0))
            for s, a in list(zip(socks, addrs))[1:]:
                s.bind((a, socks[0].getsockname()[1]))
            return socks[0].getsockname()[1]
        except OSError:
            continue
        finally:
            for s in socks:
                s.close()
    raise RuntimeError("no port free")


class OldBoard(threading.Thread):
    """A pretend board with an older sketch on it (says: what it answers a hello with)."""

    def __init__(self, says):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((OLD_AT, PORT))
        self.sock.settimeout(0.05)
        self.says, self.log, self.done = says, [], False
        self.start()

    def run(self):
        while not self.done:
            try:
                data, frm = self.sock.recvfrom(4096)
                p = json.loads(data)
                self.log.append(p)
                if p["t"] == "mode":
                    self.says = OLD_TV if self.says == OLD_PC else OLD_PC
                if p["t"] in ("hello", "mode"):
                    self.sock.sendto(self.says, frm)
            except (socket.timeout, ValueError):
                continue
            except OSError:
                return

    def held(self):
        """What the last packet said: (the buttons, paused, the pointer's speed)."""
        last = [p for p in self.log if p["t"] == "s"][-1:]
        return (last[0]["b"], last[0]["p"], last[0].get("speed")) if last else None

    def close(self):
        self.done = True
        self.sock.close()


PORT = free_port("127.0.0.1", OLD_AT, AT)
g.MOUSE_PORT = PORT
g.MOUSE_LOOK = 0.4                                     # (the list asks for boards this often here, and keeps one
M.MOUSE_KEPT = 1.5                                     #  that's stopped answering this long)

# ---- a Pietato of the test's own -------------------------------------------------------------------------------------
GPI = S + "/gpi"
for d in ("Videos", "Music", "Pictures", "Documents"):
    os.makedirs(f"{GPI}/{d}")
os.environ["HOME"] = GPI
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.PADS_FILE = S + "/pads.json"; g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"
json.dump({"settings": {"start": "Terminal"}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: GPI
import gk_static; gk_static.use_home(g, GPI)  # noqa: E401
os.makedirs(GPI + "/static", exist_ok=True)
K.settings_file = lambda name: f"{S}/{name}"           # (shortcuts.txt's place, for this test)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
g.wifi_power_save = lambda dev, on=None: None
g.SCAN_EVERY = 0.05
SM.battery = lambda: (82, False)


class Ev:
    def __init__(self, t, c, v):
        self.type, self.code, self.value = t, c, v


class Info:
    vendor, product, bustype = 0x45e, 0x28e, 3


class Dev:
    """A pretend controller, or a keyboard: its buttons, and its axes with how far each goes."""
    info = Info()

    def __init__(self, path, name, keys, axes=()):
        self.path, self.name, self.keys, self.absaxes = path, name, list(keys), dict(axes)
        self.r, self.w = os.pipe()
        self.q, self.out = [], False

    def capabilities(self, verbose=False, absinfo=True):
        caps = {e.EV_KEY: list(self.keys)}
        if self.absaxes:
            caps[e.EV_ABS] = [(c, a) if absinfo else c for c, a in self.absaxes.items()]
        return caps

    def absinfo(self, code):
        return self.absaxes[code]

    def fileno(self):
        return self.r

    def send(self, *evs):
        self.q += [Ev(*x) for x in evs]
        os.write(self.w, b".")

    def read(self):
        try:
            os.read(self.r, 64)
        except OSError:
            pass
        if self.out:
            raise OSError(19, "No such device")
        out, self.q = self.q, []
        return iter(out)

    def unplug(self):
        self.out = True
        os.write(self.w, b".")

    def grab(self):
        pass

    ungrab = close = grab


class Keyboard(Dev):
    """A pretend keyboard: whoever opens it has its keys, each their own; or the one that's grabbed it alone."""

    def __init__(self, *a):
        super().__init__(*a)
        self.opened = []

    def open(self):
        one = Dev(self.path, self.name, self.keys)
        one.mine = one.shut = False
        one.grab = lambda: setattr(one, "mine", True)
        one.ungrab = lambda: setattr(one, "mine", False)
        one.close = lambda: setattr(one, "shut", True)
        self.opened.append(one)
        return one

    def send(self, *evs):
        there = [d for d in self.opened if not d.shut]
        for d in [d for d in there if d.mine] or there:
            d.send(*evs)

    def unplug(self):
        for d in self.opened:
            d.unplug()


def axes(*codes, far=1):
    return {c: AbsInfo(value=0, min=-far, max=far, fuzz=0, flat=0, resolution=0) for c in codes}


HAT_AXES = (e.ABS_HAT0X, e.ABS_HAT0Y)
FACE = [e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST, e.BTN_TL, e.BTN_TR, e.BTN_SELECT, e.BTN_START]
# a GPi Case's: the d-pad a hat, A B X Y, L R, SELECT and START (no HOME: the two together are it)
case = Dev("/dev/input/event7", "GPi Case 2 pad", FACE, axes(*HAT_AXES))
# ...and one with two sticks that can be pressed in, L2 and R2, and a HOME of its own
sticks = Dev("/dev/input/event8", "Stick pad", FACE + [e.BTN_TL2, e.BTN_TR2, e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR],
             {**axes(*HAT_AXES), **axes(e.ABS_X, e.ABS_Y, e.ABS_RX, e.ABS_RY, far=32767)})
typer = Keyboard("/dev/input/event9", "Little keyboard", [getattr(e, "KEY_" + k) for k in (
    *"ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890", "SPACE", "ENTER", "BACKSPACE", "ESC", "LEFTSHIFT")])
plugged = [case]
g.list_devices = lambda: [d.path for d in plugged]
g.InputDevice = lambda path: next(d.open() if d is typer else d for d in (case, sticks, typer) if d.path == path)
real_stat = os.stat
g.os.stat = lambda p, *a, **k: (type("St", (), {"st_ino": int(str(p)[-1])})() if str(p).startswith("/dev/input/")
                                else real_stat(p, *a, **k))
BTN = {"a": e.BTN_SOUTH, "b": e.BTN_EAST, "x": e.BTN_NORTH, "y": e.BTN_WEST, "l": e.BTN_TL, "r": e.BTN_TR,
       "l2": e.BTN_TL2, "r2": e.BTN_TR2, "select": e.BTN_SELECT, "start": e.BTN_START, "home": e.BTN_MODE,
       "l3": e.BTN_THUMBL, "r3": e.BTN_THUMBR}
HAT = {"right": (e.ABS_HAT0X, 1), "left": (e.ABS_HAT0X, -1), "up": (e.ABS_HAT0Y, -1), "down": (e.ABS_HAT0Y, 1)}
AXIS = {"lx": e.ABS_X, "ly": e.ABS_Y, "rx": e.ABS_RX, "ry": e.ABS_RY}


def down(name, dev=case):
    dev.send((e.EV_ABS, HAT[name][0], HAT[name][1]) if name in HAT else (e.EV_KEY, BTN[name], 1))


def up(name, dev=case):
    dev.send((e.EV_ABS, HAT[name][0], 0) if name in HAT else (e.EV_KEY, BTN[name], 0))


def tap(name, dev=case, hold=0.05, times=1):
    for _ in range(times):
        down(name, dev)
        time.sleep(hold)
        up(name, dev)
        time.sleep(0.09)


def push(**to):
    """A stick pushed, or let go of: lx=0.5..."""
    sticks.send(*[(e.EV_ABS, AXIS[a], int(v * 32767)) for a, v in to.items()])
    time.sleep(0.05)


class FB:
    """The screen: what's on it, and which part of it each picture changed."""
    w, h = 640, 480
    real_w, real_h = 640, 480
    last, frames, parts = None, 0, []

    def shown(self, img, box):
        FB.last = img.copy()
        self.frames = FB.frames = FB.frames + 1
        FB.parts.append(box)

    def show(self, img):
        self.shown(img, None)

    def show_part(self, img, box):
        self.shown(img, tuple(int(v) for v in box))

    def blank_outside(self, box):
        pass

    def invalidate(self):
        pass

    def close(self):
        pass


g.Framebuffer = FB
m = g.Media()
toasts = []
was_toast = m.toast
m.toast = lambda text, secs=4: (toasts.append(text), was_toast(text, secs))[1]
control = g.Control()                                  # (the web page's word comes in here, as webui.py's does)
done, errors = threading.Event(), []


def loop():
    try:
        g.run(type("UI", (), {"write": lambda *a: None, "syn": lambda *a: None})(), m, control, stop=done.is_set)
    except Exception as ex:
        import traceback
        traceback.print_exc()
        errors.append(ex)


threading.Thread(target=loop, daemon=True).start()


def on_loop(fn, secs=5):
    """fn, on this one's main loop (as a button would be): what it gives (None: not in that many seconds)."""
    did, out = threading.Event(), []

    def job():
        try:
            out.append(fn())
        finally:
            did.set()
    m.soon_jobs.append(job)
    m.wake()
    did.wait(secs)
    return out[0] if out else None


def web(**cmd):
    """What the web page asks of the main loop: its answer."""
    return control.ask(cmd, timeout=5)


def rows():
    return [(r["title"], r["sub"]) for r in m.tab_items()]


def now_on():
    return m.pilot_on() and m.pilot_out.status(time.monotonic()) == "on"


def cells():
    """What the page that's up shows: {each cell's name: what it shows}."""
    def look():
        pen, out, ui = m.mouse_pen[1], m.pilot_out, m.mouse_ui
        page = {"main": m.mouse_main_cells, "type": m.mouse_type_cells, "short": m.mouse_short_cells,
                "menu": m.mouse_menu_cells}[ui.page]
        return {c[0]: c[2] for c in page(pen, out, ui, time.monotonic())}
    until(lambda: getattr(m, "mouse_pen", None) is not None or not m.pilot_on(), 3)
    return on_loop(look)


def says():
    """What it says each button does: {the button, as its cap has it: what}, and its d-pad's words."""
    c = cells()
    out = {v[0]: v[1] for k, v in c.items() if k in SM.COLUMN_LEFT + SM.COLUMN_RIGHT}
    if "pad" in c:
        out["pad"] = " ".join(c["pad"][2])
    return out


def bottom():
    """Along the bottom: what's said there, or the buttons' words."""
    note, hints, _ = cells()["bottom"]
    return note or " ".join(f"{k} {w}".strip() for k, w in hints)


def page():
    return m.mouse_ui.page if m.pilot_on() else None


def red(box=None):
    """How many of the screen's pixels (or a box's) are the red of what's pressed or picked."""
    import numpy as np
    a = np.asarray(FB.last.convert("RGB")).astype(int)
    if box:
        a = a[int(box[1]):int(box[3]), int(box[0]):int(box[2])]
    return int((abs(a - np.array(SM.LIT)).sum(axis=2) < 40).sum())


def place(*what):
    """Where that's tapped on the screen: a box."""
    return next((box for box, w in m.taps if w == what), None)


def touch(*what):
    """The place that does that, tapped on the web page's copy of the screen."""
    until(lambda: place(*what), 2)
    box = place(*what)
    return box and web(cmd="tap", x=(box[0] + box[2]) / 2 / FB.w, y=(box[1] + box[3]) / 2 / FB.h)


def after(text):
    """Text with its backspaces done: what's left."""
    out = ""
    for c in text:
        out = out[:-1] if c == "\b" else out + c
    return out


check("the pretend case found", until(lambda: m.pads is not None and list(m.pads.by_path) == [case.path]))
pi = m.tab_index("pilot")


def open_pilot():
    m.enter()
    m.tab, m.view = pi, "list"
    m.load_tab(pi)
    m.dirty = True


# ---- the list --------------------------------------------------------------------------------------------------------
check("a test asks nobody on the real network for boards", M.MOUSE_ASK == [])
M.MOUSE_ASK = [AT]
live = B.Live(PROG, AT, PORT, kept=S + "/kept")
on_loop(open_pilot)
check(f"Home > Control another Pietato lists the computer with a board in it, by its name ({rows()})",
      until(lambda: rows() == [("Computer", f"Mouse and keyboard  \u00b7  {AT}")], 5)
      and m.list_hints() == [("A", "Control it"), ("X", "Use as a TV remote"), ("Y", "Name it"), ("B", "Back")])
on_loop(lambda: m.set_setting("share", "Off"))
time.sleep(0.6)
check("...with Settings > Share with other Pietatos off too (a board isn't one of them)",
      m.setting("share") == "Off" and [r[0] for r in rows()] == ["Computer"])
on_loop(lambda: m.set_setting("share", "On"))
tap("x")
check(f"X on it: it's a TV's now, kept there, and its row says so ({rows()})",
      until(lambda: rows() == [("TV", f"TV remote  \u00b7  {AT}")], 3) and m.list_hints()[1] == ("X", "Use as a mouse")
      and live.did()["K"][-1][1:] == ("mode", "1") and m.view == "list" and not m.pilot_on())
tap("x")
check("...X again: a computer's", until(lambda: [r[0] for r in rows()] == ["Computer"], 3))
tap("y")
check("Y: a name for it, typed", until(lambda: m.view == "keys", 2) and m.kb["title"] == "What it's plugged into"
      and m.kb["text"] == "Computer")
web(cmd="type", text="Desk PC", enter=True)
check(f"...it's called that, here and on the board ({rows()})", until(lambda: [r[0] for r in rows()] == ["Desk PC"], 3)
      and live.did()["K"][-1][1:] == ("name", "Desk PC") and m.view == "list")
check(f"where it is, kept ({m.state['mice']})", m.state["mice"] == {AT: "Desk PC"}
      and json.load(open(g.STATE_FILE))["mice"] == {AT: "Desk PC"})
M.MOUSE_ASK = []


def afresh():
    m.mice.close()
    m.mice = None
    m.items[pi] = []
    m.dirty = True


on_loop(afresh)
check("...Pietato started again, and what's said to everyone on the network not getting there: asked by itself, and "
      "listed", until(lambda: [r[0] for r in rows()] == ["Desk PC"], 3))
M.MOUSE_ASK = [AT, OLD_AT]
kitchen = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)   # (another Pietato, at an address of its own)
kitchen.bind(("127.0.0.9", 0))
beat = threading.Event()


def kitchen_has_it(first_take=False):
    """The other one controls it, till beat's set."""
    beat.clear()

    def run():
        n = 0
        while not beat.is_set():
            n += 1
            kitchen.sendto(M.hand_packet(5, n, "Kitchen", False, take=first_take and n < 6), (AT, PORT))
            time.sleep(0.1)
        kitchen.sendto(b'{"t":"bye","sid":5}', (AT, PORT))
    threading.Thread(target=run, daemon=True).start()


kitchen_has_it()
check(f"another Pietato has it: its row says which, and A takes it ({rows()})",
      until(lambda: rows() == [("Desk PC", f"Kitchen is using it  \u00b7  {AT}")], 3)
      and m.list_hints() == [("A", "Take it"), ("Y", "Name it"), ("B", "Back")])
mark = live.mark()
tap("x")
time.sleep(0.3)
check("...X isn't offered: it's what X is in any list (the help), and the board's not touched",
      m.view == "help" and not live.did(mark)["K"])
tap("b")
until(lambda: m.view == "list", 2)
tap("a")
check("...A: it's this one's", until(now_on, 3) and until(
    lambda: any("connected" in line and "Kitchen" not in line for _, line in live.did(mark)["#"]), 3))
time.sleep(1.8)
check("...and stays this one's, though the other goes on", now_on())
beat.set()
time.sleep(0.2)
kitchen_has_it(first_take=True)
toasts.clear()
check(f"...the other takes it back: said here, and back to the list ({toasts})",
      until(lambda: not m.pilot_on() and "Kitchen has Desk PC now" in toasts, 4) and m.view == "list"
      and [r[0] for r in rows()] == ["Desk PC"])
beat.set()
until(lambda: rows() and "using it" not in rows()[0][1], 3)

# ---- the buttons -----------------------------------------------------------------------------------------------------
mark = live.mark()
tap("a")
check("A on it: controlling it, and in touch", until(now_on, 3) and page() == "main")
time.sleep(0.3)
got = live.did(mark)
check("...the A that picked it isn't a click there", not got["MP"] and not got["KP"] and not got["MV"])
now_says = says()
check(f"the screen says what each button does there, for the case in hand: its d-pad's the pointer, its L and R the "
      f"wheel ({now_says})",
      now_says == {"L": "Scroll up", "pad": "Pointer", "select": "Esc", "R": "Scroll down", "X": "Middle click",
                   "Y": "Enter", "A": "Click", "B": "Right click", "START": "Start menu"} and not m.resting)
c = cells()
check(f"...its name, that it's getting through, this one's battery; a computer's; the pointer and the wheel, at rest; "
      f"and HOME's ways along the bottom ({bottom()!r})",
      c["top"] == ("Desk PC", True, 4, (82, False)) and c["mode"] is False and c["dial0"] == (0, 0, "Pointer", True)
      and c["dial1"] == (0, 0, "Scroll", True) and bottom() == "HOME Menu HOME \u00d72 TV mode Hold HOME Let go")
until(lambda: FB.last is not None and FB.last.size == (640, 480), 2)
FB.last.convert("RGB").save(S + "/buttons.png")
mark, before = live.mark(), red()
down("right")
time.sleep(0.5)
lit = red()
pushed = cells()["dial0"]
up("right")
time.sleep(0.25)
got = live.did(mark)
check(f"the case's d-pad held right: the pointer goes right, and nothing else ({B.moved(got)})",
      20 <= B.moved(got)[0] <= 400 and B.moved(got)[1:] == (0, 0, 0) and not got["KP"] and not got["MP"]
      and m.view == "list" and m.tab == pi)
check(f"...red on the screen while it's held, and its dial's dot on its way ({before} then {lit} px, {pushed[:2]})",
      before == 0 and lit > 400 and pushed[0] > 0 and red() == 0)
mark = live.mark()
tap("a", hold=0.1)
time.sleep(0.1)
said = cells()["said"]
tap("l")
time.sleep(0.4)
got = live.did(mark)
check(f"A, then L: one click, and one notch of the wheel ({got['MP']}, {got['MR']}, {B.moved(got)}); what it was is "
      f"said ({said}, then {cells()['said']})", [b for _, b in got["MP"]] == [b for _, b in got["MR"]] == [1]
      and B.moved(got) == (0, 0, 1, 0) and said == ("Click", "", True) and cells()["said"][0] == "Scroll up")
tap("y")
check("...Y: Enter, and just that said (its key's its name)", cells()["said"] == ("Enter", "", True)
      and until(lambda: live.typed(mark) == "\n", 2))
until(lambda: not m.msg, 6)                            # (no notice up: with one, the whole page's drawn each time)
on_loop(lambda: setattr(m.mouse_ui, "said", None))
time.sleep(0.3)
FB.parts.clear()
down("up")
time.sleep(0.4)
up("up")
time.sleep(0.3)
drawn = list(FB.parts)
check(f"just what's changed is drawn: {len(drawn)} pictures of the pointer's dot moving, none of them the whole "
      f"screen, about twenty a second at most", len(drawn) >= 4 and None not in drawn
      and max((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in drawn) < 640 * 480 / 4 and len(drawn) <= 45)
time.sleep(0.5)
FB.parts.clear()
time.sleep(1.0)
check(f"...nothing changing: nothing drawn ({FB.parts})", FB.parts == [])



def case_home(hold=0.12):
    """The case's HOME: SELECT and START together."""
    down("select")
    down("start")
    time.sleep(hold)
    up("start")
    up("select")
    time.sleep(0.15)


mark = live.mark()
case_home()
opened = page()
time.sleep(0.5)
case_home()
time.sleep(0.6)
got = live.did(mark)
check(f"HOME on a case that has none of its own (SELECT and START together): the menu ({opened}), and shut again; "
      f"neither button does what it does by itself there ({live.typed(mark)!r})",
      opened == "menu" and page() == "main" and not got["KP"] and not got["MP"])
case_home()
case_home()
check("...twice: a TV's", until(lambda: m.pilot_out.tv and page() == "main", 2))
time.sleep(0.6)
case_home()
case_home()
check("...and back", until(lambda: not m.pilot_out.tv and page() == "main", 2))
time.sleep(0.6)

# a controller with sticks
plugged.append(sticks)
check("a controller with sticks plugged in", until(lambda: len(m.pads.by_path) == 2, 3))
mark = live.mark()
tap("b", sticks)
now_says = says()
check(f"a button of its: the screen says what its sticks and buttons do instead ({now_says})",
      now_says == {"L2": "Slow pointer", "L1": "Back", "pad": "Arrow keys", "L3": "Keyboard", "select": "Esc",
                   "R2": "Fast pointer", "R1": "Forward", "X": "Middle click", "Y": "Enter", "A": "Click",
                   "B": "Right click", "R3": "Shortcuts", "START": "Start menu"})
push(lx=1.0)
time.sleep(0.5)
push(lx=0)
time.sleep(0.15)
got = live.did(mark)
far = B.moved(got)[0]
check(f"its left stick all the way right for half a second: the pointer, across ({far})", 550 <= far <= 1100
      and B.moved(got)[1:] == (0, 0, 0))
mark = live.mark()
down("l2", sticks)
push(lx=1.0)
time.sleep(0.5)
push(lx=0)
up("l2", sticks)
time.sleep(0.15)
slow = B.moved(live.did(mark))[0]
check(f"...with L2 held: slowly ({slow})", 0.2 * far <= slow <= 0.42 * far)
mark = live.mark()
push(ry=-1.0)
time.sleep(0.5)
push(ry=0)
time.sleep(0.15)
check(f"...the right one up: the wheel, up ({B.moved(live.did(mark))})", 4 <= B.moved(live.did(mark))[2] <= 9
      and B.moved(live.did(mark))[:2] == (0, 0))
mark = live.mark()
down("l", sticks)
check("...L1: Alt and Left, held as long, and said", until(lambda: live.held()[1] == {0x82, 0xD8}, 2)
      and cells()["said"] == ("Back", "Alt + Left", True) and cells()["l"][2] is True)
up("l", sticks)
down("up", sticks)
check("...its d-pad: an arrow key", until(lambda: live.held()[1] == {0xDA}, 2))
up("up", sticks)
down("left")
check("...the case's d-pad is still the pointer's", until(lambda: B.moved(live.did(mark))[0] < 0, 2)
      and until(lambda: live.held()[1] == set(), 2))
up("left")
tap("b", sticks)
push(lx=1.0)
time.sleep(0.2)
plugged.remove(sticks)
sticks.unplug()
until(lambda: len(m.pads.by_path) == 1, 3)
time.sleep(0.2)
mark = live.mark()
time.sleep(0.3)
check("...unplugged with its stick pushed: let go of there", not live.did(mark)["MV"] and live.held() == (set(), set()))
sticks = Dev("/dev/input/event8", "Stick pad", sticks.keys, sticks.absaxes)
plugged.append(sticks)
until(lambda: len(m.pads.by_path) == 2, 3)
tap("b", sticks)

# ---- HOME: the menu, a TV's ------------------------------------------------------------------------------------------
mark = live.mark()
tap("home", sticks)
check("HOME tapped: the menu, and nothing's sent while it's open (the board says so: yellow)",
      until(lambda: page() == "menu", 2) and until(lambda: live.did(mark)["L"][-1:]
                                                   and live.did(mark)["L"][-1][2:] == (20, 12, 0), 2))
c = cells()
check(f"...its rows ({[c[k][:2] for k in sorted(c) if k.startswith('row')]})",
      [c[f"row{k}"][:2] for k in range(5)] == [("Keyboard", ""), ("Shortcuts", ""), ("Mode", "PC"),
                                               ("Pointer speed", "100%"), ("Stop controlling", "")]
      and "row5" not in c and c["row0"][-1] is True)
FB.last.convert("RGB").save(S + "/menu.png")
mark = live.mark()
tap("down", sticks, times=3)
tap("right", sticks, times=2)
check("...down to the pointer's speed, and right twice: 120%, kept, as the web page's slider has it",
      cells()["row3"][1] == "120%" and m.setting("pointer_speed") == "120" and m.pilot_out.speed == 120
      and m.web_state()["mouse"]["speed"] == 120)
down("left", sticks)
time.sleep(1.6)
up("left", sticks)
check(f"...left, held: on and on down, no further than the least there is ({cells()['row3'][1]})",
      cells()["row3"][1] == "20%")
web(cmd="settings", key="pointer_speed", value=100)
push(ly=1.0)
push(ly=0)
time.sleep(0.1)
check("...the stick's up and down the menu too", cells()["row4"][-1] is True)
push(ly=-1.0)
time.sleep(0.45)
push(ly=0)
time.sleep(0.1)
ran_on = [cells()[f"row{k}"][-1] for k in range(5)].index(True)
check(f"...and held, it goes on (row {ran_on})", ran_on in (0, 1, 2))
got = live.did(mark)
check("...none of it reaches the computer", not got["KP"] and not got["MP"] and not got["MV"])
push(ly=-1.0)
plugged.remove(sticks)
sticks.unplug()
until(lambda: len(m.pads.by_path) == 1, 3)
at = [k for k, v in cells().items() if k.startswith("row") and v[-1]]
time.sleep(0.6)
check(f"...unplugged with its stick held up: the menu doesn't go on by itself ({at})",
      at == [k for k, v in cells().items() if k.startswith("row") and v[-1]])
sticks = Dev("/dev/input/event8", "Stick pad", sticks.keys, sticks.absaxes)
plugged.append(sticks)
until(lambda: len(m.pads.by_path) == 2, 3)
tap("b", sticks)
check("...B: back to the buttons", page() == "main" and until(lambda: live.did(mark)["L"][-1][2:] == (0, 20, 0), 2))
tap("home", sticks)
tap("down", sticks, times=2)
tap("a", sticks)
check("...A on Mode: a TV's, there and then",
      until(lambda: [k[2] for k in live.did(mark)["K"][-1:]] == ["1"], 2)
      and cells()["row2"][1] == "TV" and "row4" not in cells() and page() == "menu")
tap("home", sticks)
until(lambda: page() == "main", 2)
now_says = says()
check(f"...HOME shuts it; what the buttons do on a TV ({now_says})",
      now_says == {"L2": "Channel \u2212", "L1": "Volume \u2212", "pad": "Arrow keys", "L3": "Mute", "select": "Source",
                   "R2": "Channel +", "R1": "Volume +", "X": "TV settings", "Y": "Play / pause", "A": "Select",
                   "B": "Back", "R3": "Channel list", "START": "Smart Hub"}
      and cells()["mode"] is True and cells()["dial0"][2] == "Arrows" and cells()["dial1"][2] == "Volume"
      and bottom() == "HOME Menu HOME \u00d72 PC mode Hold HOME Let go")
mark = live.mark()
tap("a", sticks)
tap("l3", sticks)
push(ly=1.0)
time.sleep(0.1)
push(ly=0)
time.sleep(0.15)
check(f"...A: Enter; the left stick pressed in: Mute; pushed down: an arrow, once, and said "
      f"({live.typed(mark)!r}, {cells()['said']})", live.typed(mark) == "\n<f8><down>"
      and cells()["said"] == ("Down", "", True) and not live.did(mark)["MV"])
tap("b")
now_says = says()
c = cells()
check(f"...a controller with no stick: its d-pad's the arrow keys, and there are no sticks to show ({now_says['pad']})",
      now_says["pad"] == "Arrow keys" and "dial0" not in c and "dial1" not in c and now_says["L"] == "Volume \u2212"
      if len(m.pads.by_path) == 1 else now_says["pad"] == "Arrow keys" and "dial0" not in c)
tap("home", sticks, times=2)
check("HOME twice: a computer's again", until(lambda: not m.pilot_out.tv and page() == "main", 2)
      and until(lambda: live.did(mark)["K"][-1:] and live.did(mark)["K"][-1][2] == "0", 2))
live.boot()
check("the board's own BOOT button: a TV's", until(lambda: m.pilot_out.tv and cells()["mode"] is True, 2))
live.boot()
check("...and again: a computer's", until(lambda: not m.pilot_out.tv, 2))

# ---- the keyboard ----------------------------------------------------------------------------------------------------
mark = live.mark()
tap("b", sticks)
time.sleep(0.2)
mark = live.mark()
tap("l3", sticks)
check("the left stick pressed in: a keyboard, and what's typed on it shows on it", until(lambda: page() == "type", 2)
      and cells()["words"] == ("", False)
      and bottom() == "A Type B Delete X Space Y Shift START Enter L2 Click SEL Close")


def pick(key, dev=sticks):
    """The d-pad, to a key of the keyboard: down or up to its row, then along it."""
    row = next(r for r, keys in enumerate(m.mouse_keys()) if any(k[0] == key for k in keys))
    for _ in range(8):
        if m.mouse_ui.row == row:
            break
        tap("down" if (row - m.mouse_ui.row) % 6 <= 3 else "up", dev, hold=0.02)
    keys = [k[0] for k in m.mouse_keys()[row]]
    for _ in range(12):
        at = keys.index(m.mouse_here()[0][0])
        if keys[at] == key:
            return True
        tap("right" if (keys.index(key) - at) % len(keys) <= len(keys) // 2 else "left", dev, hold=0.02)
    return False


ok = True
for key in "hi":
    ok = pick(key) and ok
    tap("a", sticks)
check(f"...letters, with the d-pad and A ({live.typed(mark)!r}, {cells()['words']}); the key it's on is red",
      ok and until(lambda: live.typed(mark) == "hi", 2) and cells()["words"][0] == "hi" and red() > 800)
tap("x", sticks)
tap("y", sticks)
shifted = [v[0] for k, v in cells().items() if k.startswith("key1.")]
pick("q")
tap("a", sticks)
pick("w")
tap("a", sticks)
check(f"...X a space, Y Shift for the next letter ({live.typed(mark)!r})", shifted == list("QWERTYUIOP")
      and until(lambda: live.typed(mark) == "hi Qw", 2))
tap("b", sticks, times=2)
tap("start", sticks)
check(f"...B takes letters off, START's Enter, and the line starts afresh ({live.typed(mark)!r})",
      until(lambda: live.typed(mark) == "hi Qw\b\b\n", 2) and cells()["words"][0] == "")
mark = live.mark()
FB.parts.clear()
pick("e")
down("a", sticks)
time.sleep(0.8)
up("a", sticks)
time.sleep(0.2)
check(f"...A held: the letter again and again ({live.typed(mark)!r})", live.typed(mark) == "e" * len(live.typed(mark))
      and 4 <= len(live.typed(mark)) <= 8)
mark = live.mark()
on_loop(lambda: setattr(m.mouse_ui, "words", ""))
for keys in (("ctrl", "c"), ("ctrl", "alt", "delete"), ("win",), ("win",), ("SHIFT", "tab"), ("left",), ("SIGNS", "@")):
    for key in keys:
        pick(key)
        tap("a", sticks)
check(f"Ctrl, Alt or Win, then a key: together; Win twice: let be; Shift and Tab; an arrow; the signs "
      f"({live.typed(mark)!r})", until(lambda: live.typed(mark) == "<ctrl+c><ctrl+alt+delete><shift+tab><left>@", 3)
      and m.mouse_ui.signs and cells()["words"][0] == "@")
tap("r2", sticks)
on_loop(lambda: setattr(m.mouse_ui, "shift_at", -9.0))
pick("SHIFT")
tap("a", sticks, hold=0.02, times=2)
mark = live.mark()
for key in "ab1":
    pick(key)
    tap("a", sticks)
check(f"...R2's back to the letters; Shift twice quickly: all of them, and the other signs on the numbers "
      f"({live.typed(mark)!r})", not m.mouse_ui.signs and until(lambda: live.typed(mark) == "AB!", 2)
      and m.mouse_ui.lock)
tap("y", sticks)
check("...Y: not any more", not m.mouse_ui.lock and not m.mouse_ui.shift)
mark = live.mark()
push(lx=0.8)
time.sleep(0.3)
down("l2", sticks)
time.sleep(0.2)
up("l2", sticks)
push(lx=0)
tap("l", sticks)
time.sleep(0.1)
got = live.did(mark)
check(f"the left stick's still the pointer there, L2 clicks and L1 is an arrow ({B.moved(got)}, {got['MP']}, "
      f"{live.typed(mark)!r})", B.moved(got)[0] > 40 and [b for _, b in got["MP"]] == [1]
      and live.typed(mark) == "<left>" and page() == "type")
mark = live.mark()
touch("mouse", "key", 2, 3)
touch("mouse", "key", 4, 2)
touch("mouse", "key", 5, 0)
check(f"keys tapped, on the web page's copy of the screen (or a touch screen): typed ({live.typed(mark)!r})",
      until(lambda: live.typed(mark) == "f <esc>", 2))
live.tell("leds 2")
check("Caps Lock on, on the computer: said", until(lambda: cells()["words"][1] is True, 2))
live.tell("leds 0")
until(lambda: cells()["words"][1] is False, 2)

# the web page's box, and a real keyboard
mark = live.mark()
kb = m.web_state()["kb"]
check(f"the web page has a box for it ({kb})", kb == {"title": "Type on Desk PC", "text": "", "limit": 500,
                                                      "computer": True})
for text in ("h", "hello wrold", "hello world", "Oh, hello world"):
    web(cmd="type", text=text, enter=False)
until(lambda: after(live.typed(mark)) == "Oh, hello world", 5)
check(f"what's typed in it is typed on the computer, and what's changed in it is put right there "
      f"({live.typed(mark)!r})", after(live.typed(mark)) == "Oh, hello world"
      and live.typed(mark).startswith("hello wrold\b") and cells()["words"][0] == "Oh, hello world"
      and m.web_state()["kb"]["text"] == "Oh, hello world")
mark = live.mark()
out = web(cmd="type", text="Oh, hello world\u2019s", enter=True)
check(f"...Enter: the rest, then Enter; and the box is empty ({live.typed(mark)!r})",
      out == {"ok": True} and until(lambda: live.typed(mark) == "'s\n", 2) and m.web_state()["kb"]["text"] == "")
check("...not words: refused", web(cmd="type", text=7) == {"error": "Bad request"})
tap("select", sticks)
time.sleep(0.2)
check("SELECT: back to the buttons, and no box", page() == "main" and m.web_state()["kb"] is None
      and "error" in web(cmd="type", text="x"))
plugged.append(typer)
time.sleep(0.4)
tap("home", sticks)
tap("a", sticks)
until(lambda: page() == "type", 2)
time.sleep(0.4)
mark = live.mark()
for code, shift in ((e.KEY_H, 1), (e.KEY_I, 0), (e.KEY_SPACE, 0), (e.KEY_BACKSPACE, 0), (e.KEY_1, 1), (e.KEY_ENTER, 0)):
    typer.send(*([(e.EV_KEY, e.KEY_LEFTSHIFT, 1)] if shift else []), (e.EV_KEY, code, 1), (e.EV_KEY, code, 0),
               *([(e.EV_KEY, e.KEY_LEFTSHIFT, 0)] if shift else []))
    time.sleep(0.05)
check(f"the menu's Keyboard; and a real keyboard here types there too while it's up ({live.typed(mark)!r})",
      until(lambda: live.typed(mark) == "Hi \b!\n", 3))
typer.send((e.EV_KEY, e.KEY_ESC, 1), (e.EV_KEY, e.KEY_ESC, 0))
check("...its Esc shuts the page", until(lambda: page() == "main", 2) and until(lambda: not m.keyreader.running, 2))
plugged.remove(typer)
typer.unplug()

# ---- the shortcuts ---------------------------------------------------------------------------------------------------
time.sleep(0.4)
mark = live.mark()
tap("r3", sticks)
until(lambda: page() == "short", 2)
c = cells()
check(f"the right stick pressed in: shortcuts ({c['tabs'][0]}); the first page's, and their keys",
      c["tabs"] == (("Windows", "Edit", "Browser", "Media", "Open", "Apple", "TV"), 0)
      and c["tile0"] == ("Switch app", "Alt + Tab", True) and c["tile11"] == ("Clipboard", "Win + V", False)
      and bottom() == "A Send L1 R1 Page B Back")
FB.last.convert("RGB").save(S + "/shortcuts.png")
tap("down", sticks)
tap("right", sticks)
tap("a", sticks)
check(f"...down, right, A: Files, sent, and said ({live.typed(mark)!r}, {bottom()!r})",
      until(lambda: live.typed(mark) == "<win+e>", 2) and bottom() == "Sent Files" and page() == "short")
tap("r", sticks, times=2)
tap("l", sticks)
tap("a", sticks)
check("...R1 R1 L1: Edit; A: Copy", until(lambda: live.typed(mark) == "<win+e><ctrl+c>", 2)
      and cells()["tabs"][1] == 1)
tap("up", sticks)
tap("left", sticks)
at = [k for k, v in cells().items() if k.startswith("tile") and v[2]]
check(f"...up from the top row and back from the first: round to the last ({at})", at == ["tile5"] or at == ["tile8"])
touch("mouse", "tab", 4)
until(lambda: cells()["tabs"][1] == 4, 2)
mark = live.mark()
touch("mouse", "tile", 0)
check(f"tapped: a page, then a shortcut of it that opens a page ({live.typed(mark)!r})",
      until(lambda: live.typed(mark) == "<win+r>https://www.youtube.com\n", 4))
web(cmd="swipe", x=-0.4, y=0.0)
check("...a swipe left: the next page", until(lambda: cells()["tabs"][1] == 5, 2))
tap("b", sticks)
check("B: back to the buttons", until(lambda: page() == "main", 2))
on_loop(lambda: m.mouse_mode())
tap("home", sticks)
tap("down", sticks)
tap("a", sticks)
check("...from the menu too; on a TV, its own page first", until(lambda: page() == "short", 2)
      and cells()["tabs"][0][0] == "TV" and cells()["tile0"][0] == "Smart Hub")
tap("home", sticks)
check("...HOME: back to the buttons, from any page; and HOME, another button and HOME again, however quick, isn't "
      "HOME twice", until(lambda: page() == "main", 2) and m.pilot_out.tv)
on_loop(lambda: m.mouse_mode())

# ---- the web page's remote, and taps ---------------------------------------------------------------------------------
mark = live.mark()
out = web(cmd="press", button="right", hold="down")
time.sleep(0.4)
check(f"the web page's remote, a button held: held there as long ({out})", out == {"ok": True, "held": True}
      and B.moved(live.did(mark))[0] > 5
      and web(cmd="press", button="right", hold="still") == {"ok": True, "held": True})
web(cmd="press", button="right", hold="up")
time.sleep(0.2)
mark = live.mark()
web(cmd="press", button="b", hold="down")
web(cmd="press", button="b", hold="up")
time.sleep(0.2)
check("...its B is the computer's right button, and doesn't let go of it",
      [b for _, b in live.did(mark)["MP"]] == [2] and m.pilot_on() and live.held() == (set(), set()))
tap("b", sticks)                                       # (the controller with sticks in hand again: L1's Back)
until(lambda: "L1" in says(), 2)
mark = live.mark()
touch("mouse", "press", "l")
check(f"a tap on what a button does, on the copy of the screen: it does what that says, whatever the page's own "
      f"remote would ({live.typed(mark)!r})", until(lambda: live.typed(mark) == "<alt+left>", 2) and "L1" in says())
time.sleep(0.15)
touch("mouse", "press", "up")
time.sleep(0.15)
touch("mouse", "press", "y")
check(f"...an arm of the d-pad, and Y ({live.typed(mark)!r})",
      until(lambda: live.typed(mark) == "<alt+left><up>\n", 2))
touch("mouse", "press", "r3")
check("...R3: the shortcuts", until(lambda: page() == "short", 2))
web(cmd="press", button="home")
until(lambda: page() == "main", 2)
time.sleep(0.6)
touch("mouse", "mode")
check("...the pill in the middle: a TV's", until(lambda: m.pilot_out.tv, 2))
touch("mouse", "mode")
until(lambda: not m.pilot_out.tv, 2)
mark = live.mark()
web(cmd="scroll", x=0, y=2)
time.sleep(0.5)
check(f"...the wheel turned over the copy of the screen: the computer's ({B.moved(live.did(mark))})",
      -3 <= B.moved(live.did(mark))[2] <= -1)
touch("mouse", "menu")
until(lambda: page() == "menu", 2)
touch("mouse", "row", 3, "right")
check("...the menu: the pointer's speed, up", until(lambda: m.setting("pointer_speed") == "110", 2)
      and page() == "menu")
touch("mouse", "row", 3, "left")
until(lambda: m.setting("pointer_speed") == "100", 2)
web(cmd="tap", x=0.05, y=0.5)
check("...a tap beside it: shut", until(lambda: page() == "main", 2))
mouse = m.web_state()["mouse"]
SLIDER = {"least": 20, "most": 300, "step": 10, "usual": 100}
check(f"the web page's told a computer's in hand, how fast its pointer goes, and what its slider can make that "
      f"({mouse})", mouse == dict(SLIDER, name="Desk PC", tv=False, speed=100, speeds=True))
bad = [web(cmd="settings", key="pointer_speed", value=v) for v in (19, 301, "fast", None, 99.5, True, [150])]
check(f"...not a speed there is: said, and nothing changes ({bad[0]})",
      all(b == {"error": "From 20% to 300%"} for b in bad) and m.setting("pointer_speed") == "100")

# ---- what the board says ---------------------------------------------------------------------------------------------
live.tell("usb 1 1")
check(f"the computer asleep: said ({bottom()!r})",
      until(lambda: bottom() == "The computer's asleep. Press A to wake it.", 3))
mark = live.mark()
tap("a", sticks)
check("...A: it's woken", until(lambda: live.did(mark)["WAKE"], 2))
live.tell("usb 0 0")
check("...the board getting through to no computer: said",
      until(lambda: bottom().startswith("The board isn't getting through to a computer"), 3))
live.tell("usb 1 0")
check("...and as ever again", until(lambda: bottom().startswith("HOME Menu"), 3))
live.p.send_signal(signal.SIGSTOP)
check("the board stops answering: said, three seconds on", until(lambda: "help" in cells(), 6) and m.pilot_on()
      and cells()["help"][0] == "Not responding" and cells()["top"][1:3] == (False, 0))
FB.last.convert("RGB").save(S + "/quiet.png")
tap("home", sticks)
tap("a", sticks)
until(lambda: page() == "type", 2)
web(cmd="type", text="lost", enter=False)
check("...something typed meanwhile: said not to have got through",
      until(lambda: bottom() == "That didn't get through", 5))
live.p.send_signal(signal.SIGCONT)
tap("home", sticks)
check("...answers again: in touch", until(lambda: "said" in cells(), 4) and now_on())
time.sleep(0.6)
mark = live.mark()
down("a", sticks)
time.sleep(0.2)
toasts.clear()
down("home", sticks)
time.sleep(0.8)
held = cells()["bottom"][2]
check(f"HOME held two seconds: a bar fills up as it's held ({held}), then it's let go of, and said",
      0.2 <= held <= 0.7 and until(lambda: not m.pilot_on() and "Stopped controlling Desk PC" in toasts, 4))
up("home", sticks)
up("a", sticks)
check("...the board's told: everything held there is let go of, and it's free",
      until(lambda: live.held() == (set(), set()) and live.did()["L"][-1][2:] == (0, 0, 20), 2))
check(f"...and the list's back with it on it at once ({rows()})",
      until(lambda: [r[0] for r in rows()] == ["Desk PC"], 1.5) and m.view == "list"
      and m.web_state()["mouse"] is None and m.mouse_ui is None)
tap("b", sticks)
check(f"...its buttons are its own again: B is back, from the list ({m.view}, {m.tab})",
      until(lambda: m.tab != pi or m.view != "list", 2))
on_loop(open_pilot)
until(lambda: [r[0] for r in rows()] == ["Desk PC"], 3)

# from the menu; the web page's Home; a button held as it begins
tap("a", sticks)
until(now_on, 3)
tap("home", sticks)
tap("up", sticks)
tap("a", sticks)
check("the menu's Stop controlling: let go of", until(lambda: not m.pilot_on(), 2) and m.view == "list")
until(lambda: [r[0] for r in rows()] == ["Desk PC"], 3)
tap("a", sticks)
until(now_on, 3)
mark = live.mark()
web(cmd="open", home=True)
check("the web page's Home: let go of, and the board's told", until(lambda: not m.pilot_on() and m.view == "home", 3)
      and until(lambda: live.did()["L"][-1][2:] == (0, 0, 20), 2))
on_loop(open_pilot)
until(lambda: [r[0] for r in rows()] == ["Desk PC"], 3)

# ---- one of your own shortcuts.txt -----------------------------------------------------------------------------------
open(S + "/shortcuts.txt", "w").write("""[Work]
Greet = text:Dear Sam,; enter; enter
Lock = win+l
[PC buttons]
Y = text:ok
START = shortcuts
X =
[TV buttons]
START = home
R3 = florp
""")
tap("a", sticks)
until(now_on, 3)
tap("y", sticks)
now_says = says()
check(f"static/shortcuts.txt: what the buttons do where it says ({now_says}); what's wrong in it said ({bottom()!r})",
      now_says["START"] == "Shortcuts" and now_says["Y"] == "Shortcut" and "X" not in now_says
      and now_says["A"] == "Click" and bottom() == "shortcuts.txt line 10: florp")
mark = live.mark()
tap("start", sticks)
until(lambda: page() == "short", 2)
c = cells()
check(f"...its pages, in place of those it comes with ({c['tabs'][0]})", c["tabs"][0] == ("Work",)
      and c["tile0"] == ("Greet", "Dear Sam,", True) and c["tile1"][:2] == ("Lock", "Win + L"))
tap("a", sticks)
check(f"...sent ({live.typed(mark)!r})", until(lambda: live.typed(mark) == "Dear Sam,\n\n", 3))
on_loop(lambda: m.pilot_stop())
os.remove(S + "/shortcuts.txt")

# ---- a board with an older sketch ------------------------------------------------------------------------------------
old = OldBoard(OLD_PC)
check(f"a board with an older sketch: listed, and it can't be named from here ({[r[0] for r in rows()]})",
      until(lambda: [r[0] for r in rows()] == ["Attic", "Desk PC"], 4))
on_loop(lambda: (m.sels.__setitem__(pi, 0), setattr(m, "dirty", True)))
check("...", m.list_hints() == [("A", "Control it"), ("X", "Use as a TV remote"), ("B", "Back")])
tap("a", sticks)
until(now_on, 3)
tap("b", sticks)
now_says = says()
check(f"...controlled: what that sketch says its buttons do; no keyboard or shortcuts on them; and why, said "
      f"({now_says}, {bottom()!r})",
      now_says == {"L2": "Slow pointer", "L1": "Back", "pad": "Arrow keys", "select": "Esc", "R2": "Fast pointer",
                   "R1": "Forward", "X": "Middle click", "Y": "Enter", "A": "Click", "B": "Right click",
                   "START": "Start menu"} and bottom() == SM.OLD_BOARD)
down("a", sticks)
check("...A: held there, by its name", until(lambda: old.held() == (["A"], 0, 100), 2))
up("a", sticks)
until(lambda: old.held()[0] == [], 2)
tap("home", sticks)
c = cells()
check("...the menu: paused there; the keyboard and the shortcuts not to be had",
      c["row0"][:2] == ("Keyboard", "New sketch needed") and c["row0"][4] and c["row1"][4] and not c["row2"][4]
      and until(lambda: old.held()[1] == 1, 2))
tap("a", sticks)
check(f"...picked: said ({bottom()!r})", bottom() == SM.FLASH_IT and page() == "menu")
with open(os.path.join(ROOT, "esp32", "pietato_mouse", "pietato_mouse.ino"), encoding="utf-8") as sketch:
    sketch = sketch.read()
check("...both say how the new one's told from it, and it is: on its first line, and as the board starts",
      '"version 2"' in SM.OLD_BOARD and '"version 2"' in SM.FLASH_IT
      and sketch.splitlines()[0].endswith("version 2") and 'printf("Pietato Mouse, version 2: ' in sketch)
tap("b", sticks)
time.sleep(0.5)
tap("home", sticks, times=2)
check("...HOME twice: it's asked to be a TV's, and it is; what it says its keys are for",
      until(lambda: m.pilot_out.tv and says().get("L1") == "Volume down", 3) and says()["A"] == "Select"
      and cells()["dial0"][2] == "Move")
old.says = OLDEST
check("the first sketch there was: a computer's and only that, with no speed for its pointer",
      until(lambda: "mode" not in cells() and not m.pilot_out.tv, 3) and "HOME \u00d72" not in bottom())
tap("home", sticks)
c = cells()
check("...in the menu too", [c[k][0] for k in sorted(c) if k.startswith("row")] == ["Keyboard", "Shortcuts",
                                                                                   "Stop controlling"]
      and m.web_state()["mouse"]["speeds"] is False)
on_loop(lambda: m.pilot_stop())
until(lambda: [r[0] for r in rows()] == ["Attic", "Desk PC"], 3)
old.close()
until(lambda: [r[0] for r in rows()] == ["Desk PC"], 4)

# held as it begins: not left held in the menus here
on_loop(lambda: m.sels.__setitem__(pi, 0))
down("down")
time.sleep(0.05)
tap("a", sticks)
until(m.pilot_on, 2)
up("down")
on_loop(lambda: m.pilot_stop())
time.sleep(0.8)
check("a d-pad held as it begins, let go of since: nothing's held in the menus here", m.sels.get(pi) == 0
      and not m.pilot_on() and m.view == "list")

# ---- every page, on every size of screen -----------------------------------------------------------------------------
import pitato.fine as fine  # noqa: E402


def overlap(a, b):
    return a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1


class Pad:
    """A pretend controller, as the pages look at one: with sticks that can be pressed in, or with none."""
    kind, path = "gamepad", "/dev/x"

    def __init__(self, more):
        self.more, self.sticks = more, {0: "lx", 1: "ly", 3: "rx", 4: "ry"} if more else {}

    def dpad_apart(self):
        return self.more

    def has_button(self, b):
        return self.more or b not in ("l2", "r2")

    def has_thumbs(self):
        return self.more


def all_sizes():
    """Every page drawn at every size a screen's menus are, finely too, on both kinds of controller: what's wrong."""
    bad, pads, was_fb, shots = [], m.pads.by_path, m.fb, 0
    at = dict(M.read_here(b'{"t":"here","v":2,"name":"' + b"A long name for a PC " * 2 + b'"}'), addr=AT)
    for (w, h), s, more, tv in [(size, s, more, tv) for size, s in (((640, 480), 1), ((480, 560), 1), ((560, 480), 1),
                                                                   ((720, 720), 1), ((800, 480), 1), ((1024, 768), 1),
                                                                   ((960, 540), 2), ((1280, 720), 1))
                                for more in (True, False) for tv in (False, True)]:
        fine.set_scale(s)
        m.pads.by_path = {"/dev/x": Pad(more)}
        m.fb = FB()
        m.fb.w, m.fb.h, m.mouse_pen = w, h, None
        m.mouse_ui = SM.MouseUi(K.read_shortcuts()[0])
        m.pilot_out = M.MouseOut(AT, at["name"], dict(at, tv=tv), style=m.mouse_style(Pad(more)), me="Den",
                                 send=lambda data: None)
        m.pilot_out.state, m.pilot_out.heard = "on", time.monotonic()
        m.msg = ""
        for page_ in ("main", "type", "short", "menu"):
            if page_ != "main":
                m.mouse_open("main")
                m.mouse_open(page_)
            if page_ == "short":
                m.mouse_ui.tab = 2
            m.taps_new = []
            m.render_mouse()
            shots += 1
            pen, what = m.mouse_pen[1], f"{w}x{h} {'sticks' if more else 'case'} {'TV' if tv else 'PC'} {page_}"
            made = {"main": m.mouse_main_cells, "type": m.mouse_type_cells, "short": m.mouse_short_cells,
                    "menu": m.mouse_menu_cells}[page_](pen, m.pilot_out, m.mouse_ui, time.monotonic())
            boxes = [(c[0], pen.place(c[1])) for c in made]
            boxes = [(n, (x, y, x + bw, y + bh)) for n, (x, y, bw, bh) in boxes]
            bad += [f"{what}: {n} off the edge {b}" for n, b in boxes if min(b[:2]) < 0 or b[2] > w or b[3] > h]
            plain = [(n, b) for n, b in boxes if n != "panel"]
            bad += [f"{what}: {n1} over {n2}" for k, (n1, b1) in enumerate(plain) for n2, b2 in plain[k + 1:]
                    if overlap(b1, b2)]
            bad += [f"{what}: tapped off the edge {b}" for b, _ in m.taps_new if min(b[:2]) < 0 or b[2] > w + 1
                    or b[3] > h + 1]
            pic = FB.last
            if pic.size != (w, h):
                bad.append(f"{what}: drawn {pic.size}")
    m.pads.by_path, m.fb, m.mouse_pen, m.pilot_out, m.mouse_ui = pads, was_fb, None, None, None
    fine.set_scale(1)
    m.dirty = True
    return bad, shots


bad, shots = on_loop(all_sizes, 90)                    # (a hundred and more: a slow machine takes a while)
check(f"every page at eight sizes of screen, for both kinds of controller, a computer's and a TV's ({shots} of them): "
      f"nothing off the edge, nothing over anything else ({bad[:4]})", not bad and shots == 128)
check(f"nothing went wrong on the main loop ({errors})", not errors)

# ---- the web page in a browser ---------------------------------------------------------------------------------------
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from werkzeug.serving import make_server  # noqa: E402
server = g.serve_control(m, control, port=0, key="k" * 32)
sys.path.append(ROOT + "/pitato")
import webui  # noqa: E402
webui.HOME = GPI; webui.STATIC = S + "/static"; os.makedirs(webui.STATIC + "/fonts")
for f in os.listdir(ROOT + "/static/fonts"):
    shutil.copy(ROOT + "/static/fonts/" + f, webui.STATIC + "/fonts/")
webui.FONTS_DIR = webui.STATIC + "/fonts"
open(S + "/control-key", "w").write("k" * 32)
webui.THUMBS = S + "/thumbs"; webui.STATE_FILE = g.STATE_FILE; webui.NET_ROOT = g.NET_ROOT
webui.CONTROL = ("127.0.0.1", server.server_address[1]); webui.CONTROL_KEY = S + "/control-key"
site = make_server("127.0.0.1", 0, webui.app, threaded=True)
threading.Thread(target=site.serve_forever, daemon=True).start()
check("the web page's Settings has shortcuts.txt among the files to edit", "shortcuts.txt" in webui.SETTINGS_FILES)
try:
    from playwright.async_api import async_playwright
except ImportError:                                    # (not on this Python: the Pi's side is tested above)
    async_playwright = None
LOOK = """(() => {
  const q = (s) => document.querySelector(s), shown = (x) => !!x && x.offsetParent !== null;
  const inp = q('#mouseSpeed'), card = q('#mouseCard').getBoundingClientRect();
  const says = q('#mouseSpeedV').getBoundingClientRect(), box = q('#typeIn');
  return {card: shown(q('#mouseCard')), name: q('#mouseName').textContent, row: shown(q('#mouseSpeedRow')),
          old: shown(q('#mouseOld')), note: q('#mouseOld').textContent.replace(/\\s+/g, ' '),
          value: inp.value, says: q('#mouseSpeedV').textContent, range: [inp.min, inp.max, inp.step],
          focus: document.activeElement === inp, state: (SCR.state && SCR.state.mouse) || null,
          fits: says.right <= card.right + 1 && document.documentElement.scrollWidth <= window.innerWidth,
          typer: shown(q('#typer')), label: q('#typeLabel').textContent, text: box.value,
          inBox: document.activeElement === box, go: q('#typer .ty-go').textContent, no: q('#typeNo').textContent,
          toasts: [...document.querySelectorAll('.toast')].map((t) => t.textContent)};
})()"""
CARD, SPEED = "document.querySelector('#mouseCard')", "document.querySelector('#mouseSpeed')"


async def wait(pg, js, secs=10):
    try:
        await pg.wait_for_function(js, timeout=secs * 1000)
        return True
    except Exception:
        return False


async def off(fn, *args, **k):
    return await asyncio.to_thread(fn, *args, **k)


async def page_part():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 900})
        oops = []
        pg.on("pageerror", lambda ex: oops.append(str(ex)))
        await pg.goto(f"http://127.0.0.1:{site.server_port}/#screen")
        ok = await wait(pg, "typeof SCR !== 'undefined' && SCR.state && SCR.state.mode === 'media'")
        got = await pg.evaluate(LOOK)
        check(f"the web page, with nothing in hand on the Pi: no word of a pointer ({got['state']})",
              ok and not got["card"] and got["state"] is None)
        await off(tap, "a", sticks)
        ok = await wait(pg, f"!{CARD}.hidden")
        got = await pg.evaluate(LOOK)
        check(f"a computer picked on the Pi: under the page's remote, its name, and its pointer's speed on a slider "
              f"({got['name']}, {got['value']}, {got['says']}, {got['range']})",
              ok and got["card"] and got["name"] == "Desk PC" and got["row"] and not got["old"]
              and (got["value"], got["says"]) == ("100", "100%") and got["range"] == ["20", "300", "10"]
              and got["fits"])
        await pg.locator("#mouseCard").scroll_into_view_if_needed()
        box = await pg.locator("#mouseSpeed").bounding_box()
        y = box["y"] + box["height"] / 2
        await pg.mouse.move(box["x"] + 8 + (box["width"] - 16) * (80 / 280), y)
        await pg.mouse.down()
        await pg.mouse.move(box["x"] + 8 + (box["width"] - 16) * 0.8, y, steps=6)
        mid, kept_mid = await pg.evaluate(LOOK), m.setting("pointer_speed")
        await pg.mouse.up()
        await wait(pg, f"document.activeElement !== {SPEED}", 3)
        got = await pg.evaluate(LOOK)
        v = int(got["value"])
        check(f"the slider dragged up: its number follows as it goes ({mid['says']}), the Pi's told when it's let go "
              f"of and not before ({kept_mid}, then {v}), and the computer's pointer with it; the keyboard isn't left "
              f"on it",
              200 <= v <= 290 and v % 10 == 0 and int(mid["value"]) > 100 and kept_mid == "100"
              and await off(until, lambda: m.setting("pointer_speed") == str(v) and m.pilot_out.speed == v, 4)
              and not got["focus"])
        await asyncio.sleep(3.5)                       # (the Pi's asked how it is a few times meanwhile)
        got = await pg.evaluate(LOOK)
        check(f"...it stays where it was put ({got['value']})", got["value"] == str(v) and got["state"]["speed"] == v)
        await pg.focus("#mouseSpeed")
        await pg.keyboard.press("ArrowLeft")
        came = await off(until, lambda: m.setting("pointer_speed") == str(v - 10), 4)
        got = await pg.evaluate(LOOK)
        check(f"the keyboard's arrows on it: a step each ({got['value']}); it stays on it till Enter",
              came and got["value"] == str(v - 10) and got["focus"])
        await pg.keyboard.press("Enter")
        web(cmd="settings", key="pointer_speed", value=100)
        # typing on the computer
        await off(tap, "l3", sticks)
        ok = await wait(pg, "document.querySelector('#typer').offsetParent !== null")
        got = await pg.evaluate(LOOK)
        check(f"the keyboard opened on the Pi: a box here to type on the computer with ({got['label']}, {got['go']}, "
              f"{got['no']})", ok and got["label"] == "Type on Desk PC" and got["text"] == ""
              and (got["go"], got["no"]) == ("Enter", "Close"))
        mark = live.mark()
        await pg.click("#typeIn")
        await pg.keyboard.type("good mrning", delay=60)
        for _ in range(5):
            await pg.keyboard.press("ArrowLeft")
        await pg.keyboard.type("o")
        ok = await off(until, lambda: after(live.typed(mark)) == "good morning", 5)
        check(f"...typed in it, and put right in its middle: the same on the computer ({live.typed(mark)!r})", ok)
        await pg.keyboard.press("Enter")
        ok = await off(until, lambda: live.typed(mark).endswith("\n"), 4)
        got = await pg.evaluate(LOOK)
        check("...Enter: Enter there; the box is empty, and still being typed in",
              ok and got["text"] == "" and got["inBox"])
        mark = live.mark()
        await pg.keyboard.type("next", delay=60)
        ok = await off(until, lambda: live.typed(mark) == "next", 4)
        got = await pg.evaluate(LOOK)
        check(f"...and on from there ({live.typed(mark)!r})", ok and got["text"] == "next")
        await pg.click("#typeNo")
        ok = await wait(pg, "document.querySelector('#typer').offsetParent === null", 5)
        check("...Close: the box goes, the Pi's keyboard with it, and the computer's still in hand",
              ok and page() == "main" and m.pilot_on() and not oops)
        await off(web, cmd="press", button="home")
        await off(on_loop, lambda: m.pilot_stop())
        ok = await wait(pg, f"{CARD}.hidden", 8)
        check(f"let go of on the Pi: no word of it on the page either ({oops})", ok and not oops)
        await b.close()

if async_playwright is not None:
    asyncio.run(page_part())
else:
    print("(no browser here: the web page isn't looked at)")

done.set()
m.wake()
kitchen.close()
check("the sketch ended as it should", live.stop() == 0)
check(f"nothing went wrong on the main loop, all this while ({errors})", not errors)
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
sys.stdout.flush()
os._exit(0 if all(ok_all) else 1)
