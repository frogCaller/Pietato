"""One of Plex's free films, playing (pitato/plexfree.py has what Plex says of it, plexads.py its ads).

A on one: the curtain's up while the film's found, and the ads that come before it. They play, one after another, and
then the film, from where you left it (here, or in one of Plex's own apps). It's played as any Plex video is
(screens/plex.py, and media.py's tick), but that its stream's Plex's own, threaded through here (reel.py) for as long
as you're watching: so on or back in it, and after a break, it's begun again at once. As a break comes, the film's
player stops, the break's ads play, and the film goes on from there. Seek past some breaks, and the last of them plays,
as in Plex's apps; an ad itself can't be sought through. Ads that can't be had, or don't come in time, are passed over:
the film's what you're here for."""
import os
import subprocess
import threading
import time

from ..config import CACHE_DIR
from ..library import VOLUME_STEP
from ..plex import PLEX_CACHE, PLEX_SYNC
from ..plexads import AD_LONGEST, QUARTERS
from ..plexfree import FreeNo
from ..reel import Reel
from ..screen import video_target
from ..tv import hls_lenient, is_hls
from ..util import clock

FREE_FOUND = 60.0         # seconds a film may take to be found, with its first ads
FREE_FIRST = 30.0         # a film begun this near its beginning (seconds): from its beginning
FREE_PRESS = 0.5          # ◀ ▶: another press this soon after the last (seconds) is added to it, and then the film goes
FREE_LOOK = 0.3           # ...there. It's got ready for this long before that, as soon as you seem to have stopped
AD_CACHE = ["-cache", "4096", "-cache-min", "10"]
AD_AHEAD = 25.0           # a break's ads are asked for this long before it comes
AD_LATE = 8.0             # ...and waited for this long after it has (the film plays on), and then there are none
AD_MET = 4.0              # a break the film's this little past when that's seen: played up to, and not sought past
AD_BEGIN = 20.0           # an ad that hasn't begun by now, or that has stood still this long: on to the next
WORDS_FILE = os.path.join("plex", "words.srt")      # the film's subtitles, in CACHE_DIR


class InHand:
    """(In the player's place while there's nothing to play yet: the screen's the video's already, and B stops it.)"""

    def __init__(self):
        self.stdin, self.over = self, False

    def poll(self):
        return 0 if self.over else None

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.over = True

    def write(self, words):
        return len(words)

    def flush(self):
        pass


class Showing:
    """A free film that's on: what Plex says of it, and where it's got to."""

    def __init__(self, it, films, start, fresh):
        self.it, self.films = it, films
        self.what = "episode" if it.get("ptype") == "episode" else "movie"
        self.part = "finding"                          # then "ads", and "film", and "ads" again as a break comes
        self.back, self.fresh = start, fresh           # where the film goes on from, while it isn't what's playing (and
        self.film, self.why, self.page = None, None, None  # whether that's where you'd got to, not a place you chose)
        self.reel, self.unwound = None, False          # it, threaded through here (reel.py); it wouldn't play that way
        self.found, self.over = threading.Event(), False   # it's been found (or why it can't be); it's been stopped
        self.words = []                                # what the player's told of its subtitles
        self.shape = None                              # the film's own shape, while ads are on
        self.brk, self.ads, self.ad, self.of = None, [], None, 0   # the break that's on, its ads to come, this one, and
        self.begun, self.at, self.moved = False, -1.0, 0.0     # how many it had; this one's begun; where it is, and
                                                               # when it last got any further

    def left(self, pos):
        """The ads that are on, in words: which this is, and how soon the film's back."""
        secs = sum(a.secs for a in self.ads) + max(0.0, self.ad.secs - max(pos, 0.0))
        return f"Ad {self.of - len(self.ads)} of {self.of}" + (f". Back in {clock(secs)}" if secs >= 1 else "")


