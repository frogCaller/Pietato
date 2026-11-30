"""The web page's requests: a server on this Pi only (webui.py asks it), and the key it wants."""
import hmac
import json
import os
import secrets
import select
import socket
import threading
import urllib.parse

from .config import CONTROL_KEY, CONTROL_PORT, home_dir
from .bot import Friend
from .screens.sketch import sketch_image, SKETCH_BYTES


# ---- the web page's requests ----------------------------------------------------------
class Control:
    """Requests from the web page, handed to the main loop (it owns the screen and the player)
    and answered once done."""

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = []
        self.r, self.w = os.pipe()
        os.set_blocking(self.r, False)
        os.set_blocking(self.w, False)

    def ask(self, cmd, timeout=25):
        job = {"cmd": cmd, "done": threading.Event(), "out": None}
        with self.lock:
            self.jobs.append(job)
        try:
            os.write(self.w, b".")                     # wake the main loop
        except OSError:
            pass                                       # (the pipe is full: it's awake already)
        if job["done"].wait(timeout):
            return job["out"]
        with self.lock:
            if any(j is job for j in self.jobs):       # never started: forget it
                self.jobs = [j for j in self.jobs if j is not job]
                return {"error": "Media mode is busy. Try again in a moment"}
        job["done"].wait(timeout)                      # started: let it finish
        return job["out"] or {"error": "Media mode is busy. Try again in a moment"}

    def take(self):
        try:
            while os.read(self.r, 4096):
                pass
        except OSError:
            pass
        with self.lock:
            jobs, self.jobs = self.jobs, []
        return jobs

    @staticmethod
    def done(job, out):
        job["out"] = out
        job["done"].set()


def control_key():
    """A new key for the control server, in a file only root and you (the web page) can read."""
    key = secrets.token_hex(16)
    try:
        os.makedirs(os.path.dirname(CONTROL_KEY), mode=0o755, exist_ok=True)
        tmp = CONTROL_KEY + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(key)
        st = os.stat(home_dir())
        os.chown(tmp, st.st_uid, st.st_gid)
        os.replace(tmp, CONTROL_KEY)
    except OSError as ex:
        print(f"couldn't save the web page's key: {ex}", flush=True)
    return key


