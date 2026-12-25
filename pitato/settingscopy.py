"""Settings > Copy settings: another of your Pietatos' settings and sign-ins, copied to this one (a new Pietato, or one
whose SD card died, needn't be signed in to everything again). This is how it's done; screens/settingscopy.py has its
page, and what's asked on the other one.

What can be copied is a list of things (ITEMS: Plex, Home Assistant, your stations...), each read from this Pietato as
one value, checked when it comes from another, and put in. What's each Pietato's own stays: its name, its sound, its
screen and controllers, its volume, its WiFi, its web page's password.

It goes from one to the other sealed: the one that wants it makes a key for the occasion (openssl), and only that key
opens what the other sends, whatever's listening on the network. Both show the same number, worked out from the key, so
you can tell it's this one the other's answering, and not something in between. The one that has them sends nothing till
you've said yes on it. What a copy takes the place of here is kept, to put back."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

from .config import clean_name, read_own_text, settings_file, SETTINGS_DEFAULT, WALLPAPERS, write_setting
from .cheevos import RA_FILE
from .computers import KNOWN_HOSTS
from .homeassistant import HA_FILE, ha_url
from .mousekeys import SHORTCUTS_FILE
from .pihole import PIHOLE_FILE, pihole_url
from .weather import place_text

COPY_V = 1                       # what's sent is laid out this way
COPY_SECS = 120.0                # seconds the other one has to say yes
COPY_MOST = 8 << 20              # bytes of it, sealed, at most
COPY_FILE_MOST = 1_000_000       # letters of one settings file, at most (as they're read)
CERT_MOST = 4096                 # letters of a key's certificate
COPY_BEFORE = "settings-before.json"   # (beside the state: what the last copy took the place of here)
NUMBER = {"n": 1 << 15, "r": 8, "p": 1, "maxmem": 64 << 20}   # (slow to work out: no quick try at another key with
                                                              #  the same number)
LOOK_KEYS = ("wallpaper", "home_style", "accent", "accent_rgb", "look", "app_full", "clock")
FINANCE_FIRST = {"stocks": "AAPL, AMZN, TSLA", "coins": "bitcoin, ethereum, dogecoin"}   # (setup.sh's, to start with)
ITSELF = r"(?:localhost|127\.0\.0\.1)(?![\w.-])"   # a machine's own word for itself: another's, copied, is that one


# ---- sealed for one key alone ----------------------------------------------------------------------------------------
def seal_run(args, data=None):
    try:
        r = subprocess.run(["openssl"] + args, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=60)
    except (OSError, subprocess.SubprocessError) as ex:
        raise OSError(f"openssl: {ex}") from ex
    if r.returncode != 0:                              # (whatever it wrote before it found something wrong: not used)
        raise OSError(f"openssl {args[0]}: it didn't work")
    return r.stdout


class Key:
    """A key for one copy: its certificate, for the other to seal with (cert), and what opens it (open). In a folder of
    root's own, in memory, gone when it's done with (close)."""

    def __init__(self):
        run = "/run" if os.path.isdir("/run") and os.access("/run", os.W_OK) else None
        self.folder = tempfile.mkdtemp(prefix="pietato-copy-", dir=run)   # (nobody else's to look in)
        try:
            seal_run(["req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                      "-days", "2",
                      "-subj", "/CN=pietato", "-keyout", self.folder + "/key", "-out", self.folder + "/cert"])
            with open(self.folder + "/cert") as f:
                self.cert = f.read()
        except OSError:
            self.close()
            raise

    def open(self, box):
        out = seal_run(["cms", "-decrypt", "-binary", "-inform", "DER", "-inkey", self.folder + "/key", "-recip",
                        self.folder + "/cert"], box)
        return json.loads(out)

    def close(self):
        shutil.rmtree(self.folder, ignore_errors=True)


def cert_ok(cert):
    """Something that can be a key's certificate, and nothing else in it."""
    return isinstance(cert, str) and len(cert) <= CERT_MOST and re.fullmatch(
        r"-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+-----END CERTIFICATE-----\n?", cert) is not None


