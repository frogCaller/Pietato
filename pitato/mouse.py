"""A computer or a TV worked from a Pietato's buttons, through an ESP32 board plugged into it (esp32/pietato_mouse:
the board is a USB mouse and keyboard to what it's plugged into, which needs nothing put on it). Home > Control
another Pietato lists the boards on your network beside your other Pietatos (screens/pilot.py), and the main loop
sends this one's buttons and sticks to the one picked, as it does to another Pietato (app.py); the web page's remote
too. screens/mouse.py is what's on the screen meanwhile: what every button does, a keyboard, shortcuts.

What goes between them, UDP on MOUSE_PORT, as compact JSON (the board reads a packet by looking for each name in it):
  {"t":"hello","v":2,"sid":7,"name":"Den","ts":81234}   to everyone on the network, and now and then to the one in
                         hand (ts: a number its answer has too, so how long that took is known)
  {"t":"here","v":2,"id":"esp-a1b2c3","kind":"esp32","name":"Desk PC","mode":"pc","usb":"ok","caps":0,"btn":0,
   "busy":"","ts":81234}   its answer: its name, whether it was a computer's (pc) or a TV's (tv) last, whether it's
                         getting through to it (usb: ok, asleep, off), Caps Lock, how often its BOOT button's been
                         pressed while it's controlled (each: a computer's becomes a TV's, or the other way), and who
                         has it, if that's another
  {"t":"h","v":2,"sid":7,"seq":12,"n":"Den","m":"pc","p":0,"s":[120.5,0,0,0],"b":1,"k":["ctrl"],
   "e":[[3,"k","ctrl+c"],[4,"x","6869"],[5,"w",400]]}
                         how things are: sid a number for this go at it, seq one more with each packet (an older
                         one's left alone), m what it is, p 1 while this one's menu is open, s how fast the pointer's
                         going (across, down: pixels a second) and the wheel (up, right: notches a second), b the
                         mouse's buttons held (1 left, 2 right, 4 middle), k the keys held; and e what's done just
                         once, each with a number: keys together, letters typed (their bytes in hex), a wait. Those
                         go again and again till they're answered. ("take":1, at first: from another that has it)
  {"t":"ok","e":5}       ...done, up to that number
  {"t":"name","n":"Desk PC"}   what it's called from now on (it keeps it)
  {"t":"bye","sid":7}    let go of
The board moves the pointer itself, 125 times a second, at the speed it was last told, and lets go of everything
after a second of nothing. So what's held is sent as it changes (and again a moment later: WiFi can lose one), and a
few times a second while it doesn't.

A board with an older sketch works what the buttons do out by itself: it answers with what each is ("map", and what
that's for, "says"), and is sent the buttons held and where the sticks are, {"t":"s","sid":7,"seq":12,"b":["A"],
"ax":{"LX":0.5,"LY":0,"RX":0,"RY":0},"p":0,"speed":150}. It has no keyboard to type on and no shortcuts.

A computer's, from a controller with no stick of its own (a GPi Case's): its d-pad is the left stick, a little way at
first and further the longer it's held, and its L and R the right one (a press: one notch of the wheel). A TV's:
every button as itself, and a stick a key tapped again and again."""
import collections
import json
import math
import os
import random
import select
import socket
import threading
import time

from .inputs import BUTTONS, MEDIA_TOGGLE
from .mousekeys import CLICKS, in_steps, key_steps, KEYS_KNOWN, OWN_DOES, PACES, PC_DOES, plain_letters, TV_DOES, \
    TV_LEFT, TV_RIGHT

MOUSE_PORT = 5566         # the board's (UDP)
MOUSE_ASK = ["255.255.255.255"]   # where a hello goes: everyone on the network
MOUSE_URL = "mouse://"    # a board, where a list has another Pietato's web page: mouse://its address
MOUSE_LOOK = 1.0          # seconds between hellos, while Home > Control another Pietato lists them
MOUSE_KEPT = 7.0          # seconds a board's listed after it last answered
MOUSE_MOST = 8            # boards listed, at most
MOUSE_PACKET = 2048       # bytes: an answer, at most
MOUSE_NAME = 32           # bytes of a name, as a board keeps it
MOUSE_BEAT = 0.25         # seconds between packets while nothing changes (the board lets go after a second of none)
MOUSE_AGAIN = (0.03, 0.1)  # seconds after a change it's sent again
MOUSE_RATE = 0.02         # seconds between packets as a stick moves, at least
MOUSE_RAMP = 0.04         # ...and as the d-pad's push grows
MOUSE_WAITS = 0.05        # ...and while something done once hasn't been answered
MOUSE_ONCE = 12           # of those in a packet, at most
MOUSE_LATE = 2.5          # seconds they're tried for with no answer: a letter that's waited longer isn't wanted now
MOUSE_STUCK = 15.0        # ...and with one, but none of them done (a long text's typed a few letters at a time)
MOUSE_HELLO = 1.0         # seconds between hellos to the board being controlled
MOUSE_QUIET = 3.0         # seconds without an answer before it's said not to be responding
MOUSE_ASK_WAIT = 3.0      # seconds it has to answer at first
MOUSE_TAKE = 1.5          # seconds another's still being taken off it, at first
MOUSE_TAP = 0.05          # seconds a button's held there at least, however quick the press here (a tap on the web
                          # page's copy of the screen is no time at all)
