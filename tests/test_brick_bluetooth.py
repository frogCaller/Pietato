"""A TrimUI Brick Pro's Bluetooth, for Pietato's own page (Settings > Bluetooth; the web page's), on a Brick that runs
Debian from a card of its own. Nothing there starts its chip, there's no systemd to start what Bluetooth takes, and
what Pietato asks everywhere else, busctl, is systemd's: Pietato said there was no Bluetooth. Now the Brick's setup.sh
puts in brick_bt.py, which starts it all once it's turned on, and brick_bus.py, which asks what busctl would.

brick_bus.py next to the real busctl, the two asking the same things of pretend BlueZ and BlueALSA on a bus of their
own: devices with names of every kind and numbers of every size, a property got and set, a call with something in it,
one that fails, one nobody's there for, one that's never answered: the same words, the same errors. And with no bus
there: said as Pietato knows none is running.

The Brick's helper's own lines: Pietato's real Bluetooth asking through it, with no busctl anywhere; its page: off,
with the usual switch, till it's turned on; how that's going; off with why, when it won't start; on or off, remembered;
and where spruce runs the Brick, nothing of it.

brick_bt.py on a pretend Brick: its chip's switch and its Bluetooth are folders, TrimUI's firmware a made-up one on a
web server here, its hciattach a script. The first time: the firmware downloaded (cut off partway, and gone on with),
hciattach taken out of the system in it with the library it needs, and all the rest thrown away; the chip switched off
and on, then handed to it; the bus, BlueZ and BlueALSA started, each once. Pietato opened again: all found running;
started by itself only if it was on, and never again by itself after a start the Brick didn't live through. The chip
gone: started again, nothing downloaded. A bus that left its pid behind; a BlueZ the system was starting itself at that
moment; a kernel with no part for keyboards. A chip that won't start, no internet, a download that isn't what it should
be, a firmware without it, no 7z, no BlueZ: said. And gone through a step at a time: with no address, and no name."""
import ast, contextlib, hashlib, http.server, io, json, os, re, shutil, struct, subprocess, sys, tempfile, threading
import time
from paths import ROOT  # noqa: E402  (the Pietato folder)
ROOT = os.environ.get("PITATO_ROOT", ROOT)
sys.path.insert(0, ROOT)
S = tempfile.mkdtemp(prefix="pbb")                     # (short: a socket's place can't be a long one)
LIB = S + "/lib"
for d in ("lib", "bin", "rfkill/rfkill0", "rfkill/rfkill1", "class", "run", "trimui/usr/bin", "trimui/usr/lib"):
    os.makedirs(f"{S}/{d}")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def done():
    for f in os.listdir(S + "/run"):                   # (what this test's pretend Brick started, and nothing else)
        if f.endswith(".pid"):
            try:
                os.kill(int(read(f"run/{f}")), 9)
            except (OSError, ValueError):
                pass
    for d in daemons:
        d.kill()
        d.wait()
    shutil.rmtree(S, ignore_errors=True)
    print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}", flush=True)
    sys.exit(0 if all(ok_all) else 1)


def write(path, text, mode=0o644):
    with open(f"{S}/{path}", "w") as f:
        f.write(text)
    os.chmod(f"{S}/{path}", mode)


def read(path, default=""):
    try:
        with open(f"{S}/{path}") as f:
            return f.read()
    except OSError:
        return default


daemons = []
setup = open(ROOT + "/trimui-brick-pro/setup.sh").read()
parts = {n: re.search(rf"cat > \"\$BRICK_LIB/{n}\.py\" <<'{w}'\n(.*?\n){w}\n", setup, re.S)
         for n, w in (("brick_bt", "BRICKBT"), ("brick_bus", "BRICKBUS"))}
check("the Brick's setup.sh puts in brick_bt.py and brick_bus.py (called busctl, too), beside its helper",
      all(parts.values()) and 'ln -sfn brick_bus.py "$BRICK_LIB/busctl"' in setup)
if not all(parts.values()):
    done()
for n, m in parts.items():
    write(f"lib/{n}.py", m.group(1))
os.environ.update(PIETATO_BRICK_BT=S + "/kept", PIETATO_BRICK_RUN=S + "/run", PIETATO_BRICK_RFKILL=S + "/rfkill",
                  PIETATO_BRICK_HCI=S + "/class/hci0", DBUS_SYSTEM_BUS_ADDRESS=f"unix:path={S}/bus")
sys.path.insert(0, LIB)
import brick_bus as B  # noqa: E402
import brick_bt as T  # noqa: E402
from pitato import bluetooth  # noqa: E402

