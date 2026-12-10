# NFL tie-breaking procedures

The NFL's procedures for breaking ties in the standings, for the playoffs and for the selection meeting (the draft). Source: [NFL Tiebreaking Procedures](https://www.nfl.com/standings/tie-breaking-procedures), read 2026-10-22. The NFL's order, numbering and terms are kept; long sentences are restated plainly. Nothing here is athc's reading: how athc applies these procedures is in [fbpro98_standings.md](../design/fbpro98_standings.md#how-it-works).

The procedures break standings ties for the postseason playoffs and set regular-season schedules.

Note: a tie game counts as one-half win and one-half loss for both clubs.

## To break a tie within a division

Two or more clubs of the same division that finish the regular season with identical won-lost-tied percentages: the following steps are taken until a champion is determined.

### Two clubs

1. Head-to-head (best won-lost-tied percentage in games between the clubs).
2. Best won-lost-tied percentage in games played within the division.
3. Best won-lost-tied percentage in common games.
4. Best won-lost-tied percentage in games played within the conference.
5. Strength of victory in all games.
6. Strength of schedule in all games.
7. Best combined ranking among conference teams in points scored and points allowed in all games.
8. Best combined ranking among all teams in points scored and points allowed in all games.
9. Best net points in common games.
10. Best net points in all games.
11. Best net touchdowns in all games.
12. Coin toss.

### Three or more clubs

Note: if two clubs remain tied after one or more clubs are eliminated during any step, the tie-breaker restarts at step 1 of the two-club format. If three clubs remain tied after a fourth club is eliminated during any step, the tie-breaker restarts at step 1 of the three-club format.

1. Head-to-head (best won-lost-tied percentage in games among the clubs).
2. Best won-lost-tied percentage in games played within the division.
3. Best won-lost-tied percentage in common games.
4. Best won-lost-tied percentage in games played within the conference.
5. Strength of victory in all games.
6. Strength of schedule in all games.
7. Best combined ranking among conference teams in points scored and points allowed in all games.
8. Best combined ranking among all teams in points scored and points allowed in all games.
9. Best net points in common games.
10. Best net points in all games.
11. Best net touchdowns in all games.
12. Coin toss.

## To break a tie for the wild-card team

When ties must be broken to determine the three wild-card clubs from each conference:

- Tied clubs from the same division: apply the division tie-breaker.
- Tied clubs from different divisions: apply the steps below.

### Two clubs

1. Head-to-head, if applicable.
2. Best won-lost-tied percentage in games played within the conference.
3. Best won-lost-tied percentage in common games, minimum of four.
4. Strength of victory in all games.
5. Strength of schedule in all games.
6. Best combined ranking among conference teams in points scored and points allowed in all games.
7. Best combined ranking among all teams in points scored and points allowed in all games.
8. Best net points in conference games.
9. Best net points in all games.
10. Best net touchdowns in all games.
11. Coin toss.

### Three or more clubs

Note: if two clubs remain tied after one or more clubs are eliminated during any step, the tie-breaker restarts at step 1 of the two-club format. If three clubs remain tied after a fourth club is eliminated during any step, the tie-breaker restarts at step 2 of the three-club format.

1. Apply the division tie-breaker to eliminate all but the highest-ranked club in each division before going on to step 2. The seeding within a division that the division tie-breaker gave stays the same in every later application of the procedure needed to identify the two wild-card participants.
2. Head-to-head sweep. Applies only if one club has defeated each of the others or if one club has lost to each of the others.
3. Best won-lost-tied percentage in games played within the conference.
4. Best won-lost-tied percentage in common games, minimum of four.
5. Strength of victory in all games.
6. Strength of schedule in all games.
7. Best combined ranking among conference teams in points scored and points allowed in all games.
8. Best combined ranking among all teams in points scored and points allowed in all games.
9. Best net points in conference games.
10. Best net points in all games.
11. Best net touchdowns in all games.
12. Coin toss.

When the first wild-card team has been identified, the procedure is repeated to name the second and the third wild card: again, all but the highest-ranked club in each division are eliminated before going on to step 2. When three teams from the same division are involved in the procedure, their original seeding stays the same for the later applications of the tie-breaker if the top-ranked team in that division qualifies for a wild-card berth.

## Other tie-breaking procedures

- Only one club advances to the playoffs in any tie-breaking step. The remaining tied clubs revert to the first step of the applicable division or wild-card tie-breakers. For example, if two clubs remain tied in any tie-breaker step after all other clubs have been eliminated, the procedure reverts to step 1 of the two-club format to determine the winner. When one club wins the tie-breaker, all other clubs revert to step 1 of the applicable two-club or three-club format.
- In comparing records against common opponents among tied teams, the best won-lost-tied percentage is the deciding factor, since the teams may have played an unequal number of games.
- To determine home-field priority among division winners, apply the wild-card tie-breakers.
- To determine home-field priority for wild-card qualifiers, apply the division tie-breakers (teams from the same division) or the wild-card tie-breakers (teams from different divisions).
- To determine the best combined ranking among conference teams in points scored and points allowed, add a team's position in the two categories; the lowest score wins. For example, team A first in points scored and second in points allowed has a combined ranking of 3; team B third in points scored and first in points allowed has 4; team A wins the tie-breaker. If two teams are tied for a position, both are awarded the ranking as if each held it solely: if team A and team B are tied for first in points scored, each is ranked 1 in that category, and team C in third is still ranked 3.

## Tie-breaking procedure for the selection meeting

The draft order, stated as who picks first; the league standings, best to worst, are this list read from the bottom.

1. Clubs not participating in the playoffs select in the first through 18th positions in reverse-standings order.
2. Clubs participating in the playoffs select as follows:
   - (A) The losers of the wild-card games select in the 19th through 24th positions, based on won-lost-tied percentage in reverse-standings order.
   - (B) The losers of the divisional playoff games select in the 25th through 28th positions, based on won-lost-tied percentage in reverse-standings order.
   - (C) The losers of the conference championship games select 29th and 30th, based on won-lost-tied percentage in reverse-standings order.
   - (D) The winner of the Super Bowl selects last and the Super Bowl loser next-to-last.
3. If ties exist in any grouping, they are broken by the aggregate won-lost-tied percentage of each involved club's regular-season opponents: the club that faced the schedule of teams with the lowest aggregate won-lost-tied percentage selects first.
4. If ties still exist, apply the divisional, conference or interconference tie-breaking method, whichever applies.
   - (A) Divisional or conference ties: the procedures above.
   - (B) Interconference ties:
     - (i) Ties involving two teams from different conferences are broken by (a) head-to-head meeting; (b) best won-lost-tied percentage in common games, minimum of four; (c) strength of victory in all games; (d) best combined ranking among all teams in points scored and points allowed in all games; (e) best net points in all games; (f) best net touchdowns in all games; and finally (g) coin toss.
     - (ii) Ties involving three or more clubs from different conferences are broken by applying (a) the divisional tie-breakers to determine the lowest-ranked team in a division, (b) the conference tie-breakers to determine the lowest-ranked team within a conference, and (c) the interconference tie-breakers to determine the lowest-ranked team in the league. The process is repeated until the draft order has been established.

After the selection order for the first round of the draft has been determined, clubs originally involved in two-club ties alternate positions from round to round. In ties that originally involved three or more clubs, the club at the top of a tied segment in a given round moves to the bottom of the segment for the next round, while all other clubs in the segment move up one place. This rotation continues throughout the draft.
