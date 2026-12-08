"""Housewalk: a Game Boy Advance game of your own house (made with its editor), played here and linked to the house
while it plays. You walk up to a light switch, a lamp, the TV or a plug and press A, and Home Assistant turns it on or
off, with the address and token this Pietato already has (Settings > Home Assistant): nothing else to set up. Your
other Pietatos can be in it too (each by its name, as Settings > Other Pietatos lists it): one's screen is lit while
it's playing something, and A pauses that or plays it on (asking it: POST /api/playing, on your network, with its web
page's password if it has one: the one Control another Pietato was given). If the Pietato you're playing on is in
the house, you start beside it. A device with no Home Assistant entity of its own (the sample house's) is the one in
Home Assistant with its name, and the house's TV, if it's still without one, is this Pietato's (its TV Remote's). It
comes with Pietato (the housewalk folder: the game with a sample house, its editor, its code), in Games once Home
Assistant's set up here; your own house's, made with the editor, goes in Games/gba (named as the editor names it,
it's the one listed). It always starts afresh (pitato/games.py's starts_afresh): where you were in it is never kept
or picked up, as other games' is, because its file's your house and changes under it (the editor's Save, a newer
Housewalk with an update), and where you were in the game as it was fits neither.

Your other Pietatos playing the same house (the same house in their game, whoever made it) are in it too, walking
about: each says where its player is to the others, a few times a second while walking (UDP, on HOUSE_PORT, to your
Pietatos that Settings > Other Pietatos has; only theirs are listened to), and the game draws them there; A, facing
one, says whose it is. The AI player (pitato/housewalk_player.py) reads where you are from the same block.

The game and the link share a small block of its memory (the game's src/main.c has it), read and written between
frames (pitato/emulator.py's peek and poke):
    0x0203FF00  "HWLK", its version (4; 3 hadn't where you are, 2 had the first 32 bytes only), the request (a
                number, the device, what to do), the answer (that number again once done, how it went), a heartbeat
                (it's linked while that changes), flags (1: Home Assistant answers), how many devices, the Pietato
                you're playing on (0xFF: none of them), each device's state (0 off, 1 on, 0xFE not set up, 0xFF not
                known), each device's kind (version 3), where you are (version 4, at +0x30: your pixels x and y, the
                way you face, stepping, what's up: walking, text, waiting or the home menu, and the room you're in),
                and at +0x40 a few words about the answer, for the game to say
    0x0203FA00  each device's id and what it is (a Home Assistant entity, or a Pietato's name), 80 bytes each
    0x0203F900  who else is in the house (version 4): how many (4 at most), then each one's pixels x and y, the way
                they face, stepping, and their name"""
import hashlib
import json
import os
import select
import socket
import struct
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import zipfile

from .config import clean_name, read_config, settings_glob
from .homeassistant import HA_FILE, HomeAssistant, ha_url
from .pilot import ask_post

GAME_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "housewalk", "housewalk.gba")
                               # (beside pitato's folder: in the Pietato folder, and where setup.sh puts that folder)
GAME_TITLE = "Housewalk"       # (the game as it comes with Pietato, with the sample house)
GAME_CODE = b"HWLK"            # the cartridge's code, at 0xAC
LINK, DEVTABLE = 0x0203FF00, 0x0203FA00
LINK_SIZE, DEV_SIZE, DEVICES = 128, 80, 16
NOTE_AT, NOTE_MOST = 0x40, 63  # where the answer's words go, and how many at most
ME_AT = 0x30                   # where you are, as the game says it (version 4): x, y, facing, stepping, mode, room
OTHERS, OTHER_MAX, OTHER_SIZE = 0x0203F900, 4, 24   # who else is in the house, for the game to draw
HOUSE_PORT = 5451              # where Pietatos playing Housewalk say where they are in it, to each other (UDP)
HOUSE_HOST = ""                # ...at every address of this Pi's (the tests' Pietatos share a machine: each at its own)
SAY_EVERY = 1.0                # seconds between saying where you are while you stand still (at once when you move)
GONE = 3.0                     # seconds without a word from another player: gone
PEER_ADDRS_EVERY = 5.0         # seconds between looking at which of your Pietatos are about (their addresses)
WHO = "housewalk"              # (what its words to the others start with)
ALL_OFF = 0xF0                 # the request for every device: all off
TOGGLE, ON, OFF = 0, 1, 2
OK, ERROR, NOT_SET_UP = 0, 1, 2
K_LIGHT, K_LAMP, K_TV, K_PLUG, K_OUTDOOR = 0, 1, 2, 3, 4   # the kinds of device, as the game has them...
K_PIETATO = 5                  # ...and one that's one of your Pietatos (the others are Home Assistant's)
FITS = {K_LIGHT: ("light", "switch"), K_LAMP: ("light", "switch"), K_OUTDOOR: ("light", "switch"),
        K_PLUG: ("switch", "fan", "light"), K_TV: ("media_player",)}   # what each can be in Home Assistant, by name
