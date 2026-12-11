# Standings tie-breakers

The game's, the NFL's, the PNFL's and the scheduler's rules for ordering teams, side by side; how the standings library applies each: [fbpro98_standings.md](../design/fbpro98_standings.md#how-it-works).

## Sources

- **Manual**: the FbPro98 manual, pages 123, 129 and 136 ([fbpro98-tie-breaking.md](../specs/fbpro98-tie-breaking.md)).
- **Game regular season**, **Game end of season**: what Sierra's source code does ([fbpro98-tie-breaking.md](../specs/fbpro98-tie-breaking.md#what-the-games-code-does-sierra-source)): its standings sort before the playoffs start, and from then on, which also picks and seeds the playoff teams. Teams are compared two at a time; net wins are wins minus losses; a tie counts a quarter of a win. "Not checked" marks what has not been looked up.
- **NFL**: [NFL Tiebreaking Procedures](https://www.nfl.com/standings/tie-breaking-procedures): division, wild card, draft order ([nfl-tie-breaking.md](../specs/nfl-tie-breaking.md)).
- **PNFL**: the league's own ranking, stated by the league.
- **Scheduler**: the standings library's `scheduler` method, built to reproduce generate-schedule's ranking of the season just finished ([scheduler.md](../design/scheduler.md#the-standings)); generate-schedule's own code differs in one cell, overall tie-breaker 2, where it compares division place across divisions (a 1.0.0 TODO).

Every record and every step counts regular-season games only; the playoff round reached is the one playoff fact used. A tie game counts as half a win; the manual does not say, and athc reads it so for the game too ([readings](../design/fbpro98_standings.md#readings)). Each tie-breaker applies only to the teams still level after the earlier steps.

## Overall standings

Every team, 1 to 18, best to worst, by one ranking used all season: the playoff round reached first, which is level until a playoff game is played, so through the regular season it is the record and the tie-breakers, and within a conference the seeding. The manual has no such ranking; the Manual column is its standings rules applied to every team, and the two Game columns are the source's comparison applied the same way.

Order:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Not stated | Not in the sort | Not in the sort | Playoff round reached: Super Bowl winner, Super Bowl loser, conference final losers, divisional losers, wild-card losers, then the rest | Playoff round reached: Super Bowl winner, Super Bowl loser, conference final losers, wild-card losers, then the rest | Playoff round reached: Super Bowl winner, Super Bowl loser, conference final losers, wild-card losers, then the rest |
| 2 | W-L-T % | W-L-T % | W-L-T % | W-L-T % | W-L-T % | W-L-T % |

Tie-breakers:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Head-to-head | Points for | Head-to-head net wins | Strength of schedule | Strength of schedule | Strength of schedule |
| 2 | Division W-L-T % | Fewer points against | Same division: division net wins; different divisions: next step | Division, conference or interconference tie-breakers find the lowest-ranked club, which goes last, until the order is set; a coin toss ends each | Same division: the division tie-breakers; different divisions: next step | Same division: the division tie-breakers; different divisions: next step |
| 3 | Conference W-L-T % | Team name, alphabetical | Conference net wins | | Net points in all games | Net points in all games |
| 4 | Net points in division games | | Same division: net points in division games; different divisions: net points in conference games | | Coin toss | Coin toss |
| 5 | Net points in all games | | Net points in all games | | | |
| 6 | Strength of schedule (division opponents counted once) | | Team name, alphabetical | | | |
| 7 | Net touchdowns | | | | | |
| 8 | Coin toss | | | | | |

## Draft order

Who picks first. athc never lists a draft order; the league enters its own in the game.

Order:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Every team but the champion and the Super Bowl loser, by W-L-T %, worst first | Not checked | Not checked | Non-playoff clubs by W-L-T %, worst first; then wild-card losers, divisional losers and conference final losers, each group by W-L-T %, worst first | The final overall standings, read from the bottom | The final overall standings, read from the bottom |
| 2 | The Super Bowl loser, then the champion | | | The Super Bowl loser, then the winner | | |

Tie-breakers:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Strength of schedule (division opponents counted once), weaker first | Not checked | Not checked | Strength of schedule, weaker first | The overall standings' | The overall standings' |
| 2 | Not stated | | | Division, conference or interconference tie-breakers find the lowest-ranked club, which picks first, until the order is set; a coin toss ends each | | |

## Conference standings

Order:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Division winners first, then the rest | No winners-first step in the sort | The whole conference is sorted; each division's first team is its winner, seeded ahead of the wild cards | Division winners first, then the rest | Division winners first, then the rest | The overall order |
| 2 | W-L-T % within each group | W-L-T % | W-L-T % | W-L-T % within each group; a tie among teams of one division goes by the division list, and with three or more teams only each division's best goes on | W-L-T % within each group | |

Tie-breakers:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Head-to-head | Points for | Head-to-head net wins | Head-to-head (3+ clubs: only a clean sweep) | Head-to-head | None: the overall order leaves no tie |
| 2 | Division W-L-T % | Fewer points against | Same division: division net wins; different divisions: next step | Conference record | Division W-L-T % | |
| 3 | Conference W-L-T % | Team name, alphabetical | Conference net wins | Common games (at least four) | Conference W-L-T % | |
| 4 | Net points in division games | | Same division: net points in division games; different divisions: net points in conference games | Strength of victory | Net points in division games | |
| 5 | Net points in all games | | Net points in all games | Strength of schedule | Net points in all games | |
| 6 | Strength of schedule (division opponents counted once) | | Team name, alphabetical | Combined conference ranking, points scored and allowed | Strength of schedule (division opponents counted once) | |
| 7 | Net touchdowns | | | Combined league ranking, points scored and allowed | Net touchdowns | |
| 8 | Coin toss | | | Net points in conference games | Coin toss | |
| 9 | | | | Net points in all games | | |
| 10 | | | | Net touchdowns | | |
| 11 | | | | Coin toss | | |

## Divisional standings

Order:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | W-L-T % | W-L-T % | W-L-T % | W-L-T % | W-L-T % | W-L-T % |

Tie-breakers:

| Step | Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Head-to-head | Points for | Head-to-head net wins | Head-to-head | Head-to-head | Head-to-head |
| 2 | Division W-L-T % | Fewer points against | Division net wins | Division record | Division W-L-T % | Division W-L-T % |
| 3 | Conference W-L-T % | Team name, alphabetical | Conference net wins | Common games | Conference W-L-T % | Conference W-L-T % |
| 4 | Net points in division games | | Net points in division games (the other conference's division of the same number counts too) | Conference record | Net points in division games | Net points in division games |
| 5 | Net points in all games | | Net points in all games | Strength of victory | Net points in all games | Net points in all games |
| 6 | Strength of schedule (division opponents counted once) | | Team name, alphabetical | Strength of schedule | Strength of schedule (division opponents counted once) | Strength of schedule (division opponents counted once) |
| 7 | Net touchdowns | | | Combined conference ranking, points scored and allowed | Net touchdowns | Coin toss |
| 8 | Coin toss | | | Combined league ranking, points scored and allowed | Coin toss | |
| 9 | | | | Net points in common games | | |
| 10 | | | | Net points in all games | | |
| 11 | | | | Net touchdowns | | |
| 12 | | | | Coin toss | | |

During the season the game's standings screen sorts tied teams by points for; the list above applies once the regular season is complete ([the standings screen](fbpro98-game-behavior.md#the-standings-screen)).

When a tie-breaker splits a level group: the NFL advances one club and starts the rest over; the manual does not say, and for the game's, the PNFL's and the scheduler's lists athc ranks each part again from the first tie-breaker ([readings](../design/fbpro98_standings.md#readings)).

## Teams that moved to another division

How a division whose teams changed gets its order from the season just finished.

| Manual | Game regular season | Game end of season | NFL | PNFL | Scheduler |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Not covered | Not checked | Not checked | Not covered | The teams now in the division, ranked on the season just finished | The teams now in the division, ranked by the divisional steps on the season just finished; division and conference records come from the divisions those games were played in |

Example (scheduler, 2047 AFC East): Miami (as Houston) and Jacksonville came over from the West; their division records are their games against their old West rivals.
