"""What Pietato says of the machine it's on, where that isn't a Raspberry Pi: a PC, or a handheld (a TrimUI Brick Pro).
Every page of media mode is opened as each of the three, and every word drawn on them read: "the Pi" and "this Pi" only
on a Pi, "the PC" and "the handheld" on the others; a row for something it hasn't got says "Not on this device" on any.
The web page's words and its answers, on each (names, titles and paths as they are); the bot's told what it really lives
on; one Pietato's reason to another names no kind of machine. And in Pietato's own code, anything that says "the Pi" is
said through what puts it right (on_pc, a toast, an answer to the web page), or only ever on a Pi."""
import ast
import json
import os
import re
import shutil
import sys

from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g  # noqa: E402
import gk_static  # noqa: E402
from PIL import ImageDraw  # noqa: E402
from pitato import assist as AS, handheld as HH, system as SY  # noqa: E402

S = SP + "/t_not_a_pi"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S)
ok_all = []
THE_PI = re.compile(r"\b([Tt]he|[Tt]his|[Yy]our) Pi\b(?!-)")


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def put(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


# ---- the three machines ------------------------------------------------------------------------------------------
PI_IS = put(S + "/pi/model", "Raspberry Pi 4 Model B Rev 1.4\0")
put(S + "/dmi/sys_vendor", "Dell Inc.\n")
put(S + "/dmi/product_name", "OptiPlex 7050\n")
BRICK = {"chip": "a133p", "model": "TrimUI Brick Pro", "name": "TrimUI Brick Pro"}   # (as its setup.sh says it is)


def be(what):
    """This machine's a Pi, a PC or a TrimUI Brick Pro from here."""
    SY.PI_MODEL = PI_IS if what == "pi" else S + "/no-model"
    SY.DMI = S + "/dmi" if what == "pc" else S + "/no-dmi"
    HH._found["it"] = dict(BRICK) if what == "brick" else None


WORD = {"pi": "Pi", "pc": "PC", "brick": "handheld"}
for what, word in WORD.items():
    be(what)
    got = [SY.on_pc(t) for t in ("Restart the Pi", "This Pi has no Bluetooth", "a Pi-hole", "Not enough room", None)]
    check(f"{what}: {got[:2]}", got == [f"Restart the {word}", f"This {word} has no Bluetooth", "a Pi-hole",
                                       "Not enough room", None])

# ---- every page of media mode, on each ------------------------------------------------------------------------------
said = []
real_text = ImageDraw.ImageDraw.text


def text(self, xy, t, *a, **k):
    said.append(str(t))
    return real_text(self, xy, t, *a, **k)


ImageDraw.ImageDraw.text = text
real_run = g.subprocess.run       # (this machine's own consoles left as they are)
g.subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
                                         if isinstance(cmd, (list, tuple)) and cmd[:1] in (["chvt"], ["fgconsole"])
                                         else real_run(cmd, *a, **k))


class FB:
    w, h = real_w, real_h = 640, 480

    def show(self, img): pass
    def show_part(self, img, box): pass
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB


