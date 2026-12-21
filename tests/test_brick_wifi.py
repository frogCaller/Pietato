"""A TrimUI Brick Pro's WiFi, from Pietato's own WiFi page (Settings > WiFi; the web page's), on a Brick that runs
Debian from a card of its own. That card has no NetworkManager, which is what Pietato asks everywhere else: its own
start-up runs TrimUI's wpa_supplicant with the networks in wifi.txt on its BRICK drive, and BusyBox's udhcpc for an
address. Pietato's page said so and did nothing (no networks to pick, none joined by name). Now the Brick's setup.sh
puts in brick_wifi.py, which answers what Pietato asks of nmcli, in nmcli's own words, the card's way.

Tried here on a pretend card (tests/fixtures/brick: a wpa_supplicant that answers on its control socket word for
word as a real one does and joins the networks of a pretend neighbourhood, a BusyBox, an iw) with the card's own
reader of wifi.txt, as it is on the card, to say what the card would make of the file afterwards:
wifi.txt kept as the card reads it (its example's place taken, a PC's line ends and every other line left, a
password changed where it is, one the card would stop at made a comment); a name as wpa_supplicant writes it; the
key a password makes (the standard's own example). A card just flashed, where nothing has started WiFi: looking for
networks starts wpa_supplicant as the card would have, and lists them: the strongest of a name, the one it's on,
none that hide their name, all of a crowded place (more than one of its answers holds). Joining one: its password
goes as its key, never as typed; joined and given an address, it's in wifi.txt and the Brick would join it by itself
next time (the card's reader, then the pretend wpa_supplicant started from what it wrote); a wrong password, one
that's out of range, one that hands out no address: said as Pietato says them, nothing kept, and the network it was
on joined again with its address asked for afresh. One that hides its name, by name. An open one. A kept one again,
and with a new password. Kinds the Brick's WiFi can't join, said before trying. Forgetting one. WiFi off and on,
kept off across Pietato starting again. No hotspot of its own. Then Pietato's real WiFi page over it, and the
Brick's helper's own lines: the card's WiFi where there's such a card, spruce's words where spruce runs the Brick."""
import ast, hashlib, json, os, re, shutil, signal, stat, subprocess, sys, tempfile, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
ROOT = os.environ.get("PITATO_ROOT", ROOT)
S = SP + "/t_brick_wifi"
shutil.rmtree(S, ignore_errors=True)
SHORT = tempfile.mkdtemp(prefix="pbw")                 # (its /run and /tmp: a socket's place can't be a long one)
CARD, RUN, TMP, P, LIB = S + "/card", SHORT + "/r", SHORT + "/t", S + "/pretend", S + "/lib"
TXT = S + "/drive/wifi.txt"
for d in (CARD + "/bin", CARD + "/trimui", RUN, TMP, P, LIB, S + "/drive", S + "/sys/wlan0/phy80211", S + "/home/u"):
    os.makedirs(d)
os.environ["PRETEND_BRICK"] = P
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def until(cond, secs=8.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.03)
    return bool(cond())


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return default


def lines(path):
    return read(path).splitlines()


def txt():
    """wifi.txt, byte for byte."""
    with open(TXT, "rb") as f:
        return f.read()


setup = open(ROOT + "/trimui-brick-pro/setup.sh").read()
module = re.search(r"<<'BRICKWIFI'\n(.*?\n)BRICKWIFI\n", setup, re.S)
check("the Brick's setup.sh puts in brick_wifi.py, beside its helper",
      module is not None and 'cat > "$BRICK_LIB/brick_wifi.py" <<\'BRICKWIFI\'' in setup)
if module is None:
    shutil.rmtree(SHORT, ignore_errors=True)
    print("FAILED 1")
    sys.exit(1)
open(LIB + "/brick_wifi.py", "w").write(module.group(1))
sys.path.insert(0, LIB)
import brick_wifi as W  # noqa: E402

# the pretend card: its pieces where a real one has them (/opt/brick), each a pretend
for name, place in (("wpa_supplicant", "/trimui/wpa_supplicant"), ("iw", "/trimui/iw"), ("busybox", "/bin/busybox")):
    text = open(f"{SP}/brick/{name}").read()
    if text.startswith("#!/usr/bin/env python3"):
        text = "#!" + sys.executable + text[len("#!/usr/bin/env python3"):]
    open(CARD + place, "w").write(text)
    os.chmod(CARD + place, 0o755)
open(CARD + "/udhcpc.sh", "w").write("#!/bin/sh\nexit 0\n")
EXAMPLE = ("# Put your Wi-Fi in here, after each =  Then put the card in the Brick.\r\n"
           "name=YOUR WIFI NAME\r\npassword=YOUR WIFI PASSWORD\r\n")      # (wifi.txt as the card comes)


# ---- the card's own reader of wifi.txt (/opt/brick/wifi.py, on the card), as it is: what the card makes of the file --
def card_reads(text):
    out, name = [], None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (x.strip() for x in line.split("=", 1))
        key = key.lower()
        if key in ("name", "ssid", "network"):
            name = value
            out.append([value, ""])
        elif key in ("password", "pass", "psk", "key") and name is not None:
            out[-1][1] = value
    return [(n, p) for n, p in out if n and n != "YOUR WIFI NAME"]


def card_conf(raw):
    """What the card starts wpa_supplicant with, from wifi.txt's bytes; or (None, why it starts no WiFi)."""
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    nets = card_reads(text)
    if not nets:
        return None, "put your Wi-Fi's name and password in wifi.txt on the BRICK drive"
    out = [f"ctrl_interface={RUN}/wpa\nupdate_config=0"]
    for name, password in nets:
        ssid = name.encode()
        if password:
            if not 8 <= len(password.encode()) <= 64:
                return None, f"the password for {name} should be 8 letters or more"
            key = password.lower() if len(password) == 64 else hashlib.pbkdf2_hmac(
                "sha1", password.encode(), ssid, 4096, 32).hex()
            how = f"psk={key}"
        else:
            how = "key_mgmt=NONE"
        out.append(f"network={{\n  ssid={ssid.hex()}\n  scan_ssid=1\n  {how}\n}}")
    return "\n".join(out) + "\n", ""


