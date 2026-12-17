"""The time, set by hand (Apps > Clock > START > Set the time: screens/timeset.py has its card).

A Pi has no clock that goes on while it's off: its time is the internet's, and the internet keeps it right. When a
Pietato shows the wrong time, what's wrong is nearly always where it thinks it is (its time zone: an SD card made from
an image is in London's, or in none at all, hours out anywhere else). So with the internet's time to be had, the hour
and the day you set say how far from the world's clock you are; the places that keep that time just now are listed,
and the one you pick is the machine's time zone from then on (set_zone): its summer time and all, the internet
keeping its minutes. With no internet to ask, and nothing here keeping the machine's clock right, the time you set
goes on the machine's clock as it is (set_clock), and into the clock chip of a machine that has one (keep_clock).

Everything here that changes the machine is a function of its own, by name, for the tests to put their own in place
of."""
import ctypes
import datetime
import os
import re
import shutil
import socket
import struct
import subprocess
import threading
import time

NTP_HOSTS = ("time.cloudflare.com", "time.google.com", "pool.ntp.org")   # the internet's clocks asked, all at once
NTP_PORT = 123
NTP_WAIT = 2.0               # seconds each has to answer
NTP_1900 = 2208988800        # seconds from 1900, where their time counts from, to 1970, where this machine's does
ZONEINFO = "/usr/share/zoneinfo"        # the machine's own list of time zones (tzdata)
ZONE_TABS = ("zone1970.tab", "zone.tab")   # ...its places, one for each set of rules still told apart (the first there)
COUNTRIES = "iso3166.tab"               # ...and the countries they're in
LOCALTIME = "/etc/localtime"            # the machine's time zone: a link to one of them
ZONE_NAME = "/etc/timezone"             # ...and its name beside it (Debian's way)
ZONE_OK = re.compile(r"[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+){0,2}")   # a time zone's name, as that list has them
CLOCK_OFF = 5.0              # the machine's clock this many seconds from the internet's, or more: put right with it
AHEAD = (-12 * 60, 14 * 60)  # minutes ahead of the world's clock (UTC) a place can be: from, to
DAY = 24 * 60
# where several places keep the same time, the one the list opens on (the first of these among them: big ones, so most
# people needn't move; the machine's own comes before any, if it's among them)
FIRST = ("America/Los_Angeles", "America/Denver", "America/Chicago", "America/New_York", "America/Sao_Paulo",
         "America/Halifax", "America/Anchorage", "Pacific/Honolulu", "America/Mexico_City", "America/Bogota",
         "America/Toronto", "America/Vancouver", "America/Argentina/Buenos_Aires", "America/Santiago",
         "Europe/London", "Europe/Paris", "Europe/Berlin", "Europe/Madrid", "Europe/Rome", "Africa/Lagos",
         "Europe/Athens", "Africa/Cairo", "Africa/Johannesburg", "Europe/Helsinki", "Europe/Kyiv", "Europe/Kiev",
         "Europe/Istanbul", "Europe/Moscow", "Asia/Riyadh", "Africa/Nairobi", "Asia/Dubai", "Asia/Karachi",
         "Asia/Kolkata", "Asia/Dhaka", "Asia/Bangkok", "Asia/Jakarta", "Asia/Shanghai", "Asia/Singapore",
         "Asia/Hong_Kong", "Asia/Manila", "Australia/Perth", "Asia/Tokyo", "Asia/Seoul", "Australia/Adelaide",
         "Australia/Sydney", "Australia/Brisbane", "Pacific/Auckland", "Pacific/Fiji")


