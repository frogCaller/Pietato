"""Housewalk itself, in the real mGBA, linked to the house by Pietato (pitato/housewalk.py, and pitato/emulator.py's
peek and poke): the game's own link block (its version, its devices and their kinds); poke writes only to its working
memory; played on the Pietato that's in the house (Den), you start in front of it, facing it, and A on it says it's
this one; the home menu (START) switches a light through a stand-in Home Assistant, with this Pietato's address and
token; the link ends with the game. (The test house: the sample with a few entities set, and its Pietato named Den.)"""
import json, os, shutil, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import pietato_all as g
from pitato import games as GM, housewalk as HW
from pitato.homeassistant import HomeAssistant

S = SP + "/thousewalkgame"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S + "/home/u/Games/gba")
os.makedirs(S + "/bin")
shutil.copy(SP + "/roms/housewalk.gba", S + "/home/u/Games/gba/housewalk.gba")
open(f"{S}/bin/aplay", "w").write('#!/bin/sh\nexec cat > /dev/null\n')
for tool in ("chvt", "fgconsole"):
    open(f"{S}/bin/{tool}", "w").write("#!/bin/sh\necho 1\n")
for f in os.listdir(S + "/bin"):
    os.chmod(f"{S}/bin/{f}", 0o755)
FBF = S + "/fb.bin"
open(FBF, "wb").write(bytes(640 * 480 * 2))
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]
os.environ["PITATO_FB"] = FBF + ":640x480:16"
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"
g.home_dir = lambda: S + "/home/u"
ROM = S + "/home/u/Games/gba/housewalk.gba"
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
run = GM.GameRun({"path": ROM, "title": "housewalk", "system": "gba"})
run.start(GM.find_core("gba"), resume=False)
check(f"it plays ({run.wait_started(15)}, {run.state})", run.state == "on")


def block():
    what, rest = run.ask(f"peek t {HW.LINK:x}:80", ("peek",), 3.0, tag="t")
    words = rest.split()
    return bytes.fromhex(words[1]) if what == "peek" and len(words) == 2 and words[1] != "-" else b""


until(lambda: block()[:4] == b"HWLK")
blk = block()
n = blk[12]
kinds = list(blk[0x20:0x20 + n])
pie = kinds.index(HW.K_PIETATO) if HW.K_PIETATO in kinds else -1
check(f"the game's link block: version 3, its devices ({n}) and their kinds (the Pietato: device {pie})",
      blk[4] == 3 and n == 11 and pie == 3 and blk[13] == 0xFF)
what, rest = run.ask("poke t 8000000:00 2000000:aa", ("poke",), 3.0, tag="t")
check(f"poke: not into the cartridge ({rest})", what == "poke" and rest == "t none")
what, rest = run.ask("poke t 2000010:a5a5", ("poke",), 3.0, tag="t")
look = run.ask("peek t 2000010:2", ("peek",), 3.0, tag="t")
check(f"...into its working memory, and read back ({rest}, {look})", rest == "t ok" and look == ("peek", "t a5a5"))

link = HW.HouseLink(run, Owner(), ha=ha).start()
linked = until(lambda: block()[13] == pie) and until(lambda: block()[10] != blk[10])
check(f"linked: its heartbeat going, and the Pietato it's playing on said ({block()[13]})", linked)
for _ in range(6):                               # (the game's first words: read, then closed: B doesn't use anything)
    run.press("b"); time.sleep(0.08); run.release("b"); time.sleep(0.3)
run.press("a"); time.sleep(0.08); run.release("a")
until(lambda: block()[5] == 1)
blk = block()
check(f"you start in front of the Pietato you're playing on, facing it: A on it ({blk[6]})", blk[5] == 1
      and blk[6] == pie)
said = until(lambda: block()[8] == 1) and block()[0x40:0x80].split(b"\0")[0].decode()
check(f"...and it says it's this one ({said!r})", said == HW.THIS_ONE)
for _ in range(4):
    run.press("b"); time.sleep(0.08); run.release("b"); time.sleep(0.3)
run.press("start"); time.sleep(0.08); run.release("start"); time.sleep(0.4)
run.press("a"); time.sleep(0.08); run.release("a")
switched = until(lambda: ("light", "turn_off", "light.living_room") in ha_calls) and until(lambda: block()[8] == 2) \
    and until(lambda: block()[0x10] == 0)
check(f"the home menu: its first light switched off through Home Assistant ({ha_calls})", switched)
run.quit()
check("the game ends: so does its link", until(lambda: not link.thread.is_alive()))

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
