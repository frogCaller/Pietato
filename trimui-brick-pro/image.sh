#!/usr/bin/env bash
# trimui-brick-pro/image.sh - Pietato's SD card image for a TrimUI Brick Pro: the Debian card in this folder
# (brickpro-debian-v2.img.xz), with Pietato put on it just as README.md's steps do by hand (this folder's setup.sh,
# run in the card's own Debian), and opening by itself when the Brick's turned on. Flash it, put your WiFi in wifi.txt
# on its drive called BRICK, turn the Brick on: Pietato. Nothing of anyone's is in it (no WiFi, keys or sign-ins:
# it's looked over before it's let go), and all the Brick starts from (what's on the card before Debian) is the
# Debian card's own, untouched. GitHub makes it for each release (.github/workflows/image.yml); on 64-bit ARM Linux
# (a Pi 4 or 5 with the 64-bit Raspberry Pi OS, say) this makes it too:
#   sudo bash trimui-brick-pro/image.sh OUT_FOLDER [NAME]
# NAME: what it's called after "pietato-" (the release's tag); the date when left out. Pietato goes in as git clone
# gets it (so Update software works): PITATO_REPO (owner/name) and PITATO_COMMIT say which (GitHub's own, there).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:?Usage: sudo bash trimui-brick-pro/image.sh OUT_FOLDER [NAME]}"
NAME="${2:-$(date +%Y-%m-%d)}"
REPO="${PITATO_REPO:-${GITHUB_REPOSITORY:-}}"
COMMIT="${PITATO_COMMIT:-${GITHUB_SHA:-}}"
BASE="${PITATO_BASE_IMG:-$HERE/brickpro-debian-v2.img.xz}"   # (the Debian card: an .img.xz, or an .img)
WITHOUT="${PITATO_IMAGE_WITHOUT:-office}"                    # (left out, as README.md's steps leave it: LibreOffice)
GROW=6G            # room to put Pietato in, taken back off at the end (the card fills itself when it first starts)
SPARE=96           # megabytes left free in it for that first start
# (for its tests, on a computer that isn't 64-bit ARM: PITATO_ANY_ARCH=1, PITATO_CLONE_FROM a folder to clone Pietato
# from, PITATO_IMAGE_SETUP a program run with the image's root folder in place of the steps in its Debian, and
# PITATO_XZ how hard it's packed)

if [ "$(id -u)" -ne 0 ]; then
  echo "Run it as root:  sudo bash trimui-brick-pro/image.sh OUT_FOLDER"
  exit 1
fi
case "$(uname -m)" in
  aarch64|arm64) ;;
  *) if [ "${PITATO_ANY_ARCH:-}" != 1 ]; then
       echo "The Brick's Debian is 64-bit ARM: run this on 64-bit ARM Linux (GitHub's ubuntu-24.04-arm, or a Pi 4"
       echo "or 5 with the 64-bit Raspberry Pi OS)."
       exit 1
     fi ;;
esac
for c in xz losetup e2fsck resize2fs dumpe2fs git python3 chroot sha256sum truncate unshare cmp; do
  command -v "$c" > /dev/null || { echo "It needs $c."; exit 1; }
done
if [ -z "$REPO" ]; then            # (run by hand from a clone: where that came from)
  REPO="$(git -C "$HERE" config --get remote.origin.url 2> /dev/null \
          | sed -nE 's#^(https://github\.com/|git@github\.com:)([^/]+/[^/]+)$#\2#p' | sed 's/\.git$//')" || true
fi
if [ -z "$REPO" ]; then
  echo "Which Pietato goes in it? PITATO_REPO=owner/name says (its repository on GitHub)."
  exit 1
fi
if [ ! -f "$BASE" ]; then echo "The Debian card's image isn't here ($BASE)."; exit 1; fi

mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
best="" most=0                         # (to work in: wherever has the most room)
for d in "${PITATO_WORK:-}" /mnt "$OUT" /var/tmp; do
  [ -n "$d" ] && [ -d "$d" ] && [ -w "$d" ] || continue
  free=$(df -Pk "$d" | awk 'NR == 2 {print $4}')
  if [ "$free" -gt "$most" ]; then most=$free; best=$d; fi
