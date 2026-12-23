"""Housewalk, the game of your own house, linked to it by Pietato itself while it plays (pitato/housewalk.py), with a
stand-in for the game (its link block and devices in a Game Boy Advance's working memory, peeked and poked as
pitato/emulator.py does), a stand-in Home Assistant and another of your Pietatos: told it's Housewalk by its cartridge
(a zip's too); a request made before the link came, not done; the heartbeat; each device's state (Home Assistant's,
one with nothing set, one of your Pietatos: playing, not around, the one you're playing on); a light, a fan and a scene
switched through Home Assistant with this Pietato's address and token; another Pietato paused and played on (its
words said in the game), one that wants its web page's password (the one Control another Pietato was given), one not
around, the one you're playing on; All off; Home Assistant not answering, and not set up here; nothing while the game's
menu is up; an older game (its link block's first 32 bytes only); the link ends with the game. A house whose devices
have no entity of their own (the sample's): each the one in Home Assistant with its name, and its TV this Pietato's
(the one its TV Remote's on, or the first; not one another device is already). Then the other end:
media mode answering another's Housewalk (what it's playing, paused, played on: your own Pietatos only), and the web
page's part (your network only, and with the page's password when it has one). And the game as it comes with Pietato
(its ROM, and its editor with the same game in it; installed as setup.sh does, beside pitato's folder, where the Games
list looks for it): in Games once Home Assistant's set up here (its address and its
token), with your own games; not in another folder's; a Housewalk of your own listed instead; the Games list's word on
where your own games go, with or without it. Its editor on the web page (Library > Housewalk, there as the game is):
the Pi's copy; the house kept here, asked for and saved by the page alone; only Housewalk saved, with a house; saved,
the game in Games/gba (listed instead of the sample) and the house kept for the editor's next time. And it's never
picked up from where it was left (its file's your house, and changes under it: where you were in the game as it was
doesn't fit the game as it is): Games doesn't say it will be, the emulator's started afresh and told to keep nothing,
what an older Pietato kept is removed, its menu has no Save state or Load state, and the web page's Play here isn't
handed what was kept; another game's as ever."""
import base64, json, os, shutil, socket, struct, sys, threading, time, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, SP); sys.path.insert(0, TESTS); sys.path.insert(0, ROOT)
import pietato_all as g
from pitato import housewalk as HW
from pitato.homeassistant import HomeAssistant

S = SP + "/t_housewalk"
shutil.rmtree(S, ignore_errors=True)
H = S + "/home/u"
os.makedirs(H + "/Games/gba")
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
open(g.STATE_FILE, "w").write('{"settings": {"name": "Den"}}')
g.home_dir = lambda: H
import gk_static; gk_static.use_home(g, H)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
g.list_devices = lambda: []
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond)); print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=8):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.03)
    return bool(cond())


# ---- told by its cartridge ----------------------------------------------------------------------------------------
cart = bytearray(0x200)
cart[0xA0:0xAC] = b"HOUSEWALK\0\0\0"
cart[0xAC:0xB0] = b"HWLK"
open(H + "/Games/gba/house.gba", "wb").write(cart)
with zipfile.ZipFile(H + "/Games/gba/house.zip", "w") as z:
    z.writestr("readme.txt", "hi")
    z.writestr("My house.gba", bytes(cart))
other = bytearray(cart)
other[0xAC:0xB0] = b"BPEE"
open(H + "/Games/gba/emerald.gba", "wb").write(other)
open(H + "/Games/gba/broken.zip", "wb").write(b"not a zip")
GBA = H + "/Games/gba/"
check("Housewalk told by its cartridge's code: a .gba, and a zip's (read only as far as its header); not another "
      "game, or a broken zip", HW.is_housewalk(GBA + "house.gba") and HW.is_housewalk(GBA + "house.zip")
      and not HW.is_housewalk(GBA + "emerald.gba") and not HW.is_housewalk(GBA + "broken.zip")
      and not HW.is_housewalk(GBA + "gone.gba"))

# ---- a stand-in Home Assistant, and another of your Pietatos ------------------------------------------------------
ha_states = {"light.den": "on", "light.kitchen": "off", "switch.fan": "off", "scene.movie": "2026-12-01T10:00:00"}
ha_attrs = {}                                    # an entity's attributes (its name, a TV's kind), when it has them
ha_calls = []


class HAHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer tok":
            return self.reply(401, {"message": "Unauthorized"})
        if self.path == "/api/states":
            return self.reply(200, [{"entity_id": e, "state": s, "attributes": ha_attrs.get(e, {})}
                                    for e, s in ha_states.items()])
        e = self.path.rsplit("/", 1)[-1]
        if e in ha_states:
            return self.reply(200, {"entity_id": e, "state": ha_states[e], "attributes": ha_attrs.get(e, {})})
        self.reply(404, {"message": "Entity not found."})

    def do_POST(self):
        if self.headers.get("Authorization") != "Bearer tok":
            return self.reply(401, {"message": "Unauthorized"})
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        domain, service = self.path.split("/")[-2:]
        ha_calls.append((domain, service, body.get("entity_id")))
        e = body.get("entity_id")
        if e in ha_states and domain != "scene":
            ha_states[e] = "on" if service == "turn_on" else "off"
        self.reply(200, [])


