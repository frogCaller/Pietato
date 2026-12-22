"""Plex's own free films and shows: those you've begun, and how one of them's played.

They're on no server of yours. Plex's own catalogue has them, and keeps how far you've got in each for your account.
Its own apps put those on the same Continue watching row as your servers', so Pietato does too (screens/plex.py).
FreeFilms is asked, and told, as one of your servers is (plex.py's Plex):

  /hubs/continueWatching           those you've begun, and how far you've got in each
  /library/metadata/N              a film: its streams, its subtitles, and who to ask for its ad breaks (plexads.py)
  /timeline, /actions/scrobble     how far you've got; that you've finished it
  (from Plex's discover)           /library/metadata/N/userState: how far you've got as of now, on another screen say

A film's stream comes in pieces (HLS), the whole film from its beginning, in several sizes and with its sound in a
list apart. Nothing's made to fit this screen, as your own server would: so the version that suits it is picked here
(one_version), and ahead.py begins it where you left off. screens/plexfree.py plays it, ads and all.

About half of them are locked (DRM): only Plex's own player has the key, in its apps and in a web browser."""
import re
import threading
import time
import urllib.error
import urllib.parse

from .plex import FREE_ID, Plex
from .plexads import ask_outside, breaks_in, open_outside, plexs

FREE_AT = "https://vod.provider.plex.tv"
FREE_DISCOVER = "https://discover.provider.plex.tv"
FREE_PICTURES = "https://images.plex.tv/photo"       # a poster, made the size that's asked for
FREE_NAME = "Plex's free movies"
FREE_WAIT = 15.0            # seconds its stream's first list may take
FREE_ASIDE = 6.0            # ...and what can be done without: its breaks, its subtitles, how far you've got
FREE_LIST = 1 << 20         # bytes: that first list, at most
LOCKED = "Only Plex's own player can play this one"
GONE = "Plex doesn't have that one for free any more"
SAYS_NO = {401: "Plex wants you to sign in again", 404: GONE, 410: GONE,
           451: "Plex won't play this one through a VPN or a proxy"}
SAID = re.compile(r'([A-Z0-9-]+)=("[^"]*"|[^",]*)')   # what a list says of a version: BANDWIDTH=..., CODECS="..."


class FreeNo(Exception):
    """One that can't be played here: why, in words to show. page: where Plex's own player has it, if that can."""

    def __init__(self, why, page=None):
        super().__init__(why)
        self.page = page


class FreeFilm:
    """A free film, found: link, its stream's; first, that one's first list, cut to the version that suits (None: it's
    played as it is); secs, its length; breaks, its ads' (plexads.py); words, its subtitles as an .srt has them (bytes;
    None: there are none to show); at, how far you've got in it now (seconds; None: Plex didn't say)."""

    def __init__(self, link, secs):
        self.link, self.secs = link, secs
        self.first, self.breaks, self.words, self.at = None, [], None, None


# ---- the version of it that suits ------------------------------------------------------------------------------------
def said_of(line):
    """What a line of a list says of a version, or of its sound: {name: value}."""
    return {k: v.strip('"') for k, v in SAID.findall(line.split(":", 1)[-1])}


def high(version):
    """How many lines high a version is (0: it doesn't say)."""
    m = re.fullmatch(r"\d+x(\d+)", version.get("RESOLUTION", ""))
    return int(m[1]) if m else 0


