"""Your Plex Watchlist: where each title on it can be watched from here.

Plex keeps the list for your account (plex.py's watchlist), and says no more of a title than what it is. It may be on
your own Plex server, on another that's on your account, or among Plex's own free films and shows (plexfree.py), and
only they know. So each of them's asked about each title: your own server and Plex's catalogue at the same time, and
then your account's other servers, about what those haven't got. Each is asked on a few connections that are kept open:
a long list is a matter of seconds. One that's off is given up on after a try or two, and keeps no other waiting. What
they say is kept for a while (WANT_FOR), so the list's there at once the next time.

screens/plex.py shows it: the list straight away, and in each title's row where it is, as that's found."""
import collections
import http.client
import threading
import time
import urllib.error

from .plex import FREE_ID

WANT_FOR = 900.0             # seconds what's been found is good for
WANT_LINES = {FREE_ID: 4}    # how many questions each is asked at a time
WANT_LINE = 2                # ...anybody else (a server of yours may well be a small machine too)
WANT_TRIES = 2               # it didn't answer this many times in a row: it isn't asked any more
WANT_PAUSE = 2.0             # seconds to leave off for, when it says it's being asked too much
WANT_BESIDE = 8.0            # seconds the account's other servers have to be found in
WANT_LONGEST = 90.0          # ...and to be asked in, all of them


class Wanted:
    """A title on the list: what Plex says it is, and what's known of where it can be watched."""

    def __init__(self, said):
        self.said, self.guid = said, said.get("guid") or ""
        self.key = str(said.get("ratingKey") or self.guid.rsplit("/", 1)[-1])
        self.found = {}                                # which server -> what it says of it (None: it hasn't got it)
        self.again = set()                             # those that are to be asked again: they have it, and you may
                                                       # have watched some of it since
        self.over = False                              # they've all been asked

    def best(self, order):
        """(Which server it's to be watched from, what that says of it): the first of them that has it, one that this
        can't play (it's locked, or to be paid for) only if there's no other. (None, None): it's nowhere, so far."""
        has = [(who, self.found[who]) for who in order if self.found.get(who)]
        return min(has, key=lambda x: x[1].get("worse", 0), default=(None, None))


class Finder:
    """Who has what. (One for the account: it remembers what it's been told.)"""

    def __init__(self, plex):
        self.plex = plex
        self.known = {}                                # (which server, a title's key) -> (when, what it said of it)
        self.lost = set()                              # those that didn't answer, last time they were asked
        self.order = [None, FREE_ID]                   # those that have been asked, the best to watch from first

    def forget(self):
        self.known.clear()

    def recall(self, titles):
        """What's known of them already."""
        now = time.monotonic()
        for t in titles:
            for who in self.order:
                when, said = self.known.get((who, t.key), (None, None))
                if when is not None and now - when < WANT_FOR:
                    t.found[who] = said
                    if said and who != FREE_ID:
                        t.again.add(who)
            t.over = not t.again and all(who in t.found for who in self.order)

    def find(self, titles, told):
        """(A thread's work.) Each title looked for; told(it) every time there's something new to say of it, and once
        it's been looked for everywhere."""
        account = self.plex.cfg.get("token")
        self.lost = set()
        self.ask([None, FREE_ID], [t for t in titles if not t.over], told)
        left = [t for t in titles if not t.over and (
            t.again - {None} or (t.best(self.order)[1] or {"worse": 9}).get("worse"))]
        others = self.plex.others(WANT_BESIDE) if left else self.order[1:-1]
        self.order = [None] + others + [FREE_ID]
        self.ask(others, left, told)
        if self.plex.cfg.get("token") != account:      # (signed out, meanwhile)
            self.forget()
            return
        for t in titles:
            if not t.over:
                t.over = True
                told(t)

    def ask(self, servers, titles, told):
        """Each of some servers asked about each of these titles, on lines of its own."""
        threads = []
        for who in servers:
            todo = [t for t in titles if who not in t.found or who in t.again]
            if not todo or (who is None and not self.plex.ready):
                continue
            state = {"todo": collections.deque(todo), "misses": 0}
            for _ in range(min(WANT_LINES.get(who, WANT_LINE), len(todo))):
                threads.append(threading.Thread(target=self.line, args=(who, state, told), daemon=True))
        for t in threads:
            t.start()
        until = time.monotonic() + WANT_LONGEST
        for t in threads:
            t.join(max(0.0, until - time.monotonic()))

    def line(self, who, state, told):
        """(A thread.) One line to a server: one title after another, till there are no more."""
        srv = self.plex.on_line(who)
        try:
            while state["misses"] < WANT_TRIES:
                try:
                    title = state["todo"].popleft()
                except IndexError:
                    return
                try:
                    said = self.look(srv, who, title)
                except (OSError, ValueError, http.client.HTTPException) as ex:
                    code = ex.code if isinstance(ex, urllib.error.HTTPError) else 0
                    if code in (400, 404, 410):
                        said = None                    # (it doesn't know what's being asked: it hasn't got it, then)
                    else:
                        if code == 429:                # (too much at a time, for its liking)
                            time.sleep(WANT_PAUSE)
                        state["todo"].append(title)    # (once more, unless it's given up on)
                        state["misses"] += 1
                        if state["misses"] >= WANT_TRIES and who not in self.lost:
                            self.lost.add(who)
                            print(f"plex: {srv.server_name} couldn't be asked about your Watchlist "
                                  f"({type(ex).__name__})", flush=True)
                        continue
                state["misses"] = 0
                title.found[who] = said
                title.again.discard(who)
                self.known[who, title.key] = time.monotonic(), said
                if said:
                    told(title)
        except Exception as ex:                        # (nothing here's meant to come to this)
            print(f"plex: a line to a server stopped ({ex!r})", flush=True)
        finally:
            srv.line.close()

    @staticmethod
    def look(srv, who, title):
        """What a server says of a title: None, it hasn't got it."""
        if who != FREE_ID:
            return srv.find_on_server(title.guid) if title.guid else None
        said = srv.find(title.key)
        if said:
            worse = 2 if said.get("paid") else 1 if srv.locked(said) else 0
            said = dict(said, worse=worse)
        return said