# ---- wifi.txt, kept as the card reads it --------------------------------------------------------------------------
new, was = W.changed(EXAMPLE, "Kitchen", "blueberry pie")
check(f"a first network kept in wifi.txt as the card comes: in its example's place, the card's own line ends and its "
      f"first line left ({new!r})",
      new == EXAMPLE.splitlines()[0] + "\r\nname=Kitchen\r\npassword=blueberry pie\r\n" and not was
      and card_reads(new) == [("Kitchen", "blueberry pie")])
two, _ = W.changed(new, "Den: 5 \\ café", "tea and toast")
three, _ = W.changed(two, "Springfield Library", "")
check(f"...a second and an open third: at the end, each as the card reads it ({card_reads(three)})",
      three.startswith(new) and three.endswith("name=Springfield Library\r\n")
      and card_reads(three) == [("Kitchen", "blueberry pie"), ("Den: 5 \\ café", "tea and toast"),
                                ("Springfield Library", "")])
mine = "# home\nname=Kitchen\n# its password, from the box\npassword=old one here\n\nssid = Den\nkey = tea and toast\n"
again, was = W.changed(mine, "Kitchen", "a new one now")
check("a kept one's new password: changed where it is, every other line as it was (a file with Linux's line ends, "
      "notes of your own, the card's other words for a name and a password)",
      was and again == "# home\nname=Kitchen\npassword=a new one now\n# its password, from the box\n\nssid = Den\n"
      "key = tea and toast\n" and card_reads(again) == [("Kitchen", "a new one now"), ("Den", "tea and toast")])
twice = "name=Kitchen\npassword=one of them\nname=Den\npassword=tea and toast\nname=Kitchen\npassword=the other one\n"
once, _ = W.changed(twice, "Kitchen", "the right one")
check(f"one that's in the file twice: once after ({card_reads(once)})",
      card_reads(once) == [("Kitchen", "the right one"), ("Den", "tea and toast")])
gone, was = W.changed(again, "Kitchen", None)
check(f"forgotten: its lines gone, the rest as it was ({gone!r})",
      was and gone == "# home\n# its password, from the box\n\nssid = Den\nkey = tea and toast\n"
      and W.changed(gone, "Kitchen", None) == (gone, False))
stops = "name=Attic\npassword=short\nname=Den\npassword=tea and toast\n"
check(f"a line the card stops at (a password under 8 letters: it starts no WiFi at all, as it is: "
      f"{card_conf(stops.encode())[1]!r})", card_conf(stops.encode())[0] is None)
fixed, _ = W.changed(stops, "Kitchen", "blueberry pie")
check(f"...made a comment when something's kept, so the card starts WiFi next time ({fixed!r})",
      fixed == "# name=Attic\n# password=short\nname=Den\npassword=tea and toast\nname=Kitchen\n"
      "password=blueberry pie\n"
      and card_conf(fixed.encode())[0] is not None)
long_name = "name=" + "x" * 33 + "\npassword=whatever it is\n"
check("...and a name wpa_supplicant wouldn't start with (over 32 letters) too",
      W.changed(long_name, "Den", "tea and toast")[0].startswith("# name=" + "x" * 33 + "\n# password="))
check("the same network's own bad line isn't kept as a comment: it's what's being put right",
      W.changed(stops, "Attic", "long enough now")[0] == "name=Attic\npassword=long enough now\nname=Den\n"
      "password=tea and toast\n")
check("an empty file, or none: the network, with a PC's line ends",
      W.changed("", "Kitchen", "blueberry pie")[0] == "name=Kitchen\r\npassword=blueberry pie\r\n")
saved_16 = "\ufeffname=Kitchen\r\npassword=blueberry pie\r\n".encode("utf-16-le")
check("a file a PC's Notepad saved as UTF-16: read as the card reads it",
      card_reads(W.decoded(saved_16)) == [("Kitchen", "blueberry pie")]
      and [(x["name"], x["password"]) for x in W.entries(W.decoded(saved_16))] == [("Kitchen", "blueberry pie")])
whys = {n: W.why_not(*a) for n, a in {
    "fine": ("Kitchen", "blueberry pie"), "open": ("Kitchen", ""), "a key": ("Kitchen", "ab" * 32),
    "no name": ("", "blueberry pie"), "long name": ("x" * 33, ""), "spaces": (" Kitchen", ""),
    "the example": ("YOUR WIFI NAME", ""), "short": ("Kitchen", "1234567"), "long": ("Kitchen", "x" * 64),
    "password spaces": ("Kitchen", "blueberry pie ")}.items()}
check(f"what can't be joined and kept is said before it's tried ({whys})",
      [k for k, v in whys.items() if not v] == ["fine", "open", "a key"]
      and whys["short"] == "A WiFi password is 8 to 63 letters" and "wifi.txt" in whys["spaces"])

# ---- wpa_supplicant's words, and the key a password makes ----------------------------------------------------------
check("a name as wpa_supplicant writes it (a real one's own writing of: Den Wi-Fi \"é\" \\ :x): its bytes",
      W.plain('Den Wi-Fi \\"\\xc3\\xa9\\" \\\\ :x') == 'Den Wi-Fi "é" \\ :x'.encode()
      and W.plain("tab\\there\\n\\e") == b"tab\there\n\x1b" and W.plain("plain") == b"plain")
check("...one that isn't text, or has spaces at its ends: not one for the list (wifi.txt couldn't keep it)",
      W.shown(b"Kitchen") == "Kitchen" and W.shown("café".encode()) == "café" and W.shown(b"\xff\xfe") is None
      and W.shown(b" Lobby ") is None and W.shown(b"") is None)