def one_version(text, base, lines, whole=lambda link: link):
    """A film's first list cut down to one version of it, a list itself still: (its words, the language its sound's in).
    The biggest that's no bigger than a screen this many lines high (or the smallest there is); in H.264, if any is
    (the rest are more than a small Pi can do), and with stereo sound in AAC, if there's a choice. None: it's no list
    of versions, so there's only the one. whole: what makes a link ready to be asked for."""
    sounds, versions, info, number = {}, [], None, "#EXT-X-VERSION:6"
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#EXT-X-MEDIA:"):
            of = said_of(line)
            if of.get("TYPE") == "AUDIO":
                sounds.setdefault(of.get("GROUP-ID"), []).append(of)
        elif line.startswith("#EXT-X-STREAM-INF:"):
            info = said_of(line)
        elif line.startswith("#EXT-X-VERSION"):
            number = line
        elif line and not line.startswith("#") and info is not None:
            versions.append((info, line))
            info = None
    if not versions:
        return None

    def sound(version):
        """The sound it begins with, where that's in a list apart."""
        group = sounds.get(version.get("AUDIO")) or []
        return next((s for want in ("DEFAULT", "AUTOSELECT") for s in group if s.get(want) == "YES"),
                    group[0] if group else {})
    for suits in (lambda v: "avc" in v.get("CODECS", "avc"), lambda v: v.get("VIDEO-RANGE", "SDR") == "SDR",
                  lambda v: "mp4a" in v.get("CODECS", "mp4a")):
        versions = [v for v in versions if suits(v[0])] or versions

    def much(version):
        of = version[0]
        rate = of.get("BANDWIDTH", "0")
        return high(of), sound(of).get("CHANNELS", "2") == "2", int(rate) if rate.isdigit() else 0
    small = [v for v in versions if 0 < high(v[0]) <= lines]
    info, link = max(small, key=much) if small else min(versions, key=much)
    heard = sound(info)
    of = [f"{k}={info[k]}" for k in ("BANDWIDTH", "AVERAGE-BANDWIDTH", "RESOLUTION", "FRAME-RATE") if info.get(k)]
    of += [f'CODECS="{info["CODECS"]}"'] if info.get("CODECS") else []
    out = ["#EXTM3U", number]
    if heard.get("URI"):
        apart = whole(urllib.parse.urljoin(base, heard["URI"]))
        out.append(f'#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="sound",DEFAULT=YES,AUTOSELECT=YES,URI="{apart}"')
        of.append('AUDIO="sound"')
    out += ["#EXT-X-STREAM-INF:" + ",".join(of), whole(urllib.parse.urljoin(base, link))]
    return "\n".join(out) + "\n", heard.get("LANGUAGE", "")


# ---- its subtitles ---------------------------------------------------------------------------------------------------
def english(of):
    """Whether some sound's, or some words', language is English (None: it doesn't say)."""
    says = next((v for v in (of.get(k) for k in ("languageTag", "languageCode", "language")) if v), "")
    return says.lower().startswith("en") if says else None


def words_for(part, language=""):
    """The subtitles to show, of those a film has (one of its Streams): where what's said in it isn't in English, its
    English ones; where it is, only those for the few lines that aren't (forced). None: none. language: what its
    stream says of its sound, if Plex says nothing."""
    streams = part.get("Stream") or []
    sounds = [s for s in streams if s.get("streamType") == 2]
    words = [s for s in streams if s.get("streamType") == 3 and s.get("key") and english(s)]
    heard = next((s for s in sounds if s.get("selected") or s.get("default")), sounds[0] if sounds else {})
    heard = english(heard)
    if heard is None:
        heard = english({"language": language})
    forced = [s for s in words if s.get("forced")]
    if heard is not False:
        return forced[0] if forced else None
    words.sort(key=lambda s: (bool(s.get("forced")), bool(s.get("hearingImpaired"))))
    return words[0] if words else None


