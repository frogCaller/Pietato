"""Pictures for the DualEye module's eyes (dualeye.py): one of your pictures (a GIF plays) on an eye, across both (its
left half on the left eye, its right half on the right), or as their irises. Each read and made the size it's shown at
on a thread of its own (a photo can take a moment), the last few kept: frames(path, how, fit) is "loading" till it's
done, then {"frames": [...], "until": each frame's end (milliseconds, added up)}, or "error". fit: "Fill" (the round
screen filled, its edges cut) or "Fit" (all of it inside the round screen). dual_eye.py's Gallery, for the pictures
you have."""
import os
import threading

import numpy as np
from PIL import Image, ImageOps, ImageSequence

W = H = 160
IRIS = 88                    # an iris picture's size (the iris's own: dualeye.py's EyeArt.R, twice)
MOST_FRAMES = 150            # a GIF's frames, at most (the rest: not shown)
MOST_BYTES = 16 << 20        # ...and no more of them than this much memory, made
KEPT = 4                     # pictures kept made, at most (the oldest go: three can be in use at once)
LEAST_MS = 20                # a GIF's frame, shown this long at least (milliseconds)


def flat(frame):
    """A picture (a GIF's frame, one that's partly see-through) on black."""
    rgba = frame.convert("RGBA")
    back = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
    back.alpha_composite(rgba)
    return back.convert("RGB")


def shaped(img, how, fit, smooth=True):
    """A picture made the size it's shown at: on one eye ("each"), across both ("across": twice as wide: the left
    eye's half, then the right's), or as an iris ("iris": square, filled)."""
    if how == "iris":
        tw, th, fit = IRIS, IRIS, "Fill"
    elif how == "across":
        tw, th = 2 * W, H
    else:
        tw, th = W, H
    w0, h0 = img.size
    if fit == "Fill":
        scale = max(tw / w0, th / h0)
    elif how == "each":
        scale = W / (w0 * w0 + h0 * h0) ** 0.5        # (all of it inside the round screen: its corners too)
    else:
        scale = min(tw / w0, th / h0)
    w, h = max(1, round(w0 * scale)), max(1, round(h0 * scale))
    img = img.resize((w, h), Image.LANCZOS if smooth else Image.BILINEAR)
    canvas = Image.new("RGB", (tw, th))
    canvas.paste(img, ((tw - w) // 2, (th - h) // 2))
    return np.ascontiguousarray(np.asarray(canvas))


class Pictures:
    """Your pictures, made for the eyes as they're asked for (on a thread of their own), the last few kept."""

    def __init__(self):
        self.lock = threading.Lock()
        self.made = {}                                 # (path, when it changed, how, fit): what frames() gives

    def frames(self, path, how, fit):
        try:
            changed = os.stat(path).st_mtime
        except OSError:
            return "error"
        key = (path, changed, how, "Fill" if how == "iris" else fit)
        with self.lock:
            got = self.made.get(key)
            if got is not None:
                return got
            self.made[key] = "loading"
            for old in list(self.made)[:-KEPT]:
                del self.made[old]
        threading.Thread(target=self.make, args=(key,), daemon=True, name="eye-picture").start()
        return "loading"

    def make(self, key):
        path, _, how, fit = key
        try:
            frames, until, total, size = [], [], 0, 0
            with Image.open(path) as im:
                moving = bool(getattr(im, "is_animated", False))
                if not moving and im.format == "JPEG":
                    im.draft("RGB", (4 * W, 4 * H))    # (a big photo: read smaller, a good deal quicker)
                for n, frame in enumerate(ImageSequence.Iterator(im)):
                    if n >= MOST_FRAMES or size >= MOST_BYTES:
                        break
                    ms = frame.info.get("duration") or im.info.get("duration") or 100
                    if not moving:                     # (a phone's photo: the right way up)
                        frame = ImageOps.exif_transpose(frame)
                    frames.append(shaped(flat(frame), how, fit, smooth=not moving))
                    size += frames[-1].nbytes
                    total += max(LEAST_MS, int(ms))
                    until.append(total)
            got = {"frames": frames, "until": np.array(until)} if frames else "error"
        except Exception:                              # (not a picture after all, or a broken one)
            got = "error"
        with self.lock:
            if key in self.made:
                self.made[key] = got

    @staticmethod
    def frame_at(got, secs):
        """Which frame's shown, this long after it started (round and round)."""
        until = got["until"]
        if len(until) <= 1:
            return 0
        return min(int(np.searchsorted(until, (secs * 1000) % until[-1], side="right")), len(until) - 1)
