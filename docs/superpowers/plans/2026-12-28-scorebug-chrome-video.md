# Finding the game in Chrome's video: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** For YouTube in Chrome, the scorebug asks Chrome where the video is, instead of searching the screen.

**Architecture:** `chrome.py` keeps the video's place for every Chrome window: one thread gets Windows' events, another one asks Chrome through UI Automation. `game_in_video.py` finds the game once inside the video, keeps its share of it, and works out its place from then on. `watcher.py` is the one driver for videos. `ChromeWatcher` in `chrome.py` is the same driver, only that it asks Chrome where the game is instead of searching for it.

**Tech Stack:** Python 3.13, ctypes, comtypes (new), OpenCV, pytest.

**Spec:** `docs/superpowers/specs/2026-12-28-scorebug-chrome-video-design.md`

## Global constraints

- Chrome is asked for YouTube in Chrome (`chrome.exe`) only. Discord, Firefox and Edge find the game by the search.
- **Written from scratch.** Do not open `src/athc/scorebug/video/locate.py`, and take nothing from it or from its images.
- `src/athc/scorebug/video/locate.py` is not changed. No copies of code or tests.
- Do not touch `src/athc/scorebug/live/`: another session works on the game itself.
- Chrome is asked at every event, and once a second as well, also when the video's place is known. A minimized window is not asked about.
- The log lines, word for word: `Hidden: Chrome does not tell where the video is.`, `Hidden: its video is scrolled out of sight.`, `Hidden: its video plays in the miniplayer.` and `Hidden: its video plays in picture-in-picture.`
- Text files are UTF-8 with CRLF and a final newline. Code: full type hints, 88 columns, comments say why.
- Commits: one short line, no body, no mention of any AI tool.
- Never run anything as a baseline. During a task run only its own tests, with `--no-cov`. Ruff, the formatter and pyright run once, in Task 6. Never run all tests.
- An existing test changes only where the user's decision changes what it checks. If one fails for another reason, the code is wrong.
- Tests run through a helper that takes 4 processors at the lowest priority, at most two runs side by side. No test Chrome.

## Review focus

| What a person may do or meet | What should happen | Test in |
| :--- | :--- | :--- |
| Two Chrome windows, which share one process | Each has its own video's place | Task 3 |
| Chrome closes a tab, reloads or crashes while it is asked | It is asked again; no thread dies | Task 3 |
| Another video on the page: a preview, the next one | Only the player's own video counts | Task 1, 3 |
| YouTube's miniplayer | The scorebug never shows on it, and is back at once in the normal view | Task 1, 4, 5 |
| A scoreboard that is all black or half drawn | It tells no wrong place and hides nothing | Task 2, 4, 5 |
| Picture-in-picture | The scorebug hides, and is back with the video | Task 1, 4, 5 |
| The words QTR: or TOTAL alone, as in a title or in the chat of a stream | No game is found there | Task 2 |
| A resize while the first search runs | The old place is not kept | Task 4 |

---

### Task 1: Does Chrome really tell?

Nothing else starts before this one passes.

**Files:**
- Create: `tests/ai_driven/chrome_check.py`
- Modify: `pyproject.toml` and `uv.lock`, by `uv add comtypes`

**Interfaces:**
- Produces: the way to find the player, its video and the page that Task 3 uses, and the measured numbers for the docs.

- [x] **Step 1: Write the check.** It starts Chrome as `stage.py` does (`BROWSER`, a profile of its own), with `--remote-debugging-port` added, which Chrome allows for such a profile. It drives the page and reads the truth through that port, so it never takes the mouse or the keyboard. It uses `websocket-client` from `uv run --with`, not as a dependency.

  What it asks Chrome through UI Automation, on a thread that is a COM MTA and owns no windows:

  | What | How |
  | :--- | :--- |
  | The player | `ElementFromHandle(window)`, then `FindFirst(TreeScope_Descendants, AutomationId == "movie_player")` |
  | The video | In the player, `ClassName` that contains `html5-main-video` (`CreatePropertyConditionEx`, `PropertyConditionFlags_MatchSubstring`) |
  | The page | From the player upwards, the first element whose `AutomationId` is `RootWebArea` |
  | Their places | `CurrentBoundingRectangle`, in screen pixels |
  | The miniplayer | The player's `ClassName` has `ytp-player-minimized` |
  | Picture-in-picture | The video has a child whose `ControlType` is Image (50006) |

  The first answer may come late, as Chrome only starts to build its tree when it is asked.

