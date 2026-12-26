"""For the tests: Pietato's names all in one place, as when it was one file (import pietato_all as g). The app is the
pitato package in the Pietato folder (PITATO_ROOT, or the folder above this one); setting a name here sets it in each
of the package's modules that has it, and reloading this reloads the package."""
import importlib
import sys
import types

import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = (_os.environ.get("PITATO_REPO") or _os.environ.get("PITATO_ROOT")
         or _os.path.dirname(_HERE))     # (another working copy of it, if one's named)
if _REPO not in sys.path:
    sys.path.append(_REPO)           # (after this folder)

_ORDER = ["theme", "config", "asyou", "util", "lengths", "net", "system", "gpicase", "bluetooth", "screen", "gpu", "radio", "tv", "library", "home",
          "weather", "documents", "filters", "cameras", "circle", "nearby", "voice", "listen", "bot", "crypto",
          "stocks",
          "homeassistant", "pihole", "plex", "plexads", "plexfree", "watchlist", "mp4cut", "reel", "jellyfin",
          "computers", "sims", "clock", "snake", "shrink", "update", "emulator", "discs", "games", "handoff",
          "chromium",
          "inputs", "pilot", "mousekeys", "mouse", "mousedraw", "control",
          "screens.draw",
          "screens.home", "screens.keyboard", "screens.player", "screens.plex", "screens.plexfree", "screens.jellyfin",
          "screens.photos",
          "screens.reading", "screens.channels", "screens.radio", "screens.finance", "screens.remote", "screens.lights",
          "screens.camera", "screens.bot", "screens.sims", "screens.snake", "screens.games",
          "screens.settings", "screens.bluetooth", "screens.controller", "screens.weather", "screens.web", "screens.computers", "screens.progs", "screens.pihole", "screens.sysdash",
          "screens.hasettings", "screens.websettings", "screens.chromium", "screens.handoff",
          "screens.attract", "screens.together", "screens.konami", "screens.pilot",
          "screens.mouse",
          "screens.group", "timeset", "screens.timeset", "screens.lobby",
          "glow", "party", "screens.glow", "oled", "screens.oled", "eink", "screens.eink",
          "cover", "coverfind", "ear", "screens.music",
          "screens.party", "soundbank", "soundboard", "seqlink", "screens.seqlong", "screens.soundboard",
          "walkie", "screens.walkie", "screens.buttons", "hotspot", "screens.hotspot", "airplay", "screens.airplay",
          "settingscopy", "screens.settingscopy",
          "media", "app",
          "assist", "face", "screens.smoothface",
          "screens.assist"]   # (last: their names never hide another module's, as computers' parse)
_MAYBE = {"screens.hasettings", "screens.websettings", "chromium", "screens.chromium",
          "assist", "face", "screens.assist"}   # (in the newer working copy only, for now)

_reloading = "_mods" in globals()
def _load(n):
    try:
        return importlib.import_module("pitato." + n)
    except ModuleNotFoundError as ex:
        if n in _MAYBE and ex.name == "pitato." + n:
            return None
        raise


_mods = [_m for _m in (_load(_n) for _n in _ORDER) if _m is not None]
if _reloading:                       # importlib.reload(pietato_all): the whole package afresh, as before
    for _m in _mods:
        importlib.reload(_m)
