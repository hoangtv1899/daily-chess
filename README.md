# Daily chess

A phone page for going over the day's chess mistakes, at <https://hoangtv1899.github.io/daily-chess/>.

- **Home** shows the newest day's games. "Solve today's mistakes" asks for the better move before it explains
  anything, and "Go over the day" then goes through each mistake with its labels and CLAMP (Checks, Loose pieces,
  Alignments, Mobility, Passed pawns). Older days, and every opening, are in the menu at the top of that review.
- **Train** has six drills, all made from your own games. Each one trains something different, so each picks its own
  positions.

  | Drill | What it trains | Which positions |
  |---|---|---|
  | Retry mistakes | remembering the better move. It comes back after 4 hours, 1 day, 3 days, 1 week, 2 weeks, 1 month and 3 months | every mistake |
  | Opening fixes | knowing the right move early on | mistakes in the first 10 moves |
  | Safe or blunder? | looking at what they can do before you let go of the piece | moves that let them win something, and fine moves that often look risky too |
  | Any position | noticing your own chance when nobody tells you | chances you missed, and calm positions where several moves are good |
  | Think or move? | spending your clock where it matters | mistakes you made in under 10 seconds or after a long think, and long thinks where most moves were fine |
  | Spot the mistake | feeling the moment a game turns | up to four fine moves in a row, then the mistake. The game plays on, and you stop it |

  A mistake can be in two drills when they ask something different about it, but never in both Safe or blunder? and Spot
  the mistake. Mistakes from the newest day stay out of the quick drills until you have tried them.

- **Stats** shows both sites together, or only Chess.com or Lichess, with your rating on each. It opens with a radar of
  five areas. The solid shape is your last 30 games, the dashed one the 30 before, and the ring is your opponents.
  "By week" compares one week with the week before instead. Each area has a card with the numbers behind it, next to
  Rating and Settings.

## How it works

About every hour, GitHub looks for new games on Lichess and Chess.com, finds the mistakes with Stockfish and updates the
page. Reasons and training progress stay on the phone and are never uploaded. Opponents' names are not stored.

GitHub skips some of these checks when it is busy, so a game can take a few hours to show up. The "Run workflow" button on
the Actions tab checks at once, and so does the ↻ button on Home. That button needs a GitHub key once: a fine-grained
personal access token for daily-chess only, with Actions set to Read and write. The key stays in the phone's browser and
is never in the repo or in a backup.

A radar score is your share of two numbers, yours and your opponents', so 50 means level. A winning position is one
with an 85% win chance or more, and a lost one 15% or less.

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
| `ready.json` | results worked out beforehand, so that a new version of the page does not mean a long wait |
| `docs/` | the page itself |

## Credits

Chess pieces by Colin M.L. Burnett, CC BY-SA 3.0. Opening names from the Lichess opening list (lichess-org/chess-openings, CC0). Analysis by Stockfish, with python-chess.
