# FbPro98 game behavior

How the game behaves, learned from league files, play and the game's code.
Source: PNFL 2049, weeks 1-7, unless noted. Sections that start with "From the
engine" were read from the decompiled game engine; the full write-up is
`docs\player-ratings.md` in the FbPro98 Reverse Engineering project.

## Injuries

Each injured player has an injury level; 0 is healthy. The game heals every
injured player once a week, when the week's games start. A game never changes
an existing injury level; it only adds new injuries.

### Weekly healing

The amount is fixed per player and the same every week; it is not random.

| Roster slot              | EN 84-90 | EN 91 |
| :----------------------- | -------: | ----: |
| Active, Open or Inactive |      120 |   150 |
| IR/PS (shown as IF)      |      135 |   165 |

- IR/PS heals 15 points a week more than any other slot.
- Inactive heals the same as Active and Open; sitting a player out does not
  speed healing.
- Playing while injured does not slow healing further: players who played
  healed the full amount. The manual's "heals about half as fast" did not
  happen.

### Endurance

EN sets the weekly healing amount: 120 at EN 84-90, 150 at EN 91. Other EN
values not seen yet.

### Injury status

The injury screens show a letter and a number, such as Q-3.

The letter comes from the injury level alone:

| Letter | Injury level | Lowest seen | Highest seen |
| :----- | :----------- | ----------: | -----------: |
| OK     | 0            |           0 |            0 |
| P      | 1-150        |          10 |          150 |
| Q      | 151-300      |         164 |          297 |
| D      | 301-450      |         302 |          437 |
| O      | 451 and up   |         458 |         9360 |

The number is the weeks out the game displays. It is not stored; the game
calculates it from the injury level and EN:

Weeks displayed = injury level ÷ (1.5 × EN), drop the decimals, then add 1.

- Corum, EN 86: 525 ÷ 129 = 4.07 → 4, plus 1 = O-5.
- Fields, EN 88: 389 ÷ 132 = 2.95 → 2, plus 1 = D-3.

This fits all 50 statuses checked (PNFL 2047-2049). One player showed 20 where
the calculation gives 72.

### P-1 that stays injured

The displayed weeks assume the player heals 1.5 × EN a week, but he really
heals 120. A player showing P-1 is still injured for the next game when his
injury level is above 120 and below 1.5 × EN:

| EN  | Injury levels that stay P-1 | Left after healing |
| :-- | :-------------------------- | :----------------- |
| 81  | 121                         | 1                  |
| 82  | 121-122                     | 1-2                |
| 83  | 121-124                     | 1-4                |
| 84  | 121-125                     | 1-5                |
| 85  | 121-127                     | 1-7                |
| 86  | 121-128                     | 1-8                |
| 87  | 121-130                     | 1-10               |
| 88  | 121-131                     | 1-11               |
| 89  | 121-133                     | 1-13               |
| 90  | 121-134                     | 1-14               |

- EN 81-83 assume 120 a week; not seen yet.
- Never on IR/PS (135 a week) or at EN 91 (150 a week): they heal more than
  1.5 × EN.

### Ratings while injured

The game cuts an injured player's ratings by his status: P to 90%, Q to 60%,
D to 30%; an O player is not loaded into a game at all. SP, AC, AG, ST, HA and
EN are cut; IN and DI are not. The substitution screen shows the cut ratings
and the engine plays with them (from the engine; the manual's 10/40/70/100%
agrees).