# ---- the internet's time ---------------------------------------------------------------------------------------
def ntp_ask(host, wait=NTP_WAIT, port=NTP_PORT):
    """One of the internet's clocks, asked the time (SNTP): how far this machine's clock is behind it, in seconds
    (minus: ahead of it). None: no answer in time, or one that isn't an answer to this (its own stamp isn't on it)."""
    try:
        family, _, _, _, addr = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_DGRAM)[0]
        with socket.socket(family, socket.SOCK_DGRAM) as s:
            s.settimeout(wait)
            sent = time.time()
            stamp = struct.pack("!II", int(sent) + NTP_1900 & 0xFFFFFFFF, int(sent % 1 * 2 ** 32) & 0xFFFFFFFF)
            t0 = time.monotonic()
            s.sendto(b"\x23" + bytes(39) + stamp, addr)          # (no warning, version 4, a client asking)
            data = s.recv(512)
            took = time.monotonic() - t0
    except (OSError, IndexError, ValueError, OverflowError):
        return None
    if len(data) < 48 or data[0] & 7 != 4 or not 1 <= data[1] <= 15 or data[24:32] != stamp:
        return None                                    # (not a clock's answer, one that has no time, or not to this)
    secs, part = struct.unpack("!II", data[40:48])
    if secs < 0x80000000:                              # (their count goes round in 2036: it's on from there)
        secs += 2 ** 32
    there = secs - NTP_1900 + part / 2 ** 32 + took / 2   # (its time as it answered, and half the way back)
    return there - (sent + took)


def internet_offset(hosts=NTP_HOSTS, wait=NTP_WAIT, ask=None):
    """How far this machine's clock is behind the internet's, in seconds: from whichever of its clocks answers first.
    None: none did (no internet, or it's kept out). Never long: a little over wait, however long a name takes to
    find."""
    ask = ask or ntp_ask
    got, lock, done, left = [], threading.Lock(), threading.Event(), [len(hosts)]

    def one(host):
        off = None
        try:
            off = ask(host, wait)
        except Exception:                              # (never this thread's end with nothing said)
            pass
        with lock:
            left[0] -= 1
            if off is not None:
                got.append(off)
            if got or not left[0]:
                done.set()

    for host in hosts:
        threading.Thread(target=one, args=(host,), daemon=True).start()
    if hosts:
        done.wait(wait + 1.5)
    with lock:
        return got[0] if got else None


def clock_kept():
    """Something on this machine is keeping its clock to the internet's (systemd's timesyncd, chrony), and has it
    right: True. False: nothing is, or not yet. None: there's no telling here. (The kernel knows: adjtimex.)"""
    try:
        state = ctypes.CDLL(None, use_errno=True).adjtimex(ctypes.create_string_buffer(1024))   # (all noughts: asked)
    except (OSError, AttributeError, TypeError):
        return None
    if state < 0:
        return None
    return state != 5                                  # (5: TIME_ERROR, a clock nothing's keeping)


# ---- where keeps which time ------------------------------------------------------------------------------------
def city(zone):
    """A time zone's place, as it's said: America/New_York is New York."""
    return zone.rsplit("/", 1)[-1].replace("_", " ")


def places(when=None):
    """Where keeps which time, at when (seconds since 1970; now): {minutes ahead of the world's clock: [(time zone,
    its place, its country)...], by place}, from the machine's own list. {}: it has none."""
    import zoneinfo
    at = datetime.datetime.fromtimestamp(time.time() if when is None else when, datetime.timezone.utc)
    countries = {}
    try:
        with open(os.path.join(ZONEINFO, COUNTRIES), encoding="utf-8") as f:
            for line in f:
                code, _, name = line.rstrip("\n").partition("\t")
                if name and not code.startswith("#"):
                    countries[code] = name
    except (OSError, ValueError):
        pass
    out = {}
    for tab in ZONE_TABS:
        try:
            with open(os.path.join(ZONEINFO, tab), encoding="utf-8") as f:
                lines = f.read().splitlines()
        except (OSError, ValueError):
            continue
        for line in lines:
            parts = line.split("\t")
            if line.startswith("#") or len(parts) < 3 or not ZONE_OK.fullmatch(parts[2]):
                continue
            zone = parts[2]
            try:
                with open(os.path.join(ZONEINFO, zone), "rb") as f:
                    ahead = at.astimezone(zoneinfo.ZoneInfo.from_file(f, key=zone)).utcoffset()
            except (OSError, ValueError, TypeError):   # (named in the list, and not there: left out)
                continue
            minutes = round(ahead.total_seconds() / 60)
            out.setdefault(minutes, []).append((zone, city(zone), countries.get(parts[0].split(",")[0], "")))
        if out:
            break
    for there in out.values():
        there.sort(key=lambda p: (p[1].lower(), p[0]))
    return out