FILL_AGAIN = 30.0              # seconds before asking Home Assistant again what the devices with no entity are
LOOK_EVERY = 0.15              # seconds between looks at the game's link block
HA_EVERY = 3.0                 # ...between asking Home Assistant how your devices are (each by itself: a big
                               # Home Assistant's every state at once is a lot for a Pi Zero to read)
PEERS_EVERY = 5.0              # ...between asking your other Pietatos in the house what they're playing
DEVICES_EVERY = 10.0           # ...between reading the game's devices again (another house, after a reset)
HA_TIMEOUT = 4.0               # seconds Home Assistant has to answer (the game waits five for an answer)
PEER_TIMEOUT = 3.0             # ...and another Pietato
OFF_STATES = ("off", "standby", "closed", "idle_off", "locked")
UNKNOWN_STATES = ("unavailable", "unknown")
PRESS_ONLY = ("scene", "script", "button")      # Home Assistant's that are only ever pressed (on, never off)
NO_HA = "Home Assistant isn't set up here: Settings > Home Assistant."
NOT_ANSWERING = "It isn't answering. Is it on?"   # (the game's words: the one you're facing, at most NOTE_MOST)
NOT_AROUND = "No Pietato called {} is around right now."
WANTS_PASSWORD = "It wants its web page's password. Control it once from Home."
TOO_OLD = "It needs updating first: System > Update software."
THIS_ONE = "That's this Pietato. You're playing on it."


def is_housewalk(path):
    """The game's cartridge is Housewalk's (its code in its header; a zip's .gba, read only as far as that)."""
    try:
        if path.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                name = next((n for n in z.namelist() if n.lower().endswith(".gba")), None)
                if name is None:
                    return False
                with z.open(name) as f:
                    head = f.read(0xB0)
        else:
            with open(path, "rb") as f:
                head = f.read(0xB0)
    except (OSError, zipfile.BadZipFile, RuntimeError):
        return False
    return head[0xAC:0xB0] == GAME_CODE


def house_of(path):
    """Which house a Housewalk game's is: its house's own bytes, hashed (the same house on two Pietatos, whoever
    made it, is one; the game itself may be older on one). '' if it can't be read."""
    try:
        if path.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                name = next((n for n in z.namelist() if n.lower().endswith(".gba")), None)
                if name is None:
                    return ""
                with z.open(name) as f:
                    rom = f.read(32 << 20)
        else:
            with open(path, "rb") as f:
                rom = f.read(32 << 20)
    except (OSError, zipfile.BadZipFile, ValueError):
        return ""
    return hashlib.sha1(rom[0x40000:] if len(rom) > 0x40000 else rom).hexdigest()[:16]


def others_block(others):
    """The game's list of who else is in the house (OTHERS): how many, then each one's x and y (pixels), the way
    they face, whether they're stepping, and their name. others: [(name, x, y, facing, stepping)]."""
    out = bytearray(4 + OTHER_MAX * OTHER_SIZE)
    others = others[:OTHER_MAX]
    out[0] = len(others)
    for k, (name, x, y, d, m) in enumerate(others):
        at = 4 + k * OTHER_SIZE
        struct.pack_into("<HHBB", out, at, x & 0xFFFF, y & 0xFFFF, d & 3, 1 if m else 0)
        out[at + 8:at + 24] = ascii_words(name)[:15].encode().ljust(16, b"\0")
    return bytes(out)


