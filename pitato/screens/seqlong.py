"""The Sequencer made longer by your other Pietatos (seqlink.py: what they share). Add a Pietato, under its grid and on
START's card, lists the ones that are on: A on one, and its Sequencer opens by itself with the next sixteen steps of
the same tune (the steps it had the last time it was in it, or a copy of the ones before them). From then on the rows,
their sounds, the key, the scale, the lead, the tempo, and Play and Stop are the same on all of them, whichever it's
changed on, and ▶ past the last step on one's page goes on to the next one's steps: every step can be changed from any
of them (one with no screen, too).

They keep one beat, as Pietatos with this app open do (beatlink.py): each one's player starts each sound at the beat
it's due at by that, so they're heard together. All of them play all of it, or each its own steps (They play, on START's
card); and what one plays through can have a delay of its own, as a TV has: Play earlier makes up for that.

HOME on one that was added: it's out, its own tune's back, and the tune's its steps shorter. HOME on the one that added
them: it's over, for all of them; what's in it stays its Sequencer's, and the others' steps are kept for the next time.
A recording of one's on a row: the others ask for its file, and play it too."""
import http.client
import json
import math
import os
import threading
import time
import urllib.error
import urllib.parse

from .. import beatlink, savesync
from .. import sequencer as SQ
from .. import soundbank as B
from ..config import CACHE_DIR, home_dir
from ..library import LIBRARY, LISTEN_KINDS
from ..seqlink import kept_dumps, kept_loads, Long, LONG_MOST, LONG_PART, LONG_SUM, LONG_V, LONG_WHO, LONG_WORD, matched
from .walkie import WALKIE_OLD

LONG_ASK = 6.0                   # seconds another has to answer
LONG_SAY = 1.0                   # seconds between telling the others all of it
LONG_AGAIN = 0.15                # ...and a change told till it's told once more (the first can get lost on the way)
LONG_WAIT = 12.0                 # seconds one that's just been added waits to hear what there is to play,
LONG_HELLO = 0.25                # ...asking for it this often
LONG_AWAY = 8.0                  # seconds something else can be on the screen (another's ask, say) before it's out
LONG_KEEP = 60.0                 # seconds between keeping it with the settings, while it goes on
LONG_LOST = 30.0                 # seconds without a word from the one whose Sequencer it is before it's over here
LONG_FETCH = (60.0, 10.0)        # seconds a recording has to come, and before it's asked for again
LONG_FILES = (60, 120 << 20)     # the others' recordings kept: how many, how many bytes (the oldest go)
LONG_FOLDER = "sequencer"        # ...in the cache folder
THEIRS = "Theirs/"               # how one of those is named here: this, its sum, and its name
LONG_PICK = "Pick one that's on. It opens by itself and has the next 16 steps."


def seqlong_post(url, body, timeout=LONG_ASK):
    """What another Pietato says to a message about it (a dict), and why not when it doesn't."""
    try:
        got = savesync.post_json(url + "/api/sequencer", body, timeout=timeout)
    except urllib.error.HTTPError as ex:
        ex.close()
        return None, "Needs updating" if ex.code in WALKIE_OLD else "Not answering"
    except (OSError, ValueError, http.client.HTTPException):
        return None, "Not answering"
    return (got, "") if isinstance(got, dict) else (None, "Not answering")


def url_host(url):
    try:
        return urllib.parse.urlsplit(url or "").hostname or ""
    except ValueError:
        return ""


def steps_said(k, dash="–"):
    """One's steps, by its place among them (0: the first): "17–32"."""
    return f"{SQ.STEPS * k + 1}{dash}{SQ.STEPS * (k + 1)}"


class Joined:
    """A Sequencer that goes on across several of yours, as this one's in it."""

    def __init__(self, tune, now, was=None, url=""):
        self.tune = tune               # what they share (seqlink.py's Long)
        self.since = now
        self.was = was                 # where this one was before it was added: (view, tab, which of the app's pages)
        self.urls = {tune.lead: url} if url else {}    # the others' web pages, by their words
        self.hosts = {tune.lead: url_host(url)} if url else {}   # ...the addresses they were last heard from,
        self.heard = {}                # ...and when that was
        self.here = False              # it's been told what there is, and that it's in it
        self.shown = tune.me           # whose steps are on the page
        self.ready = self.mine = tune.me == tune.lead   # its own; and in time with the one whose it is (it's heard
        #                                                 here from then on)
        self.rows_were = []            # its rows' words, as the page has them
        self.sounds = None             # its rows' sounds here, as last worked out
        self.all_at = 0.0              # when the others are told all of it again
        self.again = {}                # what's just been changed here -> when they're told that once more
        self.lost = set()              # the ones that have gone quiet, said already
        self.kept = ([], "all", {})    # what was kept of it the last time (kept_loads)
        self.away = None               # since when something else has been on the screen
        self.getting = {}              # the others' recordings asked for: a sum -> when it's asked for again
        self.fetch_at = 0.0            # ...and when they're next looked for
        self.keep_at = now + LONG_KEEP   # when it's kept with the settings again

    def tell_at(self):
        """Where the others are told things: their addresses (the one whose it is, first: before it's said who's in
        it)."""
        out = {self.hosts.get(who) or host for who, _, host in self.tune.members() if who != self.tune.me}
        if not self.mine:
            out.add(self.hosts.get(self.tune.lead))
        return out - {"", None}


