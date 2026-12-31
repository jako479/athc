# Scorebug: pause on the game's own screens

## Why

The scorebug takes five of the game's screens for the field. Its clocks run on there,
and the score lies over them. The game itself stands still on all five.

## What the owner decided

| Screen | Both clocks | Score |
| :--- | :--- | :--- |
| Camera | stop | hides |
| Game Settings | stop | hides |
| Detail Settings | stop | hides |
| Statistics | stop | hides |
| "OK to view game statistics? (Y/N)" | stop | stays |

- On resume only the clocks that ran before go on.
- The same holds for every pause there is already, and tests check it.
- One function pauses and resumes. There is one already, and it is used.
- The other pauses keep showing the score.

## How each screen is known

By an image of its words, in the game's own window and in a video of it, as with the
pause message.

- Camera: the gray buttons "Mode" and "What" at the top of the picture. Either one is
  enough. Nothing shows through them, and the player's controls do not reach them.
- Game Settings and Detail Settings: the label SIDELINE REPORT, top right.
- Statistics: the label STATS, top right.
- The question: its own words, as with the question whether to quit.

The game's own mouse pointer on top of a button or a label must not end the screen.

## What the game does

- Its clocks count frames of play, so they stand still on all five.
- After the camera screen the same play goes on, with the players as they stood. The
  camera can be opened during a play too.
- After Game Settings or Detail Settings the play is set up again, with the same clocks:
  the players get set once more. Opened from the camera screen, they lead back to it, and
  the play is not set up again.
- After the statistics the score screen comes, which sets both clocks.

## Approaches

1. **One more reason for the pause there is** (chosen). Every pause stops one game time,
   and all clocks go by it. What ran goes on, what stood still stays.
2. **Stop and start each clock.** Every pause would have to remember which ones ran.
3. **Take the screens for a break, as halftime.** The score would hide, but a break ends
   the play, so the clocks would not go on.

## Design

- **`pause.py`.** The statistics question is a fourth message. A new function tells which
  of the four screens is up, if any.
- **Watcher.** A screen that is up holds the game's time through the function that is
  there, and keeps the score away. Nothing is read on it, so the game is as it was
  before. An all-black frame after a screen does not end it.
- **Snap.** The snap is many players who change place from one picture to the next. After
  a camera that was moved they all have. So the first picture after any pause is not
  compared with the last one before it. After the camera screen the players still count
  as set. After Game Settings, Detail Settings and the statistics they get set again.
- **Kick.** The same after the four screens. After every other pause the kick may come in
  that very picture, so there it is still compared, as a test asks.
- **Docs.** `docs/design/scorebug.md`, `README.md`, `TODO.md` and `tests/unit/scorebug/data/frames/README.md`.

## Tests

- Each screen is known at several sizes and in a bad stream, and no other frame is taken
  for one.
- Each screen stops both clocks; the four hide the score, and the question does not.
- Every pause, old and new, goes on right from each state: game clock running before the
  snap, game clock stopped before the snap, and during a play.
- The snap is found after the camera screen, and after settings once the players are set.

## Not in this work

Every other screen, message and pause.
