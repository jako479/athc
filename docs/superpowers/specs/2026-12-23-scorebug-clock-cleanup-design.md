# Scorebug clock cleanup

## Why

The scorebug's clock has guesses and timers that stand for nothing in the game. Five of
them go, the kickoff's last. This is for the scorebug as it is today, the one that reads
the two clocks on the field. The option to show the scorebug on the scoreboard goes too,
the scorebug makes way for the game's injury message, it knows overtime, and it shows
what each network shows where a play has no down.

## Goals

1. **No cap on a play.** Today the count stops after 20 game seconds of a play
   (`LONGEST_PLAY`). It keeps counting down instead. The next scoreboard or field clock
   corrects it if it was wrong.
2. **No overdue test.** Today a last tick older than 1.625 game seconds is ignored at
   the snap (`OVERDUE`). If the field clock ticked since it came back, the count simply
   carries on from that last tick. A clock that never ticked still starts with the play.
3. **No timer after the play report.** Today a scorebug at the top stays away for one
   second after the report goes (`REPORT_KEPT`). The report turns it off, and nothing
   but the game going on turns it back on. It comes back on the field after the next
   scoreboard, or when the clock is back on the field.
4. **No timer for an unreadable play clock.** Today the last play clock stays for 1.5
   seconds while it cannot be read (`PLAY_CLOCK_KEPT`), then goes blank. Instead it is
   counted on from when it last changed, at the known pace, never below zero. If it was
   not read since the clock came back on the field, or the pace is not known yet, it is
   blank at once.
5. **Never on the scoreboard.** Today the scorebug can be shown on the play-calling
   screen, the one with the scoreboard ("show on the scoreboard", Ctrl+Alt+A). "It just
   doesn't look right there." The option, its shortcut and its message on screen go, and
   the scorebug always stays away on that screen. A settings file that still has the
   old entries loads without an error, and they are ignored.
6. **Make way for the injury message.** When a player is injured, the game shows a
   message in the bottom right corner of the picture, with his name in blue or in red.
   Today a scorebug at the bottom covers it. It stays away while the message is up and
   is back as soon as the message is gone; there is no timer. A scorebug at the top is
   not in its way and stays. This mirrors how a scorebug at the top makes way for the
   play report.
7. **A kickoff counts from the kick.** Today the count starts a fixed 2.5 game seconds
   after the field clock leaves (`KICKOFF_DELAY`). It starts at the kick instead: the
   first frame, after the field clock left, in which 6 % or more of the picture changed
   since the frame before. The picture is the game picture in game coordinates, rows 60
   to 400, in gray; a pixel has changed if it differs by more than 25.
8. **Five seconds later in two-minute time.** In the game's two-minute time the count
   starts 5 game seconds after the kick, at the known pace: "Just use 5 seconds." The
   catch is not detected. Two-minute time is the game's own test: 120 seconds or less on
   the game clock, in the 2nd quarter, the 4th quarter or overtime. 121 seconds is not,
   and the 1st and 3rd quarters never are.
9. **No timer for a kick that is not seen.** The count then does not start, and the next
   scoreboard or field clock sets the time right.
10. **Know overtime.** The game draws a box around the quarter that is played. In
    overtime none of the four has it: the box is around the letters OT of the word
    TOTAL, right of the 4. The quarter read knows overtime by that box, and the four
    quarters read as before. So the two-minute rule of goal 8 holds in overtime too.
11. **Show overtime as each network does.** Each of the seven score bars writes OT where
    its quarter is, in the size and place of a real 2026 overtime picture of its
    network, and with that picture's timeout marks. "Document first": each network's
    document in `docs/images/scorebug/2026/` gets the real overtime example with ours below, and
    `docs/design/scorebug-new-season.md` lists overtime among the examples to collect. Netflix had no
    overtime, so its document says so and its OT follows its own quarter text.