ha_server = ThreadingHTTPServer(("127.0.0.1", 0), HAHandler)
threading.Thread(target=ha_server.serve_forever, daemon=True).start()
ha = HomeAssistant()
ha.url, ha.token = f"http://127.0.0.1:{ha_server.server_port}", "tok"
kitchen = {"playing": True, "password": "", "asked": []}


class PeerHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path != "/api/playing":
            return self.reply(404, {"error": "Not found"})
        if kitchen["password"]:
            want = "Basic " + base64.b64encode(f"pietato:{kitchen['password']}".encode()).decode()
            if self.headers.get("Authorization") != want:
                return self.reply(401, {})
        kitchen["asked"].append(body.get("do"))
        said = ""
        if body.get("do") == "pause" and kitchen["playing"]:
            kitchen["playing"], said = False, "Paused the radio."
        elif body.get("do") == "resume" and not kitchen["playing"]:
            kitchen["playing"], said = True, "Playing the radio again."
        self.reply(200, {"ok": True, "playing": kitchen["playing"], "doing": "playing the radio", "said": said})


peer_server = ThreadingHTTPServer(("127.0.0.1", 0), PeerHandler)
threading.Thread(target=peer_server.serve_forever, daemon=True).start()
KITCHEN = f"http://127.0.0.1:{peer_server.server_port}"


class Owner:
    """(What the link asks of media mode.) This Pietato's name, your other Pietatos heard lately, and the passwords
    Control another Pietato was given."""

    def __init__(self):
        self.peers = [(KITCHEN, "Kitchen")]
        self.state = {"pilot": {}}
        self.settings = {}                       # (the TV picked in the TV Remote: ha_tv)
        self.pie = self

    def own_name(self):
        return "Den"

    def setting(self, key):
        return self.settings.get(key)

    def peer_list(self):
        return list(self.peers)


# ---- a stand-in for the game ----------------------------------------------------------------------------------------
LINK = 0x3FF00
DEVICES = [("den_light", "light.den", 0), ("kitchen_light", "light.kitchen", 0), ("fan", "switch.fan", 3),
           ("movie", "scene.movie", 3), ("spare", "", 1), ("den_pietato", "Den", 5),
           ("kitchen_pietato", "kitchen", 5), ("attic_pietato", "Attic", 5)]


class Game:
    """A running Housewalk, as far as the link sees it: its working memory (peeked and poked as pitato/emulator.py
    does: GameRun.ask's lines), and the game's own side of the link block."""

    def __init__(self, devices=None, path="", version=3):
        self.ram = bytearray(0x40000)
        self.state, self.ended = "on", False
        self.lines = []
        self.devices = devices or DEVICES
        self.game = {"path": path}                 # (its cartridge: which house it is, for the others in it)
        self.boot(version)

    def at(self, x, y, d=0, moving=0, mode=0, room=1):
        """Where the player is, as a version 4 game says it."""
        self.ram[LINK + 0x30:LINK + 0x38] = struct.pack("<HHBBBB", x, y, d, moving, mode, room)

    def others(self):
        """Who else is in the house, as the link's told the game: [(name, x, y, facing)]."""
        b = bytes(self.ram[0x3F900:0x3F900 + 100])
        return [(b[a + 8:a + 24].split(b"\0")[0].decode(), *struct.unpack_from("<HH", b, a), b[a + 4])
                for a in (4 + k * 24 for k in range(b[0] if b[0] <= 4 else 0))]

    def boot(self, version=3):
        self.ram[LINK:LINK + 128] = bytes(128)
        self.ram[LINK:LINK + 5] = b"HWLK" + bytes([version])
        self.ram[LINK + 12] = len(self.devices)
        self.ram[LINK + 13] = 0xFF if version >= 3 else 0
        for i in range(16):
            rec = bytearray(80)
            if i < len(self.devices):
                did, what, kind = self.devices[i]
                rec[:len(did)], rec[32:32 + len(what)] = did.encode(), what.encode()
                if version >= 3:
                    self.ram[LINK + 0x20 + i] = kind
            self.ram[0x3FA00 + i * 80:0x3FA00 + (i + 1) * 80] = rec
        self.seq = 0

    def ask(self, line, wants, timeout=3.0, tag=None):
        if self.ended:
            return None, ""
        self.lines.append(line)
        w = line.split()
        if w[0] == "peek":
            out = []
            for spec in w[2:]:
                a, n = (int(v, 16) for v in spec.split(":"))
                out.append(self.ram[a - 0x02000000:a - 0x02000000 + n].hex() if 0x02000000 <= a and a + n <= 0x02040000
                           else "-")
            return "peek", " ".join([w[1]] + out)
        if w[0] == "poke":
            for spec in w[2:]:
                a, data = spec.split(":")
                a, data = int(a, 16), bytes.fromhex(data)
                self.ram[a - 0x02000000:a - 0x02000000 + len(data)] = data
            return "poke", w[1] + " ok"
        return None, ""

    def link(self):
        return bytes(self.ram[LINK:LINK + 128])

    def request(self, slot, action=0):
        self.seq = (self.seq + 1) & 0xFF
        self.ram[LINK + 6], self.ram[LINK + 7], self.ram[LINK + 5] = slot, action, self.seq

    def answered(self):
        return self.link()[8] == self.seq

    def answer(self, slot, action=0):
        """A request (slot: a device, or 0xF0 all off) and the link's answer: (how it went, its words), or None."""
        self.request(slot, action)
        if not until(self.answered):
            return None
        blk = self.link()
        return blk[9], blk[0x40:0x80].split(b"\0")[0].decode()

    def states(self):
        return list(self.link()[0x10:0x10 + len(self.devices)])