done
WORK="$(mktemp -d "$best/pietato-brick-XXXXXX")"
IMG="$WORK/brick.img"
CARD="$WORK/card.img"                  # (the Debian card as it came, to look back at)
ROOT="$WORK/root"
echo "Working in $WORK ($((most / 1048576)) GB free there)"
if [ "$most" -lt $((10 * 1048576)) ]; then echo "(Under 10 GB free: it may run out of room.)"; fi

LOOPS=()
unmount_all() {    # everything mounted in ROOT (the deepest first), and the image's partition let go
  local m
  for m in $(awk -v r="$ROOT" '$2 == r || index($2, r "/") == 1 {print $2}' /proc/mounts | sort -r); do
    umount "$m" 2> /dev/null || umount -l "$m" 2> /dev/null || true
  done
  for m in "${LOOPS[@]}"; do losetup -d "$m" 2> /dev/null || true; done
  LOOPS=()
}
cleanup() {
  set +e
  unmount_all
  rm -rf "$WORK"
}
trap cleanup EXIT

# The card's partition table. The Brick starts from what's before Debian's partition (its own first programs sit
# among the table's parts, which is why the table isn't where a tool like sfdisk would write one), so only what
# says where Debian's partition ends is ever changed: as the card itself does on a Brick, when it first starts and
# fills the card (its /opt/brick/grow.py).
cat > "$WORK/gpt.py" <<'GPT'
import struct
import sys
import zlib


def read(f):
    f.seek(512)
    head = bytearray(f.read(512))
    if head[:8] != b"EFI PART":
        sys.exit("no partition table (GPT) in it")
    hlen, crc = struct.unpack_from("<II", head, 12)
    plain = bytearray(head)
    struct.pack_into("<I", plain, 16, 0)
    at, count, each, tcrc = struct.unpack_from("<QIII", head, 72)
    f.seek(at * 512)
    table = bytearray(f.read(count * each))
    if not 92 <= hlen <= 512 or zlib.crc32(bytes(plain[:hlen])) != crc or zlib.crc32(bytes(table)) != tcrc:
        sys.exit("its partition table doesn't add up")
    return head, hlen, at, count, each, table


def debian(table, count, each):
    # Debian's partition (its number, first sector, last sector): the last one on the card, or it can't grow
    for i in range(count):
        o = i * each
        if table[o + 56:o + 128].decode("utf-16-le").strip("\0") == "debian":
            first, last = struct.unpack_from("<QQ", table, o + 32)
            if any(struct.unpack_from("<Q", table, k * each + 32)[0] > first for k in range(count)):
                sys.exit("Debian's partition isn't the last one")
            return i + 1, first, last
    sys.exit("no partition called debian")


