"""Plex: your server's films and shows, and its live TV."""
import http.client
import json
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from .config import read_config, settings_glob
from .net import trusted
from .screen import video_target


PLEX_FILE = "/var/lib/pitato/plex.json"      # sign-in token (readable by root only)
PLEX_PRODUCT = "Pietato"


PLEX_CACHE = ["-cache", "4096", "-cache-min", "5"]
PLEX_SYNC = ["-autosync", "3"]     # (each place you go to in one is the player started again. With -autosync 30, as
                                   # the other videos have, it counted all the time it took to start as time it was
                                   # behind: the picture ran up to a second ahead of the sound, and then crawled till
                                   # the sound had caught up)
PLEX_TIMELINE_SECS = 10                        # how often progress goes back to Plex
PLEX_EPG = "https://epg.provider.plex.tv"      # Plex's free live TV channels
PLEX_DISCOVER = "https://discover.provider.plex.tv"    # what Plex keeps for your account: your Watchlist, how far
                                               # you've got in its own films
FREE_ID = "tv.plex.provider.vod"               # its own free films (plexfree.py), where a server has its id
PLEX_BESIDE_FOR = 900                          # seconds the account's other servers are known for, before they're
                                               # looked for again


class Line:
    """Connections kept open, to ask a server one thing after another: beginning each afresh is most of the work of it
    on a small Pi, and of the wait. (One thread's.)"""

    def __init__(self):
        self.conns = {}

    def ask(self, url, method, headers, timeout):
        """What it answers (bytes). A urllib HTTPError: it said no."""
        u = urllib.parse.urlsplit(url)
        key = (u.scheme, u.netloc)
        while True:
            conn = self.conns.pop(key, None)
            kept = conn is not None
            if kept:
                conn.sock.settimeout(timeout)
            elif u.scheme == "https":
                conn = http.client.HTTPSConnection(u.netloc, timeout=timeout, context=trusted())
            else:
                conn = http.client.HTTPConnection(u.netloc, timeout=timeout)
            try:
                conn.request(method, (u.path or "/") + ("?" + u.query if u.query else ""), headers=headers)
                resp = conn.getresponse()
                body = resp.read()
            except (http.client.HTTPException, OSError):
                conn.close()
                if kept:                               # (shut at the other end since: once more, afresh)
                    continue
                raise
            if conn.sock is not None and not resp.will_close:
                self.conns[key] = conn
            else:
                conn.close()
            if resp.status >= 300:
                raise urllib.error.HTTPError(url.split("?")[0], resp.status, resp.reason, resp.headers, None)
            return body

    def close(self):
        for conn in self.conns.values():
            conn.close()
        self.conns = {}