def tour(what):
    """Every page there is, opened on that machine: {the page: the words drawn on it}."""
    be(what)
    home = f"{S}/{what}-home"
    put(home + "/Documents/Note.txt", "milk\n")
    g.STATE_FILE, g.CACHE_DIR, g.PADS_FILE = f"{S}/{what}.json", f"{S}/{what}-cache", f"{S}/{what}-pads.json"
    json.dump({"settings": {}}, open(g.STATE_FILE, "w"))
    g.home_dir = lambda: home
    gk_static.use_home(g, home)
    m = g.Media()
    m.enter()
    m.bt.there, pages = False, {}
    m.bt.summary = lambda: {"there": False, "on": False, "devices": []}
    m.bt.snapshot = lambda: {"there": False, "why": "", "on": False, "devices": [], "looking": False, "status": "",
                             "code": None}
    m.voice.supported = lambda: False              # (Piper's voices: not on every machine)

    def look(name):
        said.clear()
        m.msg, m.halting, m.dirty = None, 0.0, True
        m.flush()
        pages[name] = list(said)

    look("home")
    for i, t in enumerate(g.LIBRARY):
        m.go_home()
        m.open_app(i)
        m.tick()
        look(t["name"])
        for k in range(1, len(m.tab_items(m.tab)) if t["type"] == "group" else 0):   # (Home's, TV's, Apps': each row)
            m.sels[m.tab] = k
            look(f"{t['name']}, {k}")
        view, m.help_from, m.view = m.view, m.view, "help"
        look(t["name"] + ", its buttons")
        m.view = view
    m.go_home()
    m.open_app([t["name"] for t in g.LIBRARY].index("Settings"))
    for page in ("root", "friend", "character", "f_voices", "screen", "sound", "clock", "wifi", "hotspot", "bluetooth",
                 "homeassistant", "konami", "resolution", "wallpaper", "name", "weather", "peers", "pihole", "copy"):
        m.view, m.set_page, m.set_sel = "list", page, 0
        try:
            rows = m.settings_rows()
        except Exception:                          # (no such page here)
            continue
        for k in range(len(rows)):
            m.set_sel = k
            try:
                look(f"Settings, {page}, {k}")
            except Exception as ex:
                pages.setdefault("trouble", []).append(f"{page}: {ex!r}")
                break
    m.set_page, m.set_sel = "root", 0
    # a webcam of its own, on the Camera tab; a file on another computer: its menu; a game that's too much for it
    cam = {"addr": "usb:1", "name": "Webcam", "usb": True}
    m.go_home()
    m.open_app([t["name"] for t in g.LIBRARY].index("Camera"))
    cams, m.camera.cams = m.camera.cams, [cam]
    look("a webcam")
    m.camera.cams = cams
    m.file_menu, was = {"row": None, "view": "pdf"}, m.file_net_path
    m.file_net_path = lambda *a: "/net/den/x.pdf"
    pages["a file on another computer"] = [t for _, t in m.file_menu_items()] + [t for _, t in m.net_menu_items()]
    m.file_net_path, m.file_menu = was, None
    pages["the bot"] = [m.assist_do(AS.parse("what can you do"))]
    pages["the bot"] += [m.assist_power_ask("shutdown"), m.assist_power_ask("restart")]
    pages["what the bot's told"] = [m.friend.system()] + m.friend_facts()
    m.toast("The Pi restarts")
    pages["a toast"] = [m.msg]
    m.toast(m.media_keep_what(home + "/Documents/plex.txt"))
    pages["a password's file"] = [m.msg]
    pages["another's told"] = [m.handoff_game_cant("n64")]
    m.leave()
    return pages


real_playable = g.playable
g.playable = lambda key: key != "n64" and real_playable(key)
tours = {what: tour(what) for what in WORD}
g.playable = real_playable
ImageDraw.ImageDraw.text = real_text
for what, pages in tours.items():
    check(f"{what}: {len(pages)} pages opened, no trouble ({pages.get('trouble')})",
          len(pages) > 60 and "trouble" not in pages)
for what in ("pc", "brick"):
    bad = {name: [w for w in words if isinstance(w, str) and THE_PI.search(w)] for name, words in tours[what].items()}
    bad = {name: words for name, words in bad.items() if words}
    check(f"{what}: none of them says it's a Pi ({str(bad)[:300]})", not bad)
    odd = [name for name in tours["pi"] if any(THE_PI.search(str(w)) for w in tours["pi"][name])
           and not any(WORD[what] in str(w) for w in tours[what].get(name, ()))]
    check(f"{what}: wherever a Pi's page names it, this one's does ({odd})", not odd)
    here = sum(1 for words in tours[what].values() for w in words
               if isinstance(w, str) and re.search(rf"\b(the|this|The|This) {WORD[what]}\b", w))
    there = sum(1 for words in tours["pi"].values() for w in words if isinstance(w, str) and THE_PI.search(w))
    check(f"...{here} say the {WORD[what]}, where a Pi's say the Pi ({there})", here >= 8 and there >= 8)