# ---- a bus of this test's own, and pretend BlueZ and BlueALSA on it --------------------------------------------------
write("bus.conf", f"""<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>system</type><listen>unix:path={S}/bus</listen><pidfile>{S}/run/dbus.pid</pidfile>
<auth>EXTERNAL</auth><policy context="default">
<allow user="*"/><allow own="*"/><allow send_destination="*"/><allow receive_sender="*"/></policy></busconfig>
""")
REAL_BUS = shutil.which("dbus-daemon")
if REAL_BUS is None:
    print("(no dbus-daemon on this machine: the rest isn't tried)", flush=True)
    done()


def bus_up():
    d = subprocess.Popen([REAL_BUS, f"--config-file={S}/bus.conf", "--nofork", "--nopidfile"],
                         stderr=subprocess.DEVNULL)
    daemons.append(d)
    for _ in range(200):
        if os.path.exists(S + "/bus"):
            break
        time.sleep(0.02)
    return d


class Pairs(list):
    """A dictionary as a list of pairs: its order's the same for whoever asks."""

    def items(self):
        return [(k, Pairs(v) if isinstance(v, list) else v) for k, v in self]


plain_pack = B.pack
NAME = 'Sam’s "8BitDo" SN30\tPro\\ é\x01 \'x\''
PAD = "/org/bluez/hci0/dev_AA_BB_CC_00_11_22"
DEVICE = [("Address", ("s", "AA:BB:CC:00:11:22")), ("Name", ("s", NAME)), ("RSSI", ("n", -61)),
          ("Paired", ("b", False)), ("Icon", ("s", "input-gaming")), ("Adapter", ("o", "/org/bluez/hci0")),
          ("Appearance", ("q", 964)), ("ManufacturerData", ("a{qv}", [(76, ("ay", [16, 5, 255])), (6, ("ay", []))])),
          ("ServiceData", ("a{sv}", [("0000fe9f", ("ay", [0, 1]))])), ("Ratio", ("d", 0.1)), ("Big", ("t", 2 ** 63)),
          ("Less", ("x", -5)), ("Pairs", ("a(si)", [("a", 1), ("b", -2)])), ("Deep", ("v", ("v", ("s", "in")))),
          ("Kind", ("g", "a{sv}"))]
BLUEZ = [("/", [("org.freedesktop.DBus.ObjectManager", [])]),
         ("/org/bluez/hci0", [("org.bluez.Adapter1", [
             ("Address", ("s", "12:34:56:78:9A:BC")), ("Powered", ("b", True)), ("Class", ("u", 7340032)),
             ("UUIDs", ("as", ["0000110e-0000-1000-8000-00805f9b34fb"]))]),
             ("org.freedesktop.DBus.Introspectable", [])]),
         (PAD, [("org.bluez.Device1", DEVICE)])]
ALSA = [("/org/bluealsa/hci0/dev_AA_BB_CC_00_11_22/a2dpsrc/sink", [("org.bluealsa.PCM1", [
    ("Device", ("o", PAD)), ("Sequence", ("u", 3)), ("Transport", ("s", "A2DP-source")), ("Mode", ("s", "sink")),
    ("Volume", ("q", 32639)), ("SoftVolume", ("b", True)), ("Codec", ("s", "SBC"))])])]
asked = []


class Pretend(B.Bus):
    """BlueZ and BlueALSA, as far as Pietato asks."""

    def serve(self):
        try:
            while True:
                self.end = time.monotonic() + 1e6
                first = self.take(16)
                order = "<" if first[:1] == b"l" else ">"
                size, serial, fsize = struct.unpack_from(order + "III", first, 4)
                rest = self.take(fsize + -fsize % 8 + size)
                if first[1] != 1:
                    continue
                f = {c: v for c, (_, v) in B.Read(first + rest, order, 12).value("a(yv)")}
                sig = f.get(8, b"").decode()
                args = B.Read(rest[fsize + -fsize % 8:], order)
                path, name = f[1].decode(), f[3].decode()
                asked.append((path, f.get(2, b"").decode(), name, sig, [args.value(t) for t in B.types(sig)]))
                self.answer(f[7].decode(), serial, path, name)
        except (B.BusError, OSError):
            pass

    def answer(self, to, serial, path, name):
        if name == "GetManagedObjects":
            return self.reply(to, serial, "a{oa{sa{sv}}}", [Pairs(ALSA if path == "/org/bluealsa" else BLUEZ)])
        if name == "Get":
            return self.reply(to, serial, "v", [("s", NAME)])
        if name in ("Set", "RemoveDevice", "Disconnect", "StartDiscovery", "StopDiscovery"):
            return self.reply(to, serial, "", [])
        if name == "Numbers":
            return self.reply(to, serial, "ybnqiuxtdsoas", [255, False, -3, 9, -100000, 4000000000, -2 ** 40, 2 ** 63,
                                                            2.5e-7, "", "/a", ["x", ""]])
        if name == "Slow":
            return None
        return self.reply(to, serial, "s", ["Page Timeout"], "org.bluez.Error.Failed")

    def reply(self, to, serial, sig, values, error=None):
        self.serial += 1
        body = bytearray()
        for t, v in zip(B.types(sig), values):
            B.pack(body, t, v)
        fields = [(5, ("u", serial)), (6, ("s", to))] + ([(8, ("g", sig))] if sig else [])
        fields += [(4, ("s", error))] if error else []
        head = bytearray(struct.pack("<cBBBII", b"l", 3 if error else 2, 1, 1, len(body), self.serial))
        B.pack(head, "a(yv)", fields)
        self.s.sendall(bytes(head + bytes(-len(head) % 8) + body))


