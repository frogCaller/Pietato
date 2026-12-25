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
amixer there: Pietato starts all the same; where spruce runs the Brick, they're left to it. Its own microphone's ways
in, shut as it starts too, opened for Home > Intercom the first time it's asked for. Set up again while
Pietato's on (an update does that): the runner put in takes over from the one that's on when Pietato's next started
again, as the same process; none newer, and the one that's on carries on. System > Update software there, with no
systemd: its update's run as a job of its own by a systemd-run setup.sh puts in, started as systemd would start it
(nothing of Pietato's set for it: where its sound goes, say), its systemctl says whether it's still going, one at a
time, and nothing else is run that way. Pietato's real updater (pitato/update.py, with the Brick's helper's own lines
for it run over it) is tried through them on a pretend Brick, from a Pietato folder with a GitHub of its own: the
newest version fetched, the Brick's own setup.sh run to put it in (never the folder's own), its steps on Pietato's
screen, Pietato started again and the Brick not; nothing newer, nothing done; Pietato closed meanwhile, and where a Pi
would restart to start in the new version the Brick's left on; with no systemd-run beside the helper, or a Pietato
folder from before the Brick's own setup.sh, it says how by hand. That setup.sh's part: at an update's end it leaves
starting Pietato again to Update software (by hand, it does it itself), and an update that changed the Brick's own
setup.sh isn't a quick one there (the whole of it runs). And the file itself: in step with the Pietato folder's
setup.sh, and run from its own folder with the Pietato folder the one above. The card image that starts a Brick in
Debian, in the folder too: a whole card's, small enough for GitHub, nobody's WiFi in it; its README says how to use it,
and Pietato's own README sends a Brick Pro there. Last, the whole of the setup.sh run from its folder on a Pi (the
setup tests' own mount namespace, tests/fixtures/setupspin): line for line what the Pietato folder's own setup.sh does
there."""
import ast, difflib, lzma, os, re, shutil, subprocess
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
qa = next(i for i, ln in enumerate(lines) if ln.startswith("quick_update() {"))    # (which updates are quick ones)
qb = next(i for i in range(qa, len(lines)) if lines[i] == "}") + 1
open(S + "/quickfn.sh", "w").write("\n".join(lines[qa:qb]) + "\n")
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
open(S + "/pretend.py", "w").write(f"""import os, signal, sys, time
signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
open({S + '/ups'!r}, "a").write(sys.argv[0] + "\\n")
open({S + '/names'!r}, "a").write(os.environ.get("PIETATO_BRICK_NAME", "?") + "|"
                                  + os.environ.get("PIETATO_BRICK_UPDATE", "") + "\\n")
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
: > {S}/power.calls; : > {S}/ups; : > {S}/names
runners() {{ grep -l 'pietato-brick/ru[n]' /proc/[0-9]*/cmdline 2> /dev/null | wc -l; }}   # (a runner; its web page's)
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
ln -s brick_sound.py "$BRICK_LIB/brick_band.py"
brick_install; echo "INSTALL: $?"
echo "MNT: [$(ls -A /mnt | tr '\\n' ' ')]"
echo "LINK: $(readlink /usr/local/bin/systemctl)"
python3 -m py_compile "$BRICK_LIB"/brick.py "$BRICK_LIB"/brick_emu.py "$BRICK_LIB"/brick_term.py \
  "$BRICK_LIB"/brick_sound.py "$BRICK_LIB"/brick_wifi.py "$BRICK_LIB"/brick_bt.py "$BRICK_LIB"/brick_bus.py
echo "COMPILES: $?"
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
RPID="$(cat /run/pietato-brick/pid)"
echo "RUNNERS before: $(runners)"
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
echo "RUNNER PID: $RPID then $(cat /run/pietato-brick/pid), $(runners) of them"
echo "NAMES: [$(tr '\\n' '/' < {S}/names)]"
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
echo "TOOK OVER then: $(grep -c "newer runner" /run/pietato-brick/log)"
PIETATO_UPDATE_QUICK={S}/quick bash {S}/final.sh yes < /dev/null > {S}/final6.out 2>&1
echo "UPDATE, BUTTON: $? [$(tr '\\n' '|' < {S}/final6.out)] quick: $([ -e {S}/quick ] && echo made) ups $(ups)"
# a job of its own, as System > Update software hands its update to systemd-run (from Pietato, which has where its
# sound goes set for it); and what an update ends with when it can't just start Pietato again: a restart asked for
cat > {S}/update.sh <<'JOB'
#!/bin/bash
D="$(dirname "$0")"
echo "args: $* session: $(cut -d' ' -f6 /proc/$$/stat) pid: $$ stdin: $(readlink /proc/$$/fd/0)" > "$D/job.out"
echo "in $PWD, sound [${{ALSA_CONFIG_PATH:-}}], told [${{PIETATO_BRICK_UPDATE:-}}], first ${{PATH%%:*}}" > "$D/job.env"
sleep 2
systemctl reboot > "$D/job.reboot" 2>&1
JOB
JOB="$BRICK_LIB/systemd-run"
"$CTL" is-active -q pitato-update; echo "JOB before: $?"
ALSA_CONFIG_PATH=/pietato/own "$JOB" --quiet --collect --unit=pitato-update "--description=Pietato update" \\
  /bin/bash {S}/update.sh /the/folder root
echo "JOB: $?"
echo "JOB going: $("$CTL" is-active pitato-update) $?"
"$JOB" --quiet --collect --unit=pitato-update /bin/bash {S}/update.sh again 2> {S}/job2.err
echo "JOB twice: $? [$(tail -n 1 {S}/job2.err)]"
"$JOB" --unit=something-else /bin/true 2> /dev/null; echo "JOB other: $?"
sleep 3
echo "JOB over: $("$CTL" is-active pitato-update) $?"
echo "JOB said: $(cat {S}/job.out)"
echo "JOB had: $(cat {S}/job.env)"
echo "JOB restart: [$(cat {S}/job.reboot)] asked of the Brick: [$(tr '\\n' '|' < {S}/power.calls)]"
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
      modes == {"brick.py": "644", "brick_bt.py": "644", "brick_bus.py": "755",
                "brick_emu.py": "755", "brick_sound.py": "755", "brick_term.py": "644", "brick_wifi.py": "644",
                "busctl": "755", "run": "755", "sound.conf": "644", "systemctl": "755", "systemd-run": "755"}
      and said(out, "LINK") == LIB + "/systemctl")