game = Game()
owner = Owner()
game.request(1)                                  # (asked before the link came: not done when it comes)
link = HW.HouseLink(game, owner, ha=ha).start()
beats = set()
until(lambda: beats.add(game.link()[10]) or len(beats) >= 4, 5)
check(f"the link: Housewalk sees its heartbeat change ({len(beats)} beats), and which device is the Pietato it's "
      f"playing on ({game.link()[13]})", len(beats) >= 4 and game.link()[13] == 5)
check(f"...a request made before it came: not done (answered as done, nothing switched: {ha_calls})",
      until(game.answered) and ha_calls == [])
until(lambda: game.states()[6] == 1 and game.states()[0] == 1)
check(f"each device's state: Home Assistant's (on, off), one with nothing set (--), one of your Pietatos playing, "
      f"one not around (?), the one you're playing on ({game.states()})",
      game.states() == [1, 0, 0, 1, 0xFE, 1, 1, 0xFF] and game.link()[11] & 1)
check("...and the game's own name for one matched however it's written (Kitchen, kitchen)", game.states()[6] == 1)

got = game.answer(0)
check(f"a light (on): switched off through Home Assistant, with this Pietato's address and token ({got}, "
      f"{ha_calls[-1:]})", got == (HW.OK, "") and ha_calls[-1:] == [("light", "turn_off", "light.den")]
      and until(lambda: game.states()[0] == 0))
got = game.answer(2)
check(f"a fan (off): on ({got}, {ha_calls[-1:]})", got == (HW.OK, "") and ha_calls[-1:] == [("switch", "turn_on",
                                                                                               "switch.fan")]
      and until(lambda: game.states()[2] == 1))
got = game.answer(3)
check(f"a scene: set ({got}, {ha_calls[-1:]})", got == (HW.OK, "") and ha_calls[-1:] == [("scene", "turn_on",
                                                                                            "scene.movie")])
got = game.answer(4)
check(f"one with nothing set: not set up ({got})", got == (HW.NOT_SET_UP, ""))

got = game.answer(6)
check(f"another of your Pietatos (playing): paused, its words said in the game ({got}, {kitchen['asked'][-1:]})",
      got == (HW.OK, "Paused the radio.") and kitchen["asked"][-1:] == ["pause"] and not kitchen["playing"]
      and until(lambda: game.states()[6] == 0))
got = game.answer(6)
check(f"...again: played on ({got})", got == (HW.OK, "Playing the radio again.") and kitchen["playing"]
      and until(lambda: game.states()[6] == 1))
got = game.answer(5)
check(f"the one you're playing on: said so ({got})", got == (HW.OK, HW.THIS_ONE))
got = game.answer(7)
check(f"one that isn't around: said so, by the name it's looked for by ({got})",
      got == (HW.ERROR, "No Pietato called Attic is around right now."))
kitchen["password"] = "sesame"
got = game.answer(6)
check(f"one whose web page has a password: said so ({got})", got == (HW.ERROR, HW.WANTS_PASSWORD))
owner.state["pilot"][KITCHEN] = "sesame"
got = game.answer(6)
check(f"...the password Control another Pietato was given: it's used ({got})", got == (HW.OK, "Paused the radio."))
game.answer(6)

asked = len(kitchen["asked"])
ha_states.update({"light.den": "on", "light.kitchen": "on"})
link.refresh_ha()
del ha_calls[:]
got = game.answer(HW.ALL_OFF, HW.OFF)
check(f"All off: each of Home Assistant's off (not a scene), and your other Pietatos' playing paused ({got}, "
      f"{sorted(ha_calls)}, {kitchen['asked'][asked:]})", got == (HW.OK, "")
      and sorted(ha_calls) == [("light", "turn_off", "light.den"), ("light", "turn_off", "light.kitchen"),
                               ("switch", "turn_off", "switch.fan")]
      and kitchen["asked"][asked:] == ["pause"] and not kitchen["playing"])

ha.url = "http://127.0.0.1:9"
got = game.answer(0)
check(f"Home Assistant not answering: said, with where it was looked for ({got})",
      got is not None and got[0] == HW.ERROR and "Can't reach Home Assistant at 127.0.0.1:9" in got[1])
ha.url = ""
got = game.answer(0)
check(f"...not set up here at all: said where to ({got}), its devices not known (?: "
      f"{game.states()[:4]})", got == (HW.ERROR, HW.NO_HA) and until(lambda: game.states()[:4] == [0xFF] * 4))
ha.url = f"http://127.0.0.1:{ha_server.server_port}"

game.state = "paused"
time.sleep(0.4)
was, n = game.link()[10], len(game.lines)
time.sleep(0.8)
check(f"the game's menu up: the link waits (no looks: {len(game.lines) - n})", game.link()[10] == was
      and len(game.lines) == n)
game.state = "on"

game.boot(version=2)                             # an older game: its link block's first 32 bytes only
game.ram[LINK + 0x40:LINK + 0x80] = b"\x55" * 64
until(lambda: game.link()[10] != 0, 3)
got = game.answer(0)
check(f"an older Housewalk (version 2): its lights still switched ({got}), and nothing written past its block's first "
      f"32 bytes", got is not None and got[0] == HW.OK and game.link()[0x40:0x80] == b"\x55" * 64
      and game.link()[13] == 0)
