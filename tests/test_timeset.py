"""Apps > Clock > START > Set the time (pitato/timeset.py, screens/timeset.py). First what it does to a machine, each
part on files and clocks of this test's own: the internet's time asked of a clock that answers (one here), and of ones
that answer wrongly or not at all; where keeps which time, from the machine's own list of time zones; the time some
place keeps nearest the one you set; a machine's time zone set (its link, and its name beside it), and its clock.
Then media mode, with stand-ins that only note what would be done: its row on START's card, its card (the parts,
moved between and changed), and A: with the internet's time to be had, the places that keep the time you set and the
one you pick made the time zone (the clock put right too, if it was out); with nothing keeping the clock, the clock
put to what you set; A before the internet's answered; and a machine whose time zone can't be changed. No test
changes this machine's own clock or time zone, here or anywhere: pietato_all sees to that, and it's checked."""
import calendar, os, shutil, socket, struct, sys, threading, time, types
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS); sys.path.insert(0, ROOT)
import pitato.timeset as T                     # (first: its own doings, before the tests' stand-ins go in their place)
REAL = {n: getattr(T, n) for n in ("set_zone", "set_clock", "keep_clock", "internet_offset", "use_zone", "clock_kept")}
import pietato_all as g
ST = sys.modules["pitato.screens.timeset"]

S = SP + "/t_timeset"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S + "/home/u")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond)); print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, sec=5):
    t = time.monotonic()
    while not cond() and time.monotonic() - t < sec:
        time.sleep(0.02)
    return cond()


# ---- no test changes this machine ----------------------------------------------------------------------------------
link_was = os.path.realpath("/etc/localtime")
refused = []
for name, args in (("set_zone", ("Asia/Tokyo",)), ("set_clock", (1.0,))):
    try:
        getattr(T, name)(*args)
        refused.append(False)
    except PermissionError:
        refused.append(True)
check(f"in the tests, this machine's clock and time zone can't be changed (asked to: refused {refused}), and the "
      f"internet isn't asked the time ({T.internet_offset()})", all(refused) and T.internet_offset() is None
      and T.set_zone is not REAL["set_zone"] and T.set_clock is not REAL["set_clock"]
      and os.path.realpath("/etc/localtime") == link_was)

# ---- the internet's time, asked ------------------------------------------------------------------------------------
servers = []


