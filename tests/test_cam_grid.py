"""The Camera tab's grid (pitato/cameras.py's Grid and Feed, pitato/screens/camera.py, media mode's loop): with more
than one of your cameras, the list's row after them shows them all at once, live; as many as the screen holds (2 x 2
on a handheld's 640 x 480, 3 x 3 on a TV: two side by side, three in a 2 x 2), a page at a time past that (L R); each
picture decoded no bigger than its place, a Pi's camera asked for no more pictures a second than the grid shows
(fewer each with more of them, and on a slower Pi), just the places with a new picture written to the screen; ◀▶▲▼
pick one, A watches it alone (the grid's let go), B your cameras, SELECT the whole screen; one that can't be reached
says so; the grid's kept for next time, and let go of when you leave the tab."""
import io, json, os, selectors, shutil, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
from pitato import cameras as C
from PIL import Image

ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


COLOURS = [(220, 40, 40), (40, 200, 60), (40, 70, 220), (230, 210, 40), (200, 50, 200), (40, 210, 210),
           (250, 140, 30), (130, 130, 130), (250, 250, 250)]


def jpeg(colour):
    b = io.BytesIO()
    Image.new("RGB", (640, 480), colour).save(b, "JPEG", quality=85)
    return b.getvalue()


class Cam(BaseHTTPRequestHandler):
    """A Pi's camera, as camera.py's answers: a stream of its own colour, 20 pictures a second."""
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def do_GET(self):
        srv = self.server
        srv.paths.append(self.path)
        if self.path.startswith("/api/camera/stream"):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            srv.watching += 1
            try:
                while not srv.done:
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
                                     % len(srv.pic) + srv.pic + b"\r\n")
                    self.wfile.flush()
                    time.sleep(0.05)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                srv.watching -= 1
            return
        body, ctype = (srv.pic, "image/jpeg") if self.path == "/api/camera.jpg" else \
            (json.dumps({"ok": True, "available": False}).encode(), "application/json")
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


def serve(colour):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Cam)
    srv.daemon_threads, srv.done, srv.pic, srv.paths, srv.watching = True, False, jpeg(colour), [], 0
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


servers = [serve(c) for c in COLOURS[:8]]
ADDRS = [f"127.0.0.1:{s.server_address[1]}" for s in servers]
with __import__("socket").socket() as sk:        # (an address nothing answers at: a camera that's off)
    sk.bind(("127.0.0.1", 0))
    OFF = f"127.0.0.1:{sk.getsockname()[1]}"
NAMES = ["Den", "Kitchen", "Porch", "Garage", "Attic", "Yard", "Hall", "Shed", "Office"]

S = SP + "/t_cam_grid"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME)
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PADS_FILE = S + "/pads.json"
g.COMPUTERS_FILE = S + "/computers.json"; g.NET_ROOT = S + "/net"; g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for key in ("files", "dirs"):
        if key in t:
            t[key] = [x.replace("/home/*", HOME) for x in t[key]]
import gk_static; gk_static.use_home(g, HOME)   # noqa: E402,E702  (camera.txt: here, not static/'s)
json.dump({"settings": {}}, open(g.STATE_FILE, "w"))
real_run = subprocess.run
subprocess.run = lambda cmd, *a, **k: (type("R", (), {"stdout": "1", "returncode": 0, "stderr": ""})()
                                       if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) in
                                       {"chvt", "fgconsole", "setterm", "amixer", "iw", "iwgetid", "nmcli", "vcgencmd"}
                                       else real_run(cmd, *a, **k))


class FB:
    w, h = 640, 480
    real_w, real_h = 640, 480

    def __init__(self):
        self.shown, self.last = [], None      # (when, "all" or the box)

    def show(self, img):
        self.last = img.copy()
        self.shown.append((time.monotonic(), "all"))

    def show_part(self, img, box):
        self.last = img.copy()
        self.shown.append((time.monotonic(), tuple(box)))

    def blank_outside(self, box):
        pass

    def invalidate(self):
        pass

    def close(self):
        pass


g.Framebuffer = FB
C.slow_pi = lambda: False
m = g.Media(); m.enter()
ci = next(k for k, t in enumerate(g.LIBRARY) if t["type"] == "camera")


def cameras(addrs):
    """Your cameras: these (named as NAMES), each known as a Pi's camera with a stream (camera.py's)."""
    open(HOME + "/camera.txt", "w").write("".join(f"camera = {a}   {n}\n" for a, n in zip(addrs, NAMES)))
    for a in addrs:
        m.camera.known[C.cam_key(a)] = {"kind": "pie", "url": "http://" + a, "name": "", "server": "Pietato camera"}


def run(secs, until=None):
    """Media mode's loop, as app.run has it, for secs (or till until() says so)."""
    sel = selectors.DefaultSelector()
    sel.register(m.wake_r, selectors.EVENT_READ, "wake")
    end = time.monotonic() + secs
    while time.monotonic() < end and not (until and until()):
        for key, _ in sel.select(m.tick_limit()):
            m.woken()
        m.tick()
        m.flush()
    sel.close()


