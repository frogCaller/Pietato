"""A computer or a TV worked from a Pietato, through an ESP32 board plugged into it: what goes between the two
(pitato/mouse.py), and the board's sketch (esp32/pietato_mouse). The screen meanwhile, and the web page, are
test_mouse_screen.py's.

First the words between them: a packet, letter for letter as the sketch reads it; a board's answer to a hello, read
(the sketch's, and older ones': a computer's, a TV's with what its keys are for, and what isn't an answer); a name fit
for a board; what a button, a shortcut and shortcuts.txt say, turned into what's sent.

Then this one's sender, on a clock of the test's own (what it sends, and when): a packet at once and a beat four
times a second; a button as it changes, and again a moment later; the pointer's speed for a stick, gently at first, a
third of it with one button and two and a half times with another; a controller with no stick, its d-pad as the left
stick (held further and further) and its L and R as the wheel; a TV's, every button as itself and a stick a key again
and again; what's done just once, sent till it's answered (and given up on, but not a long text that's still being
typed); let go of, paused, a computer's and then a TV's; the board's BOOT button, and a board that's been off and on;
one another Pietato has, taken, and taken off this one; in touch, not answering, never answered. And all of it for a
board with an older sketch on it, which works out by itself what the buttons held do.

Then the sketch itself, built here with stand-ins for the board (mouse_board.py) and run by its own loop. As it comes
it doesn't build: it says what to fill in. On your WiFi: asked for till it's there, red meanwhile, and no network of
its own. A hello answered, in words this one reads; an older Pietato's too (told to be updated). This one's own
packets, from the sender above: a click, the pointer as far as it should go, a tap of L one notch of the wheel, keys
together, a text typed letter for letter and once only, however often it comes. Paused, quiet for a second, or told
goodbye: everything let go of. One Pietato at a time, unless it's taken. A name of yours, and which of the two it is,
kept through a power cut. Its BOOT button; the computer asleep, woken; Caps Lock. A network of its own only with a
password of yours, and only while it isn't on your WiFi. What isn't a packet: nothing, and nothing written past where
it should be.

And the boards on the network, two of them pretend (an older sketch's) and one the sketch running: found, named, made
a TV's, gone quiet."""
import json, os, shutil, socket, sys, threading, time
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.mouse as M
import pitato.mousekeys as K
import mouse_board as B
from mouse_board import board, build, moved, packet_for as pkt, typed

S = SP + "/t_mouse"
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


# what the sketch answers a hello with (the one built here is held to it)
HERE = (b'{"t":"here","v":2,"id":"esp-123456","kind":"esp32","name":"Computer","mode":"pc","usb":"ok","caps":0,"btn":0,'
        b'"busy":"","ts":81234}')
HERE_IS = {"name": "Computer", "v": 2, "tv": False, "both": True, "kind": "esp32", "id": "esp-123456", "usb": "ok",
           "caps": False, "btn": 0, "busy": "", "ts": 81234, "speeds": True, "acts": {}, "says": {}}
# ...and older ones', which say what each button does there: a computer's, a TV's, and the first there was, which says
# neither which it is nor what its keys are for, and takes no pointer speed
PC_ACTS = {"a": "left_click", "b": "right_click", "x": "middle_click", "y": "enter", "up": "up", "down": "down",
           "left": "left", "right": "right", "l": "alt+left", "r": "alt+right", "l2": "slow", "r2": "fast",
           "select": "esc", "start": "win"}
TV_ACTS = {"a": "enter", "b": "esc", "x": "win", "y": "playpause", "up": "up", "down": "down", "left": "left",
           "right": "right", "l": "f9", "r": "f10", "l2": "f11", "r2": "f12", "l3": "f8", "r3": "f7", "select": "f6",
           "start": "f5"}
TV_SAYS = {"a": "Select", "b": "Back", "x": "Settings", "y": "Play or pause", "l": "Volume down", "r": "Volume up",
           "l2": "Channel down", "r2": "Channel up", "l3": "Mute", "r3": "Channel list", "select": "Source",
           "start": "Home", "ls": "Move", "rs": "Volume"}
OLD_PC = (b'{"t":"here","name":"Computer","mode":"pc","speed":1,"map":{"A":"left_click","B":"right_click",'
          b'"X":"middle_click","Y":"enter","UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","L1":"alt+left",'
          b'"R1":"alt+right","L2":"slow","R2":"fast","SELECT":"esc","START":"win"}}')
OLD_TV = (b'{"t":"here","name":"TV","mode":"tv","speed":1,"map":{"A":"enter","B":"esc","X":"win","Y":"playpause",'
          b'"UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","L1":"f9","R1":"f10","L2":"f11","R2":"f12",'
          b'"SELECT":"f6","START":"f5","L3":"f8","R3":"f7"},"says":{"A":"Select","B":"Back","X":"Settings",'
          b'"Y":"Play or pause","L1":"Volume down","R1":"Volume up","L2":"Channel down","R2":"Channel up",'
          b'"SELECT":"Source","START":"Home","L3":"Mute","R3":"Channel list","LS":"Move","RS":"Volume"}}')
OLDEST = (b'{"t":"here","name":"ESP32 mouse","map":{"A":"left_click","B":"right_click","X":"middle_click",'
          b'"Y":"enter","UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","L1":"alt+left","R1":"alt+right",'
          b'"L2":"slow","R2":"fast","SELECT":"esc","START":"win"}}')

# ---- a packet, and a board's answer ----------------------------------------------------------------------------------
check("a packet, letter for letter as the sketch reads it",
      M.hand_packet(12, 5, "Den", False, motion=(120.5, 0, 0, -1.25), clicks=1, keys=("alt", "left"),
                    once=[(7, "k", "ctrl+c"), (8, "x", "6869"), (9, "w", 400)])
      == b'{"t":"h","v":2,"sid":12,"seq":5,"n":"Den","m":"pc","p":0,"s":[120.5,0,0,-1.2],"b":1,"k":["alt","left"],'
         b'"e":[[7,"k","ctrl+c"],[8,"x","6869"],[9,"w",400]]}')
check("...a TV's, paused, with nothing held; and one that takes the board from another",
      M.hand_packet(1, 1, "Den", True, paused=True)
      == b'{"t":"h","v":2,"sid":1,"seq":1,"n":"Den","m":"tv","p":1,"s":[0,0,0,0],"b":0,"k":[]}'
      and M.hand_packet(1, 1, "Den", False, take=True).endswith(b'"k":[],"take":1}'))
check("a hello, with who's asking and a number for the answer",
      M.hello_packet(7, "Den", 81234) == b'{"t":"hello","v":2,"sid":7,"name":"Den","ts":81234}')
check("an older sketch's packet, letter for letter as that one reads it",
      M.mouse_packet(12, 5, {"a", "l2"}, (0.5, 0, 0, 0))
      == b'{"t":"s","sid":12,"seq":5,"b":["A","L2"],"ax":{"LX":0.5,"LY":0,"RX":0,"RY":0},"p":0}')
full = M.mouse_packet(2147483647, 4000000000, set(M.MOUSE_NAMES), (-0.33, -0.25, 2.5, 1e-9), speed=300)
check(f"...every button by its name for it, L and R as L1 and R1; the sticks to two decimals and no further than all "
      f"the way; the pointer's speed last, for one that takes it; and the longest there can be fits its 600 "
      f"({len(full)})",
      b'"b":["A","B","X","Y","UP","DOWN","LEFT","RIGHT","L1","R1","L2","R2","L3","R3","SELECT","START"]' in full
      and b'"ax":{"LX":-0.33,"LY":-0.25,"RX":1,"RY":0}' in full and full.endswith(b',"p":0,"speed":300}')
      and len(full) < 599)
check("a pointer speed, as the web page sends it or as it's kept: a whole number of percent, from 20 to 300",
      [M.mouse_speed(v) for v in (20, 300, 100, 150.0, "150", " 80 ")] == [20, 300, 100, 150, 150, 80]
      and all(M.mouse_speed(v) is None for v in (19, 301, 0, -100, 99.5, "fast", "", "1e2", "\u00b2\u00b2", None, True,
                                                 [100], {"a": 1}, 10 ** 400, "9" * 400, float("nan"), float("inf")))
      and M.MOUSE_SPEED == 100 and M.mouse_speed(M.MOUSE_SPEED) == 100)
check("a hello's answer read: its name, which of the two it is, how it's getting on with what it's plugged into",
      M.read_here(HERE) == HERE_IS)
odd = json.loads(HERE)
odd.update(name="Living room TV", mode="tv", usb="asleep", caps=1, btn=4, busy="Kitchen")
check("...a TV's, asleep, with Caps Lock on, and another Pietato's now",
      M.read_here(json.dumps(odd).encode())
      == dict(HERE_IS, name="Living room TV", tv=True, usb="asleep", caps=True, btn=4, busy="Kitchen"))
odd.update(name="Caf\u00e9 \U0001f600" + "x" * 90, usb="melted", btn="3", busy="\x00\x1b[31m", kind="pc", id=7)
read = M.read_here(json.dumps(odd, ensure_ascii=False).encode()[:-1] + b',"junk":[1,{"a":2}]}')
check(f"...words that aren't what they should be: a name cut to what fits, nothing that can't be shown, and what's "
      f"left out as if it weren't said ({read['name'][:8]}, {read['busy']!r})",
      read["name"] == ("Caf\u00e9 \U0001f600" + "x" * 90)[:32] and read["usb"] == "ok" and read["btn"] is None
      and read["busy"] == "[31m" and read["kind"] == "pc" and read["id"] == "")
check("...with a letter of its name cut in half: read all the same",
      M.read_here(HERE.replace(b"Computer", "Caf\u00e9".encode()[:-1]))["name"].startswith("Caf"))
check("an older sketch's: a computer's, the key each of this one's buttons is there",
      M.read_here(OLD_PC) == dict(HERE_IS, v=1, id="", btn=None, ts=None, acts=PC_ACTS))
check("...a TV's: its keys, and what each is for (a stick too)",
      M.read_here(OLD_TV) == dict(HERE_IS, v=1, id="", btn=None, ts=None, name="TV", tv=True, acts=TV_ACTS,
                                  says=TV_SAYS))
check("...the first there was: a computer's and only that, with no word of a pointer speed",
      M.read_here(OLDEST) == dict(HERE_IS, v=1, id="", btn=None, ts=None, name="ESP32 mouse", both=False,
                                  acts=PC_ACTS, speeds=False))
check("...it takes a pointer speed only where it says so, with a 1",
      [M.read_here(b'{"t":"here","speed":%s}' % v)["speeds"] for v in (b"1", b"0", b"2", b'"1"', b"[1]", b"1.5",
                                                                       b"null")] == [True] + [False] * 6)
