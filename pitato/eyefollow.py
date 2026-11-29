"""Follow me, for the DualEye module's eyes (dualeye.py): a camera plugged into this Pi (a USB one, or a camera
module), watched on a thread of its own a few times a second, and where you are in it told to the eyes, so they look at
you. Your face, where OpenCV is installed (its face finder, as dual_eye.py has it: the biggest face in the picture);
else whatever's moving (the picture made small and grey, and where it's changed since the last look), so nothing needs
installing. Where's said as (across, down, how big), across and down from -1 to 1 of the camera's picture."""
import io
import os
import threading
import time

import numpy as np
from PIL import Image

LOOK_EVERY = 0.15            # seconds between looks at the camera
SMALL = (80, 60)             # the picture, as small as it's looked at for something moving
MOVED = 28                   # ...how much a pixel's to change to count (of 255)
MOVED_LEAST = 0.004          # ...and how much of the picture has to have (a part of it: less is noise)
CASCADES = ("/usr/share/opencv4/haarcascades", "/usr/share/opencv/haarcascades",
            "/usr/local/share/opencv4/haarcascades")


def face_finder():
    """OpenCV's face finder, and OpenCV, where they're installed: (cv2, its finder), or (None, None)."""
    try:
        import cv2
    except ImportError:
        return None, None
    places = list(CASCADES)
    if hasattr(cv2, "data"):
        places.insert(0, cv2.data.haarcascades)
    for d in places:
        path = os.path.join(d, "haarcascade_frontalface_default.xml")
        if os.path.exists(path):
            finder = cv2.CascadeClassifier(path)
            if not finder.empty():
                return cv2, finder
    return None, None


def moving(prev, now):
    """Where something's moved between two small grey pictures (0 to 255): (across, down, how much: of the
    picture), across and down from -1 to 1; None when nothing has (or too little to be more than noise)."""
    if prev is None or prev.shape != now.shape:
        return None
    changed = np.abs(now.astype(np.int16) - prev.astype(np.int16)) > MOVED
    part = float(changed.mean())
    if part < MOVED_LEAST:
        return None
    ys, xs = np.nonzero(changed)
    h, w = changed.shape
    return (float(xs.mean()) + 0.5) / w * 2 - 1, (float(ys.mean()) + 0.5) / h * 2 - 1, part


def small_grey(jpeg):
    """A camera's picture (a JPEG), small and grey, as numbers (read small: a good deal quicker)."""
    with Image.open(io.BytesIO(jpeg)) as im:
        im.draft("L", (SMALL[0] * 2, SMALL[1] * 2))
        return np.asarray(im.convert("L").resize(SMALL, Image.BILINEAR), dtype=np.uint8)


class Follow:
    """A camera's pictures (frames(): (a JPEG, its number), or None), watched: told(where) each time someone's found
    (where: across, down, how big), on a thread of its own till it's stopped. how: "face" (OpenCV's) or "moving"."""

    def __init__(self, frames, told, finder=None, run=True):
        self.frames, self.told = frames, told
        cv2, cascade = finder if finder is not None else face_finder()
        self.cv2, self.cascade = cv2, cascade
        self.how = "face" if cascade is not None else "moving"
        self.prev, self.seq = None, None
        self.stopped = threading.Event()
        self.looks = 0
        self.thread = None
        if run:
            self.thread = threading.Thread(target=self.run, daemon=True, name="eye-follow")
            self.thread.start()

    def look(self):
        """One look: the camera's latest picture, if it's new, and where you are in it (told), if you're there."""
        got = self.frames()
        if not got or not got[0] or got[1] == self.seq:
            return None
        jpeg, self.seq = got
        self.looks += 1
        where = self.face(jpeg) if self.cascade is not None else None
        if self.cascade is None:
            grey = small_grey(jpeg)
            where, self.prev = moving(self.prev, grey), grey
        if where is not None:
            self.told(where)
        return where

    def face(self, jpeg):
        cv2 = self.cv2
        img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None
        if img.shape[1] > 400:
            img = cv2.resize(img, (400, int(img.shape[0] * 400 / img.shape[1])))
        img = cv2.equalizeHist(img)
        faces = self.cascade.detectMultiScale(img, scaleFactor=1.1, minNeighbors=4, minSize=(20, 20))
        if not len(faces):
            return None
        x, y, fw, fh = (int(v) for v in max(faces, key=lambda f: f[2] * f[3]))
        h, w = img.shape
        return (x + fw / 2) / w * 2 - 1, (y + fh / 2) / h * 2 - 1, fw / w

    def stop(self):
        self.stopped.set()

    def run(self):
        while not self.stopped.is_set():
            try:
                self.look()
            except Exception as ex:                    # (a picture that isn't one, say: the next one, in a moment)
                print(f"dualeye: following: {ex!r}", flush=True)
                time.sleep(1.0)
            self.stopped.wait(LOOK_EVERY)
