"""A camera's picture on the whole screen (screens/camera.py): SELECT on it, as on Apps' pages, and again to come back.
Full screen: just the picture, filling the screen; no status bar or tabs, no buttons along the bottom,
no camera's name; a notice low down, where the buttons would be. A new picture from the camera: just it drawn again
(the whole screen's its part), the same as the page drawn afresh. Kept for next time, and for every camera; your
cameras' list as ever. On a camera that turns: SELECT let go quickly is full screen, held long it's Follow me, as
before. The hints along the bottom don't say it (as Apps' pages don't); the notice does. On a 1.69 inch LCD that's
the Pi's screen, upright or turned on its side, and with the camera turned on its side too: the picture the right way
up, filling it edge to edge (its edges cut off where it's another shape, no black bars)."""
import io, json, os, shutil, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
try:
    import evdev  # noqa: F401  (media mode's controllers: a stand-in where it isn't installed)
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
S = SP + "/t_cam_full"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Pictures")
sys.path.insert(0, TESTS)
import numpy as np
import pietato_all as g
import pitato.lcd as L
from PIL import Image

g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    if t["type"] == "camera":
        t["files"] = [S + "/home/*/camera.txt"]
import gk_static; gk_static.use_home(g, HOME)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


COLOURS = {"red": (230, 30, 30), "green": (30, 200, 60), "blue": (40, 60, 220), "white": (240, 240, 240)}
UPRIGHT = ("red", "green", "blue", "white")


