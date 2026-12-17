#!/usr/bin/env bash
# trimui-brick-pro/image-check.sh ROOT SHADOW - before the Brick's image is let go, nothing of anyone's in it: no
# WiFi, SSH keys, passwords of anyone's own, sign-ins, Pietato settings of anyone's own, shell histories or git
# credentials, and nothing of Pietato's left running or saved from a start. ROOT: its Debian, mounted; SHADOW: the
# Debian card's own accounts file as it came (root's password there is the card's own, which README.md gives:
# nobody's). It says what it finds, and fails if it finds anything.
# (image.sh runs it on the image it makes; it can look at any mounted card too.)
set -uo pipefail
R="${1:?Usage: bash trimui-brick-pro/image-check.sh MOUNTED_ROOT ITS_SHADOW_AS_IT_CAME}"
R="${R%/}"
CAME="${2:?Usage: bash trimui-brick-pro/image-check.sh MOUNTED_ROOT ITS_SHADOW_AS_IT_CAME}"
found=0
say() { echo "  found: $*"; found=1; }
shopt -s nullglob dotglob

# WiFi: the card's is in wifi.txt on its drive called BRICK (image.sh never touches that drive, and says so itself);
# nothing saved in Debian either
for f in "$R"/etc/NetworkManager/system-connections/*; do say "a saved network (${f#"$R"})"; done
for f in "$R"/etc/wpa_supplicant/*.conf "$R"/etc/wpa_supplicant.conf; do
  if grep -qsE '^[[:space:]]*(network|psk|password|wep_key[0-9])[[:space:]]*=' "$f"; then
    say "WiFi settings (${f#"$R"})"
  fi
done
if [ -f "$R/boot/card/wifi.txt" ] && ! grep -qs '^name=YOUR WIFI NAME' "$R/boot/card/wifi.txt"; then
  say "someone's WiFi in the card's wifi.txt"
fi
for f in "$R"/boot/card/boot-log*.txt; do say "a start's log on the card's drive (${f#"$R"})"; done

# SSH: this card's own keys (each Brick makes its own), anyone's keys or hosts
for f in "$R"/etc/dropbear/* "$R"/etc/ssh/ssh_host_*; do say "an SSH host key (${f#"$R"})"; done
for d in "$R"/root/.ssh "$R"/home/*/.ssh; do
  for f in "$d"/*; do say "SSH files (${f#"$R"})"; done
done

# passwords: only what the Debian card came with (root's own, which README.md gives); every other account locked
if [ -f "$R/etc/shadow" ] && [ -f "$CAME" ]; then
  while IFS= read -r line; do
    user="${line%%:*}"
    pass="${line#*:}"; pass="${pass%%:*}"
    case "$pass" in
      '!'*|'*'*) ;;
      *) if ! grep -qxF -- "$line" "$CAME"; then say "a password for $user that isn't the Debian card's own"; fi ;;
    esac
  done < "$R/etc/shadow"
else
  say "no /etc/shadow to look at, or none from the Debian card to look back at"
fi

# Pietato: only its own starting settings files, no sign-ins, and nothing saved from a start
for d in "$R"/root/Pietato/static "$R"/root/pietato/static "$R"/home/*/Pietato/static "$R"/home/*/pietato/static; do
  for f in "$d"/*; do
    case "${f##*/}" in
      fonts|streams.txt|radio.txt|finance.txt) ;;
      *) say "a settings file (${f#"$R"})" ;;
    esac
  done
done
for f in "$R"/var/lib/pitato/*; do
  case "${f##*/}" in
    installed-commit|setup.conf) ;;                      # (what's put in, and what was left out: setup.sh's own)
    *) say "Pietato's own saved things (${f#"$R"})" ;;
  esac
done
for d in "$R"/var/cache/pitato "$R"/root/.cache/pitato "$R"/home/*/.cache/pitato; do
  if [ -e "$d" ]; then say "Pietato's cache (${d#"$R"})"; fi
done
for d in "$R"/home/pietato/*; do                         # (your files' folders: there, and empty)
  for f in "$d"/*; do
    if [ -f "$f" ] && [ "${f##*/}" != CREDITS.txt ]; then say "a file of someone's (${f#"$R"})"; fi
  done
done
for f in "$R"/var/lib/brick/*; do say "something the card saved from a start (${f#"$R"})"; done

# histories and credentials
for d in "$R"/root "$R"/home/*; do
  for f in .bash_history .python_history .lesshst .viminfo .wget-hsts .git-credentials .netrc .gitconfig \
           .local/share/nano/search_history; do
    if [ -e "$d/$f" ]; then say "${d#"$R"}/$f"; fi
  done
done
for g in "$R"/root/Pietato/.git/config "$R"/root/pietato/.git/config "$R"/home/*/Pietato/.git/config; do
  if grep -qsiE 'extraheader|authorization|x-access-token|://[^/[:space:]]*@' "$g"; then
    say "a credential in Pietato's git settings (${g#"$R"})"
  fi
done

# what's each Brick's own
if [ -s "$R/etc/machine-id" ]; then say "a machine-id (each Brick makes its own)"; fi

echo "  hostname: $(cat "$R/etc/hostname" 2> /dev/null)"
if [ "$found" -ne 0 ]; then
  echo "Not let go: something of someone's is in it (above)."
  exit 1
fi
echo "  nothing of anyone's in it"
