"""Your Pietatos' group chat (pitato/circle.py, screens/group.py, nearby.py's beacons, webui.py's /api/group): what
each is made of, sized up; three of them on a pretend clock, talking (remarks now and then, answers, not too many, not
at night), one going quiet (missed by one of them only, then you're asked whether it'll be back: No, a goodbye, and it
isn't listed; back, and it's welcomed), you saying something (answered), Quiet (on all of them; they still answer
you), where you are (a hello where you've come to), and one that was off catching up; a party's bouncer (the one in it
with a camera) saying so when someone comes in, now and then, and the others answering. Then media mode's part: the
page (the Bot's Group: ◀ and ▶ between it and Chat, and between Yes and No while they ask you something; opened by the
name it had in Apps too), its buttons, a line popping up where you are (not in a game; its card as wide as its words,
and the Bot's other cards), the beacon told straight to yours saying more than the one to everyone, a line from one
that isn't yours turned away, and its camera: someone moving, and at a party, someone come in after nobody had moved
for a while. Last, two real Pietatos (peer_pietato.py) saying lines to each other through their web pages, and a third
catching up."""
import importlib, io, json, os, random, shutil, subprocess, sys, time, urllib.error
import numpy as np
from paths import SP, TESTS  # noqa: E402  (this test's folder of work; tests)
S = SP + "/tgroup"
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
C = importlib.import_module("pitato.circle")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


# ---- what each is made of ------------------------------------------------------------------------------------------
BOARDS = ("Raspberry Pi Zero 2 W Rev 1.0", "Raspberry Pi 4 Model B Rev 1.4", "Raspberry Pi 5 Model B Rev 1.0",
          "Raspberry Pi 3 Model B Plus Rev 1.3", "Raspberry Pi Compute Module 4 Rev 1.0", "Raspberry Pi 400 Rev 1.0")
check("a Pi's board, short", [C.board_short(b) for b in BOARDS]
      == ["Pi Zero 2 W", "Pi 4", "Pi 5", "Pi 3B+", "Pi CM4", "Pi 400"])
check("...sized up: a Pi 5 over a Pi 4 over a Zero 2 W over a Zero; a handheld a bit over a Zero 2 W; a PC by its "
      "cores",
      C.board_power("Raspberry Pi 5 Model B") > C.board_power("Raspberry Pi 4 Model B") >
      C.board_power("Raspberry Pi Zero 2 W") > C.board_power("Raspberry Pi Zero W") and
      C.board_power("R36S", "handheld") == 1.2 and C.board_power("", "pc", 8, 3.0) == 21.6)
hw = C.hardware("Raspberry Pi 4 Model B Rev 1.4", "pi", (1920, 1080), "")
check(f"this one's, for the others ({hw})", hw["b"] == "Pi 4" and hw["s"] == 3.0 and hw["x"] == "1920x1080"
      and hw["c"] >= 1 and "k" not in hw)
gpi = C.hardware("Raspberry Pi Zero 2 W Rev 1.0", "pi", (640, 480), "GPi Case 2W")
check(f"...in words ({C.hw_words(gpi)})", C.hw_words(gpi).startswith("a Pi Zero 2 W in a GPi Case 2W (")
      and "a 640x480 screen" in C.hw_words(gpi))
check("another's, kept to what's expected", C.hw_clean({"b": "Pi 5\x00\n", "c": 4, "r": True, "s": float("inf"),
                                                         "x": "1920x1080; rm", "k": 7, "zz": 1})
      == {"b": "Pi 5", "c": 4}
      and C.hw_clean("nonsense") == {})

# ---- a line of it -----------------------------------------------------------------------------------------------
GOOD = {"id": "0123456789abcdef", "t": time.time() - 5, "by": "aaaaaaaaaaaa", "name": "Kitchen", "who": "bot",
        "kind": "chat", "text": "Hello  there\n", "accent": "Gold", "topic": "weather", "to": "Den"}
got = C.clean_msg(GOOD)
check(f"a line from another of yours, kept as it should be ({got})", got and got["text"] == "Hello there"
      and got["accent"] == "Gold" and got["topic"] == "weather" and got["to"] == "Den")
check("...a bad one isn't: no id, a time to come, no words, an answer that isn't Yes or No",
      all(C.clean_msg(dict(GOOD, **bad)) is None for bad in ({"id": "zz"}, {"t": time.time() + 3600}, {"text": "  "},
                                                             {"t": True}, {"kind": "answer", "choice": "Maybe"}))
      and C.clean_msg(["no"]) is None)
check("...its kind, accent and topic only if they're ones there are", C.clean_msg(dict(GOOD, kind="hack", accent="Neon",
                                                                                      topic="rm"))
      == {k: v for k, v in dict(got, kind="chat").items() if k not in ("accent", "topic")})
