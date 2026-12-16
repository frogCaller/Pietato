"""A quick update: the real setup.sh --update, asked by System > Update software (which gives it a file to make when
that's all it did: PIETATO_UPDATE_QUICK), on a Pi set up before. When nothing has changed since the version put in
last but Pietato's own files (its Python, the web page, Housewalk; or what's never put in: the docs, the tests, the
scripts beside it, a TrimUI Brick Pro's own folder), just those are put in again (the pitato folder a fresh copy, in
whole: no module the new version hasn't, nothing half there), the web page starts again, what's put in is noted, and
it says so: no package looked at, no emulator, and no restart of the Pi. Anything else changed (setup.sh itself,
native or patches, a file it doesn't know), run by hand, a Pi not set up before, or what was put in last not known:
the whole of it, as ever. Then the real update's own script (pitato/update.py's) with the real setup.sh: main's newest
fetched and put in the quick way, and just Pietato started again; with setup.sh changed too, the whole of it (stopped
here at its first package). Everything in a mount namespace of its own (tests/fixtures/setupspin has the like): what
it writes is on tmpfs there."""
import os, shutil, subprocess, sys, time

from paths import SP, ROOT, TESTS  # noqa: E402  (this test's folder of work; the Pietato folder; tests)
sys.path.insert(0, TESTS)
try:
    import evdev  # noqa: F401
except ImportError:
    sys.path.insert(0, SP + "/evdevlib")
import pietato_all as g  # noqa: E402

W = SP + "/t_update_quick"
USER = "gpitest"
ROOT = os.environ.get("PITATO_ROOT", ROOT)
shutil.rmtree(W, ignore_errors=True)
os.makedirs(W + "/bin")
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


def read(path):
    try:
        return open(path).read()
    except OSError:
        return ""


os.makedirs(W + "/home")
OWN = dict(os.environ, HOME=W + "/home", XDG_CONFIG_HOME=W + "/home/.config", GIT_CONFIG_NOSYSTEM="1")
# (git with no settings but this test's: not this computer's own, which may want every commit signed, say)


def sh(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=OWN)
    if r.returncode != 0:
        raise SystemExit(f"{cmd}: {r.stderr}")
    return r.stdout.strip()


# ---- a Pietato folder on GitHub: the real one's files, and versions that change this or that -------------------------
WORK = W + "/work"
os.makedirs(WORK)
for name in ("setup.sh", "pitato.py", "start.sh", "stop.sh", "uninstall.sh", "README.md", "LICENSE"):
    shutil.copy(f"{ROOT}/{name}", WORK)
for folder in ("pitato", "templates", "native", "patches"):
    shutil.copytree(f"{ROOT}/{folder}", f"{WORK}/{folder}", ignore=shutil.ignore_patterns("__pycache__"))
os.makedirs(WORK + "/static/fonts"); os.makedirs(WORK + "/housewalk"); os.makedirs(WORK + "/docs")
for f in sorted(os.listdir(ROOT + "/static/fonts"))[:3]:
    shutil.copy(f"{ROOT}/static/fonts/{f}", WORK + "/static/fonts")
for f in ("housewalk.gba", "CREDITS.txt", "editor.html"):
    shutil.copy(f"{ROOT}/housewalk/{f}", WORK + "/housewalk")
shutil.copy(ROOT + "/docs/setup.md", WORK + "/docs")
GIT = ["git", "-C", WORK, "-c", "user.name=Sam", "-c", "user.email=sam@example.com"]
sh(["git", "init", "-q", "-b", "main", WORK])
CLOCK = [1_760_000_000]


