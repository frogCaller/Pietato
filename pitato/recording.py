"""A camera's picture kept as a video in ~/Videos (the Camera tab: A held down). The pictures the camera sends (JPEGs)
are put into a Matroska video (.mkv) as they come, each at the moment it came, by ffmpeg, which copies them in as they
are rather than making them again: next to no work for a Pi Zero. It plays in the Videos tab, and in VLC and most
players on a computer. A camera on its side (its picture turned) has each picture made again, turned, as its photos
are. A recording stops by itself after REC_MOST, or when the disk is nearly full, and keeps what it has."""
import os
import queue
import shutil
import subprocess
import threading
import time

from .util import home_folder, move_new

REC_MOST = 30 * 60               # seconds a recording goes on for at most: then it stops by itself, kept
REC_ROOM = 300 * 1024 * 1024     # ...or once the disk has less room left than this
REC_LOOK = 2.0                   # seconds between looks at the room left
REC_WAITING = 30                 # pictures waiting to go in, at most (more: the Pi's busy, the newest left out)
REC_END = 15.0                   # seconds ffmpeg has to finish the file once it's stopped
REC_TURN = {90: "transpose=1", 180: "hflip,vflip", 270: "transpose=2"}   # a picture turned clockwise, by ffmpeg
JPEG = b"\xff\xd8"               # how a JPEG starts (a camera that sends anything else: not put in)


def rec_time(secs):
    """How long a recording's gone on, as it's shown: 0:07, 1:23, 1:02:03."""
    secs = int(secs)
    h, m, s = secs // 3600, secs // 60 % 60, secs % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class Recording:
    """One video being made: feed() each picture as it comes (from the camera's own thread, never held up: they go
    to ffmpeg on a thread of the recording's own), stop() when it's done. Its name: camera-<date>-<time>.mkv, as
    the photos are named; made under a hidden name, so the Videos tab never sees half of it."""

    def __init__(self, turn=0, folder=None, ffmpeg="ffmpeg"):
        self.folder = folder or home_folder("Videos")
        stem = time.strftime("camera-%Y-%m-%d-%H%M%S")
        self.name = stem + ".mkv"
        self.part = os.path.join(self.folder, f".{stem}.mkv.part")
        if not shutil.which(ffmpeg):
            raise FileNotFoundError(ffmpeg)
        cmd = ["nice", "-n", "10", ffmpeg, "-hide_banner", "-nostats", "-loglevel", "error",
               "-f", "mjpeg", "-use_wallclock_as_timestamps", "1", "-i", "pipe:0"]
        if turn in REC_TURN:
            cmd += ["-vf", REC_TURN[turn], "-c:v", "mjpeg", "-q:v", "3"]
        else:
            cmd += ["-c:v", "copy"]
        cmd += ["-f", "matroska", "-y", self.part]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)   # (FileNotFoundError: no ffmpeg)
        self.started = time.monotonic()
        self.frames = 0                  # pictures put in
        self.left_out = 0                # ...and left out (the Pi too busy, or not a JPEG)
        self.why = ""                    # why it stopped by itself ("" while it hasn't)
        self.waiting = queue.Queue(REC_WAITING)
        self.writer = threading.Thread(target=self.write_loop, daemon=True, name="cam-record")
        self.writer.start()

    @property
    def secs(self):
        return time.monotonic() - self.started

    def feed(self, jpeg):
        """A picture that came from the camera: into the video, in a moment."""
        if self.why or not jpeg.startswith(JPEG):
            self.left_out += 1
            return
        try:
            self.waiting.put_nowait(jpeg)
        except queue.Full:
            self.left_out += 1

    def room_left(self):
        try:
            st = os.statvfs(self.folder)
        except OSError:
            return None
        return st.f_bavail * st.f_frsize

    def write_loop(self):
        looked = 0.0
        while True:
            jpeg = self.waiting.get()
            if jpeg is None:
                return
            if self.why:
                continue
            try:
                self.proc.stdin.write(jpeg)
                self.frames += 1
            except (OSError, ValueError):
                self.why = "the video couldn't be written"
                continue
            now = time.monotonic()
            if now - self.started >= REC_MOST:
                self.why = f"it records for {rec_time(REC_MOST)} at most"
            elif now - looked >= REC_LOOK:
                looked = now
                room = self.room_left()
                if room is not None and room < REC_ROOM:
                    self.why = "the disk is nearly full"

    def stop(self):
        """Stops it and keeps the video: its path in ~/Videos, or None (nothing came, or ffmpeg couldn't make it).
        Takes a moment (ffmpeg finishes the file): not on the screen's thread."""
        try:
            self.waiting.put(None, timeout=REC_END)
        except queue.Full:
            pass                                       # (stuck writing: closing ffmpeg's way in ends it)
        self.writer.join(REC_END)
        try:
            self.proc.stdin.close()
        except (OSError, ValueError):
            pass
        try:
            ok = self.proc.wait(REC_END) == 0
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            ok = False
        try:
            if ok and self.frames and os.path.getsize(self.part) > 0:
                return move_new(self.part, self.folder, self.name)
        except OSError:
            pass
        try:
            os.remove(self.part)
        except OSError:
            pass
        return None