check("...one from a Pietato not updated yet, about a cookie or one of them cheating for it (topics there aren't any "
      "more): its words kept, as any line's",
      not {"cookie", "cheat"} & set(C.TOPICS) and not [k for k in C.LINES if k.startswith(("cookie", "cheat"))]
      and all(C.clean_msg(dict(GOOD, topic=old)) == {k: v for k, v in got.items() if k != "topic"}
              for old in ("cookie", "cheat")))


# ---- three of them, on a pretend clock -----------------------------------------------------------------------------
class Clock:
    t = time.mktime((2026, 11, 8, 12, 0, 0, 0, 0, -1))

    def time(self):
        return self.t

    def localtime(self, t=None):
        return time.localtime(self.t if t is None else t)


clock = Clock()
real_time = C.time
C.time = clock
PIES = []


class Pie:
    def __init__(self, name, board, n):
        self.name, self.url, self.id = name, f"http://10.0.0.{n}:5432", f"{n:02d}" + "a" * 10
        self.hw = C.hardware(board, "pi", (640, 480))
        self.on, self.doing, self.you, self.talk = True, "on the home screen", None, True
        self.seen, self.models, self.told = {}, False, []
        PIES.append(self)
        self.start()

    def start(self):
        c = self.circle = C.Circle(path=f"{S}/sim_{self.name}.json", rng=random.Random(len(self.name) * 7))
        c.clear()
        c.started = clock.t
        c.own = lambda: {"id": self.id, "name": self.name, "accent": "", "hw": self.hw, "doing": self.doing,
                         "you": self.you}
        c.members = lambda: [{"url": q.url, "name": q.name, "id": q.id, "seen": self.seen[q.url], "accent": "",
                              "doing": q.doing if q.on else "", "hw": q.hw, "you": q.you if q.on else None}
                             for q in PIES if q is not self and q.url in self.seen]
        c.send = lambda url, msg: self.peer(url).circle.receive(msg)
        c.fetch = lambda url, since: self.peer(url).circle.since(since)
        c.spawn = lambda fn, name: fn()
        c.talk = lambda: self.talk
        c.set_talk = lambda on, said: (self.told.append((on, said)), setattr(self, "talk", on))
        c.extra = lambda: {"weather": "52°F and cloudy", "person": "Sam", "hey": "Ahoy!", "ok": ("Aye!",)}

    def peer(self, url):
        q = next(q for q in PIES if q.url == url)
        if not q.on:
            raise OSError("not answering")
        return q

    def lines(self, since=0, **match):
        return [m for m in self.circle.lines() if m["t"] >= since and all(m.get(k) == v for k, v in match.items())]


def run(secs, step=2):
    end = clock.t + secs
    while clock.t < end:
        clock.t += step
        for p in PIES:
            if not p.on:
                continue
            for q in PIES:
                if q is not p and q.on and int(clock.t) % 20 < step:
                    p.seen[q.url] = clock.t
            p.circle.tick()


den = Pie("Den", "Raspberry Pi Zero 2 W Rev 1.0", 11)
kitchen = Pie("Kitchen", "Raspberry Pi 4 Model B Rev 1.4", 12)
bedroom = Pie("Bedroom", "Raspberry Pi Zero 2 W Rev 1.0", 13)
run(600)
t0 = clock.t
run(4 * 3600)
said = den.lines(t0)
check(f"four hours together: they talk now and then ({len(said)} lines)", 6 <= len(said) <= 80)
check("...the same on each of them", [m["id"] for m in den.circle.lines()] == [m["id"] for m in kitchen.circle.lines()]
      == [m["id"] for m in bedroom.circle.lines()])
remarks = [m for m in said if m.get("topic")]
check(f"...remarks of their own about the weather, what another's doing, who's bigger "
      f"({sorted({m['topic'] for m in remarks})})",
      len(remarks) >= 3 and len({m["topic"] for m in remarks}) >= 2)
answers = [m for m in said if m.get("re")]
check(f"...and answers to them ({len(answers)}), at most two to a line, none answering itself",
      answers and all(sum(1 for x in said if x.get("re") == m["id"]) <= 2 for m in said)
      and all(m["name"] != den.circle.find(m["re"])["name"] for m in answers))
check("...no more than ten an hour from one", all(sum(1 for m in p.lines(t0) if clock.t - 3600 <= m["t"]) <= 10
                                                  for p in PIES))
check("...in words with nothing left out ({...} filled in)", all("{" not in m["text"] and m["text"] for m in said))
for m in said[:12]:
    print(f"       {m['name']}: {m['text']}")

# ---- one goes quiet -------------------------------------------------------------------------------------------
t0 = clock.t
kitchen.on = False
run(400)
quiet = den.lines(t0, kind="quiet")
asks = den.lines(t0, kind="ask")
lead = min(den.id, bedroom.id)
check(f"one goes quiet: the others wonder where it went, one of them only ({[m['text'] for m in quiet]})",
      len(quiet) == 1 and quiet[0]["about"] == "Kitchen" and quiet[0]["by"] == lead)
