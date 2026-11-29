"""Fib Factory: a strange-but-true fact with a blank. Everyone writes a believable
fake answer, then everyone tries to spot the truth among the fibs.

Points: find the truth, and fool your friends with your fib.
Solo: no writing round; you pick the truth out of the house fibs (a quick quiz).
"""
from .base import Game
from .scrawl import norm
from ..content import FIBS

WRITE_SECS = 50.0
VOTE_SECS = 25.0
STEP_SECS = 2.6          # reveal: one card per step, truth last
SCORES_SECS = 4.5
TRUTH_PTS = 100
FOOL_PTS = 60
MIN_OPTIONS = 4


class Fib(Game):
    id = "fib"
    name = "Fib Factory"
    tagline = "Fake the facts. Find the truth."
    how = ["A weird true fact appears with a word missing.",
           "Write a fake answer good enough to fool your friends.",
           "Then spot the real one. The last round counts double."]
    min_players = 1
    color = "#ffc93d"

    def __init__(self, room, pids, now, rng, options=None):
        super().__init__(room, pids, now, rng, options)
        self.rounds = int(self.options.get("rounds", 5))
        self.deck = rng.sample(FIBS, min(self.rounds, len(FIBS)))
        self.round = -1
        self.fact = None
        self.fibs = {}          # pid -> text
        self.notes = {}         # pid -> feedback
        self.options_ = []      # [{"text", "authors": [pid|"house"|"truth"], "truth": bool}]
        self.votes = {}         # pid -> option index
        self.reveal_order = []
        self.gains = {}
        self._step = -1
        self.reveal_start = 0

    @property
    def mult(self):
        return 2 if self.round == self.rounds - 1 and self.rounds > 1 else 1

    def begin(self, now):
        self.next_round(now)

    def next_round(self, now):
        self.round += 1
        if self.round >= len(self.deck):
            self.done = True
            return
        self.fact = self.deck[self.round]
        self.fibs, self.notes, self.votes, self.gains = {}, {}, {}, {}
        if len(self.pids) == 1:
            self.build_options()
            self.set_phase("vote", now, VOTE_SECS)
        else:
            self.set_phase("write", now, WRITE_SECS)
        self.room.fx("round", n=self.round + 1)

    def is_truth(self, text):
        n = norm(text)
        return n in {norm(self.fact["a"])} | {norm(a) for a in self.fact["alt"]}

    def build_options(self):
        opts = {}
        for pid, text in self.fibs.items():
            key = norm(text)
            if key in opts:
                opts[key]["authors"].append(pid)
            else:
                opts[key] = {"text": text, "authors": [pid], "truth": False}
        for h in self.rng.sample(self.fact["house"], len(self.fact["house"])):
            if len(opts) + 1 >= MIN_OPTIONS:
                break
            if norm(h) not in opts:
                opts[norm(h)] = {"text": h, "authors": ["house"], "truth": False}
        opts["__truth"] = {"text": self.fact["a"], "authors": ["truth"], "truth": True}
        self.options_ = list(opts.values())
        self.rng.shuffle(self.options_)

    def tick(self, now):
        if super().tick(now):
            return True
        if self.phase == "write" and self.left(now) == 0:
            self.to_vote(now)
            return True
        if self.phase == "vote" and self.left(now) == 0:
            self.to_reveal(now)
            return True
        if self.phase == "reveal" and self.left(now) == 0:
            self.set_phase("scores", now, SCORES_SECS)
            return True
        if self.phase == "reveal":
            st = min(len(self.reveal_order) - 1, int((now - self.reveal_start) / STEP_SECS))
            if st != self._step:
                self._step = st
                self.room.fx("card", truth=st == len(self.reveal_order) - 1)
                return True
        if self.phase == "scores" and self.left(now) == 0:
            self.next_round(now)
            return True
        return False

    def to_vote(self, now):
        self.build_options()
        self.set_phase("vote", now, VOTE_SECS)
        self.room.fx("vote")

    def to_reveal(self, now):
        # score now, show it step by step
        m = self.mult
        truth = next(i for i, o in enumerate(self.options_) if o["truth"])
        for pid, idx in self.votes.items():
            o = self.options_[idx]
            if idx == truth:
                self.gains[pid] = self.gains.get(pid, 0) + TRUTH_PTS * m
            else:
                for a in o["authors"]:
                    if a in self.scores and a != pid:
                        self.gains[a] = self.gains.get(a, 0) + FOOL_PTS * m
        for pid, pts in self.gains.items():
            self.award(pid, pts, "fib")
        # reveal picked fibs first (most votes last), then the truth
        picked = [i for i, o in enumerate(self.options_) if not o["truth"] and self.voters(i)]
        picked.sort(key=lambda i: len(self.voters(i)))
        self.reveal_order = picked + [truth]
        self.reveal_start = now
        self._step = 0
        self.room.fx("card", truth=len(self.reveal_order) == 1)
        self.set_phase("reveal", now, STEP_SECS * len(self.reveal_order) + 1.5)

    def voters(self, idx):
        return [p for p, i in self.votes.items() if i == idx]

    # ----------------------------------------------------------------- input --
    def on_input(self, pid, data, now):
        act = data.get("act")
        if act == "fib" and self.phase == "write":
            text = " ".join(str(data.get("text", "")).split())[:40]
            if not norm(text):
                return False
            if self.is_truth(text):
                self.notes[pid] = "Whoa, that's actually the real answer! Write a fib instead."
                self.room.fx("truth_typed", pid=pid)
                return True
            self.fibs[pid] = text.lower()
            self.notes[pid] = ""
            self.room.fx("locked", pid=pid)
            if all(p in self.fibs for p in self.online()):
                self.to_vote(now)
            return True
        if act == "vote" and self.phase == "vote" and pid not in self.votes:
            try:
                idx = int(data.get("opt"))
            except (TypeError, ValueError):
                return False
            if not 0 <= idx < len(self.options_) or pid in self.options_[idx]["authors"]:
                return False
            self.votes[pid] = idx
            self.room.fx("locked", pid=pid)
            if all(p in self.votes for p in self.online()):
                self.to_reveal(now)
            return True
        return False

    # ----------------------------------------------------------------- views --
    def step(self, now):
        if self.phase != "reveal":
            return -1
        return max(0, self._step)

    def board(self, now):
        v = {"kind": "fib", "round": self.round + 1, "rounds": len(self.deck), "mult": self.mult,
             "q": self.fact["q"] if self.fact else ""}
        if self.phase == "write":
            v["timer"] = self.timer(now, WRITE_SECS)
            v["done"] = list(self.fibs.keys())
        elif self.phase == "vote":
            v["timer"] = self.timer(now, VOTE_SECS)
            v["options"] = [o["text"] for o in self.options_]
            v["done"] = list(self.votes.keys())
        elif self.phase in ("reveal", "scores"):
            st = self.step(now) if self.phase == "reveal" else len(self.reveal_order) - 1
            cards = []
            for k, i in enumerate(self.reveal_order[:st + 1]):
                o = self.options_[i]
                cards.append({"text": o["text"], "truth": o["truth"], "authors": o["authors"], "voters": self.voters(i),
                              "fresh": k == st and self.phase == "reveal"})
            v["cards"] = cards
            v["options"] = [o["text"] for o in self.options_]
            v["gains"] = self.gains
            v["answer"] = self.fact["a"] if self.phase == "scores" or st == len(self.reveal_order) - 1 else None
        return v

    def pad(self, pid, now):
        v = {"kind": "fib", "round": self.round + 1, "rounds": len(self.deck), "mult": self.mult,
             "q": self.fact["q"] if self.fact else ""}
        if self.phase == "write":
            v["timer"] = self.timer(now, WRITE_SECS)
            v["mine"] = self.fibs.get(pid)
            v["note"] = self.notes.get(pid, "")
        elif self.phase == "vote":
            v["timer"] = self.timer(now, VOTE_SECS)
            v["options"] = [{"text": o["text"], "own": pid in o["authors"]} for o in self.options_]
            v["voted"] = self.votes.get(pid)
        elif self.phase in ("reveal", "scores"):
            vote = self.votes.get(pid)
            v["right"] = vote is not None and self.options_[vote]["truth"]
            v["fooled"] = sum(len([p for p in self.voters(i) if p != pid]) for i, o in enumerate(self.options_) if pid in o["authors"])
            v["gain"] = self.gains.get(pid, 0)
            v["answer"] = self.fact["a"] if self.phase == "scores" else None
        return v
