"""Quick Zap: reflex rounds played on your own phone screen, then a mash-off finale.

Each round has a rule ("tap when the INK is green"). Your phone flashes colours,
words, shapes or dots; tap the moment the right one shows. Tap a decoy or tap
early and you get zapped. Reaction time is measured on the phone itself, so Wi-Fi
lag never costs you. Solo: chase your own best time.
"""
from .base import Game
from ..content import ZAP_COLORS, ZAP_SHAPES

READY_SECS = 3.5
LEAD = 0.8              # gap between the "go" view leaving the server and the first flash
AFTER = 2.6             # time allowed after the target shows
RESULT_SECS = 4.5
MASH_READY = 3.5
MASH_SECS = 6.0
MASH_RESULT = 5.0
KINDS = ["color", "shape", "stroop", "count", "stroop", "color"]


class Zap(Game):
    id = "zap"
    name = "Quick Zap"
    tagline = "Fastest thumb wins. Don't fall for the fakes."
    how = ["Read the rule on the TV, then watch YOUR phone.",
           "Tap the instant the right thing flashes. Decoys and early taps get you zapped.",
           "Last round: mash as fast as you can!"]
    min_players = 1
    color = "#4dc3ff"

    def __init__(self, room, pids, now, rng, options=None):
        super().__init__(room, pids, now, rng, options)
        n = int(self.options.get("rounds", 5))
        self.kinds = KINDS[:n]
        self.round = -1
        self.plan = None
        self.res = {}           # pid -> {"hit", "ms", "pts"}
        self.best = {}          # pid -> best ms this game
        self.mash = {}
        self.history = []

    def extra(self):
        return {"best_ms": self.best}

    # ------------------------------------------------------------------ flow --
    def begin(self, now):
        self.next_round(now)

    def next_round(self, now):
        self.round += 1
        self.res = {}
        if self.round < len(self.kinds):
            self.plan = self.make_plan(self.kinds[self.round])
            self.set_phase("ready", now, READY_SECS)
        elif self.round == len(self.kinds):
            self.plan = None
            self.mash = {p: 0 for p in self.pids}
            self.set_phase("mash_ready", now, MASH_READY)
        else:
            self.done = True
            return
        self.room.fx("round", n=self.round + 1)

    def make_plan(self, kind):
        r = self.rng
        names = [c for c in ZAP_COLORS]
        target_c = r.choice(names)
        decoys = r.randint(1, 3)
        seq = []
        t = r.uniform(0.9, 1.6)

        def add(stim, target=False):
            nonlocal t
            seq.append(dict(stim, at=round(t, 3), target=target))
            t += r.uniform(0.8, 2.2)

        if kind == "color":
            rule = f"Tap when your screen turns {target_c[0]}"
            for _ in range(decoys):
                add({"bg": r.choice([c for c in names if c != target_c])[1]})
            add({"bg": target_c[1]}, True)
        elif kind == "stroop":
            rule = f"Tap when the INK is {target_c[0]} (not the word!)"
            for _ in range(decoys):
                ink = r.choice([c for c in names if c != target_c])
                add({"word": target_c[0] if r.random() < .6 else r.choice(names)[0], "ink": ink[1]})
            add({"word": r.choice([c for c in names if c != target_c])[0], "ink": target_c[1]}, True)
        elif kind == "shape":
            shape = r.choice(ZAP_SHAPES)
            rule = f"Tap when you see a {shape.upper()}"
            for _ in range(decoys):
                add({"shape": r.choice([s for s in ZAP_SHAPES if s != shape]), "fill": r.choice(names)[1]})
            add({"shape": shape, "fill": r.choice(names)[1]}, True)
        else:
            want = r.randint(3, 6)
            rule = f"Tap when you see exactly {want} dots"
            for _ in range(decoys):
                add({"dots": r.choice([n for n in range(2, 8) if n != want])})
            add({"dots": want}, True)
        return {"kind": kind, "rule": rule, "seq": seq, "target_at": seq[-1]["at"], "len": seq[-1]["at"] + AFTER}

    def tick(self, now):
        if super().tick(now):
            return True
        ph = self.phase
        if ph == "ready" and self.left(now) == 0:
            self.t0 = now + LEAD
            self.set_phase("go", now, LEAD + self.plan["len"])
            return True
        if ph == "go" and self.left(now) == 0:
            self.score_round(now)
            return True
        if ph == "result" and self.left(now) == 0:
            self.next_round(now)
            return True
        if ph == "mash_ready" and self.left(now) == 0:
            self.set_phase("mash", now, MASH_SECS)
            self.mash_start = now
            self.room.fx("mash")
            return True
        if ph == "mash" and self.left(now) == 0:
            self.score_mash(now)
            return True
        if ph == "mash_result" and self.left(now) == 0:
            self.next_round(now)
            return True
        return False

    def score_round(self, now):
        hits = sorted((p for p, r in self.res.items() if r["hit"] == "target"), key=lambda p: self.res[p]["ms"])
        for p in self.pids:
            r = self.res.setdefault(p, {"hit": "miss", "ms": None})
            if r["hit"] == "target":
                pts = max(20, min(130, round(170 - r["ms"] / 4)))
                if len(self.pids) > 1 and hits and p == hits[0]:
                    pts += 30
                    r["fastest"] = True
                self.best[p] = min(self.best.get(p, 99999), r["ms"])
            elif r["hit"] in ("decoy", "early"):
                pts = -min(20, self.scores.get(p, 0))
            else:
                pts = 0
            r["pts"] = pts
            self.award(p, pts, "zap")
        self.history.append({k: dict(v) for k, v in self.res.items()})
        self.set_phase("result", now, RESULT_SECS)
        self.room.fx("result")

    def score_mash(self, now):
        ranked = sorted(self.pids, key=lambda p: -self.mash.get(p, 0))
        self.res = {}
        for p in self.pids:
            n = self.mash.get(p, 0)
            pts = n * 2 + (50 if len(self.pids) > 1 and ranked and p == ranked[0] and n > 0 else 0)
            self.res[p] = {"hit": "mash", "n": n, "pts": pts}
            self.award(p, pts, "mash")
        self.set_phase("mash_result", now, MASH_RESULT)
        self.room.fx("result")

    # ----------------------------------------------------------------- input --
    def on_input(self, pid, data, now):
        act = data.get("act")
        if act == "zap" and self.phase == "go" and pid not in self.res and data.get("r") == self.round:
            hit = data.get("hit")
            if hit not in ("target", "decoy", "early"):
                return False
            try:
                ms = int(data.get("ms") or 0)
            except (TypeError, ValueError):
                ms = 0
            if hit == "target" and ms < 100:
                hit = "early"          # faster than a human can react: that was a guess
            self.res[pid] = {"hit": hit, "ms": max(0, min(ms, 5000)) if hit == "target" else None}
            self.room.fx("zap" if hit == "target" else "zapped", pid=pid)
            if all(p in self.res for p in self.online()):
                self.set_phase("go", now, 0.4)  # everyone's in: short beat, then results
            return True
        if act == "mash" and self.phase == "mash":
            try:
                n = int(data.get("n"))
            except (TypeError, ValueError):
                return False
            cap = int((now - self.mash_start + 0.5) * 22)  # nobody taps 22 times a second
            n = max(self.mash.get(pid, 0), min(n, cap))
            if n != self.mash.get(pid):
                self.mash[pid] = n
                return True
        return False

    # ----------------------------------------------------------------- views --
    def board(self, now):
        v = {"kind": "zap", "round": self.round + 1, "rounds": len(self.kinds) + 1,
             "final": self.round >= len(self.kinds), "best": self.best}
        if self.plan:
            v["rule"] = self.plan["rule"]
            v["rkind"] = self.plan["kind"]
        ph = self.phase
        if ph == "ready":
            v["timer"] = self.timer(now, READY_SECS)
        elif ph == "go":
            v["in"] = {p: r["hit"] for p, r in self.res.items()}
        elif ph == "result":
            v["res"] = self.res
            v["target"] = self.plan["seq"][-1]
        elif ph in ("mash_ready", "mash", "mash_result"):
            v["mash"] = self.mash
            v["timer"] = self.timer(now, MASH_SECS if ph == "mash" else (MASH_READY if ph == "mash_ready" else MASH_RESULT))
            if ph == "mash_result":
                v["res"] = self.res
        return v

    def pad(self, pid, now):
        v = {"kind": "zap", "round": self.round + 1, "rounds": len(self.kinds) + 1, "best": self.best.get(pid)}
        if self.plan:
            v["rule"] = self.plan["rule"]
        ph = self.phase
        if ph == "go":
            v["r"] = self.round
            v["t0"] = self.t0
            v["seq"] = self.plan["seq"]
            v["after"] = AFTER
            v["mine"] = self.res.get(pid)
        elif ph in ("result", "mash_result"):
            v["mine"] = self.res.get(pid)
            if ph == "result":
                hits = sorted((p for p, r in self.res.items() if r["hit"] == "target"), key=lambda p: self.res[p]["ms"])
                v["place"] = hits.index(pid) + 1 if pid in hits else None
        elif ph in ("mash", "mash_ready"):
            v["timer"] = self.timer(now, MASH_SECS if ph == "mash" else MASH_READY)
            v["n"] = self.mash.get(pid, 0)
        elif ph == "ready":
            v["timer"] = self.timer(now, READY_SECS)
        return v