12. **A down that cannot be read is no kick.** Today a scoreboard whose down is not
    read is taken for a kick: a kickoff, or with GOAL an extra point. But "a kickoff
    does not have a down listed at all": its place is plain green, and so is an extra
    point's. So a scoreboard is a kick only if the down's place is empty. A down that
    is there but cannot be read is an ordinary play.
13. **Know every play report.** The longer a play report, the lower its two buttons, and
    today they are not looked for low enough: 8 of the 287 reports in the two
    recordings, each of 11 lines or more, are missed. A scorebug at the top then stays
    on the report, and the count does not stop. They are looked for from where a report
    of one line has them to where one of 21 lines has them; the longest seen has 13.
14. **Know the injury message under the player's controls.** Today a button of YouTube's
    controls on a corner of the box hides the message from the scorebug, which then
    comes back over it. While the play report is up, the black edge of the box in both
    lower corners is enough, whether the controls came up before the message or after.
15. **Show what each network shows without a down.** A kickoff, an extra point and a
    two-point play have no down, and today most bars leave an empty box there. The
    reader tells the bars which of them comes, and each bar shows what its network
    shows in real 2026 pictures.
    On a kickoff and an extra point: CBS a gray box with its name, ESPN its name on a
    dark tab, Netflix its name in red, FOX and NBC no box at all, the world feed the
    week. Prime has a blue banner with the name of its show over its mark and the
    down's box. "Show Friday night lights. Lights is on the bottom row." So ours says
    FRIDAY NIGHT above LIGHTS, in Prime's own blue and in letters like Prime's. "For
    the others, just match."
    On a two-point play: CBS and NBC write 2-PT ATTEMPT where the down was, FOX 2PT
    ATTEMPT and Prime 2-PT TRY, smaller where the words do not fit the down's place.
    ESPN keeps its name. The world feed keeps the week:
    "We're not going to put 2 point try for the 2 point for road feed instead of week
    16".
    No 2026 Netflix game has a two-point play. Until a real picture is found, ours
    writes 2-POINT PLAY ATTEMPT there if it fits the place, otherwise 2-POINT TRY.
    After going through the pictures the owner changed seven looks, and Netflix "looks
    great". NBC: "center the down when the play clock is not shown", which is the
    quarter in its circle, and "increase a lot the size of the 2-point attempt text
    and any other text we show in that panel at the bottom. ... At least 1 whole
    point, maybe 1.5. As long as the height fits." FOX: "take off the prepended 0 when
    there's under a minute left". CBS: "only show the red when the play clock is
    shown". ESPN: "We're missing the bar on ESPN that shows 2-point attempt. ... Just
    copy theirs. And it only shows when it's a 2-point attempt." The world feed: "we
    need the 2-point conversion bar pop up above the team", the team with the ball.
    Prime: "Add the Amazon Smile logo when the play clock is not shown".
    Then, on the two tabs: "I believe it would be on the right for a 2-point that LA
    is doing. So that needs to be on each side too"; ESPN's "border should have a
    flare of color from the team it's over"; the world feed's has "to use the colors
    from the team it's over". And on FOX's box: "their play clock is always on an
    angle, so italicize ours"; "when there's 5 seconds left, they switch to the red
    letter with white border. I want us to do the same thing"; "the red text is after
    the colon, so don't do the colon"; "they have a pretty light red. So lighten it
    like theirs, but not quite that light. Maybe between red and what they are
    using"; and its text "as big as we can where it fits with having proper spacing
    still between 2 point and the clock ... Try like 22.8." Larger always means the
    size alone: "not changing to a different font."
    And last, on the world feed: its tab's words "by 0.5" larger and the tab in "a
    darker shade ... more like the darker shade at the bottom of the Seattle team's
    region showing their score"; and its quarter, time and play clock: "try bolding
    the text and increasing the size 0.5 ... I've always thought that was smallish."
    On Prime: "center the smile logo vertically in that region."
    And the final ones: "Increase the size of the world text again by another ½ point
    for quarter, time, and play clock. Increase the size of the team abbreviation next
    to the score by a half point. When we're not displaying down and distance, dim the
    brightness of the text (e.g. Week) to an off-white like theirs. Keep it as is for
    down and distance. For NBC, you went a little too far with the font size. Reduce
    the font size by 0.5, maybe 1 - whichever is closest to their size."
    Document first, as for goal 11: each network's document gets its real examples
    with ours below.
