# fbpro98-standings

Library that ranks a Front Page Sports Football Pro '98 league's teams from its `.lge` files and the caller's team touchdown records: division, conference and league standings, by the game's, the scheduler's or the NFL's tie-breakers. The rules are third-party, restated in [docs/specs/](../specs/README.md); this doc says how athc applies them: [How it works](#how-it-works).

## Features

- Division, conference and league (final) standings, best first; next season's draft order is the league list read from the bottom
- Three tie-break methods: `game` (the manual's), `scheduler` (generate-schedule's), `nfl` (the NFL's)
- Net touchdowns, from the caller's records, last before the coin toss in the game's and the NFL's lists
- One season, or last season's results for this season's divisions and teams, with team moves for teams whose name changed
- A repeatable coin toss with a seed

## Setup

```bash
uv sync
```

## Usage

```python
from athc.fbpro98_lge import read_lge
from athc.fbpro98_standings import Standings, TeamTouchdownRecord

current = read_lge("PNFL", league_dir)
# One record per team, by its number in the file; counted by the caller.
records = [TeamTouchdownRecord(team_id=1, touchdowns_scored=47, touchdowns_allowed=28)]
standings = Standings(current, method="game", touchdowns=records)
for conference in current.conferences:
    standings.conference(conference)           # its teams, best first
    for division in conference.divisions:
        standings.division(division)           # its teams, best first
standings.league()                             # every team, final order

previous = read_lge("PNFL", previous_dir)
standings = Standings(
    current, previous, {"Baltimore": "Los Angeles"}, method="scheduler", seed=1
)
```

## API

- `Standings(current, previous=None, team_moves=None, *, method, seed=None, touchdowns=())`: standings by one method. With `previous`, last season's results for the current file's divisions and teams; `team_moves` maps a renamed team's previous name to its current one; `seed` repeats the coin toss; `touchdowns` holds one `TeamTouchdownRecord` per team of the season ranked (the previous file's when `previous` is given), and a team without a record has 0.
- `Standings.division(division)`, `Standings.conference(conference)`, `Standings.league()`: the current file's teams, best first.
- `TeamTouchdownRecord(team_id, touchdowns_scored, touchdowns_allowed)`: a team's regular-season touchdowns, `team_id` its number in the ranked file (1 to N in file order); `net_touchdowns` is scored less allowed.
- `Method`: `"game"`, `"scheduler"` or `"nfl"`.
- `StandingsError`: the two files, the team moves and the touchdown records do not fit together: a record for a team the ranked file does not have, or a team repeated.

## How it works

Tie-breaking is a game rule, not part of the file format, so it lives here. The rules: the manual's ([fbpro98-tie-breaking.md](../specs/fbpro98-tie-breaking.md)), the NFL's ([nfl-tie-breaking.md](../specs/nfl-tie-breaking.md)) and generate-schedule's own order ([scheduler.md](scheduler.md#how-it-works)), side by side in [standings-tie-breakers.md](../research/standings-tie-breakers.md).

- Ranks from the games in the file (regular season for W-L-T records, playoffs for the playoff round), never from the W-L-T records the file stores. Exact arithmetic (`Fraction`).
- One engine for every method. For division, conference and league standings, a method gives the sort steps, which order every team, and the tie-breakers for the teams still level; how a level group is ordered: [Level groups](#level-groups).
- Teams level after every tie-breaker: coin toss. The coin is tossed once per `Standings` (one random order of every team, drawn from the seed) and every answer is kept, so a seed repeats the result and the same question gets the same answer.
- Net touchdowns, last before the coin toss in the game's and the NFL's lists, come from the caller's records, since the `.lge` has no touchdowns; with no records every team is level and the step changes nothing. The scheduler's lists have no such step.
- With the previous season's file: ranks last season as played, under its own divisions, and answers with the current file's teams. Teams match by name plus the team moves; a repeated name, a move naming an unknown team or a name another team keeps, or a team with no match is a `StandingsError` when `Standings` is built.

### Module layout

```
src/athc/fbpro98_standings/
├── __init__.py    # public API: Standings, Method, StandingsError, TeamTouchdownRecord
├── standings.py   # Standings; _Ranker, the one ranking engine
├── methods.py     # each method's steps for division, conference and league standings, as data
├── steps.py       # one function per tie-break step
├── moves.py       # match the previous season's teams to the current season's
├── season.py      # one LgeFile as numbered teams, results, playoff rounds and net touchdowns
├── touchdowns.py  # TeamTouchdownRecord; the records checked against the ranked file
└── errors.py      # StandingsError
```

### Steps

Each step's value, as coded. Every W-L-T, points and touchdowns value counts regular-season games only; the playoff round and the champion come from the playoff games. W-L-T % is (wins + ties / 2) / games: a tie counts as half a win, and a team with no game in the set has 0, so teams with no game are level.

| Step | Value |
| :--- | :--- |
| W-L-T % | W-L-T % in every game |
| Head-to-head | W-L-T % in the games among the level teams, however many were played |
| Head-to-head sweep | Two teams: head-to-head. Three or more: a team that played every other level team and won every one of those games is placed first, or lost every one is placed last; the first such team in file order is placed in that pass, another on the restart; no such team, the step is skipped |
| Division W-L-T % | W-L-T % in games against the team's own division |
| Conference W-L-T % | W-L-T % in games against the team's own conference |
| Common games | W-L-T % in games against the common opponents, the opponents every level team played, every game counted. With a minimum (the NFL's wild-card and interconference lists: four), skipped when any level team played fewer common games than that; without one (the NFL's division list) never skipped, and no common opponent leaves every team at 0 |
| Strength of victory | Combined W-L-T % of the beaten opponents' records: every game of every opponent beaten, once per win over it, so an opponent beaten twice counts twice; no win, 0 |
| Strength of schedule | Combined W-L-T % of the opponents' records, every game of every opponent, tougher ranks higher: each opponent once however often met (the game), or once per game against it (the scheduler, the NFL) |
| Combined ranking | The team's rank in points scored, high to low, plus its rank in points allowed, low to high, among its conference's teams or among every team; the lower total ranks higher. A rank is the number of teams in the pool strictly ahead, so equal values share a rank |
| Net points | Points scored minus points allowed, in all games, in division games, in conference games or in common games (the common opponents as above) |
| Net touchdowns | Touchdowns scored minus touchdowns allowed in all games, from the caller's records; a team without a record has 0 |
| Division finish | Level teams all of one division keep their order in that division's standings by the same method; teams of different divisions, skipped |
| Playoff round | The round a team went out in, counted from 1; the champion one more than the last round; no playoff game 0, below every playoff team. A team's value comes from its last playoff game, so a bye costs nothing: a team that sat out round 1 and lost in round 2 is level with the other round-2 losers |
| Champion, runner-up | The last round's winner 2, its loser 1, every other team 0 |
| Division winners | The first team of each division's standings by the same method |

### Methods

Each list: the sort steps order every team; after the semicolon come the tie-breakers for the teams still level; the coin toss is always last. The game's and the NFL's lists follow their spec files; the scheduler's are generate-schedule's.

#### game ([fbpro98-tie-breaking.md](../specs/fbpro98-tie-breaking.md))

| Standings | Steps |
| :--- | :--- |
| Division | W-L-T %; head-to-head, division W-L-T %, conference W-L-T %, net points in division games, net points in all games, strength of schedule (each opponent once), net touchdowns |
| Conference | Division winners first, then the rest, each part by the division list |
| League | Champion, runner-up, W-L-T %, strength of schedule (each opponent once): the manual's page-136 draft order, best to worst, which next season's draft reads from the bottom; no tie-breaker before the coin toss |

#### scheduler (the PNFL's own process, [standings-tie-breakers.md](../research/standings-tie-breakers.md#overall-standings), as generate-schedule implements it)

| Standings | Steps |
| :--- | :--- |
| Division | W-L-T %; the game's division tie-breakers without net touchdowns |
| Conference | The conference's teams in league order |
| League | Playoff round, W-L-T %, strength of schedule (every game); division finish, net points in all games |

#### nfl ([nfl-tie-breaking.md](../specs/nfl-tie-breaking.md))

| Standings | Steps |
| :--- | :--- |
| Division | W-L-T %; head-to-head, division W-L-T %, common games, conference W-L-T %, strength of victory, strength of schedule (every game), combined conference ranking, combined league ranking, net points in common games, net points in all games, net touchdowns: the division list, one list for two clubs and for three or more |
| Conference | Division winners first, then the rest, each part by W-L-T %; head-to-head sweep, conference W-L-T %, common games (at least four), strength of victory, strength of schedule (every game), combined conference ranking, combined league ranking, net points in conference games, net points in all games, net touchdowns: the wild-card list, routed by division ([Level groups](#level-groups)) |
| League | Playoff round, W-L-T %, strength of schedule (every game); head-to-head, common games (at least four), strength of victory, combined league ranking, net points in all games, net touchdowns: the NFL's selection-meeting groups and interconference list as a ranking, best to worst, which next season's draft reads from the bottom; routed by division and conference ([Level groups](#level-groups)) |

### Level groups

How the teams level on every sort step are ordered.

- The game and the scheduler regroup: the first tie-breaker that separates the group places its best teams above the rest, and the placed teams and the rest are each ranked again from the first tie-breaker.
- The NFL places one team at a time: the group's best team is found and placed, and the rest start again from the first tie-breaker. While the best is sought, a step that drops some teams sends the ones left back to the first tie-breaker, as the NFL's restart notes say.
- NFL wild-card routing (conference standings, and the conference list wherever it runs): level teams all of one division use the division list; otherwise only each division's best goes on, the first of that division's level teams by the division list, and the wild-card list runs on those; the routing is checked again after every step.
- NFL league standings: level teams all of one division use the division list; of one conference, the conference list with its routing; of both conferences, from the bottom, as the NFL's interconference rule finds the lowest-ranked team first: each division's lowest (the last of that division's level teams by the division list), of those each conference's lowest (the last by the conference list), and of those the one the league tie-breakers rank last goes last; a step that drops some teams sends the rest back to the first league tie-breaker. The teams left are resolved again, from the bottom while they still span both conferences.
- Division winners first: the game's and the NFL's conference standings put each division's first team ahead of every other team; each part is then ordered by the conference list.
- The coin toss ends every list: teams level after every tie-breaker take the coin's order, and from the bottom the coin's last goes last.

### Readings

Where a source is silent, athc chose:

- The manual never says what a tie is worth: athc counts it as half a win, as the NFL does.
- The manual does not say how a level group goes on once a step separates some of its teams: athc regroups, as above (the `fbpro98_lge` library reads it the same way).
- The manual gives no tie-breaker after strength of schedule in the league order: athc goes straight to the coin toss.
- The manual's list is one list for every tie and says only that division champions advance and wild cards are the best of the rest: athc seeds the division winners first in conference standings, as Sierra's source code and the game's playoff bracket do.
- The manual's "each division opponent counted once" in strength of schedule is read as every opponent counted once.
- The NFL's "lowest-ranked" team of a division or a conference is the last of its level teams ranked best first by that list.

### What this package does NOT do

- Read files; the caller passes `LgeFile` objects from `fbpro98_lge`.
- Count touchdowns, or import `fbpro98_stats`; the caller (`athc standings`) passes one `TeamTouchdownRecord` per team, counted from the league's `.dat`.
- Know a league's team moves; the caller passes them.
- Rank for `fbpro98_lge` or generate-schedule, which keep their own ranking for now (`fbpro98_lge/_standings.py`, `scheduler/league_files.py`).

### Testing

- `tests/unit/fbpro98_standings/`: each step on built leagues; every tie-break step of every list deciding a built league where the next step would have reversed it; each method on built leagues and the PNFL's real files (the season-end division standings of 2044, 2045, 2046 and 2048 as the game showed them and of 2043 by the manual's steps, each but 2043 with its season's touchdown records), the records' check at its limits, net touchdowns' place in every list, two seasons, every error. Matrix: [tests/unit/fbpro98_standings/README.md](../../tests/unit/fbpro98_standings/README.md).
