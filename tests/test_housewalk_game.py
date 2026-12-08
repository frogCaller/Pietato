"""Housewalk itself, in the real mGBA, linked to the house by Pietato (pitato/housewalk.py, and pitato/emulator.py's
peek and poke): the game's own link block (its version, its devices and their kinds, where you are); poke writes only
to its working memory; played on the Pietato that's in the house (Den), you start in front of it, facing it, and A on
it says it's this one; the home menu (START) switches a light through a stand-in Home Assistant, with this Pietato's
address and token; another Pietato's player in the house, as the link tells the game, is drawn there, is in your way,
and A on them says whose they are; the AI player (pitato/housewalk_player.py, with no model: it picks for itself)
greets them, reads things and walks from room to room, switching nothing, while the link keeps going; the link ends
with the game. It's never picked up from where it was left (as an older Pietato kept that: it's removed, and the
game starts afresh, beside its Pietato), and nothing of the kind's kept as it plays or ends; another game's place
is kept and picked up as ever. (The test house: the sample with a few entities set and its Pietato named Den, in the
game as it is here.)"""
import json, os, shutil, struct, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import pietato_all as g
from pitato import games as GM, housewalk as HW, housewalk_player as HP
from pitato.gameai import GameAI
from pitato.homeassistant import HomeAssistant

S = SP + "/thousewalkgame"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S + "/home/u/Games/gba")
os.makedirs(S + "/bin")
ROM = S + "/home/u/Games/gba/housewalk.gba"
code = open(HW.GAME_FILE, "rb").read()[:HP.HOUSE_AT]
house = open(SP + "/roms/housewalk.gba", "rb").read()[HP.HOUSE_AT:]
open(ROM, "wb").write(code + house)                # (the game as it is here, with the test house in it)
H = HP.House(code + house)
open(f"{S}/bin/aplay", "w").write('#!/bin/sh\nexec cat > /dev/null\n')
for tool in ("chvt", "fgconsole"):
    open(f"{S}/bin/{tool}", "w").write("#!/bin/sh\necho 1\n")
for f in os.listdir(S + "/bin"):
    os.chmod(f"{S}/bin/{f}", 0o755)
FBF = S + "/fb.bin"
open(FBF, "wb").write(bytes(640 * 480 * 2))
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]
os.environ["PITATO_FB"] = FBF + ":640x480:16"
os.environ["PITATO_AUTO_EVERY"] = "1"            # (where you are in a game, kept every second here: a minute on a Pi)
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"
g.home_dir = lambda: S + "/home/u"
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=10):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return bool(cond())


ha_states = {"light.living_room": "on", "media_player.tv": "off", "light.porch": "off"}
ha_calls = []


class HAHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/states":
            return self.reply([{"entity_id": e, "state": s} for e, s in ha_states.items()])
        e = self.path.rsplit("/", 1)[-1]
        self.reply({"entity_id": e, "state": ha_states.get(e, "unknown")})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        domain, service = self.path.split("/")[-2:]
        ha_calls.append((domain, service, body.get("entity_id")))
        ha_states[body.get("entity_id")] = "on" if service == "turn_on" else "off"
        self.reply([])


ha_server = ThreadingHTTPServer(("127.0.0.1", 0), HAHandler)
threading.Thread(target=ha_server.serve_forever, daemon=True).start()
ha = HomeAssistant()
ha.url, ha.token = f"http://127.0.0.1:{ha_server.server_port}", "tok"


class Owner:
    def __init__(self):
        self.state, self.pie = {}, self

    def own_name(self):
        return "Den"

    def peer_list(self):
        return []


check("the game's cartridge: Housewalk's", HW.is_housewalk(ROM))
STATE = S + "/home/u/Games/Saves/housewalk.state.auto"   # where you were in a game, as it's kept
real_afresh = GM.starts_afresh
GM.starts_afresh = lambda path: False            # (a Pietato from before this: it kept where you were in it too)
run = GM.GameRun({"path": ROM, "title": "housewalk", "system": "gba"})
run.start(GM.find_core("gba"))
run.wait_started(15)


def block():
    what, rest = run.ask(f"peek t {HW.LINK:x}:80", ("peek",), 3.0, tag="t")
    words = rest.split()
    return bytes.fromhex(words[1]) if what == "peek" and len(words) == 2 and words[1] != "-" else b""


