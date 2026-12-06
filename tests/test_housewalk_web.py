"""Housewalk's house editor on the web page, in a browser (Chromium): Library > Housewalk there once Home Assistant's
set up (as the game is in Games), after the Soundboard, with the Pi's own copy of the editor in it, its button Save to
Pietato and the sample house in it first; saved, the game in Games/gba (the sample house's: the very game Pietato comes
with) and the house kept; a house saved there from elsewhere since: the one it opens with; this browser's last save,
changed since and not saved: kept as it is; Home Assistant not set up: no Housewalk."""
import asyncio, json, logging, os, shutil, sys, threading, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
sys.path.insert(0, TESTS)
import pietato_all as g
from pitato import housewalk as HW

S = SP + "/t_housewalk_web"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Games")
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.PADS_FILE = S + "/pads.json"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
g.list_devices = lambda: []
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond)); print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=8):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return bool(cond())


class FB:
    w, h = 640, 480
    last = None
    def show(self, img): FB.last = img.copy()
    def show_part(self, img, box): FB.last = img.copy()
    def invalidate(self): pass
    def close(self): pass


class UI:
    def write(self, *a): pass
    def syn(self): pass


m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
HA_TXT = HOME + "/homeassistant.txt"
open(HA_TXT, "w").write("url = 10.0.0.5:8123\ntoken = tok\n")
control = g.Control()
server = g.serve_control(m, control, port=0, key="k" * 32)
done = threading.Event()
threading.Thread(target=lambda: g.run(UI(), m, control, stop=done.is_set), daemon=True).start()
logging.getLogger("werkzeug").setLevel(logging.ERROR)
sys.path.append(ROOT + "/pitato")
import webui  # noqa: E402
webui.HOME = HOME; webui.STATIC = S + "/static"; os.makedirs(webui.STATIC + "/fonts")
for f in os.listdir(ROOT + "/static/fonts"):
    shutil.copy(ROOT + "/static/fonts/" + f, webui.STATIC + "/fonts/")
webui.FONTS_DIR = webui.STATIC + "/fonts"
open(S + "/control-key", "w").write("k" * 32)
webui.STATE_FILE = g.STATE_FILE; webui.NET_ROOT = g.NET_ROOT
webui.CONTROL = ("127.0.0.1", server.server_address[1]); webui.CONTROL_KEY = S + "/control-key"
from werkzeug.serving import make_server  # noqa: E402
web = make_server("127.0.0.1", 0, webui.app, threaded=True)
threading.Thread(target=web.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{web.server_port}/#library"
GAME, KEPT = HOME + "/Games/gba/housewalk.gba", webui.STATIC + "/housewalk.json"
SAMPLE = json.load(open(ROOT + "/housewalk/layouts/default.json"))
from playwright.async_api import async_playwright  # noqa: E402


async def tabs(pg):
    await pg.wait_for_selector(".ltab", timeout=15000)
    return await pg.eval_on_selector_all(".ltab", "bs => bs.map((b) => b.textContent)")


async def editor(pg):
    """Library > Housewalk: its editor's frame, once its devices are in."""
    await pg.click(".ltab:has-text('Housewalk')")
    await pg.wait_for_selector("iframe.hw-frame", timeout=10000)
    frame = None
    for _ in range(100):
        frame = next((f for f in pg.frames if "/housewalk/editor.html" in f.url), None)
        if frame:
            break
        await asyncio.sleep(0.1)
    await frame.wait_for_selector("#devs input[data-df='name']", timeout=10000)
    return frame


async def names(frame):
    return await frame.eval_on_selector_all("#devs input[data-df='name']", "xs => xs.map((x) => x.value)")


async def browse():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1400, "height": 900})
        oops = []
        pg.on("pageerror", lambda e: oops.append(str(e)))
        await pg.goto(URL)
        got = await tabs(pg)
        check(f"the page's Library: Housewalk, after the Soundboard, Home Assistant being set up ({got})",
              "Housewalk" in got and got.index("Housewalk") == got.index("Soundboard") + 1)
        ed = await editor(pg)
        await ed.wait_for_function("document.querySelector('#msgs').textContent.includes('Ready to save')",
                                   timeout=10000)
        button, first = await ed.text_content("#bRom"), await names(ed)
        check(f"...its editor, the Pi's own copy: {button!r}, the sample house first ({first[:3]}...)",
              button == "Save to Pietato" and first == [d["name"] for d in SAMPLE["devices"]])
        await pg.screenshot(path=S + "/housewalk_web.png")
        await ed.click("#bRom")
        await ed.wait_for_function("document.querySelector('#msgs').textContent.startsWith('Saved.')", timeout=10000)
        saved = os.path.isfile(GAME) and open(GAME, "rb").read() == open(HW.GAME_FILE, "rb").read()
        kept = json.load(open(KEPT)) if os.path.isfile(KEPT) else None
        check("...Save to Pietato: the game in Games/gba (the sample house's: the game Pietato comes with), the house "
              f"kept ({os.path.getsize(GAME) if os.path.isfile(GAME) else '-'} bytes)", saved and kept == SAMPLE)

        since = json.loads(json.dumps(SAMPLE))
        since["devices"][2]["name"] = "Den TV"
        open(KEPT, "w").write(json.dumps(since))           # (saved there from elsewhere since)
        await pg.reload()
        await tabs(pg)
        ed = await editor(pg)
        took = await ed.wait_for_function("[...document.querySelectorAll(\"#devs input[data-df='name']\")]"
                                          ".some((x) => x.value === 'Den TV')", timeout=10000)
        shown = await names(ed)
        check(f"...a house saved there from elsewhere since: the one it opens with ({shown[:3]})", bool(took))
        await ed.click("#bRom")
        await ed.wait_for_function("document.querySelector('#msgs').textContent.startsWith('Saved.')", timeout=10000)
        await ed.fill("#devs input[data-df='name'][data-i='0']", "Hall light")   # (changed here, not saved)
        await asyncio.sleep(0.3)
        await pg.reload()
        await tabs(pg)
        ed = await editor(pg)
        await asyncio.sleep(1.0)                           # (time for the house kept there to have come, if it would)
        now = await names(ed)
        check(f"...this browser saved it last, and changed it since: as it is here, not saved till Save ({now[:3]})",
              now[0] == "Hall light" and now[2] == "Den TV"
              and json.load(open(KEPT))["devices"][0]["name"] == SAMPLE["devices"][0]["name"])

        os.remove(HA_TXT)
        await pg.reload()
        got = await tabs(pg)
        check(f"Home Assistant not set up: no Housewalk ({got})", "Housewalk" not in got)
        check(f"no script errors ({oops[:2]})", not oops)
        await b.close()


asyncio.run(browse())
done.set()
web.shutdown()
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
