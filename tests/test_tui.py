"""The terminal UI (tui.py: Pietato's apps as text menus, in a terminal on the Pi), against a real media mode through
its own door (control.py). Its pieces first: text by how wide it is on the screen (Chinese characters two cells), cut
short and wrapped; a key's name; a line typed into, and where its next letter goes, drawn; which marks a screen can
draw (a console says what its typeface has) and what's written for those it can't; the nearest of a terminal's
colours to the accent; At start-up read from the settings file; a heading with its line across, and a bar; this
machine's numbers as they're read (from a folder made to look like /proc and /sys), the art, a graph. Then the whole
of it on a sheet of characters (its Grid): its first screen, this machine at a glance (the CPU
with its art under the numbers, memory, disks; the weather and your prices, which are media mode's; the network and
what's running; two columns, three in a very wide terminal, a page at a time in a narrow one) and the menu Enter
brings up over it, with no home screen in it; Music by folder (a song plays its folder from there, with the Pi in
the terminal still; in media mode, the usual way); Shuffle all, All songs, something looked for, and how long a song
is; Now playing and its keys, and its bars; Radio (your stations, Pietato's, a genre's, one looked for by name); the
Bot (set up or not, said to, its answer); System's bars, numbers and buttons (asked first); Settings (a choice,
words, a number, a button, and what's set elsewhere); a narrow terminal, a very wide one, and one too small; media
mode not answering, and back with a new key; leaving; F1, a controller's HOME. Then media mode's side: what only the
terminal UI may ask, never the web page (System, the bars, the weather and prices); At start-up's Terminal UI, which
makes it this Pietato's own (the home screen never come to: HOME, the web page, the switch to it as it's picked).
Then the thing itself in a pretend terminal (a pty): drawn as its sheet is, in the accent's colour, worked with keys
as a terminal sends them, made smaller, left with the terminal as it was; the Pi's own console (eight colours; and
here, no word of what its typeface has: ASCII) and a terminal with neither colours nor UTF-8; fbterm, a handheld's
terminal; --at-start. Last, setup.sh putting it in: the pietato command, and its start on the console as you're
signed in there, in fbterm too (run here, in sh and bash)."""
import os, sys, re, time, json, shutil, threading, struct, fcntl, termios, select, subprocess, wave, pty, signal
import codecs, unicodedata, socket, http.client, array, math, collections, types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
sys.path.insert(0, ROOT + "/pitato")
import tui as T

S = SP + "/t_tui"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Music/Albums/Deep")
os.makedirs(HOME + "/Music/.hidden")
os.makedirs(HOME + "/Pictures")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=5.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return cond()


def song(path):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 800)


for name in ("Night Drive.wav", "Sunday_Loop.wav", "10 Ten.wav", "2 Two.wav", "Albums/Low Tide.wav",
             "Albums/Deep/Paper.Planes.wav", "Albums/日本語の歌.wav", ".hidden/Secret.wav"):
    song(HOME + "/Music/" + name)
open(HOME + "/Music/notes.txt", "w").write("not a song")

# ---- its pieces ------------------------------------------------------------------------------------------------
check(f"how wide text is on the screen: a Chinese character two cells, an accent on a letter none of its own "
      f"({T.width('日本語')}, {T.width('e' + chr(0x301))}, {T.width('abc')})",
      T.width("日本語") == 6 and T.width("é") == 1 and T.width("abc") == 3 and T.wide("‍") == 0)
check(f"...cut short with dots, by cells ({T.clip('Night Drive', 8)!r}, {T.clip('日本語の歌', 7)!r}); what fits, as it is",
      T.clip("Night Drive", 8) == "Night D…" and T.clip("日本語の歌", 7) == "日本語…" and T.clip("abc", 3) == "abc"
      and T.clip("abc", 0) == "" and T.width(T.clip("日本語の歌", 6)) <= 6)
check(f"...a tab or a new line in a name: a space ({T.clean('a' + chr(9) + 'b' + chr(10) + 'c' + chr(27) + '[2J')!r})",
      T.clean("a\tb\nc\x1b[2J") == "a b c [2J")
w = T.wrap("The quick brown fox jumps over the lazy dog", 12)
long = T.wrap("a " + "x" * 30 + " b", 10)
check(f"...wrapped between words ({w}); a word wider than a line, broken where it must be ({long}); paragraphs kept",
      w == ["The quick", "brown fox", "jumps over", "the lazy dog"] and all(T.width(x) <= 10 for x in long)
      and "".join(long).replace(" ", "") == "a" + "x" * 30 + "b" and T.wrap("one\ntwo", 20) == ["one", "two"]
      and T.wrap("", 10) == [""])
check(f"a time ({T.clock(75)}, {T.clock(3725)}); a song's name from its file's ({T.title_of('/m/Sunday_Loop.wav')!r}), "
      f"as media mode has it; names in order, 2 before 10", T.clock(75) == "1:15" and T.clock(3725) == "1:02:05"
      and T.clock(None) == "0:00" and all(T.title_of(p) == g.title_of(p) for p in ("/m/Sunday_Loop.wav", "/m/a.b.c.mp3",
                                                                                 "/m/.mp3", "/m/x"))
      and sorted(["10 Ten", "2 Two", "a"], key=T.natural) == ["2 Two", "10 Ten", "a"])
try:
    odd = sorted(["10 Ten", "4²", "2 Two", "②", "²", "a", "x²"], key=T.natural)
except (ValueError, TypeError) as ex:
    odd = repr(ex)
check(f"...and a name with a raised 2 or a ringed 1 in it (Python calls them digits, and can't read them as "
      f"numbers) takes its place among the rest, the list not lost to it ({odd})",
      odd == ["2 Two", "4²", "10 Ten", "a", "x²", "²", "②"])
check("what it shares with the rest of Pietato is the same there: the door and its key, the settings file, At "
      "start-up's word, the kinds of song, how many play at once",
      T.CONTROL == ("127.0.0.1", g.CONTROL_PORT) and T.CONTROL_KEY == g.CONTROL_KEY and T.STATE_FILE == g.STATE_FILE
      and T.TERMINAL_UI == g.TERMINAL_UI and T.AUDIO_EXTS == g.AUDIO_EXTS and T.PLAY_MOST == 600)


class Cu:                                              # (curses' own names for keys, as it has them)
    KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_ENTER, KEY_BACKSPACE = 259, 258, 260, 261, 343, 263
    KEY_PPAGE, KEY_NPAGE, KEY_HOME, KEY_END, KEY_RESIZE, KEY_DC, KEY_BTAB = 339, 338, 262, 360, 410, 330, 353
    KEY_F1 = 265


names = T.key_names(Cu)
got = [T.key_of(k, names) for k in (259, 343, "\n", "\r", "\x7f", "\b", "\x1b", "\t", "\x03", "a", "é", "日", " ",
                                    "\x13", 999, "")]
check(f"a key's name ({got}): the arrows, Enter and Backspace however the terminal sends them, Ctrl+C a key like any "
      f"other (quit: asked first), a letter itself, another control key nothing",
      got == ["up", "enter", "enter", "enter", "back", "back", "esc", "tab", "quit", "a", "é", "日", " ", None, None,
              None])
ln = T.Line("helo", most=6)
for k in ("left", "l", "end", "!", "?", "home", "del"):
    ln.key(k)
check(f"a line typed into: letters go in where the cursor is, no more than it holds ({ln.text!r}, at {ln.at}); "
      f"an arrow up isn't its", ln.text == "ello!" and ln.at == 0 and not ln.key("up") and not ln.key("enter"))
font = {ord(ch) for ch in "─│┌┐└┘█…·’"}                 # (a console's typeface: lines, a block, and little else)
got = T.marks_for("UTF-8", font, True)
other, slave = pty.openpty()
nothing = os.open(os.devnull, os.O_RDONLY)
not_one = T.console_font(slave), T.console_font(nothing), T.console_font(-1)
os.close(other); os.close(slave); os.close(nothing)
check(f"the marks a screen can draw: all of them in a terminal that's in UTF-8 ({T.marks_for('UTF-8')['play']}); on "
      f"the Pi's own console, each one its typeface has and a plainer one for each it hasn't (one with lines and a "
      f"block, but no heavy line, note or pointer: {got['rule']} {got['on']} {got['play']} {got['sel']}); ASCII "
      f"alone on a console that won't say what it has, or where it isn't UTF-8",
      T.marks_for("UTF-8") == T.FINE and T.marks_for("utf8", None, False) == T.FINE
      and T.marks_for("UTF-8", None, True) == T.ASCII and T.marks_for("ANSI_X3.4-1968") == T.ASCII
      and T.marks_for("ANSI_X3.4-1968", font, True) == T.ASCII and set(T.ASCII) == set(T.FINE)
      and all(ord(ch) < 128 for v in T.ASCII.values() for ch in v)
      and (got["rule"], got["off"], got["on"], got["play"], got["sel"], got["ell"], got["tl"], got["vt"], got["sep"])
      == ("─", "─", "█", "*", ">", "…", "┌", "│", "  ·  ")
      and T.marks_for("UTF-8", {ord(ch) for ch in "─━♪›"}, True)["on"] == "━"
      and T.marks_for("UTF-8", {ord("─")}, True)["on"] == "#")
check(f"what a console's typeface has is asked of the console itself; anything that isn't one (a terminal over SSH, "
      f"a file, nothing at all) has none to say ({not_one})", not_one == (None, None, None))
said = "“Don’t stop…” she said — twice"
fine = T.width(said), T.clip(said, 40)
T.use_marks(T.ASCII)                                   # (as on a console that won't say what it has)
sheet = T.Grid(20, 1)
sheet.put(0, 0, "CPU", "plain", 20)
sheet.put(0, 20 - T.width("…") - 1, "…", "dim")        # (beside a name, at the right: where its last letter ends)
basic = T.width(said), T.clip(said, 40), T.clip(said, 9), T.wrap(said, 14), T.clean("a\u00a0b → c"), sheet.line(0)
kept = T.clean("日本語 é")
T.use_marks(got, font)                                 # (a console that has said: an ellipsis and a curly quote as
partly = T.clean(said), T.clean("♪ 20° → 日本")        #  they are, its typeface has them; the rest written plainly)
T.use_marks(T.ASCII, None, "ANSI_X3.4-1968")           # (a screen that isn't in UTF-8: nothing else gets to it)
only = T.clean("Café 日本語 – 20°"), T.width("日本語"), T.clip("日本語の歌 and more", 9)
T.use_marks(T.ASCII, None, "ISO-8859-1")
latin = T.clean("Café 日本 – 20°")
T.use_marks(T.FINE)
check(f"words from elsewhere (a song's name, what the Bot says), where the screen hasn't their marks: written with "
      f"ones it has, and measured as written, so what's cut and what's put at the right still fit ({basic}); "
      f"letters it may well have are left alone ({kept!r}); in a terminal that has them all, as they are ({fine})",
      fine == (30, said) and basic == (32, '"Don\'t stop..." she said - twice', '"Don\'t...',
                                       ['"Don\'t', 'stop..." she', 'said - twice'], "a b -> c",
                                       "CPU             ...") and kept == "日本語 é" and T.PLAIN == {}
      and not T.PLAIN.encoding and T.G == T.FINE)
check(f"...on a console that's said what its typeface has, only the marks it hasn't ({partly}); on a screen that "
      f"isn't in UTF-8, a ? for any other letter it can't show, so nothing else is ever sent to it ({only}; one in "
      f"Latin-1: {latin!r})", partly == ('"Don’t stop…" she said - twice', "* 20 -> 日本")
      and only == ("Caf? ??? - 20", 3, "?????...") and latin == "Café ?? - 20")
blue, gold, white = (0x60, 0xaa, 0xe4), (0xe6, 0xbe, 0x50), (0xe4, 0xe8, 0xee)
check(f"the accent, as a terminal has it: the nearest of 256 ({T.colour_256(blue)}, {T.colour_256(gold)}, a grey for "
      f"White: {T.colour_256(white)}), or of a console's eight (blue: cyan {T.colour_8(blue)}, gold: yellow "
      f"{T.colour_8(gold)}, red {T.colour_8((0xec, 0x64, 0x64))}, white {T.colour_8(white)})",
      T.colour_256(blue) == 74 and T.colour_256(gold) == 179 and T.colour_256(white) >= 232
      and T.colour_256((255, 0, 0)) == 196 and (T.colour_8(blue), T.colour_8(gold), T.colour_8((0xec, 0x64, 0x64)),
                                                T.colour_8(white), T.colour_8((0x6e, 0xc8, 0x78)),
                                                T.colour_8((0xa0, 0x82, 0xe6))) == (6, 3, 1, 7, 2, 4))
state = S + "/state.json"
said = []
for text in ('{"settings": {"start": "Terminal UI"}}', '{"settings": {"start": "Terminal"}}', '{"settings": {}}', "{",
             '{"settings": []}', None):
    if text is None:
        os.remove(state)
    else:
        open(state, "w").write(text)
    said.append(T.starts_here(state))
check(f"At start-up, read from the settings file: Terminal UI, and nothing else, starts it ({said})",
      said == [True, False, False, False, False, False])
gr = T.Grid(20, 3)
gr.put(0, 0, "日本語 ab", "accent")
gr.put(1, 2, "abc", "sel", 6)
gr.put(2, 15, "too long for it", "dim")
gr.put(5, 0, "off it")
check(f"its sheet of characters: written where it's put, a wide character over two cells, a bar padded out, cut at "
      f"the edge ({gr.text()!r})", gr.line(0) == "日本語 ab" and gr.find("ab") == (7, 0) and gr.style("語") == "accent"
      and gr.styles[1][2:8] == ["sel"] * 6 and gr.styles[1][8] == "plain" and gr.line(2).endswith("too…")
      and gr.size() == (20, 3))

check(f"a few numbers, in a few characters: how much ({T.size_of(432013312)}, {T.size_of(126915751936)}, "
      f"{T.size_of(999)}), how long ({T.lasted(184440)}, {T.lasted(11040)}, {T.lasted(300)})",
      (T.size_of(432013312), T.size_of(126915751936), T.size_of(999), T.size_of(0), T.size_of(3972844748))
      == ("412M", "118G", "999B", "0B", "3.7G")
      and (T.lasted(184440), T.lasted(11040), T.lasted(300), T.lasted(None)) == ("2d 3h", "3h 4m", "5m", "0m"))
gr = T.Grid(40, 5)
T.rule(gr, 0, 0, 40, "Music", "12 songs")
T.rule(gr, 1, 2, 20, "System")
T.segs(gr, 2, 0, 40, T.bar_line("cpu", 4, 25.0, 30, " 25%"))
T.segs(gr, 3, 0, 40, T.bar_line("disk", 4, 95.0, 30, " 95%"))
T.segs(gr, 4, 0, 30, T.ends("Radio Paradise", "plain", "eclectic mix", 30))
check(f"a heading: its name, a line across, and what's said at the end of it ({gr.line(0)!r}); a bar: what it's of, "
      f"as much of its line heavy as it's full, and the number ({gr.line(2)!r}), red once it's nearly all of it; a "
      f"name with something beside it, at the two ends of a line ({gr.line(4)!r})",
      gr.line(0) == "Music " + "─" * 25 + " 12 songs" and gr.styles[0][0] == "title" and gr.styles[0][6] == "dim"
      and gr.style("12 songs") == "dim" and gr.line(1) == "  System " + "─" * 13
      and gr.line(2) == "cpu  " + "━" * 5 + "─" * 15 + "  25%" and gr.styles[2][0] == "dim"
      and gr.styles[2][5] == "chart" and gr.styles[2][10] == "dim" and gr.line(3).count("━") == 19
      and gr.styles[3][5] == "warn" and gr.line(4) == "Radio Paradise    eclectic mix" and gr.styles[4][29] == "dim"
      and T.bar_parts(0, 8) == ("", "─" * 8) and T.bar_parts(250, 8) == ("━" * 8, ""))
gr = T.Grid(20, 3)
ln = T.Line("abc")
ln.draw(gr, 0, 2, 12)
ln.key("left")
ln.draw(gr, 1, 2, 16, "Name: ")
T.Line("x" * 30).draw(gr, 2, 2, 12)
check(f"a line being typed, drawn: where its next letter goes is drawn too, a line under it ({gr.line(0)!r}) or the "
      f"letter it's on, lit ({gr.cells[1][10]!r}: {gr.styles[1][10]}); longer than its room: the end of it, that "
      f"place in sight ({gr.line(2)!r})", gr.line(0) == "  > abc_" and gr.styles[0][2] == "mark"
      and gr.styles[0][4] == "bold" and (gr.cells[0][7], gr.styles[0][7]) == ("_", "mark")
      and gr.line(1) == "  Name: abc" and gr.styles[1][2] == "mark" and gr.styles[1][9] == "bold"
      and (gr.cells[1][10], gr.styles[1][10]) == ("c", "sel") and gr.line(2) == "  > " + "x" * 9 + "_")
halves = T.marks_for("UTF-8", {ord(ch) for ch in "█▄▀"}, True)
check(f"Now playing's bars have marks of their own: a cell from empty to full, in eighths ({T.FINE['levels']!r}), and "
      f"a peak's ({T.FINE['cap']}); on a console, each eighth its typeface has and the nearest of a half and a whole "
      f"block for the rest ({got['levels']!r} with a whole block alone, {halves['levels']!r} with a half too); in "
      f"ASCII, {T.ASCII['levels']!r}", len(T.FINE["levels"]) == len(T.ASCII["levels"]) == 9
      and T.FINE["levels"][0] == T.ASCII["levels"][0] == " " and (got["levels"], got["cap"]) == ("   --=███", "-")
      and (halves["levels"], halves["cap"]) == ("   ▄▄▄███", "▀")
      and all(ord(ch) < 128 for ch in T.ASCII["levels"] + T.ASCII["cap"]))
at = [50.0]
bars = T.Bars(None, clock=lambda: at[0])
still = [list(v) for v in bars.step(4, at[0])], bars.moving(at[0])
bars.look, bars.look_at = (1.0,) * 32, at[0]


def on(n=1, bars_n=4, playing=True):
    """The bars n frames on (25 a second): how high the first is, and its peak."""
    for _ in range(n):
        at[0] += 0.04
        h, peak = bars.step(bars_n, at[0], playing)
    return round(h[0], 4), round(peak[0], 4)


rose = on(), on()
bars.look = (0.0,) * 32
falls = on(), on(7), bars.moving(at[0])
drops = on(8)
over = on(100), bars.moving(at[0])
bars.look, bars.look_at = (1.0,) * 32, at[0]
up = on(3)
bars.look_at = at[0]
paused = on(1, playing=False)
bars.look_at = at[0] - T.BARS_OLD - 0.1
stale = on(1)
wider = [len(v) for v in bars.step(7, at[0])]
check(f"the bars a frame on: each goes most of the way up to what's heard at once ({rose}), and falls back a little "
      f"a frame when it's quieter ({falls[0]}), its peak hanging where it got to a moment ({falls[1]}), then "
      f"dropping after it ({drops}) till they're all down and there's nothing more to draw ({over}); paused, or "
      f"with nothing heard lately, they fall whatever was heard last ({up}, {paused}, {stale})",
      still == ([[0.0] * 4, [0.0] * 4], False) and rose == ((0.55, 0.55), (0.7975, 0.7975))
      and falls == ((0.7018, 0.7975), (0.2868, 0.7975), True) and drops[0] < drops[1] < 0.7975
      and over == ((0.0, 0.0), False) and up[0] > 0.9 and paused[0] == round(up[0] * 0.88, 4) and stale[0] < paused[0]
      and wider == [7, 7])
check(f"a look's bars, as fewer of them: each the mean of the ones it takes in ({T.spread((0, 1, 2, 3), 2)}, "
      f"{len(T.spread((1.0,) * 32, 25))} of 32); as many: as they are",
      T.spread((0, 1, 2, 3), 2) == [0.5, 2.5] and T.spread((1.0,) * 32, 25) == [1.0] * 25
      and T.spread(tuple(range(32)), 32) == list(range(32)) and T.spread((0.2, 0.8), 4) == [0.2, 0.2, 0.8, 0.8])
# ---- media mode, for it to ask ---------------------------------------------------------------------------------
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.GROUP_LOG = S + "/gpigroup.json"; g.FRIEND_LOG = S + "/friend.json"; g.FRIEND_PICS = S + "/bot-pictures"
g.ASSIST_FILE = S + "/assist.json"; g.PADS_FILE = S + "/pads.json"; g.JELLYFIN_FILE = S + "/jellyfin.json"
g.SHRINK_FILE = S + "/shrink.json"; g.COMPUTERS_FILE = S + "/computers.json"
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for k in ("files", "dirs"):
        if t.get(k):
            t[k] = [f.replace("/home/*", S + "/home/*") for f in t[k]]
import gk_static; gk_static.use_home(g, HOME)
open(HOME + "/radio.txt", "w").write("Den Radio | http://10.0.0.9:8000/den\n")
REAL_RUN = subprocess.run
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
spawned = []


class Proc:
    def __init__(self):
        self.stdin = open(os.devnull, "w")
        self.stdout, self.stderr = iter(()), iter(())
        self.returncode, self.args = None, []

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = 0
        return 0

    def kill(self):
        self.returncode = -9


def spawn(self, args, target):
    self.started = time.monotonic()
    self.proc = Proc()
    spawned.append(target)


g.PlayerScreen.spawn = spawn
asked = []


