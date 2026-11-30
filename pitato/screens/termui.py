"""Media mode's side of the terminal UI (tui.py: Pietato's menus as text, in a terminal on the Pi or over SSH). It asks
what the web page asks, through the same door (control.py), and four things more, which never go out on the web
page: System's numbers and buttons; a song or a station played while the Pi's in the terminal, without the home
screen coming up over it; the sound as bars, for its Now playing, for as long as it listens; and the weather and
your prices, for its first screen.

Settings > At start-up > Terminal UI makes it this Pietato's own (term_only): it starts on the console, the home
screen is never come to (HOME is the terminal UI's first screen, and starts it there if it isn't up), and picking it
goes to it at once. Picking anything else there gives HOME back to the home screen."""
import json
import subprocess
import time

from ..config import TERMINAL_UI
from ..ear import Ear, SOFTVOL_TOP, Tap
from ..handheld import has_emulationstation
from ..library import LISTEN_KINDS
from ..system import has_desktop, system_info, system_numbers
from ..weather import compass, place_text, wx_words

UPDATING = "Updating. Pietato restarts when it's done"
SYSTEM_NUMS = ("busy", "temp", "mem", "disk", "up", "ip", "ssid", "dbm", "host", "os", "board",
               "battery")                         # (system.py's numbers that the terminal UI draws from)
TERM_BARS_FPS = 15               # the terminal UI's bars: looks at the sound sent to it a second, while it listens
TERM_BARS_IDLE = 1.0             # ...seconds between words to it with nothing new to say (the last look still stands)
TERM_SHARE_FOR = 600.0           # ...and after it last played or listened, a station started still shares its sound
TERM_SEEN_FOR = 6.0              # the one on the console asked something this lately: it's up there (HOME is told it)
TERM_START_GAP = 8.0             # ...seconds a start of it there is given, before another's made (HOME, pressed again)
TERM_CONSOLES = ("fbterm.service", "getty@tty1.service")   # what signs you in on the console: a handheld's fbterm
                                                           # (its kernel has none on the screen), else the kernel's own
TERM_LOOK_FOR = 90.0             # its first screen's prices go on being fetched this long after it last asked
TERM_FIN_EVERY = 300.0           # ...seconds between looks at which stocks and coins are yours (finance.txt), for it
TERM_HIST = 60                   # ...points of a price's day sent to it, at most (its graph's a few cells wide)


def console_unit(run=subprocess.run):
    """What signs you in on this machine's console: the first of TERM_CONSOLES that's running, or the last."""
    for unit in TERM_CONSOLES[:-1]:
        try:
            if run(["systemctl", "is-active", "--quiet", unit], stdin=subprocess.DEVNULL, timeout=5).returncode == 0:
                return unit
        except (OSError, subprocess.SubprocessError):
            pass
    return TERM_CONSOLES[-1]


def console_again(unit, popen=subprocess.Popen):
    """The console signs you in again (what was on it goes): the terminal UI starts there, as when the machine
    starts (setup.sh's /etc/profile.d/pietato.sh). True if that was asked for."""
    try:
        popen(["systemctl", "restart", unit], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL)
        return True
    except OSError as ex:
        print(f"terminal UI: couldn't start it on the console ({ex})", flush=True)
        return False


def thinned(vals, most):
    """vals as that many at most: each the mean of the ones it stands for."""
    vals = [v for v in vals if isinstance(v, (int, float))]
    if len(vals) <= most:
        return vals
    step = len(vals) / most
    return [round(sum(part) / len(part), 6) for part in
            (vals[int(k * step):max(int(k * step) + 1, int((k + 1) * step))] for k in range(most))]