game.ended = True
check("the game ends: so does its link", until(lambda: not link.thread.is_alive() and not link.refresher.is_alive()))

# ---- devices with no entity of their own (the sample house's): by their names, and this Pietato's TV --------------
ha_states.update({"media_player.living_room_tv": "off", "media_player.bedroom_tv": "on", "light.front": "off",
                  "switch.garage": "on", "light.hall_1": "on", "light.hall_2": "off"})
ha_attrs.update({"media_player.living_room_tv": {"device_class": "tv", "friendly_name": "Living Room TV"},
                 "media_player.bedroom_tv": {"device_class": "tv", "friendly_name": "Bedroom TV"},
                 "light.front": {"friendly_name": "Porch light"}, "light.hall_1": {"friendly_name": "Hall"},
                 "light.hall_2": {"friendly_name": "Hall"}})
owner.settings["ha_tv"] = "media_player.bedroom_tv"             # (the TV the TV Remote's on)
game = Game([("tv", "", HW.K_TV), ("porch_light", "", HW.K_OUTDOOR), ("garage", "", HW.K_PLUG),
             ("hall", "", HW.K_LIGHT), ("den_light", "light.den", HW.K_LIGHT), ("bedroom_lamp", "", HW.K_LAMP)])
link = HW.HouseLink(game, owner, ha=ha).start()
found = until(lambda: game.states()[:4] == [1, 0, 1, 0xFE] and game.states()[5] == 0xFE)
check(f"a house whose devices have no entity of their own (the sample's): each the one in Home Assistant with its "
      f"name (Porch light, garage), not one of two of a name (Hall), nor none; its TV this Pietato's, the one its TV "
      f"Remote's on ({game.states()}, {link.filled})", found and link.filled == {
          0: "media_player.bedroom_tv", 1: "light.front", 2: "switch.garage"})
del ha_calls[:]
got = game.answer(0)
check(f"...the TV switched through Home Assistant ({got}, {ha_calls})", got == (HW.OK, "")
      and ha_calls == [("media_player", "turn_off", "media_player.bedroom_tv")]
      and until(lambda: game.states()[0] == 0))
got = game.answer(3)
check(f"...one still without: not set up ({got})", got == (HW.NOT_SET_UP, ""))
game.ended = True
until(lambda: not link.thread.is_alive() and not link.refresher.is_alive())
for pick, want, said in (("", {0: "media_player.living_room_tv", 1: "media_player.bedroom_tv"},
                          "none picked in the TV Remote: the first Home Assistant says is a TV; one named like a TV of "
                          "its own (bedroom_tv): that one"),
                         ("media_player.bedroom_tv", {1: "media_player.bedroom_tv"},
                          "the one picked being another device's already: not this one's too")):
    owner.settings["ha_tv"] = pick
    game = Game([("tv", "", HW.K_TV), ("bedroom_tv", "", HW.K_TV)])
    link = HW.HouseLink(game, owner, ha=ha).start()
    got = until(lambda: link.filled_for is not None) and dict(link.filled)
    game.ended = True
    until(lambda: not link.thread.is_alive() and not link.refresher.is_alive())
    check(f"...{said} ({got})", got == want)

# ---- the others in the house: your other Pietatos playing it, where they are (version 4) ---------------------------
old = Game(path=GBA + "house.gba")
old_link = HW.HouseLink(old, owner, ha=ha).start()
until(lambda: old.link()[10] != 0, 3)
time.sleep(0.4)
check(f"an older game (version 3): nobody else is drawn in it, and nothing's listened for ({old_link.presence})",
      old_link.presence is None and not old_link.presence_tried)
old.ended = True
open(S + "/one.gba", "wb").write(bytes(0x40000) + b"HWHS the house")
open(S + "/same.gba", "wb").write(bytes(0x40000) + b"HWHS the house")
open(S + "/other.gba", "wb").write(bytes(0x40000) + b"HWHS another house")
with zipfile.ZipFile(S + "/one.zip", "w") as z:
    z.write(S + "/one.gba", "Housewalk.gba")
ids = [HW.house_of(S + p) for p in ("/one.gba", "/same.gba", "/one.zip", "/other.gba")]
check(f"which house a game is: its house's bytes, a zip's too ({ids})", ids[0] == ids[1] == ids[2] != ids[3]
      and len(ids[0]) == 16 and HW.house_of(S + "/none.gba") == "")


class Named(Owner):
    def __init__(self, name, peer):
        super().__init__()
        self.name, self.peers = name, [peer]

    def own_name(self):
        return self.name


den, kit = Game(path=S + "/one.gba", version=4), Game(path=S + "/same.gba", version=4)
den.at(64, 208, 1)
kit.at(96, 208, 3)
den_link = HW.HouseLink(den, Named("Den", ("http://127.0.0.3:8080", "Kitchen")), ha=ha, host="127.0.0.2").start()
kit_link = HW.HouseLink(kit, Named("Kitchen", ("http://127.0.0.2:8080", "Den")), ha=ha, host="127.0.0.3").start()
saw = until(lambda: den.others() == [("Kitchen", 96, 208, 3)] and kit.others() == [("Den", 64, 208, 1)])
check(f"two Pietatos playing the same house: each one's game has the other where they are ({den.others()}, "
      f"{kit.others()})", saw)
kit.at(112, 208, 3, 1)
moved = until(lambda: den.others() == [("Kitchen", 112, 208, 3)], 2)
check(f"...walking: where they've got to, at once ({den.others()})", moved)


