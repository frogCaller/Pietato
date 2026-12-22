"""A computer or a TV worked from a Pietato's buttons, through an ESP32 board plugged into it (esp32/pietato_mouse:
the board is a USB mouse and keyboard to what it's plugged into, which needs nothing put on it). Home > Control
another Pietato lists the boards on your network beside your other Pietatos (screens/pilot.py), and the main loop
sends this one's buttons and sticks to the one picked, as it does to another Pietato (app.py); the web page's remote
too.

What goes between them, UDP on MOUSE_PORT, as compact JSON (the board reads a packet by looking for each name in it,
so each is made here letter for letter):
  {"t":"hello"}          to everyone on the network: a board that's free answers whoever asked
  {"t":"here","name":"TV","mode":"tv","speed":1,"map":{"A":"enter","L1":"f9"},"says":{"A":"Select","L1":"Volume down"}}
                         its name, whether it's a computer's (pc) or a TV's (tv), the key each button is there, and
                         what a TV's keys are for (says: the board's settings have that; an older sketch has none).
                         speed 1: it takes the pointer's speed from a packet (an older sketch doesn't)
  {"t":"s","sid":7,"seq":12,"b":["A"],"ax":{"LX":0.5,"LY":0,"RX":0,"RY":0},"p":0,"speed":150}
                         what's held now and where the sticks are (-1 to 1): sid a number for this go at it, seq one
                         more with each packet (an older one's left alone), p 1 while it's paused (all let go of),
                         speed the pointer's, as a percentage of the board's own (sent to a board that takes one:
                         the web page's Pointer speed slider)
  {"t":"mode"}           from the one that has it: a computer's becomes a TV's, or the other way (it answers: here)
  {"t":"bye"}            let go of
A computer's: the board moves the pointer itself, 125 times a second, from where the left stick is, and turns the
wheel from where the right one is. A TV's: the buttons are its remote's keys, and a stick pushed is a key pressed
again and again. It answers a hello (and a mode) and nothing else, and lets go of everything after a second of
nothing. So what's held is sent as it changes (and again a moment later: WiFi can lose one), a few times a second
while it doesn't, and a hello goes with it now and then, to know the board's still there.

A computer's, from a controller with no stick of its own (a GPi Case's): its d-pad is sent as the left stick, a
little way at first and further the longer it's held, and its L and R as the right one (a press: one notch of the
wheel). A TV's: every button as itself."""
import json
import math
import random
import socket
import threading
import time

from .inputs import BUTTONS, MEDIA_TOGGLE

MOUSE_PORT = 5566         # the board's (UDP)
MOUSE_ASK = ["255.255.255.255"]   # where a hello goes: everyone on the network
MOUSE_URL = "mouse://"    # a board, where a list has another Pietato's web page: mouse://its address
MOUSE_LOOK = 3.0          # seconds between hellos, while Home > Control another Pietato lists them
MOUSE_KEPT = 7.0          # seconds a board's listed after it last answered (one another Pietato has doesn't answer)
MOUSE_MOST = 8            # boards listed, at most
MOUSE_PACKET = 2048       # bytes: an answer, at most
MOUSE_BEAT = 0.25         # seconds between packets while nothing changes (the board lets go after a second of none)
MOUSE_AGAIN = (0.03, 0.1)  # seconds after a change it's sent again
MOUSE_RATE = 0.02         # seconds between packets as a stick moves, at least
MOUSE_RAMP = 0.04         # ...and as the d-pad's push grows
MOUSE_HELLO = 1.0         # seconds between hellos to the board being controlled
MOUSE_QUIET = 3.0         # seconds without an answer before it's said not to be responding
MOUSE_ASK_WAIT = 3.0      # seconds it has to answer at first
MOUSE_TAP = 0.05          # seconds a button's held there at least, however quick the press here (a tap on the web
                          # page's copy of the screen is no time at all)