def colour_at(x, y):
    pic = m.fb.last
    if pic is None or pic.size != (m.fb.w, m.fb.h):
        return None
    return pic.convert("RGB").getpixel((int(x), int(y)))


def near(a, b):
    return a is not None and all(abs(p - q) < 40 for p, q in zip(a, b))


def shown_colours():
    """Each of the grid's places on the screen now: the colour at its middle, its camera's (by its place)."""
    return [(colour_at((x0 + x1) / 2, (y0 + y1) / 2), i) for i, _, (x0, y0, x1, y1) in m.grid_cells()]


def all_live():
    return all(near(c, COLOURS[i]) for c, i in shown_colours())


# ---- the grid's shape: as the screen and how many cameras say ---------------------------------------------------
GPI, LCD, TV, HD, TV4K = (640, 480), (240, 280), (1920, 1080), (1280, 720), (3840, 2160)
shapes = [C.grid_shape(n, sc) for n, sc in ((1, GPI), (2, GPI), (3, GPI), (4, GPI), (5, GPI), (9, GPI), (4, LCD),
                                            (9, LCD), (2, TV), (4, TV), (5, TV), (6, HD), (9, TV), (12, TV), (9, TV4K))]
check(f"the grid's shape: as many as they need (two side by side), 2 x 2 at most on a handheld's screen, 3 x 3 on a "
      f"TV (720p and up) ({shapes})", shapes == [(1, 1), (2, 1), (2, 2), (2, 2), (2, 2), (2, 2), (2, 2), (2, 2),
                                                 (2, 1), (2, 2), (3, 2), (3, 2), (3, 3), (3, 3), (3, 3)])
fast = [round(C.grid_fps(n), 2) for n in (1, 4, 9)]
C.slow_pi = lambda: True
slow = [round(C.grid_fps(n), 2) for n in (1, 4, 9)]
C.slow_pi = lambda: False
check(f"...each picture shown at most 10 a second on a Pi 4, 5 on a slower one, fewer each with more of them "
      f"({fast}, {slow})", fast == [10, 10, 6.67] and slow == [5, 5, 2.22])

# ---- the list: all of them at once, first, with more than one ------------------------------------------------------
cameras(ADDRS[:1])
m.open_app(ci)
one = [k for k, _ in m.cam_rows()]
cameras(ADDRS[:4])
m.open_app(ci)
m.press("b")                                     # (your cameras)
end = time.monotonic() + 3.0                     # (the first camera's own picture, opened and left: its threads go, and
while time.monotonic() < end and any(t.name in ("cam-picture", "cam-control") for t in threading.enumerate()):
    time.sleep(0.02)                             #  what one asked of the camera meanwhile is in before the grid's
time.sleep(0.2)                                  #  asking is counted, below)
rows = [k for k, _ in m.cam_rows()]
check(f"the list: with one camera, no grid; with four, all of them at once after them ({one}, then {rows})",
      one == ["cam", "add"] and rows == ["cam", "cam", "cam", "cam", "grid", "add"] and m.on_camera_list())

# ---- four at once, 2 x 2, live -----------------------------------------------------------------------------------
GRID_ROW = 4
m.cam_sel = GRID_ROW
m.press("a")
for s in servers:
    s.paths.clear()
m.fb.shown.clear()
run(4.0, until=lambda: len(m.fb.shown) > 30 and all_live())
cells = m.grid_cells()
check(f"A on it: the grid, 2 x 2 ({m.grid_layout()}), each camera's live picture in its place "
      f"({[c for c, _ in shown_colours()]})", m.on_camera_grid() and m.grid_layout() == (2, 2, 4, 1)
      and len(cells) == 4 and all_live())
asked = [[p for p in s.paths if p.startswith("/api/camera/stream")] for s in servers[:4]]
check(f"...each a Pi's camera's stream, asked for no more than the grid shows ({asked})",
      all(p == ["/api/camera/stream?fps=10"] for p in asked))
feeds = [m.camera.grid.feed(a) for a in ADDRS[:4]]
sizes = [f.pic.size if f and f.pic else None for f in feeds]
check(f"...each picture made its place's size on its own thread ({sizes}, in {cells[0][2]})",
      all(s and s[0] <= cells[0][2][2] - cells[0][2][0] and s[1] <= cells[0][2][3] - cells[0][2][1]
          and s[1] > 100 for s in sizes))
parts = [what for _, what in m.fb.shown if what != "all"]
whole = cells[0][2][2] - cells[0][2][0], cells[0][2][3] - cells[0][2][1]
check(f"...just the places with a new picture written to the screen, mostly ({len(parts)} of {len(m.fb.shown)}: "
      f"{parts[:2]})", len(parts) >= len(m.fb.shown) * 0.6 and any(b[2] - b[0] == whole[0] for b in parts))
check(f"...and not the one camera's picture the tab shows on its own ({m.camera.frame})", m.camera.frame is None)
state = json.load(open(g.STATE_FILE)) if os.path.exists(g.STATE_FILE) else {}
check(f"...kept for next time ({state.get('cam_grid')})", state.get("cam_grid") is True)