class SeqLongScreen:
    """The Sequencer, several of yours in it."""

    def seq_long(self):
        """The tune it shares with others of yours (a Joined), or None: it's on its own."""
        b = getattr(self, "board", None)
        j = b.long if b is not None else None
        return j if j is not None and j.here else None

    def seq_guest(self):
        """...another's: this one was added to it."""
        j = self.seq_long()
        return j is not None and not j.mine

    def seq_place(self):
        """Whose steps are on the page: (their place, 0 the first's; how many of them there are)."""
        j = self.seq_long()
        return (0, 1) if j is None else (j.tune.place(j.shown) or 0, j.tune.bars())

    # -- your others, to add -------------------------------------------------------------------------------------------
    def seq_pies(self):
        """Your other Pietatos for its card, by name: [(its web page's address, its name, its word if it's in it)];
        after them, the ones in it that haven't said they're there lately."""
        j = self.seq_long()
        inside = {url: who for who, url in j.urls.items() if j.tune.place(who) is not None} if j is not None else {}
        rows = [(url, name, inside.get(url)) for url, name in self.saves_peers()]
        seen = {who for _, _, who in rows}
        if j is not None:
            rows += [(j.urls.get(who, ""), name, who) for who, name, _ in j.tune.members()
                     if who != j.tune.me and who not in seen]
        return rows

    def seq_quiet(self, who, now=None):
        """One in it that isn't answering."""
        j = self.board.long
        return (time.monotonic() if now is None else now) - j.heard.get(who, 0.0) > beatlink.GONE

    def seq_pie_rows(self):
        """...as the card's rows: its steps, once it's in it; what it said, asked and not."""
        b, out = self.board, []
        for url, name, who in self.seq_pies():
            if who is None:
                out.append((url, name, b.asks.get(url)))
            else:
                out.append((url or who, name, b.asks.get(url) or ("Not answering" if self.seq_quiet(who)
                                                                  else steps_said(b.long.tune.place(who)))))
        return out

    def seq_pies_open(self):
        """Add a Pietato: the list of them (with none on: said, and why that could be)."""
        b = self.board
        if self.setting("share") == "Off":
            self.toast("Turn on Settings > Share with other Pietatos first", 5)
        elif not self.seq_pies():
            self.toast("None of your other Pietatos is on", 4)
        else:
            b.asks = {url: why for url, why in b.asks.items() if why == "Asking…"}
            b.card, self.confirm = "pies", (None, 0.0)
            rows = self.seq_pies()
            self.sim_opts = next((k for k, r in enumerate(rows) if r[2] is None), 0)   # (the first that could be)
            self.dirty = True

    def press_seq_pies(self, name, repeat):
        """The list: ▲▼ one of them; A adds it (or shows its steps, once it's in it; one that isn't answering: asks it
        again); Y takes it out (pressed twice); B or START, done."""
        b = self.board
        pies = self.seq_pies()
        if not pies:                                   # (they've all gone since)
            self.seq_card_shut()
            return None
        sel = self.sim_opts % len(pies)
        url, host, who = pies[sel]
        if name in ("up", "down"):
            self.sim_opts = (sel + (1 if name == "down" else -1)) % len(pies)
        elif repeat:
            return None
        elif name == "a":
            if who is not None and not self.seq_quiet(who):
                self.seq_card_shut()
                self.seq_long_show(who)
                b.seq_at = (max(0, b.seq_at[0]), 0)
            elif url:
                self.seq_pie_ask(url, host)
        elif name == "y" and who is not None:
            what = "pie:" + who
            if self.confirm[0] != what or time.monotonic() > self.confirm[1]:
                self.confirm = (what, time.monotonic() + 4)
                self.toast(f"Press Y again to take {host} out", 4)
                self.dirty = True
                return None
            self.seq_long_remove(who)
            self.toast(f"{host} is out", 3)
            if not self.seq_pies():
                self.seq_card_shut()
        elif name in ("b", "start"):
            self.seq_card_shut()
        else:
            return None
        self.confirm = (None, 0.0)
        self.dirty = True
        return None

    def seq_pie_hints(self):
        pies = self.seq_pies()
        _, _, who = pies[self.sim_opts % len(pies)] if pies else ("", "", None)
        if who is None:
            return [("▲▼", "Choose"), ("A", "Add it"), ("B", "Done")]
        return [("▲▼", "Choose"), ("A", "Ask it again" if self.seq_quiet(who) else "Its steps"), ("Y", "Take it out"),
                ("B", "Done")]

    def seq_tell(self, url, msg, then=None):
        """A message to another of yours, on a thread of its own; then: what it said, for the main loop."""
        def go():
            got, why = seqlong_post(url, msg)
            if then is not None:
                self.soon(lambda: then(got, why))
                self.wake()
        if url:
            threading.Thread(target=go, daemon=True, name="sequencer-tell").start()

    def seq_pie_ask(self, url, name):
        """One of them asked in."""
        b = self.board
        me = self.board_me()
        j = b.long or b.long_next
        if b.asks.get(url) == "Asking…":
            return
        if b.link is None or not LONG_WHO.fullmatch(me):
            self.toast("The beat can't be shared just now", 4)
            return
        asked = sum(why == "Asking…" for why in b.asks.values())
        if j is not None and url not in j.urls.values() and j.tune.bars() + asked >= LONG_MOST:
            self.toast(f"That's as many as there can be: {LONG_MOST}", 4)
            return
        if j is None:
            j = b.long_next = Joined(Long(me, me), time.monotonic())
        b.asks[url] = "Asking…"
        self.seq_tell(url, {"kind": "add", "word": j.tune.word, "me": me, "v": LONG_V},
                      lambda got, why: self.seq_pie_said(j, url, name, got, why))

    def seq_pie_said(self, j, url, name, got, why):
        """What it said: it's in (its Sequencer's open there), or why not."""
        b = self.board
        who = got.get("me") if got is not None and got.get("ok") is True else None
        fine = isinstance(who, str) and LONG_WHO.fullmatch(who) and who != j.tune.me
        if j is not b.long and j is not b.long_next:   # (it's over, meanwhile)
            if fine:
                self.seq_tell(url, {"kind": "out", "word": j.tune.word})
            return
        b.asks.pop(url, None)
        self.dirty = True
        if fine:
            if j is b.long_next:
                self.seq_long_begin(j)
            self.seq_long_add(who, name, url)
            return
        said = (got or {}).get("error")
        b.asks[url] = why or (said[:60] if isinstance(said, str) and said else "Not answering")
        if b.card != "pies":
            self.toast(f"{name}: {b.asks[url]}", 4)

    # -- this one's own, made longer -----------------------------------------------------------------------------------
    def seq_long_begin(self, j):
        """The first of the others is in: this one's tune is what they share now."""
        b, t = self.board, j.tune
        grid, notes = self.seq_tune()
        sounds = self.seq_sounds()
        key, scale = self.seq_key()
        j.kept = kept_loads(self.setting("seq_parts"))
        had = {rid for rid, _ in j.kept[0]}
        rows = []
        for rid, sid in zip(matched(j.kept[0], sounds[:-1]), sounds):
            if rid is None:                            # (a row that wasn't there the last time)
                rid = t.new_row(had)
                had.add(rid)
            rows.append([rid, *self.seq_named(sid)])
        beat = self.board_beat(time.monotonic())
        for what, v in (("who", [[t.me, self.own_name(), ""]]), ("rows", rows), ("tone", sounds[-1]), ("key", key),
                        ("scale", scale), ("how", j.kept[1]), ("on", t.anchor(beat) if b.seq_on else None)):
            t.put(what, v)
        t.put_tune(t.me, grid, notes)
        b.long, b.long_next, j.here = j, None, True
        j.rows_were = [r[0] for r in rows]
        print("sequencer: other Pietatos in it now", flush=True)

    def seq_long_add(self, who, name, url):
        """One of them's in: with the steps it had the last time, or a copy of the ones before it."""
        b, now = self.board, time.monotonic()
        j = b.long
        t, beat = j.tune, self.board_beat(now)
        playing = (t.at(beat) or (0, 0))[0]
        members, at = t.get("who", []), t.place(who)
        members = [list(m) for m in members]
        if at is None:
            if t.get(LONG_PART + who) is None:
                t.put(LONG_PART + who, j.kept[2].get(who) or t.get(LONG_PART + members[-1][0]))
            members.append([who, name, url_host(url)])
            at = len(members) - 1
        else:
            members[at] = [who, name, url_host(url)]
        j.urls[who], j.hosts[who], j.heard[who] = url, url_host(url), now
        j.lost.discard(who)
        t.put("who", members)
        if t.get("on") is not None:                    # (the bar that's playing is still the same one's)
            t.put("on", t.anchor(beat, playing))
        self.seq_long_say()
        self.seq_long_changed({"who", "on"})
        if b.card != "pies":                           # (its row there says so)
            self.toast(f"{name} has steps {steps_said(at, ' to ')}", 4)

    def seq_long_remove(self, who, tell=True):
        """One of them's out: the tune's its steps shorter (they're kept, for when it's added again). tell: it doesn't
        know."""
        b = self.board
        j = b.long
        t, gone = j.tune, j.tune.place(who)
        if gone is None:
            return
        if tell:
            self.seq_tell(j.urls.get(who), {"kind": "out", "word": t.word})
        members = [m for m in t.get("who", []) if m[0] != who]
        beat = self.board_beat(time.monotonic())
        at = t.at(beat)
        t.put("who", members)
        if at is not None:
            t.put("on", t.anchor(beat, (at[0] - (at[0] > gone)) % len(members)))
        if len(members) < 2:
            self.seq_long_over()
            return
        self.seq_long_say()
        self.seq_long_changed({"who", "on"})

    def seq_long_over(self, tell=True):
        """This one's out of it; its own: that's it, for all of them. Its Sequencer's its own again: the steps, rows and
        sounds they shared, if it was its own; if it was another's, what it had before. tell: the others don't know."""
        b = self.board
        j, b.long, b.asks = b.long, None, {}
        t = j.tune
        if j.mine:
            for who, _, _ in t.members():
                if who != t.me and tell:
                    self.seq_tell(j.urls.get(who), {"kind": "out", "word": t.word})
            self.seq_long_keep(j)
            b.seq, b.seq_on = t.tune(t.me), t.get("on") is not None
        else:
            if tell:
                self.seq_tell(j.urls.get(t.lead), {"kind": "left", "word": t.word, "me": t.me})
            b.seq, b.seq_on = None, False
            if b.card in ("seq", "sounds") and self.board_shown():
                self.seq_card_shut()
        b.seq_rows = None
        self.seq_tune()
        print("sequencer: this Pietato's own again", flush=True)
        self.board_load()
        self.seq_told()
        self.bounce_told()                             # (its drone: in this one's own key)
        self.board_loop_tell()
        self.seq_going()

    def seq_long_quit(self):
        """Leave, on the card of one that was added: out of it, and back to its own on the same page."""
        self.seq_long_over()
        self.toast("Your own again", 3)

    def seq_long_leave(self):
        """HOME, or its page gone some other way."""
        b = getattr(self, "board", None)
        if b is None:
            return
        b.long_next, b.asks = None, {}
        if b.long is not None:
            self.seq_long_over()

    def seq_long_away(self, now):
        """(board_tick's.) Its page isn't on the screen: left (HOME; another app), it's out of it. Something put up over
        it for a moment (another's ask to play a game, say): it's still in it a while."""
        j = self.board.long
        if j is None:
            self.board.long_next = None
            return
        if j.away is None:
            j.away = now
        if self.view in ("home", "list", "now") or not self.active or now - j.away >= LONG_AWAY:
            self.seq_long_leave()

    def seq_long_gone(self, why):
        """(In another's.) It's over here: this one's its own again, and back where it was before it was added."""
        b = self.board
        was, shown = b.long.was, self.board_shown()
        self.seq_long_over(tell=False)
        self.toast(why, 4)
        if not shown or was is None:
            return
        view, tab, page = was
        if view != "list":
            self.go_home()
        elif tab != self.tab:
            self.open_app(tab)
        elif page == "bounce":
            self.bounce_start(time.monotonic())
        elif page == "pads":
            self.seq_leave()
        self.dirty = True

    # -- another's: this one added to it -------------------------------------------------------------------------------
    def web_seqlong(self, cmd):
        """(POST /api/sequencer, from another of yours.) Asked in (add), or it's out, or over (out); to the one whose it
        is, that one's left (left); or asked for a row's recording (sound)."""
        peers = self.saves_peers(str(cmd.get("from") or ""))
        if not peers:
            return {"ok": False, "error": "Not one of your Pietatos"}
        (url, host), kind, word = peers[0], cmd.get("kind"), cmd.get("word")
        if not isinstance(word, str) or not LONG_WORD.fullmatch(word):
            return {"ok": False, "error": "What's that?"}
        if kind == "add":
            return self.seq_long_asked(cmd, url, host)
        b = getattr(self, "board", None)
        j = b.long if b is not None else None
        if j is None or j.tune.word != word:
            return {"ok": False, "error": "It isn't in that one"}
        if kind == "out" and not j.mine:
            self.seq_long_gone(f"Out of {j.tune.name(j.tune.lead) or host}'s Sequencer")
        elif kind == "left" and j.mine and j.tune.place(cmd.get("me")) is not None:
            name = j.tune.name(cmd["me"])
            self.seq_long_remove(cmd["me"], tell=False)
            self.toast(f"{name} left", 3)
        elif kind == "sound":
            path = self.seq_file_of(cmd.get("sum"))
            if path is None:
                return {"ok": False, "error": "No such sound"}
            return {"ok": True, "key": self.handoff_keys().issue(path, LONG_FETCH[0] * 2)}
        return {"ok": True}

    def seq_long_busy(self):
        """Why this one can't be added to another's now, or None."""
        b = getattr(self, "board", None)
        why = self.party_busy()
        if why:
            return why
        if self.party_on():
            return "It's in a party"
        if self.rotten_on():
            return "It's in a game of Rotten"
        if b is not None and b.long is not None:
            j = b.long
            return "It has others in its own" if j.mine else f"It's in {j.tune.name(j.tune.lead) or 'another'}'s"
        if b is not None and b.rec is not None:
            return "It's recording a sound"
        if self.prog is not None or self.chromium_shown() or self.view not in ("home", "list", "now", "bored"):
            return "It's busy"
        return None

    def seq_long_asked(self, cmd, url, host):
        """Another of yours adds this one: its Sequencer's opened here (what's playing stops: this plays now), and what
        there is to play comes with the beat."""
        word, lead, now = cmd["word"], cmd.get("me"), time.monotonic()
        b, me = getattr(self, "board", None), self.board_me()
        if cmd.get("v") != LONG_V:
            return {"ok": False, "error": "Needs updating"}
        if not isinstance(lead, str) or not LONG_WHO.fullmatch(lead) or lead == me or not LONG_WHO.fullmatch(me):
            return {"ok": False, "error": "What's that?"}
        was = None
        if b is not None and b.long is not None and not b.long.mine and b.long.tune.lead == lead:
            if b.long.tune.word == word:
                return {"ok": True, "me": me}          # (in it already: it hadn't been heard from for a while)
            was = b.long.was                           # (that one's started again since: its old one's over)
            self.seq_long_over(tell=False)
        why = self.seq_long_busy()
        if why:
            return {"ok": False, "error": why}
        if self.attract_on():
            self.attract_stop()
        was = was or (self.view, self.tab, self.board_mode() if b is not None else "seq")
        if self.proc is not None and self.kind in LISTEN_KINDS:
            self.stop()
            self.resume_later = None                   # (for good: it doesn't come back over this)
        if self.sim_opts is not None:
            self.sim_close()
        if not self.board_shown():
            self.open_app(next(k for k, tab in enumerate(LIBRARY) if tab.get("sim") == "sound"))
        b = self.board_open()
        if b.take is not None:
            self.board_commit()
        b.placing = b.note_pad = None
        self.seq_start(now)
        self.seq_play(False)                           # (its own tune: kept, and stopped)
        b.long_next, b.asks = None, {}
        b.long = Joined(Long(me, lead, word), now, was, url)
        self.stir()
        self.toast(f"In {host}'s Sequencer now", 4)
        print(f"sequencer: added to {host}'s", flush=True)
        self.dirty = True
        return {"ok": True, "me": me}

    # -- what goes between them ----------------------------------------------------------------------------------------
    def seq_long_say(self, keys=None):
        """The others told what's changed here (keys), at once, and once more in a moment; or all of it (None)."""
        b, now = self.board, time.monotonic()
        j, link = b.long, b.link
        if j is None or link is None:
            return
        if keys is None:
            j.all_at, j.again = now + LONG_SAY, {}
        else:
            j.again.update(dict.fromkeys(keys, now + LONG_AGAIN))
        self.seq_long_send(j, link, keys)

    @staticmethod
    def seq_long_send(j, link, keys):
        at = j.tell_at()
        for said in j.tune.says(keys):
            link.tell(at, said)

    def seq_long_put(self, what):
        """Something of it changed here ({key: value}): the others told. False: it was that already."""
        j = self.board.long
        keys = [k for k, v in what.items() if j.tune.put(k, v)]
        if keys:
            self.seq_long_say(keys)
        return bool(keys)

    def seq_long_tick(self, now):
        """(board_link's, each look.) What the others have said, taken; what's changed here told again, and all of it
        every second; and who's still there."""
        b = self.board
        j, link = b.long, b.link
        if j is None:
            if link is not None and link.mail:
                link.mail.clear()
            return
        t, changed = j.tune, set()
        j.away = None
        if link is None:
            if self.setting("share") == "Off":         # (turned off meanwhile: no others, then)
                self.seq_long_over() if j.mine else self.seq_long_gone("Sharing with your other Pietatos is off")
            return
        while link.mail:
            addr, m = link.mail.popleft()
            who = m.get("me")
            if m.get("long") == t.word and isinstance(who, str) and who != t.me:
                j.heard[who], j.hosts[who] = now, addr
                changed |= t.take(m.get("s"))
                if m.get("new") is True and j.here:    # (one just added: told it all now, not in a while)
                    j.all_at = 0.0
        if changed:
            self.seq_long_changed(changed)
        lead = t.name(t.lead) or "The other Pietato"
        if not j.mine and t.place(t.me) is None:
            if t.get("who") is not None:               # (taken out, or it's over, and the word of that got lost)
                self.seq_long_gone(f"Out of {lead}'s Sequencer")
            elif now - j.since > LONG_WAIT:
                self.seq_long_gone("The other Pietato isn't answering")
            elif now >= j.all_at:
                j.all_at = now + LONG_HELLO
                link.tell(j.tell_at(), {"long": t.word, "me": t.me, "s": {}, "new": True})
            return
        if not j.ready and link.in_step(j.hosts.get(t.lead), self.board_clock()):
            j.ready = True                             # (in time with it: heard from now on)
            self.board_loop_tell()
        due = [k for k, at in j.again.items() if now >= at]
        if now >= j.all_at:
            self.seq_long_say()
        elif due:
            for k in due:
                del j.again[k]
            self.seq_long_send(j, link, due)
        if not j.mine and now - j.heard.get(t.lead, j.since) > LONG_LOST:
            self.seq_long_gone(f"{lead} isn't answering")
            return
        if j.mine:
            for who, name, _ in t.members():
                if who == t.me or self.seq_quiet(who, now) == (who in j.lost):
                    continue
                if who in j.lost:
                    j.lost.discard(who)
                else:                                  # (its steps play on, on the others)
                    j.lost.add(who)
                    self.toast(f"{name} isn't answering", 4)
                self.dirty = True
            if now >= j.keep_at:
                j.keep_at = now + LONG_KEEP
                self.seq_long_keep(j)
        self.seq_long_fetch(now)

    def seq_long_changed(self, changed):
        """Something of it's changed (on another of them; or who's in it, here): the page, and what's heard."""
        b = self.board
        j = b.long
        t = j.tune
        if t.place(t.me) is None:
            return                                     # (seq_long_tick's: it's out, or hasn't been told all of it)
        if not j.here:                                 # (told now what there is: from its own tune to theirs)
            j.here, b.seq_at, changed = True, (0, 0), set(t.keys)
            j.rows_were = [rid for rid, _, _ in t.rows()]
        if t.place(j.shown) is None:                   # (the one whose steps were on the page is out)
            j.shown = t.me
            changed = changed | {LONG_PART + t.me}
        if "rows" in changed:
            j.fetch_at = 0.0                           # (one of theirs, maybe: asked for now)
            self.seq_long_rows(j)
        if changed & {"rows", LONG_PART + j.shown}:
            b.seq = t.tune(j.shown)
        b.seq_on = t.get("on") is not None
        if changed & {"rows", "tone"}:
            self.board_load()
            self.seq_told()
        if "key" in changed:
            self.bounce_told()                         # (Bounce's drone, if that's up: in the key they have)
        self.board_loop_tell()
        self.seq_going()

    def seq_long_rows(self, j):
        """Its rows are others now: the cell ◀▶▲▼ are on, and the row a sound's being picked or recorded for, go with
        their rows; one whose row's gone: the one in its place (a sound: for a new row)."""
        b, was = self.board, j.rows_were
        now = j.rows_were = [rid for rid, _, _ in j.tune.rows()]

        def at(r):
            if r is None or r < 0 or r > len(was):
                return r
            return len(now) if r == len(was) else now.index(was[r]) if was[r] in now else None
        r, c = b.seq_at
        b.seq_at = (at(r) if at(r) is not None else min(r, len(now)), c)
        b.seq_for = at(b.seq_for)
        if b.rec is not None and b.rec.get("row") is not None:
            b.rec["row"] = at(b.rec["row"])

    def seq_long_show(self, who):
        """Another's steps on the page (or its own again)."""
        b = self.board
        j = self.seq_long()
        if j is None or j.tune.place(who) is None or who == j.shown:
            return
        j.shown = who
        b.seq = j.tune.tune(who)
        self.seq_going()

    def seq_long_on(self, way):
        """◀▶ past the end of the steps on the page: the next one's steps, or the ones before. False: it's on its
        own."""
        j = self.seq_long()
        if j is None or j.tune.bars() < 2:
            return False
        k, n = self.seq_place()
        self.seq_long_show(j.tune.members()[(k + way) % n][0])
        return True

    def seq_long_keep(self, j):
        """(The one whose it is.) Its own steps, the rows, their sounds, the key and the scale kept as its Sequencer's
        own, and the others' steps for the next time."""
        t = j.tune
        key, scale = t.get("key"), t.get("scale")
        for what, v in (("seq_tune", SQ.dumps(*t.tune(t.me))), ("seq_sounds", "|".join(self.seq_long_sounds(j))),
                        ("bounce_key", key), ("bounce_scale", scale),
                        ("seq_parts", kept_dumps(t, self.seq_long_sounds(j), j.kept[2]))):
            if v is not None and self.setting(what) != v:
                self.set_setting(what, v)

    # -- its rows' sounds ----------------------------------------------------------------------------------------------
    def seq_long_sounds(self, j):
        """Each row's sound, as this one's player knows it, the lead's last. (Worked out again as they change.)"""
        b, t = self.board, j.tune
        sig = (t.keys.get("rows", ())[:2], t.keys.get("tone", ())[:2])
        if j.sounds is not None and j.sounds[0] == sig and j.sounds[1] is b.seen:
            return list(j.sounds[2])
        yours = {name for name, _, _ in b.seen[0]} if b.seen is not None else set()
        starters, out = self.board_pack(), []
        for r, (_, sid, own) in enumerate(t.rows()):
            if own is not None:
                out.append(sid if own[0] == t.me and sid in yours else f"{THEIRS}{own[2]}/{sid}")
            else:                                      # (one only a newer Pietato has, say: what a row starts with)
                out.append(sid if sid in starters else SQ.DRUMS[r] if r < len(SQ.DRUMS) else SQ.MORE_SOUND)
        out.append(t.get("tone", SQ.LEAD))
        j.sounds = (sig, b.seen, out)
        return list(out)

    def seq_theirs(self, sid):
        """Where another's recording is kept here ("Theirs/", its sum and its name), or None: it isn't one, or it hasn't
        come."""
        parts = sid.split("/", 2)
        if len(parts) != 3 or parts[0] + "/" != THEIRS or not LONG_SUM.fullmatch(parts[1]):
            return None
        path = os.path.join(CACHE_DIR, LONG_FOLDER, parts[1] + os.path.splitext(parts[2])[1].lower())
        return path if os.path.isfile(path) else None

    def seq_named(self, sid):
        """A sound as the others are told of it: [its name, whose it is, its size and its sum: or None, for one of the
        starter pack's]."""
        if B.is_starter(sid):
            return [sid, None]
        name = sid.rsplit("/", 1)[-1]
        path = self.seq_theirs(sid) or B.path_of(sid, os.path.join(home_dir(), B.FOLDER))
        try:
            st = os.stat(path)
            key = (path, st.st_mtime_ns, st.st_size)
            sums = self.board.sums
            if key not in sums:
                sums[key] = savesync.file_sum(path)
            return [name, [self.board_me(), st.st_size, sums[key]]]
        except (OSError, TypeError) as ex:
            print(f"sequencer: {name} can't be read ({ex})", flush=True)
            return [SQ.MORE_SOUND, None]

    def seq_long_files(self):
        """(board_look's: your Soundboard folder has changed.) A recording of this one's on a row, recorded over: the
        others have it as it is now; gone: the row has what it starts with."""
        j = self.seq_long()
        if j is None:
            return
        rows = []
        for r, (rid, sid, own) in enumerate(j.tune.rows()):
            if own is not None and own[0] == j.tune.me and self.seq_theirs(f"{THEIRS}{own[2]}/{sid}") is None:
                there = B.path_of(sid, os.path.join(home_dir(), B.FOLDER))
                if there is None or not os.path.isfile(there):
                    sid, own = SQ.DRUMS[r] if r < len(SQ.DRUMS) else SQ.MORE_SOUND, None
                else:
                    sid, own = self.seq_named(sid)
            rows.append([rid, sid, own])
        if self.seq_long_put({"rows": rows}):
            self.seq_long_changed({"rows"})

    def seq_long_renamed(self, was, now):
        """A recording of this one's has another name."""
        j = self.seq_long()
        if j is not None and now:
            self.seq_long_put({"rows": [[rid, now if own and own[0] == j.tune.me and sid == was else sid, own]
                                        for rid, sid, own in j.tune.rows()]})

    def seq_file_of(self, summed):
        """The file of a recording on one of its rows, for another of them that asks (summed: its sum), or None."""
        for _, sid, own in self.board.long.tune.rows():
            if own is None or own[2] != summed:
                continue
            path = self.seq_theirs(f"{THEIRS}{summed}/{sid}")
            if path is None and own[0] == self.board_me():
                path = B.path_of(sid, os.path.join(home_dir(), B.FOLDER))
            if path is not None and os.path.isfile(path):
                return path
        return None

    def seq_long_fetch(self, now):
        """The others' recordings that aren't here yet, asked for: of the one whose each is, or of any that has it."""
        j = self.board.long
        if now < j.fetch_at:
            return
        t, j.fetch_at = j.tune, now + 0.5
        for _, sid, own in t.rows():
            if own is None or own[0] == t.me or now < j.getting.get(own[2], 0.0) or self.seq_theirs(
                    f"{THEIRS}{own[2]}/{sid}") is not None:
                continue
            hosts = {who: j.hosts.get(who) or host for who, _, host in t.members() if who != t.me}
            ask = [url for url, _ in self.saves_peers() if url_host(url) in hosts.values()]
            ask.sort(key=lambda url: url_host(url) != hosts.get(own[0]))
            j.getting[own[2]] = math.inf
            threading.Thread(target=self.seq_long_get, args=(j, sid, own, ask), daemon=True,
                             name="sequencer-sound").start()

    def seq_long_get(self, j, sid, own, ask):
        """(A thread of its own.) A recording of another's, brought here: whole, its sum right, or not at all."""
        folder, summed = os.path.join(CACHE_DIR, LONG_FOLDER), own[2]
        dest = os.path.join(folder, summed + os.path.splitext(sid)[1].lower())
        part, ok = f"{dest}.part", False
        for url in ask:
            got, _ = seqlong_post(url, {"kind": "sound", "word": j.tune.word, "sum": summed})
            key = (got or {}).get("key")
            if not isinstance(key, str):
                continue
            try:
                os.makedirs(folder, exist_ok=True)
                ok = savesync.fetch_file(f"{url}/api/handoff/file?token={urllib.parse.quote(key)}", part, own[1],
                                         timeout=LONG_FETCH[0]) and savesync.file_sum(part) == summed
                if ok:
                    os.chmod(part, 0o644)              # (its player reads it, as you)
                    os.replace(part, dest)
                    self.seq_files_tidy(folder, {row[2][2] for row in j.tune.rows() if row[2]})
                    break
            except (OSError, ValueError, http.client.HTTPException) as ex:
                print(f"sequencer: {sid} didn't come from {url} ({ex})", flush=True)
                ok = False
            finally:
                try:
                    os.remove(part)
                except OSError:
                    pass
        self.soon(lambda: self.seq_long_came(j, summed, ok))
        self.wake()

    def seq_long_came(self, j, summed, ok):
        """...it's here: its player has it (or it's asked for again, in a while)."""
        j.getting[summed] = time.monotonic() + LONG_FETCH[1]
        if ok and self.board.long is j:
            self.board_load()
            self.dirty = True

    @staticmethod
    def seq_files_tidy(folder, playing):
        """The oldest of the others' recordings gone, past so many (or so many bytes); not one that's playing (their
        sums)."""
        most, room = LONG_FILES
        try:
            found = [(e.stat().st_mtime, e.stat().st_size, e.path) for e in os.scandir(folder) if e.is_file()]
        except OSError:
            return
        for _, size, path in sorted(found, reverse=True):
            most, room = most - 1, room - size
            if (most < 0 or room < 0) and os.path.splitext(os.path.basename(path))[0] not in playing:
                try:
                    os.remove(path)
                except OSError:
                    pass

    # -- what it's played through, late --------------------------------------------------------------------------------
    def board_late(self):
        """How long after it's played what this one's sound goes through is heard (a TV's own delay), in milliseconds,
        as it was set for that: Play earlier, on its card."""
        try:
            v = json.loads(self.setting("board_late") or "{}").get(self.board.device or "")
            return max(0, min(SQ.LATE_MOST, int(v or 0)))
        except (AttributeError, TypeError, ValueError):
            return 0

    def board_set_late(self, ms):
        """...set: its player starts what's to be heard at a beat so much sooner."""
        try:
            got = json.loads(self.setting("board_late") or "{}")
            got = dict(got)
        except (TypeError, ValueError):
            got = {}
        got[self.board.device or ""] = max(0, min(SQ.LATE_MOST, ms))
        self.set_setting("board_late", json.dumps({d: v for d, v in got.items() if v}))
        self.board_tell(do="late", ms=self.board_late())
