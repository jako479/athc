# Scorebug: a shortcut for the field clocks

## Why

The scorebug runs its own clocks. A constant in the code, `USE_FIELD_CLOCKS`, says
whether it also uses the game's clocks on the field, and it is off. With a shortcut a
user can ignore the field clocks while they show, and see how close our clocks come.

## What the owner decided

- Ctrl+Alt+C switches between using and ignoring the field clocks, when they show.
- They are used by default.
- The choice is saved to the settings file at every press, and comes back at the next
  start.
- The constant goes away.
- The console, the help text and the docs say it in one short line, worded like the
  other shortcuts.

## Approaches

1. **A part of the look, handed to every window watched** (chosen). The look already
   keeps whether to hide at the snap, and is saved at every press. The watcher hands the
   choice to its game with every frame, as it does with whether to measure the speed.
2. **A setting of its own in the file.** It would need its own loading and saving, for
   the same line in the same file.
3. **Switch the constant while the program runs.** The least code, but shared by all
   windows and hard to test.

## Design

- **Names.** `use_field_clocks` is the shortcut's name in the settings file, the name of
  the saved choice, and the name in the code. That is how `hide_at_snap` does it.
- **Words.** Shortcut list: `Use or ignore the field clocks`. On the screen, for a
  second: `Using the field clocks` or `Ignoring the field clocks`. It needs that notice for
  the same reason as Ctrl+Alt+H: the change may not show by itself.
- **While the score is switched off** with Ctrl+Alt+S, it does nothing, like the others.
- **A choice that makes no sense** in the settings file counts as the default: used.
- **Switched to ignore,** our clocks go on from where they stand.
- **Switched to use,** ours are set at the next frame that shows the field clocks.

Using them is now the default, and it can change in the middle of a play. Three things
follow:

- No tick of the field clocks is timed across a stretch in which they were ignored.
- When the field clocks set the play clock, the game clock runs on no longer than that
  play clock lasts. Until now that limit stayed the score screen's.
- Before a score is known, the field clocks are not used. Nothing shows then, and a game
  that was just quit shows its field once more, which must not reach the next game.

## Tests

- The shortcut, the notice, the saved choice and its default.
- Every window gets the choice, also one that is found later, and also a new game.
- On real clips: used, ignored, and switched both ways in the middle.
- With the field clocks used: every pause, a quit game, the snap and the speed.

## Not in this work

- The game's own checkbox for the field clocks, under F7.
- How the field clocks are read.
