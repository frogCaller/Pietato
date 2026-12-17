"""A TrimUI Brick Pro's own setup (trimui-brick-pro: its README.md, and a setup.sh that's the Pietato folder's own
with the Brick's parts added; nothing of it is put in on a Pi). Its install step and the systemctl and runner it puts
in are tried for real, each try in namespaces of its own (mounts and processes): /proc/1/root is this pretend Brick's
own root; /run, /mnt, /opt and /usr/local's bin and sbin are its own; and turning off is a pretend (a card's own
poweroff in /usr/local/sbin; the system's covered with another, so nothing here can turn this machine off). First a
Brick whose own system is Debian (an SD card of its own, no spruceOS): started with systemctl start pitato as the
card's menu does, set up again while it's on, restarted, stopped, an update by hand, turned off the card's own way,
and nothing of spruce's asked for or said. Then one that spruceOS runs (Debian in a folder on it): in spruce's Apps
menu, turned off spruce's way. Its sound chip's outputs (TrimUI's kernel starts with them all off, for TrimUI's own
system to turn on): on a card of Debian's own, where nothing else does, the headphones' and the speaker's are turned
on as Pietato starts, once, and said in its log; a kernel without those switches, ones that won't turn on, or no
amixer there: Pietato starts all the same; where spruce runs the Brick, they're left to it. And the file itself: in
step with the Pietato folder's setup.sh, and run from its own folder with the Pietato folder the one above. The card
image that starts a Brick in Debian, in the folder too: a whole card's, small enough for GitHub, nobody's WiFi in it;
its README says how to use it, and Pietato's own README sends a Brick Pro there. Last, the whole of the setup.sh run
from its folder on a Pi (the setup tests' own mount namespace, tests/fixtures/setupspin): line for line what the
Pietato folder's own setup.sh does there."""
import difflib, lzma, os, re, shutil, subprocess
from paths import SP, ROOT  # noqa: E402  (this test's folder of work; the Pietato folder)
ROOT = os.environ.get("PITATO_ROOT", ROOT)
FOLDER = ROOT + "/trimui-brick-pro"
SETUP = FOLDER + "/setup.sh"
S = SP + "/t_brick_setup"
shutil.rmtree(S, ignore_errors=True)
LIB = S + "/pietato-brick"                             # (its name's what says a runner is one: as on the Brick)
os.makedirs(S + "/home")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


