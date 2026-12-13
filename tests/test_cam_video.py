"""The Camera tab's videos (pitato/recording.py): A held on a camera's picture starts one (a tap of A is a photo, as
ever, and no video); the camera's pictures go into ~/Videos as they come, every one the camera sends (not only those
the screen shows), each at the moment it came, in a .mkv the Pi plays (copied in, not made again); the time it's gone
on, top right over the picture, with a red dot, each second; A again stops it, kept (owned like the folder, never seen
half made), said, and picked in Videos. Leaving the camera's picture keeps it too; a camera on its side, its video
turned as its picture is; it stops by itself, kept, when it's gone on too long or the disk's nearly full; without
ffmpeg, or before the first picture, it says why not."""
import io, json, os, shutil, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import pietato_all as g
from pitato import recording as R
from pitato.net import cam_key
from PIL import Image, ImageDraw

ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


S = SP + "/camvideo"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
for d in ("Pictures", "Videos"):
    os.makedirs(HOME + "/" + d)
for d in ("", "/Pictures", "/Videos"):
    os.chown(HOME + d, 1234, 1234)                  # someone other than root, like the Pi's user
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)   # noqa: E402,E702

FPS = 15


def picture(n, size=(320, 240)):
    """The camera's nth picture: its colour says which (red going up), a white bar on its left (which way up)."""
    im = Image.new("RGB", size, (min(250, 10 + n * 4), 60, 120))
    ImageDraw.Draw(im).rectangle((0, 0, size[0] // 8, size[1]), fill=(255, 255, 255))
    b = io.BytesIO(); im.save(b, "JPEG", quality=85); return b.getvalue()


sent = {"n": 0}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path != "/stream":
            self.send_response(404); self.end_headers(); return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        try:
            while True:
                if sent.get("pause"):
                    time.sleep(0.05)
                    continue
                sent["n"] += 1
                data = picture(sent["n"])
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(data)
                                 + data + b"\r\n")
                self.wfile.flush()
                time.sleep(1 / FPS)
        except (BrokenPipeError, ConnectionResetError):
            pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
ADDR = f"127.0.0.1:{srv.server_address[1]}"
open(HOME + "/camera.txt", "w").write(f"Porch = {ADDR}\n")
for t in g.LIBRARY:
    if t["type"] == "camera":
        t["files"] = [HOME + "/camera.txt"]
    if t["type"] == "photos":
        t["dirs"] = [HOME + "/Pictures"]
    if t.get("kind") == "video":
        t["dirs"] = [HOME + "/Videos"]

shots, said = [], []


class FB:
    w, h = 640, 480

    def show(self, img):
        shots.append(img.copy())

    def show_part(self, img, box):
        shots.append(img.copy())

    def close(self):
        pass


real_text = ImageDraw.ImageDraw.text
ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: (said.append(str(text)),
                                                            real_text(self, xy, text, *a, **k))[1]


def until(cond, secs=10):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        m.tick(); m.flush(); time.sleep(0.03)
    return cond()


def pump(secs):
    end = time.time() + secs
    while time.time() < end:
        m.tick(); m.flush(); time.sleep(0.03)


def drawn():
    said.clear()
    m.dirty = True
    m.flush()
    return list(said)


def videos():
    return sorted(f for f in os.listdir(HOME + "/Videos"))


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                        "stream=codec_name,width,height,nb_read_frames:format=duration", "-of", "json", path],
                       capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    st = (d.get("streams") or [{}])[0]
    return st.get("codec_name"), st.get("width"), st.get("height"), int(st.get("nb_read_frames") or 0), \
        float((d.get("format") or {}).get("duration") or 0)


def first_picture(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
                       capture_output=True)
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
m.camera.listen = lambda: None
m.camera.known[cam_key(ADDR)] = {"kind": "mjpeg", "url": f"http://{ADDR}/stream", "name": "", "server": ""}
ci, vi = m.tab_index("camera"), next(i for i, t in enumerate(g.LIBRARY) if t.get("kind") == "video")
m.tab = ci - 1; m.switch_tab(1)
if m.cam_list:                                     # (straight to its picture)
    m.camera_open(ADDR)
check("the Camera tab: the porch camera's picture", until(lambda: m.camera.frame is not None))
texts = drawn()
check(f"...A a photo, A held a video, along the bottom ({[t for t in texts if 'Photo' in t]})",
      "Photo (hold: video)" in texts)