def pack(out, t, v):
    plain_pack(out, t, Pairs(v) if t[:2] == "a{" and isinstance(v, list) and not isinstance(v, Pairs) else v)


first_bus = bus_up()
B.pack = pack
there = Pretend()
for n in ("org.bluez", "org.bluealsa"):
    there.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", "su", (n, 0))
threading.Thread(target=there.serve, daemon=True).start()
MANAGED = ["org.freedesktop.DBus.ObjectManager", "GetManagedObjects"]
ASK = {"what BlueZ has": ["call", "org.bluez", "/"] + MANAGED,
       "what BlueALSA has, as JSON": ["--json=short", "call", "org.bluealsa", "/org/bluealsa"] + MANAGED,
       "a name, as JSON": ["--json=short", "get-property", "org.bluez", PAD, "org.bluez.Device1", "Alias"],
       "a name": ["get-property", "org.bluez", PAD, "org.bluez.Device1", "Alias"],
       "Bluetooth turned on": ["set-property", "org.bluez", "/org/bluez/hci0", "org.bluez.Adapter1", "Powered", "b",
                               "true"],
       "a device forgotten": ["call", "org.bluez", "/org/bluez/hci0", "org.bluez.Adapter1", "RemoveDevice", "o", PAD],
       "one disconnected": ["--timeout=15", "call", "org.bluez", PAD, "org.bluez.Device1", "Disconnect"],
       "numbers of every kind": ["call", "org.bluez", "/", "a.b", "Numbers"],
       "one that doesn't connect": ["--timeout=25", "call", "org.bluez", PAD, "org.bluez.Device1", "Connect"],
       "something nobody's there for": ["call", "org.nobody", "/", "a.b", "C"],
       "something never answered": ["--timeout=1", "call", "org.bluez", "/", "a.b", "Slow"]}
if shutil.which("busctl"):
    for what, args in ASK.items():
        asked.clear()
        r = subprocess.run(["busctl"] + args, capture_output=True, text=True)
        theirs = (r.returncode, r.stdout, r.stderr, list(asked))
        asked.clear()
        rc, out, err = B.ask(args)
        ours = (rc, out, err, list(asked))
        if "--json=short" in args:                     # (JSON's the same however it's spaced)
            theirs, ours = ((x[0], json.loads(x[1] or "0")) + x[2:] for x in (theirs, ours))
        check(f"{what}: asked and said as the real busctl does ({(out or err).strip()[:70]!r})", theirs == ours)
        if theirs != ours:
            print("  busctl:", theirs, "\n  here:", ours, flush=True)
else:
    print("(no busctl on this machine to hold it against)", flush=True)
r = subprocess.run([sys.executable, LIB + "/brick_bus.py", "monitor"], capture_output=True, text=True)
check(f"as a program, asked for something else busctl does: it says it can't ({r.stderr.strip()!r})",
      r.returncode == 1 and "no more" in r.stderr)

# ---- the Brick's helper's own lines: Pietato's Bluetooth asking through it, and its page -----------------------------
helper = setup[setup.index("<<'BRICK'\n") + 10:]
tree = ast.parse(helper[:helper.index("\nBRICK\n") + 1])
named = [getattr(n, "name", None) or (getattr(n.targets[0], "id", "") if isinstance(n, ast.Assign) else "")
         for n in tree.body]
a, b = (named.index(x) if x in named else -1 for x in ("radio", "bt_in_short"))
starts = next((n for n in tree.body if getattr(n, "name", "") == "media_start"), None)
check(f"the helper has its Bluetooth's lines ({a} to {b} of {len(named)}), and starts it as Pietato starts (if it was "
      "on)", 0 < a < b and starts is not None and "bt_start(self.bt, False)" in ast.unparse(starts))


class Page:
    """Settings, as far as Bluetooth's row in it goes."""

    def __init__(self):
        self.bt = None

    def bt_value(self):
        s = self.bt.summary()
        return "Off" if s["there"] and not s["on"] else "On" if s["on"] else f"none ({s['why']})"