setup = open(SETUP).read()
lines = setup.split("\n")
a = next(i for i, ln in enumerate(lines) if ln.startswith("BRICK_LIB="))
b = next(i for i, ln in enumerate(lines) if ln.startswith("brick_how() {"))
b = next(i for i in range(b, len(lines)) if lines[i] == "}") + 1
open(S + "/fn.sh", "w").write("\n".join(lines[a:b]) + "\n")
# how setup.sh ends, on a Brick: from where an update's done to where a Pi would be asked about restarting
kept = next(i for i, ln in enumerate(lines) if ln.startswith("  rm -f /var/lib/pitato/installed-commit.new"))
fa = next(i for i in range(kept, len(lines)) if lines[i].startswith('if [ "$UPDATE" = yes ]'))
fb = next(i for i in range(fa, len(lines)) if lines[i].startswith('if [ "$UI" = rich ]; then'))
open(S + "/final.sh", "w").write(f"""retire_old() {{ :; }}
BRICK_APP=/mnt/SDCARD/App/Pietato
brick_spruce() {{ [ -f /proc/1/root/mnt/SDCARD/spruce/scripts/helperFunctions.sh ]; }}
UPDATE="$1" BRICK=yes
PATH="{LIB}:$PATH"
""" + "\n".join(lines[fa:fb]) + '\necho "FELL THROUGH"\n')
open(S + "/pretend.py", "w").write(f"""import signal, sys, time
signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
open({S + '/ups'!r}, "a").write(sys.argv[0] + "\\n")
print("pretend Pietato up", flush=True)
time.sleep(60)
""")
open(S + "/sysfake", "w").write(f"""#!/bin/sh
echo "system $(basename "$0") $*" >> {S}/power.calls
""")
os.chmod(S + "/sysfake", 0o755)
COMMON = f"""set -u
mount --make-rprivate / || exit 9
for d in /run /mnt /opt /usr/local/sbin /usr/local/bin; do mkdir -p "$d"; mount -t tmpfs tmpfs "$d" || exit 9; done
if [ -e /usr/bin/systemctl ]; then                         # (the system's own poweroff and reboot: links to this)
  mount --bind {S}/sysfake /usr/bin/systemctl || exit 9
fi
for n in poweroff reboot; do
  printf '#!/bin/sh\\necho "own %s $*" >> {S}/power.calls\\n' "$n" > /usr/local/sbin/$n; chmod 755 /usr/local/sbin/$n
done
# its sound chip's switches, as TrimUI's kernel starts them (all off), and a pretend amixer that looks at them and sets
# them: what it's asked kept in amixer.calls
rm -rf {S}/mix; mkdir -p {S}/mix; rm -f {S}/amixer.stuck; : > {S}/amixer.calls
switches_off() {{
  local n
  for n in "Headphone Switch" "HpSpeaker Switch" "LINEOUT Switch"; do echo off > "{S}/mix/$n"; done
}}
switches() {{ local n; for n in {S}/mix/*; do [ -e "$n" ] && printf '%s=%s ' "$(basename "$n")" "$(cat "$n")"; done; }}
switches_off
cat > /usr/local/bin/amixer <<'AMIXER'
#!/bin/sh
echo "$*" >> {S}/amixer.calls
name=""
for a in "$@"; do case "$a" in name=*) name="${{a#name=}}" ;; esac; done
f="{S}/mix/$name"
if [ ! -f "$f" ]; then echo "amixer: Cannot find the given element from control hw:audiocodec" >&2; exit 1; fi
case " $* " in
  *" cget "*) printf "numid=11,iface=MIXER,name='%s'\\n  ; type=BOOLEAN,access=rw------,values=1\\n" "$name"
              echo "  : values=$(cat "$f")" ;;
  *" cset "*) if [ -e {S}/amixer.stuck ]; then echo "amixer: it won't" >&2; exit 1; fi
              for a in "$@"; do v="$a"; done
              echo "$v" > "$f" ;;
esac
AMIXER
chmod 755 /usr/local/bin/amixer
: > {S}/power.calls; : > {S}/ups
step() {{ echo "== $*"; }}
hash() {{ :; }}
ups() {{ wc -l < {S}/ups; }}
upto() {{ local i; for i in $(seq 80); do [ "$(ups)" -ge "$1" ] && return 0; sleep 0.1; done; return 1; }}
HERE=/nowhere STATIC={S}/static USER_HOME={S}/home BRICK_NAME="TrimUI Brick Pro"
. {S}/fn.sh
BRICK_LIB={LIB}
CTL="$BRICK_LIB/systemctl"
rm -rf "$BRICK_LIB"
"""


def run(name, body):
    open(f"{S}/{name}.sh", "w").write(COMMON + body)
    p = subprocess.run(["unshare", "-m", "-p", "-f", "--kill-child", "--mount-proc", "bash", f"{S}/{name}.sh"],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240)
    out = p.stdout + p.stderr
    open(f"{S}/{name}.out", "w").write(out)
    return out


def said(out, key):
    m = re.search(rf"^{re.escape(key)}: (.*)$", out, re.M)
    return m.group(1) if m else None


def part(out, key):
    m = re.search(rf"^{key}<<\n(.*?)^>>{key}$", out, re.M | re.S)
    return m.group(1) if m else ""