class TermScreen:
    term_at = -1e9               # when the terminal UI last played something, or listened for its bars
    term_seen_at = -1e9          # when the one on the console last asked anything
    term_started = -1e9          # when it was last started there
    term_looked = -1e9           # when its first screen last asked for the weather and prices
    term_fin_at = -1e9           # ...when finance.txt was last read for it
    term_fetching = False        # ...and that Finance's fetching goes on for it

    def term_only(self):
        """Settings > At start-up > Terminal UI: the terminal UI is this Pietato's own, and the home screen is never
        come to. HOME is the terminal UI's (term_home); what the web page asks of the screen is told there's none
        (a song or a station it picks plays all the same, in the terminal)."""
        return self.setting("start") == TERMINAL_UI

    def term_seen(self):
        """(The control server's thread.) The terminal UI on the console just asked something: it's up there."""
        self.term_seen_at = time.monotonic()

    def term_home(self, tap):
        """HOME, on a Pietato that's the terminal UI's own (the main loop): its first screen. tap(): the key that
        says so to the one on the console, if it's up there; if it isn't, it's started there."""
        if time.monotonic() - self.term_seen_at < TERM_SEEN_FOR:
            tap()
        else:
            self.term_start()

    def term_start(self):
        """The terminal UI started on the console (the console signs you in again there). Not twice in a few
        seconds: HOME pressed again while it's coming up does nothing more. True if it was."""
        now = time.monotonic()
        if now - self.term_started < TERM_START_GAP:
            return False
        self.term_started = now
        return console_again(console_unit())

    def term_switch(self):
        """(The main loop: Settings > At start-up > Terminal UI, just picked.) To it at once: the home screen's left,
        and the terminal UI's started on the console, unless it's up there already (it was picked in it)."""
        if self.active:
            self.leave()
        if time.monotonic() - self.term_seen_at >= TERM_SEEN_FOR:
            self.term_started = -1e9
            self.term_start()

    def term_back(self):
        """(The main loop: At start-up was Terminal UI, and Home screen's just been picked instead.) The home screen at
        once, as the terminal UI was come to at once: it's this Pietato's own again."""
        if not self.active:
            self.enter()

    def term_glance(self):
        """The terminal UI's first screen's two panels that aren't this machine's own numbers: the weather (yours:
        Settings' town) and your prices (Finance's stocks and coins), as they're kept here. Both go on being fetched
        when they're due for as long as it goes on asking (the control server's thread)."""
        now = time.monotonic()
        self.term_looked = now
        try:
            weather = self.term_weather()
        except Exception as ex:                        # (a forecast it can't make sense of: never the prices' loss)
            print(f"terminal UI: no weather ({ex!r})", flush=True)
            weather = {"place": "", "error": "The weather can't be shown just now"}
        return {"weather": weather, "markets": self.term_markets(now)}

    def term_weather(self):
        loc = self.setting("location") or {}
        if loc.get("lat") is None:
            return {"place": "", "error": "No town yet: set one in Weather, on the web page"}
        w = self.weather
        w.refresh(full=True)                           # (only does anything when it's due)
        d = w.data or {}
        units = d.get("units") or ("C" if self.setting("units") == "°C" else "F")
        days = [x for x in d.get("days") or [] if isinstance(x, dict)]
        return {"place": place_text(loc), "temp": d.get("temp"), "unit": units,
                "words": wx_words(d.get("code"))[0] if d else "", "feels": d.get("feels"),
                "humidity": d.get("humidity"), "wind": d.get("wind"), "wunit": "mph" if units == "F" else "km/h",
                "wdir": compass(d.get("wind_dir")), "sunrise": days[0].get("sunrise") if days else "",
                "sunset": days[0].get("sunset") if days else "",
                "hours": [h.get("temp") for h in d.get("hours") or [] if isinstance(h, dict)],
                "days": [[x.get("date"), wx_words(x.get("code"))[0], x.get("hi"), x.get("lo"), x.get("rain")]
                         for x in days[:5]],
                "error": w.error or ""}

    def term_markets(self, now):
        try:
            if now - self.term_fin_at > TERM_FIN_EVERY:    # (which are yours, read again now and then: finance.txt)
                self.term_fin_at = now
                self.fin_load()
            if not (self.stocks.running and self.crypto.running):
                self.fin_start()                           # (fetched, while this goes on being asked: term_tick)
            self.term_fetching = True
            cards = self.fin_cards()
        except Exception as ex:                            # (no Finance here: no prices)
            print(f"terminal UI: no prices ({ex!r})", flush=True)
            return []
        out = []
        for kind, ident in cards:
            src = self.stocks if kind == "stock" else self.crypto
            e = src.quotes.get(ident) or {}
            d = e.get("d") or {}
            label = ident if kind == "stock" else (self.crypto.coin(ident).get("symbol") or ident)
            hist = (src.hist.get(f"{ident}:1") or {}).get("v") or []
            out.append({"label": str(label).upper(), "price": d.get("price"),
                        "change": d.get("change_1d" if kind == "stock" else "change_24h"),
                        "hist": thinned(hist, TERM_HIST), "at": e.get("t"), "tried": bool(e.get("tried"))})
        return out

    def term_tick(self, now):
        """(Main loop.) Finance's fetching, kept going for the terminal UI's first screen: stopped once that's
        stopped asking (unless Finance itself is on the screen)."""
        if self.term_fetching and now - self.term_looked > TERM_LOOK_FOR:
            self.term_fetching = False
            if not (self.active and self.view == "list" and self.tab_type() == "finance"):
                self.fin_stop()

    def term_plays(self, queue, i):
        """The terminal UI picked something to play: a song or a station, with the Pi in the terminal, plays there (the
        home screen doesn't come up over the terminal for it): True. Anything else: False, and it's played the usual
        way (media mode's, on the screen)."""
        self.term_at = time.monotonic()                # (a station: its sound shared, for the terminal UI's bars)
        if self.active or queue[i]["kind"] not in LISTEN_KINDS:
            return False
        self.play(queue, i, show=False)
        return True

    def term_listens(self):
        """The terminal UI's played something or listened for its bars lately: a station started now shares its sound
        for them (music.py's sound_share_args), on a Pi with no bars of its own too."""
        return time.monotonic() - self.term_at < TERM_SHARE_FOR

    def term_bars(self, write, gone=lambda: False, fps=TERM_BARS_FPS):
        """(A thread of the control server's, for as long as the terminal UI listens: the door's /bars.) The sound as
        bars, for the terminal UI's Now playing: a line a look, {"bars": [each 0 to 99, low notes first]}, or
        {"bars": null} while there's nothing to show (nothing playing, paused, something that can't be followed).
        A song of yours is listened to again by an ear of its own (ear.py: FFmpeg, quietly, in step with where the
        song's heard), on any machine: a terminal's bars cost next to nothing to draw, a Pi Zero's too. A station's
        are MPlayer's own sound, where it shares it (its Tap, read here on its own). The terminal UI hangs up when
        it's left Now playing, or it's gone (gone() says so; write(bytes) fails then too): the end of this, and of
        its ear."""
        ear = tap = None
        said, last = -1e9, ()
        try:
            while not gone():
                now = time.monotonic()
                self.term_at = now
                look = None
                try:
                    cur, kind, proc = self.cur, self.kind, self.proc
                    src = str((cur or {}).get("src") or "")
                    shared = self.sound_tap if kind == "radio" and getattr(proc, "shares_sound", False) else None
                    if proc is not None and kind == "audio" and src.startswith("/"):   # (a file here: a song of yours)
                        if ear is None or ear.src != src:   # (another song: listened to from its start)
                            if ear is not None:
                                ear.close()
                            ear = Ear(src, self.heard_now)
                        look = None if self.paused else ear.levels(self.heard_now())
                    elif ear is not None:
                        ear.close()
                        ear = None
                    if proc is not None and shared is not None:
                        if tap is None or tap.path != shared.path:
                            tap = Tap(shared.path)
                        loud = 0.0 if self.muted else self.volume / 100 * SOFTVOL_TOP
                        look = None if self.paused else tap.levels(now, loud)
                except (RuntimeError, KeyError, AttributeError, TypeError, IndexError, ValueError):
                    look = None                        # (the main loop changed something under it: the next look)
                line = [int(round(v * 99)) for v in look] if look else None
                if line != last or now - said >= TERM_BARS_IDLE:
                    write(json.dumps({"bars": line}, separators=(",", ":")).encode() + b"\n")
                    said, last = now, line
                time.sleep(1.0 / fps)
        finally:
            if ear is not None:
                ear.close()

    def web_system(self):
        """System, for the terminal UI: this Pi's numbers in words [[what, how much, True if it's too much]], its
        buttons [[what it does, its name, a note]], how an update's getting on, [how, words] (None: none under way),
        and the numbers themselves, for its bars (nums: how busy the CPU is, in percent; its temperature; memory's
        (used, all of it) and storage's (used, free, all of it), in bytes; seconds it's been up; where it is on the
        network; what it is). (The control server's thread: it only reads.)"""
        n = system_numbers(self.background())
        rows = system_info(nums=n)
        acts = [[r["src"], r["title"], r.get("sub", "")] for r in rows if r["kind"] == "action"]
        up = self.updater
        if up.shown():
            acts.insert(0, ["update", "Update software", up.words()])
        return {"rows": [[r["title"], r["sub"], bool(r.get("warn"))] for r in rows if r["kind"] == "info"],
                "actions": acts, "update": list(up.progress()) if self.view == "update" else None,
                "nums": {k: n.get(k) for k in SYSTEM_NUMS}}

    def web_system_do(self, cmd):
        """One of System's buttons, pressed in the terminal UI (it asked "sure?" itself: no second press here)."""
        do = str(cmd.get("do") or "")
        if do == "update":
            if not self.updater.shown():
                return {"error": "This Pietato can't update itself"}
            err = self.updater.begin()
            if err:
                return {"error": err}
            self.show_update()
            return {"ok": True, "said": UPDATING}
        if do in ("restart", "reboot", "poweroff"):
            self.system_do(do)
            return {"ok": True, "said": {"restart": "Restarting Pietato", "reboot": "Rebooting",
                                         "poweroff": "Shutting down"}[do]}
        if do == "desktop" and has_desktop():
            self.desktop_start()
            return {"ok": True, "said": "Starting the desktop"}
        if do == "es" and has_emulationstation():
            self.es_start()
            return {"ok": True, "said": "Starting EmulationStation"}
        return {"error": "Unknown request"}
