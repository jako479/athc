# fbpro98-standings

Library that ranks a Front Page Sports Football Pro '98 league's teams from its `.lge` files and the touchdown records of its `.dat`: division and conference standings by the game's tie-breakers, the league's 1-to-N rankings, and the playoff field of one way the games left could go. The game's rules are third-party, restated in [docs/specs/](../specs/README.md); this doc says how athc applies them: [How it works](#how-it-works).

## Features

- Division and conference standings, best first, by the manual's tie-breakers (page 129)
- Any teams by record alone (no division winners first), and the tie-breaker that placed each seed
- Every team's record as the standings stood after any week
- Rankings: every team, 1 to N, in the league's order; or each place shown only once nothing left to play can change it
- Net touchdowns from the `.dat`, the last tie-breaker before the coin toss
- One season, or last season's results for this season's divisions and teams, with team moves for teams whose name changed
- A repeatable coin toss with a seed
- The playoff field of one way the games left could go: each team's share of a berth, its division and a first-round bye

## Setup

```bash
uv sync
```

## Usage

```python
from athc.fbpro98_lge import read_lge
from athc.fbpro98_standings import (
    PlayoffRace,
    Standings,
    bracket_of,
    touchdown_records,
    weekly_standings,
)
from athc.fbpro98_stats import read_stats

current = read_lge("PNFL", league_dir)
records = touchdown_records(read_stats("PNFL", league_dir))
standings = Standings(current, touchdowns=records)
for conference in current.conferences:
    standings.conference(conference)           # its teams, best first
    for division in conference.divisions:
        standings.division(division)           # its teams, best first
    standings.seed_reasons(conference)         # TieBreak per seed placed by a tie-breaker, by id(team)
standings.by_record(current.teams)             # every team by record, no division winners first
standings.rankings()                           # every team, 1 to N, as played so far
standings.known_rankings()                     # 1 to N; None while a place is not known
weekly_standings(current, 14)                  # every team's Record after week 14, by id(team)

previous = read_lge("PNFL", previous_dir)
standings = Standings(current, previous, {"Baltimore": "Los Angeles"}, seed=1)

bracket = bracket_of(current)                  # Bracket(places, byes), or NoBracket(reason)
race = PlayoffRace(current, bracket, touchdowns=records, seed=0)
race.chances([game.home for game in race.games])  # every team's Chances, by id(team)
```

## API