# ---- a Brick whose own system is Debian: a card of its own, no spruce ------------------------------------------------
out = run("card", f"""
brick_spruce; echo "UNDER: $?"
brick_systemctl; echo "SYSTEMCTL: $?"
brick_install; echo "INSTALL: $?"
echo "MNT: [$(ls -A /mnt | tr '\\n' ' ')]"
echo "LINK: $(readlink /usr/local/bin/systemctl)"
echo "BAND: $(readlink "$BRICK_LIB/brick_band.py")"
python3 -m py_compile "$BRICK_LIB"/brick.py "$BRICK_LIB"/brick_emu.py "$BRICK_LIB"/brick_term.py \
  "$BRICK_LIB"/brick_sound.py; echo "COMPILES: $?"
rm -rf "$BRICK_LIB/__pycache__"
echo "MODES: $(stat -L -c '%n=%a' "$BRICK_LIB"/* | sed 's|.*/||' | tr '\\n' ' ')"
I1="$(stat -c %i "$BRICK_LIB/run") $(stat -c %i "$BRICK_LIB/systemctl")"
echo "HOW1<<"; brick_how; echo ">>HOW1"
mkdir -p /opt/brick
echo "HOW2<<"; brick_how; echo ">>HOW2"
cp {S}/pretend.py "$BRICK_LIB/brick.py"
"$CTL" is-active pitato; echo "ACTIVE before: $?"
echo "SWITCHES before: $(switches)"
"$CTL" start pitato; echo "START: $?"
upto 1
"$CTL" is-active pitato; echo "ACTIVE started: $?"
echo "SWITCHES started: $(switches)"
echo "RUNNER: $(tr '\\0' ' ' < /proc/$(cat /run/pietato-brick/pid)/cmdline)"
"$BRICK_LIB/run"; echo "SECOND: $?"
# set up again while it's on (the Brick called something longer: every line of the runner after its name moves)
BRICK_NAME="TrimUI Brick Pro, set up once more while Pietato is on"
brick_systemctl; brick_install > /dev/null; echo "AGAIN: $?"
I2="$(stat -c %i "$BRICK_LIB/run") $(stat -c %i "$BRICK_LIB/systemctl")"
echo "INODES: $I1 / $I2"
echo "NEW LEFT: [$(ls "$BRICK_LIB" | grep '\\.new$' | tr '\\n' ' ')]"
cp {S}/pretend.py "$BRICK_LIB/brick.py"
"$CTL" restart pitato; echo "RESTART: $?"
upto 2
"$CTL" is-active pitato; echo "ACTIVE restarted: $?"
echo "UPS: $(ups)"
echo "SET: $(grep -c ' cset ' {S}/amixer.calls) [$(grep ' cset ' {S}/amixer.calls | tr '\\n' '|')]"
"$CTL" stop pitato; echo "STOP: $?"
"$CTL" is-active pitato; echo "ACTIVE stopped: $?"
sleep 0.5
echo "LEFT: [$(ls /run/pietato-brick | tr '\\n' ' ')]"
echo "LOG<<"; cat /run/pietato-brick/log 2> /dev/null; echo ">>LOG"
# how setup.sh ends there
bash {S}/final.sh yes < /dev/null > {S}/final1.out 2>&1
echo "UPDATE, OFF: $? [$(tr '\\n' '|' < {S}/final1.out)] ups $(ups)"
"$CTL" start pitato; upto 3
bash {S}/final.sh yes < /dev/null > {S}/final2.out 2>&1; echo "UPDATE, ON: $? [$(tr '\\n' '|' < {S}/final2.out)]"
upto 4; echo "UPS after update: $(ups)"
"$CTL" stop pitato
echo n | bash {S}/final.sh no > {S}/final3.out 2>&1; echo "END, NO: $? [$(tr '\\n' '|' < {S}/final3.out)] ups $(ups)"
"$CTL" is-active -q pitato; echo "ACTIVE after no: $?"
echo y | bash {S}/final.sh no > {S}/final4.out 2>&1; echo "END, YES: $? [$(tr '\\n' '|' < {S}/final4.out)]"
upto 5; "$CTL" is-active -q pitato; echo "ACTIVE after yes: $?"
# turning off, and restarting, with Pietato on
"$CTL" poweroff; echo "POWEROFF: $?"
sleep 1
echo "CALLS: [$(tr '\\n' '|' < {S}/power.calls)]"
echo "RUNNING: $("$CTL" is-system-running)"
echo "POWERLOG<<"; cat /run/pietato-brick/power.log 2> /dev/null; echo ">>POWERLOG"
: > {S}/power.calls
"$CTL" reboot; sleep 1
echo "CALLS2: [$(tr '\\n' '|' < {S}/power.calls)]"
"$CTL" stop pitato
"$CTL" daemon-reload; echo "OTHER: $?"
""")
check(f"no spruce there: brick_spruce says so (exit {said(out, 'UNDER')}), and the install step runs "
      f"({said(out, 'SYSTEMCTL')}, {said(out, 'INSTALL')}) as the Brick's own pieces",
      said(out, "UNDER") == "1" and said(out, "SYSTEMCTL") == "0" and said(out, "INSTALL") == "0"
      and "== Putting in the Brick's own pieces" in out)
check(f"...nothing looked for or left on spruce's card (/mnt: {said(out, 'MNT')}), nothing said of spruce",
      said(out, "MNT") == "[]" and "spruce" not in out.lower() and "SDCARD" not in out)
modes = dict(x.split("=") for x in (said(out, "MODES") or "").split())
check(f"...what it put in ({modes}): its systemctl the one that's found ({said(out, 'LINK')})",
      modes == {"brick.py": "644", "brick_band.py": "755", "brick_emu.py": "755", "brick_sound.py": "755",
                "brick_term.py": "644", "run": "755", "sound.conf": "644", "systemctl": "755"}
      and said(out, "LINK") == LIB + "/systemctl")
check(f"...its starter for Pietato's sound players, and its other name for the Band's ({said(out, 'BAND')}); "
      f"Python reads each of its files (exit {said(out, 'COMPILES')})",
      said(out, "BAND") == "brick_sound.py" and said(out, "COMPILES") == "0")