def peer_address(url):
    """The address another Pietato's words are sent to and heard from, from its web page's: '' if there's none."""
    try:
        host = urllib.parse.urlsplit(url).hostname or ""
        return socket.gethostbyname(host) if host else ""
    except (OSError, ValueError):
        return ""


class Presence:
    """Where you are in the house, said to your other Pietatos playing it, and where they are: a UDP socket of its
    own (HOUSE_PORT) while the game plays, and a thread of its own that listens. Only your Pietatos (peers: their
    addresses) are listened to, and only about the same house."""

    def __init__(self, house, host=HOUSE_HOST, port=HOUSE_PORT):
        self.house, self.port = house, port
        self.peers = set()             # your other Pietatos' addresses: what they say is heard, and they're told
        self.heard = {}                # an address -> (name, x, y, facing, stepping, when)
        self.lock = threading.Lock()
        self.alive = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind((host, port))
        except OSError:
            self.sock.close()
            raise
        threading.Thread(target=self.listen, daemon=True, name="housewalk-others").start()

    def close(self):
        self.alive = False
        try:
            self.sock.close()
        except OSError:
            pass

    def say(self, name, x, y, d, m):
        """Where you are, to each of your others (one that isn't playing it hears nothing: nothing's listening)."""
        data = json.dumps({"k": WHO, "h": self.house, "n": ascii_words(name)[:15], "x": int(x), "y": int(y),
                           "d": int(d) & 3, "m": 1 if m else 0}, separators=(",", ":")).encode()
        with self.lock:
            peers = list(self.peers)
        for addr in peers:
            try:
                self.sock.sendto(data, (addr, self.port))
            except OSError:
                pass

    def listen(self):
        """(A thread of its own.) Where each of your others is, as it says (none but theirs, about this house)."""
        while self.alive:
            try:
                ready, _, _ = select.select([self.sock], [], [], 0.5)
                if not ready:
                    continue
                data, (addr, _) = self.sock.recvfrom(1024)
            except (BlockingIOError, InterruptedError):
                continue
            except (OSError, ValueError):
                return                                 # (closed)
            try:
                m = json.loads(data)
            except ValueError:
                continue
            with self.lock:
                if addr not in self.peers or not isinstance(m, dict) or m.get("k") != WHO or m.get("h") != self.house:
                    continue
            vals = [m.get(k) for k in ("x", "y", "d", "m")]
            name = m.get("n")
            if (not isinstance(name, str) or not name.strip() or len(name) > 15
                    or not all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 0xFFFF for v in vals)):
                continue
            with self.lock:
                self.heard[addr] = (name.strip(), vals[0], vals[1], vals[2] & 3, bool(vals[3]), time.monotonic())

    def others(self):
        """[(name, x, y, facing, stepping)] of your others in the house now (heard from lately), by name."""
        now = time.monotonic()
        with self.lock:
            for addr in [a for a, h in self.heard.items() if now - h[5] > GONE or a not in self.peers]:
                del self.heard[addr]
            return sorted((h[:5] for h in self.heard.values()), key=lambda h: (h[0].lower(), h[1], h[2]))


def house_set_up():
    """Home Assistant's set up here (Settings > Home Assistant): its address and its token, both saved."""
    cfg = read_config([settings_glob(HA_FILE)])
    return bool(ha_url(cfg.get("url", "")) and cfg.get("token", "").strip())


def house_games(yours):
    """Housewalk as it comes with Pietato, for the Games list: once Home Assistant's set up here (a game of your own
    house has nothing to do without it), and unless a game of yours goes by its name (your own house's: the editor
    names its ROM like it). yours: your own games, as find_games has them. [] or [it]."""
    if not os.path.isfile(GAME_FILE) or not house_set_up():
        return []
    if any(name_key(g.get("title")) == name_key(GAME_TITLE) for g in yours):
        return []
    return [{"path": GAME_FILE, "title": GAME_TITLE, "system": "gba"}]


