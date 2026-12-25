"""Settings > Copy settings (pitato/settingscopy.py, screens/settingscopy.py): another of your Pietatos' sign-ins and
settings, copied to this one.

First how it's sealed: only the key it's for opens it, nothing of it can be read on the way, one that's been touched
isn't opened, and the number both show is the same only for the same key. Then what there is to copy, each thing read
from one Pietato, checked, and put in another: the same there, private files only root can read, its own name, sound and
microphone left alone, what's on the other machine itself (localhost) at that one's address, a new Pietato's first
files not taken for yours, and nonsense left out. Then two Pietatos for real, this one and another in a process of its
own (peer_pietato.py): asked, the same number on both, an A that wasn't meant for it doesn't count, yes, what to copy
picked, copied, Pietato started again, and all of it undone; no, nobody answering, not wanted after all, an older one,
one that's off, one that doesn't know this one. Then who can say yes: its own buttons; its web page only once that has
a password; never another Pietato controlling it. Last, the web page's Settings, and the page drawn at several sizes."""
import http.server, json, os, re, shutil, subprocess, sys, threading, time
import urllib.request
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import gk_static
import pitato.screens.settingscopy as CS
import pitato.settingscopy as C

S = SP + "/t_settingscopy"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


# ---- sealed ---------------------------------------------------------------------------------------------------------
key, other = C.Key(), C.Key()
thing = {"v": 1, "items": {"plex": {"cfg": {"token": "plex-secret-token"}}}, "long": "é" * 200_000}
box = C.seal(thing, key.cert)
check("what's sealed for a key, it opens", key.open(box) == thing)
check("...nothing of it can be read on the way", b"plex-secret" not in box and b"token" not in box)


def opens(k, b):
    try:
        return k.open(b)
    except (OSError, ValueError):
        return None


bad = bytearray(box)
bad[len(bad) // 2] ^= 1
check("...another key doesn't open it", opens(other, box) is None)
check("...nor does its own, once a bit of it's been changed on the way", opens(key, bytes(bad)) is None)
check("...or some of it's missing", opens(key, box[:-100]) is None and opens(key, b"") is None)
check("the key's in a folder nobody else can look in", os.stat(key.folder).st_mode & 0o77 == 0
      and os.stat(key.folder + "/key").st_mode & 0o77 == 0)
n1, n2 = C.number_of(key.cert), C.number_of(other.cert)
check(f"the number: six digits ({n1}, {n2}), the same each time for a key, another for another",
      re.fullmatch(r"\d{3} \d{3}", n1) and n1 == C.number_of(key.cert + "\n") and n1 != n2)
check("a key's certificate, and nothing else, is taken for one",
      C.cert_ok(key.cert) and not any(C.cert_ok(c) for c in (
          key.cert + other.cert, "x" + key.cert, key.cert + "rm -rf", "", None, 5, key.cert.replace("\n", "\r\n", 1),
          "-----BEGIN CERTIFICATE-----\n" + "A" * 5000 + "\n-----END CERTIFICATE-----\n")))
key.close(), other.close()
check("...and its folder's gone once it's done with", not os.path.exists(key.folder)
      and not os.path.exists(other.folder))


# ---- one Pietato with everything, and a new one ---------------------------------------------------------------------
SECRETS = ("plex-secret", "plexserver-secret", "jelly-secret", "ha-secret", "pihole-secret", "retro-secret",
           "nas-secret")
FILES = {"plex.txt": "# by hand\nquality = 720\n", "jellyfin.txt": "server = localhost:8096\nuser = sam\n",
         "homeassistant.txt": "url = http://localhost:8123\ntoken = ha-secret\n",
         "pihole.txt": "address = 127.0.0.1\npassword = pihole-secret\n",
         "retroachievements.txt": "user = SamPlays\npassword = retro-secret\n",
         "radio.txt": "# Extra stations\nJazz | http://radio.example.com/jazz.mp3\nOwn | "
                      "http://127.0.0.1:8000/own.ogg\n",
         "streams.txt": "Harbour | https://example.com/harbour.m3u8\n",
         "streams.m3u": "#EXTM3U\n#EXTINF:-1,Hills\nhttps://example.com/hills.m3u8\n",
         "camera.txt": "camera = 10.0.0.8 Garage\ncamera = 10.0.0.9:8080 Garden\n",
         "finance.txt": "stocks = MSFT, NVDA\ncoins = bitcoin\n",
         "bot.txt": "server = http://10.0.0.5:11434\nmodel = gemma3:4b\nmic = plughw:CARD=Theirs\nname = Sam\n"
                    "voice = en_GB-alan-medium\n",
         "shortcuts.txt": "Browser = win+1\nMute = mute\n", "webui.txt": "password = page-secret\n"}
SETTINGS = {"name": "den", "wallpaper": "Aurora", "accent": "Teal", "home_style": "Glass", "look": "Light",
            "clock": "24-hour", "units": "°C", "sound": "HDMI", "screen": "Fill", "ha_tv": "media_player.den",
            "location": {"name": "Springfield", "region": "Illinois", "lat": 39.8, "lon": -89.64},
            "konami": [{"keys": ["up", "up", "a"], "do": "tv:on"}]}


def home(name, full=False):
    """A Pietato's own folders, new or with everything in them."""
    h = f"{S}/{name}/home/u"
    s = h + "/.pietato"
    os.makedirs(s)
    if full:
        for n, text in FILES.items():
            with open(f"{h}/{n}", "w") as f:
                f.write(text)
        kept = {"plex.json": {"client": name + "-client", "token": "plex-secret", "server": "http://10.0.0.6:32400",
                              "server_token": "plexserver-secret", "server_name": "Basement"},
                "jellyfin.json": {"device": name + "-device", "server": "http://localhost:8096", "server_id": "abc",
                                  "server_name": "Films", "token": "jelly-secret", "user": "u1", "user_name": "Sam",
                                  "login": "sam", "typed": "localhost:8096"},
                "computers.json": [{"host": "nas.lan", "port": 0, "how": "smb", "user": "sam", "password": "nas-secret",
                                    "home": "Films", "addr": "nas.lan"}],
                "state.json": {"settings": SETTINGS, "cam_turn": {"10.0.0.8": 90},
                               "cam_flip": {"10.0.0.9:8080": True}}}
        for n, v in kept.items():
            with open(f"{s}/{n}", "w") as f:
                json.dump(v, f)
        with open(s + "/known_hosts", "w") as f:
            f.write("nas.lan ssh-ed25519 AAAA\n")
    return h


class FB:
    w, h = 640, 480

    def __init__(self, w=640, h=480):
        self.w, self.h, self.img = w, h, None

    def show(self, img):
        self.img = img.copy()

    def show_part(self, img, box): pass
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.list_devices = lambda: []
real_run = g.subprocess.run
g.subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
                                         if isinstance(cmd, (list, tuple)) and cmd[:1] in (
                                             ["chvt"], ["fgconsole"], ["setterm"], ["amixer"]) else real_run(cmd, *a,
                                                     **k))