def helper_bt(spruce):
    logged, it = [], type("Screen", (), {"subprocess": subprocess})      # (pitato/screen.py, as far as this goes)
    ns = {"SPRUCE": spruce, "bluetooth": bluetooth, "screen": it, "subprocess": subprocess, "threading": threading,
          "time": time, "media": type("Media", (), {"Media": type("Page", (Page,), {})}),
          "print": lambda *x, **k: logged.append(x)}
    exec(compile(ast.Module(body=tree.body[a:b + 2], type_ignores=[]), "brick.py", "exec"), ns)
    return ns, it, logged


HOOKED = "snapshot", "look", "power", "power_job"


def its_bluetooth():
    return [bluetooth.subprocess] + [getattr(bluetooth.Bluetooth, n) for n in HOOKED]


was = its_bluetooth()
ns, _, _ = helper_bt(True)
check("where spruce runs the Brick: nothing of it, Bluetooth's asked as anywhere",
      ns["radio"] is None and its_bluetooth() == was)
ns, its_screen, logged = helper_bt(False)
path, os.environ["PATH"] = os.environ["PATH"], S + "/nothing"    # (no busctl to be found)
bt = bluetooth.Bluetooth()
bt.refresh()
got = bt.snapshot()
r = its_screen.subprocess.run(["busctl"] + ASK["what BlueALSA has, as JSON"], capture_output=True, text=True, timeout=3)
os.environ["PATH"] = path
check(f"Pietato's own Bluetooth, asking through it with no busctl anywhere: {got['devices']}",
      got["there"] and got["on"]
      and [(d["name"], d["what"]) for d in got["devices"]] == [('Sam’s "8BitDo" SN30 Pro\\ é \'x\'', "Controller")])
check("...and what BlueALSA has, for the sound", r.returncode == 0
      and PAD in json.dumps(json.loads(r.stdout)["data"]))
r = its_screen.subprocess.run([sys.executable, "-c", "print(5)"], capture_output=True, text=True)
check("...any other program, run as ever", r.stdout == "5\n" and logged == [])
os.mkdir(S + "/kept")
about, again = " / ".join(T.whats_about(0)), " / ".join(T.whats_about(0))
shutil.rmtree(S + "/kept")
check(f"gone through a step at a time, what's about: what kinds, no address and no name ({about})",
      "it has one; on" in about and "1 heard in 0 s: 1 input-gaming" in about and "0 paired, 0 connected" in about
      and not re.search("AA:BB|12:34|8BitDo", about) and "the same as last time" in again)


def settled(cond, secs=5):
    end = time.monotonic() + secs
    while time.monotonic() < end and not cond():
        time.sleep(0.02)
    return cond()


class Tried:
    """The helper's radio, as far as the page goes: started when it's told to, and how that went."""

    def __init__(self):
        self.state, self.why, self.asked, self.kept, self.go = "off", None, [], [], threading.Event()
        self.ends = None

    def begin(self, turned_on=True):
        self.asked.append(turned_on)
        if not turned_on:
            return False
        self.state, self.why = "starting", "Getting what its chip needs from TrimUI, once: 42 of 121 MB"
        self.go.wait(5)
        self.why, self.state = self.ends, "off" if self.ends else "on"
        bt.there = not self.ends or None
        return not self.ends

    def keep_on(self, on):
        self.kept.append(on)


def looked():
    """(BlueZ, looked at: it's there once the radio is.)"""
    bt.there = ns["radio"].state == "on"
    bt.on = bt.there and powers
    bt.why = "" if bt.there else "Bluetooth isn't running on this Pi"


asked.clear()
ns["radio"] = tried = Tried()
row = ns["media"].Media()
row.bt = bt
bt.keep_going, bt.refresh, powers = lambda: None, looked, True   # (its own thread, and BlueZ, not this check's)
bt.refresh()
off = bt.snapshot()
check(f"not started: its page has the usual switch, off ({off['there']}, {off['on']}, {off['status']}), and its row in "
      f"Settings says so ({row.bt_value()})", off["there"] is True and off["on"] is False and off["status"] is None
      and row.bt_value() == "Off" and bt.look() == "Bluetooth is off")
bt.watch("screen", True)
bt.watch("web")
ns["bt_start"](bt, False)
settled(lambda: tried.asked == [False])
check("...its page opened, or the web page's, or Pietato started, with Bluetooth not on the last time: still off",
      tried.asked == [False] and tried.state == "off")
tried.ends = "Bluetooth's chip didn't start"
said = bt.power(True)
going = settled(lambda: tried.state == "starting") and bt.snapshot()
check(f"turned on: how that's going is what its page says ({going and going['why']!r}), its row that it's starting "
      f"({row.bt_value()})", said is None and going["there"] is False and going["why"] == tried.why
      and row.bt_value() == "Starting…")