16. **Two bars in two versions.** "duplicate the Prime and World styles. The current
    two are PNFL flavored. I now want the original to go along with PNFL. The others
    all remain as they are which is the NFL version. The order should go NFL version
    followed by PNFL version when cycling. The new copy of World should use the NFL
    logo. See if you can find an authentic larger NFL graphic of that original icon
    and shrink it for that logo, so that we have a full size available as needed.
    Otherwise, grab it directly from the images we have. Make sure it's the same
    graphic if you find one. And finally, for NFL version of Prime, change the text to
    "Thursday Night Football" from "Friday Night Lights". For the PNFL version, change
    the TNF to FNL. Same font/styling they use, so copy the F from TNF to the F of FNL
    and manipulate FNL graphically as needed. Then it will go with the Friday Night
    Lights text. We are leaving "PNFL" when no down or distance in both versions of
    World."

## Not in this change

- `PAUSED_AFTER`, `SNAP_AFTER` and the movement check `_is_moving` stay as they are.
- Everything for the scorebug without field clocks.

## Approaches

- Goals 1 to 3 and 5 are plain removals; there is one way to do each.
- Goal 4 had two: go blank at once, or count on. Counting on was chosen, from "why
  doesn't it just calculate when the next tick should go and lower it"; going blank is
  the fallback when it cannot count.
- Goal 6 is done like the other screens, by pictures of a part of it: the two lower
  corners of the message's box. Only what is dark in them counts, because the text, the
  height, what shows through the box and the field beside it change with every message.
- Goals 7 to 9 follow the kickoff research: on 47 kickoffs in five games, sun and wet,
  the picture changed by 0.6 % at most standing still, 2.2 % at most during the run-up
  and 11.1 % to 40.8 % at the kick, so 6 % was right 47 of 47. The picture is cut the
  way the other reads cut it, so the measure holds at every player size.
- Goal 10 had two: compare the word TOTAL with a picture of it with the box, or measure
  the box's top and bottom edge against the green around the word. The edges were
  chosen: a picture cut from YouTube is blurred, and the edges only get clearer in a
  sharper picture. On 41 captured overtime scoreboards the edges are 51 to 94 brighter
  than the green, and on 1,504 scoreboards of the two recordings 18 at most, each at
  five player sizes and in the tests' bad stream; the limit is 35. Overtime is only
  looked for when none of the four quarters is clear, which never happened on those
  1,504. That is a real safeguard: the review brought a misplaced regular scoreboard to
  49, where its quarter was still clear, and overtime in a worse stream down to 25,
  where it reads as unknown.
- Goal 12 had two: any bright spot in the down's place, or the down's right column of
  dots, which every down from 1 to 4 has lit. The column was chosen: in a bad stream
  the letters beside the down's place leave spots as bright as a faint down, but they
  even out over the column. Its average is measured against the green around it. On
  every scoreboard frame of the two recordings it is 1.6 at most without a down and 19
  or more with one, at three larger player sizes 0.7 at most and 12 or more, and in a
  bad stream 1.4 at most and 6.1 or more; the limit is 4.
- Goal 13 had two: look for the buttons all the way down the picture, or down to a
  fixed row. All the way down takes a penalty to accept or decline for a report: its
  two buttons match at up to 0.76 and a report's at 0.79 and up, too close to tell
  apart by the match. They start at row 335, so the area ends at row 324, one line of
  text above them, which leaves room for a report of 21 lines.