class Ollama(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        self.reply(200, {"models": [{"name": "llama3.2:3b"}]} if self.path == "/api/tags" else {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        if self.path == "/api/show":
            return self.reply(200, {"capabilities": ["completion"]})
        asked.append(body)
        time.sleep(0.3)
        return self.reply(200, {"response": "It's a lovely mild day out there."})


ol = ThreadingHTTPServer(("127.0.0.1", 0), Ollama)
threading.Thread(target=ol.serve_forever, daemon=True).start()


class FB:
    w, h = 640, 480
    last = None
    def show(self, img): FB.last = img.copy()
    def show_part(self, img, box): FB.last = img.copy()
    def invalidate(self): pass
    def close(self): pass


class UI:
    wrote = []                                         # (the keys the main loop types into the terminal)
    def write(self, *a): UI.wrote.append(a)
    def syn(self): pass


open(g.STATE_FILE, "w").write(json.dumps({"settings": {"start": g.TERMINAL_UI, "name": "Den"}}))
m = g.Media()
m.load_fonts()
g.list_devices = lambda: []
KEY = S + "/control-key"
open(KEY, "w").write("k" * 32)
control = g.Control()
server = g.serve_control(m, control, port=0, key="k" * 32)
done = threading.Event()
threading.Thread(target=lambda: g.run(UI(), m, control, stop=done.is_set), daemon=True).start()
PORT = server.server_address[1]


def on_loop(job, *args, **more):
    """job(*args, **more) done by media mode's own loop, as everything of its is on a Pi. (Done from here, it would
    cut into what the loop's doing: its screen let go of in the middle of a picture.) What it gave back."""
    out = []

    def go():
        try:
            out.append((job(*args, **more), None))
        except Exception as ex:
            out.append((None, ex))
    m.soon(go)
    os.write(control.w, b".")                          # (the loop's woken, and does it at its next tick: now)
    assert until(lambda: out, 20), "media mode's loop is gone"
    if out[0][1] is not None:
        raise out[0][1]
    return out[0][0]


import pitato.screens.termui as TU                     # (media mode's side of the terminal UI)


class PretendEar:
    """An ear (ear.py's: FFmpeg hearing the song again) that hears what it's told to, for the terminal UI's bars."""
    made = []
    hears = None                                       # what each of them hears: a look (32 bars), or None

    def __init__(self, src, where):
        self.src, self.where, self.closed = src, where, False
        PretendEar.made.append(self)

    def levels(self, place):
        return PretendEar.hears

    def close(self):
        self.closed = True


TU.Ear = PretendEar
REAL_CONSOLE = TU.console_unit, TU.console_again       # (the console's never signed in again for real here: what
CONSOLE_AGAIN = []                                     #  would have been, kept)
TU.console_unit = lambda: "getty@tty1.service"
TU.console_again = lambda unit: CONSOLE_AGAIN.append(unit) or True
LENGTHS = S + "/lengths.json"                          # (media mode's settings file, as the terminal UI reads it:
                                                       #  none till one's put here, so what it shows doesn't turn
                                                       #  on how far media mode's got with measuring the songs)


class PretendMachine:
    """This machine's numbers, made up and always the same (tui.py's Machine reads the real ones: that's looked at on
    its own, further on), for the first screen."""

    def __init__(self, cores=4, battery=None, gpu=False, wifi=True):
        self.host, self.os, self.kernel, self.model = "pretend", "Pretend OS 12", "6.1.0-test", "Pretend Pi Model B"
        self.total, self.cores = 23.0, ([31.0, 12.0, 44.0, 96.0] * 8)[:cores]
        self.hist = collections.deque([10.0 * (k % 10) for k in range(300)], maxlen=300)
        self.load, self.freq, self.temp, self.up = (0.42, 0.31, 0.27), 1.0, 48.3, 184440.0
        self.mem = (446 << 20, 198 << 20, 100 << 20, 12 << 20)
        self.disks = [("/", 21 << 30, 118 << 30, 19.0), ("/boot/firmware", 68 << 20, 510 << 20, 13.0)]
        self.io = (0.0, 12288.0)
        self.ifaces = [("wlan0", "10.0.0.24", 18200.0, 2100.0, -52.0)] if wifi else []
        self.rx, self.tx = 18200.0, 2100.0
        self.hist_rx = collections.deque([1000.0 * (k % 8) for k in range(300)], maxlen=300)
        self.hist_tx = collections.deque([100.0 * (k % 5) for k in range(300)], maxlen=300)
        said = ["python3 /usr/local/bin/pitato.py", "mplayer -slave -quiet -idle", "python3 tui.py", "-bash",
                "sshd: sam@pts/0", "cron -f", "agetty tty1", "bluetoothd"]
        self.said = {600 + 17 * k: text for k, text in enumerate(said)}
        self.procs = [(pid, self.said[pid].split()[0], 14.0 - 2 * k, (60 - 3 * k) << 20, 0 if k % 3 else 1000, "1")
                      for k, pid in enumerate(self.said)]
        self.procs[-1] = self.procs[-1][:3] + (300 << 20,) + self.procs[-1][4:]   # (the last: the most memory)
        self.battery = battery
        self.feeds = {}
        if gpu:
            self.feeds["gpu"] = types.SimpleNamespace(error=None, data=[
                {"i": "0", "name": "RTX 4070", "util": 37.0, "mu": 3100.0, "mt": 12282.0, "temp": 61.0, "pw": 118.0,
                 "pl": 200.0}])
        self.looked, self.begun = [], 0                # (each look at it: with what's running, or without)

    def start(self):
        self.begun += 1

    def sample(self, procs=True):
        self.looked.append(procs)

    def user(self, uid):
        return "root" if uid == 0 else "sam"

    def cmd(self, pid, start, comm):
        return self.said.get(pid, f"[{comm}]")


def new_app(cols=80, rows=24, **more):
    more.setdefault("machine", PretendMachine())
    return T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(cols, rows), HOME, state_file=LENGTHS, **more)


def settle(a, secs=5.0):
    """Its answers in, and it drawn."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        a.tick()
        if not a.jobs.out():
            break
        time.sleep(0.01)
    a.tick()
    a.draw()
    return a.c


def press(a, *keys):
    for k in keys:
        a.key(k)
        settle(a)
    return a.c


def hush(a):
    """What was said on the last line, gone (as it goes by itself after a few seconds): what the keys do, again."""
    a.note = ("", 0.0, "plain")
    a.ask_state()
    return settle(a)


def keep(name, c):
    """A screen kept, to look at."""
    json.dump({"cells": c.cells, "styles": c.styles}, open(f"{S}/{name}.json", "w"))


def rows_of(c, top=2, bottom=None):
    """What an app shows, line by line: [(its words, how the first of them is drawn)], blank lines left out. The mark
    beside a row (it's the one you're on, or the one that's playing) isn't one of its words."""
    out = []
    for y in range(top, c.size()[1] - 2 if bottom is None else bottom):
        x = next((x for x, ch in enumerate(c.cells[y]) if ch.strip()), None)
        if x is None:
            continue
        if x == 2 and c.cells[y][x] in "›♪":
            x = 4
        out.append((" ".join("".join(c.cells[y][x:]).split()), c.styles[y][x]))
    return out


def marked(c, mark="♪"):
    """The rows with a mark beside them (the one that's playing; "›": the one you're on): [its words]."""
    return [" ".join("".join(c.cells[y][4:]).split()) for y in range(2, c.size()[1] - 2) if c.cells[y][2] == mark]


def spans(cols, n):
    """Where the first screen's columns are, n of them, in a terminal that wide: [(from, up to)]."""
    widths = [(cols - 3 * (n - 1)) // n] * n
    if cols < T.WIDE and n == 2:
        widths[1] = min(cols - 3 - 28, max(44, int(cols * 0.55)))
        widths[0] = cols - 3 - widths[1]
    return [(sum(widths[:k]) + 3 * k, cols if k == n - 1 else sum(widths[:k + 1]) + 3 * k) for k in range(n)]


def panels(c, n=None):
    """The first screen's panels, as drawn: {its heading: (what's said at the end of its line, [its lines])}, a
    column after another (n of them: three in a very wide terminal, two in one 70 across or more, else one)."""
    cols, rows = c.size()
    n = n or (3 if cols >= T.THREE_COLS else 2 if cols >= T.TWO_COLS else 1)
    out = {}
    for x0, x1 in spans(cols, n):
        name = None
        for y in range(2, rows - 1):
            text = "".join(c.cells[y][x0:x1]).rstrip()
            head = re.fullmatch(r"([A-Z][A-Za-z]+) ─+(?: (.+))?", text) if c.styles[y][x0] == "title" else None
            if head:                                   # (a heading: white and bold, with its line across)
                name = head.group(1)
                out[name] = (" ".join((head.group(2) or "").split()), [])
            elif name is not None and (text or (out[name][1] and y < rows - 2)):
                out[name][1].append(" ".join(text.split()))
        for lines in (v[1] for v in out.values()):
            while lines and not lines[-1]:
                lines.pop()
    return out


def menu_of(c):
    """The menu, as drawn: where its box is (left, top, right, bottom), its rows' words, the one it's on, and its
    last line; None if it isn't up."""
    cols, rows = c.size()
    y0 = next((y for y in range(rows) if "┌" in c.cells[y]), None)
    if y0 is None:
        return None
    x0, x1 = c.cells[y0].index("┌"), c.cells[y0].index("┐")
    y1 = next(y for y in range(y0 + 1, rows) if c.cells[y][x0] == "└")
    inside = [" ".join("".join(c.cells[y][x0 + 1:x1]).split()) for y in range(y0 + 1, y1)]
    return {"box": (x0, y0, x1, y1), "top": "".join(c.cells[y0][x0:x1 + 1]),
            "rows": [it[2:] if it.startswith("› ") else it for it in inside if it],
            "on": [it[2:] for it in inside if it.startswith("› ")], "foot": "".join(c.cells[y1][x0:x1 + 1]),
            "sides": all(c.cells[y][x0] == "│" and c.cells[y][x1] == "│" for y in range(y0 + 1, y1))}


def deaf(a):
    """An app whose bars aren't listened for (the looks they're drawn from are made here, by hand): it thinks they
    are."""
    a.bars.want = lambda on: setattr(a.bars, "wanted", bool(on) and not a.bars.none)
    return a


def to(a, name):
    """An app opened, as its keys do it: back out to the first screen, Enter for the menu, the arrows to it, Enter."""
    while a.view != "home" or a.menu is not None or a.asking is not None:
        press(a, "esc")
    press(a, "enter")
    want = [x[0] if x else None for x in T.APPS].index(name)
    while a.menu != want:
        press(a, "down" if a.menu < want else "up")
    press(a, "enter")
    return hush(a)


# ---- how wide words are: the quick way for plain letters says what the long way does ---------------------------------
def slow_width(text, table):
    """How wide text is, a character at a time (what width() is for words that aren't plain ASCII)."""
    out = 0
    for ch in text.translate(table):
        if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
            continue
        out += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return out


def slow_clean(text, table):
    return "".join(" " if unicodedata.category(ch) in ("Cc", "Cs", "Zl", "Zp") else ch for ch in text.translate(table))


WORDS = ["", "plain words", "tab\there", "two\nlines", "bell\x07 and del\x7f", "esc\x1b[31m", "caf\u00e9", "cafe\u0301",
         "\u65e5\u672c\u8a9e", "a\u200bb", "\u2026 \u2018x\u2019 \u2014 \u2192", "\u266a song \u00b0", "x\u00a0y",
         "\u2588\u2591 12%", "~`!@#$%^&*()_+-=[]{}|;':,./<>?", " " * 40, "\x00", "\ud83c\udfb5".encode(
             "utf-16", "surrogatepass").decode("utf-16"), "line\u2028sep", "\ud800"]
same = {}
for marks, name in ((T.FINE, "fine"), (T.ASCII, "ascii")):
    T.use_marks(marks)
    table = dict(T.PLAIN)
    same[name] = [w for w in WORDS if T.width(w) != slow_width(w, table) or T.clean(w) != slow_clean(w, table)
                  or T.plain(w) != w.translate(table)]
    same[name] += [w for w in WORDS for room in (0, 1, 3, 7, 60)
                   if T.width(T.clip(T.clean(w), room)) > room or (T.width(T.clean(w)) <= room
                                                                  and T.clip(T.clean(w), room) != T.clean(w))]
T.use_marks(T.FINE)
check(f"how wide words are on the screen: plain letters are counted the quick way (the first screen draws itself "
      f"again every second), and it says what counting a character at a time does, for {len(WORDS)} kinds of "
      f"words (a tab, an escape, an accent on its own, Japanese, a note, a no-break space...) with the screen's "
      f"own marks and with plain ones; cut to fit, none is wider than its room ({same})",
      same == {"fine": [], "ascii": []} and T.width("plain words") == 11 and T.width("\u65e5\u672c\u8a9e") == 6
      and T.width("cafe\u0301") == 4 and T.clean("tab\there") == "tab here" and T.clean("esc\x1b[31m") == "esc [31m")


# ---- this machine's numbers, as they're read: from a folder made to look like /proc and /sys -------------------------
ROOTED = S + "/machine"


def put(path, text):
    os.makedirs(os.path.dirname(ROOTED + path), exist_ok=True)
    with open(ROOTED + path, "w") as f:
        f.write(text)


def stat_of(busy, idle):
    """/proc/stat for two cores: the ticks each has been busy, and idle."""
    return "\n".join([f"cpu  {sum(busy)} 0 0 {sum(idle)} 0 0 0 0 0 0"] + [
        f"cpu{k} {b} 0 0 {i} 0 0 0 0 0 0" for k, (b, i) in enumerate(zip(busy, idle))]) + "\nintr 12345\n"


def proc_of(pid, comm, ticks, pages, said):
    put(f"/proc/{pid}/stat", f"{pid} ({comm}) S 1 {pid} {pid} 0 -1 4194560 100 0 0 0 {ticks} 0 0 0 20 0 1 0 777 "
                             f"100000 {pages} 18446744073709551615\n")
    put(f"/proc/{pid}/cmdline", said)


put("/etc/os-release", 'NAME="Pretend"\nPRETTY_NAME="Pretend OS 12"\n')
put("/proc/device-tree/model", "Pretend Pi Model B\x00")
put("/proc/stat", stat_of([100, 300], [900, 700]))
put("/proc/meminfo", "MemTotal:  456704 kB\nMemFree:  100000 kB\nMemAvailable:  253952 kB\nSwapTotal:  102400 kB\n"
                     "SwapFree:  90112 kB\n")
put("/proc/loadavg", "0.42 0.31 0.27 1/123 4567\n")
put("/proc/uptime", "184440.12 700000.00\n")
put("/proc/mounts", f"/dev/pretend1 {S} ext4 rw 0 0\nproc /proc proc rw 0 0\n/dev/pretend2 /snap/core ext4 ro 0 0\n"
                    f"/dev/pretend1 {S}/again ext4 rw 0 0\ntmpfs /run tmpfs rw 0 0\n")
put("/proc/net/dev", "Inter-|   Receive  |  Transmit\n face |bytes packets|bytes packets\n"
                     "    lo: 500 0 0 0 0 0 0 0 500 0 0 0 0 0 0 0\n wlan0: 10000 0 0 0 0 0 0 0 2000 0 0 0 0 0 0 0\n"
                     "  eth9: 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n veth1: 9 0 0 0 0 0 0 0 9 0 0 0 0 0 0 0\n")
put("/sys/class/net/wlan0/operstate", "up\n")
put("/sys/class/net/eth9/operstate", "down\n")
put("/sys/class/net/veth1/operstate", "up\n")
put("/proc/net/wireless", "Inter-| sta-|   Quality        |   Discarded packets\n"
                          " face | tus | link level noise |  nwid\n wlan0: 0000   58.  -52.  -256        0\n")
put("/proc/diskstats", " 179 0 mmcblk0 10 0 2000 0 5 0 4000 0 0 0 0\n 179 1 mmcblk0p1 1 0 99 0 1 0 99 0 0 0 0\n"
                       "   7 0 loop0 1 0 50 0 0 0 50 0 0 0 0\n")
for disk in ("mmcblk0", "loop0"):
    os.makedirs(f"{ROOTED}/sys/block/{disk}")
put("/sys/class/thermal/thermal_zone0/type", "cpu-thermal\n")
put("/sys/class/thermal/thermal_zone0/temp", "48312\n")
put("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq", "1000000\n")
put("/sys/devices/system/cpu/cpu1/cpufreq/scaling_cur_freq", "1400000\n")
put("/sys/class/power_supply/BAT0/type", "Battery\n")
put("/sys/class/power_supply/BAT0/capacity", "84\n")
put("/sys/class/power_supply/BAT0/status", "Charging\n")
put("/sys/class/power_supply/a-pad/type", "Battery\n")   # (a controller's battery: not this machine's own)
put("/sys/class/power_supply/a-pad/scope", "Device\n")
put("/sys/class/power_supply/a-pad/capacity", "20\n")
proc_of(600, "python3", 200, 15360, "python3\0/usr/local/bin/pitato.py\0")
proc_of(617, "kworker/0:1", 10, 0, "")
os.makedirs(ROOTED + "/proc/self-ish")                 # (not a number: not a program)
ticking = [50.0]
disk_of = types.SimpleNamespace(f_blocks=1000, f_frsize=4096, f_bfree=600, f_bavail=500)
mc = T.Machine(root=ROOTED, statvfs=lambda mnt: disk_of, addr=lambda name: "10.0.0.24" if name == "wlan0" else "",
               clock=lambda: ticking[0])
is_it = mc.os, mc.model, mc.temp_path.replace(ROOTED, ""), len(mc.freq_paths)
mc.sample()
quiet = mc.total, mc.rx, mc.io, [round(p[2], 1) for p in mc.procs]
put("/proc/stat", stat_of([150, 300], [950, 800]))
put("/proc/net/dev", open(ROOTED + "/proc/net/dev").read().replace("wlan0: 10000", "wlan0: 12000")
    .replace("2000 0 0 0 0 0 0 0\n  eth9", "2500 0 0 0 0 0 0 0\n  eth9"))
put("/proc/diskstats", open(ROOTED + "/proc/diskstats").read().replace("mmcblk0 10 0 2000", "mmcblk0 10 0 2100"))
proc_of(600, "python3", 300, 15360, "python3\0/usr/local/bin/pitato.py\0")
ticking[0] += 2.0
mc.sample()
hz, page = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")
owner = g.pwd.getpwuid(os.stat(ROOTED + "/proc/600").st_uid).pw_name if hasattr(g, "pwd") else None
import pwd
owner = pwd.getpwuid(os.stat(ROOTED + "/proc/600").st_uid).pw_name
check(f"this machine's numbers, read from /proc and /sys (a folder made to look like them here): "
      f"what it is ({is_it[:2]}), where its heat's read ({is_it[2]!r}); nothing's happened at the first look "
      f"({quiet})", is_it == ("Pretend OS 12", "Pretend Pi Model B", "/sys/class/thermal/thermal_zone0/temp", 2)
      and quiet == (0.0, 0.0, (0.0, 0.0), [0.0, 0.0]) and mc.kernel == os.uname().release)
check(f"...and at the next, what has since: how busy the CPU's been, all of it and each core ({mc.total}, "
      f"{mc.cores}), kept for its graph ({list(mc.hist)}); its load, speed and heat ({mc.load}, {mc.freq} GHz, "
      f"{mc.temp}); memory and swap in bytes ({mc.mem}); how long it's been up ({mc.up})",
      mc.total == 25.0 and mc.cores == [50.0, 0.0] and list(mc.hist) == [0.0, 25.0]
      and mc.load == (0.42, 0.31, 0.27) and mc.freq == 1.2 and abs(mc.temp - 48.312) < 1e-9
      and mc.mem == (456704 * 1024, (456704 - 253952) * 1024, 102400 * 1024, (102400 - 90112) * 1024)
      and mc.up == 184440.12)
check(f"...the networks that are up, real ones only, with what came in and went out a second ({mc.ifaces}; in all "
      f"{mc.rx}, {mc.tx}); the disks that are yours to fill, each once ({mc.disks}), and how hard they're worked "
      f"({mc.io}); a handheld's own battery, not a controller's ({mc.battery})",
      mc.ifaces == [("wlan0", "10.0.0.24", 1000.0, 250.0, -52.0)] and (mc.rx, mc.tx) == (1000.0, 250.0)
      and list(mc.hist_rx) == [0.0, 1000.0] and len(mc.disks) == 1 and mc.disks[0][:3] == (S, 400 * 4096, 4096000)
      and abs(mc.disks[0][3] - 400 / 9) < 1e-9 and mc.io == (25600.0, 0.0) and mc.battery == (84, "charging"))
rows = sorted(mc.procs)
check(f"...and what's running ({rows}): how much of a core each has had since the last look, its memory, whose it "
      f"is and what it was started as ({mc.user(rows[0][4])}: {mc.cmd(600, '777', 'python3')!r}; one that doesn't "
      f"say, by its own name: {mc.cmd(617, '777', 'kworker/0:1')!r})", [r[:2] for r in rows] == [
          (600, "python3"), (617, "kworker/0:1")] and abs(rows[0][2] - 100 / hz / 2.0 * 100) < 1e-6
      and rows[1][2] == 0.0 and rows[0][3] == 15360 * page and rows[0][5] == "777" and mc.user(rows[0][4]) == owner
      and mc.cmd(600, "777", "python3") == "python3 /usr/local/bin/pitato.py"
      and mc.cmd(617, "777", "kworker/0:1") == "[kworker/0:1]" and mc.user(4000000000) == "4000000000")
proc_of(600, "python3", 400, 15360, "python3\0/usr/local/bin/pitato.py\0")
ticking[0] += 1.0
mc.sample(procs=False)
unread = [round(r[2], 3) for r in sorted(mc.procs)]
ticking[0] += 1.0
mc.sample()
feeds = []
mc.start(which=lambda name: feeds.append(name) or "/usr/bin/" + name)
real_one = T.Machine(clock=lambda: ticking[0])
real_one.sample()
check(f"...what's running isn't read while nobody's looking at it (every one of them is, each time: {unread}), and "
      f"when it is again, it's over all that while ({[round(r[2], 3) for r in sorted(mc.procs)]}); the programs "
      f"asked now and then (a Pi's power, an NVIDIA card) aren't looked for under a pretend folder ({feeds}). And "
      f"the real ones, here: read without a word ({real_one.os!r}, {len(real_one.cores)} cores, "
      f"{T.size_of(real_one.mem[0])}, {len(real_one.procs)} running)",
      unread == [round(100 / hz / 2.0 * 100, 3), 0.0]
      and abs(sorted(mc.procs)[0][2] - 100 / hz / 2.0 * 100) < 1e-6 and feeds == [] and mc.feeds == {}
      and len(real_one.cores) >= 1 and real_one.mem[0] > 0 and len(real_one.procs) >= 1 and real_one.up > 0)
put("/proc/stat", stat_of([100, 300], [900, 700]))    # (as it was: nothing more happens there)
put("/proc/net/dev", open(ROOTED + "/proc/net/dev").read().replace("wlan0: 12000", "wlan0: 10000"))
arts = {}
for name, kind in T.ARTS:
    one = kind()
    one.advance(0.3, 40.0)
    rows = one.render(34, 11)
    one.advance(0.3, 40.0)
    again = one.render(34, 11)
    small_one = kind().render(20, 3)
    arts[name] = (len(rows), {len(r) for r in rows}, sum(ch != " " for r in rows for ch in r), rows != again,
                  len(small_one), {len(r) for r in small_one})
T.use_marks(T.ASCII)
plain_face = T.Face().render(40, 20)
T.use_marks(T.FINE)
hashes = max(plain_face, key=lambda r: r.count("#")).strip()[:12]
check(f"the art under the CPU's numbers ({[n for n, _ in T.ARTS]}): each fills the room it's given, to the cell "
      f"({ {n: v[:3] for n, v in arts.items()} }), moves on from one frame to the next, and fits a room as small "
      f"as there is; the face in #s where the screen has no blocks ({hashes!r}...)",
      list(arts) == ["donut", "cube", "fire", "face"]
      and all(v[0] == 11 and v[1] == {34} and v[2] > 15 and v[4] == 3 and v[5] == {20} for v in arts.values())
      and all(arts[n][3] for n in ("donut", "cube", "fire"))
      and sum(r.count("#") for r in plain_face) > 60 and not any(ch in "".join(plain_face) for ch in "▀▄█")
      and set("".join(T.Face().render(34, 11))) <= set(" ▀▄█" + "".join(sum(T.Face.SAY.values(), []))))
g_vals = [0, 1, 2, 3, 4, 5, 6, 7, 8]
check(f"a graph of some numbers, in the blocks a bar's drawn with ({T.chart(g_vals, 9, 1)[0]!r}; two rows of it: "
      f"{T.chart(g_vals, 9, 2)}), the newest at the right, short ones at the right of their room "
      f"({T.chart([4, 8], 5, 1, vmax=8)[0]!r}); the least of them a sliver, where that's asked for "
      f"({T.chart([0, 8], 2, 1, floor=True)[0]!r}); many made fewer, each the mean of those it stands for "
      f"({T.resample([1, 3, 5, 7], 2)}); a price in as many figures as it wants ({T.price_of(91250.4)}, "
      f"{T.price_of(681.239)}, {T.price_of(0.1532)}, {T.price_of(0.0000213)})",
      T.chart(g_vals, 9, 1)[0] == " ▁▂▃▄▅▆▇█" and T.chart(g_vals, 9, 2) == ["     ▂▄▆█", " ▂▄▆█████"]
      and T.chart([4, 8], 5, 1, vmax=8)[0] == "   ▄█" and T.chart([0, 8], 2, 1, floor=True)[0] == "▁█"
      and T.chart([], 3, 1) == ["   "] and T.chart([1], 0, 1) == [] and T.resample([1, 3, 5, 7], 2) == [2.0, 6.0]
      and T.resample([1, 2], 5) == [1, 2] and (T.price_of(91250.4), T.price_of(681.239), T.price_of(0.1532),
                                               T.price_of(0.0000213)) == ("91,250", "681.24", "0.1532", "0.000021"))

# ---- the whole of it: the first screen (this machine at a glance), and the menu ------------------------------------
import pitato.weather as WX
FETCHED = []                                           # (Finance's fetching: started and stopped, never done here)



def fetching(on):
    FETCHED.append("start" if on else "stop")
    m.stocks.running = m.crypto.running = on


m.fin_start, m.fin_stop = (lambda: fetching(True)), (lambda: fetching(False))
ASKED_WX = []                                          # (the weather: asked for again, never fetched here)
m.weather.refresh = lambda *a, **k: ASKED_WX.append(k)
today = time.strftime("%Y-%m-%d")
m.state["settings"]["location"] = {"lat": 39.8, "lon": -89.65, "name": "Springfield", "admin": "Illinois",
                                   "country": "US"}
m.state["settings"]["units"] = "°F"
m.weather.data = {"temp": 61.4, "feels": 59.0, "humidity": 54, "wind": 7.2, "wind_dir": 280, "code": 2, "is_day": True,
                  "units": "F", "hours": [{"time": "", "temp": t, "code": 2, "rain": 0, "is_day": True}
                                          for t in (61, 60, 58, 57, 55, 54, 53, 52)],
                  "days": [{"date": today, "code": 2, "hi": 64.2, "lo": 48.1, "rain": 10, "sunrise": "06:32",
                            "sunset": "16:44"}] + [
                      {"date": f"2026-12-0{k}", "code": code, "hi": 60 - k, "lo": 47 - k, "rain": rain,
                       "sunrise": "06:33", "sunset": "16:43"} for k, (code, rain) in
                      enumerate([(3, 20), (61, 70), (1, None), (0, 0), (0, 0), (45, 15)], 1)]}
m.weather.t, m.weather.error = time.time() - 240, None
priced = time.time() - 75
on_loop(m.fin_load)                                      # (no finance.txt here: Pietato's own three stocks and coins)
m.stocks.quotes.update({"AAPL": {"t": priced, "d": {"symbol": "AAPL", "price": 229.87, "change_1d": 0.87}},
                        "AMZN": {"t": priced - 30, "d": {"symbol": "AMZN", "price": 214.3, "change_1d": -1.31}}})
m.stocks.hist.update({"AAPL:1": {"t": priced, "v": [100.0 + k % 7 for k in range(200)]},
                      "AMZN:1": {"t": priced, "v": [50.0, 49.0, 48.5]}})
m.crypto.quotes.update({"bitcoin": {"t": priced, "d": {"symbol": "BTC", "name": "Bitcoin", "price": 91250.0,
                                                        "change_24h": 0.42}},
                        "dogecoin": {"t": priced, "tried": priced, "d": {"symbol": "DOGE", "price": 0.1532,
                                                                         "change_24h": None}}})
m.crypto.hist.update({"bitcoin:1": {"t": priced, "v": [90000.0 + 10 * k for k in range(30)]}})
m.stocks.quotes.pop("TSLA", None)
m.crypto.quotes.pop("ethereum", None)
mach = PretendMachine()
app = new_app(machine=mach)
c = settle(app)
keep("first", c)
check("media mode's in the terminal (At start-up: Terminal UI), and it's asked through its own door, with its key",
      not m.active and not m.boot_media and app.state["mode"] == "terminal" and not app.away)
check(f"the top line: whose this is (the accent's), what it runs, its kernel and how long it's been up; at the "
      f"right, the day and the time to the second, as Settings has the clock ({c.line(0)!r})",
      c.line(0).startswith("Den  ·  Pretend OS 12  ·  6.1.0-test  ·  up 2d 3h ") and len(c.line(0)) == 80
      and re.search(r"  [A-Z][a-z]{2} [A-Z][a-z]{2} \d{1,2}   \d{1,2}:\d\d:\d\d [AP]M$", c.line(0))
      and c.style("Den") == "accent" and c.styles[0][5] == "dim" and c.styles[0][79] == "bold" and app.view == "home")
dash = panels(c)
check(f"under it, this machine at a glance: two columns, a panel each under its heading. At the "
      f"left the CPU ({dash.get('CPU', ('', []))[1][:3]}: how busy, its load, speed and heat), memory "
      f"({dash.get('Memory')}) and disks ({dash.get('Disks', ('', []))[1]})",
      list(dash)[:3] == ["CPU", "Memory", "Disks"] and dash["CPU"][0].startswith("Pretend Pi Mode")
      and dash["CPU"][1][:3] == ["all " + "━" * 5 + "─" * 18 + " 23%", "load 0.42 0.31 0.27",
                                 "freq 1.00 GHz temp 48°C"]
      and dash["Memory"] == ("248M available", ["ram ━━━──── 198M / 446M 44%", "swap ━────── 12.0M / 100M 12%"])
      and dash["Disks"] == ("", ["/ ━━────────── 118G 19%", "…firmware ━━────────── 510M 13%",
                                 "io read 0B/s write 12.0K/s"])
      and mach.begun == 0 and mach.looked and c.style("all ") == "dim" and c.styles[3][5] == "chart"
      and c.styles[3][12] == "dim" and c.style("23%") == "plain")
art = app.art_rect
drawn = ["".join(c.cells[y][art[1]:art[1] + art[2]]) for y in range(art[0], art[0] + art[3])] if art else []
check(f"...in the room under the CPU's numbers, something that turns: a donut to start with, in letters, its faintest "
      f"dim and its strongest bold ({art}: {max(drawn, key=lambda r: len(r.strip()), default='').strip()!r})",
      art is not None and art[1] == 0 and art[2] == 33 and art[3] >= 3 and sum(len(r.strip()) for r in drawn) > 20
      and set("".join(drawn)) <= set(T.Donut.RAMP + " ")
      and {c.styles[y][x] for y in range(art[0], art[0] + art[3]) for x in range(33) if c.cells[y][x] != " "}
      <= {"dim", "chart", "title"} and isinstance(app.art(), T.Donut))
wx = dash.get("Weather", ("", []))
check(f"at the right, the weather, media mode's own (Weather's town, and its forecast: {wx[0]!r}, {wx[1][:4]}...): "
      f"now, how it feels, the sun's times as the clock's set, the hours ahead as a little graph, and the days",
      list(dash)[3:] == ["Weather", "Markets"] and wx[0] == "Springfield, Illinois"
      and wx[1][:4] == ["61°F " + WX.wx_words(2)[0], "feels 59° humidity 54% wind 7 mph W",
                        "sunrise 6:32 am sunset 4:44 pm", "next 8h █▇▅▄▃▂▁▁ 52°–61°"]
      and wx[1][4:7] == ["", "hi lo rain", f"Today 64° 48° 10% {WX.wx_words(2)[0]}"]
      and wx[1][7].split()[0] == time.strftime("%a", time.strptime("2026-12-01", "%Y-%m-%d"))
      and wx[1][9] == f"{time.strftime('%a', time.strptime('2026-12-03', '%Y-%m-%d'))} 57° 44° {WX.wx_words(1)[0]}"
      and len(wx[1]) == 11 and c.style("61°F") == "bold" and c.style("feels ") == "dim"
      and c.style("█▇▅▄▃▂▁▁") == "chart" and ASKED_WX and ASKED_WX[-1] == {"full": True})
mk = dash.get("Markets", ("", []))
check(f"...and your prices, Finance's own stocks and coins ({mk}): each one's price, how far it's moved (up green, "
      f"down red) and its day as a little graph; one not had yet, and one that couldn't be had, said so; and when "
      f"they're from", re.fullmatch(r"as of \d{1,2}:\d\d [ap]m", mk[0]) is not None
      and [ln.split()[0] for ln in mk[1]] == ["AAPL", "AMZN", "TSLA", "BTC", "ETH", "DOGE"]
      and re.fullmatch(r"AAPL 229\.87 ▲ 0\.87% [▁▂▃▄▅▆▇█]{14}", mk[1][0])
      and re.fullmatch(r"AMZN 214\.30 ▼ 1\.31% █▃▁", mk[1][1]) and mk[1][2] == "TSLA loading…"
      and re.fullmatch(r"BTC 91,250 ▲ 0\.42% [▁▂▃▄▅▆▇█]{14}", mk[1][3]) and mk[1][4] == "ETH loading…"
      and mk[1][5] == "DOGE 0.1532" and c.style("AAPL") == "bold" and c.style("▲ 0.87%") == "up"
      and c.style("▼ 1.31%") == "down" and c.style("█▃▁") == "down" and c.style("loading…") == "dim"
      and FETCHED == ["start"] and m.term_fetching)
tall = new_app(80, 34)
ct = settle(tall)
app.sampled = None                                     # (the clock's next second, as it were)
settle(app)
keep("first_tall", ct)
more = panels(ct)
net, procs = more.get("Network", ("", [])), more.get("Processes", ("", []))
check(f"...and, where there's the room for them (a taller terminal: {list(more)}), the network ({net}: each one "
      f"that's up, what's coming in and going out, now and over the last while) and what's running, the busiest "
      f"first ({procs[0]!r}, {procs[1][:2]}...). What the keys do on the last line, grey ({c.line(23)!r})",
      list(more) == ["CPU", "Memory", "Disks", "Weather", "Markets", "Network", "Processes"]
      and net[0] == "↓ 17.8K/s ↑ 2.1K/s" and net[1][0] == "wlan0 10.0.0.24 ↓ 17.8K/s ↑ 2.1K/s"
      and net[1][1] == "" and net[1][2].startswith("in ") and net[1][3].startswith("out ")
      and ct.style("wlan0") == "dim" and ct.style("10.0.0.24") == "plain"
      and procs[0] == "8 running, by cpu" and procs[1][0] == "PID CPU% MEM% RSS COMMAND"
      and procs[1][1].startswith("600 14.0 13.5 60.0M python3 /usr/lo") and procs[1][1].endswith("…")
      and procs[1][2].startswith("617 12.0 ")
      and ct.style("CPU%") == "plain" and ct.style("MEM%") == "dim" and tall.machine.looked[-1] is True
      and mach.looked[-1] is False
      and c.line(23) == "enter menu   tab now playing   g art   s sort   q quit"
      and {c.styles[23][x] for x in range(54) if c.cells[23][x] != " "} == {"dim"})
ct = press(tall, "s")
by_mem = panels(ct)["Processes"]
ct = press(tall, "s")
check(f"...s: by how much memory each has instead ({by_mem[0]!r}, {by_mem[1][1][:24]!r}...), and back",
      by_mem[0] == "8 running, by mem" and by_mem[1][1].startswith("719 0.0 67.3 300M bluetoothd")
      and ct.style("MEM%") == "dim" and panels(ct)["Processes"][0] == "8 running, by cpu")
c = press(app, "enter")
keep("menu", c)
box = menu_of(c)
bx, by = box["box"][:2]
check(f"Enter: the menu, in a box over the first screen ({box['rows']}), on Music to start with; what its keys do in "
      f"its last line ({box['foot'].strip('─└┘')!r}). The home screen isn't in it: the terminal UI never brings that "
      f"up", app.menu == 1 and app.view == "home" and box["sides"]
      and box["rows"] == ["Now playing", "Music", "Radio", "Bot", "System", "Settings", "Quit"]
      and box["on"] == ["Music"] and [a[0] for a in T.APPS if a] == ["now", "music", "radio", "bot", "system",
                                                                      "settings", "quit"]
      and re.fullmatch(r"┌─ Launch ─+┐", box["top"]) and re.fullmatch(r"└─ enter open   esc back ─+┘", box["foot"])
      and c.style(" Launch ") == "title" and c.styles[by][bx] == "dim" and c.style("› Music") == "mark"
      and c.styles[by + 3][bx + 5] == "bold" and c.styles[by + 4][bx + 5] == "plain"
      and c.line(2).startswith("CPU ─"))
c = press(app, "up")
first = menu_of(c)["on"]
c = press(app, "up")
round_ = menu_of(c)["on"]
c = press(app, "up")
over_gap = menu_of(c)["on"]
c = press(app, "down")
over_gap += menu_of(c)["on"]
c = press(app, "down", "down")
back_round = menu_of(c)["on"]
c = press(app, "end")
last = menu_of(c)["on"]
c = press(app, "home", "esc")
shut = menu_of(c), app.menu, app.view
c = press(app, "esc")
start = menu_of(c)["on"]
c = press(app, "left")
check(f"...up and down move in it ({first}), round from one end to the other ({round_}, {back_round}) and over its "
      f"gap ({over_gap}); End and Home, its last and first ({last}); Esc shuts it ({shut[1:]}), and brings it up "
      f"again where it was ({start}: a controller's START); left shuts it too",
      first == ["Now playing"] and round_ == ["Quit"] and over_gap == ["Settings", "Quit"]
      and back_round == ["Music"] and last == ["Quit"] and shut == (None, None, "home")
      and start == ["Now playing"] and app.menu is None and menu_of(c) is None)
was_art = app.art_i, type(app.art()).__name__
c = press(app, "g")
said = c.line(23)
arts = [type(app.art()).__name__]
c = press(app, "pgdn")
arts.append(type(app.art()).__name__)
c = press(app, "g")
face = type(app.art()).__name__, [ln.strip() for ln in c.text().splitlines()[app.art_rect[0]:app.art_rect[0]
                                                                              + app.art_rect[3]] if ln[:33].strip()]
c = press(app, "pgup", "pgup", "pgup")
check(f"g (or a controller's R): the next art, said ({said!r}): a cube, a fire, a face ({arts}, {face[0]}), and round "
      f"to the donut again; L, the one before", was_art == (0, "Donut") and said == "art: cube"
      and arts == ["Cube", "Fire"] and face[0] == "Face" and len(face[1]) >= 1 and app.art_i == 0)
c = hush(app)
c = press(app, "enter", "down", "enter")
c = hush(app)
keep("music", c)
music = rows_of(c)
check(f"Enter on Music: it has the screen, under its name and a line across, the folder it's in at the end of that "
      f"({c.line(0)[:8]!r}...{c.line(0)[-9:]!r}); your ~/Music by folder ({[r[0] for r in music]}): Shuffle all "
      f"(how many songs there are under it: none of a hidden folder's, nothing that isn't a song), All songs, its "
      f"folders, then its songs, 2 before 10", app.view == "music" and app.menu is None
      and re.fullmatch(r"Music ─+ ~/Music", c.line(0)) and len(c.line(0)) == 80 and c.style("Music") == "title"
      and c.styles[0][6] == "dim" and c.style("~/Music") == "dim"
      and music == [("Shuffle all 7 songs", "bold"), ("All songs", "plain"), ("Albums/ 3", "dim"),
                    ("2 Two", "plain"), ("10 Ten", "plain"), ("Night Drive", "plain"), ("Sunday Loop", "plain")])
check(f"...a mark beside the row it's on, the accent's ({c.line(2)[:17]!r}); what's beside a row at the right, grey "
      f"({c.line(2)[-9:]!r}); what its keys do on the last line ({c.line(23)!r})",
      marked(c, "›") == ["Shuffle all 7 songs"] and c.styles[2][2] == "mark" and c.line(2).endswith("  7 songs")
      and len(c.line(2)) == 78 and c.style("7 songs") == "dim" and c.line(22) == ""
      and c.line(23) == "enter play   esc back   / find   tab now playing   q quit")
c = press(app, "down", "down", "down", "down", "down")
on = app.screens["music"].level.row().text
c = press(app, "enter")
until(lambda: m.proc is not None)
c = settle(app)
keep("playing", c)
check(f"a song picked ({on}): it plays on the Pi, its folder's songs after it in the order they're listed "
      f"({[q['title'] for q in m.queue]}, from {m.qi}), and the Pi's in the terminal still",
      on == "Night Drive" and m.proc is not None and m.cur["title"] == "Night Drive" and m.kind == "audio"
      and [q["title"] for q in m.queue] == ["2 Two", "10 Ten", "Night Drive", "Sunday Loop"] and m.qi == 2
      and not m.active and spawned[-1] == HOME + "/Music/Night Drive.wav")
check(f"...said on the last line ({c.line(23)!r}), and what's playing on the line over it from then on "
      f"({c.line(22)!r})", c.line(23) == "Playing Night Drive" and c.styles[23][0] == "plain"
      and c.line(22).startswith("  ♪ Night Drive  ") and re.search(r"  \d:\d\d$", c.line(22)))
here = marked(c), marked(c, "›")
c = press(app, "up")
off = marked(c), marked(c, "›"), c.styles[8][2], c.styles[8][4]
c = press(app, "down")
check(f"...and it's marked in its list, once the mark of the row you're on has moved off it ({here}, then {off})",
      here == ([], ["Night Drive"]) and off == (["Night Drive"], ["10 Ten"], "mark", "plain")
      and marked(c, "›") == ["Night Drive"])
c = press(app, "up", "up", "up", "enter")
albums = [r[0] for r in rows_of(c)]
crumbs = c.line(0)
c = press(app, "down", "down", "enter")
deep = [r[0] for r in rows_of(c)], c.line(0).split()[-1]
c = press(app, "left")
back1 = app.screens["music"].level.row().text
c = press(app, "back")
back2 = app.screens["music"].level.row().text, len(app.screens["music"].levels)
check(f"a folder opened ({crumbs.split()[-1]!r}: {albums}), and one inside it ({deep}); left, or Backspace, comes "
      f"back out, on the folder you were in ({back1}, {back2})", re.fullmatch(r"Music ─+ ~/Music/Albums", crumbs)
      and albums == ["Shuffle all 3 songs", "All songs", "Deep/ 1", "Low Tide", "日本語の歌"]
      and deep == (["Shuffle all 1 song", "Paper Planes"], "~/Music/Albums/Deep") and back1 == "Deep/"
      and back2 == ("Albums/", 1))
c = press(app, "home", "enter")
until(lambda: len(m.queue) == 7)
check(f"Shuffle all: every song under it, each once, in some order ({[q['title'] for q in m.queue]})",
      sorted(q["title"] for q in m.queue) == ["10 Ten", "2 Two", "Low Tide", "Night Drive", "Paper Planes",
                                              "Sunday Loop", "日本語の歌"] and m.qi == 0 and not m.active)
c = press(app, "down", "enter")
everything = rows_of(c), c.line(0)
c = press(app, "/", "l", "o")
c = hush(app)
found = ([r[0] for r in rows_of(c, bottom=21)], c.line(21), c.styles[21][2], c.styles[21][4],
         (c.cells[21][6], c.styles[21][6]), c.line(23))
c = press(app, "left")
on_letter = c.cells[21][5], c.styles[21][5], c.cells[21][6]
c = press(app, "end", "down", "enter")
until(lambda: m.cur and m.cur["title"] == "Sunday Loop")
after = [r[0] for r in rows_of(c, bottom=21)], [q["title"] for q in m.queue], c.line(21)
c = press(app, "back")
cleared = len(rows_of(c)), len(app.screens["music"].levels)
c = press(app, "/", "z", "z")
none = rows_of(c, bottom=21)
c = press(app, "esc")
check(f"All songs: every one in one list, by name, the folder each is in beside it ({everything[0][:3]}...)",
      [r[0] for r in everything[0]] == ["10 Ten Music", "2 Two Music", "Low Tide Albums", "Night Drive Music",
                                        "Paper Planes Deep", "Sunday Loop Music", "日本語の歌 Albums"]
      and re.fullmatch(r"Music ─+ ~/Music  ·  all songs", everything[1]))
check(f"...something looked for (/): typed at the foot, where the next letter goes drawn there (a line under it; the "
      f"letter it's on, lit: {on_letter}), no cursor of the terminal's own; the list follows as it's typed "
      f"({found[0]}, {found[1].split('_')[-1].strip()!r}), and its keys say what they do there ({found[5]!r})",
      found[0] == ["Low Tide Albums", "Sunday Loop Music"] and re.fullmatch(r"  / lo_ +2 of 7", found[1])
      and len(found[1]) == 78 and found[2:5] == ("mark", "bold", ("_", "mark"))
      and found[5] == "enter play   esc back   tab now playing" and on_letter == ("o", "sel", " ")
      and not hasattr(c, "cursor"))
check(f"...the arrows still move in the list, and Enter plays what they're on, what was found after it ({after}); "
      f"Backspace: all of the list again ({cleared}); nothing with that in it: said ({none}); Esc gives it up",
      after == (["Low Tide Albums", "Sunday Loop Music"], ["Low Tide", "Sunday Loop"], "  / lo")
      and cleared == (7, 2) and none == [("nothing with that in it", "dim")] and len(rows_of(c)) == 7
      and app.screens["music"].typing is None)
c = press(app, "left")
night, loop, ten = (HOME + "/Music/" + n for n in ("Night Drive.wav", "Sunday_Loop.wav", "10 Ten.wav"))
m.state["dur"].update({night: [os.path.getmtime(night), 215.4], loop: [os.path.getmtime(loop) - 5, 99.0],
                       ten: [os.path.getmtime(ten), None]})
on_loop(m.save_state)                                         # (as media mode keeps them: its own file, copied)
shutil.copy(g.STATE_FILE, LENGTHS)
timed = new_app()
c2 = to(timed, "music")
long = [r[0] for r in rows_of(c2)][3:], c2.line(8)[-6:], c2.style("3:35")
open(LENGTHS, "w").write("{not it")
broken = [r[0] for r in rows_of(to(new_app(), "music"))][3:]
os.remove(LENGTHS)
for path in (night, loop, ten):
    del m.state["dur"][path]
on_loop(m.save_state)
check(f"how long a song is, beside it, where media mode's found out (it measures them for its own list: {long}): "
      f"not one measured before its file changed, nor one it couldn't measure; its file not to be read: none, and "
      f"the list as ever ({broken})",
      long == (["2 Two", "10 Ten", "Night Drive 3:35", "Sunday Loop"], "  3:35", "dim")
      and broken == ["2 Two", "10 Ten", "Night Drive", "Sunday Loop"])
on_loop(m.stop)
on_loop(m.enter)
c = press(app, "down", "down", "enter")
until(lambda: m.proc is not None)
check(f"with the Pi in media mode (its home screen up): a song picked plays the usual way, Now playing on its "
      f"screen ({m.cur['title']}, {m.view})", m.active and m.cur["title"] == "2 Two" and m.view == "now")
on_loop(m.leave)
c = hush(app)
check(f"...the Pi back in the terminal: the music plays on ({app.state['mode']}, {app.playing()['title']})",
      not m.active and m.proc is not None and app.state["mode"] == "terminal" and app.playing()["title"] == "2 Two")

# ---- Now playing --------------------------------------------------------------------------------------------------
cmds = []
real_cmd = m.cmd
m.cmd = lambda text: cmds.append(text)
c = press(app, "tab")
keep("now", c)
now = rows_of(c)
check(f"Tab: Now playing, from anywhere ({[r[0] for r in now]}): the song, the folder it's in, how far in it is, "
      f"that it's playing and how loud; that it's your music, at the end of the line across the top; its keys on "
      f"the last line, as many as its 80 cells take, closer together ({c.line(23)!r})", app.view == "now"
      and app.was == "music" and re.fullmatch(r"Now playing ─+ music", c.line(0)) and now[0] == ("2 Two", "bold")
      and now[1] == ("~/Music", "dim") and re.fullmatch(r"\d:\d\d", now[2][0])
      and re.fullmatch(r"playing volume \d+", now[3][0]) and now[3][1] == "plain" and c.line(22) == ""
      and c.line(23) == "enter pause  esc back  left/right seek  pgup/pgdn song  up/down volume  v bars")
check(f"...the song at the top ({c.line(2)!r}, {c.line(3)!r}); how far in it is, and whether it's playing, under "
      f"where its bars go ({c.line(18)!r}, {c.line(19)[:9]!r}): twelve rows of them, none yet (nothing's heard)",
      c.line(2) == "  2 Two" and c.line(3) == "  ~/Music" and app.screens["now"].box == (5, 12, 2, 76)
      and all(c.line(y) == "" for y in range(4, 18)) and re.fullmatch(r"  \d:\d\d", c.line(18))
      and c.line(19).startswith("  playing   volume ") and c.line(20) == c.line(21) == "")
m.meta["length"], m.pos = 258.0, 86.0                  # (a song it knows the length of: four minutes eighteen)
c = hush(app)
keep("now_bar", c)
line = c.line(18)[2:]
check(f"...how far in it is, as a line, where it's known how long it is ({line!r})",
      re.fullmatch(r"━{20,22}─{41,43}  1:2\d / 4:18", line) and len(line) == 76 and c.styles[18][2] == "plain"
      and c.styles[18][40] == "dim")
m.meta["song"] = ("The Longest Song Name " * 9).strip()   # (as its tags have it)
c = hush(app)
long = rows_of(c)[:3], settle(new_app()).line(22)
tight = new_app(30, 12)
settle(tight)
box = menu_of(press(tight, "enter"))
del m.meta["song"]
check(f"...a name longer than a line: over two there, and cut short with dots after that ({long[0][1][0][-24:]!r}); "
      f"the song's own name under it, when its tags say another ({long[0][2]}); cut short on the first screen too, "
      f"where it's on the line over the last ({long[1][:14]!r}...{long[1][-8:]!r})",
      long[0][0] == ("The Longest Song Name " * 3 + "The", "bold")
      and long[0][1][0].startswith("Longest Song Name The Longest") and long[0][1][0].endswith("…")
      and len(long[0][1][0]) == 76 and long[0][1][1] == "bold" and long[0][2] == ("2 Two", "dim")
      and long[1].startswith("♪ The Longest Song Name") and long[1].endswith("…") and len(long[1]) == 76)
check(f"...and in the menu of the smallest terminal it draws in (30 by 12), what's beside a name has the room the "
      f"name leaves, no more: the song's cut short, Now playing isn't written over ({box['rows'][0]!r}, "
      f"{box['rows'][6]!r})", box["box"] == (0, 1, 29, 9) and box["rows"][0] == "Now playing ♪ The Lo…"
      and box["rows"][6] == "Quit" and len(box["rows"]) == 7 and box["sides"])
m.meta["length"], m.pos = 0, 0.0
c = hush(app)
c = press(app, "enter")
paused = m.paused, rows_of(c)[3], c.line(23)[:10]
c = press(app, "enter")
check(f"...Enter pauses ({paused}), and plays again ({m.paused}, {cmds})",
      paused[0] and re.fullmatch(r"paused volume \d+", paused[1][0]) and paused[1][1] == "warn"
      and paused[2] == "enter play" and not m.paused and cmds == ["pause", "pause"])
cmds.clear()
c = press(app, "right", "left")
seeks = list(cmds)
c = press(app, "pgdn")
nxt = m.cur["title"]
c = press(app, "pgup")
prv = m.cur["title"]
vol = m.volume
c = press(app, "up")
louder = m.volume, c.line(23)
c = press(app, "down", "down")
check(f"...right and left go on and back ten seconds ({seeks}); PgDn and PgUp, the next song and the one before "
      f"({nxt}, {prv}); up and down, the volume ({vol}, {louder}, {m.volume})",
      seeks == ["seek 10 0", "seek -10 0"] and nxt == "10 Ten" and prv == "2 Two"
      and louder == (vol + g.VOLUME_STEP, f"Volume {vol + g.VOLUME_STEP}") and m.volume == vol - g.VOLUME_STEP)
c = press(app, "tab")
back_at = app.view, app.was
c = hush(app)
under = c.line(22)
c = press(app, " ")
spaced = m.paused, c.line(22)[:16]
c = press(app, " ", "n")
skipped = m.cur["title"]
c = press(app, "p", "+")
plus = m.volume
c = press(app, "-", "=")
check(f"Tab again: back where you were ({back_at}), what's playing on the line over the last there ({under!r}); and "
      f"anywhere but where words are typed, Space pauses ({spaced}), n and p are the next and the one before "
      f"({skipped}, {m.cur['title']}), + and - the volume", back_at == ("music", None)
      and re.fullmatch(r"  ♪ 2 Two  \d:\d\d", under) and spaced == (True, "  paused: 2 Two ") and not m.paused
      and skipped == "10 Ten" and m.cur["title"] == "2 Two" and plus == vol and m.volume == vol)
c = press(app, "tab", "esc")
esc_to = app.view, app.was
c = press(app, "tab", "s")
c = hush(app)
stopped = m.proc, rows_of(c), c.line(23)
c = press(app, "left")
check(f"...Esc in Now playing goes back where Tab came from, too ({esc_to}); s stops it ({stopped[1]}); with nothing "
      f"playing, left goes back as well ({app.view})", esc_to == ("music", None) and stopped[0] is None
      and stopped[1] == [("nothing playing", "dim"), ("Pick a song in Music, or a station in Radio.", "dim")]
      and stopped[2] == "esc back   q quit" and app.view == "music" and c.line(22) == "")
m.cmd = real_cmd
app.play([{"src": HOME + "/Music/2 Two.wav", "title": "2 Two"}], 0, "Music")
until(lambda: m.proc is not None)
c = press(app, "esc")
c = hush(app)
there = app.view, list(panels(c)), c.line(22), c.line(23)
c = press(app, " ")
spaced = m.paused, c.line(22)
c = press(app, " ", "enter", " ")
menu_too = m.paused, app.menu
c = press(app, " ", "tab")
from_home = app.view, app.was, app.menu
c = press(app, "tab")
check(f"Esc: out of Music, the first screen again ({there[1][:2]}...), the song on the line over its last "
      f"({there[2]!r}), and Space among its keys ({there[3]!r}): it pauses there ({spaced}), with the menu up too "
      f"({menu_too}); Tab from there, with the menu up or not: Now playing, and back ({from_home}, {app.view})",
      there[0] == "home" and there[1][:3] == ["CPU", "Memory", "Disks"]
      and re.fullmatch(r"♪ 2 Two  \d:\d\d", there[2])
      and there[3] == "enter menu   tab now playing   space pause   g art   s sort   q quit" and spaced[0]
      and re.fullmatch(r"paused: 2 Two  \d:\d\d", spaced[1]) and menu_too == (True, app.menu_at) and not m.paused
      and from_home == ("now", "home", None) and app.view == "home")
on_loop(m.stop)
c = hush(app)

# ---- Now playing's bars: the sound as media mode hears it ------------------------------------------------------------
at = [3000.0]
vis = T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(80, 24), HOME, wall=lambda: 600.0, clock=lambda: at[0],
            state_file=LENGTHS)
deaf(vis)
vis.play([{"src": HOME + "/Music/2 Two.wav", "title": "2 Two"}, {"src": HOME + "/Music/10 Ten.wav",
                                                                "title": "10 Ten"}], 0, "Music")
until(lambda: m.proc is not None)
settle(vis)
c = press(vis, "tab")
c = hush(vis)
ramp = tuple(round(1.0 - k / 31, 4) for k in range(32))   # (loud low notes, quiet high ones)
c.put(21, 70, "x")                                     # (a mark off the bars: a frame of theirs leaves it be)
vis.bars.look, vis.bars.look_at = ramp, at[0]
at[0] += 0.2                                           # (a few frames' worth on: they're nearly all the way up)
vis.bars.look_at = at[0]
vis.tick()
due = vis.bars_due, vis.dirty
vis.frame()
tall = [sum(c.cells[y][2 + 3 * k] != " " for y in range(5, 17)) for k in range(25)]
waits = round(vis.wait(), 4)
check(f"a look at the sound (loud low notes, quiet high ones), a few frames on: its bars, two cells wide with a cell "
      f"between, low notes at the left ({c.line(16)[:19]!r}...), each as tall as its notes are loud ({tall}), the "
      f"top cell of each as full as it is, in eighths ({c.cells[5][2]!r}, {c.cells[16][74]!r}); in the accent's colour",
      re.fullmatch(r"  (?:([█▇▆▅▄▃▂▁])\1 ){24}([█▇▆▅▄▃▂▁])\2", c.line(16)) and tall[0] == 12 and tall[-1] == 1
      and all(a >= b for a, b in zip(tall, tall[1:])) and c.cells[5][2] == c.cells[5][3] == "▄"
      and c.cells[5][4] == " " and c.cells[6][2] == "█" and c.cells[16][74] == "▂" and c.styles[16][2] == "mark")
check(f"...a frame of them is due when they move ({due[0]}), and is theirs alone: the rest of the screen isn't drawn "
      f"again for it ({c.cells[21][70]!r} still there, {due[1]}); the next is waited for no longer than a fifteenth "
      f"of a second ({waits})", due == (True, False) and c.cells[21][70] == "x" and waits == round(1 / 15, 4)
      and vis.bars_next == at[0] + 1 / 15)
vis.bars.look, vis.bars.look_at = (0.0,) * 32, at[0]
at[0] += 0.2
vis.frame()
fell = c.cells[5][2], sum(c.cells[y][2] in "█▇▆▅▄▃▂▁" for y in range(5, 17)), c.styles[5][2]
for _ in range(40):
    at[0] += 0.2
    vis.frame()
gone = all(c.line(y) == "" for y in range(5, 17)), vis.bars.moving(at[0])
vis.tick()
check(f"the sound gone quiet: its bars fall back ({fell[1]} cells of the first, of 12), a peak left hanging over "
      f"each where it had got to ({fell[0]!r}); then those drop too, and with them all down there are no more "
      f"frames to draw ({gone}, {vis.bars_due})", fell == ("▔", 7, "mark") and gone == (True, False)
      and not vis.bars_due)
vis.bars.look, vis.bars.look_at = ramp, at[0]
for _ in range(7):                                     # (a held note: the same look, said the once: 1.4 s on)
    at[0] += 0.2
    vis.frame()
note = sum(c.cells[y][2] != " " for y in range(5, 17))
for _ in range(20):                                    # (...and 4 s more with no word of it)
    at[0] += 0.2
    vis.frame()
lost = sum(c.cells[y][2] != " " for y in range(5, 17)), vis.bars.moving(at[0])
check(f"a held note (media mode says a look once, and again a second later if nothing's changed): its bars stay up "
      f"meanwhile ({note} cells of the first); no word at all for longer than that ever is: media mode's gone, and "
      f"they fall ({lost})", note == 12 and lost == (0, False))
vis.bars.look, vis.bars.look_at = ramp, at[0]
at[0] += 0.2
vis.bars.look_at = at[0]
vis.frame()
up = sum(c.cells[y][2] != " " for y in range(5, 17))
c = press(vis, "enter")
at[0] += 0.2
vis.bars.look_at = at[0]
vis.frame()
held = sum(c.cells[y][2] in "█▇▆▅▄▃▂▁" for y in range(5, 17)), c.line(19)[:8]
c = press(vis, "enter")
check(f"paused: they fall, whatever was last heard ({up} cells of the first, then {held[0]}: {held[1]!r})",
      up == 12 and held == (7, "  paused") and not m.paused)
kept = S + "/config/pietato/terminal.json"
mine = T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(80, 24), HOME, state_file=LENGTHS, prefs=kept)
deaf(mine)
settle(mine)
c = press(mine, "tab")
c = hush(mine)
shown = mine.bars_on, mine.screens["now"].box, os.path.exists(kept)
c = press(mine, "v")
hidden = c.line(23), mine.bars_on, mine.screens["now"].box, json.load(open(kept)), c.line(5), c.line(6)[:9]
keys = hush(mine).line(23)
again = T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(80, 24), HOME, state_file=LENGTHS, prefs=kept)
deaf(again)
settle(again)
c = press(again, "tab")
stays = again.bars_on, again.screens["now"].box
c = press(again, "v")
back = c.line(23), again.bars_on, again.screens["now"].box, json.load(open(kept))
open(kept, "w").write("{not it")
odd = T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(80, 24), HOME, state_file=LENGTHS, prefs=kept).bars_on
check(f"v hides them ({hidden[0]!r}: the rest closes up, {hidden[4]!r}), and they stay hidden the next time it's "
      f"started ({stays}: kept in your own home, {hidden[3]}); v again shows them ({back[0]!r}); its key stays on "
      f"the last line either way; a file of them that can't be read: shown, as at first ({odd})",
      shown == (True, (5, 12, 2, 76), False) and hidden[:4] == ("Bars off", False, None, {"bars": False})
      and re.fullmatch(r"  \d:\d\d", hidden[4]) and hidden[5] == "  playing"
      and keys == "enter pause  esc back  left/right seek  pgup/pgdn song  up/down volume  v bars"
      and stays == (False, None) and back == ("Bars on", True, (5, 12, 2, 76), {"bars": True}) and odd is True)
