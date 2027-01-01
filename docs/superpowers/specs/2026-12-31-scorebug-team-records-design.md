# Team records on the score bug

## Why

The networks show each team's record on the score bug, and ours does not. Ours should
look like theirs.

This is the plan, one section per network. The existing documents and pictures are
updated at the end, from how it is coded.

## Decided for all networks

- Helmets and 1998 logos have no real ones to go by. They keep the size and place they
  have today and only get the record, at the same place as with modern logos. They are
  adjusted later.
- Basic gets no records and stays as it is.
- Without a record, as in week 1, its place stays empty and nothing else moves or changes
  size. On Prime and ESPN what lies behind the record is not there either.
- The bars' team colors are not part of this.
- Every size and place below was measured on the real score bugs, and the owner has seen
  and approved each picture.

## How the record gets there

The drawing never asks for anything: it is fed. Each time something changes it gets one
`Display` with the score, the clock, the teams and the week. Records work the same way:

- `Display` gets two more texts, the visitors' and the home team's record, such as `11-2`
  or `5-6-1`. An empty one means there is none, and then none is drawn.
- They are filled in where the week is, in `scorebug.py`.
- Finding out a team's record is not part of this plan. Until something fills them in,
  the score bug shows no records.

## Netflix

![Real, today and planned](2026-12-31-scorebug-team-records/netflix.jpg)

Decided: week 12's look. The Christmas games in week 16 had smaller logos and lighter
records, and ours does not follow them.

All numbers are pixels of our own picture of the bar, `netflix.png`, 886 wide. One of
its pixels is exactly one pixel of the broadcast.

| What | Today | Planned |
| --- | --- | --- |
| Modern logo, at most | 172 x 132 | 137 x 97 |
| Its middle, visitors | 80, 52 | 60, 52 |
| Its middle, home team | 806, 52 | 823, 55 |
| Room for a logo that is a word, visitors | 9 to 178 | 9 to 134 |
| Room for a logo that is a word, home team | 708 to 877 | 752 to 877 |
| Record, height of the digits | none | 16.6 |
| Record, row it stands on | none | 54 |
| Record, its middle, visitors | none | 166.2 |
| Record, its middle, home team | none | 723.1 |
| Record, most width | none | 46 |

### Logos

- Every modern logo is as large as fits in 137 x 97, with its middle at the same place.
  What goes past the outer end of the bar is cut off, as today.
- Decided: the logos always have this size, also when there is no record to show. Then
  the record's place stays empty and nothing else moves. Netflix does the same when a
  game is over.
- With this, our Packers and Rams are the same as Netflix's to a pixel. No other team
  was seen in week 12's look.

### Record

- It stands between the logo and the score, at the height of the middle of the score.
- It has the letters of the quarter and the play clock, one pixel further apart.
- It is centered on its place: a longer one grows to both sides.
- One that is too wide is squeezed sideways and keeps its height. This is new: our texts
  only get smaller as a whole today. Week 12 had only 6-4 on both sides, so this and the
  most width come from 12-2 and 11-3 in week 16. 6-4 and 8-6 had the same place and size
  in both weeks.
- Decided: a record with a tie, such as 10-3-1, is squeezed the same way into the same
  46 pixels. Its letters are then 0.6 as wide. It fits beside every score and logo.
- Its color is the team's color on the bar, made 40 lighter in red, green and blue.
- A record such as 12-2 leaves at least 16 pixels to every modern logo on the visitors'
  side and 8 on the home side, and 7 to the widest score.

### Record on a dark bar

Decided: where Netflix's faint color can hardly be read, the record is lighter, until it
reads as well as Netflix's own. All others keep Netflix's. One rule, by contrast:

| What | Number |
| --- | --- |
| Lighter than the team's color, usually | 40 |
| Too faint: contrast below | 2.0 |
| Then lighter, step by step, until the contrast is | 2.6 |
| Netflix's own contrast, Packers and Rams | 2.8 and 2.6 |
| What a black bar gets | 83 |

- The contrast is the usual one for texts on the web (WCAG), where 1 is no contrast. It
  is between the record's color and the average of the bar under it: rows 38 to 54,
  columns 145 to 189 and 702 to 746.
- The side with less contrast counts, so a team looks the same on both sides.

### What stays