def media(h, size=(640, 480)):
    """That Pietato, started: its media mode, in this process."""
    s = h + "/.pietato"
    g.STATE_FILE = s + "/state.json"; g.CACHE_DIR = s + "/cache"; g.PLEX_FILE = s + "/plex.json"
    g.JELLYFIN_FILE = s + "/jellyfin.json"; g.COMPUTERS_FILE = s + "/computers.json"; g.NET_ROOT = s + "/net"
    g.KNOWN_HOSTS = s + "/known_hosts"; g.PADS_FILE = s + "/pads.json"; g.GROUP_LOG = s + "/group.json"
    g.home_dir = lambda: h
    for lib in g.LIBRARY:                              # (gk_static's use_home, for one after another)
        if lib.get("files"):
            lib["files"] = [os.path.join(h, os.path.basename(f)) for f in lib["files"]]
    gk_static.use_home(g, h)
    m = g.Media()
    m.load_fonts()
    m.fb, m.active = FB(*size), True
    m.restarts, m.toasts, was = [], [], m.toast
    m.system_do = lambda what, *a: m.restarts.append(what)
    m.toast = lambda text, secs=4: (m.toasts.append(text), was(text, secs))[1]
    return m


den = media(home("den", full=True))
sent = json.loads(json.dumps(C.pack(den)))
check(f"everything there is to copy, of one with everything: {len(sent['items'])}",
      list(sent["items"]) == [i.key for i in C.ITEMS])
check("...not its own name for itself at Plex or Jellyfin, nor its web page's password, nor its microphone",
      not any(x in json.dumps(sent) for x in ("den-client", "den-device", "page-secret", "CARD=Theirs")))
theirs = C.unpack(sent, "10.0.0.4")
check("...and all of it makes sense to another", list(theirs) == list(sent["items"]))
new = media(home("new"))
new.set_setting("name", "attic")
new.set_setting("sound", "Headphones")
rows = C.rows_for(new, theirs)
check("a new one has none of it: all of it's picked", len(rows) == len(C.ITEMS) and all(
    r["take"] and not r["same"] and not r["here"] for r in rows))
print("       " + "; ".join(f"{r['name']}: {r['said']}" for r in rows))
check("...what it is, said with nothing secret in it", not any(x in json.dumps(rows) for x in SECRETS)
      and next(r for r in rows if r["key"] == "radio")["said"] == "2 stations"
      and next(r for r in rows if r["key"] == "streams")["said"] == "2 streams"
      and next(r for r in rows if r["key"] == "plex")["said"] == "Basement"
      and next(r for r in rows if r["key"] == "jellyfin")["said"] == "Films as Sam")
