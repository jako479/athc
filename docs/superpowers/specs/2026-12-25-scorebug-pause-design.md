# Scorebug: stop the clocks while the game is paused

## Why

The scorebug now runs its own clocks, by the time that passes. So they ran on while the
game or the video was paused. They must stand still then, and go on with the game.

The owner asked for this and left every choice below open, with no questions until the
end. Each is a proposal to correct. While it was built, the owner chose the button in the
corner over the big icon in the middle, and added the two questions of a quit game.

## What tells a pause

1. **The game's window is not in front.** Only for the game's own window. The game
   draws and times no frame while its program is not the active one.
2. **The message "The game is paused. Press 'P' to continue."** Read off the picture, so
   it also works in a YouTube or Discord video of a game that was paused. The game shows
   it from P to P. **"OK to quit the game? (Y/N)"** counts the same:
   it comes with Esc, and after No the game goes on.
3. **The button at the bottom left of YouTube's player.** An arrow while the video is
   paused, two bars while it plays.

Any one of them stops the clocks. They go on when none is left.

## What ends the game

**"OK to save the game? (Y/N)"** only comes after a Yes to quitting, and there is no way
back from it. The score hides at once and the game is forgotten.

Only an exhibition game asks it. A league game saves by itself, and both
go to the main menu, where the score hides and the game is forgotten too: see
`2026-12-25-scorebug-main-menu-design.md`.

## What was measured

On the real YouTube player, at eleven window sizes, each in the normal, theater and full
screen view, with page zooms from 80% to 200%.

- The button is always 40 x 40 page pixels, 12 from the player's left edge and 8 from
  its bottom. It comes up for about three seconds after every pause and every resume, by
  key or by mouse, also with the mouse elsewhere. Then it goes, also while paused. So the
  last one seen counts.
- The big icon in the middle stays away when the button itself is clicked. The button
  alone covers every case, so the big icon is not read.
- A pause from outside the page, as with the play/pause key of a keyboard or a headset,
  shows neither. It is not seen. Checked through YouTube's own handler for that key.
- **The big icon looked like a snap** at every size: a pause before the snap would have
  started the game clock.
- With the new rule for the middle of the picture, all 599 snaps, settings and kicks of
  two whole recordings come out on the same frames as before.

## Ways to build it

1. **A game time that stands still** (chosen). Everything that counts seconds asks one
   clock for the time, and a pause stops that clock. No rule of the clocks changes.
2. **A paused flag in `RunningClock`.** Every rule that uses the time would need its own
   case, and so would the snap and the speed.
3. **Ask Windows what the browser plays.** It would also see media keys and need no
   picture, but it is another package and not what the owner described. Left as an idea.

## Design

- **`pause.py`, new.**
  - `GameTime`: the time on the wall, less every pause.
  - `read_message(frame, picture)`: which of the three messages is up, by the best match.
  - `read_button(frame, picture)`: paused, playing, or no button there. It looks for the
    white shape by itself, so any size of window and zoom of the page works, and any
    place on the left half of the control bar. The right half is left out: the owner's
    browser has an extension there with an arrow of its own.
  - `VideoWatcher`: remembers the last button. A picture that moves for two seconds with
    no button up is playing, so a missed button never stops the clocks for good. It is
    kept with its game, for when its tab is back.
- **Watcher.** Puts all of them together before each frame is read, and starts a new game
  reader at the question whether to save. When the picture is lost or in another place,
  it forgets the pause: a resume could go unnoticed then.
- **Reader.** Uses the game's time. While paused it looks for no snap and no kick.
- **Snap and kick.** Both also need movement away from the middle of the picture, where
  the big icon is.
- **App.** Tells every watcher of the game's own window whether it is in front.

## Not in this work

- A video that stops to load, or an advertisement.
- The other player's pause in a network game, and the question whether to view the
  statistics. Each has a message of its own.
