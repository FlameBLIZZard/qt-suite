"""Scrawl Brawl: one player draws a secret word on their phone, it appears live on
the TV, everyone else races to type the word. Fast guessers and good drawers score.

Duo: you take turns drawing for each other (two turns each).
"""
import re
import unicodedata

from .base import Game
from ..content import WORDS

PICK_SECS = 12.0
DRAW_SECS = 80.0
REVEAL_SECS = 6.0
MAX_OPS = 6000          # per drawing, so a stuck finger can't flood the TV
INK_COLORS = ["#16141a", "#fff8ec", "#ff3d57", "#ffc93d", "#3dff7a", "#3d8bff", "#d65bff", "#ff8a3d"]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def lev(a, b):
    if abs(len(a) - len(b)) > 2:
        return 3
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def check(guess, word):
    """'hit', 'close' or 'miss'."""
    g, w = norm(guess), norm(word)
    if not g:
        return "miss"
    if g == w or g == w + "s" or g + "s" == w:
        return "hit"
    if len(w) >= 4 and lev(g, w) <= 1:
        return "close"
    return "miss"


class Scrawl(Game):
    id = "scrawl"
    name = "Scrawl Brawl"
    tagline = "Draw it on your phone. Everyone guesses on theirs."
    how = ["The drawer picks a secret word and scribbles it on their phone.",
           "Everyone else types guesses. Faster right answers score more.",
           "The drawer scores for every friend who gets it."]
    min_players = 2
    color = "#ff5d6c"

    def __init__(self, room, pids, now, rng, options=None):
        super().__init__(room, pids, now, rng, options)
        reps = 1 if len(self.pids) >= 3 else 2
        self.order = [p for _ in range(reps) for p in self.pids]
        self.turn = -1
        self.used = set()
        self.drawer = None
        self.word = None
        self.choices = []
        self.ink = []               # op log for this turn: ["b", color, width, x, y] / ["m", x, y, ...] / ["u"] / ["c"]
        self.ink_turn = 0
        self.got = {}               # pid -> points this turn, in order
        self.feed = []              # guesses for the TV
        self.last_guess = {}
        self.pad_note = {}          # pid -> feedback line
        self.hints = []

    # ------------------------------------------------------------------ flow --
    def begin(self, now):
        self.next_turn(now)

    def next_turn(self, now):
        self.turn += 1
        while self.turn < len(self.order) and self.order[self.turn] not in self.room.players:
            self.turn += 1
        if self.turn >= len(self.order):
            self.done = True
            return
        self.drawer = self.order[self.turn]
        pools = [WORDS["easy"], WORDS["medium"], WORDS["hard"]]
        self.choices = []
        for pool in pools:
            left = [w for w in pool if w not in self.used] or pool
            self.choices.append(self.rng.choice(left))
        self.word = None
        self.ink, self.got, self.feed, self.pad_note, self.hints = [], {}, [], {}, []
        self.ink_turn += 1
        self.set_phase("pick", now, PICK_SECS)

    def pick(self, word, now):
        self.word = word
        self.used.add(word)
        self.set_phase("draw", now, DRAW_SECS)
        self.room.fx("draw", pid=self.drawer)

    def end_turn(self, now):
        self.set_phase("reveal", now, REVEAL_SECS)
        self.room.fx("reveal", got=len(self.got))

    def guessers(self):
        return [p for p in self.online() if p != self.drawer]

    def tick(self, now):
        if super().tick(now):
            return True
        if self.phase == "pick" and self.left(now) == 0:
            self.pick(self.choices[0], now)
            return True
        if self.phase == "draw":
            if self.drawer not in self.online():
                self.end_turn(now)
                return True
            if self.left(now) == 0:
                self.end_turn(now)
                return True
            # letter hints at 45% and 70% of the time
            el = 1 - self.left(now) / DRAW_SECS
            want = (el > .45) + (el > .7) if len(norm(self.word)) > 3 else (el > .6)
            if len(self.hints) < want:
                idx = [i for i, ch in enumerate(self.word) if ch.isalnum() and i not in self.hints]
                if idx:
                    self.hints.append(self.rng.choice(idx))
                    self.room.fx("hint")
                    return True
        if self.phase == "reveal" and self.left(now) == 0:
            self.next_turn(now)
            return True
        return False

    # ----------------------------------------------------------------- input --
    def on_input(self, pid, data, now):
        act = data.get("act")
        if act == "pick" and self.phase == "pick" and pid == self.drawer and data.get("word") in self.choices:
            self.pick(data["word"], now)
            return True
        if act == "ink" and self.phase == "draw" and pid == self.drawer:
            return self._ink(data.get("ops"))
        if act == "guess" and self.phase == "draw" and pid != self.drawer and pid not in self.got:
            return self._guess(pid, str(data.get("text", ""))[:40], now)
        return False

    def _ink(self, ops):
        if not isinstance(ops, list):
            return False
        n = 0
        for op in ops[:200]:
            if not isinstance(op, list) or not op or len(self.ink) >= MAX_OPS:
                continue
            k = op[0]
            try:
                if k == "b" and len(op) == 5:
                    c = op[1] if op[1] in INK_COLORS else INK_COLORS[0]
                    w = max(1.0, min(40.0, float(op[2])))
                    self.ink.append(["b", c, w, _c(op[3]), _c(op[4])])
                elif k == "m" and len(op) >= 3:
                    pts = [_c(v) for v in op[1:1 + 120]]
                    if len(pts) % 2:
                        pts.pop()
                    if pts:
                        self.ink.append(["m"] + pts)
                elif k in ("u", "c") and len(op) == 1:
                    self.ink.append([k])
                else:
                    continue
            except (TypeError, ValueError):
                continue
            n += 1
        return n > 0

    def _guess(self, pid, text, now):
        if now - self.last_guess.get(pid, 0) < 0.6 or not text.strip():
            return False
        self.last_guess[pid] = now
        res = check(text, self.word)
        if res == "hit":
            frac = self.left(now) / DRAW_SECS
            pts = 60 + round(240 * frac) + (60 if not self.got else 0)
            self.got[pid] = pts
            self.award(pid, pts, "guessed")
            self.award(self.drawer, 60, "drew")
            self.feed.append({"pid": pid, "ok": True})
            self.pad_note[pid] = f"You got it! +{pts}"
            self.room.fx("correct", pid=pid)
            if all(p in self.got for p in self.guessers()):
                self.end_turn(now)
        else:
            self.feed.append({"pid": pid, "text": text, "close": res == "close"})
            self.pad_note[pid] = "So close! Check your spelling." if res == "close" else "Nope. Keep guessing!"
            if res == "close":
                self.room.fx("close", pid=pid)
        self.feed = self.feed[-14:]
        return True

    def on_leave(self, pid):
        self.order = [p for p in self.order[:self.turn + 1]] + [p for p in self.order[self.turn + 1:] if p != pid]

    # ----------------------------------------------------------------- views --
    def mask(self):
        if not self.word:
            return ""
        return "".join(ch if (not ch.isalnum() or i in self.hints) else "_" for i, ch in enumerate(self.word))

    def board(self, now):
        v = {"kind": "scrawl", "turn": self.turn + 1, "turns": len(self.order), "drawer": self.drawer,
             "ink_turn": self.ink_turn, "ink_len": len(self.ink), "feed": self.feed,
             "got": list(self.got.keys()), "guessers": self.guessers()}
        if self.phase == "pick":
            v["timer"] = self.timer(now, PICK_SECS)
        elif self.phase == "draw":
            v["timer"] = self.timer(now, DRAW_SECS)
            v["mask"] = self.mask()
        elif self.phase == "reveal":
            v["timer"] = self.timer(now, REVEAL_SECS)
            v["word"] = self.word
            v["gains"] = self.got
        return v

    def pad(self, pid, now):
        me_draw = pid == self.drawer
        v = {"kind": "scrawl", "drawer": self.drawer, "drawing": me_draw, "turn": self.turn + 1, "turns": len(self.order)}
        if self.phase == "pick":
            v["timer"] = self.timer(now, PICK_SECS)
            if me_draw:
                v["choices"] = self.choices
        elif self.phase == "draw":
            v["timer"] = self.timer(now, DRAW_SECS)
            if me_draw:
                v["word"] = self.word
                v["colors"] = INK_COLORS
                v["got"] = len(self.got)
                v["of"] = len(self.guessers())
                v["ink_turn"] = self.ink_turn
            else:
                v["mask"] = self.mask()
                v["got_it"] = pid in self.got
                v["note"] = self.pad_note.get(pid, "")
        elif self.phase == "reveal":
            v["word"] = self.word
            v["gain"] = self.got.get(pid, 0) if not me_draw else 60 * len(self.got)
        return v


def _c(v):
    return round(max(0.0, min(1.0, float(v))), 4)