sizes = {}
for size in ((40, 15), (30, 12)):
    one = T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(*size), HOME, state_file=LENGTHS)
    deaf(one)
    settle(one)
    c = press(one, "tab")
    sizes[size] = one.screens["now"].box, next(y for y in range(4, size[1]) if re.fullmatch(r"  \d:\d\d", c.line(y)))
check(f"a small terminal (40 by 15): as many rows of them as there's room for; the smallest (30 by 12), with room "
      f"for fewer than three: none, and the rest closed up ({sizes})",
      sizes == {(40, 15): ((5, 5, 2, 36), 11), (30, 12): (None, 5)})


class Old(BaseHTTPRequestHandler):                     # (a media mode from before it had bars to give)
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = b'{"error": "Not found"}'
        self.send_response(404); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)


old = ThreadingHTTPServer(("127.0.0.1", 0), Old)
threading.Thread(target=old.serve_forever, daemon=True).start()
asks = T.Bars(T.Pi(("127.0.0.1", old.server_address[1]), KEY))
asks.want(True)
told = until(lambda: asks.none and asks.said, 5)
asks.want(False)
asks.want(True)
vis.bars.none = vis.bars.said = True
c = settle(vis)
without = vis.screens["now"].box, c.line(23)
c = press(vis, "v")
check(f"a media mode with none to give (one from before it had them, not restarted yet): asked once ({told}), and "
      f"not again ({asks.wanted}); Now playing without them, and without their key ({without[1]!r})",
      told and not asks.wanted and without == (None, "enter pause  esc back  left/right seek  pgup/pgdn song  "
                                                     "up/down volume  s stop") and vis.bars_on
      and c.line(23) == without[1])
