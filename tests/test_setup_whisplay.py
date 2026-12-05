"""setup.sh's question about PiSugar's Whisplay HAT, the old way (as with --plain, each answered as it's asked): the
real setup.sh, start to end, in a mount namespace (setupspin/full/inner.sh), on a Raspberry Pi Zero 2 W that isn't in a
GPi Case. No to start with: nothing changed. Yes: the Pi's SPI on in config.txt (in Pietato's own part of it, as Pietato
puts it there itself), PiSugar's whisplay-daemon off (it draws on the same screen), and Pietato's settings for the HAT's
screen left for Pietato to take in as it next starts (it may be running, and keeps its own): its screen as Pietato's,
the other HATs off. Set up for one before: Yes to start with, and left as you have it; No then: its screen off.
PiSugar's driver's sound card there: Yes to start with. --whisplay: not asked. An update: not asked, nothing changed. In
a GPi Case: not asked. Then Pietato starting: what setup.sh left taken in once (settings it has, as words), kept, and
the file gone; the LCD lit as Pietato's own screen says to restart the Pi while SPI's not on yet (not in a later start
of the Pi's)."""
import errno, json, os, pty, re, select, shutil, signal, subprocess, sys, time
from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
F = SP + "/setupspin/full"
ROOT = os.environ.get("PITATO_ROOT", ROOT)
T = SP + "/twhisplay"
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


