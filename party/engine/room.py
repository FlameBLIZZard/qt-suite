"""A party room: players, lobby, avatars, running a mini-game, scores.

No I/O here. The server owns the clock and the network and calls into the room.
"""
import random
import secrets
from collections import deque

from . import avatars
from .games import GAMES

MAX_PLAYERS = 8
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # no I or O, they read like 1 and 0
NAME_MAX = 12


def clean_name(s):
    s = " ".join(str(s or "").split())[:NAME_MAX]
    return "".join(ch for ch in s if ch.isprintable())


class Player:
    def __init__(self, pid, token, name, avatar, now):
        self.pid = pid
        self.token = token
        self.name = name
        self.avatar = avatar
        self.total = 0
        self.joined = now
        self.seen = now
        self.online = True
        self.wins = 0

    def public(self):
        return {"pid": self.pid, "name": self.name, "avatar": self.avatar, "total": self.total,
                "online": self.online, "wins": self.wins}


class Room:
    def __init__(self, rng=None, now=0.0, code=None):
        self.rng = rng or random.Random()
        self.code = code or self.new_code()
        self.players = {}          # pid -> Player, insertion order = join order
        self.by_token = {}
        self.phase = "lobby"       # lobby | game | podium
        self.game = None
        self.last = None           # results of the last finished game
        self.rounds_played = 0
        self._fx = deque(maxlen=40)
        self._fx_id = 0
        self._next_pid = 1
        self.created = now
        self.on_game_over = None   # hook for the server (hall of fame)

    # ---------------------------------------------------------------- basics --
    def new_code(self):
        return "".join(self.rng.choice(CODE_LETTERS) for _ in range(4))

    def fx(self, kind, **data):
        """One-off effect both screens can react to (sound, burst, shake)."""
        self._fx_id += 1
        self._fx.append(dict(data, id=self._fx_id, kind=kind))

    def vip(self):
        for p in self.players.values():
            if p.online:
                return p.pid
        return next(iter(self.players), None)

    def taken_colors(self, but=None):
        return {p.avatar["color"] for p in self.players.values() if p.pid != but}

    # ---------------------------------------------------------------- people --
    def join(self, name, avatar, token, now):
        """Returns (player, error). A known token rejoins the same seat with its score."""
        if token and token in self.by_token:
            p = self.players[self.by_token[token]]
            p.online, p.seen = True, now
            if name:
                p.name = clean_name(name) or p.name
            if avatar:
                p.avatar = avatars.clean(avatar, self.taken_colors(p.pid), self.rng)
            return p, None
        name = clean_name(name)
        if not name:
            return None, "Type a name first."
        if len(self.players) >= MAX_PLAYERS:
            return None, f"The party is full ({MAX_PLAYERS} players)."
        if any(p.name.lower() == name.lower() for p in self.players.values()):
            return None, f"Someone is already called {name}. Pick another name."
        pid = f"p{self._next_pid}"
        self._next_pid += 1
        tok = secrets.token_urlsafe(12)
        p = Player(pid, tok, name, avatars.clean(avatar, self.taken_colors(), self.rng), now)
        self.players[pid] = p
        self.by_token[tok] = pid
        self.fx("join", pid=pid)
        return p, None

    def update(self, pid, name=None, avatar=None):
        p = self.players.get(pid)
        if not p:
            return False
        if name is not None:
            n = clean_name(name)
            if n and not any(o.name.lower() == n.lower() for o in self.players.values() if o.pid != pid):
                p.name = n
        if avatar is not None:
            p.avatar = avatars.clean(avatar, self.taken_colors(pid), self.rng)
            self.fx("restyle", pid=pid)
        return True

    def set_online(self, pid, on, now):
        p = self.players.get(pid)
        if not p or p.online == on:
            return False
        p.online, p.seen = on, now
        return True

    def remove(self, pid):
        p = self.players.pop(pid, None)
        if not p:
            return False
        self.by_token.pop(p.token, None)
        if self.game and pid in self.game.pids:
            self.game.on_leave(pid)
        self.fx("leave", name=p.name)
        return True

    def reset_scores(self):
        for p in self.players.values():
            p.total = 0
            p.wins = 0
        self.rounds_played = 0
        self.last = None

    # ----------------------------------------------------------------- games --
    def catalog(self):
        n = len([p for p in self.players.values() if p.online])
        out = []
        for g in GAMES.values():
            out.append({"id": g.id, "name": g.name, "tagline": g.tagline, "color": g.color,
                        "min": g.min_players, "ok": n >= g.min_players, "how": g.how})
        return out

    def start(self, game_id, now, options=None):
        cls = GAMES.get(game_id)
        if not cls:
            return "No such game."
        pids = [p.pid for p in self.players.values() if p.online]
        if len(pids) < cls.min_players:
            return f"{cls.name} needs at least {cls.min_players} players."
        self.game = cls(self, pids[:cls.max_players], now, self.rng, options)
        self.phase = "game"
        self.fx("start", game=game_id)
        return None

    def finish(self, now):
        g = self.game
        if not g:
            return
        ranked = sorted(g.pids, key=lambda p: -g.scores.get(p, 0))
        for pid, pts in g.scores.items():
            if pid in self.players:
                self.players[pid].total += pts
        top = g.scores.get(ranked[0], 0) if ranked else 0
        winners = [p for p in ranked if g.scores.get(p, 0) == top and top > 0]
        for w in winners:
            if w in self.players:
                self.players[w].wins += 1
        self.last = {"game": g.info(), "scores": dict(g.scores),
                     "order": [p for p in ranked if p in self.players], "winners": winners,
                     "extra": g.extra()}
        self.rounds_played += 1
        self.phase = "podium"
        self.game = None
        self.fx("podium", winners=winners)
        if self.on_game_over:
            self.on_game_over(self.last, {p: self.players[p].name for p in ranked if p in self.players})

    def to_lobby(self):
        if self.phase == "game":
            self.game = None
        self.phase = "lobby"
        return True

    # ------------------------------------------------------------------ input --
    def input(self, pid, data, now):
        """Everything a phone sends goes through here. Returns True when the views changed."""
        if pid not in self.players or not isinstance(data, dict):
            return False
        p = self.players[pid]
        p.seen = now
        act = data.get("act")
        if act == "profile":
            return self.update(pid, data.get("name"), data.get("avatar"))
        if act == "emote" and isinstance(data.get("e"), str):
            self.fx("emote", pid=pid, e=data["e"][:4])
            return True
        is_vip = self.vip() == pid
        if act == "start" and is_vip and self.phase in ("lobby", "podium"):
            return self.start(str(data.get("game")), now) is None
        if act == "lobby" and is_vip and self.phase == "podium":
            return self.to_lobby()
        if act == "next" and is_vip and self.phase == "game" and self.game and self.game.phase == "intro":
            return self.game.skip(now)
        if self.phase == "game" and self.game and pid in self.game.pids:
            return bool(self.game.on_input(pid, data, now))
        return False

    def board_cmd(self, data, now):
        """Commands from the big screen (this PC only). Returns (changed, error)."""
        op = data.get("op")
        if op == "start":
            err = self.start(str(data.get("game")), now, data.get("options"))
            return err is None, err
        if op == "skip" and self.game:
            return self.game.skip(now), None
        if op == "end" and self.game:
            self.finish(now)
            return True, None
        if op == "lobby":
            return self.to_lobby(), None
        if op == "kick":
            return self.remove(str(data.get("pid"))), None
        if op == "reset":
            self.reset_scores()
            return True, None
        if op == "newparty":
            for pid in list(self.players):
                self.remove(pid)
            self.game = None
            self.phase = "lobby"
            self.reset_scores()
            self.code = self.new_code()
            return True, None
        if op == "newcode":
            self.code = self.new_code()
            return True, None
        return False, "Unknown command."

    def tick(self, now):
        if self.phase == "game" and self.game:
            changed = self.game.tick(now)
            if self.game.done:
                self.finish(now)
                return True
            return changed
        return False

    # ------------------------------------------------------------------ views --
    def _common(self, now):
        g = self.game
        totals = {p.pid: p.total + (g.scores.get(p.pid, 0) if g else 0) for p in self.players.values()}
        return {"code": self.code, "phase": self.phase, "now": now, "vip": self.vip(),
                "players": [dict(p.public(), total=totals[p.pid]) for p in self.players.values()],
                "fx": list(self._fx), "last": self.last, "rounds": self.rounds_played}

    def view_board(self, now):
        v = self._common(now)
        v["catalog"] = self.catalog()
        if self.game:
            v["game"] = dict(self.game.info(), phase=self.game.phase, scores=self.game.scores,
                             view=self.game.board(now), pids=self.game.pids)
            if self.game.phase == "intro":
                v["game"]["timer"] = self.game.timer(now, 6.0)
        return v

    def view_pad(self, pid, now):
        p = self.players.get(pid)
        if not p:
            return {"gone": True, "code": self.code}
        v = self._common(now)
        v["me"] = dict(p.public(), total=next(x["total"] for x in v["players"] if x["pid"] == pid))
        v["is_vip"] = self.vip() == pid
        if self.phase in ("lobby", "podium"):
            v["catalog"] = self.catalog()
        if self.game:
            g = self.game
            v["game"] = dict(g.info(), phase=g.phase)
            if pid in g.pids:
                v["game"]["score"] = g.scores.get(pid, 0)
                v["game"]["view"] = g.pad(pid, now) if g.phase != "intro" else {"kind": "intro"}
            else:
                v["game"]["view"] = {"kind": "spectate"}
        return v
