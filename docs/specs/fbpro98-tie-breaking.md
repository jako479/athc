# FbPro98 tie-breaking rules

The game's rules for the standings, the playoffs and the draft, from the Front Page Sports Football Pro '98 manual (printed pages 123, 129 and 136; in the PDF each is one page later), with what the game's source code ([sierra-source.md](../research/sierra-source.md#11-standings-playoffs-and-draft-order)) and the PNFL's files ([fbpro98-game-behavior.md](../research/fbpro98-game-behavior.md#tie-breakers)) add where the manual is silent. How athc applies these rules: [fbpro98_standings.md](../design/fbpro98_standings.md#how-it-works).

## Standings tie-breakers (page 129)

"In case of a tie in the standings, these tie-breaking procedures are used":

1. Head-to-head: best won-lost-tied percentage in games between the clubs.
2. Best won-lost-tied percentage in games played within the division.
3. Best won-lost-tied percentage in games played within the conference.
4. Best net points in division games.
5. Best net points in all games.
6. Strength of schedule: combined won-lost-tied percentage of all opponents faced; other teams in the division are counted once only.
7. Best net touchdowns in all games.
8. Coin toss.

The manual gives one list for every tie, in a division or for a wild card.

## Playoffs (pages 123 and 129)

From the manual:

- The team with the best won-lost-tied percentage in each division is the division champion and advances to the post-season tournament.
- In most league configurations, one or more wild card teams are selected in each conference on the basis of the won-lost-tied percentages of the remaining teams: the best teams left in the conference, whatever their division, so three teams of one division may qualify.
- Each of the five league sizes has its own divisions, conferences, season length and playoff schedule; in a league with two conferences, the conference champions meet in the Super Bowl.

Not in the manual:

- Seeding and home field, from the game's code: each conference's division champions are seeded first, then its wild cards, and the lower seed number hosts.
- The PNFL's bracket (18 teams, two conferences of two divisions, four playoff teams a conference), from its files: seed 1 hosts seed 4 and seed 2 hosts seed 3; the higher seed hosts the conference final; the Super Bowl host is the higher seed, or the team with the better record when the seeds are equal.
- A playoff game, or the Super Bowl, that ends tied goes to the visitor, from the game's code.
- Checked against the PNFL's 2043-2048 files: the page-129 list applied to the regular-season results gives the division champions, the wild cards and the seeds the game's bracket shows every season; the ties that mattered were settled by steps 1-3, and head-to-head counts however many games the tied teams played (in 2043 Chicago took the first seed over Washington on one win).

## Draft order (page 136)

From the manual:

- Teams draft in reverse order of their regular-season won-lost-tied record, worst to best.
- Two or more teams tied for a pick are ordered by the strength-of-schedule tie-breaker, step 6 above.
- Regardless of records, the league champion drafts last and the loser of the Super Bowl next to last.
- The commissioner may instead set the draft order by hand, or let the game set it at random (page 137, Draft Order Method and Examine Draft Order).

So the game's league order, best to worst, is the champion, the Super Bowl loser, then every other team by regular-season record with strength of schedule breaking ties; the draft reads it from the bottom. The game's code does the same.

## What the game's code does (Sierra source)

The game's own code ranks differently from the manual ([sierra-source.md](../research/sierra-source.md#11-standings-playoffs-and-draft-order), with the file and line of each rule).

- Win %: (4 x wins + ties) x 100 / games, so a tie is a quarter of a win, not half; 1 before any game (`TEAM.CPP:1063-1082`).
- During the regular season the standings screen sorts by win %, points for, fewer points against, then team name (`LEAGUE.CPP:6083-6089, 6161-6185`).
- From the playoffs on, teams are compared in pairs (`LEAGUE.CPP:6212-6282`):

| Step | Same division | Different divisions |
| ---: | :--- | :--- |
| 1 | Win % | Win % |
| 2 | Head-to-head net wins | Head-to-head net wins |
| 3 | Division net wins | Conference net wins |
| 4 | Conference net wins | Common opponents (always 0: `SCHEDULE.CPP:1211-1218`) |
| 5 | Common opponents (always 0) | Conference net points |
| 6 | Division net points (checks the division index, not the conference: `SCHEDULE.CPP:1287-1289`) | Net points in all games |
| 7 | Net points in all games | Team name, alphabetically |
| 8 | Team name, alphabetically | |

- No strength of schedule, no net touchdowns, no coin toss; a tie among three or more teams is a pairwise sort, not a group procedure (`LEAGUE.CPP:952-968`); net points wrap past 127 (signed bytes).
- Division winner: first in its division; wild cards: the next best from divisions already won (`SCHTEMP.CPP:537-587`).
- Seeds: conference 1's division winners, then conference 2's, then the wild cards; the lower seed number hosts (`SCHTEMP.CPP:411-417, 638-663`).
- A tied playoff game, or final, goes to the visitor (`SCHTEMP.CPP:493-497`; `LEAGUE.CPP:5000-5013`).
- Draft order: by record, the champion last, the runner-up second to last (`SCHEDULE.CPP:418-452`; `LEAGUE.CPP:4628-4636`); every round in the same order (`DRAFT.CPP:376-384`).

athc follows the manual's list, not this; the 2.0.0 TODO to fold the source findings into the specs and the code is open.

## What the manual does not say

- How a level group goes on once a step separates some of its teams.
- What breaks a draft-order tie that strength of schedule leaves.
- What a tie game is worth in the won-lost-tied percentage.
- How the playoff teams are seeded, who hosts, and how many wild cards each league size gets.