# ---- a tap of A: a photo, as ever, and no video ----------------------------------------------------------------------
m.press("a"); pump(0.1); m.release("a")
check("A tapped: a photo in Pictures, no video", until(lambda: not m.camera.shooting and any(
    p.startswith("camera-") for p in os.listdir(HOME + "/Pictures")), 8) and m.camera.recording is None
      and videos() == [])
photos = len(os.listdir(HOME + "/Pictures"))

# ---- A held: a video ------------------------------------------------------------------------------------------------
m.press("a")
pump(g.CAM_HOLD + 0.3)
rec = m.camera.recording
check(f"A held: a video starts ({m.camera.action!r})", rec is not None and m.camera.action == "Recording a video")
m.release("a")
pump(0.2)
check("...let go: it goes on, and no photo was taken", m.camera.recording is rec and not m.camera.shooting
      and len(os.listdir(HOME + "/Pictures")) == photos)
texts = drawn()
check(f"...A stops it, along the bottom ({[t for t in texts if 'video' in t.lower()]})",
      "Stop video" in texts and "Photo (hold: video)" not in texts)
first_sent = sent["n"]
pump(2.6)
texts = drawn()
img = shots[-1].convert("RGB")
pill = [(x, y) for x in range(500, 640) for y in range(60, 100) if img.getpixel((x, y)) == (232, 72, 72)]
now = R.rec_time(rec.secs)
check(f"...how long it's gone on, top right over the picture, by a red dot (a photo just taken: under it) ({now}: "
      f"{[t for t in texts if ':' in t]})",
      now in texts and now.startswith("0:0") and len(pill) > 40)
frames_drawn = len(shots)
sent_was = sent["n"]
sent["pause"] = True                               # (the camera sends nothing for a moment: the time goes on)
time.sleep(0.3)
pump(1.2)
shown = [t for t in said if t.startswith("0:0")]
check(f"...each second shown as it comes, pictures or none ({shown})", R.rec_time(rec.secs) in shown
      and len(shots) > frames_drawn)
sent["pause"] = False
took = rec.secs
came = sent["n"] - first_sent
m.press("a")
check("A: it stops", m.camera.recording is None)
check("...kept: a video in Videos, said", until(lambda: [v for v in videos() if v.endswith(".mkv")], 15)
      and until(lambda: m.camera.saving_videos == 0, 15) and m.msg == "Saved to Videos")
vids = videos()
path = HOME + "/Videos/" + vids[0]
st = os.stat(path)
codec, w, h, frames, secs = probe(path)
check(f"...named as the photos are, owned like the folder, nothing half made left ({vids}, {st.st_uid}, "
      f"{oct(st.st_mode & 0o777)})", len(vids) == 1 and vids[0].startswith("camera-") and st.st_uid == 1234
      and oct(st.st_mode & 0o777) == "0o644")
check(f"...the camera's own pictures, copied in as they are ({codec}, {w} x {h}): every one that came while it "
      f"recorded, not just those shown ({frames} of {came} sent; {rec.left_out} left out)",
      codec == "mjpeg" and (w, h) == (320, 240) and frames >= came - 4 and rec.left_out == 0)
check(f"...each at the moment it came: as long as it recorded ({secs:.2f} s of {took:.2f})", abs(secs - took) < 0.6)
mplayer = shutil.which("mplayer")
if mplayer:
    r = subprocess.run([mplayer, "-vo", "null", "-ao", "null", "-nosound", "-benchmark", path], capture_output=True,
                       text=True, timeout=60)
    check("...it plays in the Videos tab's player (mplayer), to the end", "End of file" in r.stdout)
m.tab = vi - 1; m.switch_tab(1)
items = m.tab_items()
check(f"...and it's the one picked in Videos ({items[m.sels[vi]]['title'] if items else None})",
      items and items[m.sels[vi]]["src"] == path)
m.tab = ci - 1; m.switch_tab(1)
if m.cam_list:
    m.camera_open(ADDR)
until(lambda: m.camera.frame is not None and not m.camera.connecting)