tried.go.set()
settled(lambda: tried.state == "off")
off = bt.snapshot()
check(f"...it wouldn't start: off again, and why ({off['status']!r}); it can be tried again",
      off["there"] is True and off["on"] is False and off["status"] == tried.ends and row.bt_value() == "Off")
tried.ends = None
bt.power(True)
check("...tried again: on, and looking for devices", settled(lambda: bt.snapshot()["on"] and bt.looking())
      and tried.asked == [False, True, True])
powers, bt.look_until = False, 0.0
ns["BT_POWERS"] = 0.3
jobs = []
bt.start_job = lambda what, addr, fn, *args: jobs.append((what, fn, args))
ns["bt_begin"](bt, True)
check(f"...BlueZ doesn't switch it on by itself: it's switched on ({[j[0::2] for j in jobs]})",
      [j[0::2] for j in jobs] == [("power", (True,))])
bt.there, bt.adapter = True, "/org/bluez/hci0"
bt.power(False)
asked.clear()
said = [fn(*args) for _, fn, args in jobs]
check(f"on, then off: asked of BlueZ, and kept so for the next time ({tried.kept}; {len(asked)} asked)",
      said == [None, None] and tried.kept == [True, False] and [x[2] for x in asked] == ["Set", "Set"])
check("a Bluetooth that's there: its page as BlueZ has it, nothing in between",
      bt.snapshot()["there"] is True and len(tried.asked) == 4)
bt.there, jobs[:] = False, []
gone, tried.ends = bt.snapshot(), "Bluetooth's chip didn't start"
bt.power(True)
check(f"...gone, when it was on (BlueZ stopped, or its chip): off, and turned on, it's started again ({gone['on']}, "
      f"{gone['status']})", gone["there"] is True and gone["on"] is False and settled(lambda: len(tried.asked) == 5)
      and tried.asked[-1] is True and jobs == [])
settled(lambda: tried.state == "off")
bt.watch("screen", False)
there.close()
first_bus.terminate()
first_bus.wait()
os.path.exists(S + "/bus") and os.unlink(S + "/bus")
B.pack = plain_pack
rc, _, err = B.ask(ASK["what BlueZ has"])
check(f"no bus there at all: said so that Pietato knows none is running ({err.strip()!r})",
      rc == 1 and any(w in err for w in bluetooth.BT_GONE))
bt, told = bluetooth.Bluetooth(), io.StringIO()
with contextlib.redirect_stdout(told):
    for _ in range(3):
        bt.refresh()
check(f"...in the log once ({told.getvalue()[:60]!r})", bt.there is False and told.getvalue().count("\n") == 1)
bluetooth.subprocess = was[0]
for n, f in zip(HOOKED, was[1:]):
    setattr(bluetooth.Bluetooth, n, f)

# ---- a pretend Brick, and TrimUI's firmware --------------------------------------------------------------------------
write("rfkill/rfkill0/type", "wlan\n")
write("rfkill/rfkill1/type", "bluetooth\n")
write("rfkill/rfkill1/state", "0")
write("fw_xr829_bt.bin", "its program")
# TrimUI's hciattach: brings Bluetooth up a moment after it's started; or not (how)
write("trimui/usr/bin/hciattach-5.54", f"""#!/bin/sh
# xradio /lib/firmware/fw_xr829_bt.bin
on=$([ -e {S}/kept/on ] && echo ', on')
echo "hciattach $* with $LD_LIBRARY_PATH, switch $(cat {S}/rfkill/rfkill1/state)$on" >> {S}/calls
echo "xradio_init AA:BB:CC:00:11:22"
if [ "$(cat {S}/how 2> /dev/null)" = bad ]; then echo "Initialization timed out."; exit 1; fi
sleep 0.3
mkdir -p {S}/class/hci0
exec sleep 300
""", 0o755)
os.symlink("hciattach-5.54", S + "/trimui/usr/bin/hciattach")
write("trimui/usr/lib/libxr.so.1.0", "a library")
os.symlink("libxr.so.1.0", S + "/trimui/usr/lib/libxr.so.1")


def firmware(name, folder):
    """TrimUI's firmware, made up: the system in it folder's (ext4, 16 MB of it), among other files."""
    subprocess.run(["truncate", "-s", "16M", S + "/system.img"], check=True)
    subprocess.run(["mkfs.ext4", "-q", "-F", "-d", folder, S + "/system.img"], check=True,
                   env=dict(os.environ, PATH=os.environ["PATH"] + ":/usr/sbin:/sbin"))
    files = [("boot.fex", os.urandom(300000)), ("rootfs.fex", open(S + "/system.img", "rb").read()), ("v.fex", b"v")]
    head, table, body = bytearray(1024), bytearray(), bytearray()
    head[:8] = b"IMAGEWTY"
    struct.pack_into("<I", head, 60, len(files))
    for what, data in files:
        body += bytes(-len(body) % 1024)
        entry = bytearray(1024)
        entry[36:36 + len(what)] = what.encode()
        struct.pack_into("<5I", entry, 292, len(data) + -len(data) % 1024, 0, len(data), 0,
                         1024 * (len(files) + 1) + len(body))
        table += entry
        body += data
    with open(f"{S}/{name}", "wb") as f:
        f.write(b"7z" + head + table + body)
    return hashlib.sha256(open(f"{S}/{name}", "rb").read()).hexdigest()