MOUSE_SPEED = 100         # the pointer's speed, a percentage of POINTER_MOST, as it comes
MOUSE_SPEEDS = (20, 300, 10)   # ...and what the web page's slider can make it: the least, the most, and its steps
POINTER_MOST = 1400.0     # pixels a second, with a stick pushed all the way
POINTER_CURVE = 2.0       # more: finer near the middle
POINTER_REST = 0.12       # a stick pushed less than this moves nothing
WHEEL_MOST = 10.0         # the wheel's notches a second, all the way
WHEEL_REST_AT = 0.2
STICK_REST = 10           # of 127: a stick nearer the middle than this is at rest
DPAD_PUSH = 0.3           # the d-pad as the left stick: pushed this far at first (a tap: a few pixels)...
DPAD_TAP = 0.08           # ...for this long at least, however quick the tap
DPAD_HELD, DPAD_GROW = 0.25, 1.0   # ...and held longer than this, further: all the way over this long
WHEEL_TAP = 0.15          # L or R as the right stick: all the way for this long (one notch, at the board's 10 a second)
WHEEL_REST = 0.4          # ...then at rest till it's been held this long
WHEEL_PUSH, WHEEL_GROW = 0.7, 1.5   # ...then this far, and all the way over this long (the page scrolling on)
TAP_FIRST, TAP_AGAIN, TAP_FAST = 0.4, 0.16, 0.09   # a TV's: a stick held taps its key again after this long, then this
                                                   # often, or this often pushed (nearly) all the way
MOUSE_NAMES = {"a": "A", "b": "B", "x": "X", "y": "Y", "up": "UP", "down": "DOWN", "left": "LEFT", "right": "RIGHT",
               "l": "L1", "r": "R1", "l2": "L2", "r2": "R2", "l3": "L3", "r3": "R3", "select": "SELECT",
               "start": "START"}   # a button, as an older sketch has it
DPAD_WAYS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
WHEEL_WAYS = {"l": -1, "r": 1}                 # (the right stick pushed up scrolls up)
STICKS_THERE = {"LS": "ls", "RS": "rs"}        # a stick, where an older sketch says what one's for
SAY_MODE = b'{"t":"mode"}'


# ---- packets ---------------------------------------------------------------------------------------------------------
def hello_packet(sid, me, ts):
    """Who's there? (An older sketch looks no further than the hello.)"""
    return as_sent({"t": "hello", "v": 2, "sid": sid, "name": me, "ts": ts})


def as_sent(msg):
    """A message's bytes, as the board reads them: no spaces, and letters as they are."""
    return json.dumps(msg, separators=(",", ":"), ensure_ascii=False).encode("utf-8", "replace")


def number(v):
    """Where a stick is, as the board reads it: 0, 1, -1, or up to two decimals."""
    v = round(max(-1.0, min(1.0, v)), 2)
    return str(int(v)) if v == int(v) else f"{v:.2f}".rstrip("0")


def pace(v):
    """A speed, as the board reads it: up to one decimal."""
    v = round(v, 1)
    return int(v) if v == int(v) else v


def mouse_packet(sid, seq, buttons, axes, paused=False, speed=None):
    """(An older sketch's.) What's held now (this Pietato's names for the buttons) and where the sticks are (lx, ly,
    rx, ry): a packet's bytes, as the board reads them. speed: the pointer's, a percentage (for one that takes one)."""
    held = ",".join(f'"{there}"' for here, there in MOUSE_NAMES.items() if here in buttons)
    lx, ly, rx, ry = (number(v) for v in axes)
    more = "" if speed is None else f',"speed":{int(speed)}'
    return (f'{{"t":"s","sid":{sid},"seq":{seq},"b":[{held}],"ax":{{"LX":{lx},"LY":{ly},"RX":{rx},"RY":{ry}}},'
            f'"p":{1 if paused else 0}{more}}}').encode()


def hand_packet(sid, seq, me, tv, paused=False, motion=(0, 0, 0, 0), clicks=0, keys=(), once=(), take=False):
    """How things are now, for the board: a packet's bytes. motion: the pointer's speed (across, down) and the
    wheel's (up, right); clicks: the mouse's buttons held; keys: held, by name; once: [(number, kind, value)]."""
    msg = {"t": "h", "v": 2, "sid": sid, "seq": seq, "n": me, "m": "tv" if tv else "pc", "p": 1 if paused else 0,
           "s": [pace(v) for v in motion], "b": clicks, "k": list(keys)}
    if take:
        msg["take"] = 1
    if once:
        msg["e"] = [list(x) for x in once]
    return as_sent(msg)


def mouse_speed(value):
    """A pointer speed, as the web page sends it or as it's kept: a whole number of percent from the least to the
    most there is (None: it isn't one)."""
    if isinstance(value, str):
        value = value.strip()
        value = int(value) if value.isascii() and value.isdigit() and len(value) < 6 else None
    elif isinstance(value, float):
        value = int(value) if value.is_integer() else None
    if isinstance(value, bool) or not isinstance(value, int) or not MOUSE_SPEEDS[0] <= value <= MOUSE_SPEEDS[1]:
        return None
    return value