until(lambda: (lambda was: (time.sleep(0.15), m.term_at == was)[1])(m.term_at), 5)   # (nothing listening yet)
made0 = len(PretendEar.made)
c = press(app, "tab")
c = hush(app)
listening = until(lambda: (settle(app), app.bars.wanted and len(PretendEar.made) > made0)[1], 5)
ear = PretendEar.made[-1]
PretendEar.hears = ramp
heard = until(lambda: app.bars.look is not None and app.bars.look[0] == 1.0, 5)
for _ in range(8):
    time.sleep(0.06)
    c = settle(app)
tall = [sum(c.cells[y][2 + 3 * k] != " " for y in range(5, 17)) for k in range(25)]
look = app.bars.look or ()
check(f"its bars for real: media mode's listened to through its door while Now playing's up and the song plays "
      f"({listening}), which gives the song an ear for it ({ear.src[-9:]!r}: FFmpeg hearing it again, a pretend one "
      f"here); what that hears ({heard}) is drawn ({tall}, in {app.screens['now'].box})",
      listening and heard and ear.src == HOME + "/Music/2 Two.wav"
      and not ear.closed and len(look) == 32 and look[-1] == 0.0 and tall[0] >= 10 and tall[-1] >= 1
      and all(a >= b for a, b in zip(tall, tall[1:])) and m.term_listens())
c = press(app, "enter")
let_go = until(lambda: ear.closed, 4), app.bars.wanted
for _ in range(80):                                    # (its bars come down, their peaks after them)
    time.sleep(0.05)
    c = settle(app)
    if all(c.line(y) == "" for y in range(5, 17)):
        break
down = all(c.line(y) == "" for y in range(5, 17))
c = press(app, "enter")
again = until(lambda: len(PretendEar.made) == made0 + 2 and not PretendEar.made[-1].closed, 5)
c = press(app, "pgdn")
other = until(lambda: PretendEar.made[-1].src.endswith("/10 Ten.wav") and PretendEar.made[-2].closed, 5)
c = press(app, "esc")
left_it = until(lambda: PretendEar.made[-1].closed, 4), app.bars.wanted, app.view
check(f"...paused: not listened to any more, and media mode lets go of its ear ({let_go}); the bars come down "
      f"({down}); playing again, listened to again ({again}); another song, another ear, the last one let go "
      f"({other}); and off Now playing, none ({left_it})", let_go == (True, False) and down and again and other
      and left_it == (True, False, "home"))
PretendEar.hears = None
on_loop(m.stop)
c = hush(app)

# ---- Radio ---------------------------------------------------------------------------------------------------------
looked = []


gate = threading.Event()                              # (an answer held back till it's set: a slow one, to order)


def stations(tags=(), country="", name="", limit=40):
    looked.append((tuple(tags), name))
    if name == "slow":
        gate.wait(10)
    if name == "nothing":
        return []
    if name == "down":
        raise OSError("no internet")
    return [{"title": f"{(name or tags[0]).title()} {k}", "sub": "jazz, soul", "src": f"http://10.0.0.8/{k}",
             "uuid": f"id-{k}", "logo": ""} for k in (1, 2, 3)]


g.rb_stations = stations
g.rb_get = lambda *a, **k: None
c = to(app, "radio")
keep("radio", c)
radio = rows_of(c)
check(f"Radio ({[r[0] for r in radio[:6]]}...): your own stations (radio.txt) under a heading, Pietato's, one to "
      f"look for by name, then Radio Browser's genres", app.view == "radio" and radio[:5] == [
          ("Your stations", "title"), ("Den Radio", "bold"), ("Radio Paradise eclectic mix", "plain"),
          ("Find a station by name", "plain"), ("Genres", "title")] and radio[5][0] == "Pop & Top 40"
      and re.fullmatch(r"Radio ─+ free stations", c.line(0))
      and c.line(23) == "enter play   esc back   / find   tab now playing   q quit"
      and "Jazz & Soul" in [r.text for r in app.screens["radio"].level.rows])
c = press(app, "enter")
until(lambda: m.kind == "radio")
c = hush(app)
check(f"a station picked: it plays, the others in the list after it ({m.cur['title']}, {len(m.queue)}), the Pi in "
      f"the terminal still; what's playing says so ({c.line(22)!r})", m.kind == "radio"
      and m.cur["title"] == "Den Radio" and [q["title"] for q in m.queue] == ["Den Radio", "Radio Paradise"]
      and not m.active and spawned[-1].endswith("10.0.0.9:8000/den") and c.line(22).startswith("  ♪ Den Radio  "))
c = press(app, "tab")
c = hush(app)
live = rows_of(c)
check(f"...Now playing, for a station ({[r[0] for r in live]}): that it's live, and left and right the station "
      f"before and the next ({c.line(23)!r})", re.fullmatch(r"Now playing ─+ radio", c.line(0))
      and live[0] == ("Den Radio", "bold") and re.fullmatch(r"live \d:\d\d", live[1][0]) and live[1][1] == "accent"
      and c.line(23) == "enter pause  esc back  left/right station  up/down volume  v bars  s stop")
c = press(app, "right")
nxt = m.cur["title"]
c = press(app, "tab")
jazz = next(i for i, r in enumerate(app.screens["radio"].level.rows) if r.text == "Jazz & Soul")
app.screens["radio"].level.sel = jazz
c = press(app, "enter")
keep("radio_genre", c)
genre = rows_of(c), c.line(0)
c = press(app, "down", "enter")
until(lambda: m.cur and m.cur["title"] == "Jazz 2")
check(f"...the next station ({nxt}); a genre opened ({genre[1].split('─ ')[-1]!r}: {[r[0] for r in genre[0]]}, asked "
      f"of Radio Browser: {looked[-1]}); one of its stations picked plays, counted there as played "
      f"({m.cur['title']}, {m.cur.get('uuid')})", nxt == "Radio Paradise"
      and re.fullmatch(r"Radio ─+ Jazz & Soul", genre[1])
      and [r[0] for r in genre[0]] == ["Jazz 1 jazz, soul", "Jazz 2 jazz, soul", "Jazz 3 jazz, soul"]
      and looked[-1] == (("jazz", "soul"), "") and m.cur["title"] == "Jazz 2" and m.cur.get("uuid") == "id-2"
      and len(m.queue) == 3)
c = press(app, "left")
find = next(i for i, r in enumerate(app.screens["radio"].level.rows) if r.text == "Find a station")
app.screens["radio"].level.sel = find
c = press(app, "enter", "d", "e", "n")
c = hush(app)
typing = c.line(21), c.styles[21][2], c.styles[21][11], c.line(23)
c = press(app, "enter")
found = rows_of(c), c.line(0), looked[-1]
c = press(app, "left")
app.screens["radio"].level.sel = find
c = press(app, "enter", *"nothing", "enter")
nothing = rows_of(c)
c = press(app, "left")
app.screens["radio"].level.sel = find
c = press(app, "enter", *"down", "enter")
down = rows_of(c)
c = press(app, "left", "left")
check(f"Find a station: its name typed at the foot ({typing}), and Enter asks Radio Browser for it "
      f"({found[1].split('─ ')[-1]!r}: {[r[0] for r in found[0]]}); none by that name: said ({nothing}); Radio "
      f"Browser not answering: said too ({down}); left, and left again: the dashboard",
      typing == ("  Station: den_", "mark", "bold", "enter find   esc back   tab now playing")
      and re.fullmatch(r"Radio ─+ search: den", found[1]) and found[2] == ((), "den")
      and [r[0] for r in found[0]] == ["Den 1 jazz, soul", "Den 2 jazz, soul", "Den 3 jazz, soul"]
      and nothing == [("no stations by that name", "dim")] and down == [("Radio Browser didn't answer", "dim")]
      and app.view == "home")
on_loop(m.stop)

# ---- the Bot ---------------------------------------------------------------------------------------------------------
c = to(app, "bot")
unset = rows_of(c), c.line(0)
c = press(app, "h", "i", "enter")
check(f"the Bot, not set up yet: it says where to ({unset[0][0][0][:42]!r}...), and so does saying something to it "
      f"({c.line(23)!r})", app.view == "bot"
      and re.fullmatch(r"Potato ─+", unset[1]) and len(unset[1]) == 80 and unset[0][0][1] == "dim"
      and unset[0][0][0].startswith("Set up your bot first: Settings, then Bot.")
      and c.line(23) == "Set up your bot first: Settings, then Bot" and c.styles[23][0] == "warn")
on_loop(m.friend_set, server=f"127.0.0.1:{ol.server_address[1]}", model="llama3.2:3b")
bot = app.screens["bot"]
bot.line = T.Line(most=T.SAY_MOST)
bot.look()
c = hush(app)
empty = rows_of(c, bottom=21), c.line(21), c.styles[21][2], (c.cells[21][4], c.styles[21][4]), c.line(0), c.line(23)
c = press(app, *"what's the weather like? q")
typed = c.line(21), c.styles[21][4], app.done, app.asking
c = press(app, "back", "back", "enter")
until(lambda: m.friend.busy or len(m.friend.log) >= 2, 3)
bot.look()
c = settle(app)
thinking = c.line(0).split()[-1] if m.friend.busy else "thinking…"
until(lambda: len(m.friend.log) >= 2 and not m.friend.busy, 8)
bot.look()
c = hush(app)
keep("bot", c)
said = rows_of(c, bottom=21)
check(f"set up: its model at the end of the line across the top, and a line to say something on at its foot "
      f"({empty[1]!r}; {typed[0]!r}, where the next letter goes drawn after it); a q typed there is a q, not Quit, "
      f"and isn't among its keys ({empty[5]!r})", re.fullmatch(r"Potato ─+ llama3.2:3b", empty[4])
      and empty[0] == [("say something to it", "dim")] and empty[1:4] == ("  > _", "mark", ("_", "mark"))
      and empty[5] == "enter say   esc back   up/down scroll   tab now playing"
      and typed == ("  > what's the weather like? q_", "bold", False, None))
check(f"...Enter says it: your words, then its answer under them, as it comes ({said}); thinking, meanwhile "
      f"({thinking}); its model was asked ({len(asked)})",
      said == [("you what's the weather like?", "dim"), ("Potato It's a lovely mild day out there.", "mark")]
      and c.cells[2][10] == "w" and c.styles[2][10] == "plain" and thinking == "thinking…" and len(asked) == 1
      and bot.line.text == "")
m.friend.add("friend", "The WiFi's down. " + "I can't reach my model. " * 12, "error")
for k in range(12):
    m.friend.add("you" if k % 2 else "friend", f"Line number {k} of what's been said", "chat")
bot.look()
c = hush(app)
bottom = rows_of(c, bottom=20)[-1][0]
c = press(app, "pgup", "pgup", "pgup", "pgup")
scrolled = rows_of(c, bottom=20)
red = c.style("The WiFi's down.")
c = press(app, "pgdn", "pgdn", "pgdn", "pgdn", "pgdn")
check(f"...what's been said, the newest at the foot ({bottom!r}); PgUp goes back up it ({scrolled[0][0][:30]!r}...), "
      f"something that went wrong in red ({red}); PgDn, down again", bottom == "you Line number 11 of what's been said"
      and any(r[0].startswith("Potato The WiFi's down.") for r in scrolled) and red == "warn"
      and c.style("The WiFi's down.") is None and rows_of(c, bottom=20)[-1][0] == bottom)
c = press(app, "esc")
check(f"...Esc goes back to the first screen ({list(panels(c))[:2]}...)", app.view == "home" and not app.done
      and list(panels(c))[:3] == ["CPU", "Memory", "Disks"])
c = to(app, "bot")
c = press(app, "x", "back")
rubbed = bot.line.text, app.view
c = press(app, "back")
check(f"...Backspace rubs out what's typed first ({rubbed}), then goes back too", rubbed == ("", "bot")
      and app.view == "home")

# ---- System ----------------------------------------------------------------------------------------------------------
did = []
m.system_do = lambda act: did.append(act)
c = to(app, "system")
keep("system", c)
system = app.screens["system"]
labels = [r.text for r in system.level.rows if r.kind == "fact"]
buttons = [r.text for r in system.level.rows if r.data]
memory = next((c.line(y).strip() for y in range(2, 22) if c.line(y).strip().startswith("Memory")), "")
check(f"System: how busy and how full this Pi is, a bar each ({c.line(3).split()[0]}...); its numbers under them "
      f"({labels[:4]}...), each a name and what it is ({memory!r}); then its buttons ({buttons}), the mark on the "
      f"first of them", app.view == "system" and c.line(0).startswith("System ─")
      and {"CPU temperature", "CPU", "Memory", "Storage", "IP address", "Hostname", "Up for", "System",
           "Kernel"} <= set(labels) and buttons == ["Restart media mode", "Reboot", "Shut down"]
      and [r.data for r in system.level.rows if r.data] == ["restart", "reboot", "poweroff"]
      and [c.line(y).split()[0] for y in (2, 3, 4)] == ["cpu", "ram", "disk"] and c.line(5) == ""
      and re.search(r"^Memory +\d[\d.]* [KMG]B of \d[\d.]* [KMG]B$", memory) and c.style("Memory") == "dim"
      and marked(c, "›") == ["Restart media mode"]
      and c.line(23) == "enter do it   esc back   tab now playing   q quit")
c = press(app, "up", "up")
still_on = marked(c, "›")
c = press(app, "end", "up")
on = system.level.row().text
c = press(app, "enter")
asks = c.line(23), c.style("Reboot the Pi?"), c.style("enter yes")
c = press(app, "esc")
no = list(did), app.asking
c = press(app, "enter", "enter")
until(lambda: did == ["reboot"])
c = settle(app)
check(f"...its numbers aren't for picking: the mark stays on its buttons ({still_on}); Enter on one ({on}) asks "
      f"first ({asks[0]!r}); Esc: nothing's done ({no}); Enter: done ({did}), and said ({c.line(23)!r})",
      still_on == ["Restart media mode"] and on == "Reboot"
      and asks == ("Reboot the Pi?   enter yes   esc no", "bold", "dim") and no == ([], None) and did == ["reboot"]
      and c.line(23) == "Rebooting")
m.updater.shown = lambda: True
m.updater.words = lambda: "New version"
begun = []
m.updater.begin = lambda: begun.append(1) and None
m.show_update = lambda: did.append("update")
system.look()
c = hush(app)
first = next(r for r in system.level.rows if r.data)
c = press(app, "home")
at_first = system.level.row().text
c = press(app, "enter")
asks = c.line(23)
c = press(app, "enter")
until(lambda: "update" in did)
c = settle(app)
m.updater.begin = lambda: "There's no internet just now"
c = hush(app)
c = press(app, "enter", "enter")
until(lambda: app.note[2] == "warn", 3)
c = settle(app)
check(f"...Update software, where this Pietato can update itself: first of its buttons, with what there is "
      f"({first.text}, {first.right}); asked ({asks!r}), then begun ({did}); if it can't, why, in red ({c.line(23)!r})",
      (first.text, first.right, first.data) == ("Update software", "New version", "update")
      and at_first == "Update software"
      and asks == "Update Pietato? It restarts when it's done   enter yes   esc no" and did == ["reboot", "update"]
      and begun == [1] and c.line(23) == "There's no internet just now" and c.styles[23][0] == "warn")
c = press(app, "left")
low = new_app(40, 15)
settle(low)
c = to(low, "system")
keep("short_system", c)
seen = marked(c, "›"), [r[0].split()[0] for r in rows_of(c, bottom=5)]
for _ in range(20):
    c = press(low, "up")
above = rows_of(c, top=6)[0][0], marked(c, "›"), low.screens["system"].level.row().text
c = press(low, "down")
a_row = rows_of(c, top=6)[0][0].split()[0], low.screens["system"].level.row().text
c = press(low, "end")
below = marked(c, "›"), rows_of(c, top=6)[-1][0]
c = press(low, "home", "home")
top_again = rows_of(c, top=6)[0][0], low.screens["system"].level.row().text
check(f"System on a short screen (40 by 15), where its numbers and its buttons don't all fit: it starts with the "
      f"button the mark's on in sight ({seen[0]}); up from there brings the numbers over it into sight "
      f"({above[0]!r}), the mark still its ({above[2]}); down, a row back ({a_row}); End, the last of its buttons "
      f"({below}); Home, the first of them, and Home again, the top of it all ({top_again})",
      seen == (["Update software New version"], ["cpu", "ram", "disk"]) and above[0].startswith("CPU temperature")
      and above[1:] == ([], "Update software") and a_row == ("CPU", "Update software")
      and below == (["Shut down"], "Shut down") and top_again[0].startswith("CPU temperature")
      and top_again[1] == "Update software")

