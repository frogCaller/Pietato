"""Apps > Clock > START > Set the time: its card (pitato/timeset.py has what it does to the machine, and why).

The time and the day as this Pietato has them, to change: left and right go from one part to the next, up and down
change it, A sets it. As the card opens the internet's asked for its time, on a thread of its own. With that to be had
(an answer, or something here already keeping the machine's clock to it), what you set says where you are: next is a
list of the places that keep that time just now, to pick the one nearest you, and that's the machine's time zone from
then on. With neither, the machine's clock is put to what you set."""
import calendar
import threading
import time

from .. import timeset
from ..theme import ACCENT, BODY, co_mix, LINE, MUTED, ROW, TEXT

TIME_PARTS = ("hour", "minute", "half", "month", "day", "year")   # the card's parts, in order (half: AM or PM, on a
                                                                  # 12-hour clock)
TIME_YEARS = (2024, 2099)    # the years it goes through
TIME_PATIENCE = 3.5          # seconds from the card's opening the internet has to answer, if you're quicker than it
TIME_PLACES = 6              # places listed at once (more: the ones round the one picked)


class TimeSetScreen:
    """Apps > Clock's time, set by hand (time_setup: media mode's start)."""
    time_set = None          # the card, while it's open: {"stage": "set" (its parts), "ask" (A pressed before the
                             # internet answered) or "place" (the places that keep that time), "at": the time set,
                             # "sel": the part picked, "net": what the internet said, "there": the places, "pick"}

    def time_setup(self):
        """The time zone kept with Pietato's settings (one picked where the machine's own couldn't be changed): this
        program's, from the start."""
        zone = self.setting("time_zone")
        if zone and not timeset.use_zone(zone):
            print(f"the time zone kept ({zone!r}) isn't in this machine's list: the machine's own, then", flush=True)

    # -- the card, opened ---------------------------------------------------------------------------------------------
    def time_open(self):
        """START's card > Set the time: the card, on the time it is here now, and the internet asked for its."""
        t = time.localtime()
        net = {"done": False, "off": None, "table": None}
        self.time_set = {"stage": "set", "sel": 0, "net": net, "opened": time.monotonic(), "there": [], "pick": 0,
                         "at": {"year": min(max(t.tm_year, TIME_YEARS[0]), TIME_YEARS[1]), "month": t.tm_mon,
                                "day": t.tm_mday, "hour": t.tm_hour, "minute": t.tm_min}}
        threading.Thread(target=self.time_asks, args=(net,), daemon=True).start()
        self.dirty = True

    def time_asks(self, net):
        """(A thread of its own.) The internet's time, asked for, and where keeps which time worked out meanwhile: for
        A, whenever it's pressed."""
        try:
            net["off"] = timeset.internet_offset()
            net["table"] = timeset.places(time.time() + (net["off"] or 0.0))
        except Exception as ex:                        # (never said nothing: A waits for this)
            print(f"set the time: {ex!r}", flush=True)
        net["done"] = True
        try:
            self.wake()                                # (the main loop: A may be waiting)
        except Exception:
            pass

    def time_parts(self):
        """The card's parts, in order: no AM or PM on a 24-hour clock (Settings > Clock)."""
        h24 = self.setting("clock") == "24-hour"
        return [p for p in TIME_PARTS if p != "half" or not h24]

    def time_change(self, part, d):
        """Up or down on a part: on or back one, round from its last to its first (a year: no further than there
        are); the day kept to one its month has."""
        at = self.time_set["at"]
        if part == "hour":
            at["hour"] = (at["hour"] + d) % 24         # (through noon and midnight: AM and PM with it)
        elif part == "half":
            at["hour"] = (at["hour"] + 12) % 24
        elif part == "minute":
            at["minute"] = (at["minute"] + d) % 60
        elif part == "month":
            at["month"] = (at["month"] - 1 + d) % 12 + 1
        elif part == "year":
            at["year"] = min(max(at["year"] + d, TIME_YEARS[0]), TIME_YEARS[1])
        days = calendar.monthrange(at["year"], at["month"])[1]
        if part == "day":
            at["day"] = (at["day"] - 1 + d) % days + 1
        at["day"] = min(at["day"], days)

    # -- its buttons ---------------------------------------------------------------------------------------------------
    def press_time(self, name, repeat):
        """Its parts: left and right pick one, up and down change it (held: on and on), A sets the time, B goes back
        to START's card. The places: up and down, A for the one picked, B back to the parts."""
        ts = self.time_set
        if name in ("l", "r"):
            return "pass"                              # (switching apps closes it)
        if ts["stage"] == "ask":                       # (A pressed, the internet not heard from yet: B, back)
            if name != "b" or repeat:
                return None
            ts["stage"] = "set"
        elif ts["stage"] == "place":
            if name in ("up", "down"):
                ts["pick"] = (ts["pick"] + (1 if name == "down" else -1)) % len(ts["there"])
            elif name == "a" and not repeat:
                self.time_place()
            elif name == "b" and not repeat:
                ts["stage"] = "set"
            else:
                return None
        else:
            parts = self.time_parts()
            if name in ("left", "right") and not repeat:
                ts["sel"] = (ts["sel"] + (1 if name == "right" else -1)) % len(parts)
            elif name in ("up", "down"):
                self.time_change(parts[ts["sel"] % len(parts)], 1 if name == "up" else -1)
            elif name == "a" and not repeat:
                self.time_go()
            elif name in ("b", "start") and not repeat:
                self.time_set = None                   # (START's card again)
            else:
                return None
        self.dirty = True
        return None

    def time_hints(self):
        stage = self.time_set["stage"]
        if stage == "ask":
            return [("B", "Back")]
        if stage == "place":
            return [("▲▼", "Choose"), ("A", "Set"), ("B", "Back")]
        return [("◀▶", "Move"), ("▲▼", "Change"), ("A", "Set"), ("B", "Back")]

    # -- A: what's done with the time set ------------------------------------------------------------------------------
    def time_go(self):
        """A on its parts: on with it, or (pressed before the internet's answered, or been given its time to) a
        moment's wait for that: time_tick."""
        ts = self.time_set
        if not ts["net"]["done"] and time.monotonic() < ts["opened"] + TIME_PATIENCE:
            ts["stage"] = "ask"
            return
        self.time_decide()

    def time_tick(self, now):
        """(Media mode's main loop.) A's waiting for the internet: on with it as it answers, or its time's up."""
        ts = self.time_set
        if ts is None or ts["stage"] != "ask":
            return
        if ts["net"]["done"] or now >= ts["opened"] + TIME_PATIENCE:
            self.time_decide()
            self.dirty = True

    def time_decide(self):
        """The time set, and what's known of the real one. The internet's to be had (it answered, or the machine's
        clock is being kept to it): the places that keep the time you set, to pick yours. Neither: the machine's
        clock, put to it."""
        ts = self.time_set
        net, at = ts["net"], ts["at"]
        off = net["off"] if net["done"] else None
        table = None
        if off is not None or timeset.clock_kept() is True:
            now = time.time() + (off or 0.0)
            try:
                table = (net["table"] if net["done"] else None) or timeset.places(now)
            except Exception as ex:                    # (the machine's list of places, unreadable: by hand, then)
                print(f"set the time: {ex!r}", flush=True)
        if not table:
            self.time_by_hand()
            return
        want = calendar.timegm((at["year"], at["month"], at["day"], at["hour"], at["minute"], 0))
        ahead = timeset.ahead_of(table, (want - now) / 60)
        ts.update(stage="place", there=table[ahead], ahead=ahead, off=off)
        ts["pick"] = timeset.first_pick(ts["there"], timeset.zone_now())

    def time_by_hand(self):
        """No internet, and nothing keeping the machine's clock: the clock's put to the time set, as its time zone
        has it."""
        at = self.time_set["at"]
        try:
            timeset.set_clock(time.mktime((at["year"], at["month"], at["day"], at["hour"], at["minute"], 0, 0, 0, -1)))
        except (OSError, OverflowError, ValueError) as ex:
            print(f"set the time: the clock wasn't set ({ex!r})", flush=True)
            self.time_done("The clock here can't be set")
            return
        threading.Thread(target=timeset.keep_clock, daemon=True).start()   # (a clock chip's write waits on its tick)
        self.time_done("Time set")

    def time_place(self):
        """A on a place: the machine's time zone from now on (just Pietato's own, kept with its settings, where the
        machine's can't be changed), and its clock put right by the internet's if it was out."""
        ts = self.time_set
        zone, name, _ = ts["there"][ts["pick"]]
        try:
            timeset.set_zone(zone)
            if self.setting("time_zone"):
                self.set_setting("time_zone", "")      # (the machine's own has it now)
        except OSError as ex:
            print(f"set the time: the machine's time zone wasn't changed ({ex!r}): Pietato's own, then", flush=True)
            if not timeset.use_zone(zone):
                self.time_done("That place isn't in this machine's list")
                return
            self.set_setting("time_zone", zone)
        off = ts.get("off")
        if off is not None and abs(off) >= timeset.CLOCK_OFF:
            try:
                timeset.set_clock(time.time() + off)
                threading.Thread(target=timeset.keep_clock, daemon=True).start()
            except (OSError, OverflowError, ValueError) as ex:
                print(f"set the time: the clock wasn't put right ({ex!r})", flush=True)
        self.time_done(f"Set to {name} time")

    def time_done(self, said):
        """Done: the Clock again, on its new time, and what was done said."""
        self.time_set = None
        self.sim_close()
        self.sim_next = 0.0                            # (its next picture now: its seconds begin somewhere else)
        self.toast(said, 4)

    # -- drawn ---------------------------------------------------------------------------------------------------------
    def time_card_key(self):
        """What the card shows (drawn again when it changes)."""
        ts = self.time_set
        return ("time", ts["stage"], tuple(sorted(ts["at"].items())), ts["sel"], ts["pick"], len(ts["there"]),
                ts.get("ahead"), self.setting("clock"), self.sim_box(), self.sim_full(), ACCENT)

    def time_card(self, s):
        """The card, as (picture, where): its parts, or the places."""
        img = self.time_places_card() if self.time_set["stage"] == "place" else self.time_parts_card()
        (bx0, by0, bx1, by1), _ = self.sim_box()
        if self.sim_full():
            by1 -= self.FOOTER                         # (the buttons show along the bottom meanwhile)
        return img, ((bx0 + bx1 - img.width) // 2, max(by0, (by0 + by1 - img.height) // 2))

    def time_parts_card(self):
        """The time (its hour, its minutes, AM or PM) over the day (its month, its day, its year), the part picked
        lit, with which way it goes above and below it; and the day of the week that makes, to check it by."""
        from ..fine import Image, ImageDraw
        F = self.fonts
        ts = self.time_set
        at, parts = ts["at"], self.time_parts()
        picked = parts[ts["sel"] % len(parts)] if ts["stage"] == "set" else None
        h24 = "half" not in parts
        W, H = 404, 262
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=12, fill=ROW + (255,), outline=LINE + (255,))
        d.text((22, 30), "Set the time", font=F["head"], fill=TEXT, anchor="lm")
        d.text((22, 58), "Asking the internet for the time…" if ts["stage"] == "ask" else
               "The time and the day where you are.", font=F["small"], fill=MUTED, anchor="lm")
        says = {"hour": f"{at['hour']:02d}" if h24 else str(at["hour"] % 12 or 12), "minute": f"{at['minute']:02d}",
                "half": "PM" if at["hour"] >= 12 else "AM", "month": calendar.month_abbr[at["month"]],
                "day": str(at["day"]), "year": str(at["year"])}

        def row(names, font, wides, mid, tall, gap, between=None):
            """A row of parts in the middle of the card: each in a box as wide as its widest (and tall above and below
            its middle), the one picked lit."""
            boxes = [int(d.textlength(w, font=font)) + 18 for w in wides]
            joins = [int(d.textlength(between, font=font)) + 8 if between and i == 0 else gap
                     for i in range(len(names) - 1)]
            x = (W - sum(boxes) - sum(joins)) // 2
            for i, (name, w) in enumerate(zip(names, boxes)):
                on = name == picked
                if on:
                    d.rounded_rectangle((x, mid - tall, x + w, mid + tall), radius=8, fill=co_mix(ROW, TEXT, 0.07))
                    d.text((x + w / 2, mid - tall - 9), "▲", font=F["label"], fill=ACCENT, anchor="mm")
                    d.text((x + w / 2, mid + tall + 9), "▼", font=F["label"], fill=ACCENT, anchor="mm")
                d.text((x + w / 2, mid), says[name], font=font, fill=ACCENT if on else TEXT, anchor="mm")
                x += w
                if i < len(joins):
                    if between and i == 0:
                        d.text((x + joins[i] / 2, mid - 3), between, font=font, fill=MUTED, anchor="mm")
                    x += joins[i]

        row(["hour", "minute"] + ([] if h24 else ["half"]), F["price"], ["00", "00"] + ([] if h24 else ["PM"]), 118, 31,
            10, between=":")
        row(["month", "day", "year"], F["mid"], ["May", "00", "0000"], 196, 20, 6)
        try:
            weekday = calendar.day_name[calendar.weekday(at["year"], at["month"], at["day"])]
        except ValueError:
            weekday = ""
        d.text((W / 2, 240), weekday, font=F["small"], fill=BODY, anchor="mm")
        return img

    def time_places_card(self):
        """The places that keep the time you set, the one picked lit (more than fit: the ones round it)."""
        from ..fine import Image, ImageDraw
        F = self.fonts
        ts = self.time_set
        there, pick = ts["there"], ts["pick"]
        fit = min(len(there), TIME_PLACES)
        first = max(0, min(pick - fit // 2, len(there) - fit))
        W, top, rh = 404, 78, 36
        H = top + rh * fit + 10
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=12, fill=ROW + (255,), outline=LINE + (255,))
        d.text((22, 30), "Nearest city", font=F["head"], fill=TEXT, anchor="lm")
        if fit < len(there):                           # (more above or below: which way)
            d.text((W - 24, 30), ("▲ " if first else "") + ("▼" if first + fit < len(there) else ""), font=F["small"],
                   fill=MUTED, anchor="rm")
        t = time.gmtime(time.time() + (ts.get("off") or 0.0) + ts["ahead"] * 60)
        clock = time.strftime("%H:%M" if self.setting("clock") == "24-hour" else "%-I:%M %p", t)
        d.text((22, 58), f"Where it's {clock} now.", font=F["small"], fill=MUTED, anchor="lm")
        y = top
        for i, (_, name, country) in list(enumerate(there))[first:first + fit]:
            on, mid = i == pick, y + rh / 2
            if on:
                d.rounded_rectangle((10, y + 1, W - 11, y + rh - 1), radius=8, fill=co_mix(ROW, TEXT, 0.07))
                d.rectangle((10, y + 9, 13, y + rh - 9), fill=ACCENT)
            font = F["small_b"] if on else F["small"]
            d.text((26, mid), self.fit(d, name, font, 190), font=font, fill=TEXT if on else BODY, anchor="lm")
            if country and country != name:
                d.text((W - 24, mid), self.fit(d, country, F["small"], 150), font=F["small"],
                       fill=ACCENT if on else MUTED, anchor="rm")
            y += rh
        return img
