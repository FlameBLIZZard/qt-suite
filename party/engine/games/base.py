"""Base class every mini-game builds on.

A game is a small state machine. The room calls:
  on_input(pid, data, now) -> bool   a phone sent something (True = state changed)
  tick(now) -> bool                  ~10 times a second, for timers
  board(now) -> dict                 what the big screen shows
  pad(pid, now) -> dict              what one phone shows
  on_leave(pid)                      a player left for good
The game sets self.done = True when it is over; self.scores holds its points.
"""


class Game:
    id = "base"
    name = "Game"
    tagline = ""
    how = []          # short how-to-play lines, shown on the TV while the game warms up
    min_players = 2
    max_players = 8
    color = "#ffffff"

    def __init__(self, room, pids, now, rng, options=None):
        self.room = room
        self.pids = list(pids)          # players in this game (join order)
        self.rng = rng
        self.options = options or {}
        self.scores = {p: 0 for p in self.pids}
        self.done = False
        self.phase = "intro"
        self.phase_end = now + 6.0      # intro card; tap-through from the TV skips it
        self.started = now

    # --- helpers -------------------------------------------------------------
    def name(self, pid):
        p = self.room.players.get(pid)
        return p.name if p else "?"

    def online(self):
        return [p for p in self.pids if p in self.room.players and self.room.players[p].online]

    def award(self, pid, pts, why=""):
        if pid in self.scores and pts:
            self.scores[pid] += int(pts)
            self.room.fx("points", pid=pid, pts=int(pts), why=why)

    def set_phase(self, phase, now, secs):
        self.phase = phase
        self.phase_end = now + secs if secs else None

    def left(self, now):
        return max(0.0, self.phase_end - now) if self.phase_end else None

    def timer(self, now, total):
        """Timer block both screens draw as a shrinking bar."""
        if not self.phase_end:
            return None
        return {"end": self.phase_end, "total": total, "left": round(self.left(now), 2)}

    # --- overridable ---------------------------------------------------------
    def begin(self, now):
        """Called when the intro card ends."""

    def skip(self, now):
        """TV pressed Next: jump to the end of the current timed phase."""
        if self.phase_end:
            self.phase_end = now
            return True
        return False

    def on_input(self, pid, data, now):
        return False

    def tick(self, now):
        if self.phase == "intro" and self.phase_end and now >= self.phase_end:
            self.begin(now)
            return True
        return False

    def board(self, now):
        return {}

    def pad(self, pid, now):
        return {}

    def on_leave(self, pid):
        pass

    def extra(self):
        """Anything the server may want to keep after the game (records)."""
        return {}

    def info(self):
        return {"id": self.id, "name": self.name, "tagline": self.tagline, "how": self.how, "color": self.color}
