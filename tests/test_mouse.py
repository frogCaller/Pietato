"""A computer or a TV worked from a Pietato, through an ESP32 board plugged into it (esp32/pietato_mouse: the board is
a USB mouse and keyboard to what it's plugged into; pitato/mouse.py; Home > Control another Pietato lists it).

First what goes between them: a packet, letter for letter as the sketch reads it; a board's answer to a hello, read
(a computer's, a TV's with what its keys are for, an older sketch's, and what isn't one).

Then this one's sender, on a clock of the test's own (what it sends, and when): a packet at once and a beat four
times a second; a button as it changes, and again a moment later; a controller with no stick, its d-pad as the left
stick (a tap a little way for a moment, held further and further, two ways at once no further than one) and its L
and R as the right one (all the way for a moment, at rest, then on and on); one with sticks, its d-pad and its L and
R as themselves, its sticks as they're pushed (not at rest, and no oftener than fifty times a second); HOME never
sent (tapped: paused, and carried on; held: how long); a TV's, every button as itself; a quick tap held a moment;
in touch, not answering, never answered.

Then the sketch itself, built here with stand-ins for the board (its WiFi, its clock, its USB: what the computer's
told is noted) and run by its own loop. As it comes it doesn't build: it says what to fill in. On your WiFi: asked
for till it's there, red meanwhile, and no network of its own. A hello answered, in words this one reads. This one's
own packets, from the sender above: a tap of the d-pad a few pixels and a held one across the screen, a tap of L one
notch of the wheel, A a click, a stick's push the pointer's speed. Paused, quiet for a second, or told goodbye:
everything let go of. One Pietato at a time. A TV's (its BOOT button, kept through a power cut; or told by the one
that has it): the keys a TV's remote has, a stick a key again and again, and what each is for said with its answer.
A network of its own only with a password of yours, and only while it isn't on your WiFi. What isn't a packet:
nothing, and nothing written past where it should be.

Then media mode: Home > Control another Pietato lists the boards on the network after your Pietatos, with sharing
off too; X makes a computer's a TV's; A, and this one's buttons and sticks are its (the pretend board's packets,
played to the sketch: a click, the pointer moved, the wheel turned), the screen saying what each does; the web
page's remote and a tap on its copy of the screen work it too; HOME tapped pauses, HOME held lets go (the board
told), the web page's Home too; one that never answers, said. And a d-pad held as it begins isn't left held in the
menus here. Let go of, the list's back as it was at once, never empty, the one picked still picked.

And the pointer's speed, which the web page's slider sets: a whole number of percent in a packet, for a board that
says it takes one (the sender: at once, and in every packet after; an older sketch's board: none); the sketch goes
that share of its own speed, between a tenth and four times, its wheel as ever; the slider's request kept, and the
board in hand told; and the page itself in a browser: the slider under its remote while a computer's in hand
(dragged, by the keyboard, moved somewhere else, refused), none for a TV, and what to do about an older sketch."""
import asyncio, json, logging, os, shutil, socket, subprocess, sys, threading, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.mouse as M
from evdev import ecodes as e, AbsInfo

S = SP + "/t_mouse"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S + "/board")
RUN = subprocess.run                   # (the real one: media mode's own is a pretend one, further down)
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


PC_ACTS = {"a": "left_click", "b": "right_click", "x": "middle_click", "y": "enter", "up": "up", "down": "down",
           "left": "left", "right": "right", "l": "alt+left", "r": "alt+right", "l2": "slow", "r2": "fast",
           "select": "esc", "start": "win"}
TV_ACTS = {"a": "enter", "b": "esc", "x": "win", "y": "playpause", "up": "up", "down": "down", "left": "left",
           "right": "right", "l": "f9", "r": "f10", "l2": "f11", "r2": "f12", "select": "f6", "start": "f5"}
TV_SAYS = {"a": "Select", "b": "Back", "x": "Settings", "y": "Play or pause", "l": "Volume down", "r": "Volume up",
           "l2": "Channel down", "r2": "Channel up", "select": "Source", "start": "Home", "ls": "Move", "rs": "Volume"}
# what the sketch answers a hello with, as it comes: a computer's, and a TV's (the sketch built here is held to them)
HERE_PC = (b'{"t":"here","name":"Computer","mode":"pc","speed":1,"map":{"A":"left_click","B":"right_click",'
           b'"X":"middle_click","Y":"enter","UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","L1":"alt+left",'
           b'"R1":"alt+right","L2":"slow","R2":"fast","SELECT":"esc","START":"win"}}')
HERE_TV = (b'{"t":"here","name":"TV","mode":"tv","speed":1,"map":{"A":"enter","B":"esc","X":"win","Y":"playpause",'
           b'"UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","L1":"f9","R1":"f10","L2":"f11","R2":"f12",'
           b'"SELECT":"f6","START":"f5","L3":"f8","R3":"f7"},"says":{"A":"Select","B":"Back","X":"Settings",'
           b'"Y":"Play or pause","L1":"Volume down","R1":"Volume up","L2":"Channel down","R2":"Channel up",'
           b'"SELECT":"Source","START":"Home","L3":"Mute","R3":"Channel list","LS":"Move","RS":"Volume"}}')
# ...and an older sketch's, which says neither which it is nor what its keys are for, and takes no pointer speed
HERE_OLD = (b'{"t":"here","name":"ESP32 mouse","map":{"A":"left_click","B":"right_click","X":"middle_click",'
            b'"Y":"enter","UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","L1":"alt+left","R1":"alt+right",'
            b'"L2":"slow","R2":"fast","SELECT":"esc","START":"win"}}')

# ---- a packet, and a board's answer ----------------------------------------------------------------------------------
check("a packet, letter for letter as the sketch reads it (its own example, with all four of the sticks' ways)",
      M.mouse_packet(12, 5, {"a", "l2"}, (0.5, 0, 0, 0))
      == b'{"t":"s","sid":12,"seq":5,"b":["A","L2"],"ax":{"LX":0.5,"LY":0,"RX":0,"RY":0},"p":0}')
full = M.mouse_packet(2147483647, 4000000000, set(M.MOUSE_NAMES), (1, -1, 0.33, -0.25))
check(f"...every button by the sketch's name for it, L and R as L1 and R1; the sticks to two decimals ({full[40:]})",
      b'"b":["A","B","X","Y","UP","DOWN","LEFT","RIGHT","L1","R1","L2","R2","SELECT","START"]' in full
      and b'"ax":{"LX":1,"LY":-1,"RX":0.33,"RY":-0.25}' in full and len(full) < 599)
check("...a stick never further than all the way, a nothing's 0, and no letters in a number",
      b'"ax":{"LX":1,"LY":-1,"RX":0,"RY":0.1}' in M.mouse_packet(1, 1, (), (2.5, -7, 1e-9, 0.1)))
check("...paused: nothing held, the sticks at rest, and p 1",
      M.mouse_packet(3, 9, (), (0, 0, 0, 0), True)
      == b'{"t":"s","sid":3,"seq":9,"b":[],"ax":{"LX":0,"LY":0,"RX":0,"RY":0},"p":1}')
fast = M.mouse_packet(2147483647, 4000000000, set(M.MOUSE_NAMES), (-0.33, -0.25, -0.33, -0.25), speed=300)
check(f"...with the pointer's speed, for a board that takes one: last in it, a whole number; the longest there can be "
      f"still fits the board's 600 ({len(fast)})",
      M.mouse_packet(12, 5, {"a"}, (0.5, 0, 0, 0), speed=150)
      == b'{"t":"s","sid":12,"seq":5,"b":["A"],"ax":{"LX":0.5,"LY":0,"RX":0,"RY":0},"p":0,"speed":150}'
      and fast.endswith(b',"p":0,"speed":300}') and len(fast) < 599)
check("a pointer speed, as the web page sends it or as it's kept: a whole number of percent, from 20 to 300",
      [M.mouse_speed(v) for v in (20, 300, 100, 150.0, "150", " 80 ")] == [20, 300, 100, 150, 150, 80]
      and all(M.mouse_speed(v) is None for v in (19, 301, 0, -100, 99.5, "fast", "", "1e2", "\u00b2\u00b2", None, True,
                                                 [100], {"a": 1}, 10 ** 400, "9" * 400, float("nan"), float("inf")))
      and M.MOUSE_SPEED == 100 and M.mouse_speed(M.MOUSE_SPEED) == 100)
check("a hello's answer read: a computer's, its name and the key each of this one's buttons is there",
      M.read_here(HERE_PC) == {"name": "Computer", "tv": False, "both": True, "acts": PC_ACTS, "says": {},
                               "speeds": True})
check("...a TV's: its keys, and what each is for (a stick too); a stick's click, which this one hasn't, left out",
      M.read_here(HERE_TV) == {"name": "TV", "tv": True, "both": True, "acts": TV_ACTS, "says": TV_SAYS,
                               "speeds": True})
check("...an older sketch's: a computer's and only that, with no word of what its keys are for, nor of a speed",
      M.read_here(HERE_OLD) == {"name": "ESP32 mouse", "tv": False, "both": False, "acts": PC_ACTS, "says": {},
                                "speeds": False})
check("...it takes a pointer speed only where it says so, with a 1",
      [M.read_here(b'{"t":"here","speed":%s}' % v)["speeds"] for v in (b"1", b"0", b"2", b'"1"', b"[1]", b"1.5",
                                                                    b"null", b"-1")]
      == [True, False, False, False, False, False, False, False])
bad = [b"", b"x" * 3000, b"[1]", b"\xff\xfe", b'{"t":"hello"}', b'{"t":"s","sid":1}', b'"here"', b'{"t":["here"]}']
check("...not one: nothing", all(M.read_here(b) is None for b in bad))
odd = M.read_here(json.dumps({"t": "here", "name": "A\n\x07B" + "c" * 90, "mode": 7, "map": {"A": 5, "B": " ESC ",
                                                                                         "JUMP": "x", "UP": ""},
                              "says": {"B": "Go\tback" + "k" * 60, "A": "", "LS": 4, "RS": "Loud"}}).encode())
check(f"...an odd one: its name fit to show and no longer than 32, keys that aren't keys left out ({odd})",
      odd is not None and odd["name"] == "AB" + "c" * 30 and odd["tv"] is False and odd["both"] is False
      and odd["speeds"] is False and odd["acts"] == {"b": "esc"}
      and odd["says"] == {"b": ("Goback" + "k" * 60)[:24], "rs": "Loud"})
check("...no name: Computer, or TV for a TV's", M.read_here(b'{"t":"here"}')["name"] == "Computer"
      and M.read_here(b'{"t":"here","mode":"tv"}')["name"] == "TV")
check("what a key's called on the screen",
      [M.mouse_said(a) for a in ("left_click", "enter", "alt+left", "ctrl+c", "f5", "win", "esc", "slow", "playpause",
                                 "printscreen", "volumeup")]
      == ["Left click", "Enter", "Alt+Left", "Ctrl+C", "F5", "Win", "Esc", "Slow pointer", "Play or pause",
          "Print Screen", "Volume up"])


# ---- this one's sender, on a clock of the test's own ----------------------------------------------------------------
class Hand:
    """The sender, stepped by the test: what it sent, and when (seconds from when it began)."""

    def __init__(self, acts=PC_ACTS, name="Computer", **k):
        self.now, self.sent, self.told = 100.0, [], 0
        self.out = M.MouseOut("10.0.0.77", name, acts, clock=lambda: self.now, changed=self.tell,
                              send=lambda data: self.sent.append((round(self.now - 100.0, 4), data)), **k)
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

    def states(self, since=0.0):
        """[(when, what's held, where the sticks are (lx, ly, rx, ry), paused)] of what it sent from then on."""
        out = []
        for at, data in self.sent:
            p = json.loads(data)
            if p["t"] == "s" and at >= since - 1e-6:
                out.append((at, p["b"], tuple(p["ax"][k] for k in ("LX", "LY", "RX", "RY")), p["p"]))
        return out

    def kinds(self, kind):
        return [at for at, data in self.sent if json.loads(data)["t"] == kind]

    def speeds(self, since=0.0):
        """[(when, the pointer speed it said, or None)] of the packets of what's held, from then on."""
        return [(round(at, 2), json.loads(data).get("speed")) for at, data in self.sent
                if json.loads(data)["t"] == "s" and at >= since - 1e-6]

    def last(self):
        return self.states()[-1][1:]


def near(a, b, by=1e-6):
    return abs(a - b) <= by


REST = (0, 0, 0, 0)
h = Hand()
check(f"it begins: a packet at once (nothing held, the sticks at rest) and a hello ({h.sent})",
      h.states() == [(0.0, [], REST, 0)] and h.kinds("hello") == [0.0])
h.run(1.0)
seqs = [json.loads(d)["seq"] for _, d in h.sent if b'"t":"s"' in d]
sids = {json.loads(d)["sid"] for _, d in h.sent if b'"t":"s"' in d}
check(f"nothing changing: the first packet again a moment later, twice; then a beat four times a second (the board "
      f"lets go after a second of none), and a hello each second ({[s[0] for s in h.states()]}, hellos "
      f"{h.kinds('hello')})",
      [s[0] for s in h.states()] == [0.0, 0.03, 0.1, 0.35, 0.6, 0.85] and h.kinds("hello") == [0.0, 1.0])
check(f"...each packet numbered one on from the last, all of one go ({seqs}, {sids})",
      seqs == [1, 2, 3, 4, 5, 6] and len(sids) == 1 and 0 < min(sids) < 1 << 31
      and Hand().out.sid != Hand().out.sid)
check("getting in touch, till it answers", h.out.status(h.now) == "asking" and h.told == 0)
h.out.answer(HERE_PC, h.now)
check("...answered: in touch, and the screen's told", h.out.status(h.now) == "on" and h.told == 1 and h.out.was_on)
h.run(2.9)
check("...still, a little under three seconds on", h.out.status(h.now) == "on")
h.run(0.2)
check("...nothing for three seconds: not responding (it's still sent to)",
      h.out.status(h.now) == "quiet" and h.states()[-1][0] >= 4.0)