class Site(http.server.BaseHTTPRequestHandler):
    """Where it's downloaded from: cut off partway the first time, then from wherever it's asked for (Range)."""

    def do_GET(self):
        want = self.headers.get("Range")
        at = int(want[6:-1]) if want else 0
        sent.append((self.path, at))
        try:
            data = open(S + self.path, "rb").read()
        except OSError:
            return self.send_error(404)
        self.send_response(206 if want else 200)
        self.send_header("Content-Length", str(len(data) - at))
        self.end_headers()
        self.wfile.write(data[at:3500000 if len(sent) == 1 else None])

    def log_message(self, *x):
        pass


sent = []
site = http.server.HTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=site.serve_forever, daemon=True).start()
FW = f"http://127.0.0.1:{site.server_port}/"
good = firmware("trimui.7z", S + "/trimui")
write("bin/7z", f"""#!/bin/sh
echo "7z $*" >> {S}/calls
[ "$1 $2 $3 $5 $6" = "x -y -so -r *.awimg" ] || exit 2
exec tail -c +3 "$4"
""", 0o755)
write("bin/ldd", """#!/bin/sh
[ -e "$LD_LIBRARY_PATH/libxr.so.1" ] || printf '\\tlibxr.so.1 => not found\\n'
printf '\\tlibc.so.6 => /lib/libc.so.6 (0x0)\\n\\tlibodd.so.2 => not found\\n'
""", 0o755)
write("bin/dbus-daemon", f"#!/bin/sh\necho \"dbus-daemon $*\" >> {S}/calls\n"
                         f"exec {REAL_BUS} --config-file={S}/bus.conf --fork\n", 0o755)
write("bin/dbus-uuidgen", "#!/bin/sh\n", 0o755)
for prog, name in (("bluetoothd", "org.bluez"), ("bluealsa", "org.bluealsa")):    # (each just takes its name)
    write("bin/" + prog, f"""#!{sys.executable}
import os, sys, time
sys.path.insert(0, {LIB!r})
if "--help" in sys.argv:
    print("  --sbc-quality=MODE\\n  --keep-alive=SEC")
    sys.exit(0)
open({S + "/calls"!r}, "a").write(" ".join([{prog!r}] + sys.argv[1:]) + "\\n")
if {prog!r} == "bluetoothd" and os.path.exists({S + "/slow"!r}):
    if "-n" in sys.argv:
        sys.exit("Name already in use")               # (the system's own is starting: that one will have the name)
    time.sleep(0.7)
import brick_bus
bus = brick_bus.Bus()
bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", "su", ({name!r}, 0))
time.sleep(300)
""", 0o755)
os.environ["PATH"] = S + "/bin:" + os.environ["PATH"]
os.environ["PIETATO_BRICK_FIRMWARE"] = f"{FW}trimui.7z {good}"
T.TOOLS["PATH"] = os.environ["PATH"] + ":/usr/sbin:/sbin"
T.BUS, T.OTHERS, T.PROGRAM, T.BLUEZ = S + "/bus", (S + "/none",), S + "/fw_xr829_bt.bin", (S + "/bin/bluetoothd",)
T.FIRMWARE, T.FIRMWARE_SUM, T.STAYS, T.AGAIN, T.INPUTS = FW + "trimui.7z", good, 0.3, 0, S + "/input.conf"
T.Radio.kernel_hid = staticmethod(lambda: True)
said = []


def radio():
    return T.Radio(lambda text, **k: said.append(text))


def calls():
    return read("calls").splitlines()


def lose_chip():
    os.kill(int(read("run/hciattach.pid")), 15)
    shutil.rmtree(S + "/class/hci0")
    time.sleep(0.2)


def kept():
    return sorted(os.listdir(S + "/kept")) if os.path.isdir(S + "/kept") else []


# ---- started ---------------------------------------------------------------------------------------------------------
r = radio()
check(f"Pietato starts, Bluetooth never turned on: nothing's started, nothing's downloaded; what the first time takes "
      f"is on its page ({r.why!r})", r.begin(False) is False and r.state == "off" and calls() == [] and sent == []
      and said == [] and "127 MB" in r.why)
write("pid", "99999999\n")                             # (a bus that ended with no goodbye)
going = []
real_sleep, watching = time.sleep, True