- `Standings(current, previous=None, team_moves=None, *, seed=None, touchdowns=())`: the standings. With `previous`, last season's results for the current file's divisions and teams; `team_moves` maps a renamed team's previous name to its current one; `seed` repeats the coin toss; `touchdowns` holds one `TeamTouchdownRecord` per team of the season ranked (the previous file's when `previous` is given), and a team without a record has 0.
- `Standings.division(division)`, `Standings.conference(conference)`: the current file's teams, best first.
- `Standings.by_record(teams)`: the teams, best first, by the division list alone: W-L-T %, then the tie-breakers, no division winners first.
- `Standings.seed_reasons(conference)`: each team's `TieBreak(step, over)`, keyed by `id(team)`: the first tie-breaker that placed it above teams level with it on W-L-T %, while ordering the conference's seeds, as ESPN's REASON shows; else, for a division winner, while ordering its division; `over` lists those teams in standings order. None for a team no tie-breaker placed, and none at all before any game is played. `step` is a `StepName`: `head_to_head`, `division_percentage`, `conference_percentage`, `division_net_points`, `net_points`, `strength_of_schedule`, `net_touchdowns` or `coin_toss`.
- `Standings.rankings()`: every team, 1 to N, as played so far.
- `Standings.known_rankings()`: one entry per place, 1 to N: a team, or `None` while that place is not known.
- `touchdown_records(stats)`: one `TeamTouchdownRecord` per team, counted from a `StatsFile`'s two season blocks: scored from the team's own, allowed from its opponents'.
- `TeamTouchdownRecord(team_id, touchdowns_scored, touchdowns_allowed)`: a team's regular-season touchdowns, `team_id` its number in the ranked file (1 to N in file order); `net_touchdowns` is scored less allowed.
- `bracket_of(lge)`: `Bracket(places, byes)` per conference, from the file's playoff games; `NoBracket(reason)` when there are none, the field or the byes do not split evenly between the conferences, or a conference has more divisions than places.
- `PlayoffRace(lge, bracket, *, touchdowns=(), seed=None)`: the regular-season games not played yet (`games`, by week, then file order; `weeks`, each game's week). `chances(winners, conference=None)`: one winner per game; every team's `Chances(berth, division, bye)`, keyed by `id(team)`, or only `conference`'s. `named_field`: the playoff teams the file's playoff games name, by `id(team)`, once they name every one; else `None`. `seeding(winners, rng)`: one drawn order of the same imagined season, a `Seeding(conference, order, division_winners)` per conference in file order: `order` every team of the conference, best first; `division_winners` one per division with teams.
- `weekly_standings(lge, week)`: every team's regular-season `Record` of `fbpro98_lge` as the standings stood after `week`, keyed by `id(team)`; `None` while a game up to that week is not played yet. Week 0 is before the first game, and a week past the regular season is the whole of it.
- `playoff_rounds(lge)`: each playoff round's played and unplayed games, in file order.
- `wlt_percentage(wins, ties, games)`: the W-L-T % of a record, exact (`Fraction`); 0 with no game. The one place that says what a tie is worth (`TIE_VALUE` in `steps.py`); the steps and the standings tool both use it.
- `StandingsError`: the two files, the team moves and the touchdown records do not fit together: a record for a team the ranked file does not have, or a team repeated.

## How it works

Tie-breaking is a game rule, not part of the file format, so it lives here. The game's rules: the manual's ([fbpro98-tie-breaking.md](../specs/fbpro98-tie-breaking.md)); the rankings are the league's own order; other leagues' rules for comparison: [standings-tie-breakers.md](../research/standings-tie-breakers.md).

- Ranks from the games in the file (regular season for W-L-T records, playoffs for the round reached), never from the W-L-T records the file stores. Exact arithmetic (`Fraction`).
- One engine: each list gives the sort steps, which order every team, and the tie-breakers for the teams still level. The first tie-breaker that separates a level group places its best teams; they and the rest are each ranked again from the first tie-breaker.
- Teams level after every tie-breaker: coin toss. The coin is tossed once per `Standings` (one random order of every team, drawn from the seed) and every answer is kept, so a seed repeats the result and the same question gets the same answer.
- Tie-break reasons: the engine can note each decision it makes (the tie-breaker, the teams it placed, the teams below them); the coin places each team over the ones it tosses later. `seed_reasons` replays the conference's two parts, then each winner's division, and keeps each team's first decision.
- Net touchdowns come from the `.dat`, since the `.lge` has no touchdowns; with no records every team is level and the step changes nothing.
- An imagined season (`PlayoffRace`): the games left are added as open results, the winner known, the margin not. A points step (net points in division games while a level team has a division game left; net points and net touchdowns while it has any game left) is open, and so is the coin toss: the level teams form one tier, in any order. The flat answers list a tier in the coin's order; a played season has one team per tier.
- The playoff field: per conference, the first `places` of its standings, division winners first; seed N is place N; the first `byes` seeds sit out round 1. Each team of a division's first tier wins it equally often; given the winners, each order the tiers allow counts once, so a share is exact. `seeding` draws one of those orders instead: each division's winner from its first tier, then each tier shuffled, so a drawn order is as likely as `chances` counts it.
- With the previous season's file: ranks last season as played, under its own divisions, and answers with the current file's teams. Teams match by name plus the team moves; a repeated name, a move naming an unknown team or a name another team keeps, or a team with no match is a `StandingsError` when `Standings` is built.

### Module layout

```
src/athc/fbpro98_standings/
├── __init__.py    # public API: Standings, StandingsError, TeamTouchdownRecord, touchdown_records,
│                  #   TieBreak, StepName, Bracket, NoBracket, Chances, Seeding, PlayoffRace,
│                  #   bracket_of, playoff_rounds, weekly_standings, wlt_percentage
├── standings.py   # Standings, TieBreak
├── ranker.py      # Ranker, the one ranking engine, in tiers
├── known.py       # known_places(): each place nothing left to play can change
├── playoffs.py    # the bracket's places and byes; one imagined season's field and one drawn seeding
├── rules.py       # the division list and the rankings list, as data; the tie-breakers' names
├── steps.py       # one function per step; wlt_percentage and the tie's value
├── moves.py       # match the previous season's teams to the current season's
├── season.py      # one LgeFile as numbered teams, results, playoff facts and net touchdowns;
│                  #   imagined games as open results
├── weeks.py       # weekly_standings()
├── touchdowns.py  # TeamTouchdownRecord, touchdown_records(); the records checked against the ranked file
└── errors.py      # StandingsError
```

### Steps

Each step's value, as coded. Every W-L-T, points and touchdowns value counts regular-season games only; the playoff round comes from the playoff games. W-L-T % is (wins + ties / 4) / games (`wlt_percentage`): a tie counts as a quarter of a win, as in the game, and a team with no game in the set has 0.

| Step | Value |
| :--- | :--- |
| W-L-T % | W-L-T % in every game |
| Head-to-head | W-L-T % in the games among the level teams, however many were played |
| Division W-L-T % | W-L-T % in games against the team's own division |
| Conference W-L-T % | W-L-T % in games against the team's own conference |
| Net points | Points scored minus points allowed, in all games or in division games; open in an imagined season while a level team has such a game left |
| Strength of schedule | Combined W-L-T % of the opponents' records, tougher ranks higher: each opponent once however often met (division and conference standings), or once per game against it (rankings) |
| Net touchdowns | Touchdowns scored minus touchdowns allowed, from the `.dat`; a team without a record has 0; open in an imagined season while a level team has a game left |
| Division finish | Level teams all of one division keep their order in that division's standings; teams of different divisions, skipped |
| Playoff round | The latest round with a game, played or not, that names the team, counted from 1; the final's winner one more than the last round; a team no playoff game names 0. A bye costs nothing: a team that sat out round 1 and lost in round 2 is level with the other round-2 losers |

### Lists

Each list: the sort steps order every team; after the semicolon come the tie-breakers for the teams still level; the coin toss is always last.

| Standings | Steps |
| :--- | :--- |
| Division | W-L-T %; head-to-head, division W-L-T %, conference W-L-T %, net points in division games, net points in all games, strength of schedule (each opponent once), net touchdowns |
| Conference | Division winners first, then the rest, each part by the division list |
| By record | The division list over any teams, no division winners first |
| Rankings | Playoff round, W-L-T %, strength of schedule (every game); division finish, net points in all games |

### Known places

`known_rankings()` shows a place's team once nothing left to play can change it (`known.py`):

- With a regular-season game left, or a playoff team not named yet, no place is known: a team not named yet ranks below every playoff team.
- A team no playoff game names: once the regular season is over and every playoff team is named. The playoff field holds as many teams as the file's rounds make room for: each game two, less the previous round's winners.
- A team that lost a played game of a round: its round's games not played yet are tried every way, each won by one of its teams, and each way gives the round's losers, ordered by the rankings list. The team is known when its position among them is the same every way; the losers of rounds 1 to R take the last places of the field. A game of the round that does not name both its teams leaves the team not known.
- The final's winner: first, once the final is played.

An unplayed playoff game decides nothing by itself: its teams have reached its round, but neither has won it.

### Readings

Where a source is silent, athc chose:

- The manual never says what a tie is worth: athc counts it as a quarter of a win, as Sierra's source does.
- The manual does not say how a level group goes on once a step separates some of its teams: athc regroups, as above.
- The manual's list is one list for every tie and says only that division champions advance and wild cards are the best of the rest: athc puts the division winners first in conference standings.
- The manual's "each division opponent counted once" in strength of schedule is read as every opponent counted once.
- A team in a playoff game not played yet has reached that round, so the rankings put the playoff field above the rest as soon as the file names it.

### What this package does NOT do

- Read files; the caller passes `LgeFile` and `StatsFile` objects from `fbpro98_lge` and `fbpro98_stats`.
- Know a league's team moves; the caller passes them.
- Seed the playoffs beyond the byes (home field), or weigh the games left: the caller tries each result and weighs it.

### Testing

- `tests/unit/fbpro98_standings/`: each step and each list on built leagues; every division and conference tie-breaker deciding a built league where the next step would have reversed it; the PNFL's real files (the season-end division standings of 2044, 2045, 2046 and 2048 as the game showed them, and of 2043 by the manual's steps; the 2046 and 2047 rankings as the league published them; the 2047 known places after week 16, each playoff round and the final), the PCFL's final worked by hand, two seasons, the records after each week of 2047 and of 2049 under way, the touchdown records at their limits, every error; by record and the tie-break reasons (one team, several, a division winner, the coin, none); the open steps and tiers, the bracket's shapes and every reason it has none, and one imagined season's shares on built leagues and real files. Matrix: [tests/unit/fbpro98_standings/README.md](../../tests/unit/fbpro98_standings/README.md).