check(f"...then you're asked, by name, whether it'll be back ({[m['text'] for m in asks]})",
      len(asks) == 1 and asks[0]["text"] == "Will Kitchen come back?" and asks[0]["by"] == lead)
ask = bedroom.circle.open_ask()
check("...on each of them: the question you haven't answered", ask and den.circle.open_ask()["id"] == ask["id"])
t0 = clock.t
bedroom.circle.answer(ask, "No")
run(60)
bye = den.lines(t0, kind="bye")
check(f"No (on another): a goodbye, from the one you answered on ({[m['text'] for m in bye]})",
      len(bye) == 1 and bye[0]["name"] == "Bedroom" and den.lines(t0, kind="answer")[0]["choice"] == "No")
check("...not asked again, and it isn't listed", den.circle.open_ask() is None and bedroom.circle.open_ask() is None
      and [r["name"] for r in den.circle.roster()] == ["Den", "Bedroom"])
run(2 * 3600)
check("...nor missed again while it's gone", not den.lines(t0, kind="quiet") and not den.lines(t0, kind="ask"))
t0 = clock.t
kitchen.on = True
kitchen.start()
kitchen.seen = {}
run(300)
check(f"back after all: welcomed, and listed again ({[m['text'] for m in den.lines(t0, kind='back')]})",
      den.lines(t0, kind="back", about="Kitchen") and "Kitchen" in [r["name"] for r in den.circle.roster()])
check(f"...and it caught up on what it missed while it was off ({len(kitchen.circle.lines())} lines)",
      ask["id"] in [m["id"] for m in kitchen.circle.lines()])
check("...without answering any of it now", not [m for m in kitchen.lines(t0) if m["by"] == kitchen.id
                                                 and m.get("re") and den.circle.find(m["re"])["t"] < t0])

# ---- you -----------------------------------------------------------------------------------------------------------
t0 = clock.t
den.you = clock.t
mine = den.circle.you_said("Hi everyone!")
run(10)
reply = [m for m in den.lines(t0) if m.get("re") == mine["id"] and m["by"] == den.id]
check(f"you say hi: the one you're at says hi back at once ({[m['text'] for m in reply]})",
      len(reply) == 1 and mine["who"] == "you" and kitchen.circle.find(mine["id"]))
check("...the others have it too", bedroom.circle.find(mine["id"]) is not None)
check("...where you are: at it", den.circle.where_you_are() == ("Den", "") and den.circle.you_here()
      and kitchen.circle.where_you_are() == ("Den", den.url) and not kitchen.circle.you_here())
t0 = clock.t
moved = 0
for _ in range(6):                                     # (now and then: you go to another, and come back)
    bedroom.you = clock.t + 1
    run(200)
    den.you = clock.t + 1
    run(200)
    moved = len(den.lines(t0, kind="moved")) + len(bedroom.lines(t0, kind="moved"))
    if moved:
        break
hello = den.lines(t0, kind="moved")
check(f"you go from one to another: the one you've come to says hello ({[m['text'] for m in hello]})",
      moved and all(m["by"] == (den.id if m["name"] == "Den" else bedroom.id) for m in hello))

# ---- quiet --------------------------------------------------------------------------------------------------------
t0 = clock.t
hush = den.circle.set_quiet(True)
run(4)
check("Quiet, said on one: all of them quiet", [p.talk for p in PIES] == [False] * 3)
check(f"...each told when it was said, too (for one that's heard a later word since: screens/group.py) "
      f"({[p.told[-1:] for p in PIES]})", [p.told[-1:] for p in PIES] == [[(False, hush["t"])]] * 3)
check(f"...the one you said it on says okay ({[m['text'] for m in den.lines(t0, by=den.id)]})",
      len(den.lines(t0, by=den.id, kind="chat")) == 1)
run(3 * 3600)
check("...and none of them says anything of its own for hours", len(den.lines(t0)) == 2)
t1 = clock.t
mine = kitchen.circle.you_said("Anyone there?")
run(10)
check("...they still answer you", [m for m in den.lines(t1) if m.get("re") == mine["id"]])
t0 = clock.t
bedroom.circle.set_quiet(False)
run(4)
check("Talk again (on another): all of them talk", [p.talk for p in PIES] == [True] * 3)
run(3 * 3600)
check("...and they do", any(m.get("topic") for m in den.lines(t0)))

# ---- at night -----------------------------------------------------------------------------------------------------
day = time.localtime(clock.t)
clock.t = time.mktime((day.tm_year, day.tm_mon, day.tm_mday + 1, 0, 0, 0, 0, 0, -1))
for p in PIES:
    p.seen = {q.url: clock.t for q in PIES if q is not p}