how1, how2 = part(out, "HOW1"), part(out, "HOW2")
check("how to open it, at the end: by typing systemctl start pitato, on any Debian; from the menu, on a card made for "
      "the Brick; and how to close it, and where its log is",
      "Open it on the Brick: type  systemctl start pitato" in how1 and "its menu" not in how1
      and "Open it on the Brick: Pietato, in its menu (START in the terminal opens the menu)." in how2
      and all("Hold MENU and press left to close it." in h and "/run/pietato-brick/log says why" in h
              and ":5432" in h for h in (how1, how2)))
check(f"systemctl start pitato (what the card's menu runs): the runner starts it (exit {said(out, 'START')}; "
      f"is-active before {said(out, 'ACTIVE before')}, after {said(out, 'ACTIVE started')})",
      said(out, "ACTIVE before") == "3" and said(out, "START") == "0" and said(out, "ACTIVE started") == "0")
check(f"...the runner's told by its name, as the card's own terminal looks for it ({said(out, 'RUNNER')})",
      "pietato-brick/run" in (said(out, "RUNNER") or ""))
check(f"a second runner while it's on: turned away (exit {said(out, 'SECOND')})", said(out, "SECOND") == "1"
      and "Pietato's on already." in out)
i1, _, i2 = (said(out, "INODES") or "/").partition(" / ")
check(f"set up again while it's on: its runner and systemctl are new files put in their place ({i1} then {i2}), "
      f"none half-written left ({said(out, 'NEW LEFT')})", said(out, "AGAIN") == "0" and len(i1.split()) == 2
      and len(i2.split()) == 2 and all(x != y for x, y in zip(i1.split(), i2.split()))
      and said(out, "NEW LEFT") == "[]")
check(f"restart: Pietato again, the same runner (started {said(out, 'UPS')} times, still active: "
      f"{said(out, 'ACTIVE restarted')})", said(out, "RESTART") == "0" and said(out, "UPS") == "2"
      and said(out, "ACTIVE restarted") == "0")
log = part(out, "LOG")
turned = [ln for ln in log.split("\n") if ln.startswith("sound: ")]
check(f"its sound chip's outputs, all off as TrimUI's kernel starts them ({said(out, 'SWITCHES before')}): the "
      f"headphones' and the speaker's turned on as Pietato starts, the line out left ({said(out, 'SWITCHES started')})",
      (said(out, "SWITCHES before") or "").strip() == "Headphone Switch=off HpSpeaker Switch=off LINEOUT Switch=off"
      and (said(out, "SWITCHES started") or "").strip() == "Headphone Switch=on HpSpeaker Switch=on LINEOUT Switch=off")
check(f"...said in its log ({turned}), and done once: on already when it's started again ({said(out, 'SET')})",
      turned == ["sound: Headphone Switch was off (nothing had turned it on): on now",
                 "sound: HpSpeaker Switch was off (nothing had turned it on): on now"]
      and (said(out, "SET") or "").startswith("2 [-c audiocodec -q cset name=Headphone Switch on|"
                                               "-c audiocodec -q cset name=HpSpeaker Switch on|]"))
check(f"stop: it's closed, the runner with it (is-active: exit {said(out, 'ACTIVE stopped')}; left in /run: "
      f"{said(out, 'LEFT')})", said(out, "STOP") == "0" and said(out, "ACTIVE stopped") == "3"
      and said(out, "LEFT") == "[log ]")
check("...what Pietato said kept in /run/pietato-brick/log; and the runner that was on through the second set-up "
      "ended as it should (it read nothing of the new file)", log.count("pretend Pietato up") == 2
      and "command not found" not in log and "syntax error" not in log and "unexpected" not in log)
check(f"setup.sh --update there, Pietato off: nothing started ({said(out, 'UPDATE, OFF')})",
      (said(out, "UPDATE, OFF") or "").startswith("0 [] ups 2"))
check(f"setup.sh --update, Pietato on: started again with what's new, and said so ({said(out, 'UPDATE, ON')}; "
      f"started {said(out, 'UPS after update')} times)",
      said(out, "UPDATE, ON") == "0 [Pietato's started again, with what's new.|]"
      and said(out, "UPS after update") == "4")
check(f"setup.sh's end there: Start Pietato now? asked; n: not started ({said(out, 'END, NO')}, is-active "
      f"{said(out, 'ACTIVE after no')}); y: started ({said(out, 'ACTIVE after yes')})",
      (said(out, "END, NO") or "").startswith("0 [") and (said(out, "END, NO") or "").endswith("ups 4")
      and said(out, "ACTIVE after no") == "3" and (said(out, "END, YES") or "").startswith("0 [")
      and said(out, "ACTIVE after yes") == "0" and "FELL THROUGH" not in out)
