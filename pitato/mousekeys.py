"""What the buttons do on a computer or a TV controlled through its board (Home > Control another Pietato, mouse.py):
the two modes' buttons, what each thing they do is called on the screen, the pages of shortcuts, and the keys of the
keyboard on the screen (screens/mouse.py).

What a button does is a word for something the mouse or this Pietato does (left_click, slow, keyboard...), keys
pressed together (enter, alt+tab, ctrl+shift+t), or steps, one after the other:
    win+r; wait:400; text:notepad; enter

static/shortcuts.txt, if there is one, has pages of shortcuts of your own in place of the ones here, and what the
buttons do where that's not as here ([PC buttons], [TV buttons])."""
import re

from .config import settings_file

SHORTCUTS_FILE = "shortcuts.txt"
SHORTCUTS_MOST = 24          # pages, and shortcuts on one, at most
STEPS_MOST = 40              # steps in one
STEP_WAIT = 10000            # ms: a wait, at most

# what each button does: a computer's, and a TV's (the keys Samsung gives its TVs' remote buttons on a keyboard; the
# arrows, Enter and Esc work on most others too). l3 and r3: a stick pressed in
PC_DOES = {"a": "left_click", "b": "right_click", "x": "middle_click", "y": "enter",
           "up": "up", "down": "down", "left": "left", "right": "right",
           "l": "alt+left", "r": "alt+right", "l2": "slow", "r2": "fast",
           "select": "esc", "start": "win", "l3": "keyboard", "r3": "shortcuts"}
TV_DOES = {"a": "enter", "b": "esc", "x": "win", "y": "playpause",
           "up": "up", "down": "down", "left": "left", "right": "right",
           "l": "f9", "r": "f10", "l2": "f11", "r2": "f12",
           "select": "f6", "start": "f5", "l3": "f8", "r3": "f7"}
# a TV's sticks tap keys, again and again while they're pushed
TV_LEFT = {"up": "up", "down": "down", "left": "left", "right": "right"}
TV_RIGHT = {"up": "f10", "down": "f9"}

CLICKS = {"left_click": 1, "right_click": 2, "middle_click": 4}   # (the mouse's buttons, as the board has them)
PACES = {"slow": 0.3, "fast": 2.5}                    # the pointer, while one of these is held
OWN_DOES = ("keyboard", "shortcuts", "mode", "menu")  # this Pietato's own: nothing's sent

DOES_SAID = {
    "left_click": "Click", "right_click": "Right click", "middle_click": "Middle click",
    "slow": "Slow pointer", "fast": "Fast pointer",
    "keyboard": "Keyboard", "shortcuts": "Shortcuts", "mode": "PC / TV mode", "menu": "Menu",
    "win": "Start menu", "alt+left": "Back", "alt+right": "Forward", "alt+tab": "Switch app",
    "alt+f4": "Close window", "win+tab": "Task view", "win+d": "Show desktop", "win+l": "Lock", "win+shift+s": "Snip",
    "win+e": "Files", "win+i": "PC settings", "ctrl+c": "Copy", "ctrl+v": "Paste", "ctrl+x": "Cut", "ctrl+z": "Undo",
    "ctrl+t": "New tab", "ctrl+w": "Close tab", "f5": "Refresh", "f11": "Full screen",
}
TV_SAID = {
    "enter": "Select", "esc": "Back", "win": "TV settings", "f5": "Smart Hub", "f6": "Source", "f7": "Channel list",
    "f8": "Mute", "f9": "Volume −", "f10": "Volume +", "f11": "Channel −", "f12": "Channel +",
    "f1": "Red", "f2": "Green", "f3": "Yellow", "f4": "Blue",
}
# every key a board knows, and what it's called
KEYS_KNOWN = {"enter": "Enter", "esc": "Esc", "backspace": "Backspace", "tab": "Tab", "space": "Space",
              "left": "Left", "up": "Up", "right": "Right", "down": "Down", "home": "Home", "end": "End",
              "pageup": "Page up", "pagedown": "Page down", "insert": "Insert", "delete": "Delete",
              "printscreen": "Print screen", "win": "Win", "ctrl": "Ctrl", "shift": "Shift", "alt": "Alt",
              "volumeup": "Volume +", "volumedown": "Volume −", "mute": "Mute", "playpause": "Play / pause",
              "nexttrack": "Next track", "prevtrack": "Previous track", "back": "Back", "forward": "Forward",
              "minus": "−", "equals": "=", "comma": ",", "period": ".", "slash": "/"}
KEYS_KNOWN.update({f"f{n}": f"F{n}" for n in range(1, 13)})
KEYS_KNOWN.update({c: c.upper() for c in "abcdefghijklmnopqrstuvwxyz0123456789"})