- [x] **Step 2: Run it** on two videos of the league's channel, `https://www.youtube.com/channel/UC1aWfIz85O-OCFkOg8efJRg/videos`: a new widescreen one, and one of season 46 or 47, which is as wide as the game.

  Run: `uv run python tests/ai_driven/chrome_check.py <link> <link>`

  For each video: normal view, theater mode, full screen, scrolled by 150 pixels, the window resized, maximized, the page at 125%, the miniplayer, and picture-in-picture. For each one it prints `pass` or `FAIL`:

  - The video's place is within 2 pixels of the page's own `getBoundingClientRect()`.
  - `EVENT_OBJECT_LOCATIONCHANGE`, `EVENT_SYSTEM_SCROLLINGEND` or `EVENT_OBJECT_REORDER` came, and how many milliseconds after the change.
  - The size of a captured frame is that of `windows.get_rect()`.

  And once:

  - Theater mode and back with the events ignored: the look each second finds it.
  - A preview of another video, which plays while the pointer is on it, changes nothing.
  - After 60 seconds without a question, with keys and clicks meanwhile that do not move the page, a scroll still sends an event. `scrollY` shows that it was one.
  - What Chrome tells differently during picture-in-picture. It must be certain.

  It also prints Chrome's processor time over 60 seconds of playing, before it was first asked, and after with one look a second.

- [x] **Step 3: Decide.** All pass: go on. Anything fails: stop, change nothing else, and report the table to the session that started this one. If YouTube shows a page that wants consent or a sign-in, stop and report that too.

- [x] **Step 4: Commit:** `git commit -m "scorebug: check that Chrome tells where a video is"`

---

### Task 2: The game in the video

**Files:**
- Create: `src/athc/scorebug/video/game_in_video.py`, and its reference images in `src/athc/scorebug/images/`
- Test: `tests/unit/scorebug/test_game_in_video.py`

**Interfaces:**
- Consumes: `windows.Rect(left, top, width, height)`; from `picture.py`: `Picture(left, top, scale)`, `Image`, `load_image`, `to_gray`, `best_match`, `GAME_WIDTH` (616), `GAME_HEIGHT` (480).
- Produces:

  ```python
  SAME_SHAPE = 0.01  # how much a video's shape may differ, as a share


  @dataclass(frozen=True)
  class GameInVideo:
      left: float  # as shares of the video's width
      top: float
      scale: float
      shape: float  # the video's width divided by its height

      @classmethod
      def of(cls, picture: Picture, video: Rect) -> "GameInVideo": ...
      def picture_in(self, video: Rect) -> Picture | None: ...  # None: another shape


  def find_game(frame: Image, video: Rect) -> Picture | None: ...
  def set_right(frame: Image, picture: Picture) -> Picture | None: ...
  ```

- [x] **Step 1: Write the failing tests of the arithmetic.**

  ```python
  @pytest.mark.parametrize(
      ("width", "height", "is_same"),
      [(2020, 1000, True), (2021, 1000, False), (1980, 1000, True), (1979, 1000, False)],
  )
  def test_how_much_the_shape_may_differ(width, height, is_same):
      game = GameInVideo(left=0.1, top=0.0, scale=0.001, shape=2.0)
      assert (game.picture_in(Rect(0, 0, width, height)) is not None) is is_same


  def test_the_game_goes_along_with_its_video():
      game = GameInVideo.of(Picture(203, 143, 1.5), Rect(25, 143, 1280, 720))
      full = game.picture_in(Rect(0, 0, 1920, 1080))
      assert (full.left, full.top, full.scale) == pytest.approx((267, 0, 2.25))
      scrolled = game.picture_in(Rect(25, -7, 1280, 720))
      assert (scrolled.left, scrolled.top) == pytest.approx((203, -7))
  ```

  The shapes are compared as `abs(width - shape * height) <= SAME_SHAPE * shape * height`. A video without a size gives None.

