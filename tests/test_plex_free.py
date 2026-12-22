"""Plex's own free films on Continue watching, and played here from where you left off, with their ads
(pitato/plexfree.py, pitato/plexads.py, pitato/screens/plexfree.py). They're on no server of yours, so Pietato, which
asked only those, said there was nothing.

First what's read: a film's first list cut to the version that suits the screen (never bigger than it can show, H.264
and stereo AAC where there's a choice, its sound's list with it, Plex's key only in Plex's own links); which subtitles
are shown (English ones where what's said isn't); its list of ad breaks, and the ads in an answer: one after another, or
one that's sent on to somebody else, the video that suits, who's told of what; what isn't an answer; links to this
machine or to your network turned down, and the account's key given to Plex alone, wherever it sends us on to.

Then a pretend Plex on this machine (its catalogue, its pictures, its ad servers, the film's own pieces), and a pretend
player. Continue watching has the free films beside your server's, says which can't be played here, and where it looked
when there's nothing. A on one: the ads before it, and the film from where you left it, or from where you've got to
since on another screen: threaded through here (test_reel.py), fetched while its ads are on. A break comes: its ads, and
the film from there; sought past two of them: the last one's; no seeking through an ad, but it pauses; a new picture
size: the same ad again; one that won't play, or stands still, passed over; ads that are late, or that never come: the
film plays on. Gone on in it, several presses at once: it's got ready for as soon as you stop, and nothing that's here
already is fetched again. Plex is told how far you've got, and that you've finished. One that's locked, gone, not for a
VPN, or can't be reached: why, in words; and in Chromium, where there is one, if only Plex's own player can play it.
Your own server's films play as they did.

And, where mplayer and FFmpeg are, the real thing: a made-up film with its sound apart, begun part of the way through,
an ad before it and a break in it, and gone on in it: picture and sound together all along, and on from where the break
came."""
import http.server, io, json, os, re, shutil, socketserver, subprocess, sys, threading, time, urllib.parse
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
os.environ["PITATO_AHEAD"] = "1"                       # (the other tests look at what a player's given: off for them)
import pietato_all as g
import pitato.plexads as ADS
import pitato.plexfree as FREE
import pitato.screens.plex as SPLEX
import pitato.screens.plexfree as SFREE
from PIL import Image

S = SP + "/t_free"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S)
g.PLEX_FILE, g.STATE_FILE, g.CACHE_DIR = S + "/plex.json", S + "/state.json", S + "/cache"
g.home_dir = lambda: S
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=5.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return bool(cond())


# ---- which links are asked, and who's given the key ------------------------------------------------------------------
good = ["https://ads.example.com/pod?x=1", "http://cdn.example.net:8080/a.mp4", "http://8.8.8.8/a"]
bad = ["http://127.0.0.1/a", "http://localhost:5432/api", "http://192.168.1.20/", "http://10.0.0.1:80/x",
       "http://[::1]/",
       "http://0.0.0.0/", "http://printer.local/", "http://router/", "file:///etc/passwd", "ftp://a.example/x", "", "x",
       "http://[bad/"]
check("a link of an ad server's: to the web outside only, never to this machine or your network",
      all(ADS.outside(x) for x in good) and not any(ADS.outside(x) for x in bad))
check("...one that leaves out how it's to be asked is asked over https", ADS.links_in(
    ADS.ET.fromstring(f"<a> {x} </a>") for x in ("//ads.example.com/a", "//192.168.1.1/b", "http://cdn.example.net/c"))
    == ["https://ads.example.com/a", "http://cdn.example.net/c"])
check("what's Plex's own", ADS.plexs("https://vod.provider.plex.tv/vmap?x=1") and not any(ADS.plexs(x) for x in (
    "http://vod.provider.plex.tv/", "https://notplex.tv/", "https://plex.tv.example.com/",
        "https://example.com/.plex.tv")))

# ---- the version that suits ------------------------------------------------------------------------------------------
BASE = "https://vod.provider.plex.tv/library/parts/abc-hls.m3u8?X-Plex-Token=KEY"
SOUND, H264, AAC = "#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID=", "#EXT-X-STREAM-INF:BANDWIDTH=", 'mp4a.40.2",AUDIO="aac"'
FIRST = ('#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-INDEPENDENT-SEGMENTS\n'
         f'{SOUND}"aac",NAME="English",LANGUAGE="en",AUTOSELECT=YES,CHANNELS="2",URI="a/en.m3u8"\n'
         '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aac",NAME="Chinese, '
         'first",LANGUAGE="zh",DEFAULT=YES,CHANNELS="2",URI="a/zh.m3u8"\n'
         f'{SOUND}"ac3",NAME="Chinese",LANGUAGE="zh",DEFAULT=YES,CHANNELS="6",URI="a/zh6.m3u8"\n'
         '#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="subs",NAME="English",URI="s/en.m3u8"\n'
         f'{H264}900000,RESOLUTION=640x268,CODECS="avc1.4d401e,{AAC},SUBTITLES="subs"\n'
         'https://cdn.example/v268.m3u8\n'
         f'{H264}1500000,RESOLUTION=960x402,CODECS="hvc1.1.6.L93,{AAC}\nv402h.m3u8\n'
         f'{H264}1900000,RESOLUTION=960x402,CODECS="avc1.4d401f,{AAC}\nv402.m3u8\n'
         f'{H264}2300000,RESOLUTION=960x402,CODECS="avc1.4d401f,ac-3",AUDIO="ac3"\nv402x.m3u8\n'
         f'{H264}3200000,RESOLUTION=1280x536,CODECS="avc1.4d401f,{AAC},FRAME-RATE=23.976\n'
         'v536.m3u8\n'
         f'{H264}6000000,RESOLUTION=1920x804,CODECS="avc1.640028,{AAC}\nv804.m3u8\n'
         '#EXT-X-I-FRAME-STREAM-INF:BANDWIDTH=80000,RESOLUTION=640x268,URI="i.m3u8"\n')
films = FREE.FreeFilms({"client": "c", "token": "KEY"})
picked = {n: FREE.one_version(FIRST, BASE, n, films.keyed) for n in (240, 480, 720, 1080)}
lines = {n: words.splitlines() for n, (words, _) in picked.items()}
check(f"a film's first list, cut to the version that suits: no bigger than the screen, H.264 with stereo sound "
      f"({ {n: x[-1].split('/')[-1].split('?')[0] for n, x in lines.items()} })",
      [lines[n][-1].split("/")[-1].split("?")[0] for n in (240, 480, 720, 1080)]
      == ["v268.m3u8", "v402.m3u8", "v536.m3u8", "v804.m3u8"])
check(f"...a list itself, of that one and the sound it begins with ({picked[720][1]}), and nothing else",
      all(len(x) == 5 for x in lines.values()) and picked[720][1] == "zh"
      and lines[720][2] == '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="sound",DEFAULT=YES,AUTOSELECT=YES,'
                           'URI="https://vod.provider.plex.tv/library/parts/a/zh.m3u8?X-Plex-Token=KEY"'
      and lines[720][3] == '#EXT-X-STREAM-INF:BANDWIDTH=3200000,RESOLUTION=1280x536,FRAME-RATE=23.976,'
                           'CODECS="avc1.4d401f,mp4a.40.2",AUDIO="sound"')