def stranger(house):
    return json.dumps({"k": HW.WHO, "h": house, "n": "Stranger", "x": 1, "y": 2, "d": 0, "m": 0}).encode()


for addr, words in (("127.0.0.4", stranger(ids[0])), ("127.0.0.3", stranger(ids[3]))):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind((addr, 0))
        s.sendto(words, ("127.0.0.2", HW.HOUSE_PORT))
seen = set()
until(lambda: seen.update(n for n, *_ in den.others()), 1.2)
check(f"...nobody else's word taken: not from a Pietato that isn't yours, nor about another house ({sorted(seen)})",
      seen == {"Kitchen"})
kit.ended = True
gone = until(lambda: den.others() == [], HW.GONE + 3)
check(f"...one stops playing: gone from the other's game soon after ({den.others()})", gone)
den.ended = True
until(lambda: not den_link.thread.is_alive() and not kit_link.thread.is_alive())

# ---- the other end: media mode, asked by another's Housewalk --------------------------------------------------------


class FB:
    w, h = 640, 480; real_w, real_h = 640, 480; last = None; frames = 0
    def show(self, img): FB.last = img.copy(); FB.frames += 1; self.frames = FB.frames
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB
m = g.Media()
m.load_fonts()
m.fb = FB()
sent = []
m.cmd = sent.append
m.saves_peers = lambda addr=None: [("http://10.0.0.5:5050", "Living room")] if addr == "10.0.0.5" else []


class Proc:
    def poll(self):
        return None


m.proc, m.kind, m.paused, m.cur = Proc(), "radio", False, {"title": "KEXP"}
look = m.web_command({"cmd": "playing", "do": "look", "from": "10.0.0.5"})
check(f"media mode, asked by another's Housewalk what it's playing: the radio ({look})", look.get("ok") is True
      and look.get("playing") is True and look.get("doing") == "playing the radio" and not look.get("said"))
r = m.web_command({"cmd": "playing", "do": "pause", "from": "10.0.0.5"})
check(f"...paused ({r}, {sent})", r.get("playing") is False and r.get("said") == "Paused the radio."
      and sent == ["pause"] and m.paused)
r = m.web_command({"cmd": "playing", "do": "pause", "from": "10.0.0.5"})
check(f"...paused already: said so, nothing sent ({r})", r.get("said") == "The radio: paused already."
      and sent == ["pause"])
r = m.web_command({"cmd": "playing", "do": "resume", "from": "10.0.0.5"})
check(f"...played on ({r})", r.get("playing") is True and r.get("said") == "Playing the radio again."
      and sent == ["pause", "pause"] and not m.paused)
r = m.web_command({"cmd": "playing", "do": "pause", "from": "10.0.0.66"})
check(f"...not by one that isn't yours ({r})", r.get("ok") is False and not m.paused and len(sent) == 2)
m.kind, m.cur = "audio", {"title": "Blue Monday"}
r = m.web_command({"cmd": "playing", "do": "pause", "from": "10.0.0.5"})
check(f"...a song: by its name ({r})", r.get("said") == "Paused Blue Monday.")
m.proc = None
r = m.web_command({"cmd": "playing", "do": "resume", "from": "10.0.0.5"})
check(f"...nothing playing: said so ({r})", r.get("playing") is False and r.get("said") == "Nothing's playing on it.")
m.game = type("Run", (), {"ended": False, "game": {"title": "Tetris", "system": "gb"}})()
r = m.web_command({"cmd": "playing", "do": "pause", "from": "10.0.0.5"})
check(f"...a game: playing, and not paused from there ({r})", r.get("playing") is True and "game" in r.get("said", ""))
m.game = None

# ---- the web page's part ------------------------------------------------------------------------------------------
sys.path.append(os.path.dirname(TESTS) + "/pitato")
import webui  # noqa: E402
webui.HOME = H
webui.STATIC = S + "/webstatic"
os.makedirs(webui.STATIC + "/fonts")
webui.STATE_FILE = g.STATE_FILE
forwarded = []
webui.ask_pi = lambda method, path, body=None, timeout=10, **k: (forwarded.append((method, path, body)) or
                                                                  (200, b'{"ok": true, "playing": false}',
                                                                   "application/json"))
client = webui.app.test_client()
NET = {"base_url": "http://192.168.1.30:5432", "environ_base": {"REMOTE_ADDR": "192.168.1.31"}}
r = client.post("/api/playing", json={"do": "dance"}, **NET)
check(f"the web page's part: only look, pause and resume ({r.status_code})", r.status_code == 400 and not forwarded)
r = client.post("/api/playing", json={"do": "pause"}, base_url=NET["base_url"],
                environ_base={"REMOTE_ADDR": "8.8.8.8"})
check(f"...your network only ({r.status_code})", r.status_code == 403 and not forwarded)
r = client.post("/api/playing", json={"do": "pause"}, **NET)
check(f"...asked of media mode, with who asked ({r.status_code}, {forwarded})", r.status_code == 200
      and forwarded == [("POST", "/playing", {"do": "pause", "from": "192.168.1.31"})])
open(webui.STATIC + "/webui.txt", "w").write("password = sesame\n")
r = client.post("/api/playing", json={"do": "look"}, **NET)
auth = {"Authorization": "Basic " + base64.b64encode(b"pietato:sesame").decode()}
r2 = client.post("/api/playing", json={"do": "look"}, headers=auth, **NET)
check(f"...and with the page's password, when it has one ({r.status_code}, then {r2.status_code})",
      r.status_code == 401 and r2.status_code == 200)