plog = part(out, "POWERLOG")
check(f"turning off: the card's own poweroff (in /usr/local/sbin: what its menu's Turn off runs), not the system's "
      f"({said(out, 'CALLS')}); is-system-running: {said(out, 'RUNNING')}",
      said(out, "POWEROFF") == "0" and said(out, "CALLS") == "[own poweroff |]" and said(out, "RUNNING") == "stopping")
check("...what was done kept in /run/pietato-brick/power.log, with nothing of spruce in it",
      "poweroff asked for" in plog and "the Brick's own poweroff" in plog and "spruce" not in plog)
check(f"restarting: the card's own reboot ({said(out, 'CALLS2')}); anything else asked of systemctl: nothing to do",
      said(out, "CALLS2") == "[own reboot |]" and said(out, "OTHER") == "0")
ups = open(S + "/ups").read().split()
check(f"...and what was started each time ({len(ups)}): brick.py, beside the runner",
      len(ups) == 5 and all(u == LIB + "/brick.py" for u in ups))

# ---- a card whose outputs can't be turned on: Pietato starts all the same --------------------------------------------
out = run("deaf", f"""
brick_systemctl; brick_install > /dev/null
cp {S}/pretend.py "$BRICK_LIB/brick.py"
rm -f {S}/mix/*                                            # (a kernel with no such switches)
"$CTL" start pitato; upto 1; "$CTL" stop pitato
said() {{ grep '^sound:' /run/pietato-brick/log | tr '\\n' '|'; }}
echo "NONE: ups $(ups), set $(grep -c ' cset ' {S}/amixer.calls), said [$(said)]"
switches_off; : > {S}/amixer.stuck                         # (they're there, and won't turn on)
"$CTL" start pitato; upto 2; "$CTL" stop pitato
echo "STUCK: ups $(ups), [$(switches)] said [$(said)]"
rm -f /usr/local/bin/amixer {S}/amixer.stuck               # (no amixer at all)
if [ -e /usr/bin/amixer ]; then mount --bind /dev/null /usr/bin/amixer || exit 9; fi
"$CTL" start pitato; upto 3; "$CTL" stop pitato
echo "NO AMIXER: ups $(ups), [$(switches)] said [$(said)]"
""")
check(f"a kernel with no such switches: nothing set, nothing said, Pietato started ({said(out, 'NONE')})",
      said(out, "NONE") == "ups 1, set 0, said []")
check(f"...switches that won't turn on: said, and Pietato started ({said(out, 'STUCK')})",
      said(out, "STUCK") == "ups 2, [Headphone Switch=off HpSpeaker Switch=off LINEOUT Switch=off ] said "
      "[sound: Headphone Switch is off, and wouldn't turn on|sound: HpSpeaker Switch is off, and wouldn't turn on|]")
check(f"...no amixer there: said, and Pietato started ({said(out, 'NO AMIXER')})",
      said(out, "NO AMIXER") == "ups 3, [Headphone Switch=off HpSpeaker Switch=off LINEOUT Switch=off ] said "
      "[sound: no amixer here, so its sound chip's outputs are as they were|]")

# ---- a Brick that spruce runs (Debian in a folder on it) -----------------------------------------------------------
out = run("spruce", f"""
mkdir -p /mnt/SDCARD/spruce/scripts /mnt/SDCARD/App/Other /mnt/SDCARD/Projects/debian
: > /mnt/SDCARD/spruce/scripts/helperFunctions.sh
printf '#!/bin/sh\\necho "spruce save_poweroff $*" >> {S}/power.calls\\n' > /mnt/SDCARD/spruce/scripts/save_poweroff.sh
printf '#!/bin/sh\\n# (a pretend debian.sh: what it is asked to run, run here)\\nexec "$@"\\n' \\
  > /mnt/SDCARD/Projects/debian/debian.sh
brick_spruce; echo "UNDER: $?"
brick_systemctl; echo "SYSTEMCTL: $?"
brick_install; echo "INSTALL: $?"
echo "APP: [$(ls /mnt/SDCARD/App/Pietato | tr '\\n' ' ')]"
echo "LAUNCH: $(tail -1 /mnt/SDCARD/App/Pietato/launch.sh)"
echo "HOW<<"; brick_how; echo ">>HOW"
cp {S}/pretend.py "$BRICK_LIB/brick.py"
"$CTL" start pitato; echo "START: $?"
( cd /mnt/SDCARD/App/Pietato && sh ./launch.sh ) < /dev/null > /dev/null 2>&1 &     # (as spruce's menu opens it)
upto 1
echo "OPENED: ups $(ups), asked of amixer [$(tr '\\n' '|' < {S}/amixer.calls)], [$(switches)]"
echo "ITS LOG: [$(tr '\\n' '|' < /mnt/SDCARD/App/Pietato/pietato.log)]"
"$CTL" stop pitato; echo "CLOSED: $?"
"$CTL" poweroff; echo "POWEROFF: $?"
sleep 1
echo "CALLS: [$(tr '\\n' '|' < {S}/power.calls)]"
echo "POWERLOG<<"; cat /mnt/SDCARD/App/Pietato/power.log 2> /dev/null; echo ">>POWERLOG"
bash {S}/final.sh no < /dev/null > {S}/final5.out 2>&1; echo "END: $? [$(tr '\\n' '|' < {S}/final5.out)]"
rm -f /tmp/pietato-power.env
""")
check(f"spruce there: brick_spruce says so (exit {said(out, 'UNDER')}); Pietato goes in spruce's Apps menu "
      f"({said(out, 'APP')})", said(out, "UNDER") == "0" and said(out, "INSTALL") == "0"
      and "== Putting Pietato in spruce's Apps menu" in out and "It's in spruce's menu: Apps > Pietato." in out
      and all(n in (said(out, "APP") or "") for n in ("launch.sh", "config.json", "debian.sh")))