- Goal 14 had two: keep the last answer while the picture stands still, or know the
  message by what the controls leave free. The second was chosen, because it also holds
  when the controls were up first. The buttons lie on the inside of a corner and leave
  the black edge of the box mostly free, so only the edge is compared. A dark end zone
  has such an edge too, 0.73 at a kickoff, so the edge counts only while the play report
  is up. There it matches at 0.88 and up on all nine messages, at 0.73 and up on eleven
  screenshots with YouTube's controls over one, and at 0.31 at most on the other 11,090
  frames with a report.
- Goal 15: the names of CBS, ESPN and Netflix and Prime's banner are pictures cut from
  real broadcasts, like the plates. Prime's own letters were taken off its banner, and
  its thin lines drawn again where they were. Ours are written in our own font, set as
  heavy, slanted and narrow as Prime's, with its letters closer together: at Prime's
  height of 18 pixels, Prime's words THURSDAY NIGHT and FOOTBALL come out 184 and 107
  pixels wide in it, against Prime's 184 and 105. The kind of play reaches the bars as
  one more value of the display, set at each scoreboard.
- Goal 15, the two-point play: the game's scoreboard is the same before it as before an
  extra point. But the score screen lists kicks then, and each team has a button for
  two-point plays, the visitors' at the top and the home team's at the bottom. A team
  that presses its own gets its other plays, and its button is for the kicks again. So
  the button of the team with the ball tells the two apart, read as a picture of its
  words on every frame of the score screen, once that screen has told who has the
  ball. It is looked for from where the scoreboard puts the game, also while the score
  cannot be read. The other team presses its own as well, to choose a defense, so that
  one says nothing. The words for a two-point play are written in the down's own place
  and letters, smaller where they do not fit.

## Known consequences

- Overtime was read on one game only, 49W7 Redskins @ Packers on YouTube. No recording
  has a kickoff in overtime's two-minute time, so that case is tested with made-up time.
- In overtime the plain text says OT, a wording chosen without the owner.
- What the six real overtime pictures show, measured against each network's own quarter
  text: on CBS, FOX, NBC and ESPN the letters OT are as high as the quarter's digit; on
  Prime 0.83 of it, in the middle of its height; on the world feed as small as the ND of
  2ND. FOX has two timeout marks for each team then, 12 and 27 pixels of its bar further
  right than its first usual one, and no third. The others keep their three marks.
- One picture of each network settles no more than that. Not settled, and left as in the
  four quarters: which of FOX's two marks goes dark first, and whether FOX's marks move
  because it is overtime or because no team records show in that picture.
- Netflix's OT is not taken from a real picture: it is as high as its quarter's digit.
- With the playoff rule the game gives three timeouts in overtime. FOX's overtime bar
  has two marks, so three left and two left look the same there. Open.
- Overtime is sudden death: its first score ends the game, and the RESULTS screen is
  not read. So a score in overtime is never shown, as before.
- At a few of the very smallest sizes FOX's two marks run into one, as its three usual
  ones do there.
- The first kickoff of a game is not counted, as before: the pace is only known once the
  clock on the field has run.
- A down is told from none by one column of dots. Anything else in the down's place
  would not be seen; nothing else was ever there on the two recordings.
- Open: in a bad stream the word GOAL is mostly too faint to see, so an extra point is
  taken for a kickoff there, as before.
- A stream paused just before the snap makes the count jump by the length of the pause,
  until the next scoreboard. Telling a pause in a stream is a later task.
- Anything that hides the field clock and is not a play is counted like a play for as
  long as the picture moves, until the next scoreboard or field clock.
- A play report of more than 21 lines is not known, and a penalty to choose whose
  buttons sit higher than in the six seen is taken for a report. Neither was seen.