MOUSE_SPEED = 100         # the pointer's speed, a percentage of the board's own (its sketch's SPEED), as it comes
MOUSE_SPEEDS = (20, 300, 10)   # ...and what the web page's slider can make it: the least, the most, and its steps
STICK_REST = 10           # of 127: a stick nearer the middle than this is at rest
DPAD_PUSH = 0.3           # the d-pad as the left stick: pushed this far at first (a tap: a few pixels)...
DPAD_TAP = 0.08           # ...for this long at least, however quick the tap
DPAD_HELD, DPAD_GROW = 0.25, 1.0   # ...and held longer than this, further: all the way over this long
WHEEL_TAP = 0.15          # L or R as the right stick: all the way for this long (one notch, at the board's 10 a second)
WHEEL_REST = 0.4          # ...then at rest till it's been held this long
WHEEL_PUSH, WHEEL_GROW = 0.7, 1.5   # ...then this far, and all the way over this long (the page scrolling on)
MOUSE_NAMES = {"a": "A", "b": "B", "x": "X", "y": "Y", "up": "UP", "down": "DOWN", "left": "LEFT", "right": "RIGHT",
               "l": "L1", "r": "R1", "l2": "L2", "r2": "R2", "select": "SELECT", "start": "START"}   # a button, there
DPAD_WAYS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
WHEEL_WAYS = {"l": -1, "r": 1}                 # (the right stick pushed up scrolls up)
MOUSE_SAID = {"left_click": "Left click", "right_click": "Right click", "middle_click": "Middle click",
              "slow": "Slow pointer", "fast": "Fast pointer", "volumeup": "Volume up", "volumedown": "Volume down",
              "mute": "Mute", "playpause": "Play or pause", "nexttrack": "Next track", "prevtrack": "Previous track",
              "back": "Back", "forward": "Forward"}
KEY_SAID = {"esc": "Esc", "win": "Win", "ctrl": "Ctrl", "pageup": "Page Up", "pagedown": "Page Down",
            "printscreen": "Print Screen"}
STICKS_THERE = {"LS": "ls", "RS": "rs"}        # a stick, where the board says what one's for
SAY_HELLO, SAY_BYE, SAY_MODE = b'{"t":"hello"}', b'{"t":"bye"}', b'{"t":"mode"}'


# ---- packets ---------------------------------------------------------------------------------------------------------
def number(v):
    """Where a stick is, as the board reads it: 0, 1, -1, or up to two decimals."""
    v = round(max(-1.0, min(1.0, v)), 2)
    return str(int(v)) if v == int(v) else f"{v:.2f}".rstrip("0")


def mouse_packet(sid, seq, buttons, axes, paused=False, speed=None):
    """What's held now (this Pietato's names for the buttons) and where the sticks are (lx, ly, rx, ry): a packet's
    bytes, as the board reads them. speed: the pointer's, a percentage (for a board that takes one)."""
    held = ",".join(f'"{there}"' for here, there in MOUSE_NAMES.items() if here in buttons)
    lx, ly, rx, ry = (number(v) for v in axes)
    more = "" if speed is None else f',"speed":{int(speed)}'
    return (f'{{"t":"s","sid":{sid},"seq":{seq},"b":[{held}],"ax":{{"LX":{lx},"LY":{ly},"RX":{rx},"RY":{ry}}},'
            f'"p":{1 if paused else 0}{more}}}').encode()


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


def read_here(data):
    """A board's answer to a hello, checked: {"name", "tv" (it's a TV's, not a computer's), "both" (it can be either:
    it says which it is), "acts" (the key each of this Pietato's buttons is there), "says" (what a button, or ls or
    rs for a stick, is for there, where it says), "speeds" (it takes the pointer's speed from a packet)}, or None
    when it isn't one."""
    if not data or len(data) > MOUSE_PACKET:
        return None
    try:
        p = json.loads(data)
    except ValueError:
        return None
    if not isinstance(p, dict) or p.get("t") != "here":
        return None
    here = {there: mine for mine, there in MOUSE_NAMES.items()}
    theirs, says, tv = p.get("map"), p.get("says"), p.get("mode") == "tv"
    acts = {here[k]: v.strip().lower()[:40] for k, v in (theirs.items() if isinstance(theirs, dict) else ())
            if k in here and isinstance(v, str) and v.strip()}
    here.update(STICKS_THERE)
    says = {here[k]: clean(v, 24) for k, v in (says.items() if isinstance(says, dict) else ())
            if k in here and clean(v, 24)}
    return {"name": clean(p.get("name"), 32) or ("TV" if tv else "Computer"), "tv": tv,
            "both": p.get("mode") in ("tv", "pc"), "acts": acts, "says": says,
            "speeds": isinstance(p.get("speed"), int) and p.get("speed") == 1}


