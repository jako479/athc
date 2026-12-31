# Recording the score bug with OBS

The commissioner records the games with OBS Studio, and the score bug should be in his
videos. He records the game's window alone. The score bug is drawn in a window of its own,
so it is not in that picture.

Everything about OBS here was found on 2026-12-29 with OBS 33.0.3, the game in a window,
and NBC's style at size 200. "Read in its code" means OBS's own source for that version.

## How it gets into a recording

OBS builds a video out of sources. The game is one Window Capture. The score bug's window
is a second Window Capture in the same scene, laid over the game. That was tried with a
network style in a window of its own, and the score bug showed in OBS with its see-through
parts.

- **The score bug's source needs the Windows 10 capture method.** With the older one,
  BitBlt, it comes out black: its picture is handed to Windows and never drawn into the
  window itself. That was tried with the same call outside OBS. By its code, Automatic
  picks BitBlt for our window, so the method is set by hand.
- **The game** is recorded by either method. OBS's Game Capture cannot record it in a
  window: there the game draws the plain Windows way, and that hook only knows Direct3D,
  OpenGL and Vulkan.
- **The video's size** is a setting in OBS, not his monitor's size. Each window's picture
  is taken at its real size and enlarged in the video.
- **The desktop is never recorded.** Around the two windows the video is black.
- **OBS leaves a window that is marked as a tool window out** of its list of windows, with
  no setting to change it; that is read in its code, and the rule was already there in
  version 27.2.4.
- **OBS keeps the last picture of a window that hides.** It only stops for a window that
  is closed or minimized; that is read in its code and was seen in its preview.
- **OBS finds a window again** by its title, its kind and its program. It only looks for
  windows that are on the screen, once a second.
- **OBS puts a source where it is told to,** by hand, once. It does not know where the
  windows are on the screen.

## What is built

The scorebug's side is built: one window called `ATHC Scorebug` for every watched window, which
is not marked as a tool window, stays on the screen, is painted empty where the score bug
hides, and holds every style and the notices at one place against the game. How it works
is in [Scorebug Design](../scorebug.md#how-a-video-is-read-and-shown), step 8.

Beside the game at its real size the window is 656 x 758 pixels: 7 pixels left of the
game's window and 113 above its top. Of its height, 139 are the room above the picture,
480 the picture below its title bar and 139 the room under it. The room above lies over
the title bar of the game's window and goes on above it.

## To do

### Try it in OBS

Nothing of the one window was tried in OBS yet:

- Whether OBS offers the window as `ATHC Scorebug` before the first game.
- Whether OBS gets an empty picture from a window that is fully see-through, and records a
  window that is mostly empty right.
- Full screen, where the window lies over the whole game.
- What painting the window costs. It is several times as large as a bar was, but Windows
  gets only the part that changed.

Open:

- OBS itself may lie in front of the game on his screen, and the score bug hides for it.
  Whether a covered score bug stays in the recording is not decided.
- With several games on the screen each has a window, all with the same name.

### Scenes made here and sent to him

OBS saves the scenes, their sources and each one's place and size with "Export Scene
Collection", and the video's size with "Export Profile". He takes both in with the
matching Import. Neither was tried.

With the score bug under the game, either the video gets taller or the game gets smaller
in it. How tall each style is at size 200, in real pixels, beside the game at its real
size:

| Style | Whole height | Of that on the field | Under the game |
| :--- | ---: | ---: | ---: |
| FOX | 136 | 0 | 136 |
| NBC | 94 | 23 | 71 |
| CBS | 92 | 0 | 92 |
| Netflix | 82 | 5 | 77 |
| Prime | 72 | 6 | 66 |
| ESPN | 70 | 0 | 70 |
| World | 32 | 0 | 32 |

For NBC at size 200:

| | Video | Game in it |
| :--- | :--- | :--- |
| Video gets taller, 1080 | 1920 x 1240 | 1440 x 1080, as in his videos |
| Video gets taller, 720 | 1280 x 828 | 960 x 720, as in his videos |
| Video keeps its size, 1080 | 1920 x 1080 | 1254 x 941 |
| Video keeps its size, 720 | 1280 x 720 | 836 x 627 |

For the first row the game is at 240, 0 and the score bug at 233.25, 1028.25, 1453.5 wide
and 211.5 high: both 2.25 times their real size, the score bug 3 pixels left of the
picture and 457 below its top.

All of these were worked out for NBC's bar in a window of its own, before the one window.
That window is as high as the tallest style needs, FOX's, so one scene that fits every
style is taller: to be worked out again. In the scene the window is enlarged as much as
the game, and lies 7 real pixels left of the game's window and 113 above its top.

One set of scenes can do for both sizes: it is laid out on the large canvas, and OBS's
output resolution shrinks the whole picture. A canvas of 1920 x 1242 gives exactly
1280 x 828. That was not tried.

- Open: whether he wants the score bug under the game at all. On the game, the video
  keeps its size and the game its full height.
- Open: how YouTube treats a video of an unusual size.
- His newest videos are 1920 x 1080 and 1280 x 720, at 48 pictures a second.
- The source looks for the program's name, which is `python.exe` here. If it is another
  one on his PC, he picks the window once.

### The place above the game

The score bug's third place, right above the game, was taken out on 2026-12-30. Since
2026-12-31 it is back in every watched window, beside the game itself and in a video, as
the score bug looks good there. Nothing in this part was tried in OBS or read in its code.

One rule is set: the place above must not make the video taller. About 650 pixels for a
game of 500 are fine, 800 are not.

**The window's size does not set the video's size.** OBS records its canvas only. A source
can hang over the canvas's edge, and that part is left out. So the window does not have to
move or change its size for a recording:

- **The window holds both rooms and stays where it is:** the room above the picture, the
  picture and the room under it. Beside the game at its real size that is 758 high, where
  the picture is 502.
- **A scene leaves the room it does not show outside its canvas:** it shows the game and
  the room under it, with the room above over the canvas's top; or the room above and the
  game, with the room under over its bottom. Either way the recorded part is about as high
  as the whole window was with one room, 641 for a picture of 502.
- **A score bug in the room that is left out is not in the recording.**
- **On the screen a larger window costs nothing to see:** it is see-through and lets
  clicks through. What painting it costs is open, as above.

A rule that keeps the score bug from going above the game itself may come later.

Not needed: a window that moves between two spots, or a second window for the place
above. Both would only keep the window small, and its size does not matter.

## Other ways, not taken

- **The whole screen, cut down to the game.** It shows the score bug as it is, at every
  place. It does not work for his setup.
- **Our own OBS.** Drawing nothing for a hidden window is about one line in its code. He
  would have to install our build, and again after every update of OBS. Not decided.
- **Drawing a network style the plain way,** so that BitBlt gets it. The soft edges
  would turn hard, and BitBlt makes the see-through color solid anyway.
- **Three windows as before, each with a name.** OBS would need a scene for every style
  and place, a notice would never be in a recording, and a hidden score bug would stay in
  the video as an old picture.