def where(path):
    with open(path, "rb") as f:
        head, hlen, at, count, each, table = read(f)
    return debian(table, count, each) + ((count * each + 511) // 512,)


def fit(path):
    # Debian's partition made to end where the image does (whole megabytes), the table's spare copy after it
    with open(path, "r+b") as f:
        size = f.seek(0, 2) // 512
        head, hlen, at, count, each, table = read(f)
        num, first, last = debian(table, count, each)
        tables = (count * each + 511) // 512
        end = ((size - tables - 1) // 2048) * 2048 - 1
        if end <= first:
            sys.exit("the image is too small for Debian's partition")
        struct.pack_into("<Q", table, (num - 1) * each + 40, end)
        crc = zlib.crc32(bytes(table))

        def header(cur, other, entries):
            h = bytearray(head)
            struct.pack_into("<QQ", h, 24, cur, other)
            struct.pack_into("<Q", h, 48, size - tables - 2)
            struct.pack_into("<Q", h, 72, entries)
            struct.pack_into("<I", h, 88, crc)
            struct.pack_into("<I", h, 16, 0)
            struct.pack_into("<I", h, 16, zlib.crc32(bytes(h[:hlen])))
            return h

        f.seek((size - 1 - tables) * 512)              # the spare copy at the end first, then the one in use
        f.write(bytes(table).ljust(tables * 512, b"\0"))
        f.seek((size - 1) * 512)
        f.write(header(size - 1, 1, size - 1 - tables))
        f.seek(at * 512)
        f.write(table)
        f.seek(512)
        f.write(header(1, size - 1, at))
    return num, first, end, tables


def same(path, base):
    # all that's before Debian's partition is the card's own, but for the table itself
    with open(path, "rb") as f, open(base, "rb") as b:
        head, hlen, at, count, each, table = read(f)
        num, first, last = debian(table, count, each)
        tables = (count * each + 511) // 512
        f.seek(0)
        b.seek(0)
        s = 0
        while s < first:
            n = min(2048, first - s)
            mine, its = bytearray(f.read(n * 512)), bytearray(b.read(n * 512))
            for skip in [1] + list(range(at, at + tables)):
                if s <= skip < s + n:
                    k = (skip - s) * 512
                    mine[k:k + 512] = its[k:k + 512] = bytes(512)
            if mine != its:
                sys.exit(f"what's before Debian's partition isn't the card's own any more (near sector {s})")
            s += n


if sys.argv[1] == "same":
    same(sys.argv[2], sys.argv[3])
else:
    print(*{"where": where, "fit": fit}[sys.argv[1]](sys.argv[2]))
GPT
gpt() { python3 "$WORK/gpt.py" "$@"; }

attach() {         # attach VAR: a loop device for Debian's partition, in VAR (the caller's: these names are its own)
  local _num _first _last _tables _dev
  read -r _num _first _last _tables < <(gpt where "$IMG")
  _dev=$(losetup -f --show -o $((_first * 512)) --sizelimit $(((_last - _first + 1) * 512)) "$IMG")
  LOOPS+=("$_dev")
  printf -v "$1" '%s' "$_dev"
}
fsck_ok() {        # e2fsck: put right, or nothing to put right
  local rc=0
  e2fsck -pf "$1" > /dev/null || rc=$?
  [ "$rc" -le 1 ] || { echo "e2fsck found what it couldn't put right ($rc)"; exit 1; }
}
fetch_base() {     # the Debian card, as this folder has it
  case "$BASE" in
    *.xz) xz -dc "$BASE" > "$CARD" ;;
    *) cp --sparse=always "$BASE" "$CARD" ;;
  esac
  cp --sparse=always "$CARD" "$IMG"
  gpt where "$IMG" > /dev/null
  echo "The Debian card: ${BASE##*/} ($(( $(stat -c %s "$IMG") / 1048576 )) MB)"
}
grow() {           # the image GROW bigger, Debian's partition and its filesystem with it
  local dev
  truncate -s +"$GROW" "$IMG"
  gpt fit "$IMG" > /dev/null
  attach dev
  fsck_ok "$dev"
  resize2fs "$dev" > /dev/null 2>&1
  unmount_all
}
mount_image() {    # its Debian at ROOT, with what a chroot needs
  local dev
  attach dev
  mkdir -p "$ROOT"
  mount "$dev" "$ROOT"
  mount --bind /dev "$ROOT/dev"
  mount --bind /dev/pts "$ROOT/dev/pts"
  mount -t proc proc "$ROOT/proc"
  mount -t sysfs sysfs "$ROOT/sys"
  mount -t tmpfs tmpfs "$ROOT/run"
  mount -t tmpfs tmpfs "$ROOT/tmp"
  cp -a "$ROOT/etc/shadow" "$WORK/shadow"                       # (its accounts as they came, to look back at)
  mv "$ROOT/etc/resolv.conf" "$ROOT/etc/resolv.conf.pietato"    # (this computer's, to reach the internet meanwhile)
  cp -L /etc/resolv.conf "$ROOT/etc/resolv.conf"
  printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"  # (nothing installed starts up meanwhile)
  chmod 755 "$ROOT/usr/sbin/policy-rc.d"
}
in_root() {        # a command in the image's Debian, as root: on a machine called what the Brick's is (setup.sh
                   # tells a Brick Pro by it), told it's a Brick's chip as the Brick's own kernel would tell it
  printf 'arm,sun50iw10p1\0' > "$ROOT/run/compatible"
  unshare --uts -- sh -c 'hostname "$(cat "$1/etc/hostname")" && shift && exec "$@"' sh "$ROOT" \
    chroot "$ROOT" /usr/bin/env -i HOME=/root TERM=dumb LANG=C.UTF-8 LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin PITATO_COMPATIBLE_FILE=/run/compatible "$@"
}