def clean(text, most):
    """Words from a board, fit to show: what can be printed of them, and no more than most."""
    return "".join(c for c in text if c.isprintable()).strip()[:most] if isinstance(text, str) else ""


def board_word(text):
    """A name, as a board takes it: nothing that would end it early, and no longer than it keeps."""
    text = "".join(c for c in str(text or "") if c.isprintable() and c not in '"\\').strip()
    return text.encode("utf-8", "ignore")[:MOUSE_NAME].decode("utf-8", "ignore").strip()


def read_here(data):
    """A board's answer to a hello, checked, or None when it isn't one: {"name", "v" (2: what the buttons do is
    worked out here; 1: an older sketch's), "tv" (it's a TV's, not a computer's), "both" (it can be either), "kind"
    ("esp32", or "pc": a program on a computer that has no board), "id", "usb", "caps", "btn", "busy", "ts" (as above),
    "speeds" (the pointer's speed can be set)}; and of an older sketch, "acts" (what each of this Pietato's buttons
    does there) and "says" (what a button, or ls or rs for a stick, is for there, where it says)."""
    if not data or len(data) > MOUSE_PACKET:
        return None
    try:
        p = json.loads(data.decode("utf-8", "replace"))
    except (ValueError, RecursionError):
        return None
    if not isinstance(p, dict) or p.get("t") != "here":
        return None
    tv = p.get("mode") == "tv"
    out = {"name": clean(p.get("name"), MOUSE_NAME) or ("TV" if tv else "Computer"), "tv": tv, "v": 1,
           "both": p.get("mode") in ("tv", "pc"), "kind": "esp32", "id": "", "usb": "ok", "caps": False, "btn": None,
           "busy": "", "ts": None, "acts": {}, "says": {},
           "speeds": isinstance(p.get("speed"), int) and p.get("speed") == 1}
    if isinstance(p.get("v"), int) and p["v"] >= 2:
        btn = p.get("btn")
        out.update(v=2, both=True, speeds=True, id=clean(p.get("id"), 32), busy=clean(p.get("busy"), MOUSE_NAME),
                   kind="pc" if p.get("kind") == "pc" else "esp32", caps=bool(p.get("caps")),
                   usb=p.get("usb") if p.get("usb") in ("off", "asleep") else "ok", ts=p.get("ts"),
                   btn=btn if isinstance(btn, int) and not isinstance(btn, bool) else None)
        return out
    here = {there: mine for mine, there in MOUSE_NAMES.items()}
    theirs, says = p.get("map"), p.get("says")
    out["acts"] = {here[k]: v.strip().lower()[:40] for k, v in (theirs.items() if isinstance(theirs, dict) else ())
                   if k in here and isinstance(v, str) and v.strip()}
    here.update(STICKS_THERE)
    out["says"] = {here[k]: clean(v, 24) for k, v in (says.items() if isinstance(says, dict) else ())
                   if k in here and clean(v, 24)}
    return out


# ---- how far a push goes ---------------------------------------------------------------------------------------------
def dpad_push(t):
    """How far the left stick's pushed for a d-pad held t seconds."""
    return DPAD_PUSH if t < DPAD_HELD else DPAD_PUSH + (1 - DPAD_PUSH) * min(1.0, (t - DPAD_HELD) / DPAD_GROW)


def wheel_push(t):
    """How far the right stick's pushed for L or R held t seconds."""
    if t < WHEEL_TAP:
        return 1.0
    if t < WHEEL_REST:
        return 0.0
    return WHEEL_PUSH + (1 - WHEEL_PUSH) * min(1.0, (t - WHEEL_REST) / WHEEL_GROW)


def pointer_pace(x, y, k=1.0):
    """The pointer's speed (across, down: pixels a second) for a stick at x, y (-1 to 1): gently at first."""
    far = math.hypot(x, y)
    if far <= POINTER_REST:
        return 0.0, 0.0
    speed = POINTER_MOST * min(1.0, (far - POINTER_REST) / (1 - POINTER_REST)) ** POINTER_CURVE * k
    return x / far * speed, y / far * speed


def wheel_pace(v):
    """The wheel's speed (notches a second) for a stick that far along."""
    if abs(v) < WHEEL_REST_AT:
        return 0.0
    m = (abs(v) - WHEEL_REST_AT) / (1 - WHEEL_REST_AT)
    return math.copysign(m * m * WHEEL_MOST, v)


def stick_way(x, y, was=None):
    """Which way a stick's pushed: up, down, left, right, or None. was: the way it was, let go of a little later."""
    if max(abs(x), abs(y)) < (0.35 if was else 0.5):
        return None
    if abs(y) >= abs(x):
        return "up" if y < 0 else "down"
    return "left" if x < 0 else "right"