def watch():
    while watching:
        if not going or going[-1] != r.why:
            going.append(r.why)
        real_sleep(0.001)


t = threading.Thread(target=watch, daemon=True)
t.start()
up = r.begin()
watching = False
t.join()
check(f"turned on for the first time: it's on ({said})", up and r.state == "on" and r.why is None and len(said) == 3)
check(f"...TrimUI's firmware downloaded, going on from where it was cut off ({sent})",
      sent == [("/trimui.7z", 0), ("/trimui.7z", 3500000)])
check(f"...how it's going, said on the way ({[g for g in going if g][:4]} ... {len(going)})",
      "Bluetooth is starting" in going
      and any(re.fullmatch(r"Getting what its chip needs from TrimUI, once: \d+ of 16 MB", g or "") for g in going)
      and any("unpacking it, " in (g or "") for g in going))
check(f"...its hciattach kept, with the library it needs that isn't here, and nothing else of the download ({kept()})",
      kept() == ["hciattach", "libxr.so.1"] and read("kept/libxr.so.1") == "a library"
      and os.access(S + "/kept/hciattach", os.X_OK))
check("...run with the chip switched off and on first", f"hciattach -n ttyS1 xradio with {S}/kept, switch 1" in calls())
check("a pid a bus had left behind (the next wouldn't start by it): gone first", not os.path.exists(S + "/pid"))
check(f"the bus, BlueZ and BlueALSA started, once each, BlueALSA as it is on a Pi ({calls()})",
      sorted(c.split()[0] for c in calls()) == ["7z", "bluealsa", "bluetoothd", "dbus-daemon", "hciattach"]
      and "bluealsa -p a2dp-source --sbc-quality=medium --keep-alive=5" in calls())
check("up for a while, and the Brick with it: from now on it's started with Pietato",
      settled(lambda: "on" in kept(), 3))
n = len(calls())
r = radio()
check("Pietato opened again: all found running, nothing started twice",
      r.begin(False) and len(calls()) == n and "on" in kept())
lose_chip()
r = radio()
check(f"the Brick started again: Bluetooth's started with Pietato, nothing downloaded ({calls()[n:]}); not down as on "
      "while its chip's being started (a start that takes the Brick down isn't tried again by itself)",
      r.begin(False) and len(calls()) == n + 1 and ", on" not in calls()[-1] and len(sent) == 2
      and settled(lambda: "on" in kept(), 3))
r.keep_on(False)
lose_chip()
n = len(calls())
r = radio()
check("turned off, then Pietato opened again: it stays off", r.begin(False) is False and len(calls()) == n
      and "on" not in kept() and r.why is None)
r.begin()
r.keep_on(False)
time.sleep(0.6)
check("turned on, and off again at once: off the next time, too", "on" not in kept())
os.kill(int(read("run/bluetoothd.pid")), 9)
write("slow", "")
systems = subprocess.Popen([S + "/bin/bluetoothd"])    # (as the card's own start-up would, just before)
daemons.append(systems)
time.sleep(0.2)
r = radio()
check("a BlueZ the system's starting itself just then: that one's used", r.begin() and r.why is None)
os.unlink(S + "/slow")
r = radio()
r.lock.acquire()
check("being started already: not started twice over", r.begin() is False and r.state == "off")
r.lock.release()

# ---- a kernel with no part for keyboards and controllers -------------------------------------------------------------
CONF = """[General]
# Defaults to false (HIDP handled in HIDP kernel module)
#UserspaceHID=true

#LEAutoSecurity=true
"""
write("input.conf", CONF)
n = len(calls())
radio().begin()
check("the kernel has a part for keyboards and controllers: BlueZ's settings left alone",
      read("input.conf") == CONF and len(calls()) == n)
T.Radio.kernel_hid = staticmethod(lambda: False)
r = radio()
up = r.begin()
again = read("input.conf")
check(f"...it hasn't: BlueZ is told to do them itself ({again.splitlines()[2]}), and started again to hear it "
      f"({calls()[n:]})", up and again == CONF.replace("#UserspaceHID=true", "UserspaceHID=true")
      and [c.split()[0] for c in calls()[n:]] == ["bluetoothd"] and settled(lambda: systems.poll() is not None, 3))
radio().begin()
write("input.conf", "[General]\nIdleTimeout=30\n")
T.Radio.keyboards(r)
check("...once; and a settings file with no such line gets one", len(calls()) == n + 1
      and read("input.conf") == "[General]\nUserspaceHID=true\nIdleTimeout=30\n")
settled(lambda: not T.Radio.named("org.bluez"), 3)