# ---- Settings --------------------------------------------------------------------------------------------------------
c = to(app, "settings")
keep("settings", c)
sets = app.screens["settings"]
secs = [r.text for r in sets.level.rows]


def into(title):
    """A section of Settings, opened (from its list of them)."""
    while len(sets.levels) > 1:
        sets.levels.pop()
    sets.level.sel = [r.text for r in sets.level.rows].index(title)
    return hush(press(app, "enter") and app)


def on(label):
    """...and one of its rows, come to."""
    sets.level.sel = [r.text for r in sets.level.rows].index(label)
    return settle(app)


check(f"Settings: the web page's own sections ({secs[:5]}... {len(secs)} of them), each opened with Enter",
      app.view == "settings" and secs[:5] == ["Appearance", "Screen", "General", "Starting up", "Other Pietatos"]
      and secs == [x["title"] for x in m.web_settings()["sections"]] and c.line(0) == "Settings " + "─" * 71
      and c.line(23) == "enter open   esc back   tab now playing   q quit")
c = into("General")
general = rows_of(c), c.line(0), c.line(23), c.line(2)
c = on("Clock")
c = press(app, "enter")
choices = rows_of(c), c.line(0)
c = press(app, "down", "enter")
until(lambda: m.setting("clock") == "24-hour")
c = settle(app)
check(f"a section's settings, each with what it's set to at the right ({general[1].split('─ ')[-1]!r}: "
      f"{[r[0] for r in general[0]]}); Enter on one that's a choice: its choices, the mark on the one it is "
      f"({choices[0]})", re.fullmatch(r"Settings ─+ General", general[1])
      and general[0][0] == ("Clock 12-hour", "bold") and general[3].endswith("  12-hour") and len(general[3]) == 78
      and [r[0].split()[0] for r in general[0]] == ["Clock", "Battery", "Sound"]
      and general[2] == "enter change   esc back   tab now playing   q quit"
      and choices[0] == [("12-hour now", "bold"), ("24-hour", "plain")]
      and re.fullmatch(r"Settings ─+ General › Clock", choices[1]))
top_now = settle(new_app()).line(0)
check(f"...one picked: kept on the Pi ({m.setting('clock')}), said ({c.line(23)!r}), and its section again with it as "
      f"it is now ({rows_of(c)[0][0]!r}); the clock on the first screen's first line follows it ({top_now[-8:]!r})",
      m.setting("clock") == "24-hour" and c.line(23) == "Saved" and c.styles[23][0] == "plain"
      and rows_of(c)[0] == ("Clock 24-hour", "bold") and len(sets.levels) == 2 and app.h24
      and re.search(r"   \d\d:\d\d:\d\d$", top_now))
c = into("Starting up")
c = press(app, "enter")
starts = [r[0] for r in rows_of(c)]
c = press(app, "home", "enter")
until(lambda: m.setting("start") == "Home screen")
came_up = until(lambda: m.active, 5), m.view
check(f"At start-up's choices: Terminal UI among them, the one it is ({starts}); another picked is kept "
      f"({m.setting('start')}). Home screen, picked over Terminal UI: the home screen's up at once, this Pietato's "
      f"own again ({came_up})", starts == ["Home screen", "Terminal", "Terminal UI now", "Game"]
      and m.setting("start") == "Home screen" and came_up == (True, "home"))
on_loop(m.leave)
on_loop(m.set_setting, "start", g.TERMINAL_UI)
hush(app)
c = into("Other Pietatos")
c = on("This Pietato's name")
c = press(app, "enter")
typing = c.line(21), c.styles[21][2], c.line(23)
c = press(app, " ", "2", "enter")
until(lambda: m.setting("name") == "Den 2")
c = settle(app)
top_now = settle(new_app()).line(0)
check(f"one that's words (this Pietato's name): typed at the foot, from what it is ({typing[0]!r}), its keys saying "
      f"what they do with it ({typing[2]!r}); Enter keeps it ({m.setting('name')!r}), and the dashboard's first line "
      f"has it ({top_now[:12]!r})", typing == ("  This Pietato's name: Den_", "mark",
                                               "enter keep   esc leave it   tab now playing")
      and m.setting("name") == "Den 2" and app.name == "Den 2" and top_now.startswith("Den 2  ·  ")
      and rows_of(c)[0][0] == "This Pietato's name Den 2")
c = press(app, "enter", "esc")
check("...Esc leaves it as it was", m.setting("name") == "Den 2" and sets.typing is None and len(sets.levels) == 2)
c = into("Appearance")
c = on("Background")
c = press(app, "enter")
sets.level.sel = [r.text for r in sets.level.rows].index("Picture")
c = press(app, "enter")
until(lambda: app.note[2] == "warn", 3)
c = settle(app)
refused = c.line(23), c.styles[23][0]
c = hush(app)
c = on("Accent color")
c = press(app, "enter")
sets.level.sel = [r.text for r in sets.level.rows].index("Custom")
c = press(app, "enter")
until(lambda: m.setting("accent") == "Custom")
c = hush(app)
parts = [r[0] for r in rows_of(c)]
c = on("Red")
was = int(sets.level.row().right)
c = press(app, "enter")
keep("settings_range", c)
slider = rows_of(c), c.line(0), c.line(23)
c = press(app, "right", "right", "right", "pgup", "left")
moved = sets.level.data["now"]
c = press(app, "enter")
until(lambda: g.custom_rgb()[0] == was + 12)
c = settle(app)
vol = m.volume
c = on("Red")
c = press(app, "enter", "+", "+", "-", "=")
stepped = sets.level.data["now"], m.volume
c = press(app, "esc")
check(f"...+ and - step it too, there (the volume's keys everywhere else: it's left alone, {stepped}); Esc leaves the "
      f"number as it was ({g.custom_rgb()[0]})", stepped == (was + 14, vol) and g.custom_rgb()[0] == was + 12
      and len(sets.levels) == 2)
check(f"what media mode won't have is said, in red, and nothing's changed ({refused}, {m.setting('wallpaper')})",
      refused == ("Pick a picture for it", "warn") and m.setting("wallpaper") == "Midnight")
check(f"a number on a line (your own accent's red, once Accent color is Custom: {parts[2:6]}): a bar of it, and it "
      f"({slider[0][0][0][-8:]!r}); left and right step it, PgUp and PgDn by ten ({was} to {moved}), Enter keeps it "
      f"({g.custom_rgb()}); its keys say so ({slider[2]!r})", parts[3:6] == [f"Red {was}", parts[4], parts[5]]
      and parts[4].startswith("Green ") and re.fullmatch(r"Settings ─+ Appearance › Red", slider[1])
      and re.fullmatch(rf"━*─* {was}", slider[0][0][0]) and slider[0][1] == ("from 0 to 255", "dim")
      and moved == was + 12 and g.custom_rgb()[0] == was + 12
      and slider[2] == "left/right less, more   enter keep   esc leave it   tab now playing   q quit"
      and len(sets.levels) == 2)
on_loop(m.web_settings_do, {"key": "accent", "value": "Blue"})
c = into("WiFi")
keep("settings_wifi", c)
wifi = rows_of(c)
c = on("WiFi")
note = [c.line(y) for y in range(19, 22)]
c = press(app, "enter")
check(f"what's set another way for now (WiFi: {wifi[0][0]!r}): said under the list ({' '.join(note).strip()!r}), and "
      f"when it's picked ({c.line(23)!r})", wifi[0][0] == "WiFi on the web page"
      and " ".join(note).strip() == "Set on the web page, or in the home screen's Settings for now."
      and c.style("Set on the web page") == "dim"
      and c.line(23) == "Set on the web page, or in the home screen's Settings for now" and len(sets.levels) == 2)
c = into("This web page")
c = on("Password")
unset = sets.level.row().right
c = press(app, "enter", *"hunter2pass")
hidden = c.line(21)
c = press(app, "enter")
until(lambda: "hunter2pass" in open(HOME + "/webui.txt").read() if os.path.exists(HOME + "/webui.txt") else False)
c = hush(app)
kept = sets.level.row().right
c = press(app, "enter")
again = [r[0] for r in rows_of(c)]
c = press(app, "down", "enter")
until(lambda: "hunter2pass" not in open(HOME + "/webui.txt").read())
c = hush(app)
check(f"a password ({unset}): not shown as it's typed ({hidden!r}), kept ({kept}); one that's kept: a new one, or "
      f"taken off ({again}; {sets.level.row().right})", unset == "Not set" and hidden == "  Password: ***********_"
      and kept == "Saved" and again == ["Put in a new one", "Take it off"] and sets.level.row().right == "Not set")
c = into("Home Assistant")
ha = [r[0] for r in rows_of(c)]
checked = []
m.ha_check_now = lambda: checked.append(1)
c = on("Connection: Check")
c = press(app, "enter")
early = c.line(23), list(checked)
c = on("Address")
c = press(app, "enter", *"10.0.0.5:8123", "enter")
until(lambda: "10.0.0.5" in (open(HOME + "/homeassistant.txt").read() if os.path.exists(HOME + "/homeassistant.txt")
                             else ""))
c = hush(app)
c = on("Long-lived token")
c = press(app, "enter", *"abc.def", "enter")
until(lambda: app.note[2] == "warn", 3)
short = settle(app).line(23)
c = press(app, "enter", *"abcdefghij.klmnopqrstuvwxyz", "enter")
until(lambda: "klmnopqrstuvwxyz" in open(HOME + "/homeassistant.txt").read())
c = hush(app)
checked.clear()
c = on("Connection: Check")
c = press(app, "enter")
until(lambda: checked == [1])
c = hush(app)
c = on("Forget Home Assistant")
c = press(app, "enter")
asks = c.line(22), c.line(23), c.styles[22][0]
c = press(app, "esc")
kept = "10.0.0.5" in open(HOME + "/homeassistant.txt").read()
c = press(app, "enter", "enter")
until(lambda: "10.0.0.5" not in open(HOME + "/homeassistant.txt").read())
check(f"a button (Home Assistant's {ha[2]!r}): not before there's something to check ({early}); with an address and "
      f"a token typed in (one too short for one: {short!r}), pressed with Enter ({checked})",
      ha[2] == "Connection: Check" and early == ("That can't be done yet", [])
      and short == "That's too short for a long-lived token" and checked == [1])
check(f"...one that asks first, at more length than the last line has room for: on the line over it, its keys under "
      f"it ({asks}); Esc leaves it ({kept}), Enter does it", kept
      and asks == ("Forget Home Assistant? Its address and token are taken off the Pi.", "enter yes   esc no", "bold")
      and "10.0.0.5" not in open(HOME + "/homeassistant.txt").read())
sets.count({"key": "glow_count", "min": 8, "max": 300}, "9999")
c = settle(app)
count = c.line(23)
sets.open(T.Row("Blink", data={"key": "dual_wink", "kind": "buttons", "label": "Blink",
                               "buttons": [["both", "Both"], ["left", "Left"]]}))
c = settle(app)
buttons = [r[0] for r in rows_of(c)]
c = press(app, "down", "enter")
until(lambda: app.note[2] == "warn", 3)
c = settle(app)
check(f"a number typed, out of what it may be: said ({count!r}); a few buttons: listed, one picked ({buttons}; no "
      f"eyes lit here: {c.line(23)!r})", count == "From 8 to 300" and buttons == ["Both", "Left"]
      and c.line(23) == "Turn the eyes on first" and c.styles[23][0] == "warn")
c = press(app, "left")
out = app.view, len(sets.levels)
c = press(app, "left")
check(f"left, and left again: out of the section ({out}), then back to the dashboard ({app.view})",
      out == ("settings", 1) and app.view == "home")

# ---- answers that are a while coming: nothing left waiting, nothing lost, the player's keys not held up --------------
def step(a, *keys):
    """Keys, with no wait for what they ask."""
    for k in keys:
        a.key(k)
    a.tick()
    a.draw()
    return a.c


slow = new_app()
settle(slow)
to(slow, "music")
mus = slow.screens["music"]
real_under = mus.under
mus.under = lambda rel: (gate.wait(10), real_under(rel))[1]   # (a big folder, a while being counted)
mus.level.sel = [r.text for r in mus.level.rows].index("Albums/")
c = step(slow, "enter", "left", "enter")
waiting = rows_of(c), len(mus.levels), slow.jobs.out()
gate.set()
c = settle(slow)
mus.under = real_under
check(f"a folder opened, left and opened again while its songs were still being counted ({waiting}): listed when the "
      f"count's done, not left saying it's looking for good ({[r[0] for r in rows_of(c)]})",
      waiting == ([("looking…", "dim")], 2, True)
      and [r[0] for r in rows_of(c)] == ["Shuffle all 3 songs", "All songs", "Deep/ 1", "Low Tide", "日本語の歌"]
      and c.line(0).endswith(" ~/Music/Albums"))
gate.clear()
slow = new_app()
settle(slow)
to(slow, "radio")
rad = slow.screens["radio"]
rad.level.sel = [r.text for r in rad.level.rows].index("Find a station")
step(slow, "enter", *"slow", "enter")
step(slow, "left")
c = step(slow, "enter", *"slow", "enter")
waiting = rows_of(c), c.line(0), len(rad.levels)
gate.set()
c = settle(slow)
check(f"a station looked for, given up on and looked for again while Radio Browser hadn't answered ({waiting[0]}): "
      f"listed when it does ({[r[0] for r in rows_of(c)]})", waiting[2] == 2
      and waiting[0] == [("asking Radio Browser…", "dim")] and waiting[1].endswith(" search: slow")
      and [r[0] for r in rows_of(c)] == ["Slow 1 jazz, soul", "Slow 2 jazz, soul", "Slow 3 jazz, soul"])
gate.clear()
real_post = slow.pi.post
slow.pi.post = lambda what, **body: (gate.wait(10) if body.get("key") == "clock" else None, real_post(what, **body))[1]
other = "24-hour" if m.setting("clock") != "24-hour" else "12-hour"
slow.screens["settings"].save("clock", other)          # (a change that's a while being made...)
slow.screens["settings"].save("name", "Kitchen")       # (...and another after it)
second = until(lambda: m.setting("name") == "Kitchen", 3)
gate.set()
settle(slow)
slow.pi.post = real_post
check(f"a setting changed while another change is still on its way: both made, the second not lost ({second}, "
      f"{m.setting('clock')})", second and m.setting("clock") == other)
on_loop(m.set_setting, "name", "Den")
gate.clear()
slow.play([{"src": HOME + "/Music/2 Two.wav", "title": "2 Two"}], 0, "Music")
until(lambda: m.proc is not None)
settle(slow)
for k in (1, 2):                                       # (everything it has for lookups, busy with slow ones)
    slow.jobs.run(f"held:{k}", lambda: gate.wait(10), lambda got, why: None)
slow.player("pause")
quick = until(lambda: m.paused, 3)
gate.set()
settle(slow)
on_loop(m.stop)
check(f"...and with two lookups both a while coming, the player's keys still work at once ({quick}): they, and "
      f"what's playing, are asked on a line of their own", quick)

# ---- a narrow terminal, a very wide one, and one too small; media mode not answering; leaving ------------------------
small = new_app(40, 15)
c = settle(small)
keep("narrow", c)
one = panels(c), c.line(0), c.line(14)
c = press(small, "right")
two = panels(c), c.line(14)[-8:]
c = press(small, "right")
three = panels(c), c.line(14)[-8:]
c = press(small, "right")
round_again = list(panels(c)), small.page
c = press(small, "left")
back_a_page = list(panels(c))[:1], small.page
c = press(small, "right", "enter")
keep("narrow_menu", c)
box = menu_of(c)
c = press(small, "enter")
keep("narrow_in", c)
inside = c.line(0), rows_of(c)[0], c.line(14)
c = press(small, "left")
check(f"a narrow terminal (40 by 15: a GPi Case's, with big letters): the first screen a page at a time, as many of "
      f"a page's panels as there's room for ({list(one[0])}), under its first line ({one[1]!r}); which page it is "
      f"at the end of the last line, and that left and right turn them ({one[2]!r}); each core's own bar, where "
      f"the column's wide enough for them ({one[0]['CPU'][1][-2:]})",
      list(one[0])[:2] == ["CPU", "Memory"] and len(one[1]) == 40 and one[1].startswith("Den ")
      and one[1].endswith("M") and one[2].startswith("enter menu  left/right page") and one[2].endswith("page 1/3")
      and len(one[2]) == 40 and one[0]["CPU"][1][-2:] == ["0 ━━━─────── 31% 1 ━───────── 12%",
                                                            "2 ━━━━────── 44% 3 ━━━━━━━━━━ 96%"]
      and small.c.style("━━━━━━━━━━  96%") == "warn" and small.c.style("━━━─────── ") == "chart")
check(f"...right: the next page, the weather and prices ({list(two[0])}, {two[1]!r}); again: what's running "
      f"({list(three[0])}, {three[1]!r}: read only while it's on the screen); again: round to the first "
      f"({round_again}); left: back the other way ({back_a_page})", list(two[0])[:1] == ["Weather"]
      and two[1] == "page 2/3" and list(three[0]) == ["Processes"] and three[1] == "page 3/3"
      and small.machine.looked[0] is True and False in small.machine.looked
      and round_again == (list(one[0]), 0) and back_a_page == (["Processes"], 2))
check(f"...the menu across it ({box['box']}); an app in the whole of it ({inside[0]!r}), its keys as many as fit "
      f"({inside[2]!r}); and back", box["box"][0] == 0 and box["box"][2] == 39 and box["on"] == ["Music"]
      and box["sides"] and re.fullmatch(r"Music ─+ ~/Music", inside[0]) and len(inside[0]) == 40
      and inside[1] == ("Shuffle all 7 songs", "bold") and inside[2] == "enter play  esc back  / find"
      and small.view == "home")
plain_one = new_app(80, 24)
real_get = plain_one.pi.get
plain_one.pi.get = lambda path, **a: (_ for _ in ()).throw(T.Away("no such thing")) if path == "/glance" \
    else real_get(path, **a)
c = settle(plain_one)
check(f"a media mode from before it gave the weather and prices (or one with neither to give): no panels for them, "
      f"and in a terminal under 90 across, a page at a time then ({list(panels(c, 1))}, {c.line(23)[-8:]!r})",
      list(panels(c, 1)) == ["CPU", "Memory", "Disks"] and c.line(23).endswith("page 1/3") and plain_one.npages == 3
      and plain_one.glance is None)
vast = new_app(200, 50, machine=PretendMachine(cores=32, battery=(84, "charging"), gpu=True))
c = settle(vast)
keep("wide", c)
wide = list(panels(c)), len(c.line(0)), vast.art_rect, panels(c)
c = to(vast, "music")
check(f"a very wide terminal (200 by 50, a monitor's console): three columns ({wide[0]}), the art beside the CPU's "
      f"numbers ({wide[2]}), a great many cores as one little graph ({wide[3]['CPU'][1][3][:12]!r}...), an NVIDIA "
      f"card's panel where there's one ({wide[3].get('GPU')}), a handheld's battery in the first line; an app's "
      f"list no wider than reads well ({len(c.line(2))} cells: ...{c.line(2)[-9:]!r}), the line across its top the "
      f"terminal's width ({len(c.line(0))})",
      wide[0] == ["CPU", "Memory", "Disks", "Network", "GPU", "Weather", "Markets", "Processes"]
      and wide[1] == 200 and wide[2] is not None and wide[2][1] + wide[2][2] == 64 and wide[2][2] >= 20
      and wide[3]["CPU"][1][3].startswith("32 ") and wide[3]["CPU"][1][4].startswith("cpus ")
      and wide[3]["GPU"][0] == "118 W total" and wide[3]["GPU"][1][0] == "0 RTX 4070 61°C 118/200 W"
      and wide[3]["GPU"][1][1].startswith("util ━") and "37%" in wide[3]["GPU"][1][1]
      and wide[3]["GPU"][1][1].endswith("3.0/12G")
      and len(c.line(2)) == T.BODY_MOST - 2 and c.line(2).endswith("  7 songs") and len(c.line(0)) == 200)
c = press(vast, "esc")
check(f"...its first line ({c.line(0)[-44:]!r})", "battery 84% charging   " in c.line(0)
      and c.style("battery ") == "dim" and c.style("84%") == "bold")
at, wall = [1000.0], [600.0]
still = T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(80, 24), HOME, wall=lambda: wall[0], clock=lambda: at[0],
              state_file=LENGTHS, machine=PretendMachine())
asking = still.wait()
settle(still)
looks = [(type(s).__name__, each) for s, each in still.looks_due()]
first = [still.wait(), len(still.machine.looked)]      # (the first screen: its art's next frame)
still.art_rect = None
wall[0] = 600.25
first.append(still.wait())                             # (no room for art: till the clock's next second)
still.tick()
first.append(len(still.machine.looked))                # (...when this machine's looked at again: not before)
wall[0] = 601.0
still.tick()
first.append(len(still.machine.looked))
wall[0] = 600.0
still.view = "music"
still.shown()
settle(still)
waits = [still.wait()]                                 # (nothing playing: till the next look at media mode)
at[0] += 1.0
waits.append(still.wait())
still.say("Hello")
at[0] += 1.25
waits.append(still.wait())                             # (...or till what's said goes off the last line)
wall[0] += 59.9
waits.append(still.wait())                             # (...or the clock's next minute)
wall[0] = 600.0
still.note = ("", 0.0, "plain")
still.state = dict(still.state, playing={"title": "x", "sub": "", "src": "/x", "kind": "audio", "pos": 10.25,
                                         "length": 0, "paused": False, "song": ""})
still.state_at = still.asked_at = at[0]
waits.append(still.wait())                             # (a song playing: its next second)
still.state["playing"]["paused"] = True
waits.append(still.wait())                             # (paused: the next look, a second on)
at[0] += 30.0
waits.append(still.wait())                             # (a look overdue: now, near enough)
still.state["playing"] = None
still.asked_at = at[0]
still.view = "bot"
still.shown()
settle(still)
waits.append(still.wait())                             # (the Bot's on the screen: asked every second and a half)
looks += [(type(s).__name__, each) for s, each in still.looks_due()]
still.view = "music"
still.shown()
settle(still)
looks += [len(still.looks_due())]
waits = [round(v, 3) for v in waits]
first = [round(v, 3) if isinstance(v, float) else v for v in first]
check(f"it waits for a key no longer than till there's something to do by itself, and no shorter: an answer on its "
      f"way, a moment ({asking}); on the first screen, its art's next frame, and (with no room for art) the clock's "
      f"next second, when this machine's looked at again ({first}); in an app, next to none of the Pi's CPU "
      f"({waits}); what's asked for again by itself: in the Bot, its words; in a list of songs, nothing ({looks})",
      asking == T.TICK and first == [round(1 / T.ART_FPS, 3), 1, 0.75, 1, 2]
      and waits == [2.5, 1.5, 0.25, 0.1, 0.75, 1.0, 0.01, 1.5] and T.TICK <= 0.1
      and looks == [("BotScreen", 1.5), 0])
fast, slow = T.App(T.Pi(("127.0.0.1", PORT), KEY), T.Grid(80, 24), HOME, clock=lambda: at[0],
                   machine=PretendMachine()), None
settle(fast)
at[0] += 1.0
fast.tick()
due = fast.art_due, fast.art_at
was = [row[:] for row in fast.c.cells]
fast.frame()
turned = sum(a != b for ra, rb in zip(was, fast.c.cells) for a, b in zip(ra, rb)), [
    y for y, (ra, rb) in enumerate(zip(was, fast.c.cells)) if ra != rb]
gap = fast.art_next - at[0]
real_render = fast.art().render
fast.art().render = lambda w, h: (time.sleep(0.05), real_render(w, h))[1]   # (a machine a frame takes a while on)
at[0] += 1.0
fast.tick()
fast.frame()
slow = fast.art_next - at[0]
fast.key("enter")
fast.draw()
at[0] += 1.0
fast.tick()
fast.frame()
over = menu_of(fast.c)
check(f"the art a frame on: it alone is drawn again, the rest of the screen as it is ({turned[0]} cells of it "
      f"changed, in rows {turned[1][:1]}..{turned[1][-1:]}); the next no sooner than a fifteenth of a second "
      f"({gap:.3f} s), and on a machine a frame takes a while on, no sooner than {T.ART_SHARE} times as long as it "
      f"took, so it never has more than about a fifth of one core ({slow:.2f} s); with the menu up, that's drawn "
      f"over it still ({over and over['on']})", due[0] is True and turned[0] > 0
      and set(turned[1]) <= set(range(fast.art_rect[0], fast.art_rect[0] + fast.art_rect[3]))
      and abs(gap - 1 / T.ART_FPS) < 0.02 and 0.25 <= slow < 1.0 and over is not None and over["on"] == ["Music"]
      and over["sides"])
tiny = new_app(24, 6)
c = settle(tiny)
check(f"one too small to draw in says so ({c.line(0)!r})", c.line(0) == "Pietato needs a bigger…"
      and not any(c.line(y) for y in range(1, 6)))