# ---- picking one, and watching it alone -------------------------------------------------------------------------
went = []
for key in ("right", "down", "left", "up", "down", "right"):
    m.press(key)
    went.append(m.grid_sel)
check(f"◀▶▲▼: from one to the next, round each row and column ({went})", went == [1, 3, 2, 0, 2, 3])
m.press("a")
run(3.0, until=lambda: m.camera.frame is not None and not m.camera.grid.feeds and sum(s.watching for s in servers) == 1)
check(f"A: that camera on its own ({m.camera.title}), the grid's pictures let go ({len(m.camera.grid.feeds)} left; "
      f"watched: {[s.watching for s in servers[:4]]})", m.on_camera_page() and m.camera.title == "Garage"
      and m.camera.frame is not None and not m.camera.grid.feeds and [s.watching for s in servers[:4]] == [0, 0, 0, 1])
state = json.load(open(g.STATE_FILE))
check(f"...and that's kept for next time instead ({state.get('cam_grid')}, {state.get('camera')})",
      not state.get("cam_grid") and state.get("camera") == ADDRS[3])
m.press("b")
m.cam_sel = GRID_ROW
m.press("a")
check(f"B, then the grid again: the camera you were watching picked ({m.grid_sel})", m.on_camera_grid()
      and m.grid_sel == 3)
m.press("b")
check(f"B on the grid: your cameras, all of them at once picked ({m.cam_rows()[m.cam_sel][0]})",
      m.on_camera_list() and m.cam_rows()[m.cam_sel][0] == "grid" and not m.camera.grid.feeds)

# ---- the whole screen (SELECT), and back ---------------------------------------------------------------------------
m.press("a")
m.press("select")
run(3.0, until=all_live)
full = m.grid_cells()
check(f"SELECT: the grid on the whole screen, each picture bigger ({full[0][2]}, {full[3][2]})",
      full[0][2][1] <= 2 and full[3][2][3] >= 478 and all_live()
      and m.camera.grid.feed(ADDRS[0]).pic.size[1] > sizes[0][1])
m.press("select")
run(0.5)
check(f"...and back ({m.grid_cells()[0][2]})", m.grid_cells()[0][2][1] > 40)

# ---- more than a page: L R ------------------------------------------------------------------------------------------
cameras(ADDRS[:4] + [OFF])
m.go_home()                                      # (out of the tab from the grid: HOME)
gone = not m.camera.grid.feeds
m.open_app(ci)
check(f"five cameras on a handheld: still 2 x 2, two pages ({m.grid_layout()}), the grid as it was left (let go "
      f"meanwhile: {gone})", m.on_camera_grid() and m.grid_layout() == (2, 2, 4, 2) and gone)
m.grid_sel = 0
m.press("r")
lost = lambda: m.camera.grid.feed(OFF) is not None and m.camera.grid.feed(OFF).lost   # noqa: E731
run(8.0, until=lost)
check(f"R: the next page ({[e['name'] for _, e, _ in m.grid_cells()]}), the first's let go "
      f"({len(m.camera.grid.feeds)} going)", [e["name"] for _, e, _ in m.grid_cells()] == ["Attic"]
      and list(m.camera.grid.feeds) == [C.cam_key(OFF)])
check("...one that can't be reached: it says so", lost())
m.press("l")
run(3.0, until=all_live)
check(f"L: the first page again ({[e['name'] for _, e, _ in m.grid_cells()]})",
      [e["name"] for _, e, _ in m.grid_cells()] == NAMES[:4] and all_live())

# ---- leaving the tab: all of it let go ----------------------------------------------------------------------------
m.go_home()
time.sleep(1.0)
check(f"leaving the tab: every picture let go ({[s.watching for s in servers]}, {len(m.camera.grid.feeds)})",
      not m.camera.grid.feeds and sum(s.watching for s in servers) == 0)

# ---- a TV: 3 x 3 ------------------------------------------------------------------------------------------------
m.fb.w, m.fb.h = 960, 540                        # (a 1080p TV: the menus are 960 x 540, each pixel 2 x 2)
m.fb.real_w, m.fb.real_h = 1920, 1080
cameras(ADDRS[:8] + [OFF])
m.open_app(ci)
for s in servers:
    s.paths.clear()
live = lambda: all(near(c, COLOURS[i]) for c, i in shown_colours() if i < 8)   # noqa: E731
run(6.0, until=lambda: live() and lost())
check(f"on a TV: nine at once, 3 x 3 ({m.grid_layout()}), each live; the one that's off says so",
      m.on_camera_grid() and m.grid_layout() == (3, 3, 9, 1) and len(m.grid_cells()) == 9 and live() and lost())
asked = {p for s in servers for p in s.paths if p.startswith("/api/camera/stream")}
check(f"...each asked for fewer pictures a second, as there are more of them ({asked})",
      asked == {"/api/camera/stream?fps=7"})
m.go_home()
for s in servers:
    s.done = True
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}", flush=True)
os._exit(0)
