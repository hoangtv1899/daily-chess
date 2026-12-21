# Daily chess

A phone page for going over the day's chess mistakes, at <https://hoangtv1899.github.io/daily-chess/>.

- **Train** opens first. It shows each mistake without the answer, and explains it after you find the
  better move. If that is the best move and only one good move follows, it asks for up to 2 more. Moves come
  back after 4 hours, 1 day, 3 days, 1 week, 2 weeks, 1 month and 3 months, in shuffled order.
- **Today** goes over the games of a day, with up to three key mistakes per game. For a tactic, a CLAMP strip
  (Checks, Loose pieces, Alignments, Mobility, Passed pawns) lights up the checks that would have caught it, with what
  was there. Tap a letter to see its question.
- Under each mistake you can tap what went wrong, for example missed their threat, calculated wrong or
  wrong plan. Swipe the row for more, and tap as many as fit.
- Stockfish picks from the same list for each mistake. Its picks are shown as labels, together with where the
  game stood (for example winning to equal), how long you thought and the time left. They also come first in your row.
- **Progress** starts with your biggest leak, the label that cost you the most points lately, and a habit to fix it.
  Then comes your clock. Clock habits checks your last 10 games against a pace of 8:30 after move 10, 6:30 after move 20
  and 5:00 after move 30, and counts thinks of 30 seconds or more. Below that, your clock section shows how far behind or ahead of your opponent's clock you are at each move, the time
  left on both clocks, and how often a move was a key mistake by clock gap and by think time. After that come the tactics you miss, wins that slipped away and each week's results and rating. Tap any
  row to train those moves.
- **Openings:** the day menu on the Today tab also lists your openings as White and as Black, grouped by line (for
  example French, Exchange), so you can step through the mistakes of one opening. Progress has a Your openings table
  with games, score and your average chance after move 10. A point is a win, worked out from your chances before and after each mistake.

## How it works

About every hour, GitHub looks for new games on
Lichess and Chess.com, finds the mistakes with Stockfish and updates the page. Reasons and training progress stay on the phone and are never
uploaded. Opponents' names are not stored.
GitHub skips some of these checks when it is busy, so a game can take a few hours to show up. The
"Run workflow" button on the Actions tab checks at once, and so does the ↻ button next to the day on the Today tab.
That button needs a GitHub key once: a fine-grained personal access token for daily-chess only, with Actions set to
Read and write. The key stays in the phone's browser and is never in the repo or in a backup.

A mistake counts when it drops the win chance by about 10 points or more in a game that is still
open. Mistakes that belong together count once. Two mistakes belong together when there are fewer
than 3 calm moves in a row between them, or when the same best move was missed both times.

Stockfish picks these labels.

| Label | When |
|---|---|
| Missed their threat | your move lets them win material or mate, and they could already do it before your move |
| Missed their reply | the same, but your move made it possible, after less than 15 seconds of thought |
| Calculated wrong | the same, after 15 seconds of thought or more |
| Missed my tactic | the better move wins material or mates within a few moves |
| Missed the only move | every other move also loses 10 points or more |
| Too greedy | you take something when the better move is not a capture, and they don't take back |
| Bad trade | an even trade makes your position worse |
| Too passive | you move a piece back when the better move takes or attacks something |
| Didn't know the opening | the mistake comes in the first 10 moves |
| Wrong plan | a slower mistake that none of the others explain |

Lost focus is left to you. Tactics are also sorted into patterns: double attack, pin, skewer, discovered attack,
hanging piece, promotion, back-rank mate and mating attack. The rest count as other tactics.

| File | What it does |
|---|---|
| `settings.json` | usernames, first day, time zone and number of mistakes per game |
| `download.py` | finds new games |
| `analyse.py` | finds and explains the mistakes |
| `openings.tsv` | opening names, from the Lichess opening list (CC0) |
| `docs/` | the page itself |

## Credits

Chess pieces by Colin M.L. Burnett, CC BY-SA 3.0. Opening names from the Lichess opening list (lichess-org/chess-openings, CC0). Analysis by Stockfish, with python-chess.