check(f"...its starter for Pietato's sound player (the other name it had is gone); its "
      f"WiFi's part and its Bluetooth's (test_brick_wifi and test_brick_bluetooth try them); Python reads each of its "
      f"files (exit {said(out, 'COMPILES')})",
      "brick_band.py" not in modes and said(out, "COMPILES") == "0")
how1, how2 = part(out, "HOW1"), part(out, "HOW2")
check("how to open it, at the end: by typing systemctl start pitato, on any Debian; with START, on a card made for "
      "the Brick; and how to close it, and where its log is",
      "Open it on the Brick: type  systemctl start pitato" in how1 and "START" not in how1
      and "Open it on the Brick: press START in its terminal." in how2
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
check(f"restart: Pietato again (started {said(out, 'UPS')} times, still active: {said(out, 'ACTIVE restarted')})",
      said(out, "RESTART") == "0" and said(out, "UPS") == "2" and said(out, "ACTIVE restarted") == "0")
log = part(out, "LOG")
rpid = re.fullmatch(r"(\d+) then (\d+), (\d+) of them", said(out, "RUNNER PID") or "")
names = (said(out, "NAMES") or "").strip("[]").split("/")
check(f"...by the runner that set-up put in, which took over from the one that was on (what each Pietato was "
      f"started as: {names[:2]}), as the same process ({said(out, 'RUNNER PID')}: it and its web page's, as "
      f"before: {said(out, 'RUNNERS before')}), and said so in its log",
      names[:2] == ["TrimUI Brick Pro|", "TrimUI Brick Pro, set up once more while Pietato is on|"]
      and rpid is not None and rpid.group(1) == rpid.group(2) and rpid.group(3) == "2"
      and said(out, "RUNNERS before") == "2" and log.count("A newer runner's been put in") == 1)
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
check(f"...by the runner that's on, when none newer was put in meanwhile (took over: {said(out, 'TOOK OVER then')})",
      said(out, "TOOK OVER then") == "0")
check(f"setup.sh --update from System > Update software (it's told Pietato starting again is all it takes, and "
      f"leaves that to it): nothing started by it ({said(out, 'UPDATE, BUTTON')})",
      said(out, "UPDATE, BUTTON") == "0 [] quick: made ups 4")
job = re.fullmatch(r"args: /the/folder root session: (\d+) pid: (\d+) stdin: /dev/null", said(out, "JOB said") or "")
check(f"its systemd-run: Pietato's update started as a job of its own (exit {said(out, 'JOB')}), in a session of "
      f"its own with what it was given ({said(out, 'JOB said')})", said(out, "JOB") == "0" and job is not None
      and job.group(1) == job.group(2))
check(f"...started as systemd starts one, with nothing of Pietato's set for it ({said(out, 'JOB had')})",
      said(out, "JOB had") == f"in /, sound [], told [1], first {LIB}")
check(f"...its systemctl says whether it's still going, from the moment it's started (before: exit "
      f"{said(out, 'JOB before')}; then: {said(out, 'JOB going')}; after: {said(out, 'JOB over')})",
      said(out, "JOB before") == "3" and said(out, "JOB going") == "active 0"
      and said(out, "JOB over") == "inactive 3")
check(f"...a restart of the Brick asked for by it (an update's last step, on a Pi): the Brick's left on, and it "
      f"says so ({said(out, 'JOB restart')})", said(out, "JOB restart") == "[The Brick's left on: Pietato has "
      "what's new the next time it's opened.] asked of the Brick: []")
check(f"...one at a time, said as systemd says it ({said(out, 'JOB twice')}); nothing else is run that way "
      f"(exit {said(out, 'JOB other')})", (said(out, "JOB twice") or "").startswith("1 [")
      and "already" in said(out, "JOB twice") and said(out, "JOB other") == "1")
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

# ---- System > Update software there: Pietato's own updater, through the Brick's stand-ins ---------------------------
# (pitato/update.py as it is, with the part of the Brick's helper that changes it run over it; a Pietato folder that's
# a git clone, with a GitHub of its own beside it, a version newer there; the Brick's own setup.sh in it a pretend
# one that ends as the real one does)
mark = "<<'BRICK'\n"
helper = setup[setup.index(mark) + len(mark):]
open(S + "/helper.py", "w").write(helper[:helper.index("\nBRICK\n") + 1])
UP = S + "/up"
os.makedirs(UP + "/home")
os.makedirs(UP + "/Old")                               # (a Pietato folder from before the Brick's own setup.sh)
GIT_ENV = dict(os.environ, HOME=UP + "/home", GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="Sam", GIT_COMMITTER_NAME="Sam",
               GIT_AUTHOR_EMAIL="sam@example.com", GIT_COMMITTER_EMAIL="sam@example.com")
for name in ("GIT_CONFIG_GLOBAL", "XDG_CONFIG_HOME", "GIT_DIR", "GIT_WORK_TREE"):
    GIT_ENV.pop(name, None)


def git(*args, cwd=None):
    r = subprocess.run(["git", "-c", "safe.directory=*"] + list(args), cwd=cwd, env=GIT_ENV, capture_output=True,
                       text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


def commit(tree, name, text, note):
    os.makedirs(os.path.dirname(f"{tree}/{name}"), exist_ok=True)
    open(f"{tree}/{name}", "w").write(text)
    git("add", "-A", cwd=tree)
    git("commit", "-q", "-m", note, cwd=tree)
    return git("rev-parse", "HEAD", cwd=tree)


git("init", "-q", "--bare", "-b", "main", UP + "/origin.git")
git("init", "-q", "-b", "main", UP + "/work")
git("remote", "add", "origin", UP + "/origin.git", cwd=UP + "/work")
open(UP + "/work/setup.sh", "w").write(f"""#!/bin/bash
# (the Pietato folder's own setup.sh: a Raspberry Pi's and a PC's. Never run on a Brick)
echo "OWN $*" >> {UP}/setup.calls
""")
ONE = commit(UP + "/work", "trimui-brick-pro/setup.sh", f"""#!/bin/bash
# A pretend Brick's own setup.sh: what it was run with, kept; a step, said (and stayed on while this test has it
# held, so it's seen); what's put in, noted (as the real one does); then the real one's own end (as this test cut it
# out of it)
HERE="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/.." && pwd)"
echo "BRICK $* quick=${{PIETATO_UPDATE_QUICK:+told}} user=${{SUDO_USER:-}} sound=[${{ALSA_CONFIG_PATH:-}}]" \\
  "in=$(readlink /proc/$$/fd/0)" >> {UP}/setup.calls
echo "==> A pretend step"
sleep 0.5
i=0; while [ -e {UP}/hold ] && [ "$i" -lt 400 ]; do sleep 0.1; i=$((i + 1)); done
git -c safe.directory='*' -C "$HERE" rev-parse HEAD > {UP}/installed-commit
exec bash {S}/final.sh yes
""", "one")
git("push", "-q", "origin", "main", cwd=UP + "/work")
git("clone", "-q", UP + "/origin.git", UP + "/Pietato")
open(UP + "/installed-commit", "w").write(ONE + "\n")
TWO = commit(UP + "/work", "pitato/newer.py", "# newer\n", "two")
git("push", "-q", "origin", "main", cwd=UP + "/work")
THREE = commit(UP + "/work", "pitato/newest.py", "# newest\n", "three")
git("push", "-q", "origin", "main:next", cwd=UP + "/work")        # (kept aside: main's newest later on)
open(S + "/updrive.py", "w").write(r"""import ast, os, shutil, subprocess, sys, time
ROOT, S, UP, LIB, WHAT = sys.argv[1:6]
sys.path.insert(0, ROOT)
from pitato import update  # noqa: E402
update.UPDATE_LOG, update.INSTALLED = UP + "/update.log", UP + "/installed-commit"
# the Brick's helper's own lines for Update software (brick.py's, in setup.sh: from where it names what it says by
# hand to where it's done with Pietato's updater), run here as they are, beside its systemd-run (or, bare: nothing)
tree = ast.parse(open(S + "/helper.py").read())
at = [k for k, n in enumerate(tree.body) if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") ==
      "UPDATE_BY_HAND"]
ns = {"os": os, "HERE": UP + "/nowhere" if WHAT == "bare" else LIB}
if at:
    end = next((k for k in range(at[0], len(tree.body)) if isinstance(tree.body[k], ast.If)), at[0])
    exec(compile(ast.Module(body=tree.body[at[0]:end + 1], type_ignores=[]), "brick.py", "exec"), ns)
own = update.UPDATE_SH.count('bash "$DIR/setup.sh" --update')
its = update.UPDATE_SH.count('bash "$DIR/trimui-brick-pro/setup.sh" --update')
print(f"{WHAT} HELPER: updates {ns.get('UPDATES')}, the folder's own setup.sh in its script {own}, the Brick's {its}")
found = shutil.which("systemd-run") or ""
u = update.Updater(UP + "/Pietato")
if WHAT == "bare":
    print(f"bare BEGIN: {u.begin()}")
    raise SystemExit(0)
if os.path.dirname(found) != LIB:                      # (never this machine's own systemd)
    print(f"{WHAT} BEGIN: not tried (systemd-run here is {found or 'nowhere'})")
    raise SystemExit(0)
if WHAT == "first":
    print(f"first OLD FOLDER: {update.Updater(UP + '/Old').begin()}")
HOLD = UP + "/hold"                                    # (the pretend setup.sh stays on its step while this is there)
open(HOLD, "w").close()
t0 = time.monotonic()
began = u.begin()
print(f"{WHAT} BEGIN: {began!r}, at once: {time.monotonic() - t0 < 5}")
seen, end = [], time.monotonic() + 90
if WHAT == "first":
    print(f"first TWICE: {u.begin()}")
while began is None and time.monotonic() < end:
    now = u.progress()
    if not seen or seen[-1] != now:
        seen.append(now)
    if now[0] != "going":
        break
    if now[1] == "A pretend step" and os.path.exists(HOLD):
        if WHAT == "closed":                           # (Pietato closed, partway through)
            subprocess.run([LIB + "/systemctl", "stop", "pitato"])
        os.remove(HOLD)
    time.sleep(0.1)
if os.path.exists(HOLD):
    os.remove(HOLD)
print(f"{WHAT} SEEN: " + " / ".join(f"{a}: {b}" for a, b in seen))
""")
open(S + "/names", "w").close()
out = run("update", f"""
brick_systemctl; brick_install > /dev/null
cp {S}/pretend.py "$BRICK_LIB/brick.py"
"$CTL" start pitato; upto 1
drive() {{            # (as Pietato runs it: the Brick's folder first where it looks, where its sound goes set for it)
  PATH="$BRICK_LIB:$PATH" ALSA_CONFIG_PATH=/pietato/own python3 {S}/updrive.py {ROOT} {S} {UP} "$BRICK_LIB" "$1" 2>&1
}}
over() {{ local i; for i in $(seq 200); do "$CTL" is-active -q pitato-update || return 0; sleep 0.2; done; return 1; }}
at() {{ git -c safe.directory='*' -C {UP}/Pietato rev-parse HEAD; }}
status() {{ cat /run/pitato/update.status 2> /dev/null; }}
calls() {{ tr '\\n' '|' < {UP}/setup.calls 2> /dev/null; }}
drive bare
drive first; over; echo "first OVER: $?"
upto 2
echo "first THEN: $(status), at $(at), started $(ups) times, Pietato $("$CTL" is-active pitato)"
echo "first RAN: [$(calls)] asked of the Brick: [$(tr '\\n' '|' < {S}/power.calls)]"
echo "LOG1<<"; cat {UP}/update.log 2> /dev/null; echo ">>LOG1"
drive same; over
echo "same THEN: $(status), started $(ups) times, set up $(grep -c . {UP}/setup.calls) times"
git --git-dir={UP}/origin.git update-ref refs/heads/main refs/heads/next        # (a newer version on main)
drive closed; over
sleep 0.5
echo "closed THEN: $(status), at $(at), started $(ups) times, Pietato $("$CTL" is-active pitato)"
echo "closed RAN: $(grep -c . {UP}/setup.calls) times; asked of the Brick: [$(tr '\\n' '|' < {S}/power.calls)]"
echo "LOG3<<"; cat {UP}/update.log 2> /dev/null; echo ">>LOG3"
# Pietato opened by something Pietato's update started: not told it's the update's
PIETATO_BRICK_UPDATE=1 "$CTL" start pitato; upto 3
echo "TOLD: [$(tr '\\n' '/' < {S}/names)]"
"$CTL" stop pitato
""")
BY_HAND = "Update by hand on the Brick: trimui-brick-pro/README.md says how"
check(f"System > Update software on a Brick, by its helper's own lines over Pietato's updater: with its systemd-run "
      f"beside it, the update's told to run the Brick's own setup.sh, not the folder's ({said(out, 'first HELPER')})",
      said(out, "first HELPER") == "updates True, the folder's own setup.sh in its script 0, the Brick's 1")
check(f"...with none beside it, or a Pietato folder from before the Brick's own setup.sh: pressed, it says how by hand "
      f"({said(out, 'bare HELPER')}; {said(out, 'bare BEGIN')}; {said(out, 'first OLD FOLDER')})",
      said(out, "bare HELPER") == "updates False, the folder's own setup.sh in its script 1, the Brick's 0"
      and said(out, "bare BEGIN") == BY_HAND and said(out, "first OLD FOLDER") == BY_HAND)
check(f"pressed: the update's started, as a job of its own ({said(out, 'first BEGIN')}); pressed again meanwhile: "
      f"{said(out, 'first TWICE')}", said(out, "first BEGIN") == "None, at once: True"
      and said(out, "first TWICE") == "It's updating already" and said(out, "first OVER") == "0")
seen = (said(out, "first SEEN") or "").split(" / ")
check(f"...how it's getting on, on Pietato's screen ({seen}): the Brick's setup.sh's own steps, then the new version "
      f"starting", "going: A pretend step" in seen and all(x.startswith("going: ") for x in seen[:-1])
      and seen[-1] == "restarting: The new version starts in a moment")
check(f"...the newest version fetched, and put in by the Brick's own setup.sh: run once, with --update, told who "
      f"it's for and that Pietato starting again is all it takes, with nothing of Pietato's set for it "
      f"({said(out, 'first RAN')})", said(out, "first RAN") == "[BRICK --update quick=told user=root sound=[] "
      "in=/dev/null|] asked of the Brick: []")
log1 = part(out, "LOG1")
check(f"...then Pietato's started again, and the Brick isn't ({said(out, 'first THEN')})",
      said(out, "first THEN") == f"done, at {TWO}, started 2 times, Pietato active"
      and "==> Starting Pietato again" in log1 and "Restarting the Pi" not in log1)
check(f"nothing newer: it says it's up to date, and nothing's set up or started again ({said(out, 'same SEEN')}; "
      f"{said(out, 'same THEN')})", (said(out, "same SEEN") or "").endswith("uptodate: Pietato is up to date")
      and said(out, "same THEN") == "uptodate, started 2 times, set up 1 times")
log3 = part(out, "LOG3")
check(f"Pietato closed while a newer version's put in: it's put in all the same ({said(out, 'closed RAN')}), and where "
      f"a Pi would restart to start in it, the Brick's left on ({said(out, 'closed THEN')})",
      said(out, "closed RAN") == "2 times; asked of the Brick: []"
      and said(out, "closed THEN") == f"restart, at {THREE}, started 2 times, Pietato inactive"
      and log3.rstrip().endswith("The Brick's left on: Pietato has what's new the next time it's opened."))
check(f"...and a Pietato opened by something the update started isn't told it's the update's ({said(out, 'TOLD')})",
      said(out, "TOLD") == "[TrimUI Brick Pro|/TrimUI Brick Pro|/TrimUI Brick Pro|/]")

# ---- which updates are quick ones, on a Brick: not one that changed the Brick's own setup.sh ------------------------
Q = S + "/qrepo"
git("init", "-q", "-b", "main", Q)
commit(Q, "setup.sh", "# the Pietato folder's own\n", "one")
commit(Q, "trimui-brick-pro/setup.sh", "# the Brick's own\n", "two")
commit(Q, "trimui-brick-pro/README.md", "The Brick\n", "three")
BASE = commit(Q, "pitato/app.py", "# Pietato\n", "four")
out = run("quick", f"""
for d in /etc/systemd/system /usr/local/share /var/lib; do mount -t tmpfs tmpfs "$d" || exit 9; done
mkdir -p /usr/local/share/pitato/pitato /var/lib/pitato
: > /etc/systemd/system/pitato.service; : > /etc/systemd/system/pitato-web.service; : > /usr/local/bin/pitato.py
quick() {{            # quick BRICK: the real quick_update, there (0: Pietato's own files are all that go in)
  ( HERE={Q} UPDATE=yes BRICK="$1" PIETATO_UPDATE_QUICK={S}/q; . {S}/quickfn.sh; quick_update; echo $? )
}}
change() {{ echo "$2" >> "{Q}/$1"; git -C {Q} add -A; git -C {Q} commit -q -m "$1"; }}
export HOME={UP}/home GIT_CONFIG_NOSYSTEM=1 GIT_AUTHOR_NAME=Sam GIT_COMMITTER_NAME=Sam
export GIT_AUTHOR_EMAIL=sam@example.com GIT_COMMITTER_EMAIL=sam@example.com
echo {BASE} > /var/lib/pitato/installed-commit
echo "SAME: brick $(quick yes), elsewhere $(quick no)"
change pitato/app.py "# newer"; change trimui-brick-pro/README.md "More"
echo "OWN FILES: brick $(quick yes), elsewhere $(quick no)"
change trimui-brick-pro/setup.sh "# newer"
echo "ITS SETUP: brick $(quick yes), elsewhere $(quick no)"
git -C {Q} rev-parse HEAD > /var/lib/pitato/installed-commit
echo "# by hand" >> {Q}/trimui-brick-pro/setup.sh                 # (changed here, by hand, and not a version yet)
echo "ITS SETUP, BY HAND: brick $(quick yes), elsewhere $(quick no)"
git -C {Q} checkout -q -- trimui-brick-pro/setup.sh
change setup.sh "# newer"
echo "OWN SETUP: brick $(quick yes), elsewhere $(quick no)"
""")
check(f"a quick update on a Brick (Pietato's own files put in, nothing else): when they're all that changed, and the "
      f"Brick's README ({said(out, 'OWN FILES')}; nothing changed: {said(out, 'SAME')})",
      said(out, "OWN FILES") == "brick 0, elsewhere 0" and said(out, "SAME") == "brick 0, elsewhere 0")
check(f"...not when the Brick's own setup.sh changed (its helper, runner and stand-ins are in it: the whole of it "
      f"runs), in a version ({said(out, 'ITS SETUP')}) or by hand ({said(out, 'ITS SETUP, BY HAND')}); anywhere else "
      f"nothing of that folder's put in; nor when the folder's own setup.sh did ({said(out, 'OWN SETUP')})",
      said(out, "ITS SETUP") == "brick 1, elsewhere 0" and said(out, "ITS SETUP, BY HAND") == "brick 1, elsewhere 0"
      and said(out, "OWN SETUP") == "brick 1, elsewhere 1")
# what the helper looks for in Pietato's update script is there, once (were it not, it would say to update by hand)
consts = {}
for node in ast.parse(open(S + "/helper.py").read()).body:
    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
        consts[getattr(node.targets[0], "id", "")] = node.value.value
script = next(n.value.value for n in ast.parse(open(ROOT + "/pitato/update.py").read()).body
              if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "UPDATE_SH")
check(f"the line of Pietato's update script that its helper changes ({consts.get('OWN_SETUP')!r}) is in it, once; "
      f"what it's changed to runs the Brick's own setup.sh ({consts.get('BRICK_SETUP')!r})",
      script.count(consts.get("OWN_SETUP") or "\0") == 1 and consts.get("UPDATE_BY_HAND") == BY_HAND
      and consts.get("BRICK_SETUP") == 'bash "$DIR/trimui-brick-pro/setup.sh" --update')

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

# ---- its Bluetooth: what it takes put in, on a card of Debian's own --------------------------------------------------
# (/etc a copy, and /usr/sbin links to what's in it: nothing of this machine's is changed)
out = run("bluetooth", f"""
rm -rf {S}/etc {S}/sbin.real; cp -a /etc {S}/etc; mount --bind {S}/etc /etc || exit 9
mkdir -p {S}/sbin.real; mount --bind "$(readlink -f /usr/sbin)" {S}/sbin.real || exit 9
mount -t tmpfs tmpfs /usr/sbin || exit 9
ln -s {S}/sbin.real/* /usr/sbin/; rm -f /usr/sbin/policy-rc.d
rm -rf /etc/bluetooth; mkdir /etc/bluetooth
cat > /usr/local/bin/apt-get <<'APT'
#!/bin/sh
/usr/sbin/policy-rc.d udev start 2> /dev/null
echo "$* (may it start: $?)" >> {S}/apt.calls
for no in $(cat {S}/apt.no 2> /dev/null); do case " $* " in *" $no "*) exit 100 ;; esac; done
APT
chmod 755 /usr/local/bin/apt-get
P=/usr/sbin/policy-rc.d
put_in() {{                                # put_in NAME: what setup.sh does there, and what's there after
  : > {S}/apt.calls
  echo "$1 SAID: $(brick_bluetooth | tr '\n' '|') $?"
  echo "$1 APT: $(tr '\n' '|' < {S}/apt.calls)"
  echo "$1 POLICY: [$(cat "$P" 2> /dev/null | tail -n 1)]"
  echo "$1 CONF: $(tr '\n' '|' < /etc/bluetooth/main.conf)"
}}
printf '[General]\n#Name = x\n[Policy]\n# AutoEnable defines it\n#AutoEnable = false\n' > /etc/bluetooth/main.conf
put_in FIRST
put_in AGAIN
printf '[General]\n[Policy]\nReconnectAttempts=7\n' > /etc/bluetooth/main.conf
printf "#!/bin/sh\n# (Pietato's setup.sh, while it installs Bluetooth)\nexit 101\n" > "$P"; chmod 755 "$P"
put_in LEFT
printf '#!/bin/sh\nexit 101\n' > "$P"; chmod 755 "$P"
put_in IMAGE
rm -f "$P"
echo bluez-alsa-utils > {S}/apt.no; put_in QUIET
echo p7zip-full > {S}/apt.no; put_in PACKED
echo bluez > {S}/apt.no; put_in NONE
net() {{ echo "$*" >> {S}/net.calls; }}      # (the Brick's groups, and the users those programs run as)
getent() {{ [ "$*" = "group 3003" ] && [ -e {S}/net.group ] && echo "aid_inet:x:3003:_apt,root"; }}
groupadd() {{ net groupadd "$@"; }}
usermod() {{ net usermod "$@"; }}
id() {{ case "$1" in avahi|shairport-sync) [ ! -e {S}/apt.none ] ;; *) command id "$@" ;; esac; }}
air() {{                                   # AirPlay's part, the same way
  : > {S}/apt.calls; : > {S}/net.calls
  echo "$1 SAID: [$(brick_airplay | tr '\n' '|')] $?"
  echo "$1 NET: $(tr '\n' '|' < {S}/net.calls)"
  echo "$1 APT: $(tr '\n' '|' < {S}/apt.calls)"
  echo "$1 POLICY: [$(cat "$P" 2> /dev/null | tail -n 1)]"
}}
printf '#!/bin/sh\necho "$*" >> {S}/rc.calls\n' > /usr/local/bin/update-rc.d; chmod 755 /usr/local/bin/update-rc.d
: > {S}/apt.no; : > {S}/net.group; air AIR
echo "RC: $(tr '\n' '|' < {S}/rc.calls)"
echo shairport-sync > {S}/apt.no; : > {S}/apt.none; air AIRNONE; rm -f {S}/apt.none {S}/net.group
printf '#!/bin/sh\n' > /usr/local/bin/shairport-sync; chmod 755 /usr/local/bin/shairport-sync; air AIRHERE
""")
PAIR = ("Turn it on in Settings > Bluetooth, or on the web page, then pair controllers, keyboards and headphones.|"
        "(The first time, it downloads TrimUI's firmware, 127 MB, for the one program in it that its chip needs.)|")
APT = "install -y bluez dbus rfkill (may it start: 101)|"
APT2 = "install -y bluez-alsa-utils libasound2-plugin-bluez (may it start: 101)|"
NO_7Z = "(Couldn't install p7zip-full, which gets what its chip needs: Bluetooth won't work.)|"
if shutil.which("7z") or shutil.which("7zz"):          # (this machine's own would do)
    NO_7Z = PAIR
else:
    APT2 += "install -y p7zip-full (may it start: 101)|"
check(f"its Bluetooth, on a card of Debian's own: BlueZ, its bus, BlueALSA and 7-Zip put in, and nothing of them let "
      f"start itself up meanwhile, udev above all ({said(out, 'FIRST APT')}); after, it's as it was "
      f"({said(out, 'FIRST POLICY')})", said(out, "FIRST APT") == APT + APT2 and said(out, "FIRST POLICY") == "[]"
      and said(out, "FIRST SAID") == PAIR + " 0")
check(f"...BlueZ on as soon as it's started ({said(out, 'FIRST CONF')}), once however often it's set up; with no such "
      f"line in its settings, one put in ({said(out, 'LEFT CONF')})",
      said(out, "FIRST CONF") == said(out, "AGAIN CONF")
      == "[General]|#Name = x|[Policy]|# AutoEnable defines it|AutoEnable=true|"
      and said(out, "LEFT CONF") == "[General]|[Policy]|AutoEnable=true|ReconnectAttempts=7|")
check(f"...a set-up that was stopped halfway: what it left is gone after the next ({said(out, 'LEFT POLICY')}); a card "
      f"image being made has its own way to that, left as it is ({said(out, 'IMAGE POLICY')})",
      said(out, "LEFT APT") == APT + APT2 and said(out, "LEFT POLICY") == "[]"
      and said(out, "IMAGE POLICY") == "[exit 101]")
check(f"...what couldn't be put in is said, and setup.sh goes on ({said(out, 'QUIET SAID')}; {said(out, 'NONE SAID')}; "
      f"{said(out, 'PACKED SAID')})", said(out, "PACKED SAID") == NO_7Z + " 0" and said(out, "QUIET SAID")
      == "(Couldn't install BlueALSA: sound won't play through Bluetooth headphones.)|" + PAIR + " 0"
      and said(out, "NONE SAID") == "(Couldn't install BlueZ: Bluetooth won't work.)| 0"
      and said(out, "NONE APT") == APT and said(out, "NONE POLICY") == "[]")
check(f"AirPlay's Shairport Sync put in the same way, nothing of it let start ({said(out, 'AIR APT')}), nor by itself "
      f"after ({said(out, 'RC')}); it can't be: said ({said(out, 'AIRNONE SAID')}); there already: left as it is",
      said(out, "AIR APT") == "install -y shairport-sync (may it start: 101)|" and said(out, "AIR SAID") == "[] 0"
      and said(out, "AIR POLICY") == "[]" and said(out, "RC") == "shairport-sync disable|"
      and said(out, "AIRNONE SAID") == "[(Couldn't install shairport-sync: no AirPlay.)|] 0"
      and said(out, "AIRNONE POLICY") == "[]" and not said(out, "AIRHERE APT") and said(out, "AIRHERE SAID") == "[] 0")
LET = "usermod -aG aid_inet avahi|usermod -aG aid_inet shairport-sync|"
check(f"...and they may use the network: the Brick's kernel lets only root and one group ({said(out, 'AIR NET')}), "
      f"made if there's none ({said(out, 'AIRHERE NET')}); on one that has them already as well, or a phone never "
      f"finds it", said(out, "AIR NET") == LET and said(out, "AIRHERE NET") == "groupadd -g 3003 aid_inet|" + LET
      and not said(out, "AIRNONE NET"))
check("...on a Brick, its own way; anywhere else, the folder's own setup.sh's",
      'if [ "$BRICK" = yes ]; then brick_airplay; else airplay_in; fi' in setup)
step_at = setup.index('    echo "(Bluetooth and WiFi stay spruce\'s: set them up in its settings.')
check("...and none of it where spruce runs the Brick", setup.count("\n    brick_bluetooth\n") == 1
      and setup.rindex("if brick_spruce; then", 0, step_at) < step_at
      < setup.index("\n  else\n", step_at) < setup.index("\n    brick_bluetooth\n"))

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
strange = [ln for ln in gone if ln != "airplay_in" and not any(k in ln for k in KNOWN)]   # (AirPlay: its own way in)
check(f"in step with the Pietato folder's own setup.sh: every line of that is in it as it is, in order, but the "
      f"{len(gone)} the Brick's has its own way with (remade whenever setup.sh changes: {strange[:3]})",
      len(gone) == 9 and not strange and len(lines) > len(own) + 1500)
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
# ---- a video, or Bounce's balls: the Brick's CPU at its fastest while one plays, and as it was after -----------------
# (the helper's own lines for it, run as they are over a pretend media mode and pretend CPUs: folders as the kernel
# has them, a speed's files in one, each core's a link to it)
import contextlib, glob, io  # noqa: E402
tree = ast.parse(open(S + "/helper.py").read())
named = [getattr(n.targets[0], "id", "") if isinstance(n, ast.Assign) else "" for n in tree.body]
lines = [ast.unparse(n) for n in tree.body]
a = named.index("CPU_SPEED") if "CPU_SPEED" in named else None
b = next((k for k, ln in enumerate(lines) if ln.startswith("media.Media.tick = tick_speed")), None)
check(f"the Brick's helper has a part that holds the CPU's speed for a video ({a} to {b} of its {len(tree.body)} "
      f"parts), and lets it go as Pietato closes", a is not None and b is not None and a < b
      and re.search(r"finally:\n(?:.*\n)*? +speed\.want\(None\)", helper) is not None)
CPUS = S + "/cpus"


def cpu(name, ways, way="ondemand", low="408000", top="2000000", now="816000"):
    """A pretend machine's CPU speed: its folder (None: it has none)."""
    d = f"{CPUS}/{name}/cpufreq/policy0"
    os.makedirs(d)
    for f, v in (("governor", way), ("min_freq", low), ("max_freq", top), ("cur_freq", now),
                 ("available_governors", ways)):
        open(f"{d}/scaling_{f}", "w").write(v + "\n")
    for i in range(4):
        os.makedirs(f"{CPUS}/{name}/cpu{i}")
        os.symlink("../cpufreq/policy0", f"{CPUS}/{name}/cpu{i}/cpufreq")
    return d


class Player:
    def __init__(self, *args):
        self.args, self.rc = list(args), None

    def poll(self):
        return self.rc


def a_video(name, d=None, bounce=False):
    """Media mode on that machine, through a song, a video, its end, another stopped, and one on as Pietato closes:
    ({when: (its way of choosing a speed, its slowest)}, what the helper said, how often media mode's own tick ran).
    bounce: first Bounce's balls moving, then paused, then again, and gone from as a video starts."""
    class Media:
        proc, ticks, balls = None, 0, False

        def tick(self):
            Media.ticks += 1

    if bounce:                                         # (a Pietato that says when they're moving: screens/bounce.py)
        Media.bounce_moving = lambda self: self.balls

    ns = {"os": os, "glob": glob, "media": type("media", (), {"Media": Media})}
    out, seen = io.StringIO(), {}
    if a is None or b is None:
        return seen, "", 0
    os.environ["PIETATO_BRICK_CPUFREQ"] = f"{CPUS}/{name}/cpu[0-9]*/cpufreq"   # (where the helper looks: its own word)

    def look(when):
        if d:
            seen[when] = tuple(open(f"{d}/scaling_{f}").read().strip() for f in ("governor", "min_freq"))

    with contextlib.redirect_stdout(out):
        exec(compile(ast.Module(body=tree.body[a:b + 1], type_ignores=[]), "brick.py", "exec"), ns)
        m = Media()
        m.tick(); look("nothing on")
        if bounce:
            m.balls = True
            m.tick(); m.tick(); look("Bounce")
            m.balls = False
            m.tick(); look("paused")
            m.balls = True
            m.tick(); look("on again")
            m.balls = False
        m.proc = Player("mplayer", "-novideo", "-ao", "alsa", "song.mp3")
        m.tick(); look("a song")
        m.proc = Player("nice", "mplayer", "-vo", "fbdev2", "-vf", "format=bgr32", "film.mp4")
        m.tick(); m.tick(); look("a video")
        m.proc.rc = 0
        m.tick(); look("it ended")
        m.proc = Player("mplayer", "-vo", "fbdev2", "tv")
        m.tick(); look("a channel")
        m.proc = None
        m.tick(); look("stopped")
        m.proc = Player("mplayer", "-vo", "fbdev2", "tv")
        m.tick()
        ns["speed"].want(None); look("Pietato closed with one on")
        seen["says"] = ns["speed"].says()
    os.environ.pop("PIETATO_BRICK_CPUFREQ", None)
    return seen, out.getvalue(), Media.ticks


shutil.rmtree(CPUS, ignore_errors=True)
seen, said, ticks = a_video("brick", cpu("brick", "ondemand userspace performance"))
slow, fast = ("ondemand", "408000"), ("performance", "408000")
check(f"a Brick's CPU (its speed chosen by how busy it looks, from 408 MHz up): left so with nothing on and through a "
      f"song; at its fastest for a video, a channel and one more; as it was after each, and as Pietato closes ({seen})",
      [seen.get(k) for k in ("nothing on", "a song", "a video", "it ended", "a channel", "stopped",
                             "Pietato closed with one on")] == [slow, slow, fast, slow, fast, slow, slow])
check(f"...said in Pietato's log each time, with how it was going ({said.splitlines()[:2]}); media mode's own tick "
      f"run as ever ({ticks} of 8)", ticks == 8 and said.count("speed: the CPU at its fastest while a video plays "
                                                               "(it was: ondemand, at 816000 of 2000000)") == 3
      and said.count("speed: the CPU as it was again (ondemand, at 816000 of 2000000)") == 3
      and len(said.splitlines()) == 6)
seen, said, _ = a_video("bounce", cpu("bounce", "ondemand userspace performance"), bounce=True)
whens = ("nothing on", "Bounce", "paused", "on again", "a song", "a video", "it ended")
check(f"...and while Bounce's balls move, but not while it's paused or left ({seen}); said, as for a video "
      f"({said.splitlines()[:1]})", [seen.get(k) for k in whens] == [slow, fast, slow, fast, slow, fast, slow]
      and said.count("speed: the CPU at its fastest while Bounce plays (it was: ondemand, at 816000 of 2000000)") == 2
      and said.count("speed: the CPU at its fastest while a video plays ") == 3)
seen, said, _ = a_video("plain", cpu("plain", "ondemand userspace"))
check(f"one whose CPU has no such way of choosing a speed: its slowest put up to its fastest for a video, and back "
      f"({seen.get('a video')}, {seen.get('it ended')})", seen.get("a video") == ("ondemand", "2000000")
      and seen.get("it ended") == slow and seen.get("Pietato closed with one on") == slow)
seen, said, _ = a_video("fast", cpu("fast", "performance ondemand", way="performance"))
check(f"one that's at its fastest anyway: left alone, and nothing to put back ({seen.get('a video')}, "
      f"{seen.get('stopped')}; said once: {said.strip()!r})", {v for k, v in seen.items() if k != "says"} == {fast}
      and said.strip() == "speed: the CPU's speed is left as it is for a video (performance, at 816000 of 2000000)")
seen, said, ticks = a_video("none")
check(f"one whose CPU's speed isn't to be seen: nothing done, and no harm ({seen.get('says')!r}; {ticks} ticks)",
      seen.get("says") == "its speed isn't to be seen here" and ticks == 8 and said.count("\n") == 1)
# its own microphone, for the intercom: its chip's ways in, over a pretend card and amixer
a = named.index("CARDS_HERE") if "CARDS_HERE" in named else None
b = next((k for k, ln in enumerate(lines) if ln.startswith("if hasattr(media.Media, 'own_mic')")), None)
check(f"the Brick's helper has a part for its own microphone ({a} to {b})", a is not None and b is not None and a < b)
MIX = S + "/micmix"
os.makedirs(MIX + "/bin")
open(MIX + "/bin/amixer", "w").write(f"""#!/bin/sh
echo "$*" >> {MIX}/calls
[ "$1 $2" = "-c audiocodec" ] || exit 1
n="${{4#name=}}"
case "$3" in
  controls) i=1; for f in {MIX}/c/*; do i=$((i + 1)); echo "numid=$i,iface=MIXER,name='$(basename "$f")'"; done ;;
  cget) [ -f "{MIX}/c/$n" ] || exit 1
        printf "numid=5,iface=MIXER,name='%s'\n  : values=%s\n" "$n" "$(cat "{MIX}/c/$n")" ;;
  cset) [ -f "{MIX}/c/$n" ] && [ ! -e {MIX}/stuck ] || exit 1; echo "$5" > "{MIX}/c/$n"; echo "  : values=$5" ;;
esac
""")
os.chmod(MIX + "/bin/amixer", 0o755)


def a_mic(name, controls, records=True):
    """The Brick's microphone, asked for twice there: (what it is, what was said in the log, the card's controls
    after, how often amixer was asked)."""
    shutil.rmtree(MIX + "/c", ignore_errors=True)
    os.makedirs(MIX + "/c")
    open(MIX + "/calls", "w").close()
    for k, v in controls.items():
        open(f"{MIX}/c/{k}", "w").write(v + "\n")
    cards = f"{MIX}/cards-{name}"
    os.makedirs(cards + "/audiocodec/pcm0p")
    if records:
        os.makedirs(cards + "/audiocodec/pcm0c")
    if a is None or b is None:
        return None, "", {}, 0
    was = os.environ["PATH"]
    os.environ["PATH"], os.environ["PIETATO_BRICK_CARDS"] = MIX + "/bin:" + was, cards
    Media = type("Media", (), {"own_mic": lambda self: None})
    ns = {"os": os, "re": re, "glob": glob, "subprocess": subprocess, "SPEAKER": "audiocodec",
          "media": type("media", (), {"Media": Media})}
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(ast.Module(body=tree.body[a:b + 1], type_ignores=[]), "brick.py", "exec"), ns)
            got = [Media().own_mic(), Media().own_mic()]
    finally:
        os.environ["PATH"] = was
        os.environ.pop("PIETATO_BRICK_CARDS")
    return (got[0] if got[0] == got[1] else got, out.getvalue().strip(),
            {k: open(f"{MIX}/c/{k}").read().strip() for k in controls}, len(open(MIX + "/calls").read().splitlines()))


SHUT = {"ADCL Input MIC1 Boost Switch": "off", "ADCR Input MIC2 Boost Switch": "off", "MIC1 gain volume": "0",
        "MIC2 gain volume": "19", "Headphone Switch": "off", "digital volume": "0"}
mic, said, after, asked = a_mic("shut", SHUT)
check(f"the microphones' ways in shut, as its chip starts: opened, and turned up if they're all the way down, the rest "
      f"left alone ({after})", after == dict(SHUT, **{"ADCL Input MIC1 Boost Switch": "on", "MIC1 gain volume": "75%",
                                                       "ADCR Input MIC2 Boost Switch": "on"}))
check(f"...both its channels recorded ({mic}); once, and said in the log ({said})",
      mic == {"device": "plughw:CARD=audiocodec,DEV=0", "channels": 2} and asked == 8 and said.count("\n") == 0
      and "MIC1 Boost Switch: off, now on" in said and "MIC2 gain volume: 19" in said)
mic, said, after, asked = a_mic("open", dict(SHUT, **{"ADCL Input MIC1 Boost Switch": "on", "MIC1 gain volume": "7",
                                                       "ADCR Input MIC2 Boost Switch": "on"}))
check(f"...open already: left as they are ({said})", mic is not None and "now" not in said and after["MIC1 gain volume"]
      == "7")
open(MIX + "/stuck", "w").close()
mic, said, after, asked = a_mic("stuck", SHUT)
check(f"...ones that won't open: said, and it's tried all the same ({said})", mic is not None
      and "MIC1 Boost Switch: off, and it wouldn't change" in said)
os.remove(MIX + "/stuck")
mic, said, after, asked = a_mic("other", {"Headphone Switch": "off"})
check(f"...a kernel with no such controls ({said})", mic is not None and "none that amixer lists" in said)
mic, said, after, asked = a_mic("deaf", SHUT, records=False)
check(f"...a card that doesn't record: none ({mic}, {said})", mic is None and asked == 0 and after == SHUT)
# ...and what mplayer says when it can't keep up: in Pietato's log, with how fast the CPU was going as it said so
errs = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "player_errors"), None)
ns = {"re": re, "speed": type("speed", (), {"says": staticmethod(lambda: "ondemand, at 816000 of 2000000")})}
out = io.StringIO()
if errs is not None:
    exec(compile(ast.Module(body=[errs], type_ignores=[]), "brick.py", "exec"), ns)
    its = type("p", (), {"said": [], "stderr": [
        "           ************************************************\n",
        "           **** Your system is too SLOW to play this!  ****\n",
        "- Most common: broken/buggy _audio_ driver\n", "- Slow CPU\n", "LIRC support not available\n", "\n"]})()
    with contextlib.redirect_stdout(out):
        ns["player_errors"](its)
