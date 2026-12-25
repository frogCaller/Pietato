"""Snake's buttons, and its AI: asking a decision model (on your bot's computer, or this Pietato's own), and
using its answers."""
import math
import time

from ..bot import HERE_OLLAMA, ollama_is_here, ollama_where
from ..system import on_pc
from ..snake import (
    Snake, SNAKE_AI_AHEAD, SNAKE_AI_BEHIND, SNAKE_AI_FRESH, SNAKE_AI_GUESS, SNAKE_AI_SPARE, SNAKE_AI_TRIES,
    SNAKE_AI_WAIT, SNAKE_AI_WAKE, SNAKE_DIRS, SNAKE_OPTIONS, SNAKE_SPEEDS, SNAKE_STOPPED)


class SnakeScreen:
    """Snake's buttons, and its AI: asking a decision model (on your bot's computer, or this Pietato's own), and
    using its answers."""

    def press_snake(self, s, name):
        """Snake: the d-pad steers, A starts, pauses or plays again, Y starts a new game, START has its
        options (and the game waits meanwhile). Playing yourself puts away why the AI wasn't."""
        full = self.sim_full()
        if not s.ai and (name in SNAKE_DIRS or name in ("a", "y")):
            s.ai_said = ""
        if name in SNAKE_DIRS:
            if s.ai:
                self.toast("The AI's playing. X to take over", 2)
            s.steer(name)
        elif name == "x":
            self.snake_ai_toggle(s)
        elif name == "a":
            s.press_a()
            if full and s.paused:
                self.toast("Paused", 2)
        elif name == "y":
            self.snake_keep(s)
            s.restart()
        else:
            if s.phase == "on":
                s.paused = True
            self.sim_opts = 0

    def snake_keep(self, s):
        """Your best (and the AI's), kept for next time."""
        if s.best > self.snake_best():
            self.set_setting("snake_best", s.best)
        if s.ai_best > self.snake_best("snake_ai_best"):
            self.set_setting("snake_ai_best", s.ai_best)

    def snake_best(self, key="snake_best"):
        v = self.setting(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0

    # Snake's AI: a decision model on your bot's computer, or this Pietato's own, plays (X)
    def snake_server(self):
        self.friend.load(self.friend_files())
        return self.friend.server

    def snake_servers(self):
        """Where decision models are looked for: your bot's computer (its models by their names), and this Pietato
        itself, if it runs Ollama and isn't your bot's computer (its models' names with "on this Pi" after them).
        ((computer, what's put after its models' names)...)"""
        server = self.snake_server()
        here = getattr(self, "snake_here_was", (None, False))
        if server and here[0] != server:              # (whether that's this one: worked out once for each address)
            here = self.snake_here_was = (server, ollama_is_here(server))
        return (((server, ""),) if server else ()) + (() if server and here[1] else
                                                       ((HERE_OLLAMA, " " + on_pc("on this Pi")),))

    def snake_where(self):
        """Your bot's computer as it's said (its address), or this Pietato, with none set."""
        return ollama_where(self.snake_server()) or on_pc("this Pi")

    def snake_ai_where(self, label):
        """A decision model as it's listed (on START's card, in a game's menu): (the computer it's on, its name
        there)."""
        b = self.brain
        if label in getattr(b, "where", {}):
            return b.where[label]
        mark = " " + on_pc("on this Pi")
        return (HERE_OLLAMA, label[:-len(mark)]) if label.endswith(mark) else (self.snake_server(), label)

    def snake_trouble(self, s, text, secs=5):
        """Why the AI isn't playing: said (a line, cut short if it's long), shown in full on a card over the board
        till it plays again or you do, and in the log."""
        s.ai_said = text
        self.toast(text, secs)
        print(f"snake ai: {text}", flush=True)
        self.dirty = True

    def snake_models(self, force=False):
        """Ask for the decision models (on your bot's computer, and this Pietato's own), unless the list is
        fresh."""
        servers = self.snake_servers()
        b = self.brain
        if force or b.models_for != servers or time.monotonic() - b.models_at > SNAKE_AI_FRESH:
            if b.ask(("models", servers)):
                self.brain_looking = True

    def snake_ai_model(self):
        """The decision model chosen in START's card (or the first one found)."""
        return self.sim_value(Snake, "ai") if len(Snake.options) > len(SNAKE_OPTIONS) else ""

    def snake_found(self, models):
        """The decision models found: a row on START's card to pick one."""
        Snake.options = SNAKE_OPTIONS + ((("ai", "AI", tuple(models), models[0]),) if models else ())

    def snake_ai_toggle(self, s):
        """X: the AI takes over (once it's found a decision model, on your bot's computer or this Pietato's own),
        or you do."""
        if s.ai:
            s.ai, s.ai_waking, s.plan = False, False, {}
            if s.phase == "on":
                s.paused = True                        # (yours now: A, or the d-pad, and on it goes)
            self.toast("Your turn. A or the d-pad to carry on" if s.phase == "on" else "Your turn", 3)
            return
        models = self.brain.models if self.brain.models_for == self.snake_servers() else []
        if not models and not self.snake_server():   # (none of this Pietato's own, as far as it knows: looked for
            self.snake_models()                      #  meanwhile, for next time)
            self.snake_trouble(s, "The AI plays on your bot's computer. Set up the Bot first", 4)
            return
        if not models:
            self.snake_models(force=True)
            s.ai_want = True                           # (it takes over once they're found)
            self.toast(f"Looking for decision models on {self.snake_where()}…", 3)
            return
        self.snake_ai_start(s)

    def snake_ai_start(self, s):
        s.ai_want, s.ai_said, s.ai_tried = False, "", set()
        s.ai, s.ai_model, s.ai_ms = True, self.snake_ai_model(), None
        s.ai_used = True
        if s.phase == "over":
            s.restart()
        self.snake_ai_wake(s)

    def snake_ai_wake(self, s):
        """The game waits for the AI's first move (its model wakes up on the other computer), and it
        decides from where the snake is: any turns still to come are dropped."""
        s.ai_waking, s.ai_ms, s.ai_sure, s.turns, s.plan, s.decided = True, None, None, [], {}, None
        if s.phase == "on":
            s.paused = True
        self.brain_round += 1
        self.brain_asked = self.brain_told = None

    def snake_ai_take(self, s):
        """Each frame, before the game moves on: what came back from the AI, put to use."""
        for kind, tag, answer, ms, error, *more in self.brain.take():
            if kind == "models":
                self.brain_looking = False
                if not error:
                    self.snake_found(answer)
                if s.ai_want:
                    s.ai_want = False
                    if error:
                        self.snake_trouble(s, error)
                    elif not answer and not self.snake_server():   # (none here, and no Bot set up)
                        self.snake_trouble(s, "The AI plays on your bot's computer. Set up the Bot first", 4)
                    elif not answer:
                        self.snake_trouble(s, f"No decision models on {self.snake_where()}. Try: ollama pull nimble")
                    else:
                        self.snake_ai_start(s)
                continue
            if not s.ai or tag is None or tag[0] != s.games or tag[2] != self.brain_round:
                continue                               # (for a game that's over, from before it woke, or it's off)
            if error:
                s.ai_lost += 1
                if s.ai_waking and len(more) > 1 and more[1] and self.snake_ai_next(s, error):
                    continue                           # (that model won't run there: the next one, waking)
                if s.ai_waking or s.ai_lost >= SNAKE_AI_TRIES:
                    s.ai, s.ai_waking, s.ai_lost, s.plan = False, False, 0, {}
                    if s.phase == "on":
                        s.paused = True
                    self.snake_trouble(s, SNAKE_STOPPED + error)
                elif self.brain_asked == tag:          # (that move's asked for again, while there's time)
                    self.brain_asked = (tag[0], tag[1] - 1, tag[2])
                continue
            s.ai_lost = 0
            if not s.ai_waking:                        # (how long it takes, awake)
                s.ai_ms = ms if s.ai_ms is None else s.ai_ms * 0.8 + ms * 0.2
            if s.ai_waking:                            # awake: off it goes
                s.ai_waking = False
                s.paused = False
                if s.phase == "ready":
                    s.phase = "on"
                    s.ai_used = True
            if tag[1] >= s.steps:
                s.plan[tag[1]] = answer                # (made when the snake gets there)
                told = self.brain_told                 # (what it chose between: shown beside the board)
                if told is not None and told[0] == tag and answer in told[1]:
                    s.decide(answer, told[1], more[0] if more else None)
            # (else it came too late for where it was asked about: the snake went straight on)

    def snake_ai_next(self, s, error):
        """The model being woken won't run where it is (Ollama said why: error): the next of the decision models
        that hasn't been tried this time, woken instead, picked on START's card too, and said so. False: none left
        to try."""
        b = self.brain
        s.ai_tried.add(s.ai_model)
        left = [x for x in (b.models if b.models_for == self.snake_servers() else []) if x not in s.ai_tried]
        if not left:
            return False
        was, s.ai_model, s.ai_lost = s.ai_model, left[0], 0
        self.set_setting("sim_snake_ai", s.ai_model)
        self.toast(f"{was} won't run there. Trying {s.ai_model}", 4)
        print(f"snake ai: {was} won't run ({error.rstrip('.')}). Trying {s.ai_model}", flush=True)
        self.snake_ai_wake(s)
        return True

    def snake_ai_ask(self, s):
        """...and after: its next question, as soon as it's free. It's asked about where the snake will
        be by the time its answer comes (how long its moves take is timed), so its move is made right
        there, and the game never waits for it. One that comes later than that isn't used: the snake
        goes straight on (that's the model's own fault). When it's quick, it's a move ahead at most."""
        if s.ai_want and not self.brain_looking and not self.brain.busy():
            self.snake_models(force=True)              # (X, while it was still busy with the last move)
        if not s.ai or self.brain.busy() or s.phase != "on" and not s.ai_waking:
            return
        model = self.snake_ai_model()
        if model and model != s.ai_model:              # (another one picked: it wakes up first)
            s.ai_model = model
            self.snake_ai_wake(s)
        if not s.ai_model or s.paused and not s.ai_waking:
            return
        if s.ai_waking:
            lead, gap = 0, 1                           # (the game waits for this one)
        else:
            per = 1.0 / s.rate()                       # (seconds a move)
            ms = SNAKE_AI_GUESS if s.ai_ms is None else s.ai_ms / 1000
            took = ms * SNAKE_AI_SPARE + self.brain_frame
            lead = min(SNAKE_AI_AHEAD, int((took + s.acc) / per))   # (moves made before its answer's here)
            gap = max(1, math.ceil((ms + self.brain_frame / 2) / per))   # (moves made for each it decides)
            self.snake_keeping_up(s)
        last = self.brain_asked
        mine = last is not None and last[0] == s.games and last[2] == self.brain_round
        if mine and last[1] >= s.steps + max(lead, 1):
            return                                     # (it's far enough ahead)
        first = max(s.steps + lead, last[1] + 1) if mine else s.steps + lead
        c, got = s.later(first - s.steps)
        at = s.steps + got
        if mine and at <= last[1]:
            return                                     # (it runs into something before then, as decided)
        state, choices = c.situation(gap)
        tag = (s.games, at, self.brain_round)
        server, name = self.snake_ai_where(s.ai_model)   # (your bot's computer, or this Pietato)
        if self.brain.ask(("move", server, name, state, choices, tag,
                           SNAKE_AI_WAKE if s.ai_waking else SNAKE_AI_WAIT)):
            self.brain_asked = tag
            self.brain_told = (tag, choices)

    def snake_keeping_up(self, s):
        """It can't keep up with the game (after a while): said once, for each model."""
        share = s.keeps_up()
        if share is None or share >= SNAKE_AI_BEHIND or s.ai_model in self.brain_warned:
            return
        self.brain_warned.add(s.ai_model)
        name = s.ai_model[:-7] if s.ai_model.endswith(":latest") else s.ai_model
        took = f" ({s.ai_ms:,.0f} ms a move)" if s.ai_ms else ""
        if s.values["speed"] == SNAKE_SPEEDS[0][0]:
            self.toast(f"{name} can't keep up{took}", 5)
        else:
            self.toast(f"{name} can't keep up at this speed{took}. Try {SNAKE_SPEEDS[0][0]} in START", 5)

    def snake_over(self, s):
        """The end of a game: your best kept; full screen, a word about it (the card's not shown there)."""
        self.snake_keep(s)
        if self.sim_full():
            title, words = s.note()
            self.toast(f"{title} {words}" if title.endswith("!") else f"{title}: {words}", 4)