t0 = clock.t
run(6 * 3600)
check("at night they don't talk of their own accord", not [m for m in den.lines(t0) if m.get("topic")])

# ---- a party's bouncer: the one in it with a camera --------------------------------------------------------------
t0 = clock.t
models = []
for p in PIES:                                         # (each with a Bot's model, as it might have: noted if asked)
    p.circle.words = lambda how, ctx, p=p: (models.append((p.name, how)), "A model's words.")[1]
kitchen.doing = "minding the door at the party"
kitchen.circle.bouncer()                               # (its camera saw someone come in: screens/group.py's eyes_saw)
run(10)
door = kitchen.lines(t0, topic="bouncer")
check(f"a party's bouncer, someone come in where its camera looks: it says what one at a door would "
      f"({[m['text'] for m in door]}), at night too (a party's when it is), and the others have it", len(door) == 1
      and door[0]["by"] == kitchen.id and door[0]["kind"] == "chat" and door[0]["text"] in C.LINES["bouncer"]
      and den.circle.find(door[0]["id"]) is not None and den.circle.find(door[0]["id"])["topic"] == "bouncer")
run(60)
if not [m for m in den.lines(t0) if m.get("re") == door[0]["id"]]:
    den.circle.schedule(1, "reply", {"re": door[0]["id"]})   # (none felt like answering, this time: one's due to)
    run(10)
answers = [m for m in den.lines(t0) if m.get("re") == door[0]["id"]]
theirs = {t.format(speaker="Kitchen") for t in C.LINES["bouncer_re"]}
check(f"...and may answer, as a party would ({[m['text'] for m in answers]}: of {len(theirs)} such lines)",
      1 <= len(answers) <= 2 and all(m["text"] in theirs and m["by"] != kitchen.id for m in answers)
      and C.reply_pool({"target_kind": "chat", "target_topic": "bouncer"}) == "bouncer_re"
      and C.builtin_line("reply", {"target_kind": "chat", "target_topic": "bouncer", "speaker": "Kitchen"},
                         random.Random(4)) in theirs)
kitchen.circle.bouncer()
den.circle.bouncer()                                   # (another with a camera, at the same party)
run(120)
check("...the door spoken for: not said again for a while, by it or by another of them",
      len(den.lines(t0, topic="bouncer")) == 1 and C.BOUNCER_GAP >= 120)
run(C.BOUNCER_GAP)
t1 = clock.t
den.circle.bouncer()
run(10)
again = den.lines(t1, topic="bouncer")
check(f"...later, someone else, where another's camera looks: that one says so ({[m['text'] for m in again]})",
      len(again) == 1 and again[0]["by"] == den.id and kitchen.circle.find(again[0]["id"]) is not None)
run(C.BOUNCER_GAP)
t1 = clock.t
for p in PIES:
    p.talk = False
kitchen.circle.bouncer()
run(30)
hushed = len(den.lines(t1, topic="bouncer"))
for p in PIES:
    p.talk = True
check("...Quiet: it keeps it to itself", hushed == 0)
check(f"...and none of it asked of a Bot's model: its words about the door, and the answers to them, are their own "
      f"({models})", models == [])
for p in PIES:
    p.circle.words = lambda how, ctx, c=p.circle: C.builtin_line(how, ctx, c.rng)
kitchen.doing = "on the home screen"
check("...its topic's one a line may have (kept, come from another)",
      C.clean_msg(dict(GOOD, t=clock.t - 5, topic="bouncer"))["topic"] == "bouncer")

# ---- sizing each other up -------------------------------------------------------------------------------------
small = {"members": [], "my_power": 1.0, "weather": "", "doing": ""}
c = den.circle
pick = None
for _ in range(40):
    out = c.remark_topic(dict(small), [{"name": "Kitchen", "hw": kitchen.hw, "doing": ""},
                                       {"name": "Bedroom", "hw": bedroom.hw, "doing": ""}])
    if out.get("topic") == "team":
        pick = out
        break
check(f"two small ones against a Pi 4: one asks the other to team up ({pick})",
      pick and pick["ally"] == "Bedroom" and pick["other"] == "Kitchen" and pick["to"] == "Bedroom")
line = C.builtin_line("remark", dict(pick, own="Den", my_power=1.0, their_power=3.0), random.Random(1))
check(f"...in words ({line})", "Bedroom" in line or "Kitchen" in line)
big = C.builtin_line("reply", {"target_kind": "chat", "target_topic": "team", "me_about": True, "speaker": "Den",
                               "my_power": 3.0}, random.Random(2))
check(f"...and the big one answers ({big})", big in C.LINES["team_them"])
check("a jab at this one: it answers back, not as an onlooker",
      C.reply_pool({"target_kind": "chat", "target_topic": "tease", "me_named": True}) == "tease_me"
      and C.reply_pool({"target_kind": "chat", "target_topic": "tease"}) == "look_on")
