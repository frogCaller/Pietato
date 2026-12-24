"""A TrimUI Brick Pro's starter for Pietato's own sound player (brick_sound.py, which its setup.sh puts in: Apps'
Sequencer, Bounce and Soundboard play through it), tried as Pietato starts it (python3 -I, then told to warm up the
sound card), with Pietato's real player and a pretend aplay that takes only some buffers, as a picky sound card would.
A card that takes the short buffer Pietato asks for: nothing's different. One that turns it down: each longer buffer of
Pietato's in turn, then the one aplay picks itself, with Pietato told how long the buffer really is (the kernel says)
and what was turned down kept in the log. A card that's in use, or that takes nothing: said, as Pietato says it. And
Pietato's own player on such a card, which is what this is for: the same buffer asked for again and again, and no
sound. Then the Brick's own lines that have Pietato start its player through this, as Pietato is now (they ask after a
second one too, which is gone: the Band's)."""
import ast, importlib, json, os, re, select, shutil, subprocess, sys, time
from paths import SP, ROOT  # noqa: E402  (this test's folder of work; the Pietato folder)
ROOT = os.environ.get("PITATO_ROOT", ROOT)
S = SP + "/t_brick_sound"
shutil.rmtree(S, ignore_errors=True)
BIN = S + "/bin"
os.makedirs(BIN)
ok_all = []


def check(what, cond):
    ok_all.append(bool(cond))
    print(("ok   " if cond else "FAIL ") + what, flush=True)


# aplay, pretended: FAKE_APLAY says which buffers it takes. While it "plays", how the card's run is where the kernel
# would say (hw_params), unless FAKE_NOCARD
open(BIN + "/aplay", "w").write(f"""#!/bin/sh
echo "$*" >> {S}/aplay.calls
bt=""
for a in "$@"; do case "$a" in --buffer-time=*) bt="${{a#--buffer-time=}}" ;; esac; done
refuse() {{
  echo "aplay: set_params:1343: Unable to install hw params:" >&2
  echo "ACCESS:  RW_INTERLEAVED" >&2
  echo "FORMAT:  S16_LE" >&2
  echo "BUFFER_TIME: (${{bt:-0}} ${{bt:-0}})" >&2
  exit 1
}}
case "$FAKE_APLAY" in
  busy) echo "aplay: main:830: audio open error: Device or resource busy" >&2; exit 1 ;;
  min120) if [ -n "$bt" ] && [ "$bt" -lt 120000 ]; then refuse; fi ;;
  plain) if [ -n "$bt" ]; then refuse; fi ;;
  never) refuse ;;
esac
us="${{bt:-500000}}"
frames=$((us * 441 / 10000))
if [ -z "$FAKE_NOCARD" ]; then
  printf 'access: RW_INTERLEAVED\\nformat: S16_LE\\nsubformat: STD\\nchannels: 2\\n' > {S}/hw_params
  printf 'rate: 44100 (44100/1)\\nperiod_size: %s\\nbuffer_size: %s\\n' $((frames / 4)) "$frames" >> {S}/hw_params
fi
exec cat > /dev/null
""")
os.chmod(BIN + "/aplay", 0o755)
setup = open(ROOT + "/trimui-brick-pro/setup.sh").read()
starter = re.search(r"<<'BRICKPLAY'\n(.*?\n)BRICKPLAY\n", setup, re.S)
check("the Brick's setup.sh has the starter", starter is not None)
if starter is None:
    sys.exit(1)
open(S + "/brick_sound.py", "w").write(starter.group(1))
os.symlink("brick_sound.py", S + "/brick_band.py")     # (as its setup.sh puts them: the one file, and its other name)