def quarters_picture(w=640, h=480, shade=0):
    """Red top left, green top right, blue bottom left, white bottom right (a little darker with shade)."""
    im = Image.new("RGB", (w, h))
    for (x, y), c in (((0, 0), "red"), ((1, 0), "green"), ((0, 1), "blue"), ((1, 1), "white")):
        im.paste(tuple(max(0, v - shade) for v in COLOURS[c]), (x * w // 2, y * h // 2, (x + 1) * w // 2,
                                                                (y + 1) * h // 2))
    return im


def nearest(px):
    return min(COLOURS, key=lambda c: sum((a - b) ** 2 for a, b in zip(COLOURS[c], px)))


def quarters(im, box=None):
    """The colours at the middles of a picture's quarters (of box in it): (top left, top right, bottom left, bottom
    right)."""
    im = im.convert("RGB")
    x0, y0, x1, y1 = box or (0, 0, im.width, im.height)
    return tuple(nearest(im.getpixel((int(x0 + (x1 - x0) * fx), int(y0 + (y1 - y0) * fy))))
                 for fx, fy in ((.25, .25), (.75, .25), (.25, .75), (.75, .75)))


def jpeg(im):
    b = io.BytesIO(); im.save(b, "JPEG", quality=92); return b.getvalue()


PICS = {"now": jpeg(quarters_picture())}
ptz = []


class Cams(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, body, ctype="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        if self.path == "/snap.jpg" and self.server.kind == "link":
            return self.reply(PICS["now"], "image/jpeg")
        if self.server.kind == "pie":
            if self.path == "/api/ptz":
                return self.reply({"ok": True, "available": True, "position": {"pan": 0, "tilt": 0, "zoom": 0.3},
                                   "follow": {"can": True, "on": False}, "sleep": {"can": True, "asleep": False},
                                   "name": "Turner"})
            if self.path == "/api/camera.jpg":
                return self.reply(PICS["now"], "image/jpeg")
        self.send_response(404); self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        ptz.append((self.path, json.loads(self.rfile.read(n) or b"{}")))
        self.reply({"ok": True})


servers = []
for kind in ("link", "pie"):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Cams)
    srv.kind = kind
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    servers.append(srv)
g.CAM_PORTS = ()
g.CAM_LINKS = []
PORCH = f"http://127.0.0.1:{servers[0].server_address[1]}/snap.jpg"
TURNER = f"127.0.0.1:{servers[1].server_address[1]}"
open(HOME + "/camera.txt", "w").write(f"camera = {PORCH}   Porch\ncamera = {TURNER}   Turner\n")
shots, parts, foot = [], [], {}


class FB:
    w, h = 640, 480

    def show(self, img):
        shots.append(img.copy())

    def show_part(self, img, box):
        parts.append(tuple(box))
        self.show(img)

    def close(self):
        pass


m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
real_footer = m.footer


def footer(d, items, *a, **k):
    foot.update(items=[tuple(i[:2]) for i in items])
    return real_footer(d, items, *a, **k)


m.footer = footer
toasts = []
real_toast = m.toast
m.toast = lambda text, *a, **k: (toasts.append(text), real_toast(text, *a, **k))[1]
ci = m.tab_index("camera")
m.state["camera"] = PORCH
m.tab = ci - 1
m.switch_tab(1)
cam = m.camera


def settle(cond, secs=8):
    end = time.time() + secs
    while time.time() < end:
        m.tick(); m.flush()
        if cond():
            return True
        time.sleep(0.05)
    return False


def tap(name, secs=0.05):
    m.press(name); settle(lambda: False, secs); m.release(name); m.tick(); m.flush()


def redraw():
    m.dirty = True; m.flush()
    return shots[-1].convert("RGB")


def rows_are_picture(img, ys):
    """Each of these rows is the camera's picture all the way across (none of the page's own colours), but for
    where its quarters meet (a JPEG's colours run into each other there)."""
    a = np.asarray(img.convert("RGB")).astype(int)
    w = a.shape[1]
    keep = np.r_[0:w // 2 - w // 16, w // 2 + w // 16:w]
    want = np.array(list(COLOURS.values()))
    for y in ys:
        row = a[y][keep]
        far = np.min(((row[:, None, :] - want[None, :, :]) ** 2).sum(axis=2), axis=1)
        if (far > 48 ** 2).any():
            return False
    return True


check(f"the Camera tab, on Porch (a picture link): {cam.addr}", m.on_camera_page() and cam.addr == PORCH)
check("Porch's picture", settle(lambda: cam.frame is not None))
page = redraw()
hints = foot.get("items")
check(f"as ever: the tabs along the top, the buttons along the bottom ({hints}); none of them says full screen",
      not rows_are_picture(page, [5, 30]) and not rows_are_picture(page, [470]) and hints
      and ("A", "Photo (hold: video)") in hints and all("Full" not in label for _, label in hints)
      and not m.camera_full())
del toasts[:]
tap("select")
check(f"SELECT: full screen, and a notice says how to leave it ({toasts})", m.camera_full()
      and toasts == ["Full screen. SELECT again to leave it"] and m.setting("cam_full") == "On")
m.msg = None
full = redraw()
check("...just the picture, on the whole screen: its 4:3 fills a 640 by 480 one, top to bottom, side to side",
      rows_are_picture(full, [0, 2, 30, 200, 300, 450, 477, 479]) and quarters(full) == UPRIGHT)
m.toast("Saved: Porch-1.jpg", 3)
with_note = redraw()
a = np.asarray(with_note).astype(int)
note_rows = [y for y in range(480) if abs(y - 240) > 16 and not rows_are_picture(with_note, [y])]
check(f"...a notice low down, where the buttons would be (rows {note_rows[:1]} to {note_rows[-1:]}), the picture "
      f"all round it", note_rows and note_rows[0] >= 480 - 50 and note_rows[-1] <= 480 - 12)
m.msg = None
n = len(parts)
PICS["now"] = jpeg(quarters_picture(shade=40))
got = settle(lambda: len(parts) > n and cam.frame is not None and cam.frame.getpixel((10, 10))[0] < 200, 6)
check(f"a new picture from the camera: just it drawn again, which is the whole screen now ({parts[-1:]})",
      got and parts[-1] == (0, 0, 640, 480))
quick = shots[-1].convert("RGB")
whole = redraw()
diff = np.abs(np.asarray(quick).astype(int) - np.asarray(whole).astype(int)).max()
check(f"...the same as the page drawn afresh ({diff})", diff <= 2)
PICS["now"] = jpeg(quarters_picture())
tap("b")
lst = redraw()
check("B: your cameras, as ever (the tabs along the top), full screen kept for next time",
      m.cam_list and not rows_are_picture(lst, [5, 30]) and m.camera_full())
tap("a")
m.msg = None
check("A on Porch: its picture again, on the whole screen, and no camera's name on it (bottom left: the picture)",
      settle(lambda: not m.cam_list and cam.frame is not None and cam.frame.getpixel((10, 10))[0] > 200)
      and rows_are_picture(redraw(), [0, 200, 300, 479] + list(range(436, 476))))
m.save_state()
saved = json.load(open(g.STATE_FILE)).get("settings", {}).get("cam_full")
check(f"...kept for next time ({saved})", saved == "On")
del toasts[:]
tap("select")
back = redraw()
check(f"SELECT again: back, the tabs and the buttons with it ({toasts})", not m.camera_full() and not toasts
      and not rows_are_picture(back, [5, 30]) and not rows_are_picture(back, [470]))

# a camera that turns: SELECT let go quickly, and held
tap("r")
check(f"R: Turner, which turns ({cam.addr})", settle(lambda: cam.addr == TURNER and cam.frame is not None
                                                     and cam.steers and cam.info))
m.press("select")
down = m.camera_full()
settle(lambda: False, 0.05)
m.release("select")
check(f"...SELECT down: nothing yet ({down}); let go quickly: full screen", not down and m.camera_full())
m.msg = None
check("...the whole screen its picture", rows_are_picture(redraw(), [0, 200, 300, 479]))
del ptz[:]
m.press("select"); settle(lambda: False, g.CAM_HOLD + 0.3); m.release("select")
check(f"...SELECT held: Follow me, as before ({ptz[-1:]}), still full screen",
      ptz and ptz[-1] == ("/api/ptz/follow", {"on": True}) and m.camera_full())
tap("select")
check("...and SELECT: back", not m.camera_full())
tap("select")
check("...and full screen again", m.camera_full())
tap("l")
check("L: Porch, full screen too (it's for every camera)", settle(lambda: cam.addr == PORCH and cam.frame is not None)
      and m.camera_full() and rows_are_picture(redraw(), [0, 200, 300, 479]))


# ---- a 1.69 inch LCD as the Pi's screen, turned on its side -------------------------------------------------------
class Glass:
    shown = None

    def show(self, frame):
        Glass.shown = frame.copy()

    def light(self, on):
        pass

    def close(self):
        pass


def glass_seen(turn):
    v = np.ascontiguousarray(np.rot90(Glass.shown, k=turn // 90))
    return L.picture_of(v.astype("<u2").tobytes(), v.shape[1], v.shape[0])


tv = m.fb
for turn in (0, 90):
    m.fb = L.LcdFb(Glass(), turn=turn, run=False)
    m.forget_drawn(); m.fine_scale()
    m.cam_base = None
    m.msg = None
    redraw()
    seen = glass_seen(turn)
    w, h = seen.size
    check(f"the LCD {'on its side (Rotate 90°)' if turn else 'upright'}: the picture fills the whole of it, edge to "
          f"edge, no black bars ({seen.size}; its 4:3 cut a little at its sides), the right way up ({quarters(seen)})",
          seen.size == ((280, 240) if turn else (240, 280)) and quarters(seen) == UPRIGHT
          and rows_are_picture(seen, [0, 2, h // 4, 3 * h // 4, h - 3, h - 1]))
cam.set_turn(cam.addr, 90)
m.cam_base = None
m.msg = None
redraw()
seen = glass_seen(90)
cam.set_turn(cam.addr, 0)
check(f"...the camera turned on its side too (Y): its picture's upright now, and still fills it, cut at its top and "
      f"bottom instead ({seen.size}; turned: {quarters(seen)})", seen.size == (280, 240)
      and quarters(seen) == ("blue", "red", "white", "green") and rows_are_picture(seen, [0, 2, 60, 180, 237, 239]))
m.cam_base = None
tap("select")
m.msg = None
redraw()
seen = glass_seen(90)
check(f"...SELECT: back, the picture between the tabs and the buttons, still the right way up ({quarters(seen)})",
      not m.camera_full() and not rows_are_picture(seen, [3]) and quarters(seen, (0, 40, 280, 200)) == UPRIGHT)
m.fb = tv
m.forget_drawn(); m.fine_scale()

# no camera chosen: as ever
m.camera_full_flip()
m.msg = None
cam.addr = None
m.cam_list = False
empty = redraw()
check("full screen, with no camera chosen: the page as ever (it says to pick one, between the tabs and the buttons)",
      m.camera_full() and not rows_are_picture(empty, [5]) and foot.get("items") == [("B", "Cameras")])
for srv in servers:
    srv.shutdown()
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}", flush=True)
