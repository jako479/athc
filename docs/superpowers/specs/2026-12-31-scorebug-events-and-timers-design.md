# Scorebug: events and timers instead of the 15 ms loop

## Why

One timer runs every 15 ms and does everything: it reads the window's title, moves the
clocks, looks for windows in the way and draws the fades. Nearly all of that is needed far
less often, and the fades are still too slow for a fast monitor.

Each thing is to run when it has a reason to, and not before.

## What changes

| What | When it runs |
| :--- | :--- |
| A new video | When Windows says that the window's title changed |
| A new score, down, snap or scoreboard | When a frame brings it |
| Pause, scrolling and the video's place in Chrome | When Chrome tells of a change |
| The watched window moves, changes its size or closes | When Windows says so |
| A keyboard shortcut | When it is pressed |
| Our clocks, and text that changes on its own | At the moment the next change is due |
| Fades and the animations of a new down | At the speed of the monitor, only while one runs |
| Other windows over the score bug, our window on top, the game's own window in front | Every 100 ms |
| The backup for whatever came without an event | Every half second |

The 15 ms timer is gone.

## A new video

- **Every watched window counts,** not only Chrome's.
- **Only the title of the window itself counts.** The name of something in the window, such as
  the Play button, goes on to Chrome's check of the player as before.
- **The title is read once,** at the event. The same video with another count of
  notifications in front is no new video.
- **The score bug is gone at once,** without a fade, and so is any animation or notice.
- **Everything starts over:** teams, score, clocks and downs. All timers of the last video are
  canceled.
- **The last game stays in memory,** as now, and goes on when its video is back. It is gone when
  the scorebug closes.
- **Another tab is the same:** the score bug is gone at once, as what it says has nothing to do
  with that page.

## The clocks

- **One timer for the next change.** If the next second is due in 0.6 seconds, it fires in 0.6
  seconds, the new time is drawn, and the one after it is planned.
- **During a play we count by ourselves,** as the game hides its clock then. The frames only tell
  whether the play goes on.
- **The timer is canceled** when the video or the game is paused, the picture stops, the play
  ends or the video changes.
- **It is planned anew** when a frame shows another time or another speed.
- **A picture that stops** still counts for half a second, as now. Our clock never jumps back for
  that.

Other text goes the same way: the end of a notice, the league's name and the week taking
turns, and the distance that follows a third down.

## Fades and animations

- **The speed is the monitor's own,** of the one that the score bug is on: 60, 120, 144 Hz or
  any other. It is asked again at the start of each one. If Windows does not tell, it is 60.
- **How long they take stays the same.** A fade takes 0.25 seconds on every monitor, only with
  more steps on a faster one.
- **A step only draws.** It looks at nothing else. If drawing takes longer than a step, the next
  one follows at once.
- **A paused video changes nothing:** one that runs is finished.

## The two checks that stay

- **Every 100 ms,** only while there is a game: whether another window covers the score bug,
  whether ours is still on top, and whether the game's own window is in front.
- **Every half second,** instead of every second: new windows, windows that closed or stopped
  sending pictures, where each window is, its title, and what Chrome says of its video.

## Approaches

1. **Wake the one loop only when there is a reason (chosen).** Events, due times and the two
   checks wake the same code that draws today. It keeps all that is tested, and only
   changes when it runs.
2. **Keep the 15 ms timer and only take the title out.** Less work, but it still runs all the
   time, and fades stay too slow for a fast monitor.
3. **Let Windows draw the fades by itself.** Smooth at any speed, but the score bug's window
   would have to be built anew, and the animations of a new down would still need us.

## Not part of this

- Reading the teams' records from the stadium screen.
- How the score, the teams and the clocks are read from a frame.
- How long fades and animations take.

## Done when

- Nothing runs every 15 ms any more.
- Each row of the table has tests, with every limit tested at the limit and one past it.
- How long one step of a fade and of an animation takes to draw is measured and reported.
- `docs/design/scorebug.md` says how it works now.