- A two-point play is known once the team with the ball has pressed its button. Until
  then it is taken for an extra point. A button that is being pressed says nothing, so
  the play keeps what it was: an extra point on the way to the two-point plays, a
  two-point play on the way back to the kicks.
- Words for a two-point play that are too wide for the down's place are written
  smaller, 6 % at a time. CBS's 2-PT ATTEMPT is at 0.88. Prime's and Netflix's fit.
- The text in NBC's box is 19.5 high, where it was 19 at first and 20.5 in between,
  which was too large. NBC's own letters there measure 16.6 of our pixels, ours 19.2
  at a size of 20 and 18.9 at 19.5, measured the same way on 18 real pictures, so
  19.5 is the nearer of the two sizes the owner named. Its 2-PT ATTEMPT is as high,
  where it was 12.3. It is 254 wide and a down has 170 between the arrows, so each
  arrow moves 43 further out for it, as NBC's own stand further apart there. They
  move for a two-point play only: a down too wide for the room between them, such as
  4TH & GOAL, is still written smaller to stay between them, 15.2 high.
- In the last minute FOX's time has no minutes: :25, not 0:25. The other bars keep the
  0.
- While no play clock shows: CBS's red square is covered with the black beside it;
  NBC's quarter is in the middle of its circle, below its clock, and the line that
  parts it from the play clock is covered; Prime has its mark in the play clock's
  place, cut from its real kickoff and moved up 7 rows to the middle of that place.
- ESPN's tab is its own picture, cut from the one real two-point play, where the
  visitors had the ball: 327 wide and 41 high on its bar of 984. It is nearly black,
  with the team's color in a line along its top, a glow in its corners and two rows at
  its foot; the light lines at its two ends are gray. It is kept as three pictures:
  the tab in gray, where the team's color goes, and its words. Above the home team it
  is as far from the other end of the bar and turned around, but for its words. No
  picture shows that side, nor any color but Buffalo's blue.
- The world feed's tab is drawn: as wide as the team's part of the bar and 42 high,
  with 2-PT CONVERSION in the bar's own letters, 19.5 high. Measured on its two real
  pictures: it has no border, and its upper corners are round, 10 of our pixels. Its
  shade is the owner's: it is plain, as dark as the lower half of the team's part of
  our bar, which is 0.72 of the team's color and is read from the bar's own picture.
  The real one is 0.85 of the team's color as its bar shows it, and a fifth darker at
  its foot. Both real pictures have it above the visitors; "it should be on the left
  if Seattle's doing it and on the right when Denver's doing it". The week stays in
  its box.
- The world feed's quarter, time and play clock are in the bold of their own
  typeface and 31 high, where they were semibold and 30. Its team names beside the
  scores are 28.5 high, where they were 28.
- The world feed's week is off-white, (226, 233, 237), where a down stays white. The
  real feed's WEEK letters are (210, 228, 239) and its down's (232, 244, 252), measured
  the same way; ours is as much dimmer than our white. It is not bold, as a down is:
  it has the bar's own semibold letters.
- There are four styles where there were two, in this order when cycling: `prime`,
  `prime_pnfl`, and at the end `world`, `world_pnfl`. The first of each pair is the
  bar as the NFL has it, the second the PNFL's version; the two share every setting
  but the league's marks. The names are in one place in `bars.py`. A settings file
  that says `prime` or `world` now gets the NFL's version.
- Prime's banner says THURSDAY NIGHT FOOTBALL in Prime's places: laid over the real
  banner, both rows are as wide and stand where Prime's do. The PNFL version says
  FRIDAY NIGHT LIGHTS, as before.
- The PNFL version of Prime has FNL for TNF. It is a picture laid on Prime's bar, made
  from Prime's own mark: the F is Prime's F moved to the front, the N its N, and the L
  is the F's stem with the F's top arm as its foot. Each is moved by whole pixels
  only, so the three have Prime's edges, its slant of 0.215 of a pixel a row and its
  shading, which darkens toward the right end of the mark. The inside of the L has
  one shading all through, the stem's, so its foot and stem are one piece: "You made
  it look like two pieces. An I with a square sticking off it." On a kick the banner
  covers it, as it covers TNF.