def seal(thing, cert):
    """thing, sealed: only the key whose certificate this is opens it."""
    with tempfile.TemporaryDirectory(prefix="pietato-copy-") as d:
        with open(d + "/cert", "w") as f:
            f.write(cert)
        return seal_run(["cms", "-encrypt", "-binary", "-aes-256-gcm", "-outform", "DER", d + "/cert"],
                        json.dumps(thing).encode())


def number_of(cert):
    """The number both show: from the key, so it's the same only when it's the same key."""
    got = hashlib.scrypt(cert.strip().encode(), salt=b"pietato copy settings", dklen=8, **NUMBER)
    n = f"{int.from_bytes(got, 'big') % 1_000_000:06d}"
    return n[:3] + " " + n[3:]


# ---- what there is to copy -------------------------------------------------------------------------------------------
def text_ok(text, most=COPY_FILE_MOST):
    """A settings file's text, as it can be kept: or None."""
    if not isinstance(text, str) or len(text) > most or "\0" in text:
        return None
    return "".join(c for c in text.replace("\r\n", "\n") if c in "\n\t" or c.isprintable())


def file_text(name):
    """A settings file as it is (None: there's none)."""
    try:
        return read_own_text(settings_file(name))
    except (OSError, ValueError):
        return None


def in_use(text):
    """...with something in it that isn't a # note."""
    return bool(text) and any(ln.strip() and not ln.strip().startswith("#") for ln in text.splitlines())


def from_there(text, addr):
    """A settings file from the Pietato at addr, for this one: what's on that machine itself there (localhost: its own
    Pi-hole, its own Ollama) is at that one's address."""
    text = re.sub(r"(?<=://)" + ITSELF, addr, text or "")
    return re.sub(r"(?im)^(\s*(?:url|address|server|camera)\s*=\s*)" + ITSELF, r"\g<1>" + addr, text)


def file_put(name, text, private):
    """One of the settings files, as another's is (None: taken off)."""
    if text is None:
        try:
            os.remove(settings_file(name))
        except FileNotFoundError:
            pass
        return
    write_setting(name, text, private=private)


def lines_in(text, what):
    """How many of a thing a file has a line each for: "12 stations"."""
    n = sum(1 for ln in (text or "").splitlines() if ln.strip() and not ln.strip().startswith("#"))
    return f"{n} {what}" + ("" if n == 1 else "s")


def signin_words(cfg, most=4000):
    """A sign-in's own words (a server's address, a token...), and nothing that isn't one."""
    out = {}
    for k, v in (cfg if isinstance(cfg, dict) else {}).items():
        if isinstance(k, str) and re.fullmatch(r"[a-z][a-z_]{0,29}", k) and isinstance(v, (str, int, float, bool)):
            out[k] = v if not isinstance(v, str) else "".join(c for c in v if c.isprintable())[:most]
    return out


def host_of(url):
    return re.sub(r"^https?://", "", str(url or "")).rstrip("/")[:60]


class Item:
    """Something that can be copied: key and name; get(m): this Pietato's (m: media mode), or None when it has none of
    its own; clean(v, addr): another's (the one at addr), checked, or None; put(m, v): it's this one's now; said(v):
    what it is, in a few words, with nothing secret in them; keep(m): what's here now, to the letter, and back(m, v):
    that, put back."""
    key, name = "", ""

    def __init__(self, key, name):
        self.key, self.name = key, name

    def keep(self, m):
        return self.get(m)

    def back(self, m, v):
        self.put(m, v)