def clock_here(ahead, how="ok"):
    """One of the internet's clocks, here: says it's ahead seconds on from this machine's time. how: "ok"; "stamp" (its
    answer's not to what was asked); "mode" (not a clock's answer); "stratum" (a clock with no time); "short";
    "silent". Its port."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    servers.append(s)

    def serve():
        while True:
            try:
                data, addr = s.recvfrom(512)
            except OSError:
                return
            if how == "silent":
                continue
            now = time.time() + ahead
            stamp = struct.pack("!II", int(now) + T.NTP_1900 & 0xFFFFFFFF, int(now % 1 * 2 ** 32))
            out = (bytes([0x23 if how == "mode" else 0x24, 0 if how == "stratum" else 2]) + bytes(22)
                   + (bytes(8) if how == "stamp" else data[40:48]) + stamp + stamp)
            s.sendto(out[:40] if how == "short" else out, addr)

    threading.Thread(target=serve, daemon=True).start()
    return s.getsockname()[1]


got = REAL["internet_offset"] and T.ntp_ask("127.0.0.1", 1.0, clock_here(3600.25))
check(f"a clock that's an hour and a quarter of a second ahead of this machine, asked: this machine's that far behind "
      f"({got})", got is not None and abs(got - 3600.25) < 0.1)
got = T.ntp_ask("127.0.0.1", 1.0, clock_here(-42.0))
check(f"...one that's 42 seconds behind: this machine's ahead ({got})", got is not None and abs(got + 42.0) < 0.1)
far = 14 * 365.25 * 86400                              # (2040: past where their count of seconds goes round, in 2036)
got = T.ntp_ask("127.0.0.1", 1.0, clock_here(far))
check(f"...one whose time is in 2040, after their count goes round: still right "
      f"({got and round(got / 86400 / 365.25, 2)} years on)", got is not None and abs(got - far) < 0.1)
wrong = {how: T.ntp_ask("127.0.0.1", 0.3, clock_here(5.0, how)) for how in ("stamp", "mode", "stratum", "short",
                                                                            "silent")}
check(f"an answer that isn't to what was asked, isn't a clock's, has no time, or is cut short, and no answer: none "
      f"({wrong})", all(v is None for v in wrong.values()))
nowhere = T.ntp_ask("nowhere.invalid", 0.3)
check(f"a name that's nowhere: none ({nowhere})", nowhere is None)
asked = []


def asks(host, wait):
    asked.append(host)
    if host == "slow":
        time.sleep(3)
    return {"right": 1.5, "slow": 9.0}.get(host)


t0 = time.monotonic()
got = REAL["internet_offset"](("none", "slow", "right"), 0.5, ask=asks)
took = time.monotonic() - t0
check(f"three clocks asked at once, one silent, one slow: the first to answer ({got}) in {took:.2f} s, not waited on",
      got == 1.5 and took < 1.0 and sorted(asked) == ["none", "right", "slow"])
t0 = time.monotonic()
got = REAL["internet_offset"](("slow", "slow"), 0.2, ask=asks)
took = time.monotonic() - t0
check(f"...none answering in time: none ({got}), and never long ({took:.2f} s)", got is None and took < 2.2)
check("...none to ask: none, at once", REAL["internet_offset"]((), 0.2, ask=asks) is None)
kept = REAL["clock_kept"]()
check(f"whether something's keeping this machine's clock to the internet's: {kept} (the kernel says; None where it "
      f"can't be asked)", kept in (True, False, None))

# ---- where keeps which time ----------------------------------------------------------------------------------------
WINTER = calendar.timegm((2026, 12, 17, 18, 20, 30))    # Thursday, 18:20:30 by the world's clock
SUMMER = calendar.timegm((2026, 7, 1, 18, 20, 30))
table = T.places(WINTER)
ny = [z for z, _, _ in table.get(-300, [])]
check(f"where keeps which time, from the machine's own list: {len(table)} times kept, {sum(map(len, table.values()))} "
      f"places; five hours behind in December: {[c for _, c, _ in table.get(-300, [])]}", len(table) > 30
      and ("America/New_York", "New York", "United States") in table.get(-300, []) and len(ny) > 6)
check(f"...a half hour and three quarters too (India {[c for _, c, _ in table.get(330, [])]}, Nepal "
      f"{[c for _, c, _ in table.get(345, [])]})", ("Asia/Kolkata", "Kolkata", "India") in table.get(330, [])
      and [z for z, _, _ in table.get(345, [])] == ["Asia/Kathmandu"])
check("...each time's places in order of their names",
      all([c.lower() for _, c, _ in v] == sorted(c.lower() for _, c, _ in v) for v in table.values()))
summer = T.places(SUMMER)
check(f"...in July, New York is four behind (its summer time), Bogota five still "
      f"({[c for _, c, _ in summer.get(-240, []) if c == 'New York']}, "
      f"{[c for _, c, _ in summer.get(-300, []) if c == 'Bogota']})",
      "America/New_York" in {z for z, _, _ in summer.get(-240, [])}
      and "America/New_York" not in {z for z, _, _ in summer.get(-300, [])}
      and "America/Bogota" in {z for z, _, _ in summer.get(-300, [])} and "America/Bogota" in ny)
zoneinfo_was = T.ZONEINFO
T.ZONEINFO = S + "/no-zones"
check(f"a machine with no list of time zones: nowhere ({T.places(WINTER)})", T.places(WINTER) == {})
T.ZONEINFO = zoneinfo_was
near = {m: T.ahead_of(table, m) for m in (-300, -298, -303.5, 1140, -780, 195, 845, 0.4)}
check(f"the time some place keeps nearest the one set: {near} (a few minutes out; nineteen hours ahead is five "
      f"behind with the day forgotten; a quarter past three ahead is three)", near == {
          -300: -300, -298: -300, -303.5: -300, 1140: -300, -780: 660, 195: 180, 845: 840, 0.4: 0}
      and T.ahead_of({}, 5) is None)
picks = {m: table[m][T.first_pick(table[m])][1] for m in (-420, -300, 0, 60, 330, 540)}
check(f"the place the list opens on, of those that keep a time: a big one ({picks}); the machine's own before any "
      f"({table[-420][T.first_pick(table[-420], 'America/Phoenix')][1]}); the first, of ones it doesn't know",
      picks == {-420: "Denver", -300: "New York", 0: "London", 60: "Paris", 330: "Kolkata", 540: "Tokyo"}
      and table[-420][T.first_pick(table[-420], "America/Phoenix")][1] == "Phoenix"
      and T.first_pick([("Mars/Olympus", "Olympus", ""), ("Mars/Tharsis", "Tharsis", "")], "Etc/UTC") == 0)
said = [T.city(z) for z in ("America/Argentina/Buenos_Aires", "America/Port-au-Prince", "Asia/Tokyo")]
check(f"a time zone's place, as it's said ({said})", said == ["Buenos Aires", "Port-au-Prince", "Tokyo"])
check("...its rules, in the machine's list: there for one it has, not for one it hasn't, a path out of the list, or "
      "no name", T.zone_file("Asia/Tokyo") == os.path.join(T.ZONEINFO, "Asia/Tokyo")
      and T.zone_file("Asia/Atlantis") is None and T.zone_file("../../etc/passwd") is None and T.zone_file("") is None
      and T.zone_file(None) is None)

# ---- a machine's time zone, and its clock, changed (this test's own files) -----------------------------------------
tz_was = os.environ.get("TZ")
E = S + "/etc"
os.makedirs(E)
os.symlink(os.path.join(T.ZONEINFO, "Etc/UTC"), E + "/localtime")
open(E + "/timezone", "w").write("Etc/UTC\n")
T.LOCALTIME, T.ZONE_NAME = E + "/localtime", E + "/timezone"
os.environ["TZ"] = "Europe/Paris"
REAL["set_zone"]("America/New_York")
check(f"a machine's time zone set: its /etc/localtime a link to that place's rules ({os.readlink(E + '/localtime')}), "
      f"its name in /etc/timezone ({open(E + '/timezone').read().strip()}), nothing else left there "
      f"({sorted(os.listdir(E))}), and this program on the machine's own again (TZ {os.environ.get('TZ')!r})",
      os.readlink(E + "/localtime") == os.path.join(T.ZONEINFO, "America/New_York")
      and open(E + "/timezone").read() == "America/New_York\n" and sorted(os.listdir(E)) == ["localtime", "timezone"]
      and "TZ" not in os.environ)
check(f"...its name, asked ({T.zone_now()})", T.zone_now() == "America/New_York")
os.remove(E + "/localtime")
open(E + "/localtime", "wb").write(open(os.path.join(T.ZONEINFO, "Etc/UTC"), "rb").read())   # (a copy, as some have)
os.remove(E + "/timezone")
REAL["set_zone"]("Asia/Kolkata")
check(f"...one whose /etc/localtime was a file of its own, and that keeps no name beside it: the link, and no name "
      f"made ({sorted(os.listdir(E))})", os.readlink(E + "/localtime") == os.path.join(T.ZONEINFO, "Asia/Kolkata")
      and sorted(os.listdir(E)) == ["localtime"] and T.zone_now() == "Asia/Kolkata")
said = []
for zone in ("Asia/Atlantis", "../../etc/passwd", ""):
    try:
        REAL["set_zone"](zone)
        said.append("set")
    except OSError as ex:
        said.append(type(ex).__name__)
check(f"...a place that isn't in the list, or isn't a place: not set ({said}), the link as it was",
      said == ["FileNotFoundError"] * 3 and os.readlink(E + "/localtime").endswith("Asia/Kolkata"))
T.LOCALTIME = S + "/nowhere/localtime"
try:
    REAL["set_zone"]("Asia/Tokyo")
    said = "set"
except OSError as ex:
    said = type(ex).__name__
check(f"...where it can't be written: said so ({said})", said == "FileNotFoundError")
T.LOCALTIME = E + "/localtime"
hours = []
for zone in ("Asia/Tokyo", "America/New_York"):
    ok = REAL["use_zone"](zone)
    hours.append((ok, time.localtime(WINTER).tm_hour, T.zone_now()))
check(f"just this program in a time zone (where the machine's can't be changed): 18:20 by the world's clock is "
      f"{hours[0][1]}:20 in Tokyo, {hours[1][1]}:20 in New York ({hours})",
      hours == [(True, 3, "Asia/Tokyo"), (True, 13, "America/New_York")]
      and REAL["use_zone"]("Asia/Atlantis") is False and time.localtime(WINTER).tm_hour == 13)
put = []
real_time = T.time
T.time = types.SimpleNamespace(clock_settime=lambda which, secs: put.append((which, secs)), CLOCK_REALTIME="the clock")
REAL["set_clock"](1234567890.5)
T.time = real_time
check(f"a machine's clock set: the clock itself, to the second asked ({put})", put == [("the clock", 1234567890.5)])
ran, there = [], {"hwclock": True, "fake-hwclock": True, "/dev/rtc0": True}
real_which, real_run, real_exists = T.shutil.which, T.subprocess.run, T.os.path.exists
T.shutil = types.SimpleNamespace(which=lambda name: "/sbin/" + name if there.get(name) else None)
T.subprocess = types.SimpleNamespace(run=lambda cmd, **kw: ran.append(cmd), DEVNULL=-3,
                                     SubprocessError=T.subprocess.SubprocessError)
T.os = types.SimpleNamespace(path=types.SimpleNamespace(exists=lambda p: bool(there.get(p))))
REAL["keep_clock"]()
both = list(ran)
there["/dev/rtc0"] = False
ran.clear(); REAL["keep_clock"]()
no_chip = list(ran)
there.update({"hwclock": False, "fake-hwclock": False, "/dev/rtc0": True})
ran.clear(); REAL["keep_clock"]()
T.shutil, T.subprocess, T.os = shutil, sys.modules["subprocess"], os
check(f"...and kept through its being off: written to its clock chip, where it has one, and to the file a Pi starts "
      f"its time from ({both}); with no chip, just that ({no_chip}); with neither's program there, nothing ({ran})",
      both == [["hwclock", "-w"], ["fake-hwclock", "save"]] and no_chip == [["fake-hwclock", "save"]] and ran == [])
check(f"none of that touched this machine's own (its /etc/localtime still {link_was})",
      os.path.realpath("/etc/localtime") == link_was and T.shutil.which is real_which and T.subprocess.run is real_run
      and T.os.path.exists is real_exists)

# ---- media mode ----------------------------------------------------------------------------------------------------
os.environ["TZ"] = "UTC"                               # (this test's own clock: the world's)
time.tzset()
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.PADS_FILE = S + "/pads.json"
g.home_dir = lambda: S + "/home/u"
import gk_static; gk_static.use_home(g, S + "/home/u")
g.wifi_quality = lambda: 62.0
g.cpu_temp = lambda: 48.0
g.list_devices = lambda: []
now, mono = [float(WINTER)], [1000.0]                  # the time it is (this test's say), and the seconds gone by
ST.time = types.SimpleNamespace(
    time=lambda: now[0], monotonic=lambda: mono[0], mktime=time.mktime, strftime=time.strftime,
    localtime=lambda s=None: time.localtime(now[0] if s is None else s),
    gmtime=lambda s=None: time.gmtime(now[0] if s is None else s))
done, net, kept = [], {"says": 0.3, "asked": 0, "gate": None}, [False]


def internet(*a, **k):
    net["asked"] += 1
    if net["gate"] is not None:
        net["gate"].wait(20)
    return net["says"]


def zone_set(zone):
    if zone == "Mars/Olympus":
        raise PermissionError("not this machine's to change")
    done.append(("zone", zone))


def clock_set(secs):
    if net.get("locked"):
        raise PermissionError("not this machine's to set")
    done.append(("clock", secs))


T.internet_offset, T.clock_kept = internet, lambda: kept[0]
T.set_zone, T.set_clock, T.keep_clock = zone_set, clock_set, lambda: done.append(("kept",))
T.use_zone = lambda zone: done.append(("use", zone)) or zone != "Mars/Nowhere"
T.zone_now = lambda: "Etc/UTC"


class FB:
    w, h = 640, 480; real_w, real_h = 640, 480; last = None
    def show(self, img): FB.last = img.copy()
    def show_part(self, img, box): FB.last = img.copy()
    def blank_outside(self, box): pass
    def invalidate(self): pass
    def close(self): pass


g.Framebuffer = FB
m = g.Media(); m.load_fonts(); m.fb = FB(); m.active = True
m.web_tab("Clock")
s = m.sim_game()


def shot(name):
    m.dirty = True; m.flush()
    FB.last.convert("RGB").save(f"{S}/{name}.png")
    return FB.last.convert("RGB")


def opened(wait=True):
    """START > Set the time > A: its card (the internet's answer in, unless it's kept waiting)."""
    if m.sim_opts is None:
        m.press("start")
    while m.sim_rows(type(s))[m.sim_opts][0] != "time":
        m.press("up")
    m.press("a")
    ts = m.time_set
    if wait and ts is not None:
        until(lambda: ts["net"]["done"])
    return ts


def at():
    return dict(m.time_set["at"])


m.press("start"); m.press("up")
pic = shot("card_row")
card, where = m.sim_card[1]
accent = g.ACCENT
lit = sum(1 for x in range(where[0] + 200, where[0] + card.width - 10) for y in range(where[1] + card.height - 50,
                                                                                    where[1] + card.height - 10)
          if pic.getpixel((x, y)) == tuple(accent))
check(f"the Clock's START card: Set the time its last row, with Press A beside it while it's the one picked ({lit} px "
      f"of the accent there), all eight rows on a 480-line screen ({card.height} px from {where[1]})",
      [k for k, _, _, _ in m.sim_rows(type(s))][-1] == "time" and lit > 40 and where[1] + card.height <= 480
      and m.sim_hints(s) == [("▲▼", "Choose"), ("A", "Open"), ("B", "Done")])
ts = opened()
pic = shot("parts")
card, where = m.sim_card[1]
check(f"A: its card, in the middle of the page ({card.size} at {where}), on the time it is here ({at()}); the "
      f"internet asked its time, once ({net['asked']}); its buttons {m.sim_hints(s)}",
      ts is not None and ts["stage"] == "set"
      and at() == {"year": 2026, "month": 12, "day": 17, "hour": 18, "minute": 20} and net["asked"] == 1
      and m.sim_card[0][0] == "time" and where[0] == (640 - card.width) // 2
      and where[1] >= 78 and where[1] + card.height <= 432
      and m.sim_hints(s) == [("◀▶", "Move"), ("▲▼", "Change"), ("A", "Set"), ("B", "Back")])
m.press("up")
one = at()["hour"]
for _ in range(6):
    m.press("up", repeat=True)
check(f"▲ on the hour: on one ({one}), and on and on while it's held, round through midnight ({at()['hour']})",
      one == 19 and at()["hour"] == 1 and at()["day"] == 17)
for _ in range(7):
    m.press("down")
m.press("right"); m.press("right", repeat=True)
m.press("down")
check(f"▶: the minutes (held: no further); ▼ on them: back one ({at()})", m.time_set["sel"] == 1
      and at()["hour"] == 18 and at()["minute"] == 19)
for _ in range(20):
    m.press("down", repeat=True)
check(f"...round from 00 to 59 ({at()['minute']}), the hour as it was", at()["minute"] == 59 and at()["hour"] == 18)
for _ in range(21):
    m.press("up")
m.press("right")
m.press("up")
check(f"▶: AM or PM (a 12-hour clock: {m.time_parts()}); ▲: the other ({at()['hour']})",
      m.time_parts() == ["hour", "minute", "half", "month", "day", "year"] and m.time_set["sel"] == 2
      and at()["hour"] == 6 and at()["minute"] == 20)
m.press("down")
m.press("right")
for _ in range(2):
    m.press("up")
m.press("right")
for _ in range(14):
    m.press("up")
feb = at()
m.press("left"); m.press("up")
mar = at()
check(f"the month on two, to February, and the day on to the 31st: no further than February has ({feb['month']}/"
      f"{feb['day']}: on 14 from the 17th, round through its 28th); on to March: its day kept ({mar['month']}/"
      f"{mar['day']})", (feb["month"], feb["day"], feb["year"]) == (2, 3, 2026)
      and (mar["month"], mar["day"]) == (3, 3))
m.press("right"); m.press("right")
for _ in range(3):
    m.press("down")
low = at()["year"]
for _ in range(80):
    m.press("up", repeat=True)
check(f"the year: down no further than {ST.TIME_YEARS[0]} ({low}), up no further than {ST.TIME_YEARS[1]} "
      f"({at()['year']}); ▶ from it: round to the hour", low == 2024 and at()["year"] == 2099
      and (m.press("right"), m.time_set["sel"])[1] == 0)
shot("parts_changed")
m.press("b")
check("B: START's card again, on its row; nothing done", m.time_set is None and m.sim_opts == 7 and done == [])
m.press("b")
check("...B again: the Clock", m.sim_opts is None)

# the internet's time to be had: where you are
ts = opened()
for _ in range(5):
    m.press("down")
m.press("a")
m.time_tick(mono[0])
ts = m.time_set
pic = shot("places")
names = [c for _, c, _ in ts["there"]] if ts else []
check(f"the hour put back five (1:20 PM for 6:20 PM), and A: the places that keep that time now ({len(names)} of "
      f"them, {ST.TIME_PLACES} listed at once), on New York; nothing done yet; its buttons {m.sim_hints(s)}",
      ts is not None and ts["stage"] == "place" and [z for z, _, _ in ts["there"]] == ny
      and names[ts["pick"]] == "New York" and done == [] and len(names) > ST.TIME_PLACES
      and m.sim_hints(s) == [("▲▼", "Choose"), ("A", "Set"), ("B", "Back")])
first = ts["pick"]
m.press("down")
second = m.time_set["pick"]
for _ in range(len(names)):
    m.press("down")
round_again = m.time_set["pick"]
m.press("up"); m.press("up")
before = m.time_set["pick"]
m.press("down")
check(f"▼ and ▲ through them ({names[second]}, then {names[before]}), round from the last to the first",
      second == (first + 1) % len(names) and round_again == second and before == (first - 1) % len(names)
      and names[m.time_set["pick"]] == "New York")
m.press("b")
back = m.time_set["stage"], at()
m.press("a")
m.time_tick(mono[0])
check(f"B: its parts again, as they were ({back}); A: the places again", back == (
    "set", {"year": 2026, "month": 12, "day": 17, "hour": 13, "minute": 20}) and m.time_set["stage"] == "place")
m.msg = None
m.press("a")
shot("set")
check(f"A on New York: this machine's time zone ({done}), its clock left alone (a third of a second out); said "
      f"({m.msg}); the Clock again, its cards shut, its next picture at once",
      done == [("zone", "America/New_York")] and m.msg == "Set to New York time" and m.time_set is None
      and m.sim_opts is None and m.sim_next == 0.0)


def set_to(presses, pick=None, wait=True):
    """The card opened, those buttons pressed on its parts, then A (and A on the place it opens on, or pick down
    from it): what was done."""
    del done[:]
    m.msg = None
    opened()
    for name in presses:
        m.press(name)
    m.press("a")
    m.time_tick(mono[0])
    ts = m.time_set
    stage = ts and ts["stage"]
    there = [c for _, c, _ in ts["there"]] if ts else []
    opens_on = there[ts["pick"]] if stage == "place" else None
    if stage == "place":
        for _ in range(pick or 0):
            m.press("down")
        m.press("a")
    if wait:
        time.sleep(0.05)
    return stage, opens_on, there


got = set_to(["down"] * 5 + ["right"] + ["up"] * 3)
check(f"the minutes three out with it (1:23): the same places, and the same done ({got[1]}, {done}): the minutes are "
      f"the internet's", got[:2] == ("place", "New York") and done == [("zone", "America/New_York")])
got = set_to(["up"] * 5 + ["right"] + ["up"] * 30)
check(f"the hour on five and the minutes on thirty (11:50 PM): India's time ({got[2]}); A: {done}",
      got == ("place", "Kolkata", ["Colombo", "Kolkata"]) and done == [("zone", "Asia/Kolkata")])
after = ny[(ny.index("America/New_York") + 1) % len(ny)]
got = set_to(["down"] * 5, pick=1)
check(f"the place after the one it opens on, picked: that one ({done})", done == [("zone", after)]
      and m.msg == f"Set to {T.city(after)} time")
now[0] = float(calendar.timegm((2026, 12, 18, 2, 20, 30)))   # (after midnight by the world's clock: the 18th here)
got = set_to(["down"] * 5)
check(f"at 2:20 AM on the 18th by the machine, the hour put to 9:20 PM and the day left: nineteen hours ahead is no "
      f"place's time, five behind with yesterday's day is ({got[1]}, {done})",
      got[:2] == ("place", "New York") and done == [("zone", "America/New_York")])
now[0] = float(WINTER)
net["says"] = 7200.0                                   # (the machine's clock two hours behind the internet's)
got = set_to(["down"] * 3)                             # (3:20 PM: what it is in New York, the world's clock at 8:20 PM)
until(lambda: ("kept",) in done)
check(f"a machine whose clock is two hours behind the internet's (6:20 PM by it, 8:20 PM by the world's clock), its "
      f"hour put back three to New York's 3:20 PM: {got[1]}, and its clock put right by the internet's, and kept "
      f"({done})", got[:2] == ("place", "New York") and done[0] == ("zone", "America/New_York")
      and done[1][0] == "clock" and abs(done[1][1] - (WINTER + 7200)) < 1e-6 and done[2:] == [("kept",)])
net["says"], kept[0] = None, True                      # (no answer, but something here is keeping the clock)
got = set_to(["down"] * 5)
check(f"the internet not answering, but the machine's clock being kept to it: the places all the same ({got[1]}), "
      f"and the clock left as it is ({done})", got[:2] == ("place", "New York")
      and done == [("zone", "America/New_York")])

# nothing keeping the clock: the clock itself
kept[0] = False
got = set_to(["down"] * 5 + ["right"] + ["up"] * 3)
until(lambda: ("kept",) in done)
want = calendar.timegm((2026, 12, 17, 13, 23, 0))
check(f"no internet, and nothing keeping the clock: no places ({got[0]}); the machine's clock put to the time set, to "
      f"the minute ({done}; 13:23:00 is {want}), and kept; said ({m.msg}); its cards shut",
      got[0] is None and done == [("clock", float(want)), ("kept",)] and m.msg == "Time set" and m.time_set is None
      and m.sim_opts is None)
net["locked"] = True
got = set_to(["down"])
check(f"...on a machine whose clock isn't Pietato's to set: nothing done ({done}), and said ({m.msg})",
      done == [] and m.msg == "The clock here can't be set" and m.time_set is None)
net["locked"] = False

# A before the internet's answered
net["says"], net["gate"] = 0.2, threading.Event()
del done[:]
ts = opened(wait=False)
for _ in range(5):
    m.press("down")
m.press("a")
asking = m.time_set["stage"], m.sim_hints(s)
pic_ask = shot("asking")
m.time_tick(mono[0])
still = m.time_set["stage"]
m.press("up"); m.press("left"); m.press("a")
check(f"A before the internet's answered: a moment's wait for it ({asking}), its parts left as they are meanwhile "
      f"({at()['hour']}:{at()['minute']:02d}, still {still})", asking == ("ask", [("B", "Back")]) and still == "ask"
      and at()["hour"] == 13 and m.time_set["stage"] == "ask" and done == [])
m.press("b")
back = m.time_set["stage"]
m.press("a")
net["gate"].set()
until(lambda: ts["net"]["done"])
m.time_tick(mono[0])
check(f"...B: its parts again ({back}); A again, and the answer comes: on with it ({m.time_set['stage']}, "
      f"{[c for _, c, _ in m.time_set['there']][m.time_set['pick']]})", back == "set" and m.time_set["stage"] == "place"
      and m.time_set["there"][m.time_set["pick"]][0] == "America/New_York" and m.dirty)
m.press("b"); m.press("b"); m.press("b")
net["gate"] = threading.Event()
ts = opened(wait=False)
m.press("down")
m.press("a")
mono[0] += ST.TIME_PATIENCE - 0.2
m.time_tick(mono[0])
early = m.time_set and m.time_set["stage"]
mono[0] += 0.3
m.time_tick(mono[0])
until(lambda: ("kept",) in done)
check(f"...and no answer ever: waited for {ST.TIME_PATIENCE} s from the card's opening (still {early} just before), "
      f"then on without it ({done[:1]}, {m.msg})", early == "ask" and m.time_set is None
      and done[0] == ("clock", float(calendar.timegm((2026, 12, 17, 17, 20, 0)))) and m.msg == "Time set")
net["gate"].set()
until(lambda: ts["net"]["done"])
ts = opened(wait=False)
mono[0] += ST.TIME_PATIENCE + 1
net["gate"] = None
del done[:]
m.press("a")
check(f"...A long after the card's opened, the internet silent all that time: on at once ({done[:1]})",
      m.time_set is None and done[:1] == [("clock", float(WINTER - 30))])
net["gate"] = None

# a machine whose time zone can't be changed; and away from the card
net["says"] = 0.3
real_places = T.places
T.places = lambda when=None: {-300: [("Mars/Olympus", "Olympus", "Mars"), ("Mars/Nowhere", "Nowhere", "Mars")]}
got = set_to(["down"] * 5)
check(f"a machine whose time zone isn't Pietato's to change: Pietato's own, then, and kept with its settings "
      f"({done}, {m.setting('time_zone')!r}); said the same ({m.msg})", done == [("use", "Mars/Olympus")]
      and m.setting("time_zone") == "Mars/Olympus" and m.msg == "Set to Olympus time")
m2 = g.Media()
check(f"...Pietato started again: in that time zone from the start ({done[-1]})", done[-1] == ("use", "Mars/Olympus")
      and len(done) == 2)
T.places = lambda when=None: {-300: [("America/New_York", "New York", "United States")]}
got = set_to(["down"] * 5)
check(f"...the machine's own changed after all, later: that, and Pietato's own forgotten ({done}, "
      f"{m.setting('time_zone')!r})", done == [("zone", "America/New_York")] and not m.setting("time_zone"))
T.places = lambda when=None: {}
got = set_to(["down"])
until(lambda: ("kept",) in done)
check(f"a machine with no list of time zones: its clock put to the time set, as with no internet ({done[:1]})",
      got[0] is None and done[0][0] == "clock")
T.places = real_places
opened()
m.press("l")
check("L, with its card open: the next app, its cards shut", m.time_set is None and m.sim_opts is None
      and m.tab != g.LIBRARY.index(next(t for t in g.LIBRARY if t.get("sim") == "clock")))
m.web_tab("Clock")
s = m.sim_game()
opened()
m.go_home()
check("...and HOME from it: the home screen, its cards shut", m.time_set is None and m.sim_opts is None)

# a 24-hour clock; other screens
m.set_setting("clock", "24-hour")
m.web_tab("Clock")
s = m.sim_game()
ts = opened()
m.press("right"); m.press("right")
pic24 = shot("parts_24")
check(f"Settings > Clock 24-hour: no AM or PM on its card ({m.time_parts()}): ▶ twice from the hour is the month",
      m.time_parts() == ["hour", "minute", "month", "day", "year"] and m.time_set["sel"] == 2)
m.press("a"); m.time_tick(mono[0])
shot("places_24")
m.press("b"); m.press("b"); m.press("b")
m.set_setting("clock", "12-hour")
for w, h in ((1024, 768), (560, 480), (480, 560)):
    FB.w, FB.h, FB.real_w, FB.real_h = w, h, w, h
    mm = g.Media(); mm.load_fonts(); mm.fb = FB(); mm.active = True
    mm.web_tab("Clock")
    mm.press("start"); mm.press("up")
    mm.dirty = True; mm.flush()
    opts, opts_at = mm.sim_card[1]
    mm.press("a")
    until(lambda: mm.time_set["net"]["done"])
    mm.dirty = True; mm.flush()
    FB.last.convert("RGB").save(f"{S}/parts_{w}x{h}.png")
    parts, parts_at = mm.sim_card[1]
    for _ in range(5):
        mm.press("down")
    mm.press("a"); mm.time_tick(mono[0])
    mm.dirty = True; mm.flush()
    FB.last.convert("RGB").save(f"{S}/places_{w}x{h}.png")
    there, there_at = mm.sim_card[1]
    fits = all(x >= 0 and y >= 0 and x + c.width <= w and y + c.height <= h
               for c, (x, y) in ((opts, opts_at), (parts, parts_at), (there, there_at)))
    words = ", the words under its name kept" if h > 480 else ""
    check(f"a {w} x {h} screen: START's card ({opts.height} px tall{words}), its card and the places' all on it",
          fits and (opts.height > 392) == (h > 480) and mm.time_set["stage"] == "place")
FB.w, FB.h, FB.real_w, FB.real_h = 640, 480, 640, 480
check(f"all through, this machine's own time zone was left alone ({os.path.realpath('/etc/localtime')})",
      os.path.realpath("/etc/localtime") == link_was)
for sock in servers:
    sock.close()
if tz_was is None:
    os.environ.pop("TZ", None)
else:
    os.environ["TZ"] = tz_was
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
