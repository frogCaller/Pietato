"""A 1.69 inch LCD as this Pietato's own screen (pitato/lcd.py's LcdFb, screens/lcd.py: Settings > Screen > HATs > What
it shows > Menus and games), on a Pi with no other. First the pieces. A game's picture made half the size, every pixel
the average of four; a menu picture's shades the screen hasn't got, made of the two either side, the same way every
time; each board's SPI as quick as its maker has it. Then the screen itself: the menus twice the glass's size as it's
turned, each picture of them made half that and sent, only what's changed; one drawn finely, or another size; dark and
lit; turned. A game's file: the menus' size, all black, the game's own to write in, taken by the emulator's own screen
(pitato/emulator.py's, by its name) as a 16-bit screen; nothing sent till the game's drawn something; its pictures sent
on as they come (filling it, or pixel for pixel), not twice; kept off the screen while its menu's up, and back the
moment that's closed; seen even when the file's clock says nothing; a picture of it for the menu and the web page; the
next game's, another shape after a turn; let go of with no game, and as the screen's shut; on a thread of its own. The
emulator: Sharp, on a screen smaller than the picture, as big as fits (it was bigger than the screen). Then media mode,
on a Pi with nothing on HDMI: no games there, as ever, till the LCD's set to Menus and games; then the menus on it,
turned by its Rotate row (the on-screen keyboard's keys and the hints along the bottom all on the narrower screen, none
cut short; as they've always been on a TV); its home screen four apps at a time (six on its side), as big as fit, in
each look (Cards' cards wider than tall), the weather clear of the date (the shortest and the longest there are:
today's high and low kept on Bright's and Glass's line, its words cut short), ▼ and ▲ on through its pages, a dot for
each under the apps; a game
started draws into its file, and is seen; its menu over it, and off again; the web page's look at the screen; what
can't draw there says so (a video, one of Apps' programs, the terminal); resting, its backlight off; a TV plugged in
takes the menus (not in the middle of a game), and with one there it stays dark and says why; media mode left and come
back to; picked away from, a game ending first; another HAT taking its pins; its pins in use; as Pietato starts, before
media mode's up; and as it goes. Its menus sent from a thread of their own, as media mode has them: each shown at once,
the newest sent; shut, what was left sent first."""
import errno, os, shutil, stat, sys, threading, time
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
sys.path.insert(0, TESTS)
import numpy as np
from PIL import Image, ImageDraw
import pietato_all as g
import pitato.lcd as L
import pitato.emulator as E
import pitato.media as MM
import pitato.screens.oled as SO
import pitato.screens.lcd as SL
from pitato.fine import Fine
from pitato.home import HOME_LABELS

S = SP + "/t_lcd_screen"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/gpi"
for d in ("Music", "Videos", "Pictures", "Documents", "Games/Saves", "Games/gba", "Games/nes"):
    os.makedirs(f"{HOME}/{d}")
os.environ.pop("PITATO_FB", None)                      # (the emulator's screen: by its name alone, here)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=5.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


def c565(rgb):
    r, gr, b = rgb
    return ((r >> 3) << 11) | ((gr >> 2) << 5) | (b >> 3)


# ---- the pieces ------------------------------------------------------------------------------------------------------
def halved_plain(a):
    """A picture made half the size the plain way, a colour at a time: each two pixels side by side averaged
    (rounded down), then each two of those, one above the other (rounded up)."""
    def avg(c):
        c = c.astype(np.int64)
        across = (c[:, 0::2] + c[:, 1::2]) >> 1
        return (across[0::2] + across[1::2] + 1) >> 1
    return ((avg(a >> 11) << 11) | (avg((a >> 5) & 63) << 5) | avg(a & 31)).astype(np.uint16)


rng = np.random.default_rng(7)
noise = rng.integers(0, 65536, size=(480, 560), dtype=np.uint16)
got = L.halved(noise.astype("<u2").tobytes(), 560, 480)
exact = np.stack([((noise >> s) & m).astype(float).reshape(240, 2, 280, 2).mean(axis=(1, 3))
                  for s, m in ((11, 31), (5, 63), (0, 31))])
mine = np.stack([((got >> s) & m).astype(float) for s, m in ((11, 31), (5, 63), (0, 31))])
off = mine - exact
check(f"a game's picture made half the size: every pixel the average of four, each colour by itself, whatever's in "
      f"it ({got.shape}, {got.dtype}); never a whole shade off ({off.min():+.2f} to {off.max():+.2f}), and no darker "
      f"or lighter overall ({off.mean():+.3f})", got.shape == (240, 280) and got.dtype == np.uint16
      and (got == halved_plain(noise)).all() and -1 < off.min() and off.max() < 1 and abs(off.mean()) < 0.02)
flat = np.full((480, 560), c565((200, 100, 48)), dtype="<u2")
board = np.zeros((480, 560), dtype="<u2")
board[0::2, 0::2] = board[1::2, 1::2] = 0xFFFF         # (white and black, turn about)
check(f"...one colour all over stays that colour; white and black turn about come out the grey between "
      f"({int(L.halved(board.tobytes(), 560, 480)[0, 0]):#06x})",
      (L.halved(flat.tobytes(), 560, 480) == c565((200, 100, 48))).all()
      and (L.halved(board.tobytes(), 560, 480) == ((15 << 11) | (31 << 5) | 15)).all())
tall = rng.integers(0, 65536, size=(560, 480), dtype=np.uint16)
check("...and one for the glass upright (480 by 560)",
      (L.halved(tall.astype("<u2").tobytes(), 480, 560) == halved_plain(tall)).all())
back = L.picture_of(noise.astype("<u2").tobytes(), 560, 480)
px = np.asarray(back)
check(f"...and as a picture of PIL's, its colours where they were ({back.size}, {back.mode})",
      back.size == (560, 480) and back.mode == "RGB"
      and (((px[..., 0].astype(np.uint16) >> 3) << 11) | ((px[..., 1].astype(np.uint16) >> 2) << 5)
           | (px[..., 2] >> 3) == noise).all()
      and tuple(np.asarray(L.picture_of(np.full((2, 2), 0xFFFF, "<u2").tobytes(), 2, 2))[0, 0]) == (255, 255, 255))

steps = [((0, 0, 0), 0), ((255, 255, 255), 0xFFFF), ((248, 252, 248), 0xFFFF), ((8, 4, 8), (1 << 11) | (1 << 5) | 1)]
right = [(L.frame_fine(Image.new("RGB", (240, 280), rgb)) == want).all() for rgb, want in steps]
check(f"a menu picture, as the glass takes it: a colour the screen has is that colour all over ({right})", all(right))
grey = L.frame_fine(Image.new("RGB", (240, 280), (12, 12, 12)))
reds, greens = grey >> 11, (grey >> 5) & 63
plain = L.frame_of(Image.new("RGB", (240, 280), (12, 12, 12)))
check(f"...one between two of the screen's shades (red 12: between its 8 and its 16) is made of both, half and half "
      f"({int((reds == 1).sum())} and {int((reds == 2).sum())} of {reds.size}), where the plain way has just the "
      f"lower ({sorted(set((plain >> 11).ravel().tolist()))}); its green, which the screen has, as it is",
      set(reds.ravel().tolist()) == {1, 2} and (reds == 1).sum() == (reds == 2).sum() == reds.size // 2
      and (greens == 3).all() and set((plain >> 11).ravel().tolist()) == {1})