The cut is rating × 90, 60 or 30, ÷ 100, with the fraction dropped (see
[Whole numbers](#whole-numbers)):

- Morgan (P), HA 62: 62 × 90 ÷ 100 = 55.8, played as 55.
- Tuipulotu (D), ST 97: 97 × 30 ÷ 100 = 29.1, played as 29.
- Tuipulotu (D), HA 55: 55 × 30 ÷ 100 = 16.5, played as 16, not 17.

| Player         | Status | Ratings | SP | AC | AG | ST | HA | EN | IN | DI |
| :------------- | :----- | :------ | -: | -: | -: | -: | -: | -: | -: | -: |
| Morgan (T)     | P      | Normal  | 69 | 71 | 69 | 98 | 62 | 86 | 94 | 95 |
|                |        | Shown   | 62 | 63 | 62 | 88 | 55 | 77 | 94 | 95 |
| Tuipulotu (DT) | D      | Normal  | 59 | 54 | 63 | 97 | 55 | 88 | 86 | 88 |
|                |        | Shown   | 17 | 16 | 18 | 29 | 16 | 26 | 86 | 88 |

### How injuries happen

From the engine. Only when injuries are on; never in practice mode.

- Every play has a 2% chance of an injury, 4% on turf or in a dome, plus a
  weather term: below 37°F +3, 37-49 +1, 72-84 +1, 85 and up +2.
- The player hurt is one of those in contact on the play, weighted by how
  hard he was involved; if his position has no healthy replacement left,
  nobody is hurt that play.
- Severity is a roll from 0 to 1000 + 35 × EN. The top five results are a
  9999-point injury, out for the season: one in 550 at EN 50, one in 830 at
  EN 90. Every other result is scaled to 0-100 and mapped to a points band,
  from 1 point (under 17) up to 676-1275 points (97-100). EN changes only the
  9999 odds; the bands do not depend on EN.
- After a seriously injured result in a half (240 points or more, or the
  9999), later injuries in that half are capped at 12 points.
- In the game the player is announced as shaken up, injured or seriously
  injured by severity (240 points and up is serious) and comes back after a
  countdown in game seconds; 9999 never returns.
- At the end of the game each injured player's remaining countdown value goes
  back to the league through game.out, and the league shows it as the injury
  level above (the last step inferred); a 9999 injury therefore arrives below
  9999.
- Rules that exist only for a human-controlled player are left out; none of
  them fires in a league game.

## Whole numbers

From the engine. All rating math is done in whole numbers; nothing is kept in
tenths. Every division drops the fraction at once and never rounds up, at
every step of a formula. That is where the tiers come from:

- Acceleration: frames to top speed = 1 + (100 − AC) × 9 ÷ 100. AC 89 gives
  1 + 99 ÷ 100 = 1 + 0 = 1 frame; AC 88 gives 1 + 108 ÷ 100 = 1 + 1 = 2. So
  AC works in tiers of 11 points: 89-100, 78-88, 67-77 and so on.
- Top speed = 45 + SP × 45 ÷ 100 units a frame. SP 80, 81 and 82 all give
  45 + 36 = 81; SP 83 gives 82. Speed moves in steps of about 2 points.
- Injured ratings: 55 × 30 ÷ 100 = 16.5 is played as 16.
- Energy percent = energy ÷ 30: 2879 energy is 95%, not 96.

Formulas that only add or compare ratings count every point.

## Endurance

From the engine. EN drives fatigue and the odds of a season-ending injury (see
[How injuries happen](#how-injuries-happen)); it does nothing else on the
field. Practice mode has no fatigue. All math is whole numbers (see
[Whole numbers](#whole-numbers)).

### Energy

Every player starts a game with 3000 energy points, 100%. His energy percent is
energy ÷ 30, fraction dropped. The visitor's players use EN − 5 in everything
below (see [Home and visitor](#home-and-visitor)).

### Drain

Each play on the field costs (100 − EN) × base ÷ 100 points, fraction dropped,
plus 8 in heat of 72-84°F or 15 at 85°F and up. The base depends on the
position, and a computer-coached team first takes a quarter off it (base −
base ÷ 4, fraction dropped).

| Position       | Base | Computer team | Recovery per play off the field |
| :------------- | ---: | ------------: | ------------------------------: |
| QB             |   24 |            18 |                              18 |
| FB, HB, TE, WR |  126 |            95 |                              84 |
| C, G, T        |   72 |            54 |                              48 |
| DE, DT         |   90 |            68 |                              60 |
| LB, CB, S      |  108 |            81 |                              72 |
| K, P           |    0 |             0 |                               0 |

Halfback on a computer team, no heat:

- EN 95: 5 × 95 ÷ 100 = 4.75, drains 4 a play.
- EN 90: 10 × 95 ÷ 100 = 9.5, drains 9 a play.
- EN 80: 20 × 95 ÷ 100 = 19 a play.
- EN 90 as the visitor plays as EN 85: 15 × 95 ÷ 100 = 14.25, drains 14.

### Recovery

Off the field a player regains the recovery value every play, 8 times it at a
quarter break and 20 times at halftime, never above his cap.

A player already at his cap gets no recovery that play, but the on-field step
still takes the recovery value back off him, so a play that starts at the cap
costs the drain plus the recovery value (84 for a halfback). That happens on
the first play of the game and whenever a rest has brought him back to his
cap.

### The cap

Each player also has a cap, the most energy he can hold. It starts at 3000 and
only falls during a game, except for a small fixed rise at halftime (QB 3%, FB
and HB 5%, TE and WR 6%, OL 5%, DL 4%, LB 5%, CB and S 7%). Each play on the
field takes (100 − EN) × 30 ÷ divisor off it, fraction dropped; the divisor
depends on the position and shrinks when the player did something on the play.
Halfback, EN 80: an idle play 20 × 30 ÷ 140 = 4.28, takes 4; a carry
600 ÷ 90 = 6.67, takes 6; carried and tackled 600 ÷ 50 = 12. The cap has a
floor each quarter, 72-98% by position and quarter.

### Ratings while tired

SP, AC, AG, ST and HA are played at rating × energy ÷ 3000, fraction dropped;
EN, IN and DI are not affected. Because the fraction is dropped, a rating
loses its first point as soon as any energy is gone: SP 80 at 2999 energy is
80 × 2999 ÷ 3000 = 79.97, played as 79. At 95% (2879 energy) it is 76.77,
played as 76; at 90% (2700) it is 72.

### Substitution

After every play, a player on the field is benched when his energy percent is
at or below the profile's out percent, and stays benched while it is below the
in percent.

With 95 out and 98 in, a halfback with EN 90 on a computer team is benched
after 4 plays: the first play costs 2 of cap decay plus 84 plus 9, the next
three 9 each, 2878 energy, 95%. He needs 2940 (98%) to come back, one play on
the bench (84 points). Meanwhile his cap falls; once it is below
2940, 60 points of decay, he can never reach 98% again until halftime, so the
next time he hits 95% he stays benched. That takes an EN 90 halfback about ten
tackled carries and an EN 80 halfback about six, or sixteen idle plays. With
the game's default 75 out and 90 in the cap has to fall 300 points, most of a
half.

Plays before the first benching with 95 out, computer team, home, no heat:

| EN  | HB, FB, WR, TE | OL | DL | LB, DB |
| --: | -------------: | -: | -: | -----: |
| 95  |              9 | 37 | 20 |     12 |
| 90  |              4 | 15 | 10 |      6 |
| 85  |              3 |  9 |  6 |      4 |
| 80  |              2 |  7 |  5 |      3 |
| 75  |              2 |  6 |  4 |      3 |
| 70  |              2 |  5 |  3 |      2 |
| 60  |              1 |  4 |  2 |      2 |

A visitor reads one row lower.

## Hot and cold streaks

From the engine. After every play each team has about a 5% chance to start a
streak on one player on the field, never an OL, DL or injured player, at most
three at a time. His AC, AG, HA, SP and ST move 4 a play, up to 20, and back
down over ten plays. The home team's streaks are hot 69% of the time, the
visitor's only 39%.

## Home and visitor

From the engine. The visitor's players play with EN 5 lower than their rating,
after any injury cut, and draw cold streaks about twice as often as the home
team (see [Hot and cold streaks](#hot-and-cold-streaks)); nothing else favours
either side. Which side is the visitor is inferred from the shell's team
order, not proven.

## Penalties

From the engine. Only when penalties are on, and at most one a play.

- Before the snap one team rolls each play, the offense 65/50/35/60 percent
  of the time by down and otherwise the defense, on the average DI of its 11,
  fraction dropped: n = (105 − average) ÷ 10, and the chance of a flag is
  n ÷ 2 percent, fractions dropped. That gives steps: average 86 and up never,
  66-85 1%, 46-65 2%, 26-45 3%, 6-25 4%, 0-5 5%. A human-coached team leading
  by 14 or more adds n ÷ 4 to n. The player flagged is one of the three lowest
  DI on the field (lowest HA for holding).
- Offensive holding is rolled once at the end of a play in which the ball
  stayed behind the line for more than 40 frames (about 6 seconds):
  ((frames − 40) ÷ 2 + 100 − average HA of the offensive linemen) ÷ 4
  percent; the flagged player is one of the three lowest-HA linemen.
- A defender who sheds a block is called for holding with 140 − DI percent.
- Pass interference on a contact near the ball: (100 − DI + 10 to 30, by how
  tight the coverage is) ÷ 16 percent. Fair-catch interference on a contact
  with the returner: (100 − DI) ÷ 10 percent.
- Field goals: accuracy loses (100 − DI) ÷ 6 percentage points.

## Weather

From the game's code and `CITIES.DAT`
([cities spec](../formats/cities.md)). A game's weather is rolled from the
home team's city, by the month the game is played in.

### How a game's weather is rolled

- Dome: when the home team's stadium type in the league file is a dome,
  nothing is rolled: clear, 70°F, humidity 20, wind 1.
- Month: each city has five sets of odds, for September, October, November,
  December and January. A game in another month borrows one: February uses
  November's, March December's, April January's, May September's, June
  October's, July November's and August December's. The weather screen calls
  the first set Aug/Sept; an August game was not checked in the game itself.
- Sky: one roll of 1-100 against the city's odds gives clear, partly cloudy,
  cloudy, or rain or snow.
- Temperature: the city's temperature level for the month, A (hottest) to G
  (coldest), sets the odds of five bands (table below); the degrees are
  random within the band.
- Snow: rain or snow is snow when the temperature is below 33°F, which only
  the very cold band reaches.
- Humidity: 100 in rain or snow. Otherwise the city's base for the month,
  lowered by 20 (8% of games) or 10 (20%), raised by 10 (19%) or 20 (8%), or
  left alone (45%).
- Wind: the city's base speed plus a random −8 to +8 mph, never below 0, from
  a random direction.

Percent chance of each temperature band, by level:

| Level | Very cold, 11-35°F | Cold, 37-48°F | Ideal, 50-70°F | Hot, 72-83°F | Very hot, 85-104°F |
| :---- | -----------------: | ------------: | -------------: | -----------: | -----------------: |
| A     |                  0 |             0 |              0 |           24 |                 76 |
| B     |                  0 |             0 |             13 |           51 |                 36 |
| C     |                  0 |             0 |             66 |           34 |                  0 |
| D     |                  0 |             8 |             91 |            1 |                  0 |
| E     |                  2 |            60 |             38 |            0 |                  0 |
| F     |                 44 |            55 |              1 |            0 |                  0 |
| G     |                 99 |             1 |              0 |            0 |                  0 |

The temperature feeds injuries and fatigue: see
[How injuries happen](#how-injuries-happen) and [Drain](#drain).

### City odds

One section per copy of `CITIES.DAT` found; the game reads the copy in its
own folder. Each month reads: percent chance of clear / partly cloudy /
cloudy / rain or snow, then the temperature level, then the base humidity.
Denver in September, `35/30/10/25 C 30`: clear 35%, partly cloudy 30%, cloudy
10%, rain or snow 25%, level C, base humidity 30. Wind is the base speed in
mph. City 1 is a placeholder the game's city list leaves out.

#### Game CD copy

`CITIES.DAT` inside the CD image `E:\SIERRA\FbPro98\CD\FPSFB_98.ISO`: 56
cities, 6,408 bytes.

| Id | City            | Wind | Sept             | Oct              | Nov              | Dec              | Jan              |
| -: | :-------------- | ---: | :--------------- | :--------------- | :--------------- | :--------------- | :--------------- |
|  1 | CETI ALPHA VI   |    0 | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   |
|  2 | Atlanta         |    9 | 30/30/10/30 B 60 | 30/40/10/20 C 50 | 30/30/10/30 D 60 | 25/30/10/35 D 60 | 20/25/10/45 E 60 |
|  3 | Barcelona       |   11 | 45/35/20/0 B 60  | 30/40/10/20 C 50 | 45/20/15/20 D 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
|  4 | Birmingham      |    9 | 25/25/15/35 B 60 | 30/35/15/20 C 50 | 25/30/15/30 D 60 | 20/25/15/40 D 60 | 20/25/10/45 E 60 |
|  5 | Boston          |   10 | 25/30/10/35 B 60 | 25/30/10/35 C 60 | 20/20/15/45 D 60 | 20/20/10/50 F 60 | 25/25/10/40 F 60 |
|  6 | Buffalo         |   13 | 10/30/5/55 C 60  | 15/35/5/45 D 60  | 10/25/5/60 E 70  | 10/30/5/55 F 70  | 10/30/10/50 G 70 |
|  7 | Calgary         |    9 | 10/30/20/40 E 30 | 15/35/15/35 F 40 | 15/35/15/35 G 50 | 15/35/15/35 G 50 | 10/30/20/40 G 50 |
|  8 | Chicago         |   10 | 20/25/10/45 B 60 | 25/30/15/30 D 60 | 25/30/15/30 E 60 | 25/30/15/30 F 70 | 30/35/15/20 G 70 |
|  9 | Cincinnati      |    9 | 25/35/10/30 B 60 | 30/35/10/25 C 60 | 25/30/10/35 D 70 | 25/35/10/30 F 70 | 25/30/10/35 F 70 |
| 10 | Cleveland       |   12 | 15/30/10/45 C 60 | 20/30/10/40 D 60 | 15/30/10/45 E 70 | 15/30/10/45 F 70 | 20/30/10/40 F 70 |
| 11 | Dallas          |   12 | 30/25/15/30 A 60 | 35/25/20/20 B 60 | 40/25/20/15 C 60 | 40/30/15/15 D 60 | 40/30/15/15 E 60 |
| 12 | Denver          |    9 | 35/30/10/25 C 30 | 35/35/10/20 D 40 | 40/35/10/15 E 50 | 40/40/10/10 F 50 | 40/40/10/10 F 50 |
| 13 | Detroit         |   10 | 25/35/10/30 C 60 | 35/20/15/30 D 60 | 25/30/15/30 E 70 | 20/30/15/35 F 70 | 25/35/15/25 G 70 |
| 14 | Edmonton        |   12 | 10/30/20/40 E 60 | 15/35/15/35 F 60 | 15/35/15/35 G 70 | 15/35/15/35 G 70 | 10/30/20/40 G 70 |
| 15 | Frankfurt       |    9 | 10/30/20/40 C 60 | 15/35/15/35 D 50 | 15/35/15/35 E 60 | 15/35/15/35 E 70 | 10/30/20/40 F 70 |
| 16 | Hamilton        |   13 | 10/30/5/55 D 60  | 15/35/5/45 E 70  | 10/25/5/60 F 70  | 10/30/5/55 G 80  | 10/30/10/50 G 70 |
| 17 | Houston         |    7 | 15/30/15/40 A 60 | 20/35/15/30 B 60 | 20/35/20/25 C 60 | 20/35/15/30 D 60 | 20/35/20/25 D 60 |
| 18 | Indianapolis    |   10 | 25/30/15/30 B 60 | 25/30/15/30 C 60 | 25/30/10/35 E 70 | 25/30/10/35 F 70 | 25/30/15/30 F 70 |
| 19 | Jacksonville    |   15 | 15/25/5/55 A 60  | 25/40/10/25 B 60 | 30/45/10/15 C 60 | 30/40/10/20 C 60 | 25/40/10/25 D 60 |
| 20 | Kansas City     |   12 | 30/25/10/35 B 60 | 35/30/10/25 C 60 | 40/35/15/10 E 60 | 40/35/15/10 F 70 | 40/30/20/10 F 70 |
| 21 | London          |   18 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 E 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
| 22 | Los Angeles     |    4 | 50/35/15/0 B 50  | 50/35/15/0 B 60  | 45/30/15/10 C 50 | 45/30/15/10 C 50 | 40/30/15/15 C 50 |
| 23 | Memphis         |    9 | 30/30/15/25 B 60 | 30/30/20/20 C 50 | 30/30/10/30 D 60 | 25/25/15/35 E 60 | 25/25/15/35 E 60 |
| 24 | Miami           |    9 | 15/30/0/55 A 70  | 20/30/0/50 A 60  | 30/50/0/20 B 60  | 30/55/0/15 B 60  | 30/55/0/15 B 60  |
| 25 | Milwaukee       |   13 | 20/30/10/40 C 60 | 25/35/10/30 D 60 | 25/35/10/30 E 70 | 25/35/10/30 F 70 | 30/40/10/20 G 70 |
| 26 | Minneapolis     |   12 | 25/30/10/35 C 60 | 25/35/15/25 D 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
| 27 | Montreal        |   12 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
| 28 | New Orleans     |    7 | 20/30/10/40 A 70 | 25/40/15/20 B 60 | 20/35/15/30 C 60 | 20/30/15/35 C 70 | 20/30/15/35 D 70 |
| 29 | New York        |    9 | 20/30/15/35 B 60 | 20/30/15/35 C 60 | 20/30/10/40 D 60 | 20/30/15/35 E 60 | 20/35/15/30 F 60 |
| 30 | Ottawa          |   12 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
| 31 | Philadelphia    |   10 | 20/30/15/35 B 60 | 25/35/10/30 C 50 | 20/30/15/35 D 60 | 20/35/10/35 E 60 | 20/30/15/35 F 60 |
| 32 | Phoenix         |    4 | 60/25/10/5 A 20  | 60/25/10/5 B 20  | 60/30/5/5 C 30   | 60/24/6/10 D 30  | 60/25/5/10 D 30  |
| 33 | Pittsburgh      |    9 | 10/30/20/40 C 60 | 15/35/15/35 D 50 | 15/35/15/35 E 60 | 15/35/15/35 F 70 | 10/30/20/40 F 70 |
| 34 | Regina          |   12 | 10/30/20/40 E 30 | 15/35/15/35 F 40 | 15/35/15/35 G 50 | 15/35/15/35 G 50 | 10/30/20/40 G 50 |
| 35 | San Antonio     |   12 | 30/30/15/25 A 60 | 30/30/20/20 B 60 | 35/35/15/15 C 60 | 35/35/20/10 D 60 | 35/35/20/10 D 60 |
| 36 | San Diego       |    6 | 45/35/20/0 B 50  | 45/35/20/0 B 60  | 40/30/20/10 C 50 | 40/30/20/10 C 50 | 40/30/15/15 C 50 |
| 37 | San Francisco   |    9 | 60/24/16/0 C 70  | 50/25/15/10 C 60 | 45/20/15/20 C 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
| 38 | Seattle         |    9 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 D 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
| 39 | Tampa           |    7 | 30/25/0/45 A 60  | 50/35/0/15 B 60  | 50/35/0/15 B 60  | 50/35/0/15 C 60  | 50/35/0/15 C 60  |
| 40 | Toronto         |   13 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
| 41 | Tulsa           |   12 | 35/25/10/30 B 60 | 35/30/10/25 C 50 | 40/30/15/15 D 60 | 45/35/10/10 E 60 | 45/35/10/10 E 60 |
| 42 | Vancouver       |    9 | 25/25/25/25 D 60 | 15/20/20/45 E 70 | 10/10/10/70 E 70 | 10/5/5/80 F 80   | 10/10/5/75 F 70  |
| 43 | Washington      |    9 | 20/30/10/40 B 60 | 20/30/15/35 C 60 | 20/30/15/35 D 60 | 20/30/10/40 E 60 | 20/30/15/35 F 60 |
| 44 | Winnipeg        |   12 | 35/30/10/25 E 60 | 35/35/10/20 F 60 | 40/35/10/15 G 70 | 40/40/10/10 G 70 | 40/40/10/10 G 70 |
| 45 | Eugene          |    6 | 0/0/0/100 D 50   | 0/0/0/100 D 50   | 0/0/0/100 D 50   | 0/0/0/100 D 50   | 0/0/0/100 D 50   |
| 46 | Oakland         |    9 | 60/24/16/0 C 70  | 50/25/15/10 C 60 | 45/20/15/20 C 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
| 47 | St. Louis       |   12 | 30/25/10/35 B 60 | 35/30/10/25 C 60 | 40/35/15/10 E 60 | 40/35/15/10 F 70 | 40/30/20/10 F 70 |
| 48 | Charlotte       |    9 | 20/25/15/40 B 60 | 25/30/15/30 C 50 | 25/30/10/35 D 60 | 25/30/10/35 E 60 | 20/30/10/40 E 60 |
| 49 | Green Bay       |   13 | 20/30/10/40 C 60 | 25/35/10/30 D 60 | 25/35/10/30 E 70 | 25/35/10/30 F 70 | 30/40/10/20 G 70 |
| 50 | Baltimore       |    9 | 20/30/10/40 B 60 | 20/30/15/35 C 60 | 20/30/15/35 D 60 | 20/30/10/40 E 60 | 20/30/15/35 F 60 |
| 51 | Raleigh         |    9 | 20/25/15/40 B 60 | 25/30/15/30 C 50 | 25/30/10/35 D 60 | 25/30/10/35 E 60 | 20/30/10/40 E 60 |
| 52 | Foxboro         |   10 | 25/30/10/35 B 60 | 25/30/10/35 C 60 | 20/20/15/45 D 60 | 20/20/10/50 F 60 | 25/25/10/40 F 60 |
| 53 | East Rutherford |    9 | 20/30/15/35 B 60 | 20/30/15/35 C 60 | 20/30/10/40 D 60 | 20/30/15/35 E 60 | 20/35/15/30 F 60 |
| 54 | Renton          |    9 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 D 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
| 55 | Honolulu        |    7 | 30/25/0/45 A 60  | 50/35/0/15 B 60  | 50/35/0/15 B 60  | 50/35/0/15 C 60  | 50/35/0/15 C 60  |
| 56 | Nashville       |    9 | 30/30/15/25 B 60 | 30/30/20/20 C 50 | 30/30/10/30 D 60 | 25/25/15/35 E 60 | 25/25/15/35 E 60 |

#### League files folder copy

`E:\PNFL\League - League Files\CITIES.DAT`, dated 2023-02-13: 56 cities,
6,408 bytes. The CD copy's weather except in four cities, which are always
clear with no base wind or humidity: Los Angeles, Phoenix, Las Vegas (Toronto
on the CD) and Winnipeg.

| Id | City            | Wind | Sept             | Oct              | Nov              | Dec              | Jan              |
| -: | :-------------- | ---: | :--------------- | :--------------- | :--------------- | :--------------- | :--------------- |
|  1 | CETI ALPHA VI   |    0 | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   |
|  2 | Atlanta         |    9 | 30/30/10/30 B 60 | 30/40/10/20 C 50 | 30/30/10/30 D 60 | 25/30/10/35 D 60 | 20/25/10/45 E 60 |
|  3 | Barcelona       |   11 | 45/35/20/0 B 60  | 30/40/10/20 C 50 | 45/20/15/20 D 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
|  4 | Birmingham      |    9 | 25/25/15/35 B 60 | 30/35/15/20 C 50 | 25/30/15/30 D 60 | 20/25/15/40 D 60 | 20/25/10/45 E 60 |
|  5 | Boston          |   10 | 25/30/10/35 B 60 | 25/30/10/35 C 60 | 20/20/15/45 D 60 | 20/20/10/50 F 60 | 25/25/10/40 F 60 |
|  6 | Buffalo         |   13 | 10/30/5/55 C 60  | 15/35/5/45 D 60  | 10/25/5/60 E 70  | 10/30/5/55 F 70  | 10/30/10/50 G 70 |
|  7 | Calgary         |    9 | 10/30/20/40 E 30 | 15/35/15/35 F 40 | 15/35/15/35 G 50 | 15/35/15/35 G 50 | 10/30/20/40 G 50 |
|  8 | Chicago         |   10 | 20/25/10/45 B 60 | 25/30/15/30 D 60 | 25/30/15/30 E 60 | 25/30/15/30 F 70 | 30/35/15/20 G 70 |
|  9 | Cincinnati      |    9 | 25/35/10/30 B 60 | 30/35/10/25 C 60 | 25/30/10/35 D 70 | 25/35/10/30 F 70 | 25/30/10/35 F 70 |
| 10 | Cleveland       |   12 | 15/30/10/45 C 60 | 20/30/10/40 D 60 | 15/30/10/45 E 70 | 15/30/10/45 F 70 | 20/30/10/40 F 70 |
| 11 | Dallas          |   12 | 30/25/15/30 A 60 | 35/25/20/20 B 60 | 40/25/20/15 C 60 | 40/30/15/15 D 60 | 40/30/15/15 E 60 |
| 12 | Denver          |    9 | 35/30/10/25 C 30 | 35/35/10/20 D 40 | 40/35/10/15 E 50 | 40/40/10/10 F 50 | 40/40/10/10 F 50 |
| 13 | Detroit         |   10 | 25/35/10/30 C 60 | 35/20/15/30 D 60 | 25/30/15/30 E 70 | 20/30/15/35 F 70 | 25/35/15/25 G 70 |
| 14 | Edmonton        |   12 | 10/30/20/40 E 60 | 15/35/15/35 F 60 | 15/35/15/35 G 70 | 15/35/15/35 G 70 | 10/30/20/40 G 70 |
| 15 | Frankfurt       |    9 | 10/30/20/40 C 60 | 15/35/15/35 D 50 | 15/35/15/35 E 60 | 15/35/15/35 E 70 | 10/30/20/40 F 70 |
| 16 | Hamilton        |   13 | 10/30/5/55 D 60  | 15/35/5/45 E 70  | 10/25/5/60 F 70  | 10/30/5/55 G 80  | 10/30/10/50 G 70 |
| 17 | Houston         |    7 | 15/30/15/40 A 60 | 20/35/15/30 B 60 | 20/35/20/25 C 60 | 20/35/15/30 D 60 | 20/35/20/25 D 60 |
| 18 | Indianapolis    |   10 | 25/30/15/30 B 60 | 25/30/15/30 C 60 | 25/30/10/35 E 70 | 25/30/10/35 F 70 | 25/30/15/30 F 70 |
| 19 | Jacksonville    |   15 | 15/25/5/55 A 60  | 25/40/10/25 B 60 | 30/45/10/15 C 60 | 30/40/10/20 C 60 | 25/40/10/25 D 60 |
| 20 | Kansas City     |   12 | 30/25/10/35 B 60 | 35/30/10/25 C 60 | 40/35/15/10 E 60 | 40/35/15/10 F 70 | 40/30/20/10 F 70 |
| 21 | London          |   18 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 E 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
| 22 | Los Angeles     |    0 | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    |
| 23 | Memphis         |    9 | 30/30/15/25 B 60 | 30/30/20/20 C 50 | 30/30/10/30 D 60 | 25/25/15/35 E 60 | 25/25/15/35 E 60 |
| 24 | Miami           |    9 | 15/30/0/55 A 70  | 20/30/0/50 A 60  | 30/50/0/20 B 60  | 30/55/0/15 B 60  | 30/55/0/15 B 60  |
| 25 | Milwaukee       |   13 | 20/30/10/40 C 60 | 25/35/10/30 D 60 | 25/35/10/30 E 70 | 25/35/10/30 F 70 | 30/40/10/20 G 70 |
| 26 | Minneapolis     |   12 | 25/30/10/35 C 60 | 25/35/15/25 D 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
| 27 | Montreal        |   12 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
| 28 | New Orleans     |    7 | 20/30/10/40 A 70 | 25/40/15/20 B 60 | 20/35/15/30 C 60 | 20/30/15/35 C 70 | 20/30/15/35 D 70 |
| 29 | New York        |    9 | 20/30/15/35 B 60 | 20/30/15/35 C 60 | 20/30/10/40 D 60 | 20/30/15/35 E 60 | 20/35/15/30 F 60 |
| 30 | Ottawa          |   12 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
| 31 | Philadelphia    |   10 | 20/30/15/35 B 60 | 25/35/10/30 C 50 | 20/30/15/35 D 60 | 20/35/10/35 E 60 | 20/30/15/35 F 60 |
| 32 | Phoenix         |    0 | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    |
| 33 | Pittsburgh      |    9 | 10/30/20/40 C 60 | 15/35/15/35 D 50 | 15/35/15/35 E 60 | 15/35/15/35 F 70 | 10/30/20/40 F 70 |
| 34 | Regina          |   12 | 10/30/20/40 E 30 | 15/35/15/35 F 40 | 15/35/15/35 G 50 | 15/35/15/35 G 50 | 10/30/20/40 G 50 |
| 35 | San Antonio     |   12 | 30/30/15/25 A 60 | 30/30/20/20 B 60 | 35/35/15/15 C 60 | 35/35/20/10 D 60 | 35/35/20/10 D 60 |
| 36 | San Diego       |    6 | 45/35/20/0 B 50  | 45/35/20/0 B 60  | 40/30/20/10 C 50 | 40/30/20/10 C 50 | 40/30/15/15 C 50 |
| 37 | San Francisco   |    9 | 60/24/16/0 C 70  | 50/25/15/10 C 60 | 45/20/15/20 C 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
| 38 | Seattle         |    9 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 D 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
| 39 | Tampa           |    7 | 30/25/0/45 A 60  | 50/35/0/15 B 60  | 50/35/0/15 B 60  | 50/35/0/15 C 60  | 50/35/0/15 C 60  |
| 40 | Las Vegas       |    0 | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    |
| 41 | Tulsa           |   12 | 35/25/10/30 B 60 | 35/30/10/25 C 50 | 40/30/15/15 D 60 | 45/35/10/10 E 60 | 45/35/10/10 E 60 |
| 42 | Vancouver       |    9 | 25/25/25/25 D 60 | 15/20/20/45 E 70 | 10/10/10/70 E 70 | 10/5/5/80 F 80   | 10/10/5/75 F 70  |
| 43 | Washington      |    9 | 20/30/10/40 B 60 | 20/30/15/35 C 60 | 20/30/15/35 D 60 | 20/30/10/40 E 60 | 20/30/15/35 F 60 |
| 44 | Winnipeg        |    0 | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    | 100/0/0/0 C 0    |
| 45 | Eugene          |    6 | 0/0/0/100 D 50   | 0/0/0/100 D 50   | 0/0/0/100 D 50   | 0/0/0/100 D 50   | 0/0/0/100 D 50   |
| 46 | Oakland         |    9 | 60/24/16/0 C 70  | 50/25/15/10 C 60 | 45/20/15/20 C 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
| 47 | St. Louis       |   12 | 30/25/10/35 B 60 | 35/30/10/25 C 60 | 40/35/15/10 E 60 | 40/35/15/10 F 70 | 40/30/20/10 F 70 |
| 48 | Charlotte       |    9 | 20/25/15/40 B 60 | 25/30/15/30 C 50 | 25/30/10/35 D 60 | 25/30/10/35 E 60 | 20/30/10/40 E 60 |
| 49 | Green Bay       |   13 | 20/30/10/40 C 60 | 25/35/10/30 D 60 | 25/35/10/30 E 70 | 25/35/10/30 F 70 | 30/40/10/20 G 70 |
| 50 | Baltimore       |    9 | 20/30/10/40 B 60 | 20/30/15/35 C 60 | 20/30/15/35 D 60 | 20/30/10/40 E 60 | 20/30/15/35 F 60 |
| 51 | Raleigh         |    9 | 20/25/15/40 B 60 | 25/30/15/30 C 50 | 25/30/10/35 D 60 | 25/30/10/35 E 60 | 20/30/10/40 E 60 |
| 52 | Foxboro         |   10 | 25/30/10/35 B 60 | 25/30/10/35 C 60 | 20/20/15/45 D 60 | 20/20/10/50 F 60 | 25/25/10/40 F 60 |
| 53 | East Rutherford |    9 | 20/30/15/35 B 60 | 20/30/15/35 C 60 | 20/30/10/40 D 60 | 20/30/15/35 E 60 | 20/35/15/30 F 60 |
| 54 | Renton          |    9 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 D 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
| 55 | Honolulu        |    7 | 30/25/0/45 A 60  | 50/35/0/15 B 60  | 50/35/0/15 B 60  | 50/35/0/15 C 60  | 50/35/0/15 C 60  |
| 56 | Nashville       |    9 | 30/30/15/25 B 60 | 30/30/20/20 C 50 | 30/30/10/30 D 60 | 25/25/15/35 E 60 | 25/25/15/35 E 60 |

#### Game folder copy

`E:\SIERRA\FbPro98\CITIES.DAT`, dated 2025-02-13: 128 cities, 14,328 bytes.
Cities 1-56 have the CD copy's weather except Eugene; 57-128 are added.

|  Id | City            | Wind | Sept             | Oct              | Nov              | Dec              | Jan              |
| --: | :-------------- | ---: | :--------------- | :--------------- | :--------------- | :--------------- | :--------------- |
|   1 | CETI ALPHA VI   |    0 | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   | 100/0/0/0 B 40   |
|   2 | Atlanta         |    9 | 30/30/10/30 B 60 | 30/40/10/20 C 50 | 30/30/10/30 D 60 | 25/30/10/35 D 60 | 20/25/10/45 E 60 |
|   3 | Barcelona       |   11 | 45/35/20/0 B 60  | 30/40/10/20 C 50 | 45/20/15/20 D 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
|   4 | Birmingham      |    9 | 25/25/15/35 B 60 | 30/35/15/20 C 50 | 25/30/15/30 D 60 | 20/25/15/40 D 60 | 20/25/10/45 E 60 |
|   5 | Boston          |   10 | 25/30/10/35 B 60 | 25/30/10/35 C 60 | 20/20/15/45 D 60 | 20/20/10/50 F 60 | 25/25/10/40 F 60 |
|   6 | Buffalo         |   13 | 10/30/5/55 C 60  | 15/35/5/45 D 60  | 10/25/5/60 E 70  | 10/30/5/55 F 70  | 10/30/10/50 G 70 |
|   7 | Calgary         |    9 | 10/30/20/40 E 30 | 15/35/15/35 F 40 | 15/35/15/35 G 50 | 15/35/15/35 G 50 | 10/30/20/40 G 50 |
|   8 | Chicago         |   10 | 20/25/10/45 B 60 | 25/30/15/30 D 60 | 25/30/15/30 E 60 | 25/30/15/30 F 70 | 30/35/15/20 G 70 |
|   9 | Cincinnati      |    9 | 25/35/10/30 B 60 | 30/35/10/25 C 60 | 25/30/10/35 D 70 | 25/35/10/30 F 70 | 25/30/10/35 F 70 |
|  10 | Cleveland       |   12 | 15/30/10/45 C 60 | 20/30/10/40 D 60 | 15/30/10/45 E 70 | 15/30/10/45 F 70 | 20/30/10/40 F 70 |
|  11 | Dallas          |   12 | 30/25/15/30 A 60 | 35/25/20/20 B 60 | 40/25/20/15 C 60 | 40/30/15/15 D 60 | 40/30/15/15 E 60 |
|  12 | Denver          |    9 | 35/30/10/25 C 30 | 35/35/10/20 D 40 | 40/35/10/15 E 50 | 40/40/10/10 F 50 | 40/40/10/10 F 50 |
|  13 | Detroit         |   10 | 25/35/10/30 C 60 | 35/20/15/30 D 60 | 25/30/15/30 E 70 | 20/30/15/35 F 70 | 25/35/15/25 G 70 |
|  14 | Edmonton        |   12 | 10/30/20/40 E 60 | 15/35/15/35 F 60 | 15/35/15/35 G 70 | 15/35/15/35 G 70 | 10/30/20/40 G 70 |
|  15 | Frankfurt       |    9 | 10/30/20/40 C 60 | 15/35/15/35 D 50 | 15/35/15/35 E 60 | 15/35/15/35 E 70 | 10/30/20/40 F 70 |
|  16 | Hamilton        |   13 | 10/30/5/55 D 60  | 15/35/5/45 E 70  | 10/25/5/60 F 70  | 10/30/5/55 G 80  | 10/30/10/50 G 70 |
|  17 | Houston         |    7 | 15/30/15/40 A 60 | 20/35/15/30 B 60 | 20/35/20/25 C 60 | 20/35/15/30 D 60 | 20/35/20/25 D 60 |
|  18 | Indianapolis    |   10 | 25/30/15/30 B 60 | 25/30/15/30 C 60 | 25/30/10/35 E 70 | 25/30/10/35 F 70 | 25/30/15/30 F 70 |
|  19 | Jacksonville    |   15 | 15/25/5/55 A 60  | 25/40/10/25 B 60 | 30/45/10/15 C 60 | 30/40/10/20 C 60 | 25/40/10/25 D 60 |
|  20 | Kansas City     |   12 | 30/25/10/35 B 60 | 35/30/10/25 C 60 | 40/35/15/10 E 60 | 40/35/15/10 F 70 | 40/30/20/10 F 70 |
|  21 | London          |   18 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 E 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
|  22 | Los Angeles     |    4 | 50/35/15/0 B 50  | 50/35/15/0 B 60  | 45/30/15/10 C 50 | 45/30/15/10 C 50 | 40/30/15/15 C 50 |
|  23 | Memphis         |    9 | 30/30/15/25 B 60 | 30/30/20/20 C 50 | 30/30/10/30 D 60 | 25/25/15/35 E 60 | 25/25/15/35 E 60 |
|  24 | Miami           |    9 | 15/30/0/55 A 70  | 20/30/0/50 A 60  | 30/50/0/20 B 60  | 30/55/0/15 B 60  | 30/55/0/15 B 60  |
|  25 | Milwaukee       |   13 | 20/30/10/40 C 60 | 25/35/10/30 D 60 | 25/35/10/30 E 70 | 25/35/10/30 F 70 | 30/40/10/20 G 70 |
|  26 | Minneapolis     |   12 | 25/30/10/35 C 60 | 25/35/15/25 D 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
|  27 | Montreal        |   12 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
|  28 | New Orleans     |    7 | 20/30/10/40 A 70 | 25/40/15/20 B 60 | 20/35/15/30 C 60 | 20/30/15/35 C 70 | 20/30/15/35 D 70 |
|  29 | New York        |    9 | 20/30/15/35 B 60 | 20/30/15/35 C 60 | 20/30/10/40 D 60 | 20/30/15/35 E 60 | 20/35/15/30 F 60 |
|  30 | Ottawa          |   12 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
|  31 | Philadelphia    |   10 | 20/30/15/35 B 60 | 25/35/10/30 C 50 | 20/30/15/35 D 60 | 20/35/10/35 E 60 | 20/30/15/35 F 60 |
|  32 | Phoenix         |    4 | 60/25/10/5 A 20  | 60/25/10/5 B 20  | 60/30/5/5 C 30   | 60/24/6/10 D 30  | 60/25/5/10 D 30  |
|  33 | Pittsburgh      |    9 | 10/30/20/40 C 60 | 15/35/15/35 D 50 | 15/35/15/35 E 60 | 15/35/15/35 F 70 | 10/30/20/40 F 70 |
|  34 | Regina          |   12 | 10/30/20/40 E 30 | 15/35/15/35 F 40 | 15/35/15/35 G 50 | 15/35/15/35 G 50 | 10/30/20/40 G 50 |
|  35 | San Antonio     |   12 | 30/30/15/25 A 60 | 30/30/20/20 B 60 | 35/35/15/15 C 60 | 35/35/20/10 D 60 | 35/35/20/10 D 60 |
|  36 | San Diego       |    6 | 45/35/20/0 B 50  | 45/35/20/0 B 60  | 40/30/20/10 C 50 | 40/30/20/10 C 50 | 40/30/15/15 C 50 |
|  37 | San Francisco   |    9 | 60/24/16/0 C 70  | 50/25/15/10 C 60 | 45/20/15/20 C 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
|  38 | Seattle         |    9 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 D 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
|  39 | Tampa           |    7 | 30/25/0/45 A 60  | 50/35/0/15 B 60  | 50/35/0/15 B 60  | 50/35/0/15 C 60  | 50/35/0/15 C 60  |
|  40 | Toronto         |   13 | 25/30/10/35 D 60 | 25/35/15/25 E 60 | 30/35/15/20 F 70 | 30/40/15/15 G 70 | 35/45/10/10 G 70 |
|  41 | Tulsa           |   12 | 35/25/10/30 B 60 | 35/30/10/25 C 50 | 40/30/15/15 D 60 | 45/35/10/10 E 60 | 45/35/10/10 E 60 |
|  42 | Vancouver       |    9 | 25/25/25/25 D 60 | 15/20/20/45 E 70 | 10/10/10/70 E 70 | 10/5/5/80 F 80   | 10/10/5/75 F 70  |
|  43 | Washington      |    9 | 20/30/10/40 B 60 | 20/30/15/35 C 60 | 20/30/15/35 D 60 | 20/30/10/40 E 60 | 20/30/15/35 F 60 |
|  44 | Winnipeg        |   12 | 35/30/10/25 E 60 | 35/35/10/20 F 60 | 40/35/10/15 G 70 | 40/40/10/10 G 70 | 40/40/10/10 G 70 |
|  45 | Eugene          |    8 | 35/20/30/15 D 45 | 10/20/40/30 E 60 | 0/15/50/35 E 80  | 0/10/55/35 F 85  | 5/10/50/35 F 80  |
|  46 | Oakland         |    9 | 60/24/16/0 C 70  | 50/25/15/10 C 60 | 45/20/15/20 C 60 | 40/20/10/30 D 60 | 35/15/10/40 D 60 |
|  47 | St. Louis       |   12 | 30/25/10/35 B 60 | 35/30/10/25 C 60 | 40/35/15/10 E 60 | 40/35/15/10 F 70 | 40/30/20/10 F 70 |
|  48 | Charlotte       |    9 | 20/25/15/40 B 60 | 25/30/15/30 C 50 | 25/30/10/35 D 60 | 25/30/10/35 E 60 | 20/30/10/40 E 60 |
|  49 | Green Bay       |   13 | 20/30/10/40 C 60 | 25/35/10/30 D 60 | 25/35/10/30 E 70 | 25/35/10/30 F 70 | 30/40/10/20 G 70 |
|  50 | Baltimore       |    9 | 20/30/10/40 B 60 | 20/30/15/35 C 60 | 20/30/15/35 D 60 | 20/30/10/40 E 60 | 20/30/15/35 F 60 |
|  51 | Raleigh         |    9 | 20/25/15/40 B 60 | 25/30/15/30 C 50 | 25/30/10/35 D 60 | 25/30/10/35 E 60 | 20/30/10/40 E 60 |
|  52 | Foxboro         |   10 | 25/30/10/35 B 60 | 25/30/10/35 C 60 | 20/20/15/45 D 60 | 20/20/10/50 F 60 | 25/25/10/40 F 60 |
|  53 | East Rutherford |    9 | 20/30/15/35 B 60 | 20/30/15/35 C 60 | 20/30/10/40 D 60 | 20/30/15/35 E 60 | 20/35/15/30 F 60 |
|  54 | Renton          |    9 | 25/25/25/25 C 60 | 15/20/20/45 D 70 | 10/10/10/70 D 70 | 10/5/5/80 E 80   | 10/10/5/75 E 70  |
|  55 | Honolulu        |    7 | 30/25/0/45 A 60  | 50/35/0/15 B 60  | 50/35/0/15 B 60  | 50/35/0/15 C 60  | 50/35/0/15 C 60  |
|  56 | Nashville       |    9 | 30/30/15/25 B 60 | 30/30/20/20 C 50 | 30/30/10/30 D 60 | 25/25/15/35 E 60 | 25/25/15/35 E 60 |
|  57 | Ann Arbor       |   10 | 20/25/30/25 C 55 | 15/20/35/30 E 55 | 10/15/45/30 F 65 | 5/15/40/40 G 70  | 10/15/45/30 G 70 |
|  58 | Ames, IA        |   11 | 30/20/30/20 C 60 | 30/20/30/20 D 55 | 20/20/45/15 F 65 | 20/20/40/20 G 70 | 20/20/40/20 G 70 |
|  59 | Austin, TX      |    9 | 30/30/20/20 B 55 | 35/25/25/15 C 55 | 30/20/30/20 D 55 | 25/15/40/20 E 60 | 25/15/40/20 E 60 |
|  60 | Athens, OH      |   10 | 20/25/35/20 C 60 | 20/20/35/25 E 60 | 10/15/45/30 F 65 | 5/10/50/35 G 70  | 5/15/45/35 G 70  |
|  61 | Akron, OH       |   10 | 20/25/35/20 C 60 | 20/20/35/25 E 60 | 10/15/45/30 F 65 | 5/10/50/35 F 70  | 5/15/45/35 G 70  |
|  62 | Athens, GA      |    7 | 20/45/15/20 B 50 | 20/40/25/15 B 55 | 20/35/25/20 B 60 | 20/35/20/25 C 60 | 20/30/20/30 C 60 |
|  63 | Auburn, AL      |    7 | 25/25/30/20 B 60 | 40/20/25/15 C 55 | 25/20/35/20 D 55 | 20/15/40/25 E 60 | 15/15/45/25 E 60 |
|  64 | Bloomington     |   10 | 25/25/30/20 C 60 | 20/20/35/25 D 60 | 10/15/45/30 E 70 | 5/10/50/35 F 75  | 5/15/50/30 G 70  |
|  65 | Boulder, CO     |   10 | 40/25/20/15 D 35 | 40/20/20/20 E 35 | 35/25/30/10 F 45 | 35/20/30/15 F 50 | 35/20/30/15 F 45 |
|  66 | Blacksburg, VA  |    8 | 25/25/30/20 D 55 | 30/20/30/20 E 55 | 25/20/35/20 E 50 | 25/15/40/20 F 55 | 20/15/40/25 G 55 |
|  67 | Boise, ID       |    9 | 65/25/10/0 D 35  | 25/25/30/20 E 50 | 5/10/50/35 F 75  | 5/10/50/35 G 85  | 5/10/55/30 G 80  |
|  68 | Berkeley, CA    |    6 | 75/15/5/5 C 30   | 60/20/15/5 D 35  | 35/20/30/15 D 55 | 20/15/45/20 E 70 | 15/20/50/15 E 65 |
|  69 | Baton Rouge     |    8 | 25/30/25/20 B 60 | 40/20/20/20 C 55 | 25/20/30/25 D 60 | 20/15/40/25 E 65 | 15/15/45/25 E 65 |
|  70 | Chapel Hill     |    8 | 25/25/30/20 C 60 | 35/20/25/20 D 55 | 30/20/30/20 E 55 | 25/15/40/20 F 55 | 20/15/35/30 F 55 |
|  71 | Clemson, SC     |    7 | 25/25/30/20 C 55 | 35/20/30/15 D 50 | 30/15/30/25 D 50 | 25/15/40/20 E 55 | 20/15/40/25 E 55 |
|  72 | Champaign, IL   |   10 | 25/25/30/20 D 60 | 20/20/35/25 E 60 | 10/15/45/30 F 70 | 5/10/50/35 G 75  | 5/10/50/35 G 70  |
|  73 | Columbus, OH    |    8 | 25/25/30/20 C 55 | 25/18/35/22 E 55 | 10/15/45/30 E 65 | 10/15/50/25 F 70 | 10/15/45/30 G 65 |
|  74 | Charlottesville |    8 | 25/25/30/20 C 55 | 30/20/30/20 D 55 | 25/20/35/20 E 50 | 25/15/38/22 F 55 | 20/15/40/25 F 55 |
|  75 | Columbia, SC    |    7 | 25/25/30/20 C 55 | 35/20/30/15 D 50 | 30/15/30/25 D 50 | 25/15/40/20 E 55 | 20/15/40/25 E 55 |
|  76 | Corvallis, OR   |    8 | 35/20/30/15 D 45 | 10/20/40/30 E 60 | 0/15/50/35 E 80  | 0/10/55/35 F 85  | 5/10/50/35 F 80  |
|  77 | Durham, NC      |    8 | 25/25/30/20 C 60 | 35/20/25/20 D 55 | 30/20/30/20 E 55 | 25/15/40/20 F 55 | 20/15/35/30 F 55 |
|  78 | Denton, TX      |    9 | 50/20/15/15 B 35 | 55/20/15/10 C 30 | 55/20/20/5 E 30  | 45/20/25/10 E 40 | 40/20/30/10 F 35 |
|  79 | East Lansing    |   10 | 20/25/30/25 D 55 | 15/20/35/30 E 55 | 10/15/45/30 F 65 | 5/15/50/30 G 70  | 10/15/45/30 G 70 |
|  80 | El-Paso, TX     |    9 | 50/20/15/15 C 35 | 55/20/15/10 C 30 | 55/20/20/5 E 30  | 45/20/25/10 E 40 | 40/20/30/10 E 35 |
|  81 | Fayetteville    |    8 | 30/25/25/20 C 60 | 35/20/25/20 D 55 | 30/15/35/20 E 60 | 25/15/40/20 F 60 | 20/15/40/25 F 60 |
|  82 | Fort Collins    |   10 | 40/25/20/15 D 35 | 40/20/20/20 E 35 | 35/25/30/10 F 45 | 35/20/30/15 G 50 | 35/20/30/15 G 45 |
|  83 | Fort Worth      |   11 | 35/25/20/20 B 55 | 40/20/25/15 C 55 | 35/15/35/15 D 55 | 30/15/35/20 E 60 | 25/15/40/20 E 60 |
|  84 | Gainesville     |    7 | 20/30/25/25 B 65 | 35/20/25/20 C 65 | 30/20/30/20 D 65 | 25/20/40/15 D 65 | 20/15/35/30 E 65 |
|  85 | Hattiesburg     |    7 | 35/25/20/20 B 55 | 35/15/30/20 C 55 | 25/15/40/20 D 60 | 20/10/45/25 E 65 | 20/15/40/25 E 60 |
|  86 | Huntington, WV  |    7 | 15/25/35/25 C 60 | 25/20/35/20 D 55 | 10/15/45/30 E 60 | 10/10/50/30 F 65 | 10/15/45/30 F 65 |
|  87 | Houston, TX     |    8 | 20/30/25/25 B 60 | 30/25/30/15 C 60 | 25/20/35/20 D 60 | 20/15/45/20 E 60 | 15/10/45/30 E 65 |
|  88 | Iowa City       |   11 | 30/20/30/20 C 60 | 30/20/30/20 D 55 | 20/20/45/15 F 65 | 20/20/40/20 G 70 | 20/20/40/20 G 70 |
|  89 | Kent, OH        |    9 | 20/25/30/25 D 60 | 20/20/35/25 E 60 | 10/15/45/30 F 65 | 5/10/50/35 G 75  | 10/15/45/30 G 70 |
|  90 | Kalamazoo, MI   |   10 | 20/25/30/25 C 55 | 15/20/35/30 E 55 | 10/15/45/30 F 65 | 5/15/50/30 G 70  | 10/15/45/30 G 70 |
|  91 | Knoxville, TN   |    7 | 25/25/30/20 C 60 | 30/20/30/20 D 55 | 25/20/35/20 E 60 | 15/15/40/30 F 65 | 15/15/40/30 F 65 |
|  92 | Norman, OK      |   10 | 30/20/25/25 C 60 | 35/20/25/20 D 55 | 30/20/35/15 E 55 | 25/20/35/20 F 60 | 25/20/40/15 F 60 |
|  93 | University Park |   10 | 25/25/30/20 B 55 | 25/25/30/20 C 55 | 20/25/35/20 E 55 | 20/20/35/25 F 60 | 15/20/40/25 G 60 |
|  94 | Winston-Salem   |    8 | 25/25/30/20 C 60 | 35/20/25/20 D 55 | 30/20/30/20 E 55 | 25/15/40/20 F 55 | 20/15/35/30 F 55 |
|  95 | West Point      |    9 | 15/25/30/30 C 60 | 15/20/40/25 D 60 | 5/15/50/30 E 65  | 5/10/50/35 F 70  | 5/10/45/40 G 70  |
|  96 | Waco, TX        |   11 | 35/25/25/15 B 55 | 35/20/25/20 C 55 | 35/15/35/15 D 60 | 25/15/40/20 E 60 | 25/15/40/20 E 65 |
|  97 | Ypsilanti, MI   |   10 | 20/25/30/25 C 55 | 15/20/35/30 E 55 | 10/15/45/30 F 65 | 5/15/50/30 G 70  | 10/15/45/30 G 70 |
|  98 | Albuquerque     |    9 | 45/20/15/20 C 30 | 45/20/15/20 D 30 | 45/25/20/10 E 35 | 40/20/30/10 F 45 | 35/25/30/10 F 40 |
|  99 | Lawrence, KS    |   12 | 35/20/25/20 C 55 | 35/20/30/15 D 55 | 30/15/35/20 E 60 | 25/20/40/15 F 60 | 30/15/40/15 G 65 |
| 100 | Lincoln, NE     |   10 | 35/20/25/20 C 55 | 30/20/30/20 E 50 | 20/20/40/20 F 60 | 20/20/45/15 G 65 | 25/15/40/20 G 65 |
| 101 | Lubbock, TX     |   12 | 40/20/20/20 C 50 | 45/15/20/20 D 50 | 45/20/25/10 E 45 | 35/20/30/15 F 50 | 35/15/35/15 F 50 |
| 102 | Logan, UT       |    9 | 50/25/15/10 D 30 | 40/20/25/15 E 40 | 25/20/25/30 E 40 | 15/20/45/20 G 70 | 10/15/45/30 G 70 |
| 103 | Las Cruces, NM  |    9 | 45/20/15/20 A 30 | 45/20/15/20 B 30 | 45/25/20/10 C 35 | 40/20/30/10 D 45 | 35/25/30/10 D 40 |
| 104 | Louisville, KY  |    8 | 25/25/30/20 C 60 | 30/20/30/20 D 55 | 20/15/45/20 E 60 | 15/15/45/25 E 60 | 15/15/45/25 F 65 |
| 105 | Las Vegas, NV   |    9 | 70/15/5/10 B 15  | 65/20/10/5 C 20  | 50/20/20/10 D 25 | 45/20/25/10 E 30 | 40/20/30/10 E 30 |
| 106 | Laramie, WY     |   13 | 35/25/20/20 E 40 | 35/25/25/15 F 40 | 30/25/30/15 G 50 | 25/25/35/15 G 55 | 25/25/35/15 G 50 |
| 107 | Lexington, KY   |    9 | 30/20/30/20 C 60 | 30/20/30/20 D 55 | 15/15/40/30 E 65 | 15/15/45/25 F 70 | 15/15/45/25 F 70 |
| 108 | Lafayette, LA   |    7 | 25/30/25/20 B 65 | 41/20/20/19 C 60 | 25/20/30/25 D 60 | 20/15/40/25 E 65 | 15/15/40/30 E 65 |
| 109 | Little Rock     |    8 | 30/25/25/20 B 60 | 35/20/25/20 B 55 | 30/15/35/20 D 60 | 25/15/40/20 E 60 | 20/15/40/25 E 60 |
| 110 | Morgantown, WV  |    7 | 15/25/35/25 C 60 | 25/20/35/20 E 55 | 10/15/45/30 E 60 | 10/10/50/30 F 65 | 10/15/45/30 G 65 |
| 111 | Moscow, ID      |    9 | 35/25/20/20 D 35 | 25/25/30/20 E 50 | 5/10/50/35 F 75  | 5/10/5/80 G 85   | 5/10/55/30 G 80  |
| 112 | Muncie, IN      |   10 | 25/25/30/20 C 60 | 20/20/35/25 E 60 | 10/15/45/30 F 70 | 5/10/50/35 G 75  | 5/15/50/30 G 70  |
| 113 | Munroe, LA      |    8 | 25/30/25/20 B 65 | 40/20/20/20 C 60 | 25/20/30/25 D 60 | 20/15/40/25 E 65 | 15/15/40/30 E 65 |
| 114 | Oxford, OH      |    8 | 25/25/30/20 C 55 | 25/20/35/20 E 55 | 10/15/45/30 E 65 | 10/15/50/25 F 70 | 10/15/45/30 G 65 |
| 115 | Oxford, MS      |    7 | 35/25/20/20 B 55 | 35/15/30/20 C 55 | 25/15/40/20 D 60 | 20/10/45/25 E 65 | 20/15/40/25 E 60 |
| 116 | Pasadena, CA    |    6 | 60/25/10/5 C 55  | 50/25/20/5 C 55  | 50/20/20/10 D 50 | 40/20/20/20 D 50 | 40/20/25/15 D 50 |
| 117 | Provo, UT       |    9 | 50/25/15/10 C 30 | 40/20/25/15 E 40 | 25/20/35/20 F 60 | 15/20/45/20 G 70 | 10/15/45/30 G 70 |
| 118 | Reno, NV        |    7 | 65/20/10/5 D 20  | 45/25/20/10 E 30 | 25/25/35/15 F 40 | 20/20/40/20 F 50 | 20/20/45/15 F 50 |
| 119 | Ruston, LA      |    8 | 25/30/25/20 B 60 | 40/20/20/20 C 55 | 25/20/35/20 D 60 | 20/15/40/25 E 65 | 15/15/45/25 E 65 |
| 120 | Stillwater, OK  |   10 | 30/20/25/25 C 60 | 35/20/25/20 D 55 | 30/20/35/15 E 55 | 25/20/35/20 F 60 | 25/20/40/15 F 60 |
| 121 | Stanford, CA    |    7 | 50/30/20/0 C 65  | 40/30/20/10 C 65 | 30/20/30/20 D 65 | 25/15/35/25 E 65 | 20/20/35/25 E 65 |
| 122 | South Bend      |   10 | 25/25/30/20 C 60 | 20/20/35/25 E 60 | 10/15/45/30 F 70 | 5/10/50/35 G 75  | 5/15/50/30 G 70  |
| 123 | Salt Lake City  |    9 | 50/25/15/10 C 30 | 40/20/25/15 E 40 | 25/20/35/20 F 60 | 15/20/45/20 G 70 | 10/15/45/30 G 70 |
| 124 | Starkville, MS  |    7 | 35/25/20/20 B 55 | 35/15/30/20 C 55 | 25/15/40/20 D 60 | 20/10/45/25 E 65 | 20/15/40/25 E 60 |
| 125 | Toledo, OH      |    9 | 25/30/10/35 D 60 | 25/35/15/25 E 65 | 10/15/45/30 F 65 | 5/15/50/30 G 75  | 10/15/45/30 G 70 |
| 126 | Tucson, AZ      |    8 | 55/20/10/15 B 25 | 60/20/15/5 C 25  | 55/20/20/5 D 30  | 40/15/30/15 E 35 | 40/20/30/10 E 35 |
| 127 | Tuscaloosa, AL  |    7 | 25/25/30/20 B 60 | 40/20/25/15 C 55 | 25/20/35/20 D 55 | 20/15/40/25 E 60 | 15/15/45/25 E 60 |
| 128 | Evanston, IL    |   10 | 25/25/30/20 C 60 | 20/20/35/25 D 60 | 10/15/45/30 F 70 | 5/10/50/35 G 75  | 5/15/50/30 G 70  |

## Standings

### Tie-breakers

The manual (page 129, "Post-Season Play") breaks a tie in the standings in
this order:

1. Head-to-head: won-lost-tied percentage in games between the tied clubs.
2. Won-lost-tied percentage within the division.
3. Won-lost-tied percentage within the conference.
4. Net points in division games.
5. Net points in all games.
6. Strength of schedule: combined won-lost-tied percentage of all opponents,
   each division opponent counted once.
7. Net touchdowns in all games.
8. Coin toss.

Draft-order ties use step 6 (page 136).

Checked against the PNFL's 2043-2048 league files: applying the list to the
regular-season results gives the division winners, wild cards and seeds the
game's playoff bracket shows every season. Round 1 is seed 1 hosting 4 and
seed 2 hosting 3; the higher seed hosts round 2; the Super Bowl host is the
higher seed, or the better record when the seeds are equal. The ties that
mattered were settled by steps 1-3; none reached net points or strength of
schedule. The games between the tied clubs count however many were played:
2043 Chicago took the first seed over Washington on one win.

### The standings screen

The League Standings screen sorts tied teams two ways:

- In season, by points for: in 2049 after week 7 it showed Jacksonville (192
  points) above San Diego (185) though San Diego had the better conference
  record, and Cincinnati, Las Vegas, Denver, Pittsburgh (169, 166, 165, 154)
  in that order though Pittsburgh had the best head-to-head record among
  them; in 2048 after week 15, Buffalo (364) above Miami (284) though the
  tie-breakers already favored Miami.
- Once the regular season is complete, by the tie-breakers: the same 2048
  file after week 16 shows Miami above Buffalo (298 points to 395), the
  order the playoff bracket used.

The `fbpro98_lge` library and the standings library's `game` method
([fbpro98_standings](../design/fbpro98_standings.md#how-it-works)) give the
season-end order; the manual's rules as a reference:
[fbpro98-tie-breaking.md](../specs/fbpro98-tie-breaking.md); the game's list
beside the NFL's, pnfl.biz's and the scheduler's:
[standings-tie-breakers.md](standings-tie-breakers.md).

## Statistics

How the game keeps the stats files, `.dat` and `.idx`, learned from the PNFL
2047 files saved after each week (16 regular-season weeks, 3 playoff rounds).
Layout: [stats spec](../formats/stats.md).

### Weekly update

- The files are updated in place, never rewritten.
- Every last-game record is deleted, in index order (type, then id); the
  week's last-game records are then added game by game.
- Season and career records are rewritten where they are; a player's or
  team's first stat of the season or career in a category adds a record.
- Deleted slots are reused, most recently deleted first; the files grow only
  when none is free.

### End of the regular season

- When the last regular-season week is played, the All-Pro team records are
  deleted and re-added, and four Hall of Fame nominee records were deleted.

### Playoffs

- Playoff games change last-game records only; every season, career and award
  record is byte for byte the same before and after the playoffs.

## Positions

Notes specific to each position.

### All positions

#### EN

Weekly injury healing: 120 points at EN 84-90, 150 at EN 91; 15 more on
IR/PS. In a game: fatigue and the season-ending injury odds, see
[Endurance](#endurance).

## Play editor

Which options the game's play editor offers each player, checked in the editor.

### Normal plays

| Position       | Before snap         | After snap                                                                                                     |
| :------------- | :------------------ | :------------------------------------------------------------------------------------------------------------- |
| QB             | Random snap count   | Move to, Block, Stop and wait, Pass, Look for pass, Stop looking for pass, Throw a fake, Handoff/Pitch, Run    |
| HB, FB, WR, TE | Shift, Go in motion | Same as QB                                                                                                     |
| C              | Snap to             | Move to, Block, Stop and wait                                                                                  |
| G, T           |                     | Move to, Block, Stop and wait                                                                                  |
| DT, DE         |                     | Move to, Stop and wait, Read, Pass rush, Run rush, Pursuit is                                                  |
| LB, CB, S      | Line up on man      | Move to, Stop and wait, Read, Key on, Pass defense, Run defense, Blitz, If run pursuit is, If pass coverage is |

### Special plays

| Team         | Before snap             | After snap                                                                                                            |
| :----------- | :---------------------- | :-------------------------------------------------------------------------------------------------------------------- |
| Kicking team | Shift, Snap to          | Move to, Block, Stop and wait, Handoff/Pitch, Pass, Look for pass, Run, Pursuit is, Down ball, Spike ball             |
| Return team  | Line up on man, Snap to | Move to, Block, Stop and wait, Catch kickoff, Read, Key on, Blitz, Pass rush, Run rush, Pass defense, Run, Pursuit is |

Who gets the before-snap options:

- Kicking team on kickoffs, onside kicks, field goals, PATs and punts: every
  player, except that K and P get no Snap to, and G and T get neither on
  kickoffs and punts (C does).
- Return team on kickoff and onside returns: every player except C, G and T, by
  position, not by where they line up.
- Return team on punt, field goal and PAT returns: every player.

### Notes

- Snap to goes to the player in the snapper spot, whatever the position: a T
  substituted for the C gets it.
- Pass is Timed pass, Check receivers or Fake pass; Handoff/Pitch and Blitz are
  real or fake; Go in motion continues to the snap, stops and gets set, or
  reverses.
- Every return-team position gets the same after-snap options; once Pass rush,
  Run rush or Block is in a logic box, only Pursuit is can still be added to
  it.
- The kicks (Kick, Punt, Onside kick, Squib kick) are not in the kicking team's
  list.