def mouse_said(action):
    """What a button does there, in a word or two: Left click, Enter, Alt+Left."""
    if action in MOUSE_SAID:
        return MOUSE_SAID[action]
    return "+".join(KEY_SAID.get(k) or (k.upper() if len(k) == 1 or (k[0] == "f" and k[1:].isdigit())
                                        else k.capitalize()) for k in action.split("+") if k)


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


# ---- the boards on your network --------------------------------------------------------------------------------------
class Mice:
    """The boards on your network, asked whether they're there while Home > Control another Pietato lists them. No
    thread of its own: asked, and heard from, as the page ticks."""

    def __init__(self):
        self.sock, self.found, self.asked, self.was = None, {}, -1e9, []

    def look(self, now):
        """A hello to everyone on the network (and straight to each board that's listed)."""
        self.asked = now
        if self.sock is None:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                s.setblocking(False)
            except OSError:
                return
            self.sock = s
        for to in list(MOUSE_ASK) + sorted(self.found):
            try:
                self.sock.sendto(SAY_HELLO, (to, MOUSE_PORT))
            except OSError:
                pass                                   # (no network yet: next time)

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
        listed = [{k: v for k, v in b.items() if k != "seen"} for b in self.listed(now)]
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
        """A board that's free told to be a TV's instead of a computer's, or the other way. It takes that only from
        the one that has it: so it's had for a moment, with nothing held (paused), told, and let go of. Its answer
        says which it is now (take)."""
        if self.sock is None:
            return
        for data in (mouse_packet(random.randrange(1, 1 << 31), 1, (), (0, 0, 0, 0), True), SAY_MODE, SAY_BYE):
            try:
                self.sock.sendto(data, (addr, MOUSE_PORT))
            except OSError:
                return

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None