# ---- as it comes with Pietato: in Games once Home Assistant's set up ----------------------------------------------
from pitato import games as GM  # noqa: E402
import re  # noqa: E402
rom = open(HW.GAME_FILE, "rb").read() if os.path.isfile(HW.GAME_FILE) else b""
check(f"Housewalk comes with Pietato ({os.path.relpath(HW.GAME_FILE, ROOT)}): its cartridge, its header's checksum "
      f"right, the sample house in it", HW.is_housewalk(HW.GAME_FILE) and len(rom) > 0x40004
      and rom[0xBD] == (-(sum(rom[0xA0:0xBD]) + 0x19)) & 0xFF and rom[0x40000:0x40004] == b"HWHS")
page = open(os.path.join(os.path.dirname(HW.GAME_FILE), "editor.html"), encoding="utf-8").read()
code = re.search(r'BASE_ROM_B64 = "([A-Za-z0-9+/=]+)"', page)
code = base64.b64decode(code.group(1)) if code else b""
check(f"...and its editor, whose ROMs have the same game in them ({len(code)} bytes of it)",
      len(code) > 0xC0 and rom[:len(code)] == code)
import subprocess  # noqa: E402
from setup_files import put_in  # noqa: E402
T = S + "/installed"                             # (as setup.sh puts pitato's folder on a Pi: /usr/local/share/pitato)
safe = put_in(T, ("app",))                       # (setup.sh's own put_app_files, with T in that folder's place)
where = ""


def ran(args):                                   # (Popen: subprocess.run is a stand-in here, above)
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.communicate(timeout=120)
    return out.strip() if p.returncode == 0 else ""


if safe:
    where = ran([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                 "from pitato.housewalk import GAME_FILE; print(GAME_FILE)", T])
check(f"installed as setup.sh does (pitato's folder copied out of the Pietato folder): the game beside it, where the "
      f"Games list looks ({os.path.relpath(where, T) if where else '-'})", safe
      and where == T + "/housewalk/housewalk.gba" and os.path.isfile(where) and open(where, "rb").read() == rom
      and os.path.isfile(T + "/housewalk/CREDITS.txt") and os.path.isfile(T + "/housewalk/editor.html"))
HA_TXT = H + "/homeassistant.txt"
yours = GM.find_games()
check(f"not in Games while Home Assistant isn't set up here ({os.path.exists(HA_TXT)}, {len(yours)} of yours)",
      not os.path.exists(HA_TXT) and yours and all(x["path"] != HW.GAME_FILE for x in yours))
open(HA_TXT, "w").write("url = 10.0.0.5:8123\n")
check("...nor with its address alone", GM.find_games() == yours)
open(HA_TXT, "w").write("url = 10.0.0.5:8123\ntoken = tok\n")
listed = GM.find_games()
ours = [x for x in listed if x["path"] == HW.GAME_FILE]
check(f"in Games once it's set up, with your own games ({ours}, {len(listed)})",
      ours == [{"path": HW.GAME_FILE, "title": "Housewalk", "system": "gba"}]
      and [x for x in listed if x["path"] != HW.GAME_FILE] == yours
      and [x["title"].lower() for x in listed] == sorted(x["title"].lower() for x in listed))
check("...not in another folder's games", all(x["path"] != HW.GAME_FILE for x in GM.find_games(H + "/Games")))
open(GBA + "housewalk.gba", "wb").write(cart)
listed = GM.find_games()
check("a Housewalk of your own in Games (your own house's, named as its editor names it): it's listed instead",
      all(x["path"] != HW.GAME_FILE for x in listed) and any(x["path"] == GBA + "housewalk.gba" for x in listed))
os.remove(GBA + "housewalk.gba")
H2 = S + "/home/empty"
os.makedirs(H2 + "/Games")
g.home_dir = lambda: H2
m.games_q, m.games_dir = None, None
rows = m.games_rows()
check(f"no games of your own: Snake, Housewalk, and where your own go ({[r['key'] for r in rows]})",
      [r["key"] for r in rows] == ["grp:Snake", "grp:Rotten", HW.GAME_FILE, "games:where"])
os.remove(HA_TXT)
rows = m.games_rows()
check(f"...without Home Assistant: Snake, and where your own go ({[r['key'] for r in rows]})",
      [r["key"] for r in rows] == ["grp:Snake", "grp:Rotten", "games:where"])
g.home_dir = lambda: H

# ---- its house editor on the web page (Library > Housewalk): Save puts the game in Games, and keeps the house -------
shown = m.web_catalog()["house"]
open(HA_TXT, "w").write("url = 10.0.0.5:8123\ntoken = tok\n")
check(f"the web page's Library has Housewalk once Home Assistant's set up, as Games does ({shown}, then "
      f"{m.web_catalog()['house']})", shown is False and m.web_catalog()["house"] is True)
PAGE = dict(auth, **{"X-Pitato-Page": "1"})
r = client.get("/housewalk/editor.html", headers=auth, **NET)
check(f"...its editor, the Pi's own copy ({r.status_code})", r.status_code == 200 and b"BASE_ROM_B64" in r.data
      and b"Save to Pietato" in r.data)
r, r2 = client.get("/api/housewalk", headers=auth, **NET), client.get("/api/housewalk", headers=PAGE, **NET)
check(f"...the house kept here: asked by the page alone (none yet: {r.status_code}, {r2.get_json()})",
      r.status_code == 403 and r2.status_code == 200 and r2.get_json() == {"layout": None})