def ahead_of(table, minutes):
    """The time some place keeps (minutes ahead of the world's clock) nearest the one you set: yours can be a few
    minutes out, and a whole day out where that's nearer a time some place keeps (the hour set, and the day
    forgotten: no place is sixteen hours ahead, and many are eight behind). None: the table has nowhere."""
    kept = [m for m in table if AHEAD[0] <= m <= AHEAD[1]] or list(table)
    best = None
    for day in (0, -DAY, DAY):                         # (the day as you set it, first)
        if kept:
            near = min(kept, key=lambda m: (abs(m - minutes - day), m))
            if best is None or abs(near - minutes - day) < best[0] - 1e-9:
                best = (abs(near - minutes - day), near)
    return best[1] if best else None


def first_pick(there, now=""):
    """Which of the places that keep a time the list opens on: the machine's own (now), then the first of FIRST, then
    the first there is."""
    names = [zone for zone, _, _ in there]
    for zone in (now,) + FIRST:
        if zone in names:
            return names.index(zone)
    return 0


def zone_now():
    """The machine's time zone by name (America/New_York), or "" where there's no telling."""
    tz = (os.environ.get("TZ") or "").lstrip(":")
    if tz:
        root = os.path.realpath(ZONEINFO) + os.sep
        return tz[len(root):] if tz.startswith(root) else tz if ZONE_OK.fullmatch(tz) else ""
    try:
        real, root = os.path.realpath(LOCALTIME), os.path.realpath(ZONEINFO) + os.sep
        if real.startswith(root):
            return real[len(root):]
    except OSError:
        pass
    try:
        with open(ZONE_NAME, encoding="utf-8") as f:
            name = f.read().strip()
        return name if ZONE_OK.fullmatch(name) else ""
    except (OSError, ValueError):
        return ""


# ---- the machine, changed --------------------------------------------------------------------------------------
def zone_file(zone):
    """A time zone's rules in the machine's list: the file, or None for one that isn't there (or no name at all)."""
    if not isinstance(zone, str) or not ZONE_OK.fullmatch(zone):
        return None
    path = os.path.join(ZONEINFO, zone)
    return path if os.path.isfile(path) else None


def set_zone(zone):
    """The machine's time zone from now on, this program's too: /etc/localtime a link to its rules, as the system's
    own tools leave it, and its name in /etc/timezone where that's kept. OSError: it can't be (no such place in the
    list, or this isn't allowed to)."""
    path = zone_file(zone)
    if path is None:
        raise FileNotFoundError(zone)
    new = LOCALTIME + ".pietato"
    try:
        os.unlink(new)
    except FileNotFoundError:
        pass
    os.symlink(path, new)
    os.replace(new, LOCALTIME)                         # (there whole, or not at all)
    try:
        if os.path.isfile(ZONE_NAME):
            with open(ZONE_NAME + ".pietato", "w", encoding="utf-8") as f:
                f.write(zone + "\n")
            os.replace(ZONE_NAME + ".pietato", ZONE_NAME)
    except OSError:
        pass
    os.environ.pop("TZ", None)                         # (this program: the machine's, read again)
    time.tzset()


def use_zone(zone):
    """Just this program in that time zone (where the machine's own can't be changed: kept with Pietato's settings,
    and used again as it starts). False: no such place in the machine's list."""
    path = zone_file(zone)
    if path is None:
        return False
    os.environ["TZ"] = ":" + path
    time.tzset()
    return True


def set_clock(secs):
    """The machine's clock, put to secs (seconds since 1970). OSError: this isn't allowed to."""
    time.clock_settime(time.CLOCK_REALTIME, secs)


def keep_clock():
    """The time on the machine's clock, kept through its being off where there's something to keep it in: a clock
    chip (hwclock), or the file a Pi with none starts its time from (fake-hwclock). Nothing said if neither's there."""
    chip = any(map(os.path.exists, ("/dev/rtc0", "/dev/rtc")))
    for cmd in (["hwclock", "-w"], ["fake-hwclock", "save"]):
        if not shutil.which(cmd[0]) or (cmd[0] == "hwclock" and not chip):
            continue
        try:
            subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