# ---- the camera's picture left while it records: stopped, kept -------------------------------------------------------
m.press("a"); pump(g.CAM_HOLD + 0.3); m.release("a")
pump(1.2)
m.press("b")
check("recording again, then B (your cameras): stopped", m.camera.recording is None)
check(f"...kept all the same, and said ({m.msg!r})", until(lambda: len(videos()) == 2, 15)
      and until(lambda: m.camera.saving_videos == 0, 15) and "saved to Videos" in (m.msg or ""))
m.camera_open(ADDR)
until(lambda: m.camera.frame is not None)

# ---- a camera on its side: its video turned as its picture is --------------------------------------------------------
m.camera.set_turn(ADDR, 90)
pump(0.5)
m.press("a"); pump(g.CAM_HOLD + 0.3); m.release("a")
pump(1.5)
m.press("a")
until(lambda: len(videos()) == 3, 15); until(lambda: m.camera.saving_videos == 0, 15)
newest = max((HOME + "/Videos/" + v for v in videos()), key=os.path.getmtime)
codec, w, h, frames, secs = probe(newest)
pic = first_picture(newest)
check(f"a camera on its side (turned 90°): its video turned too ({w} x {h}), the white bar along the top, as on the "
      f"screen", (w, h) == (240, 320) and frames > 10 and pic.getpixel((120, 10))[1] > 200
      and pic.getpixel((120, 300))[1] < 120)
m.camera.set_turn(ADDR, 0)

# ---- it stops by itself, kept ---------------------------------------------------------------------------------------
was_most = R.REC_MOST
R.REC_MOST = 2
m.press("a"); pump(g.CAM_HOLD + 0.3); m.release("a")
check("gone on as long as it goes on for: it stops by itself", until(lambda: m.camera.recording is None, 8))
check(f"...kept, and it says why ({m.msg!r})", until(lambda: len(videos()) == 4, 15)
      and until(lambda: m.camera.saving_videos == 0, 15) and (m.msg or "").startswith("Stopped:")
      and "Saved to Videos" in m.msg)
R.REC_MOST = was_most
was_room = R.REC_ROOM
R.REC_ROOM = 1 << 62
m.press("a"); pump(g.CAM_HOLD + 0.3); m.release("a")
check("the disk nearly full: it stops by itself", until(lambda: m.camera.recording is None, 8))
check(f"...kept, and it says so ({m.msg!r})", until(lambda: len(videos()) == 5, 15)
      and until(lambda: m.camera.saving_videos == 0, 15) and "the disk is nearly full" in (m.msg or ""))
R.REC_ROOM = was_room

# ---- why not --------------------------------------------------------------------------------------------------------
real_which = shutil.which
shutil.which = lambda name, *a, **k: None if name == "ffmpeg" else real_which(name, *a, **k)
m.press("a"); pump(g.CAM_HOLD + 0.3); m.release("a")
check(f"no ffmpeg: it says why it can't ({m.camera.action!r}), and no photo either",
      m.camera.recording is None and m.camera.action == "Can't record: ffmpeg isn't installed"
      and not m.camera.shooting)
shutil.which = real_which
os.makedirs(S + "/bin")
open(S + "/bin/ffmpeg", "w").write("#!/bin/sh\ncat > /dev/null\nexit 1\n")   # (an ffmpeg that can't make it)
os.chmod(S + "/bin/ffmpeg", 0o755)
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]
before = videos()
m.press("a"); pump(g.CAM_HOLD + 0.3); m.release("a")
pump(1.0)
m.press("a")
until(lambda: m.camera.saving_videos == 0 and not m.camera.action.startswith("Saving"), 15)
check(f"ffmpeg couldn't make it: it says so ({m.camera.action!r}), nothing kept, nothing half made left "
      f"({videos()})", m.camera.action == "No video: it couldn't be saved" and videos() == before)
os.environ["PATH"] = os.environ["PATH"].split(":", 1)[1]
m.camera.frame = None
m.camera.start_recording()
check(f"no picture yet: it says so ({m.camera.action!r})", m.camera.recording is None
      and m.camera.action == "No picture to record yet")
check(f"none left half made in Videos ({videos()})", not [v for v in videos() if v.startswith(".")])
print("times:", [R.rec_time(s) for s in (7, 83, 3723)])
check("...its time: 0:07, 1:23, 1:02:03", [R.rec_time(s) for s in (7, 83, 3723)] == ["0:07", "1:23", "1:02:03"])

m.camera.stop()
srv.shutdown()
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
sys.exit(0 if all(ok_all) else 1)