- [x] **Step 2: Write the failing tests of the search,** with the `in_window` fixture. `is_at(found, scale, left, top)` is a helper of the test: all four corners of the game are within 1 pixel.

  | Test | Frame, and its video | Expected |
  | :--- | :--- | :--- |
  | `test_finds_the_game_by_its_scoreboard` | `final_28_14` at (1.5, 203, 143) in `Rect(25, 143, 1280, 720)`; at (2.25, 267, 0) in `Rect(0, 0, 1920, 1080)`; at (1.0, 119, 100) in `Rect(0, 100, 854, 480)`; at (0.75, 89, 100) in `Rect(0, 100, 640, 360)`; at (2.25, 267, 0) in `Rect(267, 0, 1386, 1080)` | `is_at` |
  | `test_finds_the_game_by_the_stadium` | `stadium` at the first two of these | `is_at` |
  | `test_only_the_video_is_searched` | `final_28_14` at (1.5, 203, 143) in `Rect(1200, 143, 600, 338)` | None |
  | `test_a_part_of_the_video_is_out_of_the_window` | `final_28_14` at (1.5, 203, -60) in `Rect(25, -60, 1280, 720)` | `is_at` |
  | `test_no_scoreboard_is_no_game` | `gameplay`, `menu`, `snow_kick_1`, `referee_snow` at the first place | None |
  | `test_one_word_alone_is_no_game` | A black frame with only the piece of `final_28_14` that has QTR:, and one with only TOTAL | None |
  | `test_a_scoreboard_sets_the_place_right` | `set_right` with a place that is off by 2 pixels and 0.2% | `is_at` |
  | `test_nothing_to_set_right_during_a_play` | `set_right` on `gameplay` | None |

- [x] **Step 3: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_game_in_video.py`. Expected: they fail, as there is no such module.

- [x] **Step 4: Implement.** Cut the reference images from the 616 x 480 frames in `tests/unit/scorebug/data/frames`: QTR: and TOTAL from a scoreboard, RECORD from the stadium screen, which shows it twice. `find_game` cuts the video out of the frame, shrinks it to about the game's own size, and matches the words at the sizes the game can have in a video: from half to 1.1 times the video's height. The distance between two words then tells the exact size. It must agree with the size they were found at within 2%, or it is no game. `set_right` looks for the same words within 4 game pixels of where they should be.

- [x] **Step 5: Run them again.** Expected: all pass.

- [x] **Step 6: Commit:** `git commit -m "scorebug: find the game once in its video"`

---

### Task 3: The video in the window

**Files:**
- Create: `src/athc/scorebug/video/chrome.py`
- Modify: `src/athc/scorebug/sources.py` (one new function)
- Test: `tests/unit/scorebug/test_chrome.py`, `tests/unit/scorebug/test_sources.py`

**Interfaces:**
- Consumes: from `windows.py`: `Rect`, `get_rect`, `get_process`, `get_program`, `GA_ROOT`, `user32`, `kernel32`; `GameInVideo` from Task 2; how the elements are found, from Task 1.
- Produces:

  ```python
  # sources.py
  def is_youtube_in_chrome(handle: int) -> bool: ...


  # chrome.py
  ASK_EVERY = 1.0  # seconds, as not every change sends an event


  @dataclass(frozen=True)
  class VideoPlace:
      window: tuple[int, int]  # the window's width and height at that moment
      video: Rect  # both from the window's top left corner
      page: Rect
      is_mini: bool = False  # in YouTube's miniplayer
      is_away: bool = False  # in picture-in-picture
      asked_at: float = 0.0  # by time.monotonic(), not compared


  class Asker(Protocol):
      def ask(self, handle: int) -> VideoPlace | None: ...
      def forget(self, handle: int) -> None: ...


  class ChromeVideos:
      def __init__(self, make_asker: Callable[[], Asker] = ChromeAsker) -> None: ...

      games: dict[str, GameInVideo]  # by the video's name

      def start(self) -> None: ...
      def stop(self) -> None: ...
      def watch(self, handle: int) -> None: ...
      def forget(self, handle: int) -> None: ...
      def find_place(
          self, handle: int
      ) -> VideoPlace | None: ...  # the last answer, at once
      def on_event(self, event: int, handle: int, object_id: int) -> None: ...
  ```

- [x] **Step 1: Write the failing tests** with a stand-in `Asker`. No test opens a window or waits for a fixed time; they wait for a `threading.Event` with a timeout.

  | Test | Expected |
  | :--- | :--- |
  | `test_only_youtube_in_chrome` | `chrome.exe` with `48W15 Broncos@Steelers - YouTube` is; `msedge.exe` and `firefox.exe` with it are not, and neither is Chrome with another title |
  | `test_an_event_asks_again` | After `on_event` with each of the three events, `find_place` has the new place, long before `ASK_EVERY` |
  | `test_the_pointer_and_other_windows_ask_nothing` | `OBJID_CURSOR`, and a window that is not watched: the asker is not called |
  | `test_two_windows_of_one_chrome` | Each has its own place, and an event of one asks only about that one |
  | `test_a_change_without_an_event_is_seen` | A known place that changes without any event is seen within `ASK_EVERY`, set to 0.05 for the test |
  | `test_a_minimized_window_is_not_asked_about` | No call while `get_rect` gives None, and again after |
  | `test_an_unknown_place_is_asked_for_again` | The asker answers None twice, then a place: it is found without an event |
  | `test_an_error_does_not_end_the_asking` | The asker raises once: the place is None, the error is told once, and the next event works |
  | `test_a_forgotten_window` | `find_place` is None, and its late answer is not kept |

- [x] **Step 2: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_chrome.py tests/unit/scorebug/test_sources.py`. Expected: the new ones fail.