h.out.answer(HERE_PC, h.now)
check("...answered again: in touch", h.out.status(h.now) == "on" and h.told == 2)
h2 = Hand()
h2.run(2.9)
still = h2.out.status(h2.now)
h2.run(0.2)
n = len(h2.sent)
h2.out.press("a", True)
h2.run(1.0)
check(f"one that never answers: said after three seconds, and nothing more sent ({h2.out.why!r})",
      still == "asking" and h2.out.status(h2.now) == "failed" and h2.out.why == "Computer not responding"
      and h2.told == 1 and len(h2.sent) == n and h2.out.step(h2.now) is None)

# a button
h = Hand()
h.run(0.5)
h.out.press("a", True)
h.run(0.2)
h.out.press("a", False)
h.run(0.2)
st = h.states(0.5)
check(f"A: sent as it goes down, again a moment later twice (WiFi can lose one), and as it's let go of ({st})",
      [(round(t, 2), b) for t, b, _, _ in st] == [(0.5, ["A"]), (0.53, ["A"]), (0.6, ["A"]), (0.7, []), (0.73, []),
                                                  (0.8, [])] and all(s[2] == REST for s in st))
h = Hand()
h.out.press("b", True)
h.out.press("b", False)
h.run(0.3)
st = [(round(t, 2), b) for t, b, _, _ in h.states() if t > 0 or b]
check(f"a press let go of in no time (a tap on the web page's copy of the screen): held there a moment ({st})",
      [b for _, b in st[:2]] == [["B"], ["B"]] and next(t for t, b in st if not b) == 0.05)

# the pointer's speed (the web page's slider)
h = Hand()
h.out.answer(HERE_OLD, h.now)
h.run(1.0)
h.out.set_speed(200)
h.run(1.0)
check(f"a board that doesn't say it takes a pointer speed (an older sketch's): none in any packet, and no packet "
      f"for the slider; the speed's kept for when it does ({h.speeds(1.0)})",
      h.speeds() == [(t, None) for t in (0.0, 0.03, 0.1, 0.35, 0.6, 0.85, 1.1, 1.35, 1.6, 1.85)]
      and not h.out.speeds and h.out.speed == 200 and h.told == 1)
h.out.answer(HERE_PC, h.now)
h.run(0.5)
check(f"...the newer sketch put on it meanwhile (its answer says it takes one): the screen's told, and every packet "
      f"says the speed from then on ({h.speeds(2.0)})",
      h.out.speeds and h.told == 2 and h.speeds(2.0) == [(2.1, 200), (2.35, 200)])
h.out.answer(HERE_OLD, h.now)
h.run(0.5)
check("...and the older one again: none said", h.speeds(2.5) == [(2.6, None), (2.85, None)] and h.told == 3)
h = Hand(speeds=True, speed=150)
h.out.answer(HERE_PC, h.now)
h.run(1.0)
check(f"a board that takes one: every packet says the speed, from the first ({h.speeds()})",
      h.speeds() == [(t, 150) for t in (0.0, 0.03, 0.1, 0.35, 0.6, 0.85)] and h.told == 1)
h.out.set_speed(60)
h.run(0.5)
check(f"the slider moved: a packet with the new speed at once, again a moment later twice, and in every one after "
      f"({h.speeds(1.0)})", h.speeds(1.0) == [(1.0, 60), (1.03, 60), (1.1, 60), (1.35, 60)]
      and h.states(1.0)[0][1:] == ([], REST, 0))
n = len(h.sent)
h.out.set_speed(60)
check("...to where it is already: nothing sent for it", len(h.sent) == n)
h.out.press("a", True)
h.out.stick("lx", 127)
h.run(0.2)
h.out.press("home", True)
h.out.press("home", False)
h.run(0.2)
check(f"...what's held and where the sticks are as ever, each packet with the speed; paused too ({h.last()})",
      (1.5, ["A"], REST, 0) in h.states(1.5) and (["A"], (1, 0, 0, 0), 0) in [x[1:] for x in h.states(1.5)]
      and h.last() == ([], REST, 1) and {v for _, v in h.speeds(1.5)} == {60})
h.out.stop()
n = len(h.sent)
h.out.set_speed(250)
check("...let go of: the slider's kept, and nothing's sent", len(h.sent) == n and h.out.speed == 250)

# a controller with no stick: its d-pad's the left stick
h = Hand()
h.out.press("right", True)
h.run(0.05)
h.out.press("right", False)
h.run(0.5)
st = h.states()
went = [s for s in st if s[2][0]]
check(f"d-pad right tapped, no stick on its controller: the left stick a little way, for a moment ({went[0]} to "
      f"{went[-1][0]})", went[0][0] == 0.0 and all(s[2] == (0.3, 0, 0, 0) and s[1] == [] for s in went)
      and near(next(s[0] for s in st if s[0] > 0 and not s[2][0]), 0.08))