house = json.load(open(ROOT + "/housewalk/layouts/default.json"))
house["devices"][2]["entity"] = "media_player.den_tv"
coded = base64.b64encode(rom).decode()
said = [client.put("/api/housewalk", json=body, headers=h, **NET).status_code for body, h in (
    ({"rom": coded, "layout": house}, auth), ({"rom": base64.b64encode(bytes(other)).decode(), "layout": house}, PAGE),
    ({"rom": "not base64!", "layout": house}, PAGE), ({"rom": coded, "layout": {"rooms": []}}, PAGE))]
check(f"...saved by the page alone, and only Housewalk, with a house ({said})", said == [403, 400, 400, 400]
      and not os.path.exists(GBA + "housewalk.gba"))
r = client.put("/api/housewalk", json={"rom": coded, "layout": house}, headers=PAGE, **NET)
kept = client.get("/api/housewalk", headers=PAGE, **NET).get_json()
mine = [x for x in GM.find_games() if x["title"].lower() == "housewalk"]
check(f"...saved: the game in Games/gba, listed instead of the sample; the house kept, the editor's next time "
      f"({r.get_json()}, {mine})", r.status_code == 200
      and r.get_json() == {"ok": True, "game": "Games/gba/housewalk.gba"}
      and open(GBA + "housewalk.gba", "rb").read() == rom and kept == {"layout": house}
      and mine == [{"path": GBA + "housewalk.gba", "title": "housewalk", "system": "gba"}])
os.remove(GBA + "housewalk.gba")
os.remove(HA_TXT)

# ---- never picked up from where it was left: its file's your house, and changes under it -----------------------------
import contextlib, io  # noqa: E402
from pitato import emulator as EMU  # noqa: E402
SAVES = H + "/Games/Saves"
os.makedirs(SAVES, exist_ok=True)
HOUSE, EMERALD = GBA + "housewalk.gba", GBA + "emerald.gba"
open(HOUSE, "wb").write(cart)
open(H + "/Games/gba/house.nes", "wb").write(cart)
LEFT = (".state.auto", ".state.auto.cheevos", ".state", ".srm")
for name in ("housewalk", "emerald"):            # (as an older Pietato left them both)
    for ext in LEFT:
        open(f"{SAVES}/{name}{ext}", "wb").write(b"as it was left")
looked = []
real_is = HW.is_housewalk
HW.is_housewalk = lambda path: (looked.append(path), real_is(path))[1]
GM.AFRESH.clear()
afresh = [GM.starts_afresh(x) for x in (HOUSE, EMERALD, GBA + "gone.gba", GBA + "house.zip", GBA + "house.nes")]
again = [GM.starts_afresh(HOUSE), GM.starts_afresh(EMERALD)]
check(f"a game that always starts afresh: Housewalk, by its cartridge; not another Game Boy Advance game, one that's "
      f"gone, or a file that isn't one ({afresh}); a file's looked at once ({len(looked)} looks for two)",
      afresh == [True, False, False, False, False] and again == [True, False]
      and sorted(looked) == sorted([HOUSE, EMERALD]))
open(EMERALD, "wb").write(bytes(cart) + b"\0")    # (your own house saved under that name: the file's changed)
changed = GM.starts_afresh(EMERALD)
open(EMERALD, "wb").write(other)
check(f"...and again once it changes ({changed}, then {GM.starts_afresh(EMERALD)}: {looked.count(EMERALD)} looks)",
      changed is True and GM.starts_afresh(EMERALD) is False and looked.count(EMERALD) == 3)
HW.is_housewalk = real_is
check(f"Games: another game picks up where you left off; Housewalk doesn't, whatever an older Pietato kept "
      f"({GM.has_resume(EMERALD)}, {GM.has_resume(HOUSE)}: {os.path.isfile(SAVES + '/housewalk.state.auto')})",
      GM.has_resume(EMERALD) is True and GM.has_resume(HOUSE) is False
      and os.path.isfile(SAVES + "/housewalk.state.auto"))
hints = {key: m.game_hint({"src": path, "kind": "game"}) for key, path in (("house", HOUSE), ("emerald", EMERALD))}
check(f"...A on it: Play, not Continue ({hints})", hints == {"house": "Play", "emerald": "Continue"})
started = {}


class Popen:
    def __init__(self, cmd, env=None, **k):
        started["cmd"] = list(cmd)
        self.stdout, self.stdin = iter(()), open(os.devnull, "w")

    def wait(self, timeout=None):
        return 0


real_popen = GM.subprocess.Popen
GM.subprocess.Popen = Popen
cmds = {}
for key, path, kw in (("house", HOUSE, {}), ("emerald", EMERALD, {}), ("emerald, new", EMERALD, {"resume": False}),
                      ("the sample", HW.GAME_FILE, {})):
    run = GM.GameRun({"path": path, "title": key, "system": "gba"})
    run.start("/nowhere/core.so", sound="", cheevos=False, **kw)
    cmds[key] = (run.fresh, "--fresh" in started["cmd"], "--resume" in started["cmd"])
GM.subprocess.Popen = real_popen
check(f"its emulator: started afresh and told to keep nothing, yours and the one that comes with Pietato; another "
      f"game's from where it was left, as ever ({cmds})", cmds == {
          "house": (True, True, False), "emerald": (False, False, True), "emerald, new": (False, False, False),
          "the sample": (True, True, False)})
