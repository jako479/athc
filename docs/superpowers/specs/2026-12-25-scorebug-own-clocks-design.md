# Scorebug: its own clocks

## As built

Built as written below, with three additions that the review of the branch asked for.

- **Steady ticks.** A tick of the score screen only counts for the pace if the tick
  before it, on the same clock, was a normal one too and within a quarter as long. A
  pause can make one racing second look normal.
- **The wait has an end.** Before the snap a running game clock runs on no longer than
  the play clock lasts. So a long pause cannot run a quarter out.
- **Looking away.** When the window was out of sight, as behind another tab, the snap
  and the kick are looked for from the start again.

After the hand-over the owner set the limit between a racing and a normal tick to
250 ms, where it was 380 ms: videos from about 0.7 to 3 times the game's speed, where
it was about half to double. `README.md` has the table.

The owner also decided that a play clock that was not read on a score screen is taken
as 40, where choice 5 below showed none: that is mostly an instant score screen, so
34 shows on the field.

One finding of the review is not built in, because it goes against goal 11 as the
owner decided it: the time the offense's button was dark is taken by the clock on the
wall, which is too little while the score screen's clocks race with that button dark.
It is in the limits of `docs/design/scorebug.md`.

## Why

Today the scorebug's clocks lean on the two clocks the game shows on the field. The
time between plays is read off them, the speed is learned from their ticks, and the
snap is the moment they leave the field. The owner wants to switch the field clocks
off in the game. So the scorebug has to run its own game clock and play clock, from
what the score screen says and from what happens on the field.

The owner made every decision below in a long session, with one research session on
the snap. This document writes them down; the owner approved them as the design.

## Facts the rules rest on

- On the field one clock second takes 700 ms in the league's games.
- On the score screen one clock second takes 833 ms at normal pace, so a field second
  is a normal scoreboard second times 700 / 833.
- On the score screen both clocks race, about seven times faster, while a computer
  coach waits to call its play. A racing second measured 120 ms in one recording and
  176 ms in another. It is never a measure of speed, and far shorter than a normal one.
- A score screen that is up for 10 video frames or fewer, at 30 frames a second and
  normal speed, never had a running clock.
- When both teams have called, the game runs 6 more seconds off both clocks, less what
  the play clock ran since the offense called, and never takes the play clock below 12.
- Every span of time in these rules is at normal speed, and scales with the speed on a
  video.

## What the recording shows

Read frame by frame on four stretches of 48W1 Broncos @ Vikings, which are now the
golden clips in `tests/unit/scorebug/data/clips`.

- **The play clock on the score screen** is in the box beside the words PLAY CLOCK, in
  the same small dots as the yards to go. The game draws it at (599, 275) of its
  window. On the first frame of a score screen the box is still empty.
- **An instant score screen** (frames 1236 and 1237): 14:50 and 40. The field follows
  with 14:50 and 34, and its play clock ticks every 21 frames, which is 700 ms.
- **A racing score screen** (frames 1593 to 1658): 14:41 and 40 run down to 14:25 and
  24 in 2.1 seconds. The field follows with 14:18 and 17: one more second went by than
  the rule says, the racing tick that was due as the screen closed.
- **At the two-minute warning** (frames 56975 to 57077): 2:31 and 40 race down to 2:03
  and 12. The field follows with 2:03 and 12: nothing comes off below 12.
- **A try's score screen** shows a play clock of 40, but the field then has none.
- **The READY - BREAK! button** of a team has white words until the team has called,
  and dark words after. On the try's score screen (frames 8748 to 8781) the offense's
  button is dark from the second frame on.

## Goals

1. **Play clock from the score screen.** Read it there, with the digit reading the
   scorebug already has.
2. **Speed.** Beside the game's own window a clock second always takes 700 ms and is
   never measured. On a video it takes 700 ms until something is measured, then what
   the normal ticks of both clocks on the score screen say, never the racing ones.
3. **The field.** The field is whatever is not another screen: the score screen, the
   referee, a play report, halftime, results, the coin toss, the stadium screen. The
   scorebug shows there as soon as none of those is up. The field clock coming back is
   no longer a sign of it.
4. **0:00.** Our game clock stays at 0:00 when it gets there. At the end of that play
   it goes to 15:00 and the quarter goes up by one, once, and not a second time for the
   same 0:00. Halftime has no rule of its own.
5. **Kick.** A frame that shows the field clock can be the kick like any other.
6. **The snap.** 5 or more players start to move at once, after the players have got
   set. No camera check, no play clock, no other way.
7. **Coin toss.** It no longer raises the quarter or sets the time. The rest stays.
8. **Start.** With nothing read yet, the scorebug is at the 1st quarter, 15:00.
9. **Running or stopped.** From the score screen's game clock: a score screen gone at
   once means stopped; otherwise its clock ticking means running and not ticking means
   stopped. The STOP CLOCK button is not used.