h = Hand()
h.out.press("down", True)
h.run(2.0)
st = h.states()
first = [s for s in st if s[0] < 0.25 - 1e-6 and s[0] > 0 or s[2][1]][:1]
grow = [s for s in st if 0.25 <= s[0] <= 1.26]
gaps = [round(b[0] - a[0], 3) for a, b in zip(grow, grow[1:])]
check(f"...held: that far for a quarter of a second, then further and further, all the way a second on "
      f"({len(grow)} packets as it grows, {min(gaps)} to {max(gaps)}s apart)",
      all(s[2] == (0, 0.3, 0, 0) for s in st if 0 < s[0] < 0.25)
      and [s[2][1] for s in grow] == sorted(s[2][1] for s in grow)
      and near(grow[len(grow) // 2][2][1], 0.3 + 0.7 * (grow[len(grow) // 2][0] - 0.25), 0.011)
      and st[-1][2] == (0, 1, 0, 0) and 0.03 <= min(gaps) and max(gaps) <= 0.05
      and all(s[1] == [] for s in st))
check(f"...and once it's all the way, only the beat ({[round(s[0], 2) for s in st if s[0] > 1.3]})",
      [round(b[0] - a[0], 2) for a, b in zip(st, st[1:]) if a[0] > 1.34] == [0.25, 0.25])
h.out.press("down", False)
check("...let go of: at rest at once", h.last() == ([], REST, 0))
h = Hand()
h.out.press("right", True)
h.out.press("up", True)
both = h.last()
h.run(2.0)
far = h.last()
h.out.press("left", True)
three = h.last()
check(f"two ways at once: between them, and no further than one ({both[1]}, held long {far[1]}); the opposite way "
      f"too: just up ({three[1]})", both[1] == (0.21, -0.21, 0, 0) and far[1] == (0.71, -0.71, 0, 0)
      and three[1] == (0, -1, 0, 0))

# ...and its L and R the right one
h = Hand()
h.out.press("l", True)
h.run(0.04)
h.out.press("l", False)
h.run(0.6)
st = [(round(t, 2), ax[3]) for t, b, ax, _ in h.states() if t > 0 or ax[3]]
check(f"L tapped, no stick on the right: the right stick all the way up for a moment, however quick ({st[:4]})",
      st[0] == (0.0, -1) and all(v == -1 for t, v in st if t < 0.15) and next(t for t, v in st if not v) == 0.15
      and all(b == [] for _, b, _, _ in h.states()))
h = Hand()
h.out.press("r", True)
h.run(3.0)
st = h.states()
at = {round(t, 2): ax[3] for t, b, ax, _ in st}
check(f"R held: all the way down for a moment, at rest, then on from 0.4s and all the way by 1.9s "
      f"({at.get(0.1)}, {at.get(0.25)}, {at.get(0.4)}, {st[-1][2][3]})",
      at[0.0] == 1 and at[0.15] == 0 and at[0.4] == 0.7 and st[-1][2] == (0, 0, 0, 1)
      and all(v == 0 for t, v in at.items() if 0.15 <= t < 0.4) and all(s[1] == [] for s in st))

# a controller with sticks: its d-pad and its L and R as themselves
h = Hand(style=(False, False))
h.out.press("right", True, False, False)
h.out.press("l", True, False, False)
check(f"a controller with sticks: its d-pad and its L as themselves ({h.last()})",
      h.last() == (["RIGHT", "L1"], REST, 0))
h.out.press("right", False, False, False)
h.out.press("l", False, False, False)
h.run(0.2)
h.out.stick("lx", 64)
h.out.stick("ry", -127)
h.run(0.02)
check(f"...a stick pushed: where it is ({h.last()})", h.last() == ([], (0.5, 0, 0, -1), 0))
n = len(h.states())
h.out.stick("lx", 9)
h.out.stick("ry", -5)
h.run(0.02)
check(f"...nearer the middle than a stick rests: at rest ({h.last()})", h.last() == ([], REST, 0))
n, t0 = len(h.states()), h.now
for k in range(100):                                   # (a stick moving for a tenth of a second: 100 places)
    h.out.stick("lx", 20 + k)
    h.run(0.001)
h.run(0.03)
moved = h.states()[n:]
check(f"...moving: sent no oftener than fifty times a second, and where it ends up ({len(moved)} packets for 100 "
      f"places)", 4 <= len(moved) <= 8 and moved[-1][2] == (round(119 / 127, 2), 0, 0, 0))
h.out.let_go()
check("its controller unplugged: everything let go of", h.last() == ([], REST, 0) and h.out.held_now() == set())

# HOME
h = Hand()
h.out.answer(HERE_PC, h.now)
h.out.press("a", True)
h.run(0.2)
n = len(h.sent)
h.out.press("home", True)
h.run(1.0)
check(f"HOME down: never sent; how long it's been held is known ({h.out.home_held(h.now):.1f}s)",
      near(h.out.home_held(h.now), 1.0) and all(s[1:] == (["A"], REST, 0) for s in h.states(0.21))
      and h.out.held_now() == {"a", "home"})
h.out.press("home", False)
told = h.told
check(f"...let go of: paused, everything let go of there (A's still held here) ({h.last()})",
      h.last() == ([], REST, 1) and h.out.status(h.now) == "paused" and h.out.home_held(h.now) == 0)
h.out.press("right", True)
h.run(0.5)
check("...nothing's sent on while it's paused, but the beat", all(s[1:] == ([], REST, 1) for s in h.states(1.21)))
h.out.press("right", False)
h.out.press("home", True)
h.out.press("home", False)
check(f"...HOME again: carries on, with what's held here ({h.last()})",
      h.last() == (["A"], REST, 0) and h.out.status(h.now) == "on" and h.told > told)
h.out.press("home", True)
h.run(2.1)
check("HOME held two seconds: that's how long (the screen lets go of the board then)", h.out.home_held(h.now) >= 2.0)
n = len(h.sent)
h.out.stop()
h.out.press("b", True)
h.run(1.0)
check(f"let go of: the board's told so, twice, and nothing after ({h.sent[n:]})",
      [d for _, d in h.sent[n:]] == [b'{"t":"bye"}'] * 2 and h.out.step(h.now) is None)

# which controller's in hand, for the screen; and a TV's
h = Hand()
told = h.told
h.out.press("a", True, False, False)
check("a button from another kind of controller: the screen's told (what it says each does changes)",
      h.told == told + 1 and h.out.style == (False, False))
h.out.press("a", False, False, False)
h.out.stick("rx", 50)
h.out.press("up", True, True, True)
check(f"what's held, for the screen ({sorted(h.out.held_now())})", h.out.held_now() == {"up", "rs"})
h = Hand(TV_ACTS, tv=True, says=TV_SAYS)
h.out.press("right", True)
h.out.press("l", True)
check(f"a TV's: every button as itself, the d-pad and L too ({h.last()})", h.last() == (["RIGHT", "L1"], REST, 0))
h.out.stick("ly", -127)
h.run(0.03)
check("...and a stick as it's pushed (the board makes a key of it)", h.last() == (["RIGHT", "L1"], (0, -1, 0, 0), 0))
h = Hand()
h.out.answer(HERE_PC, h.now)
h.out.press("right", True)
told = h.told
h.out.answer(HERE_TV, h.now)
h.run(0.03)
check(f"its BOOT button pressed while it's had (a computer's is a TV's now): the screen's told, and what was held "
      f"as a stick is let go of ({h.last()}); it calls itself TV now, and so does the screen",
      h.out.tv and h.out.acts == TV_ACTS and h.out.says == TV_SAYS and h.told == told + 1 and h.last() == ([], REST, 0)
      and h.out.name == "TV")
h = Hand(name="Computer (.77)")
h.out.answer(HERE_PC, h.now)
h.out.answer(HERE_PC, h.now + 1)
check("...one told apart from another by the end of its address keeps that, while it gives the same name",
      h.out.name == "Computer (.77)")

# ---- the sketch, built for a stand-in board --------------------------------------------------------------------------
SKETCH = ROOT + "/esp32/pietato_mouse/pietato_mouse.ino"
# the board, as far as the sketch uses it: its clock (which goes on only as the sketch waits), its WiFi (what's asked
# of it noted; on your WiFi once it's asked for, with that there to join), its UDP (packets in from a list, packets
# out noted), what it keeps, its BOOT button, its LED, and its USB (each thing the computer's told, noted)
BOARD = {"Arduino.h": r'''
#pragma once
#include <cctype>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
#include <vector>
extern uint32_t NOW_MS;
extern bool HOME_THERE;             // your WiFi's there to join
extern int STATIONS;                // how many are on the board's own network
extern bool BOOT_DOWN;              // its BOOT button's held down
inline uint32_t millis() { return NOW_MS; }
inline void delay(int ms) { NOW_MS += ms; }
template <typename T> T constrain(T v, T lo, T hi) { return v < lo ? lo : (v > hi ? hi : v); }
#define INPUT_PULLUP 5
#define LOW 0
#define HIGH 1
inline void pinMode(int pin, int how) { printf("PIN %d %d\n", pin, how); }
inline int digitalRead(int pin) { return BOOT_DOWN ? LOW : HIGH; }
// the board's software's version, as its own esp_arduino_version.h says it
#define ESP_ARDUINO_VERSION_MAJOR CORE_MAJOR
#define ESP_ARDUINO_VERSION_MINOR CORE_MINOR
#define ESP_ARDUINO_VERSION_PATCH CORE_PATCH
#define ESP_ARDUINO_VERSION_VAL(major, minor, patch) ((major << 16) | (minor << 8) | (patch))
#define ESP_ARDUINO_VERSION \
  ESP_ARDUINO_VERSION_VAL(ESP_ARDUINO_VERSION_MAJOR, ESP_ARDUINO_VERSION_MINOR, ESP_ARDUINO_VERSION_PATCH)
#define ARDUINO_USB_CDC_ON_BOOT 1
inline void led(int pin, int r, int g, int b) { printf("L %u %d %d %d %d\n", NOW_MS, pin, r, g, b); }
#if ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 5)   // (from 3.0.5 on: its LED lit by this name, the old one
inline void rgbLedWrite(uint8_t pin, uint8_t r, uint8_t g, uint8_t b) { led(pin, r, g, b); }
[[deprecated("Use rgbLedWrite() instead.")]]                  //  still there, but not to be used)
inline void neopixelWrite(uint8_t pin, uint8_t r, uint8_t g, uint8_t b) { printf("OLD\n"); }
#else                                                         // (before: by this one alone)
inline void neopixelWrite(uint8_t pin, uint8_t r, uint8_t g, uint8_t b) { led(pin, r, g, b); }
#endif
struct SerialClass {                // (the Serial Monitor: each line it's sent noted)
  void begin(unsigned long speed) { ::printf("SB %lu\n", speed); }
  void setTxTimeoutMs(uint32_t ms) { ::printf("ST %u\n", ms); }
  void println(const char *s) { ::printf("# %u %s\n", NOW_MS, s); }
  void printf(const char *f, ...) __attribute__((format(printf, 2, 3))) {
    char line[400];
    va_list a; va_start(a, f); vsnprintf(line, sizeof line, f, a); va_end(a);
    size_t n = strlen(line);
    if (n && line[n - 1] == '\n') line[n - 1] = 0;
    ::printf("# %u %s\n", NOW_MS, line);
  }
};
extern SerialClass Serial;
''', "WiFi.h": r'''
#pragma once
#include "Arduino.h"
struct IPAddress {
  uint8_t b[4];
  IPAddress() : b{0, 0, 0, 0} {}
  IPAddress(uint8_t a, uint8_t c, uint8_t d, uint8_t e) : b{a, c, d, e} {}
  uint8_t operator[](int i) const { return b[i]; }
  bool operator==(const IPAddress &o) const { return !memcmp(b, o.b, 4); }
  bool operator!=(const IPAddress &o) const { return memcmp(b, o.b, 4) != 0; }
  std::string toString() const { char s[20]; snprintf(s, sizeof s, "%d.%d.%d.%d", b[0], b[1], b[2], b[3]); return s; }
};
enum { WIFI_OFF = 0, WIFI_STA = 1, WIFI_AP = 2, WIFI_AP_STA = 3 };
enum { WL_CONNECTED = 3, WL_DISCONNECTED = 6 };
struct WiFiClass {
  int now_mode = WIFI_OFF;
  bool asked = false;
  void mode(int m) { now_mode = m; if (!(m & WIFI_STA)) asked = false; printf("M %u %d\n", NOW_MS, m); }
  bool softAP(const char *name, const char *pass) {
    now_mode |= WIFI_AP;
    printf("A %u %s|%s\n", NOW_MS, name, pass);
    return true;
  }
  bool softAPdisconnect(bool off) { if (off) now_mode &= ~WIFI_AP; printf("AOFF %u %d\n", NOW_MS, off); return true; }
  int softAPgetStationNum() { return STATIONS; }
  void begin(const char *name, const char *pass) {
    now_mode |= WIFI_STA; asked = true;
    printf("W %u %s|%s\n", NOW_MS, name, pass);
  }
  bool disconnect(bool off = false) {
    asked = false;
    if (off) now_mode &= ~WIFI_STA;
    printf("D %u %d\n", NOW_MS, off);
    return true;
  }
  void setSleep(bool on) { printf("SLEEP %u %d\n", NOW_MS, on); }
  int status() { return HOME_THERE && asked && (now_mode & WIFI_STA) ? WL_CONNECTED : WL_DISCONNECTED; }
  IPAddress softAPIP() { return IPAddress(192, 168, 4, 1); }
  IPAddress localIP() { return IPAddress(10, 0, 0, 77); }
};
extern WiFiClass WiFi;
''', "WiFiUdp.h": r'''
#pragma once
#include "WiFi.h"
struct Packet { IPAddress from; uint16_t port; std::vector<uint8_t> data; };
extern std::deque<Packet> INBOX;
struct WiFiUDP {
  Packet cur; IPAddress to; uint16_t port = 0; std::vector<uint8_t> out; int begun = 0;
  int begin(uint16_t p) { begun = p; printf("B %u %d\n", NOW_MS, p); return 1; }
  int parsePacket() {
    if (!begun || INBOX.empty()) return 0;
    cur = INBOX.front(); INBOX.pop_front();
    return (int)cur.data.size();
  }
  int read(uint8_t *buf, size_t n) {
    size_t k = cur.data.size() < n ? cur.data.size() : n;
    memcpy(buf, cur.data.data(), k);
    return (int)k;
  }
  IPAddress remoteIP() { return cur.from; }
  uint16_t remotePort() { return cur.port; }
  int beginPacket(IPAddress ip, uint16_t p) { to = ip; port = p; out.clear(); return 1; }
  size_t write(const uint8_t *buf, size_t n) { out.insert(out.end(), buf, buf + n); return n; }
  int endPacket() {
    printf("S %u %s %d ", NOW_MS, to.toString().c_str(), port);
    for (uint8_t c : out) printf("%02x", c);
    printf("\n");
    return 1;
  }
};
''', "Preferences.h": r'''
#pragma once
#include "Arduino.h"
struct Preferences {                // (what it keeps through a power cut: a file here, KEPT says which)
  bool begin(const char *name, bool readOnly = false) { printf("PB %s %d\n", name, readOnly); return true; }
  static std::string file(const char *key) {
    const char *path = getenv("KEPT");
    return path ? std::string(path) + "." + key : "";
  }
  uint8_t getUChar(const char *key, uint8_t fallback = 0) {
    const std::string path = file(key);
    FILE *f = path.empty() ? nullptr : fopen(path.c_str(), "r");
    if (!f) return fallback;
    unsigned v = fallback;
    if (fscanf(f, "%u", &v) != 1) v = fallback;
    fclose(f);
    return (uint8_t)v;
  }
  size_t putUChar(const char *key, uint8_t v) {
    printf("K %u %s %u\n", NOW_MS, key, (unsigned)v);
    const std::string path = file(key);
    FILE *f = path.empty() ? nullptr : fopen(path.c_str(), "w");
    if (f) { fprintf(f, "%u", (unsigned)v); fclose(f); }
    return 1;
  }
};
''', "USB.h": r'''
#pragma once
#include "Arduino.h"
struct USBClass {
  bool productName(const char *name) { printf("USBNAME %s\n", name); return true; }
  bool begin() { printf("USB %u\n", NOW_MS); return true; }
};
extern USBClass USB;
''', "USBHIDMouse.h": r'''
#pragma once
#include "Arduino.h"
#define MOUSE_LEFT 0x01
#define MOUSE_RIGHT 0x02
#define MOUSE_MIDDLE 0x04
struct USBHIDMouse {
  void begin() { printf("MB\n"); }
  void move(int8_t x, int8_t y, int8_t wheel = 0, int8_t pan = 0) {
    printf("MV %u %d %d %d %d\n", NOW_MS, x, y, wheel, pan);
  }
  void press(uint8_t b = MOUSE_LEFT) { printf("MP %u %d\n", NOW_MS, b); }
  void release(uint8_t b = MOUSE_LEFT) { printf("MR %u %d\n", NOW_MS, b); }
};
''', "USBHIDKeyboard.h": r'''
#pragma once
#include "Arduino.h"
#define KEY_LEFT_CTRL 0x80
#define KEY_LEFT_SHIFT 0x81
#define KEY_LEFT_ALT 0x82
#define KEY_LEFT_GUI 0x83
#define KEY_UP_ARROW 0xDA
#define KEY_DOWN_ARROW 0xD9
#define KEY_LEFT_ARROW 0xD8
#define KEY_RIGHT_ARROW 0xD7
#define KEY_BACKSPACE 0xB2
#define KEY_TAB 0xB3
#define KEY_RETURN 0xB0
#define KEY_ESC 0xB1
#define KEY_INSERT 0xD1
#define KEY_DELETE 0xD4
#define KEY_PAGE_UP 0xD3
#define KEY_PAGE_DOWN 0xD6
#define KEY_HOME 0xD2
#define KEY_END 0xD5
#define KEY_F1 0xC2
#define KEY_F2 0xC3
#define KEY_F3 0xC4
#define KEY_F4 0xC5
#define KEY_F5 0xC6
#define KEY_F6 0xC7
#define KEY_F7 0xC8
#define KEY_F8 0xC9
#define KEY_F9 0xCA
#define KEY_F10 0xCB
#define KEY_F11 0xCC
#define KEY_F12 0xCD
#define KEY_PRINT_SCREEN 0xCE
struct USBHIDKeyboard {
  void begin() { printf("KB\n"); }
  size_t press(uint8_t k) { printf("KP %u %d\n", NOW_MS, k); return 1; }
  size_t release(uint8_t k) { printf("KR %u %d\n", NOW_MS, k); return 1; }
};
''', "USBHIDConsumerControl.h": r'''
#pragma once
#include "Arduino.h"
struct USBHIDConsumerControl {
  void begin() { printf("CB\n"); }
  size_t press(uint16_t k) { printf("CP %u %d\n", NOW_MS, k); return 1; }
  size_t release() { printf("CR %u\n", NOW_MS); return 1; }
};
'''}
for name, text in BOARD.items():
    open(f"{S}/board/{name}", "w").write(text)
# the test's word with it, a line at a time: "t MS" (its loop, till then), "p ADDRESS PORT HEX" (a packet for it),
# "wifi 0|1" (your WiFi's there to join, or not), "sta N" (how many are on its own network), "boot 0|1" (its button)
open(S + "/main.cpp", "w").write(r'''
#include "Arduino.h"
#include "WiFi.h"
#include "WiFiUdp.h"
#include "USB.h"
uint32_t NOW_MS = 0; bool HOME_THERE = false; int STATIONS = 0; bool BOOT_DOWN = false;
WiFiClass WiFi; std::deque<Packet> INBOX; SerialClass Serial; USBClass USB;
#include "sketch.cpp"
int main() {
  setup();
  static char line[20000], hex[19000];
  while (fgets(line, sizeof line, stdin)) {
    unsigned t; int a, b, c, d, port, on;
    if (sscanf(line, "t %u", &t) == 1) { while (NOW_MS < t) loop(); }
    else if (sscanf(line, "wifi %d", &on) == 1) HOME_THERE = on;
    else if (sscanf(line, "sta %d", &on) == 1) STATIONS = on;
    else if (sscanf(line, "boot %d", &on) == 1) BOOT_DOWN = on;
    else if (sscanf(line, "p %d.%d.%d.%d %d %18999s", &a, &b, &c, &d, &port, hex) == 6) {
      Packet p; p.from = IPAddress(a, b, c, d); p.port = (uint16_t)port;
      for (size_t i = 0; i + 1 < strlen(hex); i += 2) {
        unsigned v;
        sscanf(hex + i, "%2x", &v);
        p.data.push_back((uint8_t)v);
      }
      INBOX.push_back(p);
    }
  }
  return 0;
}
''')
SET = {"home": ('const char HOME_SSID[] = "";', 'const char HOME_SSID[] = "{}";'),
       "home_pass": ('const char HOME_PASS[] = "";', 'const char HOME_PASS[] = "{}";'),
       "own_pass": ('const char AP_PASS[]   = "";', 'const char AP_PASS[]   = "{}";'),
       "always": ('const bool AP_ALWAYS   = false;', 'const bool AP_ALWAYS   = {};'),
       "name": ('const char NAME[]      = "";', 'const char NAME[]      = "{}";'),
       "led": ('const int STATUS_LED   = 14;', 'const int STATUS_LED   = {};'),
       "boot": ('const int BOOT_BUTTON  = 0;', 'const int BOOT_BUTTON  = {};')}
CHECKED = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]   # (a write past the end of anything: it stops)
BUILT = {"checked": None, "said": ""}
RUNS = []                              # how each run of it ended


def build(prog, core="3,3,12", swap=(), **given):
    """The sketch, built for the stand-in board with these of its settings filled in (swap: other lines of it
    changed; core: the version of the board's software): the program, or None (BUILT["said"]: what the compiler
    said). A warning's an error; and built so that a write past the end of anything stops it, where this machine's
    compiler can."""
    src = open(SKETCH).read()
    for was, now in [(SET[k][0], SET[k][1].format(v)) for k, v in given.items()] + list(swap):
        assert src.count(was) == 1, was
        src = src.replace(was, now)
    open(S + "/sketch.cpp", "w").write(src)
    out = f"{S}/{prog}"
    major, minor, patch = core.split(",")
    cmd = ["g++", "-std=c++17", "-O1", "-g", "-Wall", "-Werror", "-Wno-unused", "-I", S + "/board",
           f"-DCORE_MAJOR={major}", f"-DCORE_MINOR={minor}", f"-DCORE_PATCH={patch}", "-o", out, S + "/main.cpp"]
    if BUILT["checked"] is None:       # (is there what it takes to build it checked? A program of nothing says)
        open(S + "/nothing.cpp", "w").write("int main() { return 0; }\n")
        BUILT["checked"] = RUN(["g++", "-o", S + "/nothing", S + "/nothing.cpp"] + CHECKED,
                               capture_output=True, text=True).returncode == 0
    r = RUN(cmd + (CHECKED if BUILT["checked"] else []), capture_output=True, text=True)
    BUILT["said"] = r.stderr
    return out if r.returncode == 0 else None


def board(prog, script, kept=None):
    """Its loop, run through what the test says: {what kind of thing it did: [each, as numbers where they are]}.
    M mode, A its own network up, AOFF off, W your WiFi asked for, D that given up, B its UDP begun, S a packet
    sent (when, to, port, its bytes), L its LED (when, pin, r, g, b), # the Serial Monitor (when, the line), K kept
    (when, name, what), MV MP MR the mouse, KP KR the keyboard, CP CR the volume and music keys."""
    env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0")
    env.pop("KEPT", None)
    if kept:
        env["KEPT"] = kept
    r = RUN([prog], input="\n".join(script) + "\n", capture_output=True, text=True, timeout=120, env=env)
    RUNS.append((r.returncode, r.stderr[-600:]))
    out = {k: [] for k in ("M", "A", "AOFF", "W", "D", "B", "S", "L", "#", "K", "MV", "MP", "MR", "KP", "KR", "CP",
                           "CR", "SLEEP", "USBNAME", "PIN", "PB", "OLD")}
    for line in r.stdout.splitlines():
        w = line.split()
        if not w or w[0] not in out:
            continue
        if w[0] == "S":
            out["S"].append((int(w[1]), w[2], int(w[3]), bytes.fromhex(w[4])))
        elif w[0] in ("#", "A", "W", "USBNAME"):
            rest = line.split(None, 2 if w[0] != "USBNAME" else 1)
            out[w[0]].append((int(w[1]), rest[2]) if w[0] != "USBNAME" else rest[1])
        elif w[0] == "K":
            out["K"].append((int(w[1]), w[2], int(w[3])))
        elif w[0] in ("PB", "OLD"):
            out[w[0]].append(tuple(w[1:]))
        else:
            out[w[0]].append(tuple(int(x) for x in w[1:]))
    return out


def pkt(data, addr="10.0.0.5", port=40000):
    return f"p {addr} {port} {data.hex()}"


def st(seq, b=(), ax=REST, p=False, sid=7, speed=None):
    return M.mouse_packet(sid, seq, b, ax, p, speed)


def moved(got):
    """How far the mouse went in all, and its wheel: (across, down, the wheel's notches, sideways)."""
    return tuple(sum(m[k] for m in got["MV"]) for k in (1, 2, 3, 4))


def played(hand, prog, start=1000, tail=500):
    """What the board did with what a sender sent, each packet at the moment it was sent."""
    lines = ["wifi 1", f"t {start}"]
    for at, data in hand.sent:
        lines += [f"t {start + round(at * 1000)}", pkt(data)]
    lines.append(f"t {start + round(hand.sent[-1][0] * 1000) + tail}")
    return board(prog, lines)


HELLO = pkt(b'{"t":"hello"}')
RED, BLUE, GREEN, YELLOW, PURPLE, MAGENTA = (20, 0, 0), (0, 0, 20), (0, 20, 0), (20, 12, 0), (10, 0, 20), (20, 0, 20)
if shutil.which("g++") is None:
    print("(no g++ here: the sketch isn't built; the Pi's side is still looked at)")
    PROG = None
else:
    asis = build("asis")
    check("as it comes, with no WiFi filled in, it doesn't build: it says what to fill in",
          asis is None and "Fill in HOME_SSID and HOME_PASS (your WiFi), or give AP_PASS a password" in BUILT["said"])
    check("...a password of its own too short for a network: said",
          build("short", own_pass="short") is None and "AP_PASS needs 8 or more characters" in BUILT["said"])
    PROG = build("home", home="Den", home_pass="password1")
    check(f"with your WiFi filled in, it builds for the stand-in board, no warnings ({BUILT['said'][-800:]})",
          PROG is not None)
    if not BUILT["checked"]:
        print("(this machine's compiler has no checked builds: writes past the end of things aren't looked for)")

if PROG:
    # -- your WiFi --
    got = board(PROG, ["t 61000"])
    asked = [t for t, _ in got["W"]]
    check(f"your WiFi isn't there: asked for, and again every twenty seconds, red all the while ({got['W']})",
          [w for _, w in got["W"]] == ["Den|password1"] * 4 and asked[0] == 0
          and all(20000 < b - a <= 20500 for a, b in zip(asked, asked[1:]))
          and [c[2:] for c in got["L"]] == [RED] and got["M"] == [(0, 1)] and got["SLEEP"] == [(0, 0)])
    check("...and no network of its own, ever (it has no password for one)", got["A"] == [] and got["AOFF"] == [])
    check(f"it's a USB mouse and keyboard named for Pietato, its BOOT button read ({got['USBNAME']}, {got['PIN']})",
          got["USBNAME"] == ["Pietato Mouse"] and got["PIN"] == [(0, 5)])
    got = board(PROG, ["t 5000", "wifi 1", "t 10000", "wifi 0", "t 12000", "wifi 1", "t 13000", HELLO, "t 13100"])
    said = [line for _, line in got["#"]]
    check(f"there from 5s: on it at once, blue (waiting for a Pietato), its UDP begun on it ({said})",
          'On your WiFi "Den" as 10.0.0.77' in said and [(t // 250 * 250, c) for t, _, *c in got["L"]][:2]
          == [(0, list(RED)), (5000, list(BLUE))] and (5000, 5566) in [(t // 250 * 250, p) for t, p in got["B"]])
    check("...lost: red again, and looked for; back: blue again",
          "Lost your WiFi - looking for it" in said and [tuple(c) for _, _, *c in got["L"]] == [RED, BLUE, RED, BLUE]
          and len(got["S"]) == 1)
    # -- a hello --
    got = board(PROG, ["wifi 1", "t 1000", HELLO, "t 1100", pkt(b'{"t":"hello"}', "10.0.0.9", 51234), "t 1200"])
    check(f"a hello: answered to whoever asked, at once ({got['S'][0][3][:60]}...)",
          [(t, a, p) for t, a, p, _ in got["S"]] == [(1000, "10.0.0.5", 40000), (1100, "10.0.0.9", 51234)])
    check("...in the words kept here for a computer's (this one reads them: its name, a computer's, its keys)",
          got["S"][0][3] == HERE_PC and M.read_here(got["S"][0][3])["acts"] == PC_ACTS)
    named = build("named", home="Den", home_pass="password1", name='De\\"n\\\\ P' + "c" * 60)
    got = board(named, ["wifi 1", "t 1000", HELLO, "t 1100"])
    check(f"a name of your own for it: said with its answer, fit for one (40 letters of it, and nothing that would "
          f"end it early) ({got['S'][0][3][:70]})",
          named is not None and M.read_here(got["S"][0][3])["name"] == ("Den P" + "c" * 60)[:32]
          and json.loads(got["S"][0][3])["name"] == ("Den P" + "c" * 60)[:40])

    # -- a Pietato has it --
    got = board(PROG, ["wifi 1", "t 1000", pkt(st(1, {"a"})), "t 1100", pkt(st(2)), "t 1200", pkt(st(3, {"b"})),
                       "t 1300", pkt(st(4, {"x"})), "t 1400", pkt(st(5, {"y"})), "t 1500", pkt(st(6, {"l"})),
                       "t 1600", pkt(st(7, {"up", "select", "start"})), "t 1700", pkt(st(8)), "t 1800"])
    check(f"A: a click held as long ({got['MP'][0]}, {got['MR'][0]}); B, X: the right and the middle button",
          got["MP"] == [(1000, 1), (1200, 2), (1300, 4)] and got["MR"] == [(1100, 1), (1300, 2), (1400, 4)])
    check(f"Y: Enter; L1: Alt and Left together, let go of the other way round; up, SELECT, START: an arrow, Esc, Win "
          f"({got['KP']})",
          got["KP"] == [(1400, 0xB0), (1500, 0x82), (1500, 0xD8), (1600, 0xDA), (1600, 0xB1), (1600, 0x83)]
          and got["KR"][:3] == [(1500, 0xB0), (1600, 0xD8), (1600, 0x82)]
          and sorted(got["KR"][3:]) == [(1700, 0x83), (1700, 0xB1), (1700, 0xDA)])
    check("...green while a Pietato has it", [tuple(c) for _, _, *c in got["L"]][-1] == GREEN
          and "Pietato connected (10.0.0.5)" in [line for _, line in got["#"]])
    got = board(PROG, ["wifi 1", "t 1000", pkt(st(1, (), (1, 0, 0, 0))), "t 2000", pkt(st(2)), "t 2100",
                       pkt(st(3, {"l2"}, (0, 1, 0, 0))), "t 3100", pkt(st(4, {"r2"}, (0, -1, 0, 0))), "t 4100",
                       pkt(st(5, (), (0, 0, 1, -1))), "t 5100", pkt(st(6)), "t 5200"])
    plain = sum(m[1] for m in got["MV"] if m[0] <= 2000)
    slow = sum(m[2] for m in got["MV"] if 2100 < m[0] <= 3100)
    fast = sum(m[2] for m in got["MV"] if 3100 < m[0] <= 4100)
    check(f"the left stick all the way for a second: the pointer about 1400 pixels ({plain}); with L2 a third as far "
          f"({slow}), with R2 two and a half times ({fast})",
          1330 <= plain <= 1410 and 390 <= slow <= 425 and -3520 <= fast <= -3300)
    check(f"the right stick up and right for a second: the wheel about ten notches up, and as many sideways "
          f"({moved({'MV': [m for m in got['MV'] if m[0] > 4100]})})",
          9 <= sum(m[3] for m in got["MV"] if m[0] > 4100) <= 10
          and 9 <= sum(m[4] for m in got["MV"] if m[0] > 4100) <= 10
          and not [m for m in got["MV"] if m[0] > 5100])
    # the pointer's speed, as a packet says it

    def glide(speed=None, held=(), ends=None, ax=(1, 0, 0, 0)):
        """What the mouse did with a stick held for a second (the left one all the way right, unless ax says), each
        packet saying that speed (ends: what a packet ends with instead, as it is): moved()'s four."""
        def one(seq, b, where):
            data = st(seq, b, where, speed=speed)
            return pkt(data[:-1] + ends + b"}" if ends is not None else data)
        return moved(board(PROG, ["wifi 1", "t 1000", one(1, held, ax), "t 2000", one(2, (), REST), "t 2100"]))

    went = {v: glide(v)[0] for v in (None, 100, 200, 50, 20, 300)}
    check(f"a packet says the pointer's speed: 100 as with none, 200 twice as far in a second, 50 half, 20 a fifth, "
          f"300 three times ({went})",
          1330 <= went[None] <= 1410 and abs(went[100] - went[None]) <= 2 and all(
              abs(went[v] - went[None] * v / 100) <= 12 for v in (200, 50, 20, 300)))
    edge = {v: glide(v)[0] for v in (1, 9, 401, 99999)}
    check(f"...no slower than a tenth of its own speed, and no faster than four times, whatever's said ({edge})",
          all(abs(edge[v] - went[None] * k) <= 14 for v, k in ((1, 0.1), (9, 0.1), (401, 4), (99999, 4))))
    odd = [glide(ends=b',"speed":' + v)[0] for v in (b'"fast"', b"0", b"-50", b"nan", b"", b"[200]", b"null")]
    check(f"...not a number, or none above nothing: its own speed ({odd})",
          all(abs(v - went[None]) <= 2 for v in odd))
    slow, fast = glide(200, {"l2"})[0], glide(50, {"r2"})[0]
    check(f"...its slow and fast buttons on top of it: 200 with L2 a third of that ({slow}), 50 with R2 two and a "
          f"half times ({fast})", abs(slow - went[None] * 0.6) <= 12 and abs(fast - went[None] * 1.25) <= 12)
    wheel = glide(300, ax=(0, 0, 1, -1))
    check(f"...the wheel's its own: ten notches a second at any pointer speed ({wheel})",
          wheel[:2] == (0, 0) and 9 <= wheel[2] <= 10 and 9 <= wheel[3] <= 10)
    # paused, quiet, goodbye
    got = board(PROG, ["wifi 1", "t 1000", pkt(st(1, {"a"}, (1, 0, 0, 0))), "t 1200", pkt(st(2, (), REST, True)),
                       "t 1700", pkt(st(3, {"a"})), "t 1800", "t 3000", pkt(st(4, {"a"})), "t 3100",
                       pkt(b'{"t":"bye"}'), "t 3200"])
    colours = [tuple(c) for _, _, *c in got["L"]]
    check(f"paused: everything let go of, the pointer still, yellow ({got['MR'][0]})",
          got["MR"][0] == (1200, 1) and not [m for m in got["MV"] if 1210 < m[0] < 1700] and YELLOW in colours)
    check(f"...carries on: held again ({got['MP']})", got["MP"][1] == (1700, 1))
    check(f"nothing from it for a second: everything let go of, and blue ({got['MR'][1]})",
          1800 + 900 <= got["MR"][1][0] <= 1800 + 1010 and "Lost the Pietato - waiting for it..."
          in [line for _, line in got["#"]])
    check("...heard from again, still held: held again; then goodbye: let go of, and blue",
          got["MP"][2] == (3000, 1) and got["MR"][2] == (3100, 1) and colours[-1] == BLUE
          and colours[-4:] == [GREEN, BLUE, GREEN, BLUE])
    # the order of its packets, and one Pietato at a time
    got = board(PROG, ["wifi 1", "t 1000", pkt(st(5, {"a"})), "t 1100", pkt(st(4)), pkt(st(5)), "t 1200",
                       pkt(st(1, {"b"}, sid=8)), "t 1300", pkt(st(2, {"b"}, sid=8), port=40001), "t 1400",
                       pkt(st(9, {"x"}, sid=9), "10.0.0.9", 50000), HELLO.replace("10.0.0.5", "10.0.0.9"),
                       pkt(b'{"t":"bye"}', "10.0.0.9", 50000), "t 1500", pkt(b'{"t":"hello"}', port=40777),
                       "t 1600", pkt(b'{"t":"bye"}'), "t 1700", HELLO.replace("10.0.0.5", "10.0.0.9"), "t 1800"])
    check(f"an older packet, or the same one again: left alone ({got['MP'][:1]}, {got['MR'][:1]})",
          got["MP"][0] == (1000, 1) and got["MR"][0] == (1200, 1))
    check(f"another go at it from the same Pietato (a new number, or another port): a fresh start, what was held let "
          f"go of first ({got['MP'][1:]}, {got['MR'][1:]})",
          got["MP"][1:] == [(1200, 2), (1300, 2)] and got["MR"][1:] == [(1300, 2), (1600, 2)])
    check(f"another Pietato, while this one has it: not answered, its buttons and its goodbye nothing "
          f"({[(t, a) for t, a, _, _ in got['S']]})",
          [(t, a, p) for t, a, p, _ in got["S"]] == [(1500, "10.0.0.5", 40777), (1700, "10.0.0.9", 40000)])
    # what isn't a packet
    junk = [b"\x00\x01\x02", b"{", b'{"t":"s"}', b'{"t":"s","sid":7,"seq":1,"b":["A"',
            b'{"t":"s","sid":7,"seq":2,"b":[',
            b'{"t":"s","sid":7,"seq":3,"b":["NOPE","' + b"Q" * 300 + b'"],"ax":{"LX":"abc","' + b"Z" * 90 + b'":1}}',
            b'{"t":"s","sid":99999999999999999999,"seq":99999999999999999999,"b":[],"ax":{"LX":1e99,"LY":nan},"p":0}',
            b'{"t":"' + b"s" * 200 + b'"}', b"A" * 599, b'{"t":"s","b":["A"],"ax":{"LX":1},"p":0,' + b" " * 4000 + b"}",
            b'"t":"hello"', b'{"t":"hello"' + b"}" * 580]
    lines = ["wifi 1", "t 1000"]
    for k, data in enumerate(junk):
        lines += [pkt(data), f"t {1100 + k * 100}"]
    before = len(RUNS)
    got = board(PROG, lines + ["t 4000", HELLO, "t 4100"])
    check(f"what isn't a packet ({len(junk)} of them): it carries on, and still answers a hello after "
          f"({RUNS[before][0]}, {RUNS[before][1][-200:]!r})",
          RUNS[before][0] == 0 and got["S"] and got["S"][-1][3] == HERE_PC and not got["KP"])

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
    h = Hand()
    h.out.press("left", True)
    h.out.press("up", True)
    h.run(1.0)
    h.out.let_go()
    h.run(0.4)
    slant = moved(played(h, PROG))
    check(f"...two ways at once for a second: as far as one, on the slant ({slant})",
          slant[0] == slant[1] and 250 <= (2 * slant[0] ** 2) ** 0.5 <= 340 and slant[0] < 0)
    quick = []
    for speed in (50, 200):
        h = Hand(speeds=True, speed=speed)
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
    h.out.press("a", True)
    h.run(0.3)
    h.out.press("home", True)
    h.out.press("home", False)
    h.run(0.5)
    h.out.stop()
    got = played(h, PROG)
    check(f"HOME tapped: let go of there; and goodbye: the board free again ({got['MR']})",
          got["MP"] == [(1000, 1)] and got["MR"] == [(1300, 1)] and [tuple(c) for _, _, *c in got["L"]][-3:]
          == [GREEN, YELLOW, BLUE])

    # -- a TV's --
    kept = S + "/kept"
    got = board(PROG, ["wifi 1", "t 1000", "boot 1", "t 1020", "boot 0", "t 1030", "boot 1", "t 1100", "boot 0",
                       "t 1300", HELLO, "t 1400"], kept=kept)
    check(f"its BOOT button pressed (once, however it bounces): a TV's, kept, purple ({got['K']})",
          got["K"] == [(1000, "mode", 1)] and "TV mode" in [line for _, line in got["#"]]
          and [tuple(c) for _, _, *c in got["L"]][-1] == PURPLE)
    check("...its answer says so, in the words kept here for a TV's: its keys, and what each is for",
          got["S"][-1][3] == HERE_TV and M.read_here(got["S"][-1][3])["says"] == TV_SAYS)
    got = board(PROG, ["wifi 1", "t 1000", pkt(st(1, {"a"})), "t 1100", pkt(st(2, {"b", "l", "right"})), "t 1200",
                       pkt(st(3, {"y"})), "t 1300", pkt(st(4, (), (-1, 0, 0, 0))), "t 2000",
                       pkt(st(5, (), (0, 0, 0, -1))), "t 2100", pkt(st(6)), "t 2200",
                       pkt(b'{"t":"mode"}', "10.0.0.9", 50000), "t 2300",
                       pkt(b'{"t":"mode"}'), "t 2400", pkt(b'{"t":"bye"}'), "t 2500", pkt(b'{"t":"mode"}'),
                       "t 2600"], kept=kept)
    said = [line for _, line in got["#"]]
    check(f"plugged in again: still a TV's ({said[0]!r}); and magenta while a Pietato has it",
          said[0] == "Pietato Mouse: UDP port 5566, TV mode" and MAGENTA in [tuple(c) for _, _, *c in got["L"]])
    check(f"...its buttons a TV remote's keys: A Enter; B Esc, L F9, right an arrow ({got['KP'][:4]})",
          got["KP"][0] == (1000, 0xB0) and sorted(got["KP"][1:4]) == [(1100, 0xB1), (1100, 0xCA), (1100, 0xD7)]
          and got["CP"] == [(1200, 0xCD)] and got["CR"] == [(1300,)] and not got["MV"] and not got["MP"])
    lefts = [t for t, k in got["KP"] if k == 0xD8]
    check(f"...the left stick pushed: an arrow key pressed for a moment, then again and again ({lefts})",
          lefts[0] == 1304 and 1690 <= lefts[1] <= 1712 and len(lefts) >= 5
          and all((t + 40, 0xD8) in got["KR"] or (2000, 0xD8) in got["KR"] for t in lefts)
          and (2000, 0xCB) in [(t // 8 * 8, k) for t, k in got["KP"]])
    open(S + "/kept_tv.mode", "w").write("1")          # (one kept as a TV's)
    sped = board(PROG, ["wifi 1", "t 1000", pkt(st(1, {"a"}, speed=300)), "t 1100", pkt(st(2, speed=300)), "t 1300",
                        pkt(st(4, (), (-1, 0, 0, 0), speed=20)), "t 2000", pkt(st(5, speed=20)), "t 2100"],
                 kept=S + "/kept_tv")
    check(f"...a packet with a pointer speed in it: a TV's keys just the same ({sped['KP'][:3]})",
          sped["KP"][:1] == [(1000, 0xB0)] and [t for t, k in sped["KP"] if k == 0xD8][:2] == lefts[:2]
          and not sped["MV"] and not sped["MP"])
    check(f"...told by the one that has it to be a computer's: it is, kept, and it says so to that one "
          f"({got['K']}); told by another, or by one that hasn't it: just its answer",
          got["K"] == [(2300, "mode", 0)] and [(t, a, json.loads(d)["mode"]) for t, a, _, d in got["S"]]
          == [(2300, "10.0.0.5", "pc"), (2500, "10.0.0.5", "pc")])
    nob = build("nob", home="Den", home_pass="password1", boot=-1, led=-1)
    got = board(nob, ["wifi 1", "t 1000", "boot 1", "t 1200", "boot 0", "t 1300"])
    check("no BOOT button and no LED given: neither's touched", nob is not None and not got["K"] and not got["L"]
          and not got["PIN"])
    olds = [build("old", core=core, home="Den", home_pass="password1") for core in ("3,0,4", "2,0,17")]
    gots = [board(old, ["wifi 1", "t 1000"]) for old in olds if old]
    check("built for the board's older software (3.0.4, 2.0.17): its LED lit by that one's own name for it",
          len(gots) == 2 and all([tuple(c) for _, _, *c in got["L"]] == [RED, BLUE] and not got["OLD"]
                                 for got in gots))
    # this one's sender, to a TV's
    h = Hand(TV_ACTS, tv=True, says=TV_SAYS)
    h.out.press("right", True)
    h.run(0.6)
    h.out.press("right", False)
    h.out.press("l", True)
    h.out.press("l", False)
    h.run(0.4)
    os.makedirs(S + "/tv")
    open(S + "/tv/kept.mode", "w").write("1")
    lines = ["wifi 1", "t 1000"]
    for at, data in h.sent:
        lines += [f"t {1000 + round(at * 1000)}", pkt(data)]
    got = board(PROG, lines + ["t 2500"], kept=S + "/tv/kept")
    check(f"this one's d-pad held right, to a TV's: the arrow key held as long, the pointer nowhere; L tapped: F9 "
          f"for a moment ({got['KP']}, {got['KR']})",
          got["KP"] == [(1000, 0xD7), (1600, 0xCA)] and got["KR"] == [(1600, 0xD7), (1650, 0xCA)] and not got["MV"])

    # -- a network of its own --
    own = build("own", own_pass="password2")
    got = board(own, ["t 400000", HELLO.replace("10.0.0.5", "192.168.4.2"), "t 400100"])
    check(f"no WiFi of yours given, and a password for its own: its own network from the start, blue, and your WiFi "
          f"never asked for ({got['A']})", own is not None and got["A"] == [(0, "Pietato Mouse|password2")]
          and got["M"] == [(0, 2)] and not got["W"] and [tuple(c) for _, _, *c in got["L"]] == [RED, BLUE]
          and got["L"][1][0] < 10 and got["S"][0][1] == "192.168.4.2")
    both = build("both", home="Den", home_pass="password1", own_pass="password2")
    got = board(both, ["t 19000", "t 21000", "t 330000", "wifi 1", "t 340000", "sta 0", "t 341000"])
    said = [line for _, line in got["#"]]
    check(f"both given, your WiFi not there: looked for alone at first (red, no network of its own); twenty seconds "
          f"on, its own instead, and that kept steady ({got['M'][:2]}, {got['A']})",
          got["M"][:2] == [(0, 1), (got["M"][1][0], 2)] and 20000 < got["M"][1][0] <= 20500
          and [w for _, w in got["A"]] == ["Pietato Mouse|password2"] and 20000 < got["A"][0][0] <= 20500
          and got["D"][0][1] == 1 and "Couldn't join \"Den\" - its own WiFi for now" in said
          and [tuple(c) for _, _, *c in got["L"]][:2] == [RED, BLUE])
    again = [t for t, _ in got["W"]]
    check(f"...nobody on its own for five minutes: your WiFi looked for again, its own still up meanwhile; it's "
          f"there now: on it, and its own turned off ({again}, off at {got['AOFF']})",
          len(again) == 2 and 320000 < again[1] <= 321000 and (again[1], 3) in got["M"]
          and len(got["AOFF"]) == 1 and 330000 <= got["AOFF"][0][0] <= 330500
          and 'On your WiFi "Den" as 10.0.0.77' in said and "Its own WiFi is off" in said)
    lines = ["t 21000", "sta 1", "t 400000", "sta 0"]
    for k in range(1300):                              # (a Pietato has it, through its own network, for 5.4 minutes)
        lines += [f"t {400000 + k * 250}", pkt(st(k + 1), "192.168.4.2")]
    got2 = board(both, lines + ["t 726000", "wifi 1", "t 1100000"])
    again = [t for t, _ in got2["W"]]
    check(f"...someone on its own network, or a Pietato controlling it through it: your WiFi isn't looked for (it "
          f"would shake its own), till they've been gone five minutes ({again})",
          len(again) >= 2 and again[1] > 725000 + 299000 and not [t for t in again[1:] if t < 1024000])
    got3 = board(both, ["t 21000", "t 330000", "wifi 1", "sta 1", "t 340000", "t 400000", "sta 0", "t 401000"])
    check(f"...on your WiFi with someone still on its own: that's left up till they've gone ({got3['AOFF']})",
          len(got3["AOFF"]) == 1 and 400000 <= got3["AOFF"][0][0] <= 400300)
    always = build("always", home="Den", home_pass="password1", own_pass="password2", always="true")
    got = board(always, ["wifi 1", "t 600000"])
    check(f"its own network asked to stay up beside your WiFi: both from the start, and it's never turned off "
          f"({got['M']}, {got['A']})", always is not None and got["M"] == [(0, 3)]
          and got["A"] == [(0, "Pietato Mouse|password2")] and not got["AOFF"] and len(got["W"]) == 1)
    # what it says of its keys, however much of it there is
    long_one = build("long", home="Den", home_pass="password1", name="n" * 200,
                     swap=[('{"B",        "right_click",   "esc",         "Back"},',
                            '{"B",        "right_click",   "esc",         "' + "b" * 2000 + '"},'),
                           ('{"A",        "left_click",    "enter",       "Select"},',
                            '{"A",        "' + "ctrl+" * 30 + 'a",    "enter",       "' + "s" * 700 + '"},')])
    open(S + "/tv/kept2.mode", "w").write("1")
    before = len(RUNS)
    pc = board(long_one, ["wifi 1", "t 1000", HELLO, "t 1100"])
    tv = board(long_one, ["wifi 1", "t 1000", HELLO, "t 1100"], kept=S + "/tv/kept2")
    there = [json.loads(x["S"][0][3]) for x in (pc, tv)] if pc["S"] and tv["S"] else [{}, {}]
    check(f"settings far too long for one answer: what fits of them, whole, and nothing written past its end "
          f"({len(pc['S'][0][3]) if pc['S'] else 0} and {len(tv['S'][0][3]) if tv['S'] else 0} bytes)",
          long_one is not None and [r[0] for r in RUNS[before:]] == [0, 0] and there[0].get("name") == "n" * 40
          and there[0]["map"]["A"] == "ctrl+" * 30 + "a" and "A" in there[1]["says"] and "B" not in there[1]["says"]
          and there[1]["says"].get("START") == "Home" and all(len(x["S"][0][3]) < 1200 for x in (pc, tv)))
    check(f"every run of it ended well ({len(RUNS)} of them)", all(code == 0 for code, _ in RUNS))


# ---- the boards on the network (pretend ones, on this machine) -------------------------------------------------------
class Board(threading.Thread):
    """A pretend board on this machine's own network: it answers a hello as the sketch does (unless it's told not
    to), is a TV's or a computer's as the one that has it says, and notes each packet with when it came."""

    def __init__(self, addr, port, tv=False, name=""):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((addr, port))
        self.sock.settimeout(0.05)
        self.addr, self.tv, self.name, self.old = addr, tv, name, False
        self.log, self.answers, self.hand, self.done = [], True, None, False
        self.start()

    def here(self):
        if self.old:                                   # (an older sketch's: a computer's, and it doesn't say so)
            return HERE_OLD
        p = json.loads(HERE_TV if self.tv else HERE_PC)
        if self.name:
            p["name"] = self.name
        return json.dumps(p, separators=(",", ":")).encode()

    def run(self):
        while not self.done:
            try:
                data, frm = self.sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                return
            try:
                p = json.loads(data)
            except ValueError:
                continue
            self.log.append((time.monotonic(), p, frm, data))
            try:
                self.reply(p.get("t"), frm)
            except OSError:                            # (closed as it answered: the test's over)
                return

    def reply(self, kind, frm):
        if kind == "hello" and self.answers:
            self.sock.sendto(self.here(), frm)
        elif kind == "s":
            self.hand = frm
        elif kind == "mode" and self.hand and frm[0] == self.hand[0]:
            self.tv = not self.tv
            self.sock.sendto(self.here(), self.hand)
        elif kind == "bye":
            self.hand = None

    def mark(self):
        return len(self.log)

    def states(self, since=0):
        """[(what's held, where the sticks are, paused)] of the packets from then on."""
        return [(p["b"], tuple(p["ax"][k] for k in ("LX", "LY", "RX", "RY")), p["p"])
                for _, p, _, _ in self.log[since:] if p.get("t") == "s"]

    def kinds(self, since=0):
        return [p.get("t") for _, p, _, _ in self.log[since:]]

    def speeds(self, since=0):
        """The pointer speed each packet of what's held said, from then on (None: it said none)."""
        return [p.get("speed") for _, p, _, _ in self.log[since:] if p.get("t") == "s"]

    def to_sketch(self, since=0, tail=400):
        """What the sketch does with the packets from then on, each when it came: board()'s answer (None: not
        built here)."""
        rows = [r for r in self.log[since:] if r[1].get("t") in ("s", "mode", "bye")]
        if not PROG or not rows:
            return None
        lines, t0 = ["wifi 1", "t 1000"], rows[0][0]
        for at, _, frm, data in rows:
            lines += [f"t {1000 + round((at - t0) * 1000)}", pkt(data, "10.0.0.5", frm[1])]
        return board(PROG, lines + [f"t {1000 + round((rows[-1][0] - t0) * 1000) + tail}"])

    def close(self):
        self.done = True
        self.sock.close()


def free_port():
    """A UDP port free on both of this machine's own addresses the pretend boards are at."""
    for _ in range(50):
        a = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        a.bind(("127.0.0.1", 0))
        port = a.getsockname()[1]
        b = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            b.bind(("127.0.0.2", port))
        except OSError:
            continue
        finally:
            a.close()
            b.close()
        return port
    raise RuntimeError("no port free")


PORT = free_port()
g.MOUSE_PORT = PORT
check("a test asks nobody on the real network for boards (only the pretend ones it names)", M.MOUSE_ASK == [])
M.MOUSE_ASK = ["127.0.0.1", "127.0.0.2"]
pc = Board("127.0.0.1", PORT)
mice = M.Mice()
now = 50.0
check("nobody's asked till the list is up", mice.sock is None and mice.listed(now) == [] and not mice.take(now))
mice.look(now)
check("a hello to everyone: the board there answers, and it's listed, with what it says of itself",
      until(lambda: mice.take(now), 2) and [(b["addr"], b["name"], b["tv"]) for b in mice.listed(now)]
      == [("127.0.0.1", "Computer", False)] and mice.listed(now)[0]["acts"] == PC_ACTS
      and pc.kinds() == ["hello"])
check("...nothing new: nothing's changed", not mice.take(now + 1))
tv = Board("127.0.0.2", PORT, tv=True)
mice.look(now + 3)
came = until(lambda: mice.take(now + 3), 2)
check(f"another, a TV's: both, by name ({[b['name'] for b in mice.listed(now + 3)]})",
      came and [(b["addr"], b["name"], b["tv"]) for b in mice.listed(now + 3)]
      == [("127.0.0.1", "Computer", False), ("127.0.0.2", "TV", True)] and mice.listed(now + 3)[1]["says"] == TV_SAYS)
mark = pc.mark()
mice.switch("127.0.0.1")
came = until(lambda: mice.take(now + 4), 2) and until(lambda: "bye" in pc.kinds(mark), 2)
check(f"a computer's told to be a TV's: had for a moment with nothing held, told, and let go of "
      f"({pc.kinds(mark)[-3:]}); its answer says it's a TV's now",
      came and [k for k in pc.kinds(mark) if k != "hello"] == ["s", "mode", "bye"]
      and pc.states(mark) == [([], REST, 1)]
      and [b["tv"] for b in mice.listed(now + 4)] == [True, True] and pc.hand is None)
got = pc.to_sketch(mark)
if got:
    check(f"...played to the sketch: it's a TV's, kept, and it says so to the one that told it ({got['K']})",
          [k[1:] for k in got["K"]] == [("mode", 1)] and 1000 <= got["K"][0][0] <= 1200
          and [(a, json.loads(d)["mode"]) for _, a, _, d in got["S"]]
          == [("10.0.0.5", "tv")] and [tuple(c) for _, _, *c in got["L"]][-1] == PURPLE)
mice.switch("127.0.0.1")
until(lambda: mice.take(now + 4), 2)
tv.answers = False                                     # (another Pietato has it now: it answers nobody else)
mice.look(now + 6)
time.sleep(0.2)
mice.take(now + 6)
check("one that's stopped answering (another Pietato has it): still listed a few seconds",
      len(mice.listed(now + 6)) == 2 and len(mice.listed(now + 3 + M.MOUSE_KEPT - 0.1)) == 2)
check("...then not", mice.take(now + 3 + M.MOUSE_KEPT + 0.1) and [b["addr"] for b in mice.listed(now + 11)]
      == ["127.0.0.1"])
tv.sock.sendto(b'{"t":"here","name":"Sneak"', ("127.0.0.1", mice.sock.getsockname()[1]))
tv.sock.sendto(b"\xff" * 3000, ("127.0.0.1", mice.sock.getsockname()[1]))
time.sleep(0.1)
check("what isn't an answer: nothing", not mice.take(now + 11) and len(mice.listed(now + 11)) == 1)
mice.close()
tv.close()

# ---- media mode ------------------------------------------------------------------------------------------------------
GPI = S + "/gpi"
for d in ("Videos", "Music", "Pictures", "Documents"):
    os.makedirs(f"{GPI}/{d}")
os.environ["HOME"] = GPI
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.PADS_FILE = S + "/pads.json"; g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"
json.dump({"settings": {"start": "Terminal"}}, open(g.STATE_FILE, "w"))
g.home_dir = lambda: GPI
import gk_static; gk_static.use_home(g, GPI)  # noqa: E401
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
g.wifi_power_save = lambda dev, on=None: None
g.SCAN_EVERY = 0.05
g.MOUSE_LOOK = 0.4                                     # (the list asks for boards this often here, and keeps one
M.MOUSE_KEPT = 1.5                                     #  that's stopped answering this long)


class Ev:
    def __init__(self, t, c, v):
        self.type, self.code, self.value = t, c, v


class Info:
    vendor, product, bustype = 0x45e, 0x28e, 3


class Dev:
    """A pretend controller: its buttons, and its axes with how far each goes."""
    info = Info()

    def __init__(self, path, name, keys, axes):
        self.path, self.name, self.keys, self.absaxes = path, name, list(keys), dict(axes)
        self.r, self.w = os.pipe()
        self.q, self.out = [], False

    def capabilities(self, verbose=False, absinfo=True):
        return {e.EV_KEY: list(self.keys), e.EV_ABS: [(c, a) if absinfo else c for c, a in self.absaxes.items()]}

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

    def close(self):
        pass


def hat():
    return {c: AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0) for c in (e.ABS_HAT0X, e.ABS_HAT0Y)}


def stick_axes():
    return {c: AbsInfo(value=0, min=-32768, max=32767, fuzz=0, flat=0, resolution=0)
            for c in (e.ABS_X, e.ABS_Y, e.ABS_RX, e.ABS_RY)}


# a GPi Case's: the d-pad a hat, A B X Y, L R, SELECT and START (no HOME: the two together are it)
case = Dev("/dev/input/event7", "GPi Case 2 pad", [e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST, e.BTN_TL,
                                                   e.BTN_TR, e.BTN_SELECT, e.BTN_START], hat())
# ...and one with two sticks, L2 and R2 and a HOME of its own
sticks = Dev("/dev/input/event8", "Stick pad", [e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST, e.BTN_TL, e.BTN_TR,
                                                e.BTN_TL2, e.BTN_TR2, e.BTN_SELECT, e.BTN_START, e.BTN_MODE],
             {**hat(), **stick_axes()})
plugged = [case]
g.list_devices = lambda: [d.path for d in plugged]
g.InputDevice = lambda path: next(d for d in (case, sticks) if d.path == path)
real_stat = os.stat
g.os.stat = lambda p, *a, **k: (type("St", (), {"st_ino": int(str(p)[-1])})() if str(p).startswith("/dev/input/")
                                else real_stat(p, *a, **k))
BTN = {"a": e.BTN_SOUTH, "b": e.BTN_EAST, "x": e.BTN_NORTH, "y": e.BTN_WEST, "l": e.BTN_TL, "r": e.BTN_TR,
       "l2": e.BTN_TL2, "r2": e.BTN_TR2, "select": e.BTN_SELECT, "start": e.BTN_START, "home": e.BTN_MODE}
HAT = {"right": (e.ABS_HAT0X, 1), "left": (e.ABS_HAT0X, -1), "up": (e.ABS_HAT0Y, -1), "down": (e.ABS_HAT0Y, 1)}


def down(name, dev=case):
    dev.send((e.EV_ABS, HAT[name][0], HAT[name][1]) if name in HAT else (e.EV_KEY, BTN[name], 1))


def up(name, dev=case):
    dev.send((e.EV_ABS, HAT[name][0], 0) if name in HAT else (e.EV_KEY, BTN[name], 0))


def tap(name, hold=0.06, dev=case):
    down(name, dev)
    time.sleep(hold)
    up(name, dev)
    time.sleep(0.15)


def home_tap():
    """The case's HOME: SELECT and START together, let go of quickly."""
    down("select")
    down("start")
    time.sleep(0.15)
    up("start")
    up("select")
    time.sleep(0.15)


class FB:
    w, h = 640, 480
    real_w, real_h = 640, 480
    last, frames = None, 0

    def show(self, img):
        FB.last = img.copy()
        self.frames = FB.frames = FB.frames + 1

    def show_part(self, img, box):
        FB.last = img.copy()
        self.frames = FB.frames = FB.frames + 1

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
looks, was_look = [], m.pilot_look                     # (the list's rows after each look at who's there)
m.pilot_look = lambda now: (was_look(now), looks.append([r["title"] for r in m.tab_items()]))[0]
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


def on_loop(fn):
    """fn, on this one's main loop (as a button would be)."""
    did = threading.Event()

    def job():
        try:
            fn()
        finally:
            did.set()
    m.soon_jobs.append(job)
    m.wake()
    did.wait(5)


def web(**cmd):
    """What the web page asks of the main loop: its answer."""
    return control.ask(cmd, timeout=5)


def rows():
    return [(r["title"], r["src"], r["sub"]) for r in m.tab_items()]


def legend():
    """What the screen says each button does there: [(the buttons, what)]."""
    return [(" ".join(mark for mark, _ in marks), what) for marks, what in m.mouse_legend(m.pilot_out)]


def accent_px():
    if FB.last is None:
        return 0
    import numpy as np
    a = np.asarray(FB.last.convert("RGB")).astype(int)
    return int((abs(a - np.array(g.ACCENT)).sum(axis=2) < 30).sum())


check("the pretend case found", until(lambda: m.pads is not None and list(m.pads.by_path) == [case.path]))
pi = m.tab_index("pilot")


def open_pilot():
    m.enter()
    m.tab, m.view = pi, "list"
    m.load_tab(pi)
    m.dirty = True


on_loop(open_pilot)
came = until(lambda: rows() == [("Computer", "mouse://127.0.0.1", "Mouse and keyboard  ·  127.0.0.1")], 3)
check(f"Home > Control another Pietato lists the computer with a board in it, by its name ({rows()})",
      came and m.list_hints() == [("A", "Control it"), ("X", "Use as a TV remote"), ("B", "Back")])
on_loop(lambda: m.set_setting("share", "Off"))
time.sleep(0.6)
check("...with Settings > Share with other Pietatos off too (a board isn't one of them)",
      m.setting("share") == "Off" and [r[0] for r in rows()] == ["Computer"])
on_loop(lambda: m.set_setting("share", "On"))
mark = pc.mark()
tap("x")
check(f"X on it: it's a TV's now, and its row says so ({rows()})",
      until(lambda: rows() == [("TV", "mouse://127.0.0.1", "TV remote  ·  127.0.0.1")], 3)
      and m.list_hints()[1] == ("X", "Use as a mouse") and [k for k in pc.kinds(mark) if k != "hello"]
      == ["s", "mode", "bye"] and m.view == "list" and not m.pilot_on())
tap("x")
check("...X again: a computer's", until(lambda: [r[2] for r in rows()] == ["Mouse and keyboard  ·  127.0.0.1"], 3))
two = Board("127.0.0.2", PORT)
came = until(lambda: [r[0] for r in rows()] == ["Computer (.1)", "Computer (.2)"], 3)
check(f"another board of the same name: told apart by the end of its address ({[r[0] for r in rows()]})", came)
two.old = True
check("an older sketch's board (a computer's and only that): listed by the name it gives",
      until(lambda: [r[0] for r in rows()] == ["Computer", "ESP32 mouse"], 3))
on_loop(lambda: m.sels.__setitem__(pi, 1))
mark, hints = two.mark(), m.list_hints()
tap("x")
time.sleep(0.3)
check(f"...X isn't offered on it ({hints}): it's what X is in any list (the help), and the board's told nothing",
      hints == [("A", "Control it"), ("B", "Back")] and m.view == "help" and set(two.kinds(mark)) <= {"hello"})
tap("b")
until(lambda: m.view == "list", 2)
on_loop(lambda: m.sels.__setitem__(pi, 0))
two.old = False
two.answers = False
check("...it stops answering (another Pietato has it): off the list", until(lambda: [r[0] for r in rows()]
                                                                           == ["Computer"], 4))
m.pie.heard["http://10.0.0.21:8080"] = {"host": "Den", "seen": time.time() + 3600, "peer": True}
on_loop(lambda: (m.pilot_look(time.monotonic()), m.sels.__setitem__(pi, 0)))
check(f"one of your Pietatos on too: it first, then the computer; X is only a board's ({[r[0] for r in rows()]})",
      [r[0] for r in rows()] == ["Den", "Computer"] and m.list_hints() == [("A", "Control it"), ("B", "Back")])
del m.pie.heard["http://10.0.0.21:8080"]
on_loop(lambda: m.pilot_look(time.monotonic()))

# A: this one's buttons are the computer's
mark = pc.mark()
tap("a")
check("A on it: controlling it, and in touch", until(lambda: m.pilot_on() and getattr(m.pilot_out, "mouse", False)
                                                       and m.pilot_out.status(time.monotonic()) == "on", 3))
time.sleep(0.3)
check(f"...the A that picked it isn't a click there ({pc.states(mark)[:2]})",
      pc.states(mark) and all(s == ([], REST, 0) for s in pc.states(mark)))
check(f"...the screen says what each button does there, for the case in hand ({legend()})",
      legend() == [("PAD", "Pointer"), ("L R", "Scroll"), ("A", "Left click"), ("B", "Right click"),
                   ("X", "Middle click"), ("Y", "Enter"), ("SELECT", "Esc"), ("START", "Win")]
      and m.list_hints() == [("HOME", "Tap to pause, hold to let go")] and not m.resting)
mark = pc.mark()
lit_before = accent_px()
down("right")
time.sleep(0.5)
lit_held = accent_px()
up("right")
time.sleep(0.3)
sts = pc.states(mark)
check(f"the case's d-pad held right: the left stick pushed right, more as it's held, and no arrow key "
      f"({sorted({s[1][0] for s in sts})[:4]}...)",
      any(s[1][0] == 0.3 for s in sts) and max(s[1][0] for s in sts) > 0.35 and sts[-1] == ([], REST, 0)
      and all(s[0] == [] and s[1][1:] == (0, 0, 0) for s in sts) and m.view == "list" and m.tab == pi)
check(f"...lit on this one's screen while it's held ({lit_before} then {lit_held} px)", lit_held > lit_before + 50)
got = pc.to_sketch(mark)
if got:
    check(f"...played to the sketch: the pointer goes right, and nothing else ({moved(got)})",
          20 <= moved(got)[0] <= 400 and moved(got)[1:] == (0, 0, 0) and not got["KP"] and not got["MP"])
mark = pc.mark()
tap("a", hold=0.1)
tap("l")
sts = pc.states(mark)
check(f"A, then L: a button, then the right stick up for a moment ({[s for s in sts if s[0] or s[1][3]][:3]})",
      (["A"], REST, 0) in sts and ([], (0, 0, 0, -1), 0) in sts and not any("L1" in s[0] for s in sts))
got = pc.to_sketch(mark)
if got:
    check(f"...played to the sketch: one click, and the wheel a notch up ({got['MP']}, {got['MR']}, {moved(got)})",
          [b for _, b in got["MP"]] == [1] and [b for _, b in got["MR"]] == [1] and 1 <= moved(got)[2] <= 2
          and moved(got)[:2] == (0, 0))

# a controller with sticks plugged in
plugged.append(sticks)
check("a controller with sticks plugged in", until(lambda: len(m.pads.by_path) == 2, 3))
tap("b", dev=sticks)
check(f"a button of its: the screen says what its sticks and buttons do instead ({legend()[:4]}...)",
      until(lambda: legend()[:3] == [("L-STICK", "Pointer"), ("R-STICK", "Scroll"), ("PAD", "Arrow keys")], 2)
      and legend()[3:] == [("A", "Left click"), ("B", "Right click"), ("X", "Middle click"), ("Y", "Enter"),
                           ("L", "Alt+Left"), ("R", "Alt+Right"), ("L2", "Slow pointer"), ("R2", "Fast pointer"),
                           ("SELECT", "Esc"), ("START", "Win")])
mark = pc.mark()
sticks.send((e.EV_ABS, e.ABS_X, 16384))
check("its left stick pushed halfway right: the left stick there, halfway",
      until(lambda: pc.states(mark) and pc.states(mark)[-1] == ([], (0.5, 0, 0, 0), 0), 2))
sticks.send((e.EV_ABS, e.ABS_X, 0), (e.EV_ABS, e.ABS_RY, -32768))
check("...its right stick up: the right stick there, up",
      until(lambda: pc.states(mark)[-1] == ([], (0, 0, 0, -1), 0), 2))
sticks.send((e.EV_ABS, e.ABS_RY, 0))
until(lambda: pc.states(mark)[-1] == ([], REST, 0), 2)
mark = pc.mark()
sticks.send((e.EV_ABS, e.ABS_X, 1200), (e.EV_ABS, e.ABS_Y, -900))
down("right", sticks)
down("l", sticks)
check("...its d-pad and its L: themselves (an arrow key, Alt+Left), and a stick barely off its middle is at rest",
      until(lambda: pc.states(mark) and pc.states(mark)[-1] == (["RIGHT", "L1"], REST, 0), 2))
up("right", sticks)
up("l", sticks)
down("left")
check("...the case's d-pad is still the pointer's", until(lambda: pc.states(mark)[-1][1][0] < 0
                                                         and pc.states(mark)[-1][0] == [], 2))
up("left")
sticks.send((e.EV_ABS, e.ABS_X, 0), (e.EV_ABS, e.ABS_Y, 0), (e.EV_ABS, e.ABS_X, 32767))
until(lambda: pc.states(mark)[-1] == ([], (1, 0, 0, 0), 0), 2)
plugged.remove(sticks)
sticks.unplug()
check("unplugged with its stick pushed: let go of there",
      until(lambda: pc.states(mark)[-1] == ([], REST, 0) and len(m.pads.by_path) == 1, 3))

# the web page's remote, and a tap on its copy of the screen
mark = pc.mark()
out = web(cmd="press", button="right", hold="down")
check(f"the web page's remote, a button held: held there as long ({out})",
      out == {"ok": True, "held": True} and until(lambda: any(s[1][0] > 0 for s in pc.states(mark)), 2))
time.sleep(0.3)
check("...still held while the page says so",
      web(cmd="press", button="right", hold="still") == {"ok": True, "held": True} and pc.states(mark)[-1][1][0] > 0)
web(cmd="press", button="right", hold="up")
check("...let go of there: let go of", until(lambda: pc.states(mark)[-1] == ([], REST, 0), 2) and m.pilot_on())
mark = pc.mark()
web(cmd="press", button="b", hold="down")
web(cmd="press", button="b", hold="up")
check("...its B is the computer's right button, and doesn't let go of it",
      until(lambda: (["B"], REST, 0) in pc.states(mark) and pc.states(mark)[-1] == ([], REST, 0), 2) and m.pilot_on())
spot = [box for box, what in m.taps if what == ("keys", "y")]
mark = pc.mark()
out = web(cmd="tap", x=(spot[0][0] + spot[0][2]) / 2 / FB.w, y=(spot[0][1] + spot[0][3]) / 2 / FB.h) if spot else None
check(f"a tap on what the screen says Y does, on the web page's copy of it: Y pressed there ({out})",
      len(spot) == 1 and until(lambda: (["Y"], REST, 0) in pc.states(mark) and pc.states(mark)[-1] == ([], REST, 0), 2))
got = pc.to_sketch(mark)
if got:
    check(f"...played to the sketch: Enter, for a moment ({got['KP']}, {got['KR']})",
          [k for _, k in got["KP"]] == [0xB0] and [k for _, k in got["KR"]] == [0xB0]
          and 30 <= got["KR"][0][0] - got["KP"][0][0] <= 400)

# the web page's Pointer speed slider
SLIDER = {"least": 20, "most": 300, "step": 10, "usual": 100}
mouse = m.web_state()["mouse"]
check(f"the web page's told a computer's in hand, how fast its pointer goes (as it comes: its board's own speed), "
      f"and what its slider can make that ({mouse}); the board's been told the speed in every packet "
      f"({set(pc.speeds())})", m.setting("pointer_speed") == "100"
      and mouse == dict(SLIDER, name="Computer", tv=False, speed=100, speeds=True) and set(pc.speeds()[-8:]) == {100})
mark = pc.mark()
out = web(cmd="settings", key="pointer_speed", value=150)
came = until(lambda: 150 in pc.speeds(mark), 1.0)
check(f"the slider moved to 150: the board's told ({out}, {pc.speeds(mark)[:4]}), and it's kept",
      out == {"ok": True} and came and set(pc.speeds(mark)) <= {100, 150} and pc.speeds(mark)[-1] == 150
      and m.setting("pointer_speed") == "150" and m.web_state()["mouse"]["speed"] == 150
      and json.load(open(g.STATE_FILE))["settings"]["pointer_speed"] == "150")
mark = pc.mark()
down("right")
time.sleep(0.5)
up("right")
time.sleep(0.3)
got = pc.to_sketch(mark)
check(f"...the d-pad after: every packet with the speed ({set(pc.speeds(mark))})", set(pc.speeds(mark)) == {150})
if got:
    check(f"...played to the sketch: the pointer goes right ({moved(got)})",
          30 <= moved(got)[0] <= 600 and moved(got)[1:] == (0, 0, 0))
bad = [web(cmd="settings", key="pointer_speed", value=v) for v in (19, 301, "fast", None, 99.5, True, [150])]
time.sleep(0.3)
check(f"...not a speed there is: said, and nothing changes ({bad[0]})",
      all(b == {"error": "From 20% to 300%"} for b in bad) and m.setting("pointer_speed") == "150"
      and set(pc.speeds(mark)) == {150})

# HOME: tapped, paused; held, let go of
mark = pc.mark()
home_tap()
check("HOME tapped (the case's SELECT and START together): paused, and said",
      until(lambda: m.pilot_out.status(time.monotonic()) == "paused" and pc.states(mark)[-1] == ([], REST, 1), 2)
      and m.list_hints() == [("HOME", "Tap to carry on, hold to let go")])
down("a")
time.sleep(0.4)
check("...a button meanwhile: not sent", all(s == ([], REST, 1) for s in pc.states(mark)[-2:]))
up("a")
home_tap()
check("...tapped again: carries on", until(lambda: m.pilot_out.status(time.monotonic()) == "on"
                                           and pc.states(mark)[-1] == ([], REST, 0), 2))
pc.answers = False
check("the board stops answering: said, three seconds on", until(lambda: m.pilot_out.status(time.monotonic())
                                                                    == "quiet", 5) and m.pilot_on())
pc.answers = True
check("...answers again: in touch", until(lambda: m.pilot_out.status(time.monotonic()) == "on", 3))
mark = pc.mark()
toasts.clear()
looks.clear()
down("select")
down("start")
check("HOME held two seconds: let go of it, and said",
      until(lambda: not m.pilot_on() and "Stopped controlling Computer" in toasts, 4))
up("start")
up("select")
told = until(lambda: "bye" in pc.kinds(mark), 2)
back = until(lambda: [r[0] for r in rows()] == ["Computer"], 1.5)
check(f"...the board's told ({[k for k in pc.kinds(mark) if k not in ('s', 'hello')]}), and the list's back with it "
      f"on it ({[r[0] for r in rows()]}, {m.view})", told and back and m.view == "list")
check(f"...back as it was, at once: never empty for a moment, though its boards weren't asked all that while "
      f"({looks[:3]})", len(looks) > 0 and all(rows_ == ["Computer"] for rows_ in looks))


def emptied():
    """The list as it's left when the boards it had have all gone quiet a while (as they have while one's been
    controlled), with one answering again before the list's next look at them."""
    m.mice.take(time.monotonic())
    m.items[pi] = []


on_loop(emptied)
check("...a board that answers again the moment the list's back is on it at once, not at the list's next look",
      until(lambda: [r[0] for r in rows()] == ["Computer"], 1.0))

# a TV's
mark = pc.mark()
tap("x")
until(lambda: [r[0] for r in rows()] == ["TV"], 3)
tap("a")
check("a TV's, picked: in touch, and the screen says what a TV's keys are for",
      until(lambda: m.pilot_on() and m.pilot_out.status(time.monotonic()) == "on", 3) and m.pilot_out.tv
      and legend() == [("PAD", "Move"), ("A", "Select"), ("B", "Back"), ("X", "Settings"), ("Y", "Play or pause"),
                       ("L", "Volume down"), ("R", "Volume up"), ("SELECT", "Source"), ("START", "Home")])
mark = pc.mark()
down("down")
time.sleep(0.3)
up("down")
tap("r")
sts = pc.states(mark)
check(f"...its d-pad and its R are themselves there (an arrow key held, Volume up) ({[s[0] for s in sts if s[0]][:2]})",
      (["DOWN"], REST, 0) in sts and (["R1"], REST, 0) in sts and all(s[1] == REST for s in sts))
mark = pc.mark()
out = web(cmd="press", button="up", hold="down")
web(cmd="press", button="up", hold="up")
check("...the web page's remote is its remote too", out == {"ok": True, "held": True}
      and until(lambda: (["UP"], REST, 0) in pc.states(mark), 2))
check(f"...and the web page's told it's a TV's (no pointer, so no slider) ({m.web_state()['mouse']})",
      m.web_state()["mouse"] == dict(SLIDER, name="TV", tv=True, speed=150, speeds=True))
mark = pc.mark()
toasts.clear()
out = web(cmd="open", home=True)
check(f"the web page's Home: let go of ({out})", until(lambda: not m.pilot_on() and "bye" in pc.kinds(mark)
      and "Stopped controlling TV" in toasts and m.view == "home", 3))
check("...nothing in hand: the web page's told so", m.web_state()["mouse"] is None)

# one that never answers; and a d-pad held as it begins
on_loop(open_pilot)
until(lambda: [r[0] for r in rows()] == ["TV"], 3)
two.answers, two.name = True, "Attic"
check("two on the list", until(lambda: [r[0] for r in rows()] == ["Attic", "TV"], 3))
pc.answers = False
on_loop(lambda: m.sels.__setitem__(pi, 1))
toasts.clear()
tap("a")
check("A on one that's just stopped answering: getting in touch...",
      m.pilot_on() and m.pilot_out.status(time.monotonic()) == "asking")
looks.clear()
check("...never answered: said, and back to the list", until(lambda: not m.pilot_on()
      and "TV not responding" in toasts and len(looks) > 0, 5) and m.view == "list")
check(f"...the other one on it still, and not the one that didn't answer ({looks[:2]})", looks[:1] == [["Attic"]])
pc.answers = True
until(lambda: [r[0] for r in rows()] == ["Attic", "TV"], 3)
on_loop(lambda: m.sels.__setitem__(pi, 0))
down("down")
check("down held in the list: the row below", until(lambda: m.sels.get(pi) == 1, 2))
on_loop(lambda: m.sels.__setitem__(pi, 0))
time.sleep(0.05)
down("a")
check("...and A with it still held: controlling the one picked", until(lambda: m.pilot_on(), 2)
      and m.pilot_out.name == "Attic")
up("a")
up("down")
down("select")
down("start")
until(lambda: not m.pilot_on(), 4)
up("start")
up("select")
until(lambda: [r[0] for r in rows()] == ["Attic", "TV"], 3)   # (the list as it was: then what's picked is its own)
on_loop(lambda: m.sels.__setitem__(pi, 0))
time.sleep(0.8)
check(f"...let go of since, here and there: the list doesn't run on down by itself (row {m.sels.get(pi)})",
      m.sels.get(pi) == 0 and not m.pilot_on() and [r[0] for r in rows()] == ["Attic", "TV"])
on_loop(lambda: m.sels.__setitem__(pi, 1))
tap("a")
until(lambda: m.pilot_on() and m.pilot_out.status(time.monotonic()) == "on", 3)
time.sleep(2.0)                                        # (longer than a board's kept on the list with no word from it)
looks.clear()
on_loop(lambda: m.pilot_stop())
check(f"the second of two let go of after a while: the list's back as it was at once, with that one still picked "
      f"({looks[:2]}, row {m.sels.get(pi)})",
      len(looks) > 0 and all(rows_ == ["Attic", "TV"] for rows_ in looks) and m.sels.get(pi) == 1)

# ---- a board with an older sketch on it: no pointer speed for it ----------------------------------------------------
two.old = True
until(lambda: [r[0] for r in rows()] == ["ESP32 mouse", "TV"], 4)
on_loop(lambda: m.sels.__setitem__(pi, 0))
mark = two.mark()
tap("a")
until(lambda: m.pilot_on() and m.pilot_out.status(time.monotonic()) == "on", 3)
mouse = m.web_state()["mouse"]
out = web(cmd="settings", key="pointer_speed", value=200)
time.sleep(0.6)
check(f"a computer whose board has an older sketch on it: the web page's told it takes no pointer speed ({mouse}); "
      f"the slider's word is kept all the same, and nothing of it goes to the board ({set(two.speeds(mark))})",
      mouse == dict(SLIDER, name="ESP32 mouse", tv=False, speed=150, speeds=False) and out == {"ok": True}
      and m.setting("pointer_speed") == "200" and set(two.speeds(mark)) == {None})
two.old = False
check("...the newer sketch put on it (its next answer says so): its packets say the speed from then on, and the "
      "page is told", until(lambda: two.speeds(mark)[-1:] == [200], 4)
      and m.web_state()["mouse"] == dict(SLIDER, name="Attic", tv=False, speed=200, speeds=True))
on_loop(lambda: m.pilot_stop())
until(lambda: not m.pilot_on() and [r[0] for r in rows()] == ["Attic", "TV"], 4)
web(cmd="settings", key="pointer_speed", value=150)
check("...the slider moved with nothing in hand: kept for the next one", m.setting("pointer_speed") == "150"
      and m.web_state()["mouse"] is None)

# ---- the web page in a browser: the Pointer speed slider, under its remote ------------------------------------------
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
try:
    from playwright.async_api import async_playwright
except ImportError:                                    # (not on this Python: the Pi's side is tested above)
    async_playwright = None
LOOK = """(() => {
  const q = (s) => document.querySelector(s), shown = (x) => !!x && x.offsetParent !== null;
  const inp = q('#mouseSpeed'), card = q('#mouseCard').getBoundingClientRect();
  const says = q('#mouseSpeedV').getBoundingClientRect();
  return {card: shown(q('#mouseCard')), name: q('#mouseName').textContent, row: shown(q('#mouseSpeedRow')),
          old: shown(q('#mouseOld')), note: q('#mouseOld').textContent.replace(/\\s+/g, ' '),
          value: inp.value, says: q('#mouseSpeedV').textContent, range: [inp.min, inp.max, inp.step],
          focus: document.activeElement === inp, state: (SCR.state && SCR.state.mouse) || null,
          wide: Math.round(inp.getBoundingClientRect().width),
          fits: says.right <= card.right + 1 && document.documentElement.scrollWidth <= window.innerWidth,
          under: card.top >= q('#remoteBtn').getBoundingClientRect().bottom,
          toasts: [...document.querySelectorAll('.toast')].map((t) => t.textContent)};
})()"""
CARD, SPEED = "document.querySelector('#mouseCard')", "document.querySelector('#mouseSpeed')"


async def wait(pg, js, secs=10):
    try:
        await pg.wait_for_function(js, timeout=secs * 1000)
        return True
    except Exception:
        return False


async def slide(pg, part, steps=6):
    """The slider dragged with the mouse, from where its knob is to that part of the way along: what the page looked
    like with the button still down."""
    box = await pg.locator("#mouseSpeed").bounding_box()
    at = await pg.evaluate(f"(({SPEED}.value - {SPEED}.min) / ({SPEED}.max - {SPEED}.min))")
    y = box["y"] + box["height"] / 2
    await pg.mouse.move(box["x"] + 8 + (box["width"] - 16) * at, y)
    await pg.mouse.down()
    await pg.mouse.move(box["x"] + 8 + (box["width"] - 16) * part, y, steps=steps)
    mid = await pg.evaluate(LOOK)
    mid["kept"] = m.setting("pointer_speed")           # (what the Pi has, the button still down)
    await pg.mouse.up()
    return mid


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
        await asyncio.to_thread(tap, "a")
        ok = await wait(pg, f"!{CARD}.hidden")
        got = await pg.evaluate(LOOK)
        check(f"a computer picked on the Pi: under the page's remote, its name, and its pointer's speed on a slider "
              f"({got['name']}, {got['value']}, {got['says']}, {got['range']}, {got['wide']} px wide)",
              ok and got["card"] and got["name"] == "Attic" and got["row"] and not got["old"]
              and (got["value"], got["says"]) == ("150", "150%") and got["range"] == ["20", "300", "10"]
              and got["wide"] >= 120 and got["fits"] and got["under"])
        await pg.locator("#mouseCard").scroll_into_view_if_needed()
        await pg.screenshot(path=S + "/page_mouse.png")
        mark = two.mark()
        mid = await slide(pg, 0.8)
        kept_mid = mid["kept"]
        await wait(pg, f"document.activeElement !== {SPEED}", 3)
        got = await pg.evaluate(LOOK)
        v = int(got["value"])
        came = await asyncio.to_thread(until, lambda: m.setting("pointer_speed") == str(v)
                                       and two.speeds(mark)[-1:] == [v], 4)
        check(f"the slider dragged up: its number follows as it goes ({mid['says']}), the Pi's told when it's let go "
              f"of and not before ({kept_mid} then {m.setting('pointer_speed')}), and the board with it "
              f"({two.speeds(mark)[-1:]})",
              200 <= v <= 290 and v % 10 == 0 and mid["says"] == f"{mid['value']}%" and int(mid["value"]) > 150
              and kept_mid == "150" and came and got["says"] == f"{v}%")
        check("...let go of with the mouse: the keyboard isn't left on the slider", not got["focus"])
        await asyncio.sleep(4.5)                       # (the Pi's asked how it is a few times meanwhile)
        got = await pg.evaluate(LOOK)
        check(f"...it stays where it was put ({got['value']})", got["value"] == str(v) and got["says"] == f"{v}%"
              and got["state"]["speed"] == v)
        await pg.focus("#mouseSpeed")
        await pg.keyboard.press("ArrowLeft")
        came = await asyncio.to_thread(until, lambda: m.setting("pointer_speed") == str(v - 10), 4)
        got = await pg.evaluate(LOOK)
        check(f"the keyboard's arrows on the slider: a step each, sent as it's made ({got['value']}); the keyboard "
              f"stays on it", came and got["value"] == str(v - 10) and got["says"] == f"{v - 10}%" and got["focus"])
        await pg.keyboard.press("Enter")
        mark = two.mark()
        await pg.keyboard.press("ArrowLeft")
        came = await asyncio.to_thread(until, lambda: any(st_[1][0] < 0 for st_ in two.states(mark)), 3)
        got = await pg.evaluate(LOOK)
        check("...Enter: off the slider, and the arrows are the remote's again (the computer's pointer goes left)",
              came and not got["focus"] and got["value"] == str(v - 10))
        await asyncio.to_thread(web, cmd="settings", key="pointer_speed", value=40)
        ok = await wait(pg, f"{SPEED}.value === '40'")
        got = await pg.evaluate(LOOK)
        check(f"moved somewhere else (another page): this one's slider follows ({got['value']}, {got['says']})",
              ok and got["says"] == "40%")
        m.web_set_pointer_speed = lambda value, cmd: {"error": "Not now"}
        await slide(pg, 0.9)
        said = await wait(pg, "[...document.querySelectorAll('.toast')].some((t) => t.textContent.includes('Not now'))",
                          5)
        ok = await wait(pg, f"{SPEED}.value === '40'")
        del m.web_set_pointer_speed
        got = await pg.evaluate(LOOK)
        check(f"the Pi says no to it: said, and the slider's back where the Pi has it ({got['value']})",
              said and ok and got["says"] == "40%" and m.setting("pointer_speed") == "40")
        two.old = True
        ok = await wait(pg, "!document.querySelector('#mouseOld').hidden")
        got = await pg.evaluate(LOOK)
        check(f"a board with an older sketch on it: no slider, and what to put on it instead ({got['note']!r})",
              ok and got["card"] and not got["row"] and got["old"] and "esp32/pietato_mouse" in got["note"]
              and got["name"] == "ESP32 mouse")
        two.old = False
        ok = await wait(pg, "document.querySelector('#mouseOld').hidden")
        got = await pg.evaluate(LOOK)
        check("...the newer one put on it: the slider, without the page being loaded again",
              ok and got["row"] and not got["old"] and got["value"] == "40" and got["name"] == "Attic")
        await pg.set_viewport_size({"width": 390, "height": 844})
        await asyncio.sleep(0.5)
        await pg.locator("#mouseCard").scroll_into_view_if_needed()
        got = await pg.evaluate(LOOK)
        await pg.screenshot(path=S + "/page_mouse_phone.png")
        check(f"on a phone: the slider and its number fit across ({got['wide']} px of slider)",
              got["card"] and got["row"] and got["fits"] and got["wide"] >= 120)
        await asyncio.to_thread(on_loop, lambda: m.pilot_stop())
        ok = await wait(pg, f"{CARD}.hidden")
        await asyncio.to_thread(until, lambda: [r[0] for r in rows()] == ["Attic", "TV"], 4)
        await asyncio.to_thread(on_loop, lambda: m.sels.__setitem__(pi, 1))
        await asyncio.to_thread(tap, "a")
        tv = await wait(pg, "SCR.state && SCR.state.mouse && SCR.state.mouse.tv === true")
        got = await pg.evaluate(LOOK)
        check(f"let go of: no slider; a TV picked: none either, it has no pointer ({got['state']})",
              ok and tv and not got["card"])
        check(f"the page ran without an error of its own ({oops})", not oops)
        await b.close()


if async_playwright:
    asyncio.run(page_part())
else:
    print("(no browser for this Python: the web page in a browser is left to the other run)")
on_loop(lambda: m.pilot_stop())

done.set()
m.wake()
pc.close()
two.close()
check("the main loop never fell over", not errors)

if all(ok_all):
    print("ALL OK")
sys.exit(0 if all(ok_all) else 1)