def version(msg, change):
    """The next version: change() made to the folder, committed. Its id."""
    change()
    CLOCK[0] += 3600
    sh(GIT + ["add", "-A"])
    env = dict(OWN, GIT_AUTHOR_DATE=f"@{CLOCK[0]} +0000", GIT_COMMITTER_DATE=f"@{CLOCK[0]} +0000")
    r = subprocess.run(GIT + ["commit", "-qm", msg], env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(r.stderr)
    return sh(GIT + ["rev-parse", "HEAD"])


def write(path, text, mode="w"):
    os.makedirs(os.path.dirname(f"{WORK}/{path}"), exist_ok=True)
    with open(f"{WORK}/{path}", mode) as f:
        f.write(text)


def app_change():
    write("pitato/app.py", "\n# (a line more, in the version after)\n", "a")
    write("pitato/new_in_b.py", '"""A module the version before hadn\'t."""\n')
    os.remove(WORK + "/pitato/fortune.py")                    # (and one it had, gone)
    write("pitato/screens/home.py", "\n# (and here)\n", "a")
    write("pitato.py", "\n# (and in what starts it)\n", "a")
    write("pitato/webui.py", "\n# (the web page's server too)\n", "a")
    write("templates/index.html", "\n<!-- the page too -->\n", "a")
    write("housewalk/CREDITS.txt", "\nA line more.\n", "a")
    write("static/fonts/A new one.txt", "a typeface's note\n")


A = version("As it's set up", lambda: None)
B = version("Pietato's own files", app_change)
C = version("Never put in", lambda: (write("docs/setup.md", "\nMore words.\n", "a"),
                                     write("tests/test_x.py", "x = 1\n"),
                                     write("README.md", "\nMore.\n", "a"), write("stop.sh", "\n# more\n", "a"),
                                     write(".github/workflows/tests.yml", "name: Tests\n"),
                                     write("licenses/one.txt", "a licence\n"), write("image/build.sh", "# build\n"),
                                     write("esp32/pietato_led/pietato_led.ino", "// a sketch\n"),
                                     write("trimui-brick-pro/setup.sh", "# (a TrimUI Brick Pro's own)\n"),
                                     write("trimui-brick-pro/README.md", "A Brick Pro's.\n"),
                                     write("THIRD-PARTY-LICENSES.md", "More of them.\n")))
D = version("setup.sh", lambda: write("setup.sh", "\n# (a line more: what it sets up may have changed)\n", "a"))
E = version("The web page again", lambda: write("templates/index.html", "\n<!-- again -->\n", "a"))
F = version("native", lambda: write("native/rcheevos_glue.c", "\n/* more */\n", "a"))
G = version("A patch", lambda: write("patches/gambatte-link.patch", "\n", "a"))
H = version("A file it doesn't know", lambda: write("Makefile", "all:\n"))
names = {v: n for n, v in (("A", A), ("B", B), ("C", C), ("D", D), ("E", E), ("F", F), ("G", G), ("H", H))}

# ---- stand-ins: a package tool that stops it there (the whole of setup.sh got that far), systemctl noted -------------
STUBS = {
    "apt-get": f'#!/bin/bash\necho "apt-get $*" >> {W}/calls\nexit 77\n',
    "systemctl": f'#!/bin/bash\necho "systemctl $*" >> {W}/calls\n'
                 f'if [ "$1" = restart ] && [ "$2" = pitato ] && [ -e {W}/app.fails ]; then exit 1; fi\n'
                 f'if [ "$1" = is-active ] && [ "${{@: -1}}" = pitato ] && [ -e {W}/app.off ]; then exit 3; fi\n'
                 f'exit 0\n',
    "systemd-inhibit": "#!/bin/bash\nexit 0\n",
    "reboot": f'#!/bin/bash\necho "reboot" >> {W}/calls\n',
}
for name, body in STUBS.items():
    open(f"{W}/bin/{name}", "w").write(body)
    os.chmod(f"{W}/bin/{name}", 0o755)
SHARE = "/usr/local/share/pitato"
open(W + "/inner.sh", "w").write(f"""#!/bin/bash
# Inside `unshare -m`: what setup.sh writes on tmpfs here only, a Pietato folder cloned from the test's GitHub (as its
# user's), a Pi set up before by version WAS (or not: NOT_SET_UP; or with WAS_TEXT as what's noted). Then setup.sh
# --update at version REV (MODE=setup; QUICK=yes: asked the quick way), or the update's own script (MODE=update: the
# folder at WAS, GitHub's main at REV). What it left, copied out for the test.
set -e
mount --make-rprivate /
for d in /srv /usr/local /etc/systemd/system /var/tmp /home /boot /var/lib/pitato; do
  mkdir -p "$d"; mount -t tmpfs -o mode=755 tmpfs "$d"
done
chmod 1777 /var/tmp
mkdir -p /usr/local/bin /usr/local/share /home/{USER} /srv/run
chown {USER}:{USER} /home/{USER} /srv
cp -a {W}/origin.git /srv/origin.git
chown -R {USER}:{USER} /srv/origin.git
as_user() {{ runuser -u {USER} -- env HOME=/home/{USER} "$@"; }}
( cd /srv && as_user git clone -q /srv/origin.git /srv/pitato \\
  && as_user git -C /srv/pitato -c advice.detachedHead=false reset -q --hard "$AT" )
if [ -z "$NOT_SET_UP" ]; then
  printf '[Unit]\\n' > /etc/systemd/system/pitato.service
  printf '[Unit]\\n' > /etc/systemd/system/pitato-web.service
  mkdir -p {SHARE}/pitato/screens {SHARE}/templates
  for f in {SHARE}/pitato/app.py {SHARE}/pitato/fortune.py {SHARE}/pitato/screens/home.py /usr/local/bin/pitato.py \\
           {SHARE}/webui.py {SHARE}/templates/index.html; do echo "the version before's" > "$f"; done
fi
if [ -n "$DIRTY" ]; then                 # (a file changed by hand in the folder, as its owner: not a version's)
  as_user bash -c 'echo "# changed here, by hand" >> "/srv/pitato/$0"' "$DIRTY"
fi
if [ -n "$WAS_TEXT" ]; then printf '%s\\n' "$WAS_TEXT" > /var/lib/pitato/installed-commit
elif [ -n "$WAS" ]; then printf '%s\\n' "$WAS" > /var/lib/pitato/installed-commit; fi
export PATH="{W}/bin:$PATH"
rc=0
cd /
if [ "$MODE" = update ]; then
  bash {W}/update.sh /srv/pitato {USER} > {W}/out.log 2>&1 || rc=$?
  cp /srv/run/update.log {W}/update.log 2> /dev/null || true
  cp /srv/run/update.status {W}/status 2> /dev/null || true
  ls /srv/run > {W}/run.left
elif [ "$QUICK" = yes ]; then
  PIETATO_UPDATE_QUICK=/srv/run/quick SUDO_USER={USER} bash /srv/pitato/setup.sh --update < /dev/null \\
    > {W}/out.log 2>&1 || rc=$?
else
  SUDO_USER={USER} bash /srv/pitato/setup.sh --update < /dev/null > {W}/out.log 2>&1 || rc=$?
fi
echo "$rc" > {W}/rc
if [ -e /srv/run/quick ]; then echo yes > {W}/said_quick; fi
cp /var/lib/pitato/installed-commit {W}/installed 2> /dev/null || true
git -c safe.directory='*' -C /srv/pitato rev-parse HEAD > {W}/head
find /srv/pitato ! -user {USER} | head -n 5 > {W}/not_theirs
( cd /usr/local && find . \\( -type f -o -type d \\) ! -name '*.pyc' | sort ) > {W}/left
( cd /usr/local && find . -name '*.pyc' | wc -l ) > {W}/compiled
mkdir -p {W}/got
cp -a /usr/local/bin {W}/got/ 2> /dev/null || true
cp -a {SHARE} {W}/got/share 2> /dev/null || true
exit 0
""")


def run(at, was=None, mode="setup", quick=True, **more):
    """setup.sh --update (or the update's own script) in its namespace: what it left."""
    for f in ("calls", "out.log", "rc", "said_quick", "installed", "left", "compiled", "update.log", "status", "head",
              "run.left", "not_theirs"):
        if os.path.exists(f"{W}/{f}"):
            os.remove(f"{W}/{f}")
    shutil.rmtree(W + "/got", ignore_errors=True)
    shutil.rmtree(W + "/origin.git", ignore_errors=True)
    sh(["git", "clone", "-q", "--bare", WORK, W + "/origin.git"])
    if mode == "update":                                # (GitHub's main at `at`; the folder at `was`)
        sh(["git", "-C", W + "/origin.git", "update-ref", "refs/heads/main", at])
    env = dict(os.environ, AT=was if mode == "update" else at, WAS=was or "", MODE=mode,
               QUICK="yes" if quick else "", **more)
    t0 = time.monotonic()
    r = subprocess.run(["unshare", "-m", "bash", W + "/inner.sh"], env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"the namespace: {r.stderr[-600:]}")
    calls = read(W + "/calls").splitlines()
    return {"rc": int(read(W + "/rc") or -1), "quick": os.path.exists(W + "/said_quick"),
            "installed": read(W + "/installed").strip(), "out": read(W + "/out.log"), "calls": calls,
            "apt": [c for c in calls if c.startswith("apt-get")], "left": read(W + "/left").split("\n"),
            "not_theirs": read(W + "/not_theirs").split(),
            "took": time.monotonic() - t0, "status": read(W + "/status").strip(), "head": read(W + "/head").strip(),
            "log": read(W + "/update.log"), "run_left": read(W + "/run.left").split()}


def in_version(v, pattern):
    """A version's files matching pattern, as git lists them."""
    return [p for p in sh(["git", "-C", WORK, "ls-tree", "-r", "--name-only", v]).split("\n")
            if p.startswith(pattern[0]) and p.endswith(pattern[1])]


def show(v, path):
    return subprocess.run(["git", "-C", WORK, "show", f"{v}:{path}"], capture_output=True, env=OWN).stdout


def got(path):
    try:
        return open(f"{W}/got/{path}", "rb").read()
    except OSError:
        return None


QUICK_WORDS = "Putting in Pietato's own files"

# ---- Pietato's own files changed, and nothing else: just those put in ------------------------------------------------
r = run(B, was=A)
check(f"an update that changed Pietato's own files and nothing else: setup.sh --update puts them in and says that's "
      f"all it did ({r['took']:.1f} s; {r['out'].strip().splitlines()[-1:]})", r["rc"] == 0 and r["quick"]
      and QUICK_WORDS in r["out"] and "All set" in r["out"])
check(f"...no package looked at, no emulator; the web page started again, and nothing else: not Pietato itself "
      f"(Update software does that, last), not the Pi ({r['calls']})", r["apt"] == []
      and r["calls"] == ["systemctl restart pitato-web"] and "Installing packages" not in r["out"])
check(f"...nothing of root's left in the Pietato folder (git couldn't change it at the next update: "
      f"{r['not_theirs']})", r["not_theirs"] == [])
want = sorted("./share/pitato/" + p for p in in_version(B, ("pitato/", ".py")) if p.count("/") <= 2)
have = sorted(p for p in r["left"] if p.startswith("./share/pitato/pitato/") and p.endswith(".py"))
check(f"...the pitato folder: the new version's modules, each as it is there ({len(have)}), the one it hadn't before "
      f"there, the one it has no more gone, nothing half put in left beside it",
      have == want and len(have) > 100 and "./share/pitato/pitato/new_in_b.py" in have
      and "./share/pitato/pitato/fortune.py" not in have
      and all(got("share/" + p[len("./share/pitato/"):]) == show(B, p[len("./share/pitato/"):]) for p in have)
      and not [p for p in r["left"] if p.endswith((".new", ".old"))])
check("...what starts it, the web page's server and page, Housewalk, the typefaces, the consoles' pictures and the "
      "sounds: the new version's",
      got("bin/pitato.py") == show(B, "pitato.py") and got("share/webui.py") == show(B, "pitato/webui.py")
      and all(got("share/templates/" + f) == show(B, "templates/" + f) for f in ("index.html", "play.html", "play.js"))
      and all(got("share/housewalk/" + f) == show(B, "housewalk/" + f) for f in ("housewalk.gba", "CREDITS.txt",
                                                                                 "editor.html"))
      and got("share/static/fonts/A new one.txt") == b"a typeface's note\n"
      and len([p for p in r["left"] if p.startswith("./share/pitato/pitato/icons/consoles/")]) > 5
      and len([p for p in r["left"] if p.startswith("./share/pitato/pitato/sounds/")]) > 3)
check(f"...its modules made ready to start ({read(W + '/compiled').strip()} compiled), and what's put in noted "
      f"({names.get(r['installed'])})", int(read(W + "/compiled") or 0) > 100 and r["installed"] == B)
r = run(C, was=B)
check(f"only what's never put in changed (the docs, the tests, the scripts beside it, a Brick Pro's own folder): "
      f"quick too ({r['calls']}), noted ({names.get(r['installed'])})",
      r["rc"] == 0 and r["quick"] and r["apt"] == [] and r["installed"] == C)
r = run(E, was=D)
check("a version after setup.sh last changed, from the one that changed it: quick again",
      r["rc"] == 0 and r["quick"] and r["apt"] == [] and r["installed"] == E
      and got("share/templates/index.html") == show(E, "templates/index.html"))
r = run(B, was=A, DIRTY="pitato/app.py")
check(f"one of Pietato's own files changed by hand in the folder: quick still, and it's put in as it is there "
      f"({got('share/pitato/app.py')[-26:]!r}); looking at the folder left nothing of root's in it "
      f"({r['not_theirs']})", r["rc"] == 0 and r["quick"] and r["apt"] == []
      and got("share/pitato/app.py") == show(B, "pitato/app.py") + b"# changed here, by hand\n"
      and r["not_theirs"] == [])


# ---- anything else: the whole of it, as ever -------------------------------------------------------------------------
def whole(r, was):
    """It went the whole way (as far as its first package, where the stand-in stops it), and said nothing of quick."""
    return (r["rc"] != 0 and not r["quick"] and r["apt"][:1] == ["apt-get update"] and QUICK_WORDS not in r["out"]
            and "Installing packages" in r["out"] and r["installed"] == was
            and "systemctl restart pitato-web" not in r["calls"])


results = {}
for label, at, was, more in (
        ("setup.sh itself changed", D, C, {}), ("setup.sh among what changed", E, A, {}),
        ("native changed (what it builds from)", F, E, {}), ("a patch changed", G, F, {}),
        ("a file it doesn't know", H, G, {}),
        ("setup.sh changed by hand in the folder, in no version", B, A, {"DIRTY": "setup.sh"}),
        ("a patch changed by hand", B, A, {"DIRTY": "patches/gambatte-link.patch"}),
        ("run by hand (nothing to say it's quick with)", B, A, {"quick": False}),
        ("a Pi not set up before", B, A, {"NOT_SET_UP": "1"}),
        ("what was put in last: not noted", B, None, {}),
        ("what was put in last: not a version", B, None, {"WAS_TEXT": "not a commit"}),
        ("what was put in last: one git hasn't", B, None, {"WAS_TEXT": "0123456789abcdef0123456789abcdef01234567"})):
    kw = dict(more)
    r = run(at, was=was, quick=kw.pop("quick", True), **kw)
    noted = more.get("WAS_TEXT", was or "")
    results[label] = whole(r, noted)
    if not results[label]:
        print("    ", label, r["rc"], r["quick"], r["apt"][:1], repr(r["installed"]), r["out"][-300:])
check(f"anything else, the whole of setup.sh as ever (here as far as its first package), nothing noted as put in: "
      f"{results}", len(results) == 12 and all(results.values()))

# ---- the update's own script with the real setup.sh ------------------------------------------------------------------
open(W + "/update.sh", "w").write(g.UPDATE_SH.format(status="/srv/run/update.status", log="/srv/run/update.log",
                                                     installed="/var/lib/pitato/installed-commit",
                                                     damaged="|".join(g.DAMAGED), app=g.APP_UNIT))
r = run(B, was=A, mode="update")
check(f"Update software's own script, GitHub's main a version on with just Pietato's files changed: fetched, put in "
      f"the quick way ({r['took']:.1f} s), then Pietato (running as its service) started again and nothing else: no "
      f"restart of the Pi ({r['calls']}; it says {r['status']!r})", r["rc"] == 0 and r["head"] == B
      and r["installed"] == B and r["calls"] == ["systemctl restart pitato-web", "systemctl is-active --quiet pitato",
                                                 "systemctl restart pitato"] and r["status"] == "done"
      and QUICK_WORDS in r["log"] and "==> Starting Pietato again" in r["log"]
      and got("share/pitato/new_in_b.py") == show(B, "pitato/new_in_b.py")
      and "update.status.quick" not in r["run_left"])
open(W + "/app.fails", "w").close()
r = run(B, was=A, mode="update")
os.remove(W + "/app.fails")
check(f"...Pietato not starting again: the Pi restarts instead ({r['calls'][2:]}; it says {r['status']!r})",
      r["calls"][2:] == ["systemctl restart pitato", "systemctl reboot"] and r["status"] == "restart"
      and r["installed"] == B)
open(W + "/app.off", "w").close()
r = run(B, was=A, mode="update")
os.remove(W + "/app.off")
check(f"...Pietato not running as its service (started by hand, say): no second one started beside it, the Pi "
      f"restarts as after any update ({r['calls'][1:]}; it says {r['status']!r})",
      r["calls"][1:] == ["systemctl is-active --quiet pitato", "systemctl reboot"] and r["status"] == "restart"
      and r["installed"] == B)
r = run(D, was=A, mode="update")
check(f"...main's newest with setup.sh changed too: the whole of setup.sh (stopped here at its first package: "
      f"{r['apt'][:1]}; it says {r['status']!r}), no restart of anything", r["head"] == D and r["installed"] == A
      and r["apt"][:1] == ["apt-get update"] and r["status"] == "failed install"
      and not [c for c in r["calls"] if "restart" in c or "reboot" in c])

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED", flush=True)
os._exit(0)
