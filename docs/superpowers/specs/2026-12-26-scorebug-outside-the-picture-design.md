# Scorebug above and under the picture

Approved by the owner in conversation on 2026-12-26.

## Why

On the picture, the scorebug covers a part of the game. Right above or right under the
picture it covers nothing.

## What it does

There are three places. Ctrl+Alt+V goes through them, one further down each time, and from
the last to the first. Ctrl+Alt+T now sets the transparency over the scoreboard, in
place of Ctrl+Alt+V for the visibility: 0 % is solid and 100 % is gone. Centering between the field clocks is gone, with Ctrl+Alt+Left and
Ctrl+Alt+Right: the score is always in the middle. (Decided after the build, in place of
Ctrl+Alt+Up and Ctrl+Alt+Down, which some volume programs use.)

1. **Above:** right above the picture, over the title bar of the game's window. It takes the
   place of today's top, which was at the top of the picture and is gone. Whoever had that
   chosen is above now.
2. **On:** at the bottom of the picture, as today. Every start without settings, and
   Ctrl+Alt+0, go here.
3. **Under:** right under the picture.

"The picture" is the field and the scoreboard screens, without the game's title bar. The
rule is the same for the live game and for videos. In a video that is over the page around
the player.

### Above and under

- **The bar's straight edge lies on the picture's edge.** What is not straight hangs over
  the picture. Under the picture, the top of NBC's circle does. Above it, the piece with the
  down and distance covered the results of a play, so the owner had it moved up: the bottom
  of that piece is on the picture's edge now. The tab above the bar on a two-point
  play hangs over the picture when the bar is under it.
- **FOX gets a strip behind it,** as wide and as high as FOX's bar, growing and shrinking
  with it. It has the darker gray of the game's stands: 96, 96, 96. (The owner chose it after
  the build, in place of the green of the scoreboard.) On the picture
  there is no strip, and no other style ever has one.
- **It never fades there.** It is solid the whole time, over the scoreboard and at the snap
  too, whatever Ctrl+Alt+T and Ctrl+Alt+H are set to. It comes and goes at once. The
  color change of the down's box stays.
- **At halftime, on the final results and during the coin toss it is gone,** also in a video,
  as the score can lack the last play then. The owner decided this while it was built.
- **Only a window in front of the game hides it.** A window behind the game may well lie
  there, and does not count.
- **On NBC only the main bar counts for that,** in all three places: the four corners and the
  middle of the rectangle from its straight upper edge to its straight lower edge, as wide as
  the bar. What sticks out does not count: the top and the bottom of the circle, and the
  piece with the down. The owner decided this while it was built. All other styles keep
  their whole rectangle.
- **A two-point play's tab** counts as well, but not above the picture, where it may lie on
  the taskbar or on another window. The owner decided this too.
- **Without enough room** on the screen, it shows on the picture instead, for above and for
  under. Everything is then as it is there today. The choice is remembered, and as soon as
  there is room it is back.
  A press that chooses a place without room says so for a second: `No room above the
  picture` or `No room under the picture`.

## Not part of it

- Moving the scorebug freely, or sideways.
- Any change of the place on the picture.

## Ways to build it

- **One value with three places (chosen).** The code asks once per update whether the place
  has room.
- **A separate "outside" switch.** Two settings that only make sense together, and one more
  shortcut.
- **A frame around the game's window.** It would have to move and resize the window of
  another program.

## Settled while writing this down

These are the writer's calls, not the owner's:

- The room is that of the screen the picture is on, without the taskbar.
- Prime and Netflix are curved at the bottom, so their curves hang over the picture as well.
- The tab of a two-point play does not count for the room, or the bar would jump.
- With the menu, a camera page or a statistics page up, it stays, as it covers nothing.
- Ctrl+Alt+T and Ctrl+Alt+H still change their settings and say so while it is outside.
- The cut for an injury message only counts on the picture.
- Hiding while the play results are up was only for the old top, and goes with it.