# ---- the boards on your network --------------------------------------------------------------------------------------
class Mice:
    """The boards on your network, asked whether they're there while Home > Control another Pietato lists them. No
    thread of its own: asked, and heard from, as the page ticks. me: what this Pietato's called. known: the addresses
    of those that have answered before, asked by themselves too (some WiFi loses what's said to everyone on it)."""

    def __init__(self, me="Pietato", known=()):
        self.sock, self.found, self.asked, self.was = None, {}, -1e9, []
        self.known = list(known)
        self.me, self.sid = board_word(me) or "Pietato", random.randrange(1, 1 << 31)

    def look(self, now):
        """A hello to everyone on the network (and straight to each board that's listed, or has been)."""
        self.asked = now
        if self.sock is None:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                s.setblocking(False)
            except OSError:
                return
            self.sock = s
        for to in dict.fromkeys(list(MOUSE_ASK) + self.known + sorted(self.found)):
            self.tell(to, hello_packet(self.sid, self.me, 0))

    def tell(self, addr, *packets):
        if self.sock is None:
            return
        for data in packets:
            try:
                self.sock.sendto(data, (addr, MOUSE_PORT))
            except OSError:
                return                                 # (no network yet: next time)

    def take(self, now):
        """Their answers. True when which of them are there, or what one says of itself, has changed."""
        for _ in range(32):                            # (at most this many at once: the screen gets its turn)
            if self.sock is None:
                break
            try:
                data, frm = self.sock.recvfrom(MOUSE_PACKET + 1)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                continue
            got = read_here(data)
            if got is not None and (frm[0] in self.found or len(self.found) < MOUSE_MOST):
                self.found[frm[0]] = dict(got, addr=frm[0], seen=now)
        listed = [{k: v for k, v in b.items() if k not in ("seen", "ts")} for b in self.listed(now)]
        changed, self.was = listed != self.was, listed
        return changed

    def listed(self, now):
        """Those heard from lately, by name: each as read_here has it, with its address (addr)."""
        for addr in [a for a, b in self.found.items() if now - b["seen"] > MOUSE_KEPT]:
            del self.found[addr]
        return sorted(self.found.values(), key=lambda b: (b["name"].lower(), b["addr"]))

    def stay(self, now, but=None):
        """The boards it had before one was controlled are there still, as that one's let go of: none was asked
        meanwhile, so none has gone quiet by that (but: the one that didn't answer). The list comes back as it
        was; one that's gone since drops off it as ever, MOUSE_KEPT seconds on."""
        for addr, board in self.found.items():
            if addr != but:
                board["seen"] = now

    def switch(self, addr):
        """A board that's free told to be a TV's instead of a computer's, or the other way: had for a moment, with
        nothing held (paused), told, and let go of. Its next answer says which it is now (take)."""
        board = self.found.get(addr)
        if board is None or board["busy"]:
            return
        sid = random.randrange(1, 1 << 31)
        bye = as_sent({"t": "bye", "sid": sid})
        if board["v"] >= 2:
            self.tell(addr, hand_packet(sid, 1, self.me, not board["tv"], paused=True), bye)
        else:                                          # (an older sketch's: it takes that only from the one that
            self.tell(addr, mouse_packet(sid, 1, (), (0, 0, 0, 0), True), SAY_MODE, bye)   # has it)
        self.asked = -1e9                              # (asked again now)

    def rename(self, addr, name):
        """What a board's called from now on (nothing: Computer, or TV, again). It keeps it."""
        self.tell(addr, as_sent({"t": "name", "n": board_word(name)}))
        self.asked = -1e9

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None


