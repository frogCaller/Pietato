"""Settings > Screen > HATs > 1.69 LCD or Whisplay (pitato/lcd.py, screens/hats.py): a 1.69 inch colour LCD on this
Pi's pins, Waveshare's 1.69inch LCD Module (wired as Waveshare wires it) or the screen of PiSugar's Whisplay HAT,
showing what its row's set to: bars that move with your music, the time, the weather, your prices, the Bot's face, or
each of those four in turn. Only on a Pi with its pins free, as the OLED HAT (screens/oled.py): one on a TV or
monitor, or with no screen at all (the web page's Settings has it then), not one in a GPi Case, a PC or a handheld.
It's on the Pi's SPI and pins that the OLED HAT, the e-ink HAT, the DualEye module and an LED backlight's LEDs use
too: one of them at a time, so turning it on turns whichever of those is on off (and turning one of those on turns it
off). The first time, the Pi's SPI is turned on in config.txt (if it isn't), and it's lit after a restart. With
SPI on and the screen's own part of it missing, something else has it (the kernel's own driver for such a screen,
set up in config.txt, say): that's said, and config.txt's left alone.
It's lit once its row's stayed on it a moment, not as the row goes past it on the way to another: its pins aren't
touched till then (the two boards' pins aren't the same, and the wrong ones would be some other part of the board),
and whatever was on them is left as it was till then too.
The bars are the music player's sound, as the OLED's are: with them picked, a song or a station plays through party
mode's player (party.py: it knows when each bit of it is heard) and is shown as it's heard; a song that's playing as
they're picked is moved over to it, from where it is. With no music for a while, the time, so it isn't left empty.
A picture stays up whatever plays: the time and the date, the weather here with the next three days (the Weather
app's, while it isn't too old: else the time), your stocks' and coins' prices (the Finance app's, a few at a time), or
the Bot's face (as its Character has it, in its own colours: it blinks and glances about). What's drawn is in the
accent colour (Settings > Appearance).
Menus and games, its last choice, makes it this Pietato's own screen (lcd.py's LcdFb, where media mode's Framebuffer
would be) on a Pi with no other: nothing on HDMI. The menus are on it, small, and a game plays on it; a controller
works them (USB or Bluetooth), or the web page. What draws on a screen for itself can't draw there (a video, Apps'
programs, Chromium), and says so. With a TV plugged in the menus stay on the TV, and it's dark; one plugged in later
takes them from it (not in the middle of a game). It's lit as media mode starts, and dark when that's left.
One more row while it's on: Rotate, for a screen that sits on its side or the other way up. On a Whisplay HAT: Light,
its coloured light flashed on each beat of your music; Light colour, the accent's or your own (red, green and blue
sliders, as Accent color's: a mix of them made by switching each on and off as a flash goes, lcd.py's Blinker); and its
button, held while you talk to your bot (as the Bot page's Talk to it: let go, and it's sent; pressed and let go, it
listens till you stop)."""
import errno
import glob
import os
import time

from ..asyou import as_you
from ..config import EINK_CHOICES, HATS, LCD_CHOICES, LED_PARTS, OLED_CHOICES, SETTINGS_PAGES, TURN_DEGREES
from ..face import face_colours, face_state, face_wait
from ..glow import PI_MODEL
from ..lcd import (BOARD_NAMES, LCD_SPI, PRICE_ROWS, Blinker, Button, LcdFb, LcdShow, fps_for, lcd_face, lcd_prices,
                   lcd_size, lcd_time, lcd_weather, light_levels, panel)
from ..theme import CUSTOM, rgb_of, rgb_text
from ..screen import NoScreen
from ..system import read_file
from .oled import OLED_SETTLE, QUIET_TURN, RESTART

LCD_OFF, LCD_BARS, LCD_TURN, LCD_MENUS = LCD_CHOICES[0], LCD_CHOICES[1], LCD_CHOICES[-2], LCD_CHOICES[-1]
WHISPLAY = BOARD_NAMES[1]         # the HAT with a light and a button of its own
LIGHT_BEAT = "On beat"            # its Light row's (Off, or this)
BUTTON_HOLD = 0.4                 # seconds its button's held for, at least, to be held while you talk (let go: sent)
LIGHT_FOR = {"Blue": (0, 0, 1), "Teal": (0, 1, 1), "Green": (0, 1, 0), "Purple": (1, 0, 1), "Pink": (1, 0, 1),
             "Red": (1, 0, 0), "Gold": (1, 1, 0), "White": (1, 1, 1)}   # its light in each accent colour, as near as
                                    # it gets: red, green and blue each on or off (your own: the named one nearest it)