class Files(Item):
    """What's all in settings files: files are (name, whether it's private), and words says it. was: the name one had
    in an earlier Pietato; first: whether it's as setup.sh made it; also: settings that go with them."""

    def __init__(self, key, name, files, words, also=(), was=None, first=None):
        super().__init__(key, name)
        self.files, self.words, self.also, self.was, self.first = files, words, also, was or {}, first

    def text(self, n):
        text = file_text(n)
        if text is None and n in self.was:
            text = file_text(self.was[n])
        return text if in_use(text) and not (self.first and self.first(text)) else None

    def get(self, m):
        texts = {n: self.text(n) for n, _ in self.files}
        if not any(texts.values()):
            return None
        out = {"files": {n: t for n, t in texts.items() if t is not None}}
        more = {k: m.state["settings"].get(k) for k in self.also if m.state["settings"].get(k) is not None}
        return dict(out, settings=more) if more else out

    def clean(self, v, addr=""):
        files = v.get("files") if isinstance(v, dict) else None
        if not isinstance(files, dict):
            return None
        out = {n: text_ok(files.get(n)) for n, _ in self.files if files.get(n) is not None}
        if None in out.values() or not any(in_use(t) for t in out.values()):
            return None
        if addr:
            out = {n: from_there(t, addr) for n, t in out.items()}
        more = v.get("settings") if isinstance(v.get("settings"), dict) else {}
        more = {k: more[k] for k in self.also if isinstance(more.get(k), (str, int, float))}
        return dict({"files": out}, **({"settings": more} if more else {}))

    def put(self, m, v):
        for n, private in self.files:
            file_put(n, v["files"].get(n), private)
        for k in self.also:
            set_or_drop(m, k, v.get("settings", {}).get(k))

    def keep(self, m):
        return {"files": {n: file_text(n) for n, _ in self.files},
                "settings": {k: m.state["settings"].get(k) for k in self.also}}

    def said(self, v):
        return self.words({n: v["files"].get(n) or "" for n, _ in self.files})


def set_or_drop(m, key, value):
    if value is None:
        m.state["settings"].pop(key, None)
    else:
        m.state["settings"][key] = value


def conf_of(text):
    """A "key = value" file's text, read."""
    cfg = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            cfg[k.strip().lower()] = v.strip()
    return cfg


class SignIn(Item):
    """Plex's or Jellyfin's: what it keeps of being signed in (cfg), but for what this Pietato calls itself there
    (own), and its own settings file."""

    def __init__(self, key, name, own, file, needs):
        super().__init__(key, name)
        self.own, self.file, self.needs = own, file, needs

    def keep(self, m):
        cfg = signin_words(getattr(m, self.key).cfg)
        cfg.pop(self.own, None)
        return {"cfg": cfg, "file": file_text(self.file)}

    def get(self, m):
        v = self.keep(m)
        if not v["cfg"].get(self.needs):
            return None
        return dict(v, file=v["file"] if in_use(v["file"]) else None)

    def clean(self, v, addr=""):
        cfg = signin_words(v.get("cfg")) if isinstance(v, dict) else {}
        cfg.pop(self.own, None)
        if not cfg.get(self.needs):
            return None
        for k in ("server", "typed"):                  # (typed: Jellyfin's address, as jellyfin.txt has it)
            if addr and isinstance(cfg.get(k), str):
                cfg[k] = from_there("server=" + cfg[k], addr)[len("server="):]
        text = text_ok(v.get("file")) if in_use(v.get("file")) else None
        return {"cfg": cfg, "file": from_there(text, addr) if text and addr else text}

    def put(self, m, v):
        app = getattr(m, self.key)
        app.cfg = dict(v["cfg"], **({self.own: app.cfg[self.own]} if app.cfg.get(self.own) else {}))
        app.save()
        if v.get("file") is not None or in_use(file_text(self.file)):
            file_put(self.file, v.get("file"), True)

    def said(self, v):
        c = v["cfg"]
        return clean_name(" as ".join(str(x) for x in (c.get("server_name"), c.get("user_name")) if x) or "Signed in",
                          60)