# ---- what can go wrong -----------------------------------------------------------------------------------------------
lose_chip()
write("how", "bad")
T.UP, n = 2, len(calls())
r = radio()
up = r.begin()
hci = [c for c in calls()[n:] if c.startswith("hciattach")]
check(f"a chip that won't start: tried {len(hci)} times, off, and said ({r.why!r}; {said[-2]!r})", not up
      and len(hci) == T.TRIES == 3 and r.state == "off" and "didn't start" in r.why
      and "Initialization timed out" in said[-2] and "on" not in kept())
T.online, out = lambda: "the internet answers (1 ms)", io.StringIO()
with contextlib.redirect_stdout(out):
    T.one_at_a_time()
out = out.getvalue()
check(f"...gone through a step at a time: what's here, what each said, and no address in any of it "
      f"({len(out.splitlines())} lines)", "Initialization timed out" in out and "xradio_init (address)" in out
      and "AA:BB" not in out and "rfkill1: name ?, type bluetooth" in out and "Bluetooth isn't on" in out
      and "/lib/firmware/fw_xr829_bt.bin" in out)
os.rename(S + "/kept", S + "/kept.first")


def tries(**how):
    """TrimUI's program got, or tried to: (why it wasn't; what's kept). What's odd: in logged."""
    logged.clear()
    keep = {k: getattr(T, k) for k in how}
    for k, v in how.items():
        setattr(T, k, v)
    try:
        T.get(lambda what: None, logged.append)
        return None, kept()
    except T.CantGet as ex:
        return str(ex), kept()
    finally:
        for k, v in keep.items():
            setattr(T, k, v)


why, has = tries(FIRMWARE_SUM="0" * 64)
check(f"a download that isn't what it should be: thrown away, and said ({why!r})", "isn't TrimUI's firmware" in why
      and os.listdir(S + "/kept/getting") == [])
write("odd.7z", "7znot what's in it")
why, has = tries(FIRMWARE=FW + "odd.7z", FIRMWARE_SUM=hashlib.sha256(b"7znot what's in it").hexdigest())
check(f"...one that doesn't unpack to what it should ({why!r}; {logged})", why == "TrimUI's firmware isn't as it was"
      and len(logged) == 1 and "7z: it said nothing" in logged[0])
why, has = tries(FIRMWARE=FW + "nothing.7z")
check(f"...none there ({why!r})", why == "Couldn't download it (it said 404)")
why, has = tries(FIRMWARE="http://127.0.0.1:1/trimui.7z")
check(f"...nobody there ({why!r})", why.startswith("Couldn't download it (") and "refused" in why)
proxies = {k: os.environ.pop(k) for k in list(os.environ) if k.lower().endswith("_proxy")}
why, has = tries(FIRMWARE="http://pietato.invalid/trimui.7z")
os.environ.update(proxies)
check(f"...no internet ({why!r})", why == "Couldn't download it (no internet)")
os.rename(S + "/bin/7z", S + "/bin/not7z")
tools, T.TOOLS["PATH"] = T.TOOLS["PATH"], S + "/bin:/usr/sbin:/sbin"
why, has = tries()
os.rename(S + "/bin/not7z", S + "/bin/7z")
T.TOOLS["PATH"] = tools
check(f"...nothing to unpack it with ({why!r})", "7z isn't here" in why and "setup.sh" in why)
os.makedirs(S + "/other/usr/bin")
for f in ("hciattach", "hcitool", "btmon", "ls"):
    write(f"other/usr/bin/{f}", "#!/bin/sh\n# not for this chip\n", 0o755)
why, has = tries(FIRMWARE=FW + "other.7z", FIRMWARE_SUM=firmware("other.7z", S + "/other"))
check(f"...a firmware whose hciattach isn't for this chip: what there is instead is said ({why!r})",
      "(it has: btmon hciattach hcitool)" in why and "hciattach" not in has)
r, n = radio(), len(sent)
T.FIRMWARE, os.environ["PIETATO_BRICK_FIRMWARE"] = FW + "nothing.7z", f"{FW}nothing.7z {good}"
up = r.begin()
check(f"...and what Bluetooth's page says of it ({r.why!r})", not up and r.state == "off"
      and r.why == "Bluetooth needs a program of TrimUI's. Couldn't download it (it said 404)" and len(sent) > n)
n = len(sent)
T.OTHERS = (S + "/none", S + "/here")
shutil.copytree(S + "/trimui/usr/bin", S + "/here", symlinks=False)
shutil.copy(S + "/trimui/usr/lib/libxr.so.1.0", S + "/here/libxr.so.1")
os.unlink(S + "/how")
r = radio()
check(f"one that's been put on the Brick already: kept from there, nothing downloaded ({kept()})", r.begin()
      and len(sent) == n and {"hciattach", "libxr.so.1"} <= set(kept()))
T.BLUEZ = ()
r = radio()
up = r.begin()
check(f"no BlueZ put in: what to do about it ({r.why!r})", not up and "setup.sh" in r.why)
site.shutdown()
done()