10. **Play clock.** It always runs, after an instant score screen too.
11. **Going to the field.** 6 seconds come off, less the time the offense's READY -
    BREAK! button has been dark; never less than 0, and never taking the play clock
    below 12. A button never seen dark counts as pressed when the score screen goes
    away, so the full 6 come off: 40 becomes 34 after an instant score screen. The play
    clock always loses them, the game clock only if it runs.

**The constant.** `USE_FIELD_CLOCKS` says whether the field clocks are used when they
show. `False`, its value now: they are used for nothing. `True`: when they show, they
set our game clock and play clock, and their ticks count for the speed, as today. In
neither case do they tell the snap, the kick or the field. The constant will go away,
so the code it guards is one small block.

**On the field.**

- Before the snap a running game clock keeps counting, a stopped one waits for the
  snap, and the play clock counts.
- The count stops at the end of the play, by the referee or the play report, as today.
- A kickoff's clock starts at the kick, and a try takes no time, as today.
- Whatever the next score screen reads replaces our clocks.
- A score screen that does not render changes nothing.

## Not in this work

- A game with the play clocks switched off.
- The game never runs the 6 seconds into the two-minute warning. The owner's rule does
  not have that, so neither does the code. It is a known gap.
- Reading or measuring whole recordings. The limits come from the test frames and the
  four clips.

## Ways to build it

1. **A clock that counts by itself, fed by the reader** (chosen). `RunningClock` keeps
   counting between two score screens; the reader tells it what each frame is. The
   field clocks, when used, only set it. Closest to today's code, and the constant
   guards one call.
2. **Two clocks side by side, ours and the field's, and a switch between them.** More
   code to keep and to take out again, and two answers to every question.
3. **Rebuild the game's own clock rules.** Not what the owner decided.

## Design

### Reading (`situation.py`, `scoreboard.py`)

- `read_board_play_clock(strip)` reads the box, as a new kind of number, `"board play
  clock"`: drawn like the yards to go, 0 to 45, at (599, 275). It counts at a match of
  0.60 and a lead of 0.20. Measured: a clear one matches at 0.62 and up and an empty
  box at 0.51 at most; on the 167 frames of two racing score screens every wrong read
  leads by 0.17 at most, and all but six right ones by 0.23 and up. A 6 is the digit
  that fails: it looks like a 5 or an 8, and is left out.
- `read_call(frame, picture, away_has_ball)` tells whether the offense has called, by
  the words of its button: `True` dark, `False` lit, `None` unclear or the offense not
  known. Two reference pictures, `ready_lit.png` and `ready_dark.png`, are cut from
  frame 8760 of 48W1. Dark counts at a match of 0.80 with the dark words, lit at 0.55
  with the lit ones. Measured on every score screen of the test frames, at four sizes
  and in the bad stream: a dark button matches the dark words at 0.86 and up and the
  lit ones at 0.40 at most; a lit one matches the lit words at 0.62 and up and the
  dark ones at 0.72 at most.
- The existing reads of the field clocks stay, for the constant.

### The snap (`snap.py`, new)

`SnapWatcher.see(view, now, stretch)` takes each view of the field, rows 60 to 400 in
gray, and returns True on the frame of the snap.

```
changed = pixels whose gray moved by more than 25 since the view before
fresh   = changed
          without anything under 3 rows high
          without what changed there, or within 4 px, in the last 0.27 s
started = player-sized spots in fresh: thickened by 2 px; 60+ px, 9+ rows;
          one per 24 px of width
if started >= 5 and no frame had started >= 5 in the last 1.5 s:
    a burst begins; the second burst is the snap
```

- The first third of a second after the field shows is skipped.
- Anything that is not the field starts it over: the next field frame is "the field
  shows" again, and its first burst is the players getting set again.
- It tells one snap, then nothing until it starts over.
- The three spans are multiplied by `stretch`, how many times longer than 700 ms a
  clock second takes on this video.

### The clocks (`clock.py`)

`RunningClock` is told, frame by frame:

- `open_scoreboard(now)`: a score screen came up.
- `see_scoreboard(play, game_left, play_left, now)`: it was read. Our count starts
  over from what it says. Its ticks are timed.
- `leave_scoreboard(now, dark_for)`: it went away. Decides running or stopped, takes
  the seconds off, and starts the wait for the snap.
- `see_field(now, is_moving, is_over, snapped, kicked, two_minute_time)`: any other
  frame.
- `see_field_clocks(game_left, play_left, now)`: only with the constant on.

It answers `gone(now)`, the game seconds counted since the last score screen, and
`play_clock(now)`.

