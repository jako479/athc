# Scorebug: stay up over the scoreboard

## Why

The scorebug hides as soon as the scoreboard comes up. A scoreboard that is gone at once
makes it blink off and on again. The owner wants it to stay on there, and to choose how
well it shows over a scoreboard that stays.

Once it stays up, its play clock shows too. That one is blank over the scoreboard today,
so it gets the same care as the game clock.

## 1. Staying up

- **A quick scoreboard:** the scorebug stays solid and never blinks.
- **A longer one:** after 0.35 seconds the scorebug goes to the chosen visibility. It is
  the same limit that tells a stopped clock, and it follows the video's speed too.
- **Back on the field:** it is solid again at once.
- **Already hidden** when the scoreboard comes up, as with hiding at the snap: it shows
  at the chosen visibility right away.
- **Every other screen** that hides it today still does: halftime, results, the coin
  toss, the camera, settings, statistics and the main menu.

## 2. Ctrl+Alt+V

- **Range:** 100% is solid and 0% is gone. It is 100% until somebody changes it, so the
  scorebug then lies solid over the scoreboard.
- **Steps:** 2% for every press. Held down, it goes on by itself, as the size does.
- **Direction:** it starts down, and turns around only at 0% and at 100%. Letting go does
  not turn it around.
- **Message:** `Visibility over the scoreboard: 80%`, where the other messages are. The
  number changes along, and it goes away a second after the last step.
- **On the field:** the scorebug shows at that visibility while the message is up, then
  it is solid again. If it is hidden there, only the message shows.
- **Saved** at every step, one for all styles. A value that makes no sense counts as 100%.
- **Names:** `scoreboard_visibility`, for the shortcut and the saved value. In the list of
  shortcuts: `Set visibility over the scoreboard`.
- **Ctrl+Alt+0** leaves it alone. While the scorebug is switched off with Ctrl+Alt+S,
  Ctrl+Alt+V does nothing, like the others.

## 3. The play clock

| When | What it does |
| --- | --- |
| The ball is hiked | Set to 40, standing still. Hidden during the play, as today |
| The play ends | Set to 40, standing still, and it shows |
| The scoreboard is read | Follows the scoreboard's number, as the game clock does |
| Back on the field | Runs on from there, less the seconds below |
| The scoreboard did not render | Stays at 40, then runs from 34 on the field |
| A kickoff or a try | Hidden, as today |

- **A number that cannot be read:** the last one stays, on both clocks. Before the first
  one is read, that is 40.
- **The field clocks,** while they are used, set both clocks, as today.

### A scoreboard that did not render

Today it is taken for the field. From now on it is known by its colors: the strip of the
scoreboard must be mostly green, and the lists of plays above and below it mostly gray.
Nothing is read, so a blurry picture does not matter. For every frame, one after the
other:

1. Is there a scoreboard that rendered? Then it is read, as today.
2. If not, do all the colors match? Then it is a scoreboard that did not render.
3. If any does not, the frame is something else, as today.

Such a scoreboard counts for how long the scoreboard is up, and it starts the play clock.
The game clock stays stopped. A scorebug that is hidden since the snap stays hidden, as
the new down is not known.

### A scoreboard that was missed

A browser can skip a scoreboard that is up for a frame or two. Then nothing of it is ever
seen, whatever its colors. So once the field has been up for longer than 0.35 seconds
after the end of a play, no scoreboard is coming, and the play clock starts: at 34, from
when the field came up. Between the referee and the report the field also shows, but for
0.07 seconds at most, and never between the report and the scoreboard.

### Measured

On the first five minutes of 48W1 and of 48W4, 35 plays and 37 scoreboards:

- The 11 quick scoreboards were up for 2 to 8 frames of 30 a second.
- The colors: at least 0.85 of each place on every scoreboard, and at most 0.14 on
  every other screen. The limit is half. In a bad stream it was 0.78 against 0.13.
- No scoreboard there failed to render. The colors were checked on the test frames of
  half-drawn and garbled ones instead: 0.88 to 0.90.

### The seconds that come off

This is the game's own rule. When the scoreboard goes away:

1. A play clock above 40 is cut to 40. After a time-out the game starts it at 90.
2. If it dropped by 5 or less since the offense picked its play, the rest of 6 seconds
   comes off. If it dropped by more, nothing does.

It never goes below 12 that way. A game clock that runs loses the same seconds.

| | Offense picks at | Scoreboard closes at | On the field |
| --- | --- | --- | --- |
| Quick scoreboard | 40 | 40 | 34 |
| Normal | 30 | 28 | 24 |
| Time-out, quick pick | 85 | 83, cut to 40 | 40 |
| Time-out, slow pick | 43 | 41, cut to 40 | 37 |

Today the time since the pick is counted in seconds instead, and nothing is cut to 40.

### Hiding it at the end of a quarter

- While the game clock runs and has the same time left as the play clock, or less, the
  play clock hides, as in the NFL.
- Parts of a second count: with both at 40, it shows if the play clock is the one ahead.
- With the game clock stopped it always shows.

## Approaches

1. **The check that runs every 15 ms, with the limit the clock uses** (chosen). One
   number tells both what a quick scoreboard is and when the scorebug fades.
2. **The same check with a longer limit of its own,** such as 0.5 seconds. It could be
   changed alone, but the scorebug would lie solid over every scoreboard for longer.
3. **A timer that is set when the scoreboard comes up.** It would have to be cancelled
   every time the scoreboard goes away early.

## Tests

- Staying up: gone at the limit, just past it, and at another video speed; hidden before;
  every other screen.
- The visibility: each end, one step inside it, a value past each end in the file, the
  message, and the look on the field.
- The play clock: every row of both tables, a drop of 0, 5 and 6, 40 and 41, and 12.
- The color check: scoreboards that did not render, every other screen, a bad stream.
- Hiding it: the game clock just ahead, the same, just behind, and stopped.

## Known limits

- From the end of a play to the scoreboard nothing tells whether the game clock runs. So
  a still 40 shows there even with less time than that on the game clock.
- A scoreboard whose green strip is not drawn at all was never seen. It would be taken for
  the field, and the play clock would start as after a missed one.
- A kickoff that shows no scoreboard, as after some field goals, is not known as a
  kickoff. The play clock runs there, though the game has none.

## Not in this work

- Counting on by itself over the scoreboard while a number cannot be read.
- Which styles show a play clock during a play.