check("what isn't an answer: None",
      all(M.read_here(d) is None for d in (b"", None, b"{", b"[1,2]", b'"here"', b'{"t":"hello"}', b"\xff\xfe\x00",
                                           b'{"t":"here"}' + b" " * 3000, b"[" * 2000, b"null", b"7")))
check("...one with no name: Computer, or TV", M.read_here(b'{"t":"here"}')["name"] == "Computer"
      and M.read_here(b'{"t":"here","mode":"tv","name":" "}')["name"] == "TV")
check("a name for a board: nothing in it that would end it early, and no more than it keeps, whole letters only",
      M.board_word('  Den "PC" \\ \n') == "Den PC" and M.board_word(None) == ""
      and M.board_word("\u00e9" * 40) == "\u00e9" * 16 and M.board_word("x" * 99) == "x" * 32)

# what the buttons do, and the shortcuts
check("a thing a button does, in words, and the keys that is",
      [K.does_said(a) for a in ("left_click", "alt+left", "win", "ctrl+shift+t", "f5", "win+r; text:calc")]
      == ["Click", "Back", "Start menu", "Ctrl + Shift + T", "Refresh", "Shortcut"]
      and [K.does_said(a, True) for a in ("f5", "win", "f9", "playpause")]
      == ["Smart Hub", "TV settings", "Volume \u2212", "Play / pause"] and K.keys_said("alt+left") == "Alt + Left")
check("a shortcut's steps, as they're sent: keys together, text, a wait",
      K.key_steps(r"win+r; wait:500; text:https://example.com/a\;b=1; Enter")
      == [("k", "win+r"), ("w", 500), ("x", "https://example.com/a;b=1"), ("k", "enter")]
      and K.key_steps(r"text:a\;b; tab") == [("x", "a;b"), ("k", "tab")]
      and K.key_steps("wait:999999") == [("w", 10000)])


def wrong(action):
    try:
        K.key_steps(action)
    except ValueError as ex:
        return str(ex)


check(f"...what it doesn't know is said ({wrong('ctrl+florp')}, {wrong('wait:soon')})",
      wrong("ctrl+florp") == "florp" and wrong("wait:soon") == "wait:soon" and wrong("a+b+c+d+e") is not None
      and wrong("; ".join(["a"] * 41)) is not None and wrong("enter") is None)
pages = K.parse_shortcuts(K.SHORTCUT_PAGES)
check(f"the shortcuts it comes with: {[p[0] for p in pages[0]]}, all of them keys it knows",
      [p[0] for p in pages[0]] == ["Windows", "Edit", "Browser", "Media", "Open", "Apple", "TV"] and pages[2] is None
      and all(K.key_steps(a) for _, items in pages[0] for _, a in items)
      and [p[0] for p in K.tv_first(pages[0], True)][:2] == ["TV", "Windows"])
own = K.parse_shortcuts("""\ufeff# mine
[Work]
Sign in = text:hello world; enter
Broken = ctrl+florp
Save = ctrl+s

[PC buttons]
Y = space
L3 = win+d
select = text:Hi There; enter
quux = a
x =
[TV buttons]
START = home
""")
check(f"shortcuts.txt: pages of your own, and what the buttons do on a computer and on a TV; what's wrong in it is "
      f"said, and the rest stands ({own[2]!r})",
      own[0] == [("Work", [("Sign in", "text:hello world; enter"), ("Save", "ctrl+s")])]
      and own[1] == {"pc": {"y": "space", "l3": "win+d", "select": "text:Hi There; enter", "x": ""},
                     "tv": {"start": "home"}} and own[2] == "shortcuts.txt line 4: what's florp?")
check("...nothing in it: the ones it comes with", K.parse_shortcuts("")[0] == [] and K.parse_shortcuts("Go = f1")[0]
      == [("Shortcuts", [("Go", "f1")])])
K.settings_file = lambda name: S + "/" + name
check("...no such file, or one that isn't text: the ones it comes with", K.read_shortcuts()[0] == pages[0])
open(S + "/shortcuts.txt", "wb").write(b"\xff\xfe\x00[A]")
check("...", K.read_shortcuts() == (pages[0], {"pc": {}, "tv": {}}, None))
open(S + "/shortcuts.txt", "w").write("[Mine]\nGo = f1\n[PC buttons]\nb = back\n")
check("...one of yours: its pages in place of those", K.read_shortcuts()
      == ([("Mine", [("Go", "f1")])], {"pc": {"b": "back"}, "tv": {}}, None))
keys = {k for rows in (K.TYPE_LETTERS, K.TYPE_SIGNS, K.TYPE_UNDER) for row in rows for k, _, _ in row}
check("the keyboard on the screen: ten keys' width to a row, and every key of a US keyboard's letters and signs on it",
      all(abs(sum(w for _, _, w in row) - 10) < 1e-9 or i == 2 for rows in (K.TYPE_LETTERS, K.TYPE_SIGNS, K.TYPE_UNDER)
          for i, row in enumerate(rows) if rows is not K.TYPE_SIGNS)
      and {chr(c) for c in range(33, 127)} <= keys | {k.upper() for k in keys if len(k) == 1})
check("text for a board: a phone's curly quotes and dashes plain, and nothing a US keyboard hasn't",
      K.plain_letters("\u201cHi\u201d \u2014 it\u2019s\u2026 caf\u00e9 \U0001f600\u00a0ok\tq\x07")
      == '"Hi" - it\'s... caf  ok\tq')


# ---- this one's sender, on a clock of the test's own -----------------------------------------------------------------
class Hand:
    """The sender, stepped by the test: what it sent, and when (seconds from when it began). here: the board's answer,
    as it's listed."""

    def __init__(self, here=HERE, name=None, style=(True, True), **k):
        self.now, self.sent, self.told = 100.0, [], 0
        b = M.read_here(here)
        self.out = M.MouseOut("10.0.0.77", name or b["name"], b, clock=lambda: self.now, changed=self.tell, me="Den",
                              style=style, send=lambda data: self.sent.append((round(self.now - 100.0, 4), data)), **k)
        self.run(0)

    def tell(self):
        self.told += 1

    def run(self, secs):
        """Its thread's part, for that long: a step each time it says it's next due."""
        end = self.now + secs
        while True:
            wait = self.out.step(self.now)
            if wait is None or self.now + wait > end + 1e-9:
                break
            self.now += max(wait, 1e-4)
        self.now = end

    def answer(self, **more):
        """The board's answer to its last hello, with these of its words changed."""
        p = json.loads(HERE)
        p.update(more)
        p.setdefault("ts", 0)
        if "ts" not in more:
            p["ts"] = self.out.hello_no
        self.out.answer(json.dumps(p).encode(), self.now)

    def packets(self, kind, since=0.0):
        """[(when, the packet)] of that kind, from then on."""
        return [(at, json.loads(d)) for at, d in self.sent if json.loads(d)["t"] == kind and at >= since - 1e-6]

    def kinds(self, kind):
        return [at for at, _ in self.packets(kind)]

    def states(self, since=0.0):
        """[(when, the pointer's speed and the wheel's, the mouse's buttons, the keys, paused)] it sent from then on."""
        return [(at, tuple(p["s"]), p["b"], p["k"], p["p"]) for at, p in self.packets("h", since)]

    def last(self):
        return self.states()[-1][1:]

    def did(self, since=0.0):
        """What's done just once that it sent from then on: {its number: (kind, value)}."""
        return {e[0]: (e[1], e[2]) for _, p in self.packets("h", since) for e in p.get("e", [])}

    # (an older sketch's)
    def old(self, since=0.0):
        """[(when, what's held, where the sticks are (lx, ly, rx, ry), paused)] it sent an older sketch, from then
        on."""
        return [(at, p["b"], tuple(p["ax"][k] for k in ("LX", "LY", "RX", "RY")), p["p"])
                for at, p in self.packets("s", since)]

    def old_last(self):
        return self.old()[-1][1:]

    def speeds(self, since=0.0):
        """[(when, the pointer speed it said, or None)] of an older sketch's packets, from then on."""
        return [(round(at, 2), p.get("speed")) for at, p in self.packets("s", since)]


def near(a, b, by=1e-6):
    return abs(a - b) <= by


REST = (0, 0, 0, 0)
STILL = (REST, 0, [], 0)
h = Hand()
check(f"it begins: a packet at once (nothing held, nothing moving) and a hello ({h.sent})",
      h.states() == [(0.0,) + STILL] and h.kinds("hello") == [0.0] and h.packets("h")[0][1]["n"] == "Den"
      and h.packets("h")[0][1]["m"] == "pc" and "take" not in h.packets("h")[0][1])
h.run(1.0)
seqs, sids = [p["seq"] for _, p in h.packets("h")], {p["sid"] for _, p in h.packets("h") + h.packets("hello")}
check(f"nothing changing: the first packet again a moment later, twice; then a beat four times a second (the board "
      f"lets go after a second of none), and a hello each second ({[s[0] for s in h.states()]}, hellos "
      f"{h.kinds('hello')})",
      [s[0] for s in h.states()] == [0.0, 0.03, 0.1, 0.35, 0.6, 0.85] and h.kinds("hello") == [0.0, 1.0])
check(f"...each packet numbered one on from the last, all of one go ({seqs}, {sids})",
      seqs == [1, 2, 3, 4, 5, 6] and len(sids) == 1 and 0 < min(sids) < 1 << 31
      and Hand().out.sid != Hand().out.sid)
check("getting in touch, till it answers", h.out.status(h.now) == "asking" and h.told == 0 and h.out.bars(h.now) == 0)
h.now += 0.02
h.answer()
check("...answered: in touch, all four bars, and the screen's told",
      h.out.status(h.now) == "on" and h.told == 1 and h.out.was_on and h.out.bars(h.now) == 4)
h.run(2.9)
check("...still, a little under three seconds on, but no bars by then", h.out.status(h.now) == "on"
      and h.out.bars(h.now) == 0)
h.run(0.2)
check("...nothing for three seconds: not responding (it's still sent to)",
      h.out.status(h.now) == "quiet" and h.states()[-1][0] >= 4.0)
h.answer()
check("...answered again: in touch", h.out.status(h.now) == "on" and h.told == 2)
slow = Hand()
slow.answer()
bars = []
for ms in (10, 50, 120, 400, 400, 400, 400):
    slow.run(1.0 - slow.now % 1.0 + 1e-6)              # (to its next hello)
    slow.now += ms / 1000
    slow.answer()
    bars.append(slow.out.bars(slow.now))
