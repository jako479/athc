# The place above the picture, back in the one window

Design of 2026-12-31. It changes the design of 2026-12-30,
[One window for the score bug](2026-12-30-scorebug-one-window-design.md), in one point:
the place above the picture is back.

## Why

The score bug had three places: above the picture, on it and under it. The place above
was taken out on 2026-12-30, for fear that a taller window makes a taller recording. That
fear was wrong: a recorder shows the part of the window that its scene picks, so the
window's size does not set the video's size. The owner wants the place back, as the score
bug looks good there.

## What it does

1. **Three places again:** above the picture, on it and under it, beside the game itself
   and in a video alike.
2. **The places work as they do on `main` today.** Nothing about them is new:
   - Ctrl+Alt+V goes one place further down each time, and from the last to the first.
   - A place needs room. Without it the score bug is on the picture, the choice is kept,
     and the score bug goes there as soon as there is room.
   - A press that picks a place without room says so: `No room above the picture` or
     `No room under the picture`.
   - Above the picture the score bug lies over the title bar of the game's window.
   - NBC's box for the down ends on the picture's edge above it, so that it does not cover
     the results of a play. What a two-point play has above a bar needs no room.
   - FOX's bar lies on its ground above the picture too, and stays 2 pixels away from it.
   - Beside the picture the score bug never fades, and only a window in front hides it.
   - A place above that an earlier version saved is above again.
3. **The one window holds all three places.** It reaches from the room above the picture
   to the room under it, and does not move or change its size when the place changes.
   Each room fits the tallest style at the largest size, which is FOX's with its 2 pixels:
   138 pixels beside the game at its real size, above and under. The window is then about
   656 x 758 pixels there, where it is 656 x 641 today.

## Stays as built on this branch

- One window for the score bug and the notices, followed by what Windows reports.
- Room means that the whole score bug, as it would be drawn at that place, is on the
  screens without their taskbars: all four sides, and all screens together.
- The game itself in full screen, or on a monitor set to 640 x 480, has no room beside
  it, so the score bug is on the picture there.
- The game's own window is not captured.

## Not in this

- A rule that keeps the score bug from going above the game itself. It may come later.
- Skipping a place without room.
- The OBS scenes. The to-do only gets the window's new size.
- How the score bug looks, what it shows and when.

## Must not happen

- Anything about the place under the picture or on it changes.
- The score bug above the picture is cut off by the window's edge, in any style, at any
  size, with or without a two-point play.

## Approaches

- **Put `main`'s place above back, and make the window taller.** Picked. `main` still has
  the code and the tests of the place above, so little is new: only the window's room
  above.
- **A window that moves between two spots,** to keep it small. Dropped by the owner: its
  size does not matter.
- **A second window for the place above.** Dropped for the same reason, and it would be
  two windows again.

## Calls made here, for the owner to change

1. The key and its two messages are exactly `main`'s. No place is skipped.
2. Room above is checked as this branch checks it under the picture: the whole score bug
   on the screens, where `main` looked at the picture's own screen only.
3. The window's room above also holds what a two-point play has above a bar, so that it
   is drawn, though it needs no room on the screen.
4. The game itself in full screen has the score bug on the picture, for above as for
   under, and the key says the message of the place it picked.

## Tests

- The tests of the place above come back from `main`, fitted to the one window. Their
  expected values are `main`'s.
- New: the window's area with both rooms; every style above the picture inside the
  window, at the largest size and with a two-point play; FOX's 2 pixels above; room above
  at the limit and one pixel past it.
- If an expected value has to differ from `main`'s, the report lists it for the owner.

## Docs

- `docs/design/scorebug.md`: the places, the room, the key, the messages, the window's
  area and size.
- `README.md` and `docs/usage/scorebug.txt`: three places and both messages.
- `docs/design/scorebug-new-season.md`: the rows that count above the picture.
- `docs/design/TODO/scorebug-obs-support.md`: the window's new size, and that the place above is
  back.
- `TODO.md`.

## Left to the builder

- How the window's room above is worked out.
- The order of the work.