class Machines(Item):
    """Your other computers (Files): their addresses, and how you sign in to each."""
    KEYS = ("addr", "host", "how", "user", "password", "home")

    def keep(self, m):
        rows = [{k: c.get(k) for k in self.KEYS + ("port",) if c.get(k) is not None} for c in m.computers.list]
        try:
            with open(KNOWN_HOSTS) as f:
                known = f.read(200_000)
        except (OSError, ValueError):
            known = ""
        return {"list": rows, "known": known}

    def get(self, m):
        v = self.keep(m)
        return v if v["list"] else None

    def clean(self, v, addr=""):
        rows = v.get("list") if isinstance(v, dict) else None
        out = []
        for c in rows if isinstance(rows, list) else []:
            if not isinstance(c, dict) or c.get("how") not in ("smb", "ssh") or not c.get("host"):
                return None
            if not all(isinstance(c.get(k, ""), str) and re.fullmatch(r"[^\r\n\0]{0,300}", c.get(k, ""))
                       for k in self.KEYS):
                return None
            port = c.get("port")
            port = port if isinstance(port, int) and not isinstance(port, bool) and 0 <= port < 65536 else 0
            out.append(dict({k: c[k] for k in self.KEYS if c.get(k) is not None}, port=port))
        return {"list": out[:50], "known": text_ok(v.get("known"), 200_000) or ""} if out else None

    def put(self, m, v):
        with m.computers.lock:
            m.computers.list = [dict(c) for c in v["list"]]
            m.computers.save()
            m.computers.list = m.computers.load()
        tmp = KNOWN_HOSTS + ".new"
        os.makedirs(os.path.dirname(KNOWN_HOSTS), exist_ok=True)
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(v.get("known") or "")
        os.replace(tmp, KNOWN_HOSTS)

    def said(self, v):
        names = [clean_name(c.get("addr") or c["host"], 40) for c in v["list"]]
        return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")


class Cameras(Files):
    """camera.txt, and how you've turned each camera's picture."""
    TURNS = ("cam_turn", "cam_flip", "cam_flip_v")

    def turned(self, m, v):
        return v and dict(v, turns={k: dict(m.state[k]) for k in self.TURNS if m.state.get(k)})

    def get(self, m):
        return self.turned(m, super().get(m))

    def keep(self, m):
        return self.turned(m, super().keep(m))

    def clean(self, v, addr=""):
        out = super().clean(v, addr)
        if out is None:
            return None
        turns = v.get("turns") if isinstance(v.get("turns"), dict) else {}
        return dict(out, turns={k: {str(a)[:120]: t for a, t in turns[k].items() if isinstance(t, (int, bool))}
                                for k in self.TURNS if isinstance(turns.get(k), dict)})

    def put(self, m, v):
        super().put(m, v)
        for k in self.TURNS:
            m.state[k].clear()                         # (the same dict: the cameras have it)
            m.state[k].update(v.get("turns", {}).get(k) or {})


class BotFile(Files):
    """bot.txt, but for the microphone it listens with: that's each Pietato's own."""
    OWN = re.compile(r"(?im)^[ \t]*mic[ \t]*=.*(?:\n|$)")

    def text(self, n):
        text = self.OWN.sub("", super().text(n) or "")
        return text if in_use(text) else None

    def clean(self, v, addr=""):
        v = super().clean(v, addr)
        files = {n: self.OWN.sub("", t) for n, t in v["files"].items()} if v else {}
        return dict(v, files=files) if any(in_use(t) for t in files.values()) else None

    def put(self, m, v):
        mine = {n: self.OWN.search(file_text(n) or "") for n in v["files"]}
        super().put(m, dict(v, files={n: t.rstrip("\n") + "\n" + mine[n].group().rstrip("\n") + "\n" if mine[n] else t
                                      for n, t in v["files"].items()}))

    def back(self, m, v):
        super().put(m, v)


class Settings(Item):
    """Some of Settings' own, as they're kept: keys, and how to check and say them."""

    def __init__(self, key, name, keys, ok, words):
        super().__init__(key, name)
        self.keys, self.ok, self.words = keys, ok, words

    def get(self, m):
        now = {k: m.state["settings"].get(k, SETTINGS_DEFAULT.get(k)) for k in self.keys}
        if all(v is None or v == SETTINGS_DEFAULT.get(k) for k, v in now.items()):
            return None                                # (all as they are on a new one)
        return {k: v for k, v in now.items() if v is not None and self.ok(k, v)} or None

    def clean(self, v, addr=""):
        out = {k: v[k] for k in self.keys if k in v and self.ok(k, v[k])} if isinstance(v, dict) else {}
        return out or None

    def put(self, m, v):                               # (what the other one didn't say, its own Picture say: as it is)
        for k in self.keys:
            if k in v:
                set_or_drop(m, k, v[k])

    def keep(self, m):
        return {k: m.state["settings"].get(k) for k in self.keys}

    def said(self, v):
        return clean_name(self.words(v), 60)


