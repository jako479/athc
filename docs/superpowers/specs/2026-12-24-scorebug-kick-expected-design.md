# Scorebug: the opening kickoff and the kick-expected flag

## As built

Built smaller than written below, at the owner's word. `docs/design/scorebug.md` says
what the scorebug does.

- The start of a game is not told by the coin's square: a video where nothing was read
  yet starts at 0 to 0 in the 1st quarter, and otherwise the quarter goes up by one.
  `has_square` is written and tested, and not used.
- The 0 to 0 is not "assumed": another score replaces it as any unlikely score does.
- After a try the bars keep the try's look until the next score screen.
- The scorebug stays away from the stadium screen on, and from the page with Heads and
  Tails on, and is back with the field. The sentence box changes nothing about that.
- A score screen that is drawn wrong and is mostly gray is not skipped: a snowy field
  is as gray, and is the field.
- The seven games were measured before the kick watching changed, not run again
  afterwards, and no reviewer read the branch.

## Why

The scorebug learns that a kickoff is next only from the score screen before it. Some
videos show no readable score screen there: after the coin toss, after some extra
points, and once after a field goal. Then the scorebug does not open for the first kickoff of a game, and it counts
nothing on a kickoff it did not expect. That was 4 of 73 kickoffs in seven games. The
owner wants the scorebug on screen right away in a game, the opening kickoff included.

## What the videos show

Looked at frame by frame in 48W2 Redskins @ Eagles and 48W7 Broncos @ Jaguars.

- **The stadium screen.** A picture of the stadium with both teams. The visitors are at
  the top: the city in small white capitals, the nickname below it in big yellow
  letters, a box that says RECORD, and the word VISITOR. The home team is at the bottom
  in the same way, with the word HOME. It shows for about 4.5 seconds before the coin
  toss at the start of the game, and again after the halftime screen. It does not show
  before overtime.
- **The coin toss.** A black screen. At the start of the game and before overtime a
  square in the middle shows the referee and then the coin. At halftime there is no
  square. Small gray boxes come up below: heads or tails, then Receive, Kick, Defend
  North goal and Defend South goal, then a box with a sentence.
- **The sentence box** is in the same place all three times: about x 240 to 370 and y
  356 to 465 of a 608 x 480 video. The game has two sentences for it:
  - `<TEAM>: <City> chooses to <receive or kick>. Choose goal to defend.`
  - `<TEAM>: <City> chooses to defend <North or South> goal. Choose to receive or kick?`

  The team in capitals is the one that is asked; the city after it is the one that
  chose. Every box seen so far, in five games, says "chooses to receive".
- **Windows' text reader reads it.** On all three boxes of 48W2 it read "Philadelphia
  chooses to receive. Choose goal to defend." or the same with Washington. The line in
  capitals reads badly ("U'RSHINGTON:"). On the stadium screen it read WASHINGTON,
  REDSKINS and EAGLES; PHILADELPHIA came out garbled from a rough cut.
- **After the coin toss:**
  - 48W2, start of the game: the field at once, with no clock on it, and the kick 1.4
    seconds later (30.13 s). No score screen.
  - 48W2, overtime: the coin until 2677.83 s, one garbled score screen, three black
    frames, the field with its clock from 2678.00 s, the kick at 2679.97 s.
- **After an extra point,** 48W7 at 219 s: the play report, two black frames, the field
  for the kickoff with its clock, the kick at 221.37 s. No score screen.
- **After a field goal,** 48W7 at 668 s: the score screen of the 4th down, the field
  goal, the referee, the report, two black frames, the field for the kickoff with its
  clock, the kick at 687.73 s. No score screen of a kickoff.
- **Black frames.** One to three all-black frames show where a screen changes, 35 to 50
  times a game. In the missed kickoffs they stand where the score screen should be.

## Goals

1. **Teams from the stadium screen.** The big, bright words name the visitors and the
   home team. Both teams are known from that screen on, before any score screen.
2. **The coin toss sets the game up.** When the sentence box is read:
   - the team that kicks has the ball;
   - the clock is at 15:00;
   - the quarter goes up by one, from 0 to 1 at the start of a game, which the screens
     tell (see "The coin toss");
   - both teams have 3 timeouts;
   - down and distance are blank;
   - the score stays, and is 0 to 0 at the start of a game;
   - a kick is expected.
3. **Always on.** From the coin toss on the scorebug shows on the field, the opening
   kickoff included, also when the score screen before the kickoff is missing or drawn
   wrong. It still stays away where it does today: on the score screen, for an injury
   message, when the user hides it, and so on.
4. **One kick-expected flag.** The scorebug's clock already has one, `_kick_due` in
   `RunningClock`. It is widened, not doubled:
   - set by the coin toss;
   - set by a trustworthy score screen that announces a kickoff, an extra point or a
     two-point play;
   - cleared by a trustworthy score screen that announces anything else, which also
     covers winding the video back or forward;
   - cleared when the kick is seen.
5. **Black frames are ignored** while a kick is expected. They are never taken for the
   field, so the change from black to the field is no kick.