BUTTON_WORDS = {"a": "a", "b": "b", "x": "x", "y": "y", "up": "up", "down": "down", "left": "left", "right": "right",
                "l": "l", "l1": "l", "r": "r", "r1": "r", "l2": "l2", "r2": "r2", "l3": "l3", "r3": "r3",
                "select": "select", "start": "start"}   # a button, as shortcuts.txt may name it


def keys_said(action):
    """The keys themselves: "alt+left" is Alt + Left."""
    return " + ".join(KEYS_KNOWN.get(k, k.capitalize()) for k in action.split("+") if k)


def in_steps(action):
    """It's steps, one after the other, not keys held as long as the button is."""
    return ";" in action or ":" in action


def does_said(action, tv=False):
    """What a thing a button does is called on the screen."""
    if tv and action in TV_SAID:
        return TV_SAID[action]
    if action in DOES_SAID:
        return DOES_SAID[action]
    return "Shortcut" if in_steps(action) else keys_said(action)


def key_steps(action):
    """An action's steps, as they're sent: ("k", keys), ("x", text), ("w", milliseconds), ("r", the name of a command
    on a computer that has no board). ValueError: a part it doesn't know (which)."""
    out = []
    for part in re.split(r"(?<!\\);", action):
        part = part.replace("\\;", ";").strip()
        kind, colon, rest = part.partition(":")
        kind = kind.strip().lower()
        if colon and kind == "text":
            if rest:
                out.append(("x", rest))
        elif colon and kind == "wait":
            if not (rest.strip().isascii() and rest.strip().isdigit()):
                raise ValueError("wait:" + rest.strip())
            out.append(("w", min(STEP_WAIT, int(rest.strip()[:6]))))
        elif colon and kind == "run":
            out.append(("r", rest.strip()))
        elif part:
            names = [k.strip().lower() for k in part.split("+")]
            bad = next((k for k in names if k not in KEYS_KNOWN), None)
            if bad is not None or len(names) > 4:
                raise ValueError(bad or part)
            out.append(("k", "+".join(names)))
    if len(out) > STEPS_MOST:
        raise ValueError(f"more than {STEPS_MOST} steps")
    return out


def knows_action(action):
    """What's wrong with what a button's said to do (the part it doesn't know), or None."""
    if not action or action in CLICKS or action in PACES or action in OWN_DOES:
        return None
    try:
        key_steps(action)
    except ValueError as ex:
        return str(ex)
    return None


def shortcut_small(action):
    """A shortcut's small print: its keys, or what its steps type."""
    parts = key_steps(action)
    typed = [v for k, v in parts if k == "x"]
    if typed:
        return typed[0].replace("https://", "").replace("www.", "")
    return ", ".join(keys_said(v) for k, v in parts if k == "k") or ", ".join(str(v) for _, v in parts)


# ---- the pages of shortcuts ------------------------------------------------------------------------------------------
# A page's name in [brackets], then its shortcuts: Name = keys, or Name = steps. (A page whose name starts with TV is
# first while a TV's controlled.)
SHORTCUT_PAGES = """
[Windows]
Switch app = alt+tab
Task view = win+tab
Show desktop = win+d
Close window = alt+f4
Files = win+e
Settings = win+i
Snap left = win+left
Snap right = win+right
Snip = win+shift+s
Task manager = ctrl+shift+esc
Lock = win+l
Clipboard = win+v

[Edit]
Copy = ctrl+c
Paste = ctrl+v
Cut = ctrl+x
Undo = ctrl+z
Redo = ctrl+y
Select all = ctrl+a
Save = ctrl+s
Find = ctrl+f
Print = ctrl+p

[Browser]
New tab = ctrl+t
Close tab = ctrl+w
Reopen tab = ctrl+shift+t
Next tab = ctrl+tab
Last tab = ctrl+shift+tab
Address bar = ctrl+l
Refresh = f5
Full screen = f11
Find = ctrl+f
Zoom in = ctrl+equals
Zoom out = ctrl+minus
Zoom reset = ctrl+0

[Media]
Play / pause = playpause
Previous = prevtrack
Next = nexttrack
Volume − = volumedown
Volume + = volumeup
Mute = mute
Full screen = f
Back 5 s = left
Forward 5 s = right

[Open]
YouTube = win+r; wait:500; text:https://www.youtube.com; enter
Netflix = win+r; wait:500; text:https://www.netflix.com; enter
Notepad = win+r; wait:500; text:notepad; enter
Calculator = win+r; wait:500; text:calc; enter

[Apple]
Home screen = win+h
Search = win+space
Switch app = win+tab
Copy = win+c
Paste = win+v
Undo = win+z
Select all = win+a
New tab = win+t
Close tab = win+w

[TV]
Smart Hub = f5
Source = f6
Settings = win
Channel list = f7
Mute = f8
Back = esc
Red = f1
Green = f2
Yellow = f3
Blue = f4
"""


