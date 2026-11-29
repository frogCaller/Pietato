"""Settings > Screen > Waveshare HATs > DualEye (pitato/dualeye.py, screens/hats.py): Waveshare's 0.71inch DualEye LCD
Module on this Pi's pins, as a pair of eyes. Only on a Pi with its pins free, as the OLED HAT (screens/oled.py): one
on a TV or monitor, or with no screen at all, not one in a GPi Case, a PC or a handheld. The module is on the Pi's SPI
and pins that the OLED HAT, the e-ink HAT and an LED backlight's LEDs use too: one of them at a time, so turning the
eyes on turns whichever of those is on off (and turning one of those on turns the eyes off). The first time, the Pi's
SPI is turned on in config.txt (if it isn't), and they're lit after a restart.
How they look is the web page's Library > Eyes (on a Pietato that can have them): their mood (The Bot's: as its face
looks, happy, sad, sleepy, surprised; thinking, they look up and away; listening, at you. Or one mood all the time);
their colour (the accent colour, as it comes; the Bot's own, as its Character has it; or one of dual_eye.py's); human
or robot; dark or skin lids; round, cat or heart pupils; blinking by themselves or not; how bright; and each eye
turned and mirrored as the module sits, the two swapped if they're the wrong way round. Its buttons: a blink (or a
wink), and Which is which (L and R on them, with a bar along each one's top). Its first row turns them on or off, as
Waveshare HATs' own does.
What each eye shows: itself, or in its place the time, a clock, the weather, your prices, what's playing, how the Pi's
doing, the web page's address (a QR code), a message (typed there), a timer (started there), or each in turn
(eyeinfo.py). A message or a timer goes on an eye of its own if neither shows it yet (the right one). And they dance
to the music (Sway, Party, Pulse; or Off): while they're lit and dancing (or an eye shows what's playing), music plays
on party mode's player, which says when each beat's heard and how loud it is (as for an LED backlight's beat, or the
OLED's bars); a song that's playing as that starts is moved over to it, from where it is."""
import errno
import os
import time

import numpy as np

from ..dualeye import DANCES, DUAL_SPI, IRIS_COLOURS, MOODS, PI_MODEL, PUPILS, STYLES, Eyes, LIDS, fps_for, panels
from ..eyeinfo import VIEWS
from ..face import FACE_COLOURS
from ..system import read_file
from ..theme import accent_for

BOTS = "The Bot's"           # its mood and its colour: the Bot's, as they are
THE_ACCENT = "Accent"        # ...their colour: Settings > Appearance > Accent color, as it is
DUAL_TURNS = ["0°", "90°", "180°", "270°"]
DUAL_BRIGHTS = ["25%", "50%", "75%", "100%"]
DUAL_ROWS = (   # Library > Eyes, on the web page: key, label, its choices
    ("dual_mood", "Mood", [BOTS] + list(MOODS)),
    ("dual_colour", "Colour", [THE_ACCENT, BOTS] + list(IRIS_COLOURS)),
    ("dual_style", "Style", list(STYLES)),
    ("dual_lids", "Lids", list(LIDS)),
    ("dual_pupils", "Pupils", list(PUPILS)),
    ("dual_blink", "Blink by themselves", ["On", "Off"]),
    ("dual_left", "Left eye shows", list(VIEWS)),
    ("dual_right", "Right eye shows", list(VIEWS)),
    ("dual_dance", "Dance to music", list(DANCES)),
    ("dual_bright", "Brightness", DUAL_BRIGHTS),
    ("dual_turn_l", "Left eye turned", DUAL_TURNS),
    ("dual_turn_r", "Right eye turned", DUAL_TURNS),
    ("dual_mirror_l", "Left eye mirrored", ["Off", "On"]),
    ("dual_mirror_r", "Right eye mirrored", ["Off", "On"]),
    ("dual_swap", "Left and right swapped", ["Off", "On"]),
)
DUAL_KEYS = {k for k, _, _ in DUAL_ROWS}
DUAL_DEFAULT = {"dual_mood": BOTS, "dual_colour": THE_ACCENT, "dual_style": "Human", "dual_lids": "Dark",
                "dual_pupils": "Round", "dual_blink": "On", "dual_left": "Eye", "dual_right": "Eye",
                "dual_dance": "Sway", "dual_bright": "100%", "dual_turn_l": "0°",
                "dual_turn_r": "0°", "dual_mirror_l": "Off", "dual_mirror_r": "Off", "dual_swap": "Off"}