def ascii_words(text, most=NOTE_MOST):
    """Words the game's font has (plain ASCII: an accent's dropped, anything else is a ?), at most most of them."""
    text = unicodedata.normalize("NFKD", " ".join(str(text or "").split()))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return "".join(c if " " <= c <= "~" else "?" for c in text)[:most]


def name_key(name):
    return " ".join(str(name or "").split()).casefold()


def named_in(ids, name, kind):
    """The Home Assistant entity a device with none of its own is, by its name (its id in the game, kitchen_light):
    the one called that (Kitchen light), or with that id (light.kitchen_light), in the first of the domains its kind
    can be that has one. '' if none has, or two have (which would it be?). ids: Home Assistant's states, by entity."""
    want = name_key(str(name or "").replace("_", " "))
    for domain in FITS.get(kind, ()) if want else ():
        same = [e for e, st in ids.items() if e.startswith(domain + ".")
                and want in (name_key(e.split(".", 1)[1].replace("_", " ")),
                             name_key((st.get("attributes") or {}).get("friendly_name")))]
        if same:
            return same[0] if len(same) == 1 else ""
    return ""


def state_byte(state):
    """A Home Assistant state as the game has it: 1 on, 0 off, 0xFF not known."""
    if state is None or state in UNKNOWN_STATES:
        return 0xFF
    return 0 if state in OFF_STATES else 1


def service_for(entity, turn_on):
    """The Home Assistant service that turns entity on (or off): (domain, service), or None for one that's only ever
    pressed (a scene, a script, a button: on only)."""
    domain = entity.split(".", 1)[0]
    if domain in PRESS_ONLY:
        return (domain, "press" if domain == "button" else "turn_on") if turn_on else None
    if domain == "lock":
        return domain, "unlock" if turn_on else "lock"
    if domain == "cover":
        return domain, "open_cover" if turn_on else "close_cover"
    return domain, "turn_on" if turn_on else "turn_off"