def parse_shortcuts(text):
    """shortcuts.txt's words: ([(a page's name, [(a shortcut's name, what it does)])], {"pc": what buttons do on a
    computer where it says, "tv": on a TV}, what's wrong in it (the first thing), or None)."""
    pages, does, wrong, here = [], {"pc": {}, "tv": {}}, None, None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip().lstrip("\ufeff")
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1].strip()
            here = {"pc buttons": "pc", "tv buttons": "tv"}.get(name.lower())
            if here is None:
                pages.append((name[:24] or "Page", []))
            continue
        name, equals, action = (p.strip() for p in line.partition("="))
        bad = None if equals and (action or here) else "no keys"
        if here is not None:                           # (what a button does)
            button = BUTTON_WORDS.get(name.lower())
            action = action if in_steps(action) else action.lower()
            bad = bad or (f"no button called {name}" if button is None else knows_action(action))
            if not bad:
                does[here][button] = action
        elif not bad:
            try:
                bad = None if key_steps(action) else "no keys"
            except ValueError as ex:
                bad = f"what's {ex}?"
        if bad:
            wrong = wrong or f"shortcuts.txt line {n}: {bad}"
        elif here is None:
            if not pages:
                pages.append(("Shortcuts", []))
            if len(pages[-1][1]) < SHORTCUTS_MOST:
                pages[-1][1].append((name[:40], action))
    return [p for p in pages if p[1]][:SHORTCUTS_MOST], does, wrong


def read_shortcuts():
    """parse_shortcuts' three, from static/shortcuts.txt; the pages here where it has none (or there's no such
    file)."""
    mine, does, wrong = [], {"pc": {}, "tv": {}}, None
    try:
        with open(settings_file(SHORTCUTS_FILE), encoding="utf-8") as f:
            mine, does, wrong = parse_shortcuts(f.read(200_000))
    except (OSError, UnicodeDecodeError):
        pass
    return mine or parse_shortcuts(SHORTCUT_PAGES)[0], does, wrong


def tv_first(pages, tv):
    """The pages in the order they're shown: a TV's first while one's controlled, last on a computer."""
    tvs = [p for p in pages if p[0].upper().startswith("TV")]
    rest = [p for p in pages if p not in tvs]
    return tvs + rest if tv else rest + tvs


# ---- the keyboard on the screen --------------------------------------------------------------------------------------
# its rows: (what a key types, or its name, what's on it, how wide it is: ten to a row)
TYPE_LETTERS = [[(c, c, 1) for c in row] for row in ("1234567890", "qwertyuiop", "asdfghjkl'", "zxcvbnm,./")]
TYPE_SIGNS = [[(c, c, 1) for c in row] for row in ("!@#$%^&*()", "-_=+[]{}\\|", ";:'\"`~<>?/")] + [
    [(",", ",", 1), (".", ".", 1), ("www.", "www.", 2), (".com", ".com", 2), ("https://", "https://", 2.5),
     ("@", "@", 1.5)]]
TYPE_UNDER = [
    [("SHIFT", "Shift", 1.5), ("SIGNS", "#+=", 1.5), (" ", "Space", 4), ("backspace", "⌫", 1.5),
     ("enter", "Enter", 1.5)],
    [("esc", "Esc", 1), ("tab", "Tab", 1), ("ctrl", "Ctrl", 1), ("alt", "Alt", 1), ("win", "Win", 1),
     ("delete", "Del", 1), ("left", "◀", 1), ("up", "▲", 1), ("down", "▼", 1), ("right", "▶", 1)]]
TYPE_UPPER = dict(zip("1234567890',./", "!@#$%^&*()\"<>?"))
TYPE_WITH = ("ctrl", "alt", "win")                    # held for the next key
TYPE_KEYS = {" ": "space", "-": "minus", "=": "equals", ",": "comma", ".": "period", "/": "slash"}

# what a phone types for itself, as a board's keyboard has it (it's a US keyboard's letters and signs, and no others)
PLAIN_LETTERS = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", "\u00a0": " "}


def plain_letters(text):
    """Text as a board can type it: a phone's curly quotes and long dashes as the plain ones, and anything else a US
    keyboard hasn't left out."""
    out = "".join(PLAIN_LETTERS.get(c, c) for c in text)
    return "".join(c for c in out if " " <= c <= "~" or c in "\n\t")