put_in_pietato() { # Pietato's folder in root's home, as git clone makes it (README.md's steps: ~/Pietato)
  local dir="$ROOT/root/Pietato"
  rm -rf "$dir"
  git clone -q --depth 1 --branch main "${PITATO_CLONE_FROM:-https://github.com/$REPO.git}" "$dir"
  if [ -n "$COMMIT" ] && [ "$(git -C "$dir" rev-parse HEAD)" != "$COMMIT" ]; then
    git -C "$dir" fetch -q --depth 1 origin "$COMMIT"
    git -C "$dir" reset -q --hard FETCH_HEAD
  fi
  git -C "$dir" remote set-url origin "https://github.com/$REPO.git"
  echo "Pietato: $REPO at $(git -C "$dir" rev-parse --short HEAD)"
  chown -R 0:0 "$dir"
}
set_up() {         # README.md's own steps, in the card's Debian: git, then this folder's setup.sh. It asks two things
                   # of whoever runs it there: for a Home Assistant (a blank line: none), then whether to start
                   # Pietato now (nothing more to read: no)
  local parts=()
  if [ -n "$WITHOUT" ]; then parts=(--without "${WITHOUT// /,}"); fi
  if [ -n "${PITATO_IMAGE_SETUP:-}" ]; then
    "$PITATO_IMAGE_SETUP" "$ROOT" "${parts[@]}" 2>&1 | tee "$WORK/setup.log"
  else
    in_root apt-get update
    in_root apt-get install -y git ca-certificates
    printf '\n' | in_root bash /root/Pietato/trimui-brick-pro/setup.sh "${parts[@]}" 2>&1 | tee "$WORK/setup.log"
  fi
  if [ -e "$ROOT/run/pietato-brick/pid" ]; then
    echo "Pietato was started in the image as it was made: it mustn't be (setup.sh asked something new?)."
    exit 1
  fi
}
couldnt() {        # what setup.sh says it couldn't put in (an emulator that didn't build, say): said again at the
                   # end, where it's seen. The image is still made: the rest of Pietato is in it
  if grep -q "^(Couldn't" "$WORK/setup.log" 2> /dev/null; then
    echo
    echo "NOT IN THIS IMAGE (setup.sh said so as it went; making the image again may put it in):"
    grep "^(Couldn't" "$WORK/setup.log" | sed 's/^/  /'
  fi
}
there() {          # what setup.sh leaves, or it didn't get to its end
  local f
  for f in usr/local/lib/pietato-brick/run usr/local/lib/pietato-brick/brick.py usr/local/bin/pitato.py \
           usr/local/share/pitato/pitato/media.py usr/local/share/pitato/webui.py var/lib/pitato/installed-commit; do
    if [ ! -s "$ROOT/$f" ]; then echo "Pietato isn't all there in it (/$f): setup.sh didn't finish."; exit 1; fi
  done
  if [ "$(cat "$ROOT/var/lib/pitato/installed-commit")" != "$(git -C "$ROOT/root/Pietato" rev-parse HEAD)" ]; then
    echo "What setup.sh says it put in isn't the Pietato in its folder."
    exit 1
  fi
}
by_itself() {      # Pietato opens when the Brick's turned on: the card's own way (its rc.local has the line, waiting)
  local rc="$ROOT/etc/rc.local"
  if ! grep -qx '#systemctl start pitato' "$rc" 2> /dev/null; then
    echo "The card's /etc/rc.local hasn't its line for opening Pietato by itself (#systemctl start pitato)."
    exit 1
  fi
  sed -i 's/^#systemctl start pitato$/systemctl start pitato/' "$rc"
  [ -x "$rc" ] || chmod 755 "$rc"
}
tidy() {           # nothing left from making it
  rm -rf "$ROOT"/var/cache/apt/archives/*.deb "$ROOT"/var/cache/apt/archives/partial/* "$ROOT"/var/cache/apt/*.bin
  rm -rf "$ROOT"/var/lib/apt/lists/* "$ROOT"/var/tmp/*
  find "$ROOT/var/log" -type f -exec truncate -s 0 {} +
  rm -rf "$ROOT"/etc/dropbear "$ROOT"/etc/ssh/ssh_host_* "$ROOT"/var/lib/brick/*
  : > "$ROOT/etc/machine-id"                              # (each Brick makes its own)
  rm -rf "$ROOT"/root/.cache "$ROOT"/home/*/.cache
  rm -f "$ROOT"/root/.bash_history "$ROOT"/root/.python_history "$ROOT"/root/.wget-hsts "$ROOT"/root/.lesshst
  rm -f "$ROOT/usr/sbin/policy-rc.d"
  mv -f "$ROOT/etc/resolv.conf.pietato" "$ROOT/etc/resolv.conf"
}
shrink() {         # its filesystem as small as resize2fs makes it and SPARE megabytes more, what's free in it zeros
  local dev bs blocks num first last tables      # (they pack away to nothing), and the image cut to it
  attach dev
  fsck_ok "$dev"
  resize2fs -M "$dev" > /dev/null 2>&1
  bs=$(dumpe2fs -h "$dev" 2> /dev/null | awk -F: '/^Block size/ {print $2 + 0}')
  blocks=$(dumpe2fs -h "$dev" 2> /dev/null | awk -F: '/^Block count/ {print $2 + 0}')
  blocks=$(( blocks + SPARE * 1048576 / bs ))
  resize2fs "$dev" "$blocks" > /dev/null 2>&1
  fsck_ok "$dev"
  mkdir -p "$ROOT"
  mount "$dev" "$ROOT"
  dd if=/dev/zero of="$ROOT/.zeros" bs=4M status=none 2> /dev/null || true
  rm -f "$ROOT/.zeros"
  sync
  umount "$ROOT"
  unmount_all
  read -r num first last tables < <(gpt where "$IMG")
  # (Debian's partition in whole megabytes, then the table's spare copy and its header: gpt fit works back from that)
  truncate -s $(( (first + (blocks * bs / 512 + 2047) / 2048 * 2048 + tables + 1) * 512 )) "$IMG"
  gpt fit "$IMG" > /dev/null
  read -r num first last tables < <(gpt where "$IMG")
  if [ $(( (last - first + 1) * 512 )) -lt $(( blocks * bs )) ]; then
    echo "Debian's partition came out smaller than its filesystem."
    exit 1
  fi
}

# --------------------------------------------------------------------------
FILE="pietato-$NAME-brick-pro.img.xz"
echo "==> $FILE"
fetch_base
grow
mount_image
put_in_pietato
set_up
there
by_itself
tidy
bash "$HERE/image-check.sh" "$ROOT" "$WORK/shadow"
sync
unmount_all
shrink
gpt same "$IMG" "$CARD"            # (all the Brick starts from: the Debian card's own, to the byte)
echo "Compressing ($(( $(stat -c %s "$IMG") / 1048576 )) MB)"
xz -T0 "-${PITATO_XZ:-6}" -c "$IMG" > "$OUT/$FILE"
(cd "$OUT" && sha256sum "$FILE" > "$FILE.sha256")
echo "Done: $OUT/$FILE ($(( $(stat -c %s "$OUT/$FILE") / 1048576 )) MB)"
couldnt