slow.answer(ts=0)
check(f"how well it's getting through is how long its answers take: fewer bars, the longer ({bars}); one it wasn't "
      f"asked for says nothing of that", bars == sorted(bars, reverse=True) and bars[0] == 4 and bars[-1] <= 2
      and slow.out.bars(slow.now) == bars[-1])
h2 = Hand()
h2.run(2.9)
still = h2.out.status(h2.now)
h2.run(0.2)
n = len(h2.sent)
h2.out.press("a", True)
h2.out.once("k", "enter")
h2.run(1.0)
check(f"one that never answers: said after three seconds, and nothing more sent ({h2.out.why!r})",
      still == "asking" and h2.out.status(h2.now) == "failed" and h2.out.why == "Computer not responding"
      and h2.told == 1 and len(h2.sent) == n and h2.out.step(h2.now) is None)

# the buttons
h = Hand()
h.run(0.5)
h.out.press("a", True)
h.run(0.2)
h.out.press("a", False)
h.run(0.2)
sent = h.states(0.5)
check(f"A: sent as it goes down, again a moment later twice (WiFi can lose one), and as it's let go of ({sent})",
      [(round(t, 2), b) for t, _, b, _, _ in sent] == [(0.5, 1), (0.53, 1), (0.6, 1), (0.7, 0), (0.73, 0), (0.8, 0)]
      and all(s[1] == REST and s[3] == [] for s in sent))
h = Hand()
h.out.press("b", True)
h.out.press("b", False)
h.run(0.3)
sent = [(round(t, 2), b) for t, _, b, _, _ in h.states() if t > 0 or b]
check(f"a press let go of in no time (a tap on the web page's copy of the screen): held there a moment ({sent})",
      [b for _, b in sent[:2]] == [2, 2] and next(t for t, b in sent if not b) == 0.05)
h = Hand(style=(False, False))
said = {}
for name in ("x", "y", "l", "r", "up", "select", "start"):
    h.out.press(name, True, False, False)
    said[name] = h.last()[1:3]
    h.out.press(name, False, False, False)
    h.run(0.2)
check(f"the others: a button of the mouse, or keys held as long ({said})",
      said == {"x": (4, []), "y": (0, ["enter"]), "l": (0, ["alt", "left"]), "r": (0, ["alt", "right"]),
               "up": (0, ["up"]), "select": (0, ["esc"]), "start": (0, ["win"])} and h.last() == STILL)
for name in ("a", "b", "x"):
    h.out.press(name, True, False, False)
for name in ("l", "up", "select", "start", "y"):
    h.out.press(name, True, False, False)
check(f"...many at once: all of the mouse's, and no more keys than a keyboard says at once ({h.last()})",
      h.last()[1] == 7 and len(h.last()[2]) == 6 and len(set(h.last()[2])) == 6)
h = Hand(does={"pc": {"y": "space", "x": "", "b": "win+r; text:calc; enter"}, "tv": {"start": "home"}})
for name in ("y", "x", "b"):
    h.out.press(name, True)
check(f"what a button does, changed in shortcuts.txt: a key of yours, nothing at all, or steps, done once as it's "
      f"pressed ({h.last()}, {h.did()})", h.last()[1:3] == (0, ["space"])
      and list(h.did().values()) == [("k", "win+r"), ("x", b"calc".hex()), ("k", "enter")]
      and h.out.does("start") == "win")

# the pointer
h = Hand(style=(False, False))
h.out.stick("lx", 127)
h.run(0.03)
full_on = h.last()[0]
h.out.stick("lx", 64)
h.run(0.03)
half = h.last()[0]
h.out.stick("lx", 15)
h.run(0.03)
barely = h.last()[0]
check(f"the left stick all the way: 1400 pixels a second; halfway, a fifth of that; barely off its middle: none "
      f"({full_on}, {half}, {barely})", full_on == (1400, 0, 0, 0) and 240 <= half[0] <= 290 and barely == REST)
h.out.stick("lx", 90)
h.out.stick("ly", -90)
h.run(0.03)
slant = h.last()[0]
check(f"...on the slant: as fast as it's pushed far, across and up ({slant})",
      slant[0] == -slant[1] and 1380 <= (2 * slant[0] ** 2) ** 0.5 <= 1401)
h.out.stick("lx", 127)
h.out.stick("ly", 0)
h.out.press("l2", True, False, False)
slow_ = h.last()[0][0]
h.out.press("l2", False, False, False)
h.run(0.1)
h.out.press("r2", True, False, False)
fast_ = h.last()[0][0]
h.out.press("l2", True, False, False)
both = h.last()[0][0]
check(f"...with L2 held a third as fast, with R2 two and a half times; both: the slow one ({slow_}, {fast_}, {both})",
      (slow_, fast_, both) == (420, 3500, 420) and h.last()[2] == [])
h = Hand(style=(False, False), speed=50)
h.out.stick("lx", 127)
h.run(0.03)
at50 = h.last()[0][0]
n = len(h.sent)
h.out.set_speed(200)
check(f"the pointer's speed, set on the web page: that share of it, and a change sent at once ({at50}, "
      f"{h.last()[0][0]})", at50 == 700 and len(h.sent) == n + 1 and h.last()[0][0] == 2800)
h.out.set_speed(200)
check("...to what it is already: nothing sent for it", len(h.sent) == n + 1)
h.out.stick("lx", 0)
h.out.stick("ry", -127)
h.out.stick("rx", 127)
h.run(0.03)
check(f"the right stick up and right: the wheel, ten notches a second up and sideways, whatever the pointer's speed "
      f"({h.last()[0]})", h.last()[0] == (0, 0, 10, 10))
h.out.stick("rx", 9)
h.out.stick("ry", -5)
h.run(0.03)
check(f"...nearer the middle than a stick rests: still ({h.last()})", h.last() == STILL)
n, t0 = len(h.states()), h.now
for k in range(100):                                   # (a stick moving for a tenth of a second: 100 places)
    h.out.stick("lx", 20 + k)
    h.run(0.001)
h.run(0.03)
went = h.states()[n:]
check(f"...moving: sent no oftener than fifty times a second, and where it ends up ({len(went)} packets for 100 "
      f"places)", 4 <= len(went) <= 8 and went[-1][1][0] == M.pace(M.pointer_pace(round(119 / 127, 2), 0, 2)[0]))
h.out.let_go()
check("its controller unplugged: everything let go of", h.last() == STILL and h.out.held_now() == set())

# a controller with no stick: its d-pad's the left stick, its L and R the wheel
h = Hand()
h.out.press("right", True)
h.run(0.05)
h.out.press("right", False)
h.run(0.5)
went = [s for s in h.states() if s[1][0]]
check(f"d-pad right tapped, no stick on its controller: the pointer a little way, for a moment ({went[0]} to "
      f"{went[-1][0]})", went[0][0] == 0.0 and all(s[1] == (58.6, 0, 0, 0) and s[3] == [] for s in went)
      and near(next(s[0] for s in h.states() if s[0] > 0 and not s[1][0]), 0.08))
h = Hand()
h.out.press("down", True)
h.run(2.0)
grow = [s for s in h.states() if 0.25 <= s[0] <= 1.26]
gaps = [round(b[0] - a[0], 3) for a, b in zip(grow, grow[1:])]
check(f"...held: that fast for a quarter of a second, then faster and faster, all the way a second on ({len(grow)} "
      f"packets as it grows, {min(gaps)} to {max(gaps)}s apart)",
      all(s[1] == (0, 58.6, 0, 0) for s in h.states() if 0 < s[0] < 0.25)
      and [s[1][1] for s in grow] == sorted(s[1][1] for s in grow) and h.last() == ((0, 1400, 0, 0), 0, [], 0)
      and 0.03 <= min(gaps) and max(gaps) <= 0.05)
check("...and once it's all the way, only the beat",
      {round(b[0] - a[0], 2) for a, b in zip(h.states(), h.states()[1:]) if a[0] > 1.34} == {0.25})
h.out.press("down", False)
check("...let go of: still at once", h.last() == STILL)
h = Hand()
h.out.press("right", True)
h.out.press("up", True)
h.run(2.0)
far = h.last()[0]
h.out.press("left", True)
check(f"two ways at once: between them, and no faster than one ({far}); the opposite way too: just up "
      f"({h.last()[0]})", far[0] == -far[1] and 1380 <= (2 * far[0] ** 2) ** 0.5 <= 1405
      and h.last()[0] == (0, -1400, 0, 0))
h = Hand()
h.out.press("l", True)
h.run(0.04)
h.out.press("l", False)
h.run(0.6)
sent = [(round(t, 2), s[2]) for t, s, _, _, _ in h.states() if t > 0 or s[2]]
check(f"L tapped, no stick on the right: the wheel up, all the way, for as long as one notch takes ({sent[:4]})",
      sent[0] == (0.0, 10) and all(v == 10 for t, v in sent if t < 0.15)
      and next(t for t, v in sent if not v) == 0.15 and all(s[3] == [] for s in h.states()))
h = Hand()
h.out.press("r", True)
h.run(3.0)
at = {round(t, 2): s[2] for t, s, _, _, _ in h.states()}
check(f"R held: down a notch, at rest, then on from 0.4s, faster, all the way by 1.9s ({at[0.0]}, {at[0.15]}, "
      f"{at[0.4]}, {h.last()[0]})", at[0.0] == -10 and at[0.15] == 0 and -5 < at[0.4] < -3
      and h.last()[0] == (0, 0, -10, 0) and all(v == 0 for t, v in at.items() if 0.15 <= t < 0.4))
h = Hand()
told = h.told
h.out.press("a", True, False, False)
check("a button from another kind of controller: the screen's told (what it says each does changes)",
      h.told == told + 1 and h.out.style == (False, False))
h.out.press("a", False, False, False)
h.out.stick("rx", 50)
h.out.press("up", True, True, True)
check(f"what's held, for the screen ({sorted(h.out.held_now())}); and where the sticks are, a d-pad as one of them "
      f"({h.out.pushes(h.now)})", h.out.held_now() == {"up", "rs"} and h.out.pushes(h.now) == (0, -0.3, 0.39, 0))

# what's done just once
h = Hand()
h.answer()
h.run(0.5)
check("keys together, once: with a number, in a packet at once", h.out.once("k", "ctrl+c") and h.did(0.5)
      == {1: ("k", "ctrl+c")})
