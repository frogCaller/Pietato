"""The Camera tab: your cameras, one camera's picture (on the whole screen, if you like: SELECT; A a photo of it, A
held a video), several of them at once (the grid: 2 x 2 on a handheld, 3 x 3 on a TV), and the bot saying what it
sees."""
import math
import time

from ..theme import ACCENT, BG, BODY, MUTED, ROW, TEXT, WARN
from ..net import cam_address, cam_host, cam_key
from ..system import on_pc
from ..library import LIBRARY
from ..cameras import CAM_SHOT_SHOW, edit_cameras, fit_picture, fit_size, grid_shape, read_cameras, turn_picture
from ..recording import rec_time
from ..bot import friend_face

CAM_PAGE_FOR = 1.0           # seconds the page's top and buttons are kept, as new pictures come: then drawn afresh
FULL_BG = (0, 0, 0)          # round the picture, on the whole screen
GRID_GAP = 4                 # between the grid's pictures (the menus' pixels; on the whole screen, half)
REC_DOT = (232, 72, 72)      # a video being made: the dot by its time, over the picture


class CameraScreen:
    """The Camera tab: your cameras, one camera's picture, and the bot saying what it sees."""

    def on_camera_page(self):
        """A camera's live picture is on screen."""
        return self.active and self.view == "list" and self.tab_type() == "camera" and not self.cam_list \
            and not self.camera.grid_on

    def on_camera_grid(self):
        """Several of your cameras' live pictures are on screen at once (the grid)."""
        return self.active and self.view == "list" and self.tab_type() == "camera" and not self.cam_list \
            and self.camera.grid_on

    def on_camera_list(self):
        return self.active and self.view == "list" and self.tab_type() == "camera" and self.cam_list

    def camera_changed(self):
        """A new picture or camera state arrived (from the camera's threads)."""
        if self.on_camera_page() or self.on_camera_list() or self.on_camera_grid():
            self.dirty = True
            self.wake()
        if self.on_camera_list() and not self.camera.scanning and self.camera.unseen():
            self.camera.scan()                       # one just heard on the network, say

    def camera_frame(self):
        """A new picture, and nothing else changed (from the camera's thread): just the picture's drawn again,
        at once."""
        if self.on_camera_page() or self.on_camera_grid():
            self.cam_fresh = True
            self.wake()

    def pie_cameras(self):
        """(cameras that answered as PiE-ink, the addresses in camera.txt: a PiE-ink's camera is at the
        Pi's address, so one of them may be a PiE-ink)."""
        cam = self.camera
        sure = [v["url"] for v in list(cam.known.values()) if v.get("kind") == "pie" and v.get("server") == "PiE-ink"]
        return sure, [c["addr"] for c in cam.cams or read_cameras(LIBRARY[self.tab_index("camera")]["files"])
                      if not c.get("usb")]

    def press_cameras(self, name, repeat):
        """The Camera tab: the live picture (B for your cameras, L R between them, SELECT on the whole screen or back,
        X the bot says what it sees: holding START, on one that turns, whose X zooms), or the list."""
        cam = self.camera
        if not self.cam_list and cam.grid_on:
            return self.press_camgrid(name, repeat)
        if not self.cam_list:
            if name == "b":
                if not repeat:
                    self.camera_list()
                return None
            place = cam.place()
            if name in ("l", "r") and place and place[1] > 1:
                if not repeat:
                    self.camera_step(1 if name == "r" else -1)
                return None
            if name in ("l", "r"):
                return "pass"
            if name == "y" and not cam.steers:        # (one that turns: Y zooms; its list turns it)
                if cam.addr and not repeat:
                    self.camera_turn(cam.addr)
                return None
            if name == "select" and not cam.steers:   # (one that turns: when SELECT is let go; held, Follow me)
                if cam.addr and not repeat:
                    self.camera_full_flip()
                return None
            if name == "x" and not cam.steers and self.friend.ready():   # (no bot: as it was)
                if cam.addr and not repeat:
                    self.camera_tell()
                return None
            if cam.addr and not repeat:
                cam.press(name)
                self.dirty = True
            return None
        if self.cam_menu:                             # a camera's settings
            return self.press_cam_menu(name, repeat)
        rows = self.cam_rows()
        n = len(rows)
        sel = max(0, min(self.cam_sel, n - 1))
        if name in ("up", "down"):
            step = 1 if name == "down" else -1
            sel = (sel + step) % n
            if rows[sel][0] == "label":
                sel = (sel + step) % n
            self.cam_sel = sel
            self.confirm = (None, 0.0)
        elif name == "a" and not repeat:
            kind, entry = rows[sel]
            if kind == "grid":
                self.camera_grid_open()
            elif kind == "add":
                self.open_keyboard("Camera address (192.168.1.50, or a link)", "", self.camera_typed,
                                   row=0, limit=120)
            elif kind == "found":
                self.camera_add(entry["addr"], entry["name"])
            elif kind == "cam":
                self.camera_open(entry["addr"])
        elif name == "y" and not repeat and rows[sel][0] == "cam":
            self.camera_turn(rows[sel][1]["addr"])
        elif name == "start" and not repeat and rows[sel][0] == "cam":
            self.cam_menu = {"addr": rows[sel][1]["addr"], "sel": 0}
        elif name in ("left", "right") and not repeat and rows[sel][0] == "cam":
            self.camera_flip(rows[sel][1]["addr"])        # (what its settings' first row does)
        elif name == "x" and not repeat and rows[sel][0] == "cam":
            entry = rows[sel][1]
            key = "camdel:" + cam_key(entry["addr"])
            if entry.get("usb"):                      # (plugged into this Pi: it's here while it's plugged in)
                self.toast("It's plugged into this Pi: unplug it to take it off", 3)
            elif self.confirm[0] == key:
                self.confirm = (None, 0.0)
                self.camera_remove(entry["addr"])
            else:
                self.confirm = (key, time.monotonic() + 4)
                self.toast(f"Press X again to remove {cam.name_of(entry['addr'])}", 4)
        elif name in ("l", "r", "b"):
            return "pass"
        self.dirty = True
        return None

    def camera_full(self):
        """A camera's picture on the whole screen: no tabs, no buttons along the bottom (SELECT; kept for next
        time)."""
        return self.setting("cam_full") == "On"

    def camera_full_flip(self):
        """SELECT on a camera's picture (let go quickly, on one that turns): on the whole screen, or back."""
        on = not self.camera_full()
        self.set_setting("cam_full", "On" if on else "Off")
        self.cam_base = None
        if on:
            self.toast("Full screen. SELECT again to leave it", 3)
        self.dirty = True

    def camera_tell(self):
        """X on a camera's picture (holding START, on one that turns): the bot says what it sees, or stops
        talking. (There's a bot.)"""
        cam = self.camera
        if self.voice.speaking:
            self.voice.stop()
        elif self.friend.busy:
            self.toast("Still looking" if (self.cam_bot or {}).get("busy")
                       else "Still thinking about the last one", 2)
        else:
            ok, why = self.camera_describe(cam.addr)
            if not ok:
                self.toast(why, 3)
        self.dirty = True

    def camera_start_hold(self):
        """START held on a camera that turns: the bot says what it sees, when there's one; with none, the next
        speed it turns at, as ever (with one: in its settings, START on it in your list)."""
        if self.friend.ready():
            self.camera_tell()
        else:
            self.camera.next_speed()
            self.dirty = True

    def camera_describe(self, addr):
        """The bot looks through one of your cameras and says what it sees: out loud with a voice, and
        over the picture when that camera is on screen. (True, "") or (False, why not)."""
        fr = self.friend
        if not fr.ready():
            return False, "Set up your bot first: Settings > Bot"
        if not addr:
            return False, "Pick a camera first"
        was, token = self.cam_bot, object()
        self.cam_bot = {"addr": addr, "busy": True, "text": "", "note": "", "error": False, "spoken": False,
                        "until": 0.0, "token": token}
        if not fr.describe(lambda: self.camera_look(addr),
                           lambda text, error: self.camera_described(token, text, error)):
            self.cam_bot = was
            return False, "Still thinking about the last one"
        self.dirty = True
        return True, ""

    def camera_look(self, addr):
        """A picture from a camera for the bot: (its JPEG, the camera) or (None, why not). The one on
        screen: just what's on screen. Turned as its picture is (the bot sees it the right way up)."""
        cam = self.camera
        name = cam.name_of(addr)
        jpeg = cam.jpeg
        if cam_key(addr) == cam_key(cam.addr) and jpeg is not None and time.monotonic() - cam.frame_at < 5:
            return cam.turned_file(addr, jpeg), name
        got = cam.snapshot(addr, max_age=2)
        return (cam.turned_file(addr, got[0], got[2]), name) if got else (None, f"the camera {name} didn't answer")

    def camera_turn(self, addr, step=90, quiet=False):
        """A camera's picture turned a quarter clockwise (a camera on its side; step -90: anticlockwise), kept
        for next time: on the screen, its photos, what the bot sees, and on the web page. How far it's turned
        now. (quiet: its settings show it.)"""
        cam = self.camera
        deg = (cam.turn_of(addr) + step) % 360
        cam.set_turn(addr, deg)
        self.save_state()
        if not quiet:
            self.toast(f"{cam.name_of(addr)}: turned {deg}°" if deg else f"{cam.name_of(addr)}: not turned", 2)
        self.dirty = True
        return deg

    def camera_flip(self, addr, axis="x", quiet=False):
        """One that turns the wrong way (right when ◀ is pressed; axis "y": down when ▲ is): left and right (up
        and down) swapped as it's steered, kept for next time; or back as they were. Whether they're swapped now
        (None: it doesn't turn). (quiet: its settings show it.)"""
        cam = self.camera
        if not cam.may_steer(addr):
            self.toast("This camera doesn't turn", 2)
            return None
        on = not cam.flipped(addr, axis)
        cam.set_flip(addr, on, axis)
        self.save_state()
        ways = "up and down" if axis == "y" else "left and right"
        if not quiet:
            self.toast(f"{cam.name_of(addr)}: {ways} swapped" if on else f"{cam.name_of(addr)}: {ways} as normal", 2)
        self.dirty = True
        return on

    # -- a camera's settings (START on it in your list) -----------------------------------------------------
    CAM_MENU_NOTES = {"flip_x": "For a camera that turns right when you press ◀",
                      "flip_y": "For a camera that turns down when you press ▲",
                      "speed": "How fast it turns as you steer it",
                      "turn": "For a camera on its side, or upside down"}

    def cam_menu_rows(self):
        """(key, label, what it is now): the d-pad's ways for one that turns, and how fast; and its picture
        turned."""
        cam, addr = self.camera, self.cam_menu["addr"]
        rows = []
        if cam.may_steer(addr):
            rows += [("flip_x", "Flip left and right", "On" if cam.flipped(addr) else "Off"),
                     ("flip_y", "Flip up and down", "On" if cam.flipped(addr, "y") else "Off"),
                     ("speed", "Turning speed", cam.speed.capitalize())]
        return rows + [("turn", "Turn the picture", f"{cam.turn_of(addr)}°")]

    def press_cam_menu(self, name, repeat):
        """A camera's settings: up and down, ◀▶ or A to change one, B or START back to your cameras. L and R: on
        to the next tab, as ever."""
        menu = self.cam_menu
        if name in ("l", "r"):
            self.cam_menu = None
            return "pass"
        if not self.camera.mine(menu["addr"]):        # (taken out meanwhile, on the web page)
            self.cam_menu = None
            self.dirty = True
            return None
        rows = self.cam_menu_rows()
        menu["sel"] %= len(rows)
        key = rows[menu["sel"]][0]
        if name in ("up", "down"):
            menu["sel"] = (menu["sel"] + (1 if name == "down" else -1)) % len(rows)
        elif repeat:
            pass
        elif name in ("b", "start"):
            self.cam_menu = None
        elif name in ("left", "right", "a"):
            if key in ("flip_x", "flip_y"):
                self.camera_flip(menu["addr"], "y" if key == "flip_y" else "x", quiet=True)
            elif key == "speed":
                self.camera.next_speed(-1 if name == "left" else 1)
            else:
                self.camera_turn(menu["addr"], -90 if name == "left" else 90, quiet=True)
        self.dirty = True
        return None

    def render_cam_menu(self):
        """A camera's settings, as Settings' pages look."""
        F = self.fonts
        cam, menu = self.camera, self.cam_menu
        img, d = self.canvas()
        W, H = self.fb.w, self.fb.h
        self.header(img, d)
        rows = self.cam_menu_rows()
        sel = menu["sel"] % len(rows)
        d.text((20, self.LIST_TOP + 10), self.fit(d, f"Camera  ›  {cam.name_of(menu['addr'])}", F["small"], W - 200),
               font=F["small"], fill=MUTED, anchor="lm")
        d.text((W - 20, self.LIST_TOP + 10), "USB" if cam.is_usb(menu["addr"]) else cam_host(menu["addr"]) or "",
               font=F["small"], fill=MUTED, anchor="rm")
        top, rh = self.LIST_TOP + 26, 46
        for r, (key, label, value) in enumerate(rows):
            y = top + r * rh
            on = r == sel
            self.tappable((0, y, W, y + rh), "sel", "dict", "cam_menu", r)
            if on:
                d.rounded_rectangle((12, y + 2, W - 12, y + rh - 4), radius=10, fill=ROW)
                d.rectangle((12, y + 10, 15, y + rh - 12), fill=ACCENT)
            mid = y + rh / 2 - 1
            d.text((30, mid), label, font=F["row"], fill=TEXT if on else BODY, anchor="lm")
            x1 = W - 28
            if on:                                    # ◀ value ▶
                d.text((x1, mid), "▶", font=F["small"], fill=ACCENT, anchor="rm")
                x1 -= 22
            d.text((x1, mid), value, font=F["row"], fill=ACCENT if on else MUTED, anchor="rm")
            if on:
                d.text((x1 - d.textlength(value, font=F["row"]) - 10, mid), "◀", font=F["small"], fill=ACCENT,
                       anchor="rm")
                self.tap_arrows(y, y + rh, x1 - d.textlength(value, font=F["row"]) - 10, W - 28)
        note = self.CAM_MENU_NOTES.get(rows[sel][0], "")
        d.text((30, top + len(rows) * rh + 18), note, font=F["small"], fill=MUTED, anchor="lm")
        self.footer(d, [("◀▶", "Change"), ("B", "Back")])
        self.msg_pill(d)
        self.fb.show(img)

    def camera_described(self, token, text, error):
        """It said what it sees (on its own thread): out loud too, and over the picture for a while."""
        told = self.cam_bot
        if not told or told["token"] is not token:
            return
        note, spoken = "", False
        if text and not error:
            spoken, why = self.say_aloud(text)
            note = "" if spoken else why
        said = error or text or ""
        self.cam_bot = dict(told, busy=False, text=said, error=bool(error), note=note, spoken=spoken,
                            until=time.monotonic() + max(8.0, 4 + len(said) / 12))
        self.dirty = True

    def camera_list(self):
        """Your cameras, with a small picture of each (from the grid: it, picked)."""
        cam = self.camera
        cam.stop()
        self.cam_list = True
        self.cam_menu = None
        rows = self.cam_rows()
        self.cam_sel = next((i for i, (k, e) in enumerate(rows)
                             if (k == "grid" and cam.grid_on)
                             or (k == "cam" and not cam.grid_on and cam_key(e["addr"]) == cam_key(cam.addr))), 0)
        cam.scan()
        self.dirty = True

    def camera_grid_open(self):
        """Your cameras' live pictures, several at once: as many as the screen holds, a page at a time (kept for
        next time). The one picked: the camera last on screen."""
        cam = self.camera
        cam.show_grid(True)
        self.state["cam_grid"] = True
        self.save_state()
        self.cam_list = False
        self.cam_menu = None
        self.grid_img = None
        self.grid_sel = next((i for i, c in enumerate(cam.cams) if cam_key(c["addr"]) == cam_key(cam.addr)), 0)
        if self.on_camera_grid():
            cam.start()
        self.dirty = True

    def camera_open(self, addr):
        """One camera's live picture."""
        cam = self.camera
        if cam.grid_on:                               # (from the grid: one camera's, afresh)
            cam.show_grid(False)
            self.state.pop("cam_grid", None)
        cam.select(addr)
        self.state["camera"] = addr
        self.save_state()
        self.cam_list = False
        self.cam_menu = None
        if self.on_camera_page():
            cam.start()
        self.dirty = True

    def camera_step(self, d):
        cam = self.camera
        place = cam.place()
        if not place:
            return
        nxt = cam.cams[(place[0] - 1 + d) % place[1]]["addr"]
        cam.stop()
        self.camera_open(nxt)

    def camera_typed(self, text):
        addr = cam_address(text)
        if not addr:
            self.toast("That isn't an address. Try 192.168.1.50, or a link", 4)
            return
        self.camera_add(addr, "")

    def camera_add(self, addr, name=""):
        """A camera into camera.txt (for good), and on screen."""
        cam = self.camera
        if not cam.mine(addr):
            try:
                edit_cameras(add=addr, name=name)
            except OSError as ex:
                self.toast(f"Couldn't save it ({ex.strerror or ex})", 4)
                return
            cam.load(cam.patterns or LIBRARY[self.tab_index("camera")]["files"], last=addr)
            self.toast(f"Added {name or addr}", 3)
        self.camera_open(addr)

    def camera_remove(self, addr):
        cam = self.camera
        name = cam.name_of(addr)
        if cam.is_usb(addr) and not any(cam_key(c["addr"]) == cam_key(addr)
                                        for c in read_cameras(cam.patterns or LIBRARY[self.tab_index("camera")]["files"])):
            self.toast("It's plugged into this Pi: unplug it to take it off", 3)
            return
        try:
            edit_cameras(remove=addr)
        except OSError as ex:
            self.toast(f"Couldn't change static/camera.txt ({ex.strerror or ex})", 4)
            return
        was = cam_key(addr) == cam_key(cam.addr)
        cam.cams = cam.listed(cam.patterns or LIBRARY[self.tab_index("camera")]["files"])
        if cam.turn_of(addr) or cam.flipped(addr) or cam.flipped(addr, "y"):   # (added again later: the right
            cam.set_turn(addr, 0)                                              # way up, steered as it is)
            cam.set_flip(addr, False)
            cam.set_flip(addr, False, "y")
            self.save_state()
        if was:
            cam.select(cam.cams[0]["addr"] if cam.cams else "")
            if self.state.get("camera") and cam_key(self.state["camera"]) == cam_key(addr):
                self.state.pop("camera", None)
                self.save_state()
        self.toast(f"Removed {name}", 3)
        self.dirty = True

    def picture_saved(self, path):
        """A picture from the Camera tab landed in ~/Pictures (None: it didn't)."""
        if path is None:
            if self.msg == "Saved to Pictures":
                self.msg = None
            return
        self.last_shot = path
        if self.on_camera_page():
            self.toast("Saved to Pictures", 3)

    def video_saved(self, path, why=""):
        """A video from the Camera tab landed in ~/Videos (None: nothing did); why: it stopped by itself (too long,
        the disk nearly full). Said wherever you are (leaving the camera's picture stops it)."""
        if path is None:
            self.dirty = True
            return
        self.last_video = path
        said = "Saved to Videos" if self.on_camera_page() else "Your video's saved to Videos"
        self.toast(f"Stopped: {why}. {said}" if why else said, 5 if why else 3)
        self.dirty = True

    def render_camera(self, picture_only=False):
        """The camera's picture, as big as it fits (full screen: filling it), with what's going on over it.
        picture_only: a new picture and nothing else: it goes on the page as last drawn (its top and its buttons, kept
        a moment), and just that part of the screen is written. (The grid: several cameras' pictures.)"""
        if self.camera.grid_on:
            return self.render_camgrid(picture_only)
        from ..fine import Image, ImageDraw, made_fine, scale
        F = self.fonts
        cam = self.camera
        W, H = self.fb.w, self.fb.h
        full = self.camera_full() and bool(cam.addr)   # (SELECT: just the picture, on the whole screen)
        if full:
            top, bottom = 0, H
        else:
            top, bottom = self.HEADER + 1, H if self.full_app() else H - self.FOOTER   # (no buttons: to the bottom)
        AW, AH = W, bottom - top
        s = scale()
        cam.fit_to = (AW * s, AH * s)               # (the picture's made this size as it comes: as finely as the
                                                    # screen's drawn, twice the menus' size on a 4K TV)
        cam.fit_fill = full                         # (...filling the whole screen: its edges cut off, no black bars)
        base = self.cam_base
        if picture_only and cam.addr and base is not None and base[0].size == (W, H) and base[3] == full \
                and time.monotonic() - base[1] < CAM_PAGE_FOR:
            img = base[0].copy()
            d = ImageDraw.Draw(img)
            tag = base[2]
        else:
            picture_only = False
            img, d = self.canvas(FULL_BG if full else None)
            place = cam.place()
            tag = f"{place[0]} of {place[1]}" if place and place[1] > 1 else ""
            if not full:
                self.header(img, d)
                if not cam.addr:
                    self.cam_base = None
                    self.empty_state(d, "No camera chosen", "Press B to pick one or add one")
                    self.footer(d, [("B", "Cameras")])
                    self.fb.show(img)
                    return
                self.footer(d, self.camera_hints(tag), pill=False)
            self.cam_base = (img.copy(), time.monotonic(), tag, full)

        frame = cam.frame
        if frame is not None:                       # the live picture, as big as it fits (full screen: filling it)
            area = (AW * s, AH * s)
            fsize = (int(area[0]), int(area[1])) if full else fit_size(frame.width, frame.height, area)
            fitted = cam.fitted
            if fitted and fitted[0] is frame and fitted[1] is not None and fitted[1].size == fsize:
                pic = fitted[1]                     # (made that size on the camera's thread)
            elif full:
                pic = fit_picture(frame, area, fill=True)
            else:
                pic = frame if fsize == frame.size else frame.resize(fsize, Image.BILINEAR)
            pic = made_fine(pic, s)
            size = pic.size
            img.paste(pic, ((AW - size[0]) // 2, top + (AH - size[1]) // 2))
            if cam.stale:                           # nothing new for a while: the last picture stays, and says why
                label = "Reconnecting…"
                tw = d.textlength(label, font=F["small"])
                d.rounded_rectangle((W / 2 - tw / 2 - 14, top + 12, W / 2 + tw / 2 + 14, top + 42), radius=15,
                                    fill=ROW)
                d.text((W / 2, top + 27), label, font=F["small"], fill=TEXT, anchor="mm")
        else:
            mid = top + AH / 2
            cx, cy = W / 2, mid - 40
            d.rounded_rectangle((cx - 44, cy - 40, cx + 44, cy + 40), radius=16, fill=ROW)
            d.ellipse((cx - 24, cy - 24, cx + 24, cy + 24), fill=BG, outline=ACCENT, width=3)
            d.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=ACCENT)
            usb = cam.is_usb(cam.addr)
            trouble = (cam.info.get("trouble") or "") if usb and cam.info else ""
            if usb and not cam.mine(cam.addr):
                big, small = "It's been unplugged", "Plug it in again, or press B for your cameras"
            elif trouble:
                big, small = "No picture from the camera", ("Another program is using it" if "busy" in trouble.lower()
                                                            else trouble)
            elif usb:
                big, small = "Starting the camera", cam.title
            elif cam.reached is False:
                big, small = "Can't reach this camera", f"Is it on? Nothing answered at {cam.where}"
            elif cam.kind == "pie" and cam.info and not cam.available:
                big, small = "No picture from that Pi", "Is its camera plugged in?"
            else:
                big, small = "Connecting", cam.where
            d.text((W / 2, mid + 30), big, font=F["big"], fill=TEXT, anchor="mm")
            d.text((W / 2, mid + 60), self.fit(d, small, F["small"], W - 40), font=F["small"],
                   fill=MUTED, anchor="mm")

        told = self.cam_bot                         # what the bot says it sees (SELECT)
        if told and cam_key(told["addr"]) == cam_key(cam.addr) and (told["busy"]
                                                                  or time.monotonic() < told["until"]):
            self.camera_told(d, told, bottom)

        # arrows on the picture's edges light up while it turns
        if cam.steers:
            arrows = {"up": (W / 2, top + 22, "▲"), "down": (W / 2, bottom - 22, "▼"),
                      "left": (22, top + AH / 2, "◀"), "right": (W - 22, top + AH / 2, "▶")}
            for k, (ax, ay, glyph) in arrows.items():
                on = k in cam.held
                if on or frame is None:
                    d.ellipse((ax - 15, ay - 15, ax + 15, ay + 15), fill=ACCENT if on else ROW)
                    d.text((ax, ay), glyph, font=F["small"], fill=BG if on else MUTED, anchor="mm")

        # a little status card over the corner of the picture
        bits = []
        if cam.zoom is not None and cam.available:
            bits.append(f"Zoom {round(cam.zoom * 100)}%")
        if cam.speed != "normal" and cam.steers:
            bits.append(cam.speed.capitalize())
        if cam.following:
            bits.append("Following you")
        if cam.asleep:
            bits.append("Asleep")
        now = time.monotonic()
        if cam.action != self.cam_said[0]:
            self.cam_said = (cam.action, now)
        busy = cam.held or cam.zoom_dir or cam.shooting
        keep = 6 if cam.action.startswith("No picture") else 3
        action = cam.action if busy or now - self.cam_said[1] < keep else ""
        text = action or "   ".join(bits)
        if text:
            tw = d.textlength(text, font=F["small"]) + 28
            d.rounded_rectangle((12, top + 10, 12 + tw, top + 40), radius=15, fill=BG)
            d.text((26, top + 25), text, font=F["small"], fill=ACCENT if action else BODY,
                   anchor="lm")
        rec = cam.recording                         # a video being made: how long it's gone on, top right
        below = 0                                   # (...and a photo just taken under it)
        if rec is not None and frame is not None:
            below = 40
            said = rec_time(rec.secs)
            tw = d.textlength("0:00:00" if len(said) > 5 else "00:00", font=F["small_b"])
            x1, y0 = W - 12, top + 10
            x0 = x1 - tw - 52
            d.rounded_rectangle((x0, y0, x1, y0 + 30), radius=15, fill=BG)
            d.ellipse((x0 + 14, y0 + 9, x0 + 26, y0 + 21), fill=REC_DOT)
            d.text((x0 + 36, y0 + 15), said, font=F["small_b"], fill=TEXT, anchor="lm")
        shot = cam.shot                             # the picture just taken, in the corner
        if shot and time.monotonic() - shot[2] < CAM_SHOT_SHOW:
            small = shot[0]
            x1, y0 = W - 14, top + 12 + below
            x0 = x1 - small.width
            d.rounded_rectangle((x0 - 5, y0 - 5, x1 + 5, y0 + small.height + 5), radius=8, fill=TEXT)
            img.paste(small, (int(x0), int(y0)))

        # which camera this is, bottom left, with L R between yours when there are more
        # (out of the way while a notice is up there; on the whole screen, just the picture)
        if not self.msg and not full:
            name = self.fit(d, cam.title, F["small_b"], W // 2)
            y = bottom - 26
            w = d.textlength(name, font=F["small_b"]) + (d.textlength(tag, font=F["small"]) + 76 if tag else 0)
            d.rounded_rectangle((12, y - 15, 12 + w + 28, y + 15), radius=15, fill=BG)
            x = 26
            if tag:
                x = self.key(d, x, y, "L") + 8
            d.text((x, y), name, font=F["small_b"], fill=TEXT, anchor="lm")
            x += d.textlength(name, font=F["small_b"]) + 12
            if tag:
                d.text((x, y), tag, font=F["small"], fill=MUTED, anchor="lm")
                x += d.textlength(tag, font=F["small"]) + 8
                self.key(d, x, y, "R")
        self.msg_pill(d, low=full)
        if picture_only and hasattr(self.fb, "show_part"):
            self.fb.show_part(img, (0, top, W, bottom))
        else:
            self.fb.show(img)

    def camera_hints(self, tag):
        """The Camera tab's buttons, along the bottom: A a photo (held: a video; while one's going, A stops it); X,
        the bot says what it sees, when there's one (holding START, on one that turns, where X zooms it: START's Home
        isn't said then, for room); a lit key: on. SELECT, the picture on the whole screen, isn't said: it's what
        SELECT does on Apps' pages, and it says so as it's pressed."""
        cam = self.camera
        bot = self.friend.ready()
        said = "Stop" if self.voice.speaking else "Describe"
        shutter = [("A", "Stop video" if cam.recording else "Taking…" if cam.shooting else "Photo (hold: video)")]
        if cam.steers:
            hints = [("X Y", "Zoom")] + shutter + ([("Hold START", said)] if bot else [("START", "Home")])
            if cam.can_follow:
                hints.append(("Hold SEL", "Follow", cam.following))
            else:
                hints.append(("B", "Cameras"))
            if not bot:                               # (last: where there's no room for it, it's left out; it's in
                hints.append(("Hold START", "Speed"))   # the camera's settings too, START on it in your list)
        else:
            hints = shutter + [("Y", "Rotate")] + ([("X", said)] if bot else []) + [("B", "Cameras")]
            if not tag:
                hints.append(("L R", "Tabs"))
        return hints

    def camera_told(self, d, told, bottom):
        """What the bot said it sees, at the foot of the picture, with its face, on a card as wide as its words; or that
        it's looking. (Above which camera this is.)"""
        F, W = self.fonts, self.fb.w
        busy = told["busy"]
        face = friend_face(told["text"], "error" if told["error"] else "", busy)[0]
        fw = d.textlength(face, font=F["small"])
        tw = W - 24 - 28 - fw - 12
        lines, wide = self.card_words(d, "Looking…" if busy else told["text"], F["small"], tw, 4)
        note = "" if busy else self.fit(d, told["note"], F["small"], tw)
        wide = max(wide, d.textlength(note, font=F["small"]))
        y1 = bottom - 52
        y0 = y1 - (20 + 21 * len(lines) + (21 if note else 0))
        d.rounded_rectangle((12, y0, min(W - 12, round(52 + fw + wide)), y1), radius=14, fill=BG)
        d.text((26, y0 + 10), face, font=F["small"], fill=ACCENT, anchor="la")
        x, y = 26 + fw + 12, y0 + 10
        for line in lines:
            d.text((x, y), line, font=F["small"], fill=BODY if busy else TEXT, anchor="la")
            y += 21
        if note:
            d.text((x, y), note, font=F["small"], fill=MUTED, anchor="la")

    def cam_rows(self):
        """The Camera tab's list: your cameras, all of them at once (the grid, when you've more than one), a row to
        add one, then the ones on the network."""
        cam = self.camera
        rows = [("cam", c) for c in cam.cams] + ([("grid", None)] if len(cam.cams) > 1 else []) + [("add", None)]
        found = cam.found_list()
        if found:
            rows.append(("label", "On your network"))
            rows += [("found", f) for f in found]
        return rows

    def render_cameras(self):
        if self.cam_menu:
            if self.camera.mine(self.cam_menu["addr"]):
                return self.render_cam_menu()
            self.cam_menu = None                      # (taken out meanwhile, on the web page)
        F = self.fonts
        cam = self.camera
        img, d = self.canvas()
        W, H = self.fb.w, self.fb.h
        self.header(img, d)
        rows = self.cam_rows()
        n = len(rows)
        if rows[min(self.cam_sel, n - 1)][0] == "label":
            self.cam_sel += 1
        sel = self.cam_sel = max(0, min(self.cam_sel, n - 1))
        d.text((20, self.LIST_TOP + 10), "Your cameras" if cam.cams else "No cameras yet",
               font=F["small"], fill=MUTED, anchor="lm")
        if cam.scanning:
            d.text((W - 20, self.LIST_TOP + 10), "Looking at them…", font=F["small"], fill=MUTED, anchor="rm")
        top_y = self.LIST_TOP + 28
        shown = max(1, (H - self.FOOTER - top_y) // self.ROW_H)
        top = self.tops.get("cameras", 0)
        top = sel if sel < top else (sel - shown + 1 if sel >= top + shown else top)
        top = max(0, min(top, n - shown))
        self.tops["cameras"] = top
        x0, x1 = 12, W - 22
        for r, i in enumerate(range(top, min(top + shown, n))):
            kind, entry = rows[i]
            y = top_y + r * self.ROW_H
            mid = y + self.ROW_H / 2
            if kind == "label":
                d.text((x0 + 18, mid + 8), entry, font=F["small_b"], fill=MUTED, anchor="lm")
                continue
            self.tappable((0, y, W, y + self.ROW_H), "sel", "attr", "cam_sel", i)
            selected = i == sel
            if selected:
                d.rounded_rectangle((x0, y + 3, x1, y + self.ROW_H - 3), radius=10, fill=ROW)
                d.rounded_rectangle((x0, y + 13, x0 + 4, y + self.ROW_H - 13), radius=2, fill=ACCENT)
            bx0, by0, bx1, by1 = x0 + 18, y + 6, x0 + 18 + 48, y + self.ROW_H - 6
            if kind == "add":
                d.rounded_rectangle((bx0, by0, bx1, by1), radius=8, outline=ACCENT, width=2)
                cxm, cym = (bx0 + bx1) / 2, (by0 + by1) / 2
                d.line((cxm - 8, cym, cxm + 8, cym), fill=ACCENT, width=3)
                d.line((cxm, cym - 8, cxm, cym + 8), fill=ACCENT, width=3)
                title, right, colour = "Add a camera…", "", MUTED
            elif kind == "grid":                      # all of them at once: the grid's shape, as a little picture
                across, down = grid_shape(len(cam.cams), self.grid_screen())
                d.rounded_rectangle((bx0, by0, bx1, by1), radius=6, fill=BG if selected else ROW)
                gw, gh = (bx1 - bx0 - 8 - 3 * (across - 1)) / across, (by1 - by0 - 8 - 3 * (down - 1)) / down
                for c in range(across * down):
                    x, y = bx0 + 4 + (c % across) * (gw + 3), by0 + 4 + (c // across) * (gh + 3)
                    d.rectangle((x, y, x + gw, y + gh), fill=ACCENT if selected else MUTED)
                title, colour = "All at once", MUTED
                right = f"{across} × {down}" + (" a page" if len(cam.cams) > across * down else "")
            else:
                k = cam_key(entry["addr"])
                th = cam.thumbs.get(k)
                if th:
                    pic = turn_picture(th[1], cam.turn_of(entry["addr"]))
                    s = min(48 / pic.width, 36 / pic.height)
                    pic = pic.resize((max(1, int(pic.width * s)), max(1, int(pic.height * s))))
                    d.rounded_rectangle((bx0, by0, bx1, by1), radius=6, fill=BG)
                    img.paste(pic, (int(bx0 + (48 - pic.width) / 2), int(by0 + (36 - pic.height) / 2)))
                else:
                    d.rounded_rectangle((bx0, by0, bx1, by1), radius=6, fill=BG if selected else ROW)
                    d.ellipse(((bx0 + bx1) / 2 - 9, (by0 + by1) / 2 - 9, (bx0 + bx1) / 2 + 9,
                               (by0 + by1) / 2 + 9), outline=MUTED, width=2)
                title = cam.name_of(entry["addr"]) if kind == "cam" else entry["name"]
                gone = k in cam.missing and k not in cam.thumbs
                right = "Can't reach" if gone else "USB" if entry.get("usb") else cam_host(entry["addr"])
                colour = WARN if gone else MUTED
            tx = bx1 + 14
            rw = d.textlength(right, font=F["small"]) if right else 0
            if right:
                d.text((x1 - 14, mid), right, font=F["small"], fill=colour, anchor="rm")
            font = F["row_b"] if selected else F["row"]
            d.text((tx, mid), self.fit(d, title, font, x1 - 14 - rw - 16 - tx), font=font,
                   fill=TEXT if selected else BODY, anchor="lm")
        if n == 1:                                    # nothing yet but the row to add one
            y = top_y + self.ROW_H + 18
            for line in ("Any camera on your network: its address and",
                         "port, or its link. A Pi can share its camera",
                         "too: sudo bash setup.sh --camera on that Pi.",
                         on_pc("A camera plugged into this Pi shows up here.")):
                d.text((W / 2, y), line, font=F["small"], fill=MUTED, anchor="mm")
                y += 22
        kind, entry = rows[sel]
        if kind == "grid":
            hints = [("A", "Watch"), ("L R", "Tabs"), ("B", "Home")]
        elif kind == "cam" and entry.get("usb"):
            hints = [("A", "Watch"), ("Y", "Rotate"), ("START", "Settings"), ("B", "Home")]
        elif kind == "cam":
            remove = ("X", "Remove" if self.confirm[0] != "camdel:" + cam_key(entry["addr"]) else "Remove it")
            hints = [("A", "Watch"), ("Y", "Rotate"), ("START", "Settings"), remove, ("B", "Home")]
        else:
            hints = [("A", "Add"), ("L R", "Tabs"), ("B", "Home")]
        about = ""
        if kind == "grid":
            about = f"Your {len(cam.cams)} cameras' live pictures"
        elif entry and entry.get("usb"):
            about = "Plugged in here"
        elif entry:
            about = entry["addr"].split("://", 1)[-1]
            what = cam.kind_shown(entry["addr"], entry.get("server", ""))
            about += f" · {what}" if what else ""
        self.footer(d, hints, right=about)
        self.fb.show(img)

    # -- the grid: several of your cameras' live pictures at once ------------------------------------------------
    def grid_screen(self):
        """The screen's own size, as it's seen: a TV's holds more of the grid's pictures than a handheld's."""
        return getattr(self.fb, "real_w", self.fb.w), getattr(self.fb, "real_h", self.fb.h)

    def grid_layout(self):
        """The grid on this screen: (across, down, how many a page, how many pages)."""
        n = len(self.camera.cams)
        across, down = grid_shape(n, self.grid_screen())
        per = across * down
        return across, down, per, max(1, math.ceil(n / per))

    def grid_cells(self):
        """The grid's page that's up: [(its place among your cameras, the camera, (x0, y0, x1, y1))], as big as the
        space there is lets them be (on the whole screen: all of it), centred."""
        cams = self.camera.cams
        across, down, per, pages = self.grid_layout()
        self.grid_sel = sel = max(0, min(self.grid_sel, len(cams) - 1))
        W, H = self.fb.w, self.fb.h
        full = self.camera_full()
        top, bottom = (0, H) if full else (self.HEADER + 1, H if self.full_app() else H - self.FOOTER)
        gap = GRID_GAP // 2 if full else GRID_GAP
        cw, ch = (W - gap * (across + 1)) // across, (bottom - top - gap * (down + 1)) // down
        x = (W - across * cw - (across - 1) * gap) // 2
        y = top + (bottom - top - down * ch - (down - 1) * gap) // 2
        first = sel // per * per
        out = []
        for j, i in enumerate(range(first, min(len(cams), first + per))):
            x0, y0 = x + (j % across) * (cw + gap), y + (j // across) * (ch + gap)
            out.append((i, cams[i], (x0, y0, x0 + cw, y0 + ch)))
        return out

    def press_camgrid(self, name, repeat):
        """The grid: ◀▶▲▼ from one picture to the next, A that camera's on its own, L R a page of them (with more
        than a page: else the next tab, as ever), Y its picture turned, SELECT on the whole screen or back, B your
        cameras."""
        cams = self.camera.cams
        n = len(cams)
        across, down, per, pages = self.grid_layout()
        if name == "b":
            if not repeat:
                self.camera_list()
            return None
        if name in ("l", "r") and pages < 2:
            return "pass"
        if not n or (repeat and name not in ("up", "down", "left", "right")):
            return None
        sel = max(0, min(self.grid_sel, n - 1))
        page, at = divmod(sel, per)
        here = min(per, n - page * per)               # (how many on this page)
        if name in ("l", "r"):
            page = (page + (1 if name == "r" else -1)) % pages
            at = min(at, n - page * per - 1)
        elif name in ("left", "right"):
            at = (at + (1 if name == "right" else -1)) % here
        elif name == "down":
            at = at + across if at + across < here else at % across
        elif name == "up":
            at = at - across if at >= across else at + across * ((here - 1 - at) // across)
        elif name == "a":
            self.camera_open(cams[sel]["addr"])
            return None
        elif name == "y":
            self.camera_turn(cams[sel]["addr"])
            return None
        elif name == "select":
            self.camera_full_flip()
            return None
        else:
            return None
        self.grid_sel = page * per + at
        self.dirty = True
        return None

    def render_camgrid(self, picture_only=False):
        """Your cameras' live pictures at once, a page of them: each as big as its place lets it be, with its name,
        the one picked outlined. picture_only: new pictures and nothing else: just their places are drawn again, on
        the grid as last drawn (its top and its buttons kept a moment), and just they're written to the screen."""
        from ..fine import ImageDraw, scale
        cam = self.camera
        W, H = self.fb.w, self.fb.h
        full = self.camera_full()
        cells = self.grid_cells()
        s = scale()
        cam.grid.want({e["addr"]: ((x1 - x0) * s, (y1 - y0) * s) for _, e, (x0, y0, x1, y1) in cells})
        kept, now = self.grid_img, time.monotonic()
        if picture_only and kept is not None and kept[0].size == (W, H) and kept[2] == full and not self.msg \
                and now - kept[1] < CAM_PAGE_FOR:
            img = kept[0].copy()                      # (the one on the screen's kept as it is: the web page's copy)
            d = ImageDraw.Draw(img)
            boxes = []
            for i, entry, box in cells:
                feed = cam.grid.feed(entry["addr"])
                if feed is not None and feed.pic is not None and feed.at != feed.drawn:
                    self.grid_cell(img, d, i, entry, box, feed)
                    boxes.append(box)
            self.grid_img = (img, kept[1], full)
            if boxes and hasattr(self.fb, "show_part"):
                self.fb.show_part(img, (min(b[0] for b in boxes), min(b[1] for b in boxes),
                                        max(b[2] for b in boxes), max(b[3] for b in boxes)))
            elif boxes:
                self.fb.show(img)
            return
        img, d = self.canvas(FULL_BG if full else None)
        across, down, per, pages = self.grid_layout()
        if not full:
            self.header(img, d)
            hints = [("A", "Watch"), ("Y", "Rotate")] + ([("L R", "Page")] if pages > 1 else []) + [("B", "Cameras")]
            right = f"Page {self.grid_sel // per + 1} of {pages}" if pages > 1 else ""
            self.footer(d, hints, right=right, pill=False)
        if not cells:
            self.empty_state(d, "No cameras", "Press B to add one")
        for i, entry, box in cells:
            self.grid_cell(img, d, i, entry, box, cam.grid.feed(entry["addr"]))
            self.tappable(box, "sel", "attr", "grid_sel", i)
        self.msg_pill(d, low=full)
        self.grid_img = (img, now, full)
        self.fb.show(img)

    def grid_cell(self, img, d, i, entry, box, feed):
        """One of the grid's places: its camera's picture, as big as fits (or why there's none), its name over its
        foot, outlined when it's the one picked."""
        from ..fine import made_fine, scale
        F = self.fonts
        x0, y0, x1, y1 = box
        cw, ch = x1 - x0, y1 - y0
        d.rectangle(box, fill=FULL_BG)
        pic = feed.pic if feed is not None else None
        if pic is not None:
            s = scale()
            if pic.width > cw * s or pic.height > ch * s:   # (made for a bigger place, a moment ago: the whole screen)
                pic = fit_picture(pic, (cw * s, ch * s))
            pic = made_fine(pic, s)
            img.paste(pic, (x0 + (cw - pic.width) // 2, y0 + (ch - pic.height) // 2))
            feed.drawn = feed.at
            if feed.stale:                            # nothing new for a while: the last stays, and says why
                label = "Reconnecting…"
                tw = d.textlength(label, font=F["small"])
                d.rounded_rectangle((x0 + cw / 2 - tw / 2 - 12, y0 + 8, x0 + cw / 2 + tw / 2 + 12, y0 + 36),
                                    radius=14, fill=ROW)
                d.text((x0 + cw / 2, y0 + 22), label, font=F["small"], fill=TEXT, anchor="mm")
        else:
            cx, cy = x0 + cw / 2, y0 + ch / 2 - 12
            r = max(8, min(22, ch // 8))
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=MUTED, width=2)
            d.ellipse((cx - r / 3, cy - r / 3, cx + r / 3, cy + r / 3), fill=MUTED)
            why = "Can't reach it" if feed is not None and feed.lost else "Connecting"
            d.text((cx, cy + r + 16), self.fit(d, why, F["small"], cw - 16), font=F["small"], fill=MUTED, anchor="mm")
        name = self.fit(d, self.camera.name_of(entry["addr"]), F["small"], cw - 44)
        tw = d.textlength(name, font=F["small"])
        d.rounded_rectangle((x0 + 6, y1 - 34, x0 + 30 + tw, y1 - 6), radius=14, fill=BG)
        d.text((x0 + 18, y1 - 20), name, font=F["small"], fill=TEXT, anchor="lm")
        if i == self.grid_sel:
            d.rectangle(box, outline=ACCENT, width=3)