LCD_PICTURES = tuple(LCD_CHOICES[2:-1])  # a picture in place of its bars, whatever plays: Time to Face, Each in turn
LCD_HATS = tuple(HATS[-len(BOARD_NAMES):])   # its two boards, as Settings > Screen > HATs names them
LCD_LABEL = next(label for key, label, _ in SETTINGS_PAGES["hats"] if key == "lcd")   # (its rows' names: Settings >
LCD_TURN_LABEL = next(label for key, label, _ in SETTINGS_PAGES["hats"] if key == "lcd_turn")   # Screen > HATs')
LCD_NOTES = {errno.EBUSY: "Its pins are in use", errno.ENODEV: "No GPIO here"}
SPI_TAKEN = "Its SPI is in use"   # its note: the Pi's SPI is on, but something else has the screen's part of it
TV_HAS = "A TV has the menus"     # ...or it's set to Menus and games, with a screen plugged in: they're on that
LCD_SETTLE = 1.0             # seconds its row's stayed on it before it's lit (not as the row's gone past it)
LCD_LOOK = 2.0               # seconds between looks at whether its weather and prices are due, and its colour
PAGE_SECS = 8.0              # Prices: each lot of them this many seconds


class LcdScreen:
    """Settings > Screen > HATs > 1.69 LCD or Whisplay, and the screen it lights."""
    lcd = None               # the screen, lit (lcd.LcdShow): its bars, or a picture
    lcd_note = ""            # why it isn't lit ("" when it is, or it's off)
    lcd_restart = False      # SPI turned on in config.txt for it: the Pi needs restarting
    lcd_due = 0.0            # just picked: when it's lit (0: not waiting to be)
    lcd_key = None           # the picture it showed last, and what it was made from
    lcd_img = None
    lcd_said = False         # (what went wrong drawing it: said once)
    lcd_seen = 0.0           # when its weather, its prices and its colour were last looked at
    lcd_catch_at = 0.0       # its bars just picked: when music that's playing is moved over for them (0: not)
    lcd_blink = None         # a Whisplay HAT's light (lcd.Blinker), while it's lit
    lcd_press = None         # ...and its button (lcd.Button)
    lcd_pressed = 0.0        # ...when it was pressed to talk to your bot (0: it isn't)

    def lcd_menus(self):
        """It's set to be this Pietato's own screen (its What it shows row: Menus and games)."""
        return self.lcd_shows() == LCD_MENUS

    def lcd_screen(self):
        """It is this Pietato's screen: the menus are on it, and a game plays on it."""
        return isinstance(self.fb, LcdFb)

    def lcd_lit(self):
        """It's lit: showing its bars or a picture, or as this Pietato's screen."""
        return self.lcd is not None or self.lcd_screen()

    def no_video(self):
        """There's nowhere here for what draws on a screen for itself (a video, Apps' programs, Chromium): no screen
        at all, or a 1.69 inch LCD as this Pietato's (only Pietato draws on that)."""
        return self.no_screen() or self.lcd_screen()

    def terminal_can(self):
        """The terminal can be gone to from the menus (the home screen's Y; HOME and ◀). Not from a 1.69 inch LCD
        that's this Pietato's screen: it can't show the terminal, and would go dark with nothing to say how to get
        back. Said, then. (The web page's own way there still works: it's the way back, too.)"""
        if not (self.active and self.lcd_screen()):
            return True
        self.toast("This screen can't show the terminal", 4)
        return False

    # -- the Whisplay HAT's light and button --------------------------------------------------------------------------
    def lcd_led_on(self):
        """Its light's to flash on the beat: Light, On beat, on a Whisplay HAT that's lit."""
        return (self.setting("lcd_led") == LIGHT_BEAT and self.lcd_board() == WHISPLAY
                and self.lcd_blink is not None)

    def lcd_led_pick(self, value):
        """Its Light row: Off, or On beat. Music that's playing is moved to party mode's player, which finds its
        beats (as for the bars)."""
        wanted = self.lcd_wanted()
        self.set_setting("lcd_led", LIGHT_BEAT if value == LIGHT_BEAT else "Off")
        if self.lcd_wanted() and not wanted:
            self.oled_catch()

    def lcd_beat(self, t, strength):
        """(Party mode's player, as it plays.) A beat, heard at t (its clock): the light flashes then, in the accent
        colour (as near as it gets: LIGHT_FOR)."""
        blink = self.lcd_blink
        if blink is None or not self.lcd_led_on():
            return
        if self.party is not None and not self.party.get("lead"):
            t -= self.party_clock() - time.monotonic()   # (the leader's clock, as this one's)
        blink.flash(t, self.lcd_led_levels())

    def lcd_led_rgb(self):
        """Its light's own colour (Light colour: Custom): red, green and blue, 0 to 255 (the accent's till it's
        set)."""
        return rgb_of(self.setting("lcd_led_rgb")) or tuple(self.dual_accent())

    def lcd_led_levels(self):
        """Its light's colour for a flash: the accent's (as near as it gets: LIGHT_FOR), or your own (Custom: a mix of
        red, green and blue, as the light makes it)."""
        if self.setting("lcd_led_colour") == CUSTOM:
            return light_levels(self.lcd_led_rgb())
        return LIGHT_FOR.get(self.accent_shared(), (1, 1, 1))

    def lcd_led_swatch(self):
        """Its light's colour, to see on a screen (Light colour's dot): your own as you set it, or the accent's as the
        light shows it (each of red, green and blue all on or off)."""
        if self.setting("lcd_led_colour") == CUSTOM:
            return tuple(int(v) for v in self.lcd_led_rgb())
        return tuple(255 * int(v) for v in LIGHT_FOR.get(self.accent_shared(), (1, 1, 1)))

    def lcd_led_colour_pick(self, value):
        """Its Light colour row: Accent, or Custom (your own: the accent's, the first time). Flashed once in it."""
        if value == CUSTOM and not rgb_of(self.setting("lcd_led_rgb")):
            self.set_setting("lcd_led_rgb", rgb_text(self.dual_accent()))
        self.set_setting("lcd_led_colour", CUSTOM if value == CUSTOM else "Accent")
        self.lcd_led_show()

    def lcd_led_part(self, key, value):
        """One of its own colour's sliders (LED_PARTS): its red, green or blue, 0 to 255. Flashed once in it."""
        rgb = list(self.lcd_led_rgb())
        rgb[[k for k, _ in LED_PARTS].index(key)] = max(0, min(255, int(value)))
        self.set_setting("lcd_led_rgb", rgb_text(rgb))
        self.lcd_led_show()

    def lcd_led_show(self):
        """Its light flashed once, now, in its colour (just picked: to see it)."""
        if self.lcd_blink is not None:
            self.lcd_blink.flash(time.monotonic(), self.lcd_led_levels())

    def lcd_hat_start(self, screen):
        """A Whisplay HAT just lit: its light (dark till a beat), and its button."""
        self.lcd_hat_stop()                            # (none left from before)
        self.lcd_blink = Blinker(screen, run=getattr(self, "lcd_run", True))
        try:
            self.lcd_press = getattr(self, "lcd_button_make", Button)(self.lcd_button_heard)
        except OSError as ex:                          # (PiSugar's own service has it, say: no button, all else as
            self.lcd_press = None                      #  ever)
            print(f"lcd: its button: {ex}", flush=True)

    def lcd_hat_stop(self):
        """...and put out (before its screen is: they share their pins). Its button held: let go."""
        for name in ("lcd_press", "lcd_blink"):
            part = getattr(self, name, None)
            setattr(self, name, None)
            if part is not None:
                part.close()
        if self.lcd_pressed:
            self.lcd_pressed = 0.0
            self.ears.let_go()

    def lcd_button_heard(self, down):
        """(Its thread.) Its button pressed (down) or let go: the main loop's to do."""
        self.soon(lambda: self.lcd_button(down))
        self.wake()

    def lcd_button(self, down):
        """Its button: pressed, what you say next goes to your bot, as after its wake phrase (the Bot page's Talk to
        it); held while you talk, letting go sends it at once; pressed and let go, it listens till you stop. While the
        bot's talking, it stops it first. Why it can't listen, said."""
        now = time.monotonic()
        if not self.lcd_pressed and (self.walkie_page() or not down):   # (Home > Walkie-talkie: it's its button)
            if down:
                self.press("a")
            else:
                self.walkie_let_go("a")
            return
        if not down:
            pressed, self.lcd_pressed = self.lcd_pressed, 0.0
            if pressed:                                # (what's said goes to the bot: held, as it's let go)
                self.ears.let_go(now - pressed >= BUTTON_HOLD)
            return
        self.lcd_pressed = 0.0
        if not self.active:                            # (the terminal's: it doesn't listen then)
            return
        self.stir()                                    # (the screen awake, if it was resting)
        if self.friend.busy:
            self.toast("Still thinking about the last one", 2)
        elif not self.ears.on:
            self.toast(self.lcd_deaf_why(), 4)
        else:
            if self.voice.speaking:
                self.voice.stop()
            if self.ears_busy():                       # (a game, a program: it would hear that instead)
                self.toast("Your bot can't listen just now", 3)
            elif self.ears.wake_now(hold=True):
                self.lcd_pressed = now
            else:
                self.toast(self.ears.error or "It isn't listening yet", 3)
        self.dirty = True

    def lcd_button_listens(self):
        """A Whisplay HAT is the HAT here: your bot listens by its button alone, no wake phrase (listen.py's
        run_button), Vosk's model loaded only while it's used: a Pi Zero's memory isn't spent on it the whole time."""
        return self.hat_now() == WHISPLAY

    def lcd_deaf_why(self):
        """Why your bot isn't listening, for its button: Listens off, no microphone, or Vosk not here (yet)."""
        self.friend.load(self.friend_files())          # (bot.txt as it is now)
        if self.bot_listen_mode() == "off":
            return "Turn on Settings > Bot > Listens"
        if self.bot_ear() is None:
            return "No microphone to hear you with"
        return self.listen_refused("on") or self.ears.status() or "It isn't listening yet"

    def lcd_game_on(self):
        """(The LCD's own thread asks, while it's this Pietato's screen.) A game has the screen: True; False while its
        menu's up, or anything else of the menus' is; None with no game at all."""
        if self.game is None:
            return None
        return self.view == "game"

    def lcd_game_fb(self):
        """Where a game draws while the LCD's this Pietato's screen (GameRun.start's fb: screens/games.py's
        game_where): a file of its own, the game's to write in; None on any other screen. OSError: it can't be
        made."""
        if not self.lcd_screen():
            return None
        return self.fb.game_screen(as_you()[1])        # (the game runs as you, not root: the file's yours)

    def lcd_can(self):
        """A 1.69 inch LCD can go on this one: where an OLED HAT can (a Pi with its pins free)."""
        return self.oled_can()

    def lcd_board(self):
        """Which of the two it is, as it's set (Settings > Screen > HATs): one of LCD_HATS."""
        v = self.setting("lcd_board")
        return v if v in LCD_HATS else LCD_HATS[0]

    def lcd_shows(self):
        """What it's set to show (its What it shows row): one of its choices (Off: it isn't the HAT)."""
        v = self.setting("lcd")
        return v if v in LCD_CHOICES else LCD_OFF

    def lcd_turn(self):
        """How far it's turned (its Rotate row): degrees, clockwise."""
        return TURN_DEGREES.get(self.setting("lcd_turn"), 0)

    def lcd_bars(self):
        """It's lit, and set to its bars."""
        return self.lcd is not None and self.lcd_shows() == LCD_BARS

    def lcd_wanted(self):
        """It's showing its bars, or its light's to flash on the beat: music plays on party mode's player, which says
        when each bit of it is heard, and each beat."""
        return self.lcd_bars() or self.lcd_led_on()

    def lcd_fault(self):
        """Why it's dark when it should be lit ("": it's lit, or it's off; or a TV has the menus it would have,
        which is no fault, and is said as it's picked)."""
        return "" if self.lcd_note == TV_HAS else self.lcd_note

    def lcd_value(self):
        """Its row in Settings: what it's set to, or why it's dark when it should be lit."""
        return self.lcd_fault() or self.lcd_shows()

    def lcd_taken(self):
        """What has its pins just now (the LED backlight, the OLED, the e-ink or the eyes), said; "" for nothing."""
        if self.glow_setting("glow_on") == "On":
            return "The LED backlight has its pin"
        if self.oled is not None or self.oled_shows() != OLED_CHOICES[0]:
            return "The OLED has its pins"
        if self.eink_lit() or self.eink_shows() != EINK_CHOICES[0]:
            return "The e-ink has its pins"
        if self.dual is not None or self.dual_on():
            return "The eyes have its pins"
        return ""

    def lcd_waits(self):
        """It's just been picked, and isn't lit yet (its row may be on its way past: screens/hats.py's hat_now)."""
        return bool(self.lcd_due)

    def lcd_pick(self, value):
        """What it shows picked, here or on the web page (Off: it isn't the HAT any more, and goes dark). On (from
        Off): lit once the row's stayed on it a moment (lcd_tick's lcd_light: whatever has its pins goes off then, not
        before). Its bars: they come up once (so you can tell it's lit), and music that's playing is shown from where
        it is. A picture: shown at once. Menus and games, or back from that to one of its own pictures: dark, then
        lit anew a moment on, as what it's to be."""
        was = self.lcd_shows()
        self.set_setting("lcd", value)
        if value in LCD_CHOICES[1:]:
            self.set_setting("lcd_was", value)         # (what it shows when it's the HAT picked again: screens/hats.py)
        self.lcd_catch_at = 0.0
        if self.lcd_shows() == LCD_OFF:
            self.lcd_stop()
            return
        if (was == LCD_MENUS) != self.lcd_menus():     # (its own pictures, or Pietato's: not lit the same way)
            self.lcd_stop()
        if not self.lcd_lit():                         # (lit in a moment: lcd_tick, once the row's stayed here)
            self.lcd_due = time.monotonic() + getattr(self, "lcd_settle", LCD_SETTLE)
            return
        if self.lcd is not None:
            self.lcd_shown()

    def lcd_shown(self):
        """What it shows, just picked or just lit: its bars up once (and the music moved over for them, in a moment);
        a picture, now."""
        self.lcd_key = None
        if self.lcd_bars():
            self.lcd.hello()
            self.lcd_catch_at = time.monotonic() + OLED_SETTLE
        self.lcd.poke()

    def lcd_board_pick(self, board):
        """One of the two boards picked as the HAT (screens/hats.py's hat_pick): the other one's pins are let go of,
        and this one shows what the LCD showed last (its bars, the first time)."""
        if board not in LCD_HATS:
            return
        if board != self.lcd_board():
            self.lcd_stop()                            # (the other board's pins: not this one's)
            self.set_setting("lcd_board", board)
        was = self.setting("lcd_was")
        self.lcd_pick(was if was in LCD_CHOICES[1:] else LCD_BARS)

    def lcd_turn_pick(self, value):
        """Its Rotate row picked, here or on the web page: kept, and what it shows drawn that way up from now."""
        self.set_setting("lcd_turn", value if value in TURN_DEGREES else "Off")
        self.lcd_key = None
        o = self.lcd
        if o is not None:
            o.turned(self.lcd_turn())
        if self.lcd_screen():                          # (the menus: another shape, that way up; a game that's on
            self.fb.turned(self.lcd_turn())            # stays as it is, and is turned the next time it starts)
            self.forget_drawn()
            self.fine_scale()
            self.dirty = True

    def lcd_light(self):
        """(lcd_tick, a moment after it was picked.) An LED backlight on this Pi's own pin goes off for it, as does an
        OLED HAT, an e-ink HAT or the DualEye module's eyes (the same pins); then it's lit, if it can be; and what
        went off for it, or why it can't be, said."""
        said = ""
        if self.glow_setting("glow_on") == "On":
            self.glow_pick("glow_on", "Off")
            said = "The LED backlight is off: the LCD uses its pin"
        if self.oled_shows() != OLED_CHOICES[0]:
            self.oled_pick(OLED_CHOICES[0])
            said = "The OLED is off: the LCD uses its pins"
        if self.eink_drop():
            said = "The e-ink is off: the LCD uses its pins"
        if self.dual_drop():
            said = "The eyes are off: the LCD uses their pins"
        self.lcd_start()
        if self.lcd_lit():
            if self.lcd is not None:
                self.lcd_shown()
            if said:
                self.toast(said, 4)
        elif self.lcd_note == TV_HAS:
            self.toast("The LCD has the menus when no TV is plugged in", 5)
        elif self.lcd_note == RESTART:
            self.toast("Restart the Pi to turn its SPI on for the LCD", 5)
        elif self.lcd_note:
            self.toast(f"The LCD can't be lit: {self.lcd_note[0].lower()}{self.lcd_note[1:]}", 5)

    def lcd_start(self):
        """The screen lit (Settings > Screen > HATs: 1.69 LCD or Whisplay), if it can be. The Pi's SPI not on: turned
        on in config.txt, for the next start. Set to Menus and games: only with media mode up and no other screen
        (media.py's enter starts it then), as this Pietato's own."""
        if self.lcd_lit() or self.lcd_shows() == LCD_OFF or not self.lcd_can():
            return
        if self.lcd_menus() and self.fb is None:       # (media mode isn't up: lit as it starts)
            return
        self.lcd_due = 0.0
        self.lcd_note = self.lcd_taken()               # (both set, somehow: the other keeps the pins)
        if self.lcd_note:
            return
        if self.lcd_menus() and not self.no_screen():  # (a TV's plugged in: the menus are its)
            self.lcd_note = TV_HAS
            return
        spi = getattr(self, "lcd_spi", LCD_SPI)
        if not os.path.exists(spi) and [p for p in glob.glob(spi[:-1] + "*") if p != spi]:
            self.lcd_note = SPI_TAKEN                  # (the SPI's other chip select is there, so SPI's on: a driver
            print(f"lcd: not lit: no {spi}, though SPI's on (another driver has it)", flush=True)   # of the kernel's
            return                                     # has this one, as config.txt has it: a screen set up there)
        if not os.path.exists(spi):
            try:
                self.lcd_restart = self.oled_spi_on() or self.lcd_restart
            except OSError as ex:
                print(f"lcd: couldn't turn SPI on in config.txt ({ex})", flush=True)
            restart = (self.lcd_restart or self.oled_restart or self.eink_restart or self.dual_restart
                       or self.glow_restart)
            self.lcd_note = RESTART if restart else "No SPI here"
            print(f"lcd: not lit: no {spi}", flush=True)
            return
        board = self.lcd_board()
        try:
            screen = getattr(self, "lcd_panel", panel)(board, spi)   # (the tests' own screen)
        except OSError as ex:
            self.lcd_note = LCD_NOTES.get(ex.errno) or ex.strerror or "It didn't start"
            print(f"lcd: not lit: {ex}", flush=True)
            return
        if board == WHISPLAY:
            self.lcd_hat_start(screen)
            if self.lcd_led_on():                      # (its light on the beat: music that's playing moved over for
                self.lcd_catch_at = time.monotonic() + OLED_SETTLE   # it in a moment, as for its bars)
        if self.lcd_menus():                           # (this Pietato's own screen: the menus on it, from now)
            self.fb = LcdFb(screen, turn=self.lcd_turn(), game_on=self.lcd_game_on,
                            menus_run=getattr(self, "lcd_run", True))   # (its pictures sent from a thread of its own)
            self.rest_end()                            # (awake, if it was resting with nobody at the web page)
            self.forget_drawn()                        # (the menus are another size on it)
            self.fine_scale()
            self.dirty = True
            print(f"lcd: the {board}'s on ({spi}), as this Pietato's screen", flush=True)
            return
        self.lcd = LcdShow(screen, picture=self.lcd_picture, turn=self.lcd_turn(), tint=self.dual_accent(),
                           fps=fps_for(read_file(PI_MODEL)), run=getattr(self, "lcd_run", True))
        self.lcd_key = None
        print(f"lcd: the {board}'s on ({spi})", flush=True)

    def lcd_stop(self):
        """Dark, and its pins let go of. As this Pietato's screen: a game on it ends first (kept, as when it's left),
        and the menus are drawn for the web page alone again."""
        self.lcd_due, self.lcd_catch_at = 0.0, 0.0
        self.lcd_hat_stop()
        o, self.lcd = self.lcd, None
        if o is not None:
            o.close()
            print("lcd: the LCD's off", flush=True)
        if self.lcd_screen():
            if self.attract_on():
                self.attract_stop()
            if self.game is not None:
                self.game_end()
            fb, self.fb = self.fb, NoScreen()
            fb.close()
            self.screen_look = time.monotonic()        # (a TV: looked for again, as with no screen)
            self.forget_drawn()
            self.fine_scale()
            self.dirty = True
            print("lcd: the LCD's off: no screen here now", flush=True)
        self.lcd_note = ""

    def lcd_left(self, fb):
        """(media.py's screen_tick.) A TV's turned up and has the menus now: the LCD that had them (fb) is dark."""
        if isinstance(fb, LcdFb):
            self.lcd_hat_stop()
            fb.close()
            self.lcd_note = TV_HAS
            print("lcd: the LCD's off: a TV has the menus", flush=True)

    def lcd_drop(self):
        """Off at once (the LED backlight, the OLED, the e-ink or the eyes are to have its pins): True if it was on
        (not one only just picked and not lit yet: its row was on its way past)."""
        was = self.lcd_shows() != LCD_OFF and not self.lcd_waits()
        if self.lcd_shows() != LCD_OFF:
            self.set_setting("lcd", LCD_OFF)
        self.lcd_stop()
        return was

    def lcd_tick(self, now):
        """(Media mode's main loop.) Just picked, and its row's stayed on it: lit. Its bars just picked, and still:
        music that's playing on the plain player is moved to party mode's (the OLED's way: screens/oled.py). And every
        couple of seconds: the weather and your prices, while it shows them, fetched again when they're due; and the
        accent colour, as it's changed."""
        if self.lcd_due and now >= self.lcd_due:
            self.lcd_due = 0.0
            self.lcd_light()
        if self.lcd_catch_at and now >= self.lcd_catch_at:
            self.lcd_catch_at = 0.0
            if self.lcd_wanted():
                self.oled_catch()
        if now - self.lcd_seen < LCD_LOOK:
            return
        self.lcd_seen = now
        o = self.lcd
        if o is None:
            return
        tint = self.dual_accent()
        if tint != o.tint:
            o.tinted(tint)
        pick = self.lcd_shows()
        if pick in ("Weather", LCD_TURN):
            self.weather.refresh()                     # (only does anything when it's due)
        if pick in ("Prices", LCD_TURN):
            self.oled_prices_due()

    def lcd_heard(self, pcm, t, gain):
        """(Party mode's player, as it plays: screens/dualeye.py's music_sound.) Sound, its first sample heard at t
        (its clock: the leader's, in another's party), as loud as the volume's made it (gain)."""
        o = self.lcd if self.lcd_bars() else None      # (showing a picture: no bars to move)
        if o is None:
            return
        if self.party is not None and not self.party.get("lead"):
            t -= self.party_clock() - time.monotonic()  # (the leader's clock, as this one's)
        o.heard(pcm, t, gain)

    # -- what it shows -------------------------------------------------------------------------------------------------
    def lcd_face_colours(self):
        """The Bot's face's colour and what's behind it, as its Character has them."""
        try:
            return face_colours(self.bot_colour(), self.bot_back())
        except Exception:                              # (bot.txt as it can't be read: as it's always looked)
            return face_colours(None, None)

    def lcd_picture(self, now, quiet=True):
        """(The LCD's thread.) The picture it shows now in place of its bars, and how soon to ask again: (a picture,
        seconds: None for a quarter of a second), or None for its bars. What its row is set to, whatever plays: the
        time, the weather or your prices (the time instead, while there are none here that aren't too old), the
        Bot's face, or each in turn. Set to its bars: the time, once there's been no music for a while (quiet). Drawn
        for the glass as it's turned, and only as it changes."""
        try:
            pick = self.lcd_shows()
            if pick == LCD_BARS:
                if not quiet:
                    return None
                pick = "Time"                          # (no music for a while: not left empty)
            elif pick not in LCD_PICTURES:
                return None
            wall = getattr(self, "lcd_wall", time.time)()   # (the tests' own clock)
            size, tint = lcd_size(self.lcd_turn()), self.dual_accent()
            wx, prices = self.eink_weather(wall), self.oled_prices(wall)
            rows = PRICE_ROWS[size[0] > size[1]]
            pages = -(-len(prices) // rows)            # (your prices, a few at a time: PAGE_SECS each lot)
            at = wall % (pages * PAGE_SECS) if pages else 0.0
            if pick == LCD_TURN:                       # (each for its while: the prices a lot at a time, all of them)
                turn = ([("Time", QUIET_TURN)] + ([("Weather", QUIET_TURN)] if wx else [])
                        + ([("Prices", pages * PAGE_SECS)] if prices else []) + [("Face", QUIET_TURN)])
                at = wall % sum(secs for _, secs in turn)
                for pick, secs in turn:
                    if at < secs:
                        break
                    at -= secs
            if (pick == "Weather" and not wx) or (pick == "Prices" and not prices):
                pick = "Time"
            wait = None
            if pick == "Time":
                t = time.localtime(wall)
                ampm = "" if self.setting("clock") == "24-hour" else time.strftime("%p", t)
                key = ("time", size, tint, self.clock_text(t, ampm=False), ampm, time.strftime("%A", t),
                       time.strftime("%B ", t) + str(t.tm_mday))
            elif pick == "Weather":
                key = ("weather", size, tint) + wx
            elif pick == "Prices":
                page = int(at // PAGE_SECS) % pages
                key = ("prices", size, tint, tuple(prices[page * rows:(page + 1) * rows]))
            else:                                      # (the Bot's face, as it looks now: a blink, a glance)
                shape, lashes = self.oled_face()
                look = self.eink_look()
                opened, (gx, gy), _, _ = face_state(look, now)
                key = ("face", size, look, tuple(sorted(shape.items())), lashes, self.lcd_face_colours(),
                       round(opened, 2), round(gx, 2), round(gy, 2))
                wait = face_wait(look, now)
            if key != self.lcd_key:
                self.lcd_img = (lcd_time(size, *key[3:], tint=tint) if pick == "Time" else
                                lcd_weather(size, *key[3:], tint=tint) if pick == "Weather" else
                                lcd_prices(size, key[3], tint=tint) if pick == "Prices" else
                                lcd_face(size, look, shape, lashes, now, *key[5]))
                self.lcd_key = key
            return self.lcd_img, wait
        except Exception as ex:                        # (a font missing, say: its bars, as before; said once)
            if not self.lcd_said:
                self.lcd_said = True
                print(f"lcd: its picture: {ex!r}", flush=True)
            return None

    # -- the web page's Settings ---------------------------------------------------------------------------------------
    def web_lcd_row(self):
        """Its What it shows row in the web page's Settings (None where there can't be one)."""
        if not self.lcd_can() or self.lcd_shows() == LCD_OFF:   # (it isn't the HAT: HATs' own row picks it)
            return None
        row = dict(key="lcd", label=LCD_LABEL, kind="choice", value=self.lcd_shows(), choices=list(LCD_CHOICES[1:]),
                   note="The LCD's: bars that move with the music, the time, the weather, your Finance prices, the "
                        "Bot's face, or each of those four in turn. Menus and games makes it this Pietato's own "
                        "screen, when no TV is plugged in.")
        if self.lcd_note == TV_HAS:
            row.update(status="A TV has the menus. The LCD has them when none is plugged in", tone="")
        elif self.lcd_note:
            restart = self.lcd_note == RESTART
            row.update(status="Restart the Pi to turn its SPI on" if restart else self.lcd_note,
                       tone="" if restart else "bad")
        return row

    def web_lcd_led_row(self, choices):
        """Its Light row there (a Whisplay HAT's, while it's lit or set to be)."""
        if not self.lcd_can() or self.lcd_shows() == LCD_OFF or self.lcd_board() != WHISPLAY:
            return None
        value = self.setting("lcd_led")
        return dict(key="lcd_led", label="Light", kind="choice", value=value if value in choices else "Off",
                    choices=list(choices), note="The HAT's light, flashed on each beat of your music.")

    def web_lcd_colour_rows(self, choices):
        """...its Light colour row there (while it's on the beat), and your own colour's sliders (Custom)."""
        if self.web_lcd_led_row(["Off"]) is None or self.setting("lcd_led") != LIGHT_BEAT:
            return []
        value = CUSTOM if self.setting("lcd_led_colour") == CUSTOM else "Accent"
        rows = [dict(key="lcd_led_colour", label="Light colour", kind="choice", value=value, choices=list(choices),
                     swatch="#%02x%02x%02x" % self.lcd_led_swatch(),
                     note="The accent colour, or your own. The light has no in-between: a mix of red, green and blue "
                          "is made by switching each on and off as a flash goes, so it may shimmer.")]
        if value == CUSTOM:                         # (its sliders: the dot by Light colour shows them as they move)
            rgb = self.lcd_led_rgb()
            rows += [dict(key=k, label=name, kind="range", value=int(rgb[i]), min=0, max=255, mix=i,
                          mix_of="lcd_led_colour") for i, (k, name) in enumerate(LED_PARTS)]
        return rows

    def web_lcd_turn_row(self, choices):
        """Its Rotate row there (while it's the HAT)."""
        if not self.lcd_can() or self.lcd_shows() == LCD_OFF:
            return None
        value = self.setting("lcd_turn")
        return dict(key="lcd_turn", label=LCD_TURN_LABEL, kind="choice", value=value if value in choices else "Off",
                    choices=list(choices),
                    note="Turns its picture, for a screen that sits on its side or the other way up.")