class Marks(Item):
    """Web's bookmarks."""

    def keep(self, m):
        return [dict(x) for x in m.www_marks() if isinstance(x, dict)]

    def get(self, m):
        return self.keep(m) or None

    def clean(self, v, addr=""):
        out = [{"url": x["url"][:2000], "title": clean_name(x.get("title"), 120)}
               for x in (v if isinstance(v, list) else [])[:200]
               if isinstance(x, dict) and isinstance(x.get("url"), str) and re.match(r"https?://\S+$", x["url"])]
        return out or None

    def put(self, m, v):
        m.www_marks()[:] = v

    def said(self, v):
        return f"{len(v)} bookmark" + ("" if len(v) == 1 else "s")


def look_ok(key, v):
    if key == "wallpaper":                             # (Picture: a picture of the other one's, not here)
        return v in WALLPAPERS and v != "Picture"
    return isinstance(v, str) and 0 < len(v) <= 40


def place_ok(key, v):
    if key == "units":
        return v in ("°F", "°C")
    try:
        return (-90 <= float(v["lat"]) <= 90 and -180 <= float(v["lon"]) <= 180 and isinstance(v["name"], str)
                and all(isinstance(x, (str, int, float)) for x in v.values()) and len(json.dumps(v)) < 600)
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def codes_ok(key, v):
    return (isinstance(v, list) and len(v) <= 50 and len(json.dumps(v)) < 20_000
            and all(isinstance(c, dict) and isinstance(c.get("do"), str) and isinstance(c.get("keys"), list)
                    and all(isinstance(k, str) for k in c["keys"]) for c in v))


def finance_first(text):
    """finance.txt as setup.sh made it: nothing you've picked."""
    return {k: v for k, v in conf_of(text).items() if v} == FINANCE_FIRST


def finance_words(t):
    cfg = conf_of(t["finance.txt"])
    return clean_name(", ".join(x for x in (cfg.get("stocks"), cfg.get("coins")) if x) or "Your own list", 60)


def bot_words(t):
    cfg = conf_of(t["bot.txt"])
    model, server = clean_name(cfg.get("model"), 40), host_of(cfg.get("server"))
    return " on ".join(x for x in (model, server) if x) or "Its character"


def weather_words(v):
    return ", ".join(x for x in (place_text(v["location"]) if v.get("location") else "", v.get("units") or "") if x)


ITEMS = [
    SignIn("plex", "Plex", "client", "plex.txt", "token"),
    SignIn("jellyfin", "Jellyfin", "device", "jellyfin.txt", "token"),
    Files("homeassistant", "Home Assistant", [(HA_FILE, True)],
          lambda t: host_of(ha_url(conf_of(t[HA_FILE]).get("url", ""))) or "Set up", also=("ha_tv",)),
    Files("pihole", "Pi-hole", [(PIHOLE_FILE, True)],
          lambda t: host_of(pihole_url(conf_of(t[PIHOLE_FILE]).get("address", ""))) or "Set up"),
    Files("cheevos", "RetroAchievements", [(RA_FILE, True)],
          lambda t: clean_name(conf_of(t[RA_FILE]).get("user"), 40) or "Signed in"),
    Machines("computers", "Other computers"),
    Files("radio", "Radio stations", [("radio.txt", False)], lambda t: lines_in(t["radio.txt"], "station")),
    Files("streams", "TV streams", [("streams.txt", False), ("streams.m3u", False)],
          lambda t: lines_in(t["streams.txt"] + "\n" + t["streams.m3u"], "stream")),
    Cameras("cameras", "Cameras", [("camera.txt", False)], lambda t: lines_in(t["camera.txt"], "camera")),
    Files("finance", "Stocks and coins", [("finance.txt", False)], finance_words, was={"finance.txt": "crypto.txt"},
          first=finance_first),
    BotFile("bot", "The Bot", [("bot.txt", False)], bot_words, was={"bot.txt": "friend.txt"}),
    Settings("weather", "Weather's location", ("location", "units"), place_ok, weather_words),
    Marks("marks", "Web bookmarks"),
    Settings("look", "How it looks", LOOK_KEYS, look_ok,
             lambda v: ", ".join(str(v[k]) for k in ("wallpaper", "home_style", "accent", "look") if v.get(k))
             or "Its clock"),
    Settings("codes", "Button codes", ("konami",), codes_ok,
             lambda v: f"{len(v['konami'])} code" + ("" if len(v["konami"]) == 1 else "s")),
    Files("shortcuts", "Computer shortcuts", [(SHORTCUTS_FILE, False)],
          lambda t: lines_in(t[SHORTCUTS_FILE], "shortcut")),
]
BY_KEY = {i.key: i for i in ITEMS}


