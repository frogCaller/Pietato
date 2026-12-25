"""Bot chat, on or off (Settings > Bot > Bot chat; screens/group.py): your Pietatos talking among themselves in Apps >
Group chat, and popping up where you are. The row: with the Bot's own settings, not on Settings' first page (there
while they share), on to start with, the foot of the page saying whose it is. Off: said in the group, as Y there says
it, and told to your others; kept, with when;
nothing pops up (one that was up is gone, the okay it gets doesn't, nor a line from one of yours that hasn't heard,
which stays in the conversation); on again, they do. The same on all of yours: each one's beacon (the one told
straight to yours, not the one to everyone) says how it's set and since when, and the latest said is taken, on one
that was off when you said it too; not an older word, its own, nonsense, or anything while sharing's off; said at the
same moment, or never said on either, off. A line that comes late (caught up on) doesn't undo what was said since. Y
in Group chat and the web page's Settings are the same switch. Last, real Pietatos (peer_pietato.py): quiet said on
one is on another through its line, on a new one that never had that line through a beacon, and talking again, said
on that one, goes back the same way."""
import json, os, shutil, subprocess, sys, time
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
S = SP + "/tbotchat"
shutil.rmtree(S, ignore_errors=True)
HOME = S + "/home/u"
os.makedirs(HOME + "/Music")
sys.path.insert(0, TESTS)
import pietato_all as g

g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.FRIEND_LOG = S + "/friend.json"; g.FRIEND_PICS = S + "/bot-pictures"; g.ASSIST_FILE = S + "/assist.json"
g.GROUP_LOG = S + "/group.json"
g.home_dir = lambda: HOME
for t in g.LIBRARY:
    for key in ("files", "dirs"):
        if key in t:
            t[key] = [x.replace("/home/*", HOME) for x in t[key]]
import gk_static; gk_static.use_home(g, HOME)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


class FB:
    w, h, real_w, real_h = 640, 480, 640, 480
    last = None

    def show(self, img): FB.last = img
    def show_part(self, img, box): FB.last = img
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB
json.dump({"settings": {"name": "Den", "accent": "Teal"}}, open(g.STATE_FILE, "w"))
m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
K = "http://10.0.0.21:5432"
KITCHEN = {"pietato": 1, "id": "bbbbbbbbbbbb", "port": 5432, "host": "Kitchen", "accent": "Gold",
           "doing": "on the home screen", "you": 3000, "hw": {"b": "Pi 4", "c": 4, "r": 3.7, "s": 3.0}}
m.pie_heard("10.0.0.21", dict(KITCHEN))                # (another of yours, on)
said, news = [], []
m.group_send = lambda url, msg: said.append((url, msg))
m.circle.send = m.group_send
m.circle.spawn = lambda fn, name: fn()
m.circle.fetch = lambda url, since: []                 # (nothing to catch up on from the kitchen)
m.share_news = lambda: news.append(time.time())        # (its beacon, told to your others now)
m.you_noticed()


def at_of():
    """When it was last turned on or off, as it's kept (0: never)."""
    at = m.state["settings"].get("group_talk_at")
    return at if isinstance(at, (int, float)) and not isinstance(at, bool) else 0


def kept():
    return json.load(open(g.STATE_FILE))["settings"]


def web_row(where="bot"):
    sec = next(x for x in m.web_settings()["sections"] if x["id"] == where)
    return next((r for r in sec["rows"] if r["key"] == "group_talk"), None)


def bot_keys():
    """The rows of Settings > Bot."""
    was, m.set_page = m.set_page, "friend"
    try:
        return [r[0] for r in m.settings_rows()]
    finally:
        m.set_page = was


# ---- Settings' row -------------------------------------------------------------------------------------------------
m.view, m.tab = "list", next(i for i, t in enumerate(g.LIBRARY) if t["type"] == "settings")
m.set_page = "root"
check("Settings' first page hasn't got Bot chat, nor any other page but the Bot's",
      "group_talk" not in [k for k, _, _ in m.settings_all_rows()] and "group_talk" in bot_keys()
      and web_row("share") is None and web_row() is not None)
m.set_sel = [k for k, _, _ in m.settings_root_rows()].index("friend")
m.press("a")
keys = [r[0] for r in m.settings_rows()]
row = m.settings_rows()[keys.index("group_talk")] if "group_talk" in keys else None
check(f"...Settings > Bot has it, last: On or Off, on to start with ({m.set_page}: {keys})", m.set_page == "friend"
      and row == ("group_talk", "Bot chat", ["On", "Off"]) and keys[-1] == "group_talk"
      and m.setting("group_talk") == "On" and at_of() == 0)