- **Pace.** `pace` is how long a clock second takes on the field: 700 ms, or the
  median of the last 5 measured ticks once there are 2, as today. A tick of the score
  screen counts if it is 380 ms or longer, and is taken times 700 / 833. 380 ms lies
  between the longest racing second, 176 ms, and a normal one, 833 ms, so both may be
  2.2 times off: videos from about half to double speed. A tick of 5 seconds or more
  is a pause, as today. With `measures` off, beside the game's own window, `pace` is
  always 700 ms.
- **Running.** The game clock runs before the snap if no kick is due, the score
  screen was up for more than 0.35 s (10 frames and half a frame to spare), and its
  game clock went down within the last 1.5 scoreboard seconds before it went away.
- **Taking off.** `off = max(6 - whole scoreboard seconds the button was dark, 0)`,
  then at most `play clock - 12`. The play clock loses `off`; the game clock too if it
  runs. With no play clock read, `off` is not limited and there is no play clock.
- **Before the snap** the game clock, if it runs, counts by the time that passes,
  whether or not the picture moves: a field where all are set stands still. The play
  clock does the same, down to 0.
- **After the snap** the game clock counts while the picture moves, as today, and the
  play clock is gone. On a kickoff it waits for the kick; on a try it never counts.
- **A score screen where nothing was read** changes nothing.
- **The field clocks**, with the constant on, set both clocks whenever they are read,
  and their ticks count for the pace as they are.

### The reader (`reader.py`)

- `on_field`: the frame is none of the other screens, and not black.
- The snap is looked for on the field only. `after_snap` is set by the snap or the
  kick, and cleared by the next score screen that is read or a coin toss, as today
  but for the field clock.
- At the first frame after a score screen, the reader hands the clock how long the
  offense's button has been dark.
- When a score screen is read, our counted time is kept first, so a score screen whose
  clock cannot be read does not take the clock back.
- At the end of a play with our clock at 0:00: 15:00 and the next quarter. The quarter
  that a 0:00 leads to is remembered until the clock shows a time between 0:00 and
  15:00, so the same 0:00 always leads to the same quarter. That is the case of a try
  after a touchdown on the last play: its score screen says 0:00 and the old quarter
  again.
- `USE_FIELD_CLOCKS` is in `reader.py`, and guards one call there.
- The display's time and play clock are worked out when they are asked for, so they go
  on while the game's own window stands still and sends no frames.

### The watcher (`watcher.py`)

- A break ends with the field, a score screen or a coin toss that was read.
- It tells the clock whether its window is the game's own.

## Choices where the brief was open

Each stays as close to today's code and to the brief as it can.

1. **Racing or normal tick:** a fixed limit of 380 ms. A limit that follows the
   measured speed can lock onto the racing pace.
2. **"Ticking":** the game clock went down within the last 1.5 scoreboard seconds
   before the score screen went away. So a clock that ran and then stopped, as at a
   timeout called on the score screen, counts as stopped.
3. **"Gone at once":** up for 0.35 s or less, 10 frames and half a frame to spare for
   uneven frame times.
4. **The time the button was dark** is counted in whole scoreboard seconds, 833 ms
   each, as the game counts it in ticks of its play clock.
5. **No play clock read on a score screen:** none is shown, as today, and the game
   clock loses the full seconds. 40 is not assumed.
6. **A kickoff and a try have no play clock,** whatever the score screen shows.
7. **Before the snap the count goes by the clock on the wall.** A paused video is not
   told from a field that stands still, so the clocks run on while a video is paused
   before the snap. The next score screen sets them right.
8. **No part of a second is carried over** from the score screen to the field.
9. **Hiding at the snap and for a play report** ends at the next score screen that is
   read, as today. The field alone does not end them: it also shows between the
   referee, the report and the score screen.
10. **A break ends with the field,** so what follows the halftime or results screen
    and is no known screen counts as the field.
11. **After a play, with no score screen read,** the next snap starts the count again,
    with no play clock.
12. **The same 0:00:** see the reader, above.
13. **With the constant on,** the field clocks set ours with no part of a second.
14. **The snap watcher starts over on every frame that is not the field,** a single
    black frame included.

## Tests

- Every one of the 11 goals and the constant in both positions has tests. Every limit
  has a test at the limit and one past it.
- **Goldens.** Real frames with their results written down beforehand:
  - `tests/unit/scorebug/data/frames`: the play clock and both buttons of every score screen there.
  - `tests/unit/scorebug/data/clips`: four stretches of 48W1, cut without encoding them again, with the
    clocks and the snap frames read off the recording. Their `README.md` lists them.
- A golden's expected result is never changed to make a test pass.
- Tests of rules that the brief replaces are replaced by name in the plan: the coin
  toss raising the quarter, the snap by the clocks leaving, the pace from the field
  clocks, a break outlasting the field.

## Docs

`docs/design/scorebug.md`, `README.md`, `docs/usage/scorebug.txt`, `TODO.md`,
`tests/unit/scorebug/data/frames/README.md` and the new `tests/unit/scorebug/data/clips/README.md`.