6. **Three of the four missed kickoffs are found:** the opening and the overtime kickoff
   of 48W2, and the one after an extra point in 48W7, at 221.37 s. The fourth follows a
   field goal and stays missed (see the limits). The kickoffs found today are still
   found at the same frame.

## Non-goals

- Counting the clock during the first kickoff of a game. The pace is still only known
  once the clock on the field has ticked, so the time stays at 15:00 until then.
- Reading the heads-or-tails box, the coin, or who won the toss.
- Any new use of the game clock or the play clock on the field. The owner plans to drop
  them later.
- Partial frames. None was seen, and nothing is built for them.

## Anti-goals

- A scorebug that shows a wrong state for long. Whatever the coin toss sets, the next
  trustworthy score screen overrules.
- A kick "seen" on a try, on a black frame, on the stadium screen or the coin toss, or
  when a report or the referee comes or goes.
- A scorebug that blinks for the one to three black frames between two screens.

## Constraints

- A trustworthy score screen is what it is today: both totals clear and the quarters
  adding up to them (`read_score`). Nothing else sets or clears the flag from a score
  screen.
- The kick limit stays at 5 % of the picture.
- Reading text is slow, so a box or a name is read again only when its picture changed
  (`TextReader` does that today).
- The search for the game picture runs beside the reading of frames and must not slow
  it.

## Approaches

1. **Screens set the state (chosen).** The stadium screen and the coin toss are read as
   screens of their own. The coin toss writes the same state a score screen writes, and
   sets the flag. Everything after it is the normal reading, with the flag widened. It
   is what the owner described, it needs no timers, and each part can be tested on real
   frames.
2. **Guess from the field.** Take a field clock at 15:00 with no play clock for a
   kickoff. Dropped: the same shows at the start of the 2nd and 4th quarter, 48W2's
   opening shows no clock at all, and it would be a new use of the clocks.
3. **Guess from the order of plays.** After an extra point a kickoff must follow, after
   halftime too, with no screens read. Dropped: it cannot open the game, and it knows
   neither who kicks nor that a new quarter began.

## How it works

### The game picture, before the first score screen

Today the place and size of the game picture come from the first scoreboard. Now the
stadium screen gives them too: its fixed labels, RECORD and VISITOR at the top right
and RECORD and HOME at the bottom left, are a second landmark. The search tries the
scoreboard first and the stadium screen second. The place it finds must be good enough
for the first score screen to be read at once, which may be up for two frames.

A video that is started after the stadium screen is not found before its first
scoreboard, as today.

### The stadium screen

Known by its labels at their places. For each team the city and the nickname are read.
The city is checked against the list of cities, as on the scoreboard. The nickname is
checked against that city's teams, or against all teams where the city is not clear;
a nickname that only one city has gives the city.

- The cities go where the scoreboard's names go, so a later scoreboard changes nothing.
  They replace cities known from before, since another game may follow in the same
  window.
- The nicknames are kept with the game. The video's title still decides where it names
  the teams; where it names none, as in Discord or the game itself, these are used.
- The screen sets nothing else. It also shows at halftime, so it does not mean 0 to 0.

### The coin toss

A frame is **dark** if most of its field area is black, and **blank** if all of it is.
The coin toss is a dark frame that is not blank. The exact limits are measured on the
real frames.

The sentence box is looked for at its place on a dark frame, and read with the text
reader. From the sentence:

- "X chooses to receive": the other team kicks.
- "X chooses to kick": X kicks.
- "X chooses to defend ... goal": the box does not tell who kicks, so no team has the
  ball until a score screen tells.
- X is matched to the two cities. If it matches neither, or both, no team has the ball.

Then the state of goal 2 is set. All of it can be set again and again while the box is
up, except the quarter:

- The quarter goes up once per coin toss, and not again until a trustworthy score
  screen has been read. So going back and forth over the coin toss adds one quarter,
  not several.
- A known quarter goes up by one and never past overtime.
- A quarter that is not known stays unknown.

**The start of a game** is known from the screens, so that the quarter is back at 0
there and the score at 0 to 0, also when the same video is watched again or a second
game is played in the same window:

- The coin's square is on screen with the sentence box. Halftime has no square, so a
  coin toss without it is never the start of a game.
- And either the stadium screen was seen right before, with nothing but the coin toss
  since, or nothing was read in this video yet. Overtime has the square but no stadium
  screen.

At the start of a game, what was known of the score and the quarter is forgotten first.
The quarter then goes from 0 to 1 and the score is 0 to 0. That 0 to 0 is assumed: the
first trustworthy score screen replaces it at once, whatever it says, where another
unlikely score has to be read twice.

Reading the coin toss also ends what was left of the last play: no play clock, no play
report, no injury message, and the ball does not count as snapped.

The play that is due is a kickoff, so each bar shows what it shows on a kickoff.

### Where the scorebug stays away

- On the stadium screen and the coin toss, from their first frame until the field or a
  score screen follows. The sentence box and its buttons are where the scorebug sits.