check("what you said, roughly, picks its words", [C.you_pool(x) for x in ("hi all", "good night!", "thanks so much",
                                                                          "how are you all?", "what's 2+2?", "ok")]
      == ["you_hi", "you_bye", "you_thanks", "you_how", "you_ask", "you"])

# ---- with a model ---------------------------------------------------------------------------------------------------
asked = []
text = C.model_words("remark", dict(pick, own="Den", my_hw=den.hw, members=[
    {"name": "Den", "self": True, "on": True, "hw": den.hw, "doing": "on the home screen"},
    {"name": "Kitchen", "on": True, "hw": kitchen.hw, "doing": "playing Tetris", "you_here": True},
    {"name": "Bedroom", "on": False, "hw": bedroom.hw}], person="Sam", voice="You talk like a pirate."),
    lambda system, prompt: asked.append((system, prompt)) or '"Den: Ahoy, Bedroom! Team up?"')
check(f"a model's words, tidied: no name in front, no quotes ({text})", text == "Ahoy, Bedroom! Team up?")
system, prompt = asked[0]
check("...it's told who it is, what it's made of, who else is there (gone quiet too) and how it talks",
      "You are Den" in system and "Pi Zero 2 W" in system and "Kitchen, a Pi 4" in system and "(gone quiet)" in system
      and "Sam" in system and "pirate" in system and "Never mean" in system)
check("...and what's going on, and what to say", "Kitchen: playing Tetris (Sam is with it)" in prompt
      and "team up against Kitchen" in prompt)
C.time = real_time

# ---- media mode's part ---------------------------------------------------------------------------------------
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
APPS = next(t for t in g.LIBRARY if t["name"] == "Apps")["children"]
check(f"it's one of the Bot's pages, not one of Apps' ({APPS[:4]})", "Group chat" not in APPS
      and not [t for t in g.LIBRARY if t["name"] == "Group chat"] and g.BOT_MODES == ("chat", "group"))
now = time.time()
K = "http://10.0.0.21:5432"
m.pie.hear("10.0.0.21", {"pietato": 1, "id": "bbbbbbbbbbbb", "port": 5432, "host": "Kitchen", "accent": "Gold",
                         "doing": "playing Tetris", "you": 30, "hw": {"b": "Pi 4", "c": 4, "r": 3.7, "s": 3.0}})
h = m.pie.heard[K]
check(f"a beacon told straight to this one: what it's doing, what it's made of, when you were there ({h})",
      h["doing"] == "playing Tetris" and h["hw"]["b"] == "Pi 4" and abs(h["you"] - (now - 30)) < 5
      and h["id"] == "b" * 12)
m.pie.hear("10.0.0.21", {"pietato": 1, "id": "bbbbbbbbbbbb", "port": 5432, "host": "Kitchen", "accent": "Gold"})
check("...the one to everyone doesn't say: what was heard is kept", m.pie.heard[K]["doing"] == "playing Tetris"
      and m.pie.heard[K]["hw"]["b"] == "Pi 4")
m.pie.hear("10.0.0.21", {"pietato": 1, "id": "bbbbbbbbbbbb", "port": 5432, "host": "Kitchen", "accent": "Gold",
                         "doing": "playing Tetris", "you": 30, "hw": {"b": "Pi 4", "c": 4, "r": 3.7, "s": 3.0},
                         "cookie": {"id": "cccccccccccccccc", "n": 4, "name": "Kitchen", "t": now - 60}})
check("...one from a Pietato not updated yet, saying who got the last cookie: heard as ever, nothing kept of that",
      "cookie" not in m.pie.heard[K] and m.pie.heard[K]["doing"] == "playing Tetris"
      and "cookie" not in m.pie.peers_kept[K])
check("...kept on disk with the rest (its colour and what it is too)", m.pie.peers_kept[K]["hw"]["b"] == "Pi 4")
members = m.group_members()
check(f"the group's members, from the beacons ({members})", len(members) == 1 and members[0]["name"] == "Kitchen"
      and members[0]["id"] == "b" * 12)
basic, full = m.share_beacon("Den"), m.share_beacon("Den", full=True)
check(f"this one's beacon to everyone says no more than it did ({basic})",
      set(basic) == {"pietato", "id", "port", "host", "accent"})
m.you_noticed()
full = m.share_beacon("Den", full=True)
check(f"...straight to yours: what it's doing and what it's made of, and that you're here ({full})",
      full["doing"] and full["hw"]["c"] >= 1 and full["you"] == 0 and "cookie" not in full)
BOT = m.tab_index("friend")
m.open_app(BOT)
check(f"the Bot: its Chat page first ({m.group_doing()})", m.on_friend_page() and not m.on_group_page()
      and m.group_doing() == "chatting with its Bot")
m.press("right")
m.dirty = True; m.flush()
check(f"...right: Group ({m.where_text()}). The page: drawn", m.on_group_page() and not m.on_friend_page()
      and not m.on_face_page() and m.where_text() == "Bot › Group"
      and FB.last is not None and FB.last.size == (640, 480))
