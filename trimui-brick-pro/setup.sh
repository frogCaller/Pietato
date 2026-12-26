#!/usr/bin/env bash
# setup.sh - set up Raspberry Pi OS Lite (Bookworm) on any Raspberry Pi with a screen, or Ubuntu 24.04 or Debian
#   12 or 13 on a PC
#   - in a RetroFlag GPi Case 2W (Pi Zero 2 W): the case screen as the console (with
#     GPIO 18/19 left free for the speaker), the case speaker, and its power switch:
#     switching off shuts the Pi down safely (GPIO 26 and 27, as RetroFlag's own script)
#   - in a RetroFlag GPi Case 2 (Compute Module 4): the case screen, or in its dock the TV
#     (picked as the Pi starts, GPIO 18 saying which; Pietato restarts the Pi when it's
#     docked or taken out), the case's sound, and its power switch, as the 2W's
#   - on any other Pi: the screen on HDMI as it is
#   - with PiSugar's Whisplay HAT on its pins (it asks): the HAT's screen as Pietato's own, SPI on for it, and
#     PiSugar's whisplay-daemon (which draws on the same screen) turned off
#   - on a PC (Intel or AMD, Ubuntu or Debian): every emulator built for it, and it starts in Pietato; with a desktop,
#     the terminal instead of the desktop at start-up (System > Desktop starts the desktop till it restarts); on
#     Debian, its non-free packages on (the SNES and Genesis emulators are there, as Raspberry Pi OS has them on)
#   - on a TrimUI Brick Pro running Debian from an SD card of its own (README.md, with this file, says how): its
#     screen, buttons, volume keys, battery and LED lights. There's no systemd there, so Pietato starts from the
#     Brick's own menu (or: systemctl start pitato), and HOME (MENU) with left closes it. Nothing needs spruceOS.
#     (Where spruce does run the Brick, with Debian in a folder on it: Pietato's in spruce's Apps menu as well)
#   - anything else whose system starts in a desktop (a board of another make with its own system, Raspberry Pi OS
#     with its desktop): the terminal instead of the desktop at start-up too, as on a PC
#   - game controller buttons as keys + media mode (the case buttons, or any USB or
#     Bluetooth controller), which opens at start-up on a home screen of app icons: TV (Plex,
#     cartoons, free movies, news, sports, streams, a TV remote through Home Assistant),
#     music, radio, photos (filters, delete), videos, weather, stock and coin prices and charts,
#     a file browser for PDFs/documents/text, cameras on your other Pis (see
#     --camera below) with OBSBOT steering and pictures, a bot (Ollama on another
#     computer, a Piper voice on the Pi), Apps (a clock, a sequencer and a soundboard, cmatrix,
#     hollywood, nyancat, cacafire, htop), Snake
#     and your own Game Boy, Game Boy Advance, NES, SNES, Genesis, Master System, Game Gear,
#     PlayStation and (on a Pi 4 or
#     5) N64, PSP, DS and Dreamcast games, two players on two controllers (mGBA, Nestopia, Snes9x,
#     Genesis Plus GX, and PCSX ReARMed, Mupen64Plus-Next, PPSSPP, melonDS and Flycast built here),
#     system info, and settings (WiFi, Bluetooth and its headphones, background, colours,
#     location, sound, controller, bot...)  (pitato.py and the Pietato folder, run at boot)
#   - a web page for your phone or computer (webui.py, port 5432): see the screen, work
#     it with a remote, put cartoons, films, news or radio on it, and drag in files
#     that land in Music, Videos, Pictures or Documents
#   - the console signs you in by itself at start-up, so it's ready after a reboot
#   - Bluetooth on: pair controllers, keyboards, headphones and the rest in Settings >
#     Bluetooth, or on the web page; sound plays through headphones and speakers (BlueALSA)
#   - AirPlay: an iPhone, an iPad or a Mac plays its sound through it (Shairport Sync, which
#     Pietato runs itself; Settings > AirPlay turns it off)
#
# Your settings files (radio.txt, bot.txt, finance.txt...) go in this folder's static folder, so
# keep the folder where it is. Ones left in your home folder by an earlier version move there.
#
# Usage (from the repo folder):  sudo bash setup.sh
#   (on Debian without sudo, where root has a password of its own:  su -c "bash setup.sh")
#   This one is the TrimUI Brick Pro's: the Pietato folder's own setup.sh with the Brick's parts added. It's kept
#   in the Pietato folder's trimui-brick-pro, and run from the Pietato folder:  bash trimui-brick-pro/setup.sh
#   (README.md, beside it, says how). On anything else, use the Pietato folder's own.
# On a terminal of its own it starts with a few questions (pitato/wizard.py: arrows, Space and Enter): Default or
# Custom (what goes in: the big emulator builds can wait), your services to connect now (Home Assistant, Pi-hole,
# Ollama, Plex, Jellyfin, RetroAchievements, the web page's password), and whether to restart after. Then it works
# by itself, a line for each step, with all it does in /var/log/pietato-setup.log. Without one (Update software, an
# SD card image, answers piped in), or with --plain, it asks the old way. What's left out is kept for next time.
#   --default   everything this Pi can run, without asking what goes in (what was left out before goes in too)
#   --custom    straight to what goes in
#   --without PARTS   these left out, without asking: --without ps1,neogeo. The parts: classic (Game Boy, NES, SNES,
#               Genesis...), ps1, n64, psp, nds, dc, ps2, gc, neogeo, ngp, link, cheevos, chromium, office, toys,
#               computers
#   --plain     the old way, on a terminal too: a question at a time, and everything it does on the screen
#   --gpi       it's in a GPi Case (don't ask): the 2W on a Pi Zero, the GPi Case 2 on a CM4
#   --gpi2      it's in a GPi Case 2 (don't ask)
#   --no-gpi    it isn't (don't ask)
#   --whisplay  a Whisplay HAT is on its pins (don't ask): its screen as Pietato's
#   --no-whisplay   there isn't one (don't ask)
#   --login     keep asking for your password at start-up (instead of signing you in by itself)
#   --camera    only share this Pi's camera (USB, or a camera module) on the network, for Pietato's Camera tab on
#               another Pi (camera.py, port 5433); nothing else is installed
#   --update    no questions: it's set up as it was before (System > Update software runs it
#               once it has the newest version, then restarts the Pi itself; when nothing but
#               Pietato's own files changed, it has just those put in, and starts only Pietato again)
#   --image     for an SD card image (image/build.sh): no questions, every emulator built (for any
#               Pi), nothing started and no restart; with --gpi for the GPi Case 2W, --gpi2
#               for the GPi Case 2
# Safe to run again: it replaces its own settings instead of adding duplicates.
# Beside it: stop.sh turns Pietato off (start.sh turns it back on), and uninstall.sh takes it off.

set -e
for d in /usr/local/sbin /usr/sbin /sbin; do     # (su keeps your own PATH, without these: modprobe, usermod...)
  case ":$PATH:" in *":$d:"*) ;; *) PATH="$PATH:$d" ;; esac
done

if [ "$(id -u)" -ne 0 ]; then
  if command -v sudo > /dev/null 2>&1; then
    echo "Run with sudo:  sudo bash setup.sh"
  else                                           # (Debian, when root has a password of its own: no sudo)
    echo "Run it as root:  su -c \"bash setup.sh\""
  fi
  exit 1
fi

GPI=""          # yes: it's in a GPi Case (CASE says which); no: it isn't; "": ask
CASE=""         # 2w: the GPi Case 2W (a Pi Zero 2 W); 2: the GPi Case 2 (a Compute Module 4)
WHISPLAY=""     # yes: PiSugar's Whisplay HAT is on its pins (its screen: Pietato's); no: it isn't; keep: as it is,
                # unasked (an update, a PC, a GPi Case...); "": ask
CAMERA=no
LOGIN=no
UPDATE=no
IMAGE=no
PLAIN=no        # yes: asked the old way, even on a terminal
MODE=""         # default or custom: what the questions start with (--default, --custom)
WITHOUT=""      # --without's parts
next_is=""
for arg in "$@"; do
  if [ "$next_is" = without ]; then WITHOUT="$WITHOUT ${arg//,/ }"; next_is=""; continue; fi
  case "$arg" in
    --gpi) GPI=yes ;;
    --gpi2) GPI=yes CASE=2 ;;
    --no-gpi) GPI=no ;;
    --whisplay) WHISPLAY=yes ;;
    --no-whisplay) WHISPLAY=no ;;
    --login) LOGIN=yes ;;
    --camera) CAMERA=yes ;;
    --update) UPDATE=yes ;;
    --image) IMAGE=yes ;;
    --plain) PLAIN=yes ;;
    --default) MODE=default ;;
    --custom) MODE=custom ;;
    --without) next_is=without ;;
    --without=*) WITHOUT="$WITHOUT ${arg#--without=}"; WITHOUT="${WITHOUT//,/ }" ;;
    *) echo "Unknown option: $arg (use --gpi, --gpi2, --no-gpi, --whisplay, --no-whisplay, --login, --camera," \
         "--update, --image, --plain, --default, --custom or --without)"; exit 1 ;;
  esac
done
if [ "$next_is" = without ]; then echo "--without needs the parts after it: --without ps1,neogeo"; exit 1; fi
# the parts that can be left out (Custom, or --without), by setup.sh's names for them
PARTS="classic ps1 n64 psp nds dc ps2 gc neogeo ngp link cheevos chromium office toys computers"
for p in $WITHOUT; do
  case " $PARTS " in
    *" $p "*) ;;
    *) echo "There's no part called $p. The parts: ${PARTS// /, }"; exit 1 ;;
  esac
done

# a TrimUI Brick Pro (an Allwinner A133P) running Debian, from a card of its own (or in a folder beside spruceOS): told
# by its device tree, or by what its bootloader says it is. Known first: that Debian has no one but root, and no systemd
BRICK=no
BRICK_NAME="TrimUI Brick Pro"
if [ "$IMAGE" != yes ] && { tr '\0' '\n' 2> /dev/null < "${PITATO_COMPATIBLE_FILE:-/proc/device-tree/compatible}" \
     | grep -qx 'arm,sun50iw10p1' || grep -qs 'androidboot.hardware=sun50iw10p1' /proc/cmdline; }; then
  BRICK=yes
  if [ "$(cat /proc/sys/kernel/hostname 2> /dev/null)" != brickpro ] \
     && ! grep -qs 'lcd=gh7003' /proc/cmdline; then BRICK_NAME="TrimUI handheld"; fi   # (another with its chip)
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SELF=setup.sh                          # this, as it's run from the Pietato folder
if [ ! -d "$HERE/pitato" ] && [ -d "$HERE/../pitato" ]; then   # (the Brick's, in a folder of its own in the Pietato
  SELF="$(basename "$HERE")/setup.sh"                          #  folder: the Pietato folder's the one above)
  HERE="$(cd "$HERE/.." && pwd)"
fi
AGAIN="sudo bash $SELF"                # how to run it again, in what it says
if [ "$BRICK" = yes ]; then AGAIN="bash $SELF"; fi   # (root's all there is there)
USER_NAME="${SUDO_USER:-}"             # you: who ran sudo, or with su (no sudo), whose the Pietato folder is
if [ -z "$USER_NAME" ]; then
  USER_NAME="$(stat -c %U "$HERE" 2>/dev/null || true)"
  case "$USER_NAME" in ""|root|UNKNOWN) USER_NAME="$(logname 2>/dev/null || echo pi)" ;; esac
fi
USER_HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)"
if [ "$BRICK" = yes ]; then            # (root's all there is, and all that can use its screen and sound: no udev
  USER_NAME=root                       #  to let anyone else. Pietato looks for your files in /home/*, so it has one)
  USER_HOME=/home/pietato
  install -d "$USER_HOME"
fi
STATIC="$HERE/static"                  # your settings files
case "$HERE" in
  *[\"\\]*) echo "Move the Pietato folder somewhere without quotes or backslashes in its path."; exit 1 ;;
esac
if [ "$HERE" = "$USER_HOME" ] || [ "$HERE" = / ]; then
  echo "Keep Pietato in a folder of its own (git clone makes one), not in $HERE itself."
  exit 1
fi
UNIT_STATIC="${STATIC//%/%%}"          # (as a systemd unit writes it)
if id "$USER_NAME" >/dev/null 2>&1 && command -v runuser >/dev/null \
   && ! runuser -u "$USER_NAME" -- test -r "$HERE" -a -x "$HERE"; then
  echo "$USER_NAME can't open $HERE, so the web page couldn't reach your settings in it."
  echo "Clone Pietato into $USER_HOME and run setup.sh from there."
  exit 1
fi

step() { echo; echo "==> $*"; }
doing() {          # doing WHAT: on setup's own screen, beside its step's moving line, what it's on now (and while
  if [ -n "${PIETATO_PROGRESS:-}" ]; then echo "@@working $*|"; fi   # apt's on a package, which: wizard.py)
}

# A long quiet job (a download, a build): its output into a log, and meanwhile a line that keeps moving, with how
# long it's taken so far (and how far it's got, for a build that says), so it's clear the Pi is still working.
# When the output goes to a file rather than a screen: a line a minute
SPIN=""
SPIN_ON=""         # (a file that's there while the moving line should be)
working() {        # working WHAT LOG COMMAND...: COMMAND's exit status
  local what="$1" log="$2" rc=0 t0=$SECONDS
  shift 2
  SPIN_ON="$log.spinning"; : > "$SPIN_ON"
  trap - EXIT; spin "$what" "$log" "$SPIN_ON" & SPIN=$!; trap on_exit EXIT   # (it mustn't run setup.sh's tidy-up)
  ( "$@" ) < /dev/null >> "$log" 2>&1 || rc=$?       # (in a subshell: if it's stopped, setup.sh still says so)
  stop_spin
  if [ "$rc" -eq 0 ]; then echo "  $what: done (took $(elapsed $((SECONDS - t0))))"; fi
  return "$rc"
}
spin() {           # (working's moving line, while its file is there)
  set +e
  local what="$1" log="$2" on="$3" t0=$SECONDS t i=0 next=60 p pct="" cols line marks='|/-\'
  trap - TERM                                               # (stopped at once, wherever it's got to, with nothing of
  trap '' INT                                               #  its own to run then: bash can trip over that, in the
                                                            #  middle of a $( ). Ctrl+C: setup.sh stops this itself)
  exec 3>&1
  while [ -e "$on" ] && kill -0 "$$" 2> /dev/null; do       # (setup.sh: if it's gone, this goes too)
    t=$((SECONDS - t0))
    if [ -t 1 ]; then
      p=$(tail -c 3000 "$log" 2> /dev/null | grep -o '^\[ *[0-9]*%\]' | tail -n 1 | tr -dc 0-9)
      if [ -n "$p" ]; then pct=" $p%"; fi
      cols=$(stty size <&3 2> /dev/null); cols=${cols#* }
      [ "${cols:-0}" -gt 20 ] 2> /dev/null || cols=80
      line="  ${marks:i++%4:1} $what$pct  $(elapsed "$t")  Still working: leave the $MACHINE on"
      printf '\r%s\033[K' "${line:0:cols-1}"                # (one line, however narrow the screen)
    elif [ -n "${PIETATO_PROGRESS:-}" ]; then               # (setup's own screen: it shows how far it's got)
      p=$(tail -c 3000 "$log" 2> /dev/null | grep -o '^\[ *[0-9]*%\]' | tail -n 1 | tr -dc 0-9)
      echo "@@working $what|$p"
    elif [ "$t" -ge "$next" ]; then
      echo "  $what: still working ($((t / 60)) min so far)"
      next=$((next + 60))
    fi
    sleep 1 & wait $!
  done
  if [ -t 1 ]; then printf '\r\033[K'; fi
}
stop_spin() {
  if [ -n "$SPIN" ]; then
    rm -f "$SPIN_ON"                        # (it stops at its next look, even if what's next goes astray,
    kill "$SPIN" 2> /dev/null || true       #  as it can when it's only just started; this stops it at once)
    wait "$SPIN" 2> /dev/null || true
    SPIN=""
    if [ -t 1 ]; then printf '\r\033[K'; fi # (its line wiped)
  fi
}
elapsed() {        # elapsed SECONDS: 4:05, or 1:02:05
  if [ "$1" -ge 3600 ]; then printf '%d:%02d:%02d' $(($1 / 3600)) $(($1 % 3600 / 60)) $(($1 % 60))
  else printf '%d:%02d' $(($1 / 60)) $(($1 % 60)); fi
}
how_long() {       # how_long PI PC: how long it takes, on a Pi or on a PC
  if [ "$PC" = yes ]; then echo "$2"; else echo "$1"; fi
}
fetch_source() {   # fetch_source URL FOLDER: a .tar.gz, unpacked into FOLDER
  curl -fsSL "$1" | tar -xz -C "$2" --strip-components=1
}

# your settings files: into the static folder (an earlier version kept them in your home folder)
settings_folder() {
  mkdir -p "$STATIC"
  chown "$USER_NAME:$USER_NAME" "$STATIC" || true
  local f
  for f in "$@"; do
    [ -f "$USER_HOME/$f" ] && [ ! -L "$USER_HOME/$f" ] || continue
    if [ -e "$STATIC/$f" ]; then
      echo "Keeping $STATIC/$f (there's an older $f in $USER_HOME you can delete)"
    else
      mv "$USER_HOME/$f" "$STATIC/$f" && echo "Moved $f from $USER_HOME into $STATIC" || true
    fi
  done
  return 0
}

# Pietato's own files, from the Pietato folder to where they run from. (Functions: an update that changed nothing else
# puts just these in again, below.)
put_whole() {      # put_whole FROM TO MODE: a file put in whole (a power cut as it's written can't leave half of it)
  install -m "$3" "$1" "$2.new" && mv -f "$2.new" "$2"
}
put_app_files() {  # media mode: what starts it, the pitato folder, Housewalk
  local f share=/usr/local/share/pitato
  put_whole "$HERE/pitato.py" /usr/local/bin/pitato.py 755        # (it starts the rest: the Pietato folder)
  rm -rf "$share/pitato.new" "$share/pitato.old"                 # (a fresh copy: no old files left in it. Made
  install -d "$share/pitato.new/screens"                         #  beside the one there, then put in its place whole)
  install -m 644 "$HERE"/pitato/*.py "$share/pitato.new/"
  install -m 644 "$HERE"/pitato/screens/*.py "$share/pitato.new/screens/"
  install -d "$share/pitato.new/icons/consoles"            # the Games tab's console pictures (CREDITS.txt)
  for f in "$HERE"/pitato/icons/consoles/*; do
    if [ -f "$f" ]; then install -m 644 "$f" "$share/pitato.new/icons/consoles/"; fi
  done
  install -d "$share/pitato.new/sounds"                    # the Soundboard's starter sounds (CREDITS.txt)
  for f in "$HERE"/pitato/sounds/*; do
    if [ -f "$f" ]; then install -m 644 "$f" "$share/pitato.new/sounds/"; fi
  done
  if [ -e "$share/pitato" ]; then mv "$share/pitato" "$share/pitato.old"; fi
  mv "$share/pitato.new" "$share/pitato"
  rm -rf "$share/pitato.old"
  rm -rf "$share/housewalk"                                # Housewalk, the game of your own house (CREDITS.txt), beside
  install -d "$share/housewalk"                            # pitato's folder where the Games list looks for it, and its
  for f in "$HERE"/housewalk/{housewalk.gba,CREDITS.txt,editor.html}; do   # editor (the web page's Library > Housewalk)
    if [ -f "$f" ]; then install -m 644 "$f" "$share/housewalk/"; fi
  done
  python3 -m compileall -q "$share/pitato" > /dev/null || true   # (quicker to start)
}
put_web_files() {  # the web page: its server, its pages, the typefaces
  local f share=/usr/local/share/pitato
  install -d "$share/templates"
  put_whole "$HERE/pitato/webui.py" "$share/webui.py" 644
  rm -f "$share/coder_hooks.py" "$share/agent_link.py"     # (an older Pietato's: gone)
  install -m 644 "$HERE/templates/index.html" "$HERE/templates/play.html" "$HERE/templates/play.js" \
    "$share/templates/"                                    # (play: a game on your phone, Play here)
  install -d "$share/static/fonts"   # the typefaces: the page's, and the home screen's (without them: the system's)
  for f in "$HERE"/static/fonts/*; do
    if [ -f "$f" ]; then install -m 644 "$f" "$share/static/fonts/"; fi
  done
  rm -rf "$share/index.html" "$share/fonts"                # (where they were before)
}

# --------------------------------------------------------------------------
# a TrimUI Brick Pro: Pietato runs on Debian there, started from an SD card of its own (TrimUI's kernel: no systemd).
# So this is what does systemd's work: a systemctl that knows Pietato (its own calls, start.sh and stop.sh go through
# it, and the Brick's own menu starts Pietato with it), a script that runs Pietato and its web page together, and
# what's the Brick's own put in place as Pietato starts (its files themselves are left as they are).
# Nothing here needs spruceOS. Where spruce does run the Brick (Debian in a folder on it, a chroot: brick_spruce),
# Pietato goes in spruce's Apps menu as well, and turning off goes spruce's way.
BRICK_LIB=/usr/local/lib/pietato-brick
BRICK_APP=/mnt/SDCARD/App/Pietato
brick_spruce() { [ -f /proc/1/root/mnt/SDCARD/spruce/scripts/helperFunctions.sh ]; }   # (spruce's there)
brick_host() {     # brick_host COMMAND: on the Brick's own system, outside this Debian
  env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin chroot /proc/1/root /bin/sh -c "$1" < /dev/null
}
brick_systemctl() {
  install -d "$BRICK_LIB"
  cat > "$BRICK_LIB/systemctl.new" <<'CTL'
#!/bin/bash
# systemctl, as far as Pietato needs one on a TrimUI Brick Pro (setup.sh put it here: there's no systemd). It starts,
# stops and restarts Pietato, turns the Brick off or restarts it, the Brick's own way (spruce's, where spruce runs
# the Brick), and says whether Pietato's update is still going (its systemd-run, beside this, started that).
# Anything else: nothing to do.
BY_UPDATE="${PIETATO_BRICK_UPDATE:-}"    # asked by Pietato's update (its systemd-run says so to what it starts)
unset PIETATO_BRICK_UPDATE               # (...and nothing this starts is told so)
RUN=/run/pietato-brick
APP=/mnt/SDCARD/App/Pietato
HOST=/proc/1/root
mkdir -p "$RUN"
running() { local p; p="$(cat "$RUN/pid" 2> /dev/null)" && [ -n "$p" ] && grep -qs pietato-brick "/proc/$p/cmdline"; }
updating() { local p; p="$(cat "$RUN/update" 2> /dev/null)" && [ -n "$p" ] && grep -qs update.sh "/proc/$p/cmdline"; }
# host COMMAND: on the Brick's own system (this Debian itself, when it's started from a card of its own). What a card
# keeps in /usr/local/sbin is found first: its own poweroff and reboot (what its menu's Turn off and Restart run)
OWN_PATH=/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin
host() { env -i HOME=/root PATH="$OWN_PATH" chroot "$HOST" /bin/sh -c "$1" < /dev/null; }
menus() {          # spruce's menu, while it's up (not its listeners)
  local p args
  for p in /proc/[0-9]*; do
    args="$(tr '\0' ' ' 2> /dev/null < "$p/cmdline")" || continue
    case "$args" in
      *MainUI*/PyUI/main-ui/mainui.py*-buttonListenerMode*) ;;
      *MainUI*/PyUI/main-ui/mainui.py*) echo "${p#/proc/}" ;;
    esac
  done
}
start() {
  if running; then return 0; fi
  if [ ! -f "$HOST/mnt/SDCARD/spruce/scripts/helperFunctions.sh" ]; then    # (Debian's the Brick's own system:
    setsid "$(dirname "$(readlink -f "$0")")/run" < /dev/null > "$RUN/log" 2>&1 &   # started from here, what it says
    return 0                                                                       # kept in /run/pietato-brick/log)
  fi
  local p pids
  pids="$(menus)"
  for p in $pids; do
    if grep -qs '^State:[[:space:]]*T' "/proc/$p/status"; then pids=""; fi   # (held still by another app that's open)
  done
  if [ -z "$pids" ] || [ ! -f "$APP/launch.sh" ]; then
    echo "Close what's open on the Brick, then open Apps > Pietato in spruce's menu." >&2
    return 1
  fi
  # as spruce's menu starts an app itself: what to run left for it, then the menu closes
  printf 'cd "%s"; chmod a+x "./launch.sh"; "./launch.sh"' "$APP" > "$HOST/tmp/cmd_to_run.sh"
  kill $pids 2> /dev/null
  echo "Starting on the Brick's screen."
}
ask() {            # ask WHAT: the runner told to stop or restart, and Pietato to close
  running || return 1
  touch "$RUN/$1"
  kill "$(cat "$RUN/app" 2> /dev/null)" 2> /dev/null
}
stop() {
  ask stop || return 0
  local i
  for i in $(seq 60); do running || return 0; sleep 0.25; done
  kill -9 "$(cat "$RUN/app" 2> /dev/null)" 2> /dev/null
}
spruce_proc() {    # one of spruce's own processes: the one that started this app, or its main ones
  local p args n=0
  p="$(cat "$RUN/pid" 2> /dev/null)"
  while [ -n "$p" ] && [ "$p" -gt 1 ] 2> /dev/null && [ "$n" -lt 30 ]; do
    args="$(tr '\0' ' ' 2> /dev/null < "/proc/$p/cmdline")"
    case "$args" in
      *cmd_to_run.sh*|*spruce/scripts/principal.sh*|*spruce/scripts/runtime.sh*) echo "$p"; return 0 ;;
    esac
    p="$(awk '/^PPid:/ {print $2}' "/proc/$p/status" 2> /dev/null)"
    n=$((n + 1))
  done
  for p in /proc/[0-9]*; do
    args="$(tr '\0' ' ' 2> /dev/null < "$p/cmdline")" || continue
    case "$args" in *spruce/scripts/principal.sh*|*spruce/scripts/runtime.sh*) echo "${p#/proc/}"; return 0 ;; esac
  done
  return 1
}
power() {          # power [--reboot]: the Brick's own way
  # Debian's the Brick's own system: its poweroff or reboot (a card's own first: host, above).
  # Where spruce runs the Brick: spruce's own way, so it's saved what it keeps. spruce's save_poweroff.sh, run as
  # spruce runs it itself: outside this Debian, in the surroundings spruce gives its own (its PATH, its libraries),
  # in a session of its own (it closes Pietato on its way).
  # What's said is kept in power.log (beside pietato.log under spruce; else in /run/pietato-brick). And if the
  # Brick's still on a minute later, it's turned off plainly.
  local how="${1:-}" log="$APP/power.log" pid="" vars=() v name word=poweroff
  [ -n "$how" ] && word=reboot
  [ -d "$APP" ] || log="$RUN/power.log"
  touch "$RUN/stopping"
  {
    echo "$(date '+%F %T') $word asked for"
    if [ -f "$HOST/mnt/SDCARD/spruce/scripts/save_poweroff.sh" ]; then
      if pid="$(spruce_proc)" && [ -r "/proc/$pid/environ" ]; then
        mapfile -d '' vars < "/proc/$pid/environ"
        echo "spruce's save_poweroff.sh $how, as its own process $pid would run it"
      else
        vars=("HOME=/" "PATH=/usr/trimui/bin:/usr/sbin:/usr/bin:/sbin:/bin"
              "LD_LIBRARY_PATH=/usr/trimui/lib:/usr/lib:/lib")
        echo "spruce's save_poweroff.sh $how (none of spruce's own processes found to run it as)"
      fi
      : > "$HOST/tmp/pietato-power.env"
      for v in "${vars[@]}"; do
        name="${v%%=*}"
        case "$name" in ""|[0-9]*|*[!A-Za-z0-9_]*) continue ;; esac
        printf "export %s='%s'\n" "$name" "$(printf '%s' "${v#*=}" | sed "s/'/'\\\\''/g")" \
          >> "$HOST/tmp/pietato-power.env"
      done
      setsid env -i HOME=/ PATH=/usr/sbin:/usr/bin:/sbin:/bin chroot "$HOST" /bin/sh -c \
        '. /tmp/pietato-power.env; cd /; exec /bin/sh /mnt/SDCARD/spruce/scripts/save_poweroff.sh "$@"' \
        sh $how < /dev/null &
    else
      echo "the Brick's own $word"
      host "sync; $word"
    fi
    setsid /bin/bash -c 'sleep 60; echo "$(date "+%F %T") still on: $2, plainly"
      env -i HOME=/ PATH="$3" chroot "$1" /bin/sh -c "sync; $2; sleep 15; $2 -f"' \
      bash "$HOST" "$word" "$OWN_PATH" < /dev/null &
  } >> "$log" 2>&1
}
verb="" units="" now=no quiet=no
for a in "$@"; do
  case "$a" in
    --now) now=yes ;;
    -q|--quiet) quiet=yes ;;
    -*) ;;
    *) if [ -z "$verb" ]; then verb="$a"; else units="$units ${a%.service}"; fi ;;
  esac
done
case "$verb" in
  poweroff|halt) power ;;
  reboot)
    # Pietato's update ends by restarting a Pi, when it can't just start Pietato again (it's been closed meanwhile):
    # a Pi starts in Pietato. A Brick starts in its own menu, so nothing's gained: it's left on, and Pietato has
    # what's new the next time it's opened
    if [ -n "$BY_UPDATE" ]; then
      echo "The Brick's left on: Pietato has what's new the next time it's opened."
    else
      power --reboot
    fi ;;
  get-default) echo multi-user.target ;;
  is-system-running) if [ -e "$RUN/stopping" ]; then echo stopping; else echo running; fi ;;
  is-active|is-enabled)
    for u in $units; do
      word=inactive
      case "$u" in
        pitato|pitato-web)
          if [ "$verb" = is-enabled ] && [ -f "/etc/systemd/system/$u.service" ]; then word=enabled
          elif [ "$verb" = is-active ] && running; then word=active; fi ;;
        pitato-update)                 # (System > Update software's job)
          if [ "$verb" = is-active ] && updating; then word=active; fi ;;
      esac
      if [ "$verb" = is-enabled ] && [ "$word" = inactive ]; then word=disabled; fi
      [ "$quiet" = yes ] || echo "$word"
      case "$word" in active|enabled) ;; *) exit $([ "$verb" = is-active ] && echo 3 || echo 1) ;; esac
    done ;;
  start|stop|restart|try-restart|enable|disable)
    for u in $units; do
      case "$verb:$now:$u" in
        start:*:pitato|enable:yes:pitato) start || exit 1 ;;
        stop:*:pitato|disable:yes:pitato) stop ;;
        restart:*:pitato) ask restart || start || exit 1 ;;
        try-restart:*:pitato) ask restart ;;
        restart:*:pitato-web|try-restart:*:pitato-web)          # (the runner starts it again)
          if running; then kill "$(cat "$RUN/web" 2> /dev/null)" 2> /dev/null; fi ;;
      esac
    done ;;
esac
exit 0
CTL
  chmod 755 "$BRICK_LIB/systemctl.new"
  mv -f "$BRICK_LIB/systemctl.new" "$BRICK_LIB/systemctl"    # (a new file in its place, never written over: one that's
  ln -sfn "$BRICK_LIB/systemctl" /usr/local/bin/systemctl    #  running reads on from its own)
  cat > "$BRICK_LIB/systemd-run.new" <<'CTLRUN'
#!/bin/bash
# systemd-run, as far as Pietato needs one on a TrimUI Brick Pro (setup.sh put it here: there's no systemd). System >
# Update software hands its update to it (--unit=pitato-update), to run as a job of its own: Pietato starting again
# partway can't stop it. Its systemctl, beside this, says whether it's still going (is-active pitato-update). Found
# by Pietato alone (this folder's first where it looks): nothing else on the Brick is run this way.
RUN=/run/pietato-brick
LIB="$(dirname "$(readlink -f "$0")")"
unit=""
while [ $# -gt 0 ]; do
  case "$1" in
    --unit=*) unit="${1#--unit=}" ;;
    --) shift; break ;;
    -*) ;;
    *) break ;;
  esac
  shift
done
unit="${unit%.service}"
if [ "$unit" != pitato-update ] || [ $# -eq 0 ]; then
  echo "systemd-run: there's no systemd on a TrimUI Brick Pro. Only Pietato's update is run this way." >&2
  exit 1
fi
mkdir -p "$RUN"
p="$(cat "$RUN/update" 2> /dev/null)"
if [ -n "$p" ] && grep -qs update.sh "/proc/$p/cmdline"; then
  echo "Failed to start transient service unit: Unit $unit.service already exists." >&2
  exit 1
fi
rm -f "$RUN/update"
# A session of its own, with nothing of Pietato's open in it or set for it (where its sound goes, say): started as
# systemd starts a job, and as setup.sh is when it's run by hand. It's told it's Pietato's update (its systemctl,
# beside this, leaves the Brick on when that asks for a restart). Which process it is, the job notes as it starts
home="$(getent passwd "$(id -u)" 2> /dev/null | cut -d: -f6)"
keep=("HOME=${home:-/root}" "PATH=$LIB:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin")
if [ -n "${LANG:-}" ]; then keep+=("LANG=$LANG"); fi
if [ -n "${LC_ALL:-}" ]; then keep+=("LC_ALL=$LC_ALL"); fi
cd /
setsid env -i "${keep[@]}" PIETATO_BRICK_UPDATE=1 /bin/bash -c 'echo $$ > "$0"; exec "$@"' "$RUN/update" "$@" \
  < /dev/null > /dev/null 2>&1 &
for i in $(seq 50); do                   # (noted before this says it's started: asked at once, it's going)
  if [ -s "$RUN/update" ]; then break; fi
  sleep 0.1
done
exit 0
CTLRUN
  chmod 755 "$BRICK_LIB/systemd-run.new"
  mv -f "$BRICK_LIB/systemd-run.new" "$BRICK_LIB/systemd-run"
  hash -r
}
# Bluetooth on a Brick whose own system is this Debian: BlueZ, the bus it's asked over, headphones' sound (BlueALSA),
# and 7-Zip, for what its chip needs out of TrimUI's firmware. Pietato starts them all itself once Bluetooth's turned
# on in its Settings, and the Brick's chip (brick_bt.py): there's no systemd to.
brick_bluetooth() {
  local conf=/etc/bluetooth/main.conf policy=/usr/sbin/policy-rc.d held=no there=yes sound=yes unpack=yes
  # Nothing put in starts itself up meanwhile (Debian's own way to say so). BlueZ brings udev along, which as it's put
  # in would go over every device the Brick has, its WiFi too, under a Brick that's running; it isn't started after
  if [ ! -e "$policy" ] || grep -qs "Pietato's setup.sh" "$policy"; then
    printf '#!/bin/sh\n# (Pietato'\''s setup.sh, while it installs Bluetooth)\nexit 101\n' > "$policy" && held=yes
    chmod 755 "$policy"
  fi
  apt-get install -y bluez dbus rfkill || there=no
  if [ "$there" = yes ]; then
    apt-get install -y bluez-alsa-utils libasound2-plugin-bluez || sound=no
    command -v 7z > /dev/null || command -v 7zz > /dev/null || apt-get install -y p7zip-full || unpack=no
  fi
  if [ "$held" = yes ]; then rm -f "$policy"; fi
  if [ "$there" = no ]; then
    echo "(Couldn't install BlueZ: Bluetooth won't work.)"
    return 0
  fi
  if [ -f "$conf" ]; then              # (on as soon as it's started: your controllers come back by themselves)
    if grep -qE '^[[:space:]]*#?[[:space:]]*AutoEnable' "$conf"; then
      sed -i -E 's/^[[:space:]]*#?[[:space:]]*AutoEnable[[:space:]]*=.*/AutoEnable=true/' "$conf"
    else
      sed -i '/^\[Policy\]/a AutoEnable=true' "$conf"
    fi
  fi
  if [ "$sound" = no ]; then
    echo "(Couldn't install BlueALSA: sound won't play through Bluetooth headphones.)"
  fi
  if [ "$unpack" = no ]; then
    echo "(Couldn't install p7zip-full, which gets what its chip needs: Bluetooth won't work.)"
    return 0
  fi
  echo "Turn it on in Settings > Bluetooth, or on the web page, then pair controllers, keyboards and headphones."
  echo "(The first time, it downloads TrimUI's firmware, 127 MB, for the one program in it that its chip needs.)"
}
# AirPlay on a Brick: Shairport Sync, and what says it's there on your network (Avahi), which Pietato starts itself
# (pitato/airplay.py): there's no systemd to. Neither starts as it's put in, nor Shairport Sync by itself after
brick_airplay() {
  local policy=/usr/sbin/policy-rc.d held=no net user
  if ! command -v shairport-sync > /dev/null 2>&1; then
    if [ ! -e "$policy" ] || grep -qs "Pietato's setup.sh" "$policy"; then
      printf '#!/bin/sh\n# (Pietato'\''s setup.sh, while it installs AirPlay)\nexit 101\n' > "$policy" && held=yes
      chmod 755 "$policy"
    fi
    apt-get install -y shairport-sync || echo "(Couldn't install shairport-sync: no AirPlay.)"
    if [ "$held" = yes ]; then rm -f "$policy"; fi
    if command -v update-rc.d > /dev/null 2>&1; then update-rc.d shairport-sync disable > /dev/null 2>&1 || true; fi
  fi
  # The Brick's kernel has Android's rule for the network: only root, and group 3003, may use it. These two each run
  # as a user of their own, so without this no phone finds the Brick
  net="$(getent group 3003 | cut -d: -f1)"
  if [ -z "$net" ]; then net=aid_inet; groupadd -g 3003 "$net" || return 0; fi
  for user in avahi shairport-sync; do
    if id "$user" > /dev/null 2>&1; then usermod -aG "$net" "$user" || true; fi
  done
}
brick_install() {
  local f="" d
  if brick_spruce; then step "Putting Pietato in spruce's Apps menu"; else step "Putting in the Brick's own pieces"; fi
  cat > "$BRICK_LIB/run.new" <<RUNNER
#!/bin/bash
# Pietato and its web page on a TrimUI Brick Pro, till it's closed (setup.sh put this here). Its systemctl, beside
# this, runs it (systemctl start pitato: what the Brick's own menu does). Where spruce runs the Brick, spruce's Apps
# menu does, through $BRICK_APP/launch.sh. What had the screen before has it back when this ends.
export PITATO_STATIC="$STATIC" PIETATO_BRICK_NAME="$BRICK_NAME"
cd "$USER_HOME" || exit 1
RUNNER
  cat >> "$BRICK_LIB/run.new" <<'RUNNER'
RUN=/run/pietato-brick
LIB="$(dirname "$(readlink -f "$0")")"
# its own systemctl first (beside this: it turns the Brick off the Brick's way, and restarts Pietato), then Debian's
# own places, then wherever what started this had it look
PATH="$LIB:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/games:/usr/games${PATH:+:$PATH}"
export PATH
mkdir -p "$RUN"
other="$(cat "$RUN/pid" 2> /dev/null)"            # (one of these at a time: is the last one still running?)
if [ -n "$other" ] && [ "$other" != "$$" ] && grep -qs pietato-brick "/proc/$other/cmdline"; then
  echo "Pietato's on already."
  exit 1
fi
echo $$ > "$RUN/pid"
if [ -z "${PIETATO_BRICK_AGAIN:-}" ]; then rm -f "$RUN/stop" "$RUN/restart" "$RUN/stopping"; fi
unset PIETATO_BRICK_AGAIN LD_LIBRARY_PATH LD_PRELOAD
SELF="$(cksum < "$LIB/run" 2> /dev/null)"         # this file, as it was when this started
( while :; do                                    # its web page, started again if it goes
    HOME="$PWD" python3 /usr/local/share/pitato/webui.py & echo $! > "$RUN/web"
    wait $!; sleep 2
  done ) &
WEB=$!
APP=""
finish() {
  trap - EXIT TERM INT HUP
  [ -n "$APP" ] && kill "$APP" 2> /dev/null && wait "$APP" 2> /dev/null
  kill "$WEB" "$(cat "$RUN/web" 2> /dev/null)" 2> /dev/null
  rm -f "$RUN/pid" "$RUN/app" "$RUN/web" "$RUN/stop" "$RUN/restart"
}
trap finish EXIT
trap 'exit 0' TERM INT HUP
# Its sound chip's outputs. TrimUI's kernel starts with every one of them off (the speaker's, the headphones', the line
# out), for TrimUI's own system to turn on as it starts. spruce runs on that system, so there they're on. Where this
# Debian's the Brick's own system (a card of its own), nothing has turned them on: the chip takes what's played and
# plays none of it (a song stays at its start, a video and a game have no sound). So they're turned on here, where
# they're off: the headphones' (the speaker's fed from it) and the speaker's own. The kernel still keeps the speaker
# quiet while headphones are plugged in.
outputs() {
  local o said
  if [ -f /proc/1/root/mnt/SDCARD/spruce/scripts/helperFunctions.sh ]; then return 0; fi   # (TrimUI's system has)
  if [ ! -x "$(command -v amixer 2> /dev/null)" ]; then
    echo "sound: no amixer here, so its sound chip's outputs are as they were"
    return 0
  fi
  for o in "Headphone Switch" "HpSpeaker Switch"; do
    said="$(amixer -c audiocodec cget name="$o" 2> /dev/null)" || continue   # (a kernel with no such switch)
    case "$said" in *": values=off"*) ;; *) continue ;; esac
    if amixer -c audiocodec -q cset name="$o" on > /dev/null 2>&1; then
      echo "sound: $o was off (nothing had turned it on): on now"
    else
      echo "sound: $o is off, and wouldn't turn on"
    fi
  done
}
# An update puts a new one of these in this one's place (setup.sh), while this one's on. When Pietato's started again
# after that, it's by the new one: it takes over from here, as the same process (what started this still has it), and
# starts a web page of its own. A new one bash can't read: this one stays.
again() {
  local now
  now="$(cksum < "$LIB/run" 2> /dev/null)" || return 0
  if [ -z "$SELF" ] || [ -z "$now" ] || [ "$now" = "$SELF" ]; then return 0; fi
  if [ ! -x "$LIB/run" ] || ! bash -n "$LIB/run" 2> /dev/null; then return 0; fi
  echo "A newer runner's been put in (an update): Pietato's started by that one from here on"
  kill "$WEB" "$(cat "$RUN/web" 2> /dev/null)" 2> /dev/null
  wait "$WEB" 2> /dev/null
  PIETATO_BRICK_AGAIN=1 exec "$LIB/run"
}
bad=0
while :; do
  t0=$SECONDS
  outputs
  python3 "$LIB/brick.py" & APP=$!
  echo "$APP" > "$RUN/app"
  wait "$APP"; rc=$?
  APP=""
  if [ -e "$RUN/stop" ] || [ -e "$RUN/stopping" ]; then break; fi   # (closed; or the Brick's being turned off)
  if [ -e "$RUN/restart" ]; then rm -f "$RUN/restart"; bad=0; again; continue; fi
  if [ "$rc" -eq 0 ]; then break; fi             # (closed)
  echo "Pietato stopped by itself (exit $rc, after $((SECONDS - t0)) seconds)"
  if [ $((SECONDS - t0)) -gt 60 ]; then bad=0; fi
  bad=$((bad + 1))
  if [ "$bad" -ge 3 ]; then echo "It keeps stopping."; break; fi
  sleep 2
done
RUNNER
  chmod 755 "$BRICK_LIB/run.new"
  mv -f "$BRICK_LIB/run.new" "$BRICK_LIB/run"      # (a new file in its place: a runner that's on reads on from its own)
  cat > "$BRICK_LIB/brick.py" <<'BRICK'
"""Pietato on a TrimUI Brick Pro: what's the Brick's own, put in place as Pietato starts. (setup.sh put this here.
Pietato's own files are as they are everywhere else.) The Brick runs Debian from a card of its own; or spruceOS, with
this Debian in a folder on it: then a few things are spruce's (leaving goes back to it, the WiFi's set up there)."""
import os
import sys

sys.path.insert(0, os.environ.get("PITATO_SHARE", "/usr/local/share/pitato"))

import collections  # noqa: E402
import glob  # noqa: E402
import importlib  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import re  # noqa: E402
import struct  # noqa: E402
import subprocess  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

from evdev import ecodes as e  # noqa: E402
import numpy as np  # noqa: E402
from pitato import app, asyou, bluetooth, config, games, handheld, inputs, media, screen, system  # noqa: E402
from pitato.library import VOLUME_STEP  # noqa: E402
from pitato.screens import progs  # noqa: E402
from pitato.screens.player import quiet_child  # noqa: E402

try:                                               # (for its lights, following the music: Pietato's ear for a song)
    from pitato.ear import BEAT_FADE, BEAT_SOFT, Ear, EXPORT_LEAD, EXPORT_RATE, EXPORT_SIZE, SOFTVOL_TOP
    from pitato.ear import mplayer_exports  # noqa: E402
    from pitato.glow import BEAT_BASS  # noqa: E402
    from pitato.library import LISTEN_KINDS  # noqa: E402
except ImportError:
    Ear = None
try:
    from pitato.party import PartyProc  # noqa: E402
except ImportError:
    PartyProc = None

PAD = "TRIMUI Player1"                             # its buttons and sticks, as TrimUI's own program hands them on
NAME = os.environ.get("PIETATO_BRICK_NAME") or "TrimUI Brick Pro"
HOST = os.environ.get("PIETATO_BRICK_HOST") or "/proc/1/root"   # the Brick's own system (this Debian itself, on a card)
SPRUCE = os.path.exists(HOST + "/mnt/SDCARD/spruce/scripts/helperFunctions.sh")   # spruceOS runs the Brick, not Debian
TO_LEAVE = "To go back to spruce, hold MENU and press ◀" if SPRUCE else "To close Pietato, hold MENU and press ◀"
HERE = os.path.dirname(os.path.abspath(__file__))
if os.environ.get("PATH", "").split(os.pathsep)[0] != HERE:   # Pietato's own systemctl (beside this: it turns the
    os.environ["PATH"] = HERE + os.pathsep + (os.environ.get("PATH") or "/usr/local/bin:/usr/bin:/bin")   # Brick off
GAME = os.path.join(HERE, "brick_emu.py")          # the Brick's way) before any other; a game's process, here
SPEAKER = "audiocodec"                             # its own sound card (the speaker and the headphone socket)
ALSA_OWN = "/usr/share/alsa/alsa.conf"             # ALSA's own settings
SOUND_CONF = os.path.join(HERE, "sound.conf")      # ...and the Brick's, after them (setup.sh's, beside this)
SOUND_ASKS = 48000                                 # a video's sound: samples a second (music's: 44,100)
CARD_RUNS = os.environ.get("PIETATO_BRICK_CARD") or "/proc/asound/card*/pcm*p/sub*/hw_params"   # how the card's run
WIFI_EVERY = 10.0                                  # seconds between looks at how strong the WiFi is
NO_WIFI = ("WiFi is spruce's here: set it up in spruce's settings" if SPRUCE
           else "WiFi is set up on the card: wifi.txt, or the wifi command")
WIFI_KEPT = "brick_wifi"                           # Pietato's setting for it: WiFi's left on (till it's "Off")
the_media = []

# what it is: a handheld, with its battery and temperatures on the status bar and in System
handheld._found["it"] = {"chip": "a133p", "model": NAME, "name": NAME}
# its buttons as they're printed on it: A on the right, B at the bottom, X at the top, Y on the left. MENU is HOME. (L2,
# R2, the d-pad and the sticks are the usual axes)
handheld.GAMEPADS[PAD] = {
    "BTN_EAST": "a", "BTN_SOUTH": "b", "BTN_WEST": "x", "BTN_NORTH": "y", "BTN_TL": "l", "BTN_TR": "r",
    "BTN_SELECT": "select", "BTN_START": "start", "BTN_MODE": "home"}
# ...and the five it has besides, that are nothing of Pietato's (TrimUI's program hands them on by these names): what
# each of them does is yours to pick, in Settings > Buttons (Pietato's screens/buttons.py). The Home button on its left
# side, under the volume's, starts as the intercom's: held, everyone hears you.
if hasattr(handheld, "EXTRAS"):                    # (not in a Pietato from before it)
    handheld.EXTRAS[PAD] = [("KEY_HOMEPAGE", "side", "Home (left side)", "talk"), ("KEY_F1", "fn1", "Left Fn", "none"),
                            ("KEY_F2", "fn2", "Right Fn", "none"), ("BTN_THUMBL", "l3", "Left stick click", "none"),
                            ("BTN_THUMBR", "r3", "Right stick click", "none")]
if hasattr(handheld, "BOTH_STICKS"):               # (...its right stick goes through the menus, as its left one does)
    handheld.BOTH_STICKS.add(PAD)
asyou.AS_YOU = False                               # (root's all there is here)


def everywhere(old, new):
    """new in old's place, in each of Pietato's parts that has it by name."""
    for mod in list(sys.modules.values()):
        if getattr(mod, "__name__", "").startswith("pitato"):
            for key, value in list(vars(mod).items()):
                if value is old:
                    setattr(mod, key, new)


# WiFi. Where this Debian's the Brick's own system (a card of its own), Settings > WiFi is the card's WiFi: its networks
# looked for, joined (one that hides its name too), forgotten, and WiFi turned off and on. brick_wifi.py, beside this,
# answers what Pietato asks of NetworkManager everywhere else: the card has TrimUI's wpa_supplicant instead, and keeps
# the networks to join in wifi.txt on its BRICK drive, where what's joined here is kept too. Turned off there, it's
# kept off: the card starts WiFi each time the Brick's turned on, and it's turned off again as Pietato starts.
# Where spruce runs the Brick, WiFi is spruce's; and on a Debian that isn't such a card, it's set up as it was.
def wifi_kept():
    return not the_media or the_media[0].setting(WIFI_KEPT) != "Off"


def wifi_keep(on):
    if the_media:
        the_media[0].set_setting(WIFI_KEPT, "On" if on else "Off")


wifi = None
if not SPRUCE:
    try:
        import brick_wifi  # noqa: E402
        wifi = brick_wifi.Wifi(kept=[wifi_kept, wifi_keep])
        if not wifi.card.here():                       # (not such a card)
            wifi = None
    except Exception as ex:
        print(f"wifi: Settings > WiFi can't work it here ({ex!r})", flush=True)


def nm_here(args, timeout=20):
    """What Pietato asks of nmcli: answered by the card's own WiFi; or that it's set up elsewhere."""
    if wifi is None:
        return False, "", NO_WIFI
    return wifi.nm(args, timeout)


everywhere(system.nm, nm_here)
everywhere(handheld.wifi_adapter, lambda net=None: "wlan0")    # (its own, not a dongle)

# Bluetooth. Where this Debian's the Brick's own system, it's off till it's turned on in Settings > Bluetooth (or on the
# web page), and from then on it's started as Pietato starts, till it's turned off there: its chip, and what systemd
# would start (brick_bt.py, beside this). And what Pietato asks of it with busctl, which is systemd's, is asked right
# here (brick_bus.py). Where spruce runs the Brick, Bluetooth is spruce's, as the WiFi is.
radio = None
if not SPRUCE:
    try:
        import brick_bt  # noqa: E402
        import brick_bus  # noqa: E402
        radio = brick_bt.Radio()
    except Exception as ex:
        print(f"bluetooth: it can't be started here ({ex!r})", flush=True)


class BusAsked:
    """subprocess, as Pietato's Bluetooth uses it, but for busctl: answered with no program started."""

    def __getattr__(self, name):
        return getattr(subprocess, name)

    @staticmethod
    def run(cmd, *args, **kw):
        if list(cmd[:1]) != ["busctl"]:
            return subprocess.run(cmd, *args, **kw)
        rc, out, err = brick_bus.ask(list(cmd[1:]), kw.get("timeout") or brick_bus.WAIT)
        return subprocess.CompletedProcess(cmd, rc, out, err)


bt_snapshot, bt_look = bluetooth.Bluetooth.snapshot, bluetooth.Bluetooth.look
bt_power, bt_switch = bluetooth.Bluetooth.power, bluetooth.Bluetooth.power_job
bt_row = media.Media.bt_value
BT_POWERS = 5.0                # seconds BlueZ has to turn a chip that's just come up on, by itself


def bt_begin(bt, turned_on):
    """(On a thread) Bluetooth started, whatever of it isn't on already, and Settings told how that went: just turned on
    there (it looks for devices, then); or as Pietato starts, if it was on the last time."""
    up, end = radio.begin(turned_on), time.monotonic() + BT_POWERS
    bt.refresh_told()
    while up and not bt.on and time.monotonic() < end:
        time.sleep(0.3)
        bt.refresh_told()
    if up and not bt.on:
        bt_power(bt, True)
    elif up and bt.wanted():
        bt.look()


def bt_start(bt, turned_on):
    threading.Thread(target=bt_begin, args=(bt, turned_on), daemon=True, name="brick-bluetooth").start()


def bt_says(self):
    """What's there, as ever. Being started: how that's going. Not started, or not there any more: it's off, to be
    turned on (with why, if it wouldn't start)."""
    s = bt_snapshot(self)
    if s["there"] is False or s["there"] is None and radio.state != "on":
        s.update({"there": False, "why": radio.why} if radio.state == "starting" else
                 {"there": True, "on": False, "looking": False, "status": radio.why})
    return s


def bt_turned(self, on):
    """Turned on, or off, in Settings: started, if it isn't there."""
    if self.there is True:
        return bt_power(self, on)
    if on:
        bt_start(self, True)
    return None


def bt_switched(self, on):
    """(On its thread) That's how it is, too, the next time Pietato starts."""
    said = bt_switch(self, on)
    if said is None:
        radio.keep_on(on)
    return said


def bt_looks(self):
    return "Bluetooth is off" if self.there is False else bt_look(self)


def bt_in_short(self):
    """Its row in Settings."""
    return "Starting…" if radio.state == "starting" and self.bt.summary()["there"] is False else bt_row(self)


if radio is not None:
    bluetooth.subprocess = screen.subprocess = BusAsked()
    bluetooth.Bluetooth.snapshot, bluetooth.Bluetooth.look = bt_says, bt_looks
    bluetooth.Bluetooth.power, bluetooth.Bluetooth.power_job = bt_turned, bt_switched
    media.Media.bt_value = bt_in_short

# the screen: every pixel solid (its display can take a pixel's fourth byte for how see-through it is)
plain_bgrx = screen.bgrx


def solid_bgrx(img):
    v = np.frombuffer(plain_bgrx(img), "<u4").copy()
    v |= 0xFF000000
    return v.tobytes()


screen.bgrx = solid_bgrx

# a video: mplayer draws it on the screen itself, and left to choose it writes a TV picture's kind of pixels there (two
# bytes each: the picture squashed into the left half, green and pink). Told the screen's own kind: four bytes, the
# fourth solid
media_spawn = media.Media.spawn


def spawn_solid(self, args, target):
    args = list(args)
    if "fbdev2" in args:
        if "-vf" in args:
            i = args.index("-vf") + 1
            if "format=" not in args[i]:
                args[i] += ",format=bgr32"
        else:
            args += ["-vf", "format=bgr32"]
    return media_spawn(self, args, target)


def player_errors(p):
    """What the player says went wrong, kept as ever; what it says of the sound, in Pietato's log too, and that it
    can't keep up (with how fast the CPU was going as it said so: speed, below)."""
    said = getattr(p, "said", None)
    for line in getattr(p, "stderr", None) or ():
        if said is not None and line.strip() and "LIRC" not in line:
            said.append(line.strip())
        if "too SLOW" in line:
            print("mplayer: " + line.strip().strip("* ") + f" (the CPU: {speed.says()})", flush=True)
        elif re.search(r"alsa|audio|\bAO\b|fbdev", line, re.I):
            print("mplayer: " + line.strip(), flush=True)


media.Media.spawn, media.Media.errors = spawn_solid, staticmethod(player_errors)


# a game: in a process of its own, which writes its pictures to the screen itself. Started through brick_emu.py (beside
# this), which makes every pixel it writes solid
class GameProcs:
    def __getattr__(self, name):
        return getattr(subprocess, name)

    @staticmethod
    def Popen(cmd, *args, **kw):
        cmd = list(cmd)
        if "pitato.emulator" in cmd:
            i = cmd.index("pitato.emulator")
            if i and cmd[i - 1] == "-m":
                cmd[i - 1:i + 1] = [GAME]
        return subprocess.Popen(cmd, *args, **kw)


games.subprocess = GameProcs()

# Pietato's own sound player (the one Apps' Sequencer, Bounce and Soundboard play through): a process of its own too,
# with an aplay of its own. Started through brick_sound.py (beside this), which asks the sound card for a buffer it
# will give: the short one Pietato asks for, or a longer
SOUND_PLAYERS = []                                 # the ones started so (in Pietato's log, as it starts)
for screen_name, file in (("soundboard", "brick_sound.py"),):
    try:
        its_screen = importlib.import_module("pitato.screens." + screen_name)
    except ImportError:                            # (a Pietato from before it)
        continue
    if isinstance(getattr(its_screen, "PLAYER", None), str) and os.path.exists(os.path.join(HERE, file)):
        its_screen.PLAYER = os.path.join(HERE, file)
        SOUND_PLAYERS.append(screen_name)

# System > Update software, on a Brick: as on a Pi, but for two things. There's no systemd to hand the update to:
# setup.sh puts a systemd-run of its own beside this (found first, as its systemctl is), which runs the update as a job
# of its own all the same, and its systemctl says whether that's still going. And what puts a version in is the
# Brick's own setup.sh (trimui-brick-pro, in the Pietato folder), not the folder's own, which is a Raspberry Pi's and
# a PC's: the update's told to run that one. Nothing there needs the Brick restarted, so Pietato starts again with
# what's new, and that's all (that setup.sh says so, as the folder's own does when only Pietato's files changed).
# Where that can't be (a Pietato whose update isn't this kind, no systemd-run beside this, a Pietato folder from
# before the Brick's own setup.sh was in it), it says how by hand when it's pressed.
UPDATE_BY_HAND = "Update by hand on the Brick: trimui-brick-pro/README.md says how"
OWN_SETUP = 'bash "$DIR/setup.sh" --update'        # in the update's script (pitato/update.py's): the folder's own
BRICK_SETUP = 'bash "$DIR/trimui-brick-pro/setup.sh" --update'
try:
    from pitato import update as its_update  # noqa: E402
except ImportError:                                # (a Pietato from before it)
    its_update = None
UPDATES = False                                    # Update software works here (in Pietato's log, as it starts)
if its_update is not None and hasattr(getattr(its_update, "Updater", None), "begin"):
    script = getattr(its_update, "UPDATE_SH", None)
    if (isinstance(script, str) and script.count(OWN_SETUP) == 1
            and os.access(os.path.join(HERE, "systemd-run"), os.X_OK)):
        its_update.UPDATE_SH = script.replace(OWN_SETUP, BRICK_SETUP)
        plain_begin = its_update.Updater.begin

        def brick_begin(self):
            """Update software, pressed: the update's started, with the Brick's own setup.sh to put it in; by hand,
            if this Pietato folder has none."""
            if self.folder and not os.path.isfile(os.path.join(self.folder, "trimui-brick-pro", "setup.sh")):
                return UPDATE_BY_HAND
            return plain_begin(self)

        its_update.Updater.begin = brick_begin
        UPDATES = True
    else:
        its_update.Updater.begin = lambda self: UPDATE_BY_HAND


# the sound. Music and radio played (44,100 samples a second); a video's sound (48,000) and a game's (a Game Boy
# Advance's: 32,768) didn't. So everything's made music's kind on its way to the card: sound.conf, beside this, is
# ALSA's usual way to the card with the card always run at 44,100, two channels, 16 bits, and ALSA reads it after its
# own for Pietato and whatever Pietato starts (mplayer, a game's aplay). Left out if the card can't be opened so.
# And through the Brick's own card, when it isn't the first one the kernel lists (ALSA plays through the first).
def sound_cards():
    try:
        return re.findall(r"^\s*(\d+)\s+\[(\S+)\s*\]", open("/proc/asound/cards").read(), re.M)
    except OSError:
        return []


def use_speaker():
    cards = sound_cards()
    ids = [name for _, name in cards]
    if SPEAKER in ids and ids[0] != SPEAKER and not os.environ.get("ALSA_CARD"):
        os.environ["ALSA_CARD"] = SPEAKER
    return cards


def read_text(path, most=4000):
    try:
        with open(path, errors="replace") as f:
            return f.read(most)
    except OSError:
        return ""


def card_says():
    """How the card's being run now, as the kernel says: {"rate": "44100", "buffer_size": ...} and which card; or
    ({}, "") while nothing plays."""
    for path in sorted(glob.glob(CARD_RUNS)):
        said = dict(re.findall(r"^(\w+): (\S+)", read_text(path), re.M))
        if said.get("rate"):
            return said, path.split("/")[-4]
    return {}, ""


def card_runs():
    """...in words ("" while nothing plays)."""
    said, card = card_says()
    if not said:
        return ""
    return (f"{said['rate']} a second, {said.get('format', '?')}, {said.get('channels', '?')} channels, "
            f"{said.get('period_size', '?')} a period, {said.get('buffer_size', '?')} its buffer ({card})")


def sound_check(env, rate=SOUND_ASKS, secs=0.12):
    """A moment of silence through ALSA's default, at a video's rate: (it played, what aplay said, how the card
    was run meanwhile)."""
    try:
        p = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "2", "-r", str(rate)], env=env,
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as ex:
        return False, str(ex), ""
    ran = ""
    try:
        try:
            p.stdin.write(bytes(int(rate * secs) * 4))
            p.stdin.flush()
            end = time.monotonic() + 0.4
            while not ran and p.poll() is None and time.monotonic() < end:   # (opened: the kernel says how)
                time.sleep(0.03)
                ran = card_runs()
            p.stdin.close()
        except OSError:
            pass
        try:
            p.wait(timeout=4)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        said = " | ".join(ln.strip() for ln in p.stderr.read().decode(errors="replace").splitlines() if ln.strip())
    finally:
        p.stderr.close()
    return p.returncode == 0, said[:600], ran


def sound_way():
    """ALSA told of sound.conf, if a moment of silence plays through it (and as it was, if it only plays without)."""
    if os.environ.get("ALSA_CONFIG_PATH") or not (os.path.exists(SOUND_CONF) and os.path.exists(ALSA_OWN)):
        print(f"sound: ALSA as it is ({os.environ.get('ALSA_CONFIG_PATH') or 'no sound.conf here'})", flush=True)
        return
    way = ALSA_OWN + ":" + SOUND_CONF
    ok, said, ran = sound_check(dict(os.environ, ALSA_CONFIG_PATH=way))
    if ok:
        os.environ["ALSA_CONFIG_PATH"] = way
        print(f"sound: through sound.conf. {SOUND_ASKS} a second asked for, and the card's run at: "
              f"{ran or 'not said'}", flush=True)
        return
    print(f"sound: not through sound.conf (aplay: {said or 'it stopped'})", flush=True)
    ok, said2, ran = sound_check(dict(os.environ))
    if ok:
        print(f"sound: ALSA as it was, then. {SOUND_ASKS} a second asked for, and the card's run at: "
              f"{ran or 'not said'}", flush=True)
    else:                                              # (neither way just now: sound.conf's, to try as it plays)
        os.environ["ALSA_CONFIG_PATH"] = way
        print(f"sound: nor as it was (aplay: {said2 or 'it stopped'}): through sound.conf", flush=True)


def found():
    """What's here, in Pietato's log: the screen as the kernel has it, the sound cards and how ALSA's set, the WiFi."""
    try:
        with open("/dev/fb0", "rb") as f:
            import fcntl
            v = struct.unpack("8I12I", fcntl.ioctl(f, 0x4600, bytes(160))[:80])
        print(f"screen: {v[0]}x{v[1]} (virtual {v[2]}x{v[3]}), {v[6]} bits, red {v[8]}/{v[9]} green {v[11]}/{v[12]} "
              f"blue {v[14]}/{v[15]} alpha {v[17]}/{v[18]}", flush=True)
    except Exception as ex:
        print(f"screen: {ex}", flush=True)
    cards = use_speaker()
    print(f"sound cards: {cards or 'none in /proc/asound/cards'}; ALSA_CARD={os.environ.get('ALSA_CARD', '')!r}; "
          f"/dev/snd: {sorted(os.path.basename(x) for x in glob.glob('/dev/snd/*')) or 'nothing there'}", flush=True)
    for n, name in cards:
        try:
            r = subprocess.run(["amixer", "-c", n, "scontents"], capture_output=True, text=True, timeout=5)
            lines = [ln.strip() for ln in r.stdout.splitlines() if "Simple mixer" in ln or "[o" in ln or "%" in ln]
            print(f"card {n} ({name}): " + " | ".join(lines)[:1500], flush=True)
        except Exception as ex:
            print(f"card {n} ({name}): {ex}", flush=True)
    # ALSA's settings: the Brick's own system's (where that's outside this Debian), and any here
    paths = [HOST + "/etc/asound.conf", "/etc/asound.conf", os.path.expanduser("~/.asoundrc")]
    if os.path.realpath(paths[0]) == os.path.realpath(paths[1]):
        del paths[0]                                   # (Debian's the Brick's own system: the one file, once)
    for path in paths:
        text = " ".join(read_text(path).split())
        if text:
            print(f"{path}: {text[:1500]}", flush=True)
    try:
        sound_way()
    except Exception as ex:
        print(f"sound: {ex!r}", flush=True)
    try:
        wifi_seen["q"], wifi_seen["at"] = wifi_look(), time.monotonic()
        print(f"wifi: {wifi_dev_here()}: the kernel's own figure {plain_quality()}, iw's {wifi_seen['q']} (of 70)",
              flush=True)
    except Exception as ex:
        print(f"wifi: {ex!r}", flush=True)
    print("wifi: Settings > WiFi works the card's own (its wpa_supplicant; what's joined is kept in wifi.txt)"
          if wifi is not None else f"wifi: {NO_WIFI}", flush=True)


# the WiFi's strength, for its bars on the status bar: Pietato reads it from /proc/net/wireless, which this WiFi's
# driver doesn't fill in (no bars: "no WiFi", while it's connected). Asked of iw instead, now and then, off to one side
plain_quality = system.wifi_quality
wifi_seen = {"q": None, "at": -1e9, "busy": False}


def wifi_dev_here():
    devs = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob("/sys/class/net/*/phy80211"))
    return devs[0] if devs else "wlan0"


def wifi_look():
    """How strong it is, 0 to 70 as the kernel would have it (its dBm + 110), or None: not connected."""
    dev = wifi_dev_here()
    try:
        out = subprocess.run(["iw", "dev", dev, "link"], capture_output=True, text=True, timeout=4).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    m = re.search(r"signal:\s*(-?\d+)", out)
    if m:
        return float(max(1, min(70, int(m.group(1)) + 110)))
    if "Connected to" in out:
        return 45.0                                    # (connected, and no figure: three bars)
    if out.strip():
        return None                                    # ("Not connected.")
    # (iw had nothing to say: connected if the link's up)
    return 45.0 if read_text(f"/sys/class/net/{dev}/carrier").strip() == "1" else None


def wifi_ask():
    try:
        wifi_seen["q"] = wifi_look()
    except Exception as ex:
        print(f"wifi: {ex!r}", flush=True)
    finally:
        wifi_seen["busy"] = False


def wifi_quality_here():
    q = plain_quality()
    if q:                                              # (the kernel says, after all: as everywhere)
        return q
    now = time.monotonic()
    if now - wifi_seen["at"] >= WIFI_EVERY and not wifi_seen["busy"]:
        wifi_seen["busy"], wifi_seen["at"] = True, now
        threading.Thread(target=wifi_ask, daemon=True, name="brick-wifi").start()
    return wifi_seen["q"]


everywhere(plain_quality, wifi_quality_here)

# its buttons go to Pietato alone while it's on (what else runs on the Brick acts on them too, else: spruce, or its own
# terminal), so its volume keys are Pietato's volume. In a game too: the game's told how loud, and says it over its own
# picture (Pietato's volume_key: its own notices aren't on the screen while a game is)
pad_init, pad_translate = inputs.Pad.__init__, inputs.Pad.translate


def pad_start(self, dev, kind, learned=None):
    pad_init(self, dev, kind, learned)
    if dev.name == PAD:
        try:
            dev.grab()
        except OSError as ex:
            print(f"its buttons: something else has them too ({ex})", flush=True)


def volume_key(m, step):
    key = getattr(m, "volume_key", None)
    if key is not None:
        key(step)
    else:                                              # (a Pietato from before it: its volume, and said here)
        m.set_volume(step)
        m.toast(f"Volume {m.volume}", 1.5)


def pad_events(self, ev):
    if ev.type == e.EV_KEY and ev.code in (e.KEY_VOLUMEUP, e.KEY_VOLUMEDOWN):
        if ev.value and the_media:
            try:
                volume_key(the_media[0], VOLUME_STEP if ev.code == e.KEY_VOLUMEUP else -VOLUME_STEP)
            except Exception as ex:                    # (never the main loop's end)
                print(f"volume keys: {ex!r}", flush=True)
        return []
    return pad_translate(self, ev)


inputs.Pad.__init__, inputs.Pad.translate = pad_start, pad_events

# Apps' cmatrix, hollywood, nyancat, cacafire and htop. Everywhere else they run on a Linux console, which draws them;
# this screen has none, so here they run on a terminal of Pietato's own (brick_term.py, beside this), drawn on the
# screen as the menus are. The buttons, and how each is stopped, are as everywhere (screens/progs.py): what's typed
# goes into that terminal.
prog_stop, prog_tick, tick_limit = media.Media.prog_stop, media.Media.prog_tick, media.Media.tick_limit
term_said = set()


def term_start(self, name):
    try:
        term_begin(self, name)
    except Exception as ex:                            # (never the main loop's end)
        self.prog = None
        print(f"{name}: didn't start ({ex!r})", flush=True)
        self.toast(f"{name} didn't start", 3)


def term_begin(self, name):
    if self.prog is not None:
        return
    fb = self.fb
    if fb is None or not (hasattr(fb, "put") and hasattr(fb, "pack") and getattr(fb, "bpp", 0) in (16, 32)):
        self.toast(f"There's no screen here for {name}", 4)
        return
    path = progs.prog_path(name)
    if not path:
        self.toast(f"{name} isn't installed: the Brick's setup.sh puts it in" if progs.PROG_OWN.get(name)
                   else f"{name} isn't installed: apt install {name}", 4)
        return
    try:
        import brick_term
    except Exception as ex:                            # (pyte isn't here: setup.sh puts it in with the toys)
        print(f"{name}: no terminal to show it on ({ex!r})", flush=True)
        self.toast(f"{name} needs python3-pyte: apt install python3-pyte", 5)
        return
    env = dict(os.environ)
    if name == "hollywood":
        try:
            os.makedirs(os.path.join(progs.HW_DIR, "byobu"), mode=0o700, exist_ok=True)
        except OSError as ex:
            self.toast(f"hollywood can't start ({ex.strerror or ex})", 3)
            return
        env = progs.hw_env()
        if progs.hw_up():
            progs.hw_kill()                            # (one left from before: a fresh start)
    try:
        term = brick_term.Term(fb.real_w, fb.real_h, fb.pack, fb.bpp)
        args = progs.PROG_ARGS.get(name, []) + (progs.htop_args(path) if name == "htop" else [])
        self.prog = term.start([path] + args, env=env, before=quiet_child)
    except Exception as ex:
        self.prog = None
        print(f"{name}: didn't start ({ex!r})", flush=True)
        self.toast(f"{name} didn't start ({getattr(ex, 'strerror', None) or ex})", 3)
        return
    self.brick_term, self.prog_name = term, name
    self.cm_colour, self.cm_bold, self.cm_speed = 0, 0, progs.CM_SPEED
    print(f"{name}: started ({self.prog.pid}), on a terminal {term.cols} letters by {term.rows}", flush=True)


def term_key(self, keys):
    term = getattr(self, "brick_term", None)
    if term is not None:
        term.type(keys)


def term_stop(self):
    try:
        prog_stop(self)                                # (its way out typed into the terminal: it's still there)
    finally:
        term, self.brick_term = getattr(self, "brick_term", None), None
        if term is not None:
            term.close()


def term_tick(self):
    prog_tick(self)                                    # (it stopped by itself: the menus again)
    term = getattr(self, "brick_term", None)
    if self.prog is None or term is None or self.fb is None:
        return
    try:
        term.draw(self.fb.put)
    except Exception as ex:                            # (never the main loop's end; said once)
        if repr(ex) not in term_said:
            term_said.add(repr(ex))
            print(f"{self.prog_name}: not drawn ({ex!r})", flush=True)


def term_tick_limit(self):
    wait = tick_limit(self)
    return min(wait, 0.06) if getattr(self, "brick_term", None) is not None else wait   # (its next picture)


def no_console(self, *args, **kw):
    """(The console in text mode for them, in front, unblanked: there's no console on this screen.)"""


if all(hasattr(progs, n) for n in ("prog_path", "htop_args", "hw_env", "hw_up", "hw_kill", "PROG_ARGS", "PROG_OWN",
                                   "HW_DIR", "CM_SPEED")):
    media.Media.prog_start, media.Media.prog_key, media.Media.prog_stop = term_start, term_key, term_stop
    media.Media.prog_tick, media.Media.tick_limit = term_tick, term_tick_limit
    media.Media.prog_mode = media.Media.prog_front = media.Media.prog_unblank = no_console
else:                                                  # (a Pietato from before these: its toys as they were)
    print("Apps' terminal toys: this Pietato's own way (it's older than this setup.sh's)", flush=True)


# its own lights: along the top, under the shoulder buttons, round the two sticks and round the two Fn buttons. Settings
# has a page for them here, and only here: LED lights (as they are, till it's set: on, in a colour, or off).
# They're the kernel's led_anim files, written as spruce writes them; as they were is put back when Pietato closes
# (and spruce, where it runs the Brick, sets them again itself when its menu's back).
# Effect: On beat has them follow the music: a flash with each beat, fading till the next. A song of yours is
# listened to by Pietato's own ear (ear.py: FFmpeg decodes it a second time, quietly, and its kick drums are found a
# moment before they're heard; the song itself plays as it always has). A station can't be listened to twice, so
# MPlayer shares its sound as it plays it (its export filter, as for Now playing's bars on a quicker machine), and a
# beat's where its bass rises over what it's lately been. In a party: the beats party mode's player finds. Nothing
# playing, or nothing that can be followed: steady. (The screen resting: the lights are off with it, but for these:
# they go on following music that's playing, and are dark between songs.)
LIGHTS = os.environ.get("PIETATO_BRICK_LIGHTS") or "/sys/class/led_anim"
LIGHT_ZONES = ("m", "rear", "l", "r", "f1", "f2")
LIGHT_SCALES = ("max_scale", "max_scale_lr", "max_scale_f1f2", "max_scale_rear")   # how bright, each group of them
LIGHT_PAGE = "brick_lights"
LIGHT_AS, LIGHT_ON, LIGHT_OFF = "As they are", "On", "Off"   # (as they are: as what else runs on the Brick has them)
LIGHT_ACCENT = "Accent"                            # Settings > Appearance > Accent color's, as near as they get
LIGHT_COLOURS = {"White": "FFFFFF", "Red": "FF0000", "Orange": "FF1100", "Yellow": "FFFF00", "Green": "00FF00",
                 "Teal": "00FF22", "Cyan": "00FFFF", "Blue": "0000FF", "Purple": "FF00FF", "Pink": "FF3333"}   # (as
#                 spruce has each: what looks that colour on these lights)
LIGHT_BEAT = "On beat"                             # Effect: following the music
LIGHT_BEAT_WAS = "On the beat"                     # ...as it was called at first (a setting kept from then: it)
LIGHT_EFFECTS = {"Steady": 4, "Breathe": 2, "Blink": 5, LIGHT_BEAT: 4}   # the kernel's numbers for them (on the beat:
#                                                    steady, written brighter and dimmer as the music goes)
LIGHT_BRIGHT = {"10%": 6, "25%": 15, "50%": 30, "75%": 45, "100%": 60}   # of 60: as bright as spruce lets them be
LIGHT_SPEEDS = {"Slow": 3000, "Medium": 1500, "Fast": 700}    # milliseconds a breath, or a blink
LIGHT_QUICK = 60                                   # ...and on the beat: no slower than this from one look to the next
LIGHT_USUAL = {"brick_light": LIGHT_AS, "brick_light_colour": LIGHT_ACCENT, "brick_light_effect": "Steady",
               "brick_light_bright": "25%", "brick_light_speed": "Medium"}
BEAT_NEEDS = ("pos_said", "sound_share_args", "bars_here", "play", "cmd", "tick", "tick_limit")
BEAT_CAN = Ear is not None and all(hasattr(media.Media, n) for n in BEAT_NEEDS)
if not BEAT_CAN:                                   # (a Pietato from before its ear: no such choice)
    del LIGHT_EFFECTS[LIGHT_BEAT]
    print("lights: no On beat among their effects (this Pietato's older than this setup.sh's)", flush=True)
LIGHT_ROWS = [("brick_light", "Lights", [LIGHT_AS, LIGHT_ON, LIGHT_OFF]),
              ("brick_light_colour", "Colour", [LIGHT_ACCENT] + list(LIGHT_COLOURS)),
              ("brick_light_effect", "Effect", list(LIGHT_EFFECTS)),
              ("brick_light_bright", "Brightness", list(LIGHT_BRIGHT)),
              ("brick_light_speed", "Speed", list(LIGHT_SPEEDS))]
BEAT_EVERY = 0.03                                  # seconds between looks at the music, while they follow it...
BEAT_IDLE = 0.3                                    # ...and while there's none to follow
BEAT_AHEAD = BEAT_EVERY / 2                        # ...each look this far ahead (half the time till the next)
BEAT_FLOOR = 0.12                                  # how lit they are between beats: this much of their colour
BEAT_STEPS = 10                                    # ...from none of it to all of it (a beat), in this many steps
BEAT_NONE = 8.0                                    # seconds with no beat (a long quiet part) till they're steady again
BEAT_EASE = (0.3, 0.6)                             # ...seconds they take to dim for the beats to show, and to come back
BEAT_FAILS = 25                                    # looks in a row that couldn't be written before it's said (once)
STATION_RISE, STATION_GAP = 4.0, 0.25              # a station's beat: its bass up this many decibels on what it's
STATION_SLOW, STATION_QUIET = 0.12, 60.0           # lately been (that, followed this fast), no sooner than this after
STATION_LATE = 0.025                               # the last; under this: silence. Found this long after it's shared
POS_HALF = 0.05                                    # the player says where a song is to a tenth of a second: so it's
POS_SLOP = (0.012, 0.022)                          # within this of what it said; and a little more either way (its
POS_DRIFT = 0.0005                                 # word takes a moment to get here: more, later). What was known a
POS_KEPT = 3.0                                     # second ago is this much less sure now; nothing said this long: not
POS_WIDE = 0.07                                    # known. Known no nearer than this (a song just begun, or moved
POS_ASK, POS_ASKS = (0.21, 0.12), 16               # in): asked again between Pietato's own asking, this long after the
#                                                    last time and up to that much more (so it's rounded another way
#                                                    each time, which is what narrows it down), this many times at most
POS_JUMP = 0.25                                    # a word this far from what was known: a jump in the song


def light_hex(rgb):
    """A colour on the screen as these lights show it: as bright as it goes (how bright is its own setting), its
    weaker parts much weaker (the lights' green and blue are strong: spruce's orange is FF1100)."""
    top = max(max(rgb), 1)
    return "".join(f"{round(255 * (max(0, c) / top) ** 3):02X}" for c in rgb[:3])


class Lights:
    def __init__(self, folder=LIGHTS):
        self.folder = folder
        self.zones = [z for z in LIGHT_ZONES if os.path.exists(self.path("effect_rgb_hex_" + z))]
        self.scales = [x for x in LIGHT_SCALES if os.path.exists(self.path(x))]
        self.was = None                                # as they were before Pietato set them: put back
        self.dark = False                              # the screen's resting: off meanwhile (but for music's beats)
        self.lock = threading.RLock()                  # (Settings' thread sets them, and the one following the music)
        self.follow = False                            # they're lit, and set to follow the music
        self.colour = "FFFFFF"                         # ...in this colour, at their brightest
        self.step = None                               # ...lit this much of it just now (of BEAT_STEPS), once written
        self.shows = 0                                 # times Settings has set them

    def path(self, name):
        return os.path.join(self.folder, name)

    def write(self, name, value):
        path = self.path(name)
        for again in (False, True):
            try:
                with open(path, "w") as f:
                    f.write(str(value))
                return True
            except OSError as ex:
                if again:
                    print(f"lights: {name}: {ex}", flush=True)
                    return False
                try:
                    os.chmod(path, 0o666)              # (spruce locks "enable" while its own LEDs setting is off)
                except OSError:
                    pass
        return False

    def put(self, name, value):
        """(Following the music: many times a second.) Written, or not: nothing's said here."""
        try:
            with open(self.path(name), "w") as f:
                f.write(str(value))
            return True
        except OSError:
            return False

    def lit(self, step, colour=None):
        """Their colour, lit that much of it (of BEAT_STEPS)."""
        base = colour or self.colour
        return "".join(f"{round(int(base[i:i + 2], 16) * step / BEAT_STEPS):02X}" for i in (0, 2, 4))

    def glowing(self):
        """Whether they're lit, left as they are (as what else runs on the Brick has them): by what their files say."""
        def says(name):
            return read_text(self.path(name), 20).strip()
        return "0" not in (says("enable"), says("effect_enable")) and any(says(x) not in ("", "0") for x in self.scales)

    def names(self):
        names = ["effect_enable"] + list(self.scales)
        for z in self.zones:
            names += ["effect_rgb_hex_" + z, "effect_cycles_" + z, "effect_duration_" + z, "effect_" + z]
        return names + ["enable"]

    def keep(self):
        """As they are now (as spruce, or the Brick's own menu, left them), to put back."""
        files = {n: read_text(self.path(n), 200).strip() for n in self.names() if os.path.exists(self.path(n))}
        try:
            mode = os.stat(self.path("enable")).st_mode & 0o777
        except OSError:
            mode = None
        self.was = (files, mode)

    def back(self):
        """As they were."""
        with self.lock:
            self.follow = False
            if self.was is None:
                return
            (files, mode), self.was = self.was, None
            for n in self.names():
                if files.get(n, "") != "":
                    self.write(n, files[n])
            if mode is not None:
                try:
                    os.chmod(self.path("enable"), mode)
                except OSError:
                    pass

    def show(self, m):
        """As Settings > LED lights has them."""
        with self.lock:
            self.shows += 1
            self.follow = False
            want = m.setting("brick_light")
            if want not in (LIGHT_ON, LIGHT_OFF):      # (as they are: left alone, or put back)
                self.back()
                return
            if self.was is None:
                self.keep()
            kind = m.setting("brick_light_effect")
            beat = kind == LIGHT_BEAT and LIGHT_BEAT in LIGHT_EFFECTS
            if want == LIGHT_OFF or (self.dark and not beat):
                self.write("enable", 0)
                return
            name = m.setting("brick_light_colour")
            colour = LIGHT_COLOURS.get(name) or light_hex(m.dual_accent())
            effect = LIGHT_EFFECTS.get(kind, 4)
            bright = LIGHT_BRIGHT.get(m.setting("brick_light_bright"), 15)
            speed = LIGHT_QUICK if beat else LIGHT_SPEEDS.get(m.setting("brick_light_speed"), 1500)
            first = colour
            if beat:                                   # (following the music: as lit as they are just now; not yet:
                step = self.step if self.step is not None else 0 if self.dark else BEAT_STEPS   # steady; or dark,
                first = self.lit(step, colour)                                                  # the screen resting)
            self.write("effect_enable", 1)
            for x in self.scales:
                self.write(x, bright)
            for z in self.zones:
                self.write("effect_rgb_hex_" + z, first)
                self.write("effect_cycles_" + z, -1)
                self.write("effect_duration_" + z, speed)
                self.write("effect_" + z, effect)
            self.write("enable", 1)
            self.colour, self.follow = colour, beat


class Follow:
    """The lights following the music (Effect: On beat). A thread of its own looks at what's playing many times a
    second, and writes how lit they are when that's changed: all of their colour on a beat, fading to a little of
    it; all of it, steady, while there's no beat to go by."""

    def __init__(self, lights):
        self.lights = lights
        self.m = None                                  # Pietato: what it's playing, and where the song is
        self.thread = None
        self.asking = False                            # (party mode's player's being started: its beats asked for)
        self.heard = collections.deque(maxlen=64)      # beats: (when it's heard, by this clock; how hard: 0 to 1)
        self.ear = None                                # the ear for the song that's playing (Pietato's own: ear.py)
        self.deaf = None                               # ...since when it's had no FFmpeg (a moment: starting again)
        self.player, self.hold = None, None            # (a new player, or paused: where it is, once it's said again)
        self.lock = threading.Lock()
        self.lo = self.hi = None                       # where the song is, less the clock: between these (seconds)
        self.said_at, self.said_by = -1e9, None        # ...as its player last said, and when
        self.odd = False                               # (its last word didn't fit what was known: left out, that once)
        self.known = False                             # it's known nearly enough (till it jumps): not asked any more
        self.ask_at, self.asks = 0.0, 0                # (asked again, till it's known nearly enough)
        self.narrowing = False                         # ...which it's being, just now (the main loop: sooner back)
        self.tap = None                                # a station's sound, as its MPlayer shares it
        self.bass = None                               # ...and what finds the bass in it
        self.lead_is, self.lead_at = 0.5, -1e9         # ...how long before it's heard that is, and when to ask again
        self.base, self.lit_at = 1.0, -1e9             # how lit with no beat just now; when one last showed
        self.idle = True                               # (nothing's been followed since they were last steady)
        self.shown, self.looked = None, None           # what's written (for which of Settings' goes), and when
        self.fails = 0
        self.logged, self.noted = set(), None          # (what's been said in Pietato's log: each once)

    # -- its thread ----------------------------------------------------------------------------------------------
    def wake(self, m):
        """(Pietato's thread.) They follow the music from now."""
        self.m = m
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self.run, daemon=True, name="brick-lights")
            self.thread.start()

    def run(self):
        while True:
            try:
                wait = self.step(time.monotonic())
            except Exception as ex:                    # (never its end: said once, and they're left as they are)
                wait = 1.0
                self.say(f"lights: not following the music ({ex!r})")
            time.sleep(wait)

    def say(self, text):
        if text not in self.logged:
            self.logged.add(text)
            print(text, flush=True)

    def note(self, what):
        """What they're following now, in Pietato's log: said when it's another kind of thing than last time."""
        if what != self.noted:
            self.noted = what
            print("lights: " + what, flush=True)

    def step(self, now):
        """A look at the music, and the lights written if they've changed: how long till the next."""
        m, lights = self.m, self.lights
        with lights.lock:                              # (Settings setting them just now: once it has)
            on = lights.follow
        if m is None or not on:
            self.quiet()
            return BEAT_IDLE
        steady = 0.0 if lights.dark else 1.0           # with no beat to go by: all of their colour (the screen
        if self.looked is None:                        # resting: none of it)
            self.base = steady
        dt = min(0.5, now - self.looked) if self.looked is not None else 0.0
        self.looked = now
        level = self.level(m, now, BEAT_AHEAD)
        if level is not None and (level > 0.02 or self.idle):   # (a beat; or music's just begun: dimmed, for the
            self.lit_at = now                                   #  first of its beats to show)
        self.idle = level is None
        aim = BEAT_FLOOR if level is not None and now - self.lit_at < BEAT_NONE else steady
        self.base += (aim - self.base) * (1.0 - math.exp(-dt / BEAT_EASE[0 if aim < self.base else 1]))
        lit = self.base + (1.0 - self.base) * (level or 0.0)
        step = max(0 if lights.dark else 1, min(BEAT_STEPS, round(lit * BEAT_STEPS)))
        if (lights.shows, step) != self.shown and not self.write(step):
            self.fails += 1
            if self.fails >= BEAT_FAILS:               # (their files can't be written: tried again, not so often)
                self.say(f"lights: not following the music (their files in {lights.folder} can't be written)")
                return 1.0
        return BEAT_EVERY if level is not None or abs(aim - self.base) > 0.005 else BEAT_IDLE

    def write(self, step):
        """Every one of them lit that much of their colour (of BEAT_STEPS): whether it was written."""
        lights = self.lights
        with lights.lock:
            if not lights.follow:                      # (Settings has just set them some other way)
                return True
            colour, ok = lights.lit(step), True
            for z in lights.zones:
                ok = lights.put("effect_rgb_hex_" + z, colour) and lights.put("effect_" + z, 4) and ok
            if ok:
                self.shown, self.fails, lights.step = (lights.shows, step), 0, step
        return ok

    def quiet(self):
        """They aren't following anything: nothing kept of what was."""
        self.let_go()
        self.base, self.lit_at, self.shown, self.looked, self.idle = 1.0, -1e9, None, None, True
        self.lights.step = None

    def let_go(self):
        self.ear_gone()
        self.tap = None
        self.heard.clear()

    def ear_gone(self):
        ear, self.ear, self.deaf = self.ear, None, None
        if ear is not None:
            ear.close()

    # -- the music -------------------------------------------------------------------------------------------------
    def level(self, m, now, ahead=0.0):
        """How lit a beat has them now, 0 (none lately) to 1 (a hard one, this moment); None: nothing's playing that
        can be followed (they're steady)."""
        p = m.proc
        if p is None or m.kind not in LISTEN_KINDS:
            self.let_go()
            return None
        if m.paused:
            return None
        if PartyProc is not None and isinstance(p, PartyProc):   # (party mode's player: the beats it finds itself)
            self.ear_gone()
            if getattr(p.player, "beats", None) is None:
                self.note("party mode's player, started before they followed the music: steady till its next song")
                return None
            self.note("following the beats party mode's player finds")
            return self.beat_level(now + ahead)
        src = (m.cur or {}).get("src") or ""
        if m.kind == "audio" and src.startswith("/"):             # a song of yours (a file here): the ear's
            ear = self.ear
            if ear is None or ear.src != src:
                self.ear_gone()
                ear = self.ear = Ear(src, self.where)
            if ear.proc is not None or ear.finder is None:
                self.deaf = None
            elif self.deaf is None:                              # (its FFmpeg's gone: for a moment, as it starts
                self.deaf = now                                  #  again from another place in the song)
            elif now - self.deaf > 1.0:                          # (...or for good: none here, or it stopped)
                self.note("a song, and no FFmpeg listening to it (it didn't start: apt install ffmpeg): steady")
                return None
            self.note("following a song (Pietato's ear for it: FFmpeg plays it a second time, quietly)")
            place = self.where()
            return ear.level(place + ahead if place is not None else None)
        self.ear_gone()
        if m.kind == "radio" and getattr(p, "shares_sound", False):   # a station: its sound, as MPlayer shares it
            self.tap_look(m, p, now)
            self.note(f"following a station (its sound as MPlayer shares it, {self.lead(now) * 1000:.0f} ms before "
                      f"it's heard)")
            return self.beat_level(now + ahead)
        self.note("a station whose sound MPlayer isn't sharing: steady" if m.kind == "radio"
                  else "a song that isn't a file here: steady")
        return None

    def where(self):
        """(The ear's thread too.) The place in the song that's heard now (seconds), or None: it's paused, or its
        player hasn't said since it started, or since it was."""
        m = self.m
        p = m.proc if m is not None else None
        if p is None or m.paused or p is not self.player:
            self.player, self.hold = p, self.said_at
            return None
        if self.hold is not None:
            if self.said_at == self.hold:
                return None
            self.hold = None
        now = time.monotonic()
        with self.lock:
            if self.lo is None or now - self.said_at > POS_KEPT:
                return None
            return now + (self.lo + self.hi) / 2

    def said(self, m, pos):
        """(The player's reader thread, by way of Pietato.) The player's said where the song is, to a tenth of a
        second: so it's within a twentieth of that. One word after another, each rounded its own way, narrows it down
        (to a few hundredths, in a few words). A word that doesn't fit what's known: a jump in the song (or another
        song, or it's played on after a pause), and it's known from that word alone again; unless it's only a little
        out, once (a word that was slow getting here): left out."""
        now = time.monotonic()
        lo, hi = pos - now - POS_HALF - POS_SLOP[0], pos - now + POS_HALF + POS_SLOP[1]
        with self.lock:
            grow = POS_DRIFT * (now - self.said_at)
            if self.lo is None or m.proc is not self.said_by or now - self.said_at > POS_KEPT:
                self.lo, self.hi, self.said_by, self.asks, self.odd, self.known = lo, hi, m.proc, 0, False, False
            elif lo > self.hi + POS_JUMP or hi < self.lo - POS_JUMP:   # (a jump: asked a few times again, too)
                self.lo, self.hi, self.asks, self.odd, self.known = lo, hi, 0, False, False
            elif lo > self.hi + grow or hi < self.lo - grow:           # (a little out: the second running counts)
                if self.odd:
                    self.lo, self.hi, self.known = lo, hi, False
                self.odd = not self.odd
            else:
                self.lo, self.hi, self.odd = max(self.lo - grow, lo), min(self.hi + grow, hi), False
                self.known = self.known or self.hi - self.lo <= POS_WIDE
            self.said_at = now

    def ask(self, m):
        """(Pietato's thread, each tick.) A song the ear's following, and where it is isn't known nearly enough yet:
        its player's asked (as Pietato asks it each second), a few times."""
        p = m.proc
        if self.ear is None or p is None or p is not self.player or m.paused or not self.lights.follow:
            return False
        if self.known or self.asks >= POS_ASKS:
            return False
        now = time.monotonic()
        if now >= self.ask_at:
            self.ask_at, self.asks = now + POS_ASK[0] + random.random() * POS_ASK[1], self.asks + 1
            m.cmd("pausing_keep_force get_time_pos")
        return True

    def beat_level(self, now):
        best = 0.0
        for when, hard in reversed(list(self.heard)):
            since = now - when
            if since < 0:                              # (not heard yet)
                continue
            if since > 6 * BEAT_FADE:
                break
            best = max(best, (BEAT_SOFT + (1.0 - BEAT_SOFT) * hard) * math.exp(-since / BEAT_FADE))
        return best

    def beat(self, when, hard):
        """(Party mode's player's thread.) A beat it's found, heard at `when` (this clock)."""
        self.heard.append((when, hard))

    def tap_look(self, m, p, now):
        """A station's sound as MPlayer's just shared it (the last it played, and a count that goes up with each lot):
        a beat where its bass has risen over what it's lately been, heard once that sound's out of the sound card."""
        tap = self.tap
        if tap is None or tap["player"] is not p:
            tap = self.tap = {"player": p, "count": None, "usual": 0.0, "was": 0.0, "beat": -1e9, "seen": -1e9,
                              "lot": None}
            self.heard.clear()
        path = getattr(getattr(m, "sound_tap", None), "path", None)
        gain = 0.0 if getattr(m, "muted", False) else m.volume / 100 * SOFTVOL_TOP
        if not path or gain < 0.01:
            return
        want = 16 + 2 * EXPORT_SIZE                    # (its count and the rest, then its first channel: the others
        try:                                           #  come after it, and aren't needed)
            with open(path, "rb") as f:
                data = f.read(want)
        except OSError:
            return
        if len(data) < want:
            return
        nch, size = struct.unpack_from("=ii", data, 0)
        count = struct.unpack_from("=Q", data, 8)[0]
        if count == tap["count"] or not 1 <= nch <= 8 or size < 2 * EXPORT_SIZE * nch:
            return
        tap["count"] = count
        lot, was = np.frombuffer(data, dtype="=i2", count=EXPORT_SIZE, offset=16), tap["lot"]
        tap["lot"] = lot                               # (where MPlayer plays less than a lot's worth at once, only the
        new = EXPORT_SIZE                              #  first channel has it from the lot's start, and the lot's end
        if was is not None:                            #  is still the lot before's: just what's new of it, then)
            changed = np.flatnonzero(was != lot)
            new = int(changed[-1]) + 1 if len(changed) else 0
        if new < EXPORT_SIZE // 4:
            return
        if self.bass is None:
            f = np.fft.rfftfreq(EXPORT_SIZE, 1.0 / EXPORT_RATE)
            self.bass = ((f >= BEAT_BASS[0]) & (f <= BEAT_BASS[1]), {})
        band, windows = self.bass
        if new not in windows:
            if len(windows) > 64:
                windows.clear()
            windows[new] = np.hanning(new).astype(np.float32) * (EXPORT_SIZE / new)   # (as loud as a whole lot)
        bass = float(np.abs(np.fft.rfft(lot[:new] * windows[new], EXPORT_SIZE))[band].sum()) / gain   # (...and as at
        #                                                                                                full volume)
        loud = 20.0 * math.log10(bass + 1.0)           # its bass, in decibels
        up = loud - tap["usual"]
        if now - tap["seen"] > 0.5:                    # (the first of it, or after a pause: from here)
            tap["usual"] = loud
        elif loud > STATION_QUIET and up > STATION_RISE and loud > tap["was"] and now - tap["beat"] > STATION_GAP:
            tap["beat"] = now
            self.heard.append((now + self.lead(now) - STATION_LATE, min(1.0, 0.3 + up / 20.0)))
        tap["usual"] += (loud - tap["usual"]) * STATION_SLOW
        tap["was"], tap["seen"] = loud, now

    def lead(self, now):
        """How long before it's heard MPlayer shares a station's sound: what it keeps waiting in the sound card (half
        a second; the card's whole buffer where that's less: the kernel says how the card's being run)."""
        if now >= self.lead_at:
            self.lead_at, self.lead_is = now + 0.5, EXPORT_LEAD   # (not said, the card's not opened yet: asked again
            said = card_says()[0]                                 #  soon; said: now and then)
            try:
                rate, room, period = (int(said[k]) for k in ("rate", "buffer_size", "period_size"))
                if rate > 0:
                    self.lead_at, self.lead_is = now + 5.0, max(0.05, min(EXPORT_LEAD, (room - period / 2) / rate))
            except (KeyError, ValueError):
                pass
        return self.lead_is


# the switch on its right side, by the power button (TrimUI's Fn switch): flipped, the lights go off, or come on again
# as they were (Settings > LED lights goes with it). It's the flip that counts, not which way it's left, so each one
# does something there is to see, whatever's been set in Settings since. Which way it is, is one of the pins of the
# Brick's chip, 0 or 1, set up by the card's own start-up: a thread of its own looks at it ten times a second, and
# Pietato's main loop, woken, does the rest (in a game too). Where spruce runs the Brick it's left alone: it does what
# spruce's settings say.
SWITCH = os.environ.get("PIETATO_BRICK_SWITCH") or "/sys/class/gpio"   # the kernel's pins...
SWITCH_PIN = "243"                                 # ...the switch's (PH19)
SWITCH_EVERY = 0.1                                 # seconds between looks at it
LIGHT_BEFORE = "brick_lit_as"                      # Pietato's setting for it: what Lights was at before it went off


class Switch:
    def __init__(self, folder=SWITCH):
        self.folder = folder
        self.path = os.path.join(folder, "gpio" + SWITCH_PIN, "value")
        self.m = self.thread = self.at = None          # (at: which way it is)
        self.flips = collections.deque()               # its flips, till the main loop's seen to them

    def look(self):
        """Which way it is, 0 or 1; None: the kernel doesn't say."""
        says = read_text(self.path, 8).strip()
        return int(says) if says in ("0", "1") else None

    def there(self):
        """Whether there's one to look at (its pin asked for, where nothing has yet)."""
        if not os.path.exists(self.path):
            for name, says in (("export", SWITCH_PIN), (f"gpio{SWITCH_PIN}/direction", "in")):
                try:
                    with open(os.path.join(self.folder, name), "w") as f:
                        f.write(says)
                except OSError:
                    pass
        return self.look() is not None

    def watch(self, m):
        """(Pietato's starting.) Its flips, from now on."""
        self.m, self.at = m, self.look()
        if self.thread is None:
            self.thread = threading.Thread(target=self.run, daemon=True, name="brick-switch")
            self.thread.start()

    def run(self):
        while True:
            time.sleep(SWITCH_EVERY)
            was, now = self.at, self.look()
            if now is None or now == was:
                continue
            self.at = now
            if was is not None:
                self.flips.append(now)
                getattr(self.m, "wake", int)()         # (a Pietato from before it: at its next look around)


lights = Lights()
follow = Follow(lights)
switch = Switch() if lights.zones and not SPRUCE else None
if switch is not None and not switch.there():
    switch = None
LIGHT_NEEDS = ("set_setting", "settings_page_rows", "settings_page_value", "rest_start", "rest_end", "dual_accent")
if not (all(hasattr(media.Media, n) for n in LIGHT_NEEDS) and hasattr(config, "SETTINGS_PAGES")):
    lights.zones = []                                  # (a Pietato from before Settings' pages: no page for them)
    print("lights: no page in Settings for them (this Pietato's older than this setup.sh's)", flush=True)
set_setting, page_rows, page_value = (getattr(media.Media, n, None) for n in LIGHT_NEEDS[:3])
rest_start, rest_end = (getattr(media.Media, n, None) for n in LIGHT_NEEDS[3:5])
plain_setting = media.Media.setting
plain_share, plain_said, plain_tick = (getattr(media.Media, n, None) for n in ("sound_share_args", "pos_said", "tick"))
plain_beat, plain_party_proc = getattr(media.Media, "music_beat", None), getattr(media.Media, "party_proc", None)
plain_led_on = getattr(media.Media, "lcd_led_on", None)


def lights_show(m):
    try:
        lights.show(m)
        if lights.follow:
            follow.wake(m)
    except Exception as ex:                            # (never Settings' end, or the main loop's)
        print(f"lights: {ex!r}", flush=True)


def lights_lit(self):
    """Whether they're lit now: on, and not dark with the screen (but for music's beats, which they go on with then);
    or left as they are, and what else runs on the Brick has them lit."""
    want = self.setting("brick_light")
    if want == LIGHT_ON:
        return not lights.dark or (lights.follow and not follow.idle)
    return want != LIGHT_OFF and lights.glowing()


def lights_flip(self):
    """The switch, flipped: lit, they go off; else they come on, as they were before (and the screen with them, if
    it was resting: they're dark while it does)."""
    want = self.setting("brick_light")
    if lights_lit(self):
        set_setting(self, LIGHT_BEFORE, want)
        self.set_setting("brick_light", LIGHT_OFF)
        if not self.resting:
            self.toast("Lights off", 1.5)
        return
    if want == LIGHT_OFF and self.setting(LIGHT_BEFORE) == LIGHT_AS:
        self.set_setting("brick_light", LIGHT_AS)
    if self.setting("brick_light") != LIGHT_ON and not lights.glowing():
        self.set_setting("brick_light", LIGHT_ON)
    self.stir()
    self.toast("Lights on", 1.5)


def lights_step(self, key, choices):
    """A button's press (Settings > Buttons): the lights' next colour, or their next effect. Off, they come on."""
    if not lights_lit(self):
        lights_flip(self)
        return
    now = self.setting(key)
    value = choices[(choices.index(now) + 1) % len(choices)] if now in choices else choices[0]
    self.set_setting(key, value)
    self.set_setting("brick_light", LIGHT_ON)          # (as they are, before: this one's to be seen)
    if not self.resting:
        self.toast(f"Lights: {value}", 1.5)


def switch_tick(self):
    tick_before(self)
    while switch.flips:
        switch.flips.popleft()
        try:
            lights_flip(self)
        except Exception as ex:                        # (never the main loop's end)
            print(f"switch: {ex!r}", flush=True)


def lights_set(self, key, value):
    set_setting(self, key, value)
    if key == "brick_light" and value != LIGHT_OFF:
        set_setting(self, LIGHT_BEFORE, value)         # (what the switch puts back)
    if key.startswith("brick_light") or (key in ("accent", "accent_rgb")
                                         and self.setting("brick_light_colour") == LIGHT_ACCENT):
        lights_show(self)
        if key.startswith("brick_light"):
            station_catch(self)


def lights_setting(self, key):
    """What a setting's at. The lights' first choice has gone by another name (As in spruce): that's it too. So has
    the effect that follows the music (On beat)."""
    value = plain_setting(self, key)
    if key == "brick_light" and value not in (LIGHT_AS, LIGHT_ON, LIGHT_OFF):
        return LIGHT_AS
    if key == "brick_light_effect" and value == LIGHT_BEAT_WAS:
        return LIGHT_BEAT
    return value


def lights_rows(self, page):
    """Settings > LED lights' rows: how they look, while they're on (how quick: for a breath or a blink)."""
    rows = page_rows(self, page)
    if page != LIGHT_PAGE:
        return rows
    if self.setting("brick_light") != LIGHT_ON:
        return rows[:1]
    moves = self.setting("brick_light_effect") in ("Breathe", "Blink")
    return [r for r in rows if r[0] != "brick_light_speed" or moves]


def lights_value(self, page):
    """Its row on Settings' first page: on (in which colour), off, or left as they are."""
    if page != LIGHT_PAGE:
        return page_value(self, page)
    want = self.setting("brick_light")
    return self.setting("brick_light_colour") if want == LIGHT_ON else want


def lights_rest(self):
    rest_start(self)
    lights.dark = True
    lights_show(self)                                  # (the screen's dark: they are too, but for music's beats)


def lights_wake(self):
    was = self.resting
    rest_end(self)
    if was:
        lights.dark = False
        lights_show(self)


def share_here(self):
    """What MPlayer's told for a station, so its sound can be followed: Pietato has it shared where Now playing has
    its bars (not on a handheld); here, for the lights too, while they follow the music."""
    if not lights.follow or self.bars_here():
        return plain_share(self)
    self.bars_fit = True
    try:
        return plain_share(self)
    finally:
        self.bars_fit = False


def station_catch(self):
    """The lights are to follow the music from now, and a station's playing with its sound not shared: played again
    from here with it shared (a moment's quiet), as Pietato does for its own lights (its oled_catch)."""
    try:
        p = self.proc
        plain = (lights.follow and p is not None and self.kind == "radio" and not self.paused and p.poll() is None
                 and not (PartyProc is not None and isinstance(p, PartyProc)) and self.party is None
                 and not getattr(p, "shares_sound", False) and not self.sound_share_off and mplayer_exports()
                 and 0 <= self.qi < len(self.queue))
        if plain:
            self.play(self.queue, self.qi, start=0.0, show=False)
    except Exception as ex:                            # (never Settings' end)
        print(f"lights: {ex!r}", flush=True)


def said_here(self, pos):
    """(The player's reader.) Where the song is, as its player's just said: for the lights' own reckoning too."""
    plain_said(self, pos)
    try:
        follow.said(self, pos)
    except Exception as ex:
        follow.say(f"lights: {ex!r}")


def tick_here(self):
    plain_tick(self)
    try:
        follow.narrowing = lights.follow and follow.ask(self)
    except Exception as ex:                            # (never the main loop's end)
        follow.narrowing = False
        follow.say(f"lights: {ex!r}")


def tick_limit_here(self):
    wait = limit_before(self)
    return min(wait, 0.08) if follow.narrowing else wait   # (asking where the song is: again in a moment)


def beat_here(self, t, strength, part="bass"):
    """(Party mode's player, as it plays.) A beat, heard at t (its clock): the Brick's lights', too."""
    plain_beat(self, t, strength, part)
    if part == "bass" and lights.follow:
        try:
            if self.party is not None and not self.party.get("lead"):
                t -= self.party_clock() - time.monotonic()   # (the leader's clock, as this one's)
            follow.beat(t, strength)
        except Exception as ex:
            follow.say(f"lights: {ex!r}")


def party_proc_here(self, *args, **kw):
    follow.asking = lights.follow                      # (its beats found, for the lights: asked for as a Whisplay
    try:                                               #  HAT's light asks for them)
        return plain_party_proc(self, *args, **kw)
    finally:
        follow.asking = False


def led_on_here(self):
    return follow.asking or plain_led_on(self)


if lights.zones:
    try:                                               # (what one of its spare buttons can do to them)
        from pitato.screens.buttons import EXTRA_OWN
        EXTRA_OWN += [
            ("leds", "LED lights on or off", lights_flip),
            ("led_colour", "Next LED colour",
             lambda m: lights_step(m, "brick_light_colour", [LIGHT_ACCENT] + list(LIGHT_COLOURS))),
            ("led_effect", "Next LED effect", lambda m: lights_step(m, "brick_light_effect", list(LIGHT_EFFECTS)))]
    except ImportError:
        pass                                           # (a Pietato from before them)
    at = next((i for i, row in enumerate(config.SETTINGS) if row[0] == "display"), len(config.SETTINGS) - 1) + 1
    config.SETTINGS.insert(at, (LIGHT_PAGE, "LED lights", None))
    config.SETTINGS_PAGES[LIGHT_PAGE] = list(LIGHT_ROWS)
    config.SETTINGS_DEFAULT.update(LIGHT_USUAL)
    media.Media.setting = lights_setting
    media.Media.set_setting, media.Media.settings_page_rows = lights_set, lights_rows
    media.Media.settings_page_value = lights_value
    media.Media.rest_start, media.Media.rest_end = lights_rest, lights_wake
    if BEAT_CAN:
        limit_before = media.Media.tick_limit          # (Pietato's own, or the one for Apps' terminal toys, above)
        media.Media.sound_share_args, media.Media.pos_said = share_here, said_here
        media.Media.tick, media.Media.tick_limit = tick_here, tick_limit_here
        if plain_beat is not None and plain_party_proc is not None and plain_led_on is not None:
            media.Media.music_beat, media.Media.party_proc = beat_here, party_proc_here
            media.Media.lcd_led_on = led_on_here
    if switch is not None:
        tick_before = media.Media.tick                 # (Pietato's own, or the one for the lights' beats)
        media.Media.tick = switch_tick

# a video: the Brick's CPU at its fastest while one plays. Left to itself (the card's own start-up has it go as slowly
# as how busy it looks lets it, from 408 MHz up), it stays slow all through a video: the picture's worked out on four
# threads that wait on one another, so no core ever looks busy enough to speed up for. The picture then falls further
# and further behind the sound, with half the CPU idle (mplayer says the system's too slow). So it's held at its
# fastest for as long as a player with a picture is going, and put back as it was after, and as Pietato closes. And
# while Bounce's balls move (Apps > Sequencer): short bits of work, sixty times a second, that never look busy either.
CPU_SPEED = os.environ.get("PIETATO_BRICK_CPUFREQ") or "/sys/devices/system/cpu/cpu[0-9]*/cpufreq"


class Speed:
    """The CPU's speed: held at its fastest (want("a video"), or whatever it's for: its "performance" way of choosing a
    speed, or its slowest speed put up to its fastest where it has no such way), and put back as it was
    (want(None))."""

    def __init__(self):
        self.held = False
        self.was = {}                                  # its speed's folder -> (the file changed, what it said before)
        self.said = False                              # (that it's not Pietato's to change: said the once)

    @staticmethod
    def read(path):
        try:
            with open(path) as f:
                return f.read().strip()
        except OSError:
            return ""

    @staticmethod
    def write(path, value):
        try:
            with open(path, "w") as f:
                f.write(value)
            return True
        except OSError:
            return False

    def folders(self):
        """Where its speed's set: one folder for the cores that go at one speed together (all four, on the Brick)."""
        return sorted({os.path.realpath(p) for p in glob.glob(CPU_SPEED) if os.path.isdir(p)})

    def says(self):
        """How it's going now: its way of choosing a speed, and the speed it's at, of its fastest."""
        return "; ".join("{}, at {} of {}".format(*(self.read(f"{p}/scaling_{n}") or "?" for n in
                                                    ("governor", "cur_freq", "max_freq")))
                         for p in self.folders()) or "its speed isn't to be seen here"

    def want(self, what):
        if what and not self.held:
            self.hold(what)
        elif self.held and not what:
            self.free()

    def hold(self, what):
        self.held, before = True, self.says()
        for p in self.folders():
            way, low, top = (self.read(f"{p}/scaling_{n}") for n in ("governor", "min_freq", "max_freq"))
            if "performance" in self.read(f"{p}/scaling_available_governors").split():
                if way and way != "performance" and self.write(f"{p}/scaling_governor", "performance"):
                    self.was[p] = ("scaling_governor", way)
            elif low.isdigit() and top.isdigit() and low != top and self.write(f"{p}/scaling_min_freq", top):
                self.was[p] = ("scaling_min_freq", low)
        if self.was:
            print(f"speed: the CPU at its fastest while {what} plays (it was: {before})", flush=True)
        elif not self.said:
            self.said = True
            print(f"speed: the CPU's speed is left as it is for {what} ({before})", flush=True)

    def free(self):
        for p, (name, value) in self.was.items():
            self.write(f"{p}/{name}", value)
        if self.was:
            print(f"speed: the CPU as it was again ({self.says()})", flush=True)
        self.held, self.was = False, {}


speed = Speed()
tick_before_speed = media.Media.tick


def tick_speed(self):
    tick_before_speed(self)
    try:
        p, bounce = getattr(self, "proc", None), getattr(self, "bounce_moving", None)   # (a Pietato from before that:
        video = p is not None and p.poll() is None and "fbdev2" in (getattr(p, "args", None) or ())   # none)
        speed.want("a video" if video else "Bounce" if bounce is not None and bounce() else None)
    except Exception as ex:                            # (never the main loop's end)
        print(f"speed: {ex!r}", flush=True)


media.Media.tick = tick_speed

# its own microphone (there's one in the Brick), for Home > Intercom. Its sound chip starts with the microphones'
# ways in shut, as it does with its outputs, for TrimUI's own system to open: they're opened the first time it's asked
# for. It's on one of the chip's two ways in: both are recorded, and taken together. (Pietato's bot leaves it alone: by
# itself, that listens only with a microphone that's been plugged in.)
CARDS_HERE = os.environ.get("PIETATO_BRICK_CARDS") or "/proc/asound"
MIC_SWITCH, MIC_GAIN = re.compile(r"\bMIC\d Boost Switch$"), re.compile(r"^MIC\d gain volume$", re.I)
mic_known = []


def card_control(*args):
    """What amixer says to that, of the Brick's own card ("": it wouldn't, or there's no amixer)."""
    try:
        r = subprocess.run(["amixer", "-c", SPEAKER, *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout if r.returncode == 0 else ""


def mic_open(name):
    """One of its ways in, opened if it's shut, and turned up if it's all the way down: how it was, and is, in words."""
    said = re.search(r": values=(\S+)", card_control("cget", f"name={name}"))
    was = said.group(1) if said else "not said"
    want = "on" if MIC_SWITCH.search(name) and was.startswith("off") else "75%" if was in ("0", "0,0") else ""
    return f"{name}: {was}" + (f", now {want}" if want and card_control("cset", f"name={name}", want) else
                               ", and it wouldn't change" if want else "")


def own_mic_here(self):
    """The Brick's microphone, as arecord's to ask for it. None: its card doesn't record."""
    if not mic_known:
        ins = sorted(glob.glob(f"{CARDS_HERE}/{SPEAKER}/pcm*c"))
        mic_known.append({"device": f"plughw:CARD={SPEAKER},DEV={re.sub('[^0-9]', '', os.path.basename(ins[0]))}",
                          "channels": 2} if ins else None)
        ways = [mic_open(name) for name in re.findall(r"name='([^']+)'", card_control("controls"))
                if MIC_SWITCH.search(name) or MIC_GAIN.search(name)] if ins else []
        print("microphone: " + ("the Brick's own, for the intercom. Its ways in: " + ("; ".join(ways) or
                                "none that amixer lists") if ins else "the Brick's card doesn't record"), flush=True)
    return mic_known[0]


if hasattr(media.Media, "own_mic"):                    # (not in a Pietato from before it)
    media.Media.own_mic = own_mic_here

# there's no terminal to go to (the kernel has none on the screen): going there closes Pietato, and what started it
# is back (spruce; or the Brick's own terminal)
media_init, media_leave, media_toast = media.Media.__init__, media.Media.leave, media.Media.toast


def media_start(self, *args, **kw):
    media_init(self, *args, **kw)
    self.boot_media = True
    the_media[:] = [self]
    if wifi is not None:                               # (WiFi that was turned off in Settings: off again)
        threading.Thread(target=wifi.begin, daemon=True, name="brick-wifi-off").start()
    if radio is not None:
        bt_start(self.bt, False)
    if lights.zones:
        lights_show(self)                              # (Settings > LED lights, as it was left)
        if switch is not None:
            switch.watch(self)


def media_gone(self):
    was = self.active
    media_leave(self)
    if was and not getattr(self, "closing", False):
        self.closing = True
        raise SystemExit(0)


def media_says(self, text, secs=4):
    media_toast(self, TO_LEAVE if str(text).startswith("For the terminal") else text, secs)


media.Media.__init__, media.Media.leave, media.Media.toast = media_start, media_gone, media_says

if __name__ == "__main__":
    found()
    print(f"lights: {' '.join(lights.zones) or 'none'} in {LIGHTS}" + (": Settings > LED lights" if lights.zones
                                                                       else ""), flush=True)
    print("buttons: " + ("its Home, Fn buttons and stick clicks do what Settings > Buttons says"
                         if getattr(handheld, "EXTRAS", None) else "the usual ones"), flush=True)
    print("switch: " + (f"turns the lights on and off ({switch.path}, now {switch.look()})" if switch is not None else
                        "not read here"), flush=True)
    print(f"sound players started through brick_sound.py: {' '.join(SOUND_PLAYERS) or 'none'}", flush=True)
    print("update: System > Update software puts a version in with the Brick's own setup.sh" if UPDATES else
          "update: by hand here (trimui-brick-pro/README.md says how)", flush=True)
    try:
        app.main()
    except KeyboardInterrupt:
        sys.exit(0)
    finally:
        for m in the_media:                            # (a toy still on: gone with Pietato)
            if getattr(m, "brick_term", None) is not None:
                m.brick_term.close()
        lights.back()                                  # (the lights: as they were)
        follow.quiet()                                 # (...and nothing left listening to a song)
        speed.want(None)                               # (...and the CPU's speed, if it was held)
BRICK
  cat > "$BRICK_LIB/brick_emu.py" <<'BRICKEMU'
#!/usr/bin/env python3
"""A game on a TrimUI Brick Pro: Pietato's own game process (pitato/emulator.py), with every pixel it writes to the
screen made solid (its display takes a pixel's fourth byte for how see-through it is, and a game's are see-through:
a black screen), and what its sound's player says kept in pietato.log. brick.py, beside this, starts games through
it. (setup.sh put this here.)"""
import os
import subprocess
import sys

sys.path.insert(0, os.environ.get("PITATO_SHARE", "/usr/local/share/pitato"))

import numpy as np  # noqa: E402
from pitato import emulator  # noqa: E402

SOLID = np.uint32(0xFF000000)
SOON = 0.3                   # seconds: aplay gone sooner than this didn't take what it was asked for


class SolidOs:
    """os, as the game's process uses it, but for a picture's rows on their way to the screen: solid first."""

    def __getattr__(self, name):
        return getattr(os, name)

    @staticmethod
    def pwrite(fd, data, at):
        if isinstance(data, np.ndarray) and data.dtype.itemsize == 4:
            data |= SOLID                              # (in place: the rows are the game's own, written again later)
        return os.pwrite(fd, data, at)


class Players:
    """subprocess, as the game's process uses it, but for aplay (its sound's player): what aplay says goes where
    the game's own words go (pietato.log), not nowhere; and once aplay has turned down the buffer it's asked for
    (plain), it's started without it: the buffer it picks itself."""
    plain = False
    last = None                                        # (aplay, as it was last started)

    def __getattr__(self, name):
        return getattr(subprocess, name)

    def Popen(self, cmd, *args, **kw):
        cmd = list(cmd)
        if not (cmd and cmd[0] == "aplay"):
            return subprocess.Popen(cmd, *args, **kw)
        kw["stderr"] = None
        if self.plain:
            cmd = [c for c in cmd if not c.startswith(("--buffer-time=", "--period-time="))]
        self.last = subprocess.Popen(cmd, *args, **kw)
        return self.last


class Sound(emulator.Sound):
    """The game's sound: as Pietato has it, but started again plainly if aplay goes at once (a card that won't
    take the little buffer a game asks for, so it keeps in step: sound a touch later is better than none)."""
    tried = False

    def start(self):
        players = emulator.subprocess
        before = players.last
        super().start()
        p = players.last
        if p is None or p is before or Sound.tried:    # (no aplay started just now; or it's been seen to already)
            return
        Sound.tried = True
        try:
            p.wait(timeout=SOON)
        except subprocess.TimeoutExpired:
            return                                     # (still there: it's playing)
        print(f"game: aplay went at once ({p.returncode}): again, with the buffer it picks itself", file=sys.stderr,
              flush=True)
        self.p = None
        players.plain = True
        super().start()


emulator.os = SolidOs()
emulator.subprocess = Players()
emulator.Sound = Sound

if __name__ == "__main__":
    sys.exit(emulator.main())
BRICKEMU
  chmod 755 "$BRICK_LIB/brick_emu.py"
  cat > "$BRICK_LIB/brick_term.py" <<'BRICK_TERM'
"""A terminal of Pietato's own, for a screen with no Linux console on it (a TrimUI Brick Pro's): Apps' cmatrix,
hollywood, nyancat, cacafire and htop run on a pty, what they write is taken in by pyte (a terminal's screen, kept in
memory), and that's drawn on the screen as the console would have drawn it: its 16 colours, bold as bright, 80 columns
or a few more. (setup.sh put this here, for brick.py beside it.)"""
import fcntl
import os
import pty
import re
import select
import struct
import subprocess
import termios
import threading
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pyte
from pyte import charsets, modes

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
COLUMNS = 80                 # at least this many across, in letters as big as that allows
FRAME = 0.06                 # seconds between pictures, at least (what's written meanwhile: all in the next)
READ = 4096                  # bytes taken in at a time (the screen's drawn between them)
MOST_TILES = 8192            # letters in their colours kept drawn, at most (then: afresh)
# the Linux console's colours: the 8, then each one bright (bold letters; a blinking background)
BASIC = {"black": (0, 0, 0), "red": (170, 0, 0), "green": (0, 170, 0), "brown": (170, 85, 0), "blue": (0, 0, 170),
         "magenta": (170, 0, 170), "cyan": (0, 170, 170), "white": (170, 170, 170)}
BRIGHT = {"black": (85, 85, 85), "red": (255, 85, 85), "green": (85, 255, 85), "brown": (255, 255, 85),
          "blue": (85, 85, 255), "magenta": (255, 85, 255), "cyan": (85, 255, 255), "white": (255, 255, 255)}
INK, PAPER = "white", "black"                    # letters and what's behind them, when nothing's said
LINES = {"⎺": 1, "⎻": 3, "⎼": 7, "⎽": 9}   # a graph's lines, which the font hasn't: tenths down
ESC, SHIFTS = "\x1b", "\x0e\x0f"
QUICK = "\n\r\x08\t\x07\x0b\x0c"                 # (controls done straight away, as pyte's own parser would)


class Screen(pyte.Screen):
    """pyte's screen, with the console's bright backgrounds (a blinking one, as nyancat and cacafire ask for bright
    there, is kept as its colour's bright one: "+red"), and its two busiest parts made quick: plain letters are put
    in by the row, and a change of colours that's been worked out before isn't again."""

    blinking = False

    def __init__(self, columns, lines):
        self.renditions, self.letters = {}, {}
        super().__init__(columns, lines)

    def reset(self):
        self.blinking = False
        super().reset()

    def select_graphic_rendition(self, *attrs, **kw):
        if kw.get("private"):                          # (CSI ? ... m isn't colours)
            return
        key = (self.cursor.attrs, self.blinking, attrs, modes.DECSCNM in self.mode)   # (the whole screen reversed:
        got = self.renditions.get(key)                                                #  "no colours" is reversed too)
        if got is not None:
            self.cursor.attrs, self.blinking = got
            return
        super().select_graphic_rendition(*attrs)
        i, attrs = 0, attrs or (0,)
        while i < len(attrs):
            a = attrs[i]
            if a in (38, 48):                          # (a colour by number: its numbers aren't attributes)
                i += 4 if i + 1 < len(attrs) and attrs[i + 1] == 2 else 2
            elif a == 5:
                self.blinking = True
            elif a in (0, 25):
                self.blinking = False
            i += 1
        bg = self.cursor.attrs.bg.lstrip("+")
        want = "+" + bg if self.blinking and bg in BASIC else bg
        if want != self.cursor.attrs.bg:
            self.cursor.attrs = self.cursor.attrs._replace(bg=want)
        if len(self.renditions) > 20000:
            self.renditions.clear()
        self.renditions[key] = (self.cursor.attrs, self.blinking)

    def draw(self, data):
        cursor = self.cursor
        x = cursor.x
        if not (x + len(data) <= self.columns and data.isascii() and data.isprintable() and not self.charset
                and self.g0_charset is charsets.LAT1_MAP and modes.IRM not in self.mode):
            return super().draw(data)                  # (anything but plain letters that fit on the row: pyte's way)
        attrs = cursor.attrs
        made = self.letters.get(attrs)
        if made is None:
            if len(self.letters) > 4096:
                self.letters.clear()
            made = self.letters[attrs] = {}
        line = self.buffer[cursor.y]
        for ch in data:
            c = made.get(ch)
            if c is None:
                c = made[ch] = attrs._replace(data=ch)
            line[x] = c
            x += 1
        cursor.x = x
        self.dirty.add(cursor.y)


class Stream(pyte.ByteStream):
    """pyte's stream, with what's written most (letters, a change of colours, the cursor to a place) read a whole
    piece at a time, and handed to the screen just as pyte's own parser would. Anything else goes to that parser,
    a character at a time, as ever."""

    def attach(self, screen):
        super().attach(screen)
        self.quick = {ch: getattr(screen, name) for ch, name in self.basic.items() if ch in QUICK}
        self.finals = {ch: getattr(screen, name) for ch, name in self.csi.items() if hasattr(screen, name)}
        self.sequence = re.compile(r"\x1b\[([0-9;]*)([" + re.escape("".join(sorted(self.finals))) + "])").match
        self.said = set()

    def new_parser(self):
        self._parser = self._parser_fsm()              # (an older pyte's is no use after an error)
        self._taking_plain_text = next(self._parser)

    def feed(self, data):
        if self.use_utf8:
            data = self.utf8_decoder.decode(data)
        else:
            data = "".join(map(chr, data))
        text, sequence, quick, finals = self._text_pattern.match, self.sequence, self.quick, self.finals
        draw = self.listener.draw
        plain = self._taking_plain_text
        at, n = 0, len(data)
        while at < n:
            try:
                if not plain:                          # (in the middle of something: pyte's parser has it)
                    at += 1
                    plain = self._parser.send(data[at - 1])
                    continue
                m = text(data, at)
                if m:
                    at = m.end()
                    draw(m.group())
                    continue
                ch = data[at]
                if ch == ESC:
                    m = sequence(data, at)
                    if m:
                        at = m.end()
                        finals[m.group(2)](*[min(int(p or 0), 9999) for p in m.group(1).split(";")])
                        continue
                elif ch in quick:
                    at += 1
                    quick[ch]()
                    continue
                elif ch in SHIFTS and self.use_utf8:   # (left alone in UTF-8, as pyte does)
                    at += 1
                    continue
                plain = False
            except Exception as ex:                    # (something pyte can't take: said once, and on with the rest)
                if isinstance(ex, StopIteration) or not plain:
                    self.new_parser()
                    plain = True
                if repr(ex) not in self.said and len(self.said) < 20:
                    self.said.add(repr(ex))
                    print(f"terminal: {ex!r}", flush=True)
        self._taking_plain_text = plain


def colour(name, bright):
    if name in BASIC:
        return (BRIGHT if bright else BASIC)[name]
    if len(name) == 6:
        try:
            return int(name[0:2], 16), int(name[2:4], 16), int(name[4:6], 16)
        except ValueError:
            pass
    return None


def colours(c):
    """A cell as pyte has it: its letter's colour and the colour behind it, as the console has them (bold: a bright
    letter; reversed: the two swapped, the brightness staying where it was)."""
    fg, bg, light = c.fg, c.bg.lstrip("+"), c.bg.startswith("+")
    fg, bg = (fg if fg != "default" else INK), (bg if bg != "default" else PAPER)
    if c.reverse:
        fg, bg = bg, fg
    return colour(fg, c.bold) or BASIC[INK], colour(bg, light) or BASIC[PAPER]


class Term:
    """A program on a terminal that fills a screen width x height pixels big: start() it, type() its keys, draw()
    what it shows now, close() when it's over. pack: an RGB picture as the screen's own bytes (the Framebuffer's);
    bits: the screen's, a pixel."""

    def __init__(self, width, height, pack, bits=32, columns=COLUMNS, font=FONT):
        self.w, self.h, self.pack = int(width), int(height), pack
        self.kind = "<u2" if bits == 16 else "<u4"
        basic = getattr(getattr(ImageFont, "Layout", None), "BASIC", None)
        basic = getattr(ImageFont, "LAYOUT_BASIC", 0) if basic is None else basic
        for size in range(48, 7, -1):                  # the biggest letters that leave that many columns
            self.font = ImageFont.truetype(font, size, layout_engine=basic)
            self.cw = max(1, round(self.font.getlength("M")))
            if self.w // self.cw >= columns:
                break
        up, down = self.font.getmetrics()
        self.ch = up + down
        self.cols, self.rows = max(1, self.w // self.cw), max(1, self.h // self.ch)
        self.ox, self.oy = (self.w - self.cols * self.cw) // 2, (self.h - self.rows * self.ch) // 2
        self.screen = Screen(self.cols, self.rows)
        self.screen.write_process_input = self.type    # (what a program asks the terminal: answered)
        self.stream = Stream(self.screen)
        self.lock = threading.Lock()                   # (pyte's screen: read into, and drawn from)
        self.typing = threading.Lock()                 # (the terminal's file: typed into, and closed)
        self.none = self.mask("\U0010ffff")            # (how the font draws a letter it hasn't)
        self.shapes = {}                               # each letter's shape (None: nothing to draw)
        self.inks = {}                                 # a colour, as the screen has it
        self.tiles = np.zeros((256, self.ch, self.cw), dtype=self.kind)   # letters in their colours, drawn
        self.tile_of = {}
        self.changed = self.all = self.first = True    # (all: every row drawn again, as the first time)
        self.cursor = None                             # (where the cursor was drawn)
        self.drawn_at = 0.0
        self.master = self.proc = self.reader = None
        self.closed = False

    # -- the program ---------------------------------------------------------------------------------------------
    def start(self, argv, env=None, before=None):
        """argv on the terminal (a pty, its own: Ctrl+C there is its own, and it goes when the terminal does)."""
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack("HHHH", self.rows, self.cols, self.cols * self.cw, self.rows * self.ch))

        def own_terminal():
            try:
                fcntl.ioctl(0, termios.TIOCSCTTY, 0)
            except OSError:
                pass
            if before is not None:
                before()
        env = dict(os.environ if env is None else env)
        env.update(TERM="linux", COLUMNS=str(self.cols), LINES=str(self.rows), LANG="C.UTF-8", LC_ALL="C.UTF-8",
                   NCURSES_NO_UTF8_ACS="1")
        try:
            self.proc = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave, close_fds=True, env=env,
                                         start_new_session=True, preexec_fn=own_terminal)
        except OSError:
            os.close(master)
            raise
        finally:
            os.close(slave)
        self.master = master
        self.reader = threading.Thread(target=self.read_loop, args=(master,), daemon=True, name="brick-term")
        self.reader.start()
        return self.proc

    def read_loop(self, master):
        """(Its own thread.) What the program writes, taken in as it comes, till the terminal's closed or the program
        has gone; then the terminal's file is closed, here and nowhere else."""
        try:
            while not self.closed:
                if not select.select([master], [], [], 0.25)[0]:
                    continue
                try:
                    data = os.read(master, READ)
                except OSError:                        # (it's gone, and everything else that had the terminal)
                    return
                if not data:
                    return
                with self.lock:
                    self.stream.feed(data)
                    self.changed = True
        finally:
            with self.typing:
                self.master = None
                os.close(master)

    def type(self, keys):
        """Keys typed into it."""
        with self.typing:
            if self.master is None or self.closed:
                return
            try:
                os.write(self.master, keys.encode() if isinstance(keys, str) else keys)
            except OSError:
                pass

    def close(self):
        """The terminal's over: nothing more is read from it or drawn (anything still on it is hung up on)."""
        self.closed = True

    # -- its picture ---------------------------------------------------------------------------------------------
    def mask(self, ch):
        try:
            m = self.font.getmask(ch)
            return m.size, bytes(m)
        except (OSError, ValueError, TypeError):
            return None

    def shape(self, ch, under):
        """A letter's shape, a cell big: how much of the letter's colour each pixel has (None: none anywhere)."""
        key = (ch, under)
        if key in self.shapes:
            return self.shapes[key]
        img = Image.new("L", (self.cw, self.ch), 0)
        d = ImageDraw.Draw(img)
        if ch in LINES:
            y = min(self.ch - 1, self.ch * LINES[ch] // 10)
            d.rectangle((0, y, self.cw, y + max(1, self.ch // 16) - 1), fill=255)
        elif ch.strip() and self.mask(ch) != self.none:
            d.text((0, 0), ch, font=self.font, fill=255)
        if under:
            d.rectangle((0, self.ch - 2, self.cw, self.ch - 2), fill=255)
        got = self.shapes[key] = np.asarray(img, dtype=np.uint16) if img.getbbox() else None
        return got

    def ink(self, rgb):
        got = self.inks.get(rgb)
        if got is None:
            got = self.inks[rgb] = np.frombuffer(self.pack(Image.new("RGB", (1, 1), rgb)), dtype=self.kind)[0]
        return got

    def tile(self, c, cursor=False):
        """A cell as pyte has it, drawn: which of the tiles it is (cursor: with the cursor on it, a block)."""
        key = (c, True) if cursor else c
        n = self.tile_of.get(key)
        if n is not None:
            return n
        ink, paper = colours(c)
        if cursor:                                     # (a block of the letters' usual colour, the letter dark on it)
            ink, paper = paper, BASIC[INK]
        shape = self.shape(c.data[:1] or " ", bool(c.underscore))
        n = self.tile_of[key] = len(self.tile_of)
        if n >= len(self.tiles):
            self.tiles = np.concatenate([self.tiles, np.zeros_like(self.tiles)])
        if shape is None:
            self.tiles[n] = self.ink(paper)
        else:
            a, b = np.array(ink, dtype=np.uint16), np.array(paper, dtype=np.uint16)
            rgb = (b * (255 - shape[..., None]) + a * shape[..., None] + 127) // 255
            img = Image.frombuffer("RGB", (self.cw, self.ch), rgb.astype(np.uint8).tobytes(), "raw", "RGB", 0, 1)
            self.tiles[n] = np.frombuffer(self.pack(img), dtype=self.kind).reshape(self.ch, self.cw)
        return n

    def draw(self, put, now=None):
        """What it shows now, onto the screen: put(bytes, x, y, w, h) writes a block of the screen's own pixels (the
        Framebuffer's put). Just the rows that changed; nothing if none has, or the last time was less than FRAME
        ago. True: something was drawn."""
        now = time.monotonic() if now is None else now
        if not self.changed or now - self.drawn_at < FRAME:
            return False
        if len(self.tile_of) > MOST_TILES:             # (colours and letters without end: begun again)
            self.tile_of.clear()
            self.all = True
        cols, tile, was = self.cols, self.tile, self.cursor
        with self.lock:
            self.changed = False
            s = self.screen
            at = (s.cursor.y, s.cursor.x)
            cur = at if not s.cursor.hidden and 0 <= at[0] < self.rows and 0 <= at[1] < cols else None
            rows = set(range(self.rows)) if self.all else {y for y in s.dirty if 0 <= y < self.rows}
            s.dirty.clear()
            if cur != was:
                rows.update(p[0] for p in (cur, was) if p is not None)
            taken = []
            for y in sorted(rows):
                line = s.buffer[y]
                ids = [tile(line[x]) for x in range(cols)]
                if cur is not None and cur[0] == y:
                    ids[cur[1]] = tile(line[cur[1]], True)
                taken.append((y, ids))
        if self.first:                                 # the first time: black to the edges
            put(self.pack(Image.new("RGB", (self.w, self.h))), 0, 0, self.w, self.h)
        self.all = self.first = False
        self.cursor, self.drawn_at = cur, now
        ch, wide, i = self.ch, cols * self.cw, 0
        while i < len(taken):                          # rows one under another: put on together
            j = i + 1
            while j < len(taken) and taken[j][0] == taken[j - 1][0] + 1:
                j += 1
            ids = np.array([t[1] for t in taken[i:j]], dtype=np.intp)
            block = self.tiles[ids].transpose(0, 2, 1, 3).reshape((j - i) * ch, wide)
            put(block.tobytes(), self.ox, self.oy + taken[i][0] * ch, wide, (j - i) * ch)
            i = j
        return bool(taken)
BRICK_TERM
  cat > "$BRICK_LIB/brick_sound.py" <<'BRICKPLAY'
#!/usr/bin/env python3
"""Pietato's sound player on a TrimUI Brick Pro: the one Apps' Sequencer, Bounce and Soundboard play through
(pitato/soundplay.py). It's Pietato's own, as it is, but for how the sound card's asked. Pietato asks aplay for a short
buffer (32 ms), so a sound's heard as its button's pressed. A card that turns that down ("Unable to install hw params":
aplay goes at once) would be no sound at all: Pietato's player tries the same again. Here the next longer of its
buffers is asked for instead (64 ms, then 120 ms), and after those the one aplay picks itself. And Pietato's told the
buffer the card's really run with (the kernel says), so what it draws stays in step with what's heard. A card that's in
use is left as Pietato has it: said, and tried again. brick.py, beside this, starts Pietato's player through this.
(setup.sh put it here.)"""
import glob
import importlib.util
import os
import re
import subprocess
import sys

SHARE = os.environ.get("PITATO_SHARE", "/usr/local/share/pitato")
SOON = 1.0                   # seconds: aplay gone sooner than this never played: it turned down what it was asked
PLAIN_MS = 500               # the buffer aplay picks itself, when the kernel won't say: half a second at most
CARD_RUNS = os.environ.get("PIETATO_BRICK_CARD") or "/proc/asound/card*/pcm*p/sub*/hw_params"   # how the card's run


def beside(name):
    """Pietato's player, loaded as Pietato loads it itself (run with -I, it isn't in a package)."""
    spec = importlib.util.spec_from_file_location("pitato_" + name, os.path.join(SHARE, "pitato", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def note(words):
    """In Pietato's log (what this says goes where Pietato's own words go)."""
    print(f"soundboard: {words}", file=sys.stderr, flush=True)


class Sub:
    """subprocess, as Pietato's player uses it, but for aplay once the card's turned down every buffer the player
    asks for (plain): started without one, and aplay picks."""
    plain = False

    def __getattr__(self, name):
        return getattr(subprocess, name)

    def Popen(self, cmd, *args, **kw):
        if Sub.plain and cmd and cmd[0] == "aplay":
            cmd = [c for c in cmd if not c.startswith(("--buffer-time=", "--period-time="))]
        return subprocess.Popen(cmd, *args, **kw)


def card_ms():
    """The sound card's buffer as it's run now, in ms (the kernel says); None while it can't be told."""
    for path in sorted(glob.glob(CARD_RUNS)):
        try:
            with open(path) as f:
                said = dict(re.findall(r"^(\w+): (\S+)", f.read(), re.M))
            return int(said["buffer_size"]) * 1000 // int(said["rate"])
        except (OSError, KeyError, ValueError, ZeroDivisionError):
            continue
    return None


def early_words(out):
    """All aplay has said since it started, kept (Pietato's player keeps just its last line), and left where the
    player's own looks find it too."""
    try:
        data = os.read(out.err, 65536)
    except (BlockingIOError, OSError):
        data = b""
    out.brick_said = getattr(out, "brick_said", b"") + data
    out.left += data
    return out.brick_said.decode("utf-8", "replace")


TURNED_DOWN = ("params", "available", "configuration", "period")   # aplay's words for a card that won't be run so


def turned_down(text):
    """Why the card wouldn't be run as asked, in aplay's words; None if that's not why aplay went (the card's in
    use, or there's none, or it didn't say: a longer buffer wouldn't help)."""
    if "busy" in text.lower():
        return None
    for line in text.splitlines():
        if any(word in line.lower() for word in TURNED_DOWN):
            return line.strip().rstrip(":")[:120]
    return None


def brick_player(SP, base):
    class Player(base):
        def watch(self, now, spoke=False):
            out = self.out
            if out is None or Sub.plain or now - out.started >= SOON:
                return super().watch(now, spoke)
            text = early_words(out)
            alive = out.alive()                        # (looked at once: aplay may go between two looks)
            why = None if alive else turned_down(text)
            if why is None:
                out.alive = lambda: alive              # (...so Pietato's player goes by this look as well)
                try:
                    return super().watch(now, spoke)
                finally:
                    out.__dict__.pop("alive", None)
            asked = SP.BUFFERS[min(out.level, len(SP.BUFFERS) - 1)][0] // 1000
            if self.level + 1 < len(SP.BUFFERS):
                self.level += 1
                note(f"the sound card won't give a {asked} ms buffer ({why}): "
                     f"{SP.BUFFERS[self.level][0] // 1000} ms asked for")
            else:
                Sub.plain = True
                note(f"the sound card won't give a {asked} ms buffer ({why}): the one aplay picks, then")
            self.close()
            self.open(now, force=True)

        def sound(self, ok, why=""):
            out = self.out
            if ok and out is not None and isinstance(why, tuple) and len(why) == 2:
                ms = getattr(out, "brick_ms", None)
                if ms is None:
                    ms = out.brick_ms = card_ms()      # (asked once it's playing: the same from then on)
                if ms is None and Sub.plain:
                    ms = PLAIN_MS
                if ms:
                    why = (max(1, min(ms, 999)), why[1])   # (Pietato goes by it under a second)
            super().sound(ok, why)
    return Player


def main():
    SP = beside("soundplay")
    try:
        if not (hasattr(SP, "BUFFERS") and hasattr(SP.Out, "alive") and hasattr(SP.Player, "watch")
                and hasattr(SP.Player, "sound") and hasattr(SP.Player, "open")):
            raise AttributeError("its player's another kind")
        SP.subprocess = Sub()
        SP.Player = brick_player(SP, SP.Player)
    except AttributeError as ex:                       # (a Pietato whose player isn't this kind: as it is)
        note(f"its player as it is ({ex})")
    return SP.main()


if __name__ == "__main__":
    sys.exit(main())
BRICKPLAY
  chmod 755 "$BRICK_LIB/brick_sound.py"
  rm -f "$BRICK_LIB/brick_band.py"                    # (its other name, in an earlier Pietato)
  cat > "$BRICK_LIB/brick_wifi.py" <<'BRICKWIFI'
"""A TrimUI Brick Pro's WiFi, for Pietato's own WiFi page (Settings > WiFi; the web page's), on a Brick whose own
system is Debian from an SD card (setup.sh put this here, beside brick.py, which hands Pietato's questions on to it).

Everywhere else Pietato asks NetworkManager (nmcli). This card has none: its own start-up runs TrimUI's wpa_supplicant
(/opt/brick/net), with the networks to join read from wifi.txt on the card's BRICK drive, and BusyBox's udhcpc for an
address. So here Pietato's questions are answered that way, and nm (below) takes them as nmcli would, in nmcli's own
words, and answers in them:
  - the networks around: asked of wpa_supplicant, through its control socket (a scan, then what it found)
  - joining one, by picking it or by its name (one that hides its name too: every network's asked for by name, as the
    card itself has them asked for): added to the running wpa_supplicant and tried. Joined, and given an address: it's
    kept in wifi.txt, as the card reads it, so the Brick joins it by itself from then on. Not joined (a wrong
    password, not in range): nothing's kept, and the network it was on is joined again
  - forgetting one: out of wifi.txt, and out of the running wpa_supplicant
  - WiFi off and on: wpa_supplicant and udhcpc stopped and the radio down; started again as the card starts them.
    Which, is Pietato's to keep (the card starts WiFi each time it's turned on: brick.py turns it off again)
  - a hotspot of its own: not here (this WiFi's set-up has nothing to hand out addresses with)
wpa_supplicant not running (a card with nothing in its wifi.txt yet: the card starts none) is started, as the card
would have. Passwords go to it as the keys made from them, never as typed, and are in nothing this says."""
import errno
import fcntl
import hashlib
import os
import re
import select
import signal
import socket
import struct
import subprocess
import threading
import time

NAME_KEYS = ("name", "ssid", "network")            # wifi.txt's words for a network's name, and its password: as the
PASS_KEYS = ("password", "pass", "psk", "key")     # card's own reader has them (/opt/brick/wifi.py)
EXAMPLE = "YOUR WIFI NAME"                         # ...the name in the file as the card comes: not a network
NAME_MOST = 32                                     # bytes: a WiFi's name, at most
PASS_LEAST, PASS_MOST = 8, 63                      # a password's, at least and at most (or a key: 64 of 0-9, a-f)
SCAN_SECS = 10.0                                   # a scan: waited for this long, at most
JOIN_SECS = 28.0                                   # joining: this long for the network to take it...
ADDRESS_SECS = 22.0                                # ...and this long for its address after
START_SECS = 8.0                                   # wpa_supplicant, started: this long to answer
ABSENT_SCANS = 2                                   # looks that didn't find the network before it's "not in range"
SEEN_MOST = 250                                    # networks listed, at most
TYPE = "802-11-wireless"                           # NetworkManager's word for a WiFi network it keeps
WRONG = "Secrets were required, but not provided"  # ...and its words for what goes wrong, which Pietato knows
ABSENT = "No network with SSID '{}' found"
SLOW = "Timeout: it didn't join in time"
OFF = "WiFi is off"
NO_HOTSPOT = "the Brick can't make a hotspot"
SIOCGIFADDR, SIOCGIFFLAGS, IFF_UP = 0x8915, 0x8913, 1


class WifiError(Exception):
    """Something that can't be done, in words for Pietato's screen."""


# ---- wifi.txt, as the card reads it ----------------------------------------------------------------------------------
def decoded(raw):
    """wifi.txt's bytes as text: as the card's own reader takes them (a PC's Notepad may have saved it as UTF-16)."""
    return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")


def entries(text):
    """The networks in wifi.txt, as the card's reader finds them: [{"name", "password", "lines": the lines that are
    its (the name's first)}], the file's example among them."""
    out = []
    for i, line in enumerate(text.splitlines()):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (x.strip() for x in line.split("=", 1))
        key = key.lower()
        if key in NAME_KEYS:
            out.append({"name": value, "password": "", "lines": [i]})
        elif key in PASS_KEYS and out:
            out[-1]["password"] = value
            out[-1]["lines"].append(i)
    return out


def password_ok(password):
    """A password a WiFi takes, and the card's reader with it: none (an open network), 8 to 63 letters, or a key."""
    n = len(password.encode())
    return not password or PASS_LEAST <= n <= PASS_MOST or bool(re.fullmatch(r"[0-9A-Fa-f]{64}", password))


def card_takes(entry):
    """The card can start WiFi with this one in wifi.txt. (Its reader stops at a password that's too short or too
    long, and wpa_supplicant at a name that's too long: either way no WiFi's started at all.)"""
    return (len(entry["name"].encode()) <= NAME_MOST
            and (not entry["password"] or PASS_LEAST <= len(entry["password"].encode()) <= 64))


def why_not(name, password):
    """Why a network can't be joined and kept ("": it can): wifi.txt holds a name and a password as a line each, with
    no spaces at their ends."""
    if not name:
        return "A network needs a name"
    if len(name.encode()) > NAME_MOST:
        return "A WiFi's name is 32 letters at most"
    if name != name.strip() or any(ord(ch) < 32 for ch in name) or name == EXAMPLE:
        return "wifi.txt can't keep a name like that"
    if not password_ok(password):
        return "A WiFi password is 8 to 63 letters"
    if password != password.strip() or any(ord(ch) < 32 for ch in password):
        return "wifi.txt can't keep a password like that"
    return ""


def key_of(name, password):
    """The key a network's password makes (WPA's: the password stirred with the name, 4,096 times), as 64 letters;
    a key itself: as it is."""
    if re.fullmatch(r"[0-9A-Fa-f]{64}", password):
        return password.lower()
    return hashlib.pbkdf2_hmac("sha1", password.encode(), name.encode(), 4096, 32).hex()


def changed(text, name, password=None):
    """wifi.txt's text with a network kept (its password: "" for an open one) or, password None, forgotten. Every
    other line is left as it is, in its place: a kept network's lines are changed where they are (the file's example,
    if it's still there, is the first one's place; else the end), and one the card's reader would stop at is turned
    into a comment, so the card starts WiFi next time. (the new text, the network was in it before)"""
    nl = "\r\n" if "\r\n" in text or not text.strip() else "\n"
    lines = text.splitlines()
    found = entries(text)
    mine = [x for x in found if x["name"] == name]
    drop, put = set(), None
    for x in mine:                                 # (every place it's in: one's enough)
        drop.update(x["lines"])
    if password is not None:
        pair = [f"name={name}"] + ([f"password={password}"] if password else [])
        spot = mine[0] if mine else next((x for x in found if x["name"] == EXAMPLE), None)
        if spot is not None:
            drop.update(spot["lines"])
            put = spot["lines"][0]
    out = []
    for i, line in enumerate(lines):
        if i == put:
            out += pair
        if i in drop:
            continue
        bad = next((x for x in found if i in x["lines"] and x["name"] != name and not card_takes(x)), None)
        out.append("# " + line if bad is not None else line)
    if password is not None and put is None:
        out += pair
    return nl.join(out) + (nl if out else ""), bool(mine)


# ---- wpa_supplicant's words ------------------------------------------------------------------------------------------
def plain(text):
    """A name as wpa_supplicant writes it (what isn't a plain letter as \\x.., \\" and the like): its bytes."""
    out, i, n = bytearray(), 0, len(text)
    short = {"n": 10, "r": 13, "t": 9, "e": 27, "\\": 92, '"': 34}
    while i < n:
        ch = text[i]
        if ch != "\\" or i + 1 >= n:
            out += ch.encode("utf-8", "surrogateescape")
            i += 1
            continue
        nxt = text[i + 1]
        m = re.match(r"x([0-9A-Fa-f]{1,2})", text[i + 1:i + 4])
        if m:
            out.append(int(m.group(1), 16))
            i += 1 + len(m.group(0))
        elif nxt in short:
            out.append(short[nxt])
            i += 2
        else:
            out += b"\\"
            i += 1
    return bytes(out)


def shown(raw):
    """A network's name for Pietato's list, or None: one wifi.txt couldn't keep (not text, or spaces at its ends)."""
    try:
        name = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return name if name and not why_not(name, "") else None


def strength(level):
    """How strong, 0 to 100 as NetworkManager has it, from wpa_supplicant's figure (dBm; some drivers: 0 to 100)."""
    try:
        level = int(level)
    except ValueError:
        return 0
    return max(0, min(100, level)) if level >= 0 else max(1, min(100, 2 * (level + 100)))


def locked(flags):
    """What a network's protected with, in NetworkManager's words ("": it's open)."""
    f = flags.upper()
    words = [w for w, tag in (("WPA3", "SAE"), ("WPA2", "WPA2"), ("WPA2", "RSN"), ("WPA1", "[WPA-"), ("WEP", "WEP"))
             if tag in f]
    words = list(dict.fromkeys(words))
    if "EAP" in f:
        words.append("802.1X")
    return " ".join(words)


def cant(flags, password):
    """Why a network that's been seen can't be joined with what's given ("": it can be tried): by what it says it's
    protected with."""
    f = flags.upper()
    if "EAP" in f and "PSK" not in f and "SAE" not in f:
        return "It asks for a sign-in name as well as a password: not on the Brick"
    if "SAE" in f and "PSK" not in f:
        return "It's WPA3 only, which the Brick's WiFi can't join"
    if "WEP" in f and "WPA" not in f and "RSN" not in f:
        return "It's WEP, an old kind of WiFi the Brick doesn't join"
    if locked(flags) and not password:
        return WRONG                                   # (it wants a password, and there's none)
    return ""


def terse(values):
    """A line as nmcli -t writes it: its fields with ':' between, a ':' or a '\\' inside one after a '\\'."""
    return ":".join(str(v).replace("\\", "\\\\").replace(":", "\\:") for v in values)


class Ctrl:
    """wpa_supplicant's control socket, as its own wpa_cli talks to it: a question a time, each answered."""
    count = 0
    counting = threading.Lock()

    def __init__(self, path, tmp="/tmp", wait=3.0):
        with Ctrl.counting:
            Ctrl.count += 1
            n = Ctrl.count
        self.wait, self.mine = wait, os.path.join(tmp, f"pietato-wpa-{os.getpid()}-{n}")
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            try:
                os.unlink(self.mine)
            except OSError:
                pass
            self.s.bind(self.mine)
            self.s.connect(path)
        except OSError:
            self.close()
            raise

    def ask(self, words, wait=None):
        """A question's answer, without its last line's end. OSError: it didn't answer (not running; busy)."""
        self.s.settimeout(0)
        try:                                           # (an answer that came too late for its question: not this
            while True:                                #  one's)
                self.s.recv(65536)
        except OSError:
            pass
        self.s.settimeout(self.wait if wait is None else wait)
        self.s.send(words.encode())
        while True:
            got = self.s.recv(65536)
            if not got.startswith(b"<"):               # (not news, which comes on its own to one that's attached)
                return got.decode("utf-8", "surrogateescape").rstrip("\n")

    def ok(self, words):
        return self.ask(words) == "OK"

    def news(self, wait):
        """What it's said since, to one that's attached (ATTACH): each line without its <3>. Waits up to wait
        seconds for the first."""
        out, end = [], time.monotonic() + wait
        while True:
            left = end - time.monotonic()
            ready = select.select([self.s], [], [], max(0.0, left) if not out else 0)[0]
            if not ready:
                return out
            self.s.settimeout(0)
            try:
                got = self.s.recv(65536)
            except OSError:
                return out
            out.append(re.sub(r"^<\d+>", "", got.decode("utf-8", "replace")).strip())

    def close(self):
        try:
            self.s.close()
        finally:
            try:
                os.unlink(self.mine)
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class Card:
    """Where the card keeps what Pietato needs of it (each: as its own start-up, /opt/brick/net, has it)."""

    def __init__(self, home="/opt/brick", txt="/boot/card/wifi.txt", run="/run", tmp="/tmp", net="/sys/class/net"):
        self.home, self.txt, self.run, self.tmp, self.net = home, txt, run, tmp, net
        self.wpa, self.libs = home + "/trimui/wpa_supplicant", home + "/trimui"    # (TrimUI's own, made with its
        self.iw = home + "/trimui/iw"                                              #  driver, and what they load)
        self.busybox, self.lease = home + "/bin/busybox", home + "/udhcpc.sh"
        self.sockets, self.conf, self.log = run + "/wpa", run + "/wpa.conf", run + "/wpa.log"

    def here(self):
        """This is such a card: its wpa_supplicant, its BusyBox and what it does with an address are all there."""
        return (os.access(self.wpa, os.X_OK) and os.access(self.busybox, os.X_OK) and os.path.isfile(self.lease))

    def device(self):
        """Its WiFi's name: the one the card's wpa_supplicant is running for; else wlan0, which is the one the
        card's own start-up starts it for; else the first there is."""
        try:
            devs = sorted(d for d in os.listdir(self.net) if os.path.exists(f"{self.net}/{d}/phy80211"))
        except OSError:
            devs = []
        for d in devs:
            if os.path.exists(f"{self.sockets}/{d}"):
                return d
        return "wlan0" if "wlan0" in devs or not devs else devs[0]


class Wifi:
    def __init__(self, card=None, dev=None, kept=None, say=None):
        self.card = card or Card()
        self.dev = dev or self.card.device()
        self.kept = kept or [lambda: True, lambda on: None]   # WiFi's to be on: asked, and told (brick.py's: a
        self.say = say or (lambda words: print("wifi: " + words, flush=True))   # setting of Pietato's)
        self.lock = threading.RLock()                  # (one thing at a time: Pietato asks from more than one thread)
        self.started = []                              # what this started and hasn't seen end: looked at now and then

    # -- wifi.txt -------------------------------------------------------------------------------------------------
    def text(self):
        try:
            with open(self.card.txt, "rb") as f:
                return decoded(f.read())
        except OSError:
            return ""

    def nets(self):
        """The networks kept: [(name, password)], as the card would join them (the first of a name twice)."""
        out = {}
        for x in entries(self.text()):
            if x["name"] and x["name"] != EXAMPLE and card_takes(x):
                out.setdefault(x["name"], x["password"])
        return list(out.items())

    def write(self, name, password=None):
        """A network kept in wifi.txt, or (password None) forgotten. True: it was in it before."""
        new, was = changed(self.text(), name, password)
        tmp = self.card.txt + ".new"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.card.txt)
        try:                                           # (on the card's drive now, not when it's next turned off)
            fd = os.open(os.path.dirname(self.card.txt) or ".", os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            pass
        return was

    # -- wpa_supplicant -------------------------------------------------------------------------------------------
    def socket_path(self):
        return f"{self.card.sockets}/{self.dev}"

    def ctrl(self):
        """Its control socket, if it's running and answers (else None)."""
        try:
            c = Ctrl(self.socket_path(), self.card.tmp)
        except OSError:
            return None
        try:
            if c.ask("PING", 1.5) == "PONG":
                return c
        except OSError:
            pass
        c.close()
        return None

    def run(self, args, wait=8.0, libs=False):
        """One of the card's own programs, run and waited for: what it said, or None (it isn't there; it never
        ended)."""
        env = dict(os.environ, LD_LIBRARY_PATH=self.card.libs) if libs else None
        try:
            r = subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=wait)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout + r.stderr

    def spawn(self, args, out=None, libs=False):
        """One of them started, and left running after Pietato (the Brick's WiFi isn't Pietato's to end)."""
        env = dict(os.environ, LD_LIBRARY_PATH=self.card.libs) if libs else None
        p = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, stdout=out or subprocess.DEVNULL,
                             stderr=subprocess.STDOUT, start_new_session=True)
        self.started = [q for q in self.started if q.poll() is None] + [p]
        return p

    def conf(self):
        """What wpa_supplicant's started with: where its control socket goes, and the networks kept (as the card's
        own reader writes them: each by its name's bytes and its key, and asked for by name, for one that hides)."""
        out = [f"ctrl_interface={self.card.sockets}", "update_config=0"]
        for name, password in self.nets():
            how = f"psk={key_of(name, password)}" if password else "key_mgmt=NONE"
            out.append(f"network={{\n  ssid={name.encode().hex()}\n  scan_ssid=1\n  {how}\n}}")
        return "\n".join(out) + "\n"

    def start(self):
        """wpa_supplicant running and answering (started as the card starts it, if it isn't): its control socket."""
        c = self.ctrl()
        if c is not None:
            return c
        card, dev = self.card, self.dev
        if not os.path.isdir(f"{card.net}/{dev}"):
            raise WifiError("The Brick's WiFi isn't there")
        self.run([card.busybox, "ifconfig", dev, "up"])
        os.makedirs(card.sockets, exist_ok=True)
        fd = os.open(card.conf, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(self.conf())
        os.chmod(card.conf, 0o600)
        try:
            with open(card.log, "wb") as log:
                self.spawn([card.wpa, "-D", "nl80211", "-i", dev, "-c", card.conf], out=log, libs=True)
        except OSError as ex:
            raise WifiError(f"The Brick's WiFi didn't start ({ex.strerror or ex})")
        self.say(f"wpa_supplicant started for {dev}, as the card starts it (none was running), with "
                 f"{len(self.nets())} network(s) from wifi.txt")
        end = time.monotonic() + START_SECS
        while time.monotonic() < end:
            c = self.ctrl()
            if c is not None:
                self.run([card.iw, "dev", dev, "set", "power_save", "off"], 4, libs=True)   # (as the card: it drags)
                self.lease(wait=False)
                return c
            time.sleep(0.2)
        raise WifiError(f"The Brick's WiFi didn't start ({card.log} says why)")

    def stop(self):
        """WiFi off: no address asked for, wpa_supplicant ended, the radio down."""
        self.lease_stop()
        c = self.ctrl()
        if c is not None:
            try:
                c.ask("TERMINATE", 2.0)
            except OSError:
                pass
            c.close()
            end = time.monotonic() + 3.0
            while os.path.exists(self.socket_path()) and time.monotonic() < end:
                time.sleep(0.1)
        self.run([self.card.busybox, "ifconfig", self.dev, "0.0.0.0"])
        self.run([self.card.busybox, "ifconfig", self.dev, "down"])

    def status(self, c):
        try:
            return dict(ln.split("=", 1) for ln in c.ask("STATUS").splitlines() if "=" in ln)
        except OSError:
            return {}

    def known(self, c):
        """The networks wpa_supplicant has now: [(its number, the name's bytes, its flags)]."""
        out = []
        for line in c.ask("LIST_NETWORKS").splitlines()[1:]:
            f = line.split("\t")
            if len(f) >= 2 and f[0].isdigit():
                out.append((f[0], plain(f[1]), f[3] if len(f) > 3 else ""))
        return out

    # -- an address (BusyBox's udhcpc, as the card runs it) -------------------------------------------------------
    def lease_pid(self):
        return f"{self.card.run}/udhcpc.{self.dev}.pid"

    def lease_stop(self):
        """The udhcpc that's asking for this WiFi's address (the card's, or one started here): ended."""
        try:
            with open(self.lease_pid()) as f:
                pid = int(f.read().split()[0])
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                its = f.read().split(b"\0")
        except (OSError, ValueError, IndexError):
            return
        if b"udhcpc" not in its and not any(a.endswith(b"/udhcpc") for a in its):
            return                                     # (that number's something else's by now)
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return
        end = time.monotonic() + 2.0
        while time.monotonic() < end:
            try:
                with open(f"/proc/{pid}/stat") as f:
                    if f.read().rsplit(")", 1)[-1].split()[:1] == ["Z"]:
                        return                         # (ended: only its name's left, till it's counted)
            except OSError:
                return
            time.sleep(0.05)

    def address(self):
        """This WiFi's address now ("": it has none)."""
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            got = fcntl.ioctl(s.fileno(), SIOCGIFADDR, struct.pack("256s", self.dev.encode()[:15]))
            addr = socket.inet_ntoa(got[20:24])
            return "" if addr == "0.0.0.0" else addr
        except OSError as ex:
            if ex.errno in (errno.EADDRNOTAVAIL, errno.ENODEV):
                return ""
            said = self.run([self.card.busybox, "ifconfig", self.dev], 4) or ""   # (asked the card's way, then)
            m = re.search(r"inet addr:\s*(\d+\.\d+\.\d+\.\d+)", said)
            return m.group(1) if m else ""
        finally:
            s.close()

    def lease(self, wait=True):
        """An address asked for afresh, for the network it's on now: the old one's let go of first, so one that's
        there after is the new network's. wait: for it, up to ADDRESS_SECS; the address ("": none came, and it's
        still being asked for)."""
        card, dev = self.card, self.dev
        self.lease_stop()
        self.run([card.busybox, "ifconfig", dev, "0.0.0.0"])
        try:
            self.spawn([card.busybox, "udhcpc", "-i", dev, "-b", "-S", "-t", "5", "-T", "3", "-A", "10",
                        "-p", self.lease_pid(), "-x", "hostname:" + socket.gethostname(), "-s", card.lease])
        except OSError as ex:
            self.say(f"udhcpc didn't start ({ex})")
            return ""
        end = time.monotonic() + (ADDRESS_SECS if wait else 0)
        while True:
            addr = self.address()
            if addr or time.monotonic() >= end:
                return addr
            time.sleep(0.25)

    # -- the networks around --------------------------------------------------------------------------------------
    def seen(self, c):
        """What wpa_supplicant's found: [{"ssid", "signal", "security", "active"}], one of a name (the one it's on;
        else the strongest)."""
        rows = []
        for line in c.ask("SCAN_RESULTS").splitlines()[1:]:
            f = line.split("\t", 4)
            if len(f) == 5:
                rows.append((f[0], f[2], f[3], f[4]))
        n = len(rows)                                  # (its answer holds only so many: the rest, one at a time)
        while n < SEEN_MOST:
            got = dict(ln.split("=", 1) for ln in c.ask(f"BSS {n}").splitlines() if "=" in ln)
            if "bssid" not in got:
                break
            rows.append((got["bssid"], got.get("level", ""), got.get("flags", ""), got.get("ssid", "")))
            n += 1
        st = self.status(c)
        on = st.get("bssid", "").lower() if st.get("wpa_state") == "COMPLETED" else ""
        nets = {}
        for bssid, level, flags, ssid in rows:
            name = shown(plain(ssid))
            if name is None:
                continue                               # (one that hides its name; one wifi.txt couldn't keep)
            net = {"ssid": name, "signal": strength(level), "security": locked(flags),
                   "active": bool(on) and bssid.lower() == on, "flags": flags}
            old = nets.get(name)
            if old is None or net["active"] or (net["signal"] > old["signal"] and not old["active"]):
                nets[name] = net
        return list(nets.values())

    def scan(self, fresh=True):
        """The networks around, after a new look for them (fresh), or as it last found them."""
        if not self.kept[0]():
            raise WifiError(OFF)
        with self.start() as c:
            if fresh:
                with Ctrl(self.socket_path(), self.card.tmp) as news:
                    news.ask("ATTACH")
                    said = c.ask("SCAN", 5.0)          # (FAIL-BUSY: it's looking already; that look's will do)
                    end = time.monotonic() + SCAN_SECS
                    done = said not in ("OK", "FAIL-BUSY")
                    while not done and time.monotonic() < end:
                        done = any("CTRL-EVENT-SCAN-RESULTS" in ln or "CTRL-EVENT-SCAN-FAILED" in ln
                                   for ln in news.news(0.5))
                    try:
                        news.ask("DETACH", 1.0)
                    except OSError:
                        pass
            return self.seen(c)

    # -- joining one ----------------------------------------------------------------------------------------------
    def settle(self, c, news, mine, name):
        """Waits for wpa_supplicant to join the network it's been told to (its number: mine). "": joined; else why
        not, in NetworkManager's words."""
        end = time.monotonic() + JOIN_SECS
        tried = wrong = False
        absent = turned = 0
        while time.monotonic() < end:
            for line in news.news(0.4):
                if "WRONG_KEY" in line or "pre-shared key may be incorrect" in line:
                    wrong = True
                elif "CTRL-EVENT-NETWORK-NOT-FOUND" in line:
                    absent += 1
                elif "CTRL-EVENT-ASSOC-REJECT" in line or "CTRL-EVENT-AUTH-REJECT" in line:
                    turned += 1
                elif "Trying to " in line or "Associated with" in line:
                    tried = True
            st = self.status(c)
            if st.get("wpa_state") == "COMPLETED" and st.get("id") == mine:
                return ""
            if wrong:
                return WRONG
            if absent >= ABSENT_SCANS and not tried:
                return ABSENT.format(name)
            if turned >= 3:
                return "The network turned it away"
        return SLOW if tried else ABSENT.format(name)

    def join(self, name, password):
        """A network joined (password: "" for an open one; None: as it's kept), and kept in wifi.txt. WifiError: it
        wasn't, and why. It's tried as a network of its own beside any of that name wpa_supplicant has already (an
        old password's): joined and given an address, those go; not, it goes, they're as they were, and the network
        it was on is the one gone back to."""
        if not self.kept[0]():
            raise WifiError(OFF)
        kept = dict(self.nets())
        if password is None:
            if name not in kept:
                raise WifiError(f"unknown connection '{name}'")
            password = kept[name]
        why = why_not(name, password)
        if why:
            raise WifiError(why)
        raw, addr, picked, leased = name.encode(), "", False, False
        with self.start() as c:
            why = next((cant(n["flags"], password) for n in self.seen(c) if n["ssid"] == name), "")
            if why:
                raise WifiError(why)
            st = self.status(c)
            was = st.get("id") if st.get("wpa_state") == "COMPLETED" else None
            before = [n for n, ssid, _ in self.known(c) if ssid == raw]
            mine = c.ask("ADD_NETWORK")
            if not mine.isdigit():
                raise WifiError("The Brick's WiFi wouldn't take another network")
            try:
                sets = [f"ssid {raw.hex()}", "scan_ssid 1",
                        f"psk {key_of(name, password)}" if password else "key_mgmt NONE"]
                if not all(c.ok(f"SET_NETWORK {mine} {x}") for x in sets):
                    raise WifiError("The Brick's WiFi wouldn't take that network")
                with Ctrl(self.socket_path(), self.card.tmp) as news:
                    news.ask("ATTACH")
                    picked = True                      # (this one alone, for now: the rest are let back in below)
                    if not c.ok(f"SELECT_NETWORK {mine}"):
                        raise WifiError("The Brick's WiFi wouldn't try that network")
                    why = self.settle(c, news, mine, name)
                    try:
                        news.ask("DETACH", 1.0)
                    except OSError:
                        pass
                if why:
                    raise WifiError(why)
                leased = True
                addr = self.lease()
                if not addr:
                    raise WifiError("It joined, but the network gave it no address")
            except BaseException as ex:                # (not joined: it's gone, and the rest are as they were)
                try:
                    c.ask(f"REMOVE_NETWORK {mine}")
                    if picked and was is not None:     # (the one it was on, first)
                        c.ask(f"SELECT_NETWORK {was}")
                    c.ask("ENABLE_NETWORK all")
                    if picked and was is None:
                        c.ask("REASSOCIATE")
                    if leased:
                        self.lease(wait=False)
                except OSError:
                    pass
                self.say(f"{name}: not joined ({ex})")
                raise
            for n in before:
                c.ask(f"REMOVE_NETWORK {n}")
            c.ask("ENABLE_NETWORK all")
        try:
            self.write(name, password)
            self.say(f"joined {name} ({addr}): it's in wifi.txt")
        except OSError as ex:                          # (joined all the same: till the Brick's turned off)
            self.say(f"joined {name} ({addr}), but it couldn't be kept in wifi.txt ({ex})")

    def forget(self, name):
        """A kept network forgotten: out of wifi.txt, and out of the running wpa_supplicant (off it, if it's on it:
        another that's kept is joined, if one's around)."""
        if name not in dict(self.nets()):
            raise WifiError(f"unknown connection '{name}'")
        self.write(name, None)
        self.say(f"forgot {name}")
        c = self.ctrl()
        if c is None:
            return
        with c:
            st = self.status(c)
            on = st.get("id") if st.get("wpa_state") == "COMPLETED" else None
            mine = [n for n, ssid, _ in self.known(c) if ssid == name.encode()]
            for n in mine:
                c.ask(f"REMOVE_NETWORK {n}")
            if on in mine:
                c.ask("REASSOCIATE")
                self.lease(wait=False)

    # -- off and on -----------------------------------------------------------------------------------------------
    def radio(self, on=None):
        """WiFi's on (asked: on None), or turned on or off, and kept so."""
        if on is None:
            return bool(self.kept[0]())
        self.kept[1](bool(on))
        if on:
            self.start().close()
            self.say("on")
        else:
            self.stop()
            self.say("off")
        return bool(on)

    def begin(self):
        """As Pietato starts: WiFi that's kept off is turned off (the card's own start-up has just turned it on).
        Left on: every network wpa_supplicant has may be joined (a Pietato closed halfway through joining one had
        left it trying that one alone)."""
        with self.lock:
            try:
                if not self.kept[0]():
                    if self.ctrl_there() or self.up():
                        self.stop()
                        self.say("off, as it was left (Settings > WiFi)")
                    return
                c = self.ctrl()
                if c is not None:
                    with c:
                        c.ask("ENABLE_NETWORK all")
            except Exception as ex:                    # (never Pietato's start's end)
                self.say(f"{ex!r}")

    def ctrl_there(self):
        c = self.ctrl()
        if c is None:
            return False
        c.close()
        return True

    def up(self):
        """The radio's up, as the kernel has it."""
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            got = fcntl.ioctl(s.fileno(), SIOCGIFFLAGS, struct.pack("256s", self.dev.encode()[:15]))
            return bool(struct.unpack("H", got[16:18])[0] & IFF_UP)
        except OSError:
            return False
        finally:
            s.close()

    # -- nmcli's stand-in -----------------------------------------------------------------------------------------
    def nm(self, args, timeout=20):
        """What Pietato asks of nmcli, answered here: (ok, what it said, what went wrong)."""
        with self.lock:
            try:
                return True, self.asked(list(args)), ""
            except WifiError as ex:
                return False, "", str(ex)
            except Exception as ex:                    # (whatever went wrong: said, never raised into Pietato)
                self.say(f"{' '.join(a for a in args[:4] if not a.startswith('-'))}: {ex!r}")
                return False, "", f"The Brick's WiFi: {ex}"[:70]

    def asked(self, args):
        fields, words, i = [], [], 0
        while i < len(args):
            if args[i] in ("-f", "-g") and i + 1 < len(args):
                fields, i = args[i + 1].split(","), i + 1
            elif args[i] != "-t":
                words.append(args[i])
            i += 1
        if words[:2] == ["radio", "wifi"]:
            if len(words) == 2:
                return "enabled\n" if self.radio() else "disabled\n"
            self.radio(words[2] == "on")
            return ""
        if words[:2] == ["connection", "show"]:
            if len(words) == 2:
                values = {"NAME": lambda n: n, "TYPE": lambda n: TYPE}
                return "".join(terse(values.get(f, lambda n: "")(name) for f in fields or ["NAME", "TYPE"]) + "\n"
                               for name, _ in self.nets())
            if words[2] in dict(self.nets()):
                return words[2] + "\n"                 # (its name's what it's kept by: 802-11-wireless.ssid)
            raise WifiError(f"{words[2]} - no such connection profile")
        if words[:3] == ["device", "wifi", "list"]:
            fresh = words[3:5] == ["--rescan", "yes"]
            nets = sorted(self.scan(fresh), key=lambda n: (not n["active"], -n["signal"]))
            values = {"IN-USE": lambda n: "*" if n["active"] else " ", "SSID": lambda n: n["ssid"],
                      "SIGNAL": lambda n: n["signal"], "SECURITY": lambda n: n["security"]}
            return "".join(terse(values.get(f, lambda n: "")(n) for f in fields or list(values)) + "\n" for n in nets)
        if words[:3] == ["device", "wifi", "connect"] and len(words) > 3:
            more = dict(zip(words[4::2], words[5::2]))
            self.join(words[3], more.get("password", ""))
            return ""
        if words[:3] == ["connection", "up", "id"] and len(words) > 3:
            self.join(words[3], None)
            return ""
        if words[:3] == ["connection", "delete", "id"] and len(words) > 3:
            self.forget(words[3])
            return ""
        if words[:3] == ["connection", "down", "id"] and len(words) > 3:
            raise WifiError(f"unknown connection '{words[3]}'")
        if words[:2] == ["device", "show"] and fields == ["WIFI-PROPERTIES.AP"]:
            return "WIFI-PROPERTIES.AP:no\n"           # (a hotspot of its own: not here)
        if words[:2] in (["connection", "add"], ["connection", "modify"]):
            raise WifiError(NO_HOTSPOT if "ap" in words else "A Brick joins your hotspot from Settings > WiFi, "
                            "as any network")
        raise WifiError("Not something the Brick's WiFi does")
BRICKWIFI
  cat > "$BRICK_LIB/brick_bt.py" <<'BRICKBT'
"""A TrimUI Brick Pro's Bluetooth, started, for Pietato's Settings > Bluetooth. (setup.sh put this here; brick.py,
beside it, uses it.)

The chip (an XRadio XR829: the WiFi's too) is at the end of a serial line, and comes on with nothing in it: its own
program has to be handed to it before the kernel can talk Bluetooth with it. The kernel and that program are on the
card. What hands it over is TrimUI's own hciattach, which isn't: it's got out of TrimUI's firmware for the Brick Pro
(their own download: 127 MB, thrown away again but for that) the first time it's wanted, and kept. Then what systemd
starts anywhere else: the system's bus, BlueZ's bluetoothd, and BlueALSA (headphones' sound). They're left running when
Pietato's closed (a keyboard or a controller stays connected), and found running when it's opened again.

It's all started when Bluetooth's turned on in Settings, and from then on as Pietato starts, till it's turned off there.
(A chip that takes the Brick down with it as it's started isn't started again by itself.)

It won't start? As root, python3 /usr/local/lib/pietato-brick/brick_bt.py goes through it a step at a time, and says
what each of them says. It leaves out devices' names and addresses."""
import errno
import glob
import hashlib
import http.client
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import brick_bus

KEPT = os.environ.get("PIETATO_BRICK_BT") or "/var/lib/pietato-brick/bluetooth"   # hciattach, and what it needs
ON = KEPT + "/on"              # (there: it was on, and the Brick stayed up: started as Pietato starts)
OTHERS = ("/root/brick-bluetooth", "/opt/brick/trimui")    # (where there may be one already: put there, or a card's)
RUN = os.environ.get("PIETATO_BRICK_RUN") or "/run/pietato-brick"   # what each says, and which process it is
RFKILL = os.environ.get("PIETATO_BRICK_RFKILL") or "/sys/class/rfkill"   # the chip's switch
HCI = os.environ.get("PIETATO_BRICK_HCI") or "/sys/class/bluetooth/hci0"   # Bluetooth, once the kernel has it
TTY = "ttyS1"                  # the serial line it's on
PROGRAM = "/lib/firmware/fw_xr829_bt.bin"   # the chip's own program
CHIP = b"xradio"               # what TrimUI's hciattach calls the chip (Debian's own doesn't know it)
UP = 30.0                      # seconds the chip has to come up (its program takes a few to go over)
TRIES = 3
STAYS = 10.0                   # seconds it's been up for, and the Brick with it: then it's started with Pietato
BUS = "/run/dbus/system_bus_socket"
BLUEZ = ("/usr/libexec/bluetooth/bluetoothd", "/usr/lib/bluetooth/bluetoothd", "/usr/sbin/bluetoothd")
INPUTS = "/etc/bluetooth/input.conf"   # BlueZ's settings for keyboards and controllers
AF_BLUETOOTH, BTPROTO_HIDP = 31, 6

# TrimUI's firmware for the Brick Pro (v1.1.1, July 2026), and its SHA-256
FIRMWARE, FIRMWARE_SUM = (os.environ.get("PIETATO_BRICK_FIRMWARE") or (
    "https://github.com/trimui/firmware_brickpro/releases/download/v1.1.1-20260717/trimui_tg4040_20260717_v1.1.1.7z "
    "36189b7966717c520901e6ef7318d1b092067598959b030cc0fd66b0747e5585")).split()
SYSTEM = "rootfs.fex"          # the system in it (ext4)
BINS = ("/usr/bin", "/usr/sbin", "/bin", "/sbin", "/usr/trimui/bin", "/usr/local/bin")   # ...where its hciattach may be
LIBS = ("/usr/lib", "/lib", "/usr/lib64", "/lib64", "/usr/trimui/lib")
ROOM = 300 << 20               # bytes the card needs free for the download (and for the system in it, as big as it is)
MB = 1 << 20
AGAIN = 2.0                    # seconds, and more each time, before a download that was cut off goes on
FIRST = "The first time takes a few minutes: it gets a program its chip needs from TrimUI (127 MB)"
TOOLS = dict(os.environ, PATH=os.environ.get("PATH", "") + ":/usr/sbin:/sbin", LC_ALL="C")


def text(path, default=""):
    try:
        with open(path, errors="replace") as f:
            return f.read().strip()
    except OSError:
        return default


def put(path, value):
    try:
        with open(path, "w") as f:
            f.write(value)
        return True
    except OSError:
        return False


def gone(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def knows_chip(path):
    """An hciattach that knows this chip."""
    try:
        with open(path, "rb") as f:
            return os.access(path, os.X_OK) and CHIP in f.read(4 * MB)
    except OSError:
        return False


def run(cmd, secs=20, **how):
    """(it went well, what it said)."""
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=secs, text=True, errors="replace", **{"env": TOOLS, **how})
        return r.returncode == 0, r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as ex:
        return False, str(ex)


# ---- TrimUI's hciattach, out of TrimUI's firmware (python3 brick_bt.py get: a program of its own, so that Pietato goes
# on meanwhile) --------------------------------------------------------------------------------------------------------
class CantGet(Exception):
    """...and why."""


def download(url, path, say):
    """A file, from where it had got to if it was cut off."""
    why = ""
    for n in range(5):
        time.sleep(AGAIN * n)
        have = os.path.getsize(path) if os.path.exists(path) else 0
        ask = urllib.request.Request(url, headers={"User-Agent": "Pietato", **({"Range": f"bytes={have}-"} if have
                                                                               else {})})
        try:
            with urllib.request.urlopen(ask, timeout=30) as r, open(path, "ab" if r.status == 206 else "wb") as f:
                have = f.tell()
                size = have + int(r.headers.get("Content-Length") or 0)
                while True:
                    block = r.read(MB // 4)
                    if not block:
                        break
                    f.write(block)
                    if have // MB != (have + len(block)) // MB:
                        say(f"{(have + len(block)) // MB} of {size // MB} MB")
                    have += len(block)
            if have >= size:
                return
            why = "it was cut off"
        except urllib.error.HTTPError as ex:
            if ex.code == 416:                         # (all of it's here already)
                return
            why = f"it said {ex.code}"
        except (OSError, http.client.HTTPException, ValueError) as ex:
            ex = getattr(ex, "reason", None) or ex     # (what it is that urllib's telling of)
            why = "no internet" if isinstance(ex, socket.gaierror) or getattr(ex, "errno", None) in (
                errno.ENETUNREACH, errno.EHOSTUNREACH) else str(ex)
    raise CantGet(f"Couldn't download it ({why})")


def system_in(f, out, say):
    """The system out of TrimUI's firmware image as it's read (Allwinner's IMAGEWTY: 1,024 bytes that say how many files
    there are, 1,024 for each one's name, size and place, then the files), into out."""
    head = f.read(1024)
    if head[:8] != b"IMAGEWTY":
        raise CantGet("TrimUI's firmware isn't as it was")
    count, found = struct.unpack_from("<I", head, 60)[0], None
    for _ in range(min(count, 1000)):
        entry = f.read(1024)
        name = entry[36:292].split(b"\0")[0].decode("latin-1")
        if os.path.basename(name) == SYSTEM and len(entry) == 1024:
            _, _, size, _, start = struct.unpack_from("<5I", entry, 292)
            found = start, size
    if found is None:
        raise CantGet(f"TrimUI's firmware has no {SYSTEM} in it")
    at, (start, size) = 1024 * (count + 1), found
    if shutil.disk_usage(os.path.dirname(out)).free < size + 50 * MB:
        raise CantGet(f"The card needs {(size + 50 * MB) / 1e9:.1f} GB free for a moment")
    nothing, told = bytes(MB // 4), -1
    with open(out, "wb") as o:
        while at < start + size:
            block = f.read(min(MB // 4, (start if at < start else start + size) - at))
            if not block:
                raise CantGet("TrimUI's firmware ended too soon")
            if at >= start:
                if block == nothing[:len(block)]:      # (nothing in it: no room taken for it)
                    o.seek(len(block), 1)
                else:
                    o.write(block)
            at += len(block)
            if at * 20 // (start + size) != told:
                told = at * 20 // (start + size)
                say(f"unpacking it, {told * 5}%")
        o.truncate(size)


def taken(image, path, out):
    """A file out of an ext4 image, to out (debugfs reads it: nothing's mounted), by way of its links. False: there's
    none there."""
    for _ in range(5):
        said = run(["debugfs", "-R", f"stat {path}", image])[1]
        if "Type: symlink" not in said:
            break
        to = re.search(r'link dest: "([^"]+)"', said)
        path = os.path.normpath(os.path.join(os.path.dirname(path), to.group(1) if to else "."))
    if "Type: regular" not in said:
        return False
    run(["debugfs", "-R", f"dump {path} {out}", image], 60)
    return os.path.isfile(out) and os.path.getsize(out) > 0


def keep(path, find, log):
    """An hciattach kept, and the libraries it needs that Debian hasn't got (find: one, by its name, put where it's
    told)."""
    os.makedirs(KEPT, exist_ok=True)
    new = f"{KEPT}/hciattach.new"
    shutil.copyfile(path, new)
    os.chmod(new, 0o755)
    for _ in range(4):                                 # (a library may want another)
        said = run(["ldd", new], env=dict(TOOLS, LD_LIBRARY_PATH=KEPT))[1]
        wants = re.findall(r"^\s*([^\s/]+) => not found", said, re.M)
        if not [lib for lib in wants if find(lib, f"{KEPT}/{lib}")]:
            break
    os.replace(new, f"{KEPT}/hciattach")
    if wants:
        log(f"hciattach needs {', '.join(wants)}: not here")


def get(say, log):
    """TrimUI's hciattach got, and kept. How it's going is said on the way (anything odd, in the log); CantGet: why it
    wasn't."""
    work = f"{KEPT}/getting"
    os.makedirs(work, exist_ok=True)
    archive, image = f"{work}/{os.path.basename(FIRMWARE)}", f"{work}/{SYSTEM}"
    z = next((p for p in ("7z", "7zz", "7za", "7zr") if shutil.which(p, path=TOOLS["PATH"])), None)
    if z is None or not shutil.which("debugfs", path=TOOLS["PATH"]):
        raise CantGet(f"{'debugfs' if z else '7z'} isn't here: run trimui-brick-pro/setup.sh again")
    if shutil.disk_usage(work).free < ROOM:
        raise CantGet("The card's full")
    download(FIRMWARE, archive, say)
    say("checking it")
    summed = hashlib.sha256()
    with open(archive, "rb") as f:
        for block in iter(lambda: f.read(MB), b""):
            summed.update(block)
    if summed.hexdigest() != FIRMWARE_SUM:
        gone(archive)
        raise CantGet("What came isn't TrimUI's firmware as it was: try again")
    with open(f"{work}/7z.log", "wb") as err:
        p = subprocess.Popen([z, "x", "-y", "-so", archive, "-r", "*.awimg"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=err, env=TOOLS)
        try:
            system_in(p.stdout, image, say)
        except CantGet as ex:                          # (what was downloaded is right: 7z may say what's amiss)
            log(f"{ex}. 7z: {' / '.join(text(err.name).splitlines()[-3:])[:300] or 'it said nothing'}")
            raise
        finally:
            p.kill()
            p.stdout.close()
            p.wait()
    say("nearly there")
    got = f"{work}/hciattach"
    for d in BINS:
        gone(got)
        if taken(image, f"{d}/hciattach", got):
            os.chmod(got, 0o755)
            if knows_chip(got):
                keep(got, lambda lib, to: any(taken(image, f"{d}/{lib}", to) for d in LIBS), log)
                break
    else:
        there = " ".join(run(["debugfs", "-R", f"ls -p {d}", image])[1] for d in BINS)
        raise CantGet("TrimUI's firmware has no hciattach for this chip (it has: " + (" ".join(sorted(set(
            re.findall(r"/([\w.-]*(?:hci|blue|bt)[\w.-]*)/", there))))[:300] or "nothing like it") + ")")
    shutil.rmtree(work, ignore_errors=True)


# ---- started ---------------------------------------------------------------------------------------------------------
class Radio:
    """The Brick's Bluetooth: begin starts it, on a thread of whoever asks. state: off, starting, on; why: how the
    starting's going; or, off, why it wouldn't start, or what the first time takes."""

    def __init__(self, log=print):
        self.log, self.state = log, "off"
        self.why = None if any(knows_chip(f"{d}/hciattach") for d in (KEPT, *OTHERS)) else FIRST
        self.lock, self.wanted = threading.Lock(), True

    def say(self, what):
        self.log(f"bluetooth: {what}", flush=True)

    def begin(self, turned_on=True):
        """Everything started that isn't on already: it's been turned on; or Pietato's starting (turned_on: False), and
        it was on the last time. True: it's all there (False: not, or it's being started already)."""
        if not turned_on and not os.path.exists(ON) or not self.lock.acquire(blocking=False):
            return False
        try:
            self.why, self.state, self.wanted = "Bluetooth is starting", "starting", True
            why = self.start()
        except Exception as ex:                        # (never Pietato's end)
            why = "Bluetooth couldn't be started"
            self.say(repr(ex))
        self.why, self.state = why, "off" if why else "on"
        self.lock.release()
        if why:
            self.say(why)
        return why is None

    def keep_on(self, on):
        """Turned on or off, in Settings: so it is the next time Pietato starts."""
        self.wanted = on
        if on:
            put(ON, "")
        else:
            gone(ON)

    def start(self):
        """None, or why not."""
        if not (shutil.which("dbus-daemon") and self.bluez()):
            return "Bluetooth isn't put in yet: run trimui-brick-pro/setup.sh again"
        if not self.the_bus():
            return "Bluetooth couldn't be started: the system's bus won't start"
        self.keyboards()
        self.daemon("org.bluez", [self.bluez(), "-n"], "bluetoothd")
        if not os.path.isdir(HCI):
            why = self.chip()
            if why:
                return why
        if shutil.which("bluealsa"):
            self.daemon("org.bluealsa", ["bluealsa"] + self.sound_how(), "bluealsa")
        return None

    # -- the chip ------------------------------------------------------------------------------------------------------
    def chip(self):
        """The chip on, its program in it, and the kernel's. None, or why not."""
        if not os.path.exists(PROGRAM):
            return "Bluetooth can't start: its chip's own program isn't on this card (fw_xr829_bt.bin)"
        why = self.loader()
        if why:
            return why
        switch = next((os.path.dirname(t) for t in sorted(glob.glob(f"{RFKILL}/rfkill*/type"))
                       if text(t) == "bluetooth"), None)
        gone(ON)                                       # (back once it's been up a while)
        os.sync()
        for n in range(TRIES):
            self.end_chip()
            if switch:
                put(f"{switch}/state", "0")
                time.sleep(0.5 + n)
                put(f"{switch}/state", "1")
                time.sleep(0.5)
            t0, said = time.monotonic(), f"{RUN}/hciattach.log"
            p = self.launch([f"{KEPT}/hciattach", "-n", TTY, "xradio"], "hciattach", LD_LIBRARY_PATH=KEPT)
            while p is not None and p.poll() is None and time.monotonic() - t0 < UP:
                if os.path.isdir(HCI):
                    self.say(f"its chip's on ({time.monotonic() - t0:.1f} s)")
                    t = threading.Timer(STAYS, self.stayed)
                    t.daemon = True
                    t.start()
                    return None
                time.sleep(0.1)
            last = " / ".join(ln.strip() for ln in text(said).splitlines()[-4:])
            self.say(f"its chip didn't come up, try {n + 1} of {TRIES} ({last[:300] or 'it said nothing'})")
        self.end_chip()
        return "Bluetooth's chip didn't start"

    def stayed(self):
        if self.wanted and os.path.isdir(HCI):
            self.keep_on(True)

    def end_chip(self):
        """An hciattach of ours that's still going (or was left), stopped."""
        pid = text(f"{RUN}/hciattach.pid")
        if pid.isdigit() and "hciattach" in text(f"/proc/{pid}/comm"):
            try:
                os.kill(int(pid), 15)
            except OSError:
                return
            for _ in range(20):
                if "hciattach" not in text(f"/proc/{pid}/comm"):
                    break
                time.sleep(0.1)

    def loader(self):
        """An hciattach that knows the chip, kept: there already; or, the first time, one that's here, or TrimUI's own,
        got. None, or why there's none."""
        if knows_chip(f"{KEPT}/hciattach"):
            return None
        for d in OTHERS:
            if knows_chip(f"{d}/hciattach"):
                keep(f"{d}/hciattach", lambda lib, to, d=d: os.path.isfile(f"{d}/{lib}")
                     and shutil.copyfile(f"{d}/{lib}", to), self.say)
                self.say(f"started with {d}/hciattach: kept in {KEPT}")
                return None
        self.say(f"getting TrimUI's hciattach for its chip out of {FIRMWARE}")
        last = ""
        with subprocess.Popen(["nice", sys.executable, os.path.abspath(__file__), "get"], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, text=True, errors="replace") as p:
            for line in p.stdout:
                last = line.strip() or last
                self.why = f"Getting what its chip needs from TrimUI, once: {last}"
        if p.returncode == 0 and knows_chip(f"{KEPT}/hciattach"):
            self.say(f"got it: kept in {KEPT}")
            self.why = "Bluetooth is starting"
            return None
        return f"Bluetooth needs a program of TrimUI's. {last}"

    # -- what systemd would start --------------------------------------------------------------------------------------
    @staticmethod
    def bluez():
        return next((p for p in BLUEZ if os.access(p, os.X_OK)), None)

    @staticmethod
    def sound_how():
        """BlueALSA, as Pietato has it on a Pi (setup.sh's Bluetooth): only as the player, its sound a step under its
        best, the link kept up a moment after a song."""
        _, helps = run(["bluealsa", "--help"])
        return (["-p", "a2dp-source"] + (["--sbc-quality=medium"] if "--sbc-quality" in helps else [])
                + (["--keep-alive=5"] if "--keep-alive" in helps else []))

    @staticmethod
    def kernel_hid():
        """The kernel can take a Bluetooth keyboard or controller itself."""
        try:
            socket.socket(AF_BLUETOOTH, socket.SOCK_RAW, BTPROTO_HIDP).close()
            return True
        except OSError:
            return False

    def keyboards(self):
        """Keyboards, mice and controllers: BlueZ hands them to the kernel, or, where it hasn't the part for them, does
        it all itself, if it's told to. (One that's running already is started again, to be told.)"""
        was = text(INPUTS)
        if not was or self.kernel_hid() or re.search(r"^\s*UserspaceHID\s*=\s*(true|persist)", was, re.M):
            return
        now, n = re.subn(r"^\s*#?\s*UserspaceHID\s*=.*$", "UserspaceHID=true", was, count=1, flags=re.M)
        put(INPUTS, (now if n else was.replace("[General]", "[General]\nUserspaceHID=true", 1)) + "\n")
        self.say("the kernel has no part for keyboards and controllers: BlueZ does them itself")
        ok, said, _ = brick_bus.ask(["call", "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                     "GetConnectionUnixProcessID", "s", "org.bluez"], 3)
        if ok == 0:
            os.kill(int(said.split()[1]), 15)
            for _ in range(50):
                if not self.named("org.bluez"):
                    break
                time.sleep(0.1)

    def launch(self, cmd, name, **env):
        """A program of its own, outliving Pietato: what it says in RUN/NAME.log, its number in NAME.pid."""
        os.makedirs(RUN, exist_ok=True)
        try:
            with open(f"{RUN}/{name}.log", "wb") as out:
                p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, cwd="/",
                                     env=dict(os.environ, **env), start_new_session=True)
        except OSError as ex:
            self.say(f"{cmd[0]}: {ex}")
            return None
        put(f"{RUN}/{name}.pid", str(p.pid))
        return p

    def the_bus(self):
        """The system's bus: there already, or started."""
        def there():
            s = socket.socket(socket.AF_UNIX)
            try:
                s.connect(BUS)
                return True
            except OSError:
                return False
            finally:
                s.close()
        if there():
            return True
        d = os.path.dirname(BUS)
        os.makedirs(d, exist_ok=True)
        pid = text(f"{d}/pid")
        if pid and "dbus-daemon" not in text(f"/proc/{pid}/comm"):
            os.unlink(f"{d}/pid")                      # (one that ended with no goodbye: the next won't start by it)
        run(["dbus-uuidgen", "--ensure"])
        _, said = run(["dbus-daemon", "--system", "--fork"])
        if said:
            self.say(f"dbus-daemon: {said[:300]}")
        end = time.monotonic() + 5
        while time.monotonic() < end:
            if there():
                return True
            time.sleep(0.1)
        return False

    @staticmethod
    def named(name):
        """Somebody has that name on the bus."""
        return brick_bus.ask(["call", "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                              "NameHasOwner", "s", name], 3)[1].strip() == "b true"

    def daemon(self, name, cmd, what, secs=10):
        """Whichever has that name on the bus: there already, or started (and waited for)."""
        if self.named(name):
            return True
        p = self.launch(cmd, what)
        end = time.monotonic() + secs
        while time.monotonic() < end:
            if self.named(name):
                return True
            if p is None or p.poll() is not None:      # (it's gone: the system had one starting itself, maybe, which
                end = min(end, time.monotonic() + 1)   #  takes the name in a moment)
                p = None
            time.sleep(0.1)
        self.say(f"{what} didn't start ({' / '.join(text(f'{RUN}/{what}.log').splitlines()[-3:])[:300]})")
        return False


# ---- gone through a step at a time (python3 brick_bt.py), for when it won't start ------------------------------------
ADDRESS = re.compile(r"(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}")


def told(what, lines=()):
    """Said, with what there is under it: no address in any of it."""
    print(ADDRESS.sub("(address)", f"[{time.strftime('%T')}] {what}"))
    for ln in lines:
        print("   " + ADDRESS.sub("(address)", ln.strip().replace("\0", " "))[:170])
    sys.stdout.flush()


def has(kind, proto):
    """The kernel has that part of Bluetooth."""
    try:
        socket.socket(AF_BLUETOOTH, kind, proto).close()
        return "yes"
    except OSError as ex:
        return f"no ({ex.strerror})"


def online():
    """How the WiFi's doing (the chip's the same one)."""
    t = time.monotonic()
    try:
        socket.create_connection(("1.1.1.1", 53), 5).close()
        return f"the internet answers ({(time.monotonic() - t) * 1000:.0f} ms)"
    except OSError as ex:
        return f"the internet doesn't answer ({ex})"


def whats_here():
    out = [f"kernel {os.uname().release}; " + ", ".join(
        f"{p} {'there' if os.path.exists(p) else 'missing'}" for p in (f"/dev/{TTY}", "/dev/uhid", "/dev/rfkill"))]
    out += [f"{os.path.basename(d)}: " + ", ".join(f"{n} {text(f'{d}/{n}', '?')}" for n in (
        "name", "type", "state", "soft", "hard")) for d in sorted(glob.glob(f"{RFKILL}/rfkill*"))]
    parts = (("chips", socket.SOCK_RAW, 1), ("links", socket.SOCK_SEQPACKET, 0),
             ("keyboards", socket.SOCK_RAW, BTPROTO_HIDP))
    out += ["the kernel's parts: " + ", ".join(f"{n} {has(k, p)}" for n, k, p in parts)]
    out += [f"{p}: {text(p)[:60]!r}" for p in sorted(glob.glob("/proc/bluetooth/*/*"))]
    out += [f"{p}: " + (f"{os.path.getsize(p)} bytes" if os.path.exists(p) else "not there") for p in (
        PROGRAM, f"{KEPT}/hciattach")]
    out += [", ".join(f"{n} {'running' if Radio.named(n) else 'not running'}" for n in ("org.bluez", "org.bluealsa"))
            + f"; hci0 {'there' if os.path.isdir(HCI) else 'not there'}; on by itself: {os.path.exists(ON)}"]
    return out + [online()]


def goes_by():
    """The files TrimUI's hciattach has the names of."""
    with open(f"{KEPT}/hciattach", "rb") as f:
        names = set(re.findall(rb"/(?:etc|lib|proc|sys|usr|data|mnt|tmp|var)/[\w./%-]{3,60}", f.read()))
    return [", ".join(sorted(n.decode() for n in names)) or "none"]


def whats_about(secs=15):
    """Bluetooth's there: how it is, and what kinds of things answer it."""
    b = brick_bus.Bus(secs + 30)
    try:
        def there():
            sig, got = b.call("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")
            return {p: {i: {k: v["data"] for k, v in props.items()} for i, props in faces.items()}
                    for p, faces in brick_bus.as_json(sig, got[0]).items()}
        hub = "org.bluez.Adapter1"
        path, its = next(((p, o[hub]) for p, o in there().items() if hub in o), (None, None))
        if path is None:
            return ["BlueZ has no chip"]
        addr = its["Address"]
        mark, was = hashlib.sha256(addr.encode()).hexdigest(), text(f"{KEPT}/address")
        put(f"{KEPT}/address", mark)                   # (one that changes would lose what's paired)
        out = ["its address: " + ("all zeros" if not addr.strip("0:") else "the same as last time" if mark == was
                                  else "not the one it had last time" if was else "it has one")
               + f"; {'on' if its['Powered'] else 'off'}; {len(its.get('UUIDs', []))} services"]
        if not its["Powered"]:
            b.call("org.bluez", path, "org.freedesktop.DBus.Properties", "Set", "ssv", (hub, "Powered", ("b", True)))
        b.call("org.bluez", path, hub, "StartDiscovery")
        time.sleep(secs)
        seen = [o["org.bluez.Device1"] for o in there().values() if "org.bluez.Device1" in o]
        heard = [d for d in seen if "RSSI" in d]
        kinds = [str(d.get("Icon") or ("with a name" if "Name" in d else "with no name")) for d in heard]
        out += [f"{len(heard)} heard in {secs} s: " + (", ".join(f"{kinds.count(k)} {k}" for k in sorted(set(kinds)))
                                                       or "nothing")]
        out += [", ".join(f"{sum(1 for d in seen if d.get(k))} {k.lower()}" for k in ("Paired", "Connected"))]
        b.call("org.bluez", path, hub, "StopDiscovery")
        return out
    except (brick_bus.BusError, KeyError, IndexError, TypeError) as ex:
        return [f"BlueZ says: {ex!r}"]
    finally:
        b.close()


def one_at_a_time():
    told("What's here", whats_here())
    before = len(run(["dmesg"])[1].splitlines())
    told("Started")
    r = Radio(lambda what, **k: told(what))
    up = r.begin()
    told("It's up" if up else r.why)
    if os.path.exists(f"{KEPT}/hciattach"):
        told("The files TrimUI's hciattach goes by", goes_by())
    told("What it said", text(f"{RUN}/hciattach.log", "nothing").splitlines()[-25:])
    if up:
        told("What's about", whats_about())
    elif knows_chip(f"{KEPT}/hciattach") and shutil.which("strace"):
        run(["timeout", "15", "strace", "-f", "-r", "-s", "48", "-o", f"{RUN}/strace.log",
             f"{KEPT}/hciattach", "-n", TTY, "xradio"], 30, env=dict(TOOLS, LD_LIBRARY_PATH=KEPT))
        told("...and did", text(f"{RUN}/strace.log").splitlines()[-60:])
    kernel = [ln for ln in run(["dmesg"])[1].splitlines()[before:] if re.search(
        r"blue|hci|\bbt|uart|ttyS|rfkill|xradio|oops|bug:", ln, re.I)]
    told("What the kernel said meanwhile", kernel[-25:])
    told("Then", [online(), "Bluetooth is on" if up else "Bluetooth isn't on"])


if __name__ == "__main__":
    if os.getuid() != 0:
        sys.exit("Run it as root.")
    if sys.argv[1:] == ["get"]:
        try:
            get(lambda what: print(what, flush=True), lambda what: print(f"bluetooth: {what}", file=sys.stderr))
        except (CantGet, OSError, struct.error) as why:
            print(why)
            sys.exit(1)
    else:
        one_at_a_time()
BRICKBT
  cat > "$BRICK_LIB/brick_bus.py" <<'BRICKBUS'
#!/usr/bin/env python3
"""busctl's place on a TrimUI Brick Pro. (setup.sh put this here.) Pietato asks BlueZ and BlueALSA things with busctl
(pitato/bluetooth.py, pitato/screen.py): it's systemd's, and the Brick's kernel can't run systemd. This asks the same
bus the same things, the little of busctl that Pietato uses, and says what comes back as busctl does: call, and a
property got or set. Pietato runs it as it is, without starting a program for each question (ask); as a program, it's
beside Pietato's own systemctl there, called busctl."""
import json
import os
import socket
import struct
import sys
import time

BUS_AT = "/run/dbus/system_bus_socket"
PROPS = "org.freedesktop.DBus.Properties"
WAIT = 25.0                    # seconds for an answer, unless it's told (--timeout=)
FIXED = {"y": ("B", 1), "n": ("h", 2), "q": ("H", 2), "i": ("i", 4), "u": ("I", 4), "x": ("q", 8), "t": ("Q", 8),
         "d": ("d", 8), "b": ("I", 4), "h": ("I", 4)}      # a D-Bus type -> how it's packed, and lined up
ESC = {7: "a", 8: "b", 12: "f", 10: "n", 13: "r", 9: "t", 11: "v", 92: "\\", 34: '"', 39: "'"}
NOBODY = ("org.freedesktop.DBus.Error.ServiceUnknown", "org.freedesktop.DBus.Error.NameHasNoOwner")


class BusError(Exception):
    """The other end said no, or didn't say anything."""


def type_end(sig, i=0):
    """Where the type that starts at sig[i] ends."""
    if sig[i] == "a":
        return type_end(sig, i + 1)
    if sig[i] in "({":
        close, i = ")" if sig[i] == "(" else "}", i + 1
        while sig[i] != close:
            i = type_end(sig, i)
    return i + 1


def types(sig):
    out, i = [], 0
    while i < len(sig):
        j = type_end(sig, i)
        out.append(sig[i:j])
        i = j
    return out


def lined_up(t):
    """How many bytes a type's values line up to."""
    return FIXED[t[0]][1] if t[0] in FIXED else {"s": 4, "o": 4, "g": 1, "a": 4, "v": 1, "(": 8, "{": 8}[t[0]]


def pack(out, t, v):
    """A value of a type, on the end of out (a message's body, or its header's fields)."""
    out += bytes(-len(out) % lined_up(t))
    c = t[0]
    if c in FIXED:
        out += struct.pack("<" + FIXED[c][0], v)
    elif c in "so":
        b = v.encode()
        out += struct.pack("<I", len(b)) + b + b"\0"
    elif c == "g":
        out += bytes([len(v)]) + v.encode() + b"\0"
    elif c == "v":                                 # (a variant: (its type, its value))
        pack(out, "g", v[0])
        pack(out, v[0], v[1])
    elif c == "a":
        inner, at = t[1:], len(out)
        out += bytes(4)
        out += bytes(-len(out) % lined_up(inner))
        start = len(out)
        for x in v.items() if inner[0] == "{" else v:
            pack(out, inner, x)
        struct.pack_into("<I", out, at, len(out) - start)
    else:
        for m, x in zip(types(t[1:-1]), v):
            pack(out, m, x)


class Read:
    """The values in a message, one after another."""

    def __init__(self, data, order, at=0):
        self.data, self.order, self.at = data, order, at

    def value(self, t):
        self.at += -self.at % lined_up(t)
        c = t[0]
        if c in FIXED:
            v, = struct.unpack_from(self.order + FIXED[c][0], self.data, self.at)
            self.at += FIXED[c][1]
            return bool(v) if c == "b" else v
        if c in "sog":
            n = self.value("y" if c == "g" else "u")
            v = bytes(self.data[self.at:self.at + n])
            self.at += n + 1
            return v
        if c == "v":
            sig = self.value("g").decode()
            return sig, self.value(sig)
        if c == "a":
            n, inner = self.value("u"), t[1:]
            self.at += -self.at % lined_up(inner)
            end, out = self.at + n, []
            while self.at < end:
                out.append(self.value(inner))
            return out
        return tuple(self.value(m) for m in types(t[1:-1]))


class Bus:
    """The system's bus, asked one thing at a time."""

    def __init__(self, wait=WAIT):
        self.end, self.serial, self.left = time.monotonic() + wait, 0, b""
        where = os.environ.get("DBUS_SYSTEM_BUS_ADDRESS", "")
        path = where.split("path=", 1)[1].split(",")[0].split(";")[0] if "path=" in where else BUS_AT
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        try:
            self.s.settimeout(5)
            self.s.connect(path)
            self.s.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n")
            said = b""
            while not said.endswith(b"\r\n"):
                got = self.s.recv(256)
                if not got:
                    break
                said += got
            if not said.startswith(b"OK "):
                raise BusError("the bus won't have it")
            self.s.sendall(b"BEGIN\r\n")
            self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello")
        except OSError as ex:
            self.s.close()
            raise BusError(f"the bus isn't there: not provided by any ({ex.strerror or ex})") from ex
        except BusError:
            self.s.close()
            raise

    def close(self):
        self.s.close()

    def take(self, n):
        while len(self.left) < n:
            left = self.end - time.monotonic()
            if left <= 0:
                raise BusError("Connection timed out")
            self.s.settimeout(left)
            try:
                got = self.s.recv(65536)
            except TimeoutError as ex:
                raise BusError("Connection timed out") from ex
            if not got:
                raise BusError("Connection reset by peer")
            self.left += got
        out, self.left = self.left[:n], self.left[n:]
        return out

    def call(self, to, path, face, name, sig="", args=()):
        """(its reply's signature, [its values])."""
        self.serial += 1
        body = bytearray()
        for t, v in zip(types(sig), args):
            pack(body, t, v)
        fields = [(1, ("o", path)), (2, ("s", face)), (3, ("s", name)), (6, ("s", to))]
        if sig:
            fields.append((8, ("g", sig)))
        head = bytearray(struct.pack("<cBBBII", b"l", 1, 2, 1, len(body), self.serial))   # (2: nothing started for it)
        pack(head, "a(yv)", fields)
        head += bytes(-len(head) % 8)
        self.s.settimeout(5)
        self.s.sendall(bytes(head + body))
        while True:
            first = self.take(16)
            order = "<" if first[:1] == b"l" else ">"
            kind = first[1]
            size, _, fsize = struct.unpack_from(order + "III", first, 4)
            rest = self.take(fsize + -fsize % 8 + size)
            f = {code: v for code, (_, v) in Read(first + rest, order, 12).value("a(yv)")}
            if kind not in (2, 3) or f.get(5) != self.serial:   # (a signal, or another's: not this one's reply)
                continue
            sig = f.get(8, b"").decode()
            read = Read(rest[fsize + -fsize % 8:], order)
            values = [read.value(t) for t in types(sig)]
            if kind == 2:
                return sig, values
            err = f.get(4, b"").decode()
            if err in NOBODY:
                raise BusError(f"The name {to} was not provided by any .service files")
            raise BusError(values[0].decode("utf-8", "replace") if sig[:1] == "s" else err)


# ---- as busctl says it ----------------------------------------------------------------------------------------------
def escaped(b):
    """A string's bytes as busctl writes them, between quotes (C's escapes; what isn't plain ASCII, in octal)."""
    return "".join("\\" + ESC[c] if c in ESC else chr(c) if 32 <= c < 127 else f"\\{c:03o}" for c in b)


def words(t, v):
    """A value, in the words busctl writes it with."""
    c = t[0]
    if c in "sog":
        return ['"' + escaped(v) + '"']
    if c == "b":
        return ["true" if v else "false"]
    if c == "d":
        return [f"{v:g}"]
    if c in FIXED:
        return [str(v)]
    if c == "v":
        return [v[0]] + words(*v)
    if c == "a":
        return [str(len(v))] + [w for x in v for w in words(t[1:], x)]
    return [w for m, x in zip(types(t[1:-1]), v) for w in words(m, x)]


def as_json(t, v):
    """...and as its --json has it."""
    c = t[0]
    if c in "sog":
        return v.decode("utf-8", "replace")
    if c in FIXED:
        return v
    if c == "v":
        return {"type": v[0], "data": as_json(*v)}
    if c == "a" and t[1] == "{":
        k, inner = types(t[2:-1])
        return {str(as_json(k, a)): as_json(inner, b) for a, b in v}
    if c == "a":
        return [as_json(t[1:], x) for x in v]
    return [as_json(m, x) for m, x in zip(types(t[1:-1]), v)]


def given(t, word):
    """What's said on the command line, as a value of a plain type."""
    if t == "b":
        return word.lower() in ("true", "yes", "1", "on")
    if t == "d":
        return float(word)
    if t in FIXED:
        return int(word, 0)
    if t in "sog":
        return word
    raise ValueError(t)


def ask(args, wait=WAIT):
    """What `busctl ARGS` would do: (how it ends, what it says, its errors)."""
    how, rest = "", []
    for a in args:
        if a.startswith("--timeout="):
            wait = float(a[10:].rstrip("s"))
        elif a.startswith("--json="):
            how = a[7:]
        elif a.startswith("--") and not rest:
            pass
        else:
            rest.append(a)
    verb, rest = (rest[0], rest[1:]) if rest else ("", [])
    shapes = {"call": 4, "get-property": 4, "set-property": 6}
    if verb not in shapes or len(rest) < shapes[verb]:
        return 1, "", "This is Pietato's own busctl: call, get-property and set-property, no more.\n"
    to, path, face, name = rest[:4]
    what = {"call": "Call failed: ", "get-property": f"Failed to get property {name} on interface {face}: ",
            "set-property": f"Failed to set property {name} on interface {face}: "}[verb]
    bus = None
    try:
        sig = rest[4] if len(rest) > 4 else ""
        values = [given(t, w) for t, w in zip(types(sig), rest[5:])] if verb != "get-property" else []
        if verb != "get-property" and len(values) != len(types(sig)):
            raise ValueError("too few values")
        bus = Bus(wait)
        if verb == "call":
            sig, got = bus.call(to, path, face, name, sig, values)
        elif verb == "get-property":
            _, ((sig, one),) = bus.call(to, path, PROPS, "Get", "ss", (face, name))
            got = [one]
        else:
            bus.call(to, path, PROPS, "Set", "ssv", (face, name, (sig, values[0])))
            return 0, "", ""
    except (BusError, OSError, ValueError, IndexError, KeyError, struct.error) as ex:
        return 1, "", f"{what}{ex}\n"
    finally:
        if bus is not None:
            bus.close()
    if not sig:
        return 0, "", ""
    if how:
        data = [as_json(t, v) for t, v in zip(types(sig), got)]
        return 0, json.dumps({"type": sig, "data": data if verb == "call" else data[0]}) + "\n", ""
    return 0, " ".join([sig] + [w for t, v in zip(types(sig), got) for w in words(t, v)]) + "\n", ""


if __name__ == "__main__":
    rc, out, err = ask(sys.argv[1:])
    sys.stdout.write(out)
    sys.stderr.write(err)
    sys.exit(rc)
BRICKBUS
  chmod 755 "$BRICK_LIB/brick_bus.py"
  ln -sfn brick_bus.py "$BRICK_LIB/busctl"             # (its name, for whatever looks for one)
  cat > "$BRICK_LIB/sound.conf" <<'BRICKSOUND'
# Pietato's sound on a TrimUI Brick Pro (setup.sh put this here; brick.py, beside it, has ALSA read it after its own).
# ALSA's usual way to the card (default: its plug, straight to the card), with the card always run as music runs it:
# 44,100 samples a second, two channels, 16 bits. Whatever plays (a video's 48,000, a game's 32,768) is made that
# on its way there.
pcm.!default {
    @args [ CARD ]
    @args.CARD {
        type string
        default {
            @func getenv
            vars [ ALSA_PCM_CARD ALSA_CARD ]
            default {
                @func refer
                name defaults.pcm.card
            }
        }
    }
    type plug
    slave {
        pcm {
            type hw
            card $CARD
        }
        rate 44100
        channels 2
        format S16_LE
    }
}
BRICKSOUND
  if ! brick_spruce; then return 0; fi           # (Debian's the Brick's own system: nothing of spruce's to put it in)
  if [ ! -d /mnt/SDCARD/App ]; then
    echo "(There's no /mnt/SDCARD/App here, so it's not in spruce's Apps menu. Start it with: systemctl start pitato)"
    return 0
  fi
  # what starts this Debian (debian.sh), kept with the app, so moving the one you have doesn't stop it
  for d in /mnt/SDCARD/Projects/debian "$BRICK_APP" /mnt/SDCARD/debian /mnt/SDCARD/Projects /mnt/SDCARD/App/*; do
    if [ -f "$d/debian.sh" ]; then f="$d/debian.sh"; break; fi
  done
  if [ -z "$f" ]; then
    echo "(Couldn't find debian.sh on the SD card, so Pietato isn't in spruce's Apps menu. Put it in"
    echo " /mnt/SDCARD/Projects/debian, then run setup.sh again.)"
    return 0
  fi
  install -d "$BRICK_APP"
  if [ "$f" != "$BRICK_APP/debian.sh" ]; then cat "$f" > "$BRICK_APP/debian.sh"; fi
  cat > "$BRICK_APP/launch.sh" <<LAUNCH
#!/bin/sh
# Pietato, from spruce's Apps menu (its setup.sh put this here). What it says goes in pietato.log, beside this.
cd "\$(dirname "\$0")" || exit 1
exec sh ./debian.sh $BRICK_LIB/run > ./pietato.log 2>&1
LAUNCH
  cat > "$BRICK_APP/config.json" <<'CONF'
{
  "label": "Pietato",
  "icon": "icon.png",
  "launch": "launch.sh",
  "description": "Music, radio, videos, games and your house"
}
CONF
  python3 - "$BRICK_APP/icon.png" <<'ICON' || true
import sys
from PIL import Image, ImageDraw, ImageFont
k = 4
im = Image.new("RGBA", (160 * k, 160 * k), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle((8 * k, 8 * k, 152 * k, 152 * k), 34 * k, fill=(243, 156, 64, 255))
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 104 * k)
d.text((82 * k, 80 * k), "P", font=font, fill=(255, 255, 255, 255), anchor="mm")
im.resize((160, 160), Image.LANCZOS).save(sys.argv[1])
ICON
  echo "It's in spruce's menu: Apps > Pietato."
}
brick_how() {      # how to open it, at the end
  local ip
  ip="$(hostname -I 2> /dev/null | awk '{print $1}')"
  if [ -z "$ip" ]; then ip="its address"; fi
  if [ -f "$BRICK_APP/launch.sh" ]; then
    echo "Open it on the Brick: Apps > Pietato. Hold MENU and press left to go back to spruce."
    echo "If it goes straight back, $BRICK_APP/pietato.log says why."
  elif ! brick_spruce; then
    if [ -d /opt/brick ]; then                   # (a Debian card made for the Brick: START opens Pietato in it, now)
      echo "Open it on the Brick: press START in its terminal."
    else
      echo "Open it on the Brick: type  systemctl start pitato"
    fi
    echo "Hold MENU and press left to close it. If it closes by itself, /run/pietato-brick/log says why."
  fi
  echo "While it's on, open  http://$ip:5432  on your phone or computer"
  echo "to see its screen, work it with a remote, and add files."
}


# --------------------------------------------------------------------------
# the camera server (camera.py, port 5433): this Pi's camera, for Pietato's Camera tab on another Pi
install_camera() {
  if [ "$BRICK" = yes ]; then
    echo "The camera server needs systemd, which there isn't on the $BRICK_NAME."
    exit 1
  fi
  step "Installing the camera server (this Pi's camera, port 5433)"
  apt-get update
  apt-get install -y ffmpeg v4l-utils python3
  if ! command -v rpicam-vid > /dev/null && ! command -v libcamera-vid > /dev/null \
      && LC_ALL=C apt-cache policy rpicam-apps-lite 2> /dev/null | grep -q '^ *Candidate: [^(]'; then
    apt-get install -y rpicam-apps-lite || echo "(Couldn't install rpicam-apps-lite: a camera module won't work.)"
  fi
  install -d /usr/local/share/pitato
  install -m 644 "$HERE/pitato/camera.py" /usr/local/share/pitato/camera.py
  settings_folder camera-server.txt
  usermod -aG video "$USER_NAME" || true
  if [ -f /etc/systemd/system/gpi-camera.service ]; then     # (by the name it had before Pietato's)
    systemctl disable --now gpi-camera 2>/dev/null || true
    rm -f /etc/systemd/system/gpi-camera.service /usr/local/share/gpi-media/camera.py
    rmdir /usr/local/share/gpi-media 2>/dev/null || true
  fi
  cat > /etc/systemd/system/pitato-camera.service <<CAMSVC
[Unit]
Description=Pietato camera server: this Pi's camera on the network (port 5433)
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
SupplementaryGroups=video
WorkingDirectory=$USER_HOME
Environment="PITATO_STATIC=$UNIT_STATIC"
ExecStart=/usr/bin/python3 /usr/local/share/pitato/camera.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
CAMSVC
  systemctl daemon-reload
  systemctl enable pitato-camera
  systemctl restart pitato-camera || true
}

# --camera: this Pi only shares its camera
if [ "$CAMERA" = yes ]; then
  if [ ! -f "$HERE/pitato/camera.py" ]; then
    echo "pitato/camera.py isn't here. Run this from the Pietato folder."
    exit 1
  fi
  install_camera
  echo
  echo "Done. On Pietato's Camera tab, add this Pi:  $(hostname -I 2>/dev/null | awk '{print $1}')"
  echo "It also shows up there by itself, under On your network."
  echo "To see the picture in a browser:  http://$(hostname).local:5433"
  exit 0
fi

for f in pitato.py pitato/app.py pitato/webui.py templates/index.html; do
  if [ ! -f "$HERE/$f" ]; then
    echo "$f isn't here. Run this from the Pietato folder."
    exit 1
  fi
done

# --------------------------------------------------------------------------
# An update that changed nothing but Pietato's own files (most do: its Python, its pictures and sounds, the web page,
# Housewalk; or what's never put in at all: the docs, the tests): just those are put in again, and only Pietato needs
# starting again, not the Pi. Far quicker than the whole of setup.sh (every package looked at again, and every
# emulator) and a restart. Only when System > Update software asks for it (PIETATO_UPDATE_QUICK: a file to make, to say
# that's what was done), on a Pi set up before, by the version git says was put in last. Anything else changed since
# (setup.sh itself; native and patches, which it builds from; a file it doesn't know), in the versions or by hand in
# this folder, or anything not as expected: the whole of it, as ever. So is  sudo bash setup.sh --update  by hand.
quick_update() {   # true when just Pietato's own files need putting in again
  local was now changed mine f git_=(git -c safe.directory='*' -C "$HERE")
  [ "$UPDATE" = yes ] && [ -n "${PIETATO_UPDATE_QUICK:-}" ] || return 1
  [ -d "$HERE/.git" ] && command -v git > /dev/null 2>&1 || return 1
  [ -f /etc/systemd/system/pitato.service ] && [ -f /etc/systemd/system/pitato-web.service ] \
    && [ -d /usr/local/share/pitato/pitato ] && [ -f /usr/local/bin/pitato.py ] || return 1
  was="$(cat /var/lib/pitato/installed-commit 2> /dev/null)" || return 1
  [[ "$was" =~ ^[0-9a-f]{40,64}$ ]] || return 1
  "${git_[@]}" cat-file -e "$was^{commit}" 2> /dev/null || return 1
  now="$("${git_[@]}" rev-parse HEAD 2> /dev/null)" || return 1
  changed="$("${git_[@]}" diff --name-only --no-renames "$was" "$now" 2> /dev/null)" || return 1
  # (...and what's been changed in this folder by hand since, in files git knows. Just looked at: as root, git
  # mustn't write anything of its own here)
  mine="$("${git_[@]}" --no-optional-locks diff --name-only --no-renames HEAD 2> /dev/null)" || return 1
  while IFS= read -r f; do
    case "$f" in
      "") ;;
      pitato.py|pitato/*|templates/*|static/fonts/*|housewalk/*) ;;           # (put in again, below)
      trimui-brick-pro/setup.sh) if [ "$BRICK" = yes ]; then return 1; fi ;;      # (a Brick's own: the whole of it)
      docs/*|tests/*|licenses/*|image/*|esp32/*|trimui-brick-pro/*|.github/*) ;;   # (never put in)
      README.md|LICENSE|THIRD-PARTY-LICENSES.md|.gitignore) ;;
      start.sh|stop.sh|uninstall.sh) ;;                                       # (run from the Pietato folder)
      *) return 1 ;;
    esac
  done <<< "$changed"$'\n'"$mine"
  return 0
}
if quick_update; then
  step "Putting in Pietato's own files (nothing else has changed since the version put in last)"
  put_app_files
  put_web_files
  sync                               # (on the card, before it's noted as put in)
  install -d /var/lib/pitato
  git -c safe.directory='*' -C "$HERE" rev-parse HEAD > /var/lib/pitato/installed-commit.new
  mv -f /var/lib/pitato/installed-commit.new /var/lib/pitato/installed-commit
  sync
  systemctl restart pitato-web || true
  : > "$PIETATO_UPDATE_QUICK"        # (Update software: Pietato starts again, not the Pi)
  echo
  echo "All set: Pietato's own files are in. Pietato starts again with them."
  exit 0
fi

if [ -d /boot/firmware ]; then BOOT=/boot/firmware; else BOOT=/boot; fi
CONFIG="$BOOT/config.txt"
MODEL="$(tr -d '\0' 2> /dev/null < "${PITATO_MODEL_FILE:-/proc/device-tree/model}" || true)"   # (none where an
                                                                                                # image is made)
# a computer of your own (Intel or AMD, with Ubuntu or Debian) rather than a Pi: no config.txt, no GPi Case, and every
# emulator
PC=no
if [[ "$MODEL" != *"Raspberry Pi"* ]] && [ ! -f "$CONFIG" ] && [ "$IMAGE" != yes ]; then
  case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in
    amd64|x86_64) PC=yes ;;
  esac
fi
# an RK3326 handheld (the R36S and its kind, on dArkOS: Debian's ArkOS), from its device tree as Pietato tells it
# (pitato/handheld.py): its own gamepad, screen and battery, dArkOS's own emulators, no config.txt and no GPi Case
HANDHELD=no
HANDHELD_NAME=""
HANDHELD_FRONT="dArkOS's EmulationStation"     # (what plays the games Pietato doesn't, there)
if [ "$PC" != yes ] && [ "$IMAGE" != yes ] && tr '\0' '\n' 2> /dev/null \
     < "${PITATO_COMPATIBLE_FILE:-/proc/device-tree/compatible}" | grep -qx 'rockchip,rk3326'; then
  HANDHELD=yes
  HANDHELD_NAME="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from pitato.handheld import nice_name
print(nice_name(sys.argv[2]))' "$HERE" "$MODEL" 2> /dev/null || true)"
  HANDHELD_NAME="${HANDHELD_NAME:-RK3326 handheld}"
fi
if [ "$BRICK" = yes ]; then      # (a TrimUI Brick Pro: a handheld too. Where spruce runs it, spruce is in dArkOS's
  PC=no HANDHELD=yes HANDHELD_NAME="$BRICK_NAME" HANDHELD_FRONT="spruce"       # place; else nothing is)
  if ! brick_spruce; then HANDHELD_FRONT=""; fi
fi
if [ "$PC" = yes ]; then MACHINE=computer; elif [ "$HANDHELD" = yes ]; then MACHINE=handheld; else MACHINE=Pi; fi
                                                                    # (what to leave on while it works)
# A system that starts in a desktop, which would cover Pietato on the screen: a PC whose start-up target is the
# graphical one; anything else whose is, with a display manager to start (a board of another make's own system,
# Raspberry Pi OS with its desktop: one with no desktop can name that target too, as Debian does till it's told
# otherwise). Not an RK3326 handheld (dArkOS starts EmulationStation its own way), nor an image being made.
STARTS_IN_DESKTOP=no
if [ "$HANDHELD" != yes ] && [ "$IMAGE" != yes ] && [ "$(systemctl get-default 2>/dev/null)" = graphical.target ] \
   && { [ "$PC" = yes ] || [ -e /etc/systemd/system/display-manager.service ]; }; then
  STARTS_IN_DESKTOP=yes
fi
os_field() {       # os_field NAME: os-release's (ID: ubuntu, or debian, as Raspberry Pi OS's is too; VERSION_CODENAME)
  sed -n "s/^$1=//p" "${PITATO_OS_RELEASE:-/etc/os-release}" 2> /dev/null | tr -d '"' | head -n 1
}
OS_ID="$(os_field ID)"

# What was left out (Custom, or --without), kept for the next time it's run (Update software too): --default puts it
# all back. An SD card image has everything
SETUP_CONF=/var/lib/pitato/setup.conf
KEEP_LOGIN=/var/lib/pitato/keep-login     # (--login is remembered for the next time it's run)
clean_parts() {    # clean_parts WORDS: the parts' names among them, once each
  local p out=""
  for p in $PARTS; do
    case " ${1//,/ } " in *" $p "*) out="$out $p" ;; esac
  done
  echo "${out# }"
}
SAVED=no
if [ -f "$SETUP_CONF" ]; then SAVED=yes; fi
LEAVE_OUT="$(clean_parts "$(sed -n 's/^leave_out *= *//p' "$SETUP_CONF" 2> /dev/null | head -n 1)")"
if [ "$IMAGE" = yes ] || [ "$MODE" = default ]; then LEAVE_OUT=""; fi
if [ -n "$WITHOUT" ]; then LEAVE_OUT="$(clean_parts "$WITHOUT")"; fi
darkos_has() {     # darkos_has CORE...: an RK3326 handheld's dArkOS has all these emulators already (nothing to build)
  local c
  [ -n "${DARKOS_CORES:-}" ] || return 1
  for c in "$@"; do [ -f "$DARKOS_CORES/${c}_libretro.so" ] || return 1; done
}
wanted() {         # wanted PART: it goes in (it wasn't left out)
  case " $LEAVE_OUT " in *" $1 "*) return 1 ;; esac
  return 0
}
left_out() {       # left_out PART WHAT: said, when it's left out
  echo "(Left out: $2. $AGAIN --default puts everything in.)"
}

# Until it's done, a shutdown asked for gently (a Pi 5's power button, the GPi Case's switch, poweroff without
# sudo) waits. Nothing can stop a pulled plug, so it says to leave the Pi on. If it stops early (an error, Ctrl+C),
# it says so, and clears away the emulator it was partway through building
FINISHED=no
BUILDING=""        # (that emulator's folder in /var/tmp)
HOLD=""
if command -v systemd-inhibit > /dev/null 2>&1; then
  systemd-inhibit --what=shutdown:sleep:handle-power-key --mode=block --who="Pietato setup" \
    --why="Setting up Pietato: leave the $MACHINE on until it says All set" \
    bash -c 'while kill -0 "$1" 2> /dev/null; do sleep 2; done' _ "$$" > /dev/null 2>&1 &   # (ends with setup.sh)
  HOLD=$!
fi
BRICK_AWAKE=no      # (where spruce runs the Brick, it turns it off when no button's pressed for a while: told not to)
if [ "$BRICK" = yes ] && brick_spruce; then
  brick_host "/bin/sh /mnt/SDCARD/spruce/scripts/long_task.sh start Pietato" > /dev/null 2>&1 && BRICK_AWAKE=yes
fi
SHOW=""            # (setup's own screen, drawing what it does: pitato/wizard.py's, on a terminal)
ANSWERS=""
show_end() {       # its last words drawn, before anything else is
  if [ -n "$SHOW" ]; then
    echo "@@end"
    exec 1>&3 2>&4
    local i=0
    while kill -0 "$SHOW" 2> /dev/null && [ "$i" -lt 100 ]; do sleep 0.1; i=$((i + 1)); done
    SHOW=""
  fi
  if [ -n "$ANSWERS" ]; then rm -f "$ANSWERS"; ANSWERS=""; fi
}
let_go() {
  if [ "${BRICK_AWAKE:-no}" = yes ]; then
    BRICK_AWAKE=no
    brick_host "/bin/sh /mnt/SDCARD/spruce/scripts/long_task.sh end Pietato" > /dev/null 2>&1 || true
  fi
  if [ -n "$HOLD" ]; then
    kill "$HOLD" 2> /dev/null || true
    wait "$HOLD" 2> /dev/null || true
    HOLD=""
  fi
}
on_exit() {
  [ "$BASHPID" = "$$" ] || return 0
  set +e
  stop_spin
  let_go
  if [ -n "$SWAPPED" ]; then swapoff "$SWAPPED" 2>/dev/null; rm -f "$SWAPPED"; fi   # (a build's swap file)
  if [ -n "$BUILDING" ]; then rm -rf "$BUILDING"; fi
  if [ "$FINISHED" != yes ]; then
    echo
    echo "setup.sh stopped before it was done. Run  $AGAIN  again to finish."
  fi
  show_end
}
trap on_exit EXIT
trap 'exit 130' INT      # (Ctrl+C stops it, even when what was running when you pressed it took it in its stride)


# --------------------------------------------------------------------------
# a GPi Case needs its own screen and sound settings (the 2W's, or the GPi Case 2's); any other Pi uses HDMI
CM4=no          # a Compute Module 4 (not a 4S): what the GPi Case 2 takes
case "$MODEL" in
  *"Compute Module 4 "*|*"Compute Module 4") CM4=yes ;;
esac
WAS=""          # the case it was set up for before (setup.sh's part of config.txt says): 2w, 2, or none
if grep -q '^# >>> gpi-case setup >>>' "$CONFIG" 2>/dev/null; then
  if sed -n '/^# >>> gpi-case setup >>>/,/^# <<< gpi-case setup <<</p' "$CONFIG" | grep -q '^# GPi Case 2 (CM4)'; then
    WAS=2
  else
    WAS=2w
  fi
fi
CASE2_HAND=no   # the GPi Case 2's screen set up by hand, as RetroFlag's patch sets it up (its timings in config.txt)
if grep -qE '^[[:space:]]*hdmi_timings=640 0 41 40 41 480 0 18 9 18 ' "$CONFIG" 2>/dev/null; then
  CASE2_HAND=yes
fi
BIG=no          # a Pi 4 or 5: N64, PSP, DS and Dreamcast games too (their emulators built here), and Chromium
case "$MODEL" in
  *"Pi 4"*|*"Pi 5"*|*"Compute Module 4"*|*"Compute Module 5"*) BIG=yes ;;
esac
if [ "$IMAGE" = yes ]; then  # (an image, for any Pi: made on another computer, whose own model doesn't count)
  BIG=yes
  if [ -z "$GPI" ]; then GPI=no; fi
fi
if [ "$PC" = yes ]; then     # (a PC: every emulator, and Chromium; never in a GPi Case)
  BIG=yes GPI=no CASE=""
fi
if [ "$HANDHELD" = yes ]; then   # (an RK3326 handheld: a Pi Zero 2's kind of emulators, dArkOS's own; no GPi Case)
  BIG=no GPI=no CASE=""
fi
if [ -z "$GPI" ] && [ "$UPDATE" = yes ]; then       # (as it was set up: the case's settings there, or not)
  if [ -n "$WAS" ]; then GPI=yes CASE="${CASE:-$WAS}"; else GPI=no; fi
fi
ASK_CASE=""     # the case it asks about (2w, or 2), and the answer Enter takes (ASK_YES)
ASK_YES=yes
if [ -z "$GPI" ]; then
  if [ "$WAS" = 2 ]; then                          # (set up for it before: yes, unless you say otherwise)
    ASK_CASE=2
  elif [ "$CM4" = yes ] && [ "$CASE2_HAND" = yes ]; then   # (its screen set up by hand: yes, unless you say)
    ASK_CASE=2
  elif [ "$CM4" = yes ]; then                      # (a CM4 is often on a board of its own, on HDMI: no, unless you say)
    ASK_CASE=2 ASK_YES=no
  elif [[ "$MODEL" == *"Raspberry Pi"*Zero* ]] || [ "$WAS" = 2w ]; then   # (not another make's Zero: no case takes it)
    ASK_CASE=2w
  else
    GPI=no      # the cases take a Pi Zero (the 2W) or a Compute Module 4 (the GPi Case 2)
  fi
fi
# PiSugar's Whisplay HAT on its pins (a 1.69 inch screen, a button, a light, a speaker and microphones): its screen as
# Pietato's own (Settings > Screen > HATs: Whisplay, showing Menus and games), with the Pi's SPI on for it. Asked on
# a Raspberry Pi that isn't in a GPi Case (the case has its pins); Yes to start with if Pietato's set up for one, or
# one's there (its name on the pins, or PiSugar's driver's sound card). Not asked on an update, or for an image
WHISPLAY_SEED=/var/lib/pitato/setup-settings.json   # (settings for it, for Pietato to take in as it starts: media.py)
WHISPLAY_WAS=no         # Pietato's set up for one now (its settings say so)
if python3 -c 'import json, sys
s = json.load(open(sys.argv[1])).get("settings") or {}
sys.exit(0 if s.get("lcd_board") == "Whisplay" and s.get("lcd", "Off") != "Off" else 1)' \
     /var/lib/pitato/state.json 2> /dev/null; then
  WHISPLAY_WAS=yes
fi
WHISPLAY_YES=no         # (the answer Enter takes)
if [ "$WHISPLAY_WAS" = yes ] || grep -qis whisplay "${PITATO_HAT_FILE:-/proc/device-tree/hat/product}" \
     "${PITATO_SOUND_CARDS:-/proc/asound/cards}"; then
  WHISPLAY_YES=yes
fi
SPI_ON=no               # the Pi's SPI on in config.txt already (Pietato's own part of it, or a line of yours)
if grep -qsE '^[[:space:]]*dtparam=spi=on' "$CONFIG"; then SPI_ON=yes; fi
ASK_WHISPLAY=no
if [ "$PC" = yes ] || [ "$HANDHELD" = yes ] || [ "$GPI" = yes ]; then
  WHISPLAY=keep
elif [ -z "$WHISPLAY" ]; then
  if [ "$UPDATE" = yes ] || [ "$IMAGE" = yes ] || [[ "$MODEL" != *"Raspberry Pi"* ]]; then
    WHISPLAY=keep
  else
    ASK_WHISPLAY=yes
  fi
fi
case "$MODEL" in                                   # (Neo Geo games: a Pi 2 or newer)
  *"Zero 2"*) ;;
  *Zero*|"Raspberry Pi Model"*|*"Compute Module Rev"*) NEO_OLD=yes ;;   # (the first Pis, and the Zero W: too slow)
esac
case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in armel|armv6l) NEO_OLD=yes ;; esac
if [ "$IMAGE" = yes ]; then NEO_OLD=no; fi

# an RK3326 handheld: dArkOS's own emulators (RetroArch's cores: Pietato plays games with them, nothing to build), and
# whether it starts in dArkOS's EmulationStation now (Pietato takes its place: System > EmulationStation starts it)
DARKOS_CORES=""
ES_ON=no
if [ "$HANDHELD" = yes ]; then
  for d in "$USER_HOME/.config/retroarch/cores" /home/*/.config/retroarch/cores; do
    if [ -d "$d" ]; then DARKOS_CORES="$d"; break; fi
  done
  if [ "$(systemctl is-enabled emulationstation 2> /dev/null)" = enabled ]; then ES_ON=yes; fi
fi

# Setup's own screen (pitato/wizard.py), on a terminal: the questions first, then a line for each step (all it does
# in its log). Without a terminal (Update software, an SD card image, answers piped in), or with --plain: the old way
UI=plain
if [ "$UPDATE" != yes ] && [ "$IMAGE" != yes ] && [ "$PLAIN" != yes ] && [ "${PIETATO_SETUP_UI:-}" != plain ] \
   && [ -t 0 ] && [ -t 1 ] && [ "${TERM:-dumb}" != dumb ] && [ -f "$HERE/pitato/wizard.py" ] \
   && command -v python3 > /dev/null 2>&1; then
  UI=rich
fi
if [ "$BRICK" = yes ]; then UI=plain; fi   # (setup's own screen speaks of dArkOS, and of restarting)
AUTO_AGAIN=no      # (signing in by itself picked again, after a --login)
KEEP_DESKTOP=no    # (one that starts in its desktop: left so)
REBOOT_ANS=""
if [ "$UI" = rich ]; then
  ANSWERS="$(mktemp /var/tmp/pietato-answers-XXXXXX)"
  KEPT=no
  if [ -f "$KEEP_LOGIN" ] || [ -f /var/lib/gpi-keys/keep-login ] || [ "$LOGIN" = yes ]; then KEPT=yes; fi
  rc=0
  PIETATO_W_MODEL="$MODEL" PIETATO_W_PC="$PC" PIETATO_W_BIG="$BIG" PIETATO_W_NEO_OLD="${NEO_OLD:-no}" \
    PIETATO_W_ARCH="$(dpkg --print-architecture 2>/dev/null || uname -m)" PIETATO_W_ASK_CASE="$ASK_CASE" \
    PIETATO_W_ASK_YES="$ASK_YES" PIETATO_W_GPI="$GPI" PIETATO_W_CASE="$CASE" PIETATO_W_MACHINE="$MACHINE" \
    PIETATO_W_STATIC="$STATIC" PIETATO_W_USER="$USER_NAME" PIETATO_W_HOME="$USER_HOME" \
    PIETATO_W_OS="$(os_field PRETTY_NAME)" PIETATO_W_MEM="$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)" \
    PIETATO_W_FREE="$(df -Pm "$HERE" 2> /dev/null | awk 'NR == 2 {print $4}')" PIETATO_W_SAVED="$SAVED" \
    PIETATO_W_LEAVE_OUT="$LEAVE_OUT" PIETATO_W_KEEP_LOGIN="$KEPT" PIETATO_W_DESKTOP="$STARTS_IN_DESKTOP" \
    PIETATO_W_MODE="$MODE" PIETATO_W_WITHOUT="$WITHOUT" PIETATO_W_HANDHELD="$HANDHELD_NAME" PIETATO_W_ES="$ES_ON" \
    PIETATO_W_DARKOS_CORES="$DARKOS_CORES" PIETATO_W_ASK_WHISPLAY="$ASK_WHISPLAY" PIETATO_W_WHISPLAY="$WHISPLAY" \
    PIETATO_W_WHISPLAY_YES="$WHISPLAY_YES" PIETATO_W_SPI="$SPI_ON" \
    python3 "$HERE/pitato/wizard.py" ask "$ANSWERS" || rc=$?
  answer() {       # answer KEY: the wizard's (letters, numbers and a few marks only)
    sed -n "s/^$1=//p" "$ANSWERS" 2> /dev/null | head -n 1 | tr -cd 'A-Za-z0-9 ,._:/()-'
  }
  if [ "$rc" -eq 0 ] && [ "$(answer GO)" = yes ]; then
    case "$(answer GPI)" in yes) GPI=yes ;; no) GPI=no ;; esac
    case "$(answer CASE)" in 2w) CASE=2w ;; 2) CASE=2 ;; esac
    if [ "$GPI" != yes ]; then CASE=""; fi
    case "$(answer WHISPLAY)" in yes) WHISPLAY=yes ;; no) WHISPLAY=no ;; keep) WHISPLAY=keep ;; esac
    LEAVE_OUT="$(clean_parts "$(answer LEAVE_OUT)")"
    case "$(answer AUTOLOGIN)" in no) LOGIN=yes ;; yes) if [ "$LOGIN" != yes ]; then AUTO_AGAIN=yes; fi ;; esac
    if [ "$(answer DESKTOP)" = keep ]; then KEEP_DESKTOP=yes; fi
    if [ "$(answer REBOOT)" = no ]; then REBOOT_ANS=n; else REBOOT_ANS=y; fi
  elif [ "$rc" -eq 0 ] || [ "$rc" -eq 3 ] || [ "$rc" -eq 130 ]; then   # (Not now, or Ctrl+C: nothing's changed)
    rm -f "$ANSWERS"
    FINISHED=yes
    exit 0
  else
    echo "(Setup's own screen didn't start, so it asks here instead.)"
    rm -f "$ANSWERS"
    ANSWERS="" UI=plain
  fi
fi
if [ -n "$ASK_CASE" ] && [ -z "$GPI" ]; then       # (the old way)
  if [ "$ASK_CASE" = 2w ]; then name="GPi Case 2W"; else name="GPi Case 2"; fi
  if [ "$ASK_YES" = yes ]; then
    read -r -p "Is this Pi in a RetroFlag $name? [Y/n] " ans
    if [[ "$ans" =~ ^[Nn] ]]; then GPI=no; else GPI=yes CASE=$ASK_CASE; fi
  else
    read -r -p "Is this Pi in a RetroFlag $name? [y/N] " ans
    if [[ "$ans" =~ ^[Yy] ]]; then GPI=yes CASE=$ASK_CASE; else GPI=no; fi
  fi
fi
if [ -z "$GPI" ]; then GPI=no; fi
if [ "$GPI" = yes ]; then WHISPLAY=keep; fi        # (the case has the Pi's pins)
if [ -z "$WHISPLAY" ] && [ "$ASK_WHISPLAY" = yes ]; then   # (the old way)
  if [ "$WHISPLAY_YES" = yes ]; then
    read -r -p "Is a PiSugar Whisplay HAT on this Pi? [Y/n] " ans || ans=""
    if [[ "$ans" =~ ^[Nn] ]]; then WHISPLAY=no; else WHISPLAY=yes; fi
  else
    read -r -p "Is a PiSugar Whisplay HAT on this Pi? [y/N] " ans || ans=""
    if [[ "$ans" =~ ^[Yy] ]]; then WHISPLAY=yes; else WHISPLAY=no; fi
  fi
fi
if [ -z "$WHISPLAY" ]; then WHISPLAY=keep; fi
if [ "$IMAGE" != yes ]; then                       # (what's left out, for next time: Update software too)
  install -d /var/lib/pitato
  printf '# setup.sh: what was left out (Custom, or --without), for the next time it runs (Update software too).\n# sudo bash setup.sh --default puts it all in.\nleave_out = %s\n' "$LEAVE_OUT" > "$SETUP_CONF"
fi
if [ "$UI" = rich ]; then                          # from here, its own screen draws what it does
  SETUP_LOG="${PIETATO_SETUP_LOG:-/var/log/pietato-setup.log}"     # (the tests': a log of their own)
  if [ -f "$SETUP_LOG" ]; then mv -f "$SETUP_LOG" "$SETUP_LOG.1" 2> /dev/null || true; fi
  if ! : > "$SETUP_LOG" 2> /dev/null; then SETUP_LOG=/var/tmp/pietato-setup.log; : > "$SETUP_LOG"; fi
  exec 3>&1 4>&2
  exec > >(python3 "$HERE/pitato/wizard.py" show "$SETUP_LOG" "$ANSWERS" >&3 2>&4) 2>&1
  SHOW=$!
  exec 0< /dev/null                                # (no more questions: what it runs can't wait for an answer)
  export PIETATO_PROGRESS=1 DEBIAN_FRONTEND=noninteractive
fi
if [ "$GPI" = yes ] && [ -z "$CASE" ]; then         # (--gpi: the case this Pi goes in; an image's, the 2W)
  if [ "$CM4" = yes ] && [ "$IMAGE" != yes ]; then CASE=2; else CASE=2w; fi
fi
if [ "$GPI" = yes ] && [ "$CASE" = 2 ]; then
  echo "Setting up for the GPi Case 2: its screen (or a TV, in its dock), sound and buttons."
elif [ "$GPI" = yes ]; then
  echo "Setting up for the GPi Case 2W: its screen, speaker and buttons."
elif [ "$PC" = yes ]; then
  echo "Setting up this computer. Plug in any USB or Bluetooth game controller."
elif [ "$BRICK" = yes ] && ! brick_spruce; then
  echo "Setting up for the $HANDHELD_NAME: its own screen, buttons, volume keys, battery and lights. WiFi's as it is."
elif [ "$BRICK" = yes ]; then
  echo "Setting up for the $HANDHELD_NAME: its own screen, buttons, volume keys and battery. WiFi and Bluetooth" \
    "stay spruce's."
elif [ "$HANDHELD" = yes ]; then
  echo "Setting up for the $HANDHELD_NAME: its own screen, buttons and battery, and WiFi through a USB dongle."
elif [ "$WHISPLAY" = yes ]; then
  echo "Setting up for the Whisplay HAT's screen${MODEL:+ ($MODEL)}. Plug in any USB or Bluetooth game controller."
else
  echo "Setting up for a screen on HDMI${MODEL:+ ($MODEL)}. Plug in any USB or Bluetooth game controller."
fi
if [ "$UI" = rich ]; then
  :                                                # (the questions said how long it takes)
elif [ "$PC" = yes ]; then
  echo "The first time takes a while (about an hour) as it builds the game emulators."
elif [ "$BRICK" = yes ]; then
  echo "The first time takes a while (an hour or more), as it builds some game emulators. Keep it on its charger."
elif [ "$HANDHELD" = yes ]; then
  echo "The first time takes a while (about half an hour): dArkOS has most game emulators already."
else
  echo "The first time takes a while: an hour or more on a Pi 4, as it builds the game emulators."
fi
echo "Leave the $MACHINE on until it says All set."

# --------------------------------------------------------------------------
# Debian on a PC: the SNES and Genesis emulators (Snes9x, Genesis Plus GX) are in Debian's non-free packages, which
# Raspberry Pi OS has on and a new Debian doesn't. Debian's own sources for this release get non-free beside main,
# and nothing else changes: anyone else's sources, and the rest of each line, stay as they are. If apt can't read
# them then, they go back as they were.
apt_has() {        # apt_has PACKAGE: there to install (or put in already)
  LC_ALL=C apt-cache policy "$1" 2> /dev/null | grep -q '^ *Candidate: [^(]'
}
NON_FREE_AWK=$(cat <<'AWK'
# (setup.sh's: -v code=trixie, and -v deb822=1 for a .sources file)
function debian(uri) {                     # Debian's own archive (or a mirror of it), or its security archive
  sub(/\/+$/, "", uri)
  return uri !~ /^cdrom:/ && (uri ~ /\/debian(-security)?$/ || uri ~ /\/debian(-security)?\.list$/)
}
function ours(suite) {                     # this release's: trixie, trixie-updates, trixie-security...
  sub(/\/+$/, "", suite)
  return suite == code || suite == "stable" || index(suite, code "-") == 1 || index(suite, "stable-") == 1
}
function has(list, word,    n, w, i) {     # (a comment after the list left out)
  sub(/#.*/, "", list)
  n = split(list, w, /[ \t]+/)
  for (i = 1; i <= n; i++) if (w[i] == word) return 1
  return 0
}
function non_free(list,    t) {            # " main non-free-firmware": " main non-free non-free-firmware"
  t = " " list " "
  if (!match(t, /[ \t]main[ \t#]/)) return list
  t = substr(t, 1, RSTART + 4) " non-free" substr(t, RSTART + 5)
  return substr(t, 2, length(t) - 2)
}
function stanza(    i, k, v, p, uris, suites, comps, at, on, n, w, j, u, s) {   # (a .sources file's, as it ends)
  uris = suites = comps = ""; at = 0; on = 1
  for (i = 1; i <= nb; i++) {
    p = index(buf[i], ":")
    if (buf[i] ~ /^[ \t#]/ || p == 0) continue          # (a comment, or a field's next line: a key's)
    k = tolower(substr(buf[i], 1, p - 1)); v = substr(buf[i], p + 1)
    if (k == "uris") uris = v
    else if (k == "suites") suites = v
    else if (k == "components") { comps = v; at = i }
    else if (k == "enabled" && tolower(v) ~ /^[ \t]*(no|false|0)[ \t]*$/) on = 0
  }
  u = s = 0
  n = split(uris, w, /[ \t]+/); for (j = 1; j <= n; j++) if (w[j] != "" && debian(w[j])) u = 1
  n = split(suites, w, /[ \t]+/); for (j = 1; j <= n; j++) if (w[j] != "" && ours(w[j])) s = 1
  if (on && at && u && s && has(comps, "main") && !has(comps, "non-free")) {
    p = index(buf[at], ":")
    buf[at] = substr(buf[at], 1, p) non_free(substr(buf[at], p + 1))
  }
  for (i = 1; i <= nb; i++) print buf[i]
  nb = 0
}
deb822 && /^[ \t]*$/ { stanza(); print; next }
deb822 { buf[++nb] = $0; next }
/^[ \t]*deb(-src)?[ \t]/ {                 # deb [options] address suite components
  match($0, /^[ \t]*deb(-src)?[ \t]+/)
  head = substr($0, 1, RLENGTH); rest = substr($0, RLENGTH + 1)
  if (substr(rest, 1, 1) == "[") {
    p = index(rest, "]")
    if (p == 0) { print; next }
    head = head substr(rest, 1, p); rest = substr(rest, p + 1)
  }
  if (match(rest, /^[ \t]*[^ \t#]+[ \t]+[^ \t#]+/)) {
    where = substr(rest, 1, RLENGTH); comps = substr(rest, RLENGTH + 1)
    t = where; sub(/^[ \t]+/, "", t); split(t, w, /[ \t]+/)
    if (debian(w[1]) && ours(w[2]) && has(comps, "main") && !has(comps, "non-free")) {
      print head where non_free(comps); next
    }
  }
}
{ print }
END { if (deb822) stanza() }
AWK
)
debian_non_free() {   # non-free on in Debian's own sources for this release: the files changed, or 1 if none
  local code f kind keep changed=""
  code="$(os_field VERSION_CODENAME)"
  if [ -z "$code" ]; then return 1; fi
  keep="$(mktemp -d /var/tmp/pietato-apt-XXXXXX)" || return 1
  for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; do
    [ -f "$f" ] || continue
    case "$f" in *.sources) kind=1 ;; *) kind=0 ;; esac
    awk -v code="$code" -v deb822="$kind" "$NON_FREE_AWK" "$f" > "$keep/new" || continue
    if ! awk 1 "$f" | cmp -s - "$keep/new"; then
      cp -p "$f" "$keep/$(echo "$f" | tr / _)"       # (as it was)
      cat "$keep/new" > "$f"                       # (its owner and permissions kept)
      changed="$changed $f"
    fi
  done
  if [ -z "$changed" ]; then rm -rf "$keep"; return 1; fi
  echo "Non-free is on now in:$changed"
  if ! apt-get update; then                        # (back as they were)
    for f in $changed; do cp -p "$keep/$(echo "$f" | tr / _)" "$f"; done
    rm -rf "$keep"
    apt-get update || true
    return 1
  fi
  rm -rf "$keep"
}

if [ "$BRICK" = yes ]; then    # (before anything asks systemctl; and a bare Debian's packages would ask for a keyboard)
  export DEBIAN_FRONTEND=noninteractive
  brick_systemctl
fi
step "Installing packages"
doing "Updating package lists"
apt-get update
if { [ "$PC" = yes ] || [ "$BRICK" = yes ]; } && [ "$OS_ID" = debian ] && ! apt_has libretro-snes9x; then
  doing "Turning on Debian's non-free packages"
  echo "Turning on Debian's non-free packages: the SNES and Genesis emulators are there."
  debian_non_free || echo "(Couldn't turn on Debian's non-free packages: SNES and Genesis games won't start. Add" \
    "non-free after main in Debian's sources in /etc/apt, then run setup.sh again.)"
fi
# (kbd: chvt, to change the screen over; openssl: the web page's secure page)
doing "What Pietato needs"
if [ "$BRICK" = yes ]; then     # (Bluetooth's further on; and no hotspot: the WiFi's its own system's, or spruce's)
  apt-get install -y python3-evdev python3-pil python3-numpy fonts-dejavu-core \
    mplayer poppler-utils iw evtest python3-flask alsa-utils ffmpeg kbd openssl procps hostname
else
apt-get install -y python3-evdev python3-pil python3-numpy fonts-dejavu-core \
  mplayer poppler-utils iw evtest device-tree-compiler python3-flask alsa-utils ffmpeg bluez kbd openssl
fi
if [ "$BRICK" = yes ]; then
  :                                                 # (nothing to run avahi there: the web page by its address)
elif [ "$PC" = yes ] || [ "$HANDHELD" = yes ]; then   # (NAME.local, for the web page, as on a Pi: Ubuntu's and
                                                    # Debian's servers haven't it, nor has dArkOS)
  apt-get install -y avahi-daemon || echo "(Couldn't install avahi-daemon: open the web page by its address.)"
fi
# Settings > WiFi > Hotspot: NetworkManager hands out the addresses on it with dnsmasq's (most systems have it already)
if [ "$BRICK" != yes ]; then           # (no hotspot on a Brick: its WiFi isn't Pietato's to set up)
apt-get install -y dnsmasq-base || echo "(Couldn't install dnsmasq-base: Settings > WiFi > Hotspot may not turn on.)"
fi
# a USB camera (v4l2-ctl: its sizes, and turning one that turns) and a USB microphone (Vosk needs libatomic); a
# camera module on a Pi's ribbon: Raspberry Pi OS's rpicam-vid and rpicam-still, if they aren't there already
doing "What a camera and microphone need"
apt-get install -y v4l-utils libatomic1 || echo "(Couldn't install v4l-utils or libatomic1: a USB camera or microphone may not work.)"
if [ "$PC" != yes ] && [ "$HANDHELD" != yes ] && ! command -v rpicam-vid > /dev/null \
    && ! command -v libcamera-vid > /dev/null && apt_has rpicam-apps-lite; then
  apt-get install -y rpicam-apps-lite || echo "(Couldn't install rpicam-apps-lite: a camera module won't work.)"
fi
# Settings > AirPlay: a phone's sound through Pietato, which runs Shairport Sync itself (pitato/airplay.py), so its own
# service stays off. One you'd set up before Pietato is yours: it's left as it is, and Pietato's AirPlay stays off
airplay_in() {
  if command -v shairport-sync > /dev/null 2>&1; then return 0; fi
  systemctl mask shairport-sync > /dev/null 2>&1 || true        # (so it isn't started as it's put in)
  apt-get install -y shairport-sync || echo "(Couldn't install shairport-sync: no AirPlay.)"
  systemctl unmask shairport-sync > /dev/null 2>&1 || true
  systemctl disable --now shairport-sync > /dev/null 2>&1 || true
}
doing "AirPlay"
if [ "$BRICK" = yes ]; then brick_airplay; else airplay_in; fi
# Apps' cmatrix, nyancat, htop and hollywood: Linux's own. hollywood with what its panes show, but not
# atop or plocate, which would keep running in the background
if wanted toys; then
doing "Apps' terminal toys"
apt-get install -y cmatrix || echo "(Couldn't install cmatrix: Apps' cmatrix won't start.)"
apt-get install -y nyancat || echo "(Couldn't install nyancat: Apps' nyancat won't start.)"
apt-get install -y htop || echo "(Couldn't install htop: Apps' htop won't start.)"
apt-get install -y --no-install-recommends hollywood \
  || echo "(Couldn't install hollywood: Apps' hollywood won't start.)"
apt-get install -y --no-install-recommends apg bmon bsdextrautils ccze htop jp2a moreutils speedometer tree \
  || echo "(Couldn't install some of what hollywood's panes show: it shows the rest.)"
if [ "$BRICK" = yes ]; then     # (no Linux console on its screen: they're drawn on a terminal of Pietato's own)
  apt-get install -y python3-pyte \
    || echo "(Couldn't install python3-pyte: Apps' terminal toys won't show on the screen.)"
fi
else
  left_out toys "Apps' terminal toys (cmatrix, hollywood, nyancat, cacafire, htop)"
fi
# and cacafire: libcaca's own, built here from its one source file, without its "Powered by libcaca"
CACAFIRE=373c88b9890e67bde91e6acb8f1c442e847d1203        # (libcaca 0.99.beta20: Raspberry Pi OS's own libcaca)
PROGS=/usr/local/lib/pitato
build_cacafire() {
  local tmp
  apt-get install -y build-essential curl libcaca-dev || return 1
  tmp="$(mktemp -d /var/tmp/cacafire-XXXXXX)" || return 1
  BUILDING="$tmp"
  curl -fsSL "https://raw.githubusercontent.com/cacalabs/libcaca/$CACAFIRE/src/aafire.c" -o "$tmp/aafire.c" \
    && sed -i 's/ -=\[ Powered by libcaca \]=- //' "$tmp/aafire.c" && ! grep -q 'Powered by libcaca' "$tmp/aafire.c" \
    && : > "$tmp/config.h" \
    && gcc -O2 -DLIBCACA -I"$tmp" -o "$tmp/cacafire" "$tmp/aafire.c" -lcaca -lm > "$tmp/build.log" 2>&1 \
    || { tail -n 20 "$tmp/build.log" 2> /dev/null; rm -rf "$tmp"; return 1; }
  install -d "$PROGS" && install -m 755 "$tmp/cacafire" "$PROGS/cacafire" || { rm -rf "$tmp"; return 1; }
  echo "$CACAFIRE" > "$PROGS/cacafire.version"
  rm -rf "$tmp"
}
if [ "$(cat "$PROGS/cacafire.version" 2>/dev/null)" = "$CACAFIRE" ] && [ -x "$PROGS/cacafire" ]; then
  echo "Apps' cacafire is built already."
elif wanted toys; then
  doing "Building cacafire"
  build_cacafire || echo "(Couldn't build cacafire: Apps' cacafire won't start.)"
fi
# Files > Other computers: Windows and Mac shared folders (cifs-utils, smbclient, and nmblookup in samba-common-bin
# for a PC's own name), Linux computers over SSH (sshfs). (Without questions: samba-common asks one about WINS, and
# the answer it'd take is No.)
if wanted computers; then
  doing "What opens other computers' files"
  DEBIAN_FRONTEND=noninteractive apt-get install -y cifs-utils smbclient samba-common-bin sshfs \
    || echo "(Couldn't install what opens other computers' files: Files > Other computers won't open them.)"
else
  left_out computers "what opens your other computers' files (Files > Other computers)"
fi
# the Games tab's emulators: Game Boy, Color and Advance (mGBA), NES (Nestopia), SNES (Snes9x), and Genesis (Mega
# Drive), Master System and Game Gear (Genesis Plus GX)
if wanted classic && darkos_has mgba snes9x genesis_plus_gx; then   # (an RK3326 handheld: dArkOS's own)
  echo "dArkOS's own emulators play Game Boy, NES, SNES and Genesis games: nothing to install."
elif wanted classic; then
  doing "Game Boy, NES, SNES and Genesis emulators"
  for pkg in libretro-mgba libretro-nestopia libretro-snes9x libretro-genesisplusgx; do
    apt-get install -y "$pkg" || echo "(Couldn't install $pkg: the games it plays won't start without it.)"
  done
else
  left_out classic "the Game Boy, NES, SNES and Genesis emulators"
fi
doing "Checking the game emulators"     # (each built here: a step of its own if it's to be built now)

# PlayStation: PCSX ReARMed, built here from its source (Debian doesn't have it), tuned for this Pi
PCSX_REARMED=c8816799b50388e61cfe237fe2cdbb7d8175f20a
CORES=/usr/local/lib/libretro
build_pcsx_rearmed() {
  local plat jobs tmp
  # (the system's own kind, not the kernel's: a 32-bit Raspberry Pi OS can run a 64-bit kernel)
  case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in
    arm64|aarch64)
      case "$MODEL" in
        *"Pi 4"*|*"Pi 5"*|*"Compute Module 4"*|*"Compute Module 5"*) plat=rpi4_64 ;;   # (400 and 500 too)
        *"Pi 3"*|*"Zero 2"*|*"Compute Module 3"*) plat=rpi3_64 ;;
        *) plat=unix ;;
      esac
      if [ "$BRICK" = yes ]; then plat=rpi3_64; fi        # (four Cortex-A53s, as a Pi 3 and a Zero 2 have)
      if [ "$IMAGE" = yes ]; then plat=rpi3_64; fi ;;     # (an image: the slowest 64-bit Pi's, which all run)
    armhf|armv7l|armv6l)
      case "$MODEL" in
        *"Pi 4"*|*"Pi 5"*|*"Compute Module 4"*) plat=rpi4 ;;
        *"Pi 3"*|*"Zero 2"*|*"Compute Module 3"*) plat=rpi3 ;;
        *"Pi 2"*) plat=rpi2 ;;
        *Zero*|"Raspberry Pi Model"*|*"Compute Module Rev"*) plat=rpi1 ;;   # (the first Pis, and the Zero W)
        *) plat=unix ;;
      esac ;;
    *) plat=unix ;;
  esac
  jobs=$(nproc 2>/dev/null || echo 1)
  if [ "$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)" -lt 1000 ]; then jobs=1; fi   # (a Pi Zero's 512 MB)
  apt-get install -y build-essential curl || return 1
  tmp="$(mktemp -d /var/tmp/pcsx_rearmed-XXXXXX)" || return 1      # (not /tmp: on some systems that's in memory)
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" \
      fetch_source "https://github.com/libretro/pcsx_rearmed/archive/$PCSX_REARMED.tar.gz" "$tmp" \
    && working "Building" "$tmp/build.log" make -C "$tmp" -f Makefile.libretro platform="$plat" -j"$jobs" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  install -d "$CORES" && install -m 644 "$tmp/pcsx_rearmed_libretro.so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  echo "$PCSX_REARMED" > "$CORES/pcsx_rearmed.version"
  rm -rf "$tmp"
}
if ! wanted ps1; then
  left_out ps1 "the PlayStation emulator (PCSX ReARMed)"
elif darkos_has pcsx_rearmed; then
  echo "dArkOS's own PlayStation emulator (PCSX ReARMed) is here already."
elif [ "$(cat "$CORES/pcsx_rearmed.version" 2>/dev/null)" = "$PCSX_REARMED" ] && [ -f "$CORES/pcsx_rearmed_libretro.so" ]; then
  echo "The PlayStation emulator (PCSX ReARMed) is built already."
else
  step "Building the PlayStation emulator (PCSX ReARMed): $(how_long "a few minutes, longer on a Pi Zero" "a few minutes")"
  if ! build_pcsx_rearmed; then
    echo "(Couldn't build PCSX ReARMed. Trying Debian's Beetle PSX instead: it needs scph5501.bin in"
    echo " ~/Games/BIOS, and it's too slow for a Pi Zero.)"
    apt-get install -y libretro-beetle-psx || echo "(No PlayStation emulator: PlayStation games won't start.)"
  fi
fi

# N64: Mupen64Plus-Next, built here from its source, on a Pi 4 or 5 only: it draws in 3D with their graphics
# chip (OpenGL ES 3), which older Pis don't have
MUPEN64PLUS=12edd2c74a517ff86dfa8cfc71ad75e4c10486d5
build_mupen64plus() {
  local plat arch jobs tmp mem gles=""
  # (the system's own kind, not the kernel's: a 32-bit Raspberry Pi OS can run a 64-bit kernel). A Pi 5
  # runs the Pi 4's build: the same OpenGL ES 3 drawing, without the extras it'd add. A PC: its own build,
  # drawing with OpenGL ES 3 too (media mode's way of drawing a 3D game: pitato/gpu.py)
  case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in
    arm64|aarch64) arch=aarch64; plat=rpi4_64 ;;
    armhf|armv7l) arch=arm; plat=rpi4 ;;
    amd64|x86_64) arch=x86_64; plat=unix; gles="FORCE_GLES3=1" ;;
    *) return 1 ;;
  esac
  jobs=$(nproc 2>/dev/null || echo 1)
  mem=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
  if [ "$mem" -lt 1000 ]; then jobs=1; elif [ "$mem" -lt 2000 ] && [ "$jobs" -gt 2 ]; then jobs=2; fi
  apt-get install -y build-essential curl libgles-dev libegl-dev \
    libegl-mesa0 libgl1-mesa-dri libgbm1 || return 1                      # (Mesa too, to run it)
  tmp="$(mktemp -d /var/tmp/mupen64plus-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" \
      fetch_source "https://github.com/libretro/mupen64plus-libretro-nx/archive/$MUPEN64PLUS.tar.gz" "$tmp" \
    && working "Building" "$tmp/build.log" make -C "$tmp" platform="$plat" ARCH="$arch" $gles -j"$jobs" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  install -d "$CORES" && install -m 644 "$tmp/mupen64plus_next_libretro.so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  echo "$MUPEN64PLUS" > "$CORES/mupen64plus_next.version"
  rm -rf "$tmp"
}
if [ "$BIG" = yes ] && ! wanted n64; then
  left_out n64 "the N64 emulator (Mupen64Plus-Next)"
elif [ "$BIG" = yes ]; then
  if [ "$(cat "$CORES/mupen64plus_next.version" 2>/dev/null)" = "$MUPEN64PLUS" ] \
      && [ -f "$CORES/mupen64plus_next_libretro.so" ]; then
    echo "The N64 emulator (Mupen64Plus-Next) is built already."
  else
    step "Building the N64 emulator (Mupen64Plus-Next): $(how_long "about 20 minutes on a Pi 4, less on a Pi 5" "a few minutes")"
    build_mupen64plus || echo "(Couldn't build Mupen64Plus-Next: N64 games won't start.)"
  fi
elif [ "$HANDHELD" = yes ]; then
  echo "(N64 games aren't Pietato's on the $HANDHELD_NAME${HANDHELD_FRONT:+: $HANDHELD_FRONT plays them}.)"
else
  echo "(N64 games need a Pi 4 or 5: no N64 emulator on this one.)"
fi

# PSP: PPSSPP, built here from its source, on a Pi 4 or 5 only (it draws in 3D with their graphics chip too),
# with patches/ppsspp-libretro-threads.patch (pausing, starting over and quitting made safe). Its own files (the
# PSP's fonts and so on) go beside it, in $CORES/PPSSPP
PPSSPP=v1.20.4
PPSSPP_BUILT="$PPSSPP+threads"    # (what's noted once it's built: a new patch builds it again)
ppsspp_source() {  # ppsspp_source FOLDER ARCH
  local tmp="$1" arch="$2" sha
  local -x GIT_TERMINAL_PROMPT=0     # (a question from git would wait unseen: an error instead)
  # its source, and the parts it's built from (not its tests, nor what other systems need)
  git -c advice.detachedHead=false clone -q --depth 1 --branch "$PPSSPP" https://github.com/hrydgard/ppsspp.git "$tmp/src" \
    && git -C "$tmp/src" submodule update -q --init --depth 1 --recursive -- libretro/libretro-common \
         ext/armips ext/glslang ext/SPIRV-Cross ext/rapidjson ext/zstd ext/cpu_features ext/rcheevos ext/naett \
         ext/libchdr ext/OpenXR-SDK ext/lua ext/nanosvg ext/aemu_postoffice ext/miniupnp \
    && git -C "$tmp/src" apply "$HERE/patches/ppsspp-libretro-threads.patch" \
    && sha=$(git -C "$tmp/src" ls-tree HEAD ffmpeg | awk '{print $3}') \
    || return 1
  # FFmpeg (for a game's films), ready-built for this kind of Pi: only that part of it
  git clone -q --filter=blob:none --no-checkout --depth 1 https://github.com/hrydgard/ppsspp-ffmpeg.git "$tmp/src/ffmpeg" \
    && git -C "$tmp/src/ffmpeg" sparse-checkout set --no-cone "/linux/$arch/" \
    && git -C "$tmp/src/ffmpeg" fetch -q --depth 1 origin "$sha" \
    && git -C "$tmp/src/ffmpeg" checkout -q "$sha"
}
ppsspp_make() {    # ppsspp_make FOLDER JOBS (OpenGL ES, drawn in for media mode: no X11 or Wayland)
  cmake -S "$1/src" -B "$1/build" -DCMAKE_BUILD_TYPE=Release -DLIBRETRO=ON -DUSING_GLES2=ON \
      -DUSING_X11_VULKAN=OFF -DUSE_WAYLAND_WSI=OFF -DUSE_DISCORD=OFF -DUSE_MINIUPNPC=OFF \
      -DCMAKE_DISABLE_FIND_PACKAGE_X11=ON -DCMAKE_DISABLE_FIND_PACKAGE_Wayland=ON \
    && make -C "$1/build" -j"$2" ppsspp_libretro
}
build_ppsspp() {
  local arch jobs mem tmp so
  case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in
    arm64|aarch64) arch=aarch64 ;;
    armhf|armv7l) arch=armv7 ;;
    amd64|x86_64) arch=x86_64 ;;
    *) return 1 ;;
  esac
  jobs=$(nproc 2>/dev/null || echo 1)
  mem=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
  if [ "$mem" -lt 1500 ]; then jobs=1; elif [ "$mem" -lt 3000 ] && [ "$jobs" -gt 2 ]; then jobs=2; fi
  apt-get install -y build-essential git cmake libgles-dev libegl-dev \
    libegl-mesa0 libgl1-mesa-dri libgbm1 || return 1                      # (Mesa too, to run it)
  tmp="$(mktemp -d /var/tmp/ppsspp-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" ppsspp_source "$tmp" "$arch" \
    && working "Building" "$tmp/build.log" ppsspp_make "$tmp" "$jobs" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  so="$(find "$tmp/build" -name ppsspp_libretro.so | head -n 1)"
  install -d "$CORES" && install -m 644 "$so" "$CORES/" \
    && rm -rf "$CORES/PPSSPP" && cp -r "$tmp/src/assets" "$CORES/PPSSPP" || { rm -rf "$tmp"; return 1; }
  echo "$PPSSPP_BUILT" > "$CORES/ppsspp.version"
  rm -rf "$tmp"
}
if [ "$BIG" = yes ] && ! wanted psp; then
  left_out psp "the PSP emulator (PPSSPP)"
elif [ "$BIG" = yes ]; then
  if [ "$(cat "$CORES/ppsspp.version" 2>/dev/null)" = "$PPSSPP_BUILT" ] && [ -f "$CORES/ppsspp_libretro.so" ] \
      && [ -f "$CORES/PPSSPP/compat.ini" ]; then
    echo "The PSP emulator (PPSSPP) is built already."
  else
    step "Building the PSP emulator (PPSSPP): $(how_long "about an hour on a Pi 4, 20 minutes on a Pi 5" "about 15 minutes")"
    build_ppsspp || echo "(Couldn't build PPSSPP: PSP games won't start.)"
  fi
elif [ "$HANDHELD" = yes ]; then
  echo "(PSP games aren't Pietato's on the $HANDHELD_NAME${HANDHELD_FRONT:+: $HANDHELD_FRONT plays them}.)"
else
  echo "(PSP games need a Pi 4 or 5: no PSP emulator on this one.)"
fi

# DS: melonDS, built here from its source, on a Pi 4 or 5 with the 64-bit Raspberry Pi OS: its quick way of running
# a DS's two processors (a JIT) is 64-bit ARM's, and without it the games play too slowly. It draws them itself, in
# the Pi's processor; Pi 4's build, on a Pi 5 too
MELONDS=66b5d2634cd0a79030562811e6e05f5532f800ba
melonds_source() {  # melonds_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0     # (a question from git would wait unseen: an error instead)
  git init -q "$1/src" \
    && git -C "$1/src" fetch -q --depth 1 https://github.com/libretro/melonDS.git "$MELONDS" \
    && git -C "$1/src" -c advice.detachedHead=false checkout -q FETCH_HEAD
}
build_melonds() {
  local jobs mem tmp plat=rpi4_64
  if [ "$PC" = yes ]; then plat=unix; fi            # (a PC's: melonDS's JIT for Intel and AMD)
  jobs=$(nproc 2>/dev/null || echo 1)
  mem=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
  if [ "$mem" -lt 1500 ]; then jobs=1; elif [ "$mem" -lt 3000 ] && [ "$jobs" -gt 2 ]; then jobs=2; fi
  apt-get install -y build-essential git libgles-dev || return 1
  tmp="$(mktemp -d /var/tmp/melonds-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" melonds_source "$tmp" \
    && working "Building" "$tmp/build.log" make -C "$tmp/src" platform="$plat" -j"$jobs" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  install -d "$CORES" && install -m 644 "$tmp/src/melonds_libretro.so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  echo "$MELONDS" > "$CORES/melonds.version"
  rm -rf "$tmp"
}
if [ "$BIG" = yes ]; then
  case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in
    arm64|aarch64|amd64|x86_64)
      if ! wanted nds; then
        left_out nds "the DS emulator (melonDS)"
      elif [ "$(cat "$CORES/melonds.version" 2>/dev/null)" = "$MELONDS" ] && [ -f "$CORES/melonds_libretro.so" ]; then
        echo "The DS emulator (melonDS) is built already."
      else
        step "Building the DS emulator (melonDS): $(how_long "about 10 minutes on a Pi 4, less on a Pi 5" "a few minutes")"
        build_melonds || echo "(Couldn't build melonDS: DS games won't start.)"
      fi ;;
    *) echo "(DS games need the 64-bit Raspberry Pi OS: no DS emulator on this one.)" ;;
  esac
elif [ "$HANDHELD" = yes ]; then
  echo "(DS games aren't Pietato's on the $HANDHELD_NAME${HANDHELD_FRONT:+: $HANDHELD_FRONT plays them}.)"
else
  echo "(DS games need a Pi 4 or 5: no DS emulator on this one.)"
fi

# Dreamcast: Flycast, built here from its source, on a Pi 4 or 5 only (it draws in 3D with their graphics chip,
# OpenGL ES 3). It's built for this Pi's memory pages (a Pi 5's are bigger than a Pi 4's): moved to the other
# kind, it's built again. A Dreamcast's BIOS isn't needed (Flycast has its own); dc_boot.bin in ~/Games/BIOS is
# used if it's there
FLYCAST=v2.7
flycast_source() {  # flycast_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0     # (a question from git would wait unseen: an error instead)
  local x86=""
  case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in
    amd64|x86_64|i386|i686) x86=core/deps/xbyak ;;    # (a PC's quick way of running the Dreamcast's processor)
  esac
  # its source, and the parts it's built from (not what other systems need, nor its own window and menus)
  git -c advice.detachedHead=false clone -q --depth 1 --branch "$FLYCAST" https://github.com/flyinghead/flycast.git "$1/src" \
    && git -C "$1/src" submodule update -q --init --depth 1 --recursive -- core/deps/libchdr core/deps/tinygettext \
         core/deps/asio $x86
}
flycast_make() {   # flycast_make FOLDER JOBS (OpenGL ES 3, drawn in for media mode: no Vulkan)
  cmake -S "$1/src" -B "$1/build" -DCMAKE_BUILD_TYPE=Release -DLIBRETRO=ON -DUSE_GLES=ON -DUSE_VULKAN=OFF \
      -DUSE_LUA=OFF -DUSE_OPENMP=OFF \
    && make -C "$1/build" -j"$2" flycast_libretro
}
flycast_built() {  # what's noted once it's built: the version, and the memory pages it's for
  echo "$FLYCAST pages $(getconf PAGESIZE 2>/dev/null || echo 4096)"
}
build_flycast() {
  local jobs mem tmp so
  jobs=$(nproc 2>/dev/null || echo 1)
  mem=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
  if [ "$mem" -lt 1500 ]; then jobs=1; elif [ "$mem" -lt 3000 ] && [ "$jobs" -gt 2 ]; then jobs=2; fi
  apt-get install -y build-essential git cmake libgles-dev libegl-dev \
    libegl-mesa0 libgl1-mesa-dri libgbm1 || return 1                      # (Mesa too, to run it)
  tmp="$(mktemp -d /var/tmp/flycast-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" flycast_source "$tmp" \
    && working "Building" "$tmp/build.log" flycast_make "$tmp" "$jobs" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  so="$(find "$tmp/build" -name flycast_libretro.so | head -n 1)"
  install -d "$CORES" && install -m 644 "$so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  flycast_built > "$CORES/flycast.version"
  rm -rf "$tmp"
}
if [ "$BIG" = yes ] && ! wanted dc; then
  left_out dc "the Dreamcast emulator (Flycast)"
elif [ "$BIG" = yes ]; then
  if [ "$(cat "$CORES/flycast.version" 2>/dev/null)" = "$(flycast_built)" ] && [ -f "$CORES/flycast_libretro.so" ]; then
    echo "The Dreamcast emulator (Flycast) is built already."
  else
    step "Building the Dreamcast emulator (Flycast): $(how_long "about 20 minutes on a Pi 4, less on a Pi 5" "a few minutes")"
    build_flycast || echo "(Couldn't build Flycast: Dreamcast games won't start.)"
  fi
elif [ "$HANDHELD" = yes ]; then
  echo "(Dreamcast games aren't Pietato's on the $HANDHELD_NAME${HANDHELD_FRONT:+: $HANDHELD_FRONT plays them}.)"
else
  echo "(Dreamcast games need a Pi 4 or 5: no Dreamcast emulator on this one.)"
fi

# Neo Geo Pocket and Pocket Color: Beetle NeoPop, built here from its source (Debian doesn't have it), on any Pi
NEOPOP=a50d5ac288a81f2104ddf43195a4efdd15c72227
neopop_source() {  # neopop_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0     # (a question from git would wait unseen: an error instead)
  git init -q "$1/src" \
    && git -C "$1/src" fetch -q --depth 1 https://github.com/libretro/beetle-ngp-libretro.git "$NEOPOP" \
    && git -C "$1/src" -c advice.detachedHead=false checkout -q FETCH_HEAD
}
build_neopop() {
  local jobs tmp
  jobs=$(nproc 2>/dev/null || echo 1)
  if [ "$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)" -lt 1000 ]; then jobs=1; fi   # (a Pi Zero's 512 MB)
  apt-get install -y build-essential git || return 1
  tmp="$(mktemp -d /var/tmp/neopop-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" neopop_source "$tmp" \
    && working "Building" "$tmp/build.log" make -C "$tmp/src" -j"$jobs" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  install -d "$CORES" && install -m 644 "$tmp/src/mednafen_ngp_libretro.so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  echo "$NEOPOP" > "$CORES/mednafen_ngp.version"
  rm -rf "$tmp"
}
if ! wanted ngp; then
  left_out ngp "the Neo Geo Pocket emulator (Beetle NeoPop)"
elif darkos_has mednafen_ngp; then
  echo "dArkOS's own Neo Geo Pocket emulator (Beetle NeoPop) is here already."
elif [ "$(cat "$CORES/mednafen_ngp.version" 2>/dev/null)" = "$NEOPOP" ] && [ -f "$CORES/mednafen_ngp_libretro.so" ]; then
  echo "The Neo Geo Pocket emulator (Beetle NeoPop) is built already."
else
  step "Building the Neo Geo Pocket emulator (Beetle NeoPop): $(how_long "a few minutes" "a minute or so")"
  build_neopop || echo "(Couldn't build Beetle NeoPop: Neo Geo Pocket games won't start.)"
fi

# The Game Boy's link cable, over your network (two of your Pietatos: Pokémon to trade, or Tetris against each other):
# gambatte, built here from its source (Debian's may not have its network link), with patches/gambatte-link.patch
# (the two link up in a moment, not minutes; its port free again straight away; a Pietato that's gone keeps it
# waiting a second, not minutes; a byte comes across whole even when a game looks at it mid-way). mGBA plays Game
# Boy games otherwise
GAMBATTE=77f2567d718b8973d02caa2daa8dce4953faf811
GAMBATTE_BUILT="$GAMBATTE+link"    # (what's noted once it's built: a new patch builds it again)
gambatte_source() {  # gambatte_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0     # (a question from git would wait unseen: an error instead)
  git init -q "$1/src" \
    && git -C "$1/src" fetch -q --depth 1 https://github.com/libretro/gambatte-libretro.git "$GAMBATTE" \
    && git -C "$1/src" -c advice.detachedHead=false checkout -q FETCH_HEAD \
    && git -C "$1/src" apply "$HERE/patches/gambatte-link.patch"
}
build_gambatte() {
  local jobs tmp
  jobs=$(nproc 2>/dev/null || echo 1)
  if [ "$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)" -lt 1000 ]; then jobs=1; fi   # (a Pi Zero's 512 MB)
  apt-get install -y build-essential git || return 1
  tmp="$(mktemp -d /var/tmp/gambatte-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" gambatte_source "$tmp" \
    && working "Building" "$tmp/build.log" make -C "$tmp/src" -f Makefile.libretro platform=unix -j"$jobs" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  install -d "$CORES" && install -m 644 "$tmp/src/gambatte_libretro.so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  echo "$GAMBATTE_BUILT" > "$CORES/gambatte.version"
  rm -rf "$tmp"
}
if ! wanted link; then
  left_out link "the Game Boy's link cable (gambatte)"
elif [ "$(cat "$CORES/gambatte.version" 2>/dev/null)" = "$GAMBATTE_BUILT" ] && [ -f "$CORES/gambatte_libretro.so" ]; then
  echo "The Game Boy's link cable (gambatte) is built already."
else
  step "Building the Game Boy's link cable (gambatte): $(how_long "a few minutes" "a minute or so")"
  build_gambatte || echo "(Couldn't build gambatte: Game Boy games play, but not linked to another Pietato's.)"
fi

# Neo Geo: FinalBurn Neo, built here from its source with just its Neo Geo games (all of it would take hours on a
# Pi), and its error screen's plain letters instead of its big font of Chinese ones (half a GB of memory to build).
# Its list of the games it knows goes beside it: media mode finds them by their names (mslug.zip). Their BIOS,
# neogeo.zip, isn't in it: that goes in ~/Games/BIOS. On a Pi with little memory, a swap file helps it build (taken
# away again after)
FBNEO=16e0f2339591bc023d4560255c000e508417f562
SWAPPED=""
fbneo_source() {  # fbneo_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0     # (a question from git would wait unseen: an error instead)
  local lr="$1/src/src/burner/libretro"
  git init -q "$1/src" \
    && git -C "$1/src" fetch -q --depth 1 https://github.com/libretro/FBNeo.git "$FBNEO" \
    && git -C "$1/src" -c advice.detachedHead=false checkout -q FETCH_HEAD \
    && sed -i 's/UG_FontSelect(FONT_SourceHanSansCN_Medium_13X17);/UG_FontSelect(FONT_8X8);/' "$lr/ugui_tools.c" \
    && sed -i '/SourceHanSansCN_Medium_13X17\.c/d' "$lr/Makefile.common" \
    && grep -q "UG_FontSelect(FONT_8X8);" "$lr/ugui_tools.c"
}
fbneo_make() {   # fbneo_make FOLDER JOBS PLATFORM (its list of games first: just the Neo Geo's)
  make -C "$1/src/src/burner/libretro" SUBSET=neogeo generate-files \
    && make -C "$1/src/src/burner/libretro" SUBSET=neogeo platform="$3" -j"$2"
}
swap_on() {        # swap_on FILE: 1 GB more room for a build, if the card has it to spare
  local free
  free=$(df -Pm "$(dirname "$1")" | awk 'NR == 2 {print $4}')
  [ "${free:-0}" -gt 2000 ] || return 1
  dd if=/dev/zero of="$1" bs=1M count=1024 status=none && chmod 600 "$1" && mkswap "$1" > /dev/null \
    && swapon "$1" && SWAPPED="$1"
}
swap_off() {
  if [ -n "$SWAPPED" ]; then swapoff "$SWAPPED" 2>/dev/null || true; rm -f "$SWAPPED"; SWAPPED=""; fi
}
build_fbneo() {
  local plat jobs mem tmp
  case "$(dpkg --print-architecture 2>/dev/null || uname -m)" in
    arm64|aarch64)
      case "$MODEL" in
        *"Pi 4"*|*"Pi 5"*|*"Compute Module 4"*|*"Compute Module 5"*) plat=rpi4_64 ;;   # (a Pi 5's card runs in a Pi 4)
        *"Pi 3"*|*"Zero 2"*|*"Compute Module 3"*) plat=rpi3_64 ;;
        *) plat=unix ;;
      esac
      if [ "$BRICK" = yes ]; then plat=rpi3_64; fi        # (four Cortex-A53s, as a Pi 3 and a Zero 2 have)
      if [ "$IMAGE" = yes ]; then plat=rpi3_64; fi ;;     # (an image: the slowest 64-bit Pi's, which all run)
    armhf|armv7l)                                         # (the 32-bit Raspberry Pi OS: no Pi 4 build of its own)
      case "$MODEL" in
        *"Pi 3"*|*"Pi 4"*|*"Pi 5"*|*"Zero 2"*|*"Compute Module 3"*|*"Compute Module 4"*) plat=rpi3 ;;
        *"Pi 2"*) plat=rpi2 ;;
        *) plat=unix ;;
      esac
      if [ "$IMAGE" = yes ]; then plat=rpi2; fi ;;        # (an image: the Pi 2's, which the newer ones run too)
    *) plat=unix ;;
  esac
  jobs=$(nproc 2>/dev/null || echo 1)
  mem=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
  if [ "$mem" -lt 1500 ]; then jobs=1; elif [ "$mem" -lt 3000 ] && [ "$jobs" -gt 2 ]; then jobs=2; fi
  apt-get install -y build-essential git perl || return 1
  for old in /var/tmp/fbneo-*/swap; do              # (one a power cut left behind: its gigabyte back)
    if [ -f "$old" ] && ! grep -qF "$old " /proc/swaps; then rm -f "$old"; fi
  done
  tmp="$(mktemp -d /var/tmp/fbneo-XXXXXX)" || return 1
  BUILDING="$tmp"
  if [ "$mem" -lt 1000 ]; then swap_on "$tmp/swap" || true; fi   # (a Pi Zero's 512 MB)
  working "Downloading" "$tmp/build.log" fbneo_source "$tmp" \
    && working "Building" "$tmp/build.log" fbneo_make "$tmp" "$jobs" "$plat" \
    || { tail -n 20 "$tmp/build.log"; swap_off; rm -rf "$tmp"; return 1; }
  swap_off
  install -d "$CORES" && install -m 644 "$tmp/src/src/burner/libretro/fbneo_neogeo_libretro.so" "$CORES/" \
    && install -m 644 "$tmp/src/gamelist.txt" "$CORES/fbneo_neogeo.gamelist.txt" || { rm -rf "$tmp"; return 1; }
  echo "$FBNEO" > "$CORES/fbneo_neogeo.version"
  rm -rf "$tmp"
}
if [ "${NEO_OLD:-no}" = yes ] && [ "$IMAGE" != yes ]; then      # (NEO_OLD: worked out before the questions)
  echo "(Neo Geo games need a Pi 2 or newer: no Neo Geo emulator on this one.)"
elif ! wanted neogeo; then
  left_out neogeo "the Neo Geo emulator (FinalBurn Neo)"
elif darkos_has fbneo; then
  echo "dArkOS's own Neo Geo emulator (FinalBurn Neo) is here already."
elif [ "$(cat "$CORES/fbneo_neogeo.version" 2>/dev/null)" = "$FBNEO" ] && [ -f "$CORES/fbneo_neogeo_libretro.so" ] \
    && [ -f "$CORES/fbneo_neogeo.gamelist.txt" ]; then
  echo "The Neo Geo emulator (FinalBurn Neo) is built already."
else
  step "Building the Neo Geo emulator (FinalBurn Neo): $(how_long "about half an hour on a Pi Zero 2, 10 minutes on a Pi 4" "a few minutes")"
  build_fbneo || echo "(Couldn't build FinalBurn Neo: Neo Geo games won't start.)"
fi

# PlayStation 2, GameCube and Wii: on a PC alone (a Pi can't keep up). Dolphin (GameCube and Wii) and LRPS2
# (PlayStation 2), built here from their source; media mode gives them OpenGL ES to draw with. Dolphin's own files
# (Sys: its fonts, its game settings) go beside it. A PlayStation 2 game needs the BIOS from your own PS2, in
# ~/Games/BIOS
DOLPHIN=b93001ed50c8b34e6ead4eed713c2005a80386e4
LRPS2=1457fdf67885841c1b5299a95441532b3309eef7
git_at() {         # git_at URL COMMIT FOLDER: that commit's files, alone
  git init -q "$3" && git -C "$3" remote add origin "$1" && git -C "$3" fetch -q --depth 1 origin "$2" \
    && git -C "$3" -c advice.detachedHead=false checkout -q FETCH_HEAD
}
dolphin_source() {  # dolphin_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0     # (a question from git would wait unseen: an error instead)
  local parts
  git_at https://github.com/libretro/dolphin.git "$DOLPHIN" "$1/src" || return 1
  # the parts it's built from, not Windows' or Android's, its tests, or its bzip2 (the system's, below)
  parts=$(git -C "$1/src" config -f .gitmodules --get-regexp 'submodule\..*\.path' | awk '{print $2}' \
    | grep -v -E '^Externals/(Qt|FFmpeg-bin|libadrenotools|wil|bzip2/bzip2|gtest)$')
  # shellcheck disable=SC2086
  git -C "$1/src" submodule update -q --init --depth 1 -- $parts
}
dolphin_make() {   # dolphin_make FOLDER JOBS
  cmake -S "$1/src" -B "$1/build" -DCMAKE_BUILD_TYPE=Release -DLIBRETRO=ON -DENABLE_TESTS=OFF \
    && make -C "$1/build" -j"$2" dolphin_libretro
}
lrps2_source() {   # lrps2_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0
  git_at https://github.com/libretro/ps2.git "$LRPS2" "$1/src"
}
lrps2_make() {     # lrps2_make FOLDER JOBS
  cmake -S "$1/src" -B "$1/build" -DCMAKE_BUILD_TYPE=Release && make -C "$1/build" -j"$2" pcsx2_libretro
}
big_jobs() {       # jobs at once for a big C++ emulator: about 2 GB of memory each
  local jobs mem
  jobs=$(nproc 2>/dev/null || echo 1)
  mem=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
  if [ $((mem / 2000)) -lt "$jobs" ]; then jobs=$((mem / 2000)); fi
  if [ "$jobs" -lt 1 ]; then jobs=1; fi
  echo "$jobs"
}
build_dolphin() {
  local tmp so
  apt-get install -y build-essential git cmake pkg-config libasound2-dev libx11-dev libxi-dev libxrandr-dev \
    libudev-dev libevdev-dev libegl-dev libgl-dev libgles-dev libbz2-dev libmbedtls-dev libcurl4-openssl-dev \
    zlib1g-dev libegl-mesa0 libgl1-mesa-dri libgbm1 || return 1
  tmp="$(mktemp -d /var/tmp/dolphin-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" dolphin_source "$tmp" \
    && working "Building" "$tmp/build.log" dolphin_make "$tmp" "$(big_jobs)" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  so="$(find "$tmp/build" -name dolphin_libretro.so | head -n 1)"
  install -d "$CORES" && install -m 644 "$so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  rm -rf "$CORES/dolphin-emu" && install -d "$CORES/dolphin-emu" && cp -a "$tmp/src/Data/Sys" "$CORES/dolphin-emu/Sys" \
    && chmod -R a+rX "$CORES/dolphin-emu" || { rm -rf "$tmp"; return 1; }
  echo "$DOLPHIN" > "$CORES/dolphin.version"
  rm -rf "$tmp"
}
build_lrps2() {
  local tmp so
  apt-get install -y build-essential git cmake liblzma-dev libgl-dev libgles-dev libegl-dev zlib1g-dev \
    libegl-mesa0 libgl1-mesa-dri libgbm1 || return 1
  tmp="$(mktemp -d /var/tmp/lrps2-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" lrps2_source "$tmp" \
    && working "Building" "$tmp/build.log" lrps2_make "$tmp" "$(big_jobs)" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  so="$(find "$tmp/build" -name pcsx2_libretro.so | head -n 1)"
  install -d "$CORES" && install -m 644 "$so" "$CORES/" || { rm -rf "$tmp"; return 1; }
  echo "$LRPS2" > "$CORES/pcsx2.version"
  rm -rf "$tmp"
}
if [ "$PC" = yes ]; then
  if ! wanted gc; then
    left_out gc "the GameCube and Wii emulator (Dolphin)"
  elif [ "$(cat "$CORES/dolphin.version" 2>/dev/null)" = "$DOLPHIN" ] && [ -f "$CORES/dolphin_libretro.so" ] \
      && [ -d "$CORES/dolphin-emu/Sys" ]; then
    echo "The GameCube and Wii emulator (Dolphin) is built already."
  else
    step "Building the GameCube and Wii emulator (Dolphin): about 15 minutes"
    build_dolphin || echo "(Couldn't build Dolphin: GameCube and Wii games won't start.)"
  fi
  if ! wanted ps2; then
    left_out ps2 "the PlayStation 2 emulator (LRPS2)"
  elif [ "$(cat "$CORES/pcsx2.version" 2>/dev/null)" = "$LRPS2" ] && [ -f "$CORES/pcsx2_libretro.so" ]; then
    echo "The PlayStation 2 emulator (LRPS2) is built already."
  else
    step "Building the PlayStation 2 emulator (LRPS2): about 15 minutes"
    build_lrps2 || echo "(Couldn't build LRPS2: PlayStation 2 games won't start.)"
  fi
fi

# Achievements (RetroAchievements, with your account: Settings > Achievements on the web page): rcheevos, built here
# from its source as a library each game's process loads, with a little C of Pietato's (native/) that reads the
# game's memory for it quickly
RCHEEVOS=1433173220a7eaede6a9ed7a18e94117be1821e0        # (rcheevos 12.5.0)
RCHEEVOS_PARTS="rc_client rc_compat rc_util rc_version rc_libretro rapi/rc_api_common rapi/rc_api_info
  rapi/rc_api_runtime rapi/rc_api_user rcheevos/alloc rcheevos/condition rcheevos/condset rcheevos/consoleinfo
  rcheevos/format rcheevos/lboard rcheevos/memref rcheevos/operand rcheevos/richpresence rcheevos/runtime
  rcheevos/runtime_progress rcheevos/trigger rcheevos/value rhash/md5 rhash/hash rhash/hash_rom rhash/hash_disc
  rhash/cdreader rhash/hash_zip rhash/hash_encrypted rhash/aes"
rcheevos_source() {   # rcheevos_source FOLDER
  local -x GIT_TERMINAL_PROMPT=0
  git_at https://github.com/RetroAchievements/rcheevos.git "$RCHEEVOS" "$1/src"
}
rcheevos_make() {     # rcheevos_make FOLDER: its .so in FOLDER (its 64-bit time and files on a 32-bit Pi too; its
  local rc="$1/src" part             # own names alone shown, and its own calls kept to itself)
  for part in $RCHEEVOS_PARTS; do
    cc -c -O2 -g0 -fPIC -fvisibility=hidden -DRC_SHARED -DRC_CLIENT_SUPPORTS_HASH -D_DEFAULT_SOURCE \
      -D_LARGEFILE64_SOURCE -D_FILE_OFFSET_BITS=64 -D_TIME_BITS=64 -DNDEBUG -I"$rc/include" -I"$rc/src" \
      -I"$HERE/native" "$rc/src/$part.c" -o "$1/$(echo "$part" | tr / _).o" || return 1
  done
  cc -c -O2 -g0 -fPIC -fvisibility=hidden -DRC_SHARED -DRC_CLIENT_SUPPORTS_HASH -D_DEFAULT_SOURCE \
    -D_FILE_OFFSET_BITS=64 -D_TIME_BITS=64 -DNDEBUG -I"$rc/include" -I"$rc/src" -I"$HERE/native" \
    "$HERE/native/rcheevos_glue.c" -o "$1/glue.o" \
    && cc -shared -Wl,-soname,librcheevos.so -Wl,-Bsymbolic -Wl,--no-undefined -Wl,-O1 -o "$1/librcheevos.so" \
      "$1"/*.o -lpthread -lm
}
build_rcheevos() {
  local tmp
  apt-get install -y build-essential git || return 1
  tmp="$(mktemp -d /var/tmp/rcheevos-XXXXXX)" || return 1
  BUILDING="$tmp"
  working "Downloading" "$tmp/build.log" rcheevos_source "$tmp" \
    && working "Building" "$tmp/build.log" rcheevos_make "$tmp" \
    || { tail -n 20 "$tmp/build.log"; rm -rf "$tmp"; return 1; }
  install -d "$PROGS" && install -m 644 "$tmp/librcheevos.so" "$PROGS/librcheevos.so" || { rm -rf "$tmp"; return 1; }
  echo "$RCHEEVOS $GLUE" > "$PROGS/rcheevos.version"
  rm -rf "$tmp"
}
GLUE="$(cksum < "$HERE/native/rcheevos_glue.c" | cut -d' ' -f1)"   # (Pietato's own C: built again when it changes)
if ! wanted cheevos; then
  left_out cheevos "achievements (rcheevos)"
elif [ "$(cat "$PROGS/rcheevos.version" 2>/dev/null)" = "$RCHEEVOS $GLUE" ] && [ -f "$PROGS/librcheevos.so" ]; then
  echo "Achievements (rcheevos) are built already."
else
  step "Building achievements (rcheevos): $(how_long "a few minutes" "a minute or so")"
  build_rcheevos || echo "(Couldn't build rcheevos: games won't have achievements.)"
fi

# Chromium, on a Pi 4 or 5, for Plex's free movies that only Plex's own player can play: on its page, on the whole
# screen. cage shows it there with no desktop round it (through Xwayland, so it can be a TV's size), and wlr-randr
# gives it the size and turn media mode has. It runs as you, in a session of your own on a console of its own, and this
# is that session's PAM service: Pietato starts it (as root), so no password is asked.
if [ "$BIG" = yes ] && [ "$CASE" != 2w ] && ! wanted chromium; then
  left_out chromium "Chromium, for the free Plex movies that only play in Plex's own player"
elif [ "$BIG" = yes ] && [ "$CASE" != 2w ]; then
  step "Installing Chromium, for the free Plex movies that only play in Plex's own player (about 300 MB)"
  CHROMIUM_PKGS="chromium chromium-browser"     # (Debian's, or its older name)
  if grep -qx 'ID=ubuntu' "${PITATO_OS_RELEASE:-/etc/os-release}" 2>/dev/null; then   # (Ubuntu's: it puts in the
    CHROMIUM_PKGS=chromium-browser                                                    # chromium snap)
  fi
  chromium_install() {
    local pkg
    for pkg in $CHROMIUM_PKGS; do apt-get install -y "$pkg" && return 0; done
    return 1
  }
  if apt-get install -y cage xwayland wlr-randr fonts-liberation fonts-noto-color-emoji libpam-systemd \
     && chromium_install; then
    cat > /etc/pam.d/pietato-chromium <<'EOF'
# Pietato's Chromium: a session of your own on its console. Pietato starts it, as root, so no password is asked.
auth      required  pam_unix.so nullok
account   required  pam_unix.so
session   required  pam_unix.so
session   optional  pam_env.so readenv=1 envfile=/etc/default/locale
session   required  pam_systemd.so
EOF
  else
    echo "(Couldn't install Chromium: the free Plex movies that need Plex's own player won't play here.)"
  fi
fi

if wanted office; then
  step "Installing LibreOffice (Word, Excel and PowerPoint files with their real layout; about 400 MB)"
  apt-get install -y --no-install-recommends libreoffice-core libreoffice-writer \
    libreoffice-calc libreoffice-impress || echo "(Couldn't install LibreOffice: documents open as plain text.)"
else
  left_out office "LibreOffice (documents open as plain text)"
fi

# --------------------------------------------------------------------------
if [ "$GPI" = yes ] && [ "$CASE" = 2 ]; then
step "Building screen overlays (dpi24 without the dock and power switch pins; the 3D chip on its own)"
TMP="$(mktemp -d)"
# the case's screen is RGB666 on GPIOs 0-9, 12-17 and 20-25 (dpi_output_format 0x16): 18 says it's in the dock
# with the TV on, 26 and 27 are the power switch. Its pins are set through the LEDs' node, as RetroFlag's own dpi24
# overlay sets them (that node's there whatever draws the screen); RetroFlag's takes 26 and 27 as well, and then the
# power switch can't shut the Pi down
cat > "$TMP/gpicase2-dpi.dts" <<'EOF'
/dts-v1/;
/plugin/;
/ {
    compatible = "brcm,bcm2835";
    fragment@0 {
        target = <&leds>;
        __overlay__ {
            pinctrl-names = "default";
            pinctrl-0 = <&gpicase2_dpi_pins>;
        };
    };
    fragment@1 {
        target = <&gpio>;
        __overlay__ {
            gpicase2_dpi_pins: gpicase2_dpi_pins {
                brcm,pins = <0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 20 21 22 23 24 25>;
                brcm,function = <6>;
                brcm,pull = <0>;
            };
        };
    };
};
EOF
dtc -@ -q -I dts -O dtb -o "$BOOT/overlays/gpicase2-dpi.dtbo" "$TMP/gpicase2-dpi.dts"
# the 3D chip on its own, with the firmware drawing the case's screen (no KMS or fkms): N64, PSP and Dreamcast games
# are drawn by it and read back onto the screen
cat > "$TMP/gpicase2-3d.dts" <<'EOF'
/dts-v1/;
/plugin/;
/ {
    compatible = "brcm,bcm2711";
    fragment@0 {
        target = <&v3d>;
        __overlay__ {
            status = "okay";
        };
    };
};
EOF
dtc -@ -q -I dts -O dtb -o "$BOOT/overlays/gpicase2-3d.dtbo" "$TMP/gpicase2-3d.dts"
# in the dock, the TV taken as plugged in: KMS goes by the CM4's own HDMI hotplug line, which the dock may not pass on
# (RetroFlag's settings force it too; hdmi_force_hotplug is the firmware's alone)
cat > "$TMP/gpicase2-tv.dts" <<'EOF'
/dts-v1/;
/plugin/;
/ {
    compatible = "brcm,bcm2711";
    fragment@0 {
        target-path = "/chosen";
        __overlay__ {
            bootargs = "vc4.force_hotplug=1";
        };
    };
};
EOF
dtc -@ -q -I dts -O dtb -o "$BOOT/overlays/gpicase2-tv.dtbo" "$TMP/gpicase2-tv.dts"
rm -rf "$TMP"

# --------------------------------------------------------------------------
step "Updating $CONFIG (backup saved next to it)"
cp "$CONFIG" "$CONFIG.bak-$(date +%Y%m%d-%H%M%S)"

# remove this script's old block
sed -i '/^# >>> gpi-case setup >>>/,/^# <<< gpi-case setup <<</d' "$CONFIG"
# remove settings added by hand earlier (RetroFlag's patch for the case, or its dpi24 overlay by another name, say),
# so nothing is duplicated and nothing takes the power switch's pins: the case's screen goes in its own part, KMS in
# the TV's, and fkms nowhere
sed -i -E '/^\s*dtoverlay=(dpi24|gpi2-dpi24|gpicase-dpi|gpicase2-dpi|gpicase2-3d|gpicase2-tv|audremap|vc4-fkms-v3d)/d;
           /^\s*(enable_dpi_lcd|display_default_lcd|dpi_group|dpi_mode|dpi_output_format|hdmi_timings|framebuffer_width|framebuffer_height)=/d;
           /^\s*dtoverlay=gpio-shutdown.*gpio_pin=26/d;
           /^\s*gpio=(27=op,dh|18=ip,pd)/d;
           /^\s*disable_audio_dither=/d;
           /^# GPi Case 2W screen/d;
           /^# GPi Case 2 screen/d;
           /^# case speaker/d' "$CONFIG"
sed -i -E 's/^\s*dtoverlay=vc4-kms-v3d/#dtoverlay=vc4-kms-v3d/' "$CONFIG"
USB_ON=""       # the case's buttons and sound are on the CM4's USB, which needs turning on (Bookworm's config.txt does,
                # in its [cm4] part; RetroFlag's patch with dwc2): a line for any Pi, [all], [pi4] or [cm4] does it
if ! awk '/^[[:space:]]*\[/ { part = $0 }
          /^[[:space:]]*(otg_mode=1|dtoverlay=dwc2)/ && (part == "" || part ~ /^[[:space:]]*\[(all|pi4|cm4)\]/) { on = 1 }
          END { exit !on }' "$CONFIG"; then
  USB_ON=$'# the case\'s buttons and sound are on the CM4\'s USB: on\notg_mode=1\n'
fi

{
cat <<'EOF'
# >>> gpi-case setup >>>
[all]
# GPi Case 2 (CM4): the case's screen, or the TV through its dock, picked as the Pi starts. GPIO 18 is high in
# the dock with the TV on (as RetroFlag's own script reads it); Pietato restarts the Pi when that changes.
gpio=18=ip,pd
EOF
printf '%s' "$USB_ON"
cat <<'EOF'
# the power switch: GPIO 27 keeps the case on while the Pi shuts down, and switching off (GPIO 26 goes low)
# shuts it down safely. The case's SAFE SHUTDOWN switch goes to ON.
gpio=27=op,dh
dtoverlay=gpio-shutdown,gpio_pin=26,active_low=1,gpio_pull=up
[gpio18=0]
# the case's screen (RetroFlag's settings for it, drawn by the firmware alone, the way it shows on a CM4), the 3D
# chip on its own for N64, PSP and Dreamcast games, and the sound through the case's own (USB) sound
dtoverlay=gpicase2-dpi
dtoverlay=gpicase2-3d
enable_dpi_lcd=1
display_default_lcd=1
dpi_group=2
dpi_mode=87
dpi_output_format=0x00016
hdmi_timings=640 0 41 40 41 480 0 18 9 18 0 0 0 60 0 24000000 1
framebuffer_width=640
framebuffer_height=480
disable_overscan=1
dtparam=audio=off
[gpio18=1]
# in the dock: the TV, as on any Pi on HDMI (the dock's HDMI taken as plugged in, as RetroFlag's settings have it)
dtoverlay=vc4-kms-v3d
dtoverlay=gpicase2-tv
hdmi_force_hotplug=1
[all]
# <<< gpi-case setup <<<
EOF
} >> "$CONFIG"

# RetroFlag's own scripts for the case would fight over the same pins, and swap config.txt for theirs
if [ -f /etc/rc.local ] && grep -qE '^[^#]*RetroFlag/(SafeShutdown\.py|lcdfirst\.sh)' /etc/rc.local; then
  sed -i -E 's@^([^#]*RetroFlag/(SafeShutdown\.py|lcdfirst\.sh).*)$@# \1   # (Pietato looks after the case)@' /etc/rc.local
  echo "Turned off RetroFlag's scripts in /etc/rc.local: Pietato looks after the case."
fi

elif [ "$GPI" = yes ]; then
step "Building screen overlay (dpi24 without the speaker and power switch pins)"
TMP="$(mktemp -d)"
cat > "$TMP/gpicase-dpi.dts" <<'EOF'
/dts-v1/;
/plugin/;
/ {
    compatible = "brcm,bcm2835";
    fragment@0 {
        target = <&fb>;
        __overlay__ {
            pinctrl-names = "default";
            pinctrl-0 = <&gpicase_dpi_pins>;
        };
    };
    fragment@1 {
        target = <&vc4>;
        __overlay__ { status = "disabled"; };
    };
    fragment@2 {
        target = <&gpio>;
        __overlay__ {
            gpicase_dpi_pins: gpicase_dpi_pins {
                brcm,pins = <0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 20 21 22 23 24 25>;
                brcm,function = <6>;
                brcm,pull = <0>;
            };
        };
    };
};
EOF
dtc -@ -q -I dts -O dtb -o "$BOOT/overlays/gpicase-dpi.dtbo" "$TMP/gpicase-dpi.dts"
rm -rf "$TMP"

# --------------------------------------------------------------------------
step "Updating $CONFIG (backup saved next to it)"
cp "$CONFIG" "$CONFIG.bak-$(date +%Y%m%d-%H%M%S)"

# remove this script's old block
sed -i '/^# >>> gpi-case setup >>>/,/^# <<< gpi-case setup <<</d' "$CONFIG"
# remove settings added by hand earlier, so nothing is duplicated
sed -i -E '/^\s*dtoverlay=(dpi24|gpicase-dpi|audremap)/d;
           /^\s*(enable_dpi_lcd|display_default_lcd|dpi_group|dpi_mode|dpi_output_format|hdmi_timings|framebuffer_width|framebuffer_height)=/d;
           /^\s*dtoverlay=gpio-shutdown.*gpio_pin=26/d;
           /^\s*gpio=27=op,dh/d;
           /^\s*disable_audio_dither=/d;
           /^# GPi Case 2W screen/d;
           /^# case speaker/d' "$CONFIG"
# the legacy screen settings only work with KMS off
sed -i -E 's/^\s*dtoverlay=vc4-kms-v3d/#dtoverlay=vc4-kms-v3d/' "$CONFIG"

cat >> "$CONFIG" <<'EOF'
# >>> gpi-case setup >>>
[all]
# GPi Case 2W screen
dtoverlay=gpicase-dpi
enable_dpi_lcd=1
display_default_lcd=1
dpi_group=2
dpi_mode=87
dpi_output_format=0x00016
hdmi_timings=640 0 1 1 20 480 0 1 1 2 0 0 0 60 0 19200000 1
framebuffer_width=640
framebuffer_height=480
disable_overscan=1
# GPi Case 2W speaker (PWM on GPIO 18/19); no hiss under quiet sound
dtparam=audio=on
dtoverlay=audremap,pins_18_19,enable_jack
disable_audio_dither=1
# GPi Case 2W power switch: GPIO 27 keeps the case on while the Pi shuts down, and
# switching off (GPIO 26 goes low) shuts it down safely. The case's SAFE SHUTDOWN
# switch, behind the cartridge, goes to ON.
gpio=27=op,dh
dtoverlay=gpio-shutdown,gpio_pin=26,active_low=1,gpio_pull=up
# <<< gpi-case setup <<<
EOF

# RetroFlag's own safe-shutdown script would fight over the same pins
if [ -f /etc/rc.local ] && grep -qE '^[^#]*RetroFlag/SafeShutdown\.py' /etc/rc.local; then
  sed -i -E 's|^([^#]*RetroFlag/SafeShutdown\.py.*)$|# \1   # (Pietato looks after the power switch)|' /etc/rc.local
  echo "Turned off RetroFlag's SafeShutdown.py in /etc/rc.local: Pietato looks after the power switch."
fi

else
  if grep -q '^# >>> gpi-case setup >>>' "$CONFIG" 2>/dev/null; then     # (a PC has no config.txt)
    step "Taking the GPi Case settings out of $CONFIG (backup saved next to it)"
    cp "$CONFIG" "$CONFIG.bak-$(date +%Y%m%d-%H%M%S)"
    sed -i '/^# >>> gpi-case setup >>>/,/^# <<< gpi-case setup <<</d' "$CONFIG"
    # HDMI screens need KMS, which the case's settings had turned off
    sed -i -E 's/^#dtoverlay=vc4-kms-v3d/dtoverlay=vc4-kms-v3d/' "$CONFIG"
  fi
  # (the screen's own resolution, as it is: Settings > Screen > Resolution changes it)
fi

# --------------------------------------------------------------------------
# a Whisplay HAT: the Pi's SPI on for its screen, unless it's on (in Pietato's own part of config.txt, as Pietato
# puts it there itself: uninstall.sh takes it out); PiSugar's whisplay-daemon off (it draws on the same screen); and
# its screen as Pietato's, the other HATs off: settings left for Pietato to take in as it next starts (it may be
# running now, and keeps its own). Set up for one before: as you have it. No, where it was: its screen off
SPI_BOOT=""        # (SPI turned on now: this start of the Pi's, which it isn't on for yet)
if [ "$WHISPLAY" = yes ]; then
  step "Setting up the Whisplay HAT: its screen shows Pietato"
  if [ -f "$CONFIG" ] && ! grep -qsE '^[[:space:]]*dtparam=spi=on' "$CONFIG" \
     && ! grep -qs '^# >>> pietato led grid >>>$' "$CONFIG"; then
    cp "$CONFIG" "$CONFIG.bak-$(date +%Y%m%d-%H%M%S)"
    printf '\n# >>> pietato led grid >>>\n[all]\ndtparam=spi=on\n# <<< pietato led grid <<<\n' >> "$CONFIG"
    SPI_BOOT="$(tr -dc 'a-f0-9-' 2> /dev/null < /proc/sys/kernel/random/boot_id || true)"
    SPI_BOOT="${SPI_BOOT:-now}"
    echo "Turned the Pi's SPI on in $CONFIG for its screen (backup saved next to it): it's on once the Pi restarts."
  fi
  if systemctl is-enabled whisplay-daemon > /dev/null 2>&1 || systemctl is-active --quiet whisplay-daemon; then
    systemctl disable --now whisplay-daemon || true
    echo "Turned off PiSugar's whisplay-daemon, which draws on the same screen" \
         "(sudo systemctl enable --now whisplay-daemon turns it back on)."
  fi
  SEED_SETTINGS=""
  if [ "$WHISPLAY_WAS" != yes ]; then
    SEED_SETTINGS='"lcd_board": "Whisplay", "lcd": "Menus and games", "oled": "Off", "eink": "Off",'
    SEED_SETTINGS="$SEED_SETTINGS"' "dualeye": "Off", "glow_on": "Off"'
  fi
  if [ -n "$SEED_SETTINGS" ] || [ -n "$SPI_BOOT" ]; then
    install -d /var/lib/pitato
    printf '{"settings": {%s}, "spi_boot": "%s"}\n' "$SEED_SETTINGS" "$SPI_BOOT" > "$WHISPLAY_SEED"
  fi
elif [ "$WHISPLAY" = no ]; then
  rm -f "$WHISPLAY_SEED"                           # (one from a setup.sh that stopped before Pietato took it in)
  if [ "$WHISPLAY_WAS" = yes ]; then
    step "Turning the Whisplay HAT's screen off in Pietato: there's no Whisplay HAT on this Pi"
    install -d /var/lib/pitato
    printf '{"settings": {"lcd": "Off"}}\n' > "$WHISPLAY_SEED"
  fi
fi

# --------------------------------------------------------------------------
step "Installing the controller and media script"
put_app_files

grep -qx uinput /etc/modules || echo uinput >> /etc/modules
modprobe uinput || true

# (told to stop, it has 20 seconds to go, not systemd's 90: the Pi shutting down never waits long for it)
cat > /etc/systemd/system/pitato.service <<EOF
[Unit]
Description=Pietato: controller buttons as keys, and media mode
After=multi-user.target

[Service]
Environment="PITATO_STATIC=$UNIT_STATIC"
ExecStart=/usr/bin/python3 /usr/local/bin/pitato.py
Restart=always
RestartSec=2
TimeoutStopSec=20

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable pitato            # (started at the end: media mode would cover these questions)
if [ -f /etc/systemd/system/gpi-keys.service ]; then
  systemctl disable gpi-keys 2>/dev/null || true   # (Pietato by the name it had before: it goes at the end)
fi

# --------------------------------------------------------------------------
# the console signs you in by itself at start-up (what raspi-config calls Console Autologin), so
# after a reboot it's ready to use; --login puts the password prompt back
AUTOLOGIN=/etc/systemd/system/getty@tty1.service.d/autologin.conf
if [ "$AUTO_AGAIN" = yes ]; then           # (picked in setup's questions: the password prompt from before, gone)
  rm -f "$KEEP_LOGIN" /var/lib/gpi-keys/keep-login
fi
if [ "$LOGIN" = yes ]; then
  install -d /var/lib/pitato
  touch "$KEEP_LOGIN"
  if [ -f "$AUTOLOGIN" ]; then
    step "The console asks for your password at start-up again"
    rm -f "$AUTOLOGIN"
    systemctl daemon-reload
  fi
elif [ -f "$KEEP_LOGIN" ] || [ -f /var/lib/gpi-keys/keep-login ]; then
  :                                         # (you asked for the password prompt before)
elif [ "$USER_NAME" != root ] && id "$USER_NAME" >/dev/null 2>&1; then
  step "Signing $USER_NAME in by itself at start-up (sudo bash setup.sh --login undoes it)"
  install -d /etc/systemd/system/getty@tty1.service.d
  cat > "$AUTOLOGIN" <<AUTO
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin $USER_NAME --noclear %I \$TERM
AUTO
  systemctl daemon-reload
fi

# --------------------------------------------------------------------------
# A system that starts in a desktop (STARTS_IN_DESKTOP: a PC's Ubuntu or Debian, a board of another make's own,
# Raspberry Pi OS with its desktop): it starts in the terminal instead, with Pietato on the screen, as Raspberry Pi OS
# Lite does. System > Desktop starts the desktop when you want it, and restarting comes back to Pietato. (Not on an
# update: you may have set it back yourself.)
DESK_OFF=no        # (the desktop taken out of start-up just now: said again at the end)
if [ "$STARTS_IN_DESKTOP" = yes ] && [ "$UPDATE" != yes ] && [ "$KEEP_DESKTOP" != yes ]; then
  step "This $MACHINE starts in Pietato now, not the desktop (System > Desktop starts the desktop)"
  systemctl set-default multi-user.target
  install -d /var/lib/pitato
  touch /var/lib/pitato/was-graphical          # (it started in its desktop: stop.sh and uninstall.sh put that back)
  DESK_OFF=yes
fi

# A system with a desktop: Pietato in the desktop's menu too, to come back from the desktop without restarting (after
# System > Desktop, or on one that starts in its desktop: Settings > At start-up > Desktop). It stops the desktop and
# starts Pietato, never both at once, as root through pkexec: whoever's at the desktop may, with no password (its
# polkit action says so). pkexec's put in where it isn't (a desktop nearly always has it).
BACK=/usr/local/bin/pietato-back
MENU=/usr/local/share/applications/pietato.desktop
POLKIT=/usr/share/polkit-1/actions/org.pietato.back.policy
if [ "$HANDHELD" != yes ] && [ "$IMAGE" != yes ] && [ -e /etc/systemd/system/display-manager.service ]; then
  if ! command -v pkexec > /dev/null 2>&1; then
    apt-get install -y pkexec > /dev/null 2>&1 || apt-get install -y policykit-1 > /dev/null 2>&1 || true
  fi
  cat > "$BACK" <<'BACKEOF'
#!/bin/sh
# Pietato, from the desktop (its entry in the desktop's menu runs this, as root through pkexec): the desktop stops and
# Pietato starts, by a job of its own, as this goes when the desktop does. The console's sign-in too (a display manager
# can stop it as it starts: GDM does), for Pietato's terminal.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
exec systemd-run --no-block --collect --unit=pietato-back sh -c \
  "systemctl stop display-manager; systemctl start getty@tty1; systemctl start pitato"
BACKEOF
  chmod 755 "$BACK"
  install -d "$(dirname "$MENU")" "$(dirname "$POLKIT")"
  cat > "$MENU" <<MENUEOF
[Desktop Entry]
Type=Application
Name=Pietato
Comment=Leave the desktop for Pietato (the desktop closes: save your work first)
Exec=pkexec $BACK
Icon=applications-multimedia
Terminal=false
Categories=AudioVideo;Game;
MENUEOF
  cat > "$POLKIT" <<POLKITEOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <action id="org.pietato.back">
    <description>Leave the desktop for Pietato</description>
    <message>Leave the desktop for Pietato</message>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>yes</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">$BACK</annotate>
  </action>
</policyconfig>
POLKITEOF
else
  rm -f "$BACK" "$MENU" "$POLKIT"              # (no desktop here, or not any more)
fi

# An RK3326 handheld on dArkOS: it starts in Pietato now, in EmulationStation's place (never both at once: they'd fight
# over the screen and the buttons). System > EmulationStation starts it till the handheld restarts; stop.sh and
# uninstall.sh put it back. And the console's on again (dArkOS turns it off for EmulationStation): the terminal's.
# (Not on an update: as it was set up.)
if [ "$HANDHELD" = yes ] && [ "$UPDATE" != yes ] && [ "$ES_ON" = yes ]; then
  step "The $HANDHELD_NAME starts in Pietato now, not EmulationStation (System > EmulationStation starts it)"
  systemctl disable emulationstation 2> /dev/null || true
  install -d /var/lib/pitato
  touch /var/lib/pitato/was-emulationstation   # (it started in EmulationStation: stop.sh and uninstall.sh put that back)
  if [ "$(systemctl is-enabled getty@tty1 2> /dev/null)" != enabled ]; then
    systemctl enable getty@tty1 2> /dev/null || true
    touch /var/lib/pitato/was-no-console       # (dArkOS had it off: off again with EmulationStation)
  fi
fi

# (An earlier Pietato's terminal UI, the pietato command: gone, with what started it on the console and what it
# kept for itself in your home.)
rm -f /usr/local/bin/pietato /usr/local/share/pitato/tui.py /etc/profile.d/pietato.sh
for h in "$USER_HOME" /root; do
  rm -f "$h/.config/pietato/terminal.json"
  rmdir "$h/.config/pietato" 2> /dev/null || true
done

# --------------------------------------------------------------------------
step "Installing the web page (port 5432, and 5443 for its secure page)"
put_web_files

cat > /etc/systemd/system/pitato-web.service <<WEBUI
[Unit]
Description=Pietato web page: the screen and your files (port 5432; 5443, its secure page)
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$USER_HOME
Environment="PITATO_STATIC=$UNIT_STATIC"
ExecStart=/usr/bin/python3 /usr/local/share/pitato/webui.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
WEBUI
systemctl daemon-reload
systemctl enable pitato-web

if [ "$BRICK" = yes ]; then brick_install; fi

# settings files an earlier version kept in your home folder go in the static folder now: with the
# web page stopped meanwhile, as until it restarts it would look for its password in the old place
systemctl stop pitato-web 2>/dev/null || true
if [ -f /etc/systemd/system/gpi-webui.service ]; then  # (the web page by the name it had before Pietato's)
  systemctl disable --now gpi-webui 2>/dev/null || true
  rm -f /etc/systemd/system/gpi-webui.service
  systemctl daemon-reload
fi
rm -rf "$USER_HOME/.cache/gpi-media"                  # (its small copies of your pictures: made again)
settings_folder radio.txt streams.txt streams.m3u crypto.txt camera.txt bot.txt \
  homeassistant.txt webui.txt plex.txt
if [ ! -e "$STATIC/bot.txt" ]; then
  settings_folder friend.txt                        # the bot's settings, by their earlier name
fi

# Sound here and Mic here (the web page): the Pi's sound on your phone or computer, and its microphone the bot's.
# Both go through the Loopback sound card (snd-aloop), card 7 so it's never the Pi's own sound (a Pi's kernel has
# room for cards 0 to 7 only); media mode plays into it mixed (pietato_web), and the web page (in the audio group)
# hands out what comes out of it.
if [ "$HANDHELD" = yes ] && ! modinfo snd-aloop > /dev/null 2>&1; then   # (an RK3326 handheld's kernel: none)
  echo "(This handheld's kernel has no Loopback sound card: the web page's Sound here and Mic here won't work.)"
  rm -f /etc/modprobe.d/pietato-loopback.conf /etc/modules-load.d/pietato-loopback.conf
else
cat > /etc/modprobe.d/pietato-loopback.conf <<'ALOOP'
# Pietato's web page: Sound here and Mic here go through this card
options snd-aloop index=7 id=Loopback pcm_substreams=2
ALOOP
echo snd-aloop > /etc/modules-load.d/pietato-loopback.conf
if ! modprobe snd-aloop 2>/dev/null; then
  if [ "$PC" = yes ] && [ "$OS_ID" = ubuntu ]; then   # (Ubuntu keeps it in its kernel's extra modules; Debian's has it)
    apt-get install -y "linux-modules-extra-$(uname -r)" > /dev/null 2>&1 || true
  fi
  modprobe snd-aloop 2>/dev/null || echo "(The Loopback sound card didn't load yet: Sound here and Mic here work after a restart.)"
fi
fi
if command -v wireplumber > /dev/null 2>&1; then   # (a desktop's PipeWire leaves the card alone: it's not a speaker)
  install -d /etc/wireplumber/main.lua.d /etc/wireplumber/wireplumber.conf.d
  cat > /etc/wireplumber/main.lua.d/51-pietato-loopback.lua <<'WPLUA'
-- Pietato: the Loopback card is the web page's (Sound here, Mic here), not a speaker or a microphone of yours
table.insert(alsa_monitor.rules, {
  matches = { { { "device.name", "matches", "alsa_card.platform-snd_aloop.*" } } },
  apply_properties = { ["device.disabled"] = true },
})
WPLUA
  cat > /etc/wireplumber/wireplumber.conf.d/51-pietato-loopback.conf <<'WPCONF'
# Pietato: the Loopback card is the web page's (Sound here, Mic here), not a speaker or a microphone of yours
monitor.alsa.rules = [
  {
    matches = [ { device.name = "~alsa_card.platform-snd_aloop.*" } ]
    actions = { update-props = { device.disabled = true } }
  }
]
WPCONF
fi
install -d /etc/alsa/conf.d
cat > /etc/alsa/conf.d/60-pietato-web.conf <<'WEBPCM'
# Pietato: the Pi's sound for the web page's Sound here, mixed into the Loopback card (webui.py hands it out)
pcm.pietato_web {
    type plug
    slave.pcm "pietato_web_mix"
}
pcm.pietato_web_mix {
    type dmix
    ipc_key 54320
    ipc_key_add_uid false
    ipc_perm 0666
    slave {
        pcm "hw:Loopback,0,0"
        format S16_LE
        rate 48000
        channels 2
        period_size 1024
        buffer_size 4096
    }
}
WEBPCM
if [ "$USER_NAME" != root ]; then
  usermod -aG audio "$USER_NAME" || true
fi
systemctl restart pitato-web || true

# --------------------------------------------------------------------------
# a version with YouTube installed yt-dlp (in /opt/gpi-media), a user for it and a daily update:
# take them away (never a gpi-media folder cloned there)
if [ -f /etc/systemd/system/gpi-ytdlp-update.timer ] || [ -d /opt/gpi-media/venv ]; then
  step "Taking out what the YouTube version installed"
  systemctl disable --now gpi-ytdlp-update.timer 2>/dev/null || true
  rm -f /etc/systemd/system/gpi-ytdlp-update.timer /etc/systemd/system/gpi-ytdlp-update.service
  systemctl daemon-reload
  if [ ! -e /opt/gpi-media/.git ] && [ "$HERE" != /opt/gpi-media ]; then
    rm -rf /opt/gpi-media/venv /opt/gpi-media/node
    rmdir /opt/gpi-media 2>/dev/null || true
  fi
  rm -rf /var/cache/gpi-media /var/lib/pitato/youtube.json /var/lib/gpi-keys/youtube.json
  if id gpi-media >/dev/null 2>&1; then userdel gpi-media || true; fi
fi

# --------------------------------------------------------------------------
step "Making $USER_HOME/Videos, Music, Pictures, Documents and Games, and your settings in $STATIC"
mkdir -p "$USER_HOME/Videos" "$USER_HOME/Music" "$USER_HOME/Pictures" "$USER_HOME/Documents" "$USER_HOME/Games" \
  "$USER_HOME/Games/BIOS"
chown "$USER_NAME:$USER_NAME" "$USER_HOME/Videos" "$USER_HOME/Music" "$USER_HOME/Pictures" \
  "$USER_HOME/Documents" "$USER_HOME/Games" "$USER_HOME/Games/BIOS"
GAME_FOLDERS="gb gbc gba nes snes genesis sms gg ngp ngpc neogeo ps1"
case "$MODEL" in *"Pi 4"*|*"Pi 5"*|*"Compute Module 4"*|*"Compute Module 5"*) GAME_FOLDERS="$GAME_FOLDERS n64 psp nds dc" ;; esac
if [ "$PC" = yes ]; then GAME_FOLDERS="$GAME_FOLDERS n64 psp nds dc ps2 gc wii"; fi
if [ "${NEO_OLD:-no}" = yes ] && [ "$IMAGE" != yes ]; then   # (no Neo Geo emulator on this Pi: no folder for its games)
  GAME_FOLDERS="${GAME_FOLDERS/ neogeo/}"
fi
for part in classic:"gb gbc gba nes snes genesis sms gg" ps1:ps1 neogeo:neogeo ngp:"ngp ngpc" n64:n64 psp:psp \
            nds:nds dc:dc ps2:ps2 gc:"gc wii"; do  # (none for what's left out)
  if ! wanted "${part%%:*}"; then
    for sys in ${part#*:}; do GAME_FOLDERS=" $GAME_FOLDERS "; GAME_FOLDERS="${GAME_FOLDERS// $sys / }"; done
  fi
done
for sys in $GAME_FOLDERS; do                       # a folder for each kind of game, so it's clear where they go
  if [ ! -d "$USER_HOME/Games/$sys" ]; then
    mkdir "$USER_HOME/Games/$sys" && chown "$USER_NAME:$USER_NAME" "$USER_HOME/Games/$sys"
  fi
done
if [ ! -f "$STATIC/streams.txt" ]; then
  cat > "$STATIC/streams.txt" <<'STREAMS'
# Streams tab in media mode. One per line:   Name | URL
# Works with direct video/audio links and HLS (.m3u8) streams.
# You can also save an .m3u playlist as streams.m3u next to this file instead.
#
# Example:
# My Channel | https://example.com/live/stream.m3u8
STREAMS
  chown "$USER_NAME:$USER_NAME" "$STATIC/streams.txt"
fi

# --------------------------------------------------------------------------
if [ ! -f "$STATIC/radio.txt" ]; then
  cat > "$STATIC/radio.txt" <<'RADIO'
# Extra stations for the Radio tab. One per line:   Name | URL
# The Radio tab already has stations by genre, search and Radio Paradise;
# press Y on any station there to add it here.
#
# Example:
# My Station | http://example.com/stream.mp3
RADIO
  chown "$USER_NAME:$USER_NAME" "$STATIC/radio.txt"
fi

# --------------------------------------------------------------------------
# the Finance tab's stocks and coins to start with (Y on the tab adds more), quietly; an old crypto.txt (the Crypto
# tab's, from before it was Finance) moved across. No cameras: they're added later, on the Camera tab.
FIN_HEAD="# Finance: stocks by their tickers, as on finance.yahoo.com (AAPL, AMZN, TSLA), and coins by their
# CoinGecko ids, as in coingecko.com/en/coins/bitcoin. Y on the Finance tab looks them up and adds
# them, or removes them."
if [ ! -f "$STATIC/finance.txt" ]; then
  if [ -f "$STATIC/crypto.txt" ]; then
    { echo "$FIN_HEAD"
      grep -qiE '^[[:space:]]*stocks[[:space:]]*=' "$STATIC/crypto.txt" || echo "stocks = AAPL, AMZN, TSLA"
      grep -vE '^[[:space:]]*#' "$STATIC/crypto.txt" || true
    } > "$STATIC/finance.txt"
    chown "$USER_NAME:$USER_NAME" "$STATIC/finance.txt"
    rm -f "$STATIC/crypto.txt"
  else
    cat > "$STATIC/finance.txt" <<FINANCE
$FIN_HEAD
stocks = AAPL, AMZN, TSLA
coins = bitcoin, ethereum, dogecoin
FINANCE
    chown "$USER_NAME:$USER_NAME" "$STATIC/finance.txt"
  fi
fi

# --------------------------------------------------------------------------
if [ "$BRICK" = yes ]; then
  echo
  if brick_spruce; then
    echo "(Bluetooth and WiFi stay spruce's: set them up in its settings. USB controllers plug straight in.)"
  else
    step "Bluetooth"
    brick_bluetooth
    echo "(WiFi stays as the Brick has it: Settings > WiFi, or wifi.txt.)"
  fi
else
step "Bluetooth"
if ! command -v rfkill > /dev/null 2>&1; then    # (Ubuntu's or Debian's server may not have it: Pietato turns Bluetooth
                                                 # back on with it)
  apt-get install -y rfkill > /dev/null 2>&1 || true
fi
rfkill unblock bluetooth 2>/dev/null || true
if [ -f /etc/bluetooth/main.conf ]; then
  if grep -qE '^\s*#?\s*AutoEnable' /etc/bluetooth/main.conf; then
    sed -i -E 's/^\s*#?\s*AutoEnable\s*=.*/AutoEnable=true/' /etc/bluetooth/main.conf
  else
    sed -i '/^\[Policy\]/a AutoEnable=true' /etc/bluetooth/main.conf
  fi
fi
systemctl enable --now bluetooth || true
# Bluetooth headphones and speakers: BlueALSA plays through them (sound goes to them while they're connected).
# Only as the player (A2DP source): the Pi isn't a speaker for your phone. Left out where PipeWire or PulseAudio
# looks after Bluetooth's sound (a desktop): the two would trip over each other.
if command -v wireplumber >/dev/null 2>&1 || command -v pulseaudio >/dev/null 2>&1; then
  echo "(PipeWire or PulseAudio has Bluetooth's sound on this $MACHINE: BlueALSA left out.)"
elif apt-get install -y bluez-alsa-utils libasound2-plugin-bluez && command -v bluealsa >/dev/null 2>&1; then
  # Its sound sent a step under BlueALSA's best (SBC's medium, about two thirds of the data), so it doesn't skip: a
  # Pi's Bluetooth shares one radio with its WiFi. And the link kept up a few seconds after a song, so the next one
  # starts at once. (Each only where this BlueALSA has it.)
  BT_ARGS="-p a2dp-source"
  BT_HELP=$(bluealsa --help 2>&1 || true)
  case "$BT_HELP" in *--sbc-quality*) BT_ARGS="$BT_ARGS --sbc-quality=medium" ;; esac
  case "$BT_HELP" in *--keep-alive*) BT_ARGS="$BT_ARGS --keep-alive=5" ;; esac
  install -d /etc/systemd/system/bluealsa.service.d
  cat > /etc/systemd/system/bluealsa.service.d/pitato.conf <<BLUEALSA
# Pietato (setup.sh): sound to Bluetooth headphones and speakers, the Pi as the player
[Service]
ExecStart=
ExecStart=$(command -v bluealsa) $BT_ARGS
BLUEALSA
  systemctl daemon-reload
  systemctl enable bluealsa 2>/dev/null || true
  systemctl restart bluealsa || echo "(BlueALSA didn't start: sound may not play through Bluetooth headphones.)"
else
  echo "(Couldn't install BlueALSA: sound won't play through Bluetooth headphones.)"
fi
echo "Pair Bluetooth controllers, keyboards, headphones and the rest in Settings > Bluetooth, or on the web page."
fi

# --------------------------------------------------------------------------
if [ "$UI" != rich ]; then step "TV Remote through Home Assistant (optional)"; fi   # (rich: asked first)
if grep -qE '^\s*token\s*=\s*\S' "$STATIC/homeassistant.txt" 2>/dev/null; then
  echo "Keeping your existing $STATIC/homeassistant.txt"
elif [ "$UPDATE" = yes ] || [ "$IMAGE" = yes ] || [ "$UI" = rich ]; then   # (rich: setup's questions asked)
  echo "No Home Assistant yet: add it any time in its Settings, on the $MACHINE or the web page."
else
  echo "The Home tab's TV Remote and Lights work through Home Assistant. You can add it now,"
  echo "or later in its Settings, on the $MACHINE or the web page (easier for pasting the token)."
  echo "Make a token in Home Assistant: your profile > Security > Long-lived access tokens."
  read -r -p "Home Assistant address, e.g. homeassistant.local:8123 (blank to skip): " ha_url
  if [ -n "$ha_url" ]; then
    read -r -s -p "Long-lived access token (hidden as you paste): " ha_token
    echo
    read -r -p "TV entity, e.g. media_player.living_room_tv (Enter to find it): " ha_tv
    ( umask 077
      cat > "$STATIC/homeassistant.txt" <<HA
# TV Remote and Lights: your Home Assistant and a long-lived access token. Keep this file private.
url = $ha_url
token = $ha_token
# Optional. Found by themselves when blank:
tv = $ha_tv
remote =
# How the TV names its buttons: samsung, android, roku, apple or lg
style =
HA
    )
    chown "$USER_NAME:$USER_NAME" "$STATIC/homeassistant.txt"
    chmod 600 "$STATIC/homeassistant.txt"
  fi
fi

# --------------------------------------------------------------------------
# a camera server from before Pietato had its name: under the new one
if [ -f /etc/systemd/system/gpi-camera.service ] && [ -f "$HERE/pitato/camera.py" ]; then
  install_camera
fi

# Pietato by the name it had before (gpi-media): its service stops (it answered the questions above),
# its old files go, and what it kept (your settings, sign-ins, voices) moves across
retire_old() {
  if [ -f /etc/systemd/system/gpi-keys.service ]; then
    systemctl disable --now gpi-keys 2>/dev/null || true
    rm -f /etc/systemd/system/gpi-keys.service
    systemctl daemon-reload
  fi
  rm -f /usr/local/bin/gpi_keys.py
  local old new f
  for old in /var/lib/gpi-keys /var/cache/gpi-keys; do
    [ -d "$old" ] || continue
    new="${old%/gpi-keys}/pitato"
    install -d "$new"
    for f in "$old"/* "$old"/.[!.]*; do
      [ -e "$f" ] || continue
      if [ -e "$new/$(basename "$f")" ]; then rm -rf "$f"; else mv "$f" "$new/" || true; fi
    done
    rmdir "$old" 2>/dev/null || true
  done
  if [ -d /usr/local/share/gpi-media ]; then
    for f in piper voices; do                       # (the bot's voice: not fetched again)
      if [ -d "/usr/local/share/gpi-media/$f" ] && [ ! -e "/usr/local/share/pitato/$f" ]; then
        mv "/usr/local/share/gpi-media/$f" /usr/local/share/pitato/ || true
      fi
    done
    rm -rf /usr/local/share/gpi-media
  fi
}

FINISHED=yes
let_go             # (done: the power button shuts it down again)
if [ "$IMAGE" = yes ]; then
  install -d /var/lib/pitato             # (what's put in, for Update software)
  git -c safe.directory='*' -C "$HERE" rev-parse HEAD > /var/lib/pitato/installed-commit
  retire_old
  echo
  echo "All set, for the image (nothing started: it starts on the Pi it's written for)."
  exit 0
fi
echo
if [ "$UI" = rich ]; then
  echo "All set."                                  # (its own screen says what's next: restarting, or not)
elif [ "$BRICK" = yes ]; then
  echo "All set."
elif [ "$GPI" = yes ]; then
  echo "All set. Reboot to apply the screen and audio settings."
elif [ -n "$SPI_BOOT" ]; then
  echo "All set. Reboot to light the Whisplay HAT's screen."
else
  echo "All set. Reboot to start."
fi
if { [ "$PC" = yes ] || [ "$DESK_OFF" = yes ]; } && [ -e /etc/systemd/system/display-manager.service ]; then
  echo "This $MACHINE starts in Pietato. System > Desktop starts the desktop, and restarting comes back to Pietato."
fi
if [ "$HANDHELD" = yes ] && [ -f /var/lib/pitato/was-emulationstation ]; then
  echo "The $HANDHELD_NAME starts in Pietato. System > EmulationStation starts EmulationStation, and restarting comes"
  echo "back to Pietato (sudo bash stop.sh puts EmulationStation back for good)."
fi
if [ "$BRICK" = yes ]; then brick_how; else
echo "It starts on the home screen (Settings > At start-up can make it the terminal)."
if [ -f "$AUTOLOGIN" ]; then
  echo "It signs you in by itself at start-up: no password needed at the console."
fi
echo "On your phone or computer, open  http://$(hostname).local:5432"
echo "to see the screen, work it with a remote, and add files."
fi
echo "Your settings files are in $STATIC"
# what's put in now (git's id for it), for System > Update software: an update that got no further than git
# is offered again, to finish
install -d /var/lib/pitato
if [ -d "$HERE/.git" ] && command -v git > /dev/null \
   && git -c safe.directory='*' -C "$HERE" rev-parse HEAD > /var/lib/pitato/installed-commit.new 2> /dev/null; then
  mv -f /var/lib/pitato/installed-commit.new /var/lib/pitato/installed-commit
else
  rm -f /var/lib/pitato/installed-commit.new /var/lib/pitato/installed-commit
fi
if [ "$UPDATE" = yes ] && [ "$BRICK" = yes ]; then   # (nothing there needs the Brick restarted: Pietato again)
  retire_old
  if [ -n "${PIETATO_UPDATE_QUICK:-}" ]; then        # (System > Update software's: told that Pietato starting again
    : > "$PIETATO_UPDATE_QUICK"                      #  is all it takes, as after its own files alone. It does that)
  elif systemctl is-active --quiet pitato; then      # (by hand: started again here, if it's on)
    systemctl restart pitato || true
    echo "Pietato's started again, with what's new."
  fi
  exit 0
fi
if [ "$UPDATE" = yes ]; then
  retire_old
  exit 0           # (Update software restarts the Pi now)
fi
if [ "$BRICK" = yes ]; then                        # (nothing to restart: the Brick's own menu starts it, or spruce's)
  retire_old
  if [ -f "$BRICK_APP/launch.sh" ] || ! brick_spruce; then
    read -r -p "Start Pietato now? [Y/n] " ans || ans=n
    if [[ ! "$ans" =~ ^[Nn] ]]; then systemctl restart pitato || true; fi
  fi
  exit 0
fi
if [ "$UI" = rich ]; then                          # (asked first: restart when it's done, or not)
  show_end
  ans="$REBOOT_ANS"
  retire_old >> "$SETUP_LOG" 2>&1
else
  read -r -p "Reboot now? [Y/n] " ans
  retire_old
fi
if [[ ! "$ans" =~ ^[Nn] ]]; then
  reboot
else
  if [ "$HANDHELD" = yes ] && [ -f /var/lib/pitato/was-emulationstation ] \
     && systemctl is-active --quiet emulationstation; then
    systemctl stop emulationstation || true      # (Pietato in its place now: never both at once)
  fi
  systemctl restart pitato || true
fi