left = new_app()
left.play([{"src": HOME + "/Music/2 Two.wav", "title": "2 Two"}], 0, "Music")
until(lambda: m.proc is not None)
settle(left)
on = hush(left).line(22)
left.pi.where, left.asked_at = ("127.0.0.1", 9), -1e9
until(lambda: (settle(left), left.away)[1], 5)
c = hush(left)
lost = rows_of(c), "2 Two" in c.text(), c.line(0)[:3]
left.pi.where, left.asked_at = ("127.0.0.1", PORT), -1e9
until(lambda: (settle(left), not left.away)[1], 5)
again = hush(left).line(22), list(panels(left.c))[:1]
on_loop(m.stop)
check(f"media mode not answering while a song plays ({on!r}): said where the panels were, in red ({lost[0]}); "
      f"what's playing isn't known, so it isn't said (not the song from before, its time counting on); answering "
      f"again: it's back, and the panels ({again})", re.fullmatch(r"♪ 2 Two  \d:\d\d", on) is not None
      and lost == ([("Pietato isn't answering", "warn"), ("It's asked again every couple of seconds.", "dim")],
                   False, "Den") and again[0].startswith("♪ 2 Two  ") and again[1] == ["CPU"])
gone = T.App(T.Pi(("127.0.0.1", 9), KEY), T.Grid(80, 24), HOME)
c = settle(gone, 3)
away = rows_of(c), gone.away
c = press(gone, "enter", "down", "down")
moved = menu_of(c)["on"]
c = press(gone, "enter")
check(f"media mode not answering from the start (Pietato stopped, or updating): said ({away[0][0]}); the menu still "
      f"comes up and moves, and an app can be opened ({moved}, {gone.view})", away[1] == "Pietato isn't answering"
      and away[0][0] == ("Pietato isn't answering", "warn") and moved == ["Bot"] and gone.view == "bot"
      and rows_of(c)[0] == ("Pietato isn't answering", "warn"))
gone.pi.where = ("127.0.0.1", PORT)
gone.asked_at = -1e9
until(lambda: (settle(gone), not gone.away)[1], 5)
c = settle(gone)
check(f"...answering again: the app it's on, as it is ({c.line(0)[:8]!r}, {rows_of(c, bottom=20)[-1][0][:16]!r}...)",
      not gone.away and c.line(0).startswith("Potato ─")
      and rows_of(c, bottom=20)[-1][0] == "you Line number 11 of what's been said")
early = T.App(T.Pi(("127.0.0.1", 9), S + "/key-to-come"), T.Grid(80, 24), HOME, state_file=LENGTHS,
              machine=PretendMachine())
c = settle(early, 3)
before = rows_of(c)[0], early.away
shutil.copy(KEY, S + "/key-to-come")
early.pi.where, early.asked_at = ("127.0.0.1", PORT), -1e9
until(lambda: (settle(early), not early.away)[1], 5)
check(f"started before media mode is (the Pi's just started: Pietato makes its key as it starts, and there's none "
      f"yet): it says so, not as a fault ({before[0]}), and carries on when it's up "
      f"({list(panels(settle(early)))[:1]}, {early.state['mode']})",
      before == (("Pietato hasn't started yet", "dim"), T.NOT_YET)
      and not early.away and list(panels(settle(early)))[:1] == ["CPU"] and early.state["mode"] == "terminal")
# ---- after an update: it starts again, as the new terminal UI -------------------------------------------------------
def look(a):
    """Media mode asked what's playing once more (as it is every couple of seconds), and its own file looked at."""
    a.asked_at = -1e9
    settle(a)
    return a.done, a.again


def gone_and_back(a):
    """Media mode gone a moment and back: started again, as an update does at its end."""
    a.pi.where, a.asked_at = ("127.0.0.1", 9), -1e9
    until(lambda: (settle(a), a.away)[1], 5)
    in_between = a.done
    a.pi.where, a.asked_at = ("127.0.0.1", PORT), -1e9
    until(lambda: (settle(a), not a.away)[1], 5)
    return in_between, a.done, a.again


its_file, ahead = [("first", 1)], [0.0]
fresh = new_app(code=lambda: its_file[0], clock=lambda: time.monotonic() + ahead[0])
settle(fresh)
press(fresh, "enter", "enter")
same = gone_and_back(fresh), fresh.view
its_file[0] = ("an update's", 2)
seen = look(fresh), look(fresh), fresh.view
started = gone_and_back(fresh)
slow = new_app(code=lambda: its_file[0], clock=lambda: time.monotonic() + ahead[0])
settle(slow)
its_file[0] = ("half written", 3)
half = look(slow)
its_file[0] = ("written", 4)
ahead[0] += T.CODE_OLD + 1
whole = look(slow), look(slow)
ahead[0] += T.CODE_OLD + 1
in_time = look(slow)
lost_it = new_app(code=lambda: its_file[0], clock=lambda: time.monotonic() + ahead[0])
settle(lost_it)
its_file[0] = None
ahead[0] += T.CODE_OLD + 1
missing = look(lost_it), gone_and_back(lost_it), look(lost_it)
its_file[0] = ("put back", 5)
put_back = look(lost_it), gone_and_back(lost_it)
os.makedirs(S + "/its-own")
open(S + "/its-own/tui.py", "w").write("one")
mark = T.code_mark(S + "/its-own/tui.py")
open(S + "/its-own/new", "w").write("two")
os.replace(S + "/its-own/new", S + "/its-own/tui.py")
marks = mark == T.code_mark(S + "/its-own/tui.py"), T.code_mark(S + "/its-own/tui.py") is not None, \
    T.code_mark(S + "/its-own/none"), T.code_mark() == T.code_mark(T.CODE), new_app().born == T.code_mark()
check(f"after an update (setup.sh puts the new terminal UI's file where this one's was): it starts again as the new "
      f"one. Media mode started again with its file as it was: it stays, in the app it's in ({same}); its file "
      f"another's: not at once ({seen}), but when media mode's back from the update's restart of it ({started}); a "
      f"file still being written isn't one to start ({half}, {whole}), and with media mode never gone, it starts "
      f"again after a good while anyway ({in_time}); a file that's gone is none to start ({missing}), put back, it "
      f"is ({put_back}). What tells one file from another: changed by a new one in its place, None where there's "
      f"none ({marks})",
      same == ((False, False, False), "music") and seen == ((False, False), (False, False), "music")
      and started == (False, True, True) and half == (False, False) and whole == ((False, False), (False, False))
      and in_time == (True, True) and missing == ((False, False), (False, False, False), (False, False))
      and put_back == ((False, False), (False, True, True)) and marks == (False, True, None, True, True))
stale = T.Pi(("127.0.0.1", PORT), KEY)
stale.key = "an older key"
ok = stale.get("/state")["mode"]
open(S + "/wrong-key", "w").write("x" * 32)
try:
    T.Pi(("127.0.0.1", PORT), S + "/wrong-key").get("/state")
    why = ""
except T.Away as ex:
    why = str(ex)
try:
    T.Pi(("127.0.0.1", PORT), KEY).post("player", do="pause")
    said = ""
except T.Away as ex:
    said = str(ex)
check(f"its key's new each time Pietato starts: an old one in hand is read again ({ok}); one that isn't its own: "
      f"said ({why!r}); and what media mode says no to, in its own words ({said!r})", ok == "terminal"
      and why.startswith("Pietato's key isn't yours to read") and said == "Nothing is playing")
c = press(app, "q")
asks = c.line(23), app.done
c = press(app, "esc")
no = app.asking, app.done
c = press(app, "Q")
capital = c.line(23)
c = press(app, "N")
c = press(app, "quit")
ctrl_c = c.line(23)
c = press(app, "n")
c = press(app, "enter", "end")
last = menu_of(c)["on"]
c = press(app, "enter")
quit_row = c.line(23), app.menu
c = press(app, "enter")
check(f"q asks before it leaves ({asks[0]!r}); Esc: it stays; Q the same (Caps Lock on); Ctrl+C (a controller's Y, "
      f"in the Pi's terminal) too; Quit, the last thing in the menu, as well, and Enter leaves ({app.done})",
      asks == ("Leave Pietato's terminal UI?   enter yes   esc no", False) and no == (None, False)
      and capital == asks[0] and ctrl_c == asks[0] and last == ["Quit"] and quit_row == (asks[0], None) and app.done)
app = new_app()
c = settle(app)
c = to(app, "settings")
c = press(app, "q")
asked_first = app.asking is not None, app.view
c = press(app, "f1")
home_again = app.view, app.asking, app.menu, list(panels(c))[:1]
c = press(app, "enter", "f1")
shut_too = app.menu, app.view
source = open(ROOT + "/pitato/tui.py").read()
check(f"F1 (a controller's HOME, on a Pietato that's the terminal UI's own): the first screen, from wherever, a "
      f"question on the last line or the menu given up ({asked_first}, then {home_again}; {shut_too}). And nothing "
      f"in it asks media mode for the home screen", asked_first == (True, "settings")
      and home_again == ("home", None, None, ["CPU"]) and shut_too == (None, "home")
      and 'post("mode"' not in source and "Home screen" not in [a[1] for a in T.APPS if a])
on_loop(m.leave)

# ---- media mode's side -----------------------------------------------------------------------------------------------
os.makedirs(HOME + "/Videos")
open(HOME + "/Videos/Clip.mp4", "wb").write(b"\x00" * 64)
clip = g.item("v", "Clip", "video", HOME + "/Videos/Clip.mp4")
tune = g.item("s", "Tune", "audio", HOME + "/Music/2 Two.wav")
on_loop(m.stop)
video = on_loop(m.term_plays, [clip], 0), m.proc


def as_if_up(plays=m.term_plays):
    """Asked with media mode said to be up: for as long as its own loop takes to ask (it would draw it, otherwise)."""
    m.active = True
    try:
        return plays([tune], 0), m.proc
    finally:
        m.active = False


usual = on_loop(as_if_up)
here = on_loop(m.term_plays, [tune], 0), m.proc is not None, m.view
on_loop(m.stop)
m.state["settings"]["start"] = "Terminal"              # (a Pietato that starts in the plain terminal)
plain = on_loop(m.web_command, {"cmd": "play", "items": [{"src": HOME + "/Music/2 Two.wav"}], "index": 0})
entered = m.active, m.view
on_loop(m.stop)
on_loop(m.leave)
m.state["settings"]["start"] = g.TERMINAL_UI
check(f"a song or a station plays with the Pi in the terminal only for the terminal UI, and only those: a video "
      f"isn't its ({video}), nor anything while media mode's up ({usual}); a song is ({here[:2]}); asked for the "
      f"web page's way (nothing said about staying), on a Pietato that starts in the plain terminal: the home "
      f"screen comes up for it, as ever ({entered})",
      video == (False, None) and usual == (False, None) and here[:2] == (True, True) and plain.get("ok")
      and entered == (True, "now") and not m.active)
sys.path.append(ROOT + "/pitato")
import webui
sysrows = m.web_system()
check(f"System's numbers and buttons are asked for on the Pi alone: nothing the web page can ask for "
      f"({'system' in webui.PI_GET | webui.PI_POST}); a button that isn't one, or Update where there's nothing to "
      f"update from: no", "system" not in webui.PI_GET | webui.PI_POST and sysrows["update"] is None
      and all(len(r) == 3 for r in sysrows["rows"] + sysrows["actions"])
      and on_loop(m.web_command, {"cmd": "system", "do": "format"}) == {"error": "Unknown request"}
      and on_loop(m.web_command, {"cmd": "system"}) == {"error": "Unknown request"})
nums = sysrows.get("nums") or {}
through = T.Pi(("127.0.0.1", PORT), KEY).get("/system").get("nums") or {}
check(f"...and the numbers themselves, for the terminal UI's bars ({sorted(nums)}): memory's and storage's in bytes "
      f"({nums.get('mem')}, {nums.get('disk')}), the seconds it's been up ({nums.get('up')}); through the door, as "
      f"JSON has them ({through.get('disk')})",
      set(nums) == {"busy", "temp", "mem", "disk", "up", "ip", "ssid", "dbm", "host", "os", "board", "battery"}
      and len(nums["mem"]) == 2 and 0 < nums["mem"][0] <= nums["mem"][1] and len(nums["disk"]) == 3
      and 0 < nums["disk"][0] < nums["disk"][2] and nums["up"] > 0 and nums["host"] == socket.gethostname()
      and set(through) == set(nums) and isinstance(through["disk"], list) and len(through["disk"]) == 3
      and through["host"] == nums["host"])
import pitato.screens.music as MU
from pitato import ear as E


def unheard(secs=5.0):
    """Nothing's listening for bars any more (whatever was, a moment ago, has been let go of)."""
    return until(lambda: (lambda was: (time.sleep(0.15), m.term_at == was)[1])(m.term_at), secs)


on_loop(m.stop)
unheard()
ears = len(PretendEar.made)
unasked = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
unasked.request("GET", "/bars")
no_key = unasked.getresponse().status
unasked.close()


def listen_in():
    """The door's /bars, listened to as the terminal UI listens: (the connection, its answer: a line a look)."""
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
    conn.request("GET", "/bars", headers={"X-Pitato-Key": "k" * 32})
    return conn, conn.getresponse()


