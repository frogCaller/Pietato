"""setup.sh's own copying of Pietato's files, for tests that want them as they are on a Pi: put_app_files (what starts
media mode, the pitato folder, Housewalk) and put_web_files (the web page's server, its pages, the typefaces), taken
from setup.sh as they stand and run with a folder of the test's in /usr/local/share/pitato's place."""
import os
import subprocess

from paths import ROOT

SHARE, STARTER = "/usr/local/share/pitato", "/usr/local/bin/pitato.py"
ELSEWHERE = ("/usr/", "/etc/", "/var/", "/boot", "systemctl", "apt-get")   # (not theirs to touch: not run, if named)


def put_functions(root=ROOT):
    """setup.sh's put_whole, put_app_files and put_web_files, as it has them."""
    setup = open(root + "/setup.sh").read()
    start = setup.index("put_whole() {")
    return setup[start:setup.index("\n# ----", setup.index("put_web_files() {"))]


def put_in(share, parts=("app", "web"), root=ROOT):
    """Pietato's files put in as setup.sh puts them (parts: app, web), with `share` as /usr/local/share/pitato (what
    starts it: share/bin/pitato.py). False, and nothing run, if those functions name anywhere else of the system's;
    False too if they don't work."""
    funcs = put_functions(root)
    if any(x in funcs.replace(SHARE, "").replace(STARTER, "") for x in ELSEWHERE):
        return False
    os.makedirs(share + "/bin", exist_ok=True)
    script = ("set -e\nHERE=" + root + "\n" + funcs.replace(SHARE, share).replace(STARTER, share + "/bin/pitato.py")
              + "".join(f"\nput_{p}_files" for p in parts) + "\necho done\n")
    p = subprocess.Popen(["bash", "-c", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, _ = p.communicate(timeout=300)                # (Popen: some tests stand in for subprocess.run)
    return p.returncode == 0 and out.strip().endswith("done")