def pack(m, keys=None):
    """This Pietato's, for another to copy (or some of it): {"v", "items": {key: what it is}}."""
    out = {}
    for it in ITEMS:
        if keys is not None and it.key not in keys:
            continue
        try:
            v = it.get(m)
        except Exception as ex:                        # (one that can't be read: the rest, all the same)
            print(f"copy settings: {it.key}: {ex!r}", flush=True)
            continue
        if v is not None:
            out[it.key] = v
    return {"v": COPY_V, "items": out}


def unpack(thing, addr=""):
    """Another's (the one at addr), as it came: {key: it, checked}, only what this one knows and can make sense of."""
    items = thing.get("items") if isinstance(thing, dict) else None
    out = {}
    for it in ITEMS:
        v = items.get(it.key) if isinstance(items, dict) else None
        if v is None:
            continue
        try:
            v = it.clean(v, addr)
        except (KeyError, TypeError, ValueError, AttributeError) as ex:
            print(f"copy settings: {it.key}: not taken ({ex!r})", flush=True)
            v = None
        if v is not None:
            out[it.key] = v
    return out


def rows_for(m, theirs):
    """What there is to copy, to pick from: [{"key", "name", "said", "here": what this one has ("": none), "same",
    "take"}], what this one has none of picked already."""
    mine = pack(m)["items"]
    out = []
    for it in ITEMS:
        if it.key not in theirs:
            continue
        v, own = theirs[it.key], mine.get(it.key)
        same = own is not None and it.clean(own) == v
        out.append({"key": it.key, "name": it.name, "said": it.said(v), "same": same, "take": own is None,
                    "here": it.said(own) if own is not None else ""})
    return out


def before_file(state_file):
    return os.path.join(os.path.dirname(state_file), COPY_BEFORE)


def keep_before(state_file, whose, items):
    """What a copy's about to take the place of, kept (only root can read it): items: {key: what's here, keep's}."""
    path = before_file(state_file)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with os.fdopen(os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({"v": COPY_V, "at": time.time(), "from": clean_name(whose, 40), "items": items}, f)
    os.replace(path + ".new", path)


def read_before(state_file):
    """That: {"at", "from", "items"}, or None."""
    try:
        with open(before_file(state_file)) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("items"), dict) or not d["items"]:
        return None
    return {"at": d.get("at") or 0, "from": clean_name(d.get("from"), 40),
            "items": {k: v for k, v in d["items"].items() if k in BY_KEY}}


def drop_before(state_file):
    try:
        os.remove(before_file(state_file))
    except OSError:
        pass


def put_in(m, items, back=False):
    """These are this Pietato's now (back: what was here before, put back). What couldn't be: [its name]."""
    bad = []
    for key, v in items.items():
        try:
            (BY_KEY[key].back if back else BY_KEY[key].put)(m, v)
        except Exception as ex:                        # (one that can't be: the rest, all the same)
            print(f"copy settings: {key}: {ex!r}", flush=True)
            bad.append(BY_KEY[key].name)
    m.save_state()
    return bad