def line_with(lines, want, secs=4.0):
    """The next of its lines that's as wanted (None: none was, in that long)."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        got = json.loads(lines.readline() or b"{}")
        if want(got):
            return got
    return None


ended = []
real_bars = TU.TermScreen.term_bars


def bars_watched(self, write, *more):
    """term_bars, and how it ended: its listener gone (it's told so), or a line to it that couldn't be written."""
    try:
        real_bars(self, write, *more)
        ended.append("told")
    except OSError:
        ended.append("a line failed")
        raise


TU.TermScreen.term_bars = bars_watched
conn, lines = listen_in()
t0 = time.monotonic()
first = json.loads(lines.readline())
second = json.loads(lines.readline())
idle = time.monotonic() - t0
check(f"the door's /bars, for the terminal UI's Now playing: its key's needed ({no_key}), and it's nothing the web "
      f"page can ask for; an answer that goes on, a line a look ({lines.status}, {lines.getheader('Content-Type')}); "
      f"nothing playing: none to give ({first}), said again about once a second, so the terminal UI knows that "
      f"still stands ({idle:.2f} s)", no_key == 401 and "bars" not in webui.PI_GET | webui.PI_POST
      and lines.status == 200 and lines.getheader("Content-Type") == "application/x-ndjson"
      and first == second == {"bars": None} and 0.7 <= idle <= 2.5 and len(PretendEar.made) == ears)
PretendEar.hears = tuple(k / 31 for k in range(32))
on_loop(m.term_plays, [tune], 0)
look = line_with(lines, lambda got: got.get("bars"))
ear = PretendEar.made[-1] if len(PretendEar.made) > ears else None
check(f"a song of yours playing: it's given an ear for the terminal UI ({getattr(ear, 'src', '')[-9:]!r}, hearing it "
      f"where the song's heard), and what that hears goes out, each bar 0 to 99, low notes first "
      f"({(look or {}).get('bars', [])[:4]}...; {len(PretendEar.made) - ears} ear made)",
      ear is not None and ear.src == tune["src"]
      and ear.where == m.heard_now and not ear.closed and len(PretendEar.made) == ears + 1
      and look == {"bars": [int(round(k / 31 * 99)) for k in range(32)]})
m.paused = True
hushed = line_with(lines, lambda got: got.get("bars") is None)
m.paused = False
back = line_with(lines, lambda got: got.get("bars"))
on_loop(m.term_plays, [g.item("s2", "Ten", "audio", HOME + "/Music/10 Ten.wav")], 0)
other = until(lambda: PretendEar.made[-1].src.endswith("/10 Ten.wav") and ear.closed, 4), len(PretendEar.made)
check(f"...paused: none ({hushed}); playing again: bars again; another song: another ear, the first let go "
      f"({other})", hushed == {"bars": None} and back == look and other == (True, ears + 2))
shared = S + "/shared-sound"


def share(count, hz=1000.0):
    """A station's sound as MPlayer shares it (its export filter's file): two channels of a note, and its count."""
    note = array.array("h", [int(16000 * math.sin(2 * math.pi * hz * k / E.EXPORT_RATE)) for k in range(E.EXPORT_SIZE)])
    with open(shared + ".new", "wb") as f:
        f.write(struct.pack("=ii", 2, 2 * 2 * E.EXPORT_SIZE) + struct.pack("=Q", count) + note.tobytes() * 2)
    os.replace(shared + ".new", shared)


share(1)
on_loop(m.term_plays, [g.item("r", "Den Radio", "radio", "http://10.0.0.9:8000/den")], 0)
until(lambda: m.kind == "radio" and m.proc is not None)
m.sound_tap = E.Tap(shared)
m.proc.shares_sound = True
sharing = threading.Event()


def keep_sharing():
    count = 2
    while not sharing.is_set():
        share(count)
        count += 1
        time.sleep(0.03)


threading.Thread(target=keep_sharing, daemon=True).start()
station = line_with(lines, lambda got: got.get("bars") and max(got["bars"]) > 40, 5) or {"bars": [0]}
sharing.set()
loudest = station["bars"].index(max(station["bars"]))
check(f"a station whose sound MPlayer shares: its bars are that sound's (a note at 1000 Hz: bar {loudest} of "
      f"{len(station['bars'])} the loudest), and the song's ear's let go", len(station["bars"]) == 32
      and 17 <= loudest <= 19 and PretendEar.made[-1].closed and len(PretendEar.made) == ears + 2)
on_loop(m.term_plays, [tune], 0)
until(lambda: len(PretendEar.made) == ears + 3, 4)
last = PretendEar.made[-1]
t0 = time.monotonic()
lines.close()
conn.close()
gone = until(lambda: last.closed and ended, 5), time.monotonic() - t0
TU.TermScreen.term_bars = real_bars
check(f"hung up on (the terminal UI's left Now playing, or it's gone): media mode's told at once ({ended}, "
      f"{gone[1]:.2f} s), not left to find out when a line to it fails, a second or two on; the ear's let go, and "
      f"nothing's left listening", gone[0] and ended == ["told"] and len(PretendEar.made) == ears + 3 and unheard(2))
PretendEar.hears = None
real_exports, real_file = MU.mplayer_exports, MU.tap_file
MU.mplayer_exports = lambda: True
MU.tap_file = lambda uid=None: S + "/shared-for-bars"
m.sound_share_off, m.bars_fit = False, False           # (a Pi Zero 2 W: Now playing has no bars of its own there)
m.term_at = -1e9
none = m.sound_share_args()
on_loop(m.term_plays, [g.item("r", "Den Radio", "radio", "http://10.0.0.9:8000/den")], 0)
for_it = m.sound_share_args(), m.term_listens()
m.term_at = time.monotonic() - TU.TERM_SHARE_FOR - 1
later = m.sound_share_args(), m.term_listens()
m.bars_fit = None
MU.mplayer_exports, MU.tap_file = real_exports, real_file
on_loop(m.stop)
check(f"a station on a Pi with no bars of its own (a Zero 2 W): MPlayer isn't told to share its sound ({none}), "
      f"unless the terminal UI's played something or listened lately: then it is, for its bars there ({for_it}); "
      f"long after: not any more ({later})", none == []
      and for_it == (["-af-add", f"export={S}/shared-for-bars:{E.EXPORT_SIZE}"], True) and later == ([], False))
# ---- the terminal UI as this Pietato's own (Settings > At start-up > Terminal UI): the home screen's never come to --
song = {"cmd": "play", "items": [{"src": HOME + "/Music/2 Two.wav"}], "index": 0}
own = m.term_only(), on_loop(m.web_command, song), m.active, m.proc is not None
on_loop(m.stop)
film = on_loop(m.web_command, {"cmd": "play", "items": [{"src": HOME + "/Videos/Clip.mp4"}], "index": 0}), m.active
opened = on_loop(m.web_command, {"cmd": "open", "app": "Music"}), m.active
moded = control.ask({"cmd": "mode", "to": "media"}), m.active
check(f"on a Pietato that's the terminal UI's own (At start-up: Terminal UI: {own[0]}): a song the web page picks "
      f"plays in the terminal all the same ({own[1]}, {own[3]}), the home screen not come to ({own[2]}); a video, "
      f"or an app opened on its screen: told there's no screen for it ({film[0]}, {opened[0]}); media mode asked "
      f"for outright: no ({moded[0]})", own == (True, {"ok": True, "title": "2 Two"}, False, True)
      and film == ({"error": "There's no screen to play it on"}, False)
      and opened == ({"error": "There's no screen to show it on"}, False)
      and moded == ({"error": "This Pietato is in its terminal UI. Settings > At start-up changes that"}, False))
again_on = CONSOLE_AGAIN
before_this = list(again_on)
again_on.clear()
m.term_seen_at = m.term_started = -1e9
UI.wrote.clear()
pressed = control.ask({"cmd": "press", "button": "home"})
started = list(again_on), m.active, list(UI.wrote)
twice = control.ask({"cmd": "press", "button": "home"}), list(again_on)
check(f"HOME there (a controller's, or the web page's remote's: {pressed}): never the home screen ({started[1]}). "
      f"With no terminal UI up on the console, it's started there: the console signs you in again, which starts "
      f"it, as when the machine starts ({started[0]}); pressed again while it comes up: nothing more ({twice[1]})",
      pressed == {"ok": True} and started == (["getty@tty1.service"], False, []) and twice[1] == started[0]
      and not m.active and before_this == [])
on_console = T.Pi(("127.0.0.1", PORT), KEY, console=True)
elsewhere = T.Pi(("127.0.0.1", PORT), KEY)
elsewhere.get("/state")
unseen = m.term_seen_at
on_console.get("/state")
seen = time.monotonic() - m.term_seen_at
again_on.clear()
control.ask({"cmd": "press", "button": "home"})
told = list(UI.wrote), list(again_on), m.active
f1 = g.e.KEY_F1
check(f"...with one up there (it says it's the console's own in all it asks, {seen:.2f} s ago; one over SSH doesn't: "
      f"{unseen < 0}): HOME is told to it as a key, F1, pressed and let go ({told[0]}), which is its first screen; "
      f"nothing's started ({told[1]})", unseen == -1e9 and 0 <= seen < 2
      and told == ([(g.e.EV_KEY, f1, 1), (g.e.EV_KEY, f1, 0)], [], False) and g.TERMINAL_HOME == [f1])
m.state["settings"]["start"] = "Terminal"
UI.wrote.clear()
control.ask({"cmd": "press", "button": "home"})
as_ever = m.active, list(UI.wrote), list(again_on)
control.ask({"cmd": "mode", "to": "terminal"})
check(f"...on a Pietato that starts in the plain terminal (or on the home screen), HOME there is the home screen, "
      f"as ever ({as_ever[0]}; no key, nothing started: {as_ever[1:]})", as_ever == (True, [], []) and not m.active)
on_loop(m.enter)
m.term_seen_at, m.term_started = -1e9, time.monotonic()   # (not up on the console; one "just started": started anyway)
on_loop(m.settings_pick, "start", g.TERMINAL_UI)
left = until(lambda: not m.active and again_on == ["getty@tty1.service"], 5)
kept = m.setting("start")
m.state["settings"]["start"] = "Home screen"
on_loop(m.enter)
again_on.clear()
on_console.get("/state")
by_web = on_loop(m.web_settings_do, {"key": "start", "value": g.TERMINAL_UI})
left_too = until(lambda: not m.active, 5), list(again_on), m.setting("start")
check(f"Terminal UI picked in Settings > At start-up, on the home screen: to it at once, no restart ({left}: the "
      f"home screen's left, and the terminal UI's started on the console), and kept ({kept}); picked on the web "
      f"page, or in the terminal UI itself, with one up on the console already: the home screen's left, nothing "
      f"started over it ({by_web}, {left_too})", left and kept == g.TERMINAL_UI and by_web == {"ok": True}
      and left_too == (True, [], g.TERMINAL_UI))
back_web = on_loop(m.web_settings_do, {"key": "start", "value": "Home screen"})
home_again = until(lambda: m.active, 5), m.view, m.setting("start"), m.term_only()
on_loop(m.leave)
m.state["settings"]["start"] = g.TERMINAL_UI
plain_term = on_loop(m.web_settings_do, {"key": "start", "value": "Terminal"})
plain_term = plain_term, until(lambda: m.active, 0.6), m.term_only()
m.state["settings"]["start"] = "Terminal"
from_plain = on_loop(m.web_settings_do, {"key": "start", "value": "Home screen"}), until(lambda: m.active, 0.6)
m.state["settings"]["start"] = g.TERMINAL_UI
check(f"...and the other way: Home screen picked over it (in the terminal UI's own Settings, or the web page's), and "
      f"the home screen's up at once, this Pietato's own again ({back_web}, {home_again}); the plain Terminal picked "
      f"over it: it stays in the terminal ({plain_term}); and Home screen picked on a Pietato that wasn't the "
      f"terminal UI's: for the next start-up, as ever ({from_plain})", back_web == {"ok": True}
      and home_again == (True, "home", "Home screen", False) and plain_term == ({"ok": True}, False, False)
      and from_plain == ({"ok": True}, False) and not m.active and again_on == [])
ran = []


def fake_run(cmd, **more):
    ran.append(cmd)
    return types.SimpleNamespace(returncode=0 if "fbterm.service" in cmd and fake_run.fbterm else 3)


fake_run.fbterm = True
handheld = REAL_CONSOLE[0](fake_run)
fake_run.fbterm = False
usual_unit = REAL_CONSOLE[0](fake_run)
broken = REAL_CONSOLE[0](lambda cmd, **more: (_ for _ in ()).throw(OSError("no systemctl")))
popped = []
did = REAL_CONSOLE[1]("getty@tty1.service", lambda cmd, **more: popped.append(cmd))
could_not = REAL_CONSOLE[1]("getty@tty1.service", lambda cmd, **more: (_ for _ in ()).throw(OSError("none")))
check(f"what signs you in on the console: fbterm, on a handheld whose kernel has no console on its screen, if it's "
      f"running ({handheld}); else the kernel's own ({usual_unit}; with no word of either: {broken}); it's "
      f"restarted ({popped}), and that it couldn't be is said, not raised ({could_not})",
      handheld == "fbterm.service" and usual_unit == "getty@tty1.service" and broken == "getty@tty1.service"
      and ran[0] == ["systemctl", "is-active", "--quiet", "fbterm.service"] and did is True
      and popped == [["systemctl", "restart", "getty@tty1.service"]] and could_not is False)
# ---- its first screen's weather and prices, through the door ----------------------------------------------------
FETCHED.clear()
m.term_fetching, m.stocks.running, m.crypto.running = False, False, False
unasked = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
unasked.request("GET", "/glance")
no_key = unasked.getresponse().status
unasked.close()
got = T.Pi(("127.0.0.1", PORT), KEY).get("/glance")
wx, mk = got.get("weather") or {}, got.get("markets") or []
some = {k: wx.get(k) for k in ("place", "temp", "unit", "words", "wunit", "wdir", "sunrise")}
check(f"the door's /glance, for the terminal UI's first screen: its key's needed ({no_key}), and it's nothing the "
      f"web page can ask for; the weather as it's kept here ({some}, {len(wx.get('hours') or [])} hours, "
      f"{len(wx.get('days') or [])} days), asked for again if it's due",
      no_key == 401 and "glance" not in webui.PI_GET | webui.PI_POST and wx.get("place") == "Springfield, Illinois"
      and (wx["temp"], wx["unit"], wx["words"], wx["wunit"], wx["wdir"]) == (61.4, "F", WX.wx_words(2)[0], "mph", "W")
      and (wx["feels"], wx["humidity"], wx["wind"], wx["sunrise"], wx["sunset"]) == (59.0, 54, 7.2, "06:32", "16:44")
      and wx["hours"] == [61, 60, 58, 57, 55, 54, 53, 52] and len(wx["days"]) == 5
      and wx["days"][0] == [today, WX.wx_words(2)[0], 64.2, 48.1, 10] and wx["days"][3][4] is None
      and wx["error"] == "" and ASKED_WX[-1] == {"full": True})
check(f"...and your prices, Finance's own ({[r['label'] for r in mk]}): each one's price and how far it's moved "
      f"({mk[0]['price']}, {mk[0]['change']}; a coin's over a day: {mk[3]['change']}), its day as a few points "
      f"({len(mk[0]['hist'])} of 200; {mk[1]['hist']}), when it's from, and whether it couldn't be had "
      f"({[r['tried'] for r in mk]}); and they're fetched from then on ({FETCHED}, {m.term_fetching})",
      [r["label"] for r in mk] == ["AAPL", "AMZN", "TSLA", "BTC", "ETH", "DOGE"]
      and (mk[0]["price"], mk[0]["change"], mk[3]["price"], mk[3]["change"]) == (229.87, 0.87, 91250.0, 0.42)
      and len(mk[0]["hist"]) == TU.TERM_HIST and mk[1]["hist"] == [50.0, 49.0, 48.5] and mk[2]["price"] is None
      and mk[2]["hist"] == [] and abs(mk[0]["at"] - priced) < 1e-6 and [r["tried"] for r in mk][-1] is True
      and FETCHED == ["start"] and m.term_fetching and TU.thinned([1, 2, 3, 4, None, "x"], 2) == [1.5, 3.5])
T.Pi(("127.0.0.1", PORT), KEY).get("/glance")
once = list(FETCHED)
m.term_looked = time.monotonic() - TU.TERM_LOOK_FOR - 1
stopped = until(lambda: FETCHED[-1:] == ["stop"] and not m.term_fetching, 5)
check(f"...asked again: not started twice ({once}); and once it's stopped asking (the terminal UI's off its first "
      f"screen, or gone), the fetching stops: by itself, a while on ({stopped}: {FETCHED})", once == ["start"]
      and stopped and FETCHED == ["start", "stop"])
was_loc = m.state["settings"].pop("location")
none_set = T.Pi(("127.0.0.1", PORT), KEY).get("/glance")["weather"]
lost = new_app()
c = settle(lost)
shown = panels(c).get("Weather")
m.state["settings"]["location"] = was_loc
m.weather.error = "Can't reach the weather service"
stale = panels(settle(new_app())).get("Weather", ("", []))[0]
m.weather.error = None
asks_wx = m.weather.refresh
m.weather.refresh = lambda *a, **k: {}["a forecast that makes no sense"]
odd = T.Pi(("127.0.0.1", PORT), KEY).get("/glance")
m.weather.refresh = asks_wx
m.term_looked = time.monotonic() - TU.TERM_LOOK_FOR - 1
until(lambda: not m.term_fetching, 5)
check(f"no town set for the weather yet: said, in its panel ({none_set}; {shown}); a forecast that couldn't be had "
      f"again: the last one, marked ({stale!r}); one that can't be made sense of at all: said ({odd['weather']}), "
      f"and the prices are there all the same ({len(odd['markets'])})",
      none_set == {"place": "", "error": "No town yet: set one in Weather, on the web page"}
      and shown == ("", ["No town yet: set one in Weather, on the web…"]) and stale == "Springfield, Illinois (stale)"
      and odd["weather"] == {"place": "", "error": "The weather can't be shown just now"}
      and len(odd["markets"]) == 6)
del m.updater.shown
none = m.updater.shown()
check(f"...Update software ({none}): {on_loop(m.web_system_do, {'do': 'update'})}", none or
      on_loop(m.web_system_do, {"do": "update"}) == {"error": "This Pietato can't update itself"})
rows = dict((k, v) for k, _, v in g.SETTINGS if k == "start")
open(g.STATE_FILE, "w").write(json.dumps({"settings": {"start": g.TERMINAL_UI}}))
boots = g.Media()
check(f"At start-up: Terminal UI is one of its choices, after Terminal ({rows['start']}); set to it, Pietato starts in "
      f"the terminal, not on its home screen ({boots.boot_media}, {boots.boot_game})",
      rows["start"] == ["Home screen", "Terminal", "Terminal UI", "Game"] and not boots.boot_media
      and not boots.boot_game and not boots.boot_desktop)

# ---- the thing itself, in a pretend terminal --------------------------------------------------------------------

class Term:
    """A terminal, enough of one: what a program writes to it, as the screen it would show."""

    def __init__(self, cols, rows):
        self.cols, self.rows, self.x, self.y = cols, rows, 0, 0
        self.cells = [[" "] * cols for _ in range(rows)]
        self.pen = (None, None, False, False)          # (the colour of what's written, the colour behind it, bold,
        self.pens = [[self.pen] * cols for _ in range(rows)]   # turned about), and each cell's
        self.cursor_on = True
        self.top, self.bottom = 0, rows - 1            # (the lines that scroll: all of them, till it's told fewer)
        self.left, self.last, self.raw = "", " ", bytearray()
        self.letters = codecs.getincrementaldecoder("utf-8")("replace")   # (a letter can come in two pieces)

    def write(self, char):
        w = 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
        if self.x + w > self.cols:
            self.x, self.y = 0, min(self.y + 1, self.rows - 1)
        self.cells[self.y][self.x] = char
        self.pens[self.y][self.x] = self.pen
        if w == 2:
            self.cells[self.y][self.x + 1] = ""
            self.pens[self.y][self.x + 1] = self.pen
        self.x, self.last = self.x + w, char

    def scroll(self, n, at=None):
        """The lines that scroll (from at down, if that's said), n up: blank ones come in under them (n < 0: down,
        and they come in over them)."""
        top = self.top if at is None else at
        if not self.top <= top <= self.bottom:
            return
        for _ in range(min(abs(n), self.bottom - top + 1)):
            gone, new = (top, self.bottom) if n > 0 else (self.bottom, top)
            del self.cells[gone], self.pens[gone]
            self.cells.insert(new, [" "] * self.cols)
            self.pens.insert(new, [(None, self.pen[1], False, False)] * self.cols)

    def down(self):
        """A line down: at the foot of the lines that scroll, they scroll instead."""
        if self.y == self.bottom:
            self.scroll(1)
        else:
            self.y = min(self.y + 1, self.rows - 1)

    def wipe(self, y, x0, x1):
        """Cells cleared: blank, in the colour behind what's being written (as xterm and a console clear them)."""
        n = len(self.cells[y][x0:x1])
        self.cells[y][x0:x1] = [" "] * n
        self.pens[y][x0:x1] = [(None, self.pen[1], False, False)] * n

    def sgr(self, nums):
        fg, bg, bold, rev = self.pen
        i = 0
        while i < len(nums):
            v = nums[i]
            if v == 0:
                fg, bg, bold, rev = None, None, False, False
            elif v in (1, 22):
                bold = v == 1
            elif v in (7, 27):
                rev = v == 7
            elif 30 <= v <= 37 or 90 <= v <= 97:
                fg = v - 30 if v < 90 else v - 82
            elif 40 <= v <= 47 or 100 <= v <= 107:
                bg = v - 40 if v < 100 else v - 92
            elif v == 39:
                fg = None
            elif v == 49:
                bg = None
            elif v in (38, 48) and nums[i + 1:i + 2] == [5] and i + 2 < len(nums):
                fg, bg = (nums[i + 2], bg) if v == 38 else (fg, nums[i + 2])
                i += 2
            i += 1
        self.pen = (fg, bg, bold, rev)

    def feed(self, data):
        self.raw += data
        text = self.left + self.letters.decode(data)
        i, n = 0, len(text)
        while i < n:
            ch = text[i]
            if ch == "\x1b":
                m_ = re.match(r"\x1b(\[[0-9;?>=]*[A-Za-z@`]|\][^\x07\x1b]*(\x07|\x1b\\)|[()][0-9A-Za-z]|[=>78DMEc])",
                              text[i:])
                if not m_:
                    if n - i < 40:                     # (the rest of it hasn't come yet)
                        break
                    i += 1
                    continue
                self.escape(m_.group(0))
                i += len(m_.group(0))
                continue
            if ch == "\r":
                self.x = 0
            elif ch == "\n":
                self.down()
            elif ch == "\b":
                self.x = max(0, self.x - 1)
            elif ch == "\t":                          # (on to the next of a tab's stops, eight cells apart)
                self.x = min((self.x // 8 + 1) * 8, self.cols - 1)
            elif ch >= " ":
                self.write(ch)
            i += 1
        self.left = text[i:]

    def escape(self, seq):
        if not seq.startswith("\x1b["):
            if seq == "\x1bM":                        # (a line up: at the top of the lines that scroll, they do)
                if self.y == self.top:
                    self.scroll(-1)
                else:
                    self.y = max(self.y - 1, 0)
            elif seq in ("\x1bD", "\x1bE"):          # (a line down; and to its start)
                self.down()
                self.x = 0 if seq == "\x1bE" else self.x
            return
        nums = [int(v) if v.isdigit() else 0 for v in seq[2:-1].lstrip("?>=").split(";")]
        n, end = (nums[0] or 1), seq[-1]
        if seq[2:3] in ("?", ">", "="):
            if seq[2:3] == "?" and 25 in nums and end in "hl":   # (its cursor shown, or not)
                self.cursor_on = end == "h"
            return
        if end in "Hf":
            self.y = min(max((nums[0] or 1) - 1, 0), self.rows - 1)
            self.x = min(max((nums[1] if len(nums) > 1 else 1) - 1, 0), self.cols - 1)
        elif end in "ABCD":
            dx, dy = {"A": (0, -n), "B": (0, n), "C": (n, 0), "D": (-n, 0)}[end]
            self.x, self.y = min(max(self.x + dx, 0), self.cols - 1), min(max(self.y + dy, 0), self.rows - 1)
        elif end == "G":
            self.x = min(n - 1, self.cols - 1)
        elif end in "EF":                              # (the start of a line, so many down or up)
            self.x, self.y = 0, min(max(self.y + (n if end == "E" else -n), 0), self.rows - 1)
        elif end in "IZ":                              # (so many of a tab's stops on, or back)
            for _ in range(n):
                self.x = min((self.x // 8 + 1) * 8, self.cols - 1) if end == "I" else max(0, (self.x - 1) // 8 * 8)
        elif end == "r":                               # (the lines that scroll: from one to another; its cursor home)
            top, bottom = (nums[0] or 1) - 1, (nums[1] if len(nums) > 1 and nums[1] else self.rows) - 1
            if 0 <= top < bottom < self.rows:
                self.top, self.bottom, self.x, self.y = top, bottom, 0, 0
        elif end in "ST":                              # (...scrolled so many lines up, or down)
            self.scroll(n if end == "S" else -n)
        elif end in "LM":                              # (so many lines put in where the cursor is, or taken out)
            self.scroll(-n if end == "L" else n, self.y)
        elif end == "d":
            self.y = min(n - 1, self.rows - 1)
        elif end == "m":
            self.sgr(nums)
        elif end == "J":                               # (from the cursor on, up to it, or all of the screen)
            for y in range(self.rows):
                if nums[0] == 2 or (y > self.y if nums[0] == 0 else y < self.y):
                    self.wipe(y, 0, self.cols)
            if nums[0] != 2:
                self.wipe(self.y, *((self.x, self.cols) if nums[0] == 0 else (0, self.x + 1)))
        elif end == "K":                               # (...of the line)
            self.wipe(self.y, *{0: (self.x, self.cols), 1: (0, self.x + 1)}.get(nums[0], (0, self.cols)))
        elif end == "X":
            self.wipe(self.y, self.x, self.x + n)
        elif end == "b":
            for _ in range(n):
                self.write(self.last)

    def line(self, y):
        return "".join(self.cells[y]).rstrip()

    def text(self):
        return "\n".join(self.line(y) for y in range(self.rows))


class Shown:
    """The terminal UI, started for real in a pretend terminal: its keys typed, its screen read."""

    def __init__(self, cols=80, rows=24, term="xterm-256color", args=(), env=None, lang="C.UTF-8", program=None):
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.term = Term(cols, rows)
        self.was = self.left = termios.tcgetattr(slave)   # (how the terminal is before it, and as it's left)
        self.proc = subprocess.Popen(
            [sys.executable, program or ROOT + "/pitato/tui.py", *args], stdin=slave, stdout=slave, stderr=slave,
            start_new_session=True,
            env={**os.environ, "TERM": term, "LANG": lang, "LC_ALL": lang, "PIETATO_CONTROL": f"127.0.0.1:{PORT}",
                 "PIETATO_KEY": KEY, "PIETATO_HOME": HOME, "PIETATO_STATE": LENGTHS, "PYTHONDONTWRITEBYTECODE": "1",
                 "PIETATO_PREFS": S + "/kept-for-the-real-one.json", "PIETATO_PROC": ROOTED,
                 **(env or {})})
        os.close(slave)

    def read(self, secs=0.05):
        end = time.monotonic() + secs
        while True:
            left = end - time.monotonic()
            r, _, _ = select.select([self.master], [], [], max(left, 0))
            if not r:
                return
            try:
                data = os.read(self.master, 65536)
            except OSError:
                return
            if not data:
                return
            self.term.feed(data)

    def until(self, cond, secs=15.0):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            self.read(0.05)
            if cond(self.term):
                return True
        return cond(self.term)

    def quiet(self, secs=0.25, most=5.0):
        """What it's still drawing, read: till nothing more has come for a moment (what's looked at next is all of
        it, not the first half of something being drawn)."""
        end = time.monotonic() + most
        while time.monotonic() < end:
            r, _, _ = select.select([self.master], [], [], secs)
            if not r:
                return
            try:
                data = os.read(self.master, 65536)
            except OSError:
                return
            if not data:
                return
            self.term.feed(data)

    def type(self, keys):
        os.write(self.master, keys.encode())

    def resize(self, cols, rows):
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        old = self.term
        self.term = Term(cols, rows)
        self.term.raw, self.term.letters, self.term.left = old.raw, old.letters, old.left
        self.term.cursor_on = old.cursor_on            # (in sight or not: as it was, a new size doesn't say)
        os.killpg(self.proc.pid, signal.SIGWINCH)

    def end(self, secs=15.0):
        try:
            code = self.proc.wait(secs)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            code = None
        self.read(0.1)
        self.left = termios.tcgetattr(self.master)
        os.close(self.master)
        return code


def keep_real(name, t):
    """A pretend terminal's screen kept, to look at: its characters, and what each is drawn with."""
    json.dump({"cells": t.cells, "pens": t.pens}, open(f"{S}/{name}.json", "w"))


DOWN, LEFT, RIGHT, ENTER, ESC, TAB = "\x1bOB", "\x1bOD", "\x1bOC", "\r", "\x1b", "\t"
on_loop(m.stop)
on_loop(m.set_setting, "clock", "12-hour")
on_loop(m.set_setting, "name", "Den")
on_loop(m.set_setting, "accent", "Gold")
GOLD = dict(g.ACCENTS)["Gold"]
gold = T.colour_256(GOLD)
sheet = new_app(machine=T.Machine(root=ROOTED))
c = settle(sheet)
real = Shown()
up = real.until(lambda t: t.line(2).startswith("CPU ─") and "Weather ─" in t.text() and "AAPL" in t.text()
                and t.line(0).startswith("Den  ") and t.pens[0][0][0] == gold and "enter menu" in t.line(23))
real.read(0.4)
c = settle(sheet)                                      # (drawn again: the two at the same moment, near enough)
art = sheet.art_rect


def still(cells, y):
    """A line of the first screen as it's drawn, without its art (which moves), and without the clock."""
    row = list(cells[y])
    if art and art[0] <= y < art[0] + art[3]:
        row[art[1]:art[1] + art[2]] = [" "] * art[2]
    return "".join(row[:56] if y == 0 else row).rstrip()


same = [y for y in range(24) if still(real.term.cells, y) != still(c.cells, y)]
moving = sum(ch != " " for y in range(art[0], art[0] + art[3])
             for ch in real.term.cells[y][art[1]:art[1] + art[2]]) if art else 0
check(f"started for real, in a terminal 80 by 24 (xterm-256color): the first screen, as its sheet of characters has "
      f"it, line for line but for its art, which moves ({real.term.line(3)[:33]!r}; lines that differ: {same}); the "
      f"art in its room ({moving} cells of it), and this machine's numbers its own (read here: "
      f"{real.term.line(0)[:24]!r})", up and same == [] and real.term.line(0).startswith("Den  ·  Pretend OS 12")
      and "battery 84% charging   " in real.term.line(0) and len(real.term.line(0)) == 80 and moving > 20
      and b"\x1b[?1049h" in real.term.raw)
pens = [row[:] for row in real.term.pens]
keep_real("real_first", real.term)
ram = next((y for y in range(24) if real.term.line(y).startswith("ram ")), 0)
ux, uy = next(((x, y) for y in range(24) for x in range(80) if real.term.cells[y][x] == "▲"), (0, 0))
dx, dy = next(((x, y) for y in range(24) for x in range(80) if real.term.cells[y][x] == "▼"), (0, 0))
check(f"...in the accent's own colour, the nearest of the terminal's 256 (Gold: {gold}): its name in it, and bold "
      f"({pens[0][0]}); a heading white and bold ({pens[2][0]}), the line beside it grey ({pens[2][4]}); a bar "
      f"white, what's left of its line grey ({pens[ram][5]}, {pens[ram][10]}); a price that's up green, one that's "
      f"down red ({pens[uy][ux]}, {pens[dy][dx]}); what the keys do, grey ({pens[23][0]}); and the terminal's own "
      f"cursor out of sight ({not real.term.cursor_on})", pens[0][0] == (gold, None, True, False)
      and pens[2][0] == (255, None, True, False) and pens[2][4] == (244, None, False, False)
      and real.term.cells[ram][5] == "━" and pens[ram][5] == (255, None, False, False)
      and real.term.cells[ram][10] == "─" and pens[ram][10] == (244, None, False, False)
      and pens[uy][ux] == (78, None, False, False) and pens[dy][dx] == (167, None, False, False)
      and pens[23][0] == (244, None, False, False) and not real.term.cursor_on)
real.type(ENTER)
menu = real.until(lambda t: "┌─ Launch ─" in t.text() and "› Music" in t.text() and "└─ enter open" in t.text())
real.read(0.4)
by = next((y for y in range(24) if "┌" in real.term.cells[y]), 0)
bx = real.term.cells[by].index("┌") if "┌" in real.term.cells[by] else 0
pens = [row[:] for row in real.term.pens]
keep_real("real_menu", real.term)
real.type(ENTER)
music = real.until(lambda t: t.line(0).startswith("Music ─") and "Sunday Loop" in t.text())
real.quiet()
c = to(sheet, "music")
same = [y for y in range(24) if real.term.line(y) != c.line(y)]
check(f"its keys, as a terminal sends them: Enter brings the menu up, in its box over the first screen ({menu}: its "
      f"corner grey, {pens[by][bx]}; its name white and bold, {pens[by][bx + 3]}; the mark of the row it's on the "
      f"accent's, {pens[by + 3][bx + 3]}, and that row bold, {pens[by + 3][bx + 5]}); Enter again: Music, drawn as "
      f"its sheet has it, line for line ({real.term.line(0)[:8]!r}...; lines that differ: {same})", menu and music
      and same == [] and pens[by][bx] == (244, None, False, False) and pens[by][bx + 3] == (255, None, True, False)
      and pens[by + 3][bx + 3] == (gold, None, False, False) and pens[by + 3][bx + 5] == (None, None, True, False)
      and pens[by + 4][bx + 5] == (None, None, False, False))
real.type(DOWN * 5 + ENTER)
played = until(lambda: m.cur is not None and m.cur["title"] == "Night Drive")
shown = real.until(lambda t: t.line(22).startswith("  ♪ Night Drive") and t.cells[8][2] == "›")
real.quiet()
pens = [row[:] for row in real.term.pens]
keep_real("real_playing", real.term)
check(f"...down to a song, Enter: it plays ({played}), the Pi in the terminal still, and the screen says so "
      f"({real.term.line(22)[:16]!r}); the mark beside the row it's on the accent's, its name bold ({pens[8][2]}, "
      f"{pens[8][4]})", played and shown and not m.active and pens[8][2] == (gold, None, False, False)
      and pens[8][4] == (None, None, True, False) and pens[7][4] == (None, None, False, False))
real.type(TAB)
now = real.until(lambda t: t.line(0).startswith("Now playing ─") and "enter pause" in t.line(23)
                 and t.line(19).startswith("  playing"))
PretendEar.hears = tuple(round(1.0 - k / 31, 4) for k in range(32))
bars = real.until(lambda t: t.cells[16][2] == t.cells[16][3] == "█" and t.cells[16][4] == " "
                  and t.cells[16][74] != " " and t.cells[6][2] == "█", 8)
drawn = real.term.pens[16][2], real.term.line(16)[:14], real.term.line(18)[:6], real.term.line(4)
real.type(" ")
paused = until(lambda: m.paused) and real.until(lambda t: t.line(19).startswith("  paused") and "enter play " in
                                                t.line(23))
fallen = real.until(lambda t: all(t.line(y) == "" for y in range(4, 18)), 8)
PretendEar.hears = None
real.quiet()
red = real.term.pens[19][2]
check(f"...Tab: Now playing ({now}), and its bars, moving with what media mode hears ({bars}: {drawn[1]!r}... in the "
      f"accent's colour, {drawn[0]}), between the song and how far in it is ({drawn[2]!r}); Space pauses, said in "
      f"red ({paused}, {red}), and they fall away ({fallen})", now and bars and drawn[0] == (gold, None, False, False)
      and drawn[1].startswith("  ██ ██ ██ ") and re.fullmatch(r"  \d:\d\d", drawn[2]) and drawn[3] == ""
      and paused and red == (167, None, False, False) and fallen)
real.type(ESC)
back = real.until(lambda t: t.line(0).startswith("Music ─") and t.line(22).startswith("  paused: Night Drive"), 6)
check(f"...Esc on its own goes back at once, to where Tab came from ({back})", back)
real.type("/lo")
finding = real.until(lambda t: t.line(21).startswith("  / lo_") and t.line(21).endswith("1 of 7"))
real.quiet()
drawn = real.term.cells[21][6], real.term.pens[21][6], real.term.pens[21][4], real.term.cursor_on
real.type(LEFT)
lit = real.until(lambda t: t.cells[21][5] == "o" and t.pens[21][5][:2] == (16, gold) and t.cells[21][6] == " ")
unseen = not real.term.cursor_on
real.type(ESC)
gave_up = real.until(lambda t: t.line(21) == "" and "Night Drive" in t.text(), 6)
check(f"where the next letter goes, in a line being typed (/lo, in Music: one of the seven things there has it in "
      f"its name, the gap between them not counted): drawn, a line under it in the accent ({drawn}), or the letter "
      f"it's on with the accent behind it ({lit}); the terminal's own cursor, which blinks, out of sight all along "
      f"({unseen}); Esc gives the search up ({gave_up})", finding
      and drawn == ("_", (gold, None, False, False), (None, None, True, False), False) and lit and unseen and gave_up)
real.type(ESC)
home = real.until(lambda t: t.line(0).startswith("Den  "), 6)
real.resize(40, 15)
narrow = real.until(lambda t: t.line(0).startswith("Den ") and t.line(0).endswith("M") and len(t.line(2)) == 40
                    and t.line(2).startswith("CPU ─") and t.line(14).endswith("page 1/3"))
turned = real.term.line(2), real.term.line(14)[-8:]
real.type(RIGHT)
paged = real.until(lambda t: t.line(2).startswith("Weather ─") and t.line(14).endswith("page 2/3"), 6)
real.type(LEFT)
check(f"Esc again: the first screen ({home}); the terminal made smaller (40 by 15): drawn again to fit, a page at a "
      f"time ({turned}); right, the next ({paged})", home and narrow and paged and not real.term.cursor_on)
real.type("\x03")
asked_c = real.until(lambda t: "Leave Pietato's terminal UI?" in t.text(), 6)
real.type(ESC)
stays = real.until(lambda t: "Leave Pietato's terminal UI?" not in t.text(), 6) and real.proc.poll() is None
real.type("q")
real.until(lambda t: "Leave Pietato's terminal UI?" in t.text(), 6)
real.type(ENTER)
code = real.end()
check(f"Ctrl+C asks, as q does, and doesn't stop it ({asked_c}, {stays}); q, then Enter: it's gone ({code}), the "
      f"terminal as it was before it: what was on it back, its cursor too ({real.term.cursor_on}), and typing into "
      f"it as it was ({real.left == real.was})", asked_c and stays and code == 0
      and b"\x1b[?1049l" in real.term.raw[-80:] and real.term.cursor_on and real.left == real.was)
on_loop(m.stop)
on_loop(m.set_setting, "name", "Den’s… Pi")
con = Shown(term="linux")
up = con.until(lambda t: t.line(2).startswith("CPU --") and "AAPL" in t.text() and "enter menu" in t.line(23)
               and "Den" in t.line(0))
con.read(0.4)
named = con.term.line(0)[:11]
first = [row[:] for row in con.term.pens]
on_dash = con.term.text()
keep_real("real_console", con.term)
on_loop(m.set_setting, "name", "Den")
con.type(ENTER)
menu = con.until(lambda t: "+- Launch -" in t.text() and "> Music" in t.text())
con.type(ENTER + "\x1b[B" * 5 + ENTER)                 # (a console's own down)
until(lambda: m.cur is not None and m.cur["title"] == "Night Drive")
mark = con.until(lambda t: t.line(22).startswith("  * Night Drive") and t.cells[8][2] == ">")
con.quiet()
pens = [row[:] for row in con.term.pens]
in_music = con.term.text()
keep_real("real_console_music", con.term)
PretendEar.hears = tuple(round(1.0 - k / 31, 4) for k in range(32))
con.type(TAB)
bars = con.until(lambda t: t.line(0).startswith("Now playing -") and t.line(16).startswith("  ## ## ## ")
                 and t.cells[16][74] != " ", 8)
in_now = con.term.text()
bar_pen = con.term.pens[16][2]
keep_real("real_console_now", con.term)
PretendEar.hears = None
con.type(TAB)
con.until(lambda t: t.line(0).startswith("Music -") and t.line(22).startswith("  * Night Drive"), 6)
con.quiet()
con.type("/lo\x1b[D")
lit = con.until(lambda t: t.cells[21][5] == "o" and t.pens[21][5][:2] == (0, 3))
con.type(ESC)
con.until(lambda t: t.line(21) == "", 6)
con.type("q")
con.until(lambda t: "Leave Pietato's terminal UI?" in t.text(), 6)
con.type(ENTER)
code = con.end()
check(f"as the Pi's own console (linux: eight colours; and here, a pretend one, no word of what its typeface has): "
      f"drawn with ASCII alone, the first screen ({on_dash.splitlines()[2][:16]!r}), the menu ({menu}) and a list "
      f"({con.term.line(22)[:15]!r}, {con.term.line(0)[:8]!r}); a name with marks in it, written with ones it has "
      f"({named!r}); Now playing's bars too ({bars}: {in_now.splitlines()[16][:14]!r}, {bar_pen})", up and menu
      and mark and code == 0 and all(ord(ch) < 128 for ch in on_dash + in_music + in_now) and bars
      and bar_pen == (3, None, True, False)
      and on_dash.splitlines()[2].startswith("CPU --") and con.term.line(0).startswith("Music --")
      and named == "Den's... Pi")
check(f"...the accent the nearest of its eight (Gold: yellow, {T.colour_8(GOLD)}): its name in it, and bold "
      f"({first[0][0]}), the mark beside a row too ({pens[8][2]}); where the next letter goes, black on it ({lit}); "
      f"a heading white and bold ({first[2][0]}); and the console left as it was ({con.left == con.was})",
      first[0][0] == (3, None, True, False) and pens[8][2] == (3, None, True, False)
      and pens[8][4] == (None, None, True, False) and first[2][0] == (7, None, True, False) and lit
      and con.left == con.was)
on_loop(m.stop)
plain = Shown(term="vt100", lang="C")
up = plain.until(lambda t: t.line(2).startswith("CPU --") and "AAPL" in t.text() and "enter menu" in t.line(23))
plain.read(0.4)
first = [row[:] for row in plain.term.pens]
keep_real("real_plain", plain.term)
plain.type(ENTER)
menu = plain.until(lambda t: "+- Launch -" in t.text() and "> Music" in t.text())
plain.type(ENTER)
plain.until(lambda t: t.line(0).startswith("Music -") and "Sunday Loop" in t.text())
plain.type(DOWN * 2 + ENTER)
sung = plain.until(lambda t: t.line(0).endswith("~/Music/Albums") and "?????" in t.text() and "Low Tide" in t.text(),
                   6)
plain.quiet()
albums = plain.term.line(7)
plain.type("/lo" + LEFT)
lit = plain.until(lambda t: t.cells[21][5] == "o" and t.pens[21][5] == (None, None, False, True))
plain.type(ESC)
plain.until(lambda t: t.line(21) == "", 6)
plain.type("q")
plain.until(lambda t: "Leave Pietato's terminal UI?" in t.text(), 6)
plain.type(ENTER)
code = plain.end()
ascii_only = all(b < 128 for b in plain.term.raw)
check(f"a terminal that isn't in UTF-8 (and has no colours): ASCII, and nothing else sent to it ({ascii_only}; "
      f"{plain.term.line(0)[:10]!r}), a song with a name it can't show a ? for each letter of it ({albums.strip()!r}); "
      f"its name and its headings bold ({first[0][0]}, {first[2][0]}); where the next letter goes, the letter and "
      f"what's behind it turned about ({lit})", up and menu and sung and ascii_only and code == 0
      and albums.strip() == "?????" and first[0][0] == (None, None, True, False)
      and first[2][0] == (None, None, True, False) and lit and plain.left == plain.was)
on_loop(m.stop)
newer = Shown(term="nonesuch-256color")
up = newer.until(lambda t: "AAPL" in t.text() and "enter menu" in t.line(23) and t.line(2).startswith("CPU ─")
                 and t.pens[0][0][0] == gold)
newer.type("q" + ENTER)
code = newer.end()
check(f"a terminal the Pi has no notes on (a newer one's, over SSH: TERM=nonesuch-256color): drawn as an xterm's, "
      f"which they nearly all are at heart ({up}, {code}), not given up on ({bytes(newer.term.raw[:60])!r})",
      up and code == 0 and b"Traceback" not in newer.term.raw and newer.left == newer.was)
abroad = Shown(lang="en_ZZ.UTF-8")
up = abroad.until(lambda t: "AAPL" in t.text() and "enter menu" in t.line(23) and t.line(2).startswith("CPU ─"))
abroad.type(ENTER)
abroad.until(lambda t: "› Music" in t.text())
abroad.type(ENTER)
abroad.until(lambda t: t.line(0).startswith("Music ─") and "Sunday Loop" in t.text())
abroad.type(DOWN * 2 + ENTER)
sung = abroad.until(lambda t: "日本語の歌" in t.text().replace("\n", ""), 6)
abroad.type("q" + ENTER)
code = abroad.end()
check(f"a language asked for that the Pi hasn't got (over SSH, from a computer set up another way: en_ZZ.UTF-8), "
      f"which says it's in UTF-8: its marks and letters as they are ({up}, {sung}), not ASCII alone", up and sung
      and code == 0)
dropped = Shown()
up = dropped.until(lambda t: t.line(2).startswith("CPU ─"))
os.close(dropped.master)                               # (its terminal gone: an SSH that drops, with no word of it)
try:
    code = dropped.proc.wait(15)
except subprocess.TimeoutExpired:                      # (left there, asking a terminal that isn't for keys)
    code = "still there"
    dropped.proc.kill()
check(f"its terminal gone from under it (an SSH that drops, where nothing tells it so): it goes too, not left "
      f"going round for good with a whole CPU ({code})", up and code == 0)
on_loop(m.stop)
tree = S + "/proc-like"


def runs(pid, comm, parent):
    os.makedirs(f"{tree}/{pid}", exist_ok=True)
    open(f"{tree}/{pid}/comm", "w").write(comm + "\n")
    open(f"{tree}/{pid}/stat", "w").write(f"{pid} ({comm}) S {parent} {pid} {pid} 0 -1 4194560 0 0 0 0 0 0\n")


runs(10, "systemd", 1)
runs(20, "fbterm", 10)
runs(30, "login", 20)
runs(40, "bash", 30)
runs(50, "my (odd) name", 40)
runs(60, "sshd", 10)
runs(70, "bash", 60)
infos = S + "/terminfo-like"
os.makedirs(infos + "/f")
os.makedirs(infos + "/78")
open(infos + "/f/fbterm", "w").close()
open(infos + "/78/xterm-odd", "w").close()
check(f"fbterm (a handheld's terminal on its screen, where its kernel has no console of its own): this is in it when "
      f"fbterm's somewhere up the line of programs that started it ({T.under_fbterm(40, tree)}, "
      f"{T.under_fbterm(50, tree)}: through a program with an odd name too), not otherwise "
      f"({T.under_fbterm(70, tree)}, {T.under_fbterm(999, tree)}); and whether this machine has notes on a terminal "
      f"by a name "
      f"({T.has_terminfo('fbterm', [infos])}, {T.has_terminfo('xterm-odd', [infos])}, "
      f"{T.has_terminfo('nonesuch', [infos])})", T.under_fbterm(40, tree) and T.under_fbterm(50, tree)
      and T.under_fbterm(30, tree) and not T.under_fbterm(70, tree) and not T.under_fbterm(999, tree)
      and not T.under_fbterm(10, tree) and T.has_terminfo("fbterm", [infos]) and T.has_terminfo("xterm-odd", [infos])
      and not T.has_terminfo("nonesuch", [infos]) and T.on_console(0, True) and not T.on_console(-1))
m.term_seen_at = -1e9
hand = Shown(term="linux", env={"PIETATO_FBTERM": "1"})
up = hand.until(lambda t: t.line(2).startswith("CPU ─") and "AAPL" in t.text() and "enter menu" in t.line(23)
                and "·" in t.line(0))
hand.read(0.4)
marks = hand.term.line(2)[:6], "▲" in hand.term.text(), "━" in hand.term.text()
seen = time.monotonic() - m.term_seen_at
hand.type("\x1b[[A")                                   # (F1, as the Linux console and fbterm send it: HOME's key)
hand.type(ENTER)
hand.until(lambda t: "┌─ Launch ─" in t.text())
hand.type("\x1b[[A")
shut = hand.until(lambda t: "┌─ Launch ─" not in t.text() and t.line(2).startswith("CPU ─"), 6)
hand.type("q" + ENTER)
code = hand.end()
m.term_seen_at = -1e9
far = Shown(term="linux")
far.until(lambda t: t.line(2).startswith("CPU --") and "enter menu" in t.line(23))
unseen = m.term_seen_at
far.type("q" + ENTER)
far.end()
check(f"in fbterm, which says it's the Linux console but draws what that can't: every mark, not ASCII alone "
      f"({marks}); it's on the machine's own screen, and says so in all it asks of media mode ({seen:.2f} s ago; one "
      f"in a terminal that isn't: {unseen < 0}); F1, HOME's key there: its first screen, the menu given up ({shut})",
      up and marks == ("CPU ──", True, True) and 0 <= seen < 3 and unseen == -1e9 and shut and code == 0
      and hand.left == hand.was)
os.makedirs(S + "/installed")
ITS_OWN = S + "/installed/tui.py"                      # (a copy of it, as setup.sh installs one)
code_was = open(ROOT + "/pitato/tui.py").read().replace("CODE_OLD = 300.0 ", "CODE_OLD = 2.0   ")
code_new = code_was.replace('[("enter", "menu")]', '[("enter", "the new menu")]')
open(ITS_OWN, "w").write(code_was)
kept = Shown(program=ITS_OWN)
up = kept.until(lambda t: t.line(2).startswith("CPU ─") and "enter menu" in t.line(23))
kept.type(ENTER + ENTER)
in_app = kept.until(lambda t: "Shuffle all" in t.text())
open(ITS_OWN + ".new", "w").write(code_new)
os.replace(ITS_OWN + ".new", ITS_OWN)
newer = kept.until(lambda t: t.line(2).startswith("CPU ─") and "enter the new menu" in t.line(23), 30)
kept.quiet()
whole = kept.term.line(0)[:3], "Shuffle all" in kept.term.text(), kept.proc.poll()
kept.type(ENTER)
menu = kept.until(lambda t: "┌─ Launch ─" in t.text())
kept.type(ESC)
kept.until(lambda t: "┌─ Launch ─" not in t.text())
kept.type("q" + ENTER)
code = kept.end()
check(f"...for real, in a terminal: another file put where its own is (as an update does), and it goes on as that "
      f"one in the same terminal ({newer}: what the new one says its keys do), from its first screen, drawn whole "
      f"({whole}); its keys work ({menu}), and it leaves the terminal as it found it ({code})",
      up and in_app and code_was != code_new and "CODE_OLD = 2.0" in code_was and newer
      and whole == ("Den", False, None) and menu and code == 0 and kept.left == kept.was)
state = S + "/at-start.json"
open(state, "w").write('{"settings": {"start": "Home screen"}}')
not_set = Shown(args=["--at-start"], env={"PIETATO_STATE": state})
code = not_set.end()
quiet = bytes(not_set.term.raw)
open(state, "w").write('{"settings": {"start": "Terminal UI"}}')
at_start = Shown(args=["--at-start"], env={"PIETATO_STATE": state})
up = at_start.until(lambda t: t.line(2).startswith("CPU ─") and "enter menu" in t.line(23))
at_start.type("q" + ENTER)
check(f"pietato --at-start (what the console runs as you sign in): nothing, unless Settings > At start-up is "
      f"Terminal UI ({code}, {quiet!r}); then it starts ({up})", code == 0 and quiet == b"" and up
      and at_start.end() == 0)
dumb = Shown(term="dumb")
code = dumb.end()
said = bytes(dumb.term.raw).decode().strip()
check(f"a terminal that can't put a letter where it's told to (Emacs's own: dumb): it says so and stops ({code}: "
      f"{said!r}), nothing scrawled on it", code == 1 and said.startswith("pietato: this terminal (dumb) can't be "
                                                                        "drawn in") and "\x1b" not in said)
ran = REAL_RUN([sys.executable, ROOT + "/pitato/tui.py"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
helped = REAL_RUN([sys.executable, ROOT + "/pitato/tui.py", "--help"], capture_output=True, text=True)
wrong = REAL_RUN([sys.executable, ROOT + "/pitato/tui.py", "--nonsense"], capture_output=True, text=True)
check(f"not in a terminal: it says so ({ran.returncode}, {ran.stderr.strip()!r}); --help says what it takes; anything "
      f"else, the same in short ({wrong.returncode})", ran.returncode == 1
      and ran.stderr.strip() == "pietato: this needs a terminal" and helped.returncode == 0
      and "--at-start" in helped.stdout and wrong.returncode == 2 and "--at-start" in wrong.stderr)

# ---- setup.sh puts it in: the pietato command, and its start on the console ------------------------------------------
setup = open(ROOT + "/setup.sh").read()


def written(text, to):
    """What a script writes to a file (cat > the file <<'TAG' ... TAG): those lines."""
    start = text.index(f"cat > {to} <<'")
    first, rest = text[start:].split("\n", 1)
    tag = first[first.index("<<'") + 3:-1]
    return rest[:rest.index(f"\n{tag}\n") + 1]


command = written(setup, "/usr/local/bin/pietato")
hook = written(setup, "/etc/profile.d/pietato.sh")
BIN = S + "/bin"
os.makedirs(BIN)
check(f"setup.sh puts tui.py where the pietato command runs it from, by itself (not in among media mode's own files), "
      f"and the command where a terminal finds it ({command.splitlines()[-1]!r})",
      'install -m 644 "$HERE/pitato/tui.py" /usr/local/share/pitato/tui.py\n' in setup
      and command.splitlines()[0] == "#!/bin/sh"
      and command.splitlines()[-1] == 'exec /usr/bin/python3 /usr/local/share/pitato/tui.py "$@"'
      and "chmod 755 /usr/local/bin/pietato\n" in setup and "chmod 644 /etc/profile.d/pietato.sh\n" in setup
      and setup.index('step "Installing the terminal UI') > setup.index('step "Installing the controller and media')
      and "install -d /usr/local/share/pitato /etc/profile.d\n" in setup)
put = setup[setup.index('cmp -s "$HERE/pitato/tui.py" '):setup.index("cat > /usr/local/bin/pietato")]
assert put.count("\n") == 2 and put.count("/usr/local/share/pitato/tui.py") == 2, put   # (those two lines, no more)
os.makedirs(S + "/set-up/from/pitato")
os.makedirs(S + "/set-up/to")
PUT = put.replace("/usr/local/share/pitato", S + "/set-up/to")


def set_up(words):
    """setup.sh's own lines that put tui.py in its place, run: with these words as tui.py. What tells the file there
    from another, and what it says."""
    open(S + "/set-up/from/pitato/tui.py", "w").write(words)
    ran = REAL_RUN(["bash", "-c", "set -e\nHERE=" + S + "/set-up/from\n" + PUT], capture_output=True, text=True)
    return T.code_mark(S + "/set-up/to/tui.py"), open(S + "/set-up/to/tui.py").read(), ran.returncode


first_put = set_up("one")
time.sleep(0.05)
same_put = set_up("one")
new_put = set_up("two")
check(f"...and leaves it as it is when it's the same one (an update that hasn't changed it: a terminal UI that's "
      f"running isn't started again for nothing): put there ({first_put[1:]}), the same one put again "
      f"({same_put[0] == first_put[0]}), another ({new_put[1:]}, {new_put[0] != first_put[0]})",
      first_put[1:] == ("one", 0) and same_put == first_put and new_put[1:] == ("two", 0)
      and new_put[0] != first_put[0] and "install -m 644" in put)
open(BIN + "/pietato-as-set-up", "w").write(command.replace("/usr/bin/python3", sys.executable)
                                             .replace("/usr/local/share/pitato/tui.py", ROOT + "/pitato/tui.py"))
os.chmod(BIN + "/pietato-as-set-up", 0o755)
helped = REAL_RUN([BIN + "/pietato-as-set-up", "--help"], capture_output=True, text=True)
wrong = REAL_RUN([BIN + "/pietato-as-set-up", "--nonsense"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
bare = REAL_RUN([BIN + "/pietato-as-set-up"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
check(f"...the command, run: what's typed after it reaches the terminal UI ({helped.returncode}, {wrong.returncode}), "
      f"and nothing does when nothing's typed ({bare.returncode}: {bare.stderr.strip()!r})", helped.returncode == 0
      and "--at-start" in helped.stdout and wrong.returncode == 2 and bare.returncode == 1
      and bare.stderr.strip() == "pietato: this needs a terminal")
RAN = S + "/ran.log"
open(BIN + "/pietato", "w").write(f'#!/bin/sh\necho "$@" >> {RAN}\n')
open(BIN + "/systemctl", "w").write(f'#!/bin/sh\necho "$@" >> {S}/systemctl.log\n[ -e {S}/pietato-on ]\n')
for name in ("pietato", "systemctl"):
    os.chmod(f"{BIN}/{name}", 0o755)
on_loop(m.set_setting, "start", g.TERMINAL_UI)
on_loop(m.save_state)                                         # (the settings file, as media mode writes it)


def signs_in(shell="sh", tty=True, start=g.TERMINAL_UI, on=True, by=None, command=True, other_tty=False,
             under=None):
    """A shell signing someone in, with setup.sh's start on the console in it (the console's terminal a pretend one
    here, the settings file and the commands this test's): (was the terminal UI started, and how; what was said)."""
    for f in (RAN, S + "/pietato-on", S + "/systemctl.log"):
        if os.path.exists(f):
            os.remove(f)
    if on:
        open(S + "/pietato-on", "w").close()
    on_loop(m.set_setting, "start", start)
    on_loop(m.save_state)
    master, slave = pty.openpty()
    text = hook.replace("/var/lib/pitato/state.json", g.STATE_FILE)
    text = text.replace("/usr/local/bin/pietato", BIN + ("/pietato" if command else "/not-there"))
    if not other_tty:
        text = text.replace("/dev/tty1", os.ttyname(slave))
    open(S + "/hook.sh", "w").write(text)
    args = [shell, "-c", f". {S}/hook.sh; echo signed in"]
    if by:                                             # (a shell that sudo or su started: that's its parent's name)
        open(f"{BIN}/{by}", "w").write(f"#!/bin/sh\n{shell} -c '. {S}/hook.sh; echo signed in'\nexit 0\n")
        os.chmod(f"{BIN}/{by}", 0o755)
        args = [f"{BIN}/{by}"]
    if under:                                          # (...and what started that, in its turn)
        open(f"{BIN}/{under}", "w").write(f"#!/bin/sh\n{BIN}/{by}\nexit 0\n")
        os.chmod(f"{BIN}/{under}", 0o755)
        args = [f"{BIN}/{under}"]
    r = REAL_RUN(args, stdin=slave if tty else subprocess.DEVNULL, capture_output=True, text=True,
                 env=dict(os.environ, PATH=BIN + ":" + os.environ["PATH"]))
    os.close(master); os.close(slave)
    ran = open(RAN).read().split("\n")[:-1] if os.path.exists(RAN) else []
    return ran, r.stdout.strip() + r.stderr.strip()


shells = ["sh"] + (["bash"] if shutil.which("bash") else [])
started = [signs_in(sh) for sh in shells] + [signs_in(by="login")]
check(f"its start on the console (/etc/profile.d: every shell signing someone in reads it; {shells}), with At "
      f"start-up set to Terminal UI as media mode writes it: the terminal UI's started there ({started[0]})",
      all(got == (["--at-start"], "signed in") for got in started) and "/dev/tty1" in hook
      and open(S + "/systemctl.log").read().split() == ["-q", "is-enabled", "pitato"])
others = {"another start": signs_in(start="Terminal"), "home": signs_in(start="Home screen"),
          "over SSH": signs_in(other_tty=True), "no terminal": signs_in(tty=False),
          "Pietato off": signs_in(on=False), "sudo": signs_in(by="sudo"), "su": signs_in(by="su"),
          "not set up": signs_in(command=False)}
check(f"...and nowhere else, without a word: At start-up something else, a terminal that isn't the console's (over "
      f"SSH), none at all, Pietato turned off (stop.sh), a shell that sudo or su started there, the command gone "
      f"({ {k: v[0] for k, v in others.items()} })", all(v == ([], "signed in") for v in others.values()))
handheld = {"fbterm's own shell": signs_in(by="fbterm", other_tty=True),
            "signed in by fbterm": signs_in(by="login", under="fbterm", other_tty=True),
            "in bash": signs_in(shells[-1], by="login", under="fbterm", other_tty=True)}
not_it = {"signed in elsewhere": signs_in(by="login", other_tty=True),
          "signed in under something else": signs_in(by="login", under="sshd", other_tty=True),
          "sudo, in fbterm": signs_in(by="sudo", under="fbterm", other_tty=True),
          "another start, in fbterm": signs_in(by="login", under="fbterm", other_tty=True, start="Terminal")}
check(f"...on a handheld whose kernel has no console on its screen, the console's terminal is fbterm, which signs "
      f"you in itself: started in its shell too ({ {k: v[0] for k, v in handheld.items()} }), whatever its "
      f"terminal's called; and still nowhere else ({ {k: v[0] for k, v in not_it.items()} })",
      all(v == (["--at-start"], "signed in") for v in handheld.values())
      and all(v == ([], "signed in") for v in not_it.values()) and "fbterm" in hook
      and hook.rstrip().endswith("unset pietato_by pietato_on pietato_up"))
on_loop(m.set_setting, "start", g.TERMINAL_UI)
undo = open(ROOT + "/uninstall.sh").read()
check("uninstall.sh takes both out again, and tui.py with the rest of Pietato's",
      "rm -f /usr/local/bin/pietato /etc/profile.d/pietato.sh" in undo
      and "rm -rf /usr/local/share/pitato " in undo)
done.set()
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