class Plex:
    """Your Plex account: sign in with a code, find your server, browse and stream."""

    line = None                                # connections kept open, for one that's asked many things (on_line)
    DECK = ("/hubs/continueWatching/items", "/library/onDeck")   # where a server says what's in progress on it (an
                                               # older one has only the second; and with the first empty, it may have
                                               # something in that)

    def __init__(self):
        self.cfg = {}
        self.pin = None
        self.lock = threading.Lock()
        self.beside, self.reached = [], {}     # the account's other servers that answer now, by id; and how each that
        self.looked, self.looked_at = None, 0.0    # has is reached. The last look for them (set once it's done), when
        self.load()

    def load(self):
        try:
            with open(PLEX_FILE) as f:
                self.cfg = json.load(f)
        except (OSError, ValueError):
            self.cfg = {}
        if not self.cfg.get("client"):
            self.cfg["client"] = uuid.uuid4().hex
            self.save()
        manual = read_config([settings_glob("plex.txt")])     # optional: server + token by hand
        if manual.get("server") and manual.get("token"):
            self.cfg.update(server=manual["server"].rstrip("/"), server_token=manual["token"],
                            server_name=manual.get("name", "Plex"))
            self.cfg.setdefault("token", manual["token"])

    def save(self):
        try:
            os.makedirs(os.path.dirname(PLEX_FILE), exist_ok=True)
            tmp = PLEX_FILE + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(self.cfg, f)
            os.replace(tmp, PLEX_FILE)
        except OSError:
            pass

    @property
    def signed_in(self):
        return bool(self.cfg.get("token"))

    @property
    def ready(self):
        return bool(self.cfg.get("server") and self.cfg.get("server_token"))

    @property
    def server_name(self):
        return self.cfg.get("server_name", "Plex")

    def headers(self, token=None):
        h = {"Accept": "application/json", "X-Plex-Product": PLEX_PRODUCT,
             "X-Plex-Version": "1.0", "X-Plex-Client-Identifier": self.cfg["client"],
             "X-Plex-Platform": "Linux", "X-Plex-Device": "Raspberry Pi",
             "X-Plex-Device-Name": socket.gethostname()}
        if token:
            h["X-Plex-Token"] = token
        return h

    def call(self, url, method="GET", token=None, timeout=10, raw=False):
        if self.line is not None:
            body = self.line.ask(url, method, self.headers(token), timeout)
        else:
            req = urllib.request.Request(url, method=method, headers=self.headers(token))
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
        if raw:
            return body
        return json.loads(body) if body.strip() else {}

    # sign in with a code typed at plex.tv/link
    def start_pin(self):
        r = self.call("https://plex.tv/api/v2/pins", method="POST")
        self.pin = {"id": r["id"], "code": r["code"],
                    "until": time.monotonic() + int(r.get("expiresIn") or 900)}

    def check_pin(self):
        if not self.pin:
            return False
        r = self.call(f"https://plex.tv/api/v2/pins/{self.pin['id']}")
        if r.get("authToken"):
            self.cfg["token"] = r["authToken"]
            self.pin = None
            self.save()
            return True
        return False

    def account_servers(self):
        """The servers on your account: your own first, then those shared with you."""
        res = self.call("https://plex.tv/api/v2/resources?includeHttps=1&includeRelay=1",
                        token=self.cfg["token"])
        servers = [r for r in res if "server" in (r.get("provides") or "")]
        return sorted(servers, key=lambda r: not r.get("owned"))

    @staticmethod
    def server_uris(srv):
        """The ways to reach a server, the likeliest first: on your network, then over the internet, then through
        Plex's own relay."""
        uris = []
        for c in sorted(srv.get("connections") or [], key=lambda c: (bool(c.get("relay")), not c.get("local"))):
            if c.get("uri"):
                uris.append(c["uri"].rstrip("/"))
            if c.get("local") and c.get("address") and c.get("port"):
                uris.append(f"http://{c['address']}:{c['port']}")
        return uris

    def reach(self, srv):
        """How a server's reached: {"server", "server_token", "server_name"}, by the first way that answers (None:
        it's off, or not to be had from here)."""
        token = srv.get("accessToken") or self.cfg["token"]
        for uri in self.server_uris(srv):
            try:
                self.call(uri + "/identity", token=token, timeout=4)
            except Exception:
                continue
            return {"server": uri, "server_token": token, "server_name": srv.get("name") or "Plex"}
        return None

    def find_server(self):
        """Pick your own server first, and the first connection that answers."""
        for srv in self.account_servers():
            got = self.reach(srv)
            if got:
                self.cfg.update(got)
                self.forget_beside()
                self.save()
                return True
        return False

    def forget_beside(self):
        """The account's other servers looked for afresh, next time."""
        with self.lock:
            self.beside, self.reached, self.looked = [], {}, None

    def others(self, wait):
        """The ids of the account's other servers that answer: looked for all at once, and again once they've been known
        a while. What's known of them by wait seconds from now (one that answers later is there next time)."""
        with self.lock:
            if self.looked is None or (self.looked.is_set() and time.monotonic() - self.looked_at > PLEX_BESIDE_FOR):
                self.looked, self.looked_at = threading.Event(), time.monotonic()
                threading.Thread(target=self.look_beside, args=(self.looked,), daemon=True).start()
            looked = self.looked
        looked.wait(wait)
        return list(self.beside)

    def look_beside(self, done):
        """(Its own thread.) Each of the account's other servers asked whether it's there."""
        try:
            mine = self.get("/identity").get("machineIdentifier")
        except Exception:
            mine = None                                # (it isn't answering: told by its address, or its name)
        try:
            asks = []
            for srv in self.account_servers():
                ident = srv.get("clientIdentifier")
                if not ident or ident == mine or self.cfg.get("server") in self.server_uris(srv) \
                        or (mine is None and srv.get("name") == self.cfg.get("server_name")):
                    continue                           # (this one)
                asks.append(threading.Thread(target=self.look_at, args=(done, ident, srv), daemon=True))
                asks[-1].start()
            for t in asks:
                t.join()
        except Exception:                              # (no internet now: asked again next time)
            with self.lock:
                if self.looked is done:
                    self.looked = None
        done.set()

    def look_at(self, done, ident, srv):
        got = self.reach(srv)
        with self.lock:
            if self.looked is not done:                # (signed out meanwhile)
                return
            if got:
                self.reached[ident] = got
            self.beside = [i for i in self.beside if i != ident] + ([ident] if got else [])

    def at(self, ident):
        """The server a video's on, to ask and to play from as this is: one of the account's others, by its id, Plex's
        own free films (FREE_ID), or this one (None)."""
        if ident == FREE_ID:
            from .plexfree import FreeFilms            # (which is made from this)
            return FreeFilms(self.cfg)
        other = self.reached.get(ident) if ident else None
        if other is None:
            return self
        srv = object.__new__(type(self))
        srv.cfg, srv.pin = {"client": self.cfg["client"], "token": self.cfg.get("token"), **other}, None
        return srv

    def on_line(self, ident=None):
        """A server (at), to be asked many things one after another. (One thread's; its line's to be closed.)"""
        srv = self.at(ident)
        if srv is self:
            srv = object.__new__(type(self))
            srv.cfg, srv.pin = dict(self.cfg), None
        srv.line = Line()
        return srv

    def watchlist(self):
        """Your Watchlist, as Plex keeps it for your account: the title you added last first, as in its own apps."""
        q = {"includeCollections": 1, "includeExternalMedia": 1, "sort": "watchlistedAt:desc",
             "X-Plex-Container-Start": 0, "X-Plex-Container-Size": 300}
        for again in (False, True):
            try:
                data = self.call(f"{PLEX_DISCOVER}/library/sections/watchlist/all?" + urllib.parse.urlencode(q),
                                 token=self.cfg["token"], timeout=20)
                return (data.get("MediaContainer") or {}).get("Metadata") or []
            except urllib.error.HTTPError as ex:
                if again or ex.code != 400:
                    raise
                del q["sort"]                          # (in that order isn't to be had: in whichever it comes)

    def find_on_server(self, guid):
        """A title this server has, by its name in Plex's catalogues (None: it hasn't)."""
        mc = self.get("/library/all?" + urllib.parse.urlencode({"guid": guid}))
        return next((m for m in mc.get("Metadata") or []
                     if m.get("type") in ("movie", "show") and m.get("guid", guid) == guid), None)

    def sign_out(self):
        self.cfg = {"client": self.cfg.get("client") or uuid.uuid4().hex}
        self.pin = None
        self.forget_beside()
        self.save()

    # the server
    def url(self, endpoint, **params):
        params["X-Plex-Token"] = self.cfg["server_token"]
        return (self.cfg["server"] + endpoint + ("&" if "?" in endpoint else "?")
                + urllib.parse.urlencode(params))

    def get(self, path):
        return self.call(self.cfg["server"] + path,
                         token=self.cfg["server_token"]).get("MediaContainer", {})

    def stream_url(self, rating_key, offset, session):
        """Ask the server to convert the video to a size the Pi plays smoothly."""
        return self.url(
            "/video/:/transcode/universal/start.m3u8",
            path=f"/library/metadata/{rating_key}", mediaIndex=0, partIndex=0,
            protocol="hls", fastSeek=1, copyts=1, offset=int(offset),
            directPlay=0, directStream=0, videoResolution=video_target()[0],
            maxVideoBitrate=video_target()[1], session=session,
            **{"X-Plex-Session-Identifier": session,
               "X-Plex-Client-Identifier": self.cfg["client"],
               "X-Plex-Product": PLEX_PRODUCT, "X-Plex-Platform": "Chrome"})

    def thumb_url(self, thumb, w, h):
        return self.url("/photo/:/transcode", width=w, height=h, minSize=1, upscale=1, url=thumb)

    def quiet(self, endpoint, **params):
        try:
            self.call(self.url(endpoint, **params), token=self.cfg["server_token"], timeout=6, raw=True)
        except Exception:
            pass

    def timeline(self, rating_key, state, pos, length, session=None):
        self.quiet("/:/timeline", ratingKey=rating_key, key=f"/library/metadata/{rating_key}",
                   identifier="com.plexapp.plugins.library", state=state,
                   time=int(pos * 1000), duration=int((length or 0) * 1000))

    def scrobble(self, rating_key):
        self.quiet("/:/scrobble", key=rating_key, identifier="com.plexapp.plugins.library")

    def stop_transcode(self, session):
        self.quiet("/video/:/transcode/universal/stop", session=session)

    # free live TV channels (the same list the Plex app shows under Live TV)
    def live_channels(self):
        h = dict(self.headers(self.cfg["token"]), **{"X-Plex-Provider-Version": "7.2",
                                                     "X-Plex-Language": "en"})
        req = urllib.request.Request(PLEX_EPG + "/lineups/plex/channels", headers=h)
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        mc = data.get("MediaContainer") or data
        out = []
        for ch in mc.get("Channel") or mc.get("Metadata") or []:
            key = next((p["key"] for m in ch.get("Media") or [] for p in m.get("Part") or []
                        if p.get("key")), None) or ch.get("key")
            if not key:
                continue
            g = ch.get("Genre")
            genre = (g[0].get("tag") if isinstance(g, list) and g else ch.get("genre")) or "Other"
            out.append({"title": ch.get("title") or ch.get("callSign") or "Channel",
                        "key": key, "thumb": ch.get("thumb") or ch.get("art") or "",
                        "genre": str(genre).strip() or "Other"})
        return sorted(out, key=lambda c: c["title"].lower())

    def live_url(self, key):
        """The channel's stream, picking the version closest to the Pi's screen size."""
        url = key if key.startswith("http") else PLEX_EPG + key
        tok = "X-Plex-Token=" + urllib.parse.quote(self.cfg.get("token", ""))
        url += ("&" if "?" in url else "?") + tok
        try:
            req = urllib.request.Request(url, headers={
                "X-Plex-Client-Identifier": self.cfg["client"], "X-Plex-Product": PLEX_PRODUCT})
            with urllib.request.urlopen(req, timeout=10) as r:
                final, text = r.geturl(), r.read(200_000).decode("utf-8", "ignore")
        except Exception:
            return url
        variants, info = [], None
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("#EXT-X-STREAM-INF"):
                res = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
                bw = re.search(r"BANDWIDTH=(\d+)", line)
                info = (int(res.group(2)) if res else 0, int(bw.group(1)) if bw else 0)
            elif line and not line.startswith("#") and info:
                variants.append((info, line))
                info = None
        if not variants:
            return url
        lines = video_target()[2]
        small = [v for v in variants if 0 < v[0][0] <= lines]
        pick = max(small, key=lambda v: v[0]) if small else min(variants, key=lambda v: v[0])
        out = urllib.parse.urljoin(final, pick[1])
        if "epg.provider.plex.tv" in out and "X-Plex-Token" not in out:
            out += ("&" if "?" in out else "?") + tok
        return out