h.run(0.21)
again = [round(at, 2) for at, p in h.packets("h", 0.5) if p.get("e")]
check(f"...again, twenty times a second, till it's answered ({again})", again == [0.5, 0.55, 0.6, 0.65, 0.7])
h.out.answer(b'{"t":"ok","e":1}', h.now)
h.run(0.3)
check("...answered: not again", not [p for at, p in h.packets("h", 0.71) if p.get("e")])
h.out.once("x", "It\u2019s 5 o\u2019clock: \u201chello there, how are you?\u201d")
h.out.once("w", 400)
h.out.once("k", "enter")
did = h.did(1.0)
check(f"a text: its letters' bytes, a few at a time, with the plain quotes a board can type; then a wait, then Enter "
      f"({did})", b"".join(bytes.fromhex(v) for k, v in did.values() if k == "x")
      == b"It's 5 o'clock: \"hello there, how are you?\"" and all(len(v) <= 48 for k, v in did.values() if k == "x")
      and list(did) == [2, 3, 4, 5] and list(did.values())[2:] == [("w", 400), ("k", "enter")])
h.out.answer(b'{"t":"ok","e":3}', h.now)
h.run(0.06)
check("...answered as far as the text: the rest again", list(h.did(round(h.now - 100 - 0.02, 4))) == [4, 5])
told = h.told
h.run(2.6)
n = len(h.sent)
h.run(1.0)
check("...no answer for two and a half seconds: given up on (not all of it at once when it's back), and said",
      h.out.missed and h.told > told and not h.out.once_todo and not any(b'"e":' in d for _, d in h.sent[n:]))
h = Hand()
h.answer()
h.out.once("x", "z" * 1200)
first = h.packets("h")[-1][1]
check(f"a long text: twelve pieces a packet at most, none longer than a network carries in one ({len(first['e'])}, "
      f"{len(h.sent[-1][1])} bytes)", len(first["e"]) == 12 and len(h.sent[-1][1]) < 1400)
upto = 0
for k in range(60):                                    # (the board takes a piece every half second, and says how far
    h.run(0.1)                                         # it's got as often as it's sent to)
    if k % 5 == 4:
        upto += 1
    h.out.answer(b'{"t":"ok","e":%d}' % upto, h.now)
check(f"...typed there bit by bit, for longer than an answer's waited for: not given up on while the board answers "
      f"({len(h.out.once_todo)} pieces left)", not h.out.missed and len(h.out.once_todo) == 50 - upto)
for k in range(160):
    h.run(0.1)
    h.out.answer(b'{"t":"ok","e":%d}' % upto, h.now)
check("...answered, but nothing more of it done in fifteen seconds: given up on", h.out.missed and not h.out.once_todo)
h = Hand()
h.answer()
check("a shortcut: its steps, one after the other; one with a word it doesn't know: none of it",
      h.out.do("win+r; wait:300; text:calc; enter") and not h.out.do("win+r; florp") and list(h.did().values())
      == [("k", "win+r"), ("w", 300), ("x", b"calc".hex()), ("k", "enter")])
pc_ = Hand(here=HERE.replace(b'"esp32"', b'"pc"'))
pc_.out.once("x", "caf\u00e9")
check("a program on a computer, with no board: its letters as they are",
      bytes.fromhex(pc_.did()[1][1]).decode() == "caf\u00e9")

# let go of, paused, a TV's
h = Hand()
h.answer()
h.out.press("a", True)
h.out.press("right", True)
h.run(0.1)
h.out.rest()
check(f"another page on this one's screen: what's held is let go of there, and does nothing till it's pressed again "
      f"(it's still held here) ({h.last()})", h.last() == STILL and h.out.held_now() == {"a", "right"})
h.run(0.3)
check("...", h.last() == STILL)
h.out.press("a", False)
h.out.press("a", True)
check("...pressed again: held", h.last()[1] == 1)
h.out.pause(True)
h.out.stick("lx", 127)
h.run(0.5)
check("its menu open: paused, nothing held and nothing moving, whatever's pushed; and the beat goes on",
      h.last() == (REST, 0, [], 1) and all(s[1:] == (REST, 0, [], 1) for s in h.states(0.41)))
h.out.pause(False)
check("...shut: carries on, with what's held", h.last()[1] == 1 and h.last()[0][0] == 1400 and h.last()[3] == 0)
h = Hand(style=(False, False))
h.answer()
h.out.press("a", True, False, False)
told = h.told
check("a computer's, made a TV's: said in the next packet, what was held let go of first, and the screen's told",
      h.out.set_tv(True) and h.out.tv and h.told == told + 1 and h.last() == STILL
      and h.packets("h")[-1][1]["m"] == "tv")
h.out.press("a", False, False, False)
said = {}
for name in ("a", "l", "right", "l3", "start"):
    h.out.press(name, True, False, False)
    said[name] = h.last()[1:3]
    h.out.press(name, False, False, False)
    h.run(0.2)
check(f"...its buttons a TV remote's keys ({said})", said == {"a": (0, ["enter"]), "l": (0, ["f9"]),
                                                             "right": (0, ["right"]), "l3": (0, ["f8"]),
                                                             "start": (0, ["f5"])})
t0 = round(h.now - 100, 4)
h.out.stick("ly", 127)
h.run(1.0)
taps = [(at, e[2]) for at, p in h.packets("h", t0) for e in p.get("e", [])]
firsts = {}
for at, p in h.packets("h", t0):
    for no, _, key in p.get("e", []):
        firsts.setdefault(no, (round(at - t0, 2), key))
firsts = list(firsts.values())
check(f"...the left stick pushed: an arrow, again after 0.4s and then nine or ten times a second, the pointer still "
      f"({firsts[:4]}, {len(firsts)} in a second)", firsts[0] == (0.0, "down") and 0.38 <= firsts[1][0] <= 0.42
      and all(k == "down" for _, k in firsts) and 6 <= len(firsts) <= 9 and all(s[1] == REST for s in h.states(t0)))
h.out.stick("ly", 0)
h.out.stick("ry", -127)
h.run(0.05)
h.out.stick("ry", 0)
h.run(0.3)
last = list(h.did(t0).values())[-1]
check(f"...the right one pushed up: the volume, once ({last}, {h.out.tapped[0]})", last == ("k", "f10")
      and h.out.tapped[0] == "f10" and len(h.did(t0)) == len(firsts) + 1)
h.out.stick("ly", 127)
h.out.rest()
h.run(1.0)
check("...one that's pushed as another page opens: nothing till it's let go of", len(h.did(t0)) == len(firsts) + 1)
h = Hand(does={"pc": {}, "tv": {"start": "home"}})
h.out.press("right", True)
h.out.set_tv(True)
h.out.press("right", False)
h.out.press("right", True)
check(f"a TV's, on a controller with no stick: its d-pad's the arrow keys, not a pointer ({h.last()})",
      h.last() == (REST, 0, ["right"], 0) and h.out.does("start") == "home")

# HOME, and goodbye
h = Hand()
h.answer()
h.out.press("a", True)
h.run(0.2)
h.out.press("home", True)
h.run(1.0)
check(f"HOME down: never sent; how long it's been held is known ({h.out.home_held(h.now):.1f}s)",
      near(h.out.home_held(h.now), 1.0) and all(s[1:] == (REST, 1, [], 0) for s in h.states(0.21))
      and h.out.held_now() == {"a", "home"})
h.out.press("home", False)
check("...let go of: that's all, here (what it does is the screen's to say)", h.out.home_held(h.now) == 0
      and h.last()[1] == 1 and h.out.status(h.now) == "on")
n = len(h.sent)
h.out.stop()
h.out.press("b", True)
h.out.once("k", "enter")
h.out.set_speed(250)
h.run(1.0)
check(f"let go of: the board's told so, twice, and nothing after ({h.sent[n:]})",
      [json.loads(d) for _, d in h.sent[n:]] == [{"t": "bye", "sid": h.out.sid}] * 2 and h.out.step(h.now) is None)

# what the board says meanwhile
h = Hand()
h.answer()
told = h.told
h.answer(btn=0)
h.answer(btn=1)
check("its BOOT button pressed: known, once", h.out.boots == 1 and h.told == told + 1)
h.answer(btn=1)
h.answer(btn=0)
check("...the board off and on again (its count from nothing): not a press", h.out.boots == 1)
h.answer(btn=1)
check("...and pressed after that: one", h.out.boots == 2)
told = h.told
h.answer(btn=1, usb="asleep")
h.answer(btn=1, usb="asleep", caps=1)
check("the computer's gone to sleep, and Caps Lock's on: the screen's told each time",
      h.told == told + 2 and h.out.usb == "asleep" and h.out.caps)
h.answer(btn=1, name="Desk PC")
check("a name it's been given meanwhile (from another of your Pietatos): the screen has it", h.out.name == "Desk PC")
h = Hand(name="Computer (.77)")
h.answer()
h.run(1.0)
h.answer()
check("...one told apart from another by the end of its address keeps that, while it gives the same name",
      h.out.name == "Computer (.77)")
h = Hand(here=HERE.replace(b'"busy":""', b'"busy":"Kitchen"'))
h.run(1.0)
h.answer(busy="Kitchen")
taking = [p.get("take") for _, p in h.packets("h")]
ok = h.out.status(h.now) == "on"
h.run(1.0)
h.answer(busy="")
check(f"one another Pietato has: taken off it, said in every packet of the first second and a half ({taking})",
      ok and set(taking) == {1} and h.packets("h")[-1][1].get("take") is None and h.out.status(h.now) == "on")
h.run(1.0)
h.answer(busy="Kitchen")
check(f"...and taken back: said, and nothing more's sent ({h.out.why!r})", h.out.status(h.now) == "failed"
      and h.out.why == "Kitchen has Computer now" and h.out.step(h.now) is None)

# ---- an older sketch's board, which works out by itself what the buttons do ------------------------------------------
h = Hand(OLD_PC)
check(f"an older sketch's: what's held and where the sticks are, as that one reads it; the same hello "
      f"({h.sent[0][1][:60]}...)", h.old() == [(0.0, [], REST, 0)] and h.kinds("h") == [] and h.kinds("hello") == [0.0]
      and not h.out.types() and h.out.does("a") == "left_click" and h.out.does("l3") == "")
h.run(1.0)
check("...the beat, and a pointer speed in every packet, for one that takes it",
      h.speeds() == [(t, 100) for t in (0.0, 0.03, 0.1, 0.35, 0.6, 0.85)])
h.out.answer(OLD_PC, h.now)
check("...answered: in touch", h.out.status(h.now) == "on" and h.told == 1 and h.out.bars(h.now) == 4)
h.out.press("a", True)
h.run(0.2)
h.out.press("a", False)
h.run(0.2)
sent = h.old(1.0)
check(f"...A: held there by its name, as it changes and again a moment later ({[(s[0], s[1]) for s in sent]})",
      [(round(t, 2), b) for t, b, _, _ in sent] == [(1.0, ["A"]), (1.03, ["A"]), (1.1, ["A"]), (1.2, []), (1.23, []),
                                                    (1.3, [])])
