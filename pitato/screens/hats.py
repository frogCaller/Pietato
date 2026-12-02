"""Settings > Screen > HATs: which HAT or little screen is on this Pi's pins. Only on a Pi with its pins free
(one on a TV or monitor, or with no screen at all), not one in a GPi Case, a PC or a handheld. They share the pins, so
it's one at a time: Waveshare's DualEye module's eyes (screens/dualeye.py: how they look is the web page's Library >
Eyes), its 2.23 OLED (screens/oled.py), its 2.13 e-ink (screens/eink.py), or a 1.69 inch LCD, Waveshare's module or
the one on PiSugar's Whisplay HAT (screens/lcd.py). The one picked comes on, and the one that was there goes off; an
OLED, an e-ink or an LCD comes on showing what it showed last (its bars, or everything, the first time).
Under it, that one's own rows: what the OLED, the e-ink or the LCD shows, and upside down (the LCD: turned). The web
page's Settings has the same, a part of its own."""
from ..config import EINK_CHOICES, HATS, LCD_CHOICES, OLED_CHOICES

NO_HAT, EYES_HAT, OLED_HAT, EINK_HAT = HATS[:4]
LCD_HATS = tuple(HATS[4:])   # the two 1.69 inch LCDs: Waveshare's module, and the Whisplay HAT's (lcd.py's boards)
HAT_NOTE = ("Which HAT or little screen is on the Pi's pins: they share them, so one at a time. The DualEye's eyes "
            "are set in the Library's Eyes.")


class HatScreen:
    """Settings > Screen > HATs."""

    def hat_now(self):
        """The HAT on its pins, as it's set: one of HATS (None for none). An LCD just picked, and not lit yet (its
        row may be on its way past: whatever's on the pins is left there till it is): that LCD."""
        if self.lcd_waits():
            return self.lcd_board()
        if self.dual_on():
            return EYES_HAT
        if self.oled_shows() != OLED_CHOICES[0]:
            return OLED_HAT
        if self.eink_shows() != EINK_CHOICES[0]:
            return EINK_HAT
        if self.lcd_shows() != LCD_CHOICES[0]:
            return self.lcd_board()
        return NO_HAT

    def hat_note(self):
        """Why the one that's set isn't on ("" when it is, or there's none)."""
        now = self.hat_now()
        if now == EYES_HAT:
            return self.dual_note
        if now == OLED_HAT:
            return self.oled_note
        if now == EINK_HAT:
            e = self.eink
            return self.eink_note or (e.note if e is not None and not e.going() else "")
        if now in LCD_HATS:
            return self.lcd_fault()
        return ""

    def hat_value(self):
        """Its row: the HAT, or why it isn't on when it should be."""
        return self.hat_note() or self.hat_now()

    def hat_pick(self, value):
        """A HAT picked, here or on the web page: that one on (the OLED, the e-ink and an LCD showing what they
        showed last), the one that was there off (as each of them does for the others); None: whichever's on, off."""
        if value not in HATS or value == self.hat_now():
            return
        if value == EYES_HAT:
            self.dual_pick("On")
        elif value == OLED_HAT:
            was = self.setting("oled_was")
            self.oled_pick(was if was in OLED_CHOICES[1:] else OLED_CHOICES[1])
        elif value == EINK_HAT:
            was = self.setting("eink_was")
            self.eink_pick(was if was in EINK_CHOICES[1:] else EINK_CHOICES[1])
        elif value in LCD_HATS:
            self.lcd_board_pick(value)
        else:
            if self.lcd_shows() != LCD_CHOICES[0]:
                self.lcd_pick(LCD_CHOICES[0])
            if self.dual_on():
                self.dual_pick("Off")
            if self.oled_shows() != OLED_CHOICES[0]:
                self.oled_pick(OLED_CHOICES[0])
            if self.eink_shows() != EINK_CHOICES[0]:
                self.eink_pick(EINK_CHOICES[0])

    def web_hat_row(self):
        """Its row in the web page's Settings (None where there can't be one)."""
        if not self.oled_can():
            return None
        row = dict(key="hat", label="HAT", kind="choice", value=self.hat_now(), choices=list(HATS), note=HAT_NOTE)
        note = self.hat_note()
        if note:
            restart = note == "Restart the Pi"
            row.update(status="Restart the Pi to turn its SPI on" if restart else note, tone="" if restart else "bad")
        return row
