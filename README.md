# Daily chess

A phone page for going over the day's chess mistakes, at <https://hoangtv1899.github.io/daily-chess/>.

- **Train** opens first. It shows each mistake without the answer, and explains it after you find the
  better move. If that is the best move and only one good move follows, it asks for up to 2 more. Moves come
  back after 4 hours, 1 day, 3 days, 1 week, 2 weeks, 1 month and 3 months, in shuffled order.
- **Today** goes over the games of a day, with up to three key mistakes per game.
- Each mistake is labelled by kind (missed tactic, allowed tactic or strategy), by where the game stood
  (for example winning to equal) and by the clock (quick move, long think or low on time).
- Under each mistake you can tap what went wrong, for example missed their threat, calculated wrong or
  wrong plan. Swipe the row for more, and tap as many as fit. The likely ones for that kind of mistake come first.
- **Progress** counts those labels and your answers, and what it cost each time.

## How it works

Every 6 hours (about midnight, 6 AM, noon and 6 PM Pacific time), GitHub looks for new games on
Lichess and Chess.com, finds the mistakes with Stockfish and updates the page. Reasons and training progress stay on the phone and are never
uploaded. Opponents' names are not stored.

A mistake counts when it drops the win chance by about 10 points or more in a game that is still
open. Mistakes that belong together count once. Two mistakes belong together when there are fewer
than 3 calm moves in a row between them, or when the same best move was missed both times.

| File | What it does |
|---|---|
| `settings.json` | usernames, first day, time zone and number of mistakes per game |
| `download.py` | finds new games |
| `analyse.py` | finds and explains the mistakes |
| `docs/` | the page itself |

## Credits

Chess pieces by Colin M.L. Burnett, CC BY-SA 3.0. Analysis by Stockfish, with python-chess.