m.press("right")
check("...right again: still there (it's the last); left: Chat; and back", m.on_group_page()
      and (m.press("left"), m.on_friend_page())[1] and (m.press("right"), m.on_group_page())[1])
m.press("start")
sets = m.on_bot_settings() and m.set_page == "friend" and "group_talk" in [r[0] for r in m.settings_rows()]
m.press("b")
check("START: the Bot's settings (Bot chat's among them), and B back to Group", sets and m.on_group_page())
m.press("b")
ways = [("home, and the Bot opened", lambda: m.open_app(BOT))] + [
    (f"\"{name}\"", fn) for name, fn in (("open group chat", lambda: m.assist_heard("open group chat")),
                                        ("a code kept from when it was in Apps",
                                         lambda: m.konami_do("open:Group chat")),
                                        ("the web page's word for it",
                                         lambda: m.web_command({"cmd": "open", "app": "Group chat"})))]
got = []
for what, fn in ways:
    fn()
    got.append((what, m.on_group_page(), g.LIBRARY[m.tab]["name"]))
    m.go_home()
    if len(got) > 1:                                   # (each from the other page)
        m.set_setting("bot_mode", "chat")
check(f"B goes home, and it's opened again as it was left; and by its name, from wherever it could be before ({got})",
      m.view == "home" and all(ok and name == "Bot" for _, ok, name in got))
m.bot_open("group")
check("...where you are, and what each is doing", [(r["name"], r["you_here"]) for r in m.circle.roster()]
      == [("Den", True), ("Kitchen", False)] and m.group_doing() == "in the group chat")
said = []
m.group_send = lambda url, msg: said.append((url, msg))
m.circle.send = m.group_send
m.circle.spawn = lambda fn, name: fn()
m.press("a")
check("A: a box to say something in", m.view == "keys")
m.kb["text"] = "Hello all"
m.close_keyboard(True)
check(f"...said, and told to the others ({said})", said and said[0][0] == K and said[0][1]["text"] == "Hello all"
      and said[0][1]["who"] == "you")
m.press("y")
m.tick()
check("Y: quiet, on all of them (told to them)", m.setting("group_talk") == "Off" and said[-1][1]["kind"] == "talk"
      and said[-1][1]["on"] is False)
m.press("y")
m.tick()
check("...Y again: they talk again", m.setting("group_talk") == "On" and said[-1][1]["on"] is True)
check(f"a line from one of yours, kept ({m.web_group({'from': '10.0.0.21', 'msg': dict(GOOD, id='1' * 16)})})",
      m.circle.find("1" * 16) is not None)
check("...from one that isn't, turned away",
      not m.web_group({"from": "10.0.0.99", "msg": dict(GOOD, id="2" * 16)})["ok"]
      and m.circle.find("2" * 16) is None and not m.web_group_since(0, "10.0.0.99")["ok"])
got = m.web_group_since(now - 60, "10.0.0.21")
check("what's been said, for one of yours that was off", got["ok"] and "1" * 16 in [x["id"] for x in got["msgs"]])
m.web_group({"from": "10.0.0.21", "msg": dict(GOOD, id="6" * 16, t=time.time(), kind="ask", about="Attic",
                                              text="Is Attic coming back?")})
m.tick()
ways = [m.group_choice]
for name in ("right", "right", "left"):
    m.press(name)
    ways.append((m.group_choice, m.on_group_page()))
m.press("left")
check(f"asked something: ◀ and ▶ go from Yes to No and back ({ways}); ◀ on Yes, the page before it",
      m.circle.open_ask() is not None and ways == [0, (1, True), (1, True), (0, True)] and m.on_friend_page())
m.press("right")
m.press("right")
m.press("a")
check(f"...No, and A: answered ({said[-1][1].get('choice')})", m.on_group_page() and said[-1][1]["kind"] == "answer"
      and said[-1][1].get("choice") == "No" and m.circle.open_ask() is None)
m.view, m.tab = "home", 0
m.group_heard(dict(GOOD, id="3" * 16, text="Pop!"))
check("a line come while you're here, on the home screen: it pops up",
      m.group_pop and m.group_pop["msg"]["text"] == "Pop!")
m.dirty = True; m.flush()
m.group_pop["until"] = 0
m.group_tick(time.monotonic())
check("...for a while", m.group_pop is None)


def card(text, name="Den", **more):
    """A line popped up over the home screen: its card's edges (left, top, right, bottom), from what of the screen it
    changes; and the lines its words are on."""
    m.msg, m.dirty = None, True
    m.flush()
    was = np.asarray(FB.last.convert("RGB")).astype(int)
    m.group_pop = {"msg": dict(GOOD, id="c" * 16, text=text, name=name, **more), "until": time.monotonic() + 60}
    m.dirty = True; m.flush()
    ys, xs = np.nonzero(np.abs(np.asarray(FB.last.convert("RGB")).astype(int) - was).sum(axis=-1)[280:])
    m.group_pop = None
    return (int(xs.min()), int(ys.min()) + 280, int(xs.max()), int(ys.max()) + 280), m.card_laid[1][0]


