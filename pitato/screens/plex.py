"""The Plex tab: signing in, your library, Continue watching, the watchlist and live TV."""
import hashlib
import os
import threading
import time
import urllib.parse
import urllib.request
import uuid

from ..theme import ACCENT, LINE, MUTED, ROW, TEXT
from ..config import CACHE_DIR
from ..util import clock, item, UA
from ..plex import FREE_ID, PLEX_CACHE, PLEX_SYNC
from ..plexfree import FREE_NAME, FreeFilms
from ..tv import is_hls
from ..watchlist import Finder, Wanted
from ..fine import made_fine, scale
from .plexfree import FREE_PRESS

PLEX_BESIDE_WAIT = 8        # seconds the account's other servers have to answer, before what's known is shown
PLEX_DECK_WAIT = 15         # ...and each server to say what's in progress on it
PLEX_WANT_WAIT = 1.5        # the Watchlist's shown this long after it's had, at the latest, whatever's found by then
PLEX_WANT_FRESH = 60.0      # ...and it isn't asked for again within this long


class PlexScreen:
    """The Plex tab: signing in, your library, Continue watching, the watchlist and live TV."""

    plex_want = None            # your Watchlist, as it was last had: (whose account's, when, its titles)
    plex_finder = None          # ...and who has each of them (watchlist.py)

    # -- Plex ------------------------------------------------------------------
    def plex_items(self, mc, context=""):
        out = []
        for d in mc.get("Directory", []):                  # library sections
            if d.get("type") in ("movie", "show") and d.get("key") is not None:
                out.append(dict(item("plexsec:" + str(d["key"]), d.get("title", ""), "plexdir",
                                     f"/library/sections/{d['key']}/all",
                                     sub="Movies" if d["type"] == "movie" else "TV shows"),
                                thumb=None, ptype="section", icon=d["type"]))
        for m in mc.get("Metadata", []):
            t, rk = m.get("type"), str(m.get("ratingKey", ""))
            thumb = m.get("thumb") or m.get("parentThumb") or m.get("grandparentThumb")
            if t in ("movie", "episode", "clip"):
                title, sub = m.get("title", ""), ""
                if t == "movie":
                    sub = str(m.get("year") or "")
                elif context == "season":
                    title = f"{m.get('index', '')}. {title}"
                else:
                    sub = title
                    title = (f"{m.get('grandparentTitle', '')}  S{m.get('parentIndex', '?')}"
                             f" E{m.get('index', '?')}")
                out.append(dict(item("plex:" + rk, title, "plexvideo", rk, sub=sub),
                                dur=(m.get("duration") or 0) / 1000,
                                off=(m.get("viewOffset") or 0) / 1000,
                                watched=(m.get("viewCount") or 0) > 0, thumb=thumb, ptype=t))
                if t == "episode":                     # (whose: the next one plays on after it, and nobody else's)
                    out[-1]["series"] = m.get("grandparentRatingKey") or m.get("grandparentTitle")
            elif t in ("show", "season"):
                n, seen = m.get("leafCount"), m.get("viewedLeafCount")
                out.append(dict(item("plexdir:" + rk, m.get("title", ""), "plexdir",
                                     m.get("key", ""), sub=f"{n} episodes" if n else ""),
                                thumb=thumb, ptype=t,
                                unwatched=(n - seen) if n is not None and seen is not None else None))
        return out

    def plex_rows(self, found, context="", at=None):
        """The rows for what a server says it has (its Metadata), each to be opened and played from there (at: which
        server, if it isn't yours)."""
        out = []
        for m in found:
            for it in self.plex_items({"Metadata": [m]}, context):
                if at is not None:
                    it["at"] = at
                if at == FREE_ID:
                    if m.get("type") in ("show", "season") and m.get("ratingKey"):
                        it["src"] = FreeFilms.inside(m)
                    if FreeFilms.locked(m):
                        it["locked"] = True            # (only Plex's own player can play it: said on its row)
                out.append(it)
        return out

    def plex_open(self, path, title, context="", at=None):
        """A page of the Plex tab: path, on one of the servers (at: which, if it isn't yours)."""
        pi = self.tab_index("plex")
        if self.plex_stack:
            self.plex_stack[-1]["sel"] = self.sels.get(pi, 0)
            self.plex_stack[-1]["top"] = self.tops.get(pi, 0)
        self.status[pi] = "loading"
        self.dirty = True
        threading.Thread(target=self.plex_fetch, args=(path, title, context, at), daemon=True).start()

    def plex_fetch(self, path, title, context, at=None):
        pi = self.tab_index("plex")
        try:
            if path == "root":
                items = [dict(item("plexsearch", "Search", "plexsearch", "search",
                                   sub="Channels, movies and shows"), thumb=None, ptype="search", icon="find")]
                self.plex_deck = self.plex_continue()
                items.append(dict(item("plexdeck", "Continue watching", "plexdir", "continue",
                                       sub=self.plex_deck_words()[0]), thumb=None, ptype="deck", icon="deck"))
                if self.plex.signed_in:
                    items.append(dict(item("plexwatch", "Watchlist", "plexdir", "watchlist",
                                           sub="Your Plex watchlist"),
                                      thumb=None, ptype="watchlist", icon="list"))
                try:
                    items += self.plex_items(self.plex.get("/library/sections"))
                except Exception:                      # (your server's off: what comes from Plex itself is here still)
                    if not self.plex.signed_in:
                        raise
                    self.toast("Couldn't reach your Plex server")
                if self.plex.signed_in:
                    items.append(dict(item("plexlivetv", "Live TV", "plexdir", "livetv",
                                           sub="Free channels"), thumb=None, ptype="livetv", icon="live"))
                    items.append(dict(item("plexmoviech", "Free movie channels", "plexdir",
                                           "livetv:~movie", sub="Movies, live"),
                                      thumb=None, ptype="livetv", icon="live"))
                items.append(item("act:plex_signout", "Sign out of Plex", "action", "plex_signout"))
            elif path == "continue":
                self.plex_deck = self.plex_continue(wait=PLEX_BESIDE_WAIT)
                items = self.plex_deck["items"]
            elif path == "watchlist":
                items = self.plex_want_rows()
            elif path.startswith("livetv"):
                items = self.plex_live_items(path)
            elif path.startswith("search:") or path.startswith("livesearch:"):
                items = self.plex_search(path.split(":", 1)[1], library=path.startswith("search:"))
                if not items:
                    self.status[pi] = "empty"
            else:
                items = self.plex_inside(path, context, at)
            level = {"title": title, "path": path, "context": context,
                     "items": items, "sel": 0, "top": 0}
            if path == "root":
                self.plex_stack = [level]
            else:
                self.plex_stack.append(level)
            self.items[pi], self.sels[pi], self.tops[pi] = items, 0, 0
            if items or self.status.get(pi) != "empty":
                self.status.pop(pi, None)
        except Exception:
            self.status[pi] = "error"
            if self.plex_stack:
                self.toast("Couldn't get that from Plex" if path == "watchlist" or at is not None else
                           "Couldn't reach your Plex server")
        self.dirty = True
        self.start_plex_thumbs()
        if path == "root" and self.plex_stack and self.plex_stack[0]["path"] == "root":
            if self.plex.signed_in:
                threading.Thread(target=self.plex_want_count, args=(self.plex_stack[0],), daemon=True).start()
            self.plex_root_more(self.plex_stack[0])

    def plex_root_more(self, level):
        """(The same thread, the first page shown.) What's in progress on the account's other servers too, and of Plex's
        own free films: the Continue watching row says how many in all."""
        try:
            if not self.plex.others(PLEX_BESIDE_WAIT * 4) and not self.plex.signed_in:
                return
            deck = self.plex_continue(wait=0)
        except Exception:
            return
        row = next((it for it in level["items"] if it.get("ptype") == "deck"), None)
        if row is not None and self.plex_stack and self.plex_stack[0] is level:
            self.plex_deck = deck
            row["sub"] = self.plex_deck_words()[0]
            self.dirty = True
            self.wake()

    @staticmethod
    def plex_deck_on(srv):
        """What's in progress on one server: what it says (Plex's own words for them), or None when it can't be
        asked."""
        answered, why = None, None
        for path in srv.DECK:
            try:
                mc = srv.get(path)
            except Exception as ex:
                why = ex
                continue
            found = list(mc.get("Metadata") or [])
            for hub in mc.get("Hub") or []:
                found += hub.get("Metadata") or []
            if found:
                return found
            answered = []
        if answered is None:
            what = "Plex's free movies" if isinstance(srv, FreeFilms) else "a server"
            print(f"plex: {what} couldn't be asked what's in progress ({why!r})", flush=True)
        return answered

    def plex_continue(self, wait=None):
        """Movies you haven't finished and the next episodes, newest first: {"items"; "asked" and "lost": the servers
        that answered and those that didn't, by name}. Your server's; and with wait (seconds, to find them in), the
        account's other servers' too, and Plex's own free films, each played from its own. (Plex's apps have all of
        them on the one row.)"""
        lines, asked, lost, decks = [], [], [], {}
        servers = [None]
        if wait is not None:
            servers += self.plex.others(wait) + ([FREE_ID] if self.plex.signed_in else [])
        asks = [threading.Thread(target=lambda i=ident: decks.update({i: self.plex_deck_on(self.plex.at(i))}),
                                 daemon=True) for ident in servers]
        for t in asks:                                 # (all at once: a slow one keeps nobody waiting for long)
            t.start()
        until = time.monotonic() + PLEX_DECK_WAIT
        for t in asks:
            t.join(max(0.0, until - time.monotonic()))
        for ident in servers:
            srv, found = self.plex.at(ident), decks.get(ident)
            if found is None:
                lost.append(srv.server_name)
                continue
            asked.append(srv.server_name)
            times = [m.get("lastViewedAt") for m in found]
            at = next((t for t in times if t), 0)
            for m, t in zip(found, times):             # (each server's own order kept: a next episode, not begun, has
                at = min(at, t or at)                  # no time of its own)
                lines.append((-at, len(lines), ident, m))
        items, had = [], set()
        for _, _, ident, m in sorted(lines, key=lambda x: x[:2]):
            guid = m.get("guid")
            if guid and guid in had:                   # (on two of them: where you watched it last)
                continue
            had.add(guid)
            for it in self.plex_rows([m], at=ident):
                if ident is not None:
                    it["sub"] = "  ·  ".join(x for x in (it["sub"], self.plex.at(ident).server_name) if x)
                items.append(it)
        return {"items": items, "asked": asked, "lost": lost}

    def plex_deck_words(self):
        """Continue watching, in words: (how many there are to finish, or that there's nothing, or that your server
        couldn't be reached; where it looked)."""
        deck = getattr(self, "plex_deck", None) or {"items": [], "asked": [], "lost": []}

        def said(names):
            return ", ".join(names[:-1]) + (" and " if names[1:] else "") + "".join(names[-1:])
        asked, lost = ([n for n in deck[k] if n != FREE_NAME] for k in ("asked", "lost"))   # (your servers)
        if deck["items"]:
            return f"{len(deck['items'])} to finish", ""
        if not asked:
            return f"Couldn't reach {said(lost) or 'your server'}", "Is Plex running on it?"
        where = f"On {said(asked)}" + (f", or in {FREE_NAME}" if FREE_NAME in deck["asked"] else "")
        return "Nothing in progress", where + (f". Couldn't reach {said(deck['lost'])}" if deck["lost"] else "")

    def plex_inside(self, path, context, at):
        """What's in a library, a show or a season. (Of Plex's own free shows: with how far you've got in each.)"""
        found = self.plex.at(at).get(path)
        if at is None:
            return self.plex_items(found, context)
        rows = self.plex_rows(found.get("Metadata") or [], context, at)
        if at == FREE_ID:
            self.plex_states(rows, self.plex_got([it["src"] for it in rows if it["kind"] == "plexvideo"]))
        return rows

    def plex_got(self, keys):
        """How far you've got in some of Plex's own free films and episodes (it isn't said with them): what's said of
        each, by its key."""
        try:
            return {str(s.get("ratingKey")): s for s in self.plex.at(FREE_ID).states(keys)}
        except Exception as ex:                        # (none of it's known, then)
            print(f"plex: how far you've got in its free movies couldn't be had ({type(ex).__name__})", flush=True)
            return {}

    @staticmethod
    def plex_states(rows, got):
        for it in rows:
            if it["kind"] == "plexvideo" and it["src"] in got:
                said = got[it["src"]]
                it["off"], it["watched"] = (said.get("viewOffset") or 0) / 1000, (said.get("viewCount") or 0) > 0

    # -- your Watchlist (watchlist.py: where each title can be watched) ------------------------------------------------
    def plex_wants(self):
        """The titles on it, as Plex has it now (or had, a moment ago)."""
        account, (whose, when, said) = self.plex.cfg.get("token"), self.plex_want or (None, 0.0, None)
        if whose != account or said is None or time.monotonic() - when > PLEX_WANT_FRESH:
            said = self.plex.watchlist()
            if whose != account:
                self.plex_finder = Finder(self.plex)
            self.plex_want = account, time.monotonic(), said
        return said

    def plex_want_count(self, level):
        """(A thread, the first page shown.) How many there are on your Watchlist: on its row."""
        row = next((it for it in level["items"] if it.get("ptype") == "watchlist"), None)
        try:
            n = len(self.plex_wants())
        except Exception:                              # (said when it's opened)
            return
        if row is not None:
            row["sub"] = f"{n} title{'' if n == 1 else 's'}" if n else "Nothing on it yet"
            self.dirty = True
            self.wake()

    def plex_want_rows(self):
        """A row for each title, straight away: where it is, as far as that's known; the rest as it's found."""
        titles, rows, got = [Wanted(w) for w in self.plex_wants()], {}, {}
        finder = self.plex_finder
        finder.recall(titles)
        for t in titles:
            thumb = t.said.get("thumb") or ""
            rows[t] = dict(item("plexwant:" + (t.guid or t.key), t.said.get("title", ""), "plexwant", "",
                                sub=str(t.said.get("year") or "")),
                           thumb=thumb if thumb.startswith("http") else None, ptype="want", at=FREE_ID)
            self.plex_want_fill(rows[t], t, finder, got)

        def told(t):
            self.plex_want_fill(rows[t], t, finder, got)
            self.dirty = True
            self.wake()

        def begun():
            got.update(self.plex_got([t.key for t in titles]))
            self.plex_states([it for it in rows.values() if it["at"] == FREE_ID and it is not self.cur], got)
            self.dirty = True
            self.wake()
        jobs = [threading.Thread(target=begun, daemon=True),
                threading.Thread(target=finder.find, args=(titles, told), daemon=True)] if titles else []
        for t in jobs:
            t.start()
        until = time.monotonic() + PLEX_WANT_WAIT
        for t in jobs:
            t.join(max(0.0, until - time.monotonic()))
        return list(rows.values())

    def plex_want_fill(self, row, t, finder, got):
        """A title's row: to be played, or opened, from where it's best watched; or that it can't be, and why."""
        who, said = t.best(finder.order)
        if said is None or said.get("paid"):
            row["why"] = ("to rent or buy on Plex" if said else "looking" if not t.over else
                          "couldn't ask Plex" if FREE_ID in finder.lost else "not free on Plex")
            return
        if row is self.cur:                            # (it's on)
            return
        it = next(iter(self.plex_rows([said], at=who)), None)
        if it is None:
            return
        if who == FREE_ID:
            self.plex_states([it], got)
        if it["kind"] == "plexdir" and not it["sub"]:
            n = said.get("childCount") or 0
            it["sub"] = f"{n} season{'' if n == 1 else 's'}" if n else ""
        if who is not None:
            where = "free on Plex" if who == FREE_ID else self.plex.at(who).server_name
            it["sub"] = "  ·  ".join(x for x in (it["sub"], where) if x)
        it["title"], it["thumb"] = row["title"], it.get("thumb") or row["thumb"]
        row.update(dict({"at": None, "locked": False, "why": ""}, **it))

    @staticmethod
    def plex_want_say(row):
        """A on one that can't be watched here: why."""
        return {"looking": "Still looking for that one",
                "couldn't ask Plex": "Couldn't reach Plex to look for that one",
                "to rent or buy on Plex": "Plex only has that one to rent or buy"}.get(
                    row.get("why"), "It's not on your Plex servers, and it's not free on Plex")

    def plex_live_items(self, path):
        when, chans = self.plex_live
        if not chans or time.time() - when > 6 * 3600:
            chans = self.plex.live_channels()
            self.plex_live = (time.time(), chans)
        if path == "livetv":                          # genres, biggest first after "All"
            counts = {}
            for c in chans:
                counts[c["genre"]] = counts.get(c["genre"], 0) + 1
            items = [dict(item("plexlivesearch", "Search channels", "plexsearch", "livesearch",
                               sub="By name"), thumb=None, ptype="search", icon="find"),
                     dict(item("plexlive:all", "All channels", "plexdir", "livetv:*",
                               sub=f"{len(chans)} channels"), thumb=None, ptype="genre", icon="live")]
            for g in sorted(counts, key=lambda g: (-counts[g], g.lower())):
                items.append(dict(item("plexlive:g:" + g, g, "plexdir", "livetv:" + g,
                                       sub=f"{counts[g]} channels"), thumb=None, ptype="genre",
                                  icon="live"))
            return items
        genre = path.split(":", 1)[1]

        def wanted(c):
            if genre.startswith("~"):                 # any genre containing the word
                return genre[1:] in c["genre"].lower()
            return genre == "*" or c["genre"] == genre
        return [dict(item("plexlive:" + c["key"], c["title"], "live", "plexlive:" + c["key"],
                          sub=c["genre"]), thumb=c["thumb"] or None, ptype="channel")
                for c in chans if wanted(c)]

    def plex_search(self, query, library=True):
        """Live TV channels whose name (or kind) has every word you typed, then, for a
        search from the top, your server's movies, shows and episodes."""
        words = query.lower().split()
        when, chans = self.plex_live
        out = []
        if self.plex.signed_in:
            try:
                if not chans or time.time() - when > 6 * 3600:
                    chans = self.plex.live_channels()
                    self.plex_live = (time.time(), chans)
            except Exception:
                chans = []
            hits = [c for c in chans if all(w in (c["title"] + " " + c["genre"]).lower() for w in words)]
            hits.sort(key=lambda c: (not c["title"].lower().startswith(words[0]) if words else 0,
                                     c["title"].lower()))
            out += [dict(item("plexlive:" + c["key"], c["title"], "live", "plexlive:" + c["key"],
                              sub=c["genre"]), thumb=c["thumb"] or None, ptype="channel") for c in hits[:60]]
        if library:
            try:
                mc = self.plex.get("/hubs/search?" + urllib.parse.urlencode({"query": query, "limit": 20}))
                found = []
                for hub in mc.get("Hub") or []:
                    if hub.get("type") in ("movie", "show", "episode"):
                        found += hub.get("Metadata") or []
                out += self.plex_items({"Metadata": found})
            except Exception:
                pass
        return out

    def plex_back(self):
        pi = self.tab_index("plex")
        if len(self.plex_stack) > 1 and self.status.get(pi) != "loading":
            self.plex_stack.pop()
            lvl = self.plex_stack[-1]
            self.items[pi], self.sels[pi], self.tops[pi] = lvl["items"], lvl["sel"], lvl["top"]
            self.dirty = True
            return True
        return False

    def plex_sign_in(self):
        pi = self.tab_index("plex")
        self.status[pi] = "code"
        self.dirty = True
        threading.Thread(target=self.plex_login_loop, daemon=True).start()

    def plex_login_loop(self):
        pi = self.tab_index("plex")
        if not self.plex.signed_in:
            try:
                self.plex.start_pin()
            except Exception:
                self.status[pi] = "offline"
                self.dirty = True
                return
            self.status.pop(pi, None)
            self.dirty = True
            while self.plex.pin and time.monotonic() < self.plex.pin["until"]:
                time.sleep(2)
                try:
                    if self.plex.check_pin():
                        break
                except Exception:
                    pass
            if not self.plex.signed_in:
                self.plex.pin = None
                self.toast("That code expired. Press A for a new one")
                return
        self.status[pi] = "finding"
        self.dirty = True
        try:
            found = self.plex.find_server()
        except Exception:
            found = False
        if not found:
            self.status[pi] = "noserver"
            self.dirty = True
            return
        self.status.pop(pi, None)
        self.plex_open("root", "Plex")

    @staticmethod
    def plex_size(it):
        return {"episode": (56, 32), "channel": (48, 32)}.get(it.get("ptype"), (30, 44))

    @staticmethod
    def poster_key(kind, it, size, s):
        """A poster's name in memory and on disk, s times as finely as the menus (fine.py: a 4K TV's, twice). (at: it's
        another server's, whose posters go by the same names.)"""
        at = f":{it['at']}" if it.get("at") else ""
        return f"{kind}:{it.get('thumb')}:{size}" + (f"@{s}x" if s > 1 else "") + at

    def plex_thumb(self, it, size):
        s = scale()
        key = self.poster_key("plex", it, size, s)
        im = self.thumbs.get(key)
        if im is not None:
            return im
        fn = os.path.join(CACHE_DIR, "plex", hashlib.md5(
            f"{self.plex.cfg.get('server')}{key}".encode()).hexdigest() + ".jpg")
        if os.path.exists(fn):
            from ..fine import Image
            try:
                im = Image.open(fn)
                im.load()
                im = made_fine(im, s)
                self.keep_thumb(key, im)
                return im
            except OSError:
                pass
        return None

    def start_plex_thumbs(self):
        if self.active and not (self.plexthumber and self.plexthumber.is_alive()):
            self.plexthumber = threading.Thread(target=self.plex_thumb_loop, daemon=True)
            self.plexthumber.start()

    def plex_thumb_loop(self):
        """Fetch poster thumbnails for the rows on screen (and the next page), as finely as the screen's drawn."""
        import io
        from ..fine import Image
        from PIL import Image as PlainImage, ImageOps
        os.makedirs(os.path.join(CACHE_DIR, "plex"), exist_ok=True)
        failed = set()
        pi = self.tab_index("plex")
        while self.active and self.tab == pi and self.plex.ready:
            if self.proc_owns_screen():
                time.sleep(0.5)
                continue
            items = self.tab_items(pi)
            top, rows = self.tops.get(pi, 0), self.visible_rows()
            todo = None
            for it in items[top:top + rows * 2]:
                size = self.plex_size(it)
                if it.get("thumb") and (it["thumb"], size) not in failed \
                        and self.plex_thumb(it, size) is None:
                    todo = (it, size)
                    break
            if not todo:
                time.sleep(0.5)
                continue
            it, (w, h) = todo
            s = scale()
            key = self.poster_key("plex", it, (w, h), s)
            try:
                if it["thumb"].startswith("http") and it.get("at") != FREE_ID:   # a channel logo: as it is, whole
                    req = urllib.request.Request(it["thumb"], headers=UA)
                    with urllib.request.urlopen(req, timeout=10) as r:
                        logo = Image.open(io.BytesIO(r.read())).convert("RGBA")
                    logo = ImageOps.contain(logo, ((w - 4) * s, (h - 4) * s), Image.BILINEAR)
                    im = PlainImage.new("RGB", (w * s, h * s), LINE)
                    im.paste(logo, ((w * s - logo.width) // 2, (h * s - logo.height) // 2), logo)
                else:
                    srv = self.plex.at(it.get("at"))
                    data = srv.call(srv.thumb_url(it["thumb"], w * 2 * s, h * 2 * s),
                                    token=srv.cfg["server_token"], raw=True)
                    im = ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), (w * s, h * s),
                                      Image.BILINEAR)
                im.save(os.path.join(CACHE_DIR, "plex", hashlib.md5(
                    f"{self.plex.cfg.get('server')}{key}".encode()).hexdigest() + ".jpg"))
                self.keep_thumb(key, made_fine(im, s))
                self.dirty = True
            except Exception:
                failed.add((it["thumb"], (w, h)))

    def vod(self, it):
        """The server a video's from: Jellyfin's are played as Plex's are. (Another Plex server on your account: at.)"""
        if (it or {}).get("server") == "jellyfin":
            return self.jellyfin
        return self.plex.at((it or {}).get("at"))

    @staticmethod
    def vod_name(it):
        return "Jellyfin" if (it or {}).get("server") == "jellyfin" else "Plex"

    def play_plex(self, queue, i, start=None):
        it, free = queue[i], queue[i].get("at") == FREE_ID
        self.stop()
        self.queue, self.qi = queue, i
        fresh = start is None
        if fresh:
            near_end = it["dur"] and it["off"] > it["dur"] - 30
            start = it["off"] if it["off"] > 10 and not near_end else 0
        if self.active:
            self.render_wait(it["title"], f"Resuming at {clock(start)}" if start else "Getting it from Plex" if free
                             else f"Getting it ready on your {self.vod_name(it)} server", playing=True)
        if free:
            return self.free_start(it, start, fresh)
        self.plex_start(it, start)

    def plex_start(self, it, start):
        session = uuid.uuid4().hex
        url = self.vod(it).stream_url(it["src"], start, session)
        if is_hls(url):
            url = self.ahead_for(url)                  # (with some of it in hand: ahead.py)
        else:
            self.ahead_stop()
        args = self.video_args() + PLEX_CACHE + PLEX_SYNC + ["-volume", str(self.volume)]
        self.kind, self.cur, self.meta, self.paused = "plex", it, {}, False
        self.plex_session, self.plex_base, self.plex_mode = session, start, None
        self.next_vsize = True
        self.plex_last, self.pos, self.retry = start, -1.0, None
        self.next_query = time.monotonic() + 3
        self.next_timeline = time.monotonic() + 5
        self.spawn(args, "ffmpeg://" + url)

    def plex_now(self):
        """Where you are in the Plex video, in seconds from its start."""
        if self.free_busy():                           # (its ads are on: where it goes on from)
            return self.showing.back
        if self.plex_mode is None or self.pos < 0:
            return self.plex_last
        return self.pos if self.plex_mode == "abs" else self.plex_base + self.pos

    def plex_seek(self, delta, absolute=None):
        """Plex seeks restart the stream, so quick presses are added up first."""
        if self.free_busy():                           # (its ads are on: there's no seeking through them)
            return self.free_press("right" if delta > 0 else "left")
        cur = self.plex_pending if self.plex_pending is not None else self.plex_now()
        target = absolute if absolute is not None else cur + delta
        length = self.cur.get("dur") or 0
        target = max(0, min(target, length - 5) if length else target)
        self.plex_pending, self.plex_pending_t = target, time.monotonic() + (FREE_PRESS if self.showing else 0.8)
        self.osd(f"Go to {clock(target)}" + (f" of {clock(length)}" if length else ""), 1500)

    def plex_restart(self, target):
        if self.showing is not None:
            return self.free_restart(target)
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            p.kill()
        threading.Thread(target=self.vod(self.cur).stop_transcode, args=(self.plex_session,),
                         daemon=True).start()
        self.plex_start(self.cur, target)

    def plex_finish(self, it, pos, session, done):
        """Tell Plex (or Jellyfin) where you stopped, or that you finished, and end the conversion."""
        if not it:
            return
        it["off"] = 0 if done else pos
        it["watched"] = it.get("watched") or done
        server = self.vod(it)

        def report():
            server.timeline(it["src"], "stopped", pos, it.get("dur"), session=session)
            if done:
                server.scrobble(it["src"])
            server.stop_transcode(session)
        threading.Thread(target=report, daemon=True).start()

    def plex_art(self, img, d, x, mid, it, slot=0):
        """Poster (or episode still) at the start of a Plex (or Jellyfin) row."""
        F = self.fonts
        icon = it.get("icon")
        if icon:
            label = {"deck": "NEXT", "movie": "FILM", "show": "TV", "live": "LIVE", "find": "FIND",
                     "list": "LIST"}.get(icon, icon)
            d.rounded_rectangle((x, mid - 10, x + 40, mid + 10), radius=5, outline=ACCENT, width=1)
            d.text((x + 20, mid), label, font=F["badge"], fill=ACCENT, anchor="mm")
            return x + 52
        w, h = self.plex_size(it)
        y = int(mid - h / 2)
        thumb = self.jf_thumb if it.get("server") == "jellyfin" else self.plex_thumb
        t = thumb(it, (w, h)) if it.get("thumb") else None
        if t is not None:
            img.paste(t, (int(x), y))
        else:
            d.rounded_rectangle((x, y, x + w, y + h), radius=3, fill=LINE)
        return x + max(w, slot) + 12

    def render_plex_signin(self):
        F = self.fonts
        img, d = self.canvas()
        W, H = self.fb.w, self.fb.h
        self.header(img, d)
        mid = (self.HEADER + H - self.FOOTER) / 2
        st = self.status.get(self.tab)
        pin = self.plex.pin
        hints = [("A", "Sign in"), ("L R", "Tabs"), ("B", "Back")]
        if pin:
            d.text((W / 2, mid - 78), "On your phone or computer, go to",
                   font=F["small"], fill=MUTED, anchor="mm")
            d.text((W / 2, mid - 52), "plex.tv/link", font=F["big"], fill=TEXT, anchor="mm")
            code = "  ".join(pin["code"])
            cw = d.textlength(code, font=F["code"]) + 56
            d.rounded_rectangle(((W - cw) / 2, mid - 26, (W + cw) / 2, mid + 50), radius=16, fill=ROW)
            d.text((W / 2, mid + 12), code, font=F["code"], fill=ACCENT, anchor="mm")
            mins = max(int((pin["until"] - time.monotonic()) // 60), 0)
            d.text((W / 2, mid + 78), f"and type this code. Waiting…  (good for {mins} min)",
                   font=F["small"], fill=MUTED, anchor="mm")
            hints = [("L R", "Tabs"), ("B", "Back")]
        else:
            big, small = {
                "code": ("Getting a code", "One moment"),
                "finding": ("Signed in", "Looking for your Plex server"),
                "noserver": ("No Plex server found", "Make sure your server is on, then press A"),
                "offline": ("Can't reach plex.tv", "Check the WiFi, then press A to try again"),
            }.get(st, ("Watch your Plex library", "Press A to sign in with a code"))
            # a simple chevron, Plex-style
            cx, cy = W / 2, mid - 62
            d.polygon([(cx - 14, cy - 26), (cx + 2, cy - 26), (cx + 22, cy), (cx + 2, cy + 26),
                       (cx - 14, cy + 26), (cx + 6, cy)], fill=ACCENT)
            d.text((W / 2, mid + 2), big, font=F["big"], fill=TEXT, anchor="mm")
            d.text((W / 2, mid + 34), small, font=F["small"], fill=MUTED, anchor="mm")
            if st in ("code", "finding"):
                hints = [("L R", "Tabs"), ("B", "Back")]
        self.footer(d, hints)
        self.fb.show(img)
