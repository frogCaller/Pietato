"""Settings > Copy settings (pitato/settingscopy.py has how it's done). On the one that wants them: which of your
Pietatos to ask, what there is to copy from it (what this one has none of picked already), and Pietato starts again with
it in; and, after, what was here before, to put back. On the one that's asked: a card on its screen, and nothing's sent
till you say yes there, with its own buttons (or on its web page, when that has a password: anyone on your WiFi could
press A on one that hasn't). The web page's Settings has the same, under Other Pietatos."""
import base64
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from ..config import read_config, settings_glob, STATE_FILE
from ..settingscopy import (BY_KEY, cert_ok, COPY_MOST, COPY_SECS, drop_before, keep_before, Key, number_of, pack,
                            put_in, read_before, rows_for, seal, unpack)
from ..theme import ACCENT, BODY, DONE, LINE, MUTED, ROW, TEXT, WARN
from ..voice import BOT_VOICES, voices_here

COPY_LOOK = 1.0              # seconds between asking whether it's said yes
COPY_MISSED = 8              # ...it not answering this many times running: it's gone
COPY_KEPT = 90.0             # seconds what's been said yes to is there to take
COPY_AGAIN = 20.0            # seconds after a no before the same one's asked again
COPY_CARD = 1.0              # seconds the card's up before an A is for it (and not what was on the screen before)
COPY_VOICE_DUE = "copied_voice"   # (a setting: the Bot's voice came with a copy, and may not be here yet)
COPY_VOICE_WAIT = 20.0       # seconds after Pietato's start that's looked at (and the voice got)


def copy_post(url, body, timeout):
    """Another Pietato asked something for a copy: (its answer, ""), or (None, why there's none)."""
    req = urllib.request.Request(url + "/api/settings_copy", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "Pietato"})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as r:
            got = json.loads(r.read(COPY_MOST * 2))
    except urllib.error.HTTPError as ex:               # (an older one: there's no such thing there, or its page wants
        return None, "old" if ex.code in (401, 403, 404, 405) else "away"   # its password for it)
    except (OSError, ValueError):
        return None, "away"
    return (got, "") if isinstance(got, dict) else (None, "away")


