# Daily chess

A phone page for going over the day's chess mistakes, at <https://hoangtv1899.github.io/daily-chess/>.

- **Home** shows the newest day's games. "Solve today's mistakes" asks for the better move before it explains
  anything, and "Go over the day" then goes through each mistake with its labels and CLAMP (Checks, Loose pieces,
  Alignments, Mobility, Passed pawns). Older days, and every opening, are in the menu at the top of that review. Below the
  games is your biggest leak, the type of tactic you got wrong more often than your opponents did in your last 30 games.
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

  A timer counts up during each problem and stops with the answer. It rests while you look at another tab or leave the
  app. After the answer, every drill also shows how tricky the position was, as a puzzle rating. It says how hard it is to
  find a good move there. Your first try at each new mistake gives you a rating of your own, and a radar below the drills
  shows it for each type of tactic.

- **Stats** shows both sites together, or only Chess.com or Lichess, with your rating on each. It opens with a radar of
  five areas. The solid shape is your last 30 games, the dashed one the 30 before, and the ring is your opponents.
  "By week" compares one week with the week before instead. Each area has a card with the numbers behind it, next to
  Rating and Settings. The Tactics card has a second radar with the types of your mistakes. Its fields change with your
  games, and a switch shows all of them, your improvement areas or your strengths. A tap on a row trains your own mistakes
  of that type.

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

Lost focus is left to you. When there was a tactic, its type comes first and takes the place of "Missed their reply" and
"Missed my tactic".

### Ratings

On Lichess a puzzle starts at 1500. Your first try at it is a rated game between you and the puzzle, so both ratings move,
and after thousands of players the puzzle's rating is settled. Here only one person tries each position, so its rating has
to be a guess made beforehand.

Stockfish decides which moves are good. Then Maia-3 says how likely a player rated 1400 is to play one of them. Maia-3 is a
small neural network that learned from Lichess blitz games which moves people of any rating from 600 to 2600 choose. The less
likely a good move is, the higher the rating. A quiet move and a longer solution make it higher too, and a check makes it
lower. The formula was fitted on 6,000 Lichess puzzles. On 6,000 others it was 217 points off on average, where always
guessing the average puzzle would be 313 points off.

Other ways were tried on the same puzzles.

| Instead | Result |
|---|---|
| only Stockfish | 242 to 248 points off on 2,000 of them, and clearly worse at telling which positions went wrong in real games |
| Maia 1500, an older network | 239 points off, and a bit worse in real games |
| players of six levels from 600 to 2600 try each puzzle 100 times, rated from the results as on Lichess | 246 points off |
| the same with the nine older networks from 1100 to 1900 | 264 points off |
| the formula with several levels together | 214 to 220 points off, so no real gain |

More tries don't help because Maia picks a move at first sight and never calculates. Its strongest level solves less than half
of the puzzles, so strong and weak levels are too much alike.

Fine positions, where many moves are good, use the same formula and mostly get a lower rating.

Your own rating works as on Lichess. It starts at 1500 and uses the same system, Glicko-2, except that its volatility never
changes. Your first try at a position is a game against it, and you win by finding every move without a miss. Time does not
count, and neither do later tries or positions you have already seen the answer to. A question mark stays behind the number
until it is certain enough, which is a deviation below 110. A position keeps its rating, because nobody else plays it.

The radar on the Train tab starts every type at your own rating and moves it with your first tries at that type. The ring is
your own rating, so outside it you do better than usual. It has the nine types you tried most. The radar in Stats is about
your games and does not use these ratings. Counting an easy miss more than a tricky one there left the order of the types
almost the same.

### Types of tactics

Every move that costs 10 points or more, yours or your opponent's, gets a type. You allowed the tactic when their reply wins
something, and you missed it when your better move would have. If both are true, the bigger one counts.

| Type | What happens |
|---|---|
| Discovered attacks | a piece moves away and opens a line for the one behind it |
| Forks | one move makes two threats |
| Hanging pieces | a piece can be taken for less than it is worth |
| King attacks | mate, or checks that win something |
| Loose pawns | a pawn can be taken, or anything else that wins about one point |
| Passed pawns | a pawn becomes a queen or gets close to it |
| Pins | two pieces stand on one line, and the front one can't move |
| Removing the defender | the piece that protects another one is taken or lured away |
| Skewers | two pieces stand on one line, and when the front one moves, the other is lost |
| Trapped pieces | a piece is attacked and has no way out |
| Strategy | nothing is won at once, but the position gets worse |

The phase of the game is a field too, so one mistake can count in two of them. The opening is the first 10 moves, and an
endgame has at most 6 pieces left besides kings and pawns. A longer line that wins something without one of these patterns
has no field. "All numbers" says how many of those there were.

As on Lichess, the tactic radar takes its fields from your games. "All" has the nine that came up most. "Improvement areas"
are those you got wrong more often than your opponents did, and "Strengths" those you got wrong less often, up to eight
each. A field needs at least 3 mistakes, yours and theirs together. When you were better or worse in fewer than three
fields, the ones where you are level join them.

The ring means you made as many of these mistakes as your opponents. The distance from it shows how clear the difference is.
It is the difference divided by the square root of all mistakes in that field plus 10, so 6 against 2 counts for more than
56 against 52. Your biggest leak on Home is the first tactic among the improvement areas of your last 30 games.

The rules are in `tactics.py`. On 1,500 Lichess puzzles that were not used to make them, they found all hanging pieces, 94%
of the trapped pieces, 88% of the forks, 86% of the passed pawns, 81% of the discovered attacks and 80% of the skewers. Pins
and removed defenders are harder to name. The rules found about a third of those and gave the others another type or none.

| File | What it does |
|---|---|
| `settings.json` | usernames, first day, time zone and number of mistakes per game |
| `download.py` | finds new games, and tries again when a download ends too early |
| `analyse.py` | finds and explains the mistakes |
| `tactics.py` | names the tactic behind a mistake |
| `maia.py`, `maia3.npz` | how tricky a position is, and the network it uses |
| `openings.tsv` | opening names, from the Lichess opening list (CC0) |
| `ready.json` | results worked out beforehand, so that a new version of the page does not mean a long wait |
| `docs/` | the page itself |

## Credits

Chess pieces by Colin M.L. Burnett, CC BY-SA 3.0. Opening names from the Lichess opening list (lichess-org/chess-openings, CC0). Analysis by Stockfish, with python-chess.

`maia3.npz` is the Maia-3 network with 5 million parameters from [CSSLab/maia3](https://github.com/CSSLab/maia3), changed only in
how it is stored and without the parts that are not about the move. `maia.py` runs it the way their code does. Both are under the
AGPL-3.0, see `LICENSE-maia.txt`. The Lichess puzzles used for the formula are CC0.