NEW = f"{S}/new/home/u"
client, device = new.plex.cfg["client"], new.jellyfin.cfg["device"]
before = {k: C.BY_KEY[k].keep(new) for k in theirs}
check("put in, all of it", C.put_in(new, theirs) == [])
new = media(NEW)                                       # (started again)
check("...signed in to Plex and Jellyfin, as another of yours, not as that one",
      new.plex.signed_in and new.plex.ready and new.plex.cfg["server_name"] == "Basement"
      and new.plex.cfg["client"] == client and new.jellyfin.cfg["token"] == "jelly-secret"
      and new.jellyfin.cfg["device"] == device)
got = {n: open(f"{NEW}/{n}").read() for n in FILES if os.path.exists(f"{NEW}/{n}")}
check("...its settings files, as they are there", all(got[n] == FILES[n] for n in (
    "plex.txt", "retroachievements.txt", "streams.txt", "streams.m3u", "camera.txt", "finance.txt", "shortcuts.txt")))
check("...what's on that machine itself, at its address from here: Home Assistant, Pi-hole, Jellyfin, a station",
      "url = http://10.0.0.4:8123\n" in got["homeassistant.txt"] and "address = 10.0.0.4\n" in got["pihole.txt"]
      and "server = 10.0.0.4:8096\n" in got["jellyfin.txt"] and "http://10.0.0.4:8000/own.ogg" in got["radio.txt"]
      and new.jellyfin.cfg["server"] == "http://10.0.0.4:8096")
private = [n for n in ("plex.txt", "jellyfin.txt", "homeassistant.txt", "pihole.txt", "retroachievements.txt")]
check("...with passwords in them: only root can read them", all(
    os.stat(f"{NEW}/{n}").st_mode & 0o77 == 0 for n in private) and all(
    os.stat(f"{NEW}/.pietato/{n}").st_mode & 0o77 == 0 for n in ("plex.json", "jellyfin.json", "computers.json",
                                                                "known_hosts")))
check("...no web page's password", "webui.txt" not in got)
check("...your other computers, and how to sign in to them", new.computers.get("nas.lan")["password"] == "nas-secret"
      and "ssh-ed25519" in open(g.KNOWN_HOSTS).read())
st = new.state["settings"]
check("...how it looks, where Weather is, the TV Home Assistant has, your codes", all(st.get(k) == SETTINGS[k]
        for k in (
    "wallpaper", "accent", "home_style", "look", "clock", "units", "location", "ha_tv", "konami")))
check("...each camera turned as it is there", new.state["cam_turn"] == {"10.0.0.8": 90}
      and new.state["cam_flip"] == {"10.0.0.9:8080": True})
check("...its own name, sound and screen as they were", (new.setting("name"), new.setting("sound"),
                                                         new.setting("screen"))
      == ("attic", "Headphones", "Fit"))
rows = C.rows_for(new, theirs)
check("the same again: nothing to do", all(r["same"] and not r["take"] for r in rows))
check("all of it, put back as it was", C.put_in(new, before, back=True) == [])
new = media(NEW)
check("...a new one again: signed out, no files, nothing kept", not new.plex.signed_in
      and not new.jellyfin.cfg.get("token")
      and not new.computers.list and C.pack(new)["items"] == {}
      and not any(os.path.exists(f"{NEW}/{n}") for n in FILES if n != "webui.txt")
      and new.setting("wallpaper") == g.SETTINGS_DEFAULT["wallpaper"] and new.setting("name") == "attic")

# what setup.sh puts there to start with isn't yours
setup = open(ROOT + "/setup.sh").read()


def heredoc(end):
    return re.search(r"<<'?" + end + r"'?\n(.*?\n)" + end + r"\n", setup, re.S).group(1)


head = re.search(r'FIN_HEAD="(.*?)"\n', setup, re.S).group(1)
for n, text in (("radio.txt", heredoc("RADIO")), ("streams.txt", heredoc("STREAMS")),
                ("finance.txt", heredoc("FINANCE").replace("$FIN_HEAD", head))):
    with open(f"{NEW}/{n}", "w") as f:
        f.write(text)
check("as setup.sh leaves it, there's nothing of yours to lose on it", "stocks = " in text and C.pack(new)["items"]
      == {})
for n in ("radio.txt", "streams.txt", "finance.txt"):
    os.remove(f"{NEW}/{n}")

# its own microphone, its own picture
with open(NEW + "/bot.txt", "w") as f:
    f.write("model = llama3\nmic = plughw:CARD=Mine\n")