# ---- Plex's free films, as a server of yours -------------------------------------------------------------------------
class FreeFilms(Plex):
    """Plex's free films, to ask, to play from and to tell as one of your servers is (Plex.at)."""

    DECK = ("/hubs/continueWatching",)

    def __init__(self, account):
        """account: what's kept of your sign-in (Plex.cfg)."""
        token = account.get("token")
        self.cfg = {"client": account["client"], "token": token, "server": FREE_AT, "server_token": token,
                    "server_name": FREE_NAME}
        self.pin = None

    def thumb_url(self, thumb, w, h):
        return FREE_PICTURES + "?" + urllib.parse.urlencode({"url": urllib.parse.urljoin(FREE_AT, thumb), "width": w,
                                                             "height": h, "minSize": 1, "upscale": 1})

    def timeline(self, rating_key, state, pos, length, session=None):
        self.quiet("/timeline", ratingKey=rating_key, key=f"/library/metadata/{rating_key}", state=state,
                   time=int(pos * 1000), duration=int((length or 0) * 1000))

    def scrobble(self, rating_key):
        try:
            self.call(self.url("/actions/scrobble", ratingKey=rating_key), method="PUT", token=self.cfg["token"],
                      timeout=6, raw=True)
        except Exception:                              # (told how far you'd got already)
            pass

    def stop_transcode(self, session):
        """(Nothing's converted: there's nothing to stop.)"""

    # -- one of them, to play --------------------------------------------------------------------------------------
    @staticmethod
    def playable(meta):
        """The part of a film that can be played here (HLS, and not locked), or None."""
        return next((part for media in meta.get("Media") or [] if not media.get("drm")
                     for part in media.get("Part") or [] if ".m3u8" in (part.get("key") or "")), None)

    @staticmethod
    def locked(meta):
        """Whether all there is of a film is locked, as far as this says."""
        media = meta.get("Media") or []
        return bool(media) and all(m.get("drm") for m in media)

    @staticmethod
    def page(meta):
        """Where Plex's own player has a film, for a web browser."""
        link = meta.get("publicPagesURL") or ""
        if plexs(link):
            return link
        return ("https://app.plex.tv/desktop/#!/provider/" + FREE_ID + "/details?key="
                + urllib.parse.quote(f"/library/metadata/{meta.get('ratingKey', '')}", safe=""))

    def keyed(self, link):
        """A link to Plex's own, with your account's key in it (its lists ask for one). Nobody else is given it."""
        if not plexs(link) or "X-Plex-Token=" in link:
            return link
        return link + ("&" if "?" in link else "?") + urllib.parse.urlencode({"X-Plex-Token": self.cfg["token"]})

    def film(self, rating_key, lines):
        """One of them, found: a FreeFilm, for a screen this many lines high. A FreeNo: it can't be played here."""
        try:
            meta = next(iter(self.get(f"/library/metadata/{rating_key}").get("Metadata") or []), None)
            if meta is None:
                raise FreeNo(GONE)
            part = self.playable(meta)
            if part is None:
                raise FreeNo(LOCKED, self.page(meta)) if meta.get("Media") else FreeNo(GONE)
            film = FreeFilm(self.keyed(urllib.parse.urljoin(FREE_AT, part["key"])),
                            (meta.get("duration") or 0) / 1000)
            aside = [self.aside("ads", self.find_breaks, film, meta), self.aside("place", self.find_place, film, meta)]
            language = self.find_version(film, lines)
            aside.append(self.aside("subtitles", self.find_words, film, part, language))
        except urllib.error.HTTPError as ex:
            raise FreeNo(SAYS_NO.get(ex.code, f"Plex said no to that one ({ex.code})")) from ex
        except (OSError, ValueError) as ex:
            raise FreeNo("Couldn't reach Plex. Check the internet connection") from ex
        until = time.monotonic() + FREE_ASIDE          # (what it can be played without isn't waited for, for long)
        for t in aside:
            t.join(max(0.0, until - time.monotonic()))
        return film

    @staticmethod
    def aside(what, job, *about):
        """Something it can be played without, found on a thread of its own (that, begun)."""
        def go():
            try:
                job(*about)
            except Exception as ex:
                print(f"plex: a free film without its {what} ({type(ex).__name__})", flush=True)
        t = threading.Thread(target=go, daemon=True)
        t.start()
        return t

    def find_version(self, film, lines):
        """Its first list, and the version in it that suits: the language its sound's in."""
        with open_outside(film.link, self.headers(self.cfg["token"]), FREE_WAIT) as r:
            base, text = r.geturl(), r.read(FREE_LIST).decode("utf-8", "replace")
        film.first, language = one_version(text, base, lines, self.keyed) or (None, "")
        return language

    def find_breaks(self, film, meta):
        """Its ad breaks."""
        link = next((a["url"] for a in meta.get("Ad") or [] if a.get("url")), None)
        if link:
            said = ask_outside(urllib.parse.urljoin(FREE_AT, link), self.headers(self.cfg["token"]))
            film.breaks = breaks_in(said, film.secs)

    def find_place(self, film, meta):
        """How far you've got in it, as Plex has it now."""
        said = self.call(f"{FREE_DISCOVER}/library/metadata/{meta['ratingKey']}/userState", token=self.cfg["token"],
                         timeout=5).get("MediaContainer") or {}
        states = said.get("UserState") or []
        at = next((s.get("viewOffset") for s in ([states] if isinstance(states, dict) else states)
                   if s.get("viewOffset")), None)
        film.at = at / 1000 if at else None

    def find_words(self, film, part, language):
        """Its subtitles, where there are some to show."""
        words = words_for(part, language)
        if words:
            link = urllib.parse.urljoin(FREE_AT, words["key"])
            said = ask_outside(link + ("&" if "?" in link else "?") + "format=srt", self.headers(self.cfg["token"]))
            film.words = said if b"-->" in said else None
