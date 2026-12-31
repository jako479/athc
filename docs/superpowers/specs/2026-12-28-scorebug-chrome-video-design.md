# Finding the game in a YouTube video in Chrome

## Why

Today the scorebug searches the picture of the window for the game, and guesses from the
strips beside it whether the video has moved. A wrong guess hides the scorebug. Chrome knows
exactly where the video is, and tells Windows. So the scorebug asks instead of guessing.

## Settled with the user

- Chrome is asked for YouTube only. Discord, Firefox and Edge still find the game by the
  search. The game itself is another session's work.
- In Chrome: no searching and no looking at black bars to know whether the video has moved.
- The scorebug stays for as long as the window shows the same video. Only the game's own
  screens, such as halftime, and what the user does with the video hide it.
- **Two drivers in all:** one for videos, which looks at the picture, and one for the game
  itself. The one for videos is updated in place, with no copies.
  Only how the game is found differs in Chrome.
- The scorebug asks Chrome at four events, and once a second as well.
- **The scorebug never shows on YouTube's miniplayer.** It knows the miniplayer by what the page
  says about the player, never by its size.
- During picture-in-picture the scorebug hides too.
- A scoreboard that the game does not draw, all black or half there, neither loses the place
  nor hides the scorebug.
- The scorebug only watches. It never starts, pauses, stops or skips a video.
- **The field is known by the game clock on it,** in every video. It becomes the field when that
  clock can be read, and stays it until another page is known. The clock going away ends
  nothing, and neither does a black frame.
- **The snap is the first frame on which the clock on the field is gone,** and no longer what the
  players do. It is none if the clock goes with the field, before a kickoff, or while the video is
  paused. If the clock comes back on the same field, it was no snap. What lies over the clock,
  such as YouTube's controls, is not looked for. The kick is told by the camera, as before.
- **The clocks on the field always count** whenever they show. The option to ignore them,
  Ctrl+Alt+C, is gone. Only their ticks tell the speed of a video, and no longer the racing
  seconds of the scoreboard. Two ticks are enough, also after a change of speed.
- **In a video on YouTube the game's own pauses are not looked for:** its messages, the camera
  page, both settings pages and the statistics. Only the question whether to save counts.
- **Whether the video is paused comes from Chrome.** The scorebug no longer looks for the play
  and the pause button in the picture, in no window. So a paused video is not noticed in
  Firefox and Edge.
- **While the video is paused, our clocks stop and the scorebug stays where it is.** The same
  goes for a video that loads, is over or has not started.
- **Nothing looks for skips.** An old score or down can show until the next scoreboard.
- **While YouTube's precise seeking is open, the scorebug hides,** as it would cover the strip of
  small pictures. Above or under the picture it stays.
- The files that read videos get a folder of their own, `src/athc/scorebug/video/`.

## Approaches

| Approach | |
| :--- | :--- |
| Ask Chrome through Windows' accessibility interface, UI Automation | **Picked:** exact, by events, nothing to install |
| A Chrome extension that watches the video in the page | Exact too, but on Windows it must come from the Chrome Web Store, and every user has to install it |
| Go on searching the picture, with better rules | Stays a guess |

## How it works

Two places, each from who knows it best:

```text
the game in the window = the video in the window  x  the game in the video
                         Chrome tells it             read once from a scoreboard
```

1. **The video in the window.** The scorebug asks Chrome for the place and size of the
   page's video: `ElementFromHandle`, `FindFirst`, then `CurrentBoundingRectangle`.
2. **When it changes.** Windows sends an event, and the scorebug asks again:

   | Event | When |
   | :--- | :--- |
   | `EVENT_OBJECT_LOCATIONCHANGE` | The window moved or changed size; theater mode, full screen |
   | `EVENT_SYSTEM_SCROLLINGEND` | The page was scrolled |
   | `EVENT_OBJECT_REORDER` | YouTube put the player into another part of the page, as for theater mode |
   | `EVENT_OBJECT_NAMECHANGE` | Something has another name, such as the button between Play and Pause |

   Chrome sends one event for everything that moved together, on whatever holds it all. So any
   such event from the window counts, not only one about the video.

   Once a second it asks as well, for whatever no event tells. That also wakes up
   Chrome's tree when a hidden tab comes back. A minimized window is not asked about.
3. **The game in the video.** The first scoreboard, or the stadium screen before it, tells
   where the game is, by the words that are always at the same spot on them: QTR: and TOTAL,
   or RECORD. The scorebug looks for them in the video only, never on the page. It keeps the
   place as a share of the video, which never changes for that video.