- A blank frame alone changes nothing: the scorebug stays as it was, so it does not
  blink.
- A coin toss that was read ends the halftime break. Today the break lasts until a
  score screen or a clock on the field; now the scorebug is also back with the first
  field frame after a read coin toss.
- With "hide during gameplay action" on, a kick that is seen counts as the snap. On
  other kickoffs the clock leaving the field does that; the opening of 48W2 has no
  clock.

### The kick-expected flag

In `RunningClock`:

- A score screen that announces a kickoff, an extra point or a two-point play sets it.
  One that announces an ordinary play clears it.
- The coin toss sets it, with a kickoff as the play that is due.
- After the score screen of a try, the try comes first. The kick is not watched for
  until the try is over, which the referee, the play report or a break screen tells.
  From then on a kickoff is the play that is due: the bars show a kickoff, and the kick
  is watched for.
- The end of a play no longer clears the flag. Only the kick or an ordinary score
  screen does, as the owner listed. The end of a play still stops the count.
- The kick no longer waits for the clock on the field to show and leave. That was the
  reason the opening of 48W2 could not be found, and it is one use of the game clock
  less. A frame that shows the clock on the field is still never the kick, as today:
  on every kickoff measured the clock left two game seconds before the kick.

### Watching for the kick

While a kick is expected and no try is in the way, every frame is either the field or
not.

- **Not the field:** a dark frame, the stadium screen, a score screen, also one that is
  drawn wrong but mostly gray, and a frame with the referee, a report or a break screen.
  Such a frame is skipped, and the comparison starts over after it.
- **The kick** is the first field frame in which 5 % or more of the picture changed
  since the field frame right before it.

Before anything is built, this is measured on every kickoff of the seven games: the
most that changes between two field frames in a row, from the first field frame after
the score screen, the coin toss or the black frames up to the kick. Until now it was
only measured from when the clock left.

When the kick is seen the flag is cleared, and the clock counts from there as today:
at the known pace, five game seconds later in two-minute time, and not at all while no
pace is known.

## Left to the builder

- The image and the exact places of the stadium screen's labels, the places of its four
  words, the sentence box's place in game coordinates, and every limit, all measured on
  real frames and written down beside the constant, as the other limits are.
- How the stadium landmark is searched for without slowing the reading of frames.
- The names of new functions and fields. The new screens go in a new module,
  `src/athc/scorebug/video/toss.py`, with its tests in `tests/unit/scorebug/test_toss.py`.
- Real frames for the tests, cut to the game picture as the others in `tests/unit/scorebug/data/frames/`
  are, with a line each in its README.

## Done looks like

- On the downloaded 48W2 Redskins @ Eagles, run through the reader frame by frame: both
  teams are known from the stadium screen; after the coin toss the display says 1st
  quarter, 15:00, 0 to 0, three timeouts each, Washington with the ball, a kickoff; the
  scorebug is not held back on the field before the kick; the kick is seen at 30.13 s.
  The second half starts in the 3rd quarter with Philadelphia kicking. Overtime starts
  as overtime, 15:00, Washington kicking, and its kick is seen at 2679.97 s.
- On 48W7 Broncos @ Jaguars the kickoff at 221.37 s, after an extra point with no score
  screen, is found. The one at 687.73 s, after a field goal, is not.
- On all seven games measured before, each of the 69 kickoffs that were found is found
  at the same frame, and no kick is seen on a try. The plan says where the videos are
  and how the old kick frames are had: by running the present code on them.
- At every halftime of the seven games the coin toss has no square, and at every start
  and overtime it has one.
- Tests first, on real frames, and the four checks green.

## Limits that stay or come new

- The first kickoff of a game is still not counted.
- A kickoff after a field goal is still known only from its score screen. In 48W7 one
  has none: the score screen of the 4th down, at 668.13 s, announces an ordinary play
  and clears the flag; then come the report, two black frames at 685.63 s, the field,
  and the kick at 687.73 s. Nothing sets the flag there, so nothing is counted on that
  kickoff. The owner's list of what sets the flag has no field goal.
- A box that says "chooses to defend" does not tell who kicks. None was seen.
- Two teams of one city, as New York at New York, cannot be told apart in the sentence.
- A video that starts after the stadium screen is found at its first scoreboard, as
  today, so its opening kickoff may still be without a scorebug.
- A video opened right at the coin toss before overtime, with nothing read before, is
  taken for the start of a game. The next score screen sets it right.
- Winding back over the coin toss of the second half or of overtime, after a score
  screen was read, adds a quarter again, until the next score screen.
- The timeouts are set to 3 before overtime as well, as the owner asked. The next score
  screen shows what the game gives.
- If a kick is not seen, the flag stays until the next ordinary score screen, so a
  later change of 5 % between two field frames starts the count late. Today nothing is
  counted then.
- A penalty's box to accept or decline is no report, so if it comes up while a kick is
  expected it is taken for the kick, as on a kickoff today. Telling it apart by its
  buttons would also catch the end line of an end zone, which a kickoff shows.