- The world feed's shield is drawn from the NFL's own picture of it, an SVG from the
  NFL's site; Wikimedia Commons does not have it. It was only read as text, and its
  five paths drawn at 697 by 959, as `nfl_logo.png`; the PNFL's logo is
  `pnfl_logo.png`: "underscore logo those". Laid over the shield in all 39 real
  pictures of the
  world feed it is 0.92 to 0.98 alike, 0.97 in the middle: the same outline, eight
  stars, football and letters. The feed shows only the shield's white; where the
  NFL's is blue or red the bar shows through, 3.8 of 255 lighter than the bar beside
  it. So ours keeps only the white. It is 66.7 high with its middle at (66.6, 37.3),
  measured on the real pictures; the PNFL's logo stays 66 high at (67.5, 37).
- Both versions of the world feed write PNFL or the week where no down shows.
- A tab makes the picture higher and leaves the bar alone. The bar is drawn first, and
  its rows are the same with and without the tab, pixel for pixel. The window is
  placed by the bar's rows, so the bar stays where it is at the bottom and at the top
  of the game. With nobody known to have the ball there is no tab.
- The text in FOX's box is 22.8 high: the down, the two-point words and the play
  clock alike, in the letters they had. At that size 2PT ATTEMPT ends 7.5 pixels
  before the play clock, a third of the text's height, where FOX's own has a third at
  most. At 23 it is 5.4 pixels, and at 23.2 the words no longer fit.
- FOX's play clock leans 10 degrees to the right, colon and all, as measured on 20
  real pictures; the down beside it stands upright. The letters are the same, with
  the font's own slant.
- From 5 seconds down the digits of FOX's play clock are red with a white edge; the
  colon stays white. The red is (225, 54, 64), halfway from a plain red, (255, 0, 0),
  to the light red measured in FOX's own digits, (195, 108, 128). The edge is as wide
  as the line around FOX's digits, 0.06 of their height, and lies inside the digit, so
  nothing moves.
- FOX's real play clock is not red. Of 17 pictures at 12 seconds or less, two of the
  three at :05 have outlined digits that let the box show through, which looks light
  red on a red team's box and blue on a blue one; all the others are plain white, also
  at 4, 2 and 1. Whether that is a steady look or a short flash is not settled. FOX's
  digits are also 8 % larger from 5 seconds down; ours keep their size.
- Where GOAL cannot be read, as in a bad stream, an extra point is taken for a kickoff,
  and so is a two-point play.
- Netflix's words for a two-point play are not from a real picture. At the height of
  its down, 2-POINT PLAY ATTEMPT is 1.75 times as wide as the down's place, so 2-POINT
  TRY stands there, in capitals, in the letters of its down.
- A down that is there but cannot be read is no kick: the bars then look as before.
- The game has no play clock on the field before a kickoff, an extra point or a
  two-point play: none before all 18, 6 and 3 of the two recordings, and one before all
  262 ordinary plays that had the game clock there. So the scorebug shows none then, on
  any bar, while the networks mostly do. In the documents ours has the real picture's
  play clock, to compare the look.
- One picture of each does not settle these, so they are not copied: FOX's team color
  behind the timeouts on an extra point, and the world feed's Crucial Catch logo in
  October.

## Tests

The tests of the removed limits are replaced by tests of the new behaviour, with a case
at each boundary and one past it:

- the count at 19, 20 and 21 game seconds of a play;
- a clock that ticked, then the snap just before, at and well after one more second;
- the report still counting long after it went, and over at the next scoreboard or
  field clock;
- the play clock just before and at its next counted second, at zero, never read, and
  with the pace unknown;
- the scorebug staying away on the scoreboard, and a settings file with the old entries
  still loading;