check("...nothing done just once: it can't", not h.out.once("k", "enter") and not h.out.do("ctrl+c"))
h.out.set_speed(60)
check("...the web page's slider: a packet with the new speed at once", h.speeds(1.4) == [(1.4, 60)])
h.out.press("right", True)
h.run(0.05)
h.out.press("right", False)
h.run(0.4)
went = [s for s in h.old(1.4) if s[2][0]]
check(f"...a d-pad with no stick beside it: the left stick a little way, for a moment ({went[0][2]})",
      all(s[2] == (0.3, 0, 0, 0) and s[1] == [] for s in went) and round(went[-1][0], 2) <= 1.48)
h.out.press("l", True)
h.run(0.04)
h.out.press("l", False)
h.run(0.4)
check("...L: the right stick up for a moment", (0, 0, 0, -1) in [s[2] for s in h.old(1.85)]
      and h.old_last() == ([], REST, 0) and not any("L1" in s[1] for s in h.old()))
h.out.press("up", True, False, False)
h.out.press("l", True, False, False)
check(f"...a controller with sticks: its d-pad and its L as themselves ({h.old_last()})",
      h.old_last() == (["UP", "L1"], REST, 0))
h.out.pause(True)
check("...this one's menu open: paused, everything let go of there", h.old_last() == ([], REST, 1))
h.out.pause(False)
h.out.let_go()
h.out.stick("ry", -64)
h.run(0.03)
check(f"...a stick as it's pushed ({h.old_last()})", h.old_last() == ([], (0, 0, 0, -0.5), 0))
h.out.stick("ry", 0)
n = len(h.sent)
check("...made a TV's: it's asked to be, and says so itself", h.out.set_tv(True) and not h.out.tv
      and h.sent[n:] == [(round(h.now - 100, 4), b'{"t":"mode"}')])
h.out.press("right", True)
told = h.told
h.out.answer(OLD_TV, h.now)
h.run(0.03)
check(f"...it is: what was held as a stick is let go of, and it calls itself TV now ({h.old_last()})",
      h.out.tv and h.out.acts == TV_ACTS and h.out.says == TV_SAYS and h.told == told + 1
      and h.old_last() == ([], REST, 0) and h.out.name == "TV")
h.out.press("right", False)
h.out.press("right", True)
h.out.press("l", True)
check(f"...every button as itself, the d-pad and L too ({h.old_last()})", h.old_last() == (["RIGHT", "L1"], REST, 0))
h.out.stop()
check("...let go of: told so", h.sent[-1][1] == b'{"t":"bye","sid":%d}' % h.out.sid)
h = Hand(OLDEST)
h.out.answer(OLDEST, h.now)
h.run(0.5)
h.out.set_speed(200)
h.run(0.5)
check("the first there was: no pointer speed in any packet, and it can't be a TV's",
      {v for _, v in h.speeds()} == {None} and not h.out.set_tv(True) and not h.out.both)
h.answer(name="ESP32 mouse")
h.out.press("a", True)
check("...the new sketch put on it meanwhile (its answer says so): spoken to as that one is from then on",
      h.out.v == 2 and h.out.types() and h.last()[1] == 1 and h.out.status(h.now) == "on")

# ---- the sketch, built for a stand-in board --------------------------------------------------------------------------
HELLO = pkt(M.hello_packet(7, "Den", 81234))
KITCHEN = pkt(M.hello_packet(9, "Kitchen", 5), "10.0.0.9", 50000)
RED, BLUE, GREEN, YELLOW, PURPLE, MAGENTA = (20, 0, 0), (0, 0, 20), (0, 20, 0), (20, 12, 0), (10, 0, 20), (20, 0, 20)


def hand(seq, sid=7, me="Den", tv=False, **k):
    return M.hand_packet(sid, seq, me, tv, **k)


def played(h, prog, start=1000, tail=500, kept=None, before=()):
    """What the board did with what a sender sent, each packet at the moment it was sent."""
    lines = ["wifi 1", *before, f"t {start}"]
    for at, data in h.sent:
        lines += [f"t {start + round(at * 1000)}", pkt(data)]
    lines.append(f"t {start + round(h.sent[-1][0] * 1000) + tail}")
    return board(prog, lines, kept=kept)


def lit(got):
    return [tuple(c) for _, _, *c in got["L"]]


if not B.CAN:
    print("(no g++ here: the sketch isn't built; the Pi's side is still looked at)")
    PROG = None
else:
    check("as it comes, with no WiFi filled in, it doesn't build: it says what to fill in",
          build("asis") is None
          and "Fill in HOME_SSID and HOME_PASS (your WiFi), or give AP_PASS a password" in B.BUILT["said"])
    check("...a password of its own too short for a network: said",
          build("short", own_pass="short") is None and "AP_PASS needs 8 or more characters" in B.BUILT["said"])
    PROG = build("home", home="Den", home_pass="password1")
    check(f"with your WiFi filled in, it builds for the stand-in board, no warnings ({B.BUILT['said'][-800:]})",
          PROG is not None)
    if not B.BUILT["checked"]:
        print("(this machine's compiler has no checked builds: writes past the end of things aren't looked for)")