4. **A move, a resize, theater mode or full screen** is then only arithmetic. The scorebug is at
   its new place at once, and not only at the next scoreboard.
5. **Another video** starts over with step 3. A video seen before has its place already. Two
   videos can have the same title: one of another shape gets its own place.

## Calls made here, to check

- **How the video is known.** Chrome does not tell Windows that something is a video. So it is
  known by YouTube's own names: the player is `movie_player`, and the video in it is
  `html5-main-video`. YouTube does not document them, and could change them.
- **If Chrome does not tell where the video is,** the scorebug hides, and the log says
  `Hidden: Chrome does not tell where the video is.` The old search does not step in.
- **Scrolled away.** The scorebug stays on the video. Where it would leave the page, it
  hides, and the log says `Hidden: its video is scrolled out of sight.`
- **An advertisement or anything else of another shape** in the player hides the scorebug until
  the shape is back.
- **Each scoreboard sets the place right** by a pixel or so, as Chrome tells whole pixels only.
- **Paused or loading:** YouTube marks the player with `paused-mode`, `buffering-mode`,
  `ended-mode` or `cued-mode`. With none of them the video plays, so a new name never stops the
  clocks for good.
- **The scorebug says nothing in the log** about a pause, as about gameplay.
- **Picture-in-picture:** Chrome then lays an image over the video in the page, and tells
  of it. YouTube's video has none otherwise, not even paused or ended. The log says
  `Hidden: its video plays in picture-in-picture.`
- **The miniplayer:** YouTube then calls the player `ytp-player-minimized`, and what is around
  it a miniplayer. One of the two is enough. The log says
  `Hidden: its video plays in the miniplayer.`
- **A Chrome window that others cover completely** tells nothing. The log then names the
  window in front, as today.
- **`comtypes`** is a new dependency, for UI Automation. It is a maintained, pure Python
  package under the MIT license.

## The code

| File | What |
| :--- | :--- |
| `chrome.py`, new | Asks Chrome for the video and the page, and listens to the events |
| `game_in_video.py`, new | Finds the game in the video once, and works out its place in the window |
| `watcher.py` | The driver for videos. `ChromeWatcher` in `chrome.py` is the same one, only that it asks Chrome instead of searching |
| `reader.py` | Knows the field and the snap by the clock on it |
| `scorebug.py`, `app.py` | One switch: `main()` hands over what asks Chrome, and only YouTube in Chrome uses it |

- One thread gets the events and only takes note of them, as Microsoft asks for. It needs a
  message loop.
- Another one asks Chrome. It owns no windows, as Microsoft asks for.
- Only events of Chrome's own process are asked for, or every move of the mouse would count.
- Each window is asked about at every event, and once a second as long as it is not
  minimized.

## The first step

Before anything is built on it: one check on a real Chrome window, with a profile of its own,
that Chrome tells the place of the video in the normal view, in theater mode, in full screen
and scrolled, that Chrome tells the miniplayer for certain, that the events come, and that the
look each second is enough without them. It also finds out how picture-in-picture can be told.
If anything fails, the work stops and the user decides.

## Tests

- The arithmetic, at several sizes and shapes, and at the limits of what counts as the same
  shape.
- With frames of real games: found inside the video, kept through a move, a resize, theater
  mode and full screen, and never lost during a long play or in snow.
- The league's videos as they are, with and without the title bar, from all seasons.
- All-black and half-drawn scoreboards.
- Another video, another shape, a scrolled page, the miniplayer, picture-in-picture, and
  Chrome telling nothing.
- The field: from the first frame with its clock through the whole play, ended by each other
  page, and not by a black frame.
- Paused, loading, over, an unknown mark, paused through a resize and another tab.
- The snap: on its frame in every clip, and on none of the other ways in which the clock goes.
- The existing tests stay in use. One changes only where a point above changes what it checks.
- `tests/ai_driven` gets the check of the first step, and that the scorebug stays on a resized
  video at once.

## Limits

- Chrome reports what moves inside the page up to half a second late, by its own design. For
  that long the scorebug is still at the old place. What no event tells is seen within about a
  second.
- Asking switches on Chrome's accessibility support, which costs Chrome some work. How much is
  measured in the first step.

## Docs

`docs/design/scorebug.md`, `README.md`, `docs/usage/scorebug.txt` and `TODO.md`. In
`docs/design/TODO/scorebug-rewrite-game-detection.md` only the part about YouTube in Chrome is taken
out; the rest belongs to other work.