ramp = np.zeros((280, 240, 3), dtype=np.uint8)
ramp[...] = (np.arange(240) * 247 // 239)[None, :, None]
sweep = L.frame_fine(Image.fromarray(ramp, "RGB"))
seen_r = ((sweep >> 11).astype(float) * 8).mean(axis=0)   # (each column's red, on average, down the glass)
most_off = float(np.abs(seen_r - ramp[0, :, 0]).max())
check(f"...a slow sweep from black: each column comes out its own shade on average, to within half a step of the "
      f"screen's ({most_off:.2f} of 8), not a few flat bands", most_off <= 4.0
      and len(set(np.round(seen_r, 1).tolist())) > 100)
check("...the same picture, the same pixels every time: nothing of it is sent again",
      (L.frame_fine(Image.fromarray(ramp, "RGB")) == sweep).all())
dot = Image.new("RGB", (280, 240))
dot.putpixel((10, 20), (255, 255, 255))
check("...and turned as any other picture is (on its side: 280 across, 240 down)",
      all(L.frame_fine(dot, t).shape == (280, 240) and (L.frame_fine(dot, t) == L.frame_of(dot, t)).all()
          for t in (90, 270)))
opened = []
real_spi, real_lines, real_panel = L.EyeSpi, L.Lines, L.Panel
L.EyeSpi = lambda path, hz, mode: opened.append((path, hz, mode)) or "spi"
L.Lines = lambda board, chips=None: "lines"
L.Panel = lambda spi, lines, board: (spi, lines, board)
made = [L.panel(b, "/dev/spidev9.9") for b in L.BOARD_NAMES]
L.EyeSpi, L.Lines, L.Panel = real_spi, real_lines, real_panel
check(f"each board's SPI as its maker has it: Waveshare's module at 40 MHz, the Whisplay HAT at 62.5 (what a Pi Zero "
      f"gives PiSugar's driver: a game's pictures come quicker) ({opened})",
      opened == [("/dev/spidev9.9", 40000000, 0), ("/dev/spidev9.9", 62500000, 0)]
      and [m[2] for m in made] == ["1.69 LCD", "Whisplay"])


# ---- the screen ------------------------------------------------------------------------------------------------------
class FakeLines:
    def __init__(self, log):
        self.log, self.closed = log, False

    def set(self, **levels):
        self.log.append(("pins", tuple(sorted(levels.items()))))

    def close(self):
        self.closed = True


class FakeSpi:
    def __init__(self, log):
        self.log, self.closed = log, False

    def write(self, data):
        self.log.append(("spi", bytes(data)))

    def close(self):
        self.closed = True


def sent(log):
    """What the screen was sent: [(command, what went with it)]."""
    out, dc = [], None
    for x in log:
        if x[0] == "pins":
            dc = dict(x[1]).get("dc", dc)
        elif dc == 0 and len(x[1]) == 1:
            out.append((x[1][0], b""))
        elif dc == 1 and out:
            out[-1] = (out[-1][0], out[-1][1] + x[1])
    return out


def block(log):
    """The one block of picture the screen was sent: (its columns, its rows on the glass, its pixels), or None."""
    got = sent(log)
    if [c for c, _ in got] != [0x2A, 0x2B, 0x2C]:
        return None
    x0, x1 = int.from_bytes(got[0][1][:2], "big"), int.from_bytes(got[0][1][2:], "big")
    y0, y1 = int.from_bytes(got[1][1][:2], "big") - 20, int.from_bytes(got[1][1][2:], "big") - 20
    return (x0, x1), (y0, y1), np.frombuffer(got[2][1], dtype=">u2").reshape(y1 - y0 + 1, x1 - x0 + 1)


T = [1000.0]
ON = [None]
log = []
spi, lines = FakeSpi(log), FakeLines(log)
fb = L.LcdFb(L.Panel(spi, lines, "Whisplay", sleep=lambda secs: None), turn=90, game_on=lambda: ON[0],
             clock=lambda: T[0], run=False)
check(f"the screen, on its side: the glass as it's seen ({fb.real_w} by {fb.real_h}), the menus drawn twice that "
      f"({fb.w} by {fb.h}: a size they're laid out well at), made small as they're shown; nothing of a Framebuffer's "
      f"own turning, or its doubling", (fb.real_w, fb.real_h, fb.w, fb.h) == (280, 240, 560, 480)
      and fb.same is False and fb.s == 1 and not hasattr(fb, "turn") and not hasattr(fb, "turn_to")
      and not hasattr(fb, "fields") and not isinstance(fb, g.NoScreen))
del log[:]
count = fb.frames
red = Image.new("RGB", (560, 480), (248, 0, 0))
fb.show(red)
got = block(log)
check(f"a menu picture: made half the size and sent, all of it the first time (kept, and counted, for the web page: "
      f"{fb.frames - count})", got is not None and got[0] == (0, 239) and got[1] == (0, 279)
      and (got[2] == 0xF800).all() and fb.last is red and fb.frames == count + 1 == g.Framebuffer.count)
del log[:]
fb.show(red.copy())
check(f"...the same again: nothing's sent ({len(log)})", not log)
part = red.copy()
ImageDraw.Draw(part).rectangle((100, 60, 139, 99), fill=(255, 255, 255))
fb.show_part(part, (100, 60, 140, 100))
got = block(log)
check(f"...a part of it changed (40 by 40 of the menus' pixels, at 100, 60): just that, 20 by 20 of the glass's, "
      f"where it is with the glass on its side ({got[:2] if got else None})",
      got is not None and got[0] == (190, 209) and got[1] == (50, 69) and (got[2] == 0xFFFF).all())
del log[:]
fine = Fine(Image.new("RGB", (1120, 960), (0, 252, 0)), 2)
fb.show(fine)
got = block(log)
check("...one drawn twice as finely (for the web page, shown big): every sixteen of its pixels to one of the glass's",
      got is not None and got[0] == (0, 239) and got[1] == (0, 279) and (got[2] == 0x07E0).all())
del log[:]
fb.show(Image.new("RGB", (640, 480), (0, 0, 248)))
got = block(log)
check("...one of another size (a picture drawn for the glass the other way up, as it's turned): scaled to it, not "
      "an error", got is not None and (got[2] == 0x001F).all())
del log[:]
fb.show(Image.new("RGB", (560, 480), (0, 0, 248)))
fb.invalidate()
fb.show(Image.new("RGB", (560, 480), (0, 0, 248)))
got = block(log)
check("...after something else may have drawn on it (invalidate): the next one's sent whole, the same or not",
      got is not None and got[0] == (0, 239) and got[1] == (0, 279))
del log[:]
off = fb.power(False)
dark = [dict(x[1]).get("bl") for x in log if x[0] == "pins"]
on = fb.power(True)
lit = [dict(x[1]).get("bl") for x in log if x[0] == "pins"]
check(f"resting: its backlight off (the Whisplay's: its pin high), and on again (low); nothing else sent "
      f"({dark}, {lit[1:]})", off is True and on is True and dark == [1] and lit == [1, 0]
      and not [x for x in log if x[0] == "spi"])


real_write, broke = spi.write, []
spi.write = lambda data: broke.append(len(data)) or (_ for _ in ()).throw(OSError(errno.EIO, "Input/output error"))
del log[:]
try:
    fb.show(red)
    fb.show(red)
    why = None
except OSError as ex:
    why = ex
spi.write = real_write
fb.show(red)
got = block(log)
check(f"the SPI gone wrong as a picture's sent: no trouble for the menus (the web page still has them: {why}, "
      f"{fb.last is red}), and the next picture's sent whole", why is None and broke and fb.last is red
      and got is not None and got[0] == (0, 239) and got[1] == (0, 279) and (got[2] == 0xF800).all())


# ---- a game's file ---------------------------------------------------------------------------------------------------
def frame(w, h, rgb):
    return np.full((h, w), c565(rgb), dtype=np.uint16)


def glass():
    """What's on the glass now, as it's seen (the glass is on its side: turned back)."""
    return np.rot90(fb.panel.shown, k=fb.turned_by // 90)


GREEN, BLUE = (0, 200, 0), (0, 0, 248)
spec = fb.game_screen()
path = spec.rsplit(":", 2)[0]
st = os.stat(path)
check(f"a game's file: where the emulator's told to draw ({spec.replace(os.path.dirname(path), '...')}), in memory, "
      f"the menus' size at 16 bits a pixel ({st.st_size} bytes), all black, and nobody else's to read "
      f"({stat.S_IMODE(st.st_mode):o})", spec == f"{path}:560x480:16" and E.PLAIN_SCREEN.fullmatch(spec)
      and os.path.dirname(path) in ("/dev/shm", __import__("tempfile").gettempdir())
      and st.st_size == 560 * 480 * 2 and stat.S_IMODE(st.st_mode) == 0o600
      and open(path, "rb").read() == bytes(560 * 480 * 2) and fb.pump is None)
check(f"...not a screen's own name ({E.PLAIN_SCREEN.fullmatch('/dev/fb0')}, {E.PLAIN_SCREEN.fullmatch('/dev/fb1')})",
      not E.PLAIN_SCREEN.fullmatch("/dev/fb0") and not E.PLAIN_SCREEN.fullmatch("/dev/fb1"))
sc = E.Screen(spec)
check(f"the emulator's own screen takes it by that name: {sc.w} by {sc.h}, {sc.bpp} bits, its pixels the usual "
      f"16-bit ones (a game's go straight in), not turned ({sc.turn})",
      (sc.w, sc.h, sc.bpp, sc.turn) == (560, 480, 16, 0)
      and sc.native(E.FMT_RGB565) and sc.dev_w * sc.dev_h * 2 == st.st_size)
fb.show(red)
del log[:]
ON[0] = True
waits = [fb.game_step(), fb.game_step()]
check(f"a game on, and nothing drawn by it yet: nothing's sent (what's up stays up: its name, and Starting); looked "
      f"at again soon ({waits})", not log and fb.sent == 0 and all(w in L.GAME_LOOK for w in waits)
      and (glass() == 0xF800).all())
sc.show(frame(240, 160, GREEN), E.FMT_RGB565, 1.5)
T[0] += 0.004
wait = fb.game_step()
now = glass()
want = L.halved(open(path, "rb").read(), 560, 480)
check(f"its first picture (a Game Boy Advance's, 240 by 160, filling the screen's width): sent on, made half the "
      f"size, the picture {int((now == c565(GREEN)).all(axis=1).sum())} of the glass's rows with black above and "
      f"below; looked at again at once, for the next ({wait})", fb.sent == 1 and (now == want).all()
      and (now[27:213] == c565(GREEN)).all() and (now[:26] == 0).all() and (now[214:] == 0).all()
      and wait == L.GAME_NEXT < L.GAME_LOOK[0])
del log[:]
T[0] += 0.004
waits = [fb.game_step()]
T[0] += L.GAME_SURE
waits.append(fb.game_step())
T[0] += L.GAME_QUIET
waits.append(fb.game_step())
check(f"...no new one: nothing more's sent, soon after or later ({fb.sent}, {len(log)}); looked for every few "
      f"milliseconds while they've been coming, and less often once they've stopped ({waits})", fb.sent == 1
      and not log and waits == [L.GAME_LOOK[0], L.GAME_LOOK[0], L.GAME_LOOK[1]])
sc.show(frame(240, 160, GREEN), E.FMT_RGB565, 1.5)
T[0] += 0.004
fb.game_step()
check(f"...the same picture written again: nothing to send ({fb.sent}, {len(log)})", fb.sent == 1 and not log)
sc.mode = "Sharp"
dots = rng.integers(0, 65536, size=(160, 240), dtype=np.uint16)
sc.show(dots, E.FMT_RGB565, 1.5)
T[0] += 0.004
fb.game_step()
now = glass()
check("Sharp: the game's own pixels, one of the glass's to each (240 by 160 in the middle of it), black round them",
      fb.sent == 2 and (now[40:200, 20:260] == dots).all() and (now[:40] == 0).all() and (now[200:] == 0).all()
      and (now[:, :20] == 0).all() and (now[:, 260:] == 0).all())
sc.mode = "Fit"
sc.show(frame(256, 224, BLUE), E.FMT_RGB565, 4 / 3)
T[0] += 0.004
fb.game_step()
now = glass()
rows = int((now == c565(BLUE)).all(axis=1).sum())
check(f"a Super Nintendo's (256 by 224, a TV's shape): all of the glass's width, {rows} rows of it",
      fb.sent == 3 and (now[15:225] == c565(BLUE)).all() and (now[:15] == 0).all())
sc.show(frame(256, 224, GREEN), E.FMT_RGB565, 4 / 3)
spi.write = lambda data: (_ for _ in ()).throw(OSError(errno.EIO, "Input/output error"))
T[0] += 0.004
wait = fb.game_step()
spi.write = real_write
T[0] += wait or 0
fb.game_step()
now = glass()
check(f"the SPI gone wrong as a game's picture's sent: tried again in a couple of seconds ({wait}), that picture "
      f"sent whole then ({fb.sent})", wait == 2.0 and fb.sent == 4 and (now[15:225] == c565(GREEN)).all())
sc.show(frame(256, 224, BLUE), E.FMT_RGB565, 4 / 3)
T[0] += 0.004
fb.game_step()
# its menu: the menus have the screen
ON[0] = False
fb.game_step()
menu = Image.new("RGB", (560, 480), (248, 252, 0))
fb.show(menu)
sc.show(frame(256, 224, GREEN), E.FMT_RGB565, 4 / 3)   # (a last picture, written as it stopped)
T[0] += 0.004
fb.game_step()
T[0] += L.GAME_SURE
fb.game_step()
check(f"the game's menu up (media mode says the menus have the screen): the menu's on the glass, and nothing of the "
      f"game's is sent over it ({fb.sent})", fb.sent == 5 and (glass() == c565((248, 252, 0))).all())
ON[0] = True
del log[:]
T[0] += 0.004
fb.game_step()
now = glass()
check(f"...the menu closed: the game's picture at once, as it is now ({fb.sent})",
      fb.sent == 6 and (now[15:225] == c565(GREEN)).all() and (now[:15] == 0).all())
ON[0] = False
fb.game_step()
fb.show(menu)
on_menu = (glass() == c565((248, 252, 0))).all()
ON[0] = True
T[0] += 0.004
fb.game_step()
now = glass()
check(f"...its menu again, and closed with nothing new drawn by the game (it was paused): its picture's back all the "
      f"same ({fb.sent})", on_menu and fb.sent == 7 and (now[15:225] == c565(GREEN)).all() and (now[:15] == 0).all())
# the file's clock says nothing: seen all the same
stamp = fb.game["stamp"]
sc.show(frame(256, 224, BLUE), E.FMT_RGB565, 4 / 3)
os.utime(path, ns=(stamp, stamp))                      # (as if its clock hadn't moved)
T[0] += 0.004
fb.game_step()
early = fb.sent
T[0] += L.GAME_SURE
fb.game_step()
check(f"a new picture, with the file's clock as it was (one that says nothing): not seen in the next few "
      f"milliseconds ({early - 7}), but seen within a thirtieth of a second, by the picture itself ({fb.sent - 7})",
      early == 7 and fb.sent == 8 and (glass()[15:225] == c565(BLUE)).all())
shot = fb.grab()
half = fb.grab(280)
check(f"a picture of it, for its menu's background and the web page: what the game's drawn, as it's seen "
      f"({shot.size}, {shot.getpixel((280, 240))}); made smaller, asked for so ({half.size})",
      shot.size == (560, 480) and shot.mode == "RGB" and shot.getpixel((280, 240)) == (0, 0, 255)
      and shot.getpixel((280, 5)) == (0, 0, 0) and half.size == (280, 240))
# turned, with a game on: the game stays as it started
fb.turned(0)
sc.show(frame(256, 224, GREEN), E.FMT_RGB565, 4 / 3)
T[0] += 0.004
fb.game_step()
check(f"turned upright with a game on: the menus are upright from now ({fb.w} by {fb.h}), the game as it started (its "
      f"file's the shape it was, and its picture's turned as it was) till it's started again",
      (fb.w, fb.h, fb.real_w, fb.real_h) == (480, 560, 240, 280) and fb.game["turn"] == 90
      and (fb.game["w"], fb.game["h"]) == (560, 480) and fb.sent == 9
      and (np.rot90(fb.panel.shown, k=1)[15:225] == c565(GREEN)).all())
sc.close()
spec2 = fb.game_screen({"user": os.getuid(), "group": os.getgid()})
st2 = os.stat(spec2.rsplit(":", 2)[0])
sc = E.Screen(spec2)
check(f"the next game's: upright ({spec2.rsplit(':', 2)[1]}), black again, and the game's own to write in (it runs as "
      f"you, not root: {st2.st_uid})", spec2.endswith(":480x560:16") and st2.st_size == 480 * 560 * 2
      and st2.st_uid == os.getuid() and (sc.w, sc.h) == (480, 560)
      and open(spec2.rsplit(":", 2)[0], "rb").read() == bytes(480 * 560 * 2))
sc.show(frame(240, 160, GREEN), E.FMT_RGB565, 1.5)
T[0] += 0.004
fb.game_step()
now = fb.panel.shown
check("...its picture on the glass upright: all 240 of its width, 160 rows of it, in the middle",
      (now[60:220] == c565(GREEN)).all() and (now[:60] == 0).all() and (now[220:] == 0).all())
shot = fb.grab()
check(f"...and the picture of it upright too ({shot.size})", shot.size == (480, 560))
sc.close()
# no game any more: its file's let go of
gpath = fb.game["path"]
ON[0] = None
first = fb.game_step()
T[0] += L.GAME_GONE - 0.1
second = fb.game_step()
there = os.path.exists(gpath)
T[0] += 0.2
third = fb.game_step()
check(f"no game any more: looked at now and then for a few seconds ({first}, {second}; its file still there: "
      f"{there}), then let go of ({third}; there: {os.path.exists(gpath)}); the picture of it, black, the menus' size",
      first == second == L.GAME_LOOK[1] and there and third is None and fb.game is None
      and not os.path.exists(gpath) and fb.grab().size == (480, 560) and fb.grab().getpixel((5, 5)) == (0, 0, 0))
spec3 = fb.game_screen()
T[0] += L.GAME_GONE + 1
kept = fb.game_step(), os.path.exists(spec3.rsplit(":", 2)[0])
T[0] += L.GAME_NEVER
never = fb.game_step(), os.path.exists(spec3.rsplit(":", 2)[0])
check(f"a file made for a game that hasn't come yet (it's still starting): kept meanwhile ({kept}), and let go of only "
      f"if it never comes ({never})", kept == (L.GAME_LOOK[1], True) and never == (None, False))
spec3 = fb.game_screen()
del log[:]
fb.close()
fb.close()
got = sent(log)
check(f"shut: dark and off (its backlight, then the screen, then asleep: {[hex(c) for c, _ in got]}), its wires let "
      f"go of, and a game's file with them; shown a picture after that, or asked for a game's file: nothing sent, "
      f"and no file", [c for c, _ in got] == [0x28, 0x10] and spi.closed and lines.closed
      and not os.path.exists(spec3.rsplit(":", 2)[0]) and fb.game is None)
del log[:]
fb.show(red)
try:
    fb.game_screen()
    why = None
except OSError as ex:
    why = str(ex)
check(f"...({why})", not log and why and fb.power(True) is False and fb.game_step() is None)

# on a thread of its own, at its own pace
log2 = []
ON[0] = True
L.GAME_GONE = 0.3
fb2 = L.LcdFb(L.Panel(FakeSpi(log2), FakeLines(log2), "1.69 LCD", sleep=lambda secs: None), turn=90,
              game_on=lambda: ON[0])
sc = E.Screen(fb2.game_screen())
pump = fb2.pump
shades = [(8 * k, 248 - 8 * k, 0) for k in range(30)]
for rgb in shades:
    sc.show(frame(240, 160, rgb), E.FMT_RGB565, 1.5)
    time.sleep(1 / 120)
seen = until(lambda: (np.rot90(fb2.panel.shown, k=1)[27:213] == c565(shades[-1])).all())
check(f"on a thread of its own: thirty pictures in a quarter of a second, the last of them on the glass a moment "
      f"later ({fb2.sent} sent on: the emulator isn't kept waiting for the rest)", seen and pump is not None
      and pump.is_alive() and 1 <= fb2.sent <= 30 and threading.current_thread() is not pump)
ON[0] = None
gone = until(lambda: fb2.game is None and not pump.is_alive(), 3.0)
check("...the game over: its thread ends, and its file's gone", gone and fb2.pump is None)
sc.close()
fb2.close()


# ---- the emulator: Sharp on a screen smaller than the picture -------------------------------------------------------
ps = E.picture_size
check(f"Sharp, a picture bigger than the screen (a PlayStation's 640 by 480, on the LCD's 560 by 480): as big as "
      f"fits, in its shape ({ps(560, 480, 640, 480, 4 / 3, 'Sharp')}), not bigger than the screen (it was: 640 by 480)",
      ps(560, 480, 640, 480, 4 / 3, "Sharp") == (560, 420) and ps(560, 480, 320, 512, 4 / 3, "Sharp") == (560, 420)
      and ps(640, 480, 640, 512, 4 / 3, "Sharp") == (640, 480))
check(f"...one that fits: whole pixels, as ever ({ps(560, 480, 256, 240, 4 / 3, 'Sharp')}, "
      f"{ps(560, 480, 240, 160, 1.5, 'Sharp')}, {ps(1920, 1080, 640, 480, 4 / 3, 'Sharp')})",
      ps(560, 480, 256, 240, 4 / 3, "Sharp") == (512, 480) and ps(560, 480, 240, 160, 1.5, "Sharp") == (480, 320)
      and ps(1920, 1080, 640, 480, 4 / 3, "Sharp") == (1280, 960)
      and ps(640, 480, 640, 480, 4 / 3, "Sharp") == (640, 480)
      and ps(560, 480, 560, 480, 4 / 3, "Sharp") == (560, 480))
plain_fb = S + "/plain-fb"
open(plain_fb, "wb").write(bytes(560 * 480 * 2))
sc = E.Screen(f"{plain_fb}:560x480:16")
sc.mode = "Sharp"
try:
    sc.show(frame(640, 480, BLUE), E.FMT_RGB565, 4 / 3)
    drawn = np.frombuffer(open(plain_fb, "rb").read(), dtype="<u2").reshape(480, 560)
    ok = bool((drawn[30:450] == c565(BLUE)).all() and (drawn[:30] == 0).all() and (drawn[450:] == 0).all())
except Exception as ex:
    ok = repr(ex)
sc.close()
check(f"...and drawn so: all of it on the screen, in the middle ({ok})", ok is True)
os.environ["PITATO_FB"] = f"{plain_fb}:560x480:16"
sc = E.Screen("/dev/fb0")
os.environ.pop("PITATO_FB")
check("...the tests' own way of naming a plain file (PITATO_FB) still does", (sc.w, sc.h, sc.bpp) == (560, 480, 16))
sc.close()
try:
    E.Screen(S + "/no-such-screen")
    why = None
except OSError as ex:
    why = ex.errno
check(f"...and a name that's just a screen's is opened as one ({why})", why == errno.ENOENT)



# ---- media mode ------------------------------------------------------------------------------------------------------
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/gpi.json"; g.CACHE_DIR = S + "/gpicache"; g.PLEX_FILE = S + "/plex.json"
g.GROUP_LOG = S + "/gpigroup.json"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
g.find_core = lambda key: f"/fake/{key}_libretro.so"
g.bios_missing = lambda core, game=None: ""
g.built_for_other_pi = lambda core: False
g.playable = lambda key: True
ROM = f"{HOME}/Games/gba/Sky Racers.gba"
open(ROM, "wb").write(bytes(32768))
GAME = {"src": ROM, "title": "Sky Racers", "system": "gba"}
starts, quits, said = [], [], []


def start(self, core, **kw):
    """The emulator's part, played here: its own screen, opened on what it was told to draw on (its --fb)."""
    starts.append(dict(kw))
    self.kw = kw
    self.screen = E.Screen(kw.get("fb", "/dev/fb0"), turn=kw.get("turn", 0))
    self.state = "on"


def quit_(self, timeout=0):
    quits.append(self.game["path"])
    self.ended = True
    if getattr(self, "screen", None) is not None:
        self.screen.close()


g.GameRun.start = start
g.GameRun.quit = quit_
g.GameRun.send = lambda self, line: said.append(line) or True
g.GameRun.pause = lambda self: True
g.GameRun.resume = lambda self: said.append("resume")


class Glass:
    """A screen that keeps what it's shown."""

    def __init__(self, board, spi):
        self.board, self.spi, self.frames, self.closed, self.lit, self.shown = board, spi, [], False, True, None

    def show(self, frame):
        assert not self.closed, "shown a picture after it was shut"
        assert frame.shape == (280, 240) and frame.dtype == np.uint16
        self.frames.append(frame.copy())
        self.shown = frame.copy()

    def light(self, on):
        self.lit = bool(on)

    def led(self, red, green, blue):                   # (a Whisplay HAT's coloured light: test_lcd_hat.py's)
        assert not self.closed, "its light set after it was shut"

    def close(self):
        self.closed = True


class TV:
    w, h = 640, 480
    last = None
    def show(self, img): TV.last = img.copy()
    def show_part(self, img, box): TV.last = img.copy()
    def invalidate(self): pass
    def close(self): pass


def no_fb(*a, **k):
    raise OSError(errno.ENOENT, "No such file or directory: '/dev/fb0'")


made = []


def make_glass(board, spi):
    made.append(Glass(board, spi))
    return made[-1]


def seen():
    """What's on the LCD now, as it's seen: its pixels, the glass turned back."""
    return np.rot90(made[-1].shown, k=m.lcd_turn() // 90)


def draw():
    m.dirty = True
    m.flush()


def save(name):
    raw = np.ascontiguousarray(seen()).astype("<u2").tobytes()
    L.picture_of(raw, *L.lcd_size(m.lcd_turn())).save(f"{S}/{name}.png")


def web_rows():
    return {r["key"]: r for s in m.web_settings()["sections"] for r in s["rows"]}


def keyboard():
    """The on-screen keyboard, drawn: where each of its keys is (to tap), and each of the hints under it."""
    m.open_keyboard("Find a game", "", lambda text: None)
    draw()
    keys = [box for box, what in m.taps if what[0] == "kb"]
    hints = [box for box, what in m.taps if what[0] == "keys"]
    m.close_keyboard(False)
    return keys, hints


def long_hints():
    """A row of hints too long for a narrow screen, drawn: where each of them is."""
    img, d = m.canvas()
    m.taps_new = []
    m.footer(d, [("A", "One thing"), ("X", "Another thing"), ("Y", "A third thing here"), ("SELECT", "A fourth one"),
                 ("START", "The fifth of them"), ("B", "Back to the start")])
    got, m.taps_new = [box for box, what in m.taps_new if what[0] == "keys"], None
    return got


MODEL = S + "/model"
open(MODEL, "w").write("Raspberry Pi Zero 2 W Rev 1.0\x00")
SO.PI_MODEL, SO.is_pc, SO.is_handheld = MODEL, (lambda: False), (lambda: False)
SL.PI_MODEL = MODEL
MM.Framebuffer = no_fb                                 # (media mode's own look for a screen: there's none)
m = g.Media(); m.load_fonts()
m.set_setting("name", "gpi")
m.set_setting("battery", "Off")
m.case = None
toasts = []
real_toast = m.toast
m.toast = lambda text, *a, **k: (toasts.append(text), real_toast(text, *a, **k))[1]
m.lcd_panel = make_glass
m.lcd_run = False                                      # (its own pictures: each frame drawn here, as the test says)
m.lcd_spi = S + "/spidev0.0"
open(m.lcd_spi, "wb").close()
m.glow_configs = [S + "/config.txt"]
open(S + "/config.txt", "w").write("dtparam=audio=on\ndtparam=spi=on\n")
m.lcd_start()                                          # (as Pietato starts: before media mode's up)
m.enter()
game = {"path": ROM, "title": "Sky Racers", "system": "gba"}
check(f"a Pi with nothing on HDMI, no LCD set: no screen (the menus are for the web page), and no games, as ever "
      f"({m.game_cant(game)})", m.active and m.no_screen() and m.no_video() and not m.lcd_screen() and not made
      and m.game_cant(game) == ("There's no screen here for a game", 4) and m.lcd_can()
      and g.LCD_CHOICES[-1] == "Menus and games" == SL.LCD_MENUS and SL.LCD_TURN == "Each in turn"
      and "Menus and games" not in SL.LCD_PICTURES)
m.settings_pick("hat", "Whisplay")
m.lcd_tick(m.lcd_due)
first = made[-1] if made else None
check(f"the Whisplay HAT picked: lit, showing its own pictures (its bars, the first time); the menus are still the "
      f"web page's alone, and still no games ({m.lcd_value()!r})", first is not None and m.lcd is not None
      and m.lcd_lit() and m.no_screen() and not m.lcd_screen() and m.lcd_value() == "Music bars"
      and m.game_cant(game) is not None)
del toasts[:]
m.settings_pick("lcd", "Menus and games")
waits = m.lcd_waits(), first.closed, m.lcd is None, len(made)
m.lcd_tick(m.lcd_due - 0.1)
early = len(made)
m.lcd_tick(m.lcd_due)
own = made[-1]
check(f"What it shows: Menus and games. Its own pictures stop (dark: {waits}), and a moment on it's lit anew as this "
      f"Pietato's screen: the menus are on it, upright ({m.fb.w} by {m.fb.h}), and there's a screen here now "
      f"({m.lcd_value()!r}, {m.hat_value()!r}; {toasts})", waits == (True, True, True, 1) and early == 1
      and len(made) == 2 and own.board == "Whisplay" and own.spi == m.lcd_spi and m.lcd_screen()
      and not m.no_screen() and m.no_video() and m.lcd is None and m.lcd_lit() and not m.lcd_wanted()
      and (m.fb.w, m.fb.h, m.fb.real_w, m.fb.real_h) == (480, 560, 240, 280) and m.lcd_value() == "Menus and games"
      and m.hat_value() == "Whisplay" and m.setting("lcd_was") == "Menus and games" and not toasts
      and not m.lcd_note and m.res_here() == "240x280")
m.view = "home"
draw()
up = own.shown.copy()
save("home_upright")
check(f"...the home screen drawn on it ({len(set(up.ravel().tolist()))} colours), the menus' picture kept for the "
      f"web page as ever ({m.fb.last.size})", len(set(up.ravel().tolist())) > 50 and m.fb.last.size == (480, 560))
# ---- the home screen on it: four apps at a time, six on its side, as big as fit (Cards' cards wider than tall) -------
def home_seen():
    """The home screen drawn afresh: what it says, and where (text, font, xy); and which apps it shows."""
    said, real = [], ImageDraw.ImageDraw.text
    ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: (said.append((str(text), k.get("font"), xy)),
                                                              real(self, xy, text, *a, **k))[1]
    try:
        m.home_base = (None, None)
        draw()
    finally:
        ImageDraw.ImageDraw.text = real
    return said, sorted(what[3] for box, what in m.taps if what[:3] == ("sel", "attr", "home_sel"))


def home_dots():
    """The pages' dots as just drawn: [(which page, its place)]."""
    return [(what[1], box) for box, what in m.taps if what[0] == "home_page"]


apps = [a for a, _ in m.home_apps()]
SHORTEST = time.struct_time((2026, 5, 1, 1, 11, 0, 4, 121, 0))    # (Friday, May 1, 1:11)
LONGEST = time.struct_time((2026, 9, 30, 12, 58, 0, 2, 273, 0))   # (Wednesday, September 30, 12:58)
m.state["settings"]["location"] = {"name": "Portland", "admin1": "Oregon", "country": "US", "lat": 45.5, "lon": -122.6}
m.weather.data = {"code": 2, "is_day": True, "temp": 68, "days": [{"hi": 72, "lo": 55}]}
F = m.fonts
for turn, cols, want, apart in (("Off", 2, {"Bright": (137, 137), "Glass": (137, 137), "Cards": (205, 174)},
                                 {"Bright": 41, "Glass": 41, "Cards": 26}),
                                ("90°", 3, {"Bright": (97, 97), "Glass": (97, 97), "Cards": (159, 134)},
                                 {"Bright": 58, "Glass": 58, "Cards": 20})):
    m.settings_pick("lcd_turn", turn)
    slots, n = g.home_layout(len(apps), cols), 2 * cols
    for style in ("Bright", "Glass", "Cards"):
        m.set_setting("home_style", style)
        m.home_sel = 0
        said, shown = home_seen()
        boxes = [m.card_box(k, slots, cols, 0) for k in range(n)]
        sizes = {(round(b[2] - b[0]), round(b[3] - b[1])) for b in boxes}
        gaps = {round(boxes[k + 1][0] - boxes[k][2]) for k in range(cols - 1)}
        label = F["home4_label_l"] if style == "Cards" else F["home_label_l"]
        names = list(dict.fromkeys(t for t, f, xy in said if f is label))   # (Bright's: twice, its shadow first)
        want_names = [HOME_LABELS.get(a, a) if style == "Cards" else a for a in apps[:n]]
        dots = home_dots()
        pages = -(-len(apps) // n)
        dots_top = min(box[1] for _, box in dots) + 14 - 7        # (a dot's middle, less the biggest one's half)
        foot = dots_top - (g.CARD_LIFT + 2 if style == "Cards" else m.home_geometry()[3] + 12)
        further = "" if style == "Cards" or turn == "Off" else ": further, on its side"
        check(f"{style}, {'upright' if turn == 'Off' else 'on its side'}: {n} apps at a time, {cols} across, as big as "
              f"fit ({shown}: {sizes}, {gaps} apart{further}), their names bigger ({names}), the second row clear of "
              f"the pages' dots ({max(b[3] for b in boxes):.0f} of {foot:.0f}), one for each of its {pages} pages, "
              f"over the buttons along the bottom", m.home_columns(len(apps)) == cols
              and shown == list(range(n)) and sizes == {want[style]} and gaps == {apart[style]}
              and names[:n] == want_names and [p for p, _ in dots] == list(range(pages))
              and max(box[3] for _, box in dots) - 14 + 7 <= m.fb.h - m.FOOTER
              and max(b[3] for b in boxes) <= foot and min(b[0] for b in boxes) > 0
              and max(b[2] for b in boxes) < m.fb.w)
        if style == "Cards":
            w, h = want["Cards"]
            check(f"...Cards: wider than tall, as on any screen ({w} by {h}), its glyphs bigger ({m.card_glyph()})",
                  w > h and m.card_glyph() == round(52 * h / 92))
        for when in (SHORTEST, LONGEST):               # (the time and date the narrowest, and the widest)
            real_lt = time.localtime
            time.localtime = lambda secs=None: when if secs is None else real_lt(secs)
            try:
                said, shown = home_seen()
            finally:
                time.localtime = real_lt
            today = time.strftime("%A, %B ", when) + str(when.tm_mday)
            dfont, dxy, dtext = next((f, xy, t) for t, f, xy in said if t == today)
            right = dxy[0] + ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(dtext, font=dfont)
            if style == "Cards":
                temp = next(xy for t, f, xy in said if t == "68°" and f is F["home4_temp"])
                hilo = [t for t, f, xy in said if t == "72° / 55°"]
                every = turn == "90°" and when is SHORTEST
                check(f"...{today}: the weather clear of the time and the date ({temp[0]:.0f}, past "
                      f"{max(m.home_head):.0f}); {'all of it' if every else 'without the high and low (no room)'} "
                      f"({hilo})", temp[0] > max(m.home_head) + 16 and right <= max(m.home_head)
                      and hilo == (["72° / 55°"] if every else []))
            else:
                line = next(((f, xy, t) for t, f, xy in said if "72° / 55°" in t), None)
                lfont, lxy, ltext = line or (dfont, (0, 0), "")
                left = lxy[0] - ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(ltext, font=lfont)
                check(f"...{today}: the weather's line clear of the date, today's high and low always on it ({left:.0f}"
                      f", past {right:.0f}: {ltext!r}{', its words whole' if when is SHORTEST else ''})",
                      line is not None and left >= right + 20 and lxy[1] == dxy[1]
                      and (when is LONGEST or ltext == "Partly cloudy  ·  72° / 55°"))
    m.set_setting("home_style", "Glass")
for turn, moves in (("Off", ((["down"], [0, 1, 2, 3]), (["down"], [4, 5, 6, 7]), (["down"] * 3, [8, 9, 10, 11]),
                             (["up"] * 2, [4, 5, 6, 7]), (["r"], [8, 9, 10, 11]), (["down"], [12, 13, 14]),
                             (["left"], [8, 9, 10, 11]))),
                    ("90°", ((["down"], list(range(6))), (["down"], list(range(6, 12))),
                             (["right"], list(range(6, 12))), (["down"] * 2, list(range(12, 15))),
                             (["up"], list(range(6, 12))), (["l"], list(range(6)))))):
    m.settings_pick("lcd_turn", turn)
    m.home_sel = 0
    for press, want in moves:
        for b in press:
            m.press(b)
        said, shown = home_seen()
        check(f"...{'upright' if turn == 'Off' else 'on its side'}, {' '.join(press)}: on through its pages, the app "
              f"picked always shown ({apps[m.home_sel]}: {shown})", shown == want and m.home_sel in shown)
m.home_sel = 0
m.state["settings"].pop("location", None)
m.weather.data = None
m.settings_pick("lcd_turn", "Off")
draw()
keys, hints = keyboard()
some = long_hints()
check(f"the keyboard there (the menus are narrower than the GPi Case's: 480 across): its keys narrower, all "
      f"{len(keys)} of them on the screen ({min(b[0] for b in keys):.0f} to {max(b[2] for b in keys):.0f}), and the "
      f"hints under it that fit ({len(hints)}: none cut short at the edge, {max(b[2] for b in hints):.0f}); any "
      f"page's hints the same ({len(some)} of 6, to {max(b[2] for b in some):.0f})", len(keys) == 45
      and min(b[0] for b in keys) >= 0 and max(b[2] for b in keys) <= 480 and len(hints) == 4
      and max(b[2] for b in hints) <= 480 and 1 <= len(some) < 6 and max(b[2] for b in some) <= 480)
m.settings_pick("lcd_turn", "90°")
draw()
save("home")
keys, hints = keyboard()
some = long_hints()
check(f"...and on its side (560 across): all its keys on the screen ({min(b[0] for b in keys):.0f} to "
      f"{max(b[2] for b in keys):.0f}), a hint more ({len(hints)}, to {max(b[2] for b in hints):.0f}; a long row: "
      f"{len(some)} of 6, to {max(b[2] for b in some):.0f})", len(keys) == 45 and min(b[0] for b in keys) >= 0
      and max(b[2] for b in keys) <= 560 and len(hints) == 5 and max(b[2] for b in hints) <= 560
      and 1 <= len(some) < 6 and max(b[2] for b in some) <= 560)
check(f"Rotate, 90°: the menus on their side from now ({m.fb.w} by {m.fb.h}), drawn again that way",
      (m.fb.w, m.fb.h, m.fb.real_w, m.fb.real_h) == (560, 480, 280, 240) and m.fb.last.size == (560, 480)
      and (own.shown != up).any() and m.res_here() == "280x240")
wr = web_rows()
check(f"the web page's Settings: its row says so, Menus and games the last of its choices, with what that is "
      f"({wr['lcd']['value']!r}; {wr['lcd'].get('status')!r})", wr["lcd"]["value"] == "Menus and games"
      and wr["lcd"]["choices"][-2:] == ["Each in turn", "Menus and games"] and "own screen" in wr["lcd"]["note"]
      and "status" not in wr["lcd"] and "status" not in wr["hat"] and wr["lcd_turn"]["value"] == "90°")
shot = m.web_shot()
check(f"...and its look at the screen: the menus as they're drawn, twice the LCD's own size ({shot[1]})",
      shot is not None and shot[1] == "image/png" and Image.open(__import__("io").BytesIO(shot[0])).size == (560, 480))

# a game
check(f"a game can start here now ({m.game_cant(game)})", m.game_cant(game) is None)
count = len(own.frames)
m.game_open(GAME)
run = m.game
kw = starts[-1] if starts else {}
check(f"a game started: the emulator's told to draw in the LCD's own file, the menus' size, and not to turn its "
      f"picture (the LCD turns it) ({str(kw.get('fb')).rsplit('/', 1)[-1]}, {kw.get('turn')}); its name and Starting "
      f"are on the LCD meanwhile ({len(own.frames) - count} drawn)", run is not None and m.view == "game"
      and str(kw.get("fb")).endswith(":560x480:16") and "turn" not in kw and len(own.frames) > count
      and m.fb.game is not None and m.fb.pump is not None and m.fb.pump.is_alive()
      and kw.get("fb") == f"{m.fb.game['path']}:560x480:16")
curtain = own.shown.copy()
time.sleep(0.2)
check("...and stay there till the game draws something", (own.shown == curtain).all())
run.screen.show(frame(240, 160, GREEN), E.FMT_RGB565, 1.5)
ok = until(lambda: (seen()[27:213] == c565(GREEN)).all())
check(f"the game's picture, as it draws it: on the LCD ({m.fb.sent} sent on)", ok and (seen()[:26] == 0).all())
shot = m.web_shot()
img = Image.open(__import__("io").BytesIO(shot[0])).convert("RGB") if shot else None
check(f"...and on the web page's look at the screen ({shot[1] if shot else None}, {img.size if img else None}, "
      f"{img.getpixel((280, 240)) if img else None})", img is not None and shot[1] == "image/jpeg"
      and img.size == (560, 480) and img.getpixel((280, 240))[1] > 150 and img.getpixel((280, 240))[0] < 60)
m.game_home()
draw()
bg = m.game_menu["bg"] if m.game_menu else None
on_menu = own.shown.copy()
save("game_menu")
check(f"HOME: the game's menu, over the game dimmed (a picture of it from the LCD's file: {bg is not None}), drawn on "
      f"the LCD", m.view == "gamemenu" and bg is not None and not (seen()[27:213] == c565(GREEN)).all()
      and len(set(on_menu.ravel().tolist())) > 20)
run.screen.show(frame(240, 160, BLUE), E.FMT_RGB565, 1.5)   # (a last picture, as it stopped)
time.sleep(0.25)
check("...and it stays up: nothing of the game's is sent over it", (own.shown == on_menu).all())
m.game_home()
ok = until(lambda: (seen()[27:213] == c565(BLUE)).all())
check(f"HOME again: back to the game, its picture on the LCD again at once ({said[-1:]})", ok and m.view == "game"
      and said[-1:] == ["resume"])
m.settings_pick("lcd_turn", "270°")
run.screen.show(frame(240, 160, GREEN), E.FMT_RGB565, 1.5)
ok = until(lambda: (np.rot90(own.shown, k=1)[27:213] == c565(GREEN)).all())
check(f"Rotate, with the game on: the game stays the way it started (turned for the menus, {m.fb.turned_by}°, the "
      f"next time it starts)", ok and m.fb.turned_by == 270 and m.fb.game["turn"] == 90)
m.settings_pick("lcd_turn", "90°")
m.game_end()
draw()
ok = until(lambda: m.fb.game is None, 3.0)
check(f"the game ended: saved as ever ({quits}), the list on the LCD again, and its file let go of a moment later",
      quits == [ROM] and m.game is None and m.view == "list" and ok and not (seen()[27:213] == c565(GREEN)).all())

# what draws on a screen for itself can't draw there
del toasts[:]
needs = m.needs_screen("a video")
said_web = m.web_said
m.prog_start("cmatrix")
check(f"a video, or one of Apps' programs: this screen can't show it, said here and on the web page ({toasts}); the "
      f"games' way in isn't shut", needs is True and said_web == "This screen can't show a video"
      and toasts == ["This screen can't show a video", "This screen can't show cmatrix"] and m.prog is None
      and m.game_cant(game) is None)
m.view = "home"
del toasts[:]
out = m.press("y")
check(f"the home screen's Y (the terminal): not from here, which can't show it (it would only go dark): said "
      f"({out}, {toasts})", out is None and m.active and m.view == "home"
      and toasts == ["This screen can't show the terminal"] and m.terminal_can() is False)
m.set_setting("battery", "On")
m.rest_start()
dark = own.lit, m.resting, m.screen_off
m.rest_end()
m.set_setting("battery", "Off")
check(f"resting (the battery saver on): its backlight off, and on again as it wakes ({dark}, {own.lit})",
      dark == (False, True, True) and own.lit is True and not m.resting)

# a TV plugged in
tv = TV()
MM.Framebuffer = lambda *a, **k: tv
m.game_open(GAME)
m.screen_look = 0.0
m.screen_tick(time.monotonic())
in_game = m.lcd_screen(), own.closed
m.game_end()
m.screen_look = 0.0
m.screen_tick(time.monotonic())
m.view = "home"
draw()
wr = web_rows()
check(f"a TV plugged in: not in the middle of a game ({in_game}); once that's over, the menus go to the TV and the "
      f"LCD's dark. Its row still says Menus and games (no fault), the web page why "
      f"({m.lcd_value()!r}, {m.hat_value()!r}; {wr['lcd'].get('status')!r})", in_game == (True, False)
      and m.fb is tv and own.closed and not m.lcd_screen() and not m.no_video() and TV.last is not None
      and m.lcd_note == SL.TV_HAS and m.lcd_value() == "Menus and games" and m.hat_value() == "Whisplay"
      and wr["lcd"].get("status") == "A TV has the menus. The LCD has them when none is plugged in"
      and wr["lcd"].get("tone") == "" and "status" not in wr["hat"] and m.game_where() == {})
g.screen_turn = lambda: 90
check(f"...a game there: on the TV, turned as the TV is ({m.game_where()})", m.game_where() == {"turn": 90})
g.screen_turn = lambda: 0
del toasts[:]
check(f"...and Y on the home screen: the terminal, as ever ({toasts})", m.press("y") == "exit" and not toasts
      and m.terminal_can() is True)
keys, hints = keyboard()
check(f"...and the keyboard as it's always been there: its keys their usual size, where they were ({keys[10]}), all "
      f"six of its hints ({len(hints)})", len(keys) == 45 and keys[10] == (20.0, 199.0, 80.0, 251.0)
      and keys[0] == (20.0, 147.0, 80.0, 199.0) and keys[9] == (560.0, 147.0, 620.0, 199.0) and len(hints) == 6
      and max(b[2] for b in hints) <= 640)
m.settings_pick("lcd", "Time")
m.lcd_tick(m.lcd_due)
pictures = m.lcd is not None, len(made), m.fb is tv, m.lcd_note
del toasts[:]
m.settings_pick("lcd", "Menus and games")
m.lcd_tick(m.lcd_due)
check(f"with the TV there: its own pictures as ever ({pictures}); set to Menus and games, it's dark, and says when "
      f"it has them ({toasts})", pictures == (True, 3, True, "") and made[-1].closed and m.lcd is None
      and len(made) == 3 and m.fb is tv and m.lcd_note == SL.TV_HAS
      and toasts == ["The LCD has the menus when no TV is plugged in"])

# media mode left, and come back to
m.leave()
MM.Framebuffer = no_fb
m.lcd_tick(time.monotonic() + 10)
m.lcd_start()
away = m.fb, len(made)
m.enter()
back = made[-1]
check(f"media mode left, the TV unplugged, and come back to (as when Pietato starts: nothing's lit before media "
      f"mode's up, {away}): the LCD has the menus at once, on its side as it was set", away == (None, 3)
      and len(made) == 4 and m.lcd_screen() and (m.fb.w, m.fb.h) == (560, 480) and not back.closed
      and not m.lcd_note)
draw()
m.leave()
check("...left again: the LCD's dark", back.closed and m.fb is None and not m.lcd_screen())
m.enter()
own = made[-1]

# picked away from, a game on
m.game_open(GAME)
del quits[:]
m.settings_pick("lcd", "Time")
gone = own.closed, m.no_screen(), list(quits), m.game
m.lcd_tick(m.lcd_due)
check(f"What it shows changed to one of its own pictures, a game on: the game ends first (kept), the LCD's the "
      f"web page's alone again ({gone[:3]}), then lit with its picture", gone == (True, True, [ROM], None)
      and m.lcd is not None and m.no_screen() and not made[-1].closed and m.lcd_value() == "Time")
m.settings_pick("lcd", "Menus and games")
m.lcd_tick(m.lcd_due)
own = made[-1]
check("...and back to Menus and games: this Pietato's screen again", m.lcd_screen() and m.lcd is None
      and not own.closed)


# another HAT has its pins
class OledWires:
    def __init__(self):
        self.closed = False

    def reset(self): pass
    def command(self, data): pass
    def data(self, data): pass

    def close(self):
        self.closed = True


m.oled_wires = lambda spi: OledWires()
m.oled_spi = S + "/spidev-oled"
open(m.oled_spi, "wb").close()
m.oled_port = 0
del toasts[:]
m.settings_pick("hat", "2.23 OLED")
check(f"the OLED HAT picked: it has the pins, so the LCD's off, and there's no screen here again ({toasts})",
      own.closed and m.no_screen() and not m.lcd_screen() and m.setting("lcd") == "Off" and m.oled is not None
      and toasts == ["The LCD is off: the OLED uses its pins"])
m.settings_pick("hat", "None")
m.lcd_panel = lambda board, spi: (_ for _ in ()).throw(OSError(errno.EBUSY, "Device or resource busy"))
del toasts[:]
n = len(made)
m.settings_pick("hat", "Whisplay")
m.lcd_tick(m.lcd_due)
check(f"picked again (Menus and games, as it was), its pins in use (PiSugar's own program has them, say): said, and "
      f"the web page still has the menus ({m.lcd_value()!r}; {toasts})", m.setting("lcd") == "Menus and games"
      and m.no_screen() and not m.lcd_screen() and len(made) == n and m.lcd_value() == "Its pins are in use"
      and m.hat_value() == "Its pins are in use" and toasts == ["The LCD can't be lit: its pins are in use"])
m.settings_pick("hat", "None")
m.lcd_panel = make_glass
m.settings_pick("hat", "Whisplay")
m.lcd_tick(m.lcd_due)
own = made[-1]
lit = m.lcd_screen()
m.shutdown()
check(f"as Pietato goes: the LCD dark ({lit}, {own.closed})", lit and own.closed and not m.lcd_screen())


# its menus sent from a thread of their own, as media mode has them: its loop, which reads the buttons, never waits
class SlowPanel:
    """A screen each picture takes a while to send to (an SPI's own pace): the colour of each one sent, in turn."""
    def __init__(self):
        self.got, self.shown, self.busy = [], None, threading.Event()

    def show(self, frame):
        self.busy.set()
        time.sleep(0.2)
        self.got.append(int(frame[0, 0]))
        self.shown = frame

    def light(self, on):
        pass

    def close(self):
        self.got.append("closed")


slow = SlowPanel()
fb4 = L.LcdFb(slow, turn=90, menus_run=True)
RED, GREEN, BLUE = (Image.new("RGB", (560, 480), c) for c in ((248, 0, 0), (0, 252, 0), (0, 0, 248)))
t = time.monotonic()
fb4.show(RED)
slow.busy.wait(2)
fb4.show(GREEN)
fb4.show(BLUE)
took = time.monotonic() - t
until(lambda: len(slow.got) == 2, 3)
time.sleep(0.3)
check(f"its menus sent from a thread of their own (media mode's): each shown at once, not waiting for the screen "
      f"({took:.3f} s for three, each taking 0.2 to send); the newest sent, one shown before it was passed over "
      f"({slow.got})", took < 0.15 and slow.got == [0xF800, 0x001F] and fb4.sender is not None)
del slow.got[:]
slow.busy.clear()
fb4.show(GREEN)
slow.busy.wait(2)
fb4.show(RED)                                          # ("Shutting down", say: shown as it goes)
fb4.close()
check(f"...shut while one's on its way: the last one shown sent first, then it's dark ({slow.got}); its thread "
      f"ends ({fb4.sender})", slow.got == [0x07E0, 0xF800, "closed"] and fb4.sender is None)
fb4.show(BLUE)
check(f"...and nothing's sent once it's shut ({slow.got[3:]})", slow.got[3:] == [] and fb4.sender is None)

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