one, lines = card("is talking")
check(f"its card's only as wide as its words, on the left ({one}, of 640)", one[0] == 12 and 100 < one[2] < 160
      and one[3] - one[1] < 64 and lines == ["is talking"])
two, lines = card("Can somebody bring the big scissors up from the garage when you come?")
check(f"...a longer line: on two, as narrow as two can be ({two}; {lines})", 200 < two[2] < 360 and len(lines) == 2
      and two[1] == one[1] - 21 and two[3] == one[3]
      and " ".join(lines) == "Can somebody bring the big scissors up from the garage when you come?")
words = " ".join(["It's dry till about four, then there's rain on and off all evening."] * 3)
three, lines = card(words)
check(f"...a lot to say: three lines, across the page if it takes that ({three})", 440 < three[2] <= 628
      and len(lines) == 3 and " ".join(lines) == words)
more, lines = card(words * 3)
check(f"...more than fits in that: cut short, as wide as the page has room for ({more}; {lines[-1][-12:]!r})",
      600 < more[2] <= 628 and more[1] == three[1] and len(lines) == 3 and lines[-1].endswith("…"))
named, lines = card("Hi", name="The one in the garage", to="to everyone")
check(f"...a name longer than what it says: all of the name, and who it's to ({named})", 300 < named[2] < 380)


def drawn_on(draw):
    """How wide the card is that something draws on an empty page (from its left edge to its right)."""
    img, d = m.canvas((9, 200, 9))
    draw(d)
    xs = np.nonzero((np.asarray(img.convert("RGB")).astype(int) != (9, 200, 9)).any(axis=(0, 2)))[0]
    return int(xs.min()), int(xs.max())


was_said, m.bored_said = m.bored_said, lambda: "What a sight."
bored = drawn_on(m.bored_bubble)
m.bored_said = was_said
looking = drawn_on(lambda d: m.camera_told(d, {"busy": True, "text": "", "note": "", "error": False}, 400))
sees = drawn_on(lambda d: m.camera_told(d, {"busy": False, "text": "A cat.", "note": "What's on the table?",
                                            "error": False}, 400))
check(f"...so is the Bot's, bored ({bored}), and what it says of a camera's picture: while it looks ({looking}), and "
      f"what it sees, with what it was asked under it ({sees})", all(x[0] == 12 and x[1] < 270 for x in
                                                                    (bored, looking, sees)) and sees[1] > looking[1])
m.game = type("Run", (), {"ended": False, "game": {"title": "Tetris"}})()
m.group_heard(dict(GOOD, id="4" * 16, text="Not now"))
check("...not over a game", m.group_pop is None and m.group_doing() == "playing Tetris")
m.game = None
m.you_at = time.time() - 3600
m.group_heard(dict(GOOD, id="5" * 16, text="Nobody here"))
check("...nor where you aren't", m.group_pop is None)

# its camera, looking for someone moving
GS = importlib.import_module("pitato.screens.group")
from PIL import Image as PImage, ImageDraw as PDraw  # noqa: E402


def jpeg(boxes=(), noise=0):
    im = PImage.new("RGB", (640, 480), (40, 44, 48))
    d = PDraw.Draw(im)
    for b in boxes:
        d.rectangle(b, fill=(220, 200, 180))
    if noise:
        im = PImage.blend(im, PImage.effect_noise((640, 480), 40).convert("RGB"), noise)
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    return buf.getvalue()


empty, empty2, grainy = GS.eyes_small(jpeg()), GS.eyes_small(jpeg()), GS.eyes_small(jpeg(noise=0.08))
someone = GS.eyes_small(jpeg([(220, 80, 380, 470)]))
check("its camera: nothing moving (a grainy picture too), nothing noticed; someone come in, noticed",
      not GS.eyes_moved(empty, empty2) and not GS.eyes_moved(empty, grainy) and GS.eyes_moved(empty, someone)
      and GS.eyes_small(b"not a picture") is None)

# a party's bouncer: the one in it whose own camera's looking. Someone moving after nobody had for a while: come in
doors = []
real_bouncer = m.circle.bouncer
m.circle.bouncer = lambda: doors.append(1)
m.you_at = time.time() - 3600
m.eyes_looking, m.party = True, None
m.eyes_saw(False, 100.0)
m.eyes_saw(True, 101.0 + GS.BOUNCER_AWAY)
check("its camera, someone moving after nobody had for a while: you're noticed here, as ever; with no party on, "
      f"that's all ({m.group_doing()})", time.time() - m.you_at < 5 and not doors and not m.bouncer_on()
      and m.group_doing() == "on the home screen")