check("the key a password makes: the WiFi standard's own example (the network IEEE, the password: password)",
      W.key_of("IEEE", "password") == "f42c6fc52df0ebef9ebb4b90b38a5f902e83fe1b135a70e23aed762e9710a12e"
      and W.key_of("IEEE", "AB" * 32) == "ab" * 32)
check("how strong, as Pietato's bars take it; and what a network's protected with, in NetworkManager's words",
      [W.strength(x) for x in ("-40", "-50", "-63", "-75", "-88", "-100", "70", "?")]
      == [100, 100, 74, 50, 24, 1, 70, 0]
      and [W.locked(f) for f in ("[WPA2-PSK-CCMP][ESS]", "[WPA-PSK-TKIP][WPA2-PSK-CCMP][ESS]", "[ESS]", "[WEP][ESS]",
                                 "[WPA2-EAP-CCMP][ESS]", "[WPA2-SAE-CCMP][ESS]")]
      == ["WPA2", "WPA2 WPA1", "", "WEP", "WPA2 802.1X", "WPA3 WPA2"])


# ---- the pretend card, and its neighbourhood ----------------------------------------------------------------------
def bss(n, ssid, level, password="", flags=None, **more):
    return dict({"bssid": f"02:11:22:33:44:{n:02x}", "freq": 2412 + 5 * (n % 11), "level": level, "ssid": ssid,
                 "flags": flags or ("[WPA2-PSK-CCMP][ESS]" if password else "[ESS]"), "password": password,
                 "address": f"10.0.0.{n}"}, **more)


KITCHEN = bss(1, "Kitchen", -48, "blueberry pie")
KITCHEN_NOW = dict(KITCHEN, password="cherry pie now")          # (its password changed on the router, later on)
KITCHEN_FAR = bss(2, "Kitchen", -81, "blueberry pie")
DEN = bss(3, "Den: 5 \\ café", -63, "tea and toast")
LIBRARY = bss(4, "Springfield Library", -70)
PORTLAND = bss(5, "Portland", -55, "rose city 123", hides=True)
ATTIC = bss(6, "Attic", -60, "upstairs1", address="")
GARAGE = bss(7, "Garage", -66, "never mind it", flags="[WPA2-SAE-CCMP][ESS]")
SHED = bss(8, "Shed", -72, "", flags="[WEP][ESS]")
OFFICE = bss(9, "Office", -74, "never mind it", flags="[WPA2-EAP-CCMP][ESS]")
LOBBY = bss(10, " Lobby ", -50)
AROUND = [KITCHEN_FAR, DEN, KITCHEN, LIBRARY, PORTLAND, ATTIC, GARAGE, SHED, OFFICE, LOBBY]
AROUND_NOW = [KITCHEN_NOW, DEN, LIBRARY, PORTLAND, ATTIC, GARAGE, SHED, OFFICE]


def air(around, scan=0.2):
    with open(P + "/air.json.new", "w") as f:
        json.dump({"scan": scan, "bss": around}, f)
    os.replace(P + "/air.json.new", P + "/air.json")


def asked(since=0):
    return lines(P + "/asked")[since:]


def calls(since=0):
    return lines(P + "/busybox.calls")[since:]


def pids(name):
    return [int(x) for x in lines(f"{P}/{name}.pids") if x.strip().isdigit()]


def alive(pid):
    try:
        return "Z" not in read(f"/proc/{pid}/stat").rsplit(")", 1)[1].split()[0]
    except IndexError:
        return False


class Wifi(W.Wifi):
    """(This machine's own WiFi isn't asked anything: the pretend card's address and radio, where its BusyBox has
    them.)"""
    def address(self):
        return read(P + "/address").strip()

    def up(self):
        return read(P + "/radio").strip() == "up"


kept = {"on": True}
said = []
card = W.Card(home=CARD, txt=TXT, run=RUN, tmp=TMP, net=S + "/sys")
w = Wifi(card, kept=[lambda: kept["on"], lambda on: kept.update(on=on)], say=said.append)
W.SCAN_SECS, W.JOIN_SECS, W.ADDRESS_SECS = 6.0, 10.0, 6.0
FIELDS = ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "yes"]


def table(out):
    """nmcli -t's lines, as Pietato reads them."""
    sys.path.insert(0, ROOT)
    from pitato.system import nm_fields
    return [nm_fields(ln) for ln in out.splitlines()]


def status():
    """How wpa_supplicant is: (its state, the network it's on, [(each network it has, its flags)])."""
    with w.ctrl() as c:
        st = w.status(c)
        return st.get("wpa_state"), W.plain(st.get("ssid", "")).decode(), [(s.decode(), f) for _, s, f in w.known(c)]


def on(name, secs=8.0):
    """It's on that network (waited for)."""
    return until(lambda: status()[:2] == ("COMPLETED", name), secs)


def mine(pid):
    """A process this test's pretend card started (a pretend wpa_supplicant, a pretend udhcpc), still there."""
    said_it_is = read(f"/proc/{pid}/cmdline").replace("\0", " ")
    return alive(pid) and ("udhcpc" in said_it_is or CARD in said_it_is)