shutil.rmtree(F + "/repo", ignore_errors=True)
shutil.copytree(ROOT, F + "/repo", symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
ZERO = T + "/zero.model"
open(ZERO, "w").write("Raspberry Pi Zero 2 W Rev 1.0\0")
CONFIG = "[all]\ndtoverlay=vc4-kms-v3d\n"          # (inner.sh's config.txt, as a Pi's starts)
SPI_PART = "\n# >>> pietato led grid >>>\n[all]\ndtparam=spi=on\n# <<< pietato led grid <<<\n"
SET_UP = {"settings": {"lcd_board": "Whisplay", "lcd": "Music bars", "accent": "Gold"}, "pos": {}}
WHISPLAY_SETTINGS = {"lcd_board": "Whisplay", "lcd": "Menus and games", "oled": "Off", "eink": "Off", "dualeye": "Off",
                     "glow_on": "Off"}
BOOT = open("/proc/sys/kernel/random/boot_id").read().strip()
Q = "Is a PiSugar Whisplay HAT on this Pi?"
HA, REBOOT = ("Home Assistant address", b"\n"), ("Reboot now?", b"n\n")   # (none; no reboot)


def run(answers, args="--no-gpi", **more):
    """setup.sh on a Pi Zero 2 W, the old way (as with --plain) on a pretend terminal, each of answers ([(its words,
    the answer)]) answered as it comes up; answers None: no terminal (an update's). What it said, and what systemctl
    was asked."""
    for f in ("hold.log", "stub.log"):
        if os.path.exists(f"{F}/{f}"):
            os.remove(f"{F}/{f}")
    env = dict(os.environ, HOLD_LOG=F + "/hold.log", STUB_LOG=F + "/stub.log", PITATO_MODEL_FILE=ZERO,
               SETUP_ARGS=args, PIETATO_SETUP_UI="plain")
    env.update({"PITATO_SOUND_CARDS": T + "/no-cards", "PITATO_HAT_FILE": T + "/no-hat", **more})
    env.pop("GIT_TERMINAL_PROMPT", None)
    if answers is None:
        env["SETUP_STDIN"] = "/dev/null"
        p = subprocess.run(["unshare", "-m", "bash", F + "/inner.sh"], env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=1800)
        out = p.stdout + p.stderr
    else:
        out = on_pty(env, answers)
    stub = open(F + "/stub.log").read().splitlines() if os.path.exists(F + "/stub.log") else []
    return out, stub


def on_pty(env, answers, timeout=900):
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe("unshare", ["unshare", "-m", "bash", F + "/inner.sh"], env)
    out, pos, asked, t0 = b"", 0, 0, time.monotonic()
    while time.monotonic() - t0 < timeout:
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                chunk = b""
            if not chunk:
                break
            out += chunk
            text = out.decode("utf-8", "replace")
            while asked < len(answers) and text.find(answers[asked][0], pos) >= 0:
                pos = text.find(answers[asked][0], pos) + 1
                time.sleep(0.2)
                os.write(fd, answers[asked][1])
                asked += 1
    for _ in range(100):
        done, _ = os.waitpid(pid, os.WNOHANG)
        if done:
            break
        time.sleep(0.1)
    else:
        os.killpg(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
    os.close(fd)
    return out.decode("utf-8", "replace").replace("\r\n", "\n")


def report(out, key):
    m = re.search(rf"^{re.escape(key)}: (.*)$", out, re.M)
    return m.group(1) if m else None


def config(out):
    return (report(out, "CONFIG") or "[]")[1:-1].replace("|", "\n")


def seed(out):
    try:
        return json.loads((report(out, "SEED") or "[]")[1:-1] or "null")
    except ValueError as ex:
        return repr(ex)


def asked(out):
    m = re.search(r"Is a PiSugar Whisplay HAT on this Pi\? \[(.)/(.)\]", out)
    return "Y" if m and m.group(1) == "Y" else "N" if m else None


# ---- not set up for one: No to start with ----------------------------------------------------------------------------
out, stub = run([(Q, b"\n"), HA, REBOOT])
open(T + "/no.out", "w").write(out)
check(f"a Raspberry Pi, no GPi Case: asked about a Whisplay HAT, No to start with; Enter: nothing changed (exit "
      f"{report(out, 'SETUP EXIT')}, {seed(out)})", report(out, "SETUP EXIT") == "0" and asked(out) == "N"
      and config(out) == CONFIG and seed(out) is None and "Setting up for a screen on HDMI" in out
      and not any("whisplay" in x for x in stub) and "All set. Reboot to start." in out)

# ---- yes -------------------------------------------------------------------------------------------------------------
out, stub = run([(Q, b"y\n"), HA, REBOOT], STUB_ENABLED="whisplay-daemon")
open(T + "/yes.out", "w").write(out)
lines = out.splitlines()
got = seed(out)
check(f"yes: set up for its screen (exit {report(out, 'SETUP EXIT')})", report(out, "SETUP EXIT") == "0"
      and "Setting up for the Whisplay HAT's screen (Raspberry Pi Zero 2 W Rev 1.0). Plug in any USB or Bluetooth "
          "game controller." in lines and "==> Setting up the Whisplay HAT: its screen shows Pietato" in lines)
check(f"...the Pi's SPI on in config.txt, in Pietato's own part of it, as Pietato puts it there, and said "
      f"({config(out)!r})", config(out) == CONFIG + SPI_PART
      and any(x.startswith("Turned the Pi's SPI on in /boot/config.txt for its screen") for x in lines))
check(f"...Pietato's settings for it left for Pietato, as it starts: its screen as Pietato's, the other HATs off; SPI "
      f"turned on in this start of the Pi's ({got})", got == {"settings": WHISPLAY_SETTINGS, "spi_boot": BOOT})
check("...PiSugar's whisplay-daemon off (it draws on the same screen), and how to turn it back on",
      "systemctl disable --now whisplay-daemon" in stub and "Turned off PiSugar's whisplay-daemon, which draws on the "
      "same screen (sudo systemctl enable --now whisplay-daemon turns it back on)." in lines)
check("...no reboot, as answered: Pietato started again (and takes them in), and a reboot lights the screen",
      "systemctl restart pitato" in stub and not any(x.startswith("reboot") for x in stub)
      and "All set. Reboot to light the Whisplay HAT's screen." in lines)
YES = got
out, stub = run([(Q, b"y\n"), HA, REBOOT])
check("...whisplay-daemon not there: left be", not any("disable --now whisplay-daemon" in x for x in stub)
      and "whisplay-daemon" not in out and seed(out) == YES)

# ---- set up for one before -------------------------------------------------------------------------------------------
json.dump(SET_UP, open(T + "/state.json", "w"))
open(T + "/config.txt", "w").write(CONFIG + SPI_PART)
out, stub = run([(Q, b"\n"), HA, REBOOT], STATE_INIT=T + "/state.json", CONFIG_INIT=T + "/config.txt")
check(f"set up for one before: Yes to start with; Enter: as you have it, nothing left for Pietato, SPI as it is "
      f"({asked(out)}, {seed(out)})", report(out, "SETUP EXIT") == "0" and asked(out) == "Y" and seed(out) is None
      and config(out) == CONFIG + SPI_PART and "==> Setting up the Whisplay HAT: its screen shows Pietato" in out
      and "Turned the Pi's SPI on" not in out and "All set. Reboot to start." in out)
out, stub = run([(Q, b"n\n"), HA, REBOOT], STATE_INIT=T + "/state.json", CONFIG_INIT=T + "/config.txt")
check(f"...No: its screen off in Pietato ({seed(out)})", report(out, "SETUP EXIT") == "0"
      and seed(out) == {"settings": {"lcd": "Off"}} and config(out) == CONFIG + SPI_PART
      and "==> Turning the Whisplay HAT's screen off in Pietato: there's no Whisplay HAT on this Pi" in out)
open(T + "/config.txt", "w").write("[all]\ndtparam=spi=on\ndtoverlay=vc4-kms-v3d\n")
out, stub = run([(Q, b"y\n"), HA, REBOOT], CONFIG_INIT=T + "/config.txt")
check(f"SPI on in config.txt already (a line of your own): left as it is, nothing about it for Pietato "
      f"({seed(out)})", seed(out) == {"settings": WHISPLAY_SETTINGS, "spi_boot": ""}
      and config(out) == "[all]\ndtparam=spi=on\ndtoverlay=vc4-kms-v3d\n" and "Turned the Pi's SPI on" not in out)

# ---- PiSugar's driver's sound card there -----------------------------------------------------------------------------
open(T + "/cards", "w").write(" 0 [whisplaysound ]: simple-card - whisplaysound\n"
                              "                      whisplaysound\n")
out, stub = run([(Q, b"\n"), HA, REBOOT], PITATO_SOUND_CARDS=T + "/cards")
check(f"PiSugar's driver's sound card there: Yes to start with; Enter: set up ({asked(out)})", asked(out) == "Y"
      and seed(out) == YES and config(out) == CONFIG + SPI_PART)

# ---- without asking --------------------------------------------------------------------------------------------------
out, stub = run([HA, REBOOT], args="--no-gpi --whisplay")
check(f"--whisplay: not asked, set up ({seed(out)})", report(out, "SETUP EXIT") == "0" and asked(out) is None
      and seed(out) == YES and config(out) == CONFIG + SPI_PART)
out, stub = run(None, args="--update", SETUP_GIT="1", STATE_INIT=T + "/state.json", PITATO_SOUND_CARDS=T + "/cards")
check(f"an update (Update software): not asked, nothing changed ({seed(out)}, {config(out)!r})",
      report(out, "SETUP EXIT") == "0" and asked(out) is None and seed(out) is None and config(out) == CONFIG)
out, stub = run([("Is this Pi in a RetroFlag GPi Case", b"y\n"), HA, REBOOT], args=" ")
check(f"in a GPi Case 2W: not asked, the case has its pins ({seed(out)})", report(out, "SETUP EXIT") == "0"
      and "Is this Pi in a RetroFlag GPi Case 2W? [Y/n]" in out and asked(out) is None and seed(out) is None
      and "Setting up for the GPi Case 2W" in out)

# ---- Pietato starting: what setup.sh left, taken in ------------------------------------------------------------------
sys.path.insert(0, TESTS)
import pietato_all as g  # noqa: E402
import pitato.listen as LI  # noqa: E402
import pitato.media as MM  # noqa: E402
import pitato.screens.lcd as SL  # noqa: E402
import pitato.screens.oled as SO  # noqa: E402
from pitato.config import HATS, LCD_CHOICES, SETTINGS_DEFAULT  # noqa: E402

check(f"setup.sh's settings are ones Pietato has: the Whisplay as the HAT, as this Pietato's own screen "
      f"({sorted(YES['settings'])})", set(YES["settings"]) <= set(SETTINGS_DEFAULT)
      and YES["settings"]["lcd_board"] == HATS[-1] == SL.WHISPLAY and YES["settings"]["lcd"] == LCD_CHOICES[-1]
      and YES["settings"]["lcd"] == SL.LCD_MENUS)
S = T + "/pietato"
HOME = S + "/gpi"
for d in ("Music", "Videos", "Pictures", "Documents", "Games/Saves"):
    os.makedirs(f"{HOME}/{d}")
os.environ["HOME"] = HOME
g.STATE_FILE = S + "/state.json"; g.CACHE_DIR = S + "/cache"; g.PLEX_FILE = S + "/plex.json"
g.GROUP_LOG = S + "/group.json"
g.home_dir = lambda: HOME
import gk_static; gk_static.use_home(g, HOME)  # noqa: E402,E702
g.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0, "stderr": ""})()
os.makedirs(S + "/asound")
LI.ASOUND = S + "/asound"                              # (no microphones here)
SO.PI_MODEL, SO.is_pc, SO.is_handheld = ZERO, (lambda: False), (lambda: False)
SL.PI_MODEL = ZERO