check(f"...started through spruce's debian.sh, its words kept in pietato.log ({said(out, 'LAUNCH')})",
      said(out, "LAUNCH") == f"exec sh ./debian.sh {LIB}/run > ./pietato.log 2>&1")
check("...how to open it: Apps > Pietato, and back to spruce",
      "Open it on the Brick: Apps > Pietato. Hold MENU and press left to go back to spruce." in part(out, "HOW"))
check(f"...systemctl start with spruce's menu not up: told to open it from the menu (exit {said(out, 'START')})",
      said(out, "START") == "1" and "open Apps > Pietato in spruce's menu" in out)
check(f"...opened from spruce's menu: its sound chip's outputs left to TrimUI's own system, which runs there "
      f"({said(out, 'OPENED')}; its log: {said(out, 'ITS LOG')})",
      said(out, "OPENED") == "ups 1, asked of amixer [], [Headphone Switch=off HpSpeaker Switch=off "
      "LINEOUT Switch=off ]"
      and "pretend Pietato up|" in (said(out, "ITS LOG") or "") and "sound:" not in said(out, "ITS LOG")
      and said(out, "CLOSED") == "0")
check(f"...turning off: spruce's own save_poweroff.sh ({said(out, 'CALLS')}), said in power.log beside the app",
      said(out, "POWEROFF") == "0" and said(out, "CALLS") == "[spruce save_poweroff |]"
      and "spruce's save_poweroff.sh" in part(out, "POWERLOG"))
check(f"...setup.sh's end: Start Pietato now? asked there too ({said(out, 'END')})",
      (said(out, "END") or "").startswith("0 [") and "FELL THROUGH" not in out)

# ---- the rest of its setup.sh ------------------------------------------------------------------------------------
games = [ln for ln in lines if "games aren't Pietato's on the $HANDHELD_NAME" in ln]
says = {}
for front in ("", "spruce"):
    r = subprocess.run(["bash", "-c", f'HANDHELD_NAME="TrimUI Brick Pro"; HANDHELD_FRONT="{front}"\n'
                        + "\n".join(games)], capture_output=True, text=True)
    says[front] = r.stdout.split("\n")[:-1]
check(f"games Pietato doesn't play there ({len(games)} kinds): nothing else said to play them, with no spruce "
      f"({says[''][:1]}); spruce, where it runs the Brick ({says['spruce'][:1]})",
      len(games) == 4 and says[""][0] == "(N64 games aren't Pietato's on the TrimUI Brick Pro.)"
      and all(s.endswith("on the TrimUI Brick Pro.)") for s in says[""])
      and says["spruce"][0] == "(N64 games aren't Pietato's on the TrimUI Brick Pro: spruce plays them.)")
front = setup[setup.index('if [ "$BRICK" = yes ]; then      # (a TrimUI Brick Pro: a handheld too'):]
check("...which it is, asked of brick_spruce", 'if ! brick_spruce; then HANDHELD_FRONT=""; fi' in front[:400])
r = subprocess.run(["bash", "-n", SETUP], capture_output=True, text=True)
check("bash reads the whole of setup.sh", r.returncode == 0)
shown = [i for i, ln in enumerate(lines) if (i < a or i >= b) and "brick_host" not in ln and "_FRONT=" not in ln
         and re.search(r'"[^"]*spruce[^"]*"', ln.split("#")[0])]       # (words on the screen, outside those steps)