class FreeFilmScreen:
    """One of Plex's free films, playing: its ads, and the film between them."""
    showing = None                                     # the free film that's on (Showing). None: it's something else

    # -- finding it --------------------------------------------------------------------------------------------------
    def free_start(self, it, start, fresh=False):
        """plex_start, for one of these: found first, on a thread, with the curtain up. fresh: start's where you'd got
        to in it when it was listed (Plex says again how far that is by now)."""
        show = self.showing
        if show is not None and show.it is it and show.film is not None:
            return self.free_film(show, start)
        show = self.showing = Showing(it, self.vod(it), start, fresh)
        self.ahead_stop()
        self.kind, self.cur, self.meta, self.paused = "plex", it, {}, False
        self.plex_session, self.plex_base, self.plex_mode, self.plex_last = None, start, None, start
        self.pos, self.retry, self.next_vsize = -1.0, None, False
        self.proc, self.started = InHand(), time.monotonic()
        show.moved = self.started
        threading.Thread(target=self.free_find, args=(show,), daemon=True).start()

    def free_find(self, show):
        """(A thread.) The film, and the ads before it."""
        lines = video_target()[2]
        try:
            film = show.films.film(show.it["src"], lines, self.free_screen())
            if show.fresh and film.at is not None:     # (watched since, on another screen)
                over = film.secs and film.at > film.secs - 30
                show.back = film.at if film.at > 10 and not over else 0
            reel = self.free_reel(show, film)          # (on its way already, while its ads are found, and as they play)
            if reel is not None:
                reel.wind(self.free_from(show.back))
            if film.words and not show.over:
                path = os.path.join(CACHE_DIR, WORDS_FILE)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as f:
                    f.write(film.words)
                show.words = ["-sub", path, "-utf8"]
            first = next((b for b in film.breaks if b.at <= 0), None)
            if first is not None and not show.over:
                first.find(self.free_heads(show), lines)
            show.film = film
            print(f"plex: a free film found: {len(film.breaks)} ad breaks, {len(first.ads) if first else 0} ads first, "
                  f"from {clock(show.back)}", flush=True)
        except FreeNo as no:
            show.why, show.page = str(no), no.page
            print(f"plex: a free film that can't be played here: {no}", flush=True)
        except Exception as ex:
            print(f"plex: a free film that couldn't be had ({ex!r})", flush=True)
            show.why = "Couldn't get that one from Plex"
        show.found.set()
        self.wake()

    @staticmethod
    def free_heads(show):
        return show.films.headers(show.films.cfg["token"])

    def free_cant(self, show):
        """It can't be played here: why; or, where it's only for Plex's own player and there's a web browser here for
        that, there."""
        self.free_over()
        self.proc = self.kind = self.cur = None
        self.view, self.dirty = "list", True
        if show.page and self.chromium_here():
            self.toast("Only Plex's own player can play this one: here it is, in Chromium", 6)
            self.chromium_open(show.page)
        else:
            self.toast(show.why or "Plex didn't answer. Try it again", 6)

    def free_over(self):
        """It's been stopped, or it's finished."""
        show, self.showing = self.showing, None
        if show is not None:
            show.over = True
            if show.reel is not None:
                show.reel.close()

    def free_finding(self):
        """It's still being found: there's nothing to tell Plex of it yet."""
        return self.showing is not None and self.showing.part == "finding"

    def free_busy(self):
        """Something else is on in the film's place: its ads, or the curtain."""
        return self.showing is not None and self.showing.part != "film"

    # -- the main loop -----------------------------------------------------------------------------------------------
    def free_tick(self, now):
        """(Every loop, while one's on.) False: it's the film itself, seen to as any Plex video is."""
        show = self.showing
        if show.part == "film":
            return self.free_watch(show, now)
        if show.part == "ads":
            if self.proc.poll() is None:
                self.free_ad_tick(show, now)
            else:
                self.free_ad_over(show)
        elif show.found.is_set() or now - show.moved > FREE_FOUND:
            if show.film is None:
                self.free_cant(show)
            else:
                self.free_begin(show)
        return True

    def free_begin(self, show):
        """Found: the ads before it, if there are any, and the film."""
        film = show.film
        show.it["dur"] = show.it.get("dur") or film.secs
        first = next((b for b in film.breaks if b.at <= 0 and b.ads), None)
        for b in film.breaks:                          # (those you've passed already, on your way to where you were)
            b.done = b.at <= show.back
        if first is not None:
            self.free_break(show, first, show.back)
        else:
            self.free_film(show, show.back)

    def free_watch(self, show, now):
        """The film's on: is there a break coming? True: it's come, and its ads are on."""
        if self.plex_mode is None and self.pos >= 0:   # (where its stream says it is, or how far that is from where
            if self.ahead is None and show.reel is not None:   # it began, for one that counts from there)
                self.plex_base, self.plex_mode = show.reel.base(self.pos), "rel"
            else:
                if self.ahead is not None and self.ahead.begun_at:
                    self.plex_base = self.ahead.begun_at
                self.plex_mode = "abs" if self.plex_base > FREE_FIRST and self.pos > FREE_FIRST / 2 else "rel"
        if self.plex_pending is not None and show.reel is not None and now >= self.plex_pending_t - FREE_LOOK:
            show.reel.wind(self.free_from(self.plex_pending), self.plex_now())
        if self.plex_mode is None or self.paused or self.plex_pending is not None or self.proc.poll() is not None:
            return False
        at = self.plex_now()
        coming = next((b for b in show.film.breaks if not b.done), None)
        if coming is None or at < coming.at - AD_AHEAD:
            return False
        if at < coming.at:
            coming.look(self.free_heads(show), video_target()[2])
            if at > coming.at - 6:                     # (asked more often where it is, not to run on past it)
                self.next_query = min(self.next_query, now + 0.5)
            return False
        due = [b for b in show.film.breaks if not b.done and b.at <= at]
        for b in due[:-1]:
            b.done = True
        brk = due[-1]
        brk.look(self.free_heads(show), video_target()[2])
        if brk.due is None:
            brk.due, brk.met = now, at - brk.at < AD_MET
        if not brk.found.is_set() and now - brk.due < AD_LATE:
            return False
        brk.done = True
        if not brk.ads:
            return False
        self.free_break(show, brk, brk.at if brk.met else at)
        return True

    # -- the film ----------------------------------------------------------------------------------------------------
    @staticmethod
    def free_from(at):
        """Where the film's begun for a place in it: near the beginning, that."""
        return at if at > FREE_FIRST else 0

    def free_screen(self):
        """The screen, for the version of a film that suits it (plexfree.py's one_version)."""
        return (*self.screen_dims(), self.setting("screen") == "Fit")

    def free_reel(self, show, film):
        """The film threaded through here, in the version that suits the screen as it is now: the one there is, or
        another. None: it isn't to be (it wouldn't play that way; or PITATO_AHEAD=0 says not to: the tests look at
        what a player's given)."""
        if show.unwound or os.environ.get("PITATO_AHEAD") == "0":
            return None
        show.films.suit(film, video_target()[2], self.free_screen())
        old = show.reel
        if old is None or old.first != film.first or old.broken:
            reel = Reel(film.link, film.first)
            show.reel = reel if reel.start() else None
            if old is not None:
                old.close()
            if show.over and show.reel is not None:    # (stopped, meanwhile)
                show.reel.close()
        return show.reel

    def free_film(self, show, at, past=None):
        """The film, from at on (seconds). past: where it was, if you've gone on or back in it."""
        at = self.free_from(at)
        film, show.part, show.back = show.film, "film", at
        reel = self.free_reel(show, film)
        if reel is not None:
            self.ahead_stop()
            link = reel.play(at, past)
        else:
            link = self.ahead_for(film.link, film.first, at)
        args = self.video_args() + PLEX_CACHE + PLEX_SYNC + hls_lenient() + show.words
        args += ["-volume", str(self.volume)]
        if at and link == film.link:                   # (not through here at all: its player's to find the place)
            args += ["-ss", str(int(at))]
        self.kind, self.cur, self.meta, self.paused = "plex", show.it, {}, False
        self.plex_base, self.plex_mode, self.next_vsize = at, None, True
        self.plex_last, self.pos, self.retry = at, -1.0, None
        now = time.monotonic()
        self.next_query, self.next_timeline = now + 1, now + 5
        self.spawn(args, "ffmpeg://" + link)

    def free_restart(self, target):
        """plex_restart, for one of these: what's on, begun again (at another place, or for another size of picture)."""
        show = self.showing
        if show.part == "finding":
            return
        was = self.plex_now()
        self.free_drop()
        if show.part == "film":
            return self.free_film(show, target, was if target != was else None)
        show.ads.insert(0, show.ad)
        self.free_ad(show)

    def reel_gave_up(self):
        """The film's player stopped as soon as it started, before it had shown a thing: True if it's to be played again
        another way, as a stream that isn't threaded through here (ahead_for), from now on."""
        show = self.showing
        if show is None or show.part != "film" or show.reel is None or show.unwound or self.pos >= 0:
            return False
        reel, show.reel, show.unwound = show.reel, None, True
        reel.close()
        print("plex: a free film that wouldn't play from its reel: played as other streams are", flush=True)
        return True

    def free_drop(self):
        """Its player stopped, for the next to begin: and gone, so the sound's the next one's to have."""
        p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            p.kill()
            try:
                p.wait(0.5)
            except subprocess.TimeoutExpired:
                pass

    # -- its ads -----------------------------------------------------------------------------------------------------
    def free_break(self, show, brk, back):
        """A break: its ads, and then the film from back on."""
        before = show.part == "finding"
        self.free_drop()
        self.ahead_stop()
        if show.reel is not None:                      # (ready to go on, by the time they're over)
            show.reel.wind(self.free_from(back))
            show.reel.rest()
        if not before:                                 # (the place kept, should you stop here)
            show.shape = self.vsize
            threading.Thread(target=show.films.timeline, daemon=True,
                             args=(show.it["src"], "paused", back, show.it.get("dur"))).start()
        show.part, show.back, show.brk, show.ads, show.of = "ads", back, brk, list(brk.ads), len(brk.ads)
        print(f"plex: {show.of} ads at {clock(brk.at)}, then the film from {clock(back)}", flush=True)
        brk.tell("breakstart")
        self.render_wait(show.it["title"], f"Ads first, then your {show.what}" if before else
                         f"Ads, then your {show.what} goes on", playing=True)
        self.free_ad(show)

    def free_ad(self, show):
        """The next ad."""
        ad = show.ad = show.ads.pop(0)
        now = time.monotonic()
        show.begun, show.at, show.moved = False, -1.0, now
        self.vsize, self.next_vsize = None, True       # (its shape's its own)
        self.kind, self.cur, self.meta, self.paused = "plex", show.it, {}, False
        self.pos, self.retry, self.next_query = -1.0, None, now + 1
        args = self.video_args() + AD_CACHE + PLEX_SYNC + (hls_lenient() if is_hls(ad.link) else [])
        self.spawn(args + ["-volume", str(self.volume)], "ffmpeg://" + ad.link)

    def free_ad_tick(self, show, now):
        """An ad's on: those who are told how far it's got, told; one that's stuck let go."""
        ad, at = show.ad, self.pos
        if at >= 0 and not show.begun:
            show.begun = True
            for what in ("impression", "creativeview", "start"):
                ad.tell(what)
            self.osd(show.left(at), 4000)
        for share, what in QUARTERS if show.begun and ad.secs else ():
            if at >= ad.secs * share:
                ad.tell(what, at)
        if at != show.at or self.paused:
            show.at, show.moved = at, now
        elif now - show.moved > AD_BEGIN:
            self.proc.kill()
        if at > AD_LONGEST:
            self.proc.kill()
        if now >= self.next_query:
            self.next_query = now + 1
            self.cmd("pausing_keep_force get_time_pos")

    def free_ad_over(self, show):
        """An ad's over: the next, or the film."""
        ad, p, self.proc = show.ad, self.proc, None
        if not show.begun:
            self.player_report(p, "an ad")
            ad.tell("error", ERRORCODE=405)            # (it couldn't be shown)
        elif self.pos >= ad.secs * 0.75:
            ad.tell("complete", ad.secs)
        if show.ads:
            return self.free_ad(show)
        show.brk.tell("breakend")
        self.vsize = show.shape
        self.render_wait(show.it["title"], f"Here's your {show.what}", playing=True)
        self.free_film(show, show.back)

    def free_press(self, name):
        """A button while its ads are on, or it's still being found. There's no seeking through them: ◀ ▶ (and X) say
        how soon the film's back."""
        show = self.showing
        if name == "b":
            self.stop()
            self.dirty = True
        elif name in ("up", "down"):
            self.set_volume(VOLUME_STEP if name == "up" else -VOLUME_STEP)
        elif name in ("start", "select"):
            self.skip(1 if name == "start" else -1)
        elif show.part == "finding":
            pass
        elif name == "a":
            self.cmd("pause")
            self.paused = not self.paused
            self.osd(("Paused. " if self.paused else "") + show.left(self.pos), 1500)
        elif name == "y":
            self.next_screen()
        else:
            self.osd(show.left(self.pos), 2500)