# ---- the one in hand -------------------------------------------------------------------------------------------------
class MouseOut:
    """This Pietato's buttons and sticks, sent to a board while it works a computer or a TV through it. To the main
    loop it's as pilot.py's PilotOut is (let_go, home_held, held_now, status, stop); what the buttons do is press's,
    and once's for what's done just once (screens/mouse.py asks for both). A change goes at once (the main loop's); a
    thread of its own sends the rest: a stick as it moves, the d-pad's push as it grows, what hasn't been answered, a
    beat while nothing changes, a hello now and then. board: as read_here has it. does: what the buttons do where
    that isn't as mousekeys.py has it ({"pc", "tv"}). send: where its packets go instead (a test's: no socket and no
    thread, and the test calls step and answer itself)."""
    mouse = True
    password = None

    def __init__(self, addr, name, board, has=(), changed=None, style=(True, True), speed=MOUSE_SPEED, does=None,
                 me="Pietato", clock=time.monotonic, send=None):
        self.addr, self.name, self.url = addr, name, MOUSE_URL + addr
        self.v, self.kind, self.tv = board["v"], board["kind"], board["tv"]
        self.acts, self.says = dict(board["acts"]), dict(board["says"])   # (an older sketch's own)
        self.both, self.speeds, self.usb, self.caps = board["both"], board["speeds"], "ok", False
        self.btn = None                                # how often its BOOT button's been pressed, as it last said
        self.take = bool(board["busy"])                # (from another that has it)
        self.speed = int(speed)                        # the pointer's (percent)
        self.maps = {"pc": dict(PC_DOES, **(does or {}).get("pc", {})),
                     "tv": dict(TV_DOES, **(does or {}).get("tv", {}))}
        self.me = board_word(me) or "Pietato"
        self.said_name = None                          # the name it last gave itself (it takes a TV's with BOOT)
        self.has = sorted(b for b in has if b in BUTTONS)
        self.changed = changed or (lambda: None)       # (how it's going has changed: drawn again)
        self.style = (bool(style[0]), bool(style[1]))  # the controller in hand: (its d-pad's the pointer, its L and R
        self.clock = clock                             # the wheel): no stick of its own, or none on the right
        self.lock = threading.RLock()
        self.wake = ()                                 # (its thread's pipe: a word in it, and it looks again)
        self.sid, self.seq = random.randrange(1, 1 << 31), 0
        self.down = {}                                 # buttons held; and the d-pad's ways, and L and R, held as
        self.dpad, self.wheel = {}, {}                 # sticks. Each: its name -> [when it went down, when it's let
        self.sticks = dict.fromkeys(("lx", "ly", "rx", "ry"), 0)   # go of there (None: still held), what it does]
        self.once_todo, self.once_no = collections.deque(), 0   # what's done just once, till it's answered: (its
        self.ok_at = self.did_at = -1e9                # number, kind, value, when). When it last answered one of
        self.taps = [[None, 0.0], [None, 0.0]]         # those, and last did one. A TV's sticks: the way each is
        self.tapped = None                             # pushed, and when its key goes again; (the last key, when)
        self.shown = set()                             # what's held here, for the screen
        self.paused = False
        self.home_at = None                            # HOME down here (held long: let go of the board)
        self.boots = 0                                 # its BOOT button, pressed since the screen last looked
        self.missed = False                            # something done once didn't get through
        self.state, self.why, self.was_on = "asking", "", False   # asking, on, or failed (why: that it isn't answering)
        self.began = clock()
        self.heard, self.hello_at, self.hello_no = -1e9, -1e9, 0   # when it last answered, and was last asked
        self.rtt = None                                # seconds an answer takes
        self.sent_at, self.sent_what, self.again = -1e9, None, []
        self.moved, self.growing = False, False        # a stick's moved since the last packet; the d-pad's push (or
                                                       # L's or R's) is growing by itself now
        self.done = False
        self.sock, self.out = None, send
        if send is not None:
            return
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.connect((addr, MOUSE_PORT))
            self.sock.setblocking(False)
        except OSError:
            self.state, self.why = "failed", f"Couldn't reach {name}"
            return
        self.wake = os.pipe()
        os.set_blocking(self.wake[0], False)
        os.set_blocking(self.wake[1], False)
        threading.Thread(target=self.loop, daemon=True, name="mouse").start()

    def nudge(self):
        """Its thread looks again now."""
        with self.lock:
            if self.wake:
                try:
                    os.write(self.wake[1], b".")
                except OSError:                        # (full: it's on its way already)
                    pass

    # -- the main loop's ---------------------------------------------------------------------------------------------
    def does(self, name):
        """What a button does there now: a word mousekeys.py knows ("": nothing)."""
        if self.v < 2:
            return self.acts.get(name, "")
        return self.maps["tv" if self.tv else "pc"].get(name, "")

    def types(self):
        """It takes keys and letters done once (the keyboard on the screen, and the shortcuts): not with an older
        sketch on its board."""
        return self.v >= 2

    def press(self, name, down, pointer=True, wheel=True, does=None):
        """A button here, down or up. pointer: its controller has no stick of its own, so its d-pad's the pointer's;
        wheel: none on the right, so its L and R are the wheel's (a computer's: a TV's buttons are all buttons).
        does: what it does this time, instead of what it does. HOME isn't sent: how long it's held is known
        (home_held)."""
        with self.lock:
            if self.done or self.state == "failed":
                return
            now, told = self.clock(), False
            if name == MEDIA_TOGGLE:
                if not down:
                    self.home_at = None
                elif self.home_at is None:
                    self.home_at = now
                return
            if name not in MOUSE_NAMES:
                return
            if down:
                if does is None:
                    style = (bool(pointer), bool(wheel))
                    told, self.style = style != self.style, style
                self.shown.add(name)
                act = self.does(name) if does is None else does
                if does is None and name in DPAD_WAYS and pointer and not self.tv:
                    self.dpad[name] = [now, None, ""]
                elif does is None and name in WHEEL_WAYS and wheel and not self.tv:
                    self.wheel[name] = [now, None, ""]
                elif self.v >= 2 and in_steps(act):    # (steps: done, once)
                    self.do(act)
                elif self.v < 2 or act:
                    self.down[name] = [now, None, act]
            else:
                self.shown.discard(name)
                for held, tap in ((self.down, MOUSE_TAP), (self.dpad, DPAD_TAP), (self.wheel, WHEEL_TAP)):
                    if name in held and held[name][1] is None:   # (a quick tap: still held there for a moment)
                        if now >= held[name][0] + tap:
                            del held[name]
                        else:
                            held[name][1] = held[name][0] + tap
            self.send_state(now, change=True)
        self.nudge()
        if told:
            self.changed()

    def stick(self, axis, value):
        """A stick moved (lx ly rx ry, -127 to 127): its thread sends it, no oftener than MOUSE_RATE."""
        if axis not in self.sticks:
            return
        value = int(value) if abs(value) >= STICK_REST else 0
        with self.lock:
            if self.done or self.sticks[axis] == value:
                return
            self.sticks[axis], self.moved = value, True
        self.nudge()

    def once(self, kind, value):
        """Something done just once there: "k" keys together, "x" letters typed, "w" milliseconds waited, "r" a
        command's name (a program's on a computer, that isn't a board). In turn; and tried till it's answered."""
        with self.lock:
            if self.done or self.state == "failed" or self.v < 2:
                return False
            now, values = self.clock(), [value]
            if kind == "x":                            # (their bytes, a few at a time)
                text = plain_letters(value) if self.kind == "esp32" else value
                values, piece = [], b""
                for c in text:
                    c = c.encode("utf-8", "ignore")
                    if len(piece) + len(c) > 24:
                        values.append(piece.hex())
                        piece = b""
                    piece += c
                values += [piece.hex()] if piece else []
            for v in values:
                self.once_no += 1
                self.once_todo.append((self.once_no, kind, v, now))
            self.send_state(now)
        self.nudge()
        return bool(values)

    def do(self, action):
        """A shortcut's keys, or its steps, one after the other. False: it can't be (mousekeys.py's key_steps), or
        its board can't."""
        try:
            steps = key_steps(action)
        except ValueError:
            return False
        return all([self.once(kind, value) for kind, value in steps]) if steps else False

    def rest(self):
        """The buttons held here let go of there: they do nothing more till they're pressed again. (The sticks go on
        as they're pushed.)"""
        with self.lock:
            self.down.clear()
            self.dpad.clear()
            self.wheel.clear()
            for i, (x, y) in enumerate((("lx", "ly"), ("rx", "ry"))):   # (a TV's stick that's pushed already: nothing
                self.taps[i] = [stick_way(self.sticks[x] / 127, self.sticks[y] / 127), 1e18]   # till it's let go of)
            self.send_state(self.clock(), change=True)
        self.nudge()

    def pause(self, on):
        """Nothing's held or moving there while this is on (this one's menu is open)."""
        with self.lock:
            if self.paused == bool(on):
                return
            self.paused = bool(on)
            self.send_state(self.clock(), change=True)
        self.nudge()

    def set_tv(self, tv):
        """A TV's from now, or a computer's. An older sketch keeps that itself: it's asked to change, and its answer
        says when it has. False: its board can't be both."""
        with self.lock:
            if not self.both:
                return False
            if bool(tv) == self.tv:
                return True
            if self.v < 2:
                self.send(SAY_MODE)
                return True
            self.tv = bool(tv)
        self.rest()
        self.changed()
        return True

    def let_go(self):
        """Everything held here let go of, there too (a controller unplugged)."""
        with self.lock:
            if self.done or self.state == "failed":
                return
            self.shown.clear()
            self.sticks = dict.fromkeys(self.sticks, 0)
            self.home_at = None
        self.rest()

    def set_speed(self, speed):
        """The pointer's speed from now (the web page's slider moved, or this one's): a board that takes one is told
        at once."""
        with self.lock:
            if int(speed) == self.speed:
                return
            self.speed = int(speed)
            if self.done or self.state == "failed" or not self.speeds:
                return
            self.send_state(self.clock(), change=True)
        self.nudge()

    def home_held(self, now):
        """Seconds HOME has been held (0: it isn't)."""
        at = self.home_at
        return now - at if at is not None else 0.0

    def held_now(self):
        """What's held here, for the screen: the buttons, HOME, and ls or rs for a stick that's pushed."""
        with self.lock:
            out = set(self.shown)
            if self.home_at is not None:
                out.add(MEDIA_TOGGLE)
            if self.sticks["lx"] or self.sticks["ly"]:
                out.add("ls")
            if self.sticks["rx"] or self.sticks["ry"]:
                out.add("rs")
            return out

    def pushes(self, now):
        """Where the sticks are as they're sent, for the screen: (lx, ly, rx, ry), -1 to 1 (a d-pad's push, on a
        controller with none)."""
        with self.lock:
            return self.axes(now)

    def status(self, now):
        """How it's going: "asking" (getting in touch), "on" (in touch), "quiet" (not answering lately), "failed" (it
        never answered, or another has it now: why says so)."""
        if self.state != "on":
            return self.state
        return "quiet" if now - self.heard > MOUSE_QUIET else "on"

    def bars(self, now):
        """How well it's getting through: 0 to 4."""
        if self.state != "on" or now - self.heard > 2.4:
            return 0
        if now - self.heard > 1.6:
            return 1
        ms = 1000 * (self.rtt if self.rtt is not None else 0.01)
        return 4 if ms < 30 else 3 if ms < 70 else 2 if ms < 150 else 1

    def stop(self):
        """Let go of the board: it's told so."""
        with self.lock:
            if self.done:
                return
            self.done = True
            if self.state != "failed" or self.was_on:
                for _ in range(2):
                    self.send(as_sent({"t": "bye", "sid": self.sid}))
            sock, self.sock = self.sock, None
        self.nudge()
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    # -- what's sent -------------------------------------------------------------------------------------------------
    def axes(self, now):
        """Where the sticks are now (lx, ly, rx, ry: -1 to 1): as they're pushed, and with what's held of a controller
        that has none, as its sticks would be."""
        for held in (self.down, self.dpad, self.wheel):
            for name in [n for n, (_, end, _) in held.items() if end is not None and now >= end]:
                del held[name]
        lx, ly, rx, ry = (self.sticks[a] / 127 for a in ("lx", "ly", "rx", "ry"))
        dx = sum(DPAD_WAYS[n][0] for n in self.dpad)
        dy = sum(DPAD_WAYS[n][1] for n in self.dpad)
        self.growing = False
        if dx or dy:                                   # (two ways at once: no further than one, between them)
            t = now - min(h[0] for h in self.dpad.values())
            push = dpad_push(t) / math.hypot(dx, dy)
            lx, ly = lx + dx * push, ly + dy * push
            self.growing = DPAD_HELD <= t < DPAD_HELD + DPAD_GROW
        for name, (at, _, _) in self.wheel.items():
            ry += WHEEL_WAYS[name] * wheel_push(now - at)
            self.growing = self.growing or WHEEL_REST <= now - at < WHEEL_REST + WHEEL_GROW
        return tuple(round(max(-1.0, min(1.0, v)), 2) for v in (lx, ly, rx, ry))

    def what(self, now):
        """What a packet says now. An older sketch's: (the buttons held, where the sticks are, paused). Any other's:
        (a TV's, paused, the pointer's speed and the wheel's, the mouse's buttons held, the keys held)."""
        axes = self.axes(now)                          # (first: what's over by now is let go of)
        if self.v < 2:
            if self.paused:
                return (), (0.0, 0.0, 0.0, 0.0), True
            return tuple(b for b in MOUSE_NAMES if b in self.down), axes, False
        k, clicks, keys = 1.0, 0, []
        if self.paused:
            return self.tv, True, (0, 0, 0, 0), 0, ()
        for name in MOUSE_NAMES:
            act = self.down[name][2] if name in self.down else ""
            if act in CLICKS:
                clicks |= CLICKS[act]
            elif act in PACES:                         # (both held: the slow one)
                k = PACES["slow"] if act == "slow" or k == PACES["slow"] else PACES[act]
            elif act and act not in OWN_DOES:
                keys += [key for key in act.split("+") if key in KEYS_KNOWN and key not in keys]
        if self.tv:
            motion = (0, 0, 0, 0)                      # (its sticks tap keys: stick_taps)
        else:
            vx, vy = pointer_pace(axes[0], axes[1], k * self.speed / 100)
            motion = (pace(vx), pace(vy), pace(-wheel_pace(axes[3])), pace(wheel_pace(axes[2])))
        return self.tv, False, motion, clicks, tuple(keys[:6])

    def stick_taps(self, now):
        """A TV's: a push of a stick taps a key there, and again and again while it's held. When the next one's due,
        or None."""
        if self.v < 2 or not self.tv or self.paused:
            return None
        due = []
        for i, (ax, ay, keys) in enumerate((("lx", "ly", TV_LEFT), ("rx", "ry", TV_RIGHT))):
            x, y, tap = self.sticks[ax] / 127, self.sticks[ay] / 127, self.taps[i]
            way = stick_way(x, y, tap[0])
            fresh = way != tap[0]
            if fresh:
                tap[0], tap[1] = way, now
            if way is None:
                continue
            key = keys.get(way)
            if key and now >= tap[1]:
                self.once("k", key)
                self.tapped = (key, now)
                tap[1] = now + (TAP_FIRST if fresh else TAP_FAST if max(abs(x), abs(y)) > 0.9 else TAP_AGAIN)
            if key:
                due.append(tap[1])
        return min(due) if due else None

    def send_state(self, now, change=False):
        """(The lock held.) A packet, now; a change: again a moment later too."""
        if self.done or self.state == "failed":
            return
        what = self.what(now)
        self.seq += 1
        self.sent_at, self.sent_what = now, what
        if change:
            self.again = [now + gap for gap in MOUSE_AGAIN]
        if self.v < 2:
            self.send(mouse_packet(self.sid, self.seq, *what, speed=self.speed if self.speeds else None))
            return
        tv, paused, motion, clicks, keys = what
        once = [x[:3] for x in list(self.once_todo)[:MOUSE_ONCE]]
        self.send(hand_packet(self.sid, self.seq, self.me, tv, paused, motion, clicks, keys, once,
                              take=self.take and now - self.began < MOUSE_TAKE))

    def send(self, data):
        if self.out is not None:
            self.out(data)
        elif self.sock is not None:
            try:
                self.sock.send(data)
            except OSError:                            # (nothing there now: its answers don't come, and that's said)
                pass

    def next_change(self, now):
        """When the sticks next move by themselves (the d-pad's push growing, a tap's moment over), or None."""
        if self.paused:
            return None
        times = [h[1] for held in (self.down, self.dpad, self.wheel) for h in held.values() if h[1] is not None]
        if self.dpad:
            since = min(h[0] for h in self.dpad.values())
            if now - since < DPAD_HELD:
                times.append(since + DPAD_HELD)
            elif now - since < DPAD_HELD + DPAD_GROW:
                times.append(now + MOUSE_RAMP)
        for at, end, _ in self.wheel.values():
            if end is not None:
                continue
            t = now - at
            if t < WHEEL_REST:
                times.append(at + (WHEEL_TAP if t < WHEEL_TAP else WHEEL_REST))
            elif t < WHEEL_REST + WHEEL_GROW:
                times.append(now + MOUSE_RAMP)
        return min(times) if times else None

    # -- its thread --------------------------------------------------------------------------------------------------
    def step(self, now):
        """What's due, sent: a change, the last one again, what hasn't been answered, a beat, a hello; and its answers
        heard. The seconds till there's more to do, or None once it's over."""
        told = False
        with self.lock:
            if self.done or self.state == "failed":
                return None
            self.listen(now)
            if self.state == "asking" and now - self.began >= MOUSE_ASK_WAIT:   # (it never answered: that's said)
                self.state, self.why, told = "failed", f"{self.name} not responding", True
            elif self.state != "failed":
                waited = [now - max(self.once_todo[0][3], t) for t in (self.ok_at, self.did_at)] \
                    if self.once_todo else (0, 0)
                if waited[0] > MOUSE_LATE or waited[1] > MOUSE_STUCK:
                    self.once_todo.clear()             # (it's not getting through: not all at once later, either)
                    self.missed = told = True
                tap_due = self.stick_taps(now)
                if self.what(now) != self.sent_what:   # (a stick's move: no oftener than MOUSE_RATE. A push growing
                    if not self.moved or now - self.sent_at >= MOUSE_RATE:   # by itself: the next one's on its way,
                        self.moved = False                                   # so this one isn't sent again)
                        self.send_state(now, change=not self.growing)
                elif self.again and now >= self.again[0]:
                    self.again.pop(0)
                    self.send_state(now)
                elif now - self.sent_at >= (MOUSE_WAITS if self.once_todo else MOUSE_BEAT):
                    self.send_state(now)
                if now - self.hello_at >= MOUSE_HELLO:
                    self.hello_at, self.hello_no = now, self.hello_no + 1
                    self.send(hello_packet(self.sid, self.me, self.hello_no))
                due = [self.sent_at + (MOUSE_WAITS if self.once_todo else MOUSE_BEAT), self.hello_at + MOUSE_HELLO]
                due += self.again[:1]
                if self.what(now) != self.sent_what:
                    due.append(self.sent_at + MOUSE_RATE)
                due += [self.next_change(now), tap_due]
                if self.state == "asking":
                    due.append(self.began + MOUSE_ASK_WAIT)
                wait = max(0.0, min(t for t in due if t is not None) - now)
            if self.state == "failed":
                wait = None
        if told:
            self.changed()
        return wait

    def listen(self, now):
        """Its answers, read."""
        for _ in range(16):
            if self.sock is None:
                return
            try:
                data = self.sock.recv(MOUSE_PACKET + 1)
            except (BlockingIOError, InterruptedError):
                return
            except OSError:                            # (nothing listening there now)
                return
            self.answer(data, now)

    def answer(self, data, now):
        """Something from the board: what's been done, so far; or its answer to a hello, which says it's there, how
        it's getting on, and (a newer sketch put on it since, or its BOOT button) what it is now."""
        if data[:9] == b'{"t":"ok"':
            try:
                upto = json.loads(data).get("e")
            except (ValueError, AttributeError):
                return
            with self.lock:
                self.ok_at = now
                while isinstance(upto, int) and self.once_todo and self.once_todo[0][0] <= upto:
                    self.once_todo.popleft()
                    self.did_at = now
            return
        got = read_here(data)
        if got is None:
            return
        with self.lock:
            if self.done or self.state == "failed":
                return
            told = self.state != "on" or now - self.heard > MOUSE_QUIET
            if got["ts"] == self.hello_no or (got["v"] < 2 and now - self.hello_at < 1):
                took = now - self.hello_at
                self.rtt = took if self.rtt is None else self.rtt * 0.7 + took * 0.3
            self.heard = now
            if got["busy"] and now - self.began >= MOUSE_TAKE:   # (another's taken it)
                self.state, self.why, told = "failed", f"{got['busy']} has {self.name} now", True
            if got["v"] != self.v:                     # (another sketch put on it meanwhile: afresh, as that has it)
                self.v, self.once_todo, self.again = got["v"], collections.deque(), []
                self.tv, told = got["tv"], True
                self.rest()
            if got["v"] < 2 and got["tv"] != self.tv:  # (an older one's kept there: what's held as a stick is let go
                self.tv, told = got["tv"], True        # of, and pressed as itself next time)
                self.dpad.clear()
                self.wheel.clear()
            if got["btn"] is not None:                 # (fewer than before: the board's been off, not pressed)
                if self.btn is not None and got["btn"] > self.btn:
                    self.boots, told = self.boots + 1, True
                self.btn = got["btn"]
            is_now = tuple(got[k] for k in ("acts", "says", "both", "speeds", "usb", "caps", "kind"))
            if is_now != (self.acts, self.says, self.both, self.speeds, self.usb, self.caps, self.kind):
                (self.acts, self.says, self.both, self.speeds, self.usb, self.caps, self.kind), told = is_now, True
            if self.said_name not in (None, got["name"]):   # (a name of its own stays; the one it's given, with the
                self.name, told = got["name"], True         # end of its address after it, till it gives another)
            self.said_name = got["name"]
            if self.state == "asking":
                self.state, self.was_on = "on", True
        if told:
            self.changed()

    def loop(self):
        """(Its thread.) What's due sent, till it's over; between, it waits for an answer, or a word (nudge)."""
        while True:
            wait = self.step(self.clock())
            if wait is None:
                break
            look = [x for x in (self.sock, self.wake[0]) if x is not None]
            try:
                select.select(look, [], [], max(wait, 0.001))
                os.read(self.wake[0], 4096)
            except (OSError, ValueError):              # (no word in it; or the board's just been let go of)
                pass
        with self.lock:
            pipe, self.wake = self.wake, ()
        for end in pipe:
            os.close(end)
