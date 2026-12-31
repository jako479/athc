# One window for the score bug, placed and followed properly

Design of 2026-12-30. It replaces the design of 2026-12-28 for the game's window, which
was for a separate copy of the code and was never built.

## Why

- **Recording.** The commissioner records the games with OBS, and the score bug should
  be in his videos. OBS takes a window as a source and puts it where it is told to, by
  hand, once. Today the score bug is three windows, each cut to what it shows, at a place
  that changes, and it hides by leaving the screen. OBS cannot work with that; what was
  found is in [Recording the score bug with OBS](../../design/TODO/obs-support.md).
- **The game's window.** The place of the window is asked for every 15 ms. The game's
  window is captured although nothing reads those pictures, and when Windows refuses that
  capture the game has no score bug until the scorebug is started again. With no room
  beside the game the shortcut for the place only says so.

## What it does

1. **One window** for each watched window. It covers the picture and the room under it,
   is see-through, and never leaves the screen. The score bug, in any style, and the
   notices are drawn in it.
2. **Following by what Windows reports:** moved, resized, minimized, restored, closed.
3. **Two places:** on the picture and under it. The place above the picture is gone.
   Without room under the picture the score bug is on it, and Ctrl+Alt+V says so.
4. **No capture of the game's window.**
5. **The docs say "score bug"** for the thing on the screen.

## Not in this

- The OBS scenes for the commissioner. That stays in the to-do.
- A rule for a window that comes to the front while the game is dragged, a new name for
  the `live` folder, and a change to OBS itself.
- What the score bug shows, when it shows, and how it looks.
- How a game is found in a video.

## Must not happen

- The score bug looks different on the screen. The letters of the plain text style and
  of the notices may differ by a hair, as another library draws them.
- A second set of code beside the old one, or a second set of tests. The code and its
  tests are changed in place.
- The mouse or the keyboard of the game is touched: the window lets every click through
  and never takes the focus, as today.
- The game has no score bug although nothing is wrong.

## Approaches

- **One window, painted pixel by pixel.** Picked by the owner. One OBS source and one
  scene fit every style and place, the notices are in a recording, and anything drawn on
  the field later needs no window of its own. It is the most work.
- **Three windows as today, each with a name.** Hardly any work. But OBS needs a scene
  for every style and place, a notice is never in a recording, and a hidden score bug
  stays in the video as an old picture.
- **One window with a see-through color,** as the plain text style has today. Simpler to
  draw. But a pixel is then either gone or solid, so the soft edges of the network
  styles turn hard.

## How

### The window

- A new class owns the one window. It is a Tk window without a border, always on top,
  that lets clicks through, never takes the focus and is not marked as a tool window,
  as the three are today. Its title is `Scorebug`.
- **Its area** goes with the picture, from the picture's top to the end of the room
  under it. The room is as high as the tallest style is under the picture at the largest
  size. A network style is never wider than the
  picture, but the plain text style can be, with long names at the largest size. So the
  window is wider than the picture on both sides, by enough for the two longest team
  names at the largest size.
- **It is on the screen** from when the picture's place is first known until the watched
  window closes. Where the score bug hides today, it is painted empty.
- **It moves, and is not painted again,** when the watched window moves.
- **Each thing has its own see-through value:** the score bug fades without the notice.
  The window itself is always solid.
- **Windows gets only the part that changed.**
- `Overlay`, `BarOverlay` and `Notice` keep their names and what they offer: `show`,
  `hide`, `visible`, `needs`, `area`, `body_area` and the rest. They no longer own a
  window; they draw a picture and say where it goes. `visible` means that it is drawn.
  So `Scorebug` and its tests change little.
- The plain text style and the notices are drawn with Pillow, as `bars.py` draws its
  texts, in the same fonts, sizes and colors and with the same black edge.

### Following

- The place of a watched window comes from Windows' events, as `video/chrome.py` gets
  them for Chrome already. At an event the one window moves at once.
- A look once a second catches what comes without an event. The game's change to full
  screen is one.
- The timer of 15 ms stays for the rest: reading the game, the clocks, the fades and the
  changes of a down. It no longer asks for the window's place. What a window shows, by
  its title, is asked as today.

### Places

- There are two places: on the picture, and under it. The place above the picture is
  gone, as it does not work with a recording. A place above that an earlier version
  saved counts as on the picture.
