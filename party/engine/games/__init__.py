"""Mini-game registry. Add a game: write a Game subclass and list it here."""
from .scrawl import Scrawl
from .fib import Fib
from .zap import Zap

GAMES = {g.id: g for g in (Scrawl, Fib, Zap)}
