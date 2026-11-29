"""QT Party game engine.

Pure game logic: no sockets, no files, no clock of its own. Every call takes `now`
(seconds, float) so the same engine can run behind the stdlib web server in
party/app.py today, or inside a different shell later (a desktop build, a Steam
build) without changes. Views are plain dicts that the screens render.
"""
from .room import Room, MAX_PLAYERS  # noqa: F401
from .games import GAMES  # noqa: F401