- **Room** under the picture means that the whole score bug, as it would be drawn there,
  is on the screens without their taskbars. All four sides count, and all screens together, so
  a game that lies across two screens keeps its place. What a two-point play adds does
  not count, as today. The plain text style counts as wide as it was drawn last, as
  today.
- Today only the screen that the picture is on counts, and only its top and bottom. A
  test holds that, and changes with this.
- **Without room** under the picture the score bug is on it. The choice stays and counts
  again once there is room, as today.
- **Ctrl+Alt+V** goes from the place where the score bug is to the other one. Onto the
  picture it always goes. Under it, it only goes with room there; without, it changes
  nothing and a notice says `Not enough room for the score bug`. Today's notices,
  `No room above the picture` and `No room under the picture`, are gone, and the test
  that expects one changes with it.
- **The game itself in full screen, or on a screen of 640 x 480,** is on the picture
  only, and the key says the same. Full screen means that its drawing area fills its
  screen. That is a rule of its own, as a second screen under the game would have room.
  It is not for videos: a video in full screen can have room under the picture on its
  own screen, and keeps it.
- **A game that is cut off** gets nothing special. Windows cuts the game's window where
  it does not fit on the screen, and the screen's edge cuts the score bug the same way;
  the scorebug itself cuts nothing. For that the game's picture is never taken to be
  smaller than its real size, 480 high: a drawing area that is lower is a cut one, not
  a small one. Larger ones go by their height, as today. Under the picture still means
  under its full height.

### No capture of the game's window

- The game itself gets no `Watcher`. Windows that show
  a video are captured as today.
- A refused capture can then no longer take the game's score bug away.

### Wording

In the design docs, the README and the usage README, "the score" becomes "the score bug"
wherever it means the thing on the screen. "scorebug" stays the program's name.

## Tests

- The tests are changed in place, and the looks they expect stay: fonts, colors, sizes
  and places.
- A test that reads a window's place on the screen reads where the thing is drawn
  instead. A test that reads Tk canvas items reads the drawn picture instead.
- The tests of the place above the picture go away with it.
- If another expected value has to change, the report lists it for the owner.
- New tests: the one window's area, name and marks; staying on the screen and being
  painted empty; moving without painting; handing over only what changed; following by
  events and by the look once a second; room on each side, on two screens and at a
  taskbar, each at the limit and one pixel past it; both ways of Ctrl+Alt+V, with room
  and without; a saved place above; the game without a capture.

## To try on the real thing

- Full screen with cnc-ddraw, where the window lies over the whole game.
  Also what the game's drawing area is there: 640 x 480 was measured, and a wrapper that
  stretches the game over a wide screen would need a rule of its own.
- OBS: the window is offered as `Scorebug` before the first game, and a window that is
  mostly empty is recorded right.
- What the painting costs, for the costs in the design doc.

## Docs

- `docs/design/scorebug.md`: the window, the places, the
  room, hiding, the notices, the main loop, the code, the costs and the limits.
- `docs/design/TODO/scorebug-obs-support.md`: what is built goes out; the scenes and the open
  points stay.
- `TODO.md`.

## Calls made here, for the owner to change

1. The title `Scorebug`.
2. The window's size: room under the picture for the tallest style at the largest size,
   and on both sides for the plain text style with the two longest team names.
3. The window never leaves the screen, also while the watched window is minimized.
4. Every watched window is followed by events, not the game alone.
5. The look once a second.
6. Room counts on all four sides and on all screens together, where today it is the
   picture's own screen, top and bottom.
7. A place above the picture that an earlier version saved counts as on the picture,
   and is no error in the settings file.
8. Full screen and a screen of 640 x 480 are a rule for the game itself only, not for
   videos.
9. The game's picture is never taken to be smaller than its real size. The scorebug
   cuts nothing itself.
10. The plain text style counts for room as wide as it was drawn last.
11. Windows gets only the changed part.
12. The wording is corrected in the design docs and both READMEs, not in `TODO.md` and
    not in the older specs and plans.
13. The design of 2026-12-28 for the game's window,
    `2026-12-28-scorebug-game-window-design.md`, is deleted.

## Left to the builder

- The names of the new class and file.
- How the pictures are laid into the window's own, and what is kept between two paints.
- Whether the events share `video/chrome.py`'s thread or get their own.
- The order of the work.