def me_of(b):
    """Where you are, as the game says: {} if its link block couldn't be read."""
    if len(b) < HW.ME_AT + 6:
        return {}
    x, y, d, moving, mode, room = struct.unpack_from("<HHBBBB", b, HW.ME_AT)
    return {"x": x, "y": y, "at": (x // 16, y // 16), "dir": d, "moving": moving, "mode": mode, "room": room}


def faces(me):
    return (me["at"][0] + HP.DX[me["dir"]], me["at"][1] + HP.DY[me["dir"]]) if me else None


def tap(button, after=0.3):
    run.press(button); time.sleep(0.08); run.release(button); time.sleep(after)


def walking():
    """Back to walking about (whatever's up, closed)."""
    for _ in range(6):
        if me_of(block()).get("mode") == HP.M_WALK:
            return True
        tap("b", 0.4)
    return me_of(block()).get("mode") == HP.M_WALK


def shot():
    """The game's picture: (width, height, its pixels), or None."""
    path = S + "/shot.ppm"
    if run.ask("shot " + path, ("shot",), 3.0)[0] != "shot":
        return None
    data = open(path, "rb").read()
    head = data.split(b"\n", 3)
    w, h = (int(v) for v in head[1].split())
    return w, h, head[3]


def changed(a, b, mask=frozenset()):
    """Where two pictures differ, leaving out the pixels in mask: (left, top, right, bottom), as parts of the picture
    (0 to 1), or None if they don't; and those pixels."""
    if not a or not b or a[:2] != b[:2]:
        return (0.0, 0.0, 1.0, 1.0), {-1}
    w, h, pa = a
    pb = b[2]
    px = {i // 3 for i in range(0, min(len(pa), len(pb)), 3) if pa[i:i + 3] != pb[i:i + 3]} - mask
    if not px:
        return None, px
    xs, ys = [i % w for i in px], [i // w for i in px]
    return (min(xs) / w, min(ys) / h, (max(xs) + 1) / w, (max(ys) + 1) / h), px


# ---- where it was left, as an older Pietato kept it: not picked up -------------------------------------------------
until(lambda: block()[:4] == b"HWLK")
for _ in range(6):
    tap("b")
began = me_of(block()).get("at")
run.press("right"); time.sleep(0.8); run.release("right"); time.sleep(0.4)
went = me_of(block()).get("at")
run.quit()
until(lambda: run.ended)
GM.starts_afresh = real_afresh
kept = os.path.getsize(STATE) if os.path.isfile(STATE) else 0
check(f"as a Pietato from before played it: where you were, kept as it ended ({began} to {went}: {kept} bytes)",
      began and went and went != began and kept > 0)
check("...Games doesn't say it'll pick up from there", GM.starts_afresh(ROM) and not GM.has_resume(ROM))
run = GM.GameRun({"path": ROM, "title": "housewalk", "system": "gba"})
run.start(GM.find_core("gba"))
check(f"it plays, afresh ({run.wait_started(15)}, {run.state}; picked up from there: {run.resumed}), what was kept "
      f"gone", run.state == "on" and run.fresh and not run.resumed and not os.path.exists(STATE))
until(lambda: block()[:4] == b"HWLK")
blk = block()
n = blk[12]
kinds = list(blk[0x20:0x20 + n])
pie = kinds.index(HW.K_PIETATO) if HW.K_PIETATO in kinds else -1
check(f"the game's link block: version 4, its devices ({n}) and their kinds (the Pietato: device {pie})",
      blk[4] == 4 and n == 11 and pie == 3 and blk[13] == 0xFF)
what, rest = run.ask("poke t 8000000:00 2000000:aa", ("poke",), 3.0, tag="t")
check(f"poke: not into the cartridge ({rest})", what == "poke" and rest == "t none")
what, rest = run.ask("poke t 2000010:a5a5", ("poke",), 3.0, tag="t")
look = run.ask("peek t 2000010:2", ("peek",), 3.0, tag="t")
check(f"...into its working memory, and read back ({rest}, {look})", rest == "t ok" and look == ("peek", "t a5a5"))

link = HW.HouseLink(run, Owner(), ha=ha).start()
linked = until(lambda: block()[13] == pie) and until(lambda: block()[10] != blk[10])
check(f"linked: its heartbeat going, and the Pietato it's playing on said ({block()[13]})", linked)
for _ in range(6):                               # (the game's first words: read, then closed: B doesn't use anything)
    tap("b")
me = me_of(block())
pie_at = next((t["squares"] for t in H.things if t["kind"] == HP.OBJ_DEVICE and t["dev"] == pie), ())
room = H.rooms.get(me.get("room"), ("",))[0]
check(f"where you are, as the game says: in the {room}, at {me.get('at')}, facing the Pietato ({faces(me)}), walking "
      f"about", me and me["x"] % 16 == 0 and me["y"] % 16 == 0 and faces(me) in pie_at and room
      and room == H.room_of(me["at"]) and me["mode"] == HP.M_WALK and not me["moving"])
tap("a", 0)
until(lambda: block()[5] == 1)
blk = block()
check(f"you start in front of the Pietato you're playing on, facing it: A on it ({blk[6]})", blk[5] == 1
      and blk[6] == pie)
said = until(lambda: block()[8] == 1) and block()[0x40:0x80].split(b"\0")[0].decode()
check(f"...and it says it's this one ({said!r})", said == HW.THIS_ONE)
for _ in range(4):
    tap("b")
tap("start", 0.4)
tap("a", 0)
switched = until(lambda: ("light", "turn_off", "light.living_room") in ha_calls) and until(lambda: block()[8] == 2) \
    and until(lambda: block()[0x10] == 0)
check(f"the home menu: its first light switched off through Home Assistant ({ha_calls})", switched)

# ---- another of your Pietatos playing the same house: as the link tells the game ---------------------------------
walking()
time.sleep(0.5)
me = me_of(block())
free = H.walk - {c for t in H.things for c in t["squares"]}
d = next((d for d in (2, 3, 0, 1) if (me["at"][0] + HP.DX[d], me["at"][1] + HP.DY[d]) in free), 0)
there = (me["at"][0] + HP.DX[d], me["at"][1] + HP.DY[d])
before = shot()
mask = set()                                     # (what changes by itself, as the Pietatos' screens' glow)
for _ in range(6):
    time.sleep(0.25)
    mask |= changed(before, shot())[1]
others = HW.others_block([("Kitchen", there[0] * 16, there[1] * 16, d ^ 1, 0)])
what, rest = run.ask(f"poke t {HW.OTHERS:x}:{others.hex()}", ("poke",), 3.0, tag="t")
time.sleep(0.6)
popup = changed(before, shot(), mask)[0]
time.sleep(3.0)
drawn = changed(before, shot(), mask)[0]
check(f"Kitchen's player in the house, beside you: the game says they're here ({popup}), then has them there, "
      f"and nothing else changed ({drawn})", what == "poke" and rest == "t ok" and -1 not in mask
      and len(mask) < 240 * 160 // 100 and popup is not None and popup[1] == 0 and drawn is not None
      and drawn[2] - drawn[0] <= 24 / 240 and drawn[3] - drawn[1] <= 32 / 160)
run.press(HP.DIRS[d]); time.sleep(0.6); run.release(HP.DIRS[d]); time.sleep(0.3)
stayed = me_of(block())
seq = block()[5]
tap("a", 0)
hello = until(lambda: me_of(block()).get("mode") == HP.M_TEXT, 2)
check(f"...in your way: walked into, you stay where you were ({stayed.get('at')}), facing them; A on them says whose "
      f"they are (the game's text up: {hello}), nothing switched", stayed.get("at") == me["at"]
      and stayed.get("dir") == d and hello and block()[5] == seq)
walking()

# ---- the AI player: no model, so it picks for itself -------------------------------------------------------------
calls, seq = len(ha_calls), block()[5]
ai = GameAI(run, "", "", S + "/housewalk.ai.log")
ai.start()
rooms, read, greeted, asked, mode = set(), 0, False, set(), None
beat, beat_at, stalled = None, time.monotonic(), 0.0
t0 = time.monotonic()
while time.monotonic() - t0 < 50 and not (len(rooms) >= 2 and read and greeted and time.monotonic() - t0 > 12):
    b = block()
    now = time.monotonic()
    me = me_of(b)
    if not me:
        time.sleep(0.1)
        continue
    if b[10] != beat:
        stalled = max(stalled, now - beat_at)
        beat, beat_at = b[10], now
    if H.room_of(me["at"]) and not me["moving"]:
        rooms.add(H.room_of(me["at"]))
    if me["mode"] == HP.M_TEXT and mode != HP.M_TEXT:     # (some words up: whose?)
        if faces(me) == there:
            greeted = True
        else:
            read += 1
    mode = me["mode"]
    if b[5] != seq:
        asked.add(b[6])
    time.sleep(0.1)
secs = time.monotonic() - t0
stalled = max(stalled, time.monotonic() - beat_at)
check(f"the AI player, for {secs:.0f}s: says hello to Kitchen ({greeted}), reads things ({read}), goes from room to "
      f"room ({sorted(rooms)})", greeted and read >= 1 and len(rooms) >= 2 and ai.alive())
check(f"...switching nothing (Home Assistant asked {len(ha_calls) - calls} times; asked of the game: "
      f"{sorted(asked)}), and the link going all the while (its heartbeat stopped {stalled:.1f}s at most)",
      len(ha_calls) == calls and asked <= {pie} and stalled < 1.5)
ai.stop()
run.quit()
check("the game ends: so does its link", until(lambda: not link.thread.is_alive()))
until(lambda: run.ended)
check(f"...and where you were isn't kept, as it played or as it ended ({sorted(os.listdir(os.path.dirname(STATE)))})",
      run.ended and not os.path.exists(STATE))

# ---- another game: where you are kept, and picked up the next time, as ever ----------------------------------------
OTHER = S + "/home/u/Games/gba/arm.gba"
shutil.copy(SP + "/roms/arm.gba", OTHER)
OTHER_STATE = os.path.dirname(STATE) + "/arm.state.auto"
run = GM.GameRun({"path": OTHER, "title": "arm", "system": "gba"})
run.start(GM.find_core("gba"))
on = run.wait_started(15)
as_it_plays = until(lambda: os.path.isfile(OTHER_STATE), 6)
run.quit()
until(lambda: run.ended)
first = (on, run.fresh, run.resumed, as_it_plays, os.path.isfile(OTHER_STATE), GM.has_resume(OTHER))
run = GM.GameRun({"path": OTHER, "title": "arm", "system": "gba"})
run.start(GM.find_core("gba"))
on = run.wait_started(15)
check(f"another Game Boy Advance game: where you are kept as it plays and as it ends, and picked up the next time "
      f"({first}, then picked up: {run.resumed})", first == (True, False, False, True, True, True) and on
      and run.resumed and not run.fresh)
run.quit()
until(lambda: run.ended)

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