guarded = [i for i in shown if "brick_spruce" in "\n".join(lines[max(0, i - 5):i + 1])]
check(f"what its setup.sh says of spruce outside those steps ({len(shown)} lines): each only where spruce is",
      len(shown) >= 2 and guarded == shown)

# ---- the file itself: the Pietato folder's own setup.sh, with the Brick's parts -------------------------------------
own = open(ROOT + "/setup.sh").read().split("\n")
gone = []
for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, own, lines, autojunk=False).get_opcodes():
    if tag in ("replace", "delete"):
        gone += [ln for ln in own[i1:i2] if ln.strip()]
KNOWN = ("apt_has libretro-snes9x", "(NAME.local, for the web page", "games aren't Pietato's on the $HANDHELD_NAME",
         "--default puts everything in.)", "stopped before it was done")
strange = [ln for ln in gone if not any(k in ln for k in KNOWN)]
check(f"in step with the Pietato folder's own setup.sh: every line of that is in it as it is, in order, but the "
      f"{len(gone)} the Brick's has its own way with (remade whenever setup.sh changes: {strange[:3]})",
      len(gone) == 8 and not strange and len(lines) > len(own) + 1500)
check("...the Brick's found as the Pietato folder's own finds everything else: by what the machine says it is",
      "grep -qx 'arm,sun50iw10p1'" in setup and "${PITATO_COMPATIBLE_FILE:-/proc/device-tree/compatible}" in setup
      and setup.index("BRICK=yes") < setup.index("brick_systemctl() {"))
# run from its own folder, the Pietato folder the one above (and from the Pietato folder itself, as a Pi's is)
ha = next(i for i, ln in enumerate(lines) if ln.startswith('HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"'))
hb = next(i for i in range(ha, len(lines)) if lines[i].startswith('if [ "$BRICK" = yes ]; then AGAIN=')) + 1
where = '\n'.join(lines[ha:hb]) + '\necho "$HERE|$SELF|$AGAIN"\n'
T = S + "/tree"
os.makedirs(T + "/Pietato/pitato"); os.makedirs(T + "/Pietato/trimui-brick-pro")
for path in (T + "/Pietato/setup.sh", T + "/Pietato/trimui-brick-pro/setup.sh"):
    open(path, "w").write(where)
says = {}
for name, brick, path in (("brick", "yes", "trimui-brick-pro/setup.sh"),      # the Brick's, on a Brick
                          ("elsewhere", "no", "trimui-brick-pro/setup.sh"),   # ...and on anything else
                          ("own", "no", "setup.sh")):                         # the Pietato folder's own
    r = subprocess.run(["bash", path], cwd=T + "/Pietato", env=dict(os.environ, BRICK=brick), capture_output=True,
                       text=True)
    says[name] = r.stdout.strip().split("|")
check(f"run from its own folder: the Pietato folder's the one above, and what it says to run again is itself "
      f"({says['brick'][1:]}); the Pietato folder's own: as ever ({says['own'][1:]})",
      says["brick"] == [T + "/Pietato", "trimui-brick-pro/setup.sh", "bash trimui-brick-pro/setup.sh"]
      and says["elsewhere"] == [T + "/Pietato", "trimui-brick-pro/setup.sh", "sudo bash trimui-brick-pro/setup.sh"]
      and says["own"] == [T + "/Pietato", "setup.sh", "sudo bash setup.sh"])
check("...what it says to run again is that, where it stops or leaves something out",
      'echo "(Left out: $2. $AGAIN --default puts everything in.)"' in setup
      and 'Run  $AGAIN  again to finish."' in setup and os.access(SETUP, os.X_OK))
# what's said of it, and where
readme = open(FOLDER + "/README.md").read()
check("its own README: for the Brick Pro only (a Pi's or a PC's is Pietato's own); Debian first, either way; then "
      "its setup.sh, run from the Pietato folder; and how to update by hand", "for the TrimUI Brick Pro only" in readme
      and "(../README.md)" in readme and "## 1. Put Debian on the Brick" in readme
      and "Debian beside spruceOS" in readme
      and "    bash trimui-brick-pro/setup.sh --without office\n" in readme
      and "    git pull\n    bash trimui-brick-pro/setup.sh --update\n" in readme)
# the card image that starts a Brick in Debian: in the folder, as it was made, with how to use it
IMAGE = "brickpro-debian-v2.img.xz"
size = os.path.getsize(f"{FOLDER}/{IMAGE}") if os.path.isfile(f"{FOLDER}/{IMAGE}") else 0
start = b""
if size:
    with lzma.open(f"{FOLDER}/{IMAGE}") as f:
        start = f.read(200 << 20)                      # (the card's layout, and the whole of its drive called BRICK)