- the injury message known on real frames of both colours at each player size, in a bad
  stream and with a yard line or number beside it; no other real frame taken for one;
  and the scorebug hiding at the bottom and staying at the top;
- the kick: a change just under 6 % and one at 6 %, a pixel that differs by 25 and by
  26, and a change at the first and last row of the compared picture and one row past
  each; real pairs of frames around a regular kick, an onside kick and the busiest
  run-up, at each player size;
- two-minute time at 120 and 121 seconds in each quarter and with the quarter unknown;
  the count just before and at its start, 5 seconds after the kick; and nothing counted
  without a kick, however long;
- overtime read on three real overtime scoreboards, with the score and the clock, at
  each player size and in a bad stream; no real scoreboard of the four quarters taken
  for overtime, at each size and in a bad stream; the box's edges at their limit of 35
  and one below, and each edge at its first and last row and one past them; and
  two-minute time at 120 and 121 seconds in overtime;
- every bar writing OT at its quarter's place; FOX's two marks at their places with
  none, one, two and three timeouts left and with the number unknown, nothing left of
  its three usual marks at every size from the smallest up, and the other bars' marks
  as in the four quarters;
- a down that cannot be read taken for an ordinary play: on two real first frames of a
  scoreboard at each player size, and on real frames in a bad stream, the faintest down
  of both recordings among them; every kick still a kick at each player size and in a
  bad stream, the least empty of both recordings among them; the column at its limit
  of 4 and one below, and at its first and last row and column and one past each; and
  the count of a play whose down cannot be read starting like any other play's;
- the play report known on the longest real report and on a real injury play of 11
  lines, at each player size and in a bad stream; with its buttons moved to where one
  line and 21 lines have them, and not where 22 have them; the first and last row
  looked at and one past each; and a real penalty to choose, the end line of an end
  zone and no other real frame taken for a report;
- the injury message known under the player's controls on real screenshots of YouTube,
  at each player size and in a smaller and a larger player; the controls alone taken for
  no message, over the field and over a report; the edge of each corner at its limit and
  just below it; and the edge not counting without the play report;
- each bar without a down: the network's name or banner between the scores and above
  the clock, in its own colors whoever has the ball; Prime's banner reading FRIDAY
  NIGHT above LIGHTS; on a kick FOX without its box and play clock, and Netflix without
  its arrow; each network's words for a two-point play in the down's own place and
  letters, on FOX and NBC in the box of the team with the ball; a down going before
  the kind of play; and the bars as before while a down cannot be read;
- the two-point play: the button read on real score screens of both teams at each
  player size and in a bad stream; only the button of the team with the ball counting;
  a button that is being pressed saying nothing; a match at its limit and just below
  it; and the display following the button both ways, also while the scoreboard does
  not change, while its score cannot be read and with the game found five pixels off
  its place, and starting every try as an extra point;
- the changed looks, only what shows when: on ESPN and the world feed a tab above the
  team with the ball on a two-point play and on no other play, in that team's color
  and not the other's, the bar below it the same pixel for pixel at six sizes, and its
  window keeping its lower edge at the top and at the bottom of the game; NBC's
  quarter in the middle without a play clock only; FOX's time at 61, 60, 59, 25 and 0
  seconds, and every other bar's at 25; the digits of FOX's play clock red at 5, 4 and
  0 seconds and not at 6; CBS's red square with a play clock only; and Prime's mark
  without a play clock only. Sizes, shades, the slant and where a text or mark sits
  are not tested: the owner wants no tests of those;
- Prime's banner naming THURSDAY NIGHT FOOTBALL. The PNFL versions have no tests of
  their own: "it's not important to test. If I create a new P-NFL version of one of
  them, we'll draw it up, and if it looks good, we're done." They only run through
  the tests that every bar runs through.

For goal 15 every bar was drawn by the code before and after, 1,134 times, for
everything but a play without a down: all came out the same, pixel for pixel.