try:
    # ---- a card just flashed: nothing in its wifi.txt, so the card started no WiFi ------------------------------
    open(TXT, "wb").write(EXAMPLE.encode())
    air(AROUND)
    check(f"such a card is told by its own pieces (here: {card.here()}; a Debian without them: "
          f"{W.Card(home=S + '/nowhere').here()}); its WiFi's name: {w.dev}",
          card.here() and not W.Card(home=S + "/nowhere").here() and w.dev == "wlan0")
    for d in ("p2p0", "wlan1"):                        # (a driver that makes more than the one)
        os.makedirs(f"{S}/sys2/{d}/phy80211")
    two = W.Card(home=CARD, txt=TXT, run=S + "/run2", tmp=TMP, net=S + "/sys2")
    first = two.device()
    os.makedirs(S + "/sys2/wlan0/phy80211")
    card_own = two.device()
    os.makedirs(S + "/run2/wpa")
    open(S + "/run2/wpa/wlan1", "w").close()
    check(f"a WiFi with more than one name: wlan0, which the card's start-up starts ({card_own}; none of that name: "
          f"the first, {first}); or the one its wpa_supplicant is running for ({two.device()}); none at all: wlan0",
          (first, card_own, two.device()) == ("p2p0", "wlan0", "wlan1")
          and W.Card(home=CARD, net=S + "/nowhere").device() == "wlan0")
    check(f"the card as it comes starts no WiFi ({card_conf(EXAMPLE.encode())[1]!r}): none running, no networks kept",
          card_conf(EXAMPLE.encode())[0] is None and not w.ctrl_there()
          and w.nm(["-t", "-f", "NAME,TYPE", "connection", "show"], 10) == (True, "", "")
          and w.nm(["radio", "wifi"], 10) == (True, "enabled\n", ""))
    t0 = time.monotonic()
    ok, out, err = w.nm(FIELDS, 30)
    took = time.monotonic() - t0
    began = [json.loads(x) for x in lines(P + "/started")]
    check(f"looking for networks there starts wpa_supplicant as the card would have ({began and began[0]['args']}), "
          f"with TrimUI's own libraries, and settings only root reads ({began and began[0]['mode']}) that say where "
          f"its control socket goes and name no network",
          ok and len(began) == 1 and began[0]["args"] == ["-D", "nl80211", "-i", "wlan0", "-c", RUN + "/wpa.conf"]
          and began[0]["libs"] == CARD + "/trimui" and began[0]["mode"] == "0o600"
          and began[0]["conf"] == f"ctrl_interface={RUN}/wpa\nupdate_config=0\n")
    until(lambda: any(c.startswith("udhcpc") for c in calls()))
    check(f"...the radio up first, its power saving off as the card has it ({lines(P + '/iw.calls')}), and an address "
          f"asked for as the card asks ({[c for c in calls() if c.startswith('udhcpc')]})",
          calls()[0] == "ifconfig wlan0 up"
          and lines(P + "/iw.calls") == [f"dev wlan0 set power_save off [{CARD}/trimui]"]
          and [c.split()[:13] for c in calls() if c.startswith("udhcpc")]
          == [f"udhcpc -i wlan0 -b -S -t 5 -T 3 -A 10 -p {RUN}/udhcpc.wlan0.pid".split()]
          and any(c.endswith(f" -s {CARD}/udhcpc.sh") and " -x hostname:" in c for c in calls()))
    rows = table(out)
    check(f"...and the networks around are listed as nmcli lists them, in {took:.1f} s ({len(rows)}): one of a name "
          f"(the stronger Kitchen), none that hides its name, none wifi.txt couldn't keep; a name with a colon and "
          f"a backslash whole",
          [r[1] for r in rows] == ["Kitchen", "Attic", "Den: 5 \\ café", "Garage", "Springfield Library", "Shed",
                                   "Office"]
          and rows[0] == [" ", "Kitchen", "100", "WPA2"] and rows[4] == [" ", "Springfield Library", "60", ""]
          and all(len(r) == 4 for r in rows) and took < 8)
    check("...wpa_supplicant asked to look, the look waited for, and what it found read after",
          [a for a in asked() if a in ("ATTACH", "SCAN", "SCAN_RESULTS")] == ["ATTACH", "SCAN", "SCAN_RESULTS"])
    n0 = len(asked())
    ok, out, _ = w.nm(["-t", "-f", "SSID", "device", "wifi", "list"], 20)
    check("...asked again for what it last found (no new look): the same names, nothing looked for",
          ok and [r[0] for r in table(out)][:2] == ["Kitchen", "Attic"] and "SCAN" not in asked(n0))

    # a crowded place: more networks than one of wpa_supplicant's answers holds
    crowd = [bss(20 + i, f"Flat {i:03d} with a long name", -60 - i % 30, "whatever it is") for i in range(90)]
    air(crowd + [bss(15, "Kitchen", -90, "blueberry pie")])
    ok, out, _ = w.nm(FIELDS, 30)
    with w.ctrl() as c:
        fits = len(c.ask("SCAN_RESULTS").splitlines()) - 1
    names = [r[1] for r in table(out)]
    check(f"a crowded place (91 networks; one answer of wpa_supplicant's holds {fits}): all of them listed, the last "
          f"and weakest too", ok and fits < 91 and len(names) == 91 and names[-1] == "Kitchen"
          and names[0] == "Flat 000 with a long name")
    air(AROUND, scan=0.8)
    with w.ctrl() as c:                                # (wpa_supplicant looking already, of its own accord)
        first = c.ask("SCAN")
    n0, t0 = len(asked()), time.monotonic()
    ok, out, _ = w.nm(FIELDS, 30)
    took = time.monotonic() - t0
    busy = "FAIL-BUSY" if "SCAN" in asked(n0) else ""
    check(f"asked to look while wpa_supplicant's looking already ({first}; it says it's busy): that look's waited for "
          f"({took:.1f} s), and what it found is listed", ok and first == "OK" and busy and 0.4 < took < 8
          and [r[1] for r in table(out)][:2] == ["Kitchen", "Attic"])
    air(AROUND)

    # ---- joining one --------------------------------------------------------------------------------------------
    n0, c0 = len(asked()), len(calls())
    ok, out, err = w.nm(["device", "wifi", "connect", "Kitchen", "password", "blueberry pie"], 60)
    sets = [a for a in asked(n0) if a.startswith("SET_NETWORK")]
    key = W.key_of("Kitchen", "blueberry pie")
    check(f"a network picked and its password typed: joined ({status()[:2]}), with an address ({w.address()})",
          ok and status()[:2] == ("COMPLETED", "Kitchen") and w.address() == "10.0.0.1")
    check(f"...told to wpa_supplicant by its name's bytes and the key its password makes, to be asked for by name "
          f"({[s.split(' ', 2)[2][:24] for s in sets]}); the password itself in nothing it's asked, and in nothing "
          f"said in Pietato's log",
          sets == [f"SET_NETWORK 0 ssid {b'Kitchen'.hex()}", "SET_NETWORK 0 scan_ssid 1", f"SET_NETWORK 0 psk {key}"]
          and "blueberry" not in read(P + "/asked") and "blueberry" not in " ".join(said))
    check(f"...its address asked for afresh once it's joined: the one before let go of first ({calls(c0)[:2]})",
          calls(c0)[0] == "ifconfig wlan0 0.0.0.0" and calls(c0)[1].startswith("udhcpc -i wlan0 "))
    check(f"...and kept in wifi.txt, in its example's place ({txt()!r}); Pietato has it as a network it keeps",
          txt() == (EXAMPLE.splitlines()[0] + "\r\nname=Kitchen\r\npassword=blueberry pie\r\n").encode()
          and w.nm(["-t", "-f", "NAME,TYPE", "connection", "show"], 10)[1] == "Kitchen:802-11-wireless\n"
          and w.nm(["-g", "802-11-wireless.ssid", "connection", "show", "Kitchen"], 10)[1] == "Kitchen\n")
    ok, out, _ = w.nm(FIELDS, 30)
    check(f"the list after: the one it's on first, and marked ({table(out)[0]})", table(out)[0][:2] == ["*", "Kitchen"])

    # a wrong password
    n0, c0, before_txt = len(asked()), len(calls()), txt()
    ok, out, err = w.nm(["device", "wifi", "connect", "Den: 5 \\ café", "password", "coffee and toast"], 60)
    from pitato.system import nm_why  # noqa: E402
    check(f"a wrong password for another: not joined, said in the words Pietato knows ({err!r}: {nm_why(err)!r})",
          not ok and nm_why(err) == "Wrong password?")
    check(f"...the network it was on is joined again, its address as it was ({on('Kitchen') and status()[:2]}, "
          f"{w.address()})", on("Kitchen") and w.address() == "10.0.0.1")
    check(f"...nothing kept (wifi.txt as it was), nothing of it left in wpa_supplicant ({status()[2]}), no address "
          f"asked for ({calls(c0)})", txt() == before_txt and status()[2] == [("Kitchen", "[CURRENT]")]
          and calls(c0) == [])

    # one that isn't around
    ok, out, err = w.nm(["device", "wifi", "connect", "Sam's phone", "password", "whatever it is"], 60)
    check(f"one that isn't in range: said so ({err!r}: {nm_why(err)!r}), nothing kept, back on its own",
          not ok and nm_why(err) == "That network isn't in range" and txt() == before_txt
          and on("Kitchen"))

    # one that hides its name, by name (Other network…)
    ok, out, err = w.nm(["device", "wifi", "connect", "Portland", "password", "rose city 123", "hidden", "yes"], 60)
    check(f"one that hides its name, joined by its name ({status()[:2]}, {w.address()}): kept after the first, and "
          f"the first still one wpa_supplicant may join ({status()[2]})",
          ok and status()[:2] == ("COMPLETED", "Portland") and w.address() == "10.0.0.5"
          and card_reads(read(TXT)) == [("Kitchen", "blueberry pie"), ("Portland", "rose city 123")]
          and status()[2] == [("Kitchen", ""), ("Portland", "[CURRENT]")])

    # an open one
    ok, out, err = w.nm(["device", "wifi", "connect", "Springfield Library"], 60)
    check(f"an open one: joined ({status()[:2]}), kept with no password line",
          ok and status()[:2] == ("COMPLETED", "Springfield Library")
          and txt().endswith(b"password=rose city 123\r\nname=Springfield Library\r\n")
          and card_reads(read(TXT))[-1] == ("Springfield Library", "")
          and "SET_NETWORK 2 key_mgmt NONE" in asked())

    # one that hands out no address
    n0, c0, before_txt = len(asked()), len(calls()), txt()
    W.ADDRESS_SECS = 1.0
    ok, out, err = w.nm(["device", "wifi", "connect", "Attic", "password", "upstairs1"], 60)
    W.ADDRESS_SECS = 6.0
    check(f"one that takes the password and hands out no address: not joined ({err!r}), not kept",
          not ok and "no address" in err and txt() == before_txt
          and "Attic" not in [n for n, _ in status()[2]])
    back = on("Springfield Library") and until(lambda: w.address() == "10.0.0.4")
    check(f"...back on the one it was on (not the strongest it keeps), with its address asked for again "
          f"({status()[:2]}, {w.address()}: {[c.split()[0] for c in calls(c0)]})",
          back and [c.split()[0] for c in calls(c0)] == ["ifconfig", "udhcpc", "ifconfig", "udhcpc"])

    # a kept one, picked again: its password's the one kept
    n0 = len(asked())
    ok, out, err = w.nm(["connection", "up", "id", "Kitchen"], 60)
    check(f"a kept one picked again: joined with the password that's kept ({status()[:2]}), once in wpa_supplicant "
          f"after ({status()[2]}), wifi.txt as it was",
          ok and status()[:2] == ("COMPLETED", "Kitchen") and txt() == before_txt
          and sorted(n for n, _ in status()[2]) == ["Kitchen", "Portland", "Springfield Library"]
          and any(a.endswith("psk " + key) for a in asked(n0)))
    ok, out, err = w.nm(["connection", "up", "id", "Sam's phone"], 60)
    check(f"...one that isn't kept: said ({err!r})", not ok and "unknown connection" in err)

    # its password changed on the router: the old one's refused, the new one typed
    air(AROUND_NOW)
    w.nm(["connection", "up", "id", "Portland"], 60)
    ok, out, err = w.nm(["connection", "up", "id", "Kitchen"], 60)
    check(f"a kept one whose password's been changed: the kept one's refused ({nm_why(err)!r}), it's still kept as it "
          f"was, and it's back on the one it was on ({on('Portland') and status()[:2]})",
          not ok and nm_why(err) == "Wrong password?" and dict(card_reads(read(TXT)))["Kitchen"] == "blueberry pie"
          and on("Portland") and sorted(n for n, _ in status()[2]) == ["Kitchen", "Portland", "Springfield Library"])
    ok, out, err = w.nm(["device", "wifi", "connect", "Kitchen", "password", "cherry pie now"], 60)
    check(f"...the new one typed: joined, changed where it was in wifi.txt ({card_reads(read(TXT))}), and the one "
          f"with the old password gone from wpa_supplicant ({status()[2]})",
          ok and status()[:2] == ("COMPLETED", "Kitchen")
          and card_reads(read(TXT)) == [("Kitchen", "cherry pie now"), ("Portland", "rose city 123"),
                                        ("Springfield Library", "")]
          and sorted(n for n, _ in status()[2]) == ["Kitchen", "Portland", "Springfield Library"])

    # kinds the Brick's WiFi can't join: said before anything's tried
    w.nm(FIELDS, 30)
    n0 = len(asked())
    cant = {n: w.nm(["device", "wifi", "connect", n, "password", "never mind it"], 60) for n in
            ("Garage", "Shed", "Office")}
    check(f"WPA3 alone, WEP, and one that wants a sign-in name too: each said, and none tried "
          f"({[e for _, _, e in cant.values()]})",
          all(not ok for ok, _, _ in cant.values()) and "WPA3" in cant["Garage"][2] and "WEP" in cant["Shed"][2]
          and "sign-in" in cant["Office"][2] and not any(a.startswith(("ADD_NETWORK", "SELECT")) for a in asked(n0)))
    ok, out, err = w.nm(["device", "wifi", "connect", "Den: 5 \\ café"], 60)
    check(f"one with a password, and none given: {nm_why(err)!r}", not ok and nm_why(err) == "Wrong password?")
    ok, out, err = w.nm(["device", "wifi", "connect", "Den: 5 \\ café", "password", "short"], 60)
    check(f"a password too short to be one: said, nothing tried ({err!r})", not ok and "8 to 63" in err)

    # ---- the Brick turned off and on again: the card's own start-up, with wifi.txt as it is now ------------------
    with w.ctrl() as c:
        c.ask("TERMINATE")
    w.lease_stop()
    until(lambda: not os.path.exists(RUN + "/wpa/wlan0"))
    conf, why = card_conf(txt())
    check(f"wifi.txt as Pietato left it, read by the card's own reader: WiFi's started, with all three ({why!r})",
          conf is not None and conf.count("network={") == 3)
    air([PORTLAND, DEN])
    open(RUN + "/wpa.conf", "w").write(conf or "")
    subprocess.Popen([CARD + "/trimui/wpa_supplicant", "-D", "nl80211", "-i", "wlan0", "-c", RUN + "/wpa.conf"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    check(f"...and the Brick joins one of them by itself, a hiding one by its name "
          f"({until(w.ctrl_there) and on('Portland') and status()[:2]})", until(w.ctrl_there) and on("Portland"))
    air(AROUND_NOW)

    # ---- forgetting one -----------------------------------------------------------------------------------------
    c0 = len(calls())
    ok, out, err = w.nm(["connection", "delete", "id", "Portland"], 15)
    check(f"the one it's on, forgotten: out of wifi.txt ({[n for n, _ in card_reads(read(TXT))]}) and out of "
          f"wpa_supplicant, and another that's kept is joined ({on('Kitchen') and status()[:2]})",
          ok and [n for n, _ in card_reads(read(TXT))] == ["Kitchen", "Springfield Library"]
          and on("Kitchen") and "Portland" not in [n for n, _ in status()[2]])
    fresh = until(lambda: w.address() == "10.0.0.1")
    check(f"...its address asked for afresh ({w.address()})",
          fresh and [c.split()[0] for c in calls(c0)] == ["ifconfig", "udhcpc"])
    c0 = len(calls())
    ok, out, err = w.nm(["connection", "delete", "id", "Springfield Library"], 15)
    check("one it isn't on, forgotten: gone, and it stays where it is with its address",
          ok and [n for n, _ in card_reads(read(TXT))] == ["Kitchen"] and status()[:2] == ("COMPLETED", "Kitchen")
          and calls(c0) == [] and w.address() == "10.0.0.1")
    ok, out, err = w.nm(["connection", "delete", "id", "Springfield Library"], 15)
    check(f"...one that isn't kept: said ({err!r})", not ok and "unknown connection" in err)

    # ---- Pietato's own WiFi page over it ------------------------------------------------------------------------
    try:
        import evdev  # noqa: F401
    except ImportError:
        sys.path.insert(0, SP + "/evdevlib")
    sys.path.insert(0, TESTS)
    import pietato_all as g
    g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
    g.home_dir = lambda: S + "/home/u"
    g.wifi_quality = lambda: 62.0
    g.cpu_temp = lambda: 48.0
    g.nm = w.nm                                        # (as the Brick's helper puts it in, everywhere Pietato asks)
    m = g.Media()
    m.wifi_job("scan")
    nets = {n["ssid"]: n for n in m.wifi["nets"]}
    check(f"Settings > WiFi, opened: its networks ({len(nets)}), the one it's on first and marked, the kept one known "
          f"({m.wifi['saved']}), each with its bars and its lock",
          m.wifi["nets"][0]["ssid"] == "Kitchen" and m.wifi["nets"][0]["active"]
          and m.wifi["saved"] == {"Kitchen": "Kitchen"}
          and nets["Den: 5 \\ café"] == {"ssid": "Den: 5 \\ café", "signal": 74, "secure": True, "active": False}
          and not nets["Springfield Library"]["secure"] and m.wifi["status"] is None and m.wifi["radio"])
    m.set_page = "wifi"
    rows = m.settings_rows()
    check(f"...its rows: the switch, Hotspot, each network, and Other network… ({len(rows)})",
          [r[0] for r in rows[:2]] == ["radio", "hotspot"] and rows[-1][0] == "other"
          and [r[1] for r in rows[2:-1]] == [n["ssid"] for n in m.wifi["nets"]])
    m.wifi_job("connect", "Den: 5 \\ café", "tea and toast", False)
    check(f"a network picked there and its password typed: {m.msg!r}, and on the list after "
          f"({m.wifi['nets'][0]['ssid']})",
          m.msg == "Connected to Den: 5 \\ café" and m.wifi["nets"][0]["ssid"] == "Den: 5 \\ café"
          and m.wifi["nets"][0]["active"] and set(m.wifi["saved"]) == {"Kitchen", "Den: 5 \\ café"})
    m.wifi_job("connect", "Attic", "not its password", False)
    check(f"a wrong password there: {m.msg!r}; back on the one before",
          m.msg == "Attic: Wrong password?" and on("Den: 5 \\ café"))
    m.wifi_job("connect", "Portland", "rose city 123", True)
    check(f"Other network…, a hidden one by its name: {m.msg!r}", m.msg == "Connected to Portland"
          and status()[:2] == ("COMPLETED", "Portland"))
    m.wifi_job("connect", "Kitchen", None, False)
    check(f"a kept one picked: {m.msg!r}, with no password asked", m.msg == "Connected to Kitchen")
    m.wifi_job("forget", "Portland")
    check(f"Y on a kept one, twice: {m.msg!r} ({sorted(m.wifi['saved'])})",
          m.msg == "Forgot Portland" and sorted(m.wifi["saved"]) == ["Den: 5 \\ café", "Kitchen"])
    got = m.web_set_wifi({"do": "connect", "ssid": "Den: 5 \\ café"}, {})
    until(lambda: not m.wifi["busy"], 30)
    check(f"the web page's WiFi settings, a kept one picked there: {got}, then {m.wifi['said'][:2]}",
          got == {"ok": True} and m.wifi["said"][:2] == (True, "Connected to Den: 5 \\ café")
          and status()[:2] == ("COMPLETED", "Den: 5 \\ café"))

    # ---- off and on ---------------------------------------------------------------------------------------------
    c0 = len(calls())
    daemons = [p for p in pids("wpa") if alive(p)]
    leases = [p for p in pids("udhcpc") if alive(p)]
    m.wifi_job("radio", False)
    check(f"WiFi turned off there: wpa_supplicant ended, no address asked for any more, the radio down "
          f"({read(P + '/radio').strip()}), and kept off; the page has no networks",
          not kept["on"] and until(lambda: not any(alive(p) for p in daemons + leases)) and not w.ctrl_there()
          and read(P + "/radio").strip() == "down" and not w.address() and m.wifi["nets"] == []
          and not m.wifi["radio"] and calls(c0)[-2:] == ["ifconfig wlan0 0.0.0.0", "ifconfig wlan0 down"])
    check(f"...asked for its networks while it's off: said ({w.nm(FIELDS, 30)[2]!r}), and nothing started",
          w.nm(FIELDS, 30) == (False, "", "WiFi is off") and not w.ctrl_there()
          and w.nm(["device", "wifi", "connect", "Kitchen"], 60)[2] == "WiFi is off"
          and w.nm(["radio", "wifi"], 10)[1] == "disabled\n")
    n_started = len(lines(P + "/started"))
    m.wifi_job("radio", True)
    began = [json.loads(x) for x in lines(P + "/started")]
    check(f"turned on again: wpa_supplicant started with the networks kept ({began[-1]['conf'].count('network={')}), "
          f"written as the card's own reader writes them, and it joins one ({on('Kitchen') and status()[:2]}, "
          f"{w.address()})",
          kept["on"] and len(began) == n_started + 1 and began[-1]["conf"] == card_conf(txt())[0]
          and on("Kitchen") and until(lambda: w.address() == "10.0.0.1") and m.wifi["radio"]
          and len(m.wifi["nets"]) > 3)
    # a Pietato closed halfway through joining one: wpa_supplicant was left trying that one alone
    with w.ctrl() as c:
        c.ask(f"SELECT_NETWORK {w.known(c)[0][0]}")
    alone = [f for _, f in status()[2]]
    w.begin()
    check(f"a Pietato closed halfway through joining a network leaves wpa_supplicant trying that one alone ({alone}): "
          f"as Pietato next starts, every one it has may be joined again ({[f for _, f in status()[2]]})",
          "[DISABLED]" in alone and "[DISABLED]" not in [f for _, f in status()[2]] and len(alone) == 2)
    # the Brick turned on with WiFi kept off: the card starts it, and Pietato turns it off again as it starts
    kept["on"] = False
    daemons = [p for p in pids("wpa") if alive(p)]
    w.begin()
    check("WiFi left off, and the Brick turned on (the card's start-up starts WiFi each time): off again as Pietato "
          "starts", until(lambda: not any(alive(p) for p in daemons)) and not w.ctrl_there()
          and read(P + "/radio").strip() == "down" and "off, as it was left" in said[-1])
    n_calls = len(calls())
    w.begin()
    kept["on"] = True
    w.begin()
    check("...left on, or off already: nothing done", len(calls()) == n_calls and not w.ctrl_there())

    # ---- a hotspot of its own: not on the Brick -----------------------------------------------------------------
    from pitato import hotspot as HS  # noqa: E402
    made = w.nm(["connection", "add", "type", "wifi", "802-11-wireless.mode", "ap"], 20)
    check(f"a hotspot of its own: Pietato's told this WiFi can't make one ({HS.can_host('wlan0')}), and its other "
          f"questions are turned down in words ({made[2]!r})",
          HS.can_host("wlan0") is False and HS.host_off() == (True, "") and not made[0] and "hotspot" in made[2]
          and not w.nm(["connection", "modify", "id", HS.JOIN, "wifi-sec.psk", "whatever it is"], 15)[0]
          and not w.nm(["general", "status"], 5)[0])

    check(f"nothing of Pietato's is left where it talks to wpa_supplicant from ({os.listdir(TMP)})",
          os.listdir(TMP) == [])

    # ---- whatever goes wrong is said, never raised into Pietato -------------------------------------------------
    real = open(CARD + "/trimui/wpa_supplicant").read()
    open(CARD + "/trimui/wpa_supplicant", "w").write(
        "#!/bin/sh\necho 'Failed to read or parse configuration'\nexit 1\n")
    W.START_SECS = 0.6
    got = w.nm(FIELDS, 30)
    W.START_SECS = 8.0
    check(f"a wpa_supplicant that starts and stops: said, with where it says why ({got[2]!r}: "
          f"{read(RUN + '/wpa.log').strip()!r})",
          got == (False, "", f"The Brick's WiFi didn't start ({RUN}/wpa.log says why)")
          and "Failed to read" in read(RUN + "/wpa.log"))
    os.chmod(CARD + "/trimui/wpa_supplicant", 0o644)
    got = w.nm(FIELDS, 30)
    open(CARD + "/trimui/wpa_supplicant", "w").write(real)
    os.chmod(CARD + "/trimui/wpa_supplicant", 0o755)
    check(f"...one that can't be run: said ({got[2]!r})",
          got == (False, "", "The Brick's WiFi didn't start (Permission denied)"))
    shutil.rmtree(S + "/sys/wlan0")
    got = w.nm(FIELDS, 30)
    os.makedirs(S + "/sys/wlan0/phy80211")
    check(f"no WiFi there at all: {got[2]!r}", got == (False, "", "The Brick's WiFi isn't there"))

    # ---- the Brick's helper's own lines: which WiFi it is --------------------------------------------------------
    helper = setup[setup.index("<<'BRICK'\n") + 10:]
    tree = ast.parse(helper[:helper.index("\nBRICK\n") + 1])
    names = [getattr(n, "name", None) or (getattr(n.targets[0], "id", "") if isinstance(n, ast.Assign) else "")
             for n in tree.body]
    a, b = (names.index(x) if x in names else -1 for x in ("wifi_kept", "nm_here"))
    consts = {n.targets[0].id: n.value.value for n in tree.body if isinstance(n, ast.Assign)
              and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
    check(f"the helper has its WiFi's lines ({a} to {b} of {len(names)}), and no longer answers every question with "
          f"\"set up on the card\"", 0 < a < b and "everywhere(system.nm, nm_here)" in helper
          and "lambda args, timeout=20: (False" not in helper)

    class Told:
        """Media mode, as far as its settings go."""
        def __init__(self):
            self.kept = {}

        def setting(self, key):
            return self.kept.get(key)

        def set_setting(self, key, value):
            self.kept[key] = value

    def helper_wifi(spruce, there=True):
        logged = []
        ns = {"SPRUCE": spruce, "the_media": [], "WIFI_KEPT": consts.get("WIFI_KEPT"),
              "print": lambda *x, **k: logged.append(x),
              "NO_WIFI": "WiFi is spruce's here" if spruce else "WiFi is set up on the card"}
        was = W.Card.__init__.__defaults__
        W.Card.__init__.__defaults__ = (CARD if there else S + "/nowhere", TXT, RUN, TMP, S + "/sys")
        try:
            exec(compile(ast.Module(body=tree.body[a:b + 1], type_ignores=[]), "brick.py", "exec"), ns)
        finally:
            W.Card.__init__.__defaults__ = was
        return ns, logged

    if 0 < a < b:
        ns, logged = helper_wifi(False)
        told = Told()
        first = ns["nm_here"](["radio", "wifi"], 10)   # (before media mode's there: on)
        ns["the_media"].append(told)
        ns["wifi_keep"](False)
        off = (dict(told.kept), ns["nm_here"](["radio", "wifi"], 10), ns["wifi_kept"]())
        ns["wifi_keep"](True)
        check(f"on a card of Debian's own: Pietato's questions go to the card's WiFi ({first}); it's on till it's "
              f"turned off in Settings, which is kept as a setting of Pietato's ({off[0]})",
              ns["wifi"] is not None and first == (True, "enabled\n", "")
              and off == ({"brick_wifi": "Off"}, (True, "disabled\n", ""), False)
              and told.kept == {"brick_wifi": "On"} and ns["wifi_kept"]() is True and logged == [])
        ns, _ = helper_wifi(True)
        check(f"where spruce runs the Brick: its WiFi is spruce's, and said so as before "
              f"({ns['nm_here'](['radio', 'wifi'])[2]!r})",
              ns["wifi"] is None and ns["nm_here"](FIELDS, 30) == (False, "", "WiFi is spruce's here"))
        ns, _ = helper_wifi(False, there=False)
        check("a Debian that isn't such a card: as before", ns["wifi"] is None
              and ns["nm_here"](FIELDS, 30) == (False, "", "WiFi is set up on the card"))
finally:
    for name in ("wpa", "udhcpc"):                     # (what this test's pretend card started, and nothing else)
        for pid in pids(name):
            if mine(pid):
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass
    shutil.rmtree(SHORT, ignore_errors=True)

# ---- its README (its owner's to word: only what would send someone wrong is looked for in it) ----------------------
readme = open(ROOT + "/trimui-brick-pro/README.md").read()
lacks = [ln for ln in readme.split("\n") if ln.startswith("Not on the Brick")]
check(f"its README doesn't count Pietato's own WiFi settings among what the Brick lacks (it has them now: {lacks})",
      not any(re.search(r"own WiFi|WiFi (and hotspot )?settings|WiFi page", ln) for ln in lacks))
mode = stat.S_IMODE(os.stat(ROOT + "/trimui-brick-pro/setup.sh").st_mode)
check(f"its setup.sh can still be run as it is ({oct(mode)}), and nobody's WiFi is in its folder (no wifi.txt there)",
      mode & 0o111 and not os.path.exists(ROOT + "/trimui-brick-pro/wifi.txt"))
print("ALL OK" if all(ok_all) else f"FAILED {ok_all.count(False)}")