def no_fb(*a, **k):
    raise OSError(errno.ENOENT, "No such file or directory: '/dev/fb0'")


MM.Framebuffer = no_fb                                 # (no screen on HDMI)
SEED = S + "/setup-settings.json"
json.dump({"settings": {"oled": "Music bars", "accent": "Gold"}, "pos": {}}, open(g.STATE_FILE, "w"))
json.dump(dict(YES, settings=dict(YES["settings"], nonsense="x", volume=5, accent=["Red"])), open(SEED, "w"))
m = g.Media(); m.load_fonts()
kept = json.load(open(g.STATE_FILE))["settings"]
check(f"Pietato starting: setup.sh's settings taken in (settings it has, as words), the rest as they were; kept, and "
      f"setup.sh's file gone ({kept})", all(m.setting(k) == v for k, v in WHISPLAY_SETTINGS.items())
      and m.setting("accent") == "Gold" and "nonsense" not in kept and "volume" not in kept
      and all(kept.get(k) == v for k, v in WHISPLAY_SETTINGS.items()) and kept["accent"] == "Gold"
      and not os.path.exists(SEED) and m.hat_now() == "Whisplay" and m.lcd_restart)
m.case = None
m.lcd_spi = S + "/spidev0.0"                           # (SPI not on yet: no spidev)
m.glow_configs = [S + "/config.txt"]
open(S + "/config.txt", "w").write(CONFIG + SPI_PART)
m.enter()
row = next((r for sec in m.web_settings()["sections"] for r in sec["rows"] if r["key"] == "hat"), {})
check(f"...media mode up, no TV: the LCD as Pietato's own screen, not lit till the Pi restarts, and it says so "
      f"({m.lcd_note!r}; the web page: {row.get('status')!r})", m.lcd_note == SL.RESTART and m.lcd_value() == SL.RESTART
      and row.get("status") == "Restart the Pi to turn its SPI on"
      and open(S + "/config.txt").read() == CONFIG + SPI_PART)