new.set_setting("wallpaper", "Picture")
new.set_setting("picture", "/home/u/Pictures/cat.jpg")
was = {k: C.BY_KEY[k].keep(new) for k in ("bot", "look")}
check("the Bot and the look, put over this one's own", C.put_in(new, {k: theirs[k] for k in ("bot", "look")}) == [])
bot = open(NEW + "/bot.txt").read()
check("...the microphone it listens with stays this one's", bot.count("mic =") == 1
      and "mic = plughw:CARD=Mine\n" in bot
      and "model = gemma3:4b\n" in bot and "llama3" not in bot)
C.put_in(new, was, back=True)
check("...and put back to the letter: its picture on the wall, its Bot", new.setting("wallpaper") == "Picture"
      and open(NEW + "/bot.txt").read() == "model = llama3\nmic = plughw:CARD=Mine\n")
den.set_setting("wallpaper", "Picture")
look = C.BY_KEY["look"].get(den)
check("one with a picture of its own on the wall: the rest of its look, and this one's wallpaper as it is",
      "wallpaper" not in look and look["accent"] == "Teal" and (C.BY_KEY["look"].put(new, look),
                                                               new.setting("wallpaper"))[1] == "Picture")
os.remove(NEW + "/bot.txt")
with open(NEW + "/bot.txt", "w") as f:
    f.write("mic = plughw:CARD=Mine\n")
check("a Bot with only a microphone picked is no Bot of yours", C.BY_KEY["bot"].get(new) is None)
os.remove(NEW + "/bot.txt")
with open(NEW + "/friend.txt", "w") as f:
    f.write("model = llama3\nserver = 10.0.0.5\n")
check("bot.txt by its earlier name (friend.txt) counts", "llama3" in C.BY_KEY["bot"].get(new)["files"]["bot.txt"])
os.remove(NEW + "/friend.txt")

# nonsense
junk = {"plex": {"cfg": {"token": ["x"]}}, "jellyfin": "x", "homeassistant": {"files": {"homeassistant.txt": 5}},
        "pihole": {"files": {"../../etc/passwd": "x"}}, "cheevos": {"files": {"retroachievements.txt": "a\0b = c"}},
        "computers": {"list": [{"host": "x\nProxyCommand evil", "how": "ssh"}]}, "radio": {"files": []},
        "streams": {"files": {"streams.txt": "x" * 1_000_001}}, "cameras": None, "weather": {"location": {"lat": 200}},
        "look": {"wallpaper": "Nowhere", "accent": 5},
        "codes": {"konami": [{"do": 5}]}, "whatever": {"x": 1}, "bot": {"files": {"bot.txt": "mic = x\n"}}}
check("nonsense isn't taken", C.unpack({"v": 1, "items": junk}) == {} and C.unpack([]) == {} and C.unpack({}) == {}
      and C.unpack({"items": 5}) == {})
older = C.unpack({"v": 1, "items": {"marks": [{"url": "https://example.com/", "title": "Example"}],
                                    "look": {"accent": "Teal"}}})
check("an older Pietato's bookmarks (its own web browser's, which this one hasn't): left, the rest taken",
      "marks" not in C.BY_KEY and older == {"look": {"accent": "Teal"}})
got = C.unpack({"items": {"plex": {"cfg": {"token": "t", "client": "x", "__class__": "y", "server": {"a": 1}}},
                          "radio": {"files": {"radio.txt": "A | http://a\x1b[2J\r\nB | http://b\n",
                                              "webui.txt": "p"}}}})
check("...nor what's in among the rest: only what's known, no control characters, no file that isn't its own",
      got == {"plex": {"cfg": {"token": "t"}, "file": None}, "radio": {"files": {"radio.txt":
                                                                               "A | http://a[2J\nB | http://b\n"}}})
check("localhost in a word isn't an address", C.from_there("url = http://localhost.example.com\nname = localhost\n",
                                                           "9.9.9.9")
      == "url = http://localhost.example.com\nname = localhost\n")


# ---- two Pietatos ----------------------------------------------------------------------------------------------------
def pump(m, secs=0.0, until=None):
    """This one's main loop, a while."""
    end = time.monotonic() + secs
    while True:
        while m.soon_jobs:
            m.soon_jobs.popleft()()
        now = time.monotonic()
        if m.invite is not None:
            m.invite_tick(now)
        m.copy_tick(now)
        if until is not None and until():
            return True
        if now > end:
            return False
        time.sleep(0.02)


me = media(home("me"))
MINE = f"{S}/me/home/u"
me.set_setting("name", "attic")
with open(MINE + "/radio.txt", "w") as f:              # (a station of its own; and the same stocks as the other's)
    f.write("Blues | http://radio.example.com/blues.mp3\n")