check("...the account's key in Plex's own links, and in nobody else's",
      lines[480][-1] == "https://vod.provider.plex.tv/library/parts/v402.m3u8?X-Plex-Token=KEY"
      and lines[240][-1] == "https://cdn.example/v268.m3u8")
check("...only bigger ones, or none that's H.264: the smallest there is, whatever it's in", [
    FREE.one_version(x, BASE, 480)[0].splitlines()[-1].split("/")[-1] for x in (
        f"#EXTM3U\n{H264}2,RESOLUTION=1920x1080\nb\n{H264}1,RESOLUTION=1280x720\na\n",
        '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2,RESOLUTION=640x360,CODECS="hvc1"\nh\n')] == ["a", "h"])
LADDER = "#EXTM3U\n" + "".join(f"{H264}{w * 2000},RESOLUTION={w}x{h}\nv{w}\n" for w, h in (
    (426, 240), (640, 360), (854, 480), (1280, 720), (1920, 1080)))
WIDE = "#EXTM3U\n" + "".join(f"{H264}{w * 2000},RESOLUTION={w}x{h}\nv{w}\n" for w, h in (
    (426, 178), (640, 268), (854, 358), (1024, 428), (1280, 536)))
suits = {what: FREE.one_version(text, BASE, lines, screen=screen)[0].splitlines()[-1].rsplit("/", 1)[-1]
         for what, (text, lines, screen) in {
             "a small screen, all of the picture": (LADDER, 480, (640, 480, True)),
             "...filled with it": (LADDER, 480, (640, 480, False)), "a wide film there": (WIDE, 480, (640, 480, True)),
             "...filled": (WIDE, 480, (640, 480, False)), "a small Pi on a TV": (LADDER, 480, (1920, 1080, True)),
             "a quicker one": (LADDER, 720, (1920, 1080, True)), "a PC": (LADDER, 1080, (1920, 1080, True)),
             "a handheld's": (LADDER, 480, (1024, 768, True))}.items()}
check(f"...and of those, the smallest that has all the pixels it's shown with ({suits})", list(suits.values())
      == ["v640", "v854", "v640", "v1024", "v854", "v1280", "v1920", "v854"])
check("a list of pieces, not of versions: there's only the one",
      FREE.one_version("#EXTM3U\n#EXTINF:4,\na.ts\n#EXT-X-ENDLIST\n", BASE, 480) is None)

# ---- its subtitles ---------------------------------------------------------------------------------------------------
EN, SDH, FORCED, ES = ({"streamType": 3, "key": "/en", "languageCode": "eng"},
                       {"streamType": 3, "key": "/sdh", "languageTag": "en", "hearingImpaired": True},
                       {"streamType": 3, "key": "/forced", "languageCode": "eng", "forced": True},
                       {"streamType": 3, "key": "/es", "languageCode": "spa"})
ZH, ENGLISH = ({"streamType": 2, "languageCode": "chi", "default": True}, {"streamType": 2, "languageTag": "en-US"})


def shown(*streams, language=""):
    s = FREE.words_for({"Stream": list(streams)}, language)
    return s and s["key"]


check("its subtitles: its English ones where what's said isn't in English (not those for the hard of hearing, if there "
      "are others); where it is, only the forced ones; what the stream says of its sound, if Plex says nothing",
      [shown(ZH, FORCED, ES, SDH, EN), shown(ZH, SDH), shown(ZH, ES), shown(ENGLISH, EN, FORCED), shown(ENGLISH, EN),
       shown(EN, language="yue"), shown(EN, language="en"), shown(EN), shown(), shown(ENGLISH, ZH, EN)]
      == ["/en", "/sdh", None, "/forced", None, "/en", None, None, None, "/en"])


