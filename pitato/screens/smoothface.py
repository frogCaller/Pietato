"""The Bot's face, moving smoothly (its chat page, just its face, its Character, and left alone): drawn as Bounce's
balls are (screens/bounce.py). The page it's on is drawn as ever, whole, and then, while the face moves (going
somewhere on the screen, a blink, a glance, talking), only that is: each of its parts (face.py's FacePaint: an eye,
its mouth) put where it is now, in the screen's own pixels, its edges soft, and nothing else touched. As many times a
second as this machine does in part of its time (BOUNCE_RATES), on a steady beat, and between two looks round at
everything else (media.py's tick), it's all that's seen to.

On a screen that only takes whole pictures (a small LCD's), it's drawn a frame at a time as part of the page, as before:
screens/bot.py's render_face."""
import functools

from ..face import FacePaint, GLANCE, face_state
from .bounce import BOUNCE_RATES, BOUNCE_ROUND

FACE_TAKEN = 4                   # the kinds of paint kept (each a face's and a background's colour, on one screen)
FACE_LARGE = 192                 # a face this big or bigger, across: its z's in the big font
FACE_AWAY = 15.0                 # seconds since it was last drawn: how it looked then's forgotten


def boxes_merged(boxes):
    """Boxes (x0, y0, x1, y1), those that meet made one: none of them meets another."""
    out = []
    for box in boxes:
        while True:
            on = [b for b in out if b[0] < box[2] and box[0] < b[2] and b[1] < box[3] and box[1] < b[3]]
            if not on:
                break
            out = [b for b in out if b not in on]
            for b in on:
                box = min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])
        out.append(box)
    return out


def face_on(img, paint, at, how):
    """The face drawn on a page's picture: its middle and its size at (x, y, size: the menus' pixels), and how it looks
    (face.py's draw_face's)."""
    from PIL import Image
    from ..fine import detail
    s = detail(img)
    pic = img.pic if s > 1 else img
    x, y, size = at
    for px, py, _, part in paint.parts((x + 0.5) * s - 0.5, (y + 0.5) * s - 0.5, size * s, letters=s, **how):
        pic.paste(Image.fromarray(part), (px, py))     # (its middle: the middle of the menus' pixel it's at)


def face_wiped(img, box, back):
    """The box of a page's picture the face was in, cleared."""
    from ..fine import ImageDraw
    ImageDraw.Draw(img).rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=back)


def face_page(img, paint, box, back, at, how):
    """The page's picture with the face as it was then, for the web page (on one of its own threads, if it asks)."""
    img = img.copy()
    face_wiped(img, box, back)
    face_on(img, paint, at, how)
    return img


class FaceFrames:
    """The page the face is on, as it's on the screen, and what of the face is there."""

    def __init__(self, fb, img, wipe, back, table):
        self.fb, self.img, self.wipe, self.back = fb, img, wipe, back   # (img: the page's picture; wipe: where the
        self.count = fb.frames                                          #  face is in that. count: bounce_mine's)
        self.table = table                             # the screen's pixels for its colours (face.py's shades)
        x, y, w, h, self.kx, self.ky, self.rep = fb.own_box((0, 0, fb.w, fb.h))
        self.w, self.h = w, h                          # the menus, in the screen's own pixels
        x, y, w, h, *_ = fb.own_box(wipe)
        self.there = [((x, y, x + w, y + h), None)]    # what's there of the face: [(a part's box, its name)]. (As the
                                                       # page was drawn: all of that box)


class FacePace:
    """How many frames of it a second: bounce_paced's, kept from one page to the next."""

    def __init__(self):
        self.rate, self.took, self.rated = BOUNCE_RATES[0], [None, None], 0.0
        self.began, self.kind, self.round = None, 0, 0.0