with open(MINE + "/finance.txt", "w") as f:
    f.write(FILES["finance.txt"])
LOG = S + "/den.log"
open(LOG, "w").close()
with open(f"{S}/den/home/u/.pietato/state.json") as f:   # (nowhere set for its weather: it'd ask the internet for it)
    kept = json.load(f)
kept["settings"].pop("location")
with open(f"{S}/den/home/u/.pietato/state.json", "w") as f:
    json.dump(kept, f)
with open(f"{S}/den/home/u/streams.m3u", "w") as f:    # (a long list of streams there, most of a megabyte)
    f.write("#EXTM3U\n" + "".join(f"#EXTINF:-1,Channel {k}\nhttps://example.com/{k:06d}/live.m3u8\n"
                                  for k in range(14000)))
peer = subprocess.Popen([sys.executable, TESTS + "/peer_pietato.py", f"{S}/den/home/u", LOG, "den",
                         "http://127.0.0.1:1",
                         "attic"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
line = peer.stdout.readline().split()
if line[:1] != ["READY"]:
    print("FAIL the other Pietato didn't start", line)
    sys.exit(1)
THEIRS = line[1]


def den_do(text):
    peer.stdin.write(text + "\n")
    peer.stdin.flush()
    return peer.stdout.readline().strip()


def den_card():
    return json.loads(den_do("state"))["invite"]


def den_said():
    return [json.loads(ln)["toast"] for ln in open(LOG) if '"toast"' in ln]


me.pie.heard[THEIRS] = {"host": "den", "seen": time.time() + 3600, "peer": True}
real_look, CS.COPY_LOOK = CS.COPY_LOOK, 0.2

me.tab = me.tab_index("settings")
me.view, me.set_page = "list", "root"
keys = [r[0] for r in me.settings_rows()]
check("Settings has Copy settings", "copy" in keys and dict((r[0], r[1]) for r in me.settings_rows())["copy"]
      == "Copy settings")
me.set_sel = keys.index("copy")
me.render_settings()
me.press("a")
check("...its page: the other one, that's on", me.set_page == "copy" and [r[:2] for r in me.copy_rows()]
      == [("from", "den")])
me.render_settings()
me.press("b")
check("...B goes back to its row", me.set_page == "root" and me.settings_rows()[me.set_sel][0] == "copy")
me.press("a")
me.press("a")
check("A asks it: a number here", pump(me, 10, lambda: me.copy_in and me.copy_in["number"]))
me.render_settings()
check("...and a card there, for A or B, with the same number",
      pump(me, 10, lambda: (den_card() or {}).get("copying") == me.copy_in["number"]))
den_do("press a")
check("...an A pressed there for something else, just as it came up, is no answer", den_card() is not None
      or pump(me, 0.1))
time.sleep(CS.COPY_CARD)
den_do("press a")
card = den_card()
check("...asked twice: Sure?", card is not None and card["sure"] and me.copy_in["step"] == "asking")
den_do("press a")
check("...yes: what there is to copy, here", pump(me, 15, lambda: me.copy_in["step"] != "asking")
      and me.copy_in["step"] == "pick" and den_card() is None)
c = me.copy_in
take = {r["key"]: r["take"] for r in c["rows"]}
check("...what this one has none of is picked, its own station's not, the same stocks can't be",
      len(take) == len(C.ITEMS) and [k for k, t in take.items() if not t] == ["radio", "finance"]
      and next(r for r in c["rows"] if r["key"] == "finance")["same"]
      and next(r for r in c["rows"] if r["key"] == "radio")["here"] == "1 station")
check("...and the other one said so", any("attic can copy" in t for t in den_said()))
me.set_sel = 0
me.render_settings()
rows = me.copy_rows()
at = {r[2]["key"]: k for k, r in enumerate(rows) if r[0] == "item"}
me.set_sel = at["finance"]
me.press("a")
check("...A on what's the same already does nothing", not me.copy_rows()[at["finance"]][2]["take"])
me.set_sel = at["shortcuts"]
me.press("a")
check("...A leaves one out", not me.copy_rows()[at["shortcuts"]][2]["take"])
me.press("x")
check("...X picks all that isn't the same", all(r[2]["take"] or r[2]["same"] for r in me.copy_rows()[1:]))
me.press("x")
check("...and none", not any(r[2]["take"] for r in me.copy_rows()[1:]) and me.copy_rows()[0][1] == "Nothing picked yet")
me.set_sel = 0
me.press("a")
check("...nothing picked: nothing copied", me.copy_in is c and not me.restarts)
me.press("x")
me.set_sel = at["shortcuts"]
me.press("a")
me.render_settings()
me.press("start")
check("START copies them, and Pietato starts again", me.restarts == ["restart"] and me.copy_in is None)
kept = MINE + "/.pietato/settings-before.json"
check("...what was here is kept, where only root can read it", os.stat(kept).st_mode & 0o77 == 0
      and json.load(open(kept))["items"]["radio"]["files"]["radio.txt"].startswith("Blues"))
me = media(MINE)
me.pie.heard[THEIRS] = {"host": "den", "seen": time.time() + 3600, "peer": True}
check("...a list of streams as long as they come, whole", os.path.getsize(MINE + "/streams.m3u") > 800_000
      and open(MINE + "/streams.m3u").read() == open(f"{S}/den/home/u/streams.m3u").read())
check("...signed in, its stations, its look; but the one left out isn't here", me.plex.ready
      and "Jazz" in open(MINE + "/radio.txt").read() and me.setting("accent") == "Teal"
      and me.setting("name") == "attic" and not os.path.exists(MINE + "/shortcuts.txt"))
asked = []
me.voice.supported = lambda: True
me.voice.get = lambda vid: asked.append(vid)
me.copy_voice_at = time.monotonic()
pump(me, 0.1)
check("...the Bot's voice is got, as it isn't here yet; once", asked == ["en_GB-alan-medium"]
      and (setattr(me, "copy_voice_at", time.monotonic()), pump(me, 0.1), asked)[2] == ["en_GB-alan-medium"])
me.tab, me.view, me.set_page, me.set_sel = me.tab_index("settings"), "list", "copy", 1
check("...and its page can undo it", [r[0] for r in me.copy_rows()] == ["from", "back"]
      and me.copy_rows()[1][1] == "Undo the copy from den")
me.render_settings()
me.press("a")
check("...Sure?", me.confirm[0] == "copyback" and not me.restarts)
me.press("a")
check("...undone, and Pietato starts again", me.restarts == ["restart"] and not os.path.exists(kept))
me = media(MINE)
me.pie.heard[THEIRS] = {"host": "den", "seen": time.time() + 3600, "peer": True}
check("...all as it was", not me.plex.signed_in and open(MINE + "/radio.txt").read().startswith("Blues")
      and me.setting("accent") == g.SETTINGS_DEFAULT["accent"] and not os.path.exists(MINE + "/homeassistant.txt")
      and not me.computers.list and [r[0] for r in me.copy_rows()] == ["from"])
me.tab, me.view, me.set_page, me.set_sel = me.tab_index("settings"), "list", "copy", 0


def asks(url=None, host="den"):
    """Asked, and its card up there."""
    me.copy_ask(url or THEIRS, host)
    return pump(me, 10, lambda: (den_card() or {}).get("copying"))


def failed():
    pump(me, 15, lambda: me.copy_in["step"] == "failed")
    me.render_settings()
    return me.copy_in["why"]


check("asked again...", asks())
den_do("press b")
check("...B there: it said no", failed() == "den said no" and den_card() is None)
me.press("a")                                          # (Ask again)
check("...and asked again at once, it isn't put up again", failed() == "den: it said no a moment ago"
      and den_card() is None)
real = CS.COPY_AGAIN
den_do("quit")
peer.wait(10)
peer = subprocess.Popen([sys.executable, TESTS + "/peer_pietato.py", f"{S}/den/home/u", LOG, "den",
                         "http://127.0.0.1:1",
                         "attic"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
del me.pie.heard[THEIRS]
THEIRS = peer.stdout.readline().split()[1]
me.pie.heard[THEIRS] = {"host": "den", "seen": time.time() + 3600, "peer": True}
check("asked once more...", asks())
den_do("expire")
check("...and nobody there answering", failed() == "Nobody answered on den" and den_card() is None)
check("asked again...", asks())
me.press("b")
check("...B here: not after all, and its card goes there", me.copy_in is None and pump(me, 10,
        lambda: den_card() is None)
      and any("doesn't want them any more" in t for t in den_said()))
me.press("b")
den_do("game /games/x.gba|Rally|gba")
me.copy_ask(THEIRS, "den")
check("in a game there: it isn't asked", failed() == "den: it's playing a game")
den_do("endgame")

# its web page: not without a password, then with it
check("asked again...", asks())
PAGE = {"X-Pitato-Page": "1", "Content-Type": "application/json"}


def page_press(button, password=None):
    import base64
    head = dict(PAGE, **({"Authorization": "Basic " + base64.b64encode(b"x:" + password.encode()).decode()}
                         if password else {}))
    req = urllib.request.Request(THEIRS + "/api/pi/press", data=json.dumps({"button": button}).encode(), headers=head,
                                 method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


os.remove(f"{S}/den/home/u/webui.txt")                 # (media mode's copy of it: this page has no password)
time.sleep(CS.COPY_CARD)
page_press("a"), page_press("a"), page_press("a")
card = den_card()
check("A on its web page, that anyone on the network can open: no answer", card is not None and not card["sure"]
      and any("its own buttons" in t or "own buttons" in t for t in den_said()))
for f in (f"{S}/den/home/u/webui.txt", f"{S}/den/home/u/.pietato/static/webui.txt"):
    with open(f, "w") as out:
        out.write("password = page-secret\n")
page_press("a", "page-secret"), page_press("a", "page-secret")
check("...with a password on it: yes", pump(me, 15, lambda: me.copy_in["step"] == "pick"))
me.copy_stop()
den_do("peer http://127.0.0.2:1 cellar")               # (it has heard of another, not this one)
me.copy_ask(THEIRS, "den")
check("one that hasn't heard from this one yet says so", "doesn't know this one yet" in failed())


class Old(http.server.BaseHTTPRequestHandler):
    """An earlier Pietato's web page: no such thing there (code)."""
    code = 404

    def do_POST(self):
        self.send_response(self.code)
        self.end_headers()

    def log_message(self, *a): pass


old = http.server.HTTPServer(("127.0.0.1", 0), Old)
threading.Thread(target=old.serve_forever, daemon=True).start()
OLD = f"http://127.0.0.1:{old.server_port}"
for code in (404, 401):
    Old.code = code
    me.copy_ask(OLD, "cellar")
    check(f"an earlier Pietato ({code}): it needs updating first", failed()
          == "cellar needs updating first (System > Update software)")
old.shutdown()
old.server_close()
me.copy_ask(OLD, "cellar")
check("one that's off by now: it isn't answering", failed() == "cellar isn't answering")
me.copy_stop()
me.set_page, me.set_sel = "copy", 0
me.set_setting("share", "Off")
check("with sharing off, there's none to ask", [r[0] for r in me.copy_rows()] == ["none"])
me.render_settings()
me.press("a"), me.press("x"), me.press("start"), me.press("down")
check("...and nothing to press but B", me.copy_in is None and me.set_page == "copy")
me.set_setting("share", "On")

# ---- the one that's asked --------------------------------------------------------------------------------------------
key = C.Key()
WANTS = {"kind": "ask", "from": "127.0.0.1", "cert": key.cert}
me.view = "home"
got = me.web_copy_ask(WANTS)
inv = me.invite
check("asked for this one's: its card's up", got["ok"] and me.view == "invite" and inv["copying"]["id"] == got["ask"])
pump(me, 5, lambda: inv["copying"]["number"])
me.render_invite()
check("...with the number of the key it's for", inv["copying"]["number"] == C.number_of(key.cert))
inv["since"] -= 5
for guard, who in (("pilot", "another Pietato controlling it"), (True, "its web page, with no password")):
    me.web_guard = guard
    me.press("a"), me.press("a")
    check(f"...A from {who}: no answer", me.invite is inv and not inv["copying"]["answer"])
me.web_guard = False
LOOK = {"kind": "look", "from": "127.0.0.1", "ask": got["ask"]}
check("...nothing to have before a yes", me.web_copy(LOOK) == {"ok": True, "state": "waiting"})
check("...nor for one that isn't the one that asked", not me.web_copy(dict(LOOK, ask="x"))["ok"]
      and not me.web_copy(dict(LOOK, **{"from": "127.0.0.9"}))["ok"])
check("...another asking meanwhile waits", me.web_copy_ask(WANTS)["error"] == "it's being asked something else")
me.press("a")
time.sleep(0.05)
check("...A: Sure?", me.confirm[0] == "copying" and me.invite is inv)
me.confirm = ("copying", time.monotonic() - 1)         # (left at that a while)
me.press("a")
check("...a while later, that's asked again", me.invite is inv)
me.press("a")
check("...and A again: yes, back where it was", me.invite is None and me.view == "home")
pump(me, 10, lambda: me.copy_out["box"] is not None)
import base64
box = me.web_copy(LOOK)
check("...sealed for the one that asked, which opens it", box["state"] == "yes"
      and "radio" in C.unpack(key.open(base64.b64decode(box["box"]))))
me.copy_out["until"] = time.monotonic() - 11
check("...gone, after a while", not me.web_copy(LOOK)["ok"] and (pump(me, 0.05), me.copy_out)[1] is None)
for cert in ("x", None, key.cert + "x"):
    check(f"a key that isn't one ({str(cert)[:8]!r}): not asked", me.web_copy_ask(dict(WANTS, cert=cert))["ok"] is False
          and me.invite is None)
check("one that isn't yours isn't put up", me.web_copy_ask(dict(WANTS, **{"from": "127.0.0.9"}))["ok"] is False
      and me.invite is None)
real_no = me.no_screen
me.no_screen = lambda: True
check("with no screen, and no password on its web page: it says what to do",
      "Give its web page a password" in me.web_copy_ask(WANTS)["error"] and me.invite is None)
with open(MINE + "/webui.txt", "w") as f:
    f.write("password = mine\n")
check("...with one, it's asked", me.web_copy_ask(WANTS)["ok"])
me.web_guard = True
me.invite["since"] -= 5
me.press("a"), me.press("a")
check("...and its web page can say yes", me.invite is None and me.copy_out["answer"] == "yes")
me.web_guard = False
me.no_screen = real_no
key.close()

# ---- the web page's Settings ----------------------------------------------------------------------------------------
me.copy_out = None
den_do("peer http://127.0.0.1:1 attic")


def web_rows():
    sec = next(s for s in me.web_settings()["sections"] if any(r["key"].startswith("copy_") for r in s["rows"]))
    return {r["key"]: r for r in sec["rows"] if r["key"].startswith("copy_")}


def web_do(key, value=None):
    return me.web_settings_do({"key": key, "value": value})


rows = web_rows()
check("the web page: Copy settings from, with the other one to pick", list(rows) == ["copy_from"]
      and rows["copy_from"]["names"].get(THEIRS) == "den")
check("...picking it asks", web_do("copy_from", THEIRS).get("ok") and pump(me, 10, lambda: (
    den_card() or {}).get("copying")))
row = web_rows()["copy_stop"]
check(f"...the number's there too: {row['status']!r}", me.copy_in["number"] in row["status"] and row["button"]
      == "Stop")
time.sleep(CS.COPY_CARD)
den_do("press a"), den_do("press a")
pump(me, 15, lambda: me.copy_in["step"] == "pick")
rows = web_rows()
check("...then what there is, to copy or leave", rows["copy_take_plex"]["value"] == "Copy"
      and rows["copy_take_radio"]["value"] == "Leave"
      and "In place of this one's: 1 station" in rows["copy_take_radio"]["note"]
      and rows["copy_go"]["button"] == f"Copy {len(C.ITEMS) - 2}" and not any(x in json.dumps(rows) for x in SECRETS))
for k in C.BY_KEY:
    if k not in ("plex", "finance"):
        web_do("copy_take_" + k, "Leave")
check("...left, but for Plex", web_rows()["copy_go"]["button"] == "Copy 1" and "error" in web_do("copy_take_finance",
        "Copy")
      and "error" in web_do("copy_take_nothing", "Copy"))
check("...copied", web_do("copy_go").get("ok") and me.restarts == ["restart"] and "error" in web_do("copy_go"))
me = media(MINE)
me.pie.heard[THEIRS] = {"host": "den", "seen": time.time() + 3600, "peer": True}
check("...signed in to Plex, and that alone", me.plex.ready and me.setting("accent") == "Blue"
      and "Blues" in open(MINE + "/radio.txt").read())
rows = web_rows()
check("...and it can be undone there", rows["copy_back"]["label"] == "The last copy, from den"
      and web_do("copy_back").get("ok") and me.restarts == ["restart"] and not me.plex.signed_in)
check("one that isn't there can't be picked", "error" in web_do("copy_from", "http://10.9.9.9:80"))

# ---- drawn -----------------------------------------------------------------------------------------------------------
c = {"step": "pick", "url": THEIRS, "host": "den", "number": "123 456", "why": "", "theirs": theirs, "stop": False,
     "rows": C.rows_for(me, theirs)}
for w, h in ((640, 480), (720, 720), (1280, 720), (854, 480), (320, 240)):
    m = media(MINE, (w, h))
    m.pie.heard[THEIRS] = {"host": "den", "seen": time.time() + 3600, "peer": True}
    m.tab, m.view, m.set_page = m.tab_index("settings"), "list", "copy"
    drawn = []
    for what in (None, dict(c, step="asking"), dict(c, step="failed", why="den said no"), c):
        m.copy_in = what
        for sel in range(0, len(m.copy_rows()), 5):
            m.set_sel = sel
            m.render_settings()
            drawn.append(m.fb.img.size == (w, h) and len(m.fb.img.convert("RGB").resize((40, 30)).getcolors(1200)) > 8)
    m.copy_in = None
    m.pie.heard["http://127.0.0.1:1"] = {"host": "attic", "seen": time.time() + 3600, "peer": True}
    m.invite = {"copying": {"number": "123 456", "answer": ""}, "host": "attic", "url": "http://127.0.0.1:1",
                "until": time.monotonic() + 60, "shown": None, "since": 0.0, "from": "home"}
    m.view = "invite"
    m.render_invite()
    drawn.append(m.fb.img.size == (w, h))
    check(f"drawn at {w}×{h}", all(drawn))

den_do("quit")
peer.wait(10)
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
sys.exit(0 if all(ok_all) else 1)