# ---- a pretend Plex --------------------------------------------------------------------------------------------------
class Pretend:
    """Everything a free film comes from, on this machine, each at an address of its own: the catalogue (127.0.0.1),
    how far you've got (.2), the ad servers (.3), the posters (.4), those who are told an ad's been seen (.5), and the
    pieces of the film (.6). asked: [(when, which, how, path, its query, the account's key it came with)]."""

    def __init__(self):
        self.asked, self.answers, self.slow = [], {}, {}
        pretend = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_GET(self):
                which = self.connection.getsockname()[0].rsplit(".", 1)[-1]
                u = urllib.parse.urlsplit(self.path)
                pretend.asked.append((time.monotonic(), which, self.command, u.path,
                                      dict(urllib.parse.parse_qsl(u.query)),
                                      self.headers.get("X-Plex-Token")))
                time.sleep(pretend.slow.get((which, u.path), 0))
                got = pretend.answers.get((which, u.path))
                if got is None and which == "6":
                    path = os.path.join(S, "film", os.path.basename(u.path))
                    got = open(path, "rb").read() if os.path.isfile(path) else (
                        b"a piece" if u.path.endswith((".m4s", "-init.mp4")) else None)
                if which == "5":
                    got = b"GIF89a"
                code, kind = 200, "application/octet-stream"
                if got is None:
                    code, got = 404, b""
                elif isinstance(got, int):
                    code, got = got, b"{}"
                elif isinstance(got, str) and got.startswith("http"):
                    self.send_response(302)
                    self.send_header("Location", got)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                elif isinstance(got, (dict, list)):
                    got, kind = json.dumps(got).encode(), "application/json"
                elif isinstance(got, str):
                    got = got.encode()
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(got)))
                self.end_headers()
                try:
                    self.wfile.write(got)
                except OSError:
                    pass
            do_PUT = do_GET

        class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True

            def handle_error(self, request, client_address):
                pass
        self.srv = Srv(("", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def at(self, which):
        return f"http://127.0.0.{which}:{self.port}"

    def put(self, which, path, answer):
        self.answers[(str(which), path)] = answer

    def paths(self, which, since=0):
        return [a[3] for a in self.asked[since:] if a[1] == str(which)]


P = Pretend()
g.FREE_AT, g.PLEX_DISCOVER, g.FREE_PICTURES = P.at(1), P.at(2), P.at(4) + "/photo"
real_outside, real_plexs = ADS.outside, ADS.plexs
g.outside = lambda link: re.match(r"http://127\.0\.0\.\d:\d+/", link) is not None
g.plexs = lambda link: link.startswith((P.at(1) + "/", P.at(2) + "/"))


def told(what):
    return f"{P.at(5)}/{what}"


def inline(name, secs=10, files=None, seq=None, more=""):
    """An ad, as an ad server has one."""
    files = files if files is not None else [("video/mp4", 1080, 6000, f"{P.at(6)}/{name}-1080.mp4"),
                                             ("video/mp4", 360, 900, f"{P.at(6)}/{name}.mp4"),
                                             ("video/mp4", 240, 300, f"{P.at(6)}/{name}-240.mp4")]
    media = "".join(f'<MediaFile delivery="progressive" type="{t}" width="{h * 16 // 9}" height="{h}" bitrate="{b}">'
                    f"<![CDATA[ {link} ]]></MediaFile>" for t, h, b, link in files)
    events = "".join(f'<Tracking event="{e}"><![CDATA[{told(name + "/" + e)}?t=[ADPLAYHEAD]]]></Tracking>' for e in (
        "start", "firstQuartile", "midpoint", "thirdQuartile", "complete"))
    return (f'<Ad id="{name}"' + (f' sequence="{seq}"' if seq else "") + f"><InLine><AdSystem>x</AdSystem><Impression>"
            f"<![CDATA[{told(name + '/impression')}?cb=[CACHEBUSTING]]]></Impression><Error>{told(name + '/error')}?"
            f"why=[ERRORCODE]</Error><Creatives><Creative><Linear><Duration>00:00:{secs:02d}</Duration><TrackingEvents>"
            f"{events}</TrackingEvents><MediaFiles>{media}{more}</MediaFiles></Linear></Creative></Creatives></InLine>"
            "</Ad>")


def vast(*ads):
    return '<?xml version="1.0" encoding="UTF-8"?>\n<VAST version="3.0">' + "".join(ads) + "</VAST>"


def wrapper(name, link, seq=None):
    return (f'<Ad id="{name}"' + (f' sequence="{seq}"' if seq else "") + f"><Wrapper><VASTAdTagURI><![CDATA[{link}]]>"
            f"</VASTAdTagURI><Impression>{told(name + '/impression')}</Impression><Error>{told(name + '/error')}?why="
            f"[ERRORCODE]</Error><Creatives><Creative><Linear><TrackingEvents><Tracking event='start'>"
            f"{told(name + '/start')}</Tracking></TrackingEvents></Linear></Creative></Creatives></Wrapper></Ad>")


def vmap(*breaks):
    return ('<vmap:VMAP xmlns:vmap="http://www.iab.net/videosuite/vmap" version="1.0">' + "".join(
        f'<vmap:AdBreak timeOffset="{at}" breakType="{kind}"><vmap:AdSource allowMultipleAds="true">'
        f'<vmap:AdTagURI templateType="vast3"><![CDATA[{link}]]></vmap:AdTagURI></vmap:AdSource><vmap:TrackingEvents>'
        f'<vmap:Tracking event="breakStart">{told("break" + str(k) + "/start")}</vmap:Tracking>'
        f'<vmap:Tracking event="breakEnd">{told("break" + str(k) + "/end")}</vmap:Tracking></vmap:TrackingEvents>'
        f"</vmap:AdBreak>" for k, (at, kind, link) in enumerate(breaks)) + "</vmap:VMAP>")


# ---- its breaks, and their ads ---------------------------------------------------------------------------------------
breaks = ADS.breaks_in(vmap(("00:40:00.500", "linear", P.at(3) + "/b"), ("start", "linear", P.at(3) + "/a"),
                            ("25%", "linear", P.at(3) + "/c"), ("50%", "display", P.at(3) + "/d"),
                            ("end", "linear", P.at(3) + "/e"), ("nonsense", "linear", P.at(3) + "/f"),
                            ("00:10:00", "linear", "http://192.168.1.1/admin")).encode(), 6000)
check(f"a film's list of breaks: when each comes, in order; one that's a picture, at the end, or in words there's no "
      f"making out, isn't one, nor one that asks something on your network ({[(b.at, b.link[-2:]) for b in breaks]})",
      [(b.at, b.link[-2:]) for b in breaks] == [(0.0, "/a"), (1500.0, "/c"), (2400.5, "/b")]
      and breaks[0].told == {"breakstart": [told("break1/start")], "breakend": [told("break1/end")]})
for what, words in (("nothing", b""), ("a web page", b"<!DOCTYPE html><html><body>no</body>"), ("half of one",
        vmap()[:60].encode()),
                    ("words that stand for more", b'<!DOCTYPE x [<!ENTITY a "b">]><VMAP>&a;</VMAP>'),
                    ("too long to be one", b"<VMAP>" + b" " * ADS.AD_BYTES + b"</VMAP>")):
    check(f"...{what}: a film with no breaks", ADS.breaks_in(words, 6000) == [])


def found(answer, lines=480, **answers):
    """The ads found at a link that answers so."""
    P.put(3, "/pod", answer)
    for path, a in answers.items():
        P.put(3, "/" + path, a)
    b = ADS.Break(0.0, P.at(3) + "/pod", None, {})
    b.find({"X-Plex-Token": "KEY"}, lines)
    return b.ads


ads = found(vast(inline("two", 15, seq=2), inline("one", 30, seq=1), inline("alone")))
check(f"a break's ads, one after another in their order, each the video that suits the screen "
      f"({[a.link[-8:] for a in ads]})",
      [(a.link, a.secs) for a in ads] == [(P.at(6) + "/one.mp4", 30.0), (P.at(6) + "/two.mp4", 15.0)])
check("...a bigger screen's", [found(vast(inline("one")), n)[0].link[len(P.at(6)):] for n in (100, 300, 720, 1080)]
      == ["/one-240.mp4", "/one-240.mp4", "/one.mp4", "/one-1080.mp4"])
check("...several in no order: one of them", [a.link[-6:] for a in found(vast(inline("one"), inline("two")))]
      == ["ne.mp4"])
ads = found(vast(wrapper("first", P.at(3) + "/next")), next=P.at(3) + "/last",
            last=vast(wrapper("second", P.at(3) + "/end")),
            end=vast(inline("one")))
check("one that says to ask somebody else, and they to ask another: asked in turn, and all of them told",
      [a.link[-7:] for a in ads] == ["one.mp4"] and [x.split("?")[0] for x in ads[0].told["impression"]]
      == [told("first/impression"), told("second/impression"), told("one/impression")]
      and [x.split("?")[0] for x in ads[0].told["start"]] == [told("first/start"), told("second/start"),
                                                              told("one/start")])
check("what goes to the ad servers has none of the account's key", {a[5] for a in P.asked if a[1] == "3"} == {None})
P.put(1, "/vmap", P.at(3) + "/last")
with ADS.open_outside(P.at(1) + "/vmap", {"X-Plex-Token": "KEY", "X-Plex-Client-Identifier": "c"}) as r:
    r.read()
check("...nor when it's Plex that sends us on to them", [a[5] for a in P.asked[-2:]] == ["KEY", None])
P.put(3, "/home", "http://192.168.1.1/")
try:
    ADS.ask_outside(P.at(3) + "/home")
    sent = "asked"
except OSError:
    sent = "turned down"
check(f"...and one that sends us on to your network: {sent}", sent == "turned down")
P.asked.clear()
ads = [found(vast(wrapper("lost", P.at(3) + "/nowhere"))), found(vast(wrapper("empty", P.at(3) + "/none")),
                                                                 none=vast()),
       found(vast(wrapper("round", P.at(3) + "/pod"))), found(vast(inline("odd",
                                                                          files=[("video/webm", 360, 1, P.at(6)
                                                                                  + "/a")]))),
       found(vast(inline("js", files=[], more=f'<MediaFile type="video/mp4" apiFramework="VPAID" '
                                              f'height="360">{P.at(6)}/v'
                                             f"</MediaFile>")))]
until(lambda: len(P.paths(5)) >= 5)
time.sleep(0.2)
whys = {a[3]: a[4].get("why") for a in P.asked if a[1] == "5"}
check(f"one that isn't there, has nothing, sends us round and round, or has no video that plays here: no ads, and "
      f"whoever wants to know is told why ({whys})", ads == [[]] * 5 and whys == {
          "/lost/error": "301", "/empty/error": "303", "/round/error": "302", "/odd/error": "403", "/js/error": "403"})
pieces = found(vast(inline("s", files=[("application/x-mpegURL", 0, 0, P.at(6) + "/ad.m3u8")])))
check("...one that only comes in pieces will do", [a.link[-8:] for a in pieces] == ["/ad.m3u8"])

# ---- Continue watching: Plex's free films beside your server's -------------------------------------------------------
def poster():
    b = io.BytesIO()
    Image.new("RGB", (120, 180), (150, 60, 40)).save(b, "JPEG")
    return b.getvalue()


def media(key, drm=False, streams=()):
    return [{"protocol": p, "drm": drm, "Part": [{"key": f"/library/parts/{key}-{p}.{x}", "Stream": list(streams)}]}
            for p, x in (("dash", "mpd"), ("hls", "m3u8"))]


def film(key, title, off, **more):
    return dict({"type": "movie", "ratingKey": key, "key": f"/library/metadata/{key}", "title": title, "year": 2008,
                 "duration": 6360000, "viewOffset": off * 1000, "guid": f"plex://movie/{key}",
                 "lastViewedAt": 1700000000,
                 "thumb": f"https://pictures.example/{key}.jpg", "Media": media(key)}, **more)


def catalogue(*listed, **titles):
    """What the free catalogue says: these on its Continue watching, and of each title (with its ad breaks)."""
    P.put(1, "/hubs/continueWatching", {"MediaContainer": {"Hub": [{"Metadata": list(listed)}] if listed else []}})
    for f in listed + tuple(titles.values()):
        whole = {k: v for k, v in f.items()
                 if k != "viewOffset"}      # (a title by itself doesn't say how far you've got)
        P.put(1, f"/library/metadata/{f['ratingKey']}",
              {"MediaContainer": {"Metadata": [dict(whole, Ad=[{"type": "vmap", "url": P.at(1) + "/vmap/"
                                                                + f["ratingKey"]}])]}})


def pieces_list(name, secs, length=6360):
    n = -(-length // secs)
    return (f"#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:{secs}\n#EXT-X-MEDIA-SEQUENCE:0\n"
            f'#EXT-X-MAP:URI="{name}-init.mp4"\n' + "".join(f"#EXTINF:{secs}.0,\n{name}-{k}.m4s\n" for k in range(n))
            + "#EXT-X-ENDLIST\n")


P.put(6, "/v360.m3u8", pieces_list("v360", 6))
P.put(6, "/v480.m3u8", pieces_list("v480", 6))
P.put(6, "/v1080.m3u8", pieces_list("v1080", 6))
P.put(6, "/en.m3u8", pieces_list("en", 6))
STREAM = (f'#EXTM3U\n{SOUND}"aac",NAME="English",LANGUAGE="en",DEFAULT=YES,URI="{P.at(6)}/en.m3u8"\n'
          f'{H264}9000000,RESOLUTION=1920x1080,CODECS="avc1.640028,{AAC}\n{P.at(6)}/v1080.m3u8\n'
          f'{H264}1900000,RESOLUTION=854x480,CODECS="avc1.4d401e,{AAC}\n{P.at(6)}/v480.m3u8\n'
          f'{H264}900000,RESOLUTION=640x360,CODECS="avc1.4d401e,{AAC}\n{P.at(6)}/v360.m3u8\n')
IPMAN, OTHER = film("ip1", "Ip Man", 2472), film("dr1", "Locked One", 600, Media=media("dr1", True),
                                                 lastViewedAt=1600000000)
P.put(1, "/library/parts/ip1-hls.m3u8", STREAM)
P.put(1, "/vmap/ip1", vmap(("start", "linear", P.at(3) + "/pre"), ("00:15:30.500", "linear", P.at(3) + "/b1"),
                           ("00:50:00", "linear", P.at(3) + "/b2"), ("01:00:00", "linear", P.at(3) + "/b3"),
                           ("01:15:00", "linear", P.at(3) + "/b4")))
P.put(3, "/pre", vast(inline("pre1", 15, seq=1), inline("pre2", 30, seq=2)))
for b in ("b1", "b2", "b3", "b4"):
    P.put(3, "/" + b, vast(inline(b, 20)))
P.put(2, "/library/metadata/ip1/userState", {"MediaContainer": {"UserState": [{"viewOffset": 2472000}]}})
P.put(1, "/timeline", {})
P.put(1, "/actions/scrobble", {})
P.put(4, "/photo", poster())
HEAT = {"type": "movie", "ratingKey": 5, "key": "/library/metadata/5", "title": "Heat", "year": 1995,
        "duration": 9000000,
        "viewOffset": 1000000, "guid": "plex://movie/heat", "lastViewedAt": 1650000000}
P.put(7, "/identity", {"MediaContainer": {"machineIdentifier": "base"}})
P.put(7, "/hubs/continueWatching/items", {"MediaContainer": {"Metadata": [HEAT]}})
P.put(7, "/library/onDeck", {"MediaContainer": {}})
P.put(7, "/library/sections", {"MediaContainer": {}})
g.Plex.account_servers = lambda self: []               # (no other server on the account)
SPLEX.PLEX_BESIDE_WAIT = SPLEX.PLEX_DECK_WAIT = 2


class Screen:
    w, h = 640, 480

    def __init__(self):
        self.last = None

    def show(self, img):
        self.last = img.copy()

    def close(self):
        pass


played, curtain = [], []


class Player:
    """A pretend player: what it was given to play, what it's told, and whether it's stopped."""

    def __init__(self, args, target):
        self.args, self.target, self.code, self.lines, self.stdin = list(args), target, None, [], self
        self.began = time.monotonic()

    def write(self, words):
        self.lines.append(words.strip())

    def flush(self):
        pass

    def poll(self):
        return self.code

    def wait(self, timeout=None):
        self.code = 0 if self.code is None else self.code
        return self.code

    def kill(self):
        self.code = -9

    def osd(self):
        """What it's been told to write over the picture, last."""
        said = [re.search(r'osd_show_text "(.*)" \d+$', x) for x in self.lines]
        return next((x[1] for x in reversed(said) if x), "")


def spawn(self, args, target):
    self.started = time.monotonic()
    self.proc = Player(args, target)
    played.append(self.proc)


real_spawn = g.Media.spawn
g.Media.spawn = spawn
m = g.Media()
m.load_fonts()
m.fb, m.active = Screen(), True
real_wait = m.render_wait
m.render_wait = lambda title, status, **k: (curtain.append(status), real_wait(title, status, **k))
pi = m.tab_index("plex")
m.tab = pi


def shown_now():
    """What's on the screen now, drawn."""
    m.dirty = True
    m.flush()
    return m.fb.last


def opened():
    """The Plex tab, and Continue watching in it opened: (what its row said, its films)."""
    m.plex.cfg = {"client": "c", "token": "KEY", "server": P.at(7), "server_token": "BASE",
                  "server_name": "Basement Plex"}
    m.plex.forget_beside()
    m.plex_stack, m.items[pi], m.view = [], [], "list"
    m.plex_open("root", "Plex")
    until(lambda: m.plex_stack and m.status.get(pi) is None)
    row = next(x for x in m.tab_items() if x["title"] == "Continue watching")
    until(lambda: row["sub"] != "1 to finish", 1.5)
    m.sels[pi] = m.tab_items().index(row)
    m.press("a")
    until(lambda: len(m.plex_stack) == 2 and m.status.get(pi) is None)
    return row["sub"], list(m.tab_items())


catalogue(IPMAN, OTHER)
row, items = opened()
check(f"Continue watching has Plex's free films beside your server's own, newest first ({row}: "
      f"{[(x['title'], x['sub']) for x in items]})",
      row == "3 to finish" and [(x["title"], x["sub"]) for x in items]
      == [("Ip Man", "2008  ·  Plex's free movies"), ("Heat", "1995"), ("Locked One", "2008  ·  Plex's free movies")])
check(f"...asked with your account's key ({ {a[5] for a in P.asked if a[3] == '/hubs/continueWatching'} })",
      {a[5] for a in P.asked if a[3] == "/hubs/continueWatching"} == {"KEY"})
rights = [m.row_right(x)[0] for x in items]
check(f"...how much is left of each, and which can't be played here ({rights})",
      rights == ["1:04:48 left", "2:13:20 left", "in Plex's own apps only"])
m.start_plex_thumbs()
got = until(lambda: m.plex_thumb(items[0], m.plex_size(items[0])) is not None, 6)
sizes = [(a[4]["url"], a[4]["width"], a[4]["height"]) for a in P.asked if a[1] == "4"]
check(f"...its poster, made the size of the list's by Plex ({sizes[:1]})", got and ("https://pictures.example/ip1.jpg",
        "60", "88")
      in sizes)
m.sels[pi] = 2
m.chromium_here = lambda: False
without = m.list_hints()
m.chromium_here = lambda: True
check(f"...what A does there: nothing here, or Plex's own page where there's Chromium ({without}, {m.list_hints()})",
      without == [("L R", "Tabs"), ("B", "Back")] and m.list_hints()[0] == ("A", "Open in Chromium"))
m.sels[pi], m.chromium_here = 0, lambda: False
shown_now().save(S + "/list.png")
catalogue()
P.put(7, "/hubs/continueWatching/items", {"MediaContainer": {}})
row, items = opened()
check(f"nothing in progress anywhere: said, and where it looked ({row}; {m.plex_deck_words()})", items == []
      and row == "Nothing in progress" and m.plex_deck_words() == ("Nothing in progress",
                                                                   "On Basement Plex, or in Plex's free movies"))
P.put(1, "/hubs/continueWatching", 500)
row, items = opened()
check(f"...the catalogue doesn't answer: said ({m.plex_deck_words()})", m.plex_deck_words()
      == ("Nothing in progress", "On Basement Plex. Couldn't reach Plex's free movies"))
P.put(7, "/hubs/continueWatching/items", {"MediaContainer": {"Metadata": [HEAT]}})
catalogue(IPMAN, OTHER)
kept = {k: v for k, v in P.answers.items() if k[0] == "7"}
for k in kept:
    P.answers[k] = 500
row, items = opened()
check(f"your own server's off: said ({m.msg!r}), and the free films are there all the same ({row}: "
      f"{[x['title'] for x in items]}, {[x['title'] for x in m.plex_stack[0]['items']]})", row == "2 to finish"
      and [x["title"] for x in items] == ["Ip Man", "Locked One"] and m.msg == "Couldn't reach your Plex server"
      and [x["title"] for x in m.plex_stack[0]["items"]] == ["Search", "Continue watching", "Watchlist", "Live TV",
                                                             "Free movie channels", "Sign out of Plex"])
P.answers.update(kept)

# ---- one of them, played ---------------------------------------------------------------------------------------------
SFREE.AD_LATE = 4.0


def ticks(done=lambda: False, secs=5.0):
    """The main loop, till something's so."""
    def go():
        m.tick()
        return done()
    return until(go, secs)


def begin(title="Ip Man", ads=True):
    """A on one of them: the player that's started (its first ad's, or the film's)."""
    opened()
    m.sels[pi] = [x["title"] for x in m.tab_items()].index(title)
    played.clear(), curtain.clear(), P.asked.clear()
    m.press("a")
    ticks(lambda: played or m.kind is None)
    return played[-1] if played else None


def is_at(pos):
    """The player says where it is; the main loop looks."""
    m.pos = pos
    m.tick()


def ad_over(secs):
    """The ad that's on is seen to its end."""
    is_at(0.1)
    is_at(secs - 0.4)
    m.proc.code = 0
    m.tick()


def found_by_now(n):
    """That break's ads are known (or that there are none)."""
    return until(m.showing.film.breaks[n].found.is_set)


def given(player):
    """The lists a film's player is given, its sound's and its picture's: [(when their first piece comes, in seconds;
    how many there are; whose)], through its reel or not."""
    import urllib.request

    def read(link):
        with urllib.request.urlopen(link, timeout=20) as r:
            return r.read().decode()
    top = player.target[len("ffmpeg://"):]
    words = read(top)
    names, reel = re.findall(r'URI="(l\d+\.m3u8)"', words), m.showing.reel
    names += [x for x in words.splitlines() if x and not x.startswith("#")]
    out = []
    for name in names:
        body = read(top.rsplit("/", 1)[0] + "/" + name)
        first = int(re.search(r"SEQUENCE:(\d+)", body)[1])
        one = [int(x) for x in re.search(r"\np(\d+)(?:-(\d+))?\.", body).groups() if x]
        link = reel.lists[one[0]].of[one[1]][0] if reel else m.ahead.pieces[one[0]].link
        out.append((first * 6, body.count("#EXTINF"), link.rsplit("/", 1)[-1].split("-")[0]))
    return out


first = begin()
check(f"A on one: found, and the ads before it, the first of them on ({first.target[-9:]}, {curtain})",
      first.target == "ffmpeg://" + P.at(6) + "/pre1.mp4" and curtain == ["Resuming at 41:12",
                                                                          "Ads first, then your movie"]
      and m.kind == "plex" and m.cur["title"] == "Ip Man" and m.proc_owns_screen())
check("...Plex isn't told you're anywhere else in it meanwhile", m.plex_now() == 2472 and "/timeline" not in P.paths(1))
is_at(0.1)
check(f"...which ad it is, and how soon the film's back, over its picture ({first.osd()!r})", first.osd()
      == "Ad 1 of 2. Back in 0:44")
for name in ("right", "l", "x"):
    m.press(name)
check(f"...no seeking through it: how long there is, again ({m.plex_pending}, {len(played)})", m.plex_pending is None
      and len(played) == 1 and m.proc is first)
m.press("a")
check(f"...paused, and on again ({first.osd()!r})", m.paused and first.lines.count("pause") == 1
      and first.osd().startswith("Paused. "))
m.press("a")
m.web_player("forward")
ad_over(15)
check(f"...then the second ({played[-1].target[-9:]})", len(played) == 2 and played[-1].target.endswith("/pre2.mp4")
      and not m.paused)
m.press("y")
check("...a new size of picture, in an ad: that ad again", len(played) == 3 and played[-1].target.endswith("/pre2.mp4")
      and played[1].code == -9)
m.press("y")
check("...the film's on its way meanwhile, the picture and the sound of where you left it", until(
    lambda: {"/v360-412.m4s", "/en-412.m4s"} <= set(P.paths(6))) and m.showing.part == "ads")
ad_over(30)
until(lambda: len(P.paths(5)) >= 14)
time.sleep(0.2)
seen = [x for x in P.paths(5)]
check(f"those who want to know are told of each ad as it's seen, once ({len(seen)} of them)", sorted(seen) == sorted(
    [f"/{a}/{e}" for a in ("pre1", "pre2") for e in ("impression", "start", "firstQuartile", "midpoint",
                                                     "thirdQuartile",
                                                      "complete")] + ["/break0/start", "/break0/end"]))
filled = [a[4] for a in P.asked if a[3] in ("/pre1/impression", "/pre1/midpoint")]
check(f"...what they leave a place for in their links filled in ({filled})", re.fullmatch(r"\d{8}", filled[0]["cb"])
      and re.fullmatch(r"00:00:\d\d\.\d{3}", filled[1]["t"]))
player = played[-1]
reel = m.showing.reel
check(f"then the film, threaded through here ({player.target[:26]}..., {curtain[-1]!r})", reel is not None
      and m.ahead is None
      and player.target.startswith(f"ffmpeg://http://127.0.0.1:{reel.server.server_address[1]}/{reel.token}/")
      and curtain[-1] == "Here's your movie")
check("...what came while its ads were on isn't fetched again", P.paths(6).count("/v360-412.m4s") == 1
      and P.paths(6).count("/v360.m3u8") == 1)
check(f"...the player steadied as it starts, each time ({player.args[-8:]})",
      player.args[len(player.args) - player.args[::-1].index("-autosync")] == "3")
lists = given(player)
check(f"...its lists begin where you left it, picture and sound as one, in the version that suits the screen ({lists})",
      lists == [(2472, 648, "en"), (2472, 648, "v360")])
is_at(2473.0)
check(f"...where you are in it ({m.plex_now()})", m.plex_now() == 2473.0)
m.next_timeline = 0
m.tick()
until(lambda: "/timeline" in P.paths(1))
said = [a[4] for a in P.asked if a[3] == "/timeline"][-1]
check(f"...and Plex is told ({said['state']}, {said['time']} of {said['duration']})", (said["ratingKey"], said["key"],
        said["state"],
      said["time"], said["duration"]) == ("ip1", "/library/metadata/ip1", "playing", "2473000", "6360000"))

# -- a break
is_at(2960.0)
check("a break's a while off: its ads aren't asked for yet", "/b2" not in P.paths(3) and "/b1" not in P.paths(3))
is_at(2980.0)
check("...nearly there: they are", until(lambda: "/b2" in P.paths(3)) and m.proc is player)
found_by_now(2)
is_at(3000.4)
check(f"it comes: the film's player stops, and its ad's on ({played[-1].target[-7:]}, {curtain[-1]!r})", player.code
      == -9
      and played[-1].target.endswith("/b2.mp4") and curtain[-1] == "Ads, then your movie goes on" and m.plex_now()
      == 3000)
until(lambda: any(a[3] == "/timeline" and a[4]["state"] == "paused" for a in P.asked))
ad_over(20)
check(f"...then the film again, from the break ({given(played[-1])[1][0]})", m.showing.reel is reel
      and given(played[-1])[1][0] == 3000 and played[-1].target.startswith("ffmpeg://http://127.0.0.1:"))
is_at(3001.0)
is_at(3003.0)
check("...and that break's been", m.proc is played[-1] and m.plex_now() == 3003)

# -- on in it, a little
until(lambda: sum(b.done for (k, n), b in list(reel.bits.items()) if n in (504, 505)) == 4)
P.asked.clear()
film_player, t0 = m.proc, time.monotonic()
for _ in range(2):
    m.press("right")
said = film_player.osd()
ticks(lambda: reel.next is not None, 2)
ready, still = time.monotonic() - t0, m.proc is film_player and film_player.code is None
ticks(lambda: m.proc is not film_player, 3)
check(f"▶ twice: 20 s on ({said!r}): got ready for while the film's still on (after {ready:.1f} s), then there "
      f"(after {time.monotonic() - t0:.1f} s)", said == "Go to 50:23 of 1:46:00" and still and ready < 0.45
      and film_player.code == -9 and given(m.proc)[1][0] == 3024 and time.monotonic() - t0 < 1.5)
check(f"...from what's here already: its lists aren't asked for again, nor those pieces ({P.paths(6)[:3]})",
      not [x for x in P.paths(6) if "m3u8" in x or "init" in x or x.endswith(("-504.m4s", "-505.m4s"))])
is_at(3024.5)
m.press("left")
ticks(lambda: m.proc.target != played[-2].target and len(played) > 1 and m.plex_pending is None, 3)
check(f"◀: 10 s back, or as near as a piece begins ({given(m.proc)[1][0]})", given(m.proc)[1][0] == 3012)
is_at(3013.0)

# -- filling the screen
m.press("y")
bigger = m.showing.reel
check(f"Y, the picture filling the screen: on from there, in a version with the pixels for that ({given(m.proc)})",
      bigger is not reel and reel.closed and given(m.proc) == [(3012, 558, "en"), (3012, 558, "v480")])
is_at(3013.5)
m.press("y")
check(f"...and all of it again: as before ({given(m.proc)[1]})", bigger.closed and given(m.proc)[1] == (3012, 558,
        "v360"))
is_at(3013.0)

# -- sought past some
for _ in range(3):
    m.press("r")
m.plex_pending = 4600
m.plex_pending_t = 0
m.tick()
film_player = played[-1]
check(f"sought: the film from there ({given(film_player)[1][0]})", given(film_player)[1][0] == 4602)
is_at(4602.0)
ticks(lambda: m.proc is not film_player)
check(f"...past two breaks: the last one's ads, not both ({played[-1].target[-7:]})",
      played[-1].target.endswith("/b4.mp4")
      and "/b3" not in P.paths(3))
ad_over(20)
check(f"...and on from where you'd gone to ({given(played[-1])[1][0]})", given(played[-1])[1][0] == 4602)
is_at(4603.0)
m.plex_pending, m.plex_pending_t = 1200, 0
m.tick()
is_at(1200.0)
m.tick()
check("...back before them: they've been, and one you'd passed before you began isn't owed", m.plex_now() == 1200
      and m.proc is played[-1] and "/b1" not in P.paths(3))

# -- stopped
m.press("b")
until(lambda: any(a[3] == "/timeline" and a[4]["state"] == "stopped" for a in P.asked))
said = [a[4] for a in P.asked if a[3] == "/timeline"][-1]
check(f"B: stopped, and Plex told where ({said['state']} at {said['time']}), so it's there in its own apps too",
      (said["state"], said["time"]) == ("stopped", "1200000") and m.kind is None and m.showing is None and m.view
      == "list"
      and m.tab_items()[0]["off"] == 1200)
begin()
is_at(0.2)
P.asked.clear()
m.press("b")
until(lambda: "/timeline" in P.paths(1))
said = [a[4] for a in P.asked if a[3] == "/timeline"][-1]
check(f"...in an ad: where the film would have gone on from ({said['time']})", said["time"] == "2472000"
      and m.showing is None)
P.slow[("1", "/library/metadata/ip1")] = 0.6
opened()
m.sels[pi] = 0
played.clear(), P.asked.clear()
m.press("a")
m.tick()
waiting = m.proc_owns_screen(), m.proc.poll()
m.press("up"), m.press("a"), m.press("y")
m.press("b")
time.sleep(1.2)
m.tick()
check(f"...while it's being found: nothing's played, and Plex isn't told a thing ({waiting}, {P.paths(1)})",
      waiting == (True, None) and not played and m.kind is None and "/timeline" not in P.paths(1))
P.slow.clear()

# -- watched to its end
begin()
ad_over(15), ad_over(30)
is_at(2473.0)
m.plex_pending, m.plex_pending_t = 6340, 0
m.tick()
is_at(6341.0)
if played[-1].target.endswith("/b4.mp4"):
    ad_over(20)
is_at(6350.0)
m.started -= 100
P.asked.clear()
m.proc.code = 0
m.tick()
check("to its end: Plex is told you've finished it", until(lambda: "/actions/scrobble" in P.paths(1))
      and m.showing is None
      and m.kind is None and [(a[2], a[4]["ratingKey"], a[5]) for a in P.asked if a[3] == "/actions/scrobble"]
      == [("PUT", "ip1", "KEY")])

begin()
ad_over(15), ad_over(30)
is_at(2473.0)
m.plex_pending, m.plex_pending_t = 6357, 0
m.tick()
last, m.msg = played[-1], None
is_at(6356.0)
if played[-1].target.endswith("/b4.mp4"):
    ad_over(20)
    last = played[-1]
    is_at(6356.0)
P.asked.clear()
last.code = 0
m.tick()
check(f"...gone on to its last few seconds, so it's over at once: finished, too ({m.msg!r}, {len(played)} played)",
      until(
    lambda: "/actions/scrobble" in P.paths(1)) and m.kind is None and played[-1] is last and not m.msg)

# -- where you've got to since, on another screen
P.put(2, "/library/metadata/ip1/userState", {"MediaContainer": {"UserState": [{"viewOffset": 2700000}]}})
begin()
ad_over(15), ad_over(30)
check(f"watched on another screen since it was listed: from where that got to ({given(played[-1])[1][0]})",
      given(played[-1])[1][0] == 2700)
m.press("b")
P.put(2, "/library/metadata/ip1/userState", {"MediaContainer": {"UserState": [{"viewOffset": 6345000}]}})
begin()
ad_over(15), ad_over(30)
check(f"...right to its end: from its beginning ({given(played[-1])[1][0]})", given(played[-1])[1][0] == 0)
is_at(4.0)
check("...", m.plex_now() == 4)
m.press("b")
P.put(2, "/library/metadata/ip1/userState", 500)
begin()
ad_over(15), ad_over(30)
check("...Plex doesn't say: from where it was listed", given(played[-1])[1][0] == 2472)

# -- ads that aren't to be had
P.put(3, "/b2", vast())
is_at(2473.0)
is_at(2990.0)
found_by_now(2)
player = m.proc
is_at(3000.1), is_at(3002.0)
check("a break with no ads: the film goes on", m.proc is player and player.code is None and m.plex_now() == 3002)
P.slow[("3", "/b3")] = 0.5
is_at(3590.0)
is_at(3600.2)
on = m.proc is player
ticks(lambda: m.proc is not player, 3)
check(f"ads that are late: the film plays on till they're there, and then goes on from the break ({on})", on
      and played[-1].target.endswith("/b3.mp4") and m.plex_now() == 3600)
ad_over(20)
player = m.proc
is_at(3601.0)
P.slow[("3", "/b4")] = 4
SFREE.AD_LATE = 0.5
is_at(4490.0)
is_at(4500.5)
ticks(lambda: m.showing.film.breaks[-1].done, 3)
check("...later than anybody'd wait: none", m.proc is player and m.plex_now() == 4500.5
      and m.showing.film.breaks[-1].done)
P.slow.clear()
m.press("b")
P.put(3, "/pre", vast(inline("pre1", 15, seq=1), inline("pre2", 30, seq=2)))
begin()
P.asked.clear()
m.proc.code = 1
m.tick()
check(f"an ad that won't play: the next, and whoever wants to know is told ({played[-1].target[-9:]})",
      played[-1].target.endswith("/pre2.mp4") and until(lambda: any(a[3] == "/pre1/error" and a[4]["why"] == "405"
                                                                    for a in P.asked)))
SFREE.AD_BEGIN = 0.5
is_at(3.0)
stuck = m.proc
ticks(lambda: m.proc is not stuck, 3)
check("...one that stands still: let go, and the film's on", stuck.code == -9 and m.showing.part == "film")
SFREE.AD_BEGIN = 20.0
m.press("b")
P.put(1, "/vmap/ip1", 500)
player = begin()
check("no list of breaks to be had: the film at once", m.showing.part == "film" and given(player)[1][0] == 2472)
m.press("b")

# -- its subtitles
subs = "1\n00:41:15,000 --> 00:41:18,000\nMy name is Ip Man.\n"
P.put(1, "/library/streams/77-en", P.at(6) + "/77.srt")
P.put(6, "/77.srt", subs)
catalogue(IPMAN, dict(IPMAN, ratingKey="zh1", title="In Cantonese", guid="plex://movie/zh1", Media=media("ip1", False, [
    {"streamType": 2, "languageCode": "yue", "default": True}, dict(EN, key="/library/streams/77-en")])))
player = begin("In Cantonese")
at = player.args.index("-sub") + 1 if "-sub" in player.args else None
check("in another language, with English subtitles: they're shown", at and open(player.args[at]).read() == subs
      and "-utf8" in player.args)
m.press("b")
check("...in English: none", "-sub" not in begin().args)

# -- other ways, where the reel isn't to be had
wound = m.proc
m.ahead_not = {}
wound.code = 1
m.tick()
player = m.proc
check(f"a film that won't play from its reel: again as other streams are, from there ({player.target[:26]}...)",
      player is not wound and m.ahead is not None and m.showing.reel is None
      and player.target == "ffmpeg://" + m.ahead.address and [x[0] for x in given(player)] == [2472, 2472])
player.code = 1
m.tick()
again = played[-1]
check(f"...nor so: again as it is, its player to find the place ({again.args[-2:]})",
      again is not player and again.target.startswith("ffmpeg://" + P.at(1)
                                                      + "/library/parts/ip1-hls.m3u8?X-Plex-Token=KEY")
      and again.args[-2:] == ["-ss", "2472"])
again.code = 1
m.tick()
check(f"...nor so: said ({m.msg!r})", m.kind is None and m.showing is None and m.msg == "Plex couldn't play this one")
m.ahead_not = {}
again.said = ["Playing ffmpeg://https://vod.provider.plex.tv/a-hls.m3u8?X-Plex-Token=SECRET&x=1.",
              "Exiting... (End of file)"]
heard, sys.stdout = sys.stdout, io.StringIO()
m.player_report(again, "a Plex video")
heard, sys.stdout = sys.stdout.getvalue(), heard
check(f"...why, in the log, without your account's key ({heard.strip()[-110:]})", "SECRET" not in heard
      and "X-Plex-Token=...&x=1" in heard and "End of file" in heard)

# -- one that can't be
P.put(1, "/vmap/ip1", vmap(("start", "linear", P.at(3) + "/pre")))
opens = []
m.chromium_open = opens.append
for what, path, answer, words in (
        ("gone since", "/library/metadata/ip1", 404, "Plex doesn't have that one for free any more"),
        ("not for a VPN", "/library/parts/ip1-hls.m3u8", 451, "Plex won't play this one through a VPN or a proxy"),
        ("Plex says no", "/library/parts/ip1-hls.m3u8", 403, "Plex said no to that one (403)"),
        ("signed out there", "/library/metadata/ip1", 401, "Plex wants you to sign in again")):
    catalogue(IPMAN, OTHER)
    opened()
    kept = P.answers[("1", path)]
    P.put(1, path, answer)
    m.sels[pi], m.msg = 0, None
    played.clear()
    m.press("a")
    ticks(lambda: m.kind is None)
    P.put(1, path, kept)
    check(f"{what}: said ({m.msg!r}), and you're back at the list", m.msg == words and not played and m.view == "list"
          and m.showing is None and not m.proc_owns_screen())
kept = P.answers[("1", "/library/metadata/ip1")]
begin("Locked One")
check(f"one that's locked: said ({m.msg!r})", not played and m.msg == "Only Plex's own player can play this one"
      and not opens)
m.chromium_here = lambda: True
begin("Locked One")
check(f"...where there's Chromium: opened there ({opens}; {m.msg!r})", not played and opens == [
    "https://app.plex.tv/desktop/#!/provider/tv.plex.provider.vod/details?key=%2Flibrary%2Fmetadata%2Fdr1"]
    and m.msg.startswith("Only Plex's own player can play this one"))
g.FREE_AT = "http://127.0.0.1:9"
it = dict(m.plex_stack[-1]["items"][0])
m.play_plex([it], 0)
ticks(lambda: m.kind is None)
check(f"no internet: said ({m.msg!r})", m.msg == "Couldn't reach Plex. Check the internet connection")
g.FREE_AT = P.at(1)

# -- your own server's, as ever
player = begin("Heat")
check(f"a film from your own server: as it was ({curtain})", m.showing is None and curtain == ["Resuming at 16:40"]
      and until(lambda: "/video/:/transcode/universal/start.m3u8" in P.paths(7)))
check("...but steadied as it starts too: going on or back in it is its player started again", player.args[
    len(player.args) - player.args[::-1].index("-autosync")] == "3")
m.press("b")
m.view = "list"

# ---- the real thing: mplayer, a made-up film and its ads -------------------------------------------------------------
def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True,
                          cwd=S + "/film", timeout=240)


if shutil.which("mplayer") is None or shutil.which("ffmpeg") is None:
    print("(no mplayer and FFmpeg here: the real thing isn't played)")
else:
    os.makedirs(S + "/film")
    AS_H264 = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", "50", "-keyint_min", "50",
            "-sc_threshold", "0"]
    made = [ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=25:duration=100", *AS_H264,
                   "-f", "hls", "-hls_time", "4", "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4",
                   "-hls_fmp4_init_filename", "pic-init.mp4", "-hls_segment_filename", "pic-%d.m4s", "pic.m3u8"),
            ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=100", "-c:a", "aac",
                   "-f", "hls", "-hls_time", "6", "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4",
                   "-hls_fmp4_init_filename", "snd-init.mp4", "-hls_segment_filename", "snd-%d.m4s", "snd.m3u8")]
    made += [ffmpeg("-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=3", "-f", "lavfi", "-i",
                    "sine=frequency=880:sample_rate=48000:duration=3", *AS_H264, "-c:a", "aac", name)
             for name in ("ad1.mp4", "ad2.mp4")]
    if any(x.returncode for x in made):
        print(f"(FFmpeg here couldn't make them: {[x.stderr.strip()[-200:] for x in made if x.returncode]})")
    else:
        P.put(1, "/library/parts/re1-hls.m3u8", STREAM.replace("/en.m3u8", "/snd.m3u8").replace("/v360.m3u8",
                "/pic.m3u8"))
        P.put(1, "/vmap/re1", vmap(("start", "linear", P.at(3) + "/r1"), ("00:00:52", "linear", P.at(3) + "/r2")))
        P.put(3, "/r1", vast(inline("ad1", 3, [("video/mp4", 180, 300, P.at(6) + "/ad1.mp4")])))
        P.put(3, "/r2", vast(inline("ad2", 3, [("video/mp4", 180, 300, P.at(6) + "/ad2.mp4")])))
        catalogue(film("re1", "A Real One", 42, duration=100000))
        real, watched, begun, gone_on = [], [], {}, []

        def spy(self, args, target):
            real_spawn(self, args, target)
            real.append((self.showing.part, target, self.proc, time.monotonic()))

        g.Media.spawn = spy
        g.sound_device = lambda *a, **k: "null"        # (nowhere to play it to, here)
        m.video_args = lambda: ["mplayer", "-slave", "-quiet", "-nolirc", "-vo", "null", "-ao", "x", "-framedrop"]
        opened()
        m.sels[pi], m.msg = 0, None
        P.asked.clear()
        m.press("a")

        def looked():
            m.tick()
            if m.showing and m.showing.part == "film" and m.plex_mode and m.pos >= 0:
                watched.append((len(real), round(m.plex_now(), 1)))
                begun[len(real)] = round(m.showing.reel.begun_at)
                if len(real) == 4 and watched[-1][1] > 56 and not gone_on:
                    m.press("right")
                    gone_on.append((time.monotonic(), watched[-1][1]))
            return m.kind is None or (len(real) >= 5 and watched and watched[-1][0] == 5 and watched[-1][1]
                                      > gone_on[0][1] + 12)
        t0 = time.monotonic()
        done = until(looked, 120)
        secs = time.monotonic() - t0
        before, after, on = [[w for n, w in watched if n == k] for k in (2, 4, 5)]
        check(f"the real thing: an ad, the film, the break's ad, and the film again ({[x[0] for x in real]}, "
              f"{secs:.0f} s)",
              done and [x[0] for x in real] == ["ads", "film", "ads", "film", "film"] and m.kind == "plex"
              and real[0][1].endswith("/ad1.mp4") and real[2][1].endswith("/ad2.mp4"))
        check(f"...the film from where you left it, 42 seconds in (or a moment before: 40, where a piece of its "
              f"picture "
              f"begins), to its break at 52 (from {begun.get(2)}: {before[:1]} to {before[-1:]})",
              begun.get(2) == 40 and before and 40 <= before[0] and 51 <= before[-1] <= 54 and before == sorted(before))
        check(f"...and then on from there (from {begun.get(4)}: {after[:1]} to {after[-1:]})",
              begun.get(4) == 52 and after and 52 <= after[0] and after == sorted(after))
        check(f"...▶: 10 s on, as near as a piece begins (from {gone_on[0][1]} to {begun.get(5)}: {on[:1]} to "
              f"{on[-1:]}), begun again {real[4][3] - gone_on[0][0]:.1f} s after the press", on == sorted(on)
              and abs(begun[5] - gone_on[0][1] - 10) <= 2.6 and real[4][3] - gone_on[0][0] < 1.5
              and on[0] >= begun[5])
        said = [" ".join(getattr(x[2], "said", ())) for x in real if x[0] == "film"]
        check("...with its sound", all("AUDIO: 48000 Hz" in x or "AO: [null] 48000Hz" in x for x in said))
        names = [int(x.rsplit("-", 1)[-1].split(".")[0]) for x in P.paths(6) if "/pic-" in x and x.endswith(".m4s")]
        check(f"...with nothing fetched of what came before, nor anything twice (pieces {min(names)} to {max(names)}; "
              f"{sorted(n for n in set(names) if names.count(n) > 1)})",
              min(names) == 10 and len(names) == len(set(names)))
        time.sleep(0.3)
        check("...its ads seen to their end, each told once", sorted(x for x in P.paths(5)
                                                                     if x.endswith(("complete", "impression")))
              == ["/ad1/complete", "/ad1/impression", "/ad2/complete", "/ad2/impression"])
        p = m.proc
        m.press("b")
        check("...B: it's stopped", until(lambda: p.poll() is not None, 5) and m.kind is None and m.ahead is None)

print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}", flush=True)
os._exit(0)