if PROG:
    # -- your WiFi --
    got = board(PROG, ["t 61000"])
    asked = [t for t, _ in got["W"]]
    check(f"your WiFi isn't there: asked for, and again every twenty seconds, red all the while ({got['W']})",
          [w for _, w in got["W"]] == ["Den|password1"] * 4 and asked[0] == 0
          and all(20000 < b - a <= 20500 for a, b in zip(asked, asked[1:]))
          and lit(got) == [RED] and got["M"] == [(0, 1)] and got["SLEEP"] == [(0, 0)])
    check("...and no network of its own, ever (it has no password for one)", got["A"] == [] and got["AOFF"] == [])
    check(f"it's a USB mouse and keyboard named for Pietato, that may wake the computer; its BOOT button read "
          f"({got['USBNAME']}, {got['ATT']}, {got['PIN']})",
          got["USBNAME"] == ["Pietato Mouse"] and got["ATT"] == [(0x60,)] and got["PIN"] == [(0, 5)])
    got = board(PROG, ["t 5000", "wifi 1", "t 10000", "wifi 0", "t 12000", "wifi 1", "t 13000", HELLO, "t 13100"])
    said = [line for _, line in got["#"]]
    check(f"there from 5s: on it at once, blue (waiting for a Pietato), its UDP begun on it ({said})",
          'On your WiFi "Den" as 10.0.0.77' in said and [(t // 250 * 250, c) for t, _, *c in got["L"]][:2]
          == [(0, list(RED)), (5000, list(BLUE))] and (5000, 5566) in [(t // 250 * 250, p) for t, p in got["B"]])
    check("...lost: red again, and looked for; back: blue again",
          "Lost your WiFi - looking for it" in said and lit(got) == [RED, BLUE, RED, BLUE] and len(got["S"]) == 1)
    # -- a hello --
    got = board(PROG, ["wifi 1", "t 1000", HELLO, "t 1100", KITCHEN, "t 1200"])
    check(f"a hello: answered to whoever asked, at once, in the words kept here ({got['S'][0][3][:70]}...)",
          [(t, a, p) for t, a, p, _ in got["S"]] == [(1000, "10.0.0.5", 40000), (1100, "10.0.0.9", 50000)]
          and got["S"][0][3] == HERE)
    got = board(PROG, ["wifi 1", "t 1000", pkt(b'{"t":"hello"}'), "t 1100"])
    read = M.read_here(got["S"][0][3])
    check(f"an older Pietato's hello: a name for its list that says what to do, and nothing its buttons do "
          f"({read['name']!r})", read["name"] == "Update this Pietato first" and read["acts"] == {} and read["v"] == 1)
    got = board(PROG, ["wifi 1", "t 1000", "usb 1 1", HELLO, "t 1100", "usb 0 0", HELLO, "t 1200", "usb 1 0", "leds 2",
                       HELLO, "t 1300"])
    check("how it's getting on with what it's plugged into: asleep, off, and Caps Lock on",
          [(r["usb"], r["caps"]) for r in (M.read_here(d) for *_, d in got["S"])]
          == [("asleep", False), ("off", False), ("ok", True)])

    # -- a Pietato has it --
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1, clicks=1)), "t 1100", pkt(hand(2)), "t 1200",
                       pkt(hand(3, clicks=2)), "t 1300", pkt(hand(4, clicks=4)), "t 1400",
                       pkt(hand(5, keys=("enter",))), "t 1500", pkt(hand(6, keys=("alt", "left"))), "t 1600",
                       pkt(hand(7, keys=("up", "esc", "win"))),
                       "t 1700", pkt(hand(8)), "t 1800"])
    check(f"a click held as long ({got['MP'][0]}, {got['MR'][0]}); then the right and the middle button",
          got["MP"] == [(1000, 1), (1200, 2), (1300, 4)] and got["MR"] == [(1100, 1), (1300, 2), (1400, 4)])
    check(f"keys held: Enter; Alt and Left together, let go of the other way round; an arrow, Esc and Win "
          f"({got['KP']})",
          got["KP"] == [(1400, 0xB0), (1500, 0x82), (1500, 0xD8), (1600, 0xDA), (1600, 0xB1), (1600, 0x83)]
          and got["KR"][:3] == [(1500, 0xB0), (1600, 0xD8), (1600, 0x82)]
          and sorted(got["KR"][3:]) == [(1700, 0x83), (1700, 0xB1), (1700, 0xDA)])
    check("...green while a Pietato has it, and the Serial Monitor says which",
          lit(got)[-1] == GREEN and "Den connected (10.0.0.5)" in [line for _, line in got["#"]])
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1, motion=(1400, 0, 0, 0))), "t 1900",
                       pkt(hand(2, motion=(1400, 0, 0, 0))), "t 2000", pkt(hand(3, motion=(-33.3, 77.7, 0, 0))),
                       "t 2900", pkt(hand(4, motion=(-33.3, 77.7, 0, 0))), "t 3000",
                       pkt(hand(5, motion=(0, 0, 10, -10))), "t 3900", pkt(hand(6, motion=(0, 0, 10, -10))),
                       "t 4000", pkt(hand(7)), "t 4500"])
    a, b, c = moved(got, till=2000), moved(got, 2000, 3000), moved(got, 3000)
    check(f"1400 pixels a second for a second: that far ({a}); 33 and 78 a second: that far too, in whole pixels "
          f"({b}); the wheel ten notches a second up and left ({c}); and then still",
          1385 <= a[0] <= 1401 and a[1:] == REST[1:] and -34 <= b[0] <= -32 and 76 <= b[1] <= 78
          and (c[0], c[1]) == (0, 0) and 9 <= c[2] <= 10 and -10 <= c[3] <= -9
          and not [m for m in got["MV"] if m[0] > 4010])
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1).replace(b"[0,0,0,0]", b"[1e9,inf,-1e9,3]")), "t 1100",
                       pkt(b'{"t":"h","v":2,"sid":7,"seq":2,"n":"Den","m":"pc","p":0,"s":[nan,"x",5],"b":255,'
                           b'"k":["a","b","c","d","e","f","g","h"]}'), "t 1300"])
    check(f"a speed that can't be, or isn't a number: none; and no more of the mouse's buttons, or keys, than there "
          f"are ({moved(got)}, {got['MP']}, {len(got['KP'])} keys)",
          moved(got)[:2] == (0, 0) and [b for _, b in got["MP"]] == [1, 2, 4] and len(got["KP"]) == 6
          and B.RUNS[-1][0] == 0)

    # -- what's done just once --
    text = "Hello, World! ~{x}\t" + "0123456789" * 3
    once = [(1, "k", "ctrl+c"), (2, "x", text.encode().hex()), (3, "w", 300), (4, "k", "enter")]
    again = [pkt(hand(k, once=once)) for k in range(1, 6)]
    got = board(PROG, ["wifi 1", "t 1000", again[0], "t 1010", again[1], "t 1040", again[2], "t 1100", again[3],
                       "t 1900", again[4], "t 2500", pkt(hand(9, once=[(4, "k", "enter"), (5, "x", "21")])), "t 3000"])
    enter = next(t for t, k in got["KP"] if k == 0xB0)
    last = max(t for t, k in got["KP"] if t < enter)
    check(f"keys together, a text, a wait and Enter, sent five times over: done once, in turn, letter for letter "
          f"({typed(got)!r})", typed(got) == "<ctrl+c>" + text + "\n!" and 300 <= enter - last <= 360)
    check(f"...each time answered with how far that is ({sorted({d for *_, d in got['S']})})",
          [json.loads(d) for *_, d in got["S"]] == [{"t": "ok", "e": 4}] * 5 + [{"t": "ok", "e": 5}])
    letters = [t for t, k in got["KP"] if 32 < k < 127 or k == 9]
    check(f"...a letter's down and up before the next, about forty-five a second "
          f"({letters[-2] - letters[-12]} ms for ten)", 200 <= letters[-2] - letters[-12] <= 240)
    many = [(k + 1, "x", b"abcdefghijklmnopqrstuvwx".hex()) for k in range(12)]
    lines = ["wifi 1"]
    for k in range(80):
        lines += [f"t {1000 + k * 100}", pkt(hand(k + 1, once=many))]
    got = board(PROG, lines + ["t 10000"])
    steps = [json.loads(d)["e"] for *_, d in got["S"]]
    check(f"more than it has room for: taken as there's room, all of it typed, none twice and none lost (up to "
          f"{steps[0]} at first, then {steps[-1]})", typed(got) == "abcdefghijklmnopqrstuvwx" * 12
          and steps[0] == 8 and steps == sorted(steps) and steps[-1] == 12)
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1, keys=("shift",), once=[(1, "k", "shift+a")])), "t 1200",
                       pkt(hand(2, once=[(2, "k", "volumeup"), (3, "k", "florp"), (4, "q", "x"), (5, "k", "b")])),
                       "t 1500"])
    check(f"a key that's held too isn't let go of by a tap with it ({got['KP']}, {got['KR']}); the volume; and what "
          f"it doesn't know is passed over", (1200, 0x81) in got["KR"] and [k for t, k in got["KR"] if t < 1200]
          == [ord("a")] and got["CP"] == [(got["CP"][0][0], 0xE9)] and len(got["CR"]) == 1
          and got["KP"][-1][1] == ord("b") and json.loads(got["S"][-1][3])["e"] == 5)
    got = board(PROG, ["wifi 1", "usb 1 1", "t 2000", pkt(hand(1, once=[(1, "x", b"hi".hex())])), "t 2500",
                       pkt(hand(2, clicks=1)), "t 2550", pkt(hand(3)), "t 3100", pkt(hand(4, clicks=1)), "t 3300",
                       pkt(hand(5)), "usb 1 0", "t 3500"])
    check(f"the computer asleep: a key or a click wakes it (asked once a second at most), and what was typed is typed "
          f"once it's awake ({got['WAKE']}, {typed(got)!r})",
          [t for t, in got["WAKE"]] == [2000, 3100] and typed(got) == "hi"
          and min(t for t, _ in got["KP"]) >= 3300)

    # paused, quiet, goodbye
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1, clicks=1, motion=(1400, 0, 0, 0), keys=("a",))), "t 1200",
                       pkt(hand(2, paused=True)), "t 1700", pkt(hand(3, clicks=1)), "t 1800", "t 3000",
                       pkt(hand(4, clicks=1)), "t 3100", pkt(b'{"t":"bye","sid":8}'), "t 3200",
                       pkt(b'{"t":"bye","sid":7}'), "t 3300"])
    check(f"paused: everything let go of, the pointer still, yellow ({got['MR'][0]})",
          got["MR"][0] == (1200, 1) and got["KR"] == [(1200, ord("a"))]
          and not [m for m in got["MV"] if 1210 < m[0] < 1700] and YELLOW in lit(got))
    check(f"...carries on: held again ({got['MP']})", got["MP"][1] == (1700, 1))
    check(f"nothing from it for a second: everything let go of, and blue ({got['MR'][1]})",
          1800 + 900 <= got["MR"][1][0] <= 1800 + 1010 and "Lost the Pietato - waiting for it..."
          in [line for _, line in got["#"]])
    check("...heard from again, still held: held again; a goodbye from another go at it: nothing; its own: let go of",
          got["MP"][2] == (3000, 1) and got["MR"][2] == (3200, 1) and lit(got)[-4:] == [GREEN, BLUE, GREEN, BLUE])
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1, once=[(1, "x", (b"z" * 100).hex())])), "t 1500",
                       pkt(b'{"t":"bye","sid":7}'), "t 4000"])
    check(f"...let go of with a text half typed: the rest isn't ({len(typed(got))} letters), and no key's left down",
          15 <= len(typed(got)) <= 25 and len(got["KP"]) == len(got["KR"]))
    # the order of its packets, and one Pietato at a time
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(5, clicks=1)), "t 1100", pkt(hand(4)), pkt(hand(5)), "t 1200",
                       pkt(hand(1, sid=8, clicks=2)), "t 1300", pkt(hand(2, sid=8, clicks=2), port=40001), "t 1400",
                       pkt(hand(9, sid=9, me="Kitchen", clicks=4), "10.0.0.9", 50000), KITCHEN,
                       pkt(b'{"t":"bye","sid":8}', "10.0.0.9", 50000), "t 1500", HELLO.replace(" 40000 ", " 40777 "),
                       "t 1600", pkt(hand(10, sid=9, me="Kitchen", clicks=4, take=True), "10.0.0.9", 50000), "t 1700",
                       pkt(hand(3, sid=8, clicks=1), port=40001), HELLO, "t 1800"])
    check(f"an older packet, or the same one again: left alone ({got['MP'][:1]}, {got['MR'][:1]})",
          got["MP"][0] == (1000, 1) and got["MR"][0] == (1200, 1))
    check(f"another go at it from the same Pietato (a new number, or another port): a fresh start, what was held let "
          f"go of first ({got['MP'][1:3]}, {got['MR'][1:2]})",
          got["MP"][1:3] == [(1200, 2), (1300, 2)] and got["MR"][1] == (1300, 2))
    told = [(t, a, M.read_here(d)["busy"]) for t, a, _, d in got["S"]]
    check(f"another Pietato, while this one has it: its buttons and its goodbye nothing, and it's told who has it "
          f"({told})", told[:2] == [(1400, "10.0.0.9", "Den"), (1500, "10.0.0.5", "")])
    check(f"...unless it takes it: then it's that one's, what the first held let go of, and the first is told who "
          f"has it ({got['MP'][3:]}, {got['MR'][2:]})", got["MP"][3:] == [(1600, 4)] and got["MR"][2] == (1600, 2)
          and told[2] == (1700, "10.0.0.5", "Kitchen")
          and "Kitchen connected (10.0.0.9)" in [line for _, line in got["#"]])

    # -- its name, and which of the two it is --
    kept = S + "/kept"
    name = "Caf\u00e9 desk"
    got = board(PROG, ["wifi 1", "t 1000", pkt(b'{"t":"name","n":"' + name.encode() + b'"}'), "t 1100", HELLO,
                       "t 1200"], kept=kept)
    check(f"given a name: it answers with it, and keeps it ({M.read_here(got['S'][0][3])['name']!r})",
          [M.read_here(d)["name"] for *_, d in got["S"]] == [name, name] and [k[1:] for k in got["K"]]
          == [("name", name)])
    got = board(PROG, ["wifi 1", "t 1000", HELLO, "t 1100", pkt(hand(1, tv=True)), "t 1200", HELLO, "t 1300"],
                kept=kept)
    check("...plugged in again: still that; and made a TV's by the one that has it: kept too, magenta, and that name "
          "still its own", [(M.read_here(d)["name"], M.read_here(d)["tv"]) for *_, d in got["S"]]
          == [(name, False), (name, True)] and [k[1:] for k in got["K"]] == [("mode", "1")] and MAGENTA in lit(got))
    got = board(PROG, ["wifi 1", "t 1000", pkt(b'{"t":"name","n":""}'), "t 1100"], kept=kept)
    check("...its name taken away: TV, as it's a TV's", M.read_here(got["S"][0][3])["name"] == "TV"
          and [c for c in lit(got)][-1] == PURPLE)
    long = "\u00e9" * 40
    got = board(PROG, ["wifi 1", "t 1000", pkt(('{"t":"name","n":"' + long + '"}').encode()), "t 1100",
                       pkt(b'{"t":"name","n":"a\\\\b\\"c"}'), "t 1200", pkt(b'{"t":"name"}'), "t 1300"])
    check("a name too long: as much as it keeps, whole letters only; one that would end its answer early: not as it is",
          [M.read_here(d)["name"] for *_, d in got["S"]] == ["\u00e9" * 16, "a__b_"] and B.RUNS[-1][0] == 0)
    mine = build("mine", home="Den", home_pass="password1", name="Desk PC")
    got = board(mine, ["wifi 1", "t 1000", HELLO, "t 1100"])
    check("a name filled in before it's flashed: said till it's given another",
          M.read_here(got["S"][0][3])["name"] == "Desk PC")

    # -- its BOOT button --
    kept = S + "/kept_boot"
    got = board(PROG, ["wifi 1", "t 1000", "boot 1", "t 1020", "boot 0", "t 1030", "boot 1", "t 1100", "boot 0",
                       "t 1300", HELLO, "t 1400"], kept=kept)
    check(f"its BOOT button pressed (once, however it bounces) with nobody controlling it: a TV's, kept, purple "
          f"({got['K']})", got["K"] == [(1000, "mode", "1")] and "TV mode" in [line for _, line in got["#"]]
          and lit(got)[-1] == PURPLE and M.read_here(got["S"][0][3])["tv"] and M.read_here(got["S"][0][3])["btn"] == 0)
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1)), "t 1100", "boot 1", "t 1200", "boot 0", pkt(hand(2)),
                       "t 1300"])
    check("...with one controlling it: that one's told at once, unasked, and it's for that one to say which it is",
          [(t, a, M.read_here(d)["btn"], M.read_here(d)["ts"]) for t, a, _, d in got["S"]]
          == [(1100, "10.0.0.5", 1, 0)] and not got["K"])
    got = board(PROG, ["wifi 1", "t 1000", pkt(hand(1)), "t 1100", "leds 2", "t 1200", "usb 1 1", pkt(hand(2)),
                       "t 1300"])
    check("...Caps Lock, or the computer going to sleep: told too, as it happens",
          [(M.read_here(d)["caps"], M.read_here(d)["usb"]) for *_, d in got["S"]] == [(True, "ok"), (True, "asleep")])
    nob = build("nob", home="Den", home_pass="password1", boot=-1, led=-1)
    got = board(nob, ["wifi 1", "t 1000", "boot 1", "t 1200", "boot 0", "t 1300"])
    check("no BOOT button and no LED given: neither's touched", nob is not None and not got["K"] and not got["L"]
          and not got["PIN"])
    olds = [build("old", core=core, home="Den", home_pass="password1") for core in ("3,0,4", "2,0,17")]
    gots = [board(old, ["wifi 1", "t 1000"]) for old in olds if old]
    check("built for the board's older software (3.0.4, 2.0.17): its LED lit by that one's own name for it",
          len(gots) == 2 and all(lit(got) == [RED, BLUE] and not got["OLD"] for got in gots))

    # what isn't a packet
    junk = [b"\x00\x01\x02", b"{", b'{"t":"h"}', b'{"t":"h","v":2,"sid":7,"seq":1,"b":',
            b'{"t":"h","v":2,"sid":7,"seq":2,"k":["', b'{"t":"h","v":2,"sid":7,"seq":3,"k":["' + b"Q" * 300 + b'"]}',
            b'{"t":"h","v":2,"sid":99999999999999999999,"seq":99999999999999999999,"s":[1e99,nan,,],"b":-1,"k":[]}',
            b'{"t":"h","v":2,"sid":7,"seq":4,"e":[[1,"x","' + b"z" * 300 + b'"]]}',
            b'{"t":"h","v":2,"sid":7,"seq":5,"e":[[2,"x","6"],[3,"k","+++"],[4,"w","-5"],[5,"w",99999999999999],[',
            b"[" * 900,
            b'{"t":"h","v":2,"sid":7,"seq":6,"e":[[6,"k"', b'{"t":"h","v":2,"sid":7,"seq":7,"e":[[7,"x","41',
            b'{"t":"' + b"s" * 200 + b'"}', b"A" * 1499, b'{"t":"name","n":"' + b"\xff" * 400,
            b'{"t":"h","b":7,' + b" " * 4000 + b"}", b'"t":"hello"', b'{"t":"hello","v":2' + b"}" * 580,
            b'{"t":"h","n":"' + "\u00e9".encode() * 400 + b'"}', b'{"t":"bye","sid":']
    lines = ["wifi 1", "t 1000"]
    for k, data in enumerate(junk):
        lines += [pkt(data), f"t {1100 + k * 100}"]
    got = board(PROG, lines + ["t 6000", pkt(b'{"t":"name","n":""}'), "t 6100", HELLO, "t 6200"])
    check(f"what isn't a packet ({len(junk)} of them): it carries on, types nothing, and still answers a hello after "
          f"({B.RUNS[-1][0]}, {B.RUNS[-1][1][-200:]!r}, {typed(got)!r})",
          B.RUNS[-1][0] == 0 and got["S"] and got["S"][-1][3] == HERE and typed(got) in ("", "A"))

    # -- this one's own sender, played to it --
    h = Hand()
    h.out.press("right", True)
    h.run(0.05)
    h.out.press("right", False)
    h.run(0.4)
    tap = moved(played(h, PROG))
    check(f"this one's d-pad tapped right (a controller with no stick): the pointer a few pixels right ({tap})",
          3 <= tap[0] <= 6 and tap[1:] == (0, 0, 0))
    far = []
    for secs in (0.5, 1.0, 2.0):
        h = Hand()
        h.out.press("down", True)
        h.run(secs)
        h.out.press("down", False)
        h.run(0.4)
        far.append(moved(played(h, PROG)))
    check(f"...held down half a second, one, two: further each time, across a screen in two ({[f[1] for f in far]})",
          30 <= far[0][1] <= 60 and 250 <= far[1][1] <= 340 and 1500 <= far[2][1] <= 1750
          and all(f[0] == 0 and f[2:] == (0, 0) for f in far))
    quick = []
    for speed in (50, 200):
        h = Hand(speed=speed)
        h.out.press("down", True)
        h.run(1.0)
        h.out.press("down", False)
        h.run(0.4)
        quick.append(moved(played(h, PROG))[1])
    check(f"...with the pointer's speed at 50, and at 200: held down a second, half as far, and twice "
          f"({quick}, to {far[1][1]})", all(abs(q - far[1][1] * k) <= 12 for q, k in zip(quick, (0.5, 2))))
    notches = []
    for held in (0.0, 0.03, 0.1, 0.2, 0.39):
        h = Hand()
        h.out.press("l", True)
        h.run(held)
        h.out.press("l", False)
        h.run(0.6)
        notches.append(moved(played(h, PROG)))
    check(f"this one's L tapped, however quick or slow: the wheel one notch up, never two ({[n[2] for n in notches]})",
          all(n == (0, 0, 1, 0) for n in notches))
    h = Hand()
    h.out.press("r", True)
    h.run(3.0)
    h.out.press("r", False)
    h.run(0.4)
    roll = moved(played(h, PROG))
    check(f"...R held three seconds: a notch, then on and on down ({roll})",
          -30 <= roll[2] <= -18 and roll[:2] == (0, 0))
    h = Hand()
    h.out.press("a", True)
    h.out.press("a", False)
    h.run(0.4)
    got = played(h, PROG)
    check(f"A let go of in no time: a click all the same, held a twentieth of a second ({got['MP']}, {got['MR']})",
          got["MP"] == [(1000, 1)] and got["MR"] == [(1050, 1)])
    h = Hand(style=(False, False))
    h.out.stick("lx", 127)
    h.run(1.0)
    h.out.stick("lx", 0)
    h.out.press("up", True, False, False)
    h.out.press("l", True, False, False)
    h.run(0.2)
    h.out.let_go()
    h.run(0.4)
    got = played(h, PROG)
    check(f"a controller with sticks: its stick the pointer ({moved(got)}), its d-pad an arrow key, its L Alt+Left "
          f"({got['KP']})", 1300 <= moved(got)[0] <= 1410
          and sorted(k[1] for k in got["KP"]) == [0x82, 0xD8, 0xDA] and len(got["KR"]) == 3)
    h = Hand()
    h.out.do("win+r; wait:500; text:https://www.example.com; enter")
    h.run(1.5)
    got = played(h, PROG, tail=900)
    check(f"a shortcut that opens a page: Win+R, a wait, its address, Enter, each once, though nothing here said it "
          f"was done ({typed(got)!r})", typed(got) == "<win+r>https://www.example.com\n")
    h = Hand(HERE.replace(b'"mode":"pc"', b'"mode":"tv"'))
    h.out.press("right", True)
    h.run(0.6)
    h.out.press("right", False)
    h.out.press("l", True)
    h.out.press("l", False)
    h.run(0.4)
    h.out.stick("ly", 127)
    h.run(0.1)
    h.out.stick("ly", 0)
    h.run(0.4)
    got = played(h, PROG)
    check(f"a TV's: the d-pad held right, the arrow key held as long and the pointer nowhere; L tapped, F9 for a "
          f"moment; the stick pushed down, an arrow tapped ({got['KP']}, {got['KR']})",
          got["KP"][:2] == [(1000, 0xD7), (1600, 0xCA)] and got["KR"][:2] == [(1600, 0xD7), (1650, 0xCA)]
          and [k for _, k in got["KP"][2:]] == [0xD9] and not got["MV"] and MAGENTA in lit(got))
    h = Hand()
    h.out.press("a", True)
    h.run(0.3)
    h.out.pause(True)
    h.run(0.5)
    h.out.stop()
    got = played(h, PROG)
    check(f"its menu opened: let go of there; and goodbye: the board free again ({got['MR']})",
          got["MP"] == [(1000, 1)] and got["MR"] == [(1300, 1)] and lit(got)[-3:] == [GREEN, YELLOW, BLUE])

    # -- a network of its own --
    own_ = build("own", own_pass="password2")
    got = board(own_, ["t 400000", HELLO.replace("10.0.0.5", "192.168.4.2"), "t 400100"])
    check(f"no WiFi of yours given, and a password for its own: its own network from the start, blue, and your WiFi "
          f"never asked for ({got['A']})", own_ is not None and got["A"] == [(0, "Pietato Mouse|password2")]
          and got["M"] == [(0, 2)] and not got["W"] and lit(got) == [RED, BLUE]
          and got["L"][1][0] < 10 and got["S"][0][1] == "192.168.4.2")
    both_ = build("both", home="Den", home_pass="password1", own_pass="password2")
    got = board(both_, ["t 19000", "t 21000", "t 330000", "wifi 1", "t 340000", "sta 0", "t 341000"])
    said = [line for _, line in got["#"]]
    check(f"both given, your WiFi not there: looked for alone at first (red, no network of its own); twenty seconds "
          f"on, its own instead, and that kept steady ({got['M'][:2]}, {got['A']})",
          got["M"][:2] == [(0, 1), (got["M"][1][0], 2)] and 20000 < got["M"][1][0] <= 20500
          and [w for _, w in got["A"]] == ["Pietato Mouse|password2"] and 20000 < got["A"][0][0] <= 20500
          and got["D"][0][1] == 1 and "Couldn't join \"Den\" - its own WiFi for now" in said
          and lit(got)[:2] == [RED, BLUE])
    again = [t for t, _ in got["W"]]
    check(f"...nobody on its own for five minutes: your WiFi looked for again, its own still up meanwhile; it's "
          f"there now: on it, and its own turned off ({again}, off at {got['AOFF']})",
          len(again) == 2 and 320000 < again[1] <= 321000 and (again[1], 3) in got["M"]
          and len(got["AOFF"]) == 1 and 330000 <= got["AOFF"][0][0] <= 330500
          and 'On your WiFi "Den" as 10.0.0.77' in said and "Its own WiFi is off" in said)
    lines = ["t 21000", "sta 1", "t 400000", "sta 0"]
    for k in range(1300):                              # (a Pietato has it, through its own network, for 5.4 minutes)
        lines += [f"t {400000 + k * 250}", pkt(hand(k + 1), "192.168.4.2")]
    got2 = board(both_, lines + ["t 726000", "wifi 1", "t 1100000"])
    again = [t for t, _ in got2["W"]]
    check(f"...someone on its own network, or a Pietato controlling it through it: your WiFi isn't looked for (it "
          f"would shake its own), till they've been gone five minutes ({again})",
          len(again) >= 2 and again[1] > 725000 + 299000 and not [t for t in again[1:] if t < 1024000])
    got3 = board(both_, ["t 21000", "t 330000", "wifi 1", "sta 1", "t 340000", "t 400000", "sta 0", "t 401000"])
    check(f"...on your WiFi with someone still on its own: that's left up till they've gone ({got3['AOFF']})",
          len(got3["AOFF"]) == 1 and 400000 <= got3["AOFF"][0][0] <= 400300)
    always = build("always", home="Den", home_pass="password1", own_pass="password2", always="true")
    got = board(always, ["wifi 1", "t 600000"])
    check(f"its own network asked to stay up beside your WiFi: both from the start, and it's never turned off "
          f"({got['M']}, {got['A']})", always is not None and got["M"] == [(0, 3)]
          and got["A"] == [(0, "Pietato Mouse|password2")] and not got["AOFF"] and len(got["W"]) == 1)