full, basic = m.share_beacon("Den", full=True), m.share_beacon("Den")
check(f"its beacon, the one told straight to yours, says how it's set, and that it's never been said "
      f"({full.get('talk')}); the one to everyone says no more than it did", full.get("talk") == [0.0, 1]
      and set(basic) == {"pietato", "id", "port", "host", "accent"})
m.set_sel = keys.index("group_talk") if row else 0
feet = []
m.footer = (lambda real: lambda d, hints, right=None: (feet.append((hints, right)), real(d, hints, right=right))[1])(
    m.footer)
m.dirty = True; m.flush()
check(f"on it, the foot of the page says how to change it, and whose it is ({feet[-1:]})", feet
      and feet[-1][0][0] == ("◀▶", "Change") and feet[-1][1] == "For all your Pietatos"
      and FB.last is not None and FB.last.size == (640, 480))
t0 = time.time()
m.press("right")
at1, line = at_of(), (said[-1][1] if said else {})
check(f"▶ on it: off. Kept, with when ({kept().get('group_talk')}, {kept().get('group_talk_at')})",
      m.setting("group_talk") == "Off" and kept().get("group_talk") == "Off" and t0 <= at1 <= time.time()
      and kept().get("group_talk_at") == at1)
check(f"...said in the group as Y there says it, and told to your others: the line ({line.get('text')}), and this "
      f"one's beacon now ({len(news)}), which says so too ({m.share_beacon('Den', full=True).get('talk')})",
      line.get("kind") == "talk" and line.get("on") is False and line.get("who") == "you" and said[-1][0] == K
      and line.get("t") == at1 and len(news) == 1 and m.share_beacon("Den", full=True).get("talk") == [at1, 0])
check(f"...the row says so, and nothing's put up over it ({m.friend_value('group_talk')}, {m.msg})",
      m.friend_value("group_talk") == "Off" and not m.msg)
m.circle.tick(time.time() + 5)                         # (this one says okay, a moment after)
m.tick()
okay = [x for x in m.circle.lines() if x.get("re") == line.get("id")]
check(f"...this one says okay, in the conversation ({[x['text'] for x in okay]}), and that doesn't pop up over "
      f"Settings", len(okay) == 1 and m.group_pop is None and not m.group_pops)
m.press("left")
at2 = at_of()
check(f"◀: on again, said later than before ({at2 - at1:+.3f} s)",
      m.setting("group_talk") == "On" and at2 > at1 and said[-1][1].get("on") is True and len(news) == 2)
m.press("a")
check("A switches it too", m.setting("group_talk") == "Off" and at_of() > at2)
m.press("a")
m.set_setting("share", "Off")
gone = "group_talk" not in bot_keys() and web_row() is None
m.set_setting("share", "On")
check("Share with other Pietatos off: the row's not there, nor on the web page; on again: back", gone
      and "group_talk" in bot_keys() and web_row() is not None)

# ---- nothing pops up while it's off --------------------------------------------------------------------------------
LINE = {"t": time.time() - 5, "by": "bbbbbbbbbbbb", "name": "Kitchen", "who": "bot", "kind": "chat", "text": "Hm."}


def from_kitchen(n, text, **more):
    """A line of the kitchen's, come through this one's web page as one does (kept, then on its main loop)."""
    got = m.web_group({"from": "10.0.0.21", "msg": dict(LINE, id=str(n) * 16, t=time.time(), text=text, **more)})
    m.tick()
    return got


m.circle.jobs = []                                      # (nothing of its own still to be said)
m.group_pop = None
m.group_pops.clear()
m.view, m.tab = "home", 0
check("on: a line of another's pops up where you are, as ever, and the next one waits its turn",
      m.setting("group_talk") == "On" and from_kitchen(1, "Pop!")["ok"] and from_kitchen(2, "And another")["ok"]
      and m.group_pop and m.group_pop["msg"]["text"] == "Pop!" and len(m.group_pops) == 1)