logged = out.getvalue().splitlines()
check(f"mplayer saying it can't keep up: in Pietato's log, with how the CPU was going as it said so ({logged}); what "
      f"it said kept as ever ({len(getattr(its, 'said', []))} lines)", errs is not None and logged == [
          "mplayer: Your system is too SLOW to play this! (the CPU: ondemand, at 816000 of 2000000)",
          "mplayer: - Most common: broken/buggy _audio_ driver"] and len(its.said) == 4)

# what's said of it, and where. Its README is its owner's to word, and to cut (what it says of spruceOS, say): only
# what would send someone wrong is looked for in it
readme = open(FOLDER + "/README.md").read()
runs = re.findall(r"^\s*(?:sudo )?bash (\S*setup\.sh)\b", readme, re.M)
check(f"its own README: the setup.sh it gives to run is this folder's, from the Pietato folder, to put Pietato in "
      f"and to update it by hand; never the Pietato folder's own, a Raspberry Pi's and a PC's ({sorted(set(runs))})",
      set(runs) == {"trimui-brick-pro/setup.sh"}
      and re.search(r"^\s*bash trimui-brick-pro/setup\.sh --update\s*$", readme, re.M) is not None)
lacks = [ln for ln in readme.split("\n") if ln.startswith("Not on the Brick")]
check(f"...it doesn't count Update software among what the Brick lacks (it has it now: {lacks}); and what a Pietato "
      f"put in before that says when it's pressed is its helper's own words",
      not any("Update software" in ln for ln in lacks) and "Update by hand on the Brick" in setup)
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
links = [ln for ln in re.findall(r"\]\(([^)\s]+\.img\.xz)\)", readme) if "://" not in ln]
check(f"...the card images its README links to in this folder are in it ({links}), and no address of anyone's own "
      f"is in the README", all(os.path.isfile(f"{FOLDER}/{ln}") for ln in links)
      and not re.search(r"\b\d+\.\d+\.\d+\.\d+\b", readme))
own_readme = open(ROOT + "/README.md").read()
check("Pietato's own README sends a Brick Pro to this folder's README",
      "TrimUI Brick Pro" in own_readme and "(trimui-brick-pro/README.md)" in own_readme)
page = open(ROOT + "/docs/index.html").read()
check("...the project's web page names it too, and its card's image, and nothing of spruce",
      "TrimUI Brick Pro" in page and ">brick-pro</code>" in page and "spruce" not in page.lower())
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
    """What a script run after the first setup said (how long something took to fail left out: git says, to the
    millisecond), its exit code, and what was left then."""
    try:
        said, rest = whole.split(f"=== {cmd}\n", 1)[1].split(f"=== EXIT {cmd}:", 1)
    except (IndexError, ValueError):
        return [], None, {}
    left = dict(re.findall(r"^([A-Z]+) AFTER: (.*)$", rest.split("=== ", 1)[0], re.M))
    said = re.sub(r" after \d+ ms:", " after some ms:", said)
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
