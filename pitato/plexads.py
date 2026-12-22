"""The ads in Plex's free films (plexfree.py). They're what pays for the film, so they come with it here too, in the
places Plex's own apps have them: screens/plexfree.py plays them.

A film's stream has none in it. What Plex says of the film names a list of its breaks (VMAP: when each comes, and who
to ask for its ads), and that one's asked as the break nears (VAST: each ad's videos, and who's told as it's seen; or
that somebody else is to be asked, and what to tell them besides). Both are the ad trade's own, the same everywhere:
iabtechlab.com/standards. Whatever can't be had, or read, is a break with no ads in it, and the film goes on.

An answer's from anywhere at all, so it's read warily: no more than so much of it, only links to the web outside,
never to this machine or to your network, and your Plex account's key goes to Plex alone."""
import datetime
import ipaddress
import random
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from .net import cam_names_pi, CamHTTPHandler, CamHTTPSHandler
from .util import UA

AD_WAIT = 5.0          # seconds one answer may take
AD_FIND = 12.0         # ...and all of a break's together
AD_BYTES = 1 << 20     # an answer's never longer than this
AD_DEEP = 5            # how many times one may send us on to the next
AD_MOST = 10           # ads in a break, at most
AD_LONGEST = 180.0     # an ad's never longer than this (seconds)
AD_VIDEOS = ("video/mp4", "video/x-m4v", "video/quicktime")
AD_LISTS = ("application/x-mpegurl", "application/vnd.apple.mpegurl", "audio/mpegurl")
QUARTERS = ((0.25, "firstquartile"), (0.5, "midpoint"), (0.75, "thirdquartile"))   # how far through; what's told then


# ---- asking ----------------------------------------------------------------------------------------------------------
def plexs(link):
    """Whether a link's to Plex itself (over https)."""
    try:
        u = urllib.parse.urlsplit(link)
        return u.scheme == "https" and (u.hostname or "").endswith(".plex.tv")
    except ValueError:
        return False


def outside(link):
    """Whether a link's to the web outside: not to this machine, nor to something on your network."""
    try:
        u = urllib.parse.urlsplit(link)
        host = (u.hostname or "").rstrip(".")
    except ValueError:
        return False
    if u.scheme not in ("http", "https") or not host or cam_names_pi(host):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:                                 # (a name: one with a dot in it, and not your network's own)
        return "." in host and not host.endswith((".local", ".lan", ".home", ".internal", ".arpa"))


class Onward(urllib.request.HTTPRedirectHandler):
    """An ad server may send us elsewhere: outside only, and what's for Plex alone stays behind."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not outside(newurl):
            return None                                # (the redirect becomes an error)
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and not plexs(newurl):
            for name in [k for k in new.headers if k.lower().startswith("x-plex")]:
                new.remove_header(name)
        return new


AD_OPENER = urllib.request.build_opener(CamHTTPHandler, CamHTTPSHandler, Onward)


def open_outside(link, plex=None, wait=AD_WAIT):
    """The answer from a link to the web outside. plex: the headers that go with it to Plex, and to nobody else."""
    link = urllib.parse.quote(link, safe="%/:=&?~#+!$,;'@()*[]|{}")   # (as it is, but for a space, or an é, in it)
    if not outside(link):
        raise OSError("not a link to the web outside")
    heads = dict(UA)
    if plex and plexs(link):
        heads.update(plex)
    heads["Accept"] = "*/*"
    return AD_OPENER.open(urllib.request.Request(link, headers=heads), timeout=wait)


def ask_outside(link, plex=None, wait=AD_WAIT):
    """What it says (bytes; one that's too long to be an answer, cut short)."""
    with open_outside(link, plex, wait) as r:
        return r.read(AD_BYTES + 1)


def ad_tell(links, **known):
    """Those who are told that an ad's got this far, told (a thread of its own: nothing waits for it). known: what
    goes in the places they leave in their links for it ([ERRORCODE], say)."""
    if not links:
        return
    now = datetime.datetime.now(datetime.timezone.utc)
    known = dict({"TIMESTAMP": now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z",
                  "CACHEBUSTING": f"{random.randrange(10 ** 8):08d}"}, **known)

    def filled(link):
        for name, value in known.items():
            value = urllib.parse.quote(str(value), safe="")
            for place in (f"[{name}]", f"%5B{name}%5D", f"%5b{name}%5d", f"%%{name}%%"):
                link = link.replace(place, value)
        return link.replace("%%CACHEBUSTER%%", known["CACHEBUSTING"])

    def go():
        for link in links[:40]:
            try:
                ask_outside(filled(link))
            except Exception:                          # (whatever's the matter with it: it's theirs)
                pass
    threading.Thread(target=go, daemon=True).start()


# ---- reading what they say -------------------------------------------------------------------------------------------
def ad_xml(data):
    """An answer, read; None when it isn't one to read."""
    if not data or len(data) > AD_BYTES or b"<!ENTITY" in data:   # (none of theirs has words of its own like that:
        return None                                               # they could stand for more than there's room for)
    try:
        return ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError):
        return None


