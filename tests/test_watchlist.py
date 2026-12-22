"""Your Plex Watchlist (pitato/watchlist.py, pitato/screens/plex.py): every title on it, and where each can be watched
from here. It only ever looked on your own server, one title after another: so what's free on Plex sat there as if it
couldn't be watched, and with that server off the page never came.

A pretend Plex on this machine: what it keeps for your account, its free catalogue, your own server, and another on your
account. The Plex tab says how many titles there are. The list is there at once, the title you added last first, in rows
that fill in as each is found: a free film with how far you've got in it, a free show that opens (its seasons, its
episodes, each played as a free film is), one on your own server, or on the other one, played from there; one that only
Plex's own player can play, one that's only to be rented, and one that's nowhere, each said to be. Where it's in
several places, the best of them. Your server slow or off: the rest is there all the same, and it's said that it isn't.
A long list is asked about on a few connections, not one for each title. Opened again: at once, and what you've watched
since is there. Nothing on it, or it can't be had: said."""
import collections, http.server, io, json, os, re, shutil, socketserver, sys, threading, time, urllib.parse
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
import pitato.watchlist as WANT
from PIL import Image

S = SP + "/t_want"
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


# ---- a pretend Plex --------------------------------------------------------------------------------------------------
class Pretend:
    """All of it, on this machine, each part at an address of its own: the free catalogue (127.0.0.1), what's kept for
    your account (.2), your own server (.3), another on your account (.4), the posters (.5). off: those that don't
    answer; slow: which -> seconds before it does. asked: [(which, path, its query, the key it came with, which
    connection)]."""

    def __init__(self):
        self.free, self.has, self.wants, self.states = {}, {"3": {}, "4": {}}, [], {}
        self.off, self.slow, self.asked, self.sorts = set(), {}, [], True
        pretend = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version, disable_nagle_algorithm = "HTTP/1.1", True

            def log_message(self, *a):
                pass

            def do_GET(self):
                which = self.connection.getsockname()[0].rsplit(".", 1)[-1]
                u = urllib.parse.urlsplit(self.path)
                q = dict(urllib.parse.parse_qsl(u.query))
                pretend.asked.append((which, u.path, q, self.headers.get("X-Plex-Token"), self.client_address[1]))
                time.sleep(pretend.slow.get(which, 0))
                if which in pretend.off:
                    self.close_connection = True
                    return
                code, got = pretend.answer(which, u.path, q)
                body = got if isinstance(got, bytes) else json.dumps({"MediaContainer": got}).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except OSError:
                    pass

        class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads, request_queue_size = True, 64

            def handle_error(self, request, client_address):
                pass
        self.srv = Srv(("", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def answer(self, which, path, q):
        title = re.fullmatch(r"/library/metadata/([^/]+)(/children|/userState)?", path)
        if which == "2" and path == "/library/sections/watchlist/all":
            return (200, {"Metadata": self.wants}) if self.sorts or "sort" not in q else (400, {})
        if which == "2" and title and title[2] == "/userState":
            return 200, {"UserState": [dict(self.states[k], ratingKey=k) for k in title[1].split(",")
                                       if k in self.states]}
        if which == "1" and path == "/hubs/continueWatching":
            return 200, {}
        if which == "1" and title:
            got = self.free.get(title[1] + (title[2] or ""))
            return (200, {"Metadata": got if isinstance(got, list) else [got]}) if got is not None else (404, {})
        if which in "34" and path == "/identity":
            return 200, {"machineIdentifier": which}
        if which in "34" and path == "/library/all":
            return 200, {"Metadata": [self.has[which][q["guid"]]] if q["guid"] in self.has[which] else []}
        if which == "5":
            b = io.BytesIO()
            Image.new("RGB", (60, 88), (150, 60, 40)).save(b, "JPEG")
            return 200, b.getvalue()
        return (200, {}) if which in "34" else (404, {})

    def at(self, which):
        return f"http://127.0.0.{which}:{self.port}"

    def got(self, which, start=""):
        """The paths one's been asked for."""
        return [a[1] for a in list(self.asked) if a[0] == str(which) and a[1].startswith(start)]


P = Pretend()
g.FREE_AT, g.PLEX_DISCOVER, g.FREE_PICTURES = P.at(1), P.at(2), P.at(5) + "/photo"
g.Plex.account_servers = lambda self: [{"name": "Attic", "clientIdentifier": "attic", "accessToken": "ATTIC",
                                        "provides": "server", "connections": [{"uri": P.at(4)}]}]


def title(key, name, kind="movie", **more):
    """A title, as Plex's catalogues have it."""
    return dict({"type": kind, "ratingKey": key, "key": f"/library/metadata/{key}" + ("/children" if kind == "show"
            else ""),
                 "guid": f"plex://{kind}/{key}", "title": name, "year": 2010}, **more)


def wanted(*titles):
    """They're on your Watchlist: Plex says no more of each than what it is."""
    P.wants = [dict(t, thumb=f"https://pictures.example/{t['ratingKey']}.jpg") for t in titles]


def media(key, drm=False):
    return [{"protocol": "hls", "drm": drm, "Part": [{"key": f"/library/parts/{key}-hls.m3u8"}]}]


def is_free(t, drm=False, **more):
    P.free[t["ratingKey"]] = dict(t, duration=6360000, Media=media(t["ratingKey"], drm), **more)


def is_on(which, t, rk, **more):
    P.has[str(which)][t["guid"]] = dict(t, ratingKey=rk, key=t["key"].replace(t["ratingKey"], str(rk)),
                                        duration=7200000, thumb=f"/t/{rk}", **more)


IPMAN, HEAT, BOTH = title("ip1", "Ip Man", year=2008), title("he1", "Heat", year=1995), title("bo1", "In Both")
SHOW, ATTIC, LOCKED = title("sh1", "A Free Show", "show"), title("at1", "In the Attic"), title("lo1", "Locked One")
LOCKED2, RENT = title("lo2", "Locked but in the Attic"), title("re1", "To Rent")
NOWHERE, EMPTY = title("no1", "Nowhere to Be Had"), title("no2", "A Show Elsewhere", "show")
MINE, TOLD, BARE = title("mi1", "My Own Show", "show"), title("no3", "A Show Told Of", "show"), title(
    "sh2", "A Listed Show", "show")
ALL = [IPMAN, HEAT, SHOW, BOTH, ATTIC, LOCKED, LOCKED2, RENT, NOWHERE, EMPTY, TOLD, BARE, MINE]
wanted(*ALL)
is_free(IPMAN), is_free(BOTH), is_free(LOCKED, drm=True), is_free(LOCKED2, drm=True)
P.free["re1"] = dict(RENT, rentalPrice=3.99, currency="USD", Media=media("re1", True))
P.free["sh1"], P.free["no2"], P.free["no3"], P.free["sh2"] = SHOW, EMPTY, TOLD, BARE
for show in ("no3", "sh2"):
    P.free[show + "/children"] = [title(show + "s1", "Season 1", "season", index=1)]
    P.free[show + "s1/children"] = [title(show + "e1", "Episode 1", "episode", index=1)]
    P.free[show + "e1"] = dict(title(show + "e1", "Episode 1", "episode", index=1), **(
        {"Media": media("sh2e1")} if show == "sh2" else {}))
P.free["sh1/children"] = [title("se1", "Season 1", "season", index=1), title("se2", "Season 2", "season", index=2)]
P.free["se1/children"] = [dict(title(f"ep{k}", f"Episode {k}", "episode", index=k, parentIndex=1, duration=1500000,
                                     grandparentTitle="A Free Show", grandparentRatingKey="sh1"), Media=media(f"ep{k}"))
                          for k in (1, 2, 3)]
is_on(3, HEAT, 41, viewOffset=1800000), is_on(3, BOTH, 42), is_on(4, ATTIC, 51), is_on(4, LOCKED2, 52)
is_on(4, HEAT, 53), is_on(3, MINE, 43, leafCount=10, viewedLeafCount=4)
P.states = {"ip1": {"viewOffset": 2472000}, "ep1": {"viewCount": 1}, "ep2": {"viewOffset": 600000}}


# ---- Pietato, on the Plex tab ----------------------------------------------------------------------------------------
class Screen:
    w, h = 640, 480

    def __init__(self):
        self.last = None

    def show(self, img):
        self.last = img.copy()

    def close(self):
        pass


m = g.Media()
m.load_fonts()
m.fb, m.active = Screen(), True
pi = m.tab_index("plex")
m.tab = pi


def signed_in(**more):
    """The Plex tab afresh, signed in."""
    m.plex.cfg = dict({"client": "c", "token": "KEY", "server": P.at(3), "server_token": "MINE",
                       "server_name": "Basement"}, **more)
    m.plex.forget_beside()
    m.plex_want = None
    root()


def root():
    m.plex_stack, m.items[pi], m.view = [], [], "list"
    m.plex_open("root", "Plex")
    until(lambda: m.plex_stack and m.status.get(pi) is None, 12)


def row_of(name):
    return next(x for x in m.tab_items() if x["title"] == name)


def press_a(name):
    """A on a row: how long till it's done what it does (a page opened, or something said)."""
    m.sels[pi], m.msg = [x["title"] for x in m.tab_items()].index(name), None
    pages, t0 = len(m.plex_stack), time.monotonic()
    m.press("a")
    until(lambda: m.status.get(pi) is None and (len(m.plex_stack) > pages or m.msg), 12)
    return time.monotonic() - t0


def says():
    """Each row, as it's shown: {its title: what's on its right}."""
    return {x["title"]: m.row_right(x)[0] for x in m.tab_items()}


def settled():
    """Every title's been looked for."""
    return until(lambda: not any(x.get("why") == "looking" for x in m.tab_items()), 12)


def shown_now(name):
    m.dirty = True
    m.flush()
    m.fb.last.save(f"{S}/{name}.png")
    return m.fb.last


signed_in()
check(f"the Plex tab says how many there are ({row_of('Watchlist')['sub']!r})", until(
    lambda: row_of("Watchlist")["sub"] == "13 titles"))
secs = press_a("Watchlist")
names = [x["title"] for x in m.tab_items()]
check(f"every title's there, in Plex's order ({secs:.1f} s)", names == [t["title"] for t in ALL])
asked = [a for a in P.asked if a[1].endswith("watchlist/all")]
check("...the one you added last first, asked for once, with your account's key", [(a[2]["sort"], a[3]) for a in asked]
      == [("watchlistedAt:desc", "KEY")])
settled()
right = says()
for name, want, what in (
        ("Ip Man", "1:04:48 left", "free on Plex: how much is left, from how far you've got in it"),
        ("Heat", "1:30:00 left", "on your own server (and another): from yours"),
        ("In Both", "2010  2:00:00", "on your own server, and free too: from yours"),
        ("A Free Show", "2 seasons  ·  free on Plex", "a free show: its seasons"),
        ("A Listed Show", "1 season  ·  free on Plex", "...one whose episodes say only one by one that they're here"),
        ("In the Attic", "2010  ·  Attic  2:00:00", "on another server of your account's"),
        ("Locked One", "in Plex's own apps only", "free, but locked"),
        ("Locked but in the Attic", "2010  ·  Attic  2:00:00", "...on another server too: from there"),
        ("To Rent", "to rent or buy on Plex", "only to be paid for"),
        ("Nowhere to Be Had", "not free on Plex", "nowhere"),
        ("A Show Elsewhere", "not free on Plex", "a show Plex knows of, with nothing of it to watch"),
        ("A Show Told Of", "not free on Plex", "...one it has all the episodes of listed, and none to watch"),
        ("My Own Show", "6 unwatched", "a show on your own server")):
    check(f"{what} ({name}: {right.get(name)!r})", right.get(name) == want)
shown_now("list")
states = [a for a in P.asked if a[0] == "2" and a[1].endswith("/userState")]
check(f"...how far you've got in them, asked of all at once ({len(states)})", len(states) == 1
      and states[0][1].count(",") == len(ALL) - 1)
keys = {a[0]: {b[3] for b in P.asked if b[0] == a[0]} for a in P.asked}
check(f"...each asked with its own key ({ {k: keys[k] for k in sorted(keys)} })", keys["1"] == keys["2"] == {"KEY"}
      and keys["3"] == {"MINE"} and keys["4"] == {"ATTIC"})
check("...the other server's only asked about what yours and Plex haven't got", {q["guid"] for w, p, q, _, _ in P.asked
      if w == "4" and p == "/library/all"} == {t["guid"] for t in (ATTIC, LOCKED, LOCKED2, RENT, NOWHERE, EMPTY, TOLD)})
m.start_plex_thumbs()
ipman = row_of("Ip Man")
check("...its poster, made small by Plex", until(lambda: m.plex_thumb(ipman, m.plex_size(ipman)) is not None, 6)
      and any(a[2].get("url") == "https://pictures.example/ip1.jpg" and a[2]["width"] == "60" for a in P.asked))

# ---- A on them -------------------------------------------------------------------------------------------------------
played = []
m.play_plex = lambda queue, i, start=None: played.append(queue[i])
for name, at, src in (("Ip Man", g.FREE_ID, "ip1"), ("Heat", None, "41"), ("In the Attic", "attic", "51")):
    m.sels[pi] = names.index(name)
    m.press("a")
    check(f"A on {name}: played from where it is ({played[-1]['at']}, {played[-1]['src']})",
          (played[-1]["title"], played[-1]["at"], played[-1]["src"]) == (name, at, src)
          and m.vod(played[-1]).server_name
          == {None: "Basement", "attic": "Attic", g.FREE_ID: "Plex's free movies"}[at])
for name, want in (("To Rent", "Plex only has that one to rent or buy"),
                   ("Nowhere to Be Had", "It's not on your Plex servers, and it's not free on Plex")):
    press_a(name)
    check(f"...on {name}: why not ({m.msg!r})", m.msg == want and m.list_hints()[0][0] != "A")
press_a("A Free Show")
check(f"A on the free show: its seasons ({[x['title'] for x in m.tab_items()]})", [x["title"] for x in m.tab_items()]
      == ["Season 1", "Season 2"])
press_a("Season 1")
check(f"...a season's episodes, what you've seen of each ({says()})", says()
      == {"1. Episode 1": "✓ 25:00", "2. Episode 2": "15:00 left", "3. Episode 3": "25:00"})
m.sels[pi] = 1
m.press("a")
check("...played as a free film is", (played[-1]["at"], played[-1]["src"], played[-1]["off"]) == (g.FREE_ID, "ep2",
        600))
m.press("b"), m.press("b")
check("B: back to the list, as it was", [x["title"] for x in m.tab_items()] == names and says() == right)
press_a("My Own Show")
check("...one on your own server: opened there, as ever", "/library/metadata/43/children" in P.got(3))

# ---- opened again ----------------------------------------------------------------------------------------------------
P.states["ip1"] = {"viewOffset": 3600000}
P.has["3"][HEAT["guid"]]["viewOffset"] = P.has["4"][ATTIC["guid"]]["viewOffset"] = 3600000
root()
P.asked.clear()
secs = press_a("Watchlist")
since = {"Ip Man": "46:00 left", "Heat": "1:00:00 left", "In the Attic": "1:00:00 left"}
until(lambda: {k: says()[k] for k in since} == since, 3)
again = says()
check(f"opened again: there at once ({secs:.1f} s), nothing asked of the free catalogue ({P.got(1, '/library')}), and "
      f"what you've watched since is there, wherever that is ({ {k: again[k] for k in since} })", secs < 1.0
      and not P.got(1, "/library") and {k: again[k] for k in since} == since)
other = {k: v for k, v in again.items() if k not in since and v != right[k]}
check(f"...the rest as it was ({other or 'all of it'})", not other)

# ---- a server that's slow, or off ------------------------------------------------------------------------------------
P.slow["3"] = 1.6
signed_in()
P.asked.clear()
secs = press_a("Watchlist")
early = says()
check(f"your own server's slow: the list's there all the same ({secs:.1f} s), and what's free on Plex in it "
      f"({early['Ip Man']!r}; Heat: {early['Heat']!r})", secs < 2.5 and early["Ip Man"] == "46:00 left"
      and early["Heat"] == "looking" and early["In Both"].startswith("2010  ·  free on Plex"))
press_a("Heat")
check(f"...A on one that isn't found yet ({m.msg!r})", m.msg == "Still looking for that one")
until(lambda: says()["Heat"] == "1:00:00 left" and says()["In Both"] == "2010  2:00:00", 25)
check(f"...then the rest, in its place, as it's found (Heat: {says()['Heat']!r}, In Both: {says()['In Both']!r})",
      says()["Heat"] == "1:00:00 left" and says()["In Both"] == "2010  2:00:00")
P.slow.clear()
P.off.add("3")
signed_in()
press_a("Watchlist")
settled()
check(f"...off: from anywhere else that has it (Heat: {says()['Heat']!r}, In Both: {says()['In Both']!r}), and the "
      f"rest "
      f"said not to be", says()["Heat"] == "1995  ·  Attic  2:00:00"
      and says()["In Both"].startswith("2010  ·  free on Plex")
      and says()["My Own Show"] == "not free on Plex")
P.off = {"1"}
signed_in()
press_a("Watchlist")
settled()
right = says()
check(f"Plex's own catalogue doesn't answer: said ({right['Ip Man']!r}), and yours is there (Heat: {right['Heat']!r})",
      says()["Ip Man"] == "couldn't ask Plex" and says()["Heat"] == "1:00:00 left")
P.off.clear()

# ---- a long one ------------------------------------------------------------------------------------------------------
many = [title(f"m{k:03d}", f"Film {k}") for k in range(200)]
for t in many[::3]:
    is_free(t)
wanted(*many)
P.slow.update({"1": 0.03, "3": 0.03, "4": 0.03})
signed_in()
P.asked.clear()
t0 = time.monotonic()
press_a("Watchlist")
first = time.monotonic() - t0
settled()
secs = time.monotonic() - t0
lines = collections.Counter(w for w, _ in {(a[0], a[4]) for a in P.asked if a[0] != "2"
                                           and re.search(r"/m\d+$", a[2].get("guid", a[1]))})
check(f"200 titles: there after {first:.1f} s, each looked for within {secs:.1f} s, on a few connections kept open "
      f"({dict(lines)})", first < 3 and secs < 14 and len(P.got(1, "/library/metadata/m")) == 200
      and dict(lines) == {"1": WANT.WANT_LINES[g.FREE_ID], "3": WANT.WANT_LINE, "4": WANT.WANT_LINE})
check(f"...{sum(x['kind'] == 'plexvideo' for x in m.tab_items())} of them free", sum(
    x["kind"] == "plexvideo" for x in m.tab_items()) == len(many[::3]))
P.slow.clear()

# ---- nothing on it, or it can't be had -------------------------------------------------------------------------------
P.sorts = False
wanted(IPMAN)
signed_in()
press_a("Watchlist")
check("Plex won't have it in that order: in its own", list(says()) == ["Ip Man"] and [
    "sort" in a[2] for a in P.asked if a[1].endswith("watchlist/all")][-2:] == [True, False])
P.sorts = True
wanted()
signed_in()
until(lambda: row_of("Watchlist")["sub"] == "Nothing on it yet")
said = row_of("Watchlist")["sub"]
press_a("Watchlist")
words = []
m.empty_state = lambda d, big, small: words.append((big, small))
shown_now("empty")
check(f"nothing on it: said, on its row and its page ({said!r}, {words})", said == "Nothing on it yet" and words
      == [("Nothing on your Watchlist", "Add to it in Plex's own apps, or at watch.plex.tv")] and m.tab_items() == [])
P.off.add("2")
signed_in()
press_a("Watchlist")
check(f"it can't be had: said ({m.msg!r}), and you're where you were", m.msg == "Couldn't get that from Plex"
      and len(m.plex_stack) == 1)
P.off.clear()
wanted(IPMAN, NOWHERE)
signed_in()
press_a("Watchlist")
settled()
finder = m.plex_finder
m.plex.sign_out()
m.plex.cfg.update(token="SOMEBODY", server=P.at(3), server_token="MINE", server_name="Basement")
root()
until(lambda: m.plex_want and m.plex_want[0] == "SOMEBODY")
check("somebody else signed in: nothing of the one before's is kept", m.plex_finder is not finder
      and not m.plex_finder.known)

print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}", flush=True)
os._exit(0)