for _m in _mods:                     # (what's asked of the bot, kept for this test alone, not where the Pi keeps it;
    if _m.__name__ == "pitato.assist":                                   # the group chat too)
        _m.ASSIST_FILE = _os.path.join(_os.environ.get("PIETATO_TEST_WORK") or "/tmp", "tassist_gk",
                                       f"assist_{_os.getpid()}.json")
    if _m.__name__ == "pitato.circle":
        _m.GROUP_LOG = _os.path.join(_os.environ.get("PIETATO_TEST_WORK") or "/tmp", "tgroup_gk",
                                     f"group_{_os.getpid()}.json")
    if _m.__name__ == "pitato.screen":    # (this machine's own screen is never a test's to draw on, where it has one,
        def _not_this_one(self, dev="/dev/fb0", turn=None, _real=_m.Framebuffer.__init__):   # as GitHub's does: none
            if dev == "/dev/fb0":                                                             # is found, and each test
                raise FileNotFoundError(2, "No such file or directory", dev)                  # has a pretend one)
            _real(self, dev, turn)
        _m.Framebuffer.__init__ = _not_this_one
    if _m.__name__ == "pitato.mouse":     # (Home > Control another Pietato asks everyone on the network for ESP32
        _m.MOUSE_ASK = []                 # boards: a test asks nobody but the pretend ones it names itself)
    if _m.__name__ == "pitato.timeset":   # (Apps > Clock's Set the time: this machine's own clock and time zone are
        def _not_a_tests(*a, **k):        # never a test's to change, and the internet's never asked the time. A test
            raise PermissionError("a test doesn't change this machine's clock or its time zone")   # that sets the
        _m.set_zone = _m.set_clock = _not_a_tests                        # time puts its own in place of these
        _m.keep_clock = lambda: None                                     # (test_timeset: and tries the real ones
        _m.internet_offset = lambda *a, **k: None                        # on files of its own)


class _AllOfIt(types.ModuleType):
    def __getattr__(self, name):
        for m in _mods:
            d = vars(m)
            if name in d:
                return d[name]
        raise AttributeError(f"pitato has no {name!r}")

    def __setattr__(self, name, value):
        hit = False
        if not name.startswith("__"):
            for m in _mods:
                if name in vars(m):
                    setattr(m, name, value)
                    hit = True
        if not hit:
            super().__setattr__(name, value)


sys.modules[__name__].__class__ = _AllOfIt

if _os.environ.get("PITATO_LOOK_TEST"):    # (the pages inside the apps in the other look, Light, unless a test's
    importlib.import_module("pitato.config").SETTINGS_DEFAULT["look"] = _os.environ["PITATO_LOOK_TEST"]   # settings
                                                                                 # say: to look at its pictures so)
if _os.environ.get("PITATO_FINE_TEST"):    # (every picture of the menus drawn finely, as on a 4K TV: fine.py)
    _fine = importlib.import_module("pitato.fine")
    _fine.set_scale(int(_os.environ["PITATO_FINE_TEST"]))
    # a test's own pictures (a sheet of screenshots, a look at one) take a fine one as its usual-size copy; the app's
    # code never gets that help, so a fine picture where a plain one should be still fails there
    from PIL import Image as _PILImage, ImageDraw as _PILDraw
    _TESTS = _HERE + _os.sep

    def _from_test():
        return sys._getframe(2).f_code.co_filename.startswith(_TESTS)

    _paste = _PILImage.Image.paste

    def _test_paste(self, im, box=None, mask=None):
        if _from_test():
            im, box, mask = (_fine.plain(x) if isinstance(x, _fine.Fine) else x for x in (im, box, mask))
        return _paste(self, im, box, mask)
    _PILImage.Image.paste = _test_paste
    _draw = _PILDraw.Draw

    def _test_draw(im, mode=None):
        if isinstance(im, _fine.Fine) and sys._getframe(1).f_code.co_filename.startswith(_TESTS):
            return _fine.FineDraw(im, mode)
        return _draw(im, mode)
    _PILDraw.Draw = _test_draw
    from PIL import ImageChops as _PILChops

    def _test_chop(fn):                    # (a test comparing pictures: ImageChops.difference and the rest)
        def chop(*args, **kw):
            if _from_test():
                args = [_fine.plain(x) if isinstance(x, _fine.Fine) else x for x in args]
            return fn(*args, **kw)
        return chop
    for _n in ("difference", "add", "subtract", "multiply", "screen", "lighter", "darker", "invert", "logical_and",
               "logical_or", "logical_xor", "add_modulo", "subtract_modulo", "blend", "composite", "offset"):
        if hasattr(_PILChops, _n):
            setattr(_PILChops, _n, _test_chop(getattr(_PILChops, _n)))