m.set_setting("lcd", "Time")
m2 = g.Media()
check(f"...taken in once: the next start, as you've set it since ({m2.setting('lcd')}), and no restart said for SPI "
      f"({m2.lcd_restart})", m2.setting("lcd") == "Time" and m2.setting("lcd_board") == "Whisplay"
      and not m2.lcd_restart)
json.dump(dict(YES, spi_boot="another-start-of-the-pis"), open(SEED, "w"))
m3 = g.Media()
check(f"SPI turned on in an earlier start of the Pi's: no restart said for it ({m3.lcd_restart})", not m3.lcd_restart
      and m3.setting("lcd") == "Menus and games" and not os.path.exists(SEED))
open(SEED, "w").write("{not json")
m4 = g.Media()
check(f"what setup.sh left can't be read: nothing taken in, and it's gone ({m4.setting('lcd')})",
      m4.setting("lcd") == "Menus and games" and not os.path.exists(SEED))
json.dump({"settings": {"lcd": "Off"}}, open(SEED, "w"))
m5 = g.Media()
check(f"No, after one was set up: its screen off ({m5.hat_now()})", m5.setting("lcd") == "Off"
      and m5.setting("lcd_board") == "Whisplay" and m5.hat_now() == "None" and not os.path.exists(SEED))
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
