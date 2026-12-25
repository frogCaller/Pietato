"""Playing videos, music and radio, and what's playing now."""
import collections
import os
import random
import re
import shutil
import subprocess
import threading
import time
import urllib.parse

from ..theme import ACCENT, on_dark
from ..ahead import Ahead
from ..asyou import as_you, nice_now
from ..config import home_dir, SCREEN_MODES
from ..util import clock
from ..lengths import probe_length
from ..screen import (aplay_device, bt_output_name, bt_outputs, screen_turn, slow_pi, sound_cards, sound_device,
                      sound_moves, sound_name, sound_place, usb_name)
from ..radio import rb_get
from ..tv import HLS_LENIENT, hls_lenient, hls_pick, hls_turned_down, is_hls, lavf_knows_now
from ..library import (
    AUDIO_PLAYER, LIBRARY, LISTEN_KINDS, LOCAL_CACHE, NET_CACHE, PLAYER_NICE, RADIO_CACHE, resolve,
    SCREEN_KINDS, video_player, video_scale)
from ..plex import PLEX_CACHE
from ..lofi import LofiArt, lofi_scene, SCENES
from ..beatgame import BeatGame, GAME_SAY, STATION_LONG
from ..fine import enlarged


HUSH_RETRY = 60.0     # seconds before trying again if the speaker's silence wouldn't play
MUSIC_BACK_SECS = 2.0  # music a game or a video stopped: back this long after it's over
SOUND_LOOK = 2.0      # seconds between looks at where the sound should go, while something plays
PLAYER_SETTLE_ASK = 0.4   # a player started paused and silent: seconds between telling it to pause, till it has
PLAYER_SETTLE_MAX = 60.0  # ...and how long that goes on (a stream that never starts)
PLAYER_SAID = 12          # lines of what the player said last, for the log when it stops soon after it starts
SIGNED_IN = re.compile(r"((?:X-Plex-Token|ApiKey|api_key)=)[^&\s\"']+", re.I)   # (your sign-in, in a link of Plex's or
                          # Jellyfin's)
GAME_KEYS = ("a", "b", "x", "l", "r", "up", "down", "left", "right")   # Rhythm Survivor's own, on Now playing
LIVE_AGAIN = 3            # a live channel that stops by itself after it's been playing is tuned in again, up to this
LIVE_AGAIN_SECS = 120.0   # ...many times in this long (one that keeps stopping is let go)
AHEAD_NOT_SECS = 600.0    # a stream that wouldn't play with some of it in hand (ahead.py): its others are played as
                          # before for this long


def quiet_child():
    """In a child process, before it starts: a low priority, and gone if this program goes."""
    try:
        os.nice(10)
    except OSError:
        pass
    try:
        import ctypes
        import signal
        ctypes.CDLL(None).prctl(1, signal.SIGTERM)        # PR_SET_PDEATHSIG
    except Exception:
        pass