for what, pages in tours.items():
    root = pages["Settings, root, 0"]
    check(f"{what}: no Bluetooth: its row says so, the same on any ({'Not on this device' in root})",
          "Not on this device" in root and not any("Not on this Pi" in w for w in root))
    check(f"...its page: This {WORD[what]} has no Bluetooth", f"This {WORD[what]} has no Bluetooth"
          in pages["Settings, bluetooth, 0"])
    check(f"...a voice for the bot: the same ({[w for w in pages['Settings, friend, 0'] if 'device' in w]})",
          any("Not on this device" in w for name, words in pages.items() if name.startswith("Settings, friend")
              or name.startswith("Settings, character") for w in words))
    check(f"...the bot asks before it's shut down: {pages['the bot'][1]!r}",
          pages["the bot"][1] == f"Shut down the {WORD[what]}? Say yes.")
    check(f"...a file on another computer: {pages['a file on another computer'][1]!r}",
          pages["a file on another computer"].count(f"Save to this {WORD[what]}") == 2)
    why = pages["another's told"][0]
    check(f"...another of yours is told why it can't, whatever that one is: {why!r}",
          why == "Nintendo 64 games don't play on this device")
told = {what: pages["what the bot's told"] for what, pages in tours.items()}
check("the bot lives on a Raspberry Pi where it does", "a Raspberry Pi in a game-console case" in told["pi"][0])
check(f"...on a computer's screen, on a PC ({told['pc'][0][:80]!r})", "who lives on a computer's screen. Reply" in
      told["pc"][0] and "Pi" not in told["pc"][0])
check(f"...on a handheld's, on a TrimUI Brick Pro ({told['brick'][0][:90]!r})",
      "who lives on the screen of a handheld game console. Reply" in told["brick"][0] and "Pi" not in told["brick"][0])
check("...and what it can do for you: shutting down the PC, or the handheld",
      all(any(f"shutting down the {WORD[k]}" in t for t in told[k]) for k in WORD)
      and not any(THE_PI.search(t) for t in told["pc"] + told["brick"]))

# ---- the web page, and its answers ----------------------------------------------------------------------------------
sys.path.append(ROOT + "/pitato")
import webui as W  # noqa: E402
import socket  # noqa: E402

client = W.app.test_client()
ASK = {"base_url": f"http://{socket.gethostname()}.local:5432", "headers": {"X-Pitato-Page": "1"}}
CHIP = {"pi": "raspberrypi,4-model-b\0brcm,bcm2711\0", "pc": None, "brick": "allwinner,a133\0arm,sun50iw10p1\0"}
W.DMI = S + "/dmi"
ANSWER = {"ok": True, "said": "The Pi restarts", "title": "The Pi Song", "path": "Videos/The Pi.mp4", "name": "this Pi",
          "sections": [{"about": "Its face on the Pi changes as you go.",
                        "rows": [{"label": "The Pi", "note": "Taken off the Pi", "confirm": "This Pi restarts",
                                  "status": "Piper doesn't run on this Pi", "value": "the Pi"}]}]}
for what, chip in CHIP.items():
    W.PI_MODEL = PI_IS if what == "pi" else S + "/no-model"
    W.COMPATIBLE = put(f"{S}/{what}/compatible", chip) if chip else S + "/no-tree"
    W.DMI = S + "/dmi" if what == "pc" else S + "/no-dmi"
    page = client.get("/", **ASK).get_data(as_text=True)
    word = WORD[what]
    check(f"the web page on {what}: the {word}'s screen, {page.count('the ' + word)} times",
          f"the {word}'s screen" in page and bool(THE_PI.search(page)) == (what == "pi"))
    W.ask_pi = lambda *a, **k: (200, json.dumps(ANSWER).encode(), "application/json")
    got = client.get("/api/pi/state", **ASK).get_json()
    row = got["sections"][0]["rows"][0]
    check(f"...its answers: {got['said']!r}, {row['confirm']!r}, {row['status']!r}",
          [got["said"], row["note"], row["confirm"], row["status"]] ==
          [f"The {word} restarts", f"Taken off the {word}", f"This {word} restarts",
           f"Piper doesn't run on this {word}"])
    check("...a section's words too", got["sections"][0]["about"] == f"Its face on the {word} changes as you go.")
    check("...names, titles, paths and what's typed in as they are", (got["title"], got["path"], got["name"]) ==
          ("The Pi Song", "Videos/The Pi.mp4", "this Pi") and (row["label"], row["value"]) == ("The Pi", "the Pi"))