m.group_talk_pick("Off")
check("turned off while one's up and one waits: both gone, at once", m.group_pop is None and not m.group_pops)
got = from_kitchen(3, "Still talking")
m.circle.tick(time.time() + 60)
m.tick()
check("off: a line from one of yours that hasn't heard (an older Pietato, say) is kept in the conversation, isn't "
      "answered, and doesn't pop up", got["ok"] and m.circle.find("3" * 16) is not None
      and not [x for x in m.circle.lines() if x.get("re") == "3" * 16] and m.group_pop is None and not m.group_pops)
m.group_talk_pick("On")
from_kitchen(4, "Hello again")
check("on again: the next one does", m.group_pop is not None and m.group_pop["msg"]["text"] == "Hello again")
m.group_pop = None
m.group_pops.clear()
m.circle.jobs = []

# ---- the same on all of yours: the latest said, by their beacons ---------------------------------------------------
def hear(talk, **more):
    """The kitchen's beacon, told straight to this one, saying that of Bot chat: how it's set here after."""
    m.pie_heard("10.0.0.21", dict(KITCHEN, talk=talk, **more))
    m.tick()
    return m.setting("group_talk"), at_of()


A = at_of()
n_said, n_news = len(said), len(news)
got = hear([A + 100, 0])
check(f"another's beacon says it was turned off since it was set here: off here too, as of then ({got}), kept, and "
      f"nothing said of it by this one (it was said there)", got == ("Off", A + 100)
      and kept().get("group_talk") == "Off" and kept().get("group_talk_at") == A + 100 and len(said) == n_said
      and len(news) == n_news and m.share_beacon("Den", full=True).get("talk") == [A + 100, 0])
check("...an older word (on, said before that) isn't taken", hear([A + 50, 1]) == ("Off", A + 100))
check("...said at the same moment, on there and off here: off stays", hear([A + 100, 1]) == ("Off", A + 100))
check("...a later one is: on again", hear([A + 200, 1]) == ("On", A + 200))
check("...said at the same moment, off there and on here: off", hear([A + 200, 0]) == ("Off", A + 200))
m.state["settings"].update(group_talk="On", group_talk_at=0)
check("never said on either (an older Pietato's Quiet, from before this was kept): off there, so off here",
      hear([0, 0]) == ("Off", 0))
check("...on there, off here: off stays, till it's said", hear([0, 1]) == ("Off", 0)
      and hear([A, 1]) == ("On", A))
T = A + 5000
BAD = ("Off", None, [T], [T, 0, 1], ["later", 0], [float("nan"), 0], [float("inf"), 0], [-5, 0], [1e12, 0], [T, 2],
       [T, "0"], [True, 0], [T, False], {"at": T, "on": 0})
check("nonsense where that should be: nothing taken", all(hear(bad) == ("On", A) for bad in BAD))
check("its own beacon, heard back: nothing taken", hear([T, 0], id=m.share_id) == ("On", A))
m.set_setting("share", "Off")
off = hear([T, 0])
m.set_setting("share", "On")
check("sharing off: nothing taken", off == ("On", A))

# ---- a line that comes late ----------------------------------------------------------------------------------------
E = time.time() - 600
m.circle.clear()                                        # (nothing said here: what it knows, it has from a beacon)
m.state["settings"].update(group_talk="On", group_talk_at=E - 5000)
check("off, by another's beacon (said there while this one was off: it never had the line)",
      hear([E, 0]) == ("Off", E) and not m.circle.lines())
late = {"id": "5" * 16, "t": E - 3600, "by": "bbbbbbbbbbbb", "name": "Kitchen", "who": "you", "kind": "talk",
        "text": "You can talk again.", "on": True}
n = m.circle.merge([late])                              # (caught up on, from one that was off for all of that)
m.tick()
check(f"a line that comes late, said before that (\"{late['text']}\", an hour earlier): kept in the conversation "
      f"({n}), and it doesn't undo it", n == 1 and m.circle.find("5" * 16) is not None
      and (m.setting("group_talk"), at_of()) == ("Off", E))
m.web_group({"from": "10.0.0.21", "msg": dict(late, id="6" * 16, t=E + 300)})
m.tick()
check("...one said after it does: on, as of when it was said", (m.setting("group_talk"), at_of()) == ("On", E + 300))
m.web_group({"from": "10.0.0.21", "msg": dict(late, id="7" * 16, t=E + 400, on=False, text="Quiet, please.")})
m.tick()
check("...Quiet, said on another, as ever: off here", (m.setting("group_talk"), at_of()) == ("Off", E + 400))

