# Rewrite game detection

Determine the proper ways to identify the game, in a video and in the game itself, and
completely rewrite the detection with them. How it works today is described below.

A YouTube video in Chrome is done: see [A video in Chrome](../scorebug.md#a-video-in-chrome).
What follows is about all the others.

## What to do

- **In a video:** determine the proper way to know that it is the game, and where it is and
  how large.
- **In the game itself:** determine the proper way to identify the game directly.
- **Hiding:** the score should stay for as long as the window still shows the same video, by
  its name. Find out whether there is any reason left to hide it then. Apart from screens
  such as halftime, today it hides when the place of the game in the window is not known, or
  seems to have changed, as the score would be in the wrong place.

## What to research

- **Windows:** are there events that tell when a window such as Discord's is moved or resized?
- **YouTube in Edge and Firefox:** are there events to get that tell when the video is moved
  or resized, as by a scroll, theater mode or full screen?
- **Neither:** if they do not do, is a workaround such as today's needed, or none at all?

## Why

- Anything as gray and as green as a scoreboard makes the scorebug search for one. If it
  finds none, it takes that to mean that the video has moved. After 10 seconds the score
  hides, until the next scoreboard. A snowy field did that while only gray counted.
- A share of gray and green only says that there may be a scoreboard. It must never hide the
  score.

## What there is to go by

| What | Where | Tells |
| :--- | :--- | :--- |
| The words QTR: and TOTAL | In the middle of the scoreboard's green band | That it is a scoreboard, and where the game is and how large |
| The scoreboard's colors in their exact places: the green band, the gray plays above and below it | Only once the place of the game is known | That a scoreboard is up, even if it did not render right |
| How much of the window is gray, and how much is green | Anywhere | Only that a search may be worth it |
| What is right beside the game, left and right | Black bars, the page, or anything else | Whether the video has moved: it looks as it did at the last scoreboard, or not |

```text
+-----------+--------------------------+-----------+
|        [ ]|                          |[ ]        |
|        [ ]|   the game               |[ ]        |
|        [ ]|   (field or scoreboard)  |[ ]        |
|        [ ]|                          |[ ]        |
+-----------+--------------------------+-----------+
         [ ] = what is right beside the game
```

## Today, on YouTube in Edge and Firefox

For every frame:

```text
the place of the game is not known:
    enough gray anywhere              -> keep this frame for a search
QTR: and TOTAL are in their place     -> read the score
otherwise:
    the exact colors are there        -> a scoreboard that did not render
    enough gray and green anywhere    -> keep this frame for a search
```

Twice a second, and for every frame that was kept, to know whether the video has moved:

```text
1. QTR: and TOTAL are in their place  -> not moved, done
2. not enough gray and green anywhere, and beside the game all is the same
                                      -> not moved, done
3. search the whole window for QTR: and TOTAL
       found                          -> take the new place, done
       not found                      -> start to count 10 seconds
4. 10 seconds are over                -> hide the score
```

## Today, in the game's own window

Nothing is searched for. The place comes from the window, and the score from its
pictures: see [The game itself](../scorebug.md#the-game-itself).

## Good to know

- Steps 1 and 2 take half a millisecond, so they could run on every frame. The search takes
  about 2 seconds if there is no scoreboard, and 0.2 if there is one.
- In full screen the video cannot move.
- Going into or out of full screen changes the size of the window. The game is then found
  again at the next scoreboard, and no score shows until then.
- Black bars look the same after a small scroll, about 150 pixels in a middle-sized window.
  Then only a scoreboard in another place shows that the video has moved.
- The exact colors still match when the video has moved a little, so they cannot tell that it
  has not.
- Newer videos are widescreen, with the black bars in them. Those of seasons 46 and 47 are
  as wide as the game, so in YouTube's normal view the page is right beside it.

## If the rewrite has to wait

A small fix is step 3 on YouTube. Finding nothing should mean that no scoreboard is up, and
not that the video has moved: if beside the game all is the same, the score stays.