- [x] **Step 3: Implement the threads.** The listener is built like `Shortcuts` in `keys.py`: a thread with a message loop, which ends with `WM_QUIT`. For each new Chrome process it calls `SetWinEventHook` once for each of the three events, with that process, thread 0 and `WINEVENT_OUTOFCONTEXT`. It must be called on that very thread, so `watch` posts it a message with the process. The callback only passes on to `on_event`, which goes by `GetAncestor(handle, GA_ROOT)` and marks the window. The other thread waits for a marked window, at most until the next look each second is due, and asks.

- [x] **Step 4: Implement `ChromeAsker`.** It is made and used on the asking thread only, which is a COM MTA. It keeps the elements it found for each window, and looks for them again when one is gone or has no size. A hidden tab still answers, so `ChromeVideos` lets it forget them before the look each second and at every new title. It reads `windows.get_rect` before and after, and asks once more if the window moved meanwhile. No video, or one without a size, is None.

- [x] **Step 5: Run them again.** Expected: all pass.

- [x] **Step 6: Commit:** `git commit -m "scorebug: ask Chrome where the video is"`

---

### Task 4: The driver for videos asks Chrome

**Files:**
- Modify: `src/athc/scorebug/video/watcher.py`, `src/athc/scorebug/video/chrome.py`
- Test: `tests/unit/scorebug/test_chrome_watcher.py`

**Interfaces:**
- Consumes: Tasks 2 and 3.
- Produces: `class ChromeWatcher(Watcher)` with `__init__(self, handle: int, videos: ChromeVideos)`. Besides what a `Watcher` has: `follow()`, `is_on_page()`, `why_no_picture`, `is_waiting` and `knows_game`.

- [x] **Step 1: Split off in `watcher.py`** what finds the game: `_find_place`, `_catch_up`, `_check_place` and `_search_once`. Nothing changes for a window that is searched.
- [x] **Step 2: Write the tests** with a stand-in for `ChromeVideos` whose place the test sets.

  | Test | Expected |
  | :--- | :--- |
  | The first scoreboard | `picture` is right, and the score of that frame is read |
  | Moved, scrolled, resized, theater mode, full screen | `picture` is right after `follow()`, with no new frame |
  | A long play, an all-black and a half-drawn scoreboard | Nothing is lost and nothing hides |
  | The miniplayer and picture-in-picture | `picture` is None, and back at once with the same game and place |
  | Another shape under the same title | Its own first scoreboard tells its place |
  | A frame that is ahead of what Chrome tells | Its place is not kept |
  | Another size of the frame, another video, Chrome telling nothing or covered | Nothing wrong is read or kept |