BOT_MOODS = {"idle": "Normal", "happy": "Happy", "sad": "Sad", "cool": "Cool", "curious": "Curious",
             "sleepy": "Sleepy", "thinking": "Normal", "listening": "Normal", "talking": "Normal",
             "alert": "Surprised"}   # the Bot's face's looks (face.py's), as the eyes' moods
BOT_GAZE = {"thinking": (-0.55, -0.6), "listening": (0.0, 0.0), "talking": (0.0, 0.05)}   # ...where they look, held
BOT_PUPIL = {"listening": 0.8}                                                           # ...and their pupils
DUAL_TICK = 0.1              # seconds between looks at how they're to look (the Bot's face, their settings)
DUAL_FETCH = 2.0             # ...and at whether the weather or your prices are due to be fetched again, for them
DUAL_NOTES = {errno.EBUSY: "Its pins are in use", errno.ENODEV: "No GPIO here"}
DUAL_WIRING = ("Waveshare's 0.71inch DualEye LCD Module on the Pi's pins: VCC to 3.3V, GND to GND, DIN to GPIO 10, "
               "CLK to GPIO 11, CS1 to GPIO 8, CS2 to GPIO 7, DC to GPIO 25, RST1 to GPIO 27, RST2 to GPIO 22, BL1 to "
               "GPIO 24, BL2 to GPIO 23.")
RESTART = "Restart the Pi"   # its note, with SPI just turned on in config.txt (screens/oled.py's own)
MESSAGE_MOST = 200           # characters in a message, at most
TIMER_MOST = 180             # minutes a timer can be, at most
TIMERS = (1, 5, 10, 25)      # ...the web page's buttons for one (and Stop)
URL_EVERY = 30.0             # seconds between looks at the web page's address (for its QR code)
QUIET_GAIN = 0.01            # the volume, at least, that what's heard is made up for (as the OLED's bars)
LOUD = 2.5                   # ...and how loud a sound is to them: its RMS, by this (loud music near 1)
INFO_NEEDS = {"Weather": "weather", "Prices": "prices", "Now playing": "playing", "Web page": "url",
              "Each in turn": ("weather", "prices", "playing")}   # what each needs told to the eyes