For the seven changed looks every bar was drawn by the code before and after, 4,284
times: 3,258 came out the same, pixel for pixel. The other 1,026 are the ones a change
is meant for, and differ only in its place: the rows of NBC's box and of the lower
half of its circle, FOX's time, CBS's square, Prime's play clock, and the tab above
ESPN and the world feed, with the bar below it the same pixel for pixel. Netflix never
differs.

For the tabs' colors and FOX's box every bar was drawn by the code before and after,
4,536 times: 4,032 came out the same, pixel for pixel. 444 differ only in the rows of
FOX's box or of the world feed's tab. The other 60 are ESPN's two-point plays, two rows
higher for the whole top line of its tab, with the bar under the tab the same pixel for
pixel.

For the world feed's tab and bold clock and Prime's moved mark every bar was drawn by
the code before and after, 4,536 times: 3,690 came out the same, pixel for pixel, and
the other 846 differ only in the world feed's tab and clock box or in the place of
Prime's play clock.

For the two versions of Prime and the world feed every bar was drawn by the code
before and after, 4,212 times. The five other networks' bars and the PNFL version of
the world feed came out the same, pixel for pixel. The world feed's own differs only
left of the first team, and the PNFL version of Prime only where its mark lies.
Prime's own differs only on a kick, on its banner: 216 times, 36 of them at the
smallest width of 55 pixels, where no word fits and the letters reach past the banner,
as FRIDAY NIGHT did there before.

The built reader was run on every frame of the two recordings for the nine tries: it
took the three two-point plays and the six extra points for what they are, and no other
play for a two-point play. The right words on a button match at 0.82 or more at every
player size and at 0.69 in a bad stream, the wrong ones at 0.56 at most, and a button
that is being pressed at 0.46 at most.

The built reader was run on every frame of the two recordings, 129,706 in all, at four
player sizes and in a bad stream: it knew all 287 reports on each of their 11,488
frames, and took no other frame for one.

All 18 kickoffs of the two recordings were run through the built reader: it found every
kick in the research's frame.

For goal 12 every scoreboard of the two recordings was read before and after, 303 in
all. The 18 kickoffs, 9 extra points and 273 ordinary plays are taken for what they are,
as before, also at three larger player sizes; 3 scoreboards are never read. Eight first
frames of six scoreboards have a down that is not read: they were taken for a kickoff
and are ordinary plays now. In a bad stream 164 scoreboards end with a down that is not
read: 163 were taken for a kickoff and 1 for an extra point, and all are ordinary plays
now.

## Docs

`docs/design/scorebug.md` says how the scorebug works and is updated for goals 3 to 11.
The seven documents in `docs/images/scorebug/2026/` are redrawn by the script that made them,
with an overtime pair each, and `docs/design/scorebug-new-season.md` lists overtime in its step 1.
`README.md` and `docs/usage/scorebug.txt` lose the option and its shortcut, and say that
the scorebug hides at the bottom while an injury message shows.
For goal 12 `docs/design/scorebug.md` says how a kick is known.
For goal 13 `docs/design/scorebug.md` says where the report's buttons are looked for.
Goal 14 has two lines in `docs/design/scorebug.md`, and two under its limits.
For goal 15 the seven documents get a kickoff, an extra point and a two-point play
where real pictures exist, `docs/design/scorebug-new-season.md` lists no down and distance in its step
1, and `docs/design/scorebug.md` says what each bar shows and how a two-point play is
known. `docs/images/scorebug/nfl-vs-ours.jpg` is grouped by network: each has the pair it had,
then its kickoff and its two-point play, the real one above ours;
`docs/design/scorebug-new-season.md` says so in its step 5.
For the seven changed looks every picture that shows a changed bar is redrawn, the
notes that are no longer true are gone from them, and `docs/design/scorebug.md` says
what each bar does.