The scores, the timeouts, the middle box and the bar's colors. The real scores do not
move either when there is a record.

### Helmets and 1998 logos

- Helmets leave at least 22 pixels to the record.
- Six 1998 logos come within 4 pixels of a record such as 12-2: the Seahawks, Broncos,
  Patriots, Giants, Jets and Panthers. On the home side the first three touch it, the
  Seahawks by 2 pixels.

## CBS

![CBS: real, ours today and ours planned](2026-12-31-scorebug-team-records/cbs.jpg)

All numbers are pixels of our plate, which is 814 wide and 116 high. One pixel of the
plate is one pixel of CBS's 1080p video.

| What | Today | Planned |
| --- | --- | --- |
| Record | none | bottom outer corner, as on CBS |
| Most logo height | 100 | 86.9 (-13%; CBS's own tall logos: about 84.5) |
| Most logo width | 128.5 | 128.5 |
| Middle of the logo, across | 73 and 740 | 73 and 740 |
| Middle of the logo, down | 57 | 49.4 |
| A tall logo, from top to foot | 7 to 107 | 6 to 92.85, where the record starts |

### Decided

The owner has seen the picture and approved it, with one change: modern logos 3 or 4 lower,
and no smaller for it. The picture shows it with that change.

1. The record is like CBS's: same size, look and place.
2. Nothing moves sideways, and the greatest width of a logo stays.
3. A modern logo shrinks only as far as it must, and less than CBS shrinks its own.
4. Modern logos are 3 lower than halfway between the top of the bar and the record.
   At 4 lower, seven of them would touch the letters.
5. With or without a record the logos are the same: they never jump. CBS does so too.
6. Helmets and 1998 logos stay exactly as today and only get the record.

### Logos

- One rule for all teams: at most 128.5 wide and 86.9 high, with the middle at 49.4.
- 20 logos get smaller, most of them by 13%. The other 12, such as the Jets', Bills' and
  Commanders', keep their size and only move up.
- No modern logo touches the letters of a record. The closest are the Bengals', Giants'
  and Lions', a quarter of a pixel away; their shadow lies under the letters.
- 4 lower, these touch: Bengals, Giants, Lions, Buccaneers, Jaguars, Falcons and Titans.
- The program rounds places to whole pixels of the screen. At some sizes of the game the
  closest logos then share a row of pixels with the letters.
- To a two-digit score 10 stay free, as today, and to the timeouts 10.

### Record

- Digits 14.6 high, on the line 107.45: from 92.85 down.
- The visitors' starts at 13.4 and grows to the right. The home team's ends at 801.75
  and grows to the left.
- The white of the scores, solid, with no box, strip or shadow behind it.
- Roboto Flex, which the program already has, in a setting of its own: weight 670, width
  105, size 32, letters closer by 0.02 of their height. None of the settings we have now
  is as close.
- It lies over the shadow of the logo.
- 10-3-1 is 54 wide and fits on both sides, 70 away from the timeouts.
- It stays in its place in overtime, on a kickoff and on a two-point play.

### Helmets and 1998 logos

- They reach down to 107, so the record lies on them, up to the full height of its
  letters.
- Helmets: 10-3-1 meets 31 of 32, and a short record such as 8-5 nearly all as well.
- 1998 logos: 10-3-1 meets 23 of 32 on the left and 24 on the right, 8-5 meets 13 and
  11. The Browns' is the worst.
- The Commanders, Texans and Titans have no helmet or 1998 logo. Their modern logo stands
  in, as large as today, so it can meet the record as well.

### Stays as it is

Scores, timeouts, down, clock, play clock and the team colors. CBS's short animation
after a touchdown, when the record fades and the logo grows, is left out.

## Fox

![Fox: real, ours today and ours planned](2026-12-31-scorebug-team-records/fox.jpg)

Decided: ours looks good as it is. Only the record is added, in Fox's own size, font and
place. No logo changes, and nothing else moves or changes size.

Measured on 38 real pictures. All numbers are pixels of our plate, which is 871 wide and
has the same scale as Fox's bar at 1080p.

| What | Today | Planned |
| --- | --- | --- |
| Record | none | in the row of the timeouts, between them and the logo |
| Its middle, across | - | 224.5 on the left, 646 on the right |
| Its height and foot | - | digits 14 high, as high as the timeouts; they stand on 163 |
| Its letters | - | Roboto Flex, narrow and bold |
| Its color | - | the white of the clock (250, 251, 250) |
| Its edge | - | a dark line, 1 wide and 73 % dark |
| Logos, scores, timeouts, clock, box for the down | - | as today |

### The record

- It is centered in its place, so a longer one grows to both sides.
- The gap to the timeouts is Fox's: 12 for 9-4, 10 for 3-10, 6 to 7 for 6-3-1.
- Our right timeouts are 1 pixel further right than Fox's. So the right record is too, to
  keep that gap. Its middle, height and foot are otherwise within 1 pixel of Fox's.
- None of our fonts has Fox's square digits. Roboto Flex, which the bar already uses,
  comes closest with a narrow setting of its own: size 14, weight 750, width 50, counters
  385, figures 680, and a gap of 0.08 of the height between the letters. Its "1" is
  1.5 wider than Fox's, so 11-1 is 3 wider.
- Nothing is behind the record but its dark line. That line is thinner and darker than the
  soft edge of our other texts.
- In overtime Fox has two timeouts instead of three, and no real picture shows a record
  with them. Decided: the record stays in its place (A in the picture).
- On a kickoff, an extra point and a two-point play it stays where it is. So it does while
  the box for the down closes. No real picture shows it while the box opens.

### What stays as it is

- Every logo. The record meets none of them: with a normal record the nearest one is 7
  away, with one like 6-3-1 it is 3 (the Chargers on the right).
- 1998 logos and helmets, as decided for all networks: they get the record in the same
  place and are adjusted later. The nearest 1998 logo is 16 away, the nearest helmet 21.
- The timeouts. Without a record Fox has them 25 to 28 further out, under the score. Ours
  stay, and the record's place stays empty.
- Fox's team color behind the timeouts is not copied. The record is in the same place there.

### 10-3-1, the longest record

Decided: it keeps the normal size. It fits, but it is close to everything: 3 from the
timeouts, 1 from the Chargers on the right, 2.5 from the Eagles on the right, and 3 from
the Giants and the Browns on the left.

The owner has seen the picture and approved it as drawn. Two things stay as they are
coded: two timeouts in overtime, and the right-hand one going dark first on both sides,
as on Fox.

## NBC

![NBC: real, ours today and ours planned](2026-12-31-scorebug-team-records/nbc.jpg)

Measured on 24 real pictures, 21 of them with records. All numbers are pixels of our
plate, which is 962 wide and 140 high. One pixel of the plate is one pixel of NBC's 1080p
video.

| What | Today | Planned | NBC |
| --- | --- | --- | --- |
| Foot of the short names | 79 | 74 | 74 |
| Top of the short names | 52 | 47 | 45 |
| Height of their letters | 27 | 27 | 29 |
| Record | none | under the name | under the name |
| Its digits, from top to foot | - | 78 to 91.75 | 78 to 91.75 |
| Its edge: left team, right team | - | ends at 273, starts at 691 | the same |
| Logos, scores, timeouts, arrows, box for the down | - | as today | - |

### Decided

1. The short names go up to the line of NBC's own, so there is room for the record.
2. The record goes under the name, in the same size, font and place as NBC's.
3. Nothing else changes: logos, scores, timeouts, arrows and the box for the down.
4. Helmets and 1998 logos stay exactly as today and only get the record.
5. Without a record, as in week 1, the names stay up and the record's place stays empty.
   NBC's own go back to the middle then.

The owner has seen the picture and approved it as drawn.

### The names

- They go up 5, from 79 to 74. NBC's own go up 7, from 81 to 74: without records they
  stand 2 lower than ours.
- NBC's letters are 29 high and ours 27, so ours are 7% smaller. That stays. With the
  foot on NBC's line, the gap between name and record is NBC's too: 4.

### The record

- Digits 13.8 high. The left team's ends at the edge of the name that is next to the
  score and grows to the left. The right team's starts at that edge and grows to the
  right.
- On the left it ends 1 past the edge of the name, as NBC's does.
- Nothing is behind it: no box, strip or shadow.
- Roboto Flex, which the program already has, in a setting of its own: size 36, weight
  800, width 140, counters 520, and a gap of 0.16 of the height between the letters. The
  closest one we have now, that of the down, has digits about 10% too wide.
- Color: the white of the names with some of the team's color in it. One rule for all
  teams: 28% of the light tint that the bar's arrows already have.
- On NBC's white bars (Bills, Rams, Bengals) names and records are dark, and the record
  is a little darker than the name. Ours has no white bars, so its records stay light. On
  the Saints' gold bar the record is the hardest to read.
- It stays in its place in overtime, on a kickoff, an extra point and a two-point play.

### Does it fit?

- Yes, everywhere, also 10-3-1, which is 67 wide.
- Modern logos: the Jets on the right come closest to 10-3-1, at 13. Next are the
  Patriots, at 20, and the Chargers, at 21.5. With 10-3 the closest is 34 away.
- 1998 logos: at least 44 away. Helmets: at least 51. They meet no record.
- The arrow beside the name ends above the record. The box for the down starts 13 below it.
- Under a name of two letters 10-3-1 reaches past the name, toward the logo: 6 to 9 under
  GB, KC and TB, and 14 under SF, the narrowest.

### Why ours looks smaller on the sheets

- The bars are the same size. On `nfl-vs-ours.jpg` ours is drawn 0.3% smaller, 3 pixels of
  800, in two of the three pairs: that sheet counts the empty edge of our picture as part
  of the bar. On `2026/nbc.jpg` it is 0.1%.
- What one sees is the letters: our names are 7% smaller than NBC's.

### What still differs from NBC

- The record is within 0.2 of NBC's place and height. Our "1" is wider than NBC's, so a
  record with a 1 can be wider: 10-3 by 1, 1-1 by 3, 1-4-1 by 3.5. All others are within 1.
- The names on the right start 1 further right than NBC's, as today.

## Prime

![Real, today and planned](2026-12-31-scorebug-team-records/prime.jpg)

All numbers are pixels of our own picture of the bar, `prime.png`, 893 wide. One of its
pixels is exactly one pixel of the broadcast. Measured in 14 games, weeks 2 to 15. It all
counts for the league's own version too, which only has other words.

| What | Today | Planned |
| --- | --- | --- |
| Modern logo on the right, its middle | 804, 47 | 794, 47 |
| Modern logo on the left, its middle | 88, 47 | 88, 47 |
| Modern logo, at most | 150 x 95 | 150 x 95 |
| Tag, top and foot | none | 63 and 86 |
| Tag on the left, its outer edge at the top and foot | none | 130.0 and 138.7 |
| Tag on the right, its outer edge at the top and foot | none | 762.7 and 753.9 |
| Wide tag | none | 16 more, outward |
| Record, height of the digits | none | 12.9 |
| Record, row it stands on | none | 81.8 |
| Record, its middle, left | none | 156.5, on the wide tag 147.6 |
| Record, its middle, right | none | 737.5, on the wide tag 744.5 |

### Logos

- The modern logos on the right move 10 pixels to the left. Of all shifts, this one
  brings ours best onto the real ones, measured with the ten teams on the right whose
  logo is also ours.
- Prime gives each team its own size and place, so one shift cannot fit them all. This is
  how far the middle of ours is then from the real one, to the right (+) or left (-):

| Team | Off | Team | Off |
| --- | --- | --- | --- |
| Rams | 0 | Packers | -4 |
| Texans | -2 | Bears | -10 |
| Cowboys | -2 | Browns | -11 |
| Steelers | -3 | Bills | +15 |
| Ravens | +3 | Chargers | +18 |

- In height they are off by 17 at most, the Chargers. Ours are between 0.73 and 1.16 times
  as large as the real ones.
- The Jets' logo is a word and has its own place, 791.5, which stays. The real GIANTS
  word is at 801.5.
- The logos on the left, the helmets and the 1998 logos stay as they are.

### Tag

- It lies on top of the logo, in the lower corner beside the score. Its inner edge is the
  edge of the logo's place, its outer edge is slanted. Both sides mirror each other,
  to a pixel.
- It is the same for every team: almost white, and 90% solid, so a little of the logo
  shines through. Only that makes it look reddish or bluish.
- Within about 20 pixels of the score it gets darker, more at its top than at its foot,
  and a little more see-through, down to 73% solid.
- It has two widths and does not grow with the text. The narrow one is for records such
  as 3-2. The wide one is for records with a tie, such as 5-2-1.
- It is at the same place on a kickoff, on a two-point play and in overtime.

### Record

- It is centered on the tag, in the color in which our bar writes the down for that team.
- Its letters are those of the clock, but lighter: the same font file at weight 650, not
  750. The gap between them is 0.085 of their height.
- Every record that 17 games can give fits. 10-3-1 is 48.5 wide and has 53 on the wide
  tag; the widest, 4-3-10, is 52.5.

### What the tag covers

Of what shows of the picture, on average and at most:

| Picture | Narrow tag | Wide tag |
| --- | --- | --- |
| Helmets | 2%, Browns 4% | 5%, Browns 9% |
| 1998 logos | 1%, Jets 6% | 3%, Vikings 14% |
| Modern logos, left | 1%, Giants 5% | 3%, Giants 10% |
| Modern logos, right | 3%, Eagles 11% | 5%, Eagles 16% |

### What stays

The scores, the timeouts, the middle box and the bar's colors.

### Decided

- The record always has the team's own color, the one of the down. A few light colors are
  hard to read on the tag, and the Saints' gold cannot be read. That stays so.
- Records with four characters are as on Prime: 12-1 on the narrow tag on the left, 2-11
  on the wide one on the right.
- The Jets' logo keeps the rule the code already has for every very wide logo: it shows
  whole, in the middle of its place, and does not slide.

## ESPN

![ESPN's score bug, ours today and planned](2026-12-31-scorebug-team-records/espn.jpg)

ESPN's record is small white text in the bottom outer corner, on a see-through dark
rectangle with a thin light line along its top. Ours gets exactly that, on both sides, and
our modern logos move to where ESPN's are.

| What | Today | Planned |
|---|---|---|
| Record | none | white digits 13.5 high, standing on row 95 |
| Record, away | none | starts at 15, a longer one grows to the right |
| Record, home | none | ends at 973, a longer one grows to the left |
| Dark rectangle | none | from row 78.5 to the bar's lower edge at 99.3, 96 wide |
| Light line on its top | none | from row 75.4 to 77.7, 98 wide |
| Modern logo, away | middle at 104, 51 | middle at 106.5, 54.3 |
| Modern logo, home | middle at 879, 51 | middle at 876.5, 54.3 |
| Size of the logos, scores, timeouts | as they are | as they are |
| Helmets and 1998 logos | as they are | as they are |

All numbers are pixels of our picture of the bar, which is 984 wide and 107 high.

**The rectangle** is black. It is darkest at the outer end, where about a quarter of the
bar's light is left, and fades evenly to nothing at 104 pixels from the end of the bar.
What is very bright under it, such as a white logo, gets less dark, as on ESPN. Its team
color is only the bar showing through.

For the code: `after = before * (1 - a) / (1 - 0.78 * a * before)`, with each color from 0
to 1, and `a` going from 0.89 at the outer end to 0 at 104.

**The line** has the team's color, as the bar has it at its outer end, laid on as light.
It is at full strength up to 40 pixels from the end of the bar and is gone at 106. Over a
logo it is weaker and gone at 82.

Both start 7.5 pixels from the end of the bar. They have the same size for every record,
and the two sides mirror each other. Only the record itself does not quite mirror: 15
pixels from the end on the left, 11 on the right.

**The record** has the white of the scores and no shadow. The closest font we have is
`WIDE`. Its dash is half as long again as ESPN's, so the dash comes from `FLEX`.

**The modern logos** all make the same move: 3.3 down, and 2.5 toward the middle of the
bar on both sides. Measured on 23 real logos, ours are then typically 0.3 from ESPN's
place, and 0.8 at most (the Commanders'). Today they are typically 4.3 off. Their size
and the part of the bar they show in stay.

The Jets keep the rule for very wide logos: sideways they stay where they are, in the
middle of the logo's place, and they only go 3.3 down. Their word ends right above the
record.

**Order:** the logo, then the line and the rectangle on top of it, then the record.

**Without a record** there is no rectangle and no line either, as on ESPN in week 1.

**Kickoff, extra point, two-point play and overtime:** ESPN shows all of it the same way.
The tab of a two-point play is above the bar, 75 pixels away from the line.

**Long records:** `10-3-1` ends 69 pixels from the end of the bar, still on the rectangle
and far from the timeouts, which start at 259. Over a white logo its last digit is hard to
see: on the left for the Chiefs, Packers, Raiders, Rams, Steelers and Titans, on the right
for the Browns, Packers and Titans.

**What is covered:** the record covers at most 3% of a modern logo (the Eagles'), and the
rectangle lies over 5% of most, 13% at most (the Colts'). The Jets' logo stays 44 pixels
away from the scores and timeouts, and all others at least 64.

**Helmets and 1998 logos** stay as they are. The record covers at most 1% of a helmet and
2% of a 1998 logo. The rectangle lies over 9% of a helmet and 4% of most 1998 logos, 14%
at most (the Vikings' on the right).

### Decided

- Ours is a copy of ESPN's: white text on its see-through rectangle, same size, font,
  shape and place.
- Our modern logos move to where ESPN's are. Their size stays.
- Helmets and 1998 logos only get the record added and do not move.
- Nothing else moves.

## World

![World feed: the real one, ours today and ours planned](2026-12-31-scorebug-team-records/world.jpg)

Measured on 28 pictures of 31 teams, weeks 2 to 15. All numbers are pixels of our plate,
for the visitors; the home team's are 355 further right. All of it counts for the NFL's
version and for the PNFL's, which are the same bar.

| What | Today | Planned |
|---|---|---|
| Record | none | middle 292.8, from row 31.6 to 49.8 |
| Record, size | none | digits 18.2 high, at most 47.5 wide, white |
| Short name, middle | 339 | 354 |
| Short name, size | 28.5 high, all of them fit | 30.5 high, at most 72.5 wide |
| Logos, middle | 205 | 191: 14 further left |
| Logos, size | at most 156 wide and high | the same |
| A logo that is a word | 146 wide, from 139, middle row 37 | 137.4 wide, from 135, middle row 35 |
| Timeouts, first place | 290 | 278: 12 further left |

**The record**
- It stands between the logo and the short name, in white, with nothing behind it.
- It is centered on a place of its own: a longer one grows to both sides.
- It has the feed's size and spacing. The closest of our fonts is RobotoFlex, in one new
  setting that is a little lighter than those we have.
- It stays where it is in overtime, on a kickoff and on a two-point play.
- Without a record its place stays empty, and nothing else moves.

**The short name**
- It moves 15 to the right and its letters are 2 taller, as on the real one.
- Every name is centered on one place, as on the real one. So names of two letters end
  about 9 earlier than those of three.
- Our short names stay as they are: NY and LA, where the feed has NYG, NYJ and LAC.

**Long texts**
- The feed makes a text that is too long narrower, and never lower. Ours does the same
  here: WAS gets 14 percent narrower, 7-4-1 16 percent and 10-3-1 28 percent.

**The logos**
- One rule for all teams: as large as today, and 14 further left. Then 24 of the 30
  logos end within 2 pixels of the real ones.
- A record such as 5-6 has 5 free pixels to the widest logos. One with 10 wins or a tie
  touches ten of them, as the real Lions' does.
- A logo more than 2.5 times as wide as high, now only the Jets', has a rule of its own,
  the same on both sides. It is 94.09 percent of today's size, starts exactly at the
  left edge of its team's part, and is 2 higher than today.
- Helmets and 1998 logos stay as they are, and the record does not meet them.

How far the record is from the Jets' logo, at the closest row:

| Record | Distance |
|---|---|
| 2-6 | 5.3 free |
| 10-3 | lies 0.5 on the end of the S |
| 10-3-1 | lies 0.8 on the end of the S |

**The timeouts**
- Two things move, and always together: the whole picture `world_timeouts.png`, 12 to
  the left, and the places in the bar's entry, from 290 to 278 and from 645 to 633.
- The marks in the picture are then at 283 to 372 and at 638 to 727, and their rows
  stay. What becomes free at its right edge is black.
- Nothing of the old ones can stay: this plate has no dark timeouts. A used one is not
  there at all, and neither the plate nor the picture of the team colors has a trace of
  them.
- If only one of the two moved, the marks would be cut off.

**What stays:** the scores, the arrow, the clocks, the league's logo and the tab of a
two-point play. Nothing new meets them.