class CopyScreen:
    """Copying settings from another of your Pietatos, and another copying this one's."""
    copy_in = None           # this one's copying: {"step": "asking", "pick" or "failed", "url", "host", "number"...}
    copy_out = None          # another's copying this one's: {"id", "url", "host", "number", "answer", "box", "until"}
    copy_noes = None         # which has been told no lately, and till when it isn't asked about again
    copy_said = None         # (what its page was last drawn with: drawn again as that changes)
    copy_voice_at = None     # (when the Bot's voice is looked at, after a copy: not as Pietato's just starting)

    # -- this one's copying: the other one asked ---------------------------------------------------------------------
    def copy_open(self):
        self.set_page, self.set_sel = "copy", 0
        self.dirty = True

    def copy_ask(self, url, host):
        """Asks another of yours: from here on it's copy_job's, on a thread of its own."""
        self.copy_stop()
        c = self.copy_in = {"step": "asking", "url": url, "host": host, "number": "", "why": "", "stop": False,
                            "rows": [], "theirs": {}}
        threading.Thread(target=self.copy_job, args=(c,), daemon=True, name="copy-settings").start()
        self.dirty = True

    def copy_stop(self):
        """Not after all."""
        c, self.copy_in = self.copy_in, None
        if c is not None:
            c["stop"] = True
        self.dirty = True

    def copy_job(self, c):
        host, key, ident = c["host"], None, None

        def failed(why):
            c.update(step="failed", why=why)
        try:
            key = Key()
            c["number"] = number_of(key.cert)
            got, why = copy_post(c["url"], {"kind": "ask", "cert": key.cert}, 12)
            if got is None:
                return failed(f"{host} needs updating first (System > Update software)" if why == "old" else
                              f"{host} isn't answering")
            if not got.get("ok") or not isinstance(got.get("ask"), str):
                return failed(f"{host}: {str(got.get('error') or 'it said no')[:120]}")
            ident, until, missed = got["ask"], time.monotonic() + COPY_SECS + COPY_KEPT, 0
            while not c["stop"] and time.monotonic() < until:
                time.sleep(COPY_LOOK)
                got, why = copy_post(c["url"], {"kind": "look", "ask": ident}, 20)
                if got is None:
                    missed += 1
                    if missed >= COPY_MISSED:
                        return failed(f"{host} isn't answering any more")
                    continue
                missed, state = 0, got.get("state") if got.get("ok") else "gone"
                if state == "waiting":
                    continue
                if state != "yes":
                    return failed({"no": f"{host} said no", "late": f"Nobody answered on {host}",
                                   "failed": f"{host} couldn't get them ready"}.get(
                                       state, f"{host}: {str(got.get('error') or 'it stopped')[:120]}"))
                theirs = unpack(key.open(base64.b64decode(got.get("box") or "")),
                                urllib.parse.urlsplit(c["url"]).hostname or "")
                if not theirs:
                    return failed(f"{host} has nothing to copy yet")
                c["theirs"], c["rows"] = theirs, rows_for(self, theirs)
                c["step"] = "pick"
                if self.copy_in is c and not self.copy_page():
                    self.toast(f"{host} said yes. Pick what to copy in Settings > Copy settings", 6)
                return None
            if not c["stop"]:
                failed(f"Nobody answered on {host}")
        except Exception as ex:                        # (whatever it is, it's said: this page is waiting on it)
            print(f"copy settings: {ex!r}", flush=True)
            failed("It couldn't be copied safely" if "openssl" in str(ex) else "What came of it can't be read")
        finally:
            if key is not None:
                key.close()
            if c["stop"] and ident is not None:
                copy_post(c["url"], {"kind": "stop", "ask": ident}, 5)
            self.dirty = True
            self.wake()
        return None

    def copy_go(self):
        """What's picked, copied: what it takes the place of is kept, and Pietato starts again with it. True when there
        was something to."""
        c = self.copy_in
        take = [r["key"] for r in (c or {}).get("rows", ()) if r["take"]]
        if c is None or c["step"] != "pick" or not take:
            return False
        items = {k: c["theirs"][k] for k in take}
        try:
            keep_before(STATE_FILE, c["host"], {k: BY_KEY[k].keep(self) for k in take})
        except OSError as ex:
            print(f"copy settings: what was here couldn't be kept ({ex})", flush=True)
            self.toast("Couldn't save it: is the card full?", 5)
            return False
        self.copy_in = None
        self.copy_put(items)
        return True

    def copy_put(self, items, back=False):
        if items.get("bot"):                           # (its voice may not be here yet: copy_tick, once it's started)
            self.state["settings"][COPY_VOICE_DUE] = "On"
        bad = put_in(self, items, back)                # (and it's all saved)
        if bad:
            print(f"copy settings: not {', '.join(bad)}", flush=True)
        self.system_do("restart")

    def copy_back(self):
        """What was here before the last copy, put back."""
        was = read_before(STATE_FILE)
        if was is None:
            return False
        drop_before(STATE_FILE)
        self.copy_put(was["items"], back=True)
        return True

    # -- another's copying this one's: asked, and answered -------------------------------------------------------------
    def web_copy_ask(self, cmd):
        """POST /api/settings_copy (another of your Pietatos, through webui.py), asking: shown here, for A or B."""
        peers = self.saves_peers(str(cmd.get("from") or ""))
        if not peers:
            return {"ok": False, "error": "it doesn't know this one yet. Is sharing on, on both?"}
        url, host = peers[0]
        now = time.monotonic()
        if not cert_ok(cmd.get("cert")):
            return {"ok": False, "error": "What's that?"}
        if (self.copy_noes or {}).get(url, 0.0) > now:
            return {"ok": False, "error": "it said no a moment ago"}
        if self.game is not None and not getattr(self.game, "attract", False):
            return {"ok": False, "error": "it's playing a game"}
        if self.proc is not None and self.proc_owns_screen():
            return {"ok": False, "error": "it's playing a video"}
        if self.rotten_on():
            return {"ok": False, "error": "it's playing Rotten"}
        if self.invite is not None:
            return {"ok": False, "error": "it's being asked something else"}
        if not self.web_ready():
            return {"ok": False, "error": "it isn't ready"}
        if self.no_screen() and not self.copy_page_locked():
            return {"ok": False, "error": "it has no screen to say yes on. Give its web page a password, then say yes "
                                          "on that"}
        if self.attract_on():
            self.attract_stop()
        o = self.copy_out = {"id": secrets.token_urlsafe(16), "url": url, "host": host, "cert": cmd["cert"],
                             "number": "", "answer": "", "box": None, "until": now + COPY_SECS}

        def number():
            o["number"] = number_of(o["cert"])
            self.dirty = True
            self.wake()
        threading.Thread(target=number, daemon=True, name="copy-number").start()
        self.invite = {"copying": o, "host": host, "url": url, "until": o["until"], "shown": None, "since": now,
                       "from": self.view if self.view in ("home", "list", "now") else "home"}
        self.view = "invite"
        self.dirty = True
        print(f"copy settings: {host} asks for this one's", flush=True)
        return {"ok": True, "ask": o["id"]}

    def web_copy(self, cmd):
        """(The control server's thread.) The one that asked, looking whether it's been said yes to (look), or not
        wanting it any more (stop)."""
        o, now = self.copy_out, time.monotonic()
        peers = self.saves_peers(str(cmd.get("from") or ""))
        if o is None or cmd.get("ask") != o["id"] or not peers or peers[0][0] != o["url"] or now > o["until"] + 5:
            return {"ok": False, "error": "it isn't being copied from now"}
        if cmd.get("kind") == "stop":
            o["answer"], o["box"], self.copy_out = "stop", None, None
            self.wake()
            return {"ok": True}
        if o["box"] is not None:
            return {"ok": True, "state": "yes", "box": base64.b64encode(o["box"]).decode()}
        return {"ok": True, "state": o["answer"] if o["answer"] in ("no", "late", "failed") else "waiting"}

    def copy_page_locked(self):
        """The web page asks for a password: who's on it has given it."""
        return bool(read_config([settings_glob("webui.txt")]).get("password"))

    def copy_may_say(self):
        """Yes can be said from where the button was pressed: here, or on the web page when that's locked; not from
        another of your Pietatos controlling this one."""
        return not self.web_guard or (self.web_guard is True and self.copy_page_locked())

    def copy_yes(self, inv):
        """A pressed on the card: True when that's a yes. It's asked twice, as it hands over your sign-ins, and an A
        that was meant for what was on the screen before the card came up is no answer."""
        now = time.monotonic()
        if not self.copy_may_say():
            self.toast("Say yes with this Pietato's own buttons. Its web page can too, once it has a password", 6)
        elif now - inv["since"] >= COPY_CARD:
            if self.confirm[0] == "copying" and now < self.confirm[1]:
                self.confirm = (None, 0.0)
                return True
            self.confirm = ("copying", now + 5)
        return False

    def copy_answer(self, inv, yes, why):
        """(invite_answer: screens/together.py.) Said yes: this one's, sealed for the one that asked, there to take."""
        o, now = inv["copying"], time.monotonic()
        if o["answer"]:
            return                                     # (it stopped asking meanwhile)
        o["answer"], o["until"] = "yes" if yes else why, now + COPY_KEPT
        if not yes:
            if why == "no":
                self.copy_noes = dict(self.copy_noes or {}, **{o["url"]: now + COPY_AGAIN})
            return

        def job():
            try:
                box = seal(pack(self), o["cert"])
                if len(box) > COPY_MOST:
                    raise OSError(f"too much of it ({len(box)} bytes)")
                o["box"] = box
                print(f"copy settings: {o['host']} has this one's to pick from", flush=True)
            except (OSError, ValueError) as ex:
                print(f"copy settings: {ex!r}", flush=True)
                o["answer"] = "failed"
                self.toast("Couldn't get them ready", 4)
        threading.Thread(target=job, daemon=True, name="copy-seal").start()
        self.toast(f"{o['host']} can copy this one's settings now", 4)

    def copy_invite_rows(self, inv, left):
        """The card's words (render_invite: screens/together.py)."""
        o, F = inv["copying"], self.fonts
        rows = [(f"{inv['host']} asks to copy this Pietato's", F["small"], MUTED),
                ("Settings and sign-ins", F["big"], TEXT),
                ("Plex, Home Assistant, your stations and the rest", F["small"], BODY),
                (f"The number on it now:  {o['number'] or '…'}", F["row_b"], ACCENT),
                (f"Another number, or you didn't ask for this? Say no. {left} s", F["small"], MUTED)]
        return rows

    def copy_invite_hints(self):
        return [("A", "Sure?" if self.confirm[0] == "copying" else "Let it"), ("B", "No")]

    # -- each tick -----------------------------------------------------------------------------------------------------
    def copy_tick(self, now):
        inv, o = self.invite, self.copy_out
        if inv is not None and inv.get("copying") and inv["copying"]["answer"] == "stop":   # (not wanted any more)
            self.invite = None
            if self.view == "invite":
                self.view = inv["from"]
            self.toast(f"{inv['host']} doesn't want them any more", 3)
            self.dirty = True
        elif o is not None and now > o["until"] + 10:
            self.copy_out = None                       # (never taken: gone)
        c = self.copy_in
        said = (c["step"], c["number"], c["why"]) if c is not None else None
        if said != self.copy_said:
            self.copy_said = said
            self.dirty = True
        self.copy_voice_at = self.copy_voice_at or now + COPY_VOICE_WAIT
        if now >= self.copy_voice_at and self.state["settings"].get(COPY_VOICE_DUE) and not self.voice.job:
            self.state["settings"].pop(COPY_VOICE_DUE, None)
            self.save_state()
            self.friend.load(self.friend_files())
            vid = self.bot_voice()                     # (the Bot's voice, as it's on the other one: got, if it isn't
            if vid and vid not in voices_here() and vid in [i for i, _, _ in BOT_VOICES] and self.voice.supported():
                self.voice.get(vid)                    #  here)

    # -- its page ------------------------------------------------------------------------------------------------------
    def copy_page(self):
        return self.active and self.view == "list" and self.tab_type() == "settings" and self.set_page == "copy"

    def copy_rows(self):
        """Its page's rows: [(what it is, its words, what goes with it)]."""
        c = self.copy_in
        if c is not None and c["step"] == "pick":
            n = sum(r["take"] for r in c["rows"])
            return [("go", f"Copy {'this one' if n == 1 else f'these {n}'}" if n else "Nothing picked yet", n)] + \
                [("item", r["name"], r) for r in c["rows"]]
        if c is not None:
            return [("wait", "", c)]
        rows = [("from", h, u) for u, h in self.saves_peers()] or [("none", "", None)]
        was = read_before(STATE_FILE)
        if was is not None:
            rows.append(("back", f"Undo the copy from {was['from']}" if was["from"] else "Undo the last copy", was))
        return rows

    def press_copy(self, name, repeat):
        rows, c = self.copy_rows(), self.copy_in
        self.set_sel %= len(rows)
        kind, _, what = rows[self.set_sel]
        if name in ("up", "down"):
            self.set_sel = (self.set_sel + (1 if name == "down" else -1)) % len(rows)
        elif repeat:
            pass
        elif name == "b":
            if c is not None:
                self.copy_stop()
                self.set_sel = 0
            else:
                self.set_page, self.set_sel = "root", self.settings_root_index("copy")
        elif name == "x" and kind in ("go", "item"):   # (all of them, or none)
            on = not all(r["take"] or r["same"] for r in c["rows"])
            for r in c["rows"]:
                r["take"] = on and not r["same"]
        elif name in ("a", "start"):
            if kind == "from":
                self.copy_ask(what, rows[self.set_sel][1])
                self.set_sel = 0
            elif kind == "item" and name == "a":
                if what["same"]:
                    self.toast("The same as here already", 2)
                else:
                    what["take"] = not what["take"]
            elif kind in ("go", "item"):
                if not self.copy_go():
                    self.toast("Pick something to copy first (A)", 3)
            elif kind == "wait" and what["step"] == "failed":
                self.copy_ask(what["url"], what["host"])
            elif kind == "back":
                if self.confirm[0] == "copyback":
                    self.confirm = (None, 0.0)
                    self.copy_back()
                else:
                    self.confirm = ("copyback", time.monotonic() + 4)
        self.dirty = True
        return None

    def copy_note(self, kind, what):
        """The line at the page's foot, on the row picked."""
        if kind == "from":
            return "It asks on that one first. Then you pick what to copy"
        if kind == "back":
            when = time.strftime("%-d %b", time.localtime(what["at"])) if what["at"] else ""
            names = ", ".join(BY_KEY[k].name for k in what["items"])
            return f"As they were here before{f' ({when})' if when else ''}: {names}"
        if kind == "go":
            return "Pietato starts again with them. What they take the place of here is kept"
        if kind == "item":
            return ("The same as here already" if what["same"] else
                    f"In place of this one's: {what['here']}" if what["here"] else "This one has none of its own")
        return ""

    def render_copy(self):
        F = self.fonts
        img, d = self.canvas()
        W, H = self.fb.w, self.fb.h
        self.header(img, d)
        rows, c = self.copy_rows(), self.copy_in
        sel = self.set_sel % len(rows)
        d.text((20, self.LIST_TOP + 10), "Settings  ›  Copy settings", font=F["small"], fill=MUTED, anchor="lm")
        if c is not None:
            d.text((W - 20, self.LIST_TOP + 10), self.fit(d, f"From {c['host']}", F["small"], 320), font=F["small"],
                   fill=ACCENT, anchor="rm")
        kind, _, what = rows[sel]
        if kind in ("wait", "none"):
            self.copy_words(d, kind, what)
        else:
            top, rh = self.LIST_TOP + 26, 46
            fits = (H - self.FOOTER - 40 - top) // rh
            first = max(0, min(sel - fits + 1, len(rows) - fits))
            for r, k in enumerate(range(first, min(first + fits, len(rows)))):
                self.copy_row(d, rows[k], top + r * rh, rh, k == sel)
                self.tappable((0, top + r * rh, W, top + (r + 1) * rh), "sel", "attr", "set_sel", k)
            d.text((W / 2, H - self.FOOTER - 20), self.fit(d, self.copy_note(kind, what), F["small"], W - 40),
                   font=F["small"], fill=MUTED, anchor="mm")
        self.footer(d, self.copy_hints(kind, what))
        self.fb.show(img)

    def copy_hints(self, kind, what):
        """Its page's buttons, on the row picked."""
        if kind == "wait" and what["step"] != "failed":
            return [("B", "Stop")]
        if kind in ("go", "item"):
            pick = [("A", "Copy")] if kind == "go" else [("A", "Leave it" if what["take"] else "Pick it"),
                                                         ("START", "Copy")]
            return pick + [("X", "All / none"), ("B", "Not now")]
        does = {"from": "Ask it", "wait": "Ask again", "back": "Sure?" if self.confirm[0] == "copyback" else "Undo it"}
        return ([("A", does[kind])] if kind in does else []) + [("B", "Back")]

    def copy_words(self, d, kind, c):
        """The page with nothing to pick: the other one's being asked (and the number that should be on it), it didn't
        work, or none of yours is on."""
        F, W, H = self.fonts, self.fb.w, self.fb.h
        mid = (self.LIST_TOP + 20 + H - self.FOOTER) / 2
        if kind == "none":
            off = self.setting("share") == "Off"
            lines = [("Turn on sharing first" if off else "None of your other Pietatos is on", F["big"], TEXT),
                     ("Settings > Share with other Pietatos, on both" if off else
                      "It needs to be on, on this network, with sharing on", F["small"], MUTED)]
        elif c["step"] == "failed":
            lines = [("It wasn't copied", F["big"], TEXT), (c["why"], F["small"], WARN)]
        else:
            lines = [(f"Press A on {c['host']}", F["big"], TEXT),
                     ("It's asking there whether this one can copy its settings", F["small"], BODY),
                     (c["number"] or "…", F["big"], ACCENT),
                     ("The number it should show. If it's another, say no there", F["small"], MUTED)]
        y = mid - 20 * (len(lines) - 1)
        for text, font, colour in lines:
            d.text((W / 2, y), self.fit(d, text, font, W - 40), font=font, fill=colour, anchor="mm")
            y += 44 if font is F["big"] else 36

    def copy_row(self, d, row, y, rh, on):
        F, W = self.fonts, self.fb.w
        kind, label, what = row
        mid = y + rh / 2 - 1
        if on:
            d.rounded_rectangle((12, y + 2, W - 12, y + rh - 4), radius=10, fill=ROW)
            d.rectangle((12, y + 10, 15, y + rh - 12), fill=ACCENT)
        x, right, colour = 30, "", MUTED
        if kind == "item":                             # a box, ticked when it's to be copied
            box = (30, mid - 10, 50, mid + 10)
            if what["take"]:
                d.rounded_rectangle(box, radius=5, fill=ACCENT)
                d.line([(34, mid), (38, mid + 5), (46, mid - 5)], fill=ROW, width=3, joint="curve")
            else:
                d.rounded_rectangle(box, radius=5, outline=LINE if what["same"] else MUTED, width=2)
            x = 64
            right = "The same as here" if what["same"] else what["said"]
            colour = MUTED if what["same"] else WARN if what["take"] and what["here"] else BODY
        elif kind == "from":
            colour = self.peer_colour(what)
            if colour is not None:
                self.peer_dot(d, 36, mid, what)
                x = 52
            right, colour = "On now", DONE
        elif kind == "back":
            right = "Sure?" if self.confirm[0] == "copyback" and on else ""
            colour = WARN
        strong = on or kind == "go"
        text = TEXT if on else ACCENT if kind == "go" and what else MUTED if kind == "go" or (
            kind == "item" and what["same"]) else BODY
        name = self.fit(d, label, F["row_b"] if strong else F["row"], W * 0.6)
        d.text((x, mid), name, font=F["row_b"] if strong else F["row"], fill=text, anchor="lm")
        if right:
            room = W - 28 - x - d.textlength(name, font=F["row_b"] if strong else F["row"]) - 16
            d.text((W - 28, mid), self.fit(d, right, F["small"], room), font=F["small"], fill=colour, anchor="rm")

    # -- the web page's Settings > Other Pietatos ----------------------------------------------------------------------
    def web_copy_rows(self):
        """Its rows there: which one to copy from; while it's asked, how that's going; then what there is, to pick; and
        the last copy, to undo."""
        c, was = self.copy_in, read_before(STATE_FILE)
        if c is not None and c["step"] == "pick":
            return self.web_copy_pick(c)
        if c is not None:
            asking = c["step"] == "asking"
            return [{"key": "copy_stop", "label": f"Copying from {c['host']}", "kind": "action",
                     "button": "Stop" if asking else "OK", "tone": "busy" if asking else "bad",
                     "status": f"Press A on {c['host']}, if it shows this number: {c['number'] or '…'}" if asking else
                     c["why"]}]
        rows, peers = [], self.saves_peers()
        if peers:
            rows.append({"key": "copy_from", "label": "Copy settings from", "kind": "choice", "value": "", "list": True,
                         "choices": [""] + [u for u, _ in peers], "names": dict([("", "Pick one")] + peers),
                         "note": "Another Pietato's sign-ins (Plex, Home Assistant and the rest), stations, cameras "
                                 "and looks, for this one. It asks on that one first, then you pick what to copy."})
        if was is not None:
            whose = f", from {was['from']}" if was["from"] else ""
            names = ", ".join(BY_KEY[k].name for k in was["items"])
            rows.append({"key": "copy_back", "label": "The last copy" + whose, "kind": "action", "button": "Undo it",
                         "tone": "bad", "confirm": f"Pietato starts again with what was here before: {names}."})
        return rows

    @staticmethod
    def web_copy_pick(c):
        """...what there is to copy, a row for each."""
        rows = [{"key": "copy_pick", "label": f"Copying from {c['host']}", "kind": "info",
                 "value": "It said yes. Pick what to copy"}]
        for r in c["rows"]:
            note = r["said"] + (". The same as here already" if r["same"] else
                                f". In place of this one's: {r['here']}" if r["here"] else "")
            rows.append({"key": "copy_take_" + r["key"], "label": r["name"], "kind": "choice", "note": note,
                         "value": "Copy" if r["take"] else "Leave", "choices": ["Copy", "Leave"]})
        n = sum(r["take"] for r in c["rows"])
        return rows + [
            {"key": "copy_go", "label": f"From {c['host']}", "kind": "action", "button": f"Copy {n}" if n else "Copy",
             "disabled": not n,
             "confirm": "Pietato starts again with them. What they take the place of here is kept, to put back."},
            {"key": "copy_stop", "label": "", "kind": "action", "button": "Not now"}]

    def web_set_copy_from(self, value, cmd):
        peer = next((p for p in self.saves_peers() if p[0] == value), None)
        if peer is None:
            return {"error": "That Pietato isn't on now"} if value else {"ok": True}
        self.copy_ask(*peer)
        return {"ok": True}

    def web_set_copy_stop(self, value, cmd):
        self.copy_stop()
        return {"ok": True}

    def web_copy_take(self, key, value):
        c = self.copy_in
        r = next((r for r in (c or {}).get("rows", ()) if r["key"] == key), None)
        if r is None or value not in ("Copy", "Leave"):
            return {"error": "There's nothing of that to copy now"}
        if r["same"] and value == "Copy":
            return {"error": "It's the same as here already"}
        r["take"] = value == "Copy"
        self.dirty = True
        return {"ok": True}

    def web_set_copy_go(self, value, cmd):
        return {"ok": True, "said": "Copied. Pietato's starting again"} if self.copy_go() else \
            {"error": "There's nothing picked to copy"}

    def web_set_copy_back(self, value, cmd):
        return {"ok": True, "said": "As it was. Pietato's starting again"} if self.copy_back() else \
            {"error": "There's nothing to put back"}