m.party = {"lead": False}                              # (in a party: another's)
m.eyes_saw(False, 200.0)
m.eyes_saw(False, 204.0)
m.eyes_saw(True, 195.0 + GS.BOUNCER_AWAY)
check(f"in a party, its camera looking: it's the party's bouncer, and says so of itself to the others "
      f"({m.group_doing()!r}); someone moving again before long: nobody new", m.bouncer_on()
      and m.group_doing() == "minding the door at the party" and not doors)
m.eyes_saw(False, 300.0)
m.eyes_saw(False, 296.0 + GS.BOUNCER_AWAY)
m.eyes_saw(True, 300.0 + GS.BOUNCER_AWAY)
m.eyes_saw(True, 304.0 + GS.BOUNCER_AWAY)              # (still moving: the same one)
check(f"...nobody for {GS.BOUNCER_AWAY} seconds, then someone: someone's come in, said once ({len(doors)})",
      len(doors) == 1)
m.eyes_looking = False
m.eyes_saw(False, 400.0)
m.eyes_saw(True, 401.0 + GS.BOUNCER_AWAY)
check("...its camera not looking (taken out, or Group chat's camera off): not the bouncer, and nothing said",
      not m.bouncer_on() and len(doors) == 1 and m.group_doing() == "on the home screen")
m.circle.bouncer = real_bouncer
m.eyes_looking = True
m.eyes_saw(False, 500.0)
m.eyes_saw(True, 500.0 + GS.BOUNCER_AWAY)              # (the group's own, this time)
m.party = None
n_said = len(said)
hows = []
real_words = m.circle.words
m.circle.words = lambda how, ctx: (hows.append(how), real_words(how, ctx))[1]   # (its Bot's, were there one)
for _ in range(12):                                    # (a line a look: what else was due is said first)
    m.circle.tick(time.time() + 5)
    if any(x.get("topic") == "bouncer" for x in m.circle.lines()):
        break
m.tick()
door = [x for x in m.circle.lines() if x.get("topic") == "bouncer"]
told = [x[1] for x in said[n_said:] if x[1].get("topic") == "bouncer"]
popped = [p["msg"]["id"] for p in [m.group_pop] if p] + [msg["id"] for _, msg in m.group_pops]
check(f"...in the group chat, in words of its own, its Bot's never asked for them ({[x['text'] for x in door]}; "
      f"asked meanwhile: {hows}), told to the others, and popped up here, where it saw them", len(door) == 1
      and door[0]["text"] in C.LINES["bouncer"] and "bouncer" not in hows
      and door[0]["name"] == "Den" and [x["id"] for x in told] == [door[0]["id"]] and door[0]["id"] in popped)
m.circle.words = real_words
m.group_pop = None
m.group_pops.clear()

# one of yours that hasn't the group chat yet (an older Pietato): not asked again for a while
calls = []


def older(url, body, timeout=0):
    calls.append(url)
    raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)


GS.post_json = older
type(m).group_send(m, "http://10.0.0.30:5432", dict(GOOD))
type(m).group_send(m, "http://10.0.0.30:5432", dict(GOOD))
check(f"one of yours without the group chat (not updated yet): asked once, then left a while ({calls})",
      calls == ["http://10.0.0.30:5432/api/group"] and type(m).group_fetch(m, "http://10.0.0.30:5432", 0) == [])

# ---- two real Pietatos, and a third ----------------------------------------------------------------------------------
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


def log_of(p):
    return json.loads(do(p, "group log"))


def until(cond, secs=20):
    end = time.time() + secs
    while time.time() < end:
        got = cond()
        if got:
            return got
        time.sleep(0.3)
    return cond()


try:
    a, a_url = start("attic")
    b, b_url = start("basement", a_url, "attic")
    check("two Pietatos up", a_url and b_url)
    do(a, f"peer {b_url} basement")
    do(a, "group say Hello from the attic")
    got = until(lambda: [x for x in log_of(b) if x["text"] == "Hello from the attic"])
    check(f"a line said on one: on the other, through its web page ({got[:1]})", got and got[0]["who"] == "you"
          and got[0]["name"] == "attic")
    reply = until(lambda: [x for x in log_of(b) if x.get("re") == got[0]["id"] and x["name"] == "attic"])
    check(f"...and the one you said it on answers, there too ({[x['text'] for x in reply]})", reply)
    c3, c_url = start("closet", a_url, "attic")
    mine = {x["id"] for x in log_of(a)}
    caught = until(lambda: mine <= {x["id"] for x in log_of(c3)}, 25)
    check("one that was off catches up from another as it comes on", caught)
    do(b, "group quiet on")
    check("Quiet on one: on the others too", until(lambda: any(x["kind"] == "talk" for x in log_of(a))))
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