out = io.StringIO()
try:
    with contextlib.redirect_stdout(out):
        EMU.main(["--help"])
except SystemExit:
    pass
check("...which the emulator knows (--fresh)", "--fresh" in out.getvalue() and "--resume" in out.getvalue())
EMU.drop_state(SAVES + "/housewalk")
EMU.drop_state(SAVES + "/housewalk")              # (nothing there the second time: nothing said)
left = {name: [ext for ext in LEFT if os.path.isfile(f"{SAVES}/{name}{ext}")] for name in ("housewalk", "emerald")}
check(f"...as it starts: where an older Pietato left it, and its achievements' progress beside that, removed; its "
      f"other saves and another game's as they were ({left})",
      left == {"housewalk": [".state", ".srm"], "emerald": list(LEFT)})


class Playing:
    """A game on, as far as its menu looks."""
    def __init__(self, path, fresh):
        self.game = {"path": path, "title": "Housewalk", "system": "gba"}
        self.fresh, self.cheevos, self.state, self.ended, self.slow, self.disc = fresh, None, "on", False, False, (0, 1)


was_game, was_view, was_menu = m.game, m.view, getattr(m, "game_menu", None)
m.game = Playing(HOUSE, True)
m.view, m.game_menu = "gamemenu", {"sel": 0, "confirm": (None, 0.0), "bg": None}
house_menu = [j for j, _ in m.game_menu_items()]
m.game = Playing(EMERALD, False)
other_menu = [j for j, _ in m.game_menu_items()]
m.game, m.view, m.game_menu = was_game, was_view, was_menu
check(f"its menu: no Save state or Load state, Start over still ({house_menu}); another game's has them",
      "save" not in house_menu and "load" not in house_menu and "reset" in house_menu and "quit" in house_menu
      and other_menu == house_menu[:1] + ["save", "load"] + house_menu[1:])
open(SAVES + "/housewalk.state.auto", "wb").write(b"as it was left")
handed = {}
for key, path in (("house", HOUSE), ("emerald", EMERALD)):
    m.web_handoff = {"kind": "game", "moment": True}
    m.here_moment(path)
    handed[key] = m.web_handoff.get("state")
m.web_handoff = None
check(f"the web page's Play here: not handed where Housewalk was left; another game's is ({handed})",
      handed == {"house": None, "emerald": "Saves/emerald.state.auto"})
for name in ("housewalk", "emerald"):
    for ext in LEFT:
        if os.path.isfile(f"{SAVES}/{name}{ext}"):
            os.remove(f"{SAVES}/{name}{ext}")
os.remove(HOUSE)
os.remove(H + "/Games/gba/house.nes")

# ---- the AI player's Housewalk (pitato/housewalk_player.py): the house as it reads it, and its ways about it ---------
from pitato import gameai as GA, housewalk_player as HP  # noqa: E402
h = HP.House(rom)
names = sorted(n for n, _ in h.rooms.values())
counters = [t for t in h.things if t["words"] == "A clean counter."]
bed = [t for t in h.things if t["words"].startswith("A comfy bed")]
check(f"the AI player reads the sample house from its game: its rooms ({names}), its things ({len(h.things)}: the "
      f"bed's four squares one thing, the two counters side by side two)", names == ["Bedroom", "Kitchen",
      "Living room", "Office"] and len(h.things) == 25 and len(bed) == 1 and len(bed[0]["squares"]) == 4
      and len(counters) == 2 and counters[0]["squares"] != counters[1]["squares"]
      and GA.player_for(rom) is HP and GA.can_play(HW.GAME_FILE))
free, round_it = h.way(h.start, {(5, 5): None}), h.way(h.start, {(5, 5): None}, {(5, 8)})
check(f"...its way to the bedroom, the shortest ({len(free)} steps), and round someone in the doorway "
      f"({len(round_it or [])}, by the office)", free and round_it and len(round_it) > len(free)
      and (5, 8) in [sq for _, sq in free] and (5, 8) not in [sq for _, sq in round_it]
      and h.way(h.start, {h.start: None}) == [])
check("...where a step under way goes (right, left, down, up), and its words for things",
      [HP.heading({"px": 80 + 5, "py": 32, "facing": 3}), HP.heading({"px": 80 - 5, "py": 32, "facing": 2}),
       HP.heading({"px": 80, "py": 32 + 5, "facing": 0}), HP.heading({"px": 80, "py": 32 - 5, "facing": 1})]
      == [(6, 2), (4, 2), (5, 3), (5, 1)] and HP.lower_first("TV") == "TV"
      and HP.lower_first("Kitchen light") == "kitchen light"
      and HP.first_words("A comfy couch, worn.") == "A comfy couch")


class Asked:
    state, ended = "on", False

    def __init__(self):
        self.tags = []

    def ask(self, line, wants, timeout=3.0, tag=None):
        self.tags.append(tag)
        return "peek", line.split()[1] + " 00"


class AI:
    def __init__(self):
        self.run, self.stopping = Asked(), threading.Event()


io = GA.GameIO(AI(), rom)
got = [io.peek((0x02000000, 1)), io.peek((0x02000000, 1))]
check(f"...each of its looks at the game's memory waits for its own answer, not another's, as Housewalk's link's "
      f"({io.run.tags})", io.run.tags == ["1", "2"] and got == [[b"\0"], [b"\0"]])
io.close()

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