class SmoothFace:
    """The face's frames, straight on the screen."""
    face_quick = None            # its page, while it's on a screen that takes them (FaceFrames)
    face_moving = False          # it's moving now: its next frame's due in a moment

    def face_paints(self, colours, screen=None):
        """What draws it in these colours (its face's, its background's), kept: for a page's picture, or (screen: a
        Framebuffer) for the screen's own pixels."""
        import numpy as np
        kept = self.__dict__.setdefault("face_paint", {})
        key = (colours, None if screen is None else (screen.bpp, str(screen.fields)))
        if key not in kept:
            shades = FacePaint.shades(*colours)
            if screen is None:
                table = np.array(shades, dtype=np.uint8)
            else:
                from PIL import Image
                strip = Image.new("RGB", (256, 1))
                strip.putdata(shades)
                table = np.frombuffer(screen.pack(strip), "<u2" if screen.bpp == 16 else "<u4")
            if len(kept) >= FACE_TAKEN:
                kept.clear()
            kept[key] = FacePaint(table)
        return kept[key]

    def face_how(self, look, t, lead, size):
        """How it looks at t, for face.py's: its font for a sleepy one's z's, its lashes, its shape, where its eyes are
        led (lead: Roam's). As it starts to look another way (it's thinking, say), they go there from where they were,
        not there at once."""
        was = self.__dict__.get("face_was")            # [how it looked, where its eyes were; since when, and from
        if was is None or t < was[2] or t - was[4] > FACE_AWAY:   # where; when that was]
            was = [look, (0.0, 0.0), t - GLANCE, (0.0, 0.0), t]
        if look != was[0]:
            was[0], was[2], was[3] = look, t, was[1]
        turned = (t - was[2]) / GLANCE
        if turned < 1.0:
            k = 1.0 - turned * turned * (3 - 2 * turned)
            lead = (was[3][0], was[3][1], k)
        was[1], was[4] = face_state(look, t, lead)[1], t
        self.face_was = was
        font = self.fonts["face"] if size >= FACE_LARGE else self.fonts["small"]   # (as big as it is)
        return {"look": look, "t": t, "lead": lead, "font": font, "lashes": self.bot_lashes(),
                "shape": self.bot_shape()}

    def face_changed(self, look):
        """It's to look another way than it did as it was last drawn."""
        was = self.__dict__.get("face_was")
        return was is not None and was[0] != look

    def face_turning(self, t):
        """Its eyes are on their way somewhere, as how it looks has just changed."""
        was = self.__dict__.get("face_was")
        return was is not None and 0 <= t - was[2] < GLANCE

    def face_begin(self, img, wipe, back):
        """Its page has just been put on the screen, whole (img, the face in the box wipe of it, on back): from here on,
        only what moves of it is drawn. None of this where the screen only takes whole pictures."""
        fb = self.fb
        self.face_quick, self.face_pace.began = None, None   # (the whole page: not how long a frame takes)
        if not hasattr(fb, "show_own") or wipe[0] >= wipe[2] or wipe[1] >= wipe[3]:
            return
        paint = self.face_paints((self.bot_palette()[0], tuple(back)), fb)
        self.face_quick = FaceFrames(fb, img, wipe, tuple(back), paint)
        self.face_frame()

    def face_mine(self):
        """What's on the screen is its page, as this left it there."""
        q = self.face_quick
        return q is not None and q.fb is self.fb and self.bounce_mine(q)

    def face_frame(self):
        """The face as it is now, straight on the screen: each part of it that's moved, or looks another way, and where
        it was. For the web page, a picture of the lot, if it asks."""
        q, fb = self.face_quick, self.fb
        at, how = self.face_place(self.face_now())
        x, y, size = at
        new = [((px, py, px + a.shape[1], py + a.shape[0]), name, a) for px, py, name, a in q.table.parts(
            (x + 0.5) * q.kx - 0.5, (y + 0.5) * q.ky - 0.5, size * min(q.kx, q.ky), letters=min(q.kx, q.ky), **how)]
        there = [(box, name) for box, name, _ in new]
        boxes = boxes_merged([p[0] for p in q.there if p not in there] + [p[0] for p in there if p not in q.there])
        boxes = [b for b in ((max(0, b[0]), max(0, b[1]), min(q.w, b[2]), min(q.h, b[3])) for b in boxes)
                 if b[0] < b[2] and b[1] < b[3]]
        colours = (self.bot_palette()[0], q.back)
        later = functools.partial(face_page, q.img, self.face_paints(colours), q.wipe, q.back, at, how)
        for n, box in enumerate(boxes):
            fb.show_own(self.face_piece(q, box, new),
                        (box[0], box[1], box[2] - box[0], box[3] - box[1], q.kx, q.ky, q.rep),
                        later if n == len(boxes) - 1 else None)
        q.there, q.count = there, fb.frames
        self.face_shot = (q.img, q.wipe, fb.frames, at, q.back)

    @staticmethod
    def face_piece(q, box, parts):
        """What goes in a box of the screen: the background, and the parts of the face that are in it."""
        import numpy as np
        x0, y0, x1, y1 = box
        a = np.full((y1 - y0, x1 - x0), q.table.table[0])
        for (px0, py0, px1, py1), _, part in parts:
            ax0, ay0, ax1, ay1 = max(x0, px0), max(y0, py0), min(x1, px1), min(y1, py1)
            if ax0 < ax1 and ay0 < ay1:
                a[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0] = part[ay0 - py0:ay1 - py0, ax0 - px0:ax1 - px0]
        return a

    def face_rate(self):
        """Frames a second, moving: None where they aren't drawn this way."""
        return self.face_pace.rate if self.face_quick is not None else None

    def face_alone(self, now):
        """(media.py's tick: is this all there is to do?) True between two looks round at everything else, BOUNCE_ROUND
        apart, while its face moves: its next frame's seen to, if it's due. False: a look round, as ever."""
        if not self.face_moving:
            return False
        p = self.face_pace
        if not 0 <= now - p.round < BOUNCE_ROUND or self.soon_jobs or self.resting or self.dirty \
                or not self.face_mine():
            p.round = now
            return False
        self.face_tick(now, alone=True)
        return True