# ---- the one in hand -------------------------------------------------------------------------------------------------
class MouseOut:
    """This Pietato's buttons and sticks, sent to a board while it works a computer through it. To the screen and
    the main loop it's as pilot.py's PilotOut is (press, let_go, home_held, held_now, status, stop); set_speed is
    the web page's Pointer speed slider. press() sends a change at once (the main loop's); a thread of its own
    sends the rest: a stick as it moves, the d-pad's push as it grows, the last change again, a beat while nothing
    changes, a hello now and then. send: where its packets go instead (a test's: no socket and no thread, and the
    test calls step and answer itself)."""
    mouse = True
    password = None

    def __init__(self, addr, name, acts=None, has=(), changed=None, style=(True, True), tv=False, says=None,
                 speed=MOUSE_SPEED, speeds=False, clock=time.monotonic, send=None):
        self.addr, self.name, self.url = addr, name, MOUSE_URL + addr
        self.acts = dict(acts or {})                   # the key each button is there, as the board says
        self.tv, self.says = bool(tv), dict(says or {})   # it's a TV's; and what its keys are for, where it says
        self.speed, self.speeds = int(speed), bool(speeds)   # the pointer's speed (percent); and the board takes one
        self.said_name = None                          # the name it last gave itself (it takes a TV's with BOOT)
        self.has = sorted(b for b in has if b in BUTTONS)
        self.changed = changed or (lambda: None)       # (how it's going has changed: drawn again)
        self.style = (bool(style[0]), bool(style[1]))  # the controller in hand: (its d-pad's the pointer, its L and R
        self.clock = clock                             # the wheel): no stick of its own, or none on the right
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.sid, self.seq = random.randrange(1, 1 << 31), 0
        self.down = {}                                 # buttons held, sent as buttons; and the d-pad's ways, and L
        self.dpad, self.wheel = {}, {}                 # and R, held as sticks. Each: its name -> [when it went down,
        self.sticks = dict.fromkeys(("lx", "ly", "rx", "ry"), 0)   # when it's let go of there (None: still held)]
        self.shown = set()                             # what's held here, for the screen
        self.paused = False
        self.home_at = None                            # HOME down here (held long: let go of the board)
        self.state, self.why, self.was_on = "asking", "", False   # asking, on, or failed (why: that it isn't answering)
        self.began = clock()
        self.heard, self.hello_at = -1e9, -1e9         # when it last answered, and was last asked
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
        threading.Thread(target=self.loop, daemon=True, name="mouse").start()

    # -- the main loop's ---------------------------------------------------------------------------------------------
    def press(self, name, down, pointer=True, wheel=True):
        """A button here, down or up. pointer: its controller has no stick of its own, so its d-pad's the pointer's;
        wheel: none on the right, so its L and R are the wheel's (a computer's: a TV's buttons are all buttons). HOME
        isn't sent: let go of quickly, it pauses (or carries on); held for PILOT_LET_GO seconds it lets go of the
        board (home_held says how long)."""
        with self.lock:
            if self.done or self.state == "failed":
                return
            now, told = self.clock(), False
            if name == MEDIA_TOGGLE:
                if down:
                    if self.home_at is None:
                        self.home_at = now
                    return
                if self.home_at is None:
                    return                             # (held from before: nothing)
                self.home_at, self.paused, told = None, not self.paused, True
            elif name not in MOUSE_NAMES:
                return
            elif down:
                style = (bool(pointer), bool(wheel))
                told, self.style = style != self.style, style
                self.shown.add(name)
                if name in DPAD_WAYS and pointer and not self.tv:
                    self.dpad[name] = [now, None]
                elif name in WHEEL_WAYS and wheel and not self.tv:
                    self.wheel[name] = [now, None]
                else:
                    self.down[name] = [now, None]
            else:
                self.shown.discard(name)
                for held, tap in ((self.down, MOUSE_TAP), (self.dpad, DPAD_TAP), (self.wheel, WHEEL_TAP)):
                    if name in held and held[name][1] is None:   # (a quick tap: still held there for a moment)
                        if now >= held[name][0] + tap:
                            del held[name]
                        else:
                            held[name][1] = held[name][0] + tap
            self.send_state(now, change=True)
        self.wake.set()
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
        self.wake.set()

    def let_go(self):
        """Everything held here let go of, there too (a controller unplugged)."""
        with self.lock:
            if self.done or self.state == "failed":
                return
            self.down.clear()
            self.dpad.clear()
            self.wheel.clear()
            self.shown.clear()
            self.sticks = dict.fromkeys(self.sticks, 0)
            self.home_at = None
            self.send_state(self.clock(), change=True)
        self.wake.set()

    def set_speed(self, speed):
        """The pointer's speed from now (the web page's slider moved): a board that takes one is told at once."""
        with self.lock:
            if int(speed) == self.speed:
                return
            self.speed = int(speed)
            if self.done or self.state == "failed" or not self.speeds:
                return
            self.send_state(self.clock(), change=True)
        self.wake.set()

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

    def status(self, now):
        """How it's going: "asking" (getting in touch), "on" (in touch), "paused", "quiet" (not answering lately),
        "failed" (it never answered: why says so)."""
        if self.state != "on":
            return self.state
        if now - self.heard > MOUSE_QUIET:
            return "quiet"
        return "paused" if self.paused else "on"

    def stop(self):
        """Let go of the board: it's told so."""
        with self.lock:
            if self.done:
                return
            self.done = True
            if self.state != "failed":
                for _ in range(2):
                    self.send(SAY_BYE)
            sock, self.sock = self.sock, None
        self.wake.set()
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
            for name in [n for n, (_, end) in held.items() if end is not None and now >= end]:
                del held[name]
        lx, ly, rx, ry = (self.sticks[a] / 127 for a in ("lx", "ly", "rx", "ry"))
        dx = sum(DPAD_WAYS[n][0] for n in self.dpad)
        dy = sum(DPAD_WAYS[n][1] for n in self.dpad)
        self.growing = False
        if dx or dy:                                   # (two ways at once: no further than one, between them)
            t = now - min(at for at, _ in self.dpad.values())
            push = dpad_push(t) / math.hypot(dx, dy)
            lx, ly = lx + dx * push, ly + dy * push
            self.growing = DPAD_HELD <= t < DPAD_HELD + DPAD_GROW
        for name, (at, _) in self.wheel.items():
            ry += WHEEL_WAYS[name] * wheel_push(now - at)
            self.growing = self.growing or WHEEL_REST <= now - at < WHEEL_REST + WHEEL_GROW
        return tuple(round(max(-1.0, min(1.0, v)), 2) for v in (lx, ly, rx, ry))

    def what(self, now):
        """What a packet says now: (the buttons held, where the sticks are, paused)."""
        if self.paused:
            return (), (0.0, 0.0, 0.0, 0.0), True
        axes = self.axes(now)                          # (first: what's over by now is let go of)
        return tuple(b for b in MOUSE_NAMES if b in self.down), axes, False

    def send_state(self, now, change=False):
        """(The lock held.) A packet, now; a change: again a moment later too."""
        what = self.what(now)
        self.seq += 1
        self.sent_at, self.sent_what = now, what
        if change:
            self.again = [now + gap for gap in MOUSE_AGAIN]
        self.send(mouse_packet(self.sid, self.seq, *what, speed=self.speed if self.speeds else None))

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
        times = [end for held in (self.down, self.dpad, self.wheel) for _, end in held.values() if end is not None]
        if self.dpad:
            since = min(at for at, _ in self.dpad.values())
            if now - since < DPAD_HELD:
                times.append(since + DPAD_HELD)
            elif now - since < DPAD_HELD + DPAD_GROW:
                times.append(now + MOUSE_RAMP)
        for at, end in self.wheel.values():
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
        """What's due, sent: a change, the last one again, a beat, a hello; and its answers heard. The seconds till
        there's more to do, or None once it's over."""
        told = False
        with self.lock:
            if self.done or self.state == "failed":
                return None
            self.listen(now)
            if self.state == "asking" and now - self.began >= MOUSE_ASK_WAIT:   # (it never answered: that's said)
                self.state, self.why, told = "failed", f"{self.name} not responding", True
            else:
                if self.what(now) != self.sent_what:   # (a stick's move: no oftener than MOUSE_RATE. A push growing
                    if not self.moved or now - self.sent_at >= MOUSE_RATE:   # by itself: the next one's on its way,
                        self.moved = False                                   # so this one isn't sent again)
                        self.send_state(now, change=not self.growing)
                elif self.again and now >= self.again[0]:
                    self.again.pop(0)
                    self.send_state(now)
                elif now - self.sent_at >= MOUSE_BEAT:
                    self.send_state(now)
                if now - self.hello_at >= MOUSE_HELLO:
                    self.hello_at = now
                    self.send(SAY_HELLO)
                due = [self.sent_at + MOUSE_BEAT, self.hello_at + MOUSE_HELLO] + self.again[:1]
                if self.what(now) != self.sent_what:
                    due.append(self.sent_at + MOUSE_RATE)
                due.append(self.next_change(now))
                if self.state == "asking":
                    due.append(self.began + MOUSE_ASK_WAIT)
                wait = max(0.0, min(t for t in due if t is not None) - now)
        if told:
            self.changed()
            return None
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
        """Something from the board: its answer to a hello says it's there, and what its buttons are there now (its
        BOOT button makes a computer's a TV's: what's held as a stick is let go of, and pressed as itself next
        time), and whether it takes the pointer's speed (a newer sketch put on it since)."""
        got = read_here(data)
        if got is None:
            return
        with self.lock:
            told = self.state != "on" or now - self.heard > MOUSE_QUIET
            self.heard = now
            now_is = (got["tv"], got["acts"], got["says"], got["speeds"])
            if now_is != (self.tv, self.acts, self.says, self.speeds):
                if got["tv"] != self.tv:
                    self.dpad.clear()
                    self.wheel.clear()
                (self.tv, self.acts, self.says, self.speeds), told = now_is, True
            if self.said_name not in (None, got["name"]):   # (a name of its own stays; the one it's given, with the
                self.name, told = got["name"], True         # end of its address after it, till it gives another)
            self.said_name = got["name"]
            if self.state == "asking":
                self.state, self.was_on = "on", True
        if told:
            self.changed()

    def loop(self):
        while True:
            wait = self.step(self.clock())
            if wait is None:
                return
            self.wake.wait(max(wait, 0.001))
            self.wake.clear()