class DualEyeScreen:
    """Settings > Screen > Waveshare DualEye, the web page's Library > Eyes, and the eyes themselves."""
    dual = None              # the eyes, lit (dualeye.Eyes)
    dual_note = ""           # why they aren't lit ("" when they are, or they're off)
    dual_restart = False     # SPI turned on in config.txt for them: the Pi needs restarting
    dual_seen = 0.0          # when how they're to look was last looked at
    dual_wanted = None       # ...and what it was
    dual_timer = None        # a timer started on the web page: {"end": when (media mode's clock), "total": seconds}
    dual_said_at = 0.0       # when the message was typed (a long one rolls up from then)
    dual_url_at = -1e9       # when the web page's address was last looked at...
    dual_url = ""            # ...and what it was
    dual_fetched = 0.0       # when the weather and your prices were last looked at, for them

    def dual_can(self):
        """The module can go on this one: where an OLED HAT can (a Pi with its pins free)."""
        return self.oled_can()

    def dual_on(self):
        """The eyes are on (Settings > Screen > Waveshare HATs: DualEye)."""
        return self.setting("dualeye") == "On"

    def dual_setting(self, key):
        """One of Library > Eyes' settings: as it's set, or as it comes."""
        v = self.setting(key)
        choices = next((c for k, _, c in DUAL_ROWS if k == key), None)
        return v if choices is not None and v in choices else DUAL_DEFAULT.get(key)

    def dual_taken(self):
        """What has the module's pins just now (the LED backlight, the OLED or the e-ink), said; "" for nothing."""
        if self.glow_setting("glow_on") == "On":
            return "The LED backlight has its pin"
        if self.oled is not None or self.oled_shows() != "Off":
            return "The OLED has its pins"
        if self.eink_lit() or self.eink_shows() != "Off":
            return "The e-ink has its pins"
        return ""

    def dual_pick(self, value):
        """The eyes turned on or off (Waveshare HATs' DualEye, here or on the web page, or Library > Eyes' own row). On:
        the LED backlight, the OLED or the e-ink, whichever's on, goes off (the same pins), and that's said; or how
        they're set, if nothing was."""
        self.set_setting("dualeye", "On" if value == "On" else "Off")
        if not self.dual_on():
            self.dual_stop()
            return
        said = ""
        if self.glow_setting("glow_on") == "On":
            self.glow_pick("glow_on", "Off")
            said = "The LED backlight is off: the eyes use its pin"
        if self.oled_shows() != "Off":
            self.oled_pick("Off")
            said = "The OLED is off: the eyes use its pins"
        if self.eink_drop():
            said = "The e-ink is off: the eyes use its pins"
        self.dual_start()
        if self.dual is not None:
            self.toast(said or "How the eyes look: the web page's Library > Eyes", 4)
            self.dual_catch()
        elif self.dual_note == RESTART:
            self.toast("Restart the Pi to turn its SPI on for the eyes", 5)
        elif self.dual_note:
            self.toast(f"The eyes can't be lit: {self.dual_note[0].lower()}{self.dual_note[1:]}", 5)

    def dual_drop(self):
        """Off at once (the LED backlight, the OLED or the e-ink is to have their pins): True if they were on."""
        was = self.dual_on()
        if was:
            self.set_setting("dualeye", "Off")
        self.dual_stop()
        return was

    def dual_start(self):
        """The eyes lit (Waveshare HATs: DualEye), if they can be. The Pi's SPI not on: turned on in config.txt, for
        the next start."""
        if self.dual is not None or not self.dual_on() or not self.dual_can():
            return
        self.dual_note = self.dual_taken()             # (both set, somehow: the other keeps the pins)
        if self.dual_note:
            return
        paths = getattr(self, "dual_spi", DUAL_SPI)
        if not all(os.path.exists(p) for p in paths):
            try:
                self.dual_restart = self.oled_spi_on() or self.dual_restart
            except OSError as ex:
                print(f"dualeye: couldn't turn SPI on in config.txt ({ex})", flush=True)
            restart = self.dual_restart or self.oled_restart or self.eink_restart or self.glow_restart
            self.dual_note = RESTART if restart else "No SPI here"
            print(f"dualeye: not lit: no {' or '.join(p for p in paths if not os.path.exists(p))}", flush=True)
            return
        try:
            screens = getattr(self, "dual_panels", panels)(paths)   # (the tests' own screens)
        except OSError as ex:
            self.dual_note = DUAL_NOTES.get(ex.errno) or ex.strerror or "They didn't start"
            print(f"dualeye: not lit: {ex}", flush=True)
            return
        self.dual = Eyes(screens, fps=fps_for(read_file(PI_MODEL)), run=getattr(self, "dual_run", True))
        self.dual_wanted, self.dual_seen = None, 0.0
        self.dual_tick(time.monotonic())               # (how they look, from the start)
        print(f"dualeye: the eyes are on ({' and '.join(paths)})", flush=True)

    def dual_stop(self):
        e, self.dual = self.dual, None
        if e is not None:
            e.close()
            print("dualeye: the eyes are off", flush=True)
        self.dual_note = ""

    def dual_tick(self, now):
        """(Media mode's main loop.) How they're to look, now and then: the Bot's face as it is (its mood, and its
        colour, while they follow it) and their settings; told to them as it changes."""
        e = self.dual
        if e is None or now - self.dual_seen < DUAL_TICK:
            return
        self.dual_seen = now
        want = self.dual_want()
        if want != self.dual_wanted:
            self.dual_wanted = want
            e.want(**want)
        if now - self.dual_fetched >= DUAL_FETCH:      # (the weather and your prices, while an eye shows them:
            self.dual_fetched = now                    #  fetched again when they're due, the OLED's way)
            needs = self.dual_needs(want["show"])
            if "weather" in needs and getattr(self, "weather", None) is not None:
                self.weather.refresh()
            if "prices" in needs:
                self.oled_prices_due()

    def dual_want(self):
        """How they're to look (dualeye.Eyes.want's): as Library > Eyes is set, with the Bot's mood and colour where
        it says The Bot's."""
        mood, gaze, pupil = self.dual_setting("dual_mood"), None, None
        if mood == BOTS:
            try:
                look = self.face_look()
            except Exception:                          # (the Bot as it can't be asked: as it's always looked)
                look = "idle"
            mood, gaze, pupil = BOT_MOODS.get(look, "Normal"), BOT_GAZE.get(look), BOT_PUPIL.get(look)
        colour = self.dual_setting("dual_colour")
        if colour == THE_ACCENT:
            rgb = self.dual_accent()
        elif colour == BOTS:
            try:
                rgb = dict(FACE_COLOURS)[self.bot_colour()]
            except Exception:
                rgb = FACE_COLOURS[0][1]
        else:
            rgb = IRIS_COLOURS[colour]
        degrees = {t: int(t.rstrip("°")) for t in DUAL_TURNS}
        show = (self.dual_setting("dual_left"), self.dual_setting("dual_right"))
        return dict(mood=mood, iris=tuple(rgb), style=self.dual_setting("dual_style"),
                    show=show, dance=self.dual_setting("dual_dance"), info=self.dual_info(show),
                    lids=self.dual_setting("dual_lids"), pupils=self.dual_setting("dual_pupils"),
                    blinks=self.dual_setting("dual_blink") == "On",
                    bright=int(self.dual_setting("dual_bright").rstrip("%")),
                    turn=(degrees[self.dual_setting("dual_turn_l")], degrees[self.dual_setting("dual_turn_r")]),
                    mirror=(self.dual_setting("dual_mirror_l") == "On", self.dual_setting("dual_mirror_r") == "On"),
                    swap=self.dual_setting("dual_swap") == "On", gaze=gaze, pupil=pupil)

    @staticmethod
    def dual_needs(show):
        """What the eyes need told, for what they show: the weather, prices, what's playing, the web page's address."""
        needs = set()
        for view in show:
            want = INFO_NEEDS.get(view, ())
            needs.update((want,) if isinstance(want, str) else want)
        return needs

    def dual_info(self, show):
        """What the eyes' info screens show (eyeinfo.py's info): the clock's and the weather's units, a message and a
        timer; and only as an eye shows them, the weather here (as the Weather app has it, while it isn't too old),
        your prices (the Finance app's: fetched for them every few minutes), what's playing, the web page's
        address."""
        needs = self.dual_needs(show)
        info = {"clock24": self.setting("clock") == "24-hour", "fahrenheit": self.setting("units") == "°F",
                "message": self.dual_message(), "message_at": self.dual_said_at, "timer": self.dual_timer}
        wall = time.time()
        if "weather" in needs:
            info["weather"] = self.dual_weather(wall)
        if "prices" in needs:
            info["prices"] = self.oled_prices(wall)
        if "playing" in needs:
            info["playing"] = self.dual_playing()
        if "url" in needs:
            info["url"] = self.dual_page()
        return info

    def dual_weather(self, wall):
        """The weather here for them: how warm, its words, its picture, today's high and low (once it's fetched, and
        while it isn't too old)."""
        w = getattr(self, "weather", None)
        now = self.oled_weather(wall)
        if w is None or now is None:
            return None
        temp, words, icon = now
        today = time.strftime("%Y-%m-%d", time.localtime(wall))
        day = next((d for d in (w.data or {}).get("days") or [] if d.get("date") == today), None)
        return {"temp": temp, "words": words, "icon": icon, "hi": self.deg(day["hi"]) if day else "",
                "lo": self.deg(day["lo"]) if day else ""}

    def dual_playing(self):
        """What's playing, for them: its name, who by, where it is in it (as it was just now: at, media mode's clock),
        how long it is, whether it's paused. None while nothing is."""
        cur, meta = self.cur, self.meta or {}
        if not (self.proc and cur):
            return None
        pos = self.plex_now() if self.kind == "plex" else self.pos
        return {"title": meta.get("song") or meta.get("title") or cur.get("title", ""),
                "artist": meta.get("artist") or cur.get("sub", ""), "pos": round(float(pos or 0.0), 1),
                "at": time.monotonic(), "length": meta.get("length") or cur.get("dur") or 0,
                "paused": bool(self.paused)}

    def dual_page(self):
        """The web page's address, by number (for its QR code: a phone can open it), looked at now and then."""
        now = time.monotonic()
        if now - self.dual_url_at >= URL_EVERY:
            self.dual_url_at = now
            try:
                by_name, by_number, _ = self.web_addresses()
                self.dual_url = by_number or by_name
            except Exception:
                self.dual_url = ""
        return self.dual_url

    def dual_message(self):
        v = self.setting("dual_message")
        return v if isinstance(v, str) else ""

    def dual_somewhere(self, view):
        """A message or a timer, just set: on an eye of its own if neither shows it (the right one, unless the right's
        showing the other of the two)."""
        sides = ("dual_left", "dual_right")
        if any(self.dual_setting(k) == view for k in sides):
            return
        key = "dual_left" if self.dual_setting("dual_right") in ("Message", "Timer") else "dual_right"
        self.set_setting(key, view)

    # -- the music, as they dance to it --------------------------------------------------------------------------------
    def dual_beats_wanted(self):
        """They're lit and dancing (or an eye shows what's playing): music on party mode's player, which says when
        each beat's heard and how loud it is."""
        return self.dual is not None and (self.dual_setting("dual_dance") != "Off" or "Now playing" in (
            self.dual_setting("dual_left"), self.dual_setting("dual_right")))

    def music_beat(self, t, strength, part="bass"):
        """(Party mode's player, as it plays.) A beat, heard at t (its clock): your LED backlights' (screens/glow.py)
        and the eyes'."""
        self.glow_beat(t, strength, part)
        e = self.dual
        if e is not None and part == "bass":
            if self.party is not None and not self.party.get("lead"):
                t -= self.party_clock() - time.monotonic()   # (the leader's clock, as this one's)
            e.beat(t, strength)

    def music_sound(self, pcm, t, gain):
        """(...) What it plays, as it's heard: the OLED's bars (screens/oled.py), and how loud it is, for the eyes."""
        self.oled_heard(pcm, t, gain)
        e = self.dual
        if e is None or not self.dual_beats_wanted():
            return
        if self.party is not None and not self.party.get("lead"):
            t -= self.party_clock() - time.monotonic()
        a = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
        if len(a):
            rms = float(np.sqrt(np.mean(a * a))) / 32768.0
            e.sound(t, min(1.0, rms / max(gain, QUIET_GAIN) * LOUD))

    def dual_catch(self):
        """They've just started dancing (or showing what's playing): music that's playing on the plain player is moved
        to party mode's, from where it is (the OLED's way: screens/oled.py)."""
        if self.dual_beats_wanted():
            self.oled_catch()

    def dual_accent(self):
        """The accent colour, as Settings > Appearance has it (as it is on a dark page: your own, if it's Custom)."""
        return tuple(accent_for(self.setting("accent"), "Dark"))

    def dual_set(self, key, value):
        """One of Library > Eyes' settings picked (the web page's): kept, and the eyes told at once."""
        wanted = self.dual_beats_wanted()
        self.set_setting(key, value)
        self.dual_seen = 0.0
        self.dual_tick(time.monotonic())
        if self.dual_beats_wanted() and not wanted:
            self.dual_catch()

    # -- the web page's Library > Eyes ---------------------------------------------------------------------------------
    def dual_status(self, row):
        if self.dual_note:
            restart = self.dual_note == RESTART
            row.update(status="Restart the Pi to turn its SPI on" if restart else self.dual_note,
                       tone="" if restart else "bad")

    def web_dual_rows(self):
        """Library > Eyes' rows, on the web page (a Pi that can have the module): as Settings rows are."""
        if not self.dual_can():
            return []
        on = dict(key="dualeye", label="Eyes", kind="choice", value="On" if self.dual_on() else "Off",
                  choices=["Off", "On"], note=DUAL_WIRING)
        self.dual_status(on)
        rows = [on]
        for key, label, choices in DUAL_ROWS:
            row = dict(key=key, label=label, kind="choice", value=self.dual_setting(key), choices=list(choices))
            if key == "dual_mood":
                row["note"] = "The Bot's: as its face looks."
            elif key == "dual_colour":
                bot = dict(FACE_COLOURS).get(self.bot_colour(), FACE_COLOURS[0][1])
                row["colours"] = dict({THE_ACCENT: "#%02x%02x%02x" % self.dual_accent(), BOTS: "#%02x%02x%02x" % bot},
                                      **{n: "#%02x%02x%02x" % c for n, c in IRIS_COLOURS.items()})
                row["note"] = "The first: the accent colour. The second: the Bot's own, as its Character has it."
            elif key == "dual_turn_l":
                row["note"] = "Clockwise, for however the module sits."
            rows.append(row)
            if key == "dual_blink":
                rows.append({"key": "dual_wink", "label": "Blink now", "kind": "buttons",
                             "buttons": [["both", "Both"], ["left", "Left"], ["right", "Right"]],
                             "disabled": self.dual is None})
            elif key == "dual_right":
                rows.append({"key": "dual_message", "label": "Message", "kind": "text", "value": self.dual_message(),
                             "max": MESSAGE_MOST, "button": "Show", "placeholder": "Something to say",
                             "note": "On an eye set to Message (it takes one, if neither is)."})
                left = self.dual_timer_left()
                rows.append({"key": "dual_timer", "label": "Timer", "kind": "buttons",
                             "buttons": [[str(m), f"{m} min"] for m in TIMERS] + [["0", "Stop"]],
                             "note": f"{left} left." if left else "On an eye set to Timer (it takes one, if "
                                                                  "neither is)."})
            elif key == "dual_dance":
                row["note"] = "To the music this Pietato plays."
        rows.append({"key": "dual_test", "label": "Which is which", "kind": "action", "button": "Show it",
                     "note": "L on the left eye, R on the right, each with a bar along its top.",
                     "disabled": self.dual is None})
        if self.dual_note == RESTART:
            rows.append({"key": "dual_reboot", "label": "", "kind": "action", "button": "Restart the Pi",
                         "confirm": "The Pi restarts, with SPI on for the eyes."})
        return rows

    def web_set_dual_wink(self, value, cmd):
        if value not in ("both", "left", "right"):
            return {"error": "Both, left or right"}
        if self.dual is None:
            return {"error": "Turn the eyes on first"}
        self.dual.blink(value)
        return {"ok": True}

    def web_set_dual_message(self, value, cmd):
        if not isinstance(value, str) or len(value) > MESSAGE_MOST:
            return {"error": f"Up to {MESSAGE_MOST} characters"}
        self.set_setting("dual_message", value.strip())
        self.dual_said_at = time.monotonic()
        if value.strip():
            self.dual_somewhere("Message")
        self.dual_seen = 0.0
        self.dual_tick(time.monotonic())
        return {"ok": True, "said": "Shown on the eyes" if value.strip() else "Message cleared"}

    def web_set_dual_timer(self, value, cmd):
        """A timer, from the web page's buttons: so many minutes from now (0: stopped)."""
        try:
            mins = int(str(value))
        except (TypeError, ValueError):
            mins = -1
        if not 0 <= mins <= TIMER_MOST:
            return {"error": f"From 0 to {TIMER_MOST} minutes"}
        if mins == 0:
            self.dual_timer = None
            said = "Timer stopped"
        else:
            self.dual_timer = {"end": time.monotonic() + mins * 60, "total": mins * 60}
            self.dual_somewhere("Timer")
            said = f"{mins} minute timer"
        self.dual_seen = 0.0
        self.dual_tick(time.monotonic())
        return {"ok": True, "said": said}

    def dual_timer_left(self):
        """How long the timer has left ("4:32"), or "" while there's none running."""
        t = self.dual_timer
        if not t:
            return ""
        left = int(t["end"] - time.monotonic() + 0.999)
        if left <= 0:
            return ""
        mins, secs = divmod(left, 60)
        return f"{mins // 60}:{mins % 60:02d}:{secs:02d}" if mins >= 60 else f"{mins}:{secs:02d}"

    def web_set_dual_test(self, value, cmd):
        if self.dual is None:
            return {"error": "Turn the eyes on first"}
        self.dual.test()
        return {"ok": True, "said": "L on the left eye, R on the right"}

    def web_set_dual_reboot(self, value, cmd):
        if self.dual_note != RESTART:
            return {"error": "It doesn't need restarting"}
        self.soon(lambda: self.system_do("reboot"))
        return {"ok": True, "said": "Restarting"}

    def web_dual(self):
        """(The web page's thread: it only reads, and tries again if the main loop changed something under it.)"""
        for _ in range(3):
            try:
                return self.web_dual_now()
            except (RuntimeError, IndexError, KeyError, AttributeError, TypeError):
                time.sleep(0.02)
        return self.web_dual_now()

    def web_dual_now(self):
        """Library > Eyes: whether they're lit (and why not), how many pictures of them there have been (the page asks
        for the picture as that changes), and their settings."""
        e = self.dual
        status = self.dual_note or ("" if e is not None else "Off")
        return {"can": self.dual_can(), "on": e is not None, "status": status, "warn": bool(self.dual_note)
                and self.dual_note != RESTART, "shown": e.sent if e is not None else 0, "rows": self.web_dual_rows()}

    def web_dual_pic(self):
        """The web page's picture of them (a PNG), or None while they're dark."""
        e = self.dual
        return e.picture() if e is not None else None