class HouseLink:
    """The link while Housewalk plays: a thread of its own looks at the game's link block every LOOK_EVERY seconds
    (only while the game's playing: not while its menu's up), keeps the heartbeat going and the devices' states in it,
    and does what the game asks on another thread (Home Assistant and your other Pietatos can take a moment; the game
    waits for its answer). It ends with the game. owner: media mode (its name, your other Pietatos and the passwords
    Control another Pietato was given)."""

    def __init__(self, run, owner, ha=None, host=HOUSE_HOST, port=HOUSE_PORT):
        self.run, self.owner = run, owner
        self.house = house_of((getattr(run, "game", None) or {}).get("path") or "")
        self.host, self.port = host, port              # (where the others in the house are heard)
        self.presence, self.presence_tried = None, False
        self.me, self.said_at = None, 0.0              # where you are, as last said to the others, and when
        self.others_due = self.others_said = None      # the game's list of who else is here: to write, and written
        self.ha = ha
        if self.ha is None:
            self.ha = HomeAssistant()
            self.ha.load([settings_glob(HA_FILE)])
        self.stopping = threading.Event()
        self.lock = threading.Lock()
        self.version = 0
        self.ids, self.whats, self.kinds = [], [], []   # each device: its id, its entity (or Pietato's name), kind
        self.filled = {}                               # a device with no entity of its own -> the one it is (fill_in)
        self.filled_for = None                         # ...for these devices (ids, whats, kinds), once it's known
        self.states = {}                               # Home Assistant entity -> its state
        self.ha_ok = False
        self.ha_why = ""
        self.peer_states = {}                          # a Pietato's name (name_key) -> (state byte, words)
        self.here = 0xFF
        self.job = None                                # (the request's number, a thread doing it, its answer)
        self.heartbeat = 0
        self.thread = threading.Thread(target=self.loop, daemon=True, name="housewalk")
        self.refresher = threading.Thread(target=self.refresh_loop, daemon=True, name="housewalk-states")

    def start(self):
        self.thread.start()
        self.refresher.start()
        return self

    def stop(self):
        self.stopping.set()

    def done(self):
        return self.stopping.is_set() or self.run.ended

    # -- the game's memory ------------------------------------------------------------------------------------------
    def peek(self, *ranges):
        """[bytes, ...] for each (address, length), or None (the game didn't answer, or hasn't that memory)."""
        spec = " ".join(f"{a:x}:{n:x}" for a, n in ranges)
        what, rest = self.run.ask(f"peek hw {spec}", ("peek",), 3.0, tag="hw")
        words = rest.split()[1:] if what == "peek" else []
        if len(words) != len(ranges) or "-" in words:
            return None
        try:
            return [bytes.fromhex(w) for w in words]
        except ValueError:
            return None

    def poke(self, writes):
        """Each (address, bytes) into the game's memory, in order, between two frames. True once it's done."""
        if not writes:
            return True
        spec = " ".join(f"{a:x}:{bytes(b).hex()}" for a, b in writes)
        return self.run.ask(f"poke hw {spec}", ("poke",), 3.0, tag="hw") == ("poke", "hw ok")

    # -- what's in the house ----------------------------------------------------------------------------------------
    def read_devices(self, blk):
        """The game's devices (its ids, what each is, its kind): False if they couldn't be read."""
        n = min(blk[12], DEVICES)
        got = self.peek((DEVTABLE, DEVICES * DEV_SIZE))
        if got is None:
            return False
        raw = got[0]
        ids, whats = [], []
        for i in range(n):
            rec = raw[i * DEV_SIZE:(i + 1) * DEV_SIZE]
            ids.append(rec[:32].split(b"\0")[0].decode("ascii", "replace"))
            whats.append(rec[32:].split(b"\0")[0].decode("ascii", "replace").strip())
        kinds = list(blk[0x20:0x20 + n]) if blk[4] >= 3 else [0] * n
        own = name_key(self.owner.own_name())
        here = next((i for i in range(n) if kinds[i] == K_PIETATO and whats[i] and name_key(whats[i]) == own), 0xFF)
        with self.lock:
            changed = (ids, whats, kinds) != (self.ids, self.whats, self.kinds)
            self.ids, self.whats, self.kinds, self.here = ids, whats, kinds, here
            if changed:                                # (another house: what its devices are, found again)
                self.filled, self.filled_for = {}, None
        if changed:
            print(f"housewalk: {n} devices, {sum(k == K_PIETATO for k in kinds)} of them Pietatos"
                  + (f" (playing on {whats[here]})" if here != 0xFF else ""), flush=True)
        return True

    def what_of(self, i):
        """(The lock held.) What device i is: its own entity (or Pietato's name), or the one fill_in found for it."""
        return self.whats[i] or ("" if self.kinds[i] == K_PIETATO else self.filled.get(i, ""))

    def entities(self):
        with self.lock:
            return [self.what_of(i) for i, k in enumerate(self.kinds) if k != K_PIETATO and self.what_of(i)]

    def pietatos(self):
        with self.lock:
            return [(i, w) for i, (w, k) in enumerate(zip(self.whats, self.kinds))
                    if w and k == K_PIETATO and i != self.here]

    def state_bytes(self):
        with self.lock:
            whats, kinds, here = [self.what_of(i) for i in range(len(self.kinds))], list(self.kinds), self.here
        out = []
        for i, (w, k) in enumerate(zip(whats, kinds)):
            if not w:
                out.append(0xFE)
            elif k == K_PIETATO:
                out.append(1 if i == here else self.peer_states.get(name_key(w), (0xFF, ""))[0])
            elif not self.ha.configured or not self.ha_ok:
                out.append(0xFF)
            else:
                out.append(state_byte(self.states.get(w)))
        return bytes(out + [0] * (DEVICES - len(out)))

    # -- the loop ---------------------------------------------------------------------------------------------------
    def loop(self):
        seen, devices_at = False, 0.0
        while not self.done():
            if self.run.state != "on":                 # (its menu's up, or it's starting: nothing changes)
                self.stopping.wait(0.3)
                continue
            got = self.peek((LINK, LINK_SIZE))
            blk = got[0] if got else None
            if blk is None or blk[:4] != GAME_CODE:    # (not started yet, or not Housewalk at all)
                seen = False
                self.stopping.wait(0.5)
                continue
            now = time.monotonic()
            self.version = blk[4]
            if (not seen or now - devices_at > DEVICES_EVERY) and self.read_devices(blk):
                devices_at = now
            req, slot, action, ack = blk[5], blk[6], blk[7], blk[8]
            writes = []
            if not seen:                               # (asked before this link was here: not done now)
                seen = True
                if req != ack:
                    writes.append((LINK + 8, bytes([req])))
                    ack = req
            job = self.job
            if job is not None and job[0] != req:      # (the game started again meanwhile: that answer's for nobody)
                self.job = job = None
            if req != ack and job is None:
                job = self.job = [req, None, None]
                job[1] = threading.Thread(target=self.do_job, args=(job, slot, action), daemon=True,
                                          name="housewalk-job")
                job[1].start()
            self.heartbeat = (self.heartbeat + 1) & 0xFF
            writes.append((LINK + 0x0A, bytes([self.heartbeat, 1 if self.ha_ok else 0])))
            if self.version >= 3:
                writes.append((LINK + 0x0D, bytes([self.here])))
            writes.append((LINK + 0x10, self.state_bytes()))
            if self.version >= 4:
                writes += self.with_others(blk, now)
            finished = job is not None and job[2] is not None
            if finished:                               # (done: its words and how it went, then that it's done)
                result, note = job[2]
                if self.version >= 3:
                    writes.append((LINK + NOTE_AT, ascii_words(note).encode().ljust(64, b"\0")))
                writes.append((LINK + 9, bytes([result])))
                writes.append((LINK + 8, bytes([job[0]])))
            if self.poke(writes):
                self.others_said = self.others_due
                if finished:                           # (not said: said at the next look)
                    self.job = None
            self.stopping.wait(LOOK_EVERY)
        if self.presence is not None:
            self.presence.close()

    def with_others(self, blk, now):
        """(The loop's, version 4.) Where you are (as the game says), said to your others in the house: at once when
        it's changed, else every SAY_EVERY seconds; and where they are, for the game: [(address, bytes)] to write
        (none while they're where the game has them)."""
        if self.presence is None:
            if self.presence_tried:
                return []
            self.presence_tried = True
            try:
                self.presence = Presence(self.house, self.host, self.port)
            except OSError as ex:
                print(f"housewalk: the others in the house can't be heard here ({ex})", flush=True)
                return []
        x, y = struct.unpack_from("<HH", blk, ME_AT)
        me = (x, y, blk[ME_AT + 4] & 3, blk[ME_AT + 5])
        if me != self.me or now - self.said_at >= SAY_EVERY:
            self.me, self.said_at = me, now
            self.presence.say(self.owner.own_name(), *me)
        self.others_due = others_block(self.presence.others())
        return [] if self.others_due == self.others_said else [(OTHERS, self.others_due)]

    def refresh_loop(self):
        """(Its own thread.) What the devices with no entity of their own are (fill_in: once for the house), Home
        Assistant's states every HA_EVERY seconds, and your other Pietatos' every PEERS_EVERY, for the game's
        devices."""
        ha_at = peers_at = fill_at = addrs_at = 0.0
        tried = None
        while not self.done():
            now = time.monotonic()
            if self.presence is not None and now - addrs_at >= PEER_ADDRS_EVERY:
                addrs_at = now                         # (your other Pietatos' addresses: the others in the house)
                pie = getattr(self.owner, "pie", None)
                addrs = {a for a in (peer_address(u) for u, _ in (pie.peer_list() if pie else [])) if a}
                with self.presence.lock:
                    self.presence.peers = addrs
            with self.lock:
                devices = list(zip(self.ids, self.whats, self.kinds))
                unknown = devices != self.filled_for
            if devices and unknown and self.ha.configured and (devices != tried or now - fill_at >= FILL_AGAIN):
                tried, fill_at = devices, now
                self.fill_in()
            if self.ids and now - ha_at >= HA_EVERY:
                ha_at = now
                self.refresh_ha()
            if self.ids and now - peers_at >= PEERS_EVERY:
                peers_at = now
                for _, name in self.pietatos():
                    if self.done():
                        return
                    self.peer_states[name_key(name)] = self.ask_peer(name, "look")[1:3]
            self.stopping.wait(0.5)

    def refresh_ha(self, only=None):
        """How the house's Home Assistant devices are, each asked for by itself (only: just that one, after it's been
        changed). One Home Assistant hasn't got: not known."""
        if not self.ha.configured:
            self.ha_ok, self.ha_why = False, NO_HA
            return
        for entity in [only] if only else self.entities():
            try:
                st = self.ha.call("GET", "/api/states/" + urllib.parse.quote(entity, safe=".:"), timeout=HA_TIMEOUT)
                self.states[entity] = st.get("state") if isinstance(st, dict) else None
            except urllib.error.HTTPError as ex:
                if ex.code != 404:
                    return self.ha_failed(ex)
                self.states[entity] = None
            except Exception as ex:
                return self.ha_failed(ex)
        self.ha_ok, self.ha_why = True, ""

    def ha_failed(self, ex):
        if self.ha_ok:
            print(f"housewalk: Home Assistant: {self.ha.why(ex)}", flush=True)
        self.ha_ok, self.ha_why = False, self.ha.why(ex)

    def fill_in(self):
        """(The states' thread.) Each device with no Home Assistant entity of its own (the sample house's, say): the one
        in Home Assistant with its name (named_in). And the house's TV, if it's still without one (and it's the only
        such TV): this Pietato's own, as its TV Remote has it. Asked once for the house (Home Assistant's every state,
        once); False if Home Assistant didn't answer (asked again in a while)."""
        with self.lock:
            devices = list(zip(self.ids, self.whats, self.kinds))
        want = [i for i, (_, w, k) in enumerate(devices) if not w and k in FITS]
        filled = {}
        if want:
            try:
                states = self.ha.call("GET", "/api/states", timeout=15) or []
            except Exception as ex:
                self.ha_failed(ex)
                return False
            ids = {st.get("entity_id"): st for st in states if isinstance(st, dict) and st.get("entity_id")}
            taken = {w for _, w, _ in devices if w}
            for i in want:
                e = named_in(ids, devices[i][0], devices[i][2])
                if e and e not in taken:
                    filled[i] = e
                    taken.add(e)
            tvs = [i for i in want if devices[i][2] == K_TV and i not in filled]
            tv = self.own_tv(ids) if len(tvs) == 1 else ""
            if tv and tv not in taken:
                filled[tvs[0]] = tv
        with self.lock:
            if list(zip(self.ids, self.whats, self.kinds)) != devices:
                return False                           # (another house meanwhile: its turn next)
            self.filled, self.filled_for = filled, devices
        if filled:
            print("housewalk: found in Home Assistant: " + ", ".join(f"{devices[i][0]} is {e}"
                                                                     for i, e in sorted(filled.items())), flush=True)
        return True

    def own_tv(self, ids):
        """This Pietato's TV, as its TV Remote has it: the one picked there, of the ones Settings > Home Assistant
        names (or else the ones Home Assistant says are TVs); the first, if none's been picked. '' if there's none."""
        tvs = list(self.ha.listed) or HomeAssistant.find_tvs(ids)
        setting = getattr(self.owner, "setting", None)
        pick = setting("ha_tv") if callable(setting) else ""
        return pick if pick in tvs else (tvs[0] if tvs else "")

    # -- what the game asks -----------------------------------------------------------------------------------------
    def do_job(self, job, slot, action):
        """(Its own thread.) What the game asked, done: job[2] = (how it went, a few words for the game to say)."""
        try:
            if slot == ALL_OFF:
                out = self.all_off()
            else:
                with self.lock:
                    known = slot < len(self.ids)
                    what = self.what_of(slot) if known else ""
                    kind = self.kinds[slot] if known else 0
                    here = slot == self.here
                if not known or not what:
                    out = NOT_SET_UP, ""
                elif kind == K_PIETATO:
                    out = (OK, THIS_ONE) if here else self.pietato_job(what, action)
                else:
                    out = self.ha_job(what, action)
        except Exception as ex:                        # (whatever went wrong: the game's told, not left waiting)
            print(f"housewalk: {ex!r}", flush=True)
            out = ERROR, "Something went wrong on the Pietato."
        job[2] = out

    def ha_job(self, entity, action):
        if not self.ha.configured:
            return ERROR, NO_HA
        turn_on = action == ON or (action == TOGGLE and (state_byte(self.states.get(entity)) != 1
                                                         or entity.split(".", 1)[0] in PRESS_ONLY))
        service = service_for(entity, turn_on)
        if service is None:
            return OK, ""
        try:
            self.ha.service(*service, entity_id=entity)
        except Exception as ex:
            self.ha_ok, self.ha_why = False, self.ha.why(ex)
            return ERROR, self.ha_why
        self.ha_ok = True
        self.states[entity] = "on" if turn_on else "off"   # (as asked, till Home Assistant says otherwise)
        time.sleep(0.3)                                # (a moment for it to have changed)
        self.refresh_ha(entity)
        if not self.ha_ok:                             # (it was done: only the look after it didn't answer)
            self.ha_ok, self.states[entity] = True, "on" if turn_on else "off"
        return OK, ""

    def pietato_job(self, name, action):
        state = self.peer_states.get(name_key(name), (0xFF, ""))[0]
        if action == TOGGLE and state not in (0, 1):   # (not known: asked first, to know which way to switch it)
            result, state, words = self.ask_peer(name, "look")
            if result != OK:
                self.peer_states[name_key(name)] = (state, words)
                return result, words
        do = {ON: "resume", OFF: "pause"}.get(action) or ("pause" if state == 1 else "resume")
        result, got_state, words = self.ask_peer(name, do)
        self.peer_states[name_key(name)] = (got_state, words)
        return result, words

    def ask_peer(self, name, do):
        """Another of your Pietatos, asked what it's playing (look), or to pause it or play it on: (how it went, its
        state for the game, a few words about it)."""
        url = next((u for u, host in self.owner.pie.peer_list() if name_key(host) == name_key(name)), None)
        if url is None:
            return ERROR, 0xFF, NOT_AROUND.format(name)
        password = (self.owner.state.get("pilot") or {}).get(url)
        got = ask_post(url + "/api/playing", {"do": do}, PEER_TIMEOUT, password)
        if got is None:
            return ERROR, 0xFF, NOT_ANSWERING
        if got.get("status") == 401:
            return ERROR, 0xFF, WANTS_PASSWORD
        if got.get("status") in (404, 405):
            return ERROR, 0xFF, TOO_OLD
        if got.get("ok") is not True:
            return ERROR, 0xFF, clean_name(got.get("error"), NOTE_MOST) or NOT_ANSWERING
        return OK, 1 if got.get("playing") is True else 0, clean_name(got.get("said"), NOTE_MOST)

    def all_off(self):
        """Every device off: Home Assistant's (not a scene, a script or a button: those are only ever pressed), and
        what your other Pietatos in the house are playing, paused."""
        result, why = OK, ""
        if self.entities() and not self.ha.configured:
            result, why = ERROR, NO_HA
        for entity in self.entities() if self.ha.configured else []:
            service = service_for(entity, False)
            if service is None:
                continue
            try:
                self.ha.service(*service, entity_id=entity)
                self.states[entity] = "off"
            except Exception as ex:
                result, why = ERROR, self.ha.why(ex)
        for _, name in self.pietatos():
            if self.peer_states.get(name_key(name), (0, ""))[0] == 1:
                got = self.ask_peer(name, "pause")
                self.peer_states[name_key(name)] = got[1:3]
        if not self.entities() and not self.pietatos():
            return NOT_SET_UP, ""
        return result, why
