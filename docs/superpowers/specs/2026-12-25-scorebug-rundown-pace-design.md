# Scorebug: the scoreboard's clocks are in a rundown

## Why

To count at the right pace, the scorebug times the seconds of the scoreboard. It takes
them for normal ones and leaves out every second shorter than 250 ms. But they are almost
never normal: while a computer coach waits to pick its play, both clocks race. In six
games no scoreboard showed two normal seconds in a row.

## What the owner decided

- The seconds of the scoreboard count as rundown seconds. The length of a normal second is
  worked out from them, so that another playback speed than 1x is followed without the
  field clocks too.
- Late in a half too, while the team with the ball is tied or behind. First they were to
  count as normal there. But a defense that is ahead still waits 11 seconds, so all six
  such scoreboards of 48W1 and 48W7 showed a rundown.
- Where only the play clock ticks, they count as normal.
- That a game with slower rundowns comes out wrong this way is accepted.

## Design

- **A rundown second** takes 0.119 seconds at 1x, a seventh of a normal one: 0.833 on the
  scoreboard. On the field a second takes 0.7. So a field second is the measured one
  times 0.7 / 0.119.
- **What is measured** is the average over a whole scoreboard, from its first tick to its
  last, over 8 seconds or more. Single seconds are off by a video frame or two.
- **A pause** starts the timing on that scoreboard over. The end of a pause is noticed a
  moment late, and what ticks until then would seem to take no time.
- **Several scoreboards:** the middle one of the last three averages counts.
- **Close to 1x is 1x:** a result within 15% of it counts as exactly that. YouTube's own
  steps next to it are 0.75x and 1.25x.
- **No rundown is expected** while the game clock stands still and only the play clock
  ticks. Seconds seen there are normal ones.
- **The field clocks go first.** While they are used, the pace comes from their own
  seconds, as soon as two are timed, and no scoreboard changes it.
- **Beside the game itself** nothing is measured, as today.

The limit of 250 ms and the rule that two seconds must be about as long go away, and with
them the table of limits in `README.md`.

## Measured, at 1x

| Game | Average rundown second | Range between scoreboards |
| --- | --- | --- |
| 48W1, 48W7, 48W12, 48W8 | 0.119 to 0.120 | 0.115 to 0.144 |
| 48W4 | 0.181 | 0.144 to 0.261 |
| 48W2 | 0.348 | 0.140 to 0.413 |

## Known limits

- A PC that could not keep up made the rundowns of 48W4 and 48W2 slower. That looks just
  like a slower playback, so there our clocks run too slowly without the field clocks.
- Until the first scoreboard with a rundown is over, 1x is assumed.