def serve_control(media, control, port=CONTROL_PORT, key=None):
    """A small web server on this Pi only (127.0.0.1) for the web page (webui.py): what's on
    the screen, the lists, and requests to put things there. With a key, every request needs it."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def allowed(self):
            if not key or hmac.compare_digest((self.headers.get("X-Pitato-Key") or "").encode(), key.encode()):
                if self.headers.get("X-Pitato-Terminal") == "console":   # (the terminal UI, on this machine's own
                    media.term_seen()                                    #  screen: it's up there)
                return True
            self.reply(401, {"error": "The web page's key doesn't match. Restart pitato-web."})
            return False

        def reply(self, code, body, ctype="application/json", extra=None):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def hung_up(self):
            """Whoever asked has hung up: nothing more's to come from them, and their end's closed."""
            try:
                look = select.poll()
                look.register(self.connection, select.POLLIN)
                return bool(look.poll(0)) and self.connection.recv(1, socket.MSG_PEEK) == b""
            except (OSError, ValueError):
                return True

        def stream(self, feed):
            """An answer that goes on: lines, as feed(write, gone) writes them, till whoever asked hangs up (gone()
            says so at once; a line that can't be written does too)."""
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.close_connection = True
            try:
                feed(self.wfile.write, self.hung_up)
            except OSError:                            # (hung up: the end of it)
                pass
            except Exception as ex:
                print(f"web page asked for {self.path}: {ex!r}", flush=True)

        def do_GET(self):
            if not self.allowed():
                return
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            if u.path == "/bars":                      # (the terminal UI's Now playing: the sound as bars, while it
                return self.stream(media.term_bars)    #  listens. Not the web page's to ask: webui.py passes none on)
            try:
                if u.path == "/state":
                    return self.reply(200, media.web_state())
                if u.path == "/screen":                # (after=: the picture the web page has: wait for the next)
                    shot = media.web_shot(q.get("after"), q.get("wait") or 0, q.get("w"))
                    if not shot:
                        return self.reply(403, {"error": "The terminal stays on the Pi's screen"})
                    return self.reply(200, shot[0], shot[1], extra={"X-Pitato-Frame": str(shot[2])})
                if u.path == "/catalog":
                    return self.reply(200, media.web_catalog())
                if u.path == "/channels":
                    return self.reply(200, media.web_channels(q.get("what", "")))
                if u.path == "/radio":
                    return self.reply(200, media.web_radio(q.get("genre") or None, q.get("q") or None))
                if u.path == "/cameras":
                    return self.reply(200, media.web_cameras())
                if u.path == "/camframe":
                    jpeg = media.web_camframe(q.get("addr", ""))
                    return self.reply(200, jpeg, "image/jpeg") if jpeg else \
                        self.reply(404, {"error": "That camera isn't answering"})
                if u.path == "/friend":
                    return self.reply(200, media.web_friend())
                if u.path == "/shared":                # (what it has fetched, for your other Pietatos)
                    return self.reply(200, media.web_shared())
                if u.path == "/hotspot":               # (its hotspot's name and password, for your other Pietatos)
                    return self.reply(200, media.web_hotspot())
                if u.path == "/saves":                 # (a game's saves, for your other Pietatos)
                    return self.reply(200, media.web_saves(q.get("game")))
                if u.path == "/coverfile":             # (a song's cover, for another of yours that has none for it)
                    jpeg = media.web_cover_file(q.get("name"), q.get("size"), q.get("from"))
                    return self.reply(200, jpeg, "image/jpeg") if jpeg else \
                        self.reply(404, {"error": "No cover for that song here"})
                if u.path == "/handoff/file":          # (the file a key opens, for another of your Pietatos)
                    path = media.web_handoff_file(q.get("token", ""))
                    return self.reply(200, {"path": path}) if path else self.reply(404, {"error": "No such file"})
                if u.path == "/computers":             # (asks a computer: here, not on the screen's thread)
                    return self.reply(200, media.web_computers(q.get("addr", "")))
                if u.path == "/bluetooth":
                    return self.reply(200, media.web_bluetooth())
                if u.path == "/fish":                  # (the web page's Fish Tank: the whole grid, now)
                    return self.reply(200, media.web_fish())
                if u.path == "/glow":                  # (the web page's LED backlight: its LEDs, and its settings)
                    return self.reply(200, media.web_glow())
                if u.path == "/dualeye":               # (the web page's Eyes: whether they're lit, and their settings)
                    return self.reply(200, media.web_dual())
                if u.path == "/dualpic":               # (...and its picture of them, as they are now)
                    png = media.web_dual_pic()
                    return self.reply(200, png, "image/png") if png else self.reply(404, {"error": "They're off"})
                if u.path == "/soundboard":            # (the web page's Soundboard: how its loop is, looked at here)
                    return self.reply(200, {"loop": media.board_web_loop(), "bounce": media.bounce_web_state()})
                if u.path == "/fishpic":               # (...and a fish's picture, to draw)
                    png = media.web_fish_pic(q.get("name", ""), q.get("id", "0"), q.get("size", "96"))
                    return self.reply(200, png, "image/png") if png else self.reply(404, {"error": "No such fish"})
                if u.path == "/group":                 # (the group chat: what's been said, for another of yours)
                    return self.reply(200, media.web_group_since(q.get("since"), q.get("from")))
                if u.path == "/peers":                 # (your other Pietatos on now: the web page renames one)
                    return self.reply(200, {"peers": media.pie.peer_rows()})
                if u.path == "/settings":
                    return self.reply(200, media.web_settings())
                if u.path == "/system":                # (the terminal UI's System: this Pi's numbers and buttons)
                    return self.reply(200, media.web_system())
                if u.path == "/glance":                # (...and its first screen's weather and prices)
                    return self.reply(200, media.term_glance())
                if u.path == "/places":                # (towns, for Weather's location: it asks the internet)
                    return self.reply(200, media.web_find_place(q.get("q", "")))
                if u.path == "/friendpic":
                    pic = Friend.picture_bytes(q.get("id", ""))
                    return self.reply(200, pic, "image/jpeg") if pic else self.reply(404, {"error": "No such picture"})
                if u.path == "/icon":
                    icon = media.web_icon(q.get("name", ""), q.get("size") or 96)
                    return self.reply(200, icon, "image/png") if icon else self.reply(404, {"error": "No such app"})
                if u.path == "/wall":                  # (one of the home screen's backgrounds, small: Settings')
                    pic = media.web_wall(q.get("name", ""))
                    return self.reply(200, pic, "image/png") if pic else \
                        self.reply(404, {"error": "No such background"})
            except Exception as ex:
                print(f"web page asked for {u.path}: {ex!r}", flush=True)
                return self.reply(500, {"error": "Something went wrong on the Pi"})
            self.reply(404, {"error": "Not found"})

        def sketch(self):
            """A drawing from the web page's Draw tab (a PNG): opened here, then put on the screen."""
            try:
                n = int(self.headers.get("Content-Length") or -1)
            except ValueError:
                n = -1
            if not 0 < n <= SKETCH_BYTES:
                return self.reply(413, {"error": "That drawing is too big"})
            try:
                im = sketch_image(self.rfile.read(n))
            except ValueError as ex:
                return self.reply(400, {"error": str(ex)})
            self.reply(200, control.ask({"cmd": "sketch", "image": im}))

        def do_POST(self):
            if not self.allowed():
                return
            u = urllib.parse.urlsplit(self.path)
            if u.path == "/sketch":
                return self.sketch()
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if not 0 <= n <= 1 << 20:
                return self.reply(413, {"error": "Too big"})
            if "json" not in (self.headers.get("Content-Type") or ""):
                return self.reply(415, {"error": "JSON only"})
            try:
                cmd = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                cmd = None
            if not isinstance(cmd, dict):
                return self.reply(400, {"error": "Bad request"})
            cmd["cmd"] = u.path.strip("/")
            if cmd["cmd"] in ("savenews", "savehome"):   # another of your Pietatos has played a game (one that's
                try:                                   # this one's, or a guest here that's gone home): answered at once
                    return self.reply(200, media.web_saves_home(cmd) if cmd["cmd"] == "savehome"
                                      else media.web_saves_news(cmd))
                except Exception as ex:
                    print(f"saves: {ex!r}", flush=True)
                    return self.reply(500, {"error": "Something went wrong on the Pi"})
            if cmd["cmd"] == "group":                  # a line said in the group chat, on another of yours: kept
                try:                                   # at once, off the main loop
                    return self.reply(200, media.web_group(cmd))
                except Exception as ex:
                    print(f"group chat: {ex!r}", flush=True)
                    return self.reply(500, {"error": "Something went wrong on the Pi"})
            if cmd["cmd"] == "covers":                 # another of yours asks which covers this one has: answered
                try:                                   # here, off the main loop
                    return self.reply(200, media.web_covers(cmd))
                except Exception as ex:
                    print(f"covers: {ex!r}", flush=True)
                    return self.reply(500, {"error": "Something went wrong on the Pi"})
            if cmd["cmd"] == "party" and cmd.get("kind") == "look":   # a party's leader asks what this one's on,
                try:                                   # every few seconds: answered here, off the main loop
                    return self.reply(200, media.web_party_look(cmd))
                except Exception as ex:
                    print(f"party: {ex!r}", flush=True)
                    return self.reply(500, {"error": "Something went wrong on the Pi"})
            if cmd["cmd"] == "computer":               # another computer's files: it can take a while, so here
                try:
                    return self.reply(200, media.web_computer(cmd))
                except Exception as ex:
                    print(f"computer: {ex!r}", flush=True)
                    return self.reply(500, {"error": "Something went wrong on the Pi"})
            if cmd["cmd"] == "show" and isinstance(cmd.get("path"), str):
                media.web_show_look(cmd["path"])       # (another computer's file: looked at here, not on the screen's thread)
            if cmd["cmd"] == "bluetooth":              # (Bluetooth does it on threads of its own: answered at once)
                try:
                    return self.reply(200, media.web_bluetooth_do(cmd))
                except Exception as ex:
                    print(f"bluetooth: {ex!r}", flush=True)
                    return self.reply(500, {"error": "Something went wrong on the Pi"})
            if cmd["cmd"] == "term":                   # the Pi's terminal on the page: here too (a look waits a while)
                try:
                    return self.reply(200, media.web_term(cmd))
                except Exception as ex:
                    print(f"terminal: {type(ex).__name__}", flush=True)   # (never what it was sent: a password)
                    return self.reply(500, {"error": "Something went wrong on the Pi"})
            self.reply(200, control.ask(cmd))

    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as ex:
        print(f"the web page can't work the screen: {ex}", flush=True)
        return None
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True, name="control").start()
    return server