# ---- the code: whatever says "the Pi" goes through what puts it right -----------------------------------------------
WORDS = re.compile(r"\b([Tt]he|[Tt]his|[Yy]our) Pi\b(?![-\w]| \d| Zero| OS| Case)")
RIGHT = {"on_pc", "toast", "render_wait", "pc_said", "print"}          # calls that put it right (or say it to the log)
KEPT = {"halt_note", "web_said"}                                      # ...and what's kept to be said by one
PINS = {"oled.py", "screens/glow.py", "screens/oled.py", "screens/eink.py", "screens/lcd.py", "screens/dualeye.py",
        "screens/hats.py"}                                             # what's on a Pi's own pins: only ever on a Pi
ELSEWHERE = {"camera.py pi_trouble": "a Pi's camera module", "media.py dock_saying": "a GPi Case 2's dock",
             "wizard.py name": "the machine's own word", "wizard.py kind": "the machine's own word",
             "wizard.py ask_case": "asked on a Pi", "wizard.py ask_whisplay": "asked on a Pi",
             "cameras.py CAMERA_HEAD": "a file's own notes", "cheevos.py ra_save": "a file's own notes",
             "update.py UPDATE_SH": "a script's notes", "bot.py FRIEND_PERSONA": "style() puts it right",
             "screens/bot.py FACE_CAN_DO": "on_pc, where it's used", "library.py LIBRARY": "on_pc, in the list",
             "computers.py NEEDS_SETUP": "a toast", "webui.py NO_LOOPBACK": "an answer",
             "screens/sysdash.py SD_PANELS": "on_pc, where it's drawn", "voice.py cant": "a toast, or on_pc",
             "update.py update_why": "a toast", "update.py begin": "a toast, or on_pc",
             "listen.py run": "a toast, or on_pc", "listen.py run_button": "a toast, or on_pc",
             "screens/bot.py voice_pick": "a toast, or an answer",
             "screens/bot.py listen_refused": "a toast, or an answer",
             "screens/bot.py listen_note": "a toast, or on_pc", "screens/settings.py render_settings": "on_pc",
             "screens/bounce.py bounce_web": "an answer", "screens/computers.py net_save_job": "a toast",
             "screens/handoff.py media_keep_what": "a toast", "screens/handoff.py file_what": "a toast",
             "screens/web.py web_mic_why": "on_pc", "screens/websettings.py web_settings_now": "an answer",
             "webui.py ejs_ready": "an answer", "webui.py keep_drawing": "an answer"}
loose = []


def look_in(tree, name):
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}

    def walk(node, right, where):
        for c in ast.iter_child_nodes(node):
            fine, at = right, where
            if isinstance(c, ast.Call):
                fine = fine or getattr(c.func, "attr", getattr(c.func, "id", "")) in RIGHT
            elif isinstance(c, ast.FunctionDef):
                at = c.name
            elif isinstance(c, ast.Raise):         # (why it can't: said by a toast, or an answer)
                fine = True
            elif isinstance(c, ast.keyword) and c.arg in W.SAYS:
                fine = True
            elif isinstance(c, ast.Assign):
                names = [n for t in c.targets for n in ast.walk(t) if isinstance(n, (ast.Name, ast.Attribute))]
                names = [getattr(n, "attr", getattr(n, "id", "")) for n in names]
                fine = fine or any(n in KEPT for n in names)
                if not where:
                    at = names[0] if names else ""
            if isinstance(c, ast.Dict):
                for k, v in zip(c.keys, c.values):
                    walk(ast.Expression(v), fine or (isinstance(k, ast.Constant) and k.value in W.SAYS), at)
                continue
            if isinstance(c, ast.Constant) and isinstance(c.value, str) and id(c) not in docs \
                    and WORDS.search(c.value) and not fine and f"{name} {at}" not in ELSEWHERE:
                loose.append(f"{name}:{c.lineno} ({at}) {c.value[:60]!r}")
            walk(c, fine, at if not isinstance(c, ast.Assign) or not where else where)
    walk(tree, False, "")


n = 0
for base, dirs, files in os.walk(ROOT + "/pitato"):
    dirs[:] = [d for d in dirs if d != "__pycache__"]
    for f in files:
        name = os.path.relpath(os.path.join(base, f), ROOT + "/pitato")
        if f.endswith(".py") and name not in PINS:
            n += 1
            with open(os.path.join(base, f), encoding="utf-8") as src:
                look_in(ast.parse(src.read()), name)
check(f"the code ({n} files): each \"the Pi\" that's shown goes through what puts it right ({loose[:12]})",
      n > 80 and not loose)
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
os._exit(0 if all(ok_all) else 1)