def run(mode, nocard=False, wait_more=0.0, script=None):
    """The player started and told to warm up: (what it said of the sound, aplay's calls, its notes in the log)."""
    for f in ("aplay.calls", "hw_params"):
        if os.path.exists(f"{S}/{f}"):
            os.remove(f"{S}/{f}")
    env = dict(os.environ, PATH=BIN + os.pathsep + os.environ["PATH"], PITATO_SHARE=ROOT, FAKE_APLAY=mode,
               PIETATO_BRICK_CARD=S + "/hw_params", PITATO_SOUNDBOARD_PACED="0")
    env.pop("FAKE_NOCARD", None)
    if nocard:
        env["FAKE_NOCARD"] = "1"
    script = script or f"{S}/brick_sound.py"
    p = subprocess.Popen([sys.executable, "-I", script, S + "/cache"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, env=env, cwd="/", bufsize=0)
    p.stdin.write(b'{"do": "warm"}\n')
    said, buf, end, got = [], b"", time.monotonic() + 12, None
    while time.monotonic() < end:
        r, _, _ = select.select([p.stdout], [], [], 0.1)
        if r:
            data = os.read(p.stdout.fileno(), 65536)
            if not data:
                break
            buf += data
            *lines, buf = buf.split(b"\n")
            for line in lines:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                if m.get("is") == "sound":
                    said.append(m)
                    if got is None:
                        got = time.monotonic()
                        end = got + wait_more
        if p.poll() is not None:
            break
    calls = open(S + "/aplay.calls").read().splitlines() if os.path.exists(S + "/aplay.calls") else []
    p.terminate()
    try:
        _, err = p.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        p.kill()
        _, err = p.communicate()
    notes = [ln for ln in err.decode("utf-8", "replace").splitlines() if ln.strip()]
    return said, calls, notes


def asked(calls):
    """The buffer each call asked aplay for, in ms (None: none, aplay picks)."""
    out = []
    for c in calls:
        bt = [a for a in c.split() if a.startswith("--buffer-time=")]
        pt = [a for a in c.split() if a.startswith("--period-time=")]
        out.append(int(bt[0].split("=")[1]) // 1000 if bt and pt else None if not bt and not pt else "half")
    return out


# ---- a card that takes what Pietato asks for: nothing's different --------------------------------------------------
said, calls, notes = run("ok", wait_more=0.6)
check(f"a card that takes the short buffer: asked once, for it ({asked(calls)}), nothing noted ({notes})",
      asked(calls) == [32] and not notes and "-t raw" in calls[0] and "-r 48000" in calls[0])
check(f"...Pietato's told the sound's on, through the buffer the card's really run with ({said})",
      len(said) == 1 and said[0].get("ok") is True and said[0].get("buffer") in (31, 32))
said, calls, notes = run("ok", nocard=True, wait_more=0.3)
check(f"...and the one asked for, where the kernel won't say how it's run ({said})",
      len(said) == 1 and said[0].get("ok") is True and said[0].get("buffer") == 32)

# ---- a card that turns the short buffers down ----------------------------------------------------------------------
said, calls, notes = run("min120", wait_more=0.6)
check(f"a card that takes nothing under 120 ms: each longer buffer of Pietato's asked for in turn ({asked(calls)})",
      asked(calls) == [32, 64, 120])
check(f"...the sound's on, and that's the only thing Pietato hears of it ({said})",
      len(said) == 1 and said[0].get("ok") is True and said[0].get("buffer") in (119, 120))
check(f"...what was turned down is in the log, in aplay's words ({notes})", len(notes) == 2
      and notes[0] == "soundboard: the sound card won't give a 32 ms buffer (aplay: set_params:1343: Unable to "
      "install hw params): 64 ms asked for" and "64 ms buffer" in notes[1] and "120 ms asked for" in notes[1])
said, calls, notes = run("plain", wait_more=0.6)
check(f"a card that takes none of them: the buffer aplay picks itself, after the three ({asked(calls)})",
      asked(calls) == [32, 64, 120, None] and "-t raw" in calls[3] and "-r 48000" in calls[3])
check(f"...the sound's on; Pietato's told how long that buffer really is ({said})",
      len(said) == 1 and said[0].get("ok") is True and said[0].get("buffer") == 500 and len(notes) == 3
      and "the one aplay picks" in notes[2])
said, calls, notes = run("plain", nocard=True, wait_more=0.3)
check(f"...half a second said, where the kernel won't say ({said})",
      len(said) == 1 and said[0].get("ok") is True and said[0].get("buffer") == 500)

# ---- no sound to be had: as Pietato has it -------------------------------------------------------------------------
said, calls, notes = run("busy", wait_more=2.2)
check(f"a card that's in use: not taken for one that turned a buffer down (asked for the same again: {asked(calls)}), "
      f"nothing noted ({notes})", asked(calls) in ([32, 32], [32, 32, 32]) and not notes)
check(f"...Pietato's told why, in aplay's words, so it can say something else has it ({said})",
      len(said) == 1 and said[0].get("ok") is False and "busy" in str(said[0].get("why")).lower())
said, calls, notes = run("never", wait_more=0.5)
check(f"a card that takes nothing at all: every buffer tried, then said ({asked(calls)[:4]}; {said})",
      asked(calls)[:4] == [32, 64, 120, None] and len(said) == 1 and said[0].get("ok") is False)

# ---- Pietato's own player, as it is: what this is for --------------------------------------------------------------
said, calls, notes = run("min120", wait_more=2.0, script=ROOT + "/pitato/soundplay.py")
check(f"(Pietato's own player on such a card: the same buffer asked for again and again, {asked(calls)}, no sound: "
      f"{[m.get('ok') for m in said]})", set(asked(calls)) == {32} and said and said[0].get("ok") is False)

# ---- Pietato's told to start it through this (the Brick's brick.py, as Pietato starts there) ------------------------
brick = re.search(r"<<'BRICK'\n(.*?\n)BRICK\n", setup, re.S)
tree = ast.parse(brick.group(1))
at = next(k for k, n in enumerate(tree.body)
          if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SOUND_PLAYERS")
sys.path.insert(0, ROOT)
import pitato.screens.soundboard as board  # noqa: E402
own, ns = board.PLAYER, {"importlib": importlib, "os": os, "HERE": S}
exec(compile(ast.Module(body=tree.body[at:at + 2], type_ignores=[]), "brick.py", "exec"), ns)
check(f"as Pietato starts on a Brick: its player's started through this ({ns['SOUND_PLAYERS']}, {board.PLAYER}); the "
      f"Band's, which is gone from Pietato, is nothing to it",
      ns["SOUND_PLAYERS"] == ["soundboard"] and board.PLAYER == S + "/brick_sound.py"
      and own.endswith("/pitato/soundplay.py"))

print("ALL OK" if all(ok_all) else f"{ok_all.count(False)} FAILED")
