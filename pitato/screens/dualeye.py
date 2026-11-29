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
Waveshare HATs' own does."""
import errno
import os
import time

from ..dualeye import DUAL_SPI, IRIS_COLOURS, MOODS, PI_MODEL, PUPILS, STYLES, Eyes, LIDS, fps_for, panels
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
    ("dual_bright", "Brightness", DUAL_BRIGHTS),
    ("dual_turn_l", "Left eye turned", DUAL_TURNS),
    ("dual_turn_r", "Right eye turned", DUAL_TURNS),
    ("dual_mirror_l", "Left eye mirrored", ["Off", "On"]),
    ("dual_mirror_r", "Right eye mirrored", ["Off", "On"]),
    ("dual_swap", "Left and right swapped", ["Off", "On"]),
)
DUAL_KEYS = {k for k, _, _ in DUAL_ROWS}
DUAL_DEFAULT = {"dual_mood": BOTS, "dual_colour": THE_ACCENT, "dual_style": "Human", "dual_lids": "Dark",
                "dual_pupils": "Round", "dual_blink": "On", "dual_bright": "100%", "dual_turn_l": "0°",
                "dual_turn_r": "0°", "dual_mirror_l": "Off", "dual_mirror_r": "Off", "dual_swap": "Off"}
BOT_MOODS = {"idle": "Normal", "happy": "Happy", "sad": "Sad", "cool": "Cool", "curious": "Curious",
             "sleepy": "Sleepy", "thinking": "Normal", "listening": "Normal", "talking": "Normal",
             "alert": "Surprised"}   # the Bot's face's looks (face.py's), as the eyes' moods
BOT_GAZE = {"thinking": (-0.55, -0.6), "listening": (0.0, 0.0), "talking": (0.0, 0.05)}   # ...where they look, held
BOT_PUPIL = {"listening": 0.8}                                                           # ...and their pupils
DUAL_TICK = 0.1              # seconds between looks at how they're to look (the Bot's face, their settings)
DUAL_NOTES = {errno.EBUSY: "Its pins are in use", errno.ENODEV: "No GPIO here"}
DUAL_WIRING = ("Waveshare's 0.71inch DualEye LCD Module on the Pi's pins: VCC to 3.3V, GND to GND, DIN to GPIO 10, "
               "CLK to GPIO 11, CS1 to GPIO 8, CS2 to GPIO 7, DC to GPIO 25, RST1 to GPIO 27, RST2 to GPIO 22, BL1 to "
               "GPIO 24, BL2 to GPIO 23.")
RESTART = "Restart the Pi"   # its note, with SPI just turned on in config.txt (screens/oled.py's own)


class DualEyeScreen:
    """Settings > Screen > Waveshare DualEye, the web page's Library > Eyes, and the eyes themselves."""
    dual = None              # the eyes, lit (dualeye.Eyes)
    dual_note = ""           # why they aren't lit ("" when they are, or they're off)
    dual_restart = False     # SPI turned on in config.txt for them: the Pi needs restarting
    dual_seen = 0.0          # when how they're to look was last looked at
    dual_wanted = None       # ...and what it was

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
        return dict(mood=mood, iris=tuple(rgb), style=self.dual_setting("dual_style"),
                    lids=self.dual_setting("dual_lids"), pupils=self.dual_setting("dual_pupils"),
                    blinks=self.dual_setting("dual_blink") == "On",
                    bright=int(self.dual_setting("dual_bright").rstrip("%")),
                    turn=(degrees[self.dual_setting("dual_turn_l")], degrees[self.dual_setting("dual_turn_r")]),
                    mirror=(self.dual_setting("dual_mirror_l") == "On", self.dual_setting("dual_mirror_r") == "On"),
                    swap=self.dual_setting("dual_swap") == "On", gaze=gaze, pupil=pupil)

    def dual_accent(self):
        """The accent colour, as Settings > Appearance has it (as it is on a dark page: your own, if it's Custom)."""
        return tuple(accent_for(self.setting("accent"), "Dark"))

    def dual_set(self, key, value):
        """One of Library > Eyes' settings picked (the web page's): kept, and the eyes told at once."""
        self.set_setting(key, value)
        self.dual_seen = 0.0
        self.dual_tick(time.monotonic())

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
