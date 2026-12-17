"""A TrimUI Brick Pro's own SD card image (trimui-brick-pro/image.sh, which GitHub runs for each release): the Debian
card in that folder with Pietato put on it by the folder's own setup.sh, opening by itself when the Brick's turned
on. Made here for real from the real Debian card, with a pretend setup.sh in place of the steps in the card's own
Debian (that's 64-bit ARM, and takes an hour): the card's partition table still adds up, as the Brick's own programs
and the card's first start read it, with Debian's partition the last one and ending where the image does; all the
Brick starts from (what's on the card before Debian) is the Debian card's own, to the byte; in its Debian, Pietato's
folder as git clone makes it, at the version asked for and with GitHub's address for its updates, the line that
opens Pietato at start-up on, and nothing left from making it; packed, with its checksum. No image when setup.sh
stops, or doesn't get to its end, or starts Pietato as it's made, or leaves something of someone's; and nothing left
mounted or half-made either way; what setup.sh couldn't put in (an emulator that didn't build), said at the end. Its
check (image-check.sh) on pretend cards: a clean one goes, and each kind of thing of someone's stops it. The
setup.sh it runs, tried on a pretend Brick with nobody there (the setup tests' own mount namespace): one blank line
is all it needs, nothing's started, and what it leaves is what the check lets go. And GitHub's workflow makes it, as
a job of its own; and what the folder's README says of it is right."""
import hashlib, lzma, os, re, shutil, struct, subprocess, zlib
from paths import SP, ROOT  # noqa: E402  (this test's folder of work; the Pietato folder)
ROOT = os.environ.get("PITATO_ROOT", ROOT)
FOLDER = ROOT + "/trimui-brick-pro"
S = SP + "/t_brick_image"
shutil.rmtree(S, ignore_errors=True)
os.makedirs(S + "/home")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def write(path, text="", mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    if mode is not None:
        os.chmod(path, mode)


# ---- its check, on pretend cards -------------------------------------------------------------------------------------
CAME = S + "/shadow.came"
SHADOW = "root:$6$salt$itsownpassword:20780:0:99999:7:::\ndaemon:*:20780:0:99999:7:::\n_apt:*:20780:0:99999:7:::\n"
write(CAME, SHADOW)


def clean_card(r):
    shutil.rmtree(r, ignore_errors=True)
    write(f"{r}/etc/shadow", SHADOW)
    write(f"{r}/etc/hostname", "brickpro\n")
    write(f"{r}/etc/machine-id", "")
    for f in ("streams.txt", "radio.txt", "finance.txt", "fonts/OFL.txt"):
        write(f"{r}/root/Pietato/static/{f}", "# starting settings\n")
    write(f"{r}/root/Pietato/.git/config", '[remote "origin"]\n\turl = https://github.com/someone/Pietato.git\n')
    write(f"{r}/var/lib/pitato/installed-commit", "0" * 40 + "\n")
    write(f"{r}/var/lib/pitato/setup.conf", "leave_out = office\n")
    for d in ("Videos", "Music", "Pictures", "Documents", "Games/gba"):
        os.makedirs(f"{r}/home/pietato/{d}")
    write(f"{r}/home/pietato/Games/CREDITS.txt", "Housewalk\n")
    write(f"{r}/root/.bashrc", "# its own\n")
    os.makedirs(f"{r}/var/lib/brick")
    os.makedirs(f"{r}/boot/card")


def run_check(r):
    p = subprocess.run(["bash", f"{FOLDER}/image-check.sh", r, CAME], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


R = S + "/card"
clean_card(R)
rc, out = run_check(R)
check(f"image-check.sh: a clean card goes ({rc}: {out.strip().splitlines()[-1] if out.strip() else ''})",
      rc == 0 and "found:" not in out and "hostname: brickpro" in out)
LEAKS = [
    ("an SSH host key", lambda r: write(f"{r}/etc/dropbear/dropbear_ed25519_host_key", "key")),
    ("someone's SSH key", lambda r: write(f"{r}/root/.ssh/authorized_keys", "ssh-ed25519 AAAA someone")),
    ("root's password changed", lambda r: write(f"{r}/etc/shadow", SHADOW.replace("itsownpassword", "another"))),
    ("another account with a password",
     lambda r: write(f"{r}/etc/shadow", SHADOW + "sam:$6$x$y:20780:0:99999:7:::\n")),
    ("a Home Assistant sign-in", lambda r: write(f"{r}/root/Pietato/static/homeassistant.txt", "token = abc\n")),
    ("Pietato's saved settings", lambda r: write(f"{r}/var/lib/pitato/state.json", "{}")),
    ("Pietato's cache", lambda r: write(f"{r}/var/cache/pitato/thumbs/a.jpg", "x")),
    ("a file of someone's", lambda r: write(f"{r}/home/pietato/Videos/holiday.mp4", "x")),
    ("a shell history", lambda r: write(f"{r}/root/.bash_history", "ls\n")),
    ("git's own sign-in", lambda r: write(f"{r}/root/.git-credentials", "https://sam:secret@github.com\n")),
    ("a sign-in in Pietato's git settings", lambda r: write(
        f"{r}/root/Pietato/.git/config", '[remote "origin"]\n\turl = https://sam:secret@github.com/x/Pietato.git\n')),
    ("a machine-id", lambda r: write(f"{r}/etc/machine-id", "0123456789abcdef0123456789abcdef\n")),
    ("someone's WiFi on its drive", lambda r: write(f"{r}/boot/card/wifi.txt", "name=Home\r\npassword=secret\r\n")),
    ("a start's log on its drive", lambda r: write(f"{r}/boot/card/boot-log.txt", "wlan0 ...\n")),
    ("the volume a Brick kept", lambda r: write(f"{r}/var/lib/brick/volume", "12\n")),
    ("WiFi saved in Debian",
     lambda r: write(f"{r}/etc/wpa_supplicant/wpa_supplicant.conf", 'network={\n psk="secret"\n}\n')),
]
missed = []
for name, leak in LEAKS:
    clean_card(R)
    leak(R)
    rc, out = run_check(R)
    if rc == 0 or "found:" not in out or "Not let go" not in out:
        missed.append(name)
check(f"...each kind of thing of someone's stops it ({len(LEAKS)} kinds; missed: {missed})", not missed)
clean_card(R)
write(f"{R}/boot/card/wifi.txt", "name=YOUR WIFI NAME\r\npassword=YOUR WIFI PASSWORD\r\n")
rc, out = run_check(R)
check("...the card's own wifi.txt, as it comes (nobody's WiFi), goes", rc == 0 and "found:" not in out)

# ---- the image, made for real from the real Debian card --------------------------------------------------------------
BASE_XZ = FOLDER + "/brickpro-debian-v2.img.xz"
CARD = S + "/card.img"                                # (the Debian card as it is, unpacked: to look back at)
with lzma.open(BASE_XZ) as src, open(CARD, "wb") as dst:
    while True:
        piece = src.read(8 << 20)
        if not piece:
            break
        if piece.strip(b"\0"):
            dst.write(piece)
        else:
            dst.seek(len(piece), 1)                    # (a hole where it's all zeros: it takes no room)
    dst.truncate()


def gpt(path):
    """A card image's partition table, read here by itself: what its header says, its partitions, and whether its
    sums, its spare copy and its places add up."""
    size = os.path.getsize(path) // 512
    with open(path, "rb") as f:
        f.seek(512)
        head = f.read(512)
        hlen, crc = struct.unpack_from("<II", head, 12)
        cur, other, first_use, last_use = struct.unpack_from("<QQQQ", head, 24)
        at, count, each, tcrc = struct.unpack_from("<QIII", head, 72)
        f.seek(at * 512)
        table = f.read(count * each)
        f.seek(other * 512)
        spare = f.read(512)
        spare_at = struct.unpack_from("<Q", spare, 72)[0]
        f.seek(spare_at * 512)
        spare_table = f.read(count * each)
    plain = bytearray(head)
    struct.pack_into("<I", plain, 16, 0)
    splain = bytearray(spare)
    struct.pack_into("<I", splain, 16, 0)
    parts = []
    for i in range(count):
        e = table[i * each:(i + 1) * each]
        if any(e[:16]):
            first, last = struct.unpack_from("<QQ", e, 32)
            parts.append({"n": i + 1, "id": e[16:32].hex(), "first": first, "last": last, "kind": e[:16].hex(),
                          "name": e[56:128].decode("utf-16-le").strip("\0")})
    tables = (count * each + 511) // 512
    adds_up = (head[:8] == b"EFI PART" and zlib.crc32(bytes(plain[:hlen])) == crc and zlib.crc32(table) == tcrc
               and cur == 1 and other == size - 1 and spare[:8] == b"EFI PART"
               and zlib.crc32(bytes(splain[:hlen])) == struct.unpack_from("<I", spare, 16)[0]
               and struct.unpack_from("<QQ", spare, 24) == (size - 1, 1) and spare_table == table
               and spare_at == size - 1 - tables and last_use == size - tables - 2
               and all(first_use <= p["first"] <= p["last"] <= last_use for p in parts))
    return {"size": size, "disk": head[56:72].hex(), "at": at, "count": count, "first_use": first_use,
            "last_use": last_use, "parts": parts, "adds_up": adds_up, "tables": tables}


def before_debian(path, upto, skip):
    """What's on a card before Debian's partition, but for the sectors of its partition table (skip): its sum."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for s in range(0, upto, 2048):
            piece = bytearray(f.read(min(2048, upto - s) * 512))
            for k in skip:
                if s <= k < s + 2048:
                    piece[(k - s) * 512:(k - s + 1) * 512] = bytes(512)
            h.update(piece)
    return h.hexdigest()


def inside(image, part, path, cat=True):
    """A file in an image's Debian (its filesystem cut out to a file of its own first: debugfs reads it there)."""
    fs = image + ".ext4"
    if not os.path.exists(fs):
        with open(image, "rb") as f, open(fs, "wb") as o:
            f.seek(part["first"] * 512)
            left = (part["last"] - part["first"] + 1) * 512
            while left:
                piece = f.read(min(8 << 20, left))
                left -= len(piece)
                if piece.strip(b"\0"):
                    o.write(piece)
                else:
                    o.seek(len(piece), 1)
            o.truncate()
    r = subprocess.run(["debugfs", "-R", f"{'cat' if cat else 'stat'} {path}", fs], capture_output=True)
    return r.stdout.decode(errors="replace") if b"File not found" not in r.stderr + r.stdout else None


base = gpt(CARD)
deb = base["parts"][-1]
check(f"the Debian card itself: its table adds up, kept where the Brick's own first programs leave it room (sector "
      f"{base['at']}), Debian's partition the last ({[p['name'] for p in base['parts']]})",
      base["adds_up"] and base["at"] > 34 and deb["name"] == "debian"
      and all(p["first"] < deb["first"] for p in base["parts"][:-1]))

# a GitHub of its own for Pietato's folder: two versions, the older one asked for
ORIGIN = S + "/origin"
GIT_ENV = dict(os.environ, HOME=S + "/home", GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="Sam", GIT_COMMITTER_NAME="Sam",
               GIT_AUTHOR_EMAIL="sam@example.com", GIT_COMMITTER_EMAIL="sam@example.com")
for name in ("GIT_CONFIG_GLOBAL", "XDG_CONFIG_HOME", "GIT_DIR", "GIT_WORK_TREE"):
    GIT_ENV.pop(name, None)


def git(*args):
    r = subprocess.run(["git", "-C", ORIGIN] + list(args), env=GIT_ENV, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


os.makedirs(ORIGIN + "/trimui-brick-pro")
git("init", "-q", "-b", "main")
git("config", "uploadpack.allowAnySHA1InWant", "true")      # (as GitHub lets a version be asked for by its id)
write(ORIGIN + "/trimui-brick-pro/setup.sh", "# the Brick's own\n")
write(ORIGIN + "/pitato.py", "# Pietato\n")
git("add", "-A")
git("commit", "-q", "-m", "one")
WANTED = git("rev-parse", "HEAD")
write(ORIGIN + "/pitato.py", "# Pietato, newer\n")
git("commit", "-q", "-a", "-m", "two")

PRETEND = S + "/pretend-setup.sh"
write(PRETEND, f"""#!/bin/bash
# A pretend setup.sh, on this computer in place of the real one in the card's Debian: what it was run with kept,
# and what the real one leaves there (PRETEND: something else, to see the image isn't let go)
R="$1"; shift
echo "$*" > {S}/setup.args
case "${{PRETEND:-}}" in stops) echo "(a pretend setup.sh that stops)"; exit 3 ;; esac
mkdir -p "$R/usr/local/lib/pietato-brick" "$R/usr/local/share/pitato/pitato" "$R/var/lib/pitato" \\
  "$R/home/pietato/Videos" "$R/home/pietato/Games" "$R/root/Pietato/static/fonts"
printf '#!/bin/bash\\n' > "$R/usr/local/lib/pietato-brick/run"; chmod 755 "$R/usr/local/lib/pietato-brick/run"
echo "# its helper" > "$R/usr/local/lib/pietato-brick/brick.py"
echo "# Pietato" > "$R/usr/local/bin/pitato.py"
echo "# media mode" > "$R/usr/local/share/pitato/pitato/media.py"
echo "# the web page" > "$R/usr/local/share/pitato/webui.py"
echo "# streams" > "$R/root/Pietato/static/streams.txt"
git -c safe.directory='*' -C "$R/root/Pietato" rev-parse HEAD > "$R/var/lib/pitato/installed-commit"
printf 'leave_out = office\\n' > "$R/var/lib/pitato/setup.conf"
head -c 3000000 /dev/urandom > "$R/usr/local/share/pitato/pitato/big.bin"      # (something of a size)
echo "(Couldn't build a pretend emulator: its games won't start.)"
echo "a package list" > "$R/var/lib/apt/lists/one"; echo "a log" > "$R/var/log/dpkg.log"
echo "ls" > "$R/root/.bash_history"
case "${{PRETEND:-}}" in
  half) rm "$R/usr/local/share/pitato/webui.py" ;;
  started) mkdir -p "$R/run/pietato-brick"; echo 123 > "$R/run/pietato-brick/pid" ;;
  leak) mkdir -p "$R/root/.ssh"; echo "ssh-ed25519 AAAA someone" > "$R/root/.ssh/authorized_keys" ;;
esac
""", 0o755)


def build(out, base_img=None, pretend="", arch="1"):
    env = dict(os.environ, PITATO_REPO="someone/Pietato", PITATO_CLONE_FROM="file://" + ORIGIN,
               PITATO_COMMIT=WANTED, PITATO_IMAGE_SETUP=PRETEND, PITATO_XZ="0", PITATO_WORK=S + "/work",
               PRETEND=pretend, HOME=S + "/home", GIT_CONFIG_NOSYSTEM="1")
    for name in ("GITHUB_REPOSITORY", "GITHUB_SHA", "GIT_CONFIG_GLOBAL", "PITATO_ANY_ARCH", "PITATO_BASE_IMG"):
        env.pop(name, None)
    if arch:
        env["PITATO_ANY_ARCH"] = arch
    if base_img:
        env["PITATO_BASE_IMG"] = base_img
    os.makedirs(S + "/work", exist_ok=True)
    p = subprocess.run(["unshare", "-m", "bash", FOLDER + "/image.sh", out, "test"], env=env,
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900)
    return p.returncode, p.stdout + p.stderr


def left():
    """What a try left behind: in its folder of work, mounted, or held as a loop device."""
    mounts = [ln.split()[1] for ln in open("/proc/mounts") if S in ln.split()[1]]
    loops = subprocess.run(["losetup", "-a"], capture_output=True, text=True).stdout
    return os.listdir(S + "/work"), mounts, [ln for ln in loops.splitlines() if S in ln]


OUT = S + "/out"
rc, said = build(OUT)
open(S + "/build.out", "w").write(said)
NAME = "pietato-test-brick-pro.img.xz"
made = sorted(os.listdir(OUT)) if os.path.isdir(OUT) else []
check(f"image.sh, from the Debian card in the folder: an image, called after the release, and its checksum ({rc}: "
      f"{made})", rc == 0 and made == [NAME, NAME + ".sha256"] and "nothing of anyone's in it" in said)
if rc != 0:
    print(said[-3000:])
check(f"...nothing left mounted, held or half-made ({left()})", left() == ([], [], []))
tail = said[said.index("Done: "):] if "Done: " in said else ""
check("...what setup.sh said it couldn't put in (an emulator that didn't build) is said again at the end, where "
      "it's seen; the image is made all the same", "NOT IN THIS IMAGE" in tail
      and "  (Couldn't build a pretend emulator: its games won't start.)" in tail)
IMG = S + "/made.img"
packed = hashlib.sha256()
if rc == 0:
    with open(f"{OUT}/{NAME}", "rb") as f:
        packed.update(f.read())
    with lzma.open(f"{OUT}/{NAME}") as src, open(IMG, "wb") as dst:
        shutil.copyfileobj(src, dst, 8 << 20)
summed = open(f"{OUT}/{NAME}.sha256").read().split() if rc == 0 else []
check("...the checksum is the packed image's", summed == [packed.hexdigest(), NAME])
new = gpt(IMG) if rc == 0 else {"parts": [{}], "adds_up": False, "size": 0, "tables": 0}
its = new["parts"][-1]
check(f"its partition table adds up (its sums, its spare copy at the image's end), and is where the Debian card's is "
      f"(sector {new.get('at')}), the card's own ({new.get('disk')})", new["adds_up"] and new.get("at") == base["at"]
      and new.get("disk") == base["disk"] and new.get("count") == base["count"]
      and new.get("first_use") == base["first_use"])
check(f"...every partition before Debian's as it was; Debian's the same one (its name, its id, where it starts), the "
      f"last, ending where the image does, on a whole megabyte ({its.get('first')} to {its.get('last')} of "
      f"{new['size']} sectors)", new["parts"][:-1] == base["parts"][:-1]
      and {k: its.get(k) for k in ("n", "id", "first", "kind", "name")}
      == {k: deb[k] for k in ("n", "id", "first", "kind", "name")}
      and (its.get("last", 0) + 1) % 2048 == 0 and its.get("last") == new["size"] - new["tables"] - 2)
skip = [1] + list(range(base["at"], base["at"] + base["tables"]))
check("all the Brick starts from (what's on the card before Debian's partition: its first programs, its kernel, its "
      "drive called BRICK with the blank wifi.txt) is the Debian card's own, to the byte",
      rc == 0 and before_debian(IMG, deb["first"], skip) == before_debian(CARD, deb["first"], skip))
if rc == 0:
    fs = subprocess.run(["e2fsck", "-fn", IMG + ".ext4"], capture_output=True, text=True) if inside(
        IMG, its, "/etc/hostname") else None
    told = dict(re.findall(r"^(Block count|Free blocks|Block size):\s+(\d+)$", subprocess.run(
        ["dumpe2fs", "-h", IMG + ".ext4"], capture_output=True, text=True).stdout, re.M))
    blocks, free, bs = (int(told.get(k, 0)) for k in ("Block count", "Free blocks", "Block size"))
    check(f"its Debian: a filesystem with nothing wrong in it (e2fsck: {fs.returncode if fs else None}), that fits "
          f"its partition, with room for the Brick's first start ({free * bs >> 20} MB free)",
          fs is not None and fs.returncode == 0 and 0 < blocks * bs <= (its["last"] - its["first"] + 1) * 512
          and free * bs >= 64 << 20)
    rclocal = inside(IMG, its, "/etc/rc.local") or ""
    mode = re.search(r"Mode:\s+(\d+)", inside(IMG, its, "/etc/rc.local", cat=False) or "")
    check(f"...Pietato opens by itself when the Brick's turned on: the card's own line for it in /etc/rc.local, on "
          f"({[ln for ln in rclocal.splitlines() if 'pitato' in ln and not ln.startswith('# ')]}, mode "
          f"{mode.group(1) if mode else None})", "\nsystemctl start pitato\n" in rclocal
          and "#systemctl start pitato" not in rclocal and mode is not None and mode.group(1) == "0755")
    conf = inside(IMG, its, "/root/Pietato/.git/config") or ""
    head = (inside(IMG, its, "/root/Pietato/.git/HEAD") or "").strip()
    at = (inside(IMG, its, "/root/Pietato/.git/" + head[5:]) or "").strip() if head.startswith("ref: ") else head
    check(f"...Pietato's folder in root's home, as git clone makes it: the version asked for ({at[:10]}, of two), "
          f"and GitHub's own address to update from", at == WANTED
          and "# Pietato\n" == inside(IMG, its, "/root/Pietato/pitato.py")
          and "url = https://github.com/someone/Pietato.git" in conf and ORIGIN not in conf)
    args = open(S + "/setup.args").read().strip()
    check(f"...setup.sh run as the folder's README runs it (with: {args}), and what it put in noted as that version",
          args == "--without office"
          and (inside(IMG, its, "/var/lib/pitato/installed-commit") or "").strip() == WANTED
          and inside(IMG, its, "/usr/local/lib/pietato-brick/run") is not None)
    check("...nothing left from making it: no package lists, logs emptied, no history, the card's own resolv.conf "
          "back, nothing that stops programs starting, no machine-id (each Brick makes its own)",
          inside(IMG, its, "/var/lib/apt/lists/one") is None and inside(IMG, its, "/var/log/dpkg.log") == ""
          and inside(IMG, its, "/root/.bash_history") is None and inside(IMG, its, "/usr/sbin/policy-rc.d") is None
          and inside(IMG, its, "/etc/resolv.conf") == inside(CARD, deb, "/etc/resolv.conf")
          and inside(IMG, its, "/etc/resolv.conf.pietato") is None and inside(IMG, its, "/etc/machine-id") == ""
          and inside(IMG, its, "/run/compatible") is None)
    check("...and the card's own left as it was: how it starts, its terminal, its accounts, its name",
          all(inside(IMG, its, f) == inside(CARD, deb, f) and inside(CARD, deb, f)
              for f in ("/opt/brick/rc", "/opt/brick/console.py", "/opt/brick/grow.py", "/etc/inittab", "/etc/shadow",
                        "/etc/hostname")))

# ---- when it mustn't be let go ---------------------------------------------------------------------------------------
for pretend, why, says in (
        ("stops", "setup.sh stops", "a pretend setup.sh that stops"),
        ("half", "setup.sh doesn't get to its end", "Pietato isn't all there in it"),
        ("started", "Pietato's started as it's made", "Pietato was started in the image as it was made"),
        ("leak", "something of someone's is left in it", "Not let go: something of someone's is in it")):
    out_dir = f"{S}/out-{pretend}"
    rc, said = build(out_dir, base_img=CARD, pretend=pretend)
    got = os.listdir(out_dir) if os.path.isdir(out_dir) else []
    check(f"{why}: no image ({rc}, {got}), it says why, and nothing's left mounted, held or half-made ({left()})",
          rc != 0 and not got and says in said and left() == ([], [], []))
rc, said = build(S + "/out-arch", base_img=CARD, arch="")
check(f"on a computer that isn't 64-bit ARM (the Brick's Debian is): it says where to run it, and does nothing ({rc})",
      (rc != 0 and "64-bit ARM" in said and not os.path.isdir(S + "/out-arch"))
      or os.uname().machine in ("aarch64", "arm64"))

# ---- the setup.sh it runs, with nobody there: on a pretend Brick, one blank line is all it's given -------------------
F = SP + "/setupspin/full"
shutil.rmtree(F + "/repo", ignore_errors=True)
shutil.copytree(ROOT, F + "/repo", symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.img.xz"))
write(S + "/compatible", "arm,sun50iw10p1\0")
write(S + "/os-release", 'PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\nNAME="Debian GNU/Linux"\nVERSION_ID="12"\n'
                         'VERSION_CODENAME=bookworm\nID=debian\n')
write(S + "/answers.txt", "\n")
for f in ("hold.log", "stub.log"):
    if os.path.exists(f"{F}/{f}"):
        os.remove(f"{F}/{f}")
env = dict(os.environ, HOLD_LOG=F + "/hold.log", STUB_LOG=F + "/stub.log", HANDHELD_MODE="1", SETUP_GIT="1",
           PITATO_COMPATIBLE_FILE=S + "/compatible", PITATO_MODEL_FILE=S + "/no-model", OS_RELEASE=S + "/os-release",
           SETUP_STDIN=S + "/answers.txt", SETUP_ARGS="--without office", SETUP_SCRIPT="trimui-brick-pro/setup.sh",
           EXTRA_BIN=SP + "/setupspin/handbin")
for k in ("GIT_TERMINAL_PROMPT", "PITATO_OS_RELEASE", "PIETATO_SETUP_UI", "PITATO_MODEL_FILE"):
    env.pop(k, None)
p = subprocess.run(["unshare", "-m", "-u", "sh", "-c", 'hostname brickpro && exec bash "$0"', F + "/inner.sh"],
                   env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1500)
spin = p.stdout + p.stderr
open(S + "/setup.out", "w").write(spin)
stub = open(F + "/stub.log").read().splitlines() if os.path.exists(F + "/stub.log") else []


def report(key):
    m = re.search(rf"^{re.escape(key)}: (.*)$", spin, re.M)
    return m.group(1) if m else None


check(f"the Brick's setup.sh on a pretend Brick, given one blank line and nothing more (as image.sh gives it): it "
      f"knows the Brick, and gets to its end ({report('SETUP EXIT')})", report("SETUP EXIT") == "0"
      and "Setting up for the TrimUI Brick Pro" in spin and "All set." in spin
      and "==> Putting in the Brick's own pieces" in spin and "stopped before it was done" not in spin)
started = [ln for ln in stub if re.search(r"systemctl (start|restart|enable --now) pitato( |$)", ln)]
check(f"...nothing of Pietato's started by it (asked of systemctl: {started}), no Home Assistant taken from it",
      not started and report("HA FILE") == "[]" and "No such file" not in (report("STATIC") or ""))
check(f"...what it leaves is what image-check.sh lets go: its settings folder ({report('STATIC')}), what it saves "
      f"({report('VARLIB')}), and LibreOffice left out for the next update too ({report('SETUP CONF')})",
      (report("STATIC") or "").strip("[] ").split() == ["finance.txt", "fonts", "radio.txt", "streams.txt"]
      and (report("VARLIB") or "").strip("[] ").split() == ["installed-commit", "setup.conf"]
      and report("SETUP CONF") == "[office]")

# ---- who makes it, and where it's said -------------------------------------------------------------------------------
flow = open(ROOT + "/.github/workflows/image.yml").read()
job = flow[flow.index("\n  brick:\n"):] if "\n  brick:\n" in flow else ""
check("GitHub's image workflow makes it for each release, as a job of its own beside the Pi's images (they don't wait "
      "on it), on 64-bit ARM, and attaches it to the release", "runs-on: ubuntu-24.04-arm" in job
      and 'bash trimui-brick-pro/image.sh "$RUNNER_TEMP/images" "$NAME"' in job and "gh release upload" in job
      and "\n  image:\n" in flow and 'bash image/build.sh "$RUNNER_TEMP/images" "$NAME"' in flow[:flow.index(job)])
readme = open(FOLDER + "/README.md").read()             # (its owner's to word: only what it gets wrong is looked for)
named = re.findall(r"pietato-[^`\s)]*\.img\.xz", readme)
rc = inside(CARD, deb, "/etc/rc.local") or ""
line = "systemctl start pitato"
seds = re.findall(r"sed -i '([^']+)' /etc/rc\.local", readme)
after = [subprocess.run(["sed", "-e", e], input=rc, capture_output=True, text=True).stdout for e in seds]
check(f"the folder's README: a release's image for the Brick, where it names one, by the name image.sh gives it "
      f"({named}); and what it gives to have the Debian card open Pietato by itself, where it gives any ({seds}), "
      f"takes the # off the card's own line for that in /etc/rc.local and changes nothing else in it",
      all(n.endswith("-brick-pro.img.xz") for n in named) and rc.count(f"\n#{line}\n") == 1
      and all(x == rc.replace(f"\n#{line}\n", f"\n{line}\n") for x in after)
      and ("rc.local" not in readme or bool(seds) or f"`#{line}`" in readme))

if not all(ok_all):
    print(open(S + "/build.out").read()[-2500:] if os.path.exists(S + "/build.out") else "")
    print(spin[-2500:])
print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
