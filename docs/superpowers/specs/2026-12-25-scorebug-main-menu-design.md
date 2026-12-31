# Scorebug: hide on the main menu

## Why

After quitting a game, the score stays on top of the game's main menu and its clock
counts on. The scorebug keeps the last score up on every screen it does not know, and
takes a moving screen without a clock for a play. In the game's own window nothing else
stops it: the window's title is the same on the menu, and there are no strips beside
the picture to tell that the game is gone.

## What it does

- The main menu is known by its label MAIN MENU, at the top right.
- On the main menu the score hides at once, and the clock stops with it.
- The game that was left is forgotten: score, teams, quarter, clock and down.
- The next game starts clean, at 0 to 0 in the 1st quarter after its coin toss. A game
  that is resumed shows its score again from its first play-calling screen.
- The scorebug keeps running, and still follows YouTube and Discord windows.

## What it does not do

- The prompt "OK to quit the game? (Y/N)" changes nothing. The clock on the field stays
  up behind it, so the score's clock stands still, and after No the game goes on.
- The scorebug does not shut down with the game.
- A game window that is closed in the middle of a game never shows the menu, so that
  game is still remembered.

## How

- `screens.py` gets a check for the main menu, next to the one for halftime and
  results: the label's image, compared at its fixed place.
- The label's image is cut from the owner's screenshot of the menu.
- `watcher.py` asks it for every frame. On the menu it starts a new game reader, which
  has no score yet, so there is nothing to show.
- The place of the game picture is kept, so the next game needs no new search.

## Tests

- The main menu is known at every player size, and in a bad stream.
- No other test frame is taken for it, and the match limit is tested at the limit and
  just below it.
- After a score and a running clock, the main menu leaves nothing to show.
- After the menu, a coin toss starts at 0 to 0 in the 1st quarter, and a play-calling
  screen shows its own score.

## Approaches

- **Detect the main menu (picked by the owner).** Quitting goes straight there, and one
  label tells it for certain.
- **Detect the quit prompt.** After Yes the game takes the prompt away and draws the
  field with its clocks again before it leaves, so that looks the same as No.
- **Hide after a while without a scoreboard or clock.** It would need no label, but
  could hide the score during a long play.

## Docs to update

`docs/design/scorebug.md`: "Stay out of the way", and the limit on a closed window.