- [x] **Step 3: Implement.** It keeps a place only if the video has not moved for a second before the frame, and if Chrome still tells the same when it is asked a second after it. At a new title and back from another tab, Chrome is asked at once, and what it told before does not count.
- [x] **Step 4: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_chrome_watcher.py`.
- [x] **Step 5: Commit.**

---

### Task 5: Plug it in

**Files:**
- Modify: `src/athc/scorebug/scorebug.py` and `src/athc/scorebug/app.py`, as little as possible
- Modify: `packaging/release-build.ps1`, only if Step 5 needs it
- Test: `tests/unit/scorebug/test_chrome_app.py`

**Interfaces:**
- Produces: `App.videos: ChromeVideos | None`, None at first, and `Scorebug(handle, number, look, games, parent, videos=None)`. Only `main()` hands `App` the `ChromeVideos`. Without it every window is searched.

- [x] **Step 1: Write the failing tests:** which window gets which driver; it goes along without a new frame; it hides on the miniplayer, during picture-in-picture and when scrolled off the page, at the limit and one pixel past it, and says why in the log; it is back at once with the same game.
- [x] **Step 2: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_chrome_app.py`. Expected: they fail.
- [x] **Step 3: Implement.** Nothing may change for a window that is searched.
- [x] **Step 4: Run them again.** Expected: all pass.

- [x] **Step 5: Check it frozen.** In the scratch folder, freeze a small script that makes a `ChromeAsker` with PyInstaller and the options of `release-build.ps1`, and run it. If `comtypes` needs an option, add it to `release-build.ps1` with a comment that says why.

- [x] **Step 6: Commit:** `git commit -m "scorebug: Chrome tells where the game's video is"`

---

### Task 5b: The field, the pauses and the speed

Added on 2026-12-28, after Task 5 was built.

**Files:**
- Modify: `reader.py`, `watcher.py`, `chrome.py`, `clock.py`, `tracker.py`, `pause.py`, `keys.py`, `look.py`, `scorebug.py`, all in `src/athc/scorebug/`
- Delete: the images of YouTube's play and pause button, and the frames that only served them
- Test: `tests/unit/scorebug/test_field.py`, new; `tests/unit/scorebug/test_chrome.py`, `tests/unit/scorebug/test_chrome_watcher.py`, `tests/unit/scorebug/test_chrome_app.py`; existing tests where a decision changes what they check

**Interfaces:**
- Produces: `GameReader.leave_field()`; `VideoPlace.is_still`. Gone: `VideoWatcher`, `read_button`, `use_field_clocks`, `Look.ignore_field_clocks`, `keys.IGNORE_FIELD_CLOCKS`.

- [x] **Step 1: The field by its clock.** Every clip: the field from the first frame with a clock through the whole play. Each other page ends it, a black frame does not, and a page nobody knows is not the field. Our clocks count from when the scoreboard went away.
- [x] **Step 2: On YouTube the game's own pauses are not looked for,** but the question whether to save is.
- [x] **Step 3: Ctrl+Alt+C goes.** A settings file that still has it loads without a word.
- [x] **Step 4: Chrome tells whether the video is paused.** The search for the button goes.
- [x] **Step 5: While the video is paused, our clocks stop and the scorebug stays.** Nothing looks for skips.
- [x] **Step 6: Only the ticks of the clocks on the field tell the speed.** What took it from the scoreboard goes. One whole second is enough, and one that is clearly another starts over.
- [x] **Step 7: The scorebug hides while precise seeking is open,** but not above or under the picture.

---

### Task 5c: A folder for the video files