class PlayerScreen:
    """Playing videos, music and radio, and what's playing now."""
    ahead = None              # the stream that's playing, if it's one in pieces played with some in hand (ahead.py)
    ahead_not = None          # where a stream came from that wouldn't play that way -> till when it's not tried
    ahead_tried = None        # (where from, what) that's being played as before, because it wouldn't that way

    # -- a stream in pieces (a live channel, a Plex video), played with some of it in hand ------------------------
    def ahead_for(self, link, first=None, begin=0.0):
        """The address the player's given for a stream that comes in pieces (HLS), in place of its own: this
        machine's, where the pieces to come are fetched before they're asked for (ahead.py), so a moment's trouble on
        the network isn't seen. Its own, as before, if that didn't work for its like lately (or PITATO_AHEAD=0 says
        not to: the tests look at what a player's given). Nothing's waited for here: the stream's opened as the
        player starts, and one that can't be has its player stop at once (ahead_gave_up, then). first: its first list,
        had already; begin: how far into it to begin (one of Plex's free films: plexfree.py)."""
        self.ahead_stop()
        try:
            host = urllib.parse.urlsplit(link).netloc
        except ValueError:
            return link
        if (not host or os.environ.get("PITATO_AHEAD") == "0"
                or (self.ahead_not or {}).get(host, 0) > time.monotonic()):
            return link
        try:
            ahead = Ahead(link, first=first, begin=begin)
            local = ahead.start()
        except Exception as ex:                        # (never in the way of its playing)
            print(f"player: a stream not played from ahead ({ex!r})", flush=True)
            return link
        if not local:
            ahead.close()
            return link
        self.ahead = ahead
        return local

    def ahead_stop(self):
        ahead, self.ahead = self.ahead, None
        if ahead is not None:
            ahead.close()

    def ahead_gave_up(self):
        """A stream played with some in hand that stopped as soon as it started (it couldn't be opened that way, or
        wouldn't play): True if it's to be played again as before (and its like too, for a while: whatever about it
        doesn't suit, they'll have it too)."""
        ahead = self.ahead
        if ahead is None:
            return False
        self.ahead_stop()
        if self.ahead_not is None:
            self.ahead_not = {}
        host = urllib.parse.urlsplit(ahead.link).netloc
        self.ahead_not[host] = time.monotonic() + AHEAD_NOT_SECS
        self.ahead_tried = (host, self.cur)
        print("player: a stream that wouldn't play from ahead: played as before", flush=True)
        return True

    def ahead_not_it(self):
        """What's stopped as soon as it started was being played as before, because it wouldn't play with some in
        hand: so it wasn't how it was played (the stream's down, or the network was just then), and its like are
        played with some in hand again."""
        tried, self.ahead_tried = self.ahead_tried, None
        if tried and tried[1] is self.cur and self.ahead_not:
            self.ahead_not.pop(tried[0], None)

    # -- the GPi Case's speaker, in the terminal -------------------------------
    def hush_tick(self, now):
        """The GPi Case's speaker makes a noise in the terminal while nothing's driving it (music playing does). So
        there, with nothing playing, it's given silence to play; music, or media mode, takes over from it."""
        want = (self.gpi_case and not self.active and self.game is None
                and not (self.proc and self.proc.poll() is None))
        on = self.hush_proc is not None and self.hush_proc.poll() is None
        if want and not on:
            if self.hush_proc is not None:             # it stopped by itself: not again for a while
                self.hush_proc, self.hush_wait = None, now + HUSH_RETRY
            if now >= self.hush_wait:
                self.hush_start()
        elif on and not want:
            self.hush_stop()

    def hush_start(self):
        if not shutil.which("aplay"):
            return
        cmd = ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "2", "-r", "48000"]
        if "Headphones" in [c for c, _ in sound_cards()]:    # (the case's speaker, whatever Settings > Sound says)
            cmd += ["-D", "default:CARD=Headphones"]
        try:
            with open("/dev/zero", "rb") as zero:
                self.hush_proc = subprocess.Popen(cmd, stdin=zero, stdout=subprocess.DEVNULL,
                                                  stderr=subprocess.DEVNULL, preexec_fn=quiet_child)
        except OSError:
            self.hush_proc = None

    def hush_stop(self):
        p, self.hush_proc = self.hush_proc, None
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                p.kill()

    def probe_loop(self):
        """The lengths of the songs and videos not known yet (the Music and Videos lists show them), found one after
        another while media mode's up, though not while a video or a game has the screen. Each is tried once: a
        file that's gone, or can't be read, isn't tried again and again."""
        tried = set()
        while self.active:
            todo = [it for i, tab in enumerate(LIBRARY) if tab["type"] == "files" for it in self.tab_items(i)
                    if it["src"] not in tried and self.length(it) is None]
            if not todo:
                break
            for k, it in enumerate(todo):
                while self.active and self.proc_owns_screen():
                    time.sleep(1)
                if not self.active:
                    break
                self.probe_left = len(todo) - k
                tried.add(it["src"])
                n = probe_length(it["src"])
                try:
                    mtime = os.path.getmtime(it["src"])
                except OSError:
                    continue                           # (gone meanwhile)
                with self.lock:
                    self.state["dur"][it["key"]] = [mtime, n]
                if self.view == "list" and LIBRARY[self.tab]["type"] == "files":
                    self.dirty = True                  # (only the Music and Videos lists show them)
        self.probe_left = 0
        self.save_state()

    # -- Bluetooth headphones, a USB speaker: the sound goes where they are ------------------------------------
    def sound_tick(self, now):
        """Bluetooth headphones (or a speaker) connected while something plays, or a USB speaker with Settings > Sound
        on Auto: its sound moves to them, and it plays on (and moves when Settings > Sound takes it from the headphones,
        or gives it back). The ones it played through gone: back to the Pi's own, paused, as a phone does (A plays
        on); a game brings up its menu; music in the terminal, where nothing shows it's paused, stops."""
        run, p = self.game, self.proc
        was = self.game_sound if run is not None else self.sound_used if p is not None else None
        if not was or (run is None and self.kind is None):
            return
        ended = run is None and p.poll() is not None
        if now < self.sound_look and not (ended and sound_moves(was[0])):   # (it may have stopped for that)
            return
        self.sound_look = now + SOUND_LOOK
        place = sound_place(self.setting("sound"))
        if place == was or not (sound_moves(place[0]) or sound_moves(was[0]) or self.kind == "airplay"):
            return                                     # (as it was: a TV unplugged, say, changes nothing)
        if was[0] == "bluetooth":
            gone = was[1] not in [dev for dev, _ in bt_outputs()]
            lost = (bt_output_name(was[1]) or "Bluetooth") if gone else ""
        elif was[0] == "web":                          # (Sound here off: back to the Pi, playing on, as it was there)
            gone, lost = False, ""
        else:
            gone = sound_moves(was[0]) and was[0] not in [c for c, _ in sound_cards()]
            lost = usb_name(was[0]) if gone else ""
        to = (bt_output_name(place[1]) or "Bluetooth") if place[0] == "bluetooth" else sound_name(place[0])
        if run is None and getattr(p, "player", None) is not None and hasattr(p.player, "set_device"):
            self.sound_used = place                    # (party mode's player: its sound moves, in step all along)
            p.player.set_device(aplay_device(None, place[0]))
            self.toast(f"{lost} disconnected" if gone else f"Sound through {to}", 4)
            return
        if run is not None:
            self.game_sound = place
            if gone and self.view == "game":
                self.game_menu_open()                  # (it waits for you)
            run.send("sound " + (aplay_device(None, place[0]) or "-"))
            self.toast(f"Paused: {lost} disconnected" if gone and self.view == "gamemenu" else
                       f"{lost} disconnected" if gone else f"Sound through {to}", 4)
            return
        if gone and not self.active:                   # (in the terminal, where it can't show it's paused: stopped)
            self.stop()
            self.resume_later = None
            return
        self.sound_used = place
        say = f"Paused: {lost} disconnected" if gone else f"Sound through {to}"
        self.start_paused = gone or self.paused        # (paused: still paused, through them)
        note = say + (". A plays on" if gone else "")  # (a video's curtain, as it starts again)
        try:
            if self.kind == "plex" and self.cur:
                self.plex_restart(self.plex_now())
            elif self.kind in ("radio", "live"):
                self.play(self.queue, self.qi, start=0, show=False, note=note)
            elif self.queue and 0 <= self.qi < len(self.queue):
                self.play(self.queue, self.qi, start=max(self.pos or 0, 0) + (0 if gone else 3), show=False, note=note)
        finally:
            self.start_paused = False
        if self.kind in SCREEN_KINDS:
            self.screen_note = (say, time.monotonic() + 8)   # (on the picture, once it's up)
        self.toast(say, 4)

    def settle_tick(self, now):
        """A player started paused and silent (muted): mplayer drops what it's told while it fills its cache, so
        it's told again and again to pause ("pausing", which leaves it paused however often it's said) until it
        says it is. Played on meanwhile (A): told its volume and to play, again and again, till it says it plays."""
        if not self.settling:
            return
        p = self.proc
        if p is None or p.poll() is not None or now - self.started > PLAYER_SETTLE_MAX:
            self.settling = False
            return
        said = self.pause_said
        if said and said[0] is p and said[1] == ("no" if self.settle_play else "yes"):
            self.settling = False
            return
        if now >= self.settle_ask:
            self.settle_ask = now + PLAYER_SETTLE_ASK
            if not self.muted:                         # (its volume back: that may not have reached it either)
                self.to_player(f"pausing_keep_force volume {self.volume} 1")
            if self.settle_play:
                self.to_player("get_property pause")       # (a line with no "pausing": it plays)
            else:
                self.to_player("pausing get_time_pos")
                self.to_player("pausing_keep_force get_property pause")

    # -- player --------------------------------------------------------------
    def cmd(self, c):
        """A line for the player. One started paused and silent (muted) may not be listening yet (it drops what it's
        told while it fills its cache): pausing and playing then go as lines that can be said again and again, and
        settle_tick says them till it answers."""
        plays = not c.startswith("pausing")            # (any line without "pausing" before it plays it)
        if self.settling and plays:
            play = c != "pause" or self.paused         # (pause: the other way from how it's shown)
            if play and self.muted:
                self.muted = False
                self.to_player(f"pausing_keep_force volume {self.volume} 1")
            self.settle_play, self.pause_said, self.settle_ask = play, None, time.monotonic() + PLAYER_SETTLE_ASK
            if c == "pause":
                c = "get_property pause" if play else "pausing get_time_pos"
        elif self.muted and plays:                     # (it'll play: its volume back first)
            self.muted = False
            self.to_player(f"pausing_keep_force volume {self.volume} 1")
            if c == "pause":
                c = "get_property pause"
        self.to_player(c)

    def to_player(self, c):
        try:
            self.proc.stdin.write(c + "\n")
            self.proc.stdin.flush()
        except (OSError, AttributeError, ValueError):
            pass

    def next_screen(self):
        """Y while a video plays: full screen on or off, kept for the next videos too (Settings >
        Video size picks zoomed or stretched). The player starts again where it was: mplayer
        can't change its scaling as it plays."""
        cur = self.setting("screen")
        if cur == "Fit":
            mode = self.state["settings"].get("full")
            mode = mode if mode in SCREEN_MODES[1:] else "Full screen"
        else:
            mode = "Fit"
            self.state["settings"]["full"] = cur              # the next Y brings this one back
        self.state["settings"]["screen"] = mode
        self.save_state()
        self.screen_note = (mode, time.monotonic() + 4)
        if self.kind == "plex":
            self.plex_restart(self.plex_now())
        elif self.kind == "live":
            self.play(self.queue, self.qi, start=0)
        else:
            self.play(self.queue, self.qi, start=max(self.pos or 0, 0) + 3)

    def osd(self, text, ms=1500):
        self.cmd(f'pausing_keep_force osd_show_text "{text}" {ms}')    # (paused, it stays paused)

    def reader(self, p):
        said = getattr(p, "said", None)
        for line in p.stdout:
            if said is not None and not line.startswith("ANS_") and line.strip() and "LIRC" not in line:
                said.append(line.strip())           # (why it stopped, should it stop soon after it starts)
            if p is not self.proc:
                continue
            if "StreamTitle='" in line:            # song name from internet radio
                m = re.search(r"StreamTitle='(.*?)';", line)
                if m and m.group(1).strip():
                    if self.meta.get("song") != m.group(1).strip():
                        self.pop_now()             # (a new one: up on the home screen for a moment)
                    self.meta["song"] = m.group(1).strip()
                    self.dirty = True
                continue
            if not line.startswith("ANS_"):
                continue
            k, _, v = line.strip().partition("=")
            v = v.strip("'")
            if k == "ANS_VIDEO_RESOLUTION":
                m = re.search(r"(\d+)\s*x\s*(\d+)", v)
                if m and int(m.group(2)):
                    self.vsize = (int(m.group(1)), int(m.group(2)))
                continue
            if k in ("ANS_TIME_POSITION", "ANS_LENGTH"):
                try:
                    if k == "ANS_TIME_POSITION":
                        self.pos = float(v)
                        self.pos_said(self.pos)        # (Now playing's glow goes by it, between its words)
                    else:
                        self.meta["length"] = float(v)
                except ValueError:
                    pass
            elif k in ("ANS_META_TITLE", "ANS_META_ARTIST", "ANS_META_ALBUM") and v:
                self.meta[k[9:].lower()] = v
                self.dirty = True
            elif k == "ANS_pause":
                self.pause_said = (p, v)

    def spawn(self, args, target):
        self.started = time.monotonic()
        if not self.walkie_making():                   # (not in the middle of a message for your others)
            self.voice.stop(unload=True)               # (the player has the sound, and the memory)
        self.board_quiet()                             # (...and the Soundboard lets go of the sound card for it)
        args = list(args)
        place = sound_place(self.setting("sound"))     # Settings > Sound (Bluetooth headphones, while they're on)
        if "-ao" in args:
            args[args.index("-ao") + 1] = sound_device(None, place[0])
        self.sound_used, self.sound_look = place, time.monotonic() + SOUND_LOOK
        paused = self.start_paused                     # (it starts paused, silent: its volume back as it plays on)
        if paused:
            if "-volume" in args:
                args[args.index("-volume") + 1] = "0"
            else:
                args += ["-volume", "0"]
        if self.fb and self.kind in SCREEN_KINDS and hasattr(self.fb, "invalidate"):
            self.fb.invalidate()                       # the picture covers the menus' black edges
        self.muted = self.settling = False
        pre, you = as_you(home_dir())                  # (as you, not root: what it opens could be anyone's)
        self.proc = subprocess.Popen(
            pre + args + [target], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1, errors="replace",
            **(you or {"preexec_fn": lambda: os.nice(PLAYER_NICE)}))
        if you:
            nice_now(self.proc, PLAYER_NICE)
        self.proc.said = collections.deque(maxlen=PLAYER_SAID)
        self.proc.shares_sound = any(str(a).startswith("export=") for a in args)   # (a station's: for its bars)
        threading.Thread(target=self.reader, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self.errors, args=(self.proc,), daemon=True).start()
        if paused:                                     # (paused as soon as it'll listen: settle_tick)
            self.muted = self.settling = self.paused = True
            self.settle_play, self.settle_ask, self.pause_said = False, 0.0, None

    @staticmethod
    def errors(p):
        """What the player says went wrong (its stderr): kept with the rest it said."""
        said = getattr(p, "said", None)
        for line in getattr(p, "stderr", None) or ():
            if said is not None and line.strip() and "LIRC" not in line:
                said.append(line.strip())

    def player_report(self, p, what):
        """A player that stopped soon after it started: why, in the log (journalctl -u pitato), with the last of what
        it said."""
        rc = getattr(p, "returncode", None)
        how = (f"killed by signal {-rc}" + (" (out of memory?)" if rc == -9 else "")) if rc is not None and rc < 0 \
            else f"exit code {rc}"
        said = " | ".join(list(getattr(p, "said", ()))[-6:])
        said = SIGNED_IN.sub(r"\1...", said)           # (the log's for showing people: the links in it aren't)
        print(f"player: {what} stopped {time.monotonic() - self.started:.1f} s in ({how})"
              + (": " + said if said else ""), flush=True)

    def lenient_again(self, p):
        """A stream FFmpeg turned down at once for its pieces' links (it only says so when it can be told not to mind):
        played again straight away, with it told; and the streams after it are told from the start."""
        cmd = list(getattr(p, "args", None) or ())
        if len(cmd) < 2 or HLS_LENIENT[1] in cmd or not hls_turned_down(getattr(p, "said", ())):
            return False
        lavf_knows_now("extension_picky")
        self.start_paused = self.muted                 # (paused and silent, as that one was)
        try:
            self.spawn(cmd[:-1] + HLS_LENIENT, cmd[-1])
        finally:
            self.start_paused = False
        return True

    def live_again(self, now):
        """A live channel that stopped by itself after it had been playing (the stream dropped, the player quit):
        tuned in again, as a TV would, unless it's stopped that often lately (then it's let go, saying so)."""
        it = self.cur
        if not self.active or not it or not self.queue:
            return False
        key = it.get("key") or it["src"]
        self.live_stops = [(k, t) for k, t in self.live_stops if now - t < LIVE_AGAIN_SECS]
        if sum(k == key for k, _ in self.live_stops) >= LIVE_AGAIN:
            self.toast("That channel keeps stopping. Try it again later", 5)
            return False
        self.live_stops.append((key, now))
        self.play(self.queue, self.qi, start=0, note="Reconnecting")
        return True

    def screen_dims(self):
        """The real screen's size, as it's seen (the menus are drawn 480 lines high and scaled to it)."""
        return getattr(self.fb, "real_w", 640), getattr(self.fb, "real_h", 480)

    def video_args(self):
        w, h = self.screen_dims()
        args = video_player() + video_scale(self.setting("screen"), self.vsize, w, h, turn=screen_turn())
        if (w, h) != (640, 480) and slow_pi():
            args += ["-sws", "0"]              # the quicker way up to a big screen
        return args

    def play(self, queue, i, start=None, show=True, note=None):
        """Plays queue[i]. Music and radio open Now playing, unless show is False (the next song, or one at
        start-up): you stay where you are. note: what a video's curtain says as it starts, instead. (Picked on the
        web page with Play here on: it plays there instead, if it can.)"""
        if queue[i]["kind"] == "airplay":              # (a phone's sound: on again, where it's got to)
            return self.airplay_again()
        if self.here_take(queue, i):
            return
        if queue[i]["kind"] not in LISTEN_KINDS and self.needs_screen("a video"):
            return                                     # (no screen: music and radio play, a video has nowhere to)
        if queue[i]["kind"] in ("plexvideo", "jfvideo"):
            return self.play_plex(queue, i)
        self.stop()
        it = queue[i]
        if queue is not self.queue:
            self.queue_random = False                  # (random_song says when it is)
        self.queue, self.qi = queue, i
        kind = it["kind"]
        if start is None:
            start = self.resume_at(it)
            self.vsize = None
        if kind in LISTEN_KINDS:
            self.pop_now()
            self.resume_later = None                   # (music again: nothing stopped to bring back)
            if show:
                self.close_viewer()
                self.view, self.now_from = "now", "list"
        elif self.active:
            status = note or (f"Resuming at {clock(start)}" if start else
                              "Connecting" if kind == "live" or it["src"].startswith("ia:")
                              else "Starting")
            self.render_wait(it["title"], status, playing=True)
        plexlive = it["src"].startswith("plexlive:")
        try:
            target = (self.plex.live_url(it["src"][len("plexlive:"):]) if plexlive
                      else resolve(it))
        except Exception:
            self.view = "list"
            self.toast("Couldn't load that. Check the WiFi connection.")
            return
        hls = is_hls(target)
        if kind == "live" and not plexlive and hls:     # the version that suits the Pi
            target = hls_pick(target)
        if kind in LISTEN_KINDS and (self.party_leading() or (self.party is None and (
                self.glow_beats_wanted() or self.oled_wanted() or self.dual_beats_wanted()
                or self.lcd_wanted()))):
            # (party mode: on all of yours too, in step: screens/party.py; or just here, for an LED grid's beat, an
            # OLED screen's bars or an LCD's, or the eyes dancing)
            self.retry = None
            return self.party_play(it, kind, target, start)
        net = "://" in target
        args = list(AUDIO_PLAYER if kind in LISTEN_KINDS else self.video_args())
        if kind == "radio":
            args += RADIO_CACHE + self.sound_share_args()   # (its sound shared, for Now playing's bars: music.py)
        elif plexlive:
            args += PLEX_CACHE
        else:
            args += NET_CACHE if net else ([] if kind == "audio" else LOCAL_CACHE)
        if hls and net and kind not in LISTEN_KINDS:
            args += hls_lenient()                      # (whatever its pieces' links end in)
        if (hls or plexlive) and net and kind not in LISTEN_KINDS:
            target = self.ahead_for(target)            # (with some of it in hand: ahead.py)
        args += ["-volume", str(self.volume)]
        if start:
            args += ["-ss", str(int(max(start - 3, 0)))]
        self.retry = None
        if kind == "radio":
            if target.startswith("https://"):
                # plain http lets mplayer show the song name; fall back to https if refused
                self.retry = (args, "ffmpeg://" + target)
                target = "http://" + target[len("https://"):]
        elif net:
            target = "ffmpeg://" + target        # lets mplayer open https and HLS
        self.kind, self.cur, self.pos, self.meta, self.paused = kind, it, start, {}, False
        self.next_query = time.monotonic() + 1
        if kind == "video" and self.shrinker.status(it["src"]):      # (said once the picture's up)
            self.screen_note = ("Still being made smaller: it may stutter", time.monotonic() + 8)
        if kind == "radio" and it.get("uuid"):          # Radio Browser counts what people play
            threading.Thread(target=lambda u=it["uuid"]: rb_get(f"/json/url/{u}"), daemon=True).start()
        self.spawn(args, target)
        if kind == "audio":
            for c in ("get_meta_title", "get_meta_artist", "get_meta_album", "get_time_length"):
                self.cmd("pausing_keep_force " + c)
        elif kind not in LISTEN_KINDS:
            self.cmd("pausing_keep_force get_video_resolution")
            if kind == "video":
                self.cmd("pausing_keep_force get_time_length")
        self.dirty = True

    def random_song(self):
        """Settings > Random song at start-up: one of your songs from ~/Music, and the rest after it in a random
        order, while you carry on (in the terminal too). Not if something's playing already."""
        mi = next((k for k, t in enumerate(LIBRARY) if t["type"] == "files" and t.get("kind") == "audio"), None)
        if mi is None or self.proc or self.game is not None:
            return
        if mi not in self.items:
            self.load_tab(mi)
        songs = list(self.tab_items(mi))
        if not songs:
            if self.active:
                self.toast("No songs in ~/Music to play at start-up", 4)
            return
        random.shuffle(songs)
        self.glow_early = True                         # (at start-up your lights aren't heard yet: screens/glow.py)
        try:
            self.play(songs, 0, show=False)
        finally:
            self.glow_early = False
        self.queue_random = True

    def remember(self, finished=False):
        it, self.cur = self.cur, None
        if not it or it["kind"] != "video":
            return
        with self.lock:
            if finished:
                self.state["pos"][it["key"]] = -1
            elif self.pos > 5:
                self.state["pos"][it["key"]] = round(self.pos, 1)
        self.save_state()

    def music_loops(self):
        """Settings > Random song at start-up keeps your music going: the songs go round and round, and what a game
        or a video stopped comes back after it."""
        return self.setting("start_song") == "On"

    def stop(self):
        if self.view == "mediamenu":                   # (HOME's menu on what's stopping: gone with it)
            m, self.media_menu = getattr(self, "media_menu", None) or {}, None
            self.view = m.get("view") or "list"
        if (self.proc and self.proc.poll() is None and self.kind in LISTEN_KINDS and self.cur and not self.paused
                and self.music_loops() and self.kind != "airplay"
                and not str(self.cur.get("src") or "").startswith("party:")):
            # (to come back once whatever stopped it is over. Not a song of another's party: what the party stopped
            # here stays the one to come back)
            self.resume_later = (self.queue, self.qi, self.pos if self.kind == "audio" else 0)
        self.game_end()
        self.ahead_stop()
        p, self.proc = self.proc, None
        self.muted, self.settling, self.sound_used = False, False, None
        if p and p.poll() is None:
            try:
                p.stdin.write("quit\n")
                p.stdin.flush()
                p.wait(timeout=2)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                p.kill()
        if self.kind == "airplay":
            self.airplay_stopped()                     # (a phone's sound: it's told to pause)
        if self.kind == "plex" and self.cur:
            pos, length = self.plex_now(), self.cur.get("dur") or 0
            if not self.free_finding():                # (a free film that hasn't been found yet: nothing to tell)
                self.plex_finish(self.cur, pos, self.plex_session, bool(length) and pos > length * 0.9)
            self.cur = None
            self.plex_pending = None
        self.free_over()
        self.remember()
        self.kind = None
        self.retry = None

    def next_index(self, d, ended=False):
        """Which of the queue is next (d: 1, or -1 for the one before), or None: there's none. ended: the song's
        played through, not been skipped: with Repeat on (Y on Now playing) it's the one again. (One that stopped
        as soon as it started isn't played again and again: the next, as ever.)"""
        n = len(self.queue)
        if not n:
            return None
        if self.kind in ("radio", "live"):          # channel up/down wraps around
            return (self.qi + d) % n
        if ended and self.kind == "audio" and self.repeat and 0 <= self.qi < n:
            return self.qi
        if self.kind == "audio" and self.shuffle and d > 0 and n > 1:
            return random.choice([i for i in range(n) if i != self.qi])
        i = self.qi + d
        if not 0 <= i < n and self.kind == "audio" and self.music_loops():   # round again
            if i >= n and self.queue_random:
                self.reshuffle()
            return i % n
        return i if 0 <= i < n else None

    def reshuffle(self):
        """The start-up's random songs in a new order for the next time round (not the one just played first)."""
        last = self.queue[self.qi] if 0 <= self.qi < len(self.queue) else None
        random.shuffle(self.queue)
        if len(self.queue) > 1 and self.queue[0] is last:
            self.queue[0], self.queue[-1] = self.queue[-1], self.queue[0]

    def music_back(self, now):
        """Music a game or a video stopped (Settings > Random song at start-up on) starts again a moment after
        it's over: the same song from where it was, or the same station. In media mode, while nothing else plays
        (Chromium either) and the bot isn't talking."""
        if not (self.resume_later and self.active and self.proc is None and self.game is None
                and getattr(self, "chromium", None) is None and not self.voice.speaking and not self.walkie_going()
                and not self.halting):
            self.resume_at_t = None
            return
        if self.resume_at_t is None:
            self.resume_at_t = now + MUSIC_BACK_SECS
        elif now >= self.resume_at_t:
            queue, qi, pos = self.resume_later
            self.resume_later, self.resume_at_t = None, None
            if self.music_loops() and 0 <= qi < len(queue):
                self.play(queue, qi, start=pos if pos > 5 else 0, show=False)

    def skip(self, d):
        if self.kind == "airplay":
            return self.airplay_skip(d)                # (on the phone)
        i = self.next_index(d)
        if i is not None:
            self.play(self.queue, i)
        else:
            self.stop()
            self.view = "list"
            self.dirty = True

    def set_volume(self, d, show=False):
        """The volume, d louder (or quieter): what's playing is told. A game too (screens/games.py's game_volume;
        show: and it says so over its own picture): True if one was."""
        self.volume = max(0, min(100, self.volume + d))
        if not self.muted:                             # (paused and silent: it gets this volume as it plays on)
            self.cmd(f"pausing_keep volume {self.volume} 1")
        self.dirty = True
        return self.game_volume(show)

    # -- Now playing's Rhythm Survivor (SELECT there, after the lofi art) --------------------------------------
    def now_game(self):
        """Music or radio's Now playing is on the screen as Rhythm Survivor (SELECT, after the lofi art), on a machine
        quick enough for it (screens/music.py's bars_here: a Pi 4 or 5, a PC)."""
        return (self.active and self.view == "now" and self.kind in LISTEN_KINDS
                and self.setting("now_art") == "Game" and self.bars_here())

    def game_fire(self, down):
        """A pressed (down) or let go on Rhythm Survivor: the dancer throws a note at the ball nearest it there and
        then, and note after note while it's held (beatgame.py's fire_hold). Not while it's paused: nothing moves
        then (X pauses there). Drawn at once."""
        g = self.beat_game
        if g is None or down and self.paused:
            return
        g.fire_hold(down, time.monotonic())
        if down:
            self.game_next = 0.0

    def game_bomb(self):
        """B on Rhythm Survivor: a beat drop, when it's ready (beatgame.py's bomb): every ball bursts at once. Not while
        it's paused. Drawn at once."""
        g = self.beat_game
        if g is None or self.paused:
            return
        if g.bomb(time.monotonic()):
            self.game_next = 0.0

    def game_hold(self, name, down):
        """One of the d-pad's arrows pressed or let go on Rhythm Survivor: the dancer walks that way while it's held
        (the floor moving under it, while the song plays: paused, nothing moves)."""
        g = self.beat_game
        if g is not None:
            g.hold(name, down)
            if down:
                self.game_next = 0.0

    def game_beats(self, now):
        """The beats heard since Rhythm Survivor's last frame: [(when, how hard: 0 to 1)], when on the clock its frames
        go by. A song of yours: the ear's (it finds them ahead of what's heard: ear.py). A station: none here (its
        bars are listened to for them: BeatGame.hear)."""
        ear = self.ear
        place = self.heard_now() if ear is not None and self.kind == "audio" else None
        was, self.game_place = self.game_place, place
        if place is None or was is None or not 0 <= place - was <= 1.0:   # (none yet, or a jump: from here)
            return []
        with ear.lock:
            beats = list(ear.beats)
        return [(now - (place - p), hard) for p, hard in beats if was < p <= place]

    def render_game(self):
        """Now playing as Rhythm Survivor: the dance floor on the whole screen (beatgame.py), what's playing at its top,
        how far through it is along its foot, nothing else."""
        from ..fine import ImageDraw
        took = time.perf_counter()
        W, H = self.fb.w, self.fb.h
        now = time.monotonic()
        it = self.cur or {"title": "", "src": ""}
        song = it.get("src") or it.get("title")
        g = self.beat_game
        if g is None or g.song != song:
            g = self.beat_game = BeatGame(song)
            self.game_place = None
        if g.born is None:
            g.born = now
        levels = self.now_heard() or ()
        radio = self.kind == "radio"
        if not self.paused:
            if radio or self.kind == "airplay":
                g.hear(levels, now)
            for when, hard in self.game_beats(now):
                g.beat(when, hard, now)
        length = 0 if radio else (self.meta.get("length") or self.length(it) or 0)
        progress = min(1.0, self.pos / length) if length else min(1.0, (now - g.born) / STATION_LONG)
        img = enlarged(g.frame(W, H, now, levels, self.paused, on_dark("ACCENT"), progress, self.colour_depth()))
        F = self.fonts
        title, sub = self.lofi_words()

        def top(d):
            d.text((18, 22), self.fit(d, title, F["head"], W - 36), font=F["head"], fill=on_dark("TEXT"), anchor="lm")
            d.text((18, 46), self.fit(d, sub, F["small"], W - 36), font=F["small"],
                   fill=on_dark("ACCENT" if self.paused else "BODY"), anchor="lm")

        def foot(d):
            if length:
                d.text((16, 14), f"{clock(self.pos)} / {clock(length)}", font=F["small"], fill=on_dark("MUTED"),
                       anchor="ls")
        for at, part in ((0, self.game_words("top", (title, sub, self.paused, W), (W, 60), top)),
                         (H - 30, self.game_words("foot", (int(self.pos), length, W), (W, 30), foot))):
            img.paste(part, (0, at), part)
        d = ImageDraw.Draw(img)
        if length:                                     # how far through it is: a thin line along the foot
            d.rectangle((0, H - 3, W, H), fill=on_dark("LINE"))
            d.rectangle((0, H - 3, int(W * progress), H), fill=on_dark("ACCENT"))
        self.msg_pill(d)                               # (a notice, over it)
        self.fb.show(img)
        self.game_took = time.perf_counter() - took
        n, spent, since, last = self.game_said         # (how it's keeping up, in the log now and then)
        if now - last > 1.0:
            n, spent, since = 0, 0.0, now
        n, spent = n + 1, spent + self.game_took
        if now - since >= GAME_SAY and n > 1:
            print(f"rhythm survivor: {n / (now - since):.0f} frames a second, each drawn and shown in "
                  f"{1000 * spent / n:.0f} ms", flush=True)
            n, spent, since = 0, 0.0, now
        self.game_said = (n, spent, since, now)

    def game_words(self, which, key, size, draw):
        """Rhythm Survivor's words along its top or its foot (which), on nothing (RGBA, size big): made again only when
        they change (key), not each of its frames."""
        from ..fine import Image, ImageDraw
        kept = self.game_kept.get(which)
        key = (key, ACCENT)
        if kept is None or kept[0] != key:
            pic = Image.new("RGBA", size, (0, 0, 0, 0))
            draw(ImageDraw.Draw(pic))
            kept = self.game_kept[which] = (key, pic)
        return kept[1]

    # -- Now playing's lofi art (SELECT there) --------------------------------------------------------------
    def now_art(self):
        """Music or radio's Now playing is on the screen, with its lofi art (SELECT)."""
        return (self.active and self.view == "now" and self.kind in LISTEN_KINDS
                and self.setting("now_art") == "On")

    def lofi_fps(self):
        it = self.cur or {}
        return getattr(SCENES.get(lofi_scene(it.get("src") or it.get("title"))), "fps", 4)

    def lofi_words(self):
        """(what's playing, and who by or what's on: Paused while it is)."""
        it = self.cur or {"title": "", "src": "", "sub": ""}
        if self.kind == "radio":
            title, sub = it.get("title", ""), self.meta.get("song") or it.get("sub") or ""
        else:
            title = self.meta.get("title") or it.get("title", "")
            sub = self.meta.get("artist") or os.path.basename(os.path.dirname(it.get("src", "")))
        return title, ("Paused" if self.paused else sub)

    def lofi_caption(self, title, sub, room, bar):
        """What's playing, in a dark see-through card for the corner: an RGBA picture."""
        from ..fine import Image, ImageDraw
        F = self.fonts
        probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        title, sub = self.fit(probe, title, F["head"], room - 32), self.fit(probe, sub, F["small"], room - 32)
        w = int(max(probe.textlength(title, font=F["head"]), probe.textlength(sub, font=F["small"]), 120)) + 32
        h = 70 if bar else 60
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=12, fill=(14, 12, 26, 196))
        d.text((16, 22), title, font=F["head"], fill=on_dark("TEXT"), anchor="lm")   # (its card's dark, whatever the
        d.text((16, 44), sub, font=F["small"], fill=on_dark("ACCENT" if self.paused else "BODY"), anchor="lm")  # pages)
        return img

    def render_lofi(self):
        """Now playing with its lofi art: a quiet scene on the whole screen (each song or station its own), what's
        playing in the corner (and how far through it is), nothing else."""
        from ..fine import ImageDraw
        W, H = self.fb.w, self.fb.h
        it = self.cur or {"title": "", "src": ""}
        if self.lofi is None:
            self.lofi = LofiArt()
        img = enlarged(self.lofi.frame(lofi_scene(it.get("src") or it.get("title")), W, H, time.monotonic()))
        radio = self.kind == "radio"
        length = 0 if radio else (self.meta.get("length") or self.length(it) or 0)
        title, sub = self.lofi_words()
        key = (title, sub, self.paused, W, bool(length), ACCENT)
        if self.lofi_card[0] != key:
            self.lofi_card = (key, self.lofi_caption(title, sub, int(W * 0.62), bool(length)))
        card = self.lofi_card[1]
        x, y = 18, H - 18 - card.height
        img.paste(card, (x, y), card)
        d = ImageDraw.Draw(img)
        if length:                                     # how far through it is: a thin line along the card's foot
            x0, x1, by = x + 16, x + card.width - 16, y + card.height - 13
            d.rounded_rectangle((x0, by, x1, by + 3), radius=1, fill=on_dark("LINE"))
            d.rounded_rectangle((x0, by, x0 + max(3, (x1 - x0) * min(self.pos / length, 1)), by + 3), radius=1,
                                fill=on_dark("ACCENT"))
        self.msg_pill(d)                               # (a notice, over it)
        self.fb.show(img)