blank = b"name=YOUR WIFI NAME\r\npassword=YOUR WIFI PASSWORD"
check(f"the Debian card's image is in the folder ({IMAGE}: {size >> 20} MB, under the 100 MB GitHub takes): a whole "
      f"card's, with its drive called BRICK, the wifi.txt on it the blank one (nobody's WiFi)",
      1 << 20 < size < 100 << 20 and start[512:520] == b"EFI PART" and b"BRICK      " in start and blank in start)
check("...its README says where the image is and how to use it: flashed to a card, your WiFi in wifi.txt on the "
      "drive called BRICK, then in over SSH; and no address of anyone's own in it", f"[`{IMAGE}`]({IMAGE})" in readme
      and "Raspberry Pi Imager" in readme and "Etcher" in readme and "`wifi.txt`" in readme and "`BRICK`" in readme
      and "    ssh root@ADDRESS\n" in readme and not re.search(r"\b\d+\.\d+\.\d+\.\d+\b", readme))
own_readme = open(ROOT + "/README.md").read()
check("Pietato's own README sends a Brick Pro to this folder's README, and gives this folder's setup.sh to run",
      "TrimUI Brick Pro" in own_readme and "(trimui-brick-pro/README.md)" in own_readme
      and "bash trimui-brick-pro/setup.sh" in own_readme)
check("...the project's web page, which is a Raspberry Pi's, says nothing of it",
      not any(w in open(ROOT + "/docs/index.html").read().lower() for w in ("trimui", "brick pro", "spruce")))
quick = open(ROOT + "/setup.sh").read()
quick = quick[quick.index("quick_update() {"):quick.index("if quick_update; then")]
check("on a Pi, nothing of the folder's put in: an update that changed only it is a quick one (test_update_quick "
      "tries it)", re.search(r"^\s*docs/\*\|.*\|trimui-brick-pro/\*\|.*\) ;;\s+# \(never put in\)$", quick, re.M))

# ---- the whole of it, on something that isn't a Brick: from its own folder, what the Pietato folder's own does ------
# (the real setup.sh --update on a Pi, in a mount namespace: tests/fixtures/setupspin; then each of the two again)
F = SP + "/setupspin/full"
shutil.rmtree(F + "/repo", ignore_errors=True)
shutil.copytree(ROOT, F + "/repo", symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
for f in ("hold.log", "stub.log"):
    if os.path.exists(f"{F}/{f}"):
        os.remove(f"{F}/{f}")
env = dict(os.environ, HOLD_LOG=F + "/hold.log", STUB_LOG=F + "/stub.log", SETUP_GIT="1", SETUP_ARGS="--update",
           SETUP_STDIN="/dev/null", AFTER="setup.sh --update|trimui-brick-pro/setup.sh --update")
env.pop("GIT_TERMINAL_PROMPT", None)
env.pop("PITATO_MODEL_FILE", None)
p = subprocess.run(["unshare", "-m", "bash", F + "/inner.sh"], env=env, stdin=subprocess.DEVNULL,
                   capture_output=True, text=True, timeout=1800)
whole = p.stdout + p.stderr
open(S + "/whole.out", "w").write(whole)


def after(cmd):
    """What a script run after the first setup said, its exit code, and what was left then."""
    try:
        said, rest = whole.split(f"=== {cmd}\n", 1)[1].split(f"=== EXIT {cmd}:", 1)
    except (IndexError, ValueError):
        return [], None, {}
    left = dict(re.findall(r"^([A-Z]+) AFTER: (.*)$", rest.split("=== ", 1)[0], re.M))
    return said.strip().splitlines(), rest.split("\n", 1)[0].strip(), left


own_said, own_rc, own_left = after("setup.sh --update")
its_said, its_rc, its_left = after("trimui-brick-pro/setup.sh --update")
check(f"the Pietato folder's own setup.sh --update on a Pi, then again: done (exit {own_rc}, {len(own_said)} lines)",
      "SETUP EXIT: 0" in whole and own_rc == "0" and len(own_said) > 20)
differ = [(x, y) for x, y in zip(own_said, its_said) if x != y][:2]
check(f"...then the Brick's, from its own folder: it finds the Pietato folder above, and does just what the other "
      f"did (exit {its_rc}; {len(its_said)} lines, the same: {not differ and len(its_said) == len(own_said)})",
      its_rc == "0" and its_said == own_said and its_left == own_left and bool(its_left.get("LOCAL")))
if differ:
    print("    ", differ)

if not all(ok_all):
    print(open(S + "/card.out").read()[-2500:])
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