- [x] **Step 1: Move** `watcher`, `reader`, `locate`, `scoreboard`, `digits`, `names`, `situation`, `screens`, `toss`, `pause`, `clock`, `snap`, `chrome` and `game_in_video` into `src/athc/scorebug/video/` with `git mv`. `tracker.py` goes into `reader.py`.
- [x] **Step 2: Put into `src/athc/scorebug/`** what the display or the driver for the game itself needs of them. `src/athc/scorebug/live/` gets only the imports it needs for that.
- [x] **Step 3: Check** that `packaging/release-build.ps1` and `pyproject.toml` still take everything in, and run the tests whose imports changed.
- [x] **Step 4: Commit** by itself, as it changes no behavior.

---

### Task 5d: The snap by the clock

Added on 2026-12-28, after Task 5c.

**Files:**
- Modify: `reader.py`, `situation.py` and `clock.py` in `src/athc/scorebug/video/`
- Delete: `src/athc/scorebug/video/snap.py`
- Test: `tests/unit/scorebug/test_snap.py`, anew

**Interfaces:**
- Produces: `is_field_clock_gone()`.

- [x] **Step 1: The clock tells the snap.** On the eight frames of the clips; not with another page, a black frame, a kickoff or a pause; not for a clock that is only unclear; taken back if the clock is back on the same field.
- [x] **Step 2: What only the players needed goes,** with its tests.

---

### Task 6: On real windows, docs, checks and review

**Files:**
- Modify: `tests/ai_driven/trial.py`, `tests/ai_driven/README.md`, `docs/design/scorebug.md`, `docs/design/TODO/scorebug-rewrite-game-detection.md`, `README.md`, `docs/usage/scorebug.txt`, `TODO.md`

- [x] **Step 1: The real scorebug on a real video.** `trial.py`: the scorebug stays on a resized video in Chrome within 2 seconds, and not only from the next scoreboard on. Start one video with `stage.py`, start `run_scorebug.py --fresh`, wait for a score, and run `trial.py windows`. Then check by the port of Task 1 that the score follows into theater mode, into full screen and back, and that it hides and comes back when the page is scrolled. Only start it if no other scorebug runs; if one does, ask. End what was started with `stage.py stop`.

- [x] **Step 2: Docs,** all read end to end. `scorebug.md`: how the game is found in Chrome, the two log lines, the new files, the limits that are gone in Chrome (a resized window, a paused one that is resized) and the new ones, with the numbers from Task 1. The TODO design loses only what is about YouTube in Chrome. `TODO.md` gets at its top: `- [x] In Chrome, ask where a YouTube video is instead of searching the screen for the game`; the entry about the rewrite stays open.

- [x] **Step 3: Review.** One fresh reviewer, on Opus at high effort, reads the whole branch against the spec and this plan, and runs nothing. Fix every issue you agree with, major and minor.

- [x] **Step 4: The checks, once, after the last edit:**

  ```powershell
  uv run pytest --no-cov tests/unit/scorebug/test_chrome.py tests/unit/scorebug/test_game_in_video.py tests/unit/scorebug/test_chrome_watcher.py tests/unit/scorebug/test_chrome_app.py tests/unit/scorebug/test_field.py tests/unit/scorebug/test_sources.py tests/unit/scorebug/test_watcher.py tests/unit/scorebug/test_youtube.py tests/unit/scorebug/test_app.py tests/unit/scorebug/test_reader.py tests/unit/scorebug/test_toss.py tests/unit/scorebug/test_clock.py tests/unit/scorebug/test_pause.py tests/unit/scorebug/test_tracker.py tests/unit/scorebug/test_look.py tests/unit/scorebug/test_keys.py tests/unit/scorebug/test_settings.py
  uv run ruff check .
  uv run ruff format .
  uv run pyright
  ```

  Each is its own call. If one fails, fix the cause and run only that one again.

- [x] **Step 5: Commit:** `git commit -m "Docs: how the game is found in Chrome"`. Do not merge.

- [x] **Step 6: Report** to the session that started this one: what was built, the table and numbers of Task 1, what Step 1 showed, the results of the checks, what the reviewer found and what was done about it, and anything left open.