def ad_name(el):
    """What an element's called, whichever family it says it's of (they differ), in small letters."""
    return el.tag.rsplit("}", 1)[-1].lower() if isinstance(el.tag, str) else ""


def down(el, *names):
    """The elements at the end of a path of names from this one."""
    found = [el]
    for name in names:
        found = [k for f in found for k in f if ad_name(k) == name]
    return found


def links_in(els):
    """The links in some elements, those that are to the web outside. ("//ads.example/a" is one, over https.)"""
    links = [(el.text or "").strip() for el in els]
    return [x for x in ("https:" + x if x.startswith("//") else x for x in links) if outside(x)]


def told_in(els, into=None):
    """Who's told of what (Tracking elements): {what, in small letters: [links]}, added to into."""
    into = {} if into is None else into
    for el in els:
        what = (el.get("event") or "").lower()
        into.setdefault(what, []).extend(links_in([el]))
    return into


def clock_secs(text):
    """Seconds, from "00:12:30.500" (None: it isn't that)."""
    m = re.fullmatch(r"(\d{1,3}):(\d\d):(\d\d(?:\.\d+)?)", (text or "").strip())
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def break_at(text, length):
    """When a break comes, in seconds: "start", "00:12:30.500", "25%" (of a film that long). None: at its end (there's
    nothing left to wait for then), or in words there's no making out."""
    text = (text or "").strip().lower()
    if text == "start":
        return 0.0
    m = re.fullmatch(r"(\d{1,3}(?:\.\d+)?)%", text)
    at = float(m[1]) / 100 * (length or 0) if m else clock_secs(text)
    return at if at is None or not length or at < length - 1 else None


class Ad:
    """One ad: its video's link, its length (seconds; 0: it didn't say), and who's told as it's seen ({"impression",
    "start", "complete", ...: [links]})."""

    def __init__(self, link, secs, told):
        self.link, self.secs, self.told, self.said = link, secs, told, set()

    def tell(self, what, at=0.0, **known):
        """Whoever's told of this (it's begun, it's half over, it went wrong), told: once."""
        if what in self.said:
            return
        self.said.add(what)
        spot = f"{int(at // 3600):02d}:{int(at // 60 % 60):02d}:{at % 60:06.3f}"
        ad_tell(self.told.get(what), ASSETURI=self.link, ADPLAYHEAD=spot, CONTENTPLAYHEAD=spot, MEDIAPLAYHEAD=spot,
                **known)


def ad_video(linear, lines):
    """The one of an ad's videos for a screen this many lines high: the biggest that's no bigger (or the smallest
    there is), or a stream in pieces if there's nothing else. None: there's none that can be played here."""
    files = []
    for el in down(linear, "mediafiles", "mediafile"):
        link, kind = next(iter(links_in([el])), None), (el.get("type") or "").strip().lower()
        if not link or el.get("apiFramework") or kind not in AD_VIDEOS + AD_LISTS:
            continue                                   # (apiFramework: a program, that draws itself in a browser)
        size = [int(v) if (v or "").isdigit() else 0 for v in (el.get("height"), el.get("bitrate"))]
        files.append((kind in AD_VIDEOS, size, link))
    whole = [f for f in files if f[0]] or files
    small = [f for f in whole if 0 < f[1][0] <= lines]
    pick = max(small, key=lambda f: f[1]) if small else min(whole, key=lambda f: f[1], default=None)
    return pick[2] if pick else None


