# QT Party

Couch party games for QT Suite. The PC (or a TV plugged into it) is the big screen; phones are the controllers.

- Open **Party** in QT Suite (or `start.bat`). The big screen shows a QR code and a 4-letter room code.
- Phones scan the QR (same Wi-Fi), or open `http://<pc>:7866/j/CODE`. Away from home, the Tailscale address on the TV works too.
- The first player is the boss: they pick games from their phone. The PC can also click a game card.
- Solo, duo or up to 8 players. Rejoining from the same phone keeps your seat and score.

## Games (all original)
| Game | Players | What happens |
|---|---|---|
| Scrawl Brawl | 2+ | One player draws a secret word on their phone, it appears live on the TV; everyone else types guesses. |
| Fib Factory | 1+ | A weird true fact with a blank. Everyone writes a fake answer, then picks the truth. Solo = spot the truth among the house fibs. |
| Quick Zap | 1+ | Reflex rounds on your own phone (colours, ink-vs-word, shapes, dots, with decoys), then a 6-second mash-off. Reaction time is measured on the phone, so Wi-Fi lag doesn't count. |

## Code map
- `engine/` pure game logic, no network or files: `room.py` (players, lobby, avatars, scores, VIP), `games/*.py` (one class per game), `content.py` (words + facts). Every call takes `now`, so the engine can move to another shell later (desktop/Steam build) unchanged.
- `app.py` transport only: stdlib HTTP on 0.0.0.0:7866, Server-Sent Events push, 10 Hz tick, hall of fame in `%LOCALAPPDATA%\QT Party\hall.json`. Only 127.0.0.1 can run the show (`/api/tv`); phones act through their join token.
- `static/` `tv.*` + `tv-games.js` big screen, `pad.*` + `pad-games.js` phone, `common.js` avatars/stream/clock/sounds/ink replay, `party.css` shared. `qt.css`/`qt-bridge.js` are synced from Suite (`suite\sync-theme.py`).
- Add a game: subclass `engine/games/base.py`, register it in `engine/games/__init__.py`, add a renderer to `tv-games.js` and `pad-games.js`.

## Tests
- `tests/ui_test.cjs` runs everything end to end (a TV page plus N phone pages):
  `set PARTY_PORT=7867 & python app.py --no-window` then
  `node tests/ui_test.cjs 7867 <players> [shotsDir]` (playwright-core, installed Edge). Passes for 1, 2 and 3 players.
- `tests/phone_test.cjs <port> <shotsDir>`: the rooted test phone (joined in Chrome first) plays Quick Zap and Scrawl Brawl against a headless bot, with adb screenshots.

Env: `PARTY_PORT`, `PARTY_DATA`.