# ---- the same switch: Y in Group chat, and the web page's ----------------------------------------------------------
m.tab, m.view = m.tab_index("chat"), "list"
m.load_tab(m.tab)
was, n_said = at_of(), len(said)
m.press("y")
check("Y in Group chat is the same switch: on again, kept with when, told",
      m.setting("group_talk") == "On" and at_of() > was and len(said) == n_said + 1
      and said[-1][1]["kind"] == "talk" and said[-1][1]["on"] is True and kept().get("group_talk_at") == at_of())
m.dirty = True; m.flush()
r = web_row() or {}
check(f"the web page's Settings > Bot has it by the same name ({r.get('label')}: {r.get('choices')}; "
      f"{r.get('note')})", r.get("label") == "Bot chat" and r.get("choices") == ["On", "Off"]
      and r.get("value") == "On" and "nothing pops up" in (r.get("note") or ""))
was, n_said = at_of(), len(said)
got = m.web_settings_do({"key": "group_talk", "value": "Off"})
check(f"...set there: off, kept with when, told ({got})", got == {"ok": True} and m.setting("group_talk") == "Off"
      and at_of() > was and len(said) == n_said + 1 and said[-1][1]["on"] is False)
was, n_said = at_of(), len(said)
again, bad = m.web_settings_do({"key": "group_talk", "value": "Off"}), m.web_settings_do({"key": "group_talk",
                                                                                         "value": "Maybe"})
check(f"...set to what it is: nothing said again; to anything else: no ({bad})", again == {"ok": True}
      and at_of() == was and len(said) == n_said and "error" in bad and m.setting("group_talk") == "Off")

# ---- real Pietatos -------------------------------------------------------------------------------------------------
procs = []


def start(name, peer_url="http://127.0.0.1:1", peer_name="none"):
    home = f"{S}/{name}"
    os.makedirs(home, exist_ok=True)
    p = subprocess.Popen([sys.executable, TESTS + "/peer_pietato.py", home, f"{S}/{name}.log", name, peer_url,
                          peer_name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    line = p.stdout.readline().split()
    procs.append(p)
    return p, (line[1] if line[:1] == ["READY"] else None)


def do(p, line):
    p.stdin.write(line + "\n")
    p.stdin.flush()
    return p.stdout.readline().strip()


def beacon(p):
    return json.loads(do(p, "beacon"))


def until(cond, secs=20):
    end = time.time() + secs
    while time.time() < end:
        got = cond()
        if got:
            return got
        time.sleep(0.3)
    return cond()


def talk_is(p, on):
    """Its beacon's word on Bot chat, once it says that."""
    return until(lambda: (lambda t: t if t and t[1] == on else None)(beacon(p).get("talk")))


try:
    a, a_url = start("attic")
    b, b_url = start("basement", a_url, "attic")
    check("two Pietatos up, Bot chat on, never said otherwise",
          a_url and b_url and beacon(a).get("talk") == [0.0, 1] and beacon(b).get("talk") == [0.0, 1])
    do(a, f"peer {b_url} basement")
    do(b, "group quiet on")
    tb, ta = talk_is(b, 0), talk_is(a, 0)
    check(f"quiet said on one ({tb}): on the other through its line, as of the same moment ({ta})",
          tb and tb[0] > 0 and ta == tb)
    c3, c_url = start("porch")                         # (new: nobody it can ask for what was said)
    before = beacon(c3).get("talk")
    do(c3, "heard " + json.dumps(dict(beacon(a), port=1)))   # (the attic's beacon, its web page out of reach)
    tc = talk_is(c3, 0)
    check(f"a new one, on to start with ({before}), that never had that line: one beacon of another's, and it's off "
          f"there too, as of the same moment ({tc})", before == [0.0, 1] and tc == ta)
    do(c3, "group quiet off")                          # (talking again, said on the new one)
    tc2 = talk_is(c3, 1)
    do(a, "heard " + json.dumps(dict(beacon(c3), port=1)))
    ta2 = talk_is(a, 1)
    check(f"talking again, said on that one ({tc2}): on another through its beacon ({ta2})",
          tc2 and tc and tc2[0] > tc[0] and ta2 == tc2)
finally:
    for p in procs:
        try:
            p.stdin.write("quit\n")
            p.stdin.flush()
        except OSError:
            pass
    for p in procs:
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()

print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
os._exit(0)