def ads_in(root, plex, lines, until, above=None, deep=0):
    """The ads an answer (VAST) has, in order: those to be shown one after another, or else the first that can be. One
    that says to ask somebody else is followed there (above: who's told besides, by those who sent us)."""
    all_ = down(root, "ad") if root is not None and ad_name(root) == "vast" else []
    pod = sorted((a for a in all_ if (a.get("sequence") or "").strip().isdigit()), key=lambda a: int(a.get("sequence")))
    out = []
    for el in pod or all_:
        if len(out) >= AD_MOST or time.monotonic() > until or (out and not pod):
            break
        body = next(iter(down(el, "inline") + down(el, "wrapper")), None)
        if body is None:
            continue
        told = {k: list(v) for k, v in (above or {}).items()}
        told.setdefault("impression", []).extend(links_in(down(body, "impression")))
        told.setdefault("error", []).extend(links_in(down(body, "error")))
        linears = down(body, "creatives", "creative", "linear")
        told_in([t for x in linears for t in down(x, "trackingevents", "tracking")], told)
        if ad_name(body) == "wrapper":
            nxt = next(iter(links_in(down(body, "vastadtaguri"))), None)
            wrong = 300 if not nxt else 302 if deep >= AD_DEEP else None   # (what went wrong, in their numbers: it says
            if not wrong:                              # nobody to ask; too many sent us on; no answer; no ads in it)
                try:
                    there = ad_xml(ask_outside(nxt, plex, max(0.5, min(AD_WAIT, until - time.monotonic()))))
                    out += ads_in(there, plex, lines, until, told, deep + 1)
                    wrong = None if there is not None and down(there, "ad") else 303
                except Exception:
                    wrong = 301
            if wrong:
                ad_tell(told["error"], ERRORCODE=wrong)
            continue
        for linear in linears:
            link = ad_video(linear, lines)
            if link:
                secs = clock_secs(next((d.text for d in down(linear, "duration")), "")) or 0.0
                out.append(Ad(link, min(secs, AD_LONGEST), told))
                break
        else:
            if linears:
                ad_tell(told["error"], ERRORCODE=403)  # (no video of a kind that plays here)
    return out[:AD_MOST]


class Break:
    """A place in a film where ads come: when (seconds in), and its ads, once they've been found."""

    def __init__(self, at, link, inside, told):
        self.at, self.link, self.inside, self.told = at, link, inside, told   # (inside: they came with the list)
        self.ads, self.asked, self.done = [], False, False
        self.found = threading.Event()                 # its ads are known (or that there are none to be had)
        self.due, self.met = None, False               # since when it's been its time; whether the film played up to it
                                                       # (it wasn't sought past)

    def find(self, plex, lines):
        """Its ads asked for. (It takes a moment, and never raises.)"""
        self.asked = True
        until = time.monotonic() + AD_FIND
        try:
            root = self.inside if self.inside is not None else ad_xml(ask_outside(self.link, plex))
            self.ads = ads_in(root, plex, lines, until)
        except Exception as ex:
            print(f"plex: a break with no ads to be had ({type(ex).__name__})", flush=True)
        self.found.set()

    def look(self, plex, lines):
        """...on a thread of its own, once."""
        if not self.asked:
            self.asked = True
            threading.Thread(target=self.find, args=(plex, lines), daemon=True).start()

    def tell(self, what):
        ad_tell(self.told.get(what))


def breaks_in(data, length):
    """The breaks in a film this long (seconds), in order, as its list of them (VMAP) has them; or, given the ads
    themselves (VAST), the one before it begins."""
    root = ad_xml(data)
    if root is None:
        return []
    if ad_name(root) == "vast":
        return [Break(0.0, None, root, {})]
    out = []
    for el in down(root, "adbreak"):
        at = break_at(el.get("timeOffset"), length)
        if at is None or "linear" not in (el.get("breakType") or "linear").lower().split(","):
            continue
        source = down(el, "adsource")[:1]
        inside = [v for s in source for name in ("vastaddata", "vastdata") for v in down(s, name, "vast")]
        link = next(iter(links_in(down(s, "adtaguri")[0] for s in source if down(s, "adtaguri"))), None)
        if inside or link:
            out.append(Break(at, link, inside[0] if inside else None, told_in(down(el, "trackingevents", "tracking"))))
    return sorted(out, key=lambda b: b.at)