# ---- the boards on the network, on this machine: two pretend ones with an older sketch, and the sketch itself --------
class Board(threading.Thread):
    """A pretend board with an older sketch: it answers a hello as that does (unless it's told not to), is a TV's or a
    computer's as the one that has it says, and notes each packet."""

    def __init__(self, addr, port, tv=False):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((addr, port))
        self.sock.settimeout(0.05)
        self.tv, self.log, self.answers, self.hand, self.done = tv, [], True, None, False
        self.start()

    def run(self):
        while not self.done:
            try:
                data, frm = self.sock.recvfrom(4096)
                p = json.loads(data)
                self.log.append(p)
                if p["t"] == "hello" and self.answers:
                    self.sock.sendto(OLD_TV if self.tv else OLD_PC, frm)
                elif p["t"] == "s":
                    self.hand = frm
                elif p["t"] == "mode" and self.hand and frm[0] == self.hand[0]:
                    self.tv = not self.tv
                    self.sock.sendto(OLD_TV if self.tv else OLD_PC, self.hand)
                elif p["t"] == "bye":
                    self.hand = None
            except (socket.timeout, ValueError):
                continue
            except OSError:                            # (closed: the test's over)
                return

    def close(self):
        self.done = True
        self.sock.close()


def free_port(*addrs):
    """A UDP port that's free on each of these addresses of this machine's own."""
    for _ in range(50):
        first = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        first.bind((addrs[0], 0))
        port, rest = first.getsockname()[1], []
        try:
            for a in addrs[1:]:
                rest.append(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
                rest[-1].bind((a, port))
        except OSError:
            continue
        finally:
            for s in [first] + rest:
                s.close()
        return port
    raise RuntimeError("no port free")


PORT = free_port("127.0.0.1", "127.0.0.2", "127.0.0.3")
g.MOUSE_PORT = PORT
check("a test asks nobody on the real network for boards (only the pretend ones it names)", M.MOUSE_ASK == [])
M.MOUSE_ASK = ["127.0.0.1", "127.0.0.2", "127.0.0.3"]
one = Board("127.0.0.1", PORT)
mice = M.Mice('Den "1"')
now = 50.0


def heard(at, cond=lambda: True):
    """The list's changed, and it's as it should be, before long."""
    def look():
        mice.take(at)
        return cond()
    return until(look, 3)


check("nobody's asked till the list is up", mice.sock is None and mice.listed(now) == [] and not mice.take(now))
mice.look(now)
check("a hello to everyone, with this one's name: the board there answers, and it's listed, with what it says of "
      "itself", until(lambda: mice.take(now), 2) and [(b["addr"], b["name"], b["tv"], b["v"]) for b in mice.listed(now)]
      == [("127.0.0.1", "Computer", False, 1)] and mice.listed(now)[0]["acts"] == PC_ACTS
      and [(p["t"], p["name"], p["v"]) for p in one.log] == [("hello", "Den 1", 2)])
check("...nothing new: nothing's changed", not mice.take(now + 1))
two = Board("127.0.0.2", PORT, tv=True)
mice.look(now + 3)
check("another, a TV's: both, by name", heard(now + 3, lambda: [(b["name"], b["tv"]) for b in mice.listed(now + 3)]
                                               == [("Computer", False), ("TV", True)])
      and mice.listed(now + 3)[1]["says"] == TV_SAYS)
mark = len(one.log)
mice.switch("127.0.0.1")
check(f"an older one told to be a TV's: had for a moment with nothing held, told, and let go of; its answer says it "
      f"is now ({[p['t'] for p in one.log[mark:]]})",
      heard(now + 4, lambda: [b["tv"] for b in mice.listed(now + 4)] == [True, True])
      and until(lambda: [p["t"] for p in one.log[mark:] if p["t"] != "hello"] == ["s", "mode", "bye"], 2)
      and [(p["p"], p["b"]) for p in one.log[mark:] if p["t"] == "s"] == [(1, [])])
two.answers = False                                    # (another Pietato has it now: an older one answers nobody else)
mice.look(now + 6)
time.sleep(0.2)
mice.take(now + 6)
check("one that's stopped answering: still listed a few seconds, then not",
      len(mice.listed(now + 3 + M.MOUSE_KEPT - 0.1)) == 2 and mice.take(now + 3 + M.MOUSE_KEPT + 0.1)
      and [b["addr"] for b in mice.listed(now + 11)] == ["127.0.0.1"])
two.sock.sendto(b'{"t":"here","name":"Sneak"', ("127.0.0.1", mice.sock.getsockname()[1]))
two.sock.sendto(b"\xff" * 3000, ("127.0.0.1", mice.sock.getsockname()[1]))
time.sleep(0.1)
check("what isn't an answer: nothing", not mice.take(now + 11) and len(mice.listed(now + 11)) == 1)
if PROG:
    live = B.Live(PROG, "127.0.0.3", PORT, kept=S + "/kept_live")
    until(lambda: any("On your WiFi" in line for _, line in live.did()["#"]), 5)
    mice.look(now + 11)
    check("the sketch itself, running: found, and listed",
          heard(now + 11, lambda: ("127.0.0.3", 2, "esp-123456") in
                [(b["addr"], b["v"], b["id"]) for b in mice.listed(now + 11)]))
    mice.rename("127.0.0.3", 'Attic "PC"')
    check("...given a name from here: it answers with it, and keeps it",
          heard(now + 11, lambda: "Attic PC" in [b["name"] for b in mice.listed(now + 11)])
          and until(lambda: live.did()["K"][-1:] and live.did()["K"][-1][1:] == ("name", "Attic PC"), 2))
    mice.switch("127.0.0.3")
    mice.look(now + 12)
    check("...told to be a TV's: it is, kept, and it's let go of again",
          heard(now + 12, lambda: [b["tv"] for b in mice.listed(now + 12) if b["v"] == 2] == [True])
          and live.did()["K"][-1][1:] == ("mode", "1") and until(lambda: lit(live.did())[-1] == PURPLE, 2)
          and not live.did()["MP"] and not live.did()["KP"])
    hands = M.MouseOut("127.0.0.3", "Attic PC", mice.found["127.0.0.3"], me="Kitchen", style=(False, False))
    until(lambda: hands.status(time.monotonic()) == "on", 3)
    other = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)   # (from another address: another Pietato's)
    other.bind(("127.0.0.9", 0))
    other.settimeout(3)
    other.sendto(M.hello_packet(3, "Den", 1), ("127.0.0.3", PORT))
    busy = M.read_here(other.recv(4096))
    other.close()
    check(f"...one Pietato has it: another that asks is told who ({busy['busy']}), and the one that has it isn't",
          busy["busy"] == "Kitchen" and hands.status(time.monotonic()) == "on")
    hands.set_tv(False)
    mark = live.mark()
    hands.press("a", True, False, False)
    hands.stick("lx", 127)
    time.sleep(0.5)
    hands.stick("lx", 0)
    hands.press("a", False, False, False)
    text = "The quick brown fox jumps over the lazy dog. 0123456789 " * 8
    hands.once("x", text)
    hands.do("ctrl+shift+t")
    done = until(lambda: "<ctrl+shift+t>" in live.typed(mark), 30)
    got = live.did(mark)
    check(f"...and works it over the network: a click held half a second, the pointer {moved(got)[0]} pixels, "
          f"{len(text)} letters typed, each once and in turn, then keys together",
          [b for _, b in got["MP"]] == [1] and 420 <= got["MR"][0][0] - got["MP"][0][0] <= 900
          and 450 <= moved(got)[0] <= 1000 and done and live.typed(mark) == text + "<ctrl+shift+t>"
          and not hands.missed and hands.bars(time.monotonic()) == 4)
    hands.press("b", True, False, False)
    until(lambda: live.held()[0] == {2}, 2)
    hands.stop()
    check("...let go of: everything there is, at once", until(lambda: live.held() == (set(), set()), 0.8)
          and until(lambda: lit(live.did())[-1] == BLUE, 2))
    check("...the thread that sent it all has ended", until(lambda: not [t for t in threading.enumerate()
                                                                        if t.name == "mouse"], 2))
    check(f"every run of the sketch ended well ({len(B.RUNS) + 1} of them)", live.stop() == 0
          and all(code == 0 for code, _ in B.RUNS))
mice.close()
one.close()
two.close()

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
sys.exit(0 if all(ok_all) else 1)